"""Where aircraft positions come from: your receiver, online networks, a service with your own key, or the demo."""
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

from . import fr24
from .aircraft import parse
from .area import area
from .geo import NM_PER_MI

USER_AGENT = "home-flight-board/1.0 (personal, non-commercial display)"
ONLINE = [
    ("adsb.lol", "https://api.adsb.lol/v2/point/{lat:.4f}/{lon:.4f}/{nm}"),
    ("adsb.fi", "https://opendata.adsb.fi/api/v3/lat/{lat:.4f}/lon/{lon:.4f}/dist/{nm}"),
]
ONLINE_EVERY_S = 5
STALE_S = 30
KEYED = {"flightradar24": fr24.FlightRadar24}   # services that need the owner's key. Each has its settings in a section of the same name
SOURCES = ("auto", "receiver", "online", "demo", *KEYED)
LAST = {}   # where -> (when, the receiver's last answer), so that the radio page need not ask again


class NotFound(Exception):
    """The service answered, and it does not have this item."""


def get_json(url, timeout=8):
    return json.loads(get_text(url, timeout))


def get_text(url, timeout=8):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json, text/csv, text/plain, */*"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read(8_000_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise NotFound(url) from e
        raise


def read_receiver(where):
    payload = get_json(where, 3) if where.startswith("http") else json.loads(Path(where).read_text())
    LAST[where] = time.time(), payload
    age = time.time() - float(payload.get("now", 0))
    if age > STALE_S:
        raise RuntimeError(f"the receiver's data is {age:.0f} seconds old")
    return parse(payload, unplaced=True)


def read_online(lat, lon, radius_mi):
    nm = max(1, min(250, round(radius_mi * NM_PER_MI + 1)))
    errors = []
    for name, url in ONLINE:
        try:
            return name, parse(get_json(url.format(lat=lat, lon=lon, nm=nm)))
        except Exception as e:  # any failure here means: try the next network
            errors.append(f"{name}: {e}")
    raise RuntimeError("; ".join(errors))


class Feed:
    """fetch() returns (source name, aircraft with a position) or raises with a readable reason.

    heard holds every aircraft from the last answer, for the logbook.
    """

    def __init__(self, cfg, folder=None):
        """folder: where a service with a key remembers what it has used up."""
        self.cfg = cfg
        self.mode = cfg["data"]["source"]
        self.keyed = KEYED[self.mode](cfg[self.mode], cfg["board"], folder and Path(folder) / f"{self.mode}.json") if self.mode in KEYED else None
        self._online_at, self._online, self._error = 0.0, None, None
        self.receiver_error, self.heard = None, []
        from .receivers import Finder
        self.finder = Finder()

    def receiver(self):
        """The file or web address to read: the board's own radio, or a receiver that somebody already had."""
        feeder = self.cfg["data"].get("feeder")
        return self.finder(feeder) if feeder else self.cfg["data"]["receiver"]

    def fetch(self):
        source, self.heard = self._fetch()
        return source, [p for p in self.heard if p["lat"] is not None]

    def _fetch(self):
        if self.mode == "demo":
            from . import demo
            return "demo", parse(demo.payload(self.cfg["location"], time.time()))
        if self.keyed:
            return self.keyed.fetch(*area(self.cfg, otherwise=0))   # every flight costs money there, so no more than is overhead unless the owner wants it
        if self.mode in ("auto", "receiver"):
            try:
                planes = read_receiver(self.receiver())
                self.receiver_error = None
                return "receiver", planes
            except Exception as e:
                self.finder.lost(self.cfg["data"].get("feeder"))
                self.receiver_error = str(e)
                if self.mode == "receiver":
                    raise
        if time.time() - self._online_at >= ONLINE_EVERY_S:
            self._online_at = time.time()
            try:
                self._online = read_online(*area(self.cfg))
                self._error = None
            except Exception as e:
                self._error = e
        if self._error:
            raise self._error
        return self._online
