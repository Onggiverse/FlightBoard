"""Flightradar24 as the source. Every answer here is made up in the shape of the official documents; nothing is asked online."""
import email.message
import io
import json
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

from board import __main__ as program
from board import feeds, fr24
from board.__main__ import Board

KEY = "0000-test|made-up-key"
ROW = {"fr24_id": "3a1b2c3d", "hex": "A1B2C3", "callsign": "DAL2802", "lat": 33.9, "lon": -84.6, "track": 142, "alt": 11500, "gspeed": 312, "vspeed": -900,
       "squawk": "3421", "timestamp": "2027-01-01T00:00:00Z", "source": "ADSB"}


def config(**more):
    cfg = program.load_config("/nonexistent", "/nonexistent", "/nonexistent")
    cfg["location"] = {"lat": 33.85, "lon": -84.65}
    cfg["data"].update(source="flightradar24", routes=False)
    cfg["flightradar24"].update(key=KEY, **more)
    return cfg


def refusal(code, **headers):
    kept = email.message.Message()
    for name, value in headers.items():
        kept[name.replace("_", "-")] = value
    return urllib.error.HTTPError(fr24.URL, code, "no", kept, io.BytesIO(b"{}"))


@mock.patch.dict("os.environ")
class Source(unittest.TestCase):
    def setUp(self):
        import os
        os.environ.pop("FR24_API_TOKEN", None)
        self.now = 1_800_000_000.0
        for patch in (mock.patch.object(time, "time", lambda: self.now), mock.patch.object(fr24, "ask", side_effect=lambda *a, **k: self.answer())):
            self.addCleanup(patch.stop)
            self.ask = patch.start()
        self.answer = lambda: ({"data": [ROW]}, None)

    def source(self, store=None, **more):
        cfg = config(**more)
        return fr24.FlightRadar24(cfg["flightradar24"], cfg["board"], store)

    def test_an_answer_becomes_an_aircraft_like_any_other(self):
        name, (p,) = feeds.Feed(config()).fetch()
        self.assertEqual(name, "Flightradar24")
        self.assertEqual({k: p[k] for k in ("hex", "callsign", "altitude", "speed", "rate", "track", "ground", "lat", "lon")},
                         {"hex": "A1B2C3", "callsign": "DAL2802", "altitude": 11500, "speed": 312, "rate": -900, "track": 142, "ground": False, "lat": 33.9, "lon": -84.6})
        self.assertEqual(p["more"]["squawk"], "3421")

    def test_the_board_shows_its_flights_and_keeps_them_out_of_the_logbook(self):
        b = Board(config(), ":memory:", "/nonexistent")
        b.lookup.online = False
        b.step()
        self.assertEqual((b.state["status"], b.state["source"], [r["callsign"] for r in b.state["rows"] if r]), ("ok", "Flightradar24", ["DAL2802"]))
        self.assertEqual([t["hex"] for t in b.state["radar"]["targets"]], ["A1B2C3"])
        self.assertEqual(b.logbook.tally((), None)["commercial"], 0)
        self.assertNotIn(KEY, json.dumps(b.shown()))

    def test_asks_only_when_it_is_time(self):
        source = self.source(poll_seconds=60)
        for _ in range(60):
            source.fetch(33.85, -84.65, 12)
            self.now += 1
        self.assertEqual(self.ask.call_count, 1)
        source.fetch(33.85, -84.65, 12)
        self.assertEqual(self.ask.call_count, 2)

    def test_pays_only_for_the_area_and_heights_on_the_board(self):
        cfg = config(max_flights=7)
        feeds.Feed(cfg).fetch()
        query = self.ask.call_args[0][1]
        self.assertEqual((query["altitude_ranges"], query["limit"]), ("500-60000", 7))
        north, south, west, east = map(float, query["bounds"].split(","))
        self.assertAlmostEqual((north - south) * fr24.MI_PER_DEGREE / 2, 14.4, 1)   # overhead, and a little more
        self.assertTrue(south < 33.85 < north and west < -84.65 < east)
        cfg["location"]["area_mi"] = 30
        feeds.Feed(cfg).fetch()
        north, south = map(float, self.ask.call_args[0][1]["bounds"].split(",")[:2])
        self.assertAlmostEqual((north - south) * fr24.MI_PER_DEGREE / 2, 30, 1)

    def test_bounds_at_the_edges_of_the_map(self):
        self.assertEqual(fr24.bounds(0, 179.9, 69.05), "1.000,-1.000,178.900,-179.100")
        self.assertTrue(fr24.bounds(90, 0, 50).startswith("90.000,"))

    def test_stops_at_the_share_of_the_day_and_remembers_it(self):
        with tempfile.TemporaryDirectory() as d:
            store = Path(d) / "flightradar24.json"
            source = self.source(store, monthly_credits=31 * 15)   # enough for two aircraft
            source.fetch(0, 0, 12)
            self.assertEqual(self.ask.call_args[0][1]["limit"], 2)
            self.now += 60
            source.fetch(0, 0, 12)
            self.assertEqual((self.ask.call_args[0][1]["limit"], source.used["credits"]), (1, 12))
            again = self.source(store, monthly_credits=31 * 15)   # after a restart
            with self.assertRaisesRegex(fr24.Problem, "used up"):
                again.fetch(0, 0, 12)
            self.assertEqual(self.ask.call_count, 2)
            self.now += 86400
            again.fetch(0, 0, 12)
            self.assertEqual(self.ask.call_count, 3)

    def test_counts_what_the_service_says_it_cost(self):
        source = self.source()
        self.answer = lambda: ({"data": [ROW]}, 8)
        source.fetch(0, 0, 12)
        self.assertEqual(source.used["credits"], 8)
        self.answer, self.now = lambda: ({"data": []}, None), self.now + 60
        self.assertEqual(source.fetch(0, 0, 12)[1], [])
        self.assertEqual(source.used["credits"], 9)

    def test_one_missed_answer_does_not_empty_the_board(self):
        source = self.source()
        source.fetch(0, 0, 12)
        self.answer, self.now = mock.Mock(side_effect=TimeoutError), self.now + 60
        self.assertEqual(len(source.fetch(0, 0, 12)[1]), 1)
        self.now += 60
        with self.assertRaisesRegex(fr24.Problem, "not answering"):
            source.fetch(0, 0, 12)

    def test_refusals_say_what_to_do_and_wait(self):
        for error, words, wait in ((refusal(401), "API key", 900), (refusal(402), "credits", 3600), (refusal(429, Retry_After="120"), "poll_seconds", 120), (refusal(503), "503", 60)):
            self.answer, source = mock.Mock(side_effect=error), self.source()
            with self.assertRaisesRegex(fr24.Problem, words) as e:
                source.fetch(0, 0, 12)
            self.assertNotIn(KEY, str(e.exception))
            self.assertEqual(source.next, self.now + wait)

    def test_strange_answers_do_no_harm(self):
        self.answer = lambda: ({"data": [None, {}, {**ROW, "hex": None}, {**ROW, "lat": "x"}, {**ROW, "alt": 0}]}, None)
        planes = self.source().fetch(0, 0, 12)[1]
        self.assertEqual([p["ground"] for p in planes], [True])
        for bad in ([], {"data": None}, "no"):
            self.answer = lambda: (bad, None)
            with self.assertRaises(fr24.Problem):
                self.source().fetch(0, 0, 12)

    def test_without_a_key_nothing_is_asked_and_the_display_says_why(self):
        cfg = config()
        cfg["flightradar24"]["key"] = ""
        b = Board(cfg, ":memory:", "/nonexistent")
        b.good_at = 0
        with self.assertLogs("board", "WARNING"):
            b.step()
        self.assertEqual(b.state["status"], "no_data")
        self.assertIn("API key", b.state["problem"])
        self.ask.assert_not_called()

    def test_the_key_may_come_from_the_environment(self):
        with mock.patch.dict("os.environ", FR24_API_TOKEN=" other "):
            self.assertEqual(self.source().key, "other")

    def test_the_receiver_never_asks_it(self):
        for mode in ("receiver", "auto"):
            cfg = config()
            cfg["data"].update(source=mode, receiver="/nonexistent/aircraft.json")
            with mock.patch.object(feeds, "get_json", side_effect=OSError), self.assertRaises(Exception):
                feeds.Feed(cfg).fetch()
        self.ask.assert_not_called()

    def test_settings_are_checked(self):
        good = config()["flightradar24"]
        self.assertIsNone(fr24.check(good))
        for bad in ({"poll_seconds": 1}, {"max_flights": 0}, {"monthly_credits": "many"}, {"poll_seconds": True}, {"key": 5}):
            self.assertIsNotNone(fr24.check({**good, **bad}))

    def test_credits_in_a_month(self):
        self.assertEqual((fr24.month(60, 3), fr24.month(300, 1)), (777_600, 51_840))   # as in README.md
        self.assertEqual(fr24.month(60, 0), 43_200)


class Question(unittest.TestCase):
    def test_the_key_goes_in_a_header_to_the_official_address_only(self):
        answer = mock.MagicMock()
        answer.__enter__.return_value = mock.Mock(headers={"x-fr24-credits-consumed": "6"}, read=lambda n: json.dumps({"data": [ROW]}).encode())
        with mock.patch.object(urllib.request.OpenerDirector, "open", return_value=answer) as opened:
            found = fr24.ask(KEY, {"bounds": "1.000,-1.000,2.000,3.000", "limit": 5})
        request = opened.call_args[0][0]
        self.assertEqual(found, ({"data": [ROW]}, 6))
        self.assertEqual(request.full_url, fr24.URL + "?bounds=1.000,-1.000,2.000,3.000&limit=5")
        self.assertEqual((request.get_header("Authorization"), request.get_header("Accept-version")), ("Bearer " + KEY, "v1"))
        self.assertNotIn(KEY, request.full_url)
        self.assertIsNone(fr24.SameHost().redirect_request(request, None, 302, "", {}, "https://elsewhere.example/"))


if __name__ == "__main__":
    unittest.main()
