"""The area on the map: a location, how far around it, and what each part of the board makes of them. The places are invented."""
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from board import feeds, look
from board.__main__ import Board, check_setting, load_config
from board.area import area

NOWHERE = "/nonexistent"
PLACE = "[location]\nlat = 10.0\nlon = 20.0\n"


def craft(hexid, lat, lon):
    return {"hex": hexid, "callsign": hexid, "registration": None, "lat": lat, "lon": lon, "altitude": 9000, "rate": 0, "speed": 300, "track": 90, "type": "B738", "ground": False}


class TheArea(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)

    def load(self, toml="", card=""):
        (self.dir / "config.toml").write_text(toml)
        (self.dir / "card.txt").write_text(card)
        return load_config(self.dir / "config.toml", self.dir / "card.txt", self.dir / "admin.json")

    def board(self, toml=PLACE):
        b = Board(self.load(toml), ":memory:", NOWHERE, self.dir / "config.toml", self.dir / "card.txt", self.dir / "admin.json")
        b.lookup.online = False
        return b

    def test_it_comes_from_the_card_or_from_config_toml(self):
        want = {"lat": 10.0, "lon": 20.0, "area_mi": 40}
        for cfg in (self.load(PLACE + "area_mi = 40"), self.load(card="latitude = 10\nlongitude = 20\narea_miles = 40")):
            self.assertEqual((cfg["location"], cfg["problem"]), (want, None))

    def test_without_one_nothing_changes(self):
        cfg = self.load(PLACE)
        self.assertEqual(cfg["location"], {"lat": 10.0, "lon": 20.0})
        self.assertEqual(area(cfg), (10.0, 20.0, 60))
        self.assertAlmostEqual(area(cfg, otherwise=0).miles, 14.4)   # a source that charges for each flight
        cfg["look"]["show"] = "overhead"
        self.assertAlmostEqual(area(cfg).miles, 14.4)   # 12 miles and a little more

    def test_bad_values_are_explained(self):
        for value in ("4", "251", "nan", "12.5", "wide", "-20"):
            self.assertIn("area_miles", check_setting("area_miles", value)[1])
            self.assertIn("area_miles", self.load(card=f"latitude = 1\nlongitude = 1\narea_miles = {value}")["problem"])
        self.assertEqual([check_setting("area_miles", v) for v in ("5", "250", "Auto")], [(5, None), (250, None), ("auto", None)])

    def test_a_bad_place_in_config_toml_is_explained_and_never_used(self):
        for toml, hint in (("lat = 95.0\nlon = 20.0", "latitude"), ("lat = 10.0\nlon = 181", "longitude"), ("lat = 10.0", "Both"), ("lat = nan\nlon = 20.0", "latitude"),
                           ('lat = "home"\nlon = 20.0', "latitude"), ("lat = 10.0\nlon = 20.0\narea_mi = 900", "area_miles")):
            b = self.board("[location]\n" + toml)
            b.step()
            self.assertIn(hint, b.cfg["problem"])
            self.assertEqual((b.state["status"], b.cfg["location"]), ("settings", {"lat": None, "lon": None}))

    def test_an_online_source_asks_for_the_area_as_it_is_now(self):
        cfg = self.load(PLACE + 'area_mi = 40\n[data]\nsource = "online"')
        feed = feeds.Feed(cfg)
        with mock.patch.object(feeds, "read_online", return_value=("x", [])) as online:
            feed.fetch()
            feed.cfg, feed._online_at = self.load(PLACE + "area_mi = 8"), 0
            feed.fetch()
        self.assertEqual([c.args for c in online.call_args_list], [(10.0, 20.0, 40), (10.0, 20.0, 8)])
        cfg["location"]["area_mi"], cfg["look"]["show"] = 8, "overhead"
        self.assertAlmostEqual(area(cfg).miles, 14.4)   # enough for the list too

    def shows(self, b):
        r = b.scope.report(b.look, 0, time.time())
        return r["middle"], r["range"]

    def test_other_coordinates_and_another_size_change_what_the_map_shows(self):
        b = self.board()
        self.assertIsNone(b.admin.change({"latitude": "-30", "longitude": "40.5", "area_miles": "40"}))
        self.assertEqual(self.shows(b), ((-30.0, 40.5), 40))
        self.assertIsNone(b.admin.change({"latitude": "50", "longitude": "-5", "area_miles": "75"}))
        self.assertEqual(self.shows(b), ((50.0, -5.0), 75))

    def test_another_size_keeps_the_flights_and_reaches_the_recorder(self):
        b = self.board()
        b.scope.note([craft("AAA111", 10.1, 20), craft("BBB222", 11, 20)], time.time())   # 7 and 69 miles away
        b.radio.reach = {"N": 90}
        self.assertIsNone(b.admin.change({"area_miles": "20"}))
        r = b.scope.report(b.look, 2, time.time())
        self.assertEqual((r["range"], [t["edge"] for t in r["targets"]]), (20, [False, False]))
        self.assertEqual((b.radio.reach, b.replay.radar.range(b.look, 0)), ({"N": 90}, 20))

    def test_the_remote_still_zooms_until_another_size_is_saved(self):
        b = self.board(PLACE + "area_mi = 40")
        b.admin.change({"radar_range": "100"})
        self.assertEqual(self.shows(b)[1], 100)
        b.admin.change({"latitude": "11", "longitude": "20", "area_miles": "40"})   # the same size
        self.assertEqual(self.shows(b)[1], 100)
        b.admin.change({"area_miles": "50"})
        self.assertEqual(self.shows(b)[1], 50)
        self.assertEqual(b.admin.settings()["area_miles"], 50)
        b.admin.change({"area_miles": "auto"})
        self.assertIsNone(b.admin.settings()["area_miles"])
        self.assertEqual(self.shows(b)[1], 25)   # fitted to the traffic again

    def test_it_is_converted_to_the_unit_of_the_display(self):
        b = self.board(PLACE + "area_mi = 40")
        self.assertEqual([b.scope.range({**b.look, "distance_unit": u}, 0) for u in look.CHOICES["distance_unit"][1]], [{"mi": 40, "km": 64, "nm": 35}[u] for u in look.CHOICES["distance_unit"][1]])


if __name__ == "__main__":
    unittest.main()
