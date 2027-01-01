"""Live flights from the official Flightradar24 API, for a board without a radio. Needs the owner's own paid key.

Every aircraft in every answer costs credits, so this asks seldom, for a small area, for a limited number of
aircraft, and never for more than one day's share of the month.
  python3 -m board.fr24        asks once, and says what the settings in config.toml would cost in a month
"""
import json
import logging
import math
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from .aircraft import number, parse

NAME = "Flightradar24"
URL = "https://fr24api.flightradar24.com/api/live/flight-positions/light"
AGENT = "home-flight-board/1.0 (personal, non-commercial display)"
CREDITS = 6          # for each aircraft in an answer, by the price list of January 2027. The full answer costs 8, and adds only what the board looks up itself
EMPTY = 1            # counted for an answer without aircraft
LIMITS = {"poll_seconds": (10, 86400), "max_flights": (1, 1500), "monthly_credits": (200, 100_000_000)}
WAIT_S = {401: 900, 402: 3600, 403: 900, 429: 60}   # how long to leave the service alone after such an answer
MI_PER_DEGREE = 69.05
log = logging.getLogger("board.fr24")


class Problem(Exception):
    """Something the owner can read on the display. Never holds the key."""


def check(settings):
    """What is wrong with the [flightradar24] settings, or None."""
    for name, (low, high) in LIMITS.items():
        value = settings.get(name)
        if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
            return f"[flightradar24] {name} must be a whole number from {low} to {high}"
    return None if isinstance(settings.get("key", ""), str) else "[flightradar24] key must be text in quotes"


def find_key(settings):
    return (os.environ.get("FR24_API_TOKEN") or settings.get("key") or "").strip()


def bounds(lat, lon, miles):
    """The box around a circle, as north,south,west,east."""
    up = miles / MI_PER_DEGREE
    wide = min(180, up / max(.01, math.cos(math.radians(lat))))
    around = lambda x: (x + 180) % 360 - 180
    west, east = (-180, 180) if wide >= 180 else (around(lon - wide), around(lon + wide))
    return f"{min(90, lat + up):.3f},{max(-90, lat - up):.3f},{west:.3f},{east:.3f}"


def records(payload):
    """The aircraft of an answer in the words that parse() knows. Those without an ID of their own are left out."""
    found = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(found, list):
        raise Problem("Flightradar24 sent an answer that can't be read.")
    out = []
    for r in found:
        if not isinstance(r, dict):
            continue
        out.append({"hex": r.get("hex"), "flight": r.get("callsign"), "lat": r.get("lat"), "lon": r.get("lon"), "alt_baro": "ground" if r.get("alt") == 0 else r.get("alt"),
                    "gs": r.get("gspeed"), "track": r.get("track"), "baro_rate": r.get("vspeed"), "squawk": r.get("squawk"), "t": r.get("type"), "r": r.get("reg")})
    return out


def month(every_s, flights):
    """Credits for 30 days around the clock, with this many aircraft in each answer on average."""
    return round(30 * 86400 / every_s * max(EMPTY, flights * CREDITS))


class SameHost(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_):
        return None   # the key must not travel to another address


def ask(key, query, timeout=8):
    """(answer, credits it cost or None). Raises urllib's errors."""
    request = urllib.request.Request(URL + "?" + urllib.parse.urlencode(query, safe=","), headers={
        "Authorization": "Bearer " + key, "Accept-Version": "v1", "Accept": "application/json", "User-Agent": AGENT})
    with urllib.request.build_opener(SameHost).open(request, timeout=timeout) as r:
        cost = r.headers.get("x-fr24-credits-consumed") or ""
        return json.loads(r.read(8_000_000)), int(cost) if cost.isdigit() else None


class FlightRadar24:
    """fetch() returns (name, aircraft) at every call, and asks the service only when it is time. store: a file that remembers today's credits."""

    def __init__(self, settings, board, store=None):
        self.settings, self.board, self.store = settings, board, store and Path(store)
        self.key, self.every = find_key(settings), settings["poll_seconds"]
        self.share = settings["monthly_credits"] // 31
        self.next, self.at, self.planes, self.problem = 0, 0, None, None
        self.used = {"day": None, "credits": 0}
        try:
            kept = json.loads(self.store.read_text()) if self.store else {}
            if isinstance(kept, dict) and isinstance(kept.get("credits"), int):
                self.used = {"day": kept.get("day"), "credits": kept["credits"]}
        except (OSError, ValueError):
            pass

    def left(self, now):
        today = time.strftime("%Y-%m-%d", time.gmtime(now))
        if self.used["day"] != today:
            self.used = {"day": today, "credits": 0}
        return self.share - self.used["credits"]

    def spend(self, credits):
        self.used["credits"] += credits
        if self.store:
            try:
                new = self.store.with_suffix(".new")
                new.write_text(json.dumps(self.used))
                os.replace(new, self.store)
            except OSError as e:
                log.warning("today's credits could not be kept: %s", e)

    def fetch(self, lat, lon, miles):
        now = time.time()
        if now >= self.next:
            self.next = now + self.every
            try:
                self.planes, self.at, self.problem = self._ask(lat, lon, miles, now), now, None
            except Problem as e:
                self.problem = str(e)
        if self.planes is not None and now - self.at < self.every * 2:   # one missed answer does not empty the board
            return NAME, self.planes
        raise Problem(self.problem or "Flightradar24 has not answered yet.")

    def _ask(self, lat, lon, miles, now):
        if not self.key:
            raise Problem("Add your Flightradar24 API key to config.toml, then restart the board.")
        if not self.key.isascii() or not self.key.isprintable() or " " in self.key:
            raise Problem("The Flightradar24 API key in config.toml has characters that don't belong there.")
        room = min(self.settings["max_flights"], self.left(now) // CREDITS)
        if room < 1:
            raise Problem("Today's share of your Flightradar24 credits is used up. It starts again at midnight UTC.")
        low, high = self.board["min_altitude_ft"], self.board["max_altitude_ft"]   # what the board would hide is not paid for
        try:
            payload, cost = ask(self.key, {"bounds": bounds(lat, lon, miles), "altitude_ranges": f"{low}-{high}", "limit": room})
        except urllib.error.HTTPError as e:
            wait = (e.headers or {}).get("Retry-After") or ""
            self.next = now + max(self.every, WAIT_S.get(e.code, 0), min(86400, int(wait)) if wait.isdigit() else 0)
            raise Problem({400: "Flightradar24 did not understand the question. Check your location and settings.", 401: "Flightradar24 did not accept the API key.",
                           402: "Your Flightradar24 credits are used up.", 403: "Your Flightradar24 key or plan does not allow this.",
                           429: "Flightradar24 asks for fewer questions. Raise poll_seconds."}.get(e.code, f"Flightradar24 answered with error {e.code}.")) from None
        except ValueError:   # an answer came, so it was probably paid for
            self.spend(room * CREDITS)
            raise Problem("Flightradar24 sent an answer that can't be read.") from None
        except Exception as e:
            log.info("no answer: %s", type(e).__name__)
            raise Problem("Flightradar24 is not answering. Check the internet connection.") from None
        found = payload.get("data") if isinstance(payload, dict) else None
        self.spend(cost if cost is not None else max(EMPTY, CREDITS * len(found)) if isinstance(found, list) else room * CREDITS)
        return parse({"aircraft": records(payload)})


def main():
    from .__main__ import ROOT, load_config
    from .area import area
    cfg = load_config(ROOT / "config.toml")
    if cfg["location"]["lat"] is None:
        raise SystemExit("Set your location first.")
    store = ROOT / "logbook" / "flightradar24.json"
    feed = FlightRadar24(cfg["flightradar24"], cfg["board"], store if store.parent.is_dir() else None)
    before = feed.left(time.time())
    try:
        planes = feed.fetch(*area(cfg, otherwise=0))[1]
    except Problem as e:
        raise SystemExit(str(e))
    for p in planes:
        print(p["callsign"] or p["hex"], p["altitude"], "ft", p["speed"], "kn", sep="\t")
    each, often = before - feed.left(time.time()), 86400 / feed.every
    print(f"{len(planes)} aircraft for {each} credits. Asked every {feed.every} s, answers like this one cost about {round(each * often * 30):,} credits in 30 days.")
    if each * often > feed.share:
        print(f"Your setting allows {feed.share:,} credits a day, which lasts about {feed.share / each * feed.every / 3600:.1f} hours of each day.")


if __name__ == "__main__":
    main()
