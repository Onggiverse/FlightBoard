"""Runs the real board inside a web page (Pyodide), with invented flights. Loaded by worker.js.

There are no threads, programs or network there, so those are replaced here; everything that decides, lists and draws is the board's own code.
"""
import gzip
import json
import random
import sqlite3
import struct
import sys
import threading
import time
from concurrent.futures import Future
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def at_once(self):
    """Short jobs of the board run right here. Loops that never end are left out, and step() and beat() do their work."""
    if self._target and self._target.__name__ not in ("_invent", "_work", "run"):
        self._target(*self._args, **self._kwargs)


threading.Thread.start = at_once


def unpack():
    """The map and the airport come as plain numbers. The board reads them from a database and a packed file."""
    web, plain = ROOT / "web", ROOT / "board/atl.json"
    if plain.exists():
        (ROOT / "board/atl.json.gz").write_bytes(gzip.compress(plain.read_bytes(), 1))
        plain.unlink()
    if (web / "map.json").exists():
        db = sqlite3.connect(web / "map.sqlite")
        db.execute("CREATE TABLE pieces (kind INTEGER, west REAL, south REAL, east REAL, north REAL, points BLOB)")
        with open(web / "map.json") as f:   # line by line: the whole would fill a phone's memory
            db.executemany("INSERT INTO pieces VALUES (?,?,?,?,?,?)", ((*r[:5], struct.pack(f"<2i{len(r) - 7}h", *r[5:])) for r in (json.loads(f"[{line.strip('[],' + chr(10))}]") for line in f)))
        db.commit()
        db.close()
        (web / "map.json").unlink()


unpack()

from board import __main__ as main, demo, direct, look  # noqa: E402
from board.geo import distance_nm  # noqa: E402
from board.lookup import leg_rank  # noqa: E402


class Here:
    """In place of the helper program that draws posters."""

    def run(self, job, *args):
        done = Future()
        try:
            done.set_result(job(*args))
        except Exception as e:
            done.set_exception(e)
        return done

    def start(self, *args):
        return self.run(direct.make_still, *args)


for module in [m for n, m in list(sys.modules.items()) if n.startswith("board.") and hasattr(m, "MAKER")]:
    module.MAKER = Here()

direct.Pictured.FRESH_S = .2   # a tap shows at once

# A few more flights than the demo has, farther out, so that the size of the area makes a difference.
# callsign, type, registration, altitude, feet/min, knots, track, miles out, bearing, loop seconds
demo.FLIGHTS = demo.FLIGHTS + [
    ("UAL618", "B39M", "N007DM", 34000, 0, 452, 62, 17.0, 250, 420),
    ("AAL2291", "A321", "N008DM", 31000, 0, 441, 205, 23.0, 40, 480),
    ("JBU1153", "BCS3", "N009DM", 21500, -1500, 388, 255, 28.0, 75, 430),
    ("DAL41", "A339", "N010DM", 24000, 1600, 420, 70, 33.0, 60, 460),
    ("BAW227", "A35K", "G-DEMO", 17500, -1400, 360, 215, 38.0, 35, 440),
    ("UPS1307", "B763", "N012DM", 37000, 0, 468, 118, 47.0, 290, 600),
    ("ASA734", "B739", "N013DM", 35000, 0, 447, 285, 61.0, 15, 700),
]
# code: city, name, lat, lon, feet, country
AIRPORTS = {
    "ATL": ("Atlanta", "Hartsfield Jackson Atlanta", 33.6367, -84.4281, 1026, "us"), "JFK": ("New York", "John F Kennedy", 40.6398, -73.7789, 13, "us"),
    "BOS": ("Boston", "Logan", 42.3643, -71.0052, 20, "us"), "MIA": ("Miami", "Miami", 25.7932, -80.2906, 8, "us"), "ORD": ("Chicago", "O'Hare", 41.9786, -87.9048, 672, "us"),
    "DFW": ("Dallas", "Dallas Fort Worth", 32.8968, -97.038, 607, "us"), "DEN": ("Denver", "Denver", 39.8617, -104.673, 5431, "us"), "PHX": ("Phoenix", "Sky Harbor", 33.4343, -112.012, 1135, "us"),
    "LAX": ("Los Angeles", "Los Angeles", 33.9425, -118.408, 125, "us"), "SFO": ("San Francisco", "San Francisco", 37.619, -122.375, 13, "us"), "SEA": ("Seattle", "Seattle Tacoma", 47.449, -122.309, 433, "us"),
    "MSP": ("Minneapolis", "Minneapolis St Paul", 44.882, -93.2218, 841, "us"), "BNA": ("Nashville", "Nashville", 36.1245, -86.6782, 599, "us"), "MSY": ("New Orleans", "Louis Armstrong", 29.9934, -90.258, 4, "us"),
    "YYZ": ("Toronto", "Toronto Pearson", 43.6772, -79.6306, 569, "ca"), "MEX": ("Mexico City", "Benito Juarez", 19.4363, -99.0721, 7316, "mx"), "GRU": ("Sao Paulo", "Guarulhos", -23.4356, -46.4731, 2459, "br"),
    "LHR": ("London", "Heathrow", 51.4706, -.4619, 83, "gb"), "CDG": ("Paris", "Charles de Gaulle", 49.0128, 2.55, 392, "fr"), "AMS": ("Amsterdam", "Schiphol", 52.3086, 4.7639, -11, "nl"),
    "FRA": ("Frankfurt", "Frankfurt", 50.0333, 8.5706, 364, "de"), "MAD": ("Madrid", "Barajas", 40.4719, -3.5626, 1998, "es"), "FCO": ("Rome", "Fiumicino", 41.8045, 12.2509, 13, "it"),
    "IST": ("Istanbul", "Istanbul", 41.2753, 28.7519, 325, "tr"), "DXB": ("Dubai", "Dubai", 25.2528, 55.3644, 62, "ae"), "JNB": ("Johannesburg", "O R Tambo", -26.1392, 28.246, 5558, "za"),
    "DEL": ("Delhi", "Indira Gandhi", 28.5665, 77.1031, 777, "in"), "SIN": ("Singapore", "Changi", 1.3502, 103.994, 22, "sg"), "HKG": ("Hong Kong", "Hong Kong", 22.3089, 113.915, 28, "hk"),
    "HND": ("Tokyo", "Haneda", 35.5523, 139.78, 35, "jp"), "SYD": ("Sydney", "Kingsford Smith", -33.9461, 151.177, 21, "au"), "AKL": ("Auckland", "Auckland", -37.0081, 174.792, 23, "nz"),
}
SKIES = {"SEA": ("rain", 9, 11), "LHR": ("overcast", 10, 9), "HND": ("clear", 12, 7), "DEN": ("snow", -2, 14), "MIA": ("few", 27, 10), "ORD": ("broken", 3, 15), "ATL": ("few", 14, 6)}
WIDE = "A359", "A339", "A35K", "B763"
NEAR_NM = 52   # an airport this close is the home airport of the place


def places(lat, lon):
    return sorted(((distance_nm(lat, lon, a[2], a[3]), code) for code, a in AIRPORTS.items()))


def settle(board):
    """Gives the invented flights routes that fit the chosen place, and makes the airport there the home airport."""
    loc, cache = board.cfg["location"], board.lookup.cache
    lat, lon = loc["lat"], loc["lon"]
    near, home = places(lat, lon)[0]
    home = home if near <= NEAR_NM else None
    stop = lambda c: {"code": c, "city": AIRPORTS[c][0], "lat": AIRPORTS[c][2], "lon": AIRPORTS[c][3], "country": AIRPORTS[c][5]}
    used = set()
    for cs, kind, _, feet, rate, _, track, *_ in demo.FLIGHTS:
        if cs.startswith("N"):
            continue
        far, plane = 4600 if kind in WIDE else 1900, {"lat": lat, "lon": lon, "rate": rate, "altitude": feet, "track": track}
        ends = [c for c in AIRPORTS if c != home]
        legs = [(a, home) if rate < 0 else (home, a) for a in ends] if home and abs(rate) > 300 else [(a, b) for a in ends for b in ends if a != b]
        fits = []
        for a, b in legs:
            long, rank = distance_nm(*AIRPORTS[a][2:4], *AIRPORTS[b][2:4]), leg_rank(stop(a), stop(b), plane)
            if rank is not None:
                fits.append((max(0, long - far) + rank + 150 * len({a, b} & used), a, b))   # not every flight to the same city
        if fits:
            _, a, b = min(fits)
            used |= {a, b} - {home}
            cache.put("vrs2:" + cs, {"stops": [stop(a), stop(b)], "number": None, "airline": None}, 9e8)
        else:
            cache.put("vrs2:" + cs, None, 9e8)
        cache.put("adsbdb2:" + cs, None, 9e8)
    board.lookup.settled.clear()
    if home:
        city, name, a, b, feet, _ = AIRPORTS[home]
        cache.put("airport:" + home, {"icao": home, "iata": home, "name": name, "city": city, "lat": a, "lon": b, "feet": feet}, 9e8)
    return home


def sky_at(place, now):
    found = place and SKIES.get(place["code"], ("clear", 18, 8))
    return found and {"sky": found[0], "c": found[1], "wind": found[2]}


class Simulator:
    def __init__(self, folder="/tmp/flight-board"):
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        config = folder / "config.toml"
        config.write_text('[location]\nlat = 33.6407\nlon = -84.4277\n[airports]\nwatch = "ATL"\n[data]\nsource = "demo"\n[updates]\nauto = false\n[look]\nqr_codes = "off"\n')
        cfg = main.load_config(config, folder / "none", folder / "admin.json")
        self.board = b = main.Board(cfg, ":memory:", plugin_folder=folder / "plugins", config_path=config, card=folder / "none", phone=folder / "admin.json")
        b.admin.paired = lambda cookie: True   # nobody else can reach this page
        b.admin.links = lambda: None
        b.weather.at = sky_at
        b.pulses.live, self.then = True, time.time()
        self.home = settle(b)
        real = time.time
        for ago in range(150, 0, -5):   # the last minutes, so that there are trails at once
            time.time = lambda: real() - ago
            b.step()
        time.time = real
        b.step()
        made = main.handler(b)

        class Ask(made):
            def __init__(self, path, body):
                self.path, self.client_address, self.headers = path, ("127.0.0.1", 0), {}
                self.body, self.answered = body, None

            def welcome(self):
                return True

            def reply(self, code, body, kind, cache, more=None):
                self.answered = code, kind, json.dumps(more or {}), body
        self.ask = Ask

    def step(self):
        self.board.step()

    def shape(self, wide, tall):
        direct.Pictured.SIZES = {**direct.Pictured.SIZES, "phone": (900, round(900 * max(1.55, min(2.1, tall / max(wide, 1)))))}

    def beat(self):
        """An invented transmission, as Pulses._invent() makes them. Returns the aircraft."""
        known = self.board.pulses.known
        if not known:
            return "[]"
        name = random.choice(sorted(known))
        self.board.pulses.ring({name}, time.time())
        return json.dumps([name])

    def get(self, path):
        one = self.ask(path, None)
        one.do_GET()
        return one.answered

    def post(self, path, text):
        body = json.loads(text)
        code, found, _ = self.board.admin.post(path[len("/api/admin/"):], body, True)
        if code == 200 and "latitude" in body:
            self.home = settle(self.board)
            self.board.admin.change({"airports": self.home or ""})
            if self.home != "ATL" and self.board.cfg["look"]["view"] == "airport":
                self.board.admin.change({"view": "radar"})   # only Atlanta's airport map comes with the board
        if code == 200:
            self.board.step()
        return code, "application/json", "{}", json.dumps(found).encode()

    def about(self):
        cfg = self.board.cfg
        return json.dumps({"look": cfg["look"], "location": cfg["location"], "home": self.home, "choices": {n: [words, list(values.items())] for n, (words, values, _) in look.CHOICES.items()},
                           "palettes": look.PALETTES, "practice": bool(self.board.alarms.practice)})
