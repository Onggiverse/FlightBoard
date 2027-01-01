"""python3 -m board [--demo] [--config FILE]: reads aircraft, serves the screen at http://127.0.0.1:8090"""
import argparse
import ipaddress
import json
import logging
import mimetypes
import os
import re
import socket
import struct
import threading
import time
import tomllib
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlsplit

from . import airfield, airports, alarm, demo, detail, flyover, fr24, look, pages, plugins, qr, receivers, remote, surprise, terrain, tracks, update, watch
from .admin import Admin, same_site
from .airframes import Airframes
from .feeds import KEYED, SOURCES, Feed
from .follow import Along, Attend, Follow, comes_by
from .geo import NM_PER_MI, bearing, distance_nm
from .journey import Journeys
from .logbook import Logbook
from .radar import KEEP_S, PER_MI, Radar
from .lookup import Lookup
from .picker import Picker
from .pulse import Pulses, Senses
from .pictures import Pictures
from .radio import Radio, read_json
from .weather import Weather

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
ZONES = Path("/usr/share/zoneinfo")
CARD_SETTINGS = Path("/boot/firmware/flight-board.txt")
PHONE_SETTINGS = ROOT / "admin.json"
LOGBOOK = ROOT / "logbook" / "aircraft.sqlite"   # in its own folder: never deleted by an update
STREAMS = 12         # pages that can be told about transmissions at the same time
LOGBOOK_ROWS, LOGBOOK_S = 8, 900   # lines per page on the main screen, and when it goes back to live by itself
log = logging.getLogger("board")


FIELDS = {"latitude": ("location", "lat", float, -90, 90), "longitude": ("location", "lon", float, -180, 180),
          "area_miles": ("location", "area_mi", int, 5, 250),
          "radius_miles": ("board", "radius_mi", float, 1, 200), "rows": ("board", "rows", int, 1, look.MOST), "page_seconds": ("board", "page_seconds", int, 0, 120),
          "lowest_altitude_feet": ("board", "min_altitude_ft", int, 0, 40000),
          "radar_seconds": ("radar", "keep_s", int, 5, 600), "radar_flights": ("radar", "flights", int, 1, 100)}


SWITCHES = ("web_page", "auto_update")


def check_setting(name, value):
    """(value, problem) for one setting, from the card's text file or the admin page."""
    if name == "timezone":
        if not value.replace("/", "").replace("_", "").replace("-", "").isalnum() or not (ZONES / value).is_file():
            return None, f"timezone can't be \u201c{value[:20]}\u201d. Use a name such as America/New_York."
        return value, None
    if name == "airports":
        codes, problem = airports.parse(value)
        return (None, problem) if problem else (", ".join(codes), None)
    if name == "receiver":
        return receivers.tidy(value)
    if name in look.CHOICES:
        known = {k.lower(): k for k in look.CHOICES[name][1]}
        if value.lower() in known:
            return known[value.lower()], None
        return None, f"{name} can't be \u201c{value[:20]}\u201d. It should be one of: {', '.join(known.values())}."
    if name in SWITCHES:
        ok = value.lower() in ("on", "off")
        return (value.lower(), None) if ok else (None, f"{name} can't be \u201c{value[:20]}\u201d. It should be on or off.")
    if name == "area_miles" and value.lower() == "auto":
        return "auto", None
    if name not in FIELDS:
        return None, f"There is no setting called {name[:20]}."
    _, _, kind, low, high = FIELDS[name]
    try:
        number = kind(value)
        if not low <= number <= high:
            raise ValueError
    except ValueError:
        if name == "area_miles":
            return None, f"{name} can't be \u201c{value[:20]}\u201d. It should be a whole number from {low} to {high}, or auto."
        return None, f"{name} can't be \u201c{value[:20]}\u201d. It should be a number from {low} to {high}."
    return number, None


def card_lines(path):
    """(name, text) for each filled-in line of the card's settings file."""
    try:
        lines = Path(path).read_text(encoding="utf-8-sig", errors="replace").splitlines()
    except OSError:
        return
    for line in lines:
        name, _, value = line.split("#")[0].partition("=")
        name, value = name.strip().lower(), value.strip().strip("\"'").replace("\u2212", "-")
        if value and (name in FIELDS or name in ("timezone", "airports", "receiver") or name in SWITCHES or name in look.CHOICES):
            yield name, value


def card_values(path):
    return {name: check_setting(name, value)[0] for name, value in card_lines(path)}


def put(cfg, name, value):
    if name == "timezone":
        cfg["clock"] = {"timezone": value}
    elif name == "airports":
        cfg["airports"] = {"watch": value}
    elif name == "receiver":
        cfg.setdefault("data", {})["feeder"] = value
    elif name in look.CHOICES:
        cfg.setdefault("look", {})[name] = value
    elif name == "auto_update":
        cfg.setdefault("updates", {})["auto"] = value == "on"
    elif name == "web_page":
        cfg.setdefault("server", {})["host"] = "0.0.0.0" if value == "on" else "127.0.0.1"
    elif name == "area_miles" and value == "auto":
        cfg.setdefault("location", {})["area_mi"] = None
    else:
        section, key, *_ = FIELDS[name]
        cfg.setdefault(section, {})[key] = value


def card_settings(path):
    """Settings from the text file on the SD card, which people edit on any computer.

    Returns (values, problem). Blank lines are fine; anything unreadable is reported on screen.
    """
    out = {}
    for name, text in card_lines(path):
        value, problem = check_setting(name, text)
        if problem:
            return out, problem
        put(out, name, value)
    if ("lat" in out.get("location", {})) != ("lon" in out.get("location", {})):
        return out, "Both latitude and longitude are needed."
    return out, None


def check_location(cfg):
    """Checks a place that was typed into config.toml. Returns a problem, or None. A bad place is taken out, so that nothing works with it."""
    loc = {k: v for k, v in cfg["location"].items() if v is not None}
    problem = "Both latitude and longitude are needed." if ("lat" in loc) != ("lon" in loc) else None
    for name, (section, key, *_) in FIELDS.items():
        if section == "location" and key in loc:
            value, wrong = check_setting(name, str(loc[key]))
            problem = problem or wrong
            if value in (None, "auto"):
                del loc[key]
            else:
                loc[key] = value
    cfg["location"] = {"lat": None, "lon": None, **({} if problem else loc)}
    return problem


def load_config(path, card=CARD_SETTINGS, phone=PHONE_SETTINGS):
    cfg = tomllib.loads((ROOT / "config.example.toml").read_text())
    cfg["location"] = {"lat": None, "lon": None}   # never assume a place
    if Path(path).exists():
        for section, values in tomllib.loads(Path(path).read_text()).items():
            cfg.setdefault(section, {}).update(values)
    elif Path(card).exists():
        cfg["server"]["host"] = "0.0.0.0"              # and the page can be opened from a phone at home
    values, cfg["problem"] = card_settings(card)
    for section, more in values.items():
        cfg.setdefault(section, {}).update(more)
    # The newest change wins: a phone's choice holds until the same line on the card is changed.
    chosen, now = read_json(phone).get("settings", {}), card_values(card)
    for name, choice in chosen.items():
        if choice.get("card") == now.get(name) and check_setting(name, str(choice.get("value")))[1] is None:
            put(cfg, name, choice["value"])
            if name == "latitude":
                cfg["problem"] = None
    wrong = check_location(cfg)
    cfg["problem"] = cfg["problem"] or wrong
    if cfg["data"]["source"] not in SOURCES:
        raise SystemExit(f"config.toml: [data] source must be one of: {', '.join(SOURCES)}")
    if cfg["data"]["source"] == "flightradar24" and fr24.check(cfg["flightradar24"]):
        raise SystemExit("config.toml: " + fr24.check(cfg["flightradar24"]))
    if not 1 <= cfg["board"]["rows"] <= look.MOST:
        raise SystemExit(f"config.toml: [board] rows must be between 1 and {look.MOST}")
    cfg["look"] = look.tidy(cfg.get("look", {}))
    return cfg


class Board:
    def __init__(self, cfg, cache_path, plugin_folder=ROOT / "plugins", config_path=ROOT / "config.toml",
                 card=CARD_SETTINGS, phone=PHONE_SETTINGS, logbook=":memory:", frames=None):
        self.airframes = frames
        self.logbook, self.view, self.day = Logbook(logbook), None, (0, None)
        self.config_path, self.card = config_path, card
        self.radio, self.notice = Radio(cfg), None
        self.admin = Admin(self, phone)
        self.cfg, self.surprise, self.mine = cfg, surprise.Surprise(), []
        self.surprise.step(cfg["look"], time.time(), False)
        is_demo = cfg["data"]["source"] == "demo"
        self.folder = Path(logbook).parent if str(logbook) != ":memory:" else None
        self.feed = Feed(cfg, self.folder)
        self.radio.where = lambda: self.feed.receiver()
        self.picker, self.journeys = Picker(cfg["location"], self.rules()), Journeys(cfg["location"])
        self.scope = Radar(cfg["location"], cfg["radar"])
        kept = str(logbook) != ":memory:"
        self.terrain = terrain.Terrain(Path(logbook).parent / "terrain" if kept else "/nonexistent", online=kept and not is_demo)
        self.tracks = tracks.Tracks(Path(logbook).parent / "tracks.sqlite" if kept else ":memory:")
        self.replay = tracks.Replay(self.tracks, cfg["location"], cfg["radar"])
        self.flyovers = flyover.Flyovers(self.logbook, self.tracks)
        self.pulses, self.senses = Pulses(lambda: self.feed.receiver() if self.source == "receiver" else None), Senses()
        self.alarms, self.attended, self.before = alarm.Alarms(), {}, None   # emergencies, those the display has already turned to, and what was followed until then
        self.weather = Weather()
        self.lookup = Lookup(":memory:" if is_demo else cache_path, cfg["data"]["routes"], online=not is_demo, frames=self.airframes)
        self.airports = airports.Airports(self.lookup)
        self.details, self.open, self.tray = detail.Details(online=not is_demo), None, None   # the flight that a phone has opened
        self.details.used = self.admin.take_lookup
        self.field, self.follow = airfield.Airfield(self.lookup, online=not is_demo), None   # the airport view, and the flight that is followed
        if is_demo:
            demo.fill_routes(self.lookup.cache)
            self.field.demo = demo.traffic
        self.pictures = Pictures(WEB / "art")
        self.plugins = plugins.load(plugin_folder)
        self.good_at, self.source, self.planes = time.time(), None, []
        self.totals, self.tallied = (0, None), (0, None, None)
        self.no_tv = False   # True when the board is only seen in a browser, so the pairing code must be shown there
        self.wake, self.redraw = threading.Event(), threading.Event()   # somebody has pressed a key: the next step, and the next picture, come at once
        self.watch, self.asked = watch.Watch(self), {}   # what a remote has chosen, and the flights that pages have opened for themselves
        self.drawing, self.version = False, update.version()   # an update is kept only if both are right afterwards
        self.state, self.problem = self.empty(), None

    @property
    def look(self):
        """What the display looks like now: the owner's choices, or a surprise on top of them. self.cfg["look"] holds only the choices."""
        return self.surprise.wear(self.cfg["look"])

    def places(self):
        """The numbers of the owner's airports that can be shown."""
        return [i for i, a in enumerate(self.mine[:6], 1) if a["state"] == "found"]

    def another(self):
        """The next surprise at once, for a phone that asks. Returns a problem, or None."""
        if self.cfg["look"]["view"] != "surprise":
            return "Surprise me is not on."
        self.leave()
        self.surprise.next(time.time(), self.places())
        self.picker.b = self.rules()
        return None

    def leave(self):
        """Back from the logbook, a flight or a replay to what the display normally shows."""
        self.view = self.follow = self.before = None
        self.replay.command({"stop": True}, time.time())
        self.show_flight(None)

    def rules(self):
        """What the picker needs: the size of a page, how long it stays, and which flights count."""
        return {**self.cfg["board"], "rows": look.rows_for(self.look, self.cfg["board"]["rows"]), "show": self.look["show"], "order": self.look["order"], "keep_s": self.cfg["radar"].get("keep_s", KEEP_S)}

    def empty(self):
        return {"rows": [None] * self.rules()["rows"], "extra": 0, "status": "starting", **self.dress()}

    def dress(self):
        return {"look": self.look, "view": self.view_now(time.time()), "night": look.is_night(self.look, self.cfg["location"], time.time())}

    def view_now(self, now):
        """The view that somebody chose, unless a replay or a followed flight needs another one."""
        view = self.follow.view if self.follow else look.view_now(self.look, now)
        return "airspace" if self.replay.on and view not in ("radar", "airspace") else view

    def rewind(self, body):
        """Starts, steers or ends the playback. Returns a problem, or None."""
        was, problem = self.replay.on, self.replay.command(body, time.time())
        self.wake.set()
        if self.replay.on:
            self.view = self.follow = None
            self.replay.step(time.time())
            if body.get("hex") or self.replay.player.hex and not was:
                self.show_flight(self.replay.player.hex)
            elif not was:
                self.show_flight(None)
        elif was:
            self.show_flight(None)
        return problem

    def changed(self):
        """Somebody at the display has pressed a key."""
        self.redraw.set()
        self.wake.set()

    def heights(self, middle, miles, now):
        """The file with the terrain for a view, or None. Nothing is fetched while no view needs it."""
        return self.terrain.near(*middle, miles) if self.look["radar_terrain"] == "on" else None

    def airport_now(self):
        """The airport of the airport view: the one a followed flight belongs to, or else the chosen one on the owner's list."""
        if self.follow and self.follow.airport:
            return self.follow.airport
        return self.mine[min(int(self.look["airport_shown"]), len(self.mine)) - 1] if self.mine else None

    def placed(self, hexid):
        """An aircraft that this board's own radio has a position for, or None."""
        return next((p for p in self.planes if p["hex"] == hexid and p["lat"] is not None), None) if self.source in ("receiver", "demo") else None

    def follow_flight(self, hexid, to, code=None):
        """Starts to follow a flight, or stops with None. Returns a problem, or None."""
        if not hexid:
            self.follow = self.before = None
            return None
        found, now = [a for a in self.mine if a["state"] == "found"], time.time()
        p = self.placed(hexid) or self.field.online_now(now).get(hexid)
        if not p:
            return "Nobody hears that flight right now."
        if to == "away":   # it has left one of the airports: along for as long as the radio hears it
            if not self.placed(hexid):
                return "Your radio does not hear that flight right now."
            self.replay.command({"stop": True}, now)
            self.view, self.follow = None, Along(hexid, self.lookup.describe(dict(p))["flight"], to, now, code)
            self.show_flight(hexid)
            return None
        a = self.airport_now() if to == "here" else next((a for a in found if a["code"] == code), None)
        if not a or a["state"] != "found":
            return "That airport is not on your list."
        self.replay.command({"stop": True}, now)
        self.view, self.follow = None, Follow(hexid, self.lookup.describe(dict(p))["flight"], to, a, now)
        self.step_follow(now)
        self.show_flight(hexid)
        return None

    def ways(self, hexid):
        """How a flight can be followed: what follow_flight() needs after the aircraft, or None."""
        may = (self.tell_of(hexid, False) or {}).get("follow") or {}
        if may.get("here"):
            return "here", None
        return next(((to, may[to]) for to in ("airport", "away") if may.get(to)), None)

    def step_follow(self, now):
        f = self.follow
        if not f:
            return
        chosen = self.look
        close = max(5, min(15, int(chosen["airport_range"]) / PER_MI[chosen["distance_unit"]]))
        turned = f.step(self.placed(f.hex), self.field.online_now(now).get(f.hex) if f.airport and self.field.code == f.airport["code"] else None, close, now)
        if f.over:
            self.follow, self.before = self.before, None
        elif turned:   # the tray comes with the new view
            self.view, self.open = None, {"hex": f.hex, "plane": None, "heard": 0, "until": now + detail.OPEN_S}
        elif self.open and self.open["hex"] == f.hex and f.view == "airspace":
            self.open["until"] = now + detail.OPEN_S

    def drill(self, now, end=False):
        """Shows on the nearest flight what an emergency looks like, or ends that. Returns a problem, or None. A real emergency stays."""
        if end:
            self.alarms.practice = None
            for p in (*self.planes, *self.feed.heard):
                if p.get("alert") == "drill":
                    p["alert"] = None
            return None
        near = min((p for p in self.planes if p["lat"] is not None and not p["ground"] and self.placed(p["hex"])), default=None,
                   key=lambda p: distance_nm(self.cfg["location"]["lat"], self.cfg["location"]["lon"], p["lat"], p["lon"]))
        if not near:
            return "No flight is heard right now to practice on."
        self.attended.pop(near["hex"], None)
        self.alarms.drill(near["hex"], now)
        return None

    def attend(self, now):
        """Turns the display to a flight that reports an emergency, once. After that people may look at something else."""
        f, going = self.follow, {p["hex"]: p for p in self.planes if p.get("alert")}
        still = set(self.alarms.active) | ({self.alarms.practice["hex"]} if self.alarms.practice else set())
        if isinstance(f, Attend) and f.hex not in still:   # it is over
            self.follow, self.before = self.before, None
            if self.open and self.open["hex"] == f.hex:
                self.show_flight(None)
            f = self.follow
        self.attended = {k: v for k, v in self.attended.items() if k in still}
        for key, p in going.items():
            if key in self.attended or isinstance(f, Attend) and (p["alert"] == "drill" or not f.drill) or not self.placed(key):
                continue
            self.replay.command({"stop": True}, now)
            self.before = self.before if isinstance(f, Attend) else f
            self.view, self.follow, self.attended[key] = None, Attend(key, self.lookup.describe(dict(p))["flight"], now, p["alert"] == "drill"), now
            self.open = {"hex": key, "plane": None, "heard": 0, "until": now + detail.OPEN_S}
            break

    def alert(self):
        """The words of the alert on screen, or None. During a replay it speaks of the past."""
        back = self.replay.on
        planes = [p for p in (self.replay.planes() if back else self.feed.heard) if p.get("alert")]
        gone = [] if back else [a for k, a in self.alarms.active.items() if k not in {p["hex"] for p in planes}]
        if not planes and not gone:
            return None
        f = self.follow if isinstance(self.follow, Attend) else None
        key = f.hex if f and not back else planes[0]["hex"] if planes else gone[0]["hex"]
        p = next((p for p in planes if p["hex"] == key), None)
        name = f.name if f and not back else self.lookup.describe(dict(p))["flight"] if p and p["lat"] is not None else p and (p["callsign"] or p["registration"]) or key
        drill = bool(p and p["alert"] == "drill")
        what = "Practice alert. This is not a real emergency" if drill else "Reports an emergency, squawk 7700"
        now = "Replay" if back else "No longer heard" if not p else "Following it" if f else ""
        more = len(planes) + len(gone) - 1
        return {"hex": key, "name": name, "title": "Practice" if drill else "Emergency", "what": what, "drill": drill, "replay": back,
                "note": ".  ".join(x for x in (now, f"{more} more in an emergency" if more else "") if x)}

    def mark(self, p, now):
        """Adds the signs of the radio and of the way home to a flight that is about to be shown."""
        chosen, r, at = self.look, p.get("route"), p.get("airport")
        self.senses.tell(p, now, chosen["radio_signs"] == "on" and self.source in ("receiver", "demo"))
        p["homebound"], p["outbound"] = self.homeward(r, at)
        p.setdefault("alert", None)
        p["turned"] = look.other_units(chosen, now)
        return p

    def homeward(self, route, at=None):
        """(the owner's airport that this flight is going to, the one that it came from), each None if it is not on the list. Both kinds can be followed."""
        if self.look["homebound"] != "on":
            return None, None
        mine = {c: a["code"] for a in self.mine if a["state"] == "found" for c in (a["code"], a.get("iata"), a.get("icao")) if c}
        there = mine.get(route["destination"]["code"] if route else at and at["way"] == "to" and at["code"])
        return there, None if there else mine.get(route["origin"]["code"] if route else at and at["way"] == "from" and at["code"])

    def airport_view(self, now):
        """What the airport view shows, or None while nobody needs it. This is the only thing that asks for positions online."""
        f, a = self.follow, self.airport_now()
        lost = f and f.to == "airport" and now - (f.heard or f.since) > 5
        if not a or a["state"] != "found" or self.view_now(now) != "airport" and not lost:
            return None
        self.field.keep(a, now)
        self.flyovers.fill(a)
        self.flyovers.count(a, now)
        chosen, picked = self.look, f.hex if f else self.open and self.open["hex"]
        describe = lambda p: self.airports.tell(self.pictures.describe(self.lookup.describe(p)), self.mine)
        out = self.field.report(a, self.planes if self.source in ("receiver", "demo") else [], chosen, now, describe, int(chosen["airport_range"]), picked, self.flyovers.expect)
        loc, online = self.cfg["location"], self.field.online_now(now)
        own = {p["hex"]: p for p in self.planes} if self.source in ("receiver", "demo") else {}
        for t in out["targets"]:   # those worth following into the sky over the house: heard there already, or on their way
            p = own.get(t["hex"]) or online.get(t["hex"])
            t["follow"] = chosen["homebound"] == "on" and not t["ground"] and (t["heard"] or bool(p) and comes_by(p, loc["lat"], loc["lon"]))
            t["alert"] = p.get("alert") if p and t["heard"] else None
            self.senses.tell(t, now, t["heard"] and chosen["radio_signs"] == "on")
        out["terrain"] = self.heights(out["middle"], int(chosen["airport_range"]) / PER_MI[chosen["distance_unit"]], now)
        return {**out, "turned": look.other_units(chosen, now), "say": f and f.says(chosen["distance_unit"], PER_MI[chosen["distance_unit"]]), "night": look.is_night(chosen, self.cfg["location"], now)}

    def configure(self, cfg):
        """Takes on new settings while running."""
        feeder, was = cfg["data"].get("feeder"), self.cfg["data"].get("feeder")
        cfg["data"], cfg["server"] = {**self.cfg["data"], "feeder": feeder}, self.cfg["server"]
        if (feeder or "") != (was or ""):
            self.radio.start()
        set_clock(cfg)
        place = lambda c: (c["location"]["lat"], c["location"]["lon"])
        moved = place(cfg) != place(self.cfg) or bool(cfg.get("problem")) or bool(self.cfg.get("problem"))
        before, was_on = self.look, self.cfg["look"]["view"] == "surprise"
        self.cfg = self.radio.cfg = self.feed.cfg = cfg
        if cfg["look"]["view"] == "surprise" and not was_on:
            self.surprise.begin(before, time.time(), self.places())
        if moved:
            self.radio.reach = {}
            self.feed, self.picker, self.journeys = Feed(cfg, self.folder), Picker(cfg["location"], self.rules()), Journeys(cfg["location"])
            self.scope = Radar(cfg["location"], cfg["radar"])
            self.replay.configure(cfg["location"], cfg["radar"])
            self.state = self.empty()
        else:   # only the look, the list or the size of the area changed, so what is known about the flights stays
            self.scope.loc = self.replay.loc = self.replay.radar.loc = cfg["location"]
            self.replay.rules = self.replay.radar.rules = cfg["radar"]
            self.picker.b, self.scope.rules = self.rules(), cfg["radar"]

    def step(self):
        now, status, was, self.problem = time.time(), "ok", self.problem, None
        self.surprise.step(self.cfg["look"], now, bool(self.view or self.follow or self.replay.on or self.open), self.places())
        if self.cfg["look"]["view"] == "surprise":
            self.picker.b = self.rules()   # another style may have room for more or fewer flights
        if self.cfg.get("problem") or self.cfg["location"]["lat"] is None:
            self.state = {**self.empty(), "status": "settings", "problem": self.cfg.get("problem")}
            return
        try:
            self.source, self.planes = self.feed.fetch()
            self.good_at = now
        except Exception as e:
            if now - self.good_at > 10:
                status, self.planes = "no_data", []
            self.problem = str(e) if self.cfg["data"]["source"] in KEYED else None   # the radio's own troubles are on the Radio tab
            if not self.problem or self.problem != was:
                log.warning("no aircraft data: %s", e)
        own = self.feed.heard if status == "ok" and self.source in ("receiver", "demo") else []   # only what the board's own radio hears
        self.senses.note(own, now)
        self.pulses.note(own, now)
        self.alarms.note(own, now)
        # Copies, so details added below never leak into the feed's own records.
        self.journeys.note(self.feed.heard if status == "ok" else [], now)
        if self.wants_weather():
            self.weather.refresh(now)
        rows, soon, page, pages, extra = self.picker.update([dict(p) for p in self.planes], now, [p["hex"] for p in self.feed.heard] if status == "ok" else ())
        self.mine = self.airports.list(self.cfg)
        self.airports.note(self.feed.heard if status == "ok" else [], self.mine, now)
        rows, soon = ([r and self.airports.tell(self.pictures.describe(self.lookup.describe(r)), self.mine) for r in some] for some in (rows, soon))
        plugins.run(self.plugins, "on_flights", [r for r in rows if r], self.cfg)
        self.note_all(rows + soon, now, status)
        for r in rows + soon:
            if r:
                r["new"] = self.logbook.is_new_type(r["hex"])
                self.journeys.tell(r, now)
                r["weather"] = self.weather.at(r["route"] and r["route"]["destination"], now)
                self.mark(r, now)
        self.scope.note(self.planes if status == "ok" else [], now)
        self.scope.named(rows + soon)
        self.scope.home([a for a in self.mine if a["state"] == "found"])
        self.replay.home([a for a in self.mine if a["state"] == "found"])
        self.tracks.note(self.planes if status == "ok" and self.source in ("receiver", "demo") else [], now, time.monotonic(), status == "ok" and self.source in ("receiver", "demo"))   # only what was heard here
        self.replay.look_at = self.open["hex"] if self.open else self.watch.chosen(now)
        self.replay.step(now)
        self.attend(now)
        self.step_follow(now)
        self.scope.must = self.follow.hex if self.follow else self.replay.look_at
        rules, field, a = self.picker.b, self.airport_view(now), self.airport_now()
        radar = self.replay.report(self.look, now) if self.replay.on else self.scope.report(self.look, len(self.feed.heard) if status == "ok" else 0, now) | {"picked": self.replay.look_at}
        if not self.replay.on:
            for t in radar["targets"]:
                self.senses.tell(t, now, self.look["radio_signs"] == "on" and self.source in ("receiver", "demo"))
        if self.view_now(now) in ("radar", "airspace"):
            radar["terrain"] = self.heights(radar["middle"], radar["range"] / PER_MI[self.look["distance_unit"]], now)
        turned = look.other_units(self.look, now)
        radar["turned"] = turned
        self.state = {"turned": turned, "field": field, "airport": a and (a["code"], a["state"]), "rows": rows, "soon": soon, "page": page, "pages": pages, "turning": page > 1 if rules["order"] == "newest" else bool(rules.get("page_seconds")), "order": rules["order"], "extra": extra, **({"problem": self.problem} if status == "no_data" and self.problem else {}),
                      "show": rules["show"], "status": status, "source": self.source, "mode": self.cfg["data"]["source"], "feeder": self.cfg["data"].get("feeder"),
                      "radius_mi": self.cfg["board"]["radius_mi"],
                      "radar": radar, "alert": self.alert(), **self.dress()}

        self.tray = self.look_closely(rows + soon, now)

    def show_flight(self, hexid, keep=False):
        """Opens a flight on the main screen, or closes it with None. Returns what is known, for the phone that asked.
        keep: the logbook stays on the screen behind it."""
        if not hexid:
            self.open = self.tray = None
            return None
        if not re.fullmatch(r"[0-9A-Z]{6}", hexid):
            return None
        same = self.open and self.open["hex"] == hexid
        self.open = {"hex": hexid, "plane": self.open["plane"] if same else None, "heard": self.open["heard"] if same else 0, "until": time.time() + detail.OPEN_S}
        if not keep:
            self.view = None
        self.tray = self.look_closely([*self.state["rows"], *(self.state.get("soon") or [])], time.time())
        if not self.tray:
            self.open = None
        return self.tray

    def look_closely(self, rows, now):
        """All about the open flight. It closes by itself after a while, and stays when the aircraft is no longer heard."""
        o = self.open
        if not o or now > o["until"]:
            self.open = None
            return None
        if self.replay.on:
            o["until"] = now + detail.OPEN_S
        tray = self.about(o, rows, now)
        if tray is False:
            self.open = None
        return tray or None

    def tell_of(self, hexid, keyed):
        """All about one flight for a page that opened it by itself. The display does not change. keyed: may use up a lookup of filed plans."""
        now = time.time()
        if not re.fullmatch(r"[0-9A-Z]{6}", hexid):
            return None
        self.asked = {k: o for k, o in self.asked.items() if now < o["until"]}
        if len(self.asked) > 40:
            self.asked.pop(next(iter(self.asked)), None)
        o = self.asked.setdefault(hexid, {"hex": hexid, "plane": None, "heard": 0, "until": 0})
        o["until"] = now + 60
        return self.about(o, [*self.state["rows"], *(self.state.get("soon") or [])], now, keyed) or None

    def about(self, o, rows, now, keyed=True):
        """The words about one flight, live or at the moment that is played back. None: nothing is known. False: it is gone."""
        past = self.replay.on
        if past != bool(o.get("past")):   # what was known of it belongs to another time
            o["plane"], o["heard"], o["past"] = None, 0, past
        at = self.replay.player.when if past else now
        p = None if past else next((r for r in rows if r and r["hex"] == o["hex"]), None)
        if not p:
            p = self.replay.plane(o["hex"]) if past else next((q for q in [*self.planes, *(self.feed.heard if self.source in ("receiver", "demo") else [])] if q["hex"] == o["hex"]), None)
            if p:
                p, loc = {"signal": None, "messages": None, "more": {}, **p}, self.cfg["location"]
                if p["lat"] is None or loc["lat"] is None:   # heard, but it has not said where it is. A route can't be checked then
                    p["distance"], p["bearing"] = None, None
                    p = self.lookup.identify(p)
                    p["route"], p["route_state"] = self.lookup.settled.get((p["hex"], p["callsign"])), "unknown"
                else:
                    p["distance"], p["bearing"] = distance_nm(loc["lat"], loc["lon"], p["lat"], p["lon"]) / NM_PER_MI, bearing(loc["lat"], loc["lon"], p["lat"], p["lon"])
                    p = self.lookup.describe(p)
                p = self.airports.tell(self.pictures.describe(p), self.mine)
                p["new"] = self.logbook.is_new_type(p["hex"])
                if past:
                    p["journey"] = None
                else:
                    self.journeys.tell(p, now)
        web, was = False, o.get("web")
        if not p and not past and self.view_now(now) == "airport":   # only the airport view looks beyond the radio
            p = self.field.online_now(now).get(o["hex"])
            if p:
                loc, web = self.cfg["location"], True
                p = {**p, "signal": None, "messages": None}   # somebody else's receiver measured those
                p["distance"], p["bearing"] = distance_nm(loc["lat"], loc["lon"], p["lat"], p["lon"]) / NM_PER_MI, bearing(loc["lat"], loc["lon"], p["lat"], p["lon"])
                p = self.airports.tell(self.pictures.describe(self.lookup.describe(p)), self.mine)
                p["expect"] = next((t.get("expect") for t in (self.state.get("field") or {}).get("departures", ()) if t["hex"] == p["hex"]), None)
        elif not p and was:   # it was never heard here, so the other views know nothing about it
            return False
        o["web"] = web or not p and was
        if p:
            o["plane"], o["heard"] = dict(p), at
        if not o["plane"] and past:   # not heard at that moment, but perhaps a little earlier or later
            about = self.tracks._about(o["hex"], at)
            return {**self.nobody(o["hex"], about), "past": True}
        if not o["plane"]:   # not heard now: the logbook may know it
            self.logbook.flush()
            p = self.logbook.remembered(o["hex"])
            if not p:
                return None
            o["plane"], o["heard"] = self.airports.tell(p, self.mine) | {"new": self.logbook.is_new_type(p["hex"])}, p["last_seen"]
        p = {**o["plane"], "lost_s": max(0, at - o["heard"]), "turned": look.other_units(self.look, now)}
        key = None if p.get("remembered") or past or not keyed else self.admin.saved.get("aeroapi_key")   # a filed plan would be of a later flight, and would use up a lookup
        photo = self.details.photo(p["hex"])[1]
        answered, filed = self.details.plan(p.get("callsign") or p.get("registration"), key)
        if self.logbook:
            self.logbook.flush()
        return detail.sheet(p, self.look, at, self.logbook.one(p["hex"]), filed, answered, self.details.problem if key else None, bool(key), photo) | {
            "photo_bytes": photo and photo[0], "alert": p.get("alert"), "web": ("Invented flight, not heard here" if self.field.source == "demo" else f"Position online from {self.field.source or 'the internet'}, not heard here by radio") if o["web"] else None, "follow": self.ways(p) if not past and not p.get("remembered") else None, "recorded": bool(self.logbook.one(p["hex"])), "replay": bool(self.tracks.flight(p["hex"])), "past": past}

    @staticmethod
    def nobody(hexid, about):
        """The sheet of an aircraft that was not heard at the moment on show."""
        return {"hex": hexid, "title": about.get("callsign") or about.get("registration") or hexid, "airline": None, "type": None, "registration": about.get("registration"), "kind": about.get("kind"), "new": False,
                "picture": about.get("picture"), "shape": "jet", "right": True, "photo": False, "photographer": None, "photo_page": None, "lost": "Not heard at this moment", "live": [[k, "–"] for k in ("Distance", "Altitude", "Speed", "Heading")], "air": [], "ends": None,
                "sections": [], "photo_bytes": None, "alert": None, "web": None, "follow": None, "recorded": False, "replay": False}

    def ways(self, p):
        """Where the phone can offer to follow this flight to."""
        r, at = p.get("route"), p.get("airport")
        ends = r and (r["origin"]["code"], r["destination"]["code"]) or (at and at["way"] == "from" and at["code"], at and at["way"] == "to" and at["code"])
        ours = [next((a["code"] for a in self.mine if a["state"] == "found" and end and end in (a["code"], a.get("iata"), a.get("icao"))), None) for end in ends]
        return {"here": self.view_now(time.time()) == "airport", "airport": ours[1], "away": None if ours[1] or not self.placed(p["hex"]) else ours[0]}

    def wants_weather(self):
        """The weather file is only fetched for a style that shows it, and never for invented flights."""
        chosen = self.look
        return chosen["style"] != "classic" and chosen["weather"] == "on" and self.cfg["data"]["source"] != "demo"

    def note_all(self, rows, now, status):
        """Puts everything heard, near or far, in the logbook. Shown flights bring their route along."""
        if status != "ok" or self.source not in ("receiver", "demo"):
            return
        shown, loc = {r["hex"]: r for r in rows if r}, self.cfg["location"]
        planes = []
        for p in self.feed.heard:
            if p["hex"] in shown:
                p = shown[p["hex"]]
            else:
                p = self.pictures.describe(self.lookup.identify(dict(p)))
                if p["lat"] is not None:
                    route = self.lookup.settled.get((p["hex"], p["callsign"]))   # known from when it was listed. Nothing is asked for here
                    p["homebound"], p["outbound"] = self.homeward(route)
                    p["distance"] = distance_nm(loc["lat"], loc["lon"], p["lat"], p["lon"]) / NM_PER_MI
            planes.append({**p, "type_name": p["type_name"] if p["type"] else None, "picture": p["picture"] if p["type"] else None})
        self.scope.named(planes)
        self.tracks.named(planes)
        self.logbook.see(planes, now)
        if self.airframes and self.airframes.fresh:
            self.airframes.fresh = False
            self.logbook.correct(self.renamed)

    def renamed(self, hexid, was):
        """What an aircraft in the logbook should say about its type, if the aircraft database knows better."""
        p = {"hex": hexid, "type": was, "callsign": None, "registration": None, "category": None}
        a = self.airframes.get(hexid)
        if not a:
            return None
        kind = "military" if a["military"] else "police" if a["police"] else None
        new = {k: v for k, v in (("year", a["year"]), ("kind", kind)) if v}
        best = self.airframes.best(was, p)
        if best and best != was:
            p.update(type=best, registration=a["registration"], model=a["model"] if best == a["type"] else None,
                     built=self.airframes.kind(best)[1], kind=kind)
            named = self.pictures.describe(p)
            new.update({k: named[k] for k in ("type", "type_name", "picture", "shape")})
        return new or None

    def show_logbook(self, wanted):
        """What the main screen shows: None for live flights, or part of the logbook."""
        if isinstance(self.follow, Attend):   # somebody would rather look at something else
            self.follow = self.before = None
        self.view = wanted and {"view": wanted.get("view") if wanted.get("view") in ("types", "countries") else "aircraft", "words": str(wanted.get("words") or "")[:40],
                                "sort": str(wanted.get("sort") or "recent"), "use": str(wanted.get("use") or ""), "only_new": bool(wanted.get("only_new")),
                                "offset": max(0, int(wanted.get("offset") or 0)), "id": str(wanted.get("id") or "")[:8] or None,
                                "until": time.time() + LOGBOOK_S}

    def logbook_page(self):
        """The page on the main screen, or None. It goes back to live flights by itself."""
        v = self.view
        if v and time.time() > v["until"]:
            v = self.view = None
        return v and pages.page(self.logbook, v, LOGBOOK_ROWS)

    def counts(self, now):
        """The numbers along the bottom: [name, now, in the last 24 hours]. All of it is what the board's own radio heard."""
        a = self.mine[0] if self.mine else None
        home = tuple(c for c in (a["code"], a.get("iata"), a.get("icao")) if c) if a else ()
        city = a and a.get("city")
        live = self.logbook.tally(home, city, {p["hex"] for p in self.feed.heard} if self.state["status"] == "ok" else ())
        if self.tallied[1] != home or not 0 <= now - self.tallied[0] < 20 or any(live[k] > n for k, n in self.tallied[2].items()):
            self.tallied = now, home, self.logbook.tally(home, city, now=now)
        day, pair = self.tallied[2], lambda t: f"{t['commercial']:,} / {t['private']:,}"
        out = [[f"{a['code']} {way}", f"{live[way]:,}", f"{day[way]:,}"] for way in ("arrivals", "departures")] if a else []
        return [*out, ["International", f"{live['international']:,}", f"{day['international']:,}"], ["Commercial / private", pair(live), pair(day)]]

    def panel(self):
        """The totals and QR codes along the bottom of the board."""
        now = time.time()
        if now - self.totals[0] > 2:   # the board asks every second, from the screen and from each browser
            self.totals = now, self.logbook.recent(now)
        new = self.totals[1]["latest_type"]
        if new:
            at = datetime.fromtimestamp(new["at"])
            today = at.date() == datetime.fromtimestamp(now).date()
            new = {"name": new["name"], "when": at.strftime("%I:%M %p").lstrip("0") if today else f"{at:%b} {at.day}"}
        return {"tracking": len(self.feed.heard) if self.state["status"] == "ok" else 0, "new_types": self.totals[1]["new_types"], "counts": self.counts(now),
                "version": self.version, "latest_type": new, "codes": self.admin.links(), "showing": look.codes_now(self.look, now, bool(self.notice))}

    def last_day(self, wanted=False):
        """The last 24 hours for the stats on the main screen, counted again every 20 seconds."""
        if self.state.get("view") != "stats" and not wanted:
            return None
        if not 0 <= time.time() - self.day[0] < 20:
            self.logbook.flush()
            self.day = time.time(), self.logbook.day()
        return self.day[1]

    def shown(self):
        now = time.time()
        return {**self.state, "recorded": self.replay.on, "tray": self.tray, "day": self.last_day(), "logbook": self.logbook_page(), "panel": self.panel(), "bar": self.watch.bar(now), "chosen": self.watch.chosen(now),
                "version": self.version, "screen": self.drawing}

    def recorder(self, day=False, paired=False):
        """The recorder for a page: what is playing, and with day the last 24 hours in slices."""
        now = time.time()
        return {**self.replay.state(now, self.look), "at": now, "paired": paired, "scope": self.replay.on or self.view_now(now) in ("radar", "airspace"), "clock": self.look["clock_hours"], **(self.wants(now) if paired else {}), **({"hours": self.replay.day(now, self.look)} if day else {})}

    def wants(self, now):
        """The view, its range and the followed flight, for the buttons on the live board."""
        reach, f = self.watch.ranges(now), self.follow
        return {"wants": {"view": self.cfg["look"]["view"], "views": self.watch.views(), "range": reach and self.look[reach[0]], "ranges": reach and reach[1], "range_key": reach and reach[0],
                          "follow": f and {"hex": f.hex, "name": f.name}}}

    def tell(self):
        before, self.notice = self.notice, self.admin.notice()
        if self.notice != before and self.notice and self.no_tv:
            log.info(self.notice)

    def run(self):
        hurried = False
        while True:
            for job in (self.step, self.radio.sample, self.tell):
                try:
                    job()
                except Exception:
                    log.exception("update failed; trying again")
            if hurried:
                self.redraw.set()
            hurried = self.wake.wait(1)
            self.wake.clear()


HOME = [ipaddress.ip_network(n) for n in ("127.0.0.0/8", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16")]


TAILNET = ipaddress.ip_network("100.64.0.0/10")   # the numbers Tailscale gives to a person's own devices


def tailscale_number(card="tailscale0"):
    """This Pi's number in its owner's private Tailscale network, or None without one."""
    try:
        import fcntl
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            return socket.inet_ntoa(fcntl.ioctl(s.fileno(), 0x8915, struct.pack("256s", card.encode()))[20:24])   # SIOCGIFADDR
    except (ImportError, OSError):
        return None


def at_home(client, host, here=None):
    """True for a device on the home network that asked for the Pi by its own name or number.

    Also for one that came through the owner's own Tailscale network. Some internet providers use the same
    numbers, so here, the number the device called, must be the one Tailscale gave this Pi.
    The name check stops a website from reading the page through someone's browser.
    """
    client, name = ipaddress.ip_address(client), (host or "").rsplit(":", 1)[0].lower()
    away = client in TAILNET and here is not None and here == tailscale_number()
    if not away and not any(client in n for n in HOME):
        return False
    if away and name == here:
        return True
    try:
        return any(ipaddress.ip_address(name) in n for n in HOME) and not away
    except ValueError:
        return bool(name) and ("." not in name or name.endswith(".ts.net" if away else ".local"))


def set_clock(cfg):
    if cfg.get("clock"):
        os.environ["TZ"] = cfg["clock"]["timezone"]
        time.tzset()


def handler(board):
    made, screens, cards, streams = [], {}, [], []

    def pictures():
        """Draws the board for browsers, or None where Pillow is not installed."""
        if not made:
            try:
                from .direct import Cards, Pictured
                cards.append(Cards(WEB))
                made.append(Pictured(WEB))
                screens.update({"wide": made[0], "tall": Pictured(WEB), "tablet": Pictured(WEB), "phone": Pictured(WEB)})
            except ImportError:
                made.append(None)
        return made[0]

    class Handler(BaseHTTPRequestHandler):
        timeout = 20   # a stalled phone must not hold a connection forever

        def welcome(self):
            return at_home(self.client_address[0], self.headers.get("Host"), self.connection.getsockname()[0])

        def do_GET(self):
            if not self.welcome():
                return self.reply(403, b"Only for the home network", "text/plain", "no-store")
            path = unquote(urlsplit(self.path).path)
            if path in ("/admin", "/admin/"):
                return self.reply(200, (WEB / "admin" / "index.html").read_bytes(), "text/html; charset=utf-8", "no-store")
            if path.startswith("/api/admin/"):
                if not board.admin.paired(self.headers.get("Cookie")):
                    return self.answer(401, {"problem": "Pair this phone first."})
                if path == "/api/admin/photo.jpg":
                    photo = board.details.photo(dict(parse_qsl(urlsplit(self.path).query)).get("hex", "")[:7])[1] if board.open else None
                    return self.reply(200, photo[0], "image/jpeg", "max-age=3600") if photo else self.answer(404, {"problem": "No photo."})
                found = board.admin.get(path[len("/api/admin/"):], dict(parse_qsl(urlsplit(self.path).query)))
                return self.answer(404 if found is None else 200, found or {})
            if path == "/api/board":
                shown = {k: v for k, v in board.shown().items() if k not in ("soon", "radar", "day", "tray", "field", "bar", "chosen")}
                near = board.state.get("field") if shown["view"] == "airport" else None
                shown["airport_online"], shown["airport_radio"] = near and near["source"], bool(near and near["heard"])
                shown["picture"] = (shown["view"] != "list" or shown["look"]["style"] != "classic" or len(shown["rows"]) > look.ROOMY) and pictures() is not None
                if shown["picture"] and shown["look"]["style"] != "classic" and shown["view"] == "list":
                    shown = cards[0].dress(shown)
                if board.no_tv and ipaddress.ip_address(self.client_address[0]).is_loopback:
                    shown["notice"] = board.notice   # this computer's own screen stands in for the display; phones never get the code
                return self.reply(200, json.dumps(shown).encode(), "application/json", "no-store")
            if path == "/api/live":
                return self.stream()
            if path in ("/api/dvr", "/api/flight", "/api/photo.jpg"):   # anyone at home may look. Only a paired phone can steer
                ask, paired = dict(parse_qsl(urlsplit(self.path).query)), board.admin.paired(self.headers.get("Cookie"))
                if path == "/api/dvr":
                    return self.answer(200, board.recorder(ask.get("day") == "1", paired))
                hexid = ask.get("hex", "").upper()[:7]
                if path == "/api/flight":
                    sheet = board.tell_of(hexid, paired)
                    return self.answer(200, {"flight": {k: v for k, v in sheet.items() if k != "photo_bytes"}}) if sheet else self.answer(404, {"problem": "Nothing is known about that aircraft."})
                photo = board.details.photo(hexid)[1] if hexid in board.asked else None
                return self.reply(200, photo[0], "image/jpeg", "max-age=3600") if photo else self.answer(404, {"problem": "No photo."})
            if path == "/card.jpg":
                try:
                    art = pictures() and cards[0].get(board.shown(), dict(parse_qsl(urlsplit(self.path).query)).get("key"))
                except Exception as e:
                    log.warning("no card for the phone: %s", e)
                    art = None
                return self.reply(200, art, "image/jpeg", "max-age=3600") if art else self.reply(404, b"Not found", "text/plain", "no-store")
            if path == "/screen.jpg":
                pictures()
                try:
                    shape = next((s for s in ("tall", "tablet", "phone") if s in urlsplit(self.path).query), "wide")
                    made, beam, lively = screens[shape].get(board.shown(), shape)
                    return self.reply(200, made, "image/jpeg", "no-store", {"X-Beam": json.dumps(beam), "X-Live": json.dumps(lively)})
                except Exception as e:
                    log.warning("no picture for the browser: %s", e)
                    return self.reply(404, b"Not found", "text/plain", "no-store")
            if path == "/sign.png":
                art = pictures() and cards[0].sign(dict(parse_qsl(urlsplit(self.path).query)))
                return self.reply(200, art, "image/png", "max-age=86400") if art else self.reply(404, b"Not found", "text/plain", "no-store")
            if path in ("/qr/admin.svg", "/qr/live.svg"):
                links = board.admin.links()
                return self.reply(200, qr.svg(links[path[4:-4]], soft=True).encode(), "image/svg+xml", "no-store") if links else self.reply(404, b"Not found", "text/plain", "no-store")
            target = (WEB / (path.lstrip("/") or "index.html")).resolve()
            if not target.is_relative_to(WEB) or not target.is_file():
                return self.reply(404, b"Not found", "text/plain", "no-store")
            kind = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
            keep = "max-age=86400" if target.parent != WEB else "no-cache"
            self.reply(200, target.read_bytes(), kind, keep)

        def stream(self):
            """Tells a page at once when something comes in, for as long as it stays open."""
            if len(streams) >= STREAMS:
                return self.reply(503, b"Too many pages are open", "text/plain", "no-store")
            streams.append(self)
            try:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers()
                self.close_connection, then = True, time.time()
                while True:
                    found = board.pulses.wait(then, 10) if board.look["radio_signs"] == "on" else time.sleep(5) or {}
                    then = max(found.values(), default=then)
                    self.wfile.write(f"data: {json.dumps(list(found))}\n\n".encode())
                    self.wfile.flush()
                    time.sleep(.1)
            except OSError:   # the page was closed
                pass
            finally:
                streams.remove(self)

        def do_POST(self):
            if not self.welcome() or not same_site(self.headers):
                return self.answer(403, {"problem": "Only this page can make changes."})
            path = urlsplit(self.path).path
            try:
                size = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(size)) if 0 < size <= 4096 else {}
            except ValueError:
                body = None
            if not path.startswith("/api/admin/") or not isinstance(body, dict):
                return self.answer(400, {"problem": "Unknown request."})
            code, found, token = board.admin.post(path[len("/api/admin/"):], body, board.admin.paired(self.headers.get("Cookie")))
            self.answer(code, found, token)

        def answer(self, code, found, token=None):
            more = {"Set-Cookie": f"board={token}; Path=/; Max-Age={365 * 86400}; HttpOnly; SameSite=Strict"} if token else {}
            self.reply(code, json.dumps(found).encode(), "application/json", "no-store", more)

        def reply(self, code, body, kind, cache, more=None):
            self.send_response(code)
            for name, value in {"X-Frame-Options": "DENY", "X-Content-Type-Options": "nosniff", **(more or {})}.items():
                self.send_header(name, value)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", cache)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            pass
    return Handler


def main():
    ap = argparse.ArgumentParser(prog="board")
    ap.add_argument("--config", default=ROOT / "config.toml")
    ap.add_argument("--demo", action="store_true", help="show invented flights")
    ap.add_argument("--screen", action="store_true", help="draw straight to HDMI, with no desktop or browser")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    mimetypes.add_type("image/webp", ".webp")
    mimetypes.add_type("font/woff2", ".woff2")
    cfg = load_config(args.config)
    if args.demo:
        cfg["data"]["source"] = "demo"
    if cfg["data"]["source"] == "demo" and cfg["location"]["lat"] is None:
        cfg["location"].update(lat=33.6407, lon=-84.4277)   # invented flights need a place, so a big airport
    if cfg["data"]["source"] == "demo" and not cfg.get("airports", {}).get("watch"):
        cfg["airports"] = {"watch": "ATL"}
    set_clock(cfg)
    live = {} if cfg["data"]["source"] == "demo" else {"logbook": LOGBOOK, "frames": Airframes(LOGBOOK.parent / "airframes.sqlite")}
    board = Board(cfg, ROOT / "cache.sqlite", config_path=args.config, **live)
    board.pulses.start(cfg["data"]["source"] == "demo")
    threading.Thread(target=board.run, daemon=True).start()
    board.no_tv = not args.screen
    host, port = cfg["server"]["host"], cfg["server"]["port"]
    log.info("open http://%s:%s", "127.0.0.1" if host == "0.0.0.0" else host, port)
    server = ThreadingHTTPServer((host, port), handler(board))
    try:
        if args.screen:
            remote.Remote(board.watch.press).start()
            threading.Thread(target=server.serve_forever, daemon=True).start()
            while True:   # the web page must keep working when the screen can't be drawn
                try:
                    from . import direct   # needs Pillow, so it is only loaded when asked for
                    direct.run(board, WEB)
                except (Exception, SystemExit) as e:
                    board.drawing = False
                    log.warning("the screen is not ready: %s", e)
                    time.sleep(10)
        else:
            server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
