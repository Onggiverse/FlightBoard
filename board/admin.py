"""The admin page for phones at home: pairing, settings and radio diagnostics.

A phone is paired with a code that only the display shows. The page never handles passwords, only an optional
FlightAware key, which it never shows again. It is
plain http, so it is for the home network only; at_home() in __main__ refuses everyone else.
"""
import hashlib
import hmac
import json
import logging
import os
import secrets
import socket
import threading
import time
from http.cookies import CookieError, SimpleCookie
from pathlib import Path
from urllib.parse import urlencode, urlsplit

from . import detail, look, pages, qr, radio, receivers, update
from .feeds import get_json

CODE_S, YEAR_S = 120, 365 * 86400
TRIES, LOCK_S = 5, 600
ACTIONS = ("restart-board", "restart-pi", "shut-down", "update")
log = logging.getLogger("board.admin")


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def address():
    """(name, number) this Pi has on the home network. Nothing is sent to find out."""
    number = None
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))
            number = s.getsockname()[0]
    except OSError:
        pass
    return socket.gethostname().split(".")[0] + ".local", number


class Admin:
    def __init__(self, board, store, runtime=None):
        self.board, self.store = board, Path(store)
        runtime = runtime or os.environ.get("RUNTIME_DIRECTORY")
        self.runtime = Path(runtime) if runtime else None
        self.lock = threading.Lock()
        self.code, self.until, self.wrong, self.locked = None, 0, 0, 0
        self.saved = radio.read_json(self.store)
        self.where = (0, None)

    # ---- pairing
    def always_shown(self):
        """The code stays on the display until the board has a location, and for as long as setup runs."""
        return self.board.cfg["location"]["lat"] is None or (radio.SETUP_STEP.exists() and not radio.SETUP_DONE.exists())

    def show_code(self):
        with self.lock:
            if not self.code or time.time() > self.until:
                self.code = f"{secrets.randbelow(10**6):06d}"
            self.until = time.time() + CODE_S

    def found(self):
        if time.time() - self.where[0] > 15:
            self.where = (time.time(), address())
        return self.where[1]

    def links(self):
        """Web addresses for the QR codes on the main screen, or None when phones can't reach this board.

        The number is used because some phones can't open .local names. It is looked up again as it changes.
        """
        server = self.board.cfg["server"]
        name, number = self.found()
        if server["host"].startswith("127.") or not number:
            return None
        return {"admin": f"http://{number}:{server['port']}/admin", "live": f"http://{number}:{server['port']}/"}

    def notice(self):
        """What the display should say about this page, or None. Called once a second."""
        here_only = self.board.cfg["server"]["host"].startswith("127.")   # other devices can't open the page
        if self.always_shown() and not here_only:
            self.show_code()
        if not self.code or time.time() > self.until:
            self.code = None
            self._share(None)
            return None
        name, number = self.found()
        port = self.board.cfg["server"]["port"]
        text = f"On your phone: http://{name}:{port}/admin" + (f" or http://{number}:{port}/admin" if number else "")
        if here_only:
            text = f"On this computer: http://127.0.0.1:{port}/admin"
        text += f"   Code {self.code[:3]} {self.code[3:]}"
        self._share(text)
        return text

    def _share(self, text):
        """Lets first-time setup print the same words before the screen can be drawn."""
        if not self.runtime:
            return
        try:
            file = self.runtime / "phone"
            if text is None:
                file.unlink(missing_ok=True)
            elif radio.read_text(file) != text:
                file.write_text(text + "\n")
        except OSError as e:
            log.warning("could not share the phone code: %s", e)

    def pair(self, code):
        """(token, problem)."""
        now = time.time()
        with self.lock:
            if now < self.locked:
                return None, f"Too many wrong codes. Try again in {round((self.locked - now) / 60) or 1} minutes."
            if not self.code or now > self.until:
                return None, "That code has expired. Ask for a new one."
            if not hmac.compare_digest(str(code).replace(" ", "").encode(), self.code.encode()):
                self.wrong += 1
                if self.wrong >= TRIES:
                    self.wrong, self.locked, self.code = 0, now + LOCK_S, None
                return None, "That code does not match the display."
            self.wrong = 0
            if not self.always_shown():
                self.code = None
            token = secrets.token_urlsafe(32)
            phones = [p for p in self.saved.get("phones", []) if p["until"] > now][-19:]
            self.saved["phones"] = phones + [{"hash": digest(token), "until": now + YEAR_S}]
            self._save()
        return token, None

    def paired(self, cookie):
        try:
            token = SimpleCookie(cookie or "").get("board")
        except CookieError:
            return False
        if not token:
            return False
        mine = digest(token.value)
        return any(hmac.compare_digest(mine, p["hash"]) and p["until"] > time.time() for p in list(self.saved.get("phones", [])))

    def _save(self):
        temp = self.store.with_suffix(".new")
        with open(os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
            json.dump(self.saved, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, self.store)

    # ---- flight plans, with the owner's own key. The key never leaves this file except to FlightAware
    def plans(self):
        """What the page may know: whether there is a key, and how many lookups this month has left."""
        return {"key": bool(self.saved.get("aeroapi_key")), "limit": self.saved.get("aeroapi_limit") or look.MONTHLY[0], "most": look.MONTHLY[1],
                "used": self.lookups()["count"], "problem": self.board.details.problem}

    def lookups(self):
        month, kept = time.strftime("%Y-%m", time.gmtime()), self.saved.get("aeroapi_used") or {}
        return kept if kept.get("month") == month else {"month": month, "count": 0}

    def take_lookup(self):
        """Counts one lookup before it is made. False when this month's number is used up."""
        with self.lock:
            now = self.lookups()
            if now["count"] >= (self.saved.get("aeroapi_limit") or look.MONTHLY[0]):
                return False
            self.saved["aeroapi_used"] = {**now, "count": now["count"] + 1}
            self._save()
        return True

    def set_plans(self, body):
        keep = {}
        for name, tidy in (("key", detail.tidy_key), ("limit", detail.tidy_limit)):
            if name in body:
                keep["aeroapi_" + name], problem = tidy(body[name])
                if problem:
                    return problem
        with self.lock:
            self.saved.update(keep)
            self._save()
        self.board.details.problem = None
        self.board.details.plans.clear()
        self.board.details.later.clear()
        return None

    # ---- settings
    def settings(self):
        from .__main__ import FIELDS
        cfg = self.board.cfg
        out = {name: cfg.get(section, {}).get(key) for name, (section, key, *_) in FIELDS.items()}
        return {**out, **cfg["look"], "timezone": cfg.get("clock", {}).get("timezone"), "airports": cfg.get("airports", {}).get("watch") or "", "receiver": cfg["data"].get("feeder") or "", "auto_update": "on" if cfg["updates"]["auto"] else "off"}

    def change(self, wanted):
        """Checks every value before keeping any. Returns a problem, or None."""
        from .__main__ import card_values, check_setting, load_config
        if not isinstance(wanted, dict) or not wanted:
            return "Nothing to change."
        if ("latitude" in wanted) != ("longitude" in wanted):
            return "Both latitude and longitude are needed."
        checked = {}
        for name, value in wanted.items():
            value, problem = check_setting(name, str(value).strip())
            if problem:
                return problem
            checked[name] = value
        with self.lock:
            card = card_values(self.board.card)
            keep = self.saved.setdefault("settings", {})
            if "area_miles" in checked and checked["area_miles"] != (self.board.cfg["location"].get("area_mi") or "auto"):
                checked.setdefault("radar_range", "auto")   # a range chosen earlier would hide the new area
            if "radar_style" in checked and "airspace_style" not in {**checked, **keep, **card}:   # the radar's style was once for both
                checked["airspace_style"] = self.board.cfg["look"]["airspace_style"]
            for name, value in checked.items():
                keep[name] = {"value": value, "card": card.get(name)}
            self._save()
        if "view" in checked:   # choosing what fills the display also leaves the logbook
            self.board.show_logbook(None)
            self.board.follow = self.board.before = None
            if checked["view"] not in ("radar", "airspace"):   # those two can show a replay
                self.board.replay.command({"stop": True}, time.time())
        self.board.configure(load_config(self.board.config_path, self.board.card, self.store))
        return None

    def looks(self):
        """What the memories hold: the style of every display, or None where nothing is saved."""
        kept = self.saved.get("looks") or []
        return [{k: v for k, v in look.tidy(m).items() if k in look.STYLING} if isinstance(m, dict) else None for m in (kept + [None] * look.MEMORIES)[:look.MEMORIES]]

    def remember(self, slot, wanted):
        """Saves a combination of styles in one memory, or empties it. Returns a problem, or None. The display doesn't change."""
        from .__main__ import check_setting
        if type(slot) is not int or not 1 <= slot <= look.MEMORIES or not (wanted is None or isinstance(wanted, dict)):
            return "Unknown memory."
        if wanted is not None:
            wanted = {k: str(wanted.get(k, self.board.cfg["look"][k])) for k in look.STYLING}
            for k, v in wanted.items():
                wanted[k], problem = check_setting(k, v)
                if problem:
                    return problem
        with self.lock:
            kept = self.looks()
            kept[slot - 1] = wanted
            self.saved["looks"] = kept
            self._save()
        return None

    # ---- requests
    def get(self, what, ask=None):
        board, ask = self.board, ask or {}
        if what == "logbook":
            return self.logbook(ask)
        if what == "remote":
            keys = ("flight", "airline", "type_name", "registration", "altitude", "rate", "track", "speed", "speed_kind",
                    "distance", "route", "airport", "hex", "new", "kind", "homebound", "outbound", "alert", "bars", "quiet")
            s = board.state
            scope = s.get("radar") or {"range": None, "targets": [], "unplaced": 0}
            return {"settings": self.settings(), "looks": self.looks(), "surprise": {"look": board.surprise.on, "words": board.surprise.words()} if board.surprise.on and board.cfg["look"]["view"] == "surprise" else None, "choices": {n: {"name": words, "values": values} for n, (words, values, _) in look.CHOICES.items()},
                    "view": board.view_now(time.time()), "page": s.get("page", 1), "pages": s.get("pages", 1), "logbook": bool(board.view),
                    "range": scope["range"], "placed": len(scope["targets"]), "unplaced": scope["unplaced"], "status": s["status"], "problem": s.get("problem"), "extra": s.get("extra", 0), "source": s.get("source"),
                    "radius_mi": board.cfg["board"]["radius_mi"], "palettes": look.PALETTES, "few": look.FEW, "most": look.MOST, "rows": [r and {k: r.get(k) for k in keys} for r in s["rows"]],
                    "open": board.open and board.open["hex"], "alert": s.get("alert"), "replay": board.replay.state(time.time(), board.look), **self.airports_now(s),
                    "others": [{k: t.get(k) for k in ("hex", "name", "type", "distance", "kind", "homebound", "outbound", "alert", "bars", "quiet")} for t in scope["targets"] if t["hex"] not in {r["hex"] for r in s["rows"] if r}]}
        if what == "flight":   # the open one, for the phone that follows it
            return {"tray": board.tray and {k: v for k, v in board.tray.items() if k != "photo_bytes"}}
        if what == "dvr":
            return board.recorder(ask.get("day") == "1", True)
        if what == "radio":
            return board.radio.report()
        if what == "settings":
            return {**self.settings(), "plans": self.plans(), "airport_list": [{k: a.get(k) for k in ("code", "state", "name", "city")} for a in board.airports.list(board.cfg)]}
        if what == "update":   # asked every few seconds while a new version is being tried
            return {"can_power": bool(self.runtime), "version": board.version, "update": update.report()}
        if what == "system":
            name, number = address()
            user = radio.sign_in()
            ssh = user and number and {"link": f"ssh://{user}@{number}", "command": f"ssh {user}@{name}", "code": qr.svg(f"ssh://{user}@{number}")}
            return {**radio.system(), "ssh": ssh or None, "codes": {k: {"link": v, "code": qr.svg(v)} for k, v in (self.links() or {}).items()}, "name": name, "number": number, "phones": len(self.saved.get("phones", [])),
                    "can_power": bool(self.runtime), "practice": bool(board.alarms.practice), "version": board.version, "auto_update": board.cfg["updates"]["auto"], "update": update.report()}
        return None

    def airports_now(self, s):
        """The airport view and the followed flight, for the phone."""
        from .airfield import words
        from .radar import PER_MI
        f, b, chosen = s.get("field"), self.board, self.board.look
        row = lambda t: {k: t.get(k) for k in ("hex", "name", "type", "kind", "phase", "heard", "distance", "altitude", "speed", "place", "follow", "alert", "expect")}
        air = f and words(f["weather"], chosen)
        return {"my_airports": [{k: a.get(k) for k in ("code", "name", "state")} for a in b.mine],
                "follow": b.follow and b.follow.report(chosen["distance_unit"], PER_MI[chosen["distance_unit"]]),
                "field": f and {**{k: f[k] for k in ("code", "name", "city", "problem", "source", "runways", "delays", "ground")}, "weather": air and {
                    **air, "visibility": air["visibility"] and f"visibility {air['visibility']}", "ceiling": None if air["ceiling"] == "None" else f"clouds from {air['ceiling']}", "wind": air["wind"] and f"wind {air['wind']}"},
                    "arrivals": [row(t) for t in f["arrivals"]], "departures": [row(t) for t in f["departures"]]}}

    @staticmethod
    def find_place(address):
        """Turns an address, town or ZIP code into coordinates. Only this text leaves the house, and only when somebody asks."""
        if not address:
            return 400, {"problem": "Enter an address, town or ZIP code."}, None
        try:
            answer = get_json("https://nominatim.openstreetmap.org/search?" + urlencode({"q": address, "format": "jsonv2", "limit": 4}))
        except Exception:
            return 502, {"problem": "The address service did not answer. Try again, or type the coordinates."}, None
        places = []
        for a in answer if isinstance(answer, list) else []:
            try:
                places.append({"name": str(a["display_name"])[:160], "latitude": round(float(a["lat"]), 4), "longitude": round(float(a["lon"]), 4)})
            except (KeyError, TypeError, ValueError):
                continue
        return 200, {"places": places}, None

    def logbook(self, ask):
        """A page of the logbook, one aircraft or type in full, and what the main screen is showing."""
        book, view = self.board.logbook, ask.get("view") if ask.get("view") in ("types", "countries") else "aircraft"
        book.flush()
        try:
            offset = int(ask.get("offset") or 0)
        except ValueError:
            offset = 0
        if ask.get("id"):
            one, facts = {"types": (book.one_type, pages.kind_facts), "countries": (book.one_country, pages.country_facts)}.get(view, (book.one, pages.craft_facts))
            found = one(ask["id"])
            return found and {**found, "facts": facts(found), "screen": self.board.view}
        found = getattr(book, view)(ask.get("words", ""), ask.get("sort", "recent"), ask.get("only_new") == "1", offset, 50,
                                    **({"use": ask.get("use")} if view == "aircraft" else {}))
        return {**found, "stats": book.stats(), "day": book.day(), "screen": self.board.view}

    def post(self, what, body, paired):
        """(status, answer, cookie token)."""
        if what == "code":
            self.show_code()
            return 200, {"ok": True}, None
        if what == "pair":
            token, problem = self.pair(body.get("code", ""))
            return (200, {"ok": True}, token) if token else (403, {"problem": problem}, None)
        if not paired:
            return 401, {"problem": "Pair this phone first."}, None
        if what == "settings":
            problem = self.change(body)
            return (400, {"problem": problem}, None) if problem else (200, self.settings(), None)
        if what == "receivers":   # looks at home only, and only when somebody asks
            if not body.get("address"):
                own = not self.board.cfg["data"].get("feeder") and not self.board.feed.receiver_error   # already listening here
                return 200, {"receivers": [r for r in receivers.search(self.found()[1]) if not (own and r["address"] == "here")]}, None
            wanted, problem = receivers.tidy(str(body["address"])[:200])
            one = None if problem else receivers.describe(wanted)
            return (200, {"receivers": [{**one, "name": None}]}, None) if one else (404, {"problem": problem or f"No receiver answers at {wanted}. Check the address, and that it is on."}, None)
        if what == "flight":
            tray = self.board.show_flight(str(body.get("hex") or "").upper()[:7], body.get("keep") is True)
            if body.get("hex") and not tray:
                return 404, {"problem": "That aircraft is no longer heard, and the logbook does not have it."}, None
            return 200, {"tray": tray and {k: v for k, v in tray.items() if k != "photo_bytes"}}, None
        if what == "replay":
            problem = self.board.rewind(body)
            return (409, {"problem": problem}, None) if problem else (200, {"replay": self.board.replay.state(time.time(), self.board.look)}, None)
        if what == "surprise":
            problem = self.board.another()
            return (409, {"problem": problem}, None) if problem else (200, {"words": self.board.surprise.words()}, None)
        if what == "drill":
            problem = self.board.drill(time.time(), bool(body.get("end")))
            return (409, {"problem": problem}, None) if problem else (200, {"ok": True}, None)
        if what == "follow":
            to = body.get("to") if body.get("to") in ("airport", "away") else "here"
            hexid, sheet = str(body.get("hex") or "").upper()[:7] or None, self.board.tray
            if hexid and (not sheet or sheet["hex"] != hexid):   # opened on the live board only
                sheet = self.board.tell_of(hexid, False)
            problem = self.board.follow_flight(hexid, to, ((sheet or {}).get("follow") or {}).get("away" if to == "away" else "airport"))
            return (409, {"problem": problem}, None) if problem else (200, {"follow": self.airports_now(self.board.state)["follow"]}, None)
        if what == "plans":
            problem = self.set_plans(body)
            return (400, {"problem": problem}, None) if problem else (200, {"plans": self.plans()}, None)
        if what == "look":
            problem = self.remember(body.get("slot"), body.get("look"))
            return (400, {"problem": problem}, None) if problem else (200, {"looks": self.looks()}, None)
        if what == "place":
            return self.find_place(str(body.get("address") or "").strip()[:200])
        if what == "screen":
            try:
                self.board.show_logbook(None if body.get("live") else body)
            except (TypeError, ValueError):
                return 400, {"problem": "Unknown request."}, None
            return 200, {"screen": self.board.view}, None
        if what == "page":
            self.board.picker.turn(-1 if body.get("back") else 1, time.time())
            return 200, {"ok": True}, None
        if what == "forget":
            with self.lock:
                self.saved["phones"] = []
                self._save()
            return 200, {"ok": True}, None
        if what == "action" and body.get("do") in ACTIONS:
            return self.act(body["do"])
        return 404, {"problem": "Unknown request."}, None

    def act(self, what):
        if not self.runtime:
            return 409, {"problem": "This only works on a Pi set up from the card."}, None
        if what == "restart-board":
            threading.Timer(.5, os._exit, (0,)).start()   # the system starts it again within seconds
        else:
            (self.runtime / "action").write_text(what)    # done by flight-board-power, which has the rights
        return 200, {"ok": True}, None


def same_site(headers):
    """True if a change comes from this page itself and not from another website."""
    origin = headers.get("Origin")
    return (headers.get("Content-Type") or "").split(";")[0] == "application/json" and \
        (origin is None or urlsplit(origin).netloc == headers.get("Host"))
