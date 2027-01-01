"""Draws the board straight onto the HDMI screen, with no desktop or browser.

Made for small Pis such as the Pi 2. The screen is a set of tiles: one per flight, and the status panel.
Classic rows match web/board.css; the decade styles come from poster.py. What does not change in a tile is kept
as a ready-made image, only the numbers are drawn again, and only changed parts are sent to the screen.
"""
import hashlib
import io
import logging
import math
import mmap
import multiprocessing
import os
import threading
import time
import warnings
from collections import OrderedDict
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageOps

from . import depth, fieldview, landmarks
from . import look as looks
from . import poster, qr, scope, signs, sweep, tape
from .pen import flag, load
from .scenery import SHIFTS, shifted

log = logging.getLogger("board.screen")

WHITE, HAZE, BEACON, NIGHT = (255, 255, 255), (213, 228, 245), (255, 211, 77), (6, 24, 51)
POINTS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
QUICK = [True]   # emptied when this version of Pillow can't make 16-bit colors by itself
AWAY = {"mi": "miles away", "km": "km away", "nm": "naut. miles away"}
KEEP = 48
BEAT_S = .08     # the radar beam moves at most this often
SLIDE_S = 1.2    # how long flights take to travel to their new places
STEP_S = 1 / 30  # and the shortest time between two steps
# Commercial is only an outline, so the rarer ones stand out.
PILLS = {"new": BEACON, "commercial": None, "private": (126, 221, 205), "military": (190, 204, 130), "police": (255, 138, 128), "homebound": (255, 178, 96)}
BLINK_S = .05    # how soon a flight in the list shows that something came in


def sky(feet, night=False, by=(0, 1)):
    """The same altitude colors as board.js, in steps, so a climb does not redraw everything."""
    f = max(0, round(feet / 500) * 500)
    t = .7 * f / 15000 if f < 15000 else min(1, .7 + .3 * (f - 15000) / 25000)
    c = tuple(round(a + (b - a) * t) for a, b in ((47, 6), (109, 22), (168, 58)))
    c = c if by == (0, 1) else shifted(c, by)
    return tuple(round(v * .45) for v in c) if night else c


def blend(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def block(d, box, r, fill, corners):
    """A bar with two round corners. A very short one is left square, because Pillow can't round it."""
    x, y, right, low = (round(v) for v in box)
    right, low = max(x, right), max(y, low)
    r = min(int(r), (right - x) // 2 - 1, (low - y) // 2 - 1)
    if r < 1:
        d.rectangle([x, y, right, low], fill=fill)
    else:
        d.rounded_rectangle([x, y, right, low], r, fill=fill, corners=corners)


def contrast(a, b):
    """How far apart two colors are in brightness, as web pages measure it: 3 is enough for large shapes."""
    def light(c):
        return sum(k * (v / 3294.6 if v <= 10 else ((v / 255 + .055) / 1.055) ** 2.4) for k, v in zip((.2126, .7152, .0722), c)) + .05
    x, y = light(a), light(b)
    return max(x, y) / min(x, y)


class Painter:
    """Turns the board's state into images. Knows nothing about the screen hardware.

    maker draws posters outside this program, so that numbers keep moving meanwhile. Without one they are drawn right here.
    """

    def __init__(self, size, web, look=None, night=False, maker=None, view="list", few=False, alert=False, bar=False):
        (self.w, self.h), self.few = size, few
        self.web, self.maker = Path(web), maker
        self.look, self.night = looks.tidy(look or {}), night
        self.classic = self.look["style"] == "classic"
        self.by = SHIFTS["classic"][int(self.look["palette"]) - 1] if self.classic else (0, 1)
        self.faces = "plain", "strong"
        self.bg, self.fg, self.dim, self.mark = NIGHT if self.by == (0, 1) else shifted(NIGHT, self.by), WHITE, HAZE, BEACON
        if not self.classic:
            s = self.style = poster.Style(self.look, night)
            self.bg, self.fg = s.back, s.back_ink
            self.dim, self.mark = blend(self.fg, self.bg, .25), s.stripes[2] if sum(self.bg) < 380 else s.accent
            self.faces = "book", s.num if s.casual and s.st != "90" else "bold"
        self.live = None
        if view in ("radar", "airspace", "airport"):   # the panel along the bottom takes on the radar's colors
            s = scope.SKINS[scope.skin_for(self.look, view)] if view != "airport" else fieldview.skin(self.look, night)
            self.bg, self.fg = s["panel"], (24, 28, 40) if sum(s["panel"]) > 420 else s["ink"]
            self.dim, self.mark, self.faces = blend(self.fg, self.bg, .3), s["mark"], ("plain", "strong")
        if contrast(self.mark, self.bg) < 3:   # some palettes have an accent that is lost on their own background
            self.mark = next((c for c in (self.style.stripes if not self.classic else ()) if contrast(c, self.bg) >= 3), self.fg)
        self.rule = blend(self.bg, self.fg, .22)
        self.band = round(min(self.w, self.h) * .14)   # tall enough for a phone to read the QR codes from a few feet away
        self.slim = self.look["status_panel"] == "off"
        self.upright = self.w < self.h
        # An upright screen puts the codes under the totals.
        self.foot = round(min(self.w, self.h) * .04) if self.slim else self.band * (2 if self.upright and self.look["qr_codes"] == "on" else 1)
        if alert:   # an alert needs room, also where the panel is off
            self.foot = max(self.foot, self.band)
        if bar:   # so does the recorder
            self.foot = max(self.foot, self.band * (2 if self.upright else 1))
        self.view, self.flights = view, {}   # the flights on screen, by hex
        if view in ("radar", "airspace", "airport"):
            self.live = scope.Live(view, self.w, self.h - self.foot, self.look, maker, few)
        self.codes = {}
        self.still, self.stills, self.jobs, self.last, self.plans = OrderedDict(), OrderedDict(), {}, None, {}

    def font(self, px, bold=False):
        return load(self.faces[bold], max(8, round(px)))

    def text(self, d, x, base, words, px, fill=None, bold=False, width=None, anchor="ls"):
        """Writes on a baseline, shortened with an ellipsis if it is wider than allowed."""
        font, fill = self.font(px, bold), fill or self.fg
        if width and d.textlength(words, font=font) > width:
            while words and d.textlength(words + "…", font=font) > width:
                words = words[:-1]
            words = words.rstrip() + "…"
        d.text((round(x), round(base)), words, font=font, fill=fill, anchor=anchor)

    def layout(self, rh):
        u, vw = min(rh / 100, self.w * .00135), self.w / 100
        stats = 1.6 * vw + 20 * vw + 3 * vw
        right = self.w - 1.6 * vw - 27 * vw
        span = right - 3 * vw - stats
        return u, vw, (stats, stats + span * .235, stats + span * .535, stats + span * .785), right

    def picture(self, p, w, h):
        if p["picture"]:
            try:
                with Image.open(self.web / p["picture"]) as im:
                    im = im.convert("RGBA")
                    k = min(w / im.width, h / im.height)
                    if p["picture"].startswith("flags/"):   # small pictures, blurry if blown up
                        k = min(k, 2.5)
                    return im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.Resampling.LANCZOS)
            except OSError:
                pass
        return poster.figure(p["shape"], w, h, (233, 241, 250))

    def still_part(self, p, rh, color):
        """Everything in a row that does not change second to second."""
        route = p["route"] and (p["route"]["origin"]["code"], p["route"]["destination"]["code"], p["route"]["destination"].get("flag"), p["route"]["origin"].get("home"), p["route"]["destination"].get("home"))
        at_home = p.get("airport")
        key = (rh, color, str(at_home), p.get("new"), p.get("homebound"), p.get("outbound"), p.get("kind"), p["picture"], p["shape"], p["type_name"], p["flight"], p["airline"],
               p["registration"], p["speed_kind"], route, p["route_state"])
        if key in self.still:
            self.still.move_to_end(key)
            return self.still[key]
        im = Image.new("RGB", (self.w, rh), color)
        d = ImageDraw.Draw(im)
        u, vw, cols, right = self.layout(rh)
        left, wide = 1.6 * vw, 20 * vw
        art = self.picture(p, wide, 74 * u)
        at = round(left + (wide - art.width) / 2), round(rh / 2 - 45 * u + (74 * u - art.height) / 2)
        self.bar(im)
        x = cols[0] - 1.2 * vw
        depth.sunk(im, (x, rh / 2 - 34 * u, right - 1.4 * vw - x, 68 * u), 9 * u, u * .8, blend(color, NIGHT, .16), .26, .14)
        depth.under(im, art, *at, 4 * u, 3 * u, .3)
        im.paste(art, at, art)
        px = 11.5 * u
        tag = self.pill_width(d, 8.5 * u) + 5 * u if p.get("new") and self.look["new_pill"] == "on" else 0
        name = min(wide - tag, d.textlength(p["type_name"], font=self.font(px, True)))
        x = left + (wide - name - tag) / 2
        self.text(d, x, rh / 2 + 40 * u, p["type_name"], px, bold=True, width=wide - tag)
        if tag:
            self.pill(d, x + name + 5 * u, rh / 2 + 29.5 * u, 8.5 * u)
        for x, label in zip(cols, ("Distance", "Altitude", "Direction", "Airspeed" if p["speed_kind"] == "airspeed" else "Ground speed")):
            self.text(d, x, rh / 2 - 19 * u, label, 9.5 * u, HAZE)
        room = self.w - 1.6 * vw - right
        self.text(d, right, rh / 2 - 15 * u, p["flight"], 30 * u, self.mark, True, room)
        under = p["airline"] or (p["registration"] if p["registration"] != p["flight"] else "") or ""
        gap = self.pill(d, right, rh / 2 - 9 * u, 7.5 * u, p["kind"]) + 6 * u if p.get("kind") and self.look["kind_pill"] == "on" else 0
        if p.get("homebound"):
            gap += self.pill(d, right + gap, rh / 2 - 9 * u, 7.5 * u, "homebound") + 6 * u
            d.rectangle([0, 0, round(5 * u), rh], fill=PILLS["homebound"])
        elif p.get("outbound"):
            gap += self.pill(d, right + gap, rh / 2 - 9 * u, 7.5 * u, f"from {p['outbound']}", PILLS["homebound"]) + 6 * u
            d.rectangle([0, 0, round(5 * u), rh], outline=PILLS["homebound"], width=max(1, round(1.2 * u)))
        self.text(d, right + gap, rh / 2 - .5 * u, under, 9.5 * u, HAZE, width=room - gap)
        if p["route"]:
            for i, (word, a) in enumerate((("From", p["route"]["origin"]), ("To", p["route"]["destination"]))):
                y = rh / 2 + (19 + 17 * i) * u
                self.text(d, right, y, word, 9.5 * u, HAZE)
                self.airport(d, right + 36 * u, y, a["code"], 12.5 * u, a.get("home"))
                art = flag(a.get("flag"), round(11 * u))
                if art:
                    im.paste(art, (round(right + 75 * u), round(y - 4.5 * u - art.height / 2)), art)
                at = 98 * u if art else 75 * u
                self.text(d, right + at, y, a["city"], 12.5 * u, width=room - at)
        elif at_home:
            y, words = rh / 2 + 19 * u, poster.AIRPORT[at_home["way"]]
            self.text(d, right, y, words, 9.5 * u, HAZE)
            x = right + d.textlength(words, font=self.font(9.5 * u)) + 6 * u
            self.airport(d, x, y, at_home["code"], 12.5 * u, True)
            self.text(d, right, y + 17 * u, at_home["name"], 12.5 * u, width=room)
        else:
            note = {"waiting": "Finding route…", "private": "Private flight, no published route",
                    "military": "Military flight, no published route", "police": "Police flight, no published route"}
            self.text(d, right, rh / 2 + 19 * u, note.get(p["route_state"], "Route not confirmed"), 10.3 * u, HAZE, width=room)
        self.still[key] = im
        if len(self.still) > KEEP:
            self.still.popitem(last=False)
        return im

    def airport(self, d, x, y, code, px, mine):
        """An airport's code. One of the owner's own airports stands out in color, with a line under it."""
        self.text(d, x, y, code, px, self.mark if mine else self.fg, True)
        if mine:
            low = y + px * .16
            d.rectangle([round(x), round(low), round(x + d.textlength(code, font=self.font(px, True))), round(low + max(1, px * .1))], fill=self.mark)

    def bar(self, im):
        """Makes a row a bar with a bright upper edge and a shaded lower one."""
        w, h, t = im.width, im.height, max(1, round(self.h / 700))
        for far, much in ((5, 14), (3, 24), (1, 60)):
            im.paste((0, 0, 0), (0, h - far * t, w, h), Image.new("L", (w, far * t), much))
        im.paste(WHITE, (0, 0, w, t), Image.new("L", (w, t), 52))

    def pill(self, d, x, top, px, kind="new", line=None):
        """Marks an aircraft on its first visit, or says whether it is commercial, private, military or police. Returns its width."""
        w, h, fill, line = self.pill_width(d, px, kind), px * 1.6, None if line else PILLS[kind], line or HAZE   # line: only an outline, in this color
        d.rounded_rectangle([round(x), round(top), round(x + w), round(top + h)], round(h / 2), fill=fill, outline=None if fill else line, width=max(1, round(px * .1)))
        self.text(d, x + w / 2, top + h * .73, kind.upper(), px, NIGHT if fill else line, True, anchor="ms")
        return w

    def pill_width(self, d, px, kind="new"):
        return d.textlength(kind.upper(), font=self.font(px, True)) + px * 1.3

    def spread(self, d, columns, room, px, gap):
        """Where columns of words start and how large the words are, so that everything fits beside each other."""
        while True:
            wide = [max(d.textlength(str(t), font=self.font(px * k, bold)) for t, k, bold in c) for c in columns]
            spare = room - sum(wide)
            if spare >= gap * (len(wide) - 1) or px < 9:
                break
            px *= .95
        between = min(max(gap, spare / max(1, len(wide) - 1)), room / 6)
        return [sum(wide[:i]) + between * i for i in range(len(wide))], px

    def logbook_upright(self, page):
        """The logbook on an upright screen: lanes across the full width, each with its picture on the left and its numbers under its name."""
        im = Image.new("RGB", (self.w, self.h - self.foot), self.bg)
        d, u, edge, right = ImageDraw.Draw(im), min(self.w / 100, self.h / 155), .03 * self.w, .97 * self.w
        note = d.textlength(page["note"], font=self.font(2.8 * u))
        pills = [k for k in ("new" if page.get("new") else None, page.get("kind")) if k]
        room = right - edge - note - 3 * u - sum(self.pill_width(d, 2.4 * u, k) + u for k in pills)
        self.text(d, edge, 9 * u, page["title"], 6 * u, self.mark, True, room)
        x = edge + min(room, d.textlength(page["title"], font=self.font(6 * u, True))) + 1.5 * u
        for kind in pills:
            x += self.pill(d, x, 5 * u, 2.4 * u, kind) + u
        self.text(d, right, 9 * u, page["note"], 2.8 * u, self.dim, anchor="rs")
        rows, heads, facts, top = page["rows"], page["heads"], page.get("facts"), 12 * u
        if not facts:
            tall, start = (im.height - top) / max(8, len(rows)), edge + 21 * u
            columns = [[(h, .74, False)] + [(r["cells"][i], 1, False) for r in rows] for i, h in enumerate(heads) if i]
            spots, px = self.spread(d, columns, right - start, 3 * u, 1.4 * u) if rows else ([], 0)
            for n, r in enumerate(rows):
                y = top + n * tall
                d.line([(0, y), (self.w, y)], fill=self.rule)
                art = self.picture(r, 18.5 * u, tall * .8)
                im.paste(art, (round(edge + (18.5 * u - art.width) / 2), round(y + (tall - art.height) / 2)), art)
                wide = right - start - (9 * u if r["new"] else 0)
                size = min(4 * u, tall * .27)
                self.text(d, start, y + tall * .37, r["cells"][0], size, self.fg, True, wide)
                if r["new"]:
                    self.pill(d, start + min(wide, d.textlength(r["cells"][0], font=self.font(size, True))) + 1.5 * u, y + tall * .37 - size * .74, 1.9 * u)
                for x, head, cell in zip(spots, heads[1:], r["cells"][1:]):
                    self.text(d, start + x, y + tall * .59, head, px * .74, self.dim)
                    self.text(d, start + x, y + tall * .82, cell, px)
            return im
        art = self.picture(page, 70 * u, 30 * u)
        im.paste(art, (round((self.w - art.width) / 2), round(top + (32 * u - art.height) / 2)), art)
        third = (right - edge) / 3
        for i, (name, value) in enumerate(facts[:12]):
            x, y = edge + third * (i % 3), top + (37 + 10.5 * (i // 3)) * u
            px = 3.2 * u
            while px > 9 and d.textlength(str(value), font=self.font(px, True)) > third - 1.5 * u:
                px *= .95
            self.text(d, x, y, name, 2.2 * u, self.dim)
            self.text(d, x, y + 4 * u, value, px, bold=True, width=third - 1.5 * u)
        if not rows:
            return im
        top += 80 * u
        start = edge + (17 * u if any(r["picture"] for r in rows) else 0)
        spots, px = self.spread(d, [[(h, .8, False)] + [(r["cells"][i], 1, not i) for r in rows] for i, h in enumerate(heads)], right - start, 2.9 * u, 2 * u)
        tall = min(13 * u, (im.height - top - 2 * u) / len(rows))
        for i, h in enumerate(heads):
            last = i == len(heads) - 1
            self.text(d, right if last else start + spots[i], top - 1.6 * u, h, px * .8, self.dim, anchor="rs" if last else "ls")
            for n, r in enumerate(rows):
                self.text(d, right if last else start + spots[i], top + tall * (n + .6), r["cells"][i], px, self.fg, not i, anchor="rs" if last else "ls")
        for n, r in enumerate(rows):
            d.line([(edge, top + n * tall), (right, top + n * tall)], fill=self.rule)
            if r["picture"]:
                art = self.picture(r, 15 * u, tall * .84)
                im.paste(art, (round(edge + (15 * u - art.width) / 2), round(top + tall * (n + .5) - art.height / 2)), art)
        return im

    def stats(self, day, turned=False):
        """The last 24 hours in numbers and graphs."""
        look = looks.units(self.look, turned)
        w, h = self.w, self.h - self.foot
        im = Image.new("RGB", (w, h), self.bg)
        d, u, edge = ImageDraw.Draw(im), min(w / 170, h / 95) if not self.upright else min(w / 100, h / 150), .03 * w
        self.text(d, edge, 7.4 * u, "Stats", 5.2 * u, self.mark, True)
        self.text(d, w - edge, 7.4 * u, "Last 24 hours", 3 * u, self.dim, anchor="rs")
        away = lambda v: " ".join(poster.far(v["miles"], look)) if v else "–"
        by = lambda words, v: f"{words}, {v['name']}" if v else words
        facts = [(f"{day['aircraft']:,}", "Aircraft"), (f"{day['new']:,}", "First time heard"), (f"{day['models']:,}", "Models"), (f"{day['airlines']:,}", "Airlines"),
                 (f"{day['countries']:,}", "Countries"), (away(day["closest"]), by("Closest", day["closest"])), (away(day["farthest"]), by("Farthest", day["farthest"])),
                 (f"{day['total']:,}", "In the logbook")]
        across = 4 if self.upright else 8
        wide = (w - 2 * edge) / across
        for i, (value, name) in enumerate(facts):
            x, y, small = edge + wide * (i % across), (11 + 10.5 * (i // across)) * u, 1.9 * u
            while small > 9 and d.textlength(name, font=self.font(small)) > wide - 1.5 * u:
                small *= .95
            self.text(d, x, y + 4.4 * u, value, 4.4 * u, bold=True, width=wide - u)
            self.text(d, x, y + 7.4 * u, name, small, self.dim, width=wide - 1.5 * u)
        top, low, gap = (11 + 10.5 * (len(facts) // across) + 1.5) * u, h - 1.5 * u, (3 if self.upright else 4) * u
        kinds = "Aircraft by kind", [(k.capitalize(), n) for k, n in day["kinds"].items()], 6
        lines = "Top airlines", [(a["name"], a["aircraft"]) for a in day["top_airlines"]], 6
        lands = "Flights by destination", list(day["continents"].items()), 6
        models = "Top ten models" if len(day["top"]) > 9 else "Models", [(m["name"], m["aircraft"]) for m in day["top"]], 10
        full, tall = w - 2 * edge, low - top
        if self.upright:
            half, tall = (full - gap) / 2, tall - 3 * gap
            rows = [top]
            for share in (.24, .23, .19):
                rows.append(rows[-1] + tall * share + gap)
            hours = edge, top, full, tall * .24
            places = [(kinds, (edge, rows[1], half, tall * .23)), (lands, (edge + half + gap, rows[1], half, tall * .23)),
                      ((*lines[:2], 5), (edge, rows[2], full, tall * .19)), (models, (edge, rows[3], full, tall * .34))]
        else:
            third, tall = (full - 3 * gap) / 3, tall - gap
            hours, low = (edge, top, full * .58, tall * .58), top + tall * .58 + gap
            places = [(models, (edge + full * .58 + 1.5 * gap, top, full * .42 - 1.5 * gap, tall * .58)),
                      *((what, (edge + i * (third + 1.5 * gap), low, third, tall * .42)) for i, what in enumerate((kinds, lines, lands)))]
        self.columns(d, hours, u, "Different aircraft heard each hour", day["hours"])
        for (title, rows, count), box in places:
            self.bars(d, box, u, title, rows, count)
        return im

    def columns(self, d, box, u, title, hours):
        x, y, w, h = box
        self.text(d, x, y + 3 * u, title, 3 * u, bold=True)
        counts = [p["aircraft"] or 0 for p in hours]
        most, unit = max(counts), 10 ** (len(str(max(counts))) - 1)
        high = next(n for n in (n * unit for n in (1, 1.5, 2, 3, 4, 6, 8, 10)) if n >= max(most, 2) and n % 2 == 0)
        room = d.textlength(f"{high:,.0f}", font=self.font(2.2 * u)) + 1.5 * u
        left, right, top, base = x + room, x + w, y + 9 * u, y + h - 4.5 * u
        for share in (0, .5, 1):
            line = base - (base - top) * share
            d.line([(left, line), (right, line)], fill=self.dim if not share else self.rule, width=max(1, round(.12 * u)))
            self.text(d, left - 1.2 * u, line, f"{high * share:,.0f}", 2.2 * u, self.dim, anchor="rm")
        step, best = (right - left) / len(hours), counts.index(most)
        for i, p in enumerate(hours):
            going, middle = i == len(hours) - 1, left + step * (i + .5)
            if p["aircraft"]:
                up = base - max(2, (base - top) * p["aircraft"] / high)
                thick = min(step * .8, 5 * u) / 2
                block(d, (middle - thick, up, middle + thick, base - 1), .8 * u, blend(self.mark, self.bg, .5) if going else self.mark, (True, True, False, False))
                if i == best or going and best < i - 2:
                    self.text(d, middle, up - .9 * u, f"{p['aircraft']:,}", 2.6 * u, bold=True, anchor="ms")
            if p["hour"] % 4 == 0 and i:
                words = f"{p['hour']:02}:00" if self.look["clock_hours"] == "24" else f"{p['hour'] % 12 or 12} {'AM' if p['hour'] < 12 else 'PM'}"
                self.text(d, min(middle, right - d.textlength(words, font=self.font(2.2 * u)) / 2), base + 3.3 * u, words, 2.2 * u, self.dim, anchor="ms")
        blank = sum(p["aircraft"] is None for p in hours)
        if blank * step > 18 * u:
            self.text(d, left + blank * step / 2, (top + base) / 2 + 4 * u, "No history yet", 2.4 * u, self.dim, anchor="ms")

    def bars(self, d, box, u, title, rows, places=4):
        """Bars side by side with their names and numbers. The longest fills the width."""
        x, y, w, h = box
        self.text(d, x, y + 3 * u, title, 3 * u, bold=True)
        if not rows:
            return self.text(d, x, y + 9 * u, "None yet", 2.6 * u, self.dim)
        top, most = y + 5 * u, max(1, max(n for _, n in rows))
        step = (h - 5 * u) / places
        px = min(2.8 * u, step * .76)
        names = min(w * .6, max(d.textlength(name, font=self.font(px)) for name, _ in rows) + 2)
        start, room = x + names + 1.5 * u, w - names - 3 * u - d.textlength(f"{most:,}", font=self.font(px, True))
        for i, (name, n) in enumerate(rows):
            middle, long = top + step * (i + .5), room * n / most
            self.text(d, x, middle + px * .35, name, px, width=names)
            if n:
                thick = min(step * .62, 3.4 * u) / 2
                block(d, (start, middle - thick, start + max(3, long), middle + thick), .8 * u, self.mark, (False, True, True, False))
            self.text(d, start + (max(3, long) if n else 0) + 1.2 * u, middle + px * .35, f"{n:,}", px, bold=True)

    def logbook(self, page):
        if self.h > self.w:
            return self.logbook_upright(page)
        im = Image.new("RGB", (self.w, self.h - self.foot), self.bg)
        d, vw, vh = ImageDraw.Draw(im), self.w / 100, self.h / 100
        edge, rule = 3 * vw, self.rule
        self.text(d, edge, 8.6 * vh, page["title"], 5.6 * vh, self.mark, True, 50 * vw)
        x = edge + min(50 * vw, d.textlength(page["title"], font=self.font(5.6 * vh, True))) + 1.5 * vw
        for kind in ("new",) * bool(page.get("new")) + (page.get("kind"),) * bool(page.get("kind")):
            x += self.pill(d, x, 4.6 * vh, 2.4 * vh, kind) + vw
        self.text(d, self.w - edge, 8.6 * vh, page["note"], 2.8 * vh, self.dim, anchor="rs")
        top, tall = 12 * vh, 9.1 * vh
        facts = page.get("facts")
        if facts:
            art = self.picture(page, 27 * vw, 30 * vh)
            im.paste(art, (round(edge + (27 * vw - art.width) / 2), round(14 * vh + (30 * vh - art.height) / 2)), art)
            for i, (name, value) in enumerate(facts[:12]):
                x, y = (34 + 21.5 * (i % 3)) * vw, (16 + 9.4 * (i // 3)) * vh
                self.text(d, x, y, name, 2 * vh, self.dim, width=20 * vw)
                self.text(d, x, y + 3.7 * vh, value, 2.9 * vh, bold=True, width=20.5 * vw)
            top, tall = 54 * vh, 7.6 * vh
        heads, pictured = page["heads"], any(r["picture"] for r in page["rows"])
        start = edge + (13 * vw if pictured else 0)
        shares = (0, .3, .58, 1) if len(heads) == 4 else (0, .3, .52, .68, .9, 1) if "First flew" in heads or "Cities" in heads else (0, .17, .44, .63, .77, 1)
        room = self.w - edge - start
        spots = [start + s * room for s in shares]
        anchors = ["rs" if i == len(heads) - 1 or h == "Aircraft" and i else "ls" for i, h in enumerate(heads)]
        for x, h, a in zip(spots, heads, anchors):
            self.text(d, x, top + 3.4 * vh, h, 2 * vh, self.dim, anchor=a)
        top += 4.6 * vh
        for n, r in enumerate(page["rows"]):
            y = top + n * tall
            d.line([(edge, y), (self.w - edge, y)], fill=rule)
            base = y + tall * .62
            if pictured:
                art = self.picture(r, 11.5 * vw, tall * .84)
                im.paste(art, (round(edge + (11.5 * vw - art.width) / 2), round(y + (tall - art.height) / 2)), art)
            for i, (x, cell, a) in enumerate(zip(spots, r["cells"], anchors)):
                wide = None if a == "rs" else (spots[i + 1] if i + 1 < len(spots) else self.w) - x - (4 if a != "rs" and i + 1 < len(spots) and anchors[i + 1] == "rs" else 1.2) * vw
                if i == 0 and r["new"]:
                    wide -= 6 * vw
                self.text(d, x, base, cell, 2.7 * vh, self.fg, i == 0, wide, a)
                if i == 0 and r["new"]:
                    self.pill(d, x + min(wide, d.textlength(cell, font=self.font(2.7 * vh, True))) + .8 * vw, base - 2.4 * vh, 1.7 * vh)
        return im

    def readings(self, p):
        """What the changing part of a row says. If this is the same, the row is left alone."""
        rate, track = p["rate"] or 0, p["track"]
        trend = "climbing" if rate > 300 else "descending" if rate < -300 else "level"
        look = looks.units(self.look, p.get("turned"))
        speed, unit = poster.pace(p["speed"], look)
        return (poster.height(p["altitude"], look)[0], f"{'feet' if look['altitude_unit'] == 'ft' else 'meters'}, {trend}",
                None if track is None else round(track) % 360, speed, ("knots" if unit == "kt" else unit) + (", fastest" if p.get("fastest") else ", slowest" if p.get("slowest") else ""), " ".join(poster.far(p["distance"], look)))

    def sky(self, feet):
        return sky(feet, self.night, self.by)

    def row(self, p, rh):
        im = self.still_part(p, rh, self.sky(p["altitude"])).copy()
        d = ImageDraw.Draw(im)
        u, _, cols, _ = self.layout(rh)
        alt, trend, track, speed, unit, away = self.readings(p)
        base, small = rh / 2 + 8 * u, rh / 2 + 24 * u
        for x, value, words in ((cols[0], away.split(" ")[0], away.split(" ")[1] + (", nearest" if p.get("nearest") else ", farthest") if p.get("nearest") or p.get("farthest") else AWAY[away.split(" ")[1]]), (cols[1], alt, trend), (cols[3], speed, unit)):
            self.text(d, x, base, value, 23 * u, bold=True)
            self.text(d, x, small, words, 9.5 * u, HAZE)
        best = "rabbit" if p.get("fastest") else "turtle" if p.get("slowest") else None
        if best:
            art = signs.animal(best, max(8, round(15 * u)), self.mark)
            im.paste(art, (round(cols[3] + d.textlength(speed, font=self.font(23 * u, True)) + 5 * u), round(base - art.height)), art)
        if track is None:
            self.text(d, cols[2], base, "–", 23 * u, bold=True)
        else:
            size = 19 * u
            big = round(size * 3)
            arrow = Image.new("L", (big, big))
            a, c = math.radians(track), big / 2
            pts = [(0, -10), (8, 10), (0, 5.5), (-8, 10)]
            ImageDraw.Draw(arrow).polygon([(c + (x * math.cos(a) - y * math.sin(a)) * big / 24,
                                            c + (x * math.sin(a) + y * math.cos(a)) * big / 24) for x, y in pts], fill=255)
            arrow = arrow.resize((round(size),) * 2, Image.Resampling.LANCZOS)
            im.paste(self.mark, (round(cols[2]), round(base - 9 * u - size / 2)), arrow)
            self.text(d, cols[2] + 24 * u, base, POINTS[round(track / 45) % 8], 23 * u, bold=True)
            self.text(d, cols[2], small, f"{track}°", 9.5 * u, HAZE)
        return im

    def line_still(self, p, rh):
        """The part of a one-line row that stays the same: picture, names and route."""
        r = p.get("route")
        route = f"{r['origin']['city']} to {r['destination']['city']}" if r else {"private": "Private flight", "military": "Military flight", "police": "Police flight"}.get(p.get("kind"), "Route not confirmed")
        at_home = not r and p.get("airport")
        if at_home:
            route = f"{poster.AIRPORT[at_home['way']]} {at_home['code']}"
        ours = [bool(r and r[k].get("home")) for k in ("origin", "destination")]
        apart = r and (r["destination"].get("flag") or any(ours))   # its words are drawn one by one
        color, new = self.sky(p["altitude"]), p.get("new") and self.look["new_pill"] == "on"
        key = ("line", rh, color, new, p.get("homebound"), p.get("outbound"), p["picture"], p["shape"], p["type_name"], p["flight"], p["airline"], p.get("kind"), route, r and r["destination"].get("flag"), *ours)
        if key in self.still:
            self.still.move_to_end(key)
            return self.still[key]
        im = Image.new("RGB", (self.w, rh), color)
        d, w, px = ImageDraw.Draw(im), self.w, min(rh * .4, self.w * .0165)
        base = rh / 2 + px * .36
        self.bar(im)
        art = self.picture(p, w * .085, rh * .9)
        im.paste(art, (round(w * .008), (rh - art.height) // 2), art)
        for x, wide, words, bold, fill in ((.182, .095, p["flight"], True, self.mark), (.284, .128, p["airline"] or (p.get("kind") or "").capitalize(), False, self.fg),
                                           (.418, .178, p["type_name"], True, self.fg), *([] if apart else [(.602, .176, route, bool(at_home), self.mark if at_home else self.fg)])):
            self.fitted(d, w * x, base, words, px, fill, w * wide, bold)
        if p.get("homebound"):
            d.rectangle([0, 0, round(w * .0032), rh], fill=PILLS["homebound"])
        elif p.get("outbound"):
            d.rectangle([0, 0, round(w * .0032), rh], outline=PILLS["homebound"], width=max(1, round(w * .0006)))
        if new:
            self.pill(d, w * .005, rh * .64, px * .42)
        if apart:
            arts = [flag(r[k].get("flag"), round(px * .85)) for k in ("origin", "destination")]
            words, gap = [r["origin"]["city"], "to", r["destination"]["city"]], px * .35
            used = sum(a.width for a in arts if a) + 4 * gap
            size = max(px * .55, min(px, px * (w * .176 - used) / sum(d.textlength(t, font=self.font(px, b)) for t, b in zip(words, (ours[0], False, ours[1])))))
            x = w * .602
            for art, t, own in zip((arts[0], None, arts[1]), words, (ours[0], False, ours[1])):
                if art:
                    im.paste(art, (round(x), round(rh / 2 - art.height / 2)), art)
                    x += art.width + gap
                self.text(d, x, base, t, size, self.mark if own else self.fg, own, w * .786 - x)
                x += d.textlength(t, font=self.font(size, own)) + gap
        self.still[key] = im
        if len(self.still) > KEEP:
            self.still.popitem(last=False)
        return im

    def line(self, p, rh):
        """One flight on one line, for lists of more than eight. The small words are left out so that the rest stays large."""
        alt, trend, track, speed, unit, away = self.readings(p)
        im = self.line_still(p, rh).copy()
        d, w, px = ImageDraw.Draw(im), self.w, min(rh * .4, self.w * .0165)
        base = rh / 2 + px * .36
        for x, words in ((.168, away), (.86, f"{alt} {'ft' if trend.startswith('feet') else 'm'}"), (.982, f"{speed} {unit.split(',')[0].replace('knots', 'kt')}")):
            self.text(d, w * x, base, words, px, bold=True, anchor="rs")
        x, y, s = w * .872, rh / 2, px * .32
        if not trend.endswith("level"):
            up = -s if "climbing" in trend else s
            d.polygon([(x - s, y - up * .7), (x + s, y - up * .7), (x, y + up)], fill=self.mark)
        for mine, side in ((p.get("fastest") and "rabbit", .905), (p.get("slowest") and "turtle", .905)):
            if mine:
                art = signs.animal(mine, max(8, round(px * .62)), self.mark)
                im.paste(art, (round(w * side), round(base - art.height)), art)
        self.text(d, w * .886, base, "–" if track is None else POINTS[round(track / 45) % 8], px, bold=True)
        return im

    # ---- signs of the radio
    def spots(self, p, size):
        """Where they go in a flight's tile, in dots: [(kind, left, top, height)]."""
        if not self.classic:
            plan = self.plan(size)
            return [(kind, round(x * plan.k), round(y * plan.k), max(8, round(h * plan.k))) for kind, x, y, h in plan.spots(p)]
        if self.few_words:
            return [("bars", round(self.w * .0045), round(size[1] * .08), max(8, round(size[1] * .24)))]
        u = self.layout(size[1])[0]
        return [("bars", round(1.6 * self.w / 100), round(size[1] / 2 - 45 * u), max(8, round(19 * u)))]

    few_words = False   # True for a list with one line for each flight

    def sign(self, p, beat, h):
        """The gauge as it is now."""
        return signs.drawn(None if self.classic else self.style, p.get("bars") or 0, beat, h)

    def alarmed(self, im, bright, drill=False):
        """A flight's tile in red."""
        words = "Practice alert" if drill else "Emergency 7700"
        if not self.classic:
            return poster.alarm(im, self.plan(im.size), bright, words)
        red, im = signs.RED if bright else signs.DARK_RED, im.copy()
        if bright:
            im = Image.blend(im, Image.new("RGB", im.size, red), .42)
        d, t = ImageDraw.Draw(im), max(3, im.height // 26)
        d.rectangle([0, 0, im.width - 1, im.height - 1], outline=red, width=t)
        px = min(im.height * .2, self.w * .014)
        w = d.textlength(words.upper(), font=self.font(px, True)) + px * 1.4
        x = self.w * .008 if self.few_words else self.w * .012
        d.rectangle([x, im.height - t - px * 1.6, x + w, im.height - t], fill=red)
        self.text(d, x + px * .7, im.height - t - px * .45, words.upper(), px, WHITE, True)
        return im

    def alarm_panel(self, alert, clock, bright):
        """The alert along the bottom of every view. It alternates between two pictures. A scope shows it in its own way: red writing on dark glass."""
        glass = self.view in ("radar", "airspace")
        dark = blend(self.bg if sum(self.bg) < 240 else (12, 12, 16), signs.RED, .1) if glass else signs.DARK_RED
        back, ink = (signs.RED, WHITE) if bright else (dark, (255, 104, 92) if glass else WHITE)
        im = Image.new("RGB", (self.w, self.foot), back)
        d, f, edge = ImageDraw.Draw(im), min(self.foot, self.band), self.w * .016
        for i in range(3 if not glass else 1):   # lines above and below, as on a warning sign
            y = f * .035 * (1 + 1.7 * i)
            d.line([(0, y), (self.w, y)], fill=blend(back, ink, .75 - .22 * i), width=max(1, round(f * .022)))
        a, mid = f * .3, self.foot / 2 + f * .02
        x = edge + a
        d.polygon([(x, mid - a), (x + a * 1.1, mid + a * .85), (x - a * 1.1, mid + a * .85)], fill=ink)
        d.polygon([(x - a * .1, mid - a * .42), (x + a * .1, mid - a * .42), (x + a * .06, mid + a * .28), (x - a * .06, mid + a * .28)], fill=back)
        d.ellipse([x - a * .11, mid + a * .4, x + a * .11, mid + a * .62], fill=back)
        x += a * 1.5
        title = self.style.case(alert["title"]) if not self.classic and not glass else alert["title"].upper()
        self.fitted(d, self.w - edge, mid + f * .12, clock, f * .28, ink, self.w * .16, True, "rs")
        room = self.w * .82 - x
        self.fitted(d, x, mid + f * .06, f"{title}   {alert['name']}", f * .42, ink, room, True)
        self.fitted(d, x, mid + f * .32, ".  ".join(w for w in (alert["what"], alert["note"]) if w), f * .17, ink, room)
        return im

    # ---- the tray: one flight in full, over whatever else is on screen
    def tray_box(self):
        """(left, top, width, height)."""
        tall = self.h - self.foot
        wide = round(self.w * .86) if self.upright else round(min(self.w * .46, tall * .74))
        return self.w - wide, 0, wide, tall

    def tray(self, t):
        """All about one flight. Sections that no longer fit are left out from the end."""
        _, _, w, h = self.tray_box()
        k = w / 740
        panel, soft = blend(self.bg, self.fg, .07), blend(self.bg, self.fg, .15)
        im = Image.new("RGB", (w, h), panel)
        d, left, right = ImageDraw.Draw(im), 34 * k, w - 30 * k
        say = lambda x, y, words, px, fill=None, bold=False, width=None, anchor="ls": self.text(d, x, y, words, px * k, fill, bold, width, anchor)
        # the photo of this very aircraft, or else the drawing of its type. The photos are small, so they are not blown up
        pw, ph = round(330 * k), round(220 * k)
        px, top = round(right - pw), round(26 * k)
        photo = None
        if t.get("photo_bytes"):
            try:
                with Image.open(io.BytesIO(t["photo_bytes"])) as one:
                    photo = ImageOps.fit(one.convert("RGB"), (pw, ph), Image.Resampling.LANCZOS)
            except OSError:
                pass
        if photo:
            depth.shadow(im, (px, top, pw, ph), 10 * k, 4 * k, 8 * k)
            im.paste(photo, (px, top), depth.shape(pw, ph, 10 * k))
            say(right, top + ph + 22 * k, f"Photo: {t['photographer']}, airport-data.com", 14, self.dim, width=pw, anchor="rs")
        else:
            depth.raised(im, (px, top, pw, ph), 10 * k, soft, k)
            art = self.picture({"picture": t["picture"], "shape": t["shape"]}, round(pw * .9), round(ph * .8))
            if art:
                im.paste(art, (px + (pw - art.width) // 2, top + (ph - art.height) // 2), art if art.mode == "RGBA" else None)
        room, size = px - left - 18 * k, 58
        while size > 30 and d.textlength(t["title"], font=self.font(size * k, True)) > room:
            size -= 2
        y = top + 50 * k
        say(left, y, t["title"], size, bold=True, width=room)
        for words, big in ((t["airline"] or ("Private flight" if t["kind"] == "private" else None), 25), (t["type"], 25), (t["registration"], 21)):
            if words:
                y += 34 * k
                say(left, y, words, big, self.dim if big == 21 else None, width=room)
        x = left
        for one in ("new" if t["new"] else None, t["kind"]):
            if one:
                x += self.pill(d, x, y + 17 * k, 16 * k, one) + 8 * k
        y = top + ph + 12 * k
        if t.get("ends"):
            a, b = t["ends"]["origin"], t["ends"]["destination"]
            y += 52 * k
            mid = (left + right) / 2
            for x, end, anchor in ((left, a, "ls"), (right, b, "rs")):
                say(x, y, end["code"], 46, self.mark if end["home"] else None, True, anchor=anchor)
                f = end.get("flag") and flag(end["flag"], round(24 * k))
                if f:
                    wide = d.textlength(end["code"], font=self.font(46 * k, True)) + 12 * k
                    im.paste(f, (round(x + wide if anchor == "ls" else x - wide - f.width), round(y - 29 * k)), f if f.mode == "RGBA" else None)
                say(x, y + 29 * k, end["city"], 21, self.dim, width=(right - left) * .46, anchor=anchor)
            d.line([mid - 60 * k, y - 15 * k, mid + 52 * k, y - 15 * k], fill=self.mark, width=max(1, round(3 * k)))
            d.polygon([(mid + 64 * k, y - 15 * k), (mid + 46 * k, y - 25 * k), (mid + 46 * k, y - 5 * k)], fill=self.mark)
            y += 29 * k
        y += 26 * k
        self.readings_at = round(y)
        y += self.readings_tall(t, k)
        for s in t["sections"]:
            note = self.wrapped(d, s.get("note") or "", 18 * k, right - left)[:2]
            text = self.wrapped(d, s.get("text") or "", 20 * k, right - left)[:3]
            facts, rows = s["facts"], s.get("rows") or []
            need = lambda n, f: (50 + 23 * len(note) + 27 * len(text) + 48 * -(-f // 3) + (8 + 28 * n if n else 0)) * k
            left_over = h - 14 * k - y
            shown = next((f for f in range(len(facts), 0, -1) if need(0, f) < left_over), None if facts or need(0, 0) > left_over else 0)
            if shown is None:
                break
            facts = facts[:shown]
            fits = next(n for n in range(min(6, len(rows)), -1, -1) if not n or need(n, shown) < left_over)
            y += 44 * k
            self.heading(d, left - 14 * k, y - 26 * k, right + 10 * k, s["title"], k)
            y += 6 * k
            for line in note:
                y += 23 * k
                say(left, y, line, 18, self.dim)
            for line in text:
                y += 27 * k
                say(left, y, line, 20, bold=True)
            third, half = (right - left) / 3, (right - left) / 2
            for i, (name, value) in enumerate(facts):
                x, line = left + third * (i % 3), y + (23 + 48 * (i // 3)) * k
                say(x, line, name, 15, self.dim, width=third - 12 * k)
                fit = 20
                while fit > 15 and d.textlength(value, font=self.font(fit * k)) > third - 12 * k:
                    fit -= 1
                say(x, line + 22 * k, value, fit, width=third - 12 * k)
            y += (6 + 48 * -(-len(facts) // 3)) * k
            for n, (when, flight, way, near) in enumerate(rows[:fits]):
                line = y + (22 + 28 * n) * k
                for x, words, wide, anchor in ((left, when, .34, "ls"), (left + half * .72, flight, .18, "ls"), (left + half * 1.12, way, .3, "ls"), (right, near, .14, "rs")):
                    say(x, line, words, 18, self.dim if words == when else None, width=(right - left) * wide, anchor=anchor)
            y += (8 + 28 * fits if fits else 0) * k
        for i in range(round(10 * k)):   # the edge stands out from what is behind it
            d.line([(i, 0), (i, h)], fill=blend(self.mark if i < 5 * k else (0, 0, 0), panel, 0 if i < 5 * k else .45 + .5 * (i - 5 * k) / (5 * k)))
        return im

    def readings_tall(self, t, k):
        """How high the live part is: six large numbers, then up to nine smaller ones that some aircraft also send."""
        return round((136 + (44 + 48 * -(-min(9, len(t["air"])) // 3) if t["air"] else 0)) * k)

    def heading(self, d, x, y, right, words, k):
        """The colored bar above a group."""
        d.rectangle([x, y, right, y + 32 * k], fill=blend(blend(self.bg, self.fg, .07), self.mark, .2))
        d.rectangle([x, y, x + 5 * k, y + 32 * k], fill=self.mark)
        self.text(d, x + 16 * k, y + 23 * k, words, 20 * k, bold=True)

    def wrapped(self, d, words, px, wide):
        lines, font = [], self.font(px)
        for word in words.split():
            if lines and d.textlength(f"{lines[-1]} {word}", font=font) <= wide:
                lines[-1] += " " + word
            else:
                lines.append(word)
        return lines

    def tray_readings(self, t):
        """The live numbers, which change every second while the rest stays. The tray must have been drawn first."""
        w = self.tray_box()[2]
        k = w / 740
        panel = blend(self.bg, self.fg, .07)
        im = Image.new("RGB", (round(w - 40 * k), self.readings_tall(t, k)), panel)
        d, wide = ImageDraw.Draw(im), (im.width - 24 * k) / 3
        for i, (name, value) in enumerate(t["live"][:6]):
            x, y = 14 * k + wide * (i % 3), 64 * k * (i // 3)
            self.text(d, x, y + 20 * k, name, 17 * k, self.dim)
            self.text(d, x, y + 50 * k, value, 28 * k, bold=True, width=wide - 8 * k)
        if t["air"]:
            self.heading(d, 0, 142 * k, im.width - k, "Signal and flight computer", k)
            for i, (name, value) in enumerate(t["air"][:9]):
                x, y = 14 * k + wide * (i % 3), (199 + 48 * (i // 3)) * k
                self.text(d, x, y, name, 15 * k, self.dim)
                self.text(d, x, y + 22 * k, value, 20 * k, width=wide - 12 * k)
        if t["lost"] or t.get("web"):
            self.text(d, 14 * k, 136 * k, t.get("web") or t["lost"], 16 * k, self.mark)
        return im

    def message(self, title, detail):
        im = Image.new("RGB", (self.w, self.h - self.foot), self.bg)
        d = ImageDraw.Draw(im)
        self.text(d, self.w / 2, im.height * .48, title, self.h * .046, anchor="ms", width=self.w * .9)
        self.text(d, self.w / 2, im.height * .56, detail, self.h * .028, self.dim, anchor="ms", width=self.w * .9)
        return im

    def code(self, link):
        """A QR code in the colors of the panel: on a dark one a soft tile, on a light one no tile at all."""
        if link not in self.codes:
            m = qr.matrix(link)
            dark_panel = sum(self.bg) < 380
            light, dark = (blend(self.bg, self.fg, .72), self.bg) if dark_panel else (self.bg, self.fg)
            side, S = len(m) + 6, 4
            k = max(1, round(self.band * .86) // side) * S
            im = Image.new("RGB", (side * k, side * k), self.bg)
            d = ImageDraw.Draw(im)
            d.rounded_rectangle([0, 0, side * k - 1, side * k - 1], 3 * k, fill=light)
            dots, squares = qr.shapes(m)
            for x, y in dots:
                d.ellipse([(x + 3.04) * k, (y + 3.04) * k, (x + 3.96) * k - 1, (y + 3.96) * k - 1], fill=dark)
            for x, y, wide, r, on in squares:
                d.rounded_rectangle([(x + 3) * k, (y + 3) * k, (x + 3 + wide) * k - 1, (y + 3 + wide) * k - 1], r * k, fill=dark if on else light)
            self.codes = {**dict(list(self.codes.items())[-3:]), link: im.resize((side * k // S,) * 2, Image.Resampling.LANCZOS)}
        return self.codes[link]

    def antenna(self, im, x, low, tall):
        """A faint antenna in the lower left corner: what is on screen came in by radio. Returns its width."""
        k, wide = 4, tall * 1.2
        m = Image.new("L", (round(wide * k), round(tall * k)))
        d, u = ImageDraw.Draw(m), tall * k / 100
        x0, y0, line = m.width / 2, 34 * u, max(k, round(7.5 * u))
        for r in (25, 45):   # waves to both sides
            box = [x0 - r * u, y0 - r * u, x0 + r * u, y0 + r * u]
            d.arc(box, -42, 42, fill=255, width=line)
            d.arc(box, 138, 222, fill=255, width=line)
        d.ellipse([x0 - 9 * u, y0 - 9 * u, x0 + 9 * u, y0 + 9 * u], fill=255)
        for side in (-1, 1):
            d.line([(x0, y0), (x0 + side * 21 * u, 97 * u)], fill=255, width=line)
        d.line([(x0 - 13 * u, 72 * u), (x0 + 13 * u, 72 * u)], fill=255, width=line)
        m = m.reduce(k)
        im.paste(self.fg, (round(x), round(low - m.height)), m.point(lambda v: v * 45 // 100))
        return m.width

    def footer(self, clock, date, panel, more, source, radio=False, live=True):
        """The status panel: time, totals, and codes that open the admin page and the live board on a phone. radio: mark it with the antenna."""
        im = Image.new("RGB", (self.w, self.foot), self.bg)
        d, edge = ImageDraw.Draw(im), self.w * .016
        light = sum(self.bg) > 380
        d.line([(0, 0), (self.w, 0)], fill=blend(self.bg, (0, 0, 0), .24 if light else .6))   # an engraved line
        d.line([(0, 1), (self.w, 1)], fill=blend(self.bg, WHITE, .75 if light else .2))
        about = f"v{panel['version']}" if panel.get("version") else ""
        faint = blend(self.bg, self.dim, .75)
        if self.slim:
            px, base, start, edge0 = self.foot * .5, self.foot * .7, edge, edge
            if radio:
                edge += self.antenna(im, edge, self.foot * .82, self.foot * .64) + self.foot * .3
            self.text(d, edge, base, clock, px, bold=True)
            words = "   ".join(w for w in (more, source) if w)
            self.fitted(d, start + edge + d.textlength(clock, font=self.font(px, True)), base, words, px * .9, self.mark if "Code " in more else self.dim, self.w * .72)
            self.text(d, self.w - edge0, base, about, px * .72, faint, anchor="rs")
            return im
        f, codes = self.band, panel["codes"] if self.look["qr_codes"] != "off" else None
        below = self.foot - f
        right = corner = self.w - edge
        titles, showing = {"live": "Live view", "admin": "Admin"}, panel.get("showing", [])
        for name in (showing if len(showing) > 1 or below else showing or ["live"]) if codes else ():   # one place stays free, so the totals never move
            title = titles[name]
            art, hint = self.code(codes[name]), "Home Wi-Fi"
            right -= art.width
            if name in showing:
                im.paste(art, (round(right), below + (f - art.height) // 2))
            wide = max(d.textlength("Live view", font=self.font(f * .15, True)), d.textlength(hint, font=self.font(f * .12)))
            right -= f * .1
            if name in showing:
                corner = right if corner == self.w - edge else corner   # the version makes room for a code
                self.text(d, right, below + f * .47, title, f * .15, bold=True, anchor="rs")
                self.text(d, right, below + f * .65, hint, f * .12, self.dim, anchor="rs")
            right -= wide + f * .22
        room = (self.w if below else right) - edge
        if room < f * 8 or not self.totals(d, edge, room, f, date, clock, panel, False, codes):
            self.totals(d, edge, room, f, date, clock, panel, True, codes)
        self.text(d, corner, self.foot - f * .1, about, f * .11, faint, anchor="rs")
        words = "   ".join(w for w in (more, source) if w)
        over = self.antenna(im, edge, self.foot - f * .06, f * .27) + f * .1 if radio else 0
        if radio and live:
            self.text(d, edge + over, self.foot - f * .1, "Live", f * .13, self.dim)
            over += d.textlength("Live", font=self.font(f * .13)) + f * .2
        over = 0 if below else over   # an upright screen has it below, in the corner
        self.fitted(d, edge + over, f * .86, words, f * .15, self.mark if "Code " in more else self.dim, room - f * .12 - over - (0 if codes or below else d.textlength(about, font=self.font(f * .11)) + f * .2))
        return im

    def totals(self, d, edge, room, f, date, clock, panel, stacked, codes):
        """Writes the row of numbers. stacked: the last 24 hours stand under each number, not beside it. False if the numbers would get too small."""
        # [name, now, in the last 24 hours or None, share of the width]
        counts = [[*c, .215 if "/" in c[0] else .145] for c in panel.get("counts") or ()]
        parts = [[date, clock, None, .2], ["Tracking" if stacked else "Tracking now", str(panel["tracking"]), None, .105],
                 ["New types" if stacked else "New types today", str(panel["new_types"]), None, .125], *counts]
        if stacked and codes and room < f * 7:   # a code takes the room of one number
            del parts[2]
        whole, x, gap = sum(c[3] for c in parts) if counts else 1.0, edge, f * (.1 if stacked else .16)
        long = lambda words, px, bold=False: d.textlength(words, font=self.font(px, bold))
        spots = []
        for label, value, day, share in parts:
            spots.append((x, room * share / whole - gap, label, value, f"{day} in 24 h" if day else ""))
            x += room * share / whole
        # Names, numbers and small print each have one size along the row, so that it reads as one line. The clock may differ.
        small = lambda px, need: next((q for q in range(round(px), round(px * .55), -1) if need(q)), round(px * .55))
        name = small(f * .14, lambda q: all(long(label, q) <= wide for _, wide, label, _, _ in spots))
        under = small(f * .13, lambda q: all(long(past, q) <= wide * (1 if stacked else .72) for _, wide, _, _, past in spots))
        taken = lambda past: long(past, under) + f * .08 if past and not stacked else 0
        big = small(f * .28, lambda q: all(long(value, q, True) + taken(past) <= wide for _, wide, _, value, past in spots[1:]))
        if not stacked and big < f * .22:
            return False
        for n, (x, wide, label, value, past) in enumerate(spots):
            self.text(d, x, f * (.23 if stacked else .27), label, name, self.dim)
            self.fitted(d, x, f * (.52 if stacked else .59), value, big if n else f * .28, self.fg, wide, True)
            if past:
                self.text(d, x + (0 if stacked else long(value, big, True) + f * .08), f * (.69 if stacked else .59), past, under, self.dim)
        return True

    def fitted(self, d, x, base, words, px, fill, width, bold=False, anchor="ls"):
        """Writes smaller instead of cutting words off, because this line can hold a pairing code."""
        least = px * .5
        while px > least and d.textlength(words, font=self.font(px, bold)) > width:
            px -= 1
        self.text(d, x, base, words, px, fill, bold, width, anchor)

    def scope(self, s):
        """The whole radar picture, or a word of patience while the first one is being drawn."""
        im = self.live.whole(time.time(), not s.get("beamless"))
        return im or self.message("Warming up", "The scope is ready in a few seconds.")

    # ---- posters
    def boxes(self, count):
        """Where each flight goes: (left, top, width, height)."""
        tall = self.h - self.foot
        if self.classic or self.upright:
            return [(0, tall * i // count, self.w, tall * (i + 1) // count - tall * i // count) for i in range(count)]
        g = round(self.w / 120)
        wide = (self.w - g) // count   # the space around a card belongs to it, because its shadow falls there
        return [(g // 2 + i * wide, 0, wide, tall) for i in range(count)]

    def plan(self, size):
        if size not in self.plans:
            self.plans[size] = poster.layout(self.look, self.night, size, self.web)
        return self.plans[size]

    def fixed(self, p, size):
        """What a poster's still part depends on."""
        w = p.get("weather")
        return (size, p["hex"], p["flight"], p.get("airline"), p.get("kind"), p.get("new"), p.get("homebound"), p.get("outbound"), p["type_name"], p["picture"], poster.headline(p),
                poster.faces_right(p), str(p.get("route")), landmarks.find(poster.beyond(p)), poster.weather_words(p, self.look), w and w["wind"] // 8)

    def ready(self, rows, size, soon=()):
        """Starts drawing posters that are missing. True when all of rows can be shown."""
        missing, wanted = 0, {self.fixed(p, size) for p in (*rows, *soon)}
        for key in [k for k in self.jobs if k not in wanted]:   # flights that are no longer coming up
            self.jobs.pop(key).cancel()
        for n, p in enumerate([*rows, *soon]):
            key = self.fixed(p, size)
            if key in self.stills:
                self.stills.move_to_end(key)
                continue
            missing += n < len(rows)
            if not self.maker:
                if n < len(rows):
                    self.keep(key, self.smooth(self.plan(size).still(p)))
                    missing -= 1
            elif key not in self.jobs:
                try:
                    self.jobs[key] = self.maker.start(self.look, self.night, size, str(self.web), p, self.few)
                except Exception as e:   # this system can't start one; slower, but everything still works
                    log.warning("drawing inside the program: %s", e)
                    self.maker = None
            elif self.jobs[key].done():
                job = self.jobs.pop(key)
                try:
                    self.keep(key, Image.frombytes("RGB", size, job.result()))
                    missing -= n < len(rows)
                except Exception as e:   # the helper died or could not draw; do it here instead
                    log.warning("drawing outside the program failed: %s", e)
                    self.maker = None
        return not missing

    def smooth(self, im):
        return scope.blended(im) if self.few else im

    def keep(self, key, im):
        self.stills[key] = im
        while len(self.stills) > KEEP // 2:
            self.stills.popitem(last=False)

    def poster(self, p, size, only_live=False):
        """A finished poster. only_live gives just the lower part, where the numbers are."""
        plan, still = self.plan(size), self.stills[self.fixed(p, size)]
        im = still.copy()
        plan.live(im, p)
        return im.crop((0, self.low(size), *size)) if only_live else im

    def low(self, size):
        return self.plan(size).low

    def posters(self, s, rows):
        """Yields the flights as posters. Until new ones are drawn, the ones already on screen stay."""
        boxes = self.boxes(len(rows))
        size = boxes[0][2:]
        boxes = [b[:2] + size for b in boxes] if self.upright else boxes
        flights = [p for p in rows if p]
        if self.ready(flights, size, s.get("soon") or ()):
            self.last = flights
        elif self.last is None:
            yield "all", "drawing", (0, 0, self.w, self.h - self.foot), lambda: self.message(self.look["style"], "Drawing the first flights"), None
            return
        else:
            fresh = {p["hex"]: p for p in flights}
            self.last = [p if self.fixed(fresh.get(p["hex"], p), size) not in self.stills else fresh.get(p["hex"], p) for p in self.last][:len(rows)]
        for i, (p, box) in enumerate(zip(self.last, boxes)):
            plan = self.plan(size)
            self.flights[p["hex"]] = p
            fixed = (p["hex"], self.fixed(p, size), plan.top_live(p), p.get("quiet"), p.get("alert"))
            live = (poster.stats(p, self.look), poster.ends(p, self.look), poster.small_print(p, self.look),
                    (poster.details(p, self.look), (p.get("journey") or {}).get("points", [])[-1:]) if plan.s.dense else None)
            yield i, (*fixed, live), box, lambda p=p: self.poster(p, size), None if p.get("alert") else (self.low(size), fixed, lambda p=p: self.poster(p, size, True))
        for i in range(len(self.last), len(rows)):
            yield i, "empty", boxes[i], lambda: Image.new("RGB", size, self.bg), None

    def frame(self, s, clock, date=""):
        """What _frame() says, with the recorder's bar in place of the status panel while it shows."""
        for part in self._frame(s, clock, date):
            if part[0] == "foot" and taped(s):
                bar = {**s["bar"], "note": s.get("notice") or s["bar"]["note"] or (s.get("alert") and f"{s['alert']['title']}: {s['alert']['name']}")}
                yield "foot", ("bar", clock, repr(bar)), part[2], lambda: tape.panel(self, bar, clock), None
            else:
                yield part

    def _frame(self, s, clock, date=""):
        """Yields (area, what it shows, (left, top, width, height), draw, part) for each area of the screen.

        part is (top, what the rest shows, draw) when only the lower part needs sending while the rest stays the same.
        """
        rows, tall = s["rows"], self.h - self.foot
        note, panel = None, s.get("panel") or {"tracking": 0, "new_types": 0, "latest_type": None, "codes": None}
        whole, foot = (0, 0, self.w, tall), (0, tall, self.w, self.foot)
        self.flights = {}
        by_radio = s.get("source") != "demo" and s.get("mode") not in ("demo", "online", "flightradar24")   # what the logbook and the stats count
        if s.get("logbook"):
            page = s["logbook"]
            yield "all", repr(page), whole, lambda: self.logbook(page), None
            if s.get("alert"):
                yield "foot", (clock, "alert", repr(s["alert"]), s.get("notice")), foot, lambda: self.alarm_panel(self.told(s), clock, False), None
                return
            back = s.get("notice") or "Showing the logbook. Back to live flights: Admin, then Logbook"
            yield "foot", (clock, date, repr(panel), back, by_radio), foot, lambda: self.footer(clock, date, panel, back, "", by_radio), None
            return
        if s["status"] == "starting":
            note = ("Starting up", "Flights appear in a few seconds.")
        elif s["status"] == "settings":
            note = ("Set your location", s.get("problem") or s.get("notice") or
                    "Turn off the Pi, put its SD card in a computer, and fill in flight-board.txt.")
        elif s.get("view") == "airport" and not s.get("field"):
            code, known = s.get("airport") or (None, None)
            note = ("No airport yet", "Add one on the phone: Admin, then Settings.") if not code else (f"No airport is called {code}", "Check its code on the phone: Admin, then Settings.") if known == "unknown" else (f"Looking up {code}", "This takes a moment.")
        elif s.get("day") or s.get("view") == "airport":
            pass   # history needs no radio
        elif s["status"] == "no_data":
            feeder = s.get("feeder")
            note = ("No aircraft data", s["problem"] if s.get("problem") else "Check that the USB receiver is plugged in, and the network connection." if not feeder else
                    "The receiver software on this Pi has stopped sending data." if feeder == "here" else f"The receiver at {feeder} is not answering. Check that it is on.")
        elif not self.live and not any(rows):
            note = quiet_sky(s, panel["tracking"])
        if note:
            self.last = None
            yield "all", note, whole, lambda: self.message(*note), None
        elif s.get("day"):
            self.last = None
            yield "all", repr(s["day"]) + (" turned" if s.get("turned") else ""), whole, lambda: self.stats(s["day"], s.get("turned")), None
        elif self.live:
            self.live.take(s["field"] if self.live.kind == "airport" else {**s["radar"], "covered": self.tray_box()[0] if s.get("tray") and not self.upright else None}, time.time())
            yield "radar", "on", whole, lambda: self.scope(s), None
        elif not self.classic:
            yield from self.posters(s, rows)
        else:
            self.few_words = len(rows) > looks.ROOMY and not self.upright
            draw = self.line if self.few_words else self.row
            for i, (p, box) in enumerate(zip(rows, self.boxes(len(rows)))):
                if p:
                    self.flights[p["hex"]] = p
                    shows = (p["hex"], self.readings(p), p.get("quiet"), p.get("alert"), p.get("homebound"), p.get("outbound"), self.sky(p["altitude"]), p["picture"], p["type_name"], p["flight"],
                             p["airline"], p["registration"], p["speed_kind"], p.get("nearest"), p.get("farthest"), str(p["route"]), str(p.get("airport")), p["route_state"], p.get("new"), p.get("kind"))
                    yield i, shows, box, lambda p=p, h=box[3]: draw(p, h), None
                else:
                    yield i, "empty", box, lambda h=box[3]: Image.new("RGB", (self.w, h), self.bg), None
        if s.get("alert"):
            yield "foot", (clock, "alert", repr(s["alert"]), s.get("notice")), foot, lambda: self.alarm_panel(self.told(s), clock, False), None
            return
        more = s["notice"] if s.get("notice") else "" if self.live or s.get("day") else counted(s)
        src = s.get("source") if s["status"] == "ok" else None
        source = {"receiver": "", "demo": "Demo: invented flights"}.get(src, f"Online data from {src}" if src else "")
        radio = by_radio if s.get("day") else src == "receiver"
        if s.get("view") == "airport" and s.get("field") and src != "demo":
            near = s["field"]
            radio, source = bool(near["heard"]) and src == "receiver", f"Online data from {near['source']}" if near["source"] else ""
        live = not s.get("recorded")   # the browser lays its own bar over a playback, so this panel stays
        yield "foot", (clock, date, repr(panel), more, source, live, radio), foot, lambda: self.footer(clock, date, panel, more, source, radio, live), None


    @staticmethod
    def told(s):
        """The alert, with the code for pairing a phone when that is wanted too."""
        return {**s["alert"], "note": ".  ".join(w for w in (s["alert"]["note"], s.get("notice")) if w)}


def taped(s):
    """True while the recorder's bar shows. An emergency that is going on now comes first."""
    return bool(s.get("bar")) and not (s.get("alert") and not s["alert"]["replay"])


def quiet_sky(s, tracking):
    """Why no flight is listed. It never says the sky is clear while aircraft are being heard. board.js says the same."""
    if not tracking:
        return "Clear skies", "No aircraft heard right now."
    heard = f"Hearing {tracking} aircraft"
    if s.get("show") == "overhead":
        return heard, f"None is within {s['radius_mi']:g} miles. To list them all, open Admin, then Display."
    return heard, "None has sent a position and height to list yet."


def counted(s):
    """Which page this is and how many flights are not on it."""
    where = f" within {s['radius_mi']:g} miles" if s.get("show") == "overhead" else ""
    if s["status"] != "ok" or not s.get("extra"):
        return ""
    return f"Page {s['page']} of {s['pages']}, {s.get('order', 'nearest')} first{where}" if s.get("turning") else f"{s['extra']} more{where}"


def quiet():
    os.nice(10)


def make_still(look, night, size, web, p, few=False):
    im = poster.layout(look, night, size, web).still(p)
    return (scope.blended(im) if few else im).tobytes()


def make_card(look, night, web, p):
    return jpeg(poster.phone_lane(look, night, web).still(p))


def jpeg(im):
    out = io.BytesIO()
    im.save(out, "JPEG", quality=85)
    return out.getvalue()


class Maker:
    """A second program that draws posters, so a slow drawing never holds up the numbers. A Pi 2 has four cores."""

    def __init__(self):
        self.pool, self.lock = None, threading.Lock()

    def run(self, job, *args):
        with self.lock:
            if not self.pool:
                self.pool = ProcessPoolExecutor(1, multiprocessing.get_context("spawn"), quiet)
            try:
                return self.pool.submit(job, *args)
            except RuntimeError:   # it stopped; start another next time
                self.pool = None
                raise

    def start(self, *args):
        return self.run(make_still, *args)


class Framebuffer:
    def __init__(self, name="fb0", facts="/sys/class/graphics", devices="/dev"):
        self.where = name, str(facts), str(devices)   # so another program can open the same one
        info = Path(facts) / name
        self.w, self.h = map(int, (info / "virtual_size").read_text().split(","))
        self.bits = int((info / "bits_per_pixel").read_text())
        self.stride = int((info / "stride").read_text())
        if self.bits not in (16, 32):
            raise SystemExit(f"This screen uses {self.bits}-bit color, which is not supported.")
        self.file = open(f"{devices}/{name}", "r+b", buffering=0)
        self.view = None
        try:   # the screen's own memory as a picture, which is several times faster than sending bytes
            memory = mmap.mmap(self.file.fileno(), self.stride * self.h)
            mode = "I;16" if self.bits == 16 else "RGBA"
            self.view = Image.frombuffer(mode, (self.w, self.h), memory, "raw", mode, self.stride, 1)
            self.view.readonly = 0
            self.view.paste(self.view.crop((0, 0, 1, 1)), (0, 0))
            if self.view.readonly:
                self.view = None
        except (OSError, ValueError, AttributeError) as e:
            log.info("sending the picture as bytes: %s", e)
            self.view = None

    turned = staticmethod(lambda im: im)
    at = staticmethod(lambda x, y, w, h: (x, y))

    def pack(self, im):
        return pack(im, self.bits)

    def put(self, x, y, packed):
        """Puts a packed image at x, y."""
        if self.view:
            self.view.paste(packed, (x, y))
            return
        raw, n, each = packed.tobytes(), packed.width * self.bits // 8, self.bits // 8
        if n == self.stride:
            os.pwrite(self.file.fileno(), raw, y * self.stride)
            return
        for i in range(packed.height):
            os.pwrite(self.file.fileno(), raw[i * n:(i + 1) * n], (y + i) * self.stride + x * each)


class Canvas:
    """A screen that is only a picture: for browsers, previews and tests."""

    def __init__(self, w, h):
        self.w, self.h, self.im = w, h, Image.new("RGB", (w, h))

    pack = staticmethod(lambda im: im)
    turned = staticmethod(lambda im: im)
    at = staticmethod(lambda x, y, w, h: (x, y))

    def put(self, x, y, packed):
        self.im.paste(packed, (x, y))


def pack(im, bits):
    """An RGB image in the screen's own format, 32-bit BGRX or 16-bit RGB565, as an image that can be cut and pasted."""
    if bits == 32:
        return Image.frombytes("RGBA", im.size, im.tobytes("raw", "BGRX"))
    if QUICK:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")   # newer versions of Pillow drop this, and then the longer way below is used
                return Image.frombytes("I;16", im.size, im.convert("BGR;16").tobytes())
        except (ValueError, KeyError, OSError):
            QUICK.clear()
    r, g, b = im.split()
    high = ImageChops.add(r.point(lambda v: v & 0xF8), g.point(lambda v: v >> 5))
    low = ImageChops.add(g.point(lambda v: (v & 0x1C) << 3), b.point(lambda v: v >> 3))
    return Image.frombytes("I;16", im.size, Image.merge("LA", (low, high)).tobytes())


class Layered:
    """Lets a tray lie over the screen. Everything else goes on being drawn, and what is under the tray is kept until it leaves."""

    def __init__(self, real):
        self.real, self.w, self.h = real, real.w, real.h
        self.tray, self.box, self.under = None, None, None
        self.told = lambda box: None   # the beam's program has to know what the tray covers

    def pack(self, im):
        return self.real.pack(im)

    turned = staticmethod(lambda im: im)
    at = staticmethod(lambda x, y, w, h: (x, y))

    def seen(self):
        """A copy of what the screen shows now, or None where its memory can't be read."""
        view = getattr(self.real, "view", None) or getattr(self.real, "im", None)
        return view.copy() if view else None

    def cover(self, box):
        """From now on this part of the screen, (left, top, right, bottom), belongs to the tray."""
        was, self.box = self.box, box
        self.told(box)
        if was is None:
            self.under = self.seen()
        elif self.under and was != box:   # only the strip that the tray no longer covers
            self.put(was[0], was[1], self.under.crop(was))

    def uncover(self):
        """True if what was under the tray is back. Otherwise the screen has to be drawn again."""
        box, under, self.box, self.under = self.box, self.under, None, None
        if box and under:
            self.real.put(box[0], box[1], under.crop(box))
        self.told(None)
        return bool(under)

    def put(self, x, y, packed):
        if not self.box:
            return self.real.put(x, y, packed)
        if self.under:
            self.under.paste(packed, (x, y))
        a, b, c, e = self.box
        right, low = x + packed.width, y + packed.height
        if right <= a or x >= c or low <= b or y >= e:
            return self.real.put(x, y, packed)
        top, bottom = max(y, b), min(low, e)
        for part in ((x, y, right, b), (x, e, right, low), (x, top, a, bottom), (c, top, right, bottom)):   # around the tray: above, below, left, right
            l, t, r, u = max(part[0], x), max(part[1], y), min(part[2], right), min(part[3], low)
            if l < r and t < u:
                self.real.put(l, t, packed.crop((l - x, t - y, r - x, u - y)))


class Turned:
    """Stands between the painter and a screen that hangs on its side or upside down."""
    HOW = {"portrait-left": Image.Transpose.ROTATE_90, "portrait-right": Image.Transpose.ROTATE_270, "upside-down": Image.Transpose.ROTATE_180}

    def __init__(self, out, how):
        self.out, self.how = out, how
        self.w, self.h = (out.h, out.w) if how.startswith("portrait") else (out.w, out.h)

    def pack(self, im):
        return self.out.pack(im)

    def turned(self, packed):
        return packed.transpose(self.HOW[self.how])

    def at(self, x, y, w, h):
        """Where something of this size goes on the real screen."""
        return {"portrait-left": (y, self.w - x - w), "portrait-right": (self.h - y - h, x), "upside-down": (self.w - x - w, self.h - y - h)}[self.how]

    def put(self, x, y, packed):
        self.out.put(*self.at(x, y, *packed.size), self.turned(packed))


MAKER = Maker()


class Screen:
    def __init__(self, out, web, maker=None):
        self.real, self.web, self.maker = out, web, maker
        self.glass = Layered(out)
        self.out, self.painter, self.key = self.glass, None, None
        self.tray = None   # (flight, what it shows, the live numbers) while one is open
        self.page = 1
        self.chosen, self.framed = None, None   # the flight chosen with a remote, and what is under the frame around it
        self.hurry = lambda: False   # True when somebody has pressed a key and waits for the next picture
        self.shown, self.tiles = {}, {}   # hex -> (box, packed image) of each flight on screen, in order
        self.marks, self.listen, self.told = {}, None, 0   # the signs on each flight and the alert. listen(then): who has been heard since then
        self.moved, self.moves = 0, []   # for browsers: how often flights have changed places, and how they did the last time
        self.sweep, self.listed = None, None   # the program that turns the beam, and the list beside the scope as it is on screen

    def wear(self, state):
        """Takes on the look that the state asks for."""
        look = looks.worn(state.get("look") or {}, state.get("view", "list"))
        key = tuple(look[n] for n in looks.SCREEN if n not in ("light", "view")), bool(state.get("night")), state.get("view", "list"), bool(state.get("alert")), taped(state) and (look["status_panel"] == "off" or self.glass.w < self.glass.h or look["screen"].startswith("portrait"))
        if key != self.key:
            self.key, how = key, look["screen"]
            self.still()
            self.out = self.glass if how == "landscape" else Turned(self.glass, how)
            self.shut()
            self.painter = Painter((self.out.w, self.out.h), self.web, look, bool(state.get("night")), self.maker, state.get("view", "list"), getattr(self.real, "bits", 32) == 16, bool(state.get("alert")), taped(state))
            self.beam_at = None
            if self.sweep and not (self.painter.live and self.painter.live.sweeping):
                self.sweep.stop()
                self.sweep, self.glass.told = None, lambda box: None
            self.shown, self.tiles, self.marks, self.framed = {}, {}, {}, None
            self.out.put(0, 0, self.out.pack(Image.new("RGB", (self.out.w, self.out.h), self.painter.bg)))   # clears the gaps between posters

    def update(self, state, clock, date=""):
        self.wear(state)
        areas = list(self.painter.frame(state, clock, date))
        flights = [(shows[0], area, shows, box, draw) for area, shows, box, draw, _ in areas if isinstance(area, int) and shows != "empty"]
        covered = any(a[0] == "all" for a in areas)
        if covered or not any(a[0] == "radar" for a in areas):
            self.still()
        if ("all" in self.shown) != covered:   # flights and messages cover each other
            self.shown = {"foot": self.shown.get("foot")}
            if not covered:
                self.out.put(0, 0, self.out.pack(Image.new("RGB", (self.out.w, self.out.h - self.painter.foot), self.painter.bg)))
        if flights and self.tiles and not covered and [f[0] for f in flights] != list(self.tiles):
            boxes, ahead = [a[2] for a in areas if isinstance(a[0], int)], state.get("page", 1) >= self.page
            if isinstance(self.real, Canvas):   # a browser lets them travel by itself
                was, now = {n: t[0] for n, t in self.tiles.items() if t}, {f[0]: f[3] for f in flights}
                self.moved, self.moves = self.moved + 1, [(*a, *b, *(now.get(n) or was[n])[2:], n in now) for n, a, b in paths(was, now, boxes, (self.out.w, self.out.h - self.painter.foot), ahead)]
        if flights and self.tiles and not covered and not isinstance(self.real, Canvas) and [f[0] for f in flights] != list(self.tiles):
            self.slide(flights, [a[2] for a in areas if isinstance(a[0], int)], state.get("page", 1) >= self.page)
        if [f[0] for f in flights] == [r["hex"] for r in state["rows"] if r]:   # new posters may still be on their way
            self.page = state.get("page", 1)
        self.tiles = {f[0]: self.tiles.get(f[0]) for f in flights}
        self.marks = {k: m for k, m in self.marks.items() if k in self.tiles or k == "foot" and state.get("alert") and not taped(state)}
        for hexid, mark in self.marks.items():
            mark["p"] = self.painter.flights.get(hexid, mark["p"])
        for area, shows, box, draw, part in areas:
            was = self.shown.get(area, self)
            if was == shows:
                continue
            self.shown[area] = shows
            tile = self.tiles.get(shows[0]) if isinstance(area, int) and shows != "empty" else None
            if part and tile and isinstance(was, tuple) and was[:len(part[1])] == part[1]:
                low = self.dress(shows[0], part[2](), part[0], tile[1].height)
                self.out.put(box[0], box[1] + part[0], low)
                tile[1].paste(low, (0, part[0]))
                self.blink()
                continue
            flight = isinstance(area, int) and shows != "empty"
            packed = self.dress(shows[0], draw()) if flight else self.out.pack(draw())
            self.out.put(box[0], box[1], packed)
            if flight:
                self.tiles[shows[0]] = box, packed
            if area == "foot" and state.get("alert") and not taped(state):
                self.marks["foot"] = {"p": None, "spots": [], "at": box[:2], "on": False, "red": (packed, self.out.pack(self.painter.alarm_panel(self.painter.told(state), clock, True)))}
            self.blink()

        self.chosen = state.get("chosen")
        self.point()
        self.lay(state.get("tray"))

    def point(self):
        """A frame around the flight that somebody has chosen with a remote. What lies under it is still in the finished pictures, so it goes without drawing anything again."""
        live, box, art = self.painter.live, None, None
        if self.chosen in self.tiles and self.tiles[self.chosen]:
            box, art = self.tiles[self.chosen]
        elif live and "radar" in self.shown and live.parts:
            row = next((r for r in live.parts["rows"] if r[0] == self.chosen), None)
            if row:
                box = row[1:]
        if self.framed and self.framed[0] != (self.chosen, box and tuple(box[:4])):
            for x, y, under in self.framed[1]:
                self.out.put(x, y, under)
            self.framed = None
        if not box:
            return
        x, y, w, h = (round(v) for v in box[:4])
        x, y = max(0, x), max(0, y)
        w, h, t = min(w, self.out.w - x), min(h, self.out.h - y), max(3, round(min(self.out.w, self.out.h) / 200))
        spots = (0, 0, w, t), (0, h - t, w, t), (0, t, t, h - 2 * t), (w - t, t, t, h - 2 * t)
        under = []
        for a, b, c, e in spots:
            if art:
                part = art.crop((a, b, a + c, b + e))
            else:
                part = self.out.pack(self.behind(x + a, y + b, c, e))
            under.append((x + a, y + b, part))
            self.out.put(x + a, y + b, self.out.pack(Image.new("RGB", (c, e), self.painter.mark)))
        self.framed = (self.chosen, tuple(box[:4])), under

    def behind(self, x, y, w, h):
        """A piece of the finished picture of a scope."""
        live = self.painter.live
        if live.scope:
            left, top = live.scope.side[:2]
            return live.parts["list"].crop((x - left, y - top, x - left + w, y - top + h))
        return live.parts["whole"].crop((x, y, x + w, y + h))

    def dress(self, hexid, im, top=0, tall=None):
        """A finished picture of a flight, ready for the screen: faded if it has been quiet, with the signs of the radio, and in red in an emergency.
        top: im is only what lies below this."""
        paint = self.painter
        p = paint.flights.get(hexid)
        if not p:
            return self.out.pack(im)
        gone = signs.FADES[p.get("quiet") or 0]
        if gone:
            im = Image.blend(im, Image.new("RGB", im.size, paint.bg), gone)
        mark = self.marks.get(hexid) if top else None
        kept = [one for one in mark["spots"] if one[2] < top] if mark else []
        mark = self.marks[hexid] = {"p": p, "spots": kept, "on": False, "state": mark and mark["state"] or (p.get("bars"), p.get("quiet"), False), "red": None}
        if p.get("bars"):
            for kind, x, y, h in paint.spots(p, (im.width, tall or im.height)):
                if y >= top:
                    art = signs.bars(0, h)[0]
                    x, y = max(0, min(x, im.width - art.width)), max(0, y)
                    mark["spots"].append((kind, x, y, h, im.crop((x, y - top, x + art.width, min(im.height, y - top + art.height)))))
            for kind, x, y, h, under in mark["spots"]:
                if y >= top:
                    im.paste(self.stamp(mark, h, under, mark["state"][2]), (x, y - top))
        if p.get("alert"):
            mark["red"] = tuple(self.out.pack(paint.alarmed(im, bright, p["alert"] == "drill")) for bright in (False, True))
            return mark["red"][0].copy()
        return self.out.pack(im)

    def stamp(self, mark, h, under, beat):
        """The gauge on what is behind it."""
        art, im = self.painter.sign(mark["p"], beat, h), under.copy()
        gone = signs.FADES[mark["p"].get("quiet") or 0]
        im.paste(art, (0, 0), art.getchannel("A").point(lambda v: round(v * (1 - gone))) if gone else art)
        return im

    def blink(self):
        """Shows on the flights in the list who has just been heard, and lets an alert flash."""
        now = time.time()
        heard = self.listen(now - signs.BRIGHT_S) if self.listen and self.marks else {}
        on = bool(int(now * 2 if self.listen else now) % 2)   # once a second is slow enough to be safe for everyone
        for hexid, mark in self.marks.items():
            tile = self.tiles.get(hexid)
            if mark["red"]:
                if on != mark["on"]:
                    mark["on"] = on
                    if hexid == "foot":
                        self.out.put(*mark["at"], mark["red"][on])
                    elif tile:
                        self.out.put(*tile[0][:2], mark["red"][on])
                        tile[1].paste(mark["red"][on], (0, 0))
                continue
            state = mark["p"].get("bars"), mark["p"].get("quiet"), hexid in heard
            if not tile or state == mark["state"]:
                continue
            mark["state"] = state
            for kind, x, y, h, under in mark["spots"]:
                packed = self.out.pack(self.stamp(mark, h, under, state[2]))
                self.out.put(tile[0][0] + x, tile[0][1] + y, packed)
                tile[1].paste(packed, (x, y))

    def shut(self):
        """Takes the tray away."""
        self.tray = None
        if self.glass.box and not self.glass.uncover():
            self.shown, self.tiles, self.beam_at = {}, {}, None   # draw everything again

    def lay(self, t):
        """Slides the tray in from the right, keeps its numbers current, and slides it out again."""
        if not t:
            if self.tray:
                self.move(False)
                self.shut()
            return
        paint, out = self.painter, self.out
        x, y, w, h = paint.tray_box()
        still = t["hex"], repr({k: v for k, v in t.items() if k not in ("live", "air", "lost", "photo_bytes")}), [k for k, _ in t["air"]], len(t.get("photo_bytes") or b"")
        live = repr((t["live"], t["air"], t["lost"]))
        if self.tray and self.tray[:2] == (still, live):
            return
        first = self.tray is None
        if first or self.tray[0] != still:
            im = paint.tray(t)
            im.paste(paint.tray_readings(t), (round(20 * w / 740), paint.readings_at))
            self.tray = still, live, out.pack(im)
            if first:
                self.move(True)
            else:
                self.on_top(x, y, self.tray[2])
        else:
            low = out.pack(paint.tray_readings(t))
            at = round(20 * w / 740), paint.readings_at
            self.tray[2].paste(low, at)
            self.tray = still, live, self.tray[2]
            self.on_top(x + at[0], y + at[1], low)

    def on_top(self, x, y, packed):
        self.real.put(*self.out.at(x, y, *packed.size), self.out.turned(packed))

    def move(self, coming):
        """The tray travels in or out. Each step covers or frees a strip, so what is behind it stays as it was."""
        x, y, w, h = self.painter.tray_box()
        steps = 1 if isinstance(self.real, Canvas) else 14
        for i in range(1, steps + 1):
            began, part = time.monotonic(), i / steps
            part = part * part * (3 - 2 * part)
            seen = max(1, round(w * (part if coming else 1 - part)))
            left, top = self.out.at(x + w - seen, y, seen, h)
            wide, tall = (h, seen) if self.painter.look["screen"].startswith("portrait") else (seen, h)
            self.glass.cover((left, top, left + wide, top + tall))
            self.on_top(x + w - seen, y, self.tray[2].crop((0, 0, seen, h)))
            if steps > 1:
                time.sleep(max(0, STEP_S - (time.monotonic() - began)))

    def still(self):
        """The beam's program draws nothing more until it is told to. What is on the screen may then be something else."""
        if self.sweep:
            self.sweep.hold()
            self.beam_at = None if self.beam_at == "away" else self.beam_at

    def apart(self, live):
        """The program that turns the beam, once it is ready. A radar without a beam, or a picture for a browser, needs none."""
        if not live.sweeping or not getattr(self.real, "where", None):
            return None
        if not self.sweep:
            self.sweep = sweep.Sweep(self.real.where)
            self.glass.told = self.sweep.cover
            self.sweep.cover(self.glass.box)
        return self.sweep if self.sweep.ready() else None

    def turn(self, until):
        """Keeps the radar moving until it is time for the next update."""
        live = self.painter.live if self.painter else None
        while self.marks and not (live and "radar" in self.shown) and time.time() < until and not self.hurry():
            self.blink()
            time.sleep(BLINK_S)
        while live and "radar" in self.shown and time.time() < until and not self.hurry():
            now, helper = time.time(), self.apart(live)
            self.blink()
            names = self.listen(self.told) if self.listen else {}
            self.told = max(names.values(), default=self.told)
            if self.beam_at == "away" and not helper:
                self.beam_at = None   # it is gone, so everything is drawn here again
            if helper:
                fresh = live.fresh()
                if live.parts and (fresh or self.beam_at != "away"):
                    if self.beam_at != "away":   # the first time, all of it. From then on the scope belongs to the other program
                        helper.hold()
                        self.out.put(0, 0, self.out.pack(live.whole(now)))
                        helper.go()
                        self.beam_at = "away"
                    elif live.parts["list"].tobytes() != self.listed:
                        self.out.put(*live.scope.side[:2], self.out.pack(live.parts["list"]))
                    self.framed = None
                    self.point()
                    self.listed = live.parts["list"].tobytes()
                    helper.show(live.parts, self.painter.look["screen"], (live.w, live.h), live.look)
                if names and self.beam_at == "away":
                    helper.flash(names)
                time.sleep(max(.01, min(BEAT_S, until - time.time())))
                continue
            live.flash(names, now)
            if live.fresh() or live.parts and self.beam_at is None:
                self.out.put(0, 0, self.out.pack(live.whole(now)))
                self.beam_at, self.framed = now, None
                self.point()
            elif live.sweeping and live.parts:
                x, y, im = live.turn(now, self.beam_at)
                self.out.put(x, y, self.out.pack(im))
                self.beam_at = now
            for x, y, im in live.sparks(now):
                self.out.put(x, y, self.out.pack(im))
            time.sleep(max(.01, BEAT_S - (time.time() - now)))

    def slide(self, flights, boxes, ahead):
        """Flights travel to their new places. Each step only moves finished pictures, so even a Pi 2 keeps up."""
        out, wide, tall = self.out, self.out.w, self.out.h - self.painter.foot
        now = {}
        for name, area, shows, box, draw in flights:
            now[name], self.shown[area] = (box, self.dress(name, draw())), shows
        for area in range(len(flights), len(boxes)):
            self.shown[area] = "empty"
        moves = []
        for name, a, b in paths({n: t[0] for n, t in self.tiles.items()}, {n: t[0] for n, t in now.items()}, boxes, (wide, tall), ahead):
            packed = (now.get(name) or self.tiles[name])[1]
            size = packed.size
            moves.append((out.turned(packed), out.at(*a, *size), out.at(*b, *size), name in now))
        left, top = out.at(0, 0, wide, tall)   # everything from here on is in the screen's own dots, however it hangs
        blank = out.turned(out.pack(Image.new("RGB", (wide, tall), self.painter.bg)))
        canvas, start, part = blank.copy(), time.monotonic(), 0
        while part < 1:
            began = time.monotonic()
            part = min(1, (began - start) / SLIDE_S)
            eased = part * part * (3 - 2 * part)   # sets off and arrives gently
            canvas.paste(blank, (0, 0))
            for packed, a, b, stays in moves:
                if part == 1 and not stays:   # a rounded edge of it could still peek in
                    continue
                canvas.paste(packed, tuple(round(p + (q - p) * eased) - edge for p, q, edge in zip(a, b, (left, top))))
            self.glass.put(left, top, canvas)
            time.sleep(max(0, STEP_S - (time.monotonic() - began)))
        self.tiles = now


def paths(old, new, boxes, size, ahead=True):
    """How flights travel when the list changes: [(flight, from, to)], in the order to draw them.

    old and new say where each flight was and will be. Those on both simply move. Flights that come before all of these
    enter or leave at the near end, those after them at the far end, side by side. One in the middle comes in from the
    side and goes out at the other. With nothing in common the whole page moves on, or back if ahead is False.
    """
    i = 0 if len({b[0] for b in boxes}) > 1 else 1   # posters stand side by side, rows above each other
    step = boxes[1][i] - boxes[0][i] if len(boxes) > 1 else size[i]
    spots, both = [b[i] for b in boxes], [n for n in new if n in old]
    out = []

    def away(names, places, coming):
        for k, name in enumerate(names):
            if name in both:
                continue
            at = list(places[name][:2])
            home, before, after = tuple(at), names[:k], names[k:]
            if not both:
                at[i] += size[i] if ahead == coming else -size[i]
            elif not any(n in both for n in before):
                at[i] -= step * next(m for m, n in enumerate(names) if n in both)
            elif not any(n in both for n in after):
                at[i] += step * (len(spots) - 1 - max(m for m, n in enumerate(names) if n in both))
            else:
                at[1 - i] = size[1 - i] if coming else -places[name][3 - i]
            yield (name, tuple(at), home) if coming else (name, home, tuple(at))

    out += away(list(old), old, False)
    out += away(list(new), new, True)
    return out + [(n, tuple(old[n][:2]), tuple(new[n][:2])) for n in reversed(both)]   # the nearest on top


def words_for(now, look):
    clock = now.strftime("%H:%M") if (look or {}).get("clock_hours") == "24" else now.strftime("%I:%M %p").lstrip("0")
    return clock, f"{now:%A, %B} {now.day}"


class Pictured:
    """The board as one picture, for wide browsers when a decade style is on. Drawn only while somebody looks."""
    SIZES, FRESH_S = {"wide": (1600, 900), "tall": (900, 1600), "tablet": (1200, 1600), "phone": (900, 1800)}, .9

    def __init__(self, web):
        self.web, self.lock, self.key, self.screen, self.at, self.made, self.beam = web, threading.Lock(), None, None, 0, b"", None
        self.live = None

    def get(self, state, shape="wide"):
        with self.lock:
            look = looks.tidy(state.get("look") or {})
            size = self.SIZES["tall" if shape == "wide" and look["screen"].startswith("portrait") else shape]
            if size == self.key and time.time() - self.at < self.FRESH_S:
                return self.made, self.beam, self.live
            if size != self.key:
                self.key, self.screen = size, Screen(Canvas(*size), self.web, MAKER)
            state = {**state, "beamless": True, "tray": state.get("tray") if shape == "wide" else None}   # the browser turns the beam itself, which is smoother, and a phone has its own tray
            self.screen.update({**state, "look": {**look, "screen": "landscape"}, "notice": None, "chosen": None, "bar": None}, *words_for(datetime.now(), look))
            live = self.screen.painter.live
            if live and "radar" in self.screen.shown:
                for _ in range(80):   # the first picture takes a moment
                    if live.fresh() or live.parts:
                        break
                    time.sleep(.1)
                if live.parts:
                    self.screen.glass.put(0, 0, live.whole(time.time(), False))
                    live.lamps = set()
                    if any(one[3] for one in live.parts["spots"].values()):   # an emergency
                        full, live.parts = live.parts, {**live.parts, "lit": live.parts["lit" if not live.sweeping else "faded"]} if live.scope else live.parts
                        for x, y, im in live.sparks(time.time(), True):
                            self.screen.glass.put(x, y, im)
                        live.parts = full
            self.beam = live and "radar" in self.screen.shown and live.beam_box(size[1]) or None
            self.made, self.at = jpeg(self.screen.real.im), time.time()
            self.live = self.lively(look, size)
            return self.made, self.beam, self.live

    def lively(self, look, size):
        """What a page needs to show each transmission itself, and to let flights travel to their new places. Everything in shares of the picture."""
        paint, (w, h), out = self.screen.painter, size, []
        share = lambda x, y, a, b: [round(x / w, 4), round(y / h, 4), round(a / w, 4), round(b / h, 4)]
        worn = looks.worn(look, paint.view)
        if paint.live and "radar" in self.screen.shown and paint.live.parts and look["radio_signs"] == "on":
            left, top = paint.live.scope.disc[:2] if paint.live.scope else (0, 0)
            era = {**worn, "style": scope.skin_for(look, paint.view)} if paint.view != "airport" else worn
            out = [[k, *share(left + x, top + y, *signs.bars(0, h)[0].size), signs.named("lamp", era, False, level, True, h, color, back)]
                   for k, (*_, lamp) in paint.live.parts["spots"].items() if lamp for x, y, h, level, color, back in [lamp]]
        for key, mark in self.screen.marks.items():
            tile = self.screen.tiles.get(key)
            for kind, x, y, tall, under in mark["spots"] if tile and not mark["red"] else ():
                if not mark["p"].get("quiet"):
                    out.append([key, *share(tile[0][0] + x, tile[0][1] + y, *under.size), signs.named(kind, worn, paint.night, mark["p"].get("bars"), True, min(200, tall))])
        touch = [[k, *share(*tile[0])] for k, tile in self.screen.tiles.items() if tile]   # where each flight can be tapped
        if paint.live and "radar" in self.screen.shown and paint.live.parts:
            left, top = paint.live.scope.disc[:2] if paint.live.scope else (0, 0)
            touch = [[k, *share(*box)] for k, *box in paint.live.parts["rows"]] + [[k, *share(left + x - r, top + y - r, 2 * r, 2 * r)] for k, (x, y, r, *_) in paint.live.parts["spots"].items()]
        moves = [[*share(a, b, c, d), *share(e, f, 0, 0)[:2], int(new)] for a, b, c, d, e, f, new in self.screen.moves]
        return {"signs": out, "touch": touch, "moved": self.screen.moved, "moves": moves, "foot": round(paint.foot / h, 4), "back": "rgb(%d %d %d)" % paint.bg}


class Cards:
    """The pictures of flights for phones. Each is drawn once, by the helper program."""

    def __init__(self, web):
        self.web, self.lock, self.made = web, threading.Lock(), OrderedDict()

    def dress(self, state):
        """Adds what a phone needs to show the flights in the chosen style. The rows are copies, so the display sees none of it."""
        look = looks.tidy(state.get("look") or {})
        rows = [p and {**p, "card": {**poster.phone_words(p, look), "key": self.key(p, look, state["night"]), "signs": self.signs(p, look, state["night"])}} for p in state["rows"]]
        return {**state, "rows": rows, "theme": poster.phone_theme(look, state["night"])}

    def signs(self, p, look, night):
        """The gauge for a phone's lane: at rest, and with a transmission."""
        return {"bars": [signs.named("bars", look, night, p["bars"], beat) for beat in (False, True)]} if p.get("bars") else None

    @staticmethod
    def sign(ask):
        """One of the signs of the radio, as a PNG, or None."""
        return signs.png(ask)

    def key(self, p, look, night):
        w = p.get("weather")
        seen = (p["hex"], p["flight"], p.get("airline"), p.get("kind"), p.get("new"), p.get("homebound"), p.get("outbound"), p["type_name"], p["picture"], poster.headline(p), poster.faces_right(p), str(p.get("route")), landmarks.find(poster.beyond(p)),
                poster.weather_words(p, look), w and w["wind"] // 8, night, [look[k] for k in ("style", "mode", "palette", "weather", "new_pill", "kind_pill", "temperature_unit")])
        return hashlib.sha1(repr(seen).encode()).hexdigest()[:12]

    def get(self, state, key):
        look = looks.tidy(state.get("look") or {})
        with self.lock:   # one at a time: a second phone waits for the same picture and finds it ready
            if key not in self.made:
                p = next((p for p in state["rows"] if p and self.key(p, look, state["night"]) == key), None)
                if not p:
                    return None
                self.made[key] = MAKER.run(make_card, look, state["night"], str(self.web), p).result(60)
                while len(self.made) > KEEP // 2:
                    self.made.popitem(last=False)
            self.made.move_to_end(key)
            return self.made[key]


def run(board, web, out=None):
    screen = Screen(out or Framebuffer(), web, MAKER)
    screen.listen = lambda then: board.pulses.since(then) if board.cfg["look"]["radio_signs"] == "on" else {}
    screen.hurry = board.redraw.is_set
    while True:
        board.redraw.clear()
        started = time.time()
        shown = board.shown()
        screen.update({**shown, "notice": board.notice}, *words_for(datetime.now(), shown.get("look")))
        board.drawing = True
        screen.turn(started + 1)
        board.redraw.wait(max(.02 if screen.painter.live else .2, 1 - (time.time() - started)))
