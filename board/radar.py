"""Where every aircraft is around the house, for the radar view. Uses only what the aircraft send. Needs no Pillow."""
import math
from collections import deque

from .geo import NM_PER_MI, bearing, distance_nm

RANGES = (5, 10, 15, 25, 35, 50, 75, 100, 150, 200, 250)
STRAYS = 5            # automatic range may leave one aircraft in this many outside; they are drawn on the edge
PER_MI = {"mi": 1, "km": 1.609344, "nm": NM_PER_MI}
TURN_S = 8            # one turn of the beam
SKY_FT = 40000        # the top of the 3D airspace
KEEP_S, MOST = 30, 25 # an aircraft stays this long after it was last heard; at most this many are drawn, nearest first
TRAIL_S, TRAIL = 6, 24
SHRINK_S = 45         # automatic range waits this long before it moves in, so it doesn't jump back and forth


class Radar:
    def __init__(self, loc, rules=None):
        self.loc, self.seen, self.places, self.placed, self.mine = loc, {}, {}, 0, {}
        self.rules = rules or {}   # keep_s and flights, from [radar]
        self.reach, self.fits = None, 0
        self.must = None   # one aircraft that is drawn even when many others are nearer

    def spot(self, lat, lon):
        """(miles away, bearing) of a place."""
        return distance_nm(self.loc["lat"], self.loc["lon"], lat, lon) / NM_PER_MI, bearing(self.loc["lat"], self.loc["lon"], lat, lon)

    def note(self, planes, now):
        self.placed = 0
        for p in planes:
            if p["ground"]:
                self.seen.pop(p["hex"], None)
                continue
            if p["lat"] is None:   # heard, but not where: it waits at its last place
                if p["hex"] in self.seen:
                    self.seen[p["hex"]]["seen"] = now
                    self.placed += 1
                continue
            self.placed += 1
            away, at = self.spot(p["lat"], p["lon"])
            t = self.seen.setdefault(p["hex"], {"trail": deque(maxlen=TRAIL), "marked": 0})
            t.update(hex=p["hex"], name=p["callsign"] or p["registration"] or p["hex"], distance=away, bearing=at, altitude=p["altitude"], rate=p["rate"],
                     speed=p["speed"], track=p["track"], type=p["type"], seen=now, alert=p.get("alert"))
            if now - t["marked"] >= TRAIL_S:
                t["trail"].append((round(away, 2), round(at, 1), p["altitude"] or 0))
                t["marked"] = now
        for key in [k for k, t in self.seen.items() if now - t["seen"] > self.rules.get("keep_s", KEEP_S)]:
            del self.seen[key]

    def named(self, rows):
        """Takes the kind of flight, a better type, its picture and nearby airports from flights that were looked up."""
        for p in rows:
            if p and p["hex"] in self.seen:
                self.seen[p["hex"]].update(kind=p.get("kind"), type=p.get("type"), picture=p.get("picture"), **{k: p[k] for k in ("homebound", "outbound") if k in p})
            for end in ((p or {}).get("route") or {}).values():
                away, at = self.spot(end["lat"], end["lon"])
                if away <= RANGES[-1]:
                    self.places[end["code"]] = {"code": end["code"], "distance": away, "bearing": at}

    def home(self, airports):
        """The owner's own airports are always on the scope, and stand out."""
        self.mine = {}
        for a in airports:
            away, at = self.spot(a["lat"], a["lon"])
            if away <= RANGES[-1]:
                self.mine[a["code"]] = {"code": a["code"], "distance": away, "bearing": at, "home": True}
                for other in (a.get("iata"), a.get("icao")):   # the same place under another code
                    if other != a["code"]:
                        self.places.pop(other, None)

    def nearest(self):
        most, near, one = self.rules.get("flights", MOST), sorted(self.seen.values(), key=lambda t: t["distance"]), self.seen.get(self.must)
        return near[:most] if not one or one in near[:most] else near[:most - 1] + [one]

    def range(self, look, now):
        """The distance at the edge of the scope, in the unit people chose."""
        if look["radar_range"] != "auto":
            return int(look["radar_range"])
        if self.loc.get("area_mi"):   # the owner has said how much to show, so it stays as it is
            return max(1, round(self.loc["area_mi"] * PER_MI[look["distance_unit"]]))
        away = [t["distance"] for t in self.nearest()]   # one far aircraft must not squeeze all the others together
        far = (away[-1 - len(away) // STRAYS] if away else 20) * PER_MI[look["distance_unit"]]
        want = next((r for r in RANGES if r >= far), RANGES[-1])
        if self.reach is None or want >= self.reach:
            self.reach, self.fits = want, now
        elif now - self.fits > SHRINK_S:
            self.reach = want
        return self.reach

    def report(self, look, heard, now):
        targets = [{k: v for k, v in t.items() if k not in ("marked", "seen", "trail")} | {"trail": list(t["trail"])} for t in self.nearest()]
        reach = self.range(look, now)
        for t in targets:
            t["edge"] = look["radar_range"] == "auto" and not self.loc.get("area_mi") and t["distance"] * PER_MI[look["distance_unit"]] > reach
        return {"middle": (self.loc["lat"], self.loc["lon"]), "targets": targets, "places": list({**self.places, **self.mine}.values()), "range": reach, "unplaced": max(0, heard - self.placed), "more": len(self.seen) - len(targets)}


def beam(now):
    """Which way the beam points, in degrees."""
    return now % TURN_S / TURN_S * 360


def where(distance, at, scale):
    """Dots right of and below the middle of the scope."""
    a = math.radians(at)
    return distance * scale * math.sin(a), -distance * scale * math.cos(a)
