# Add something of your own

You can teach the board new tricks with a few lines of Python. Nothing has to be installed.

- [Choose a way](#choose-a-way)
- [Your first plugin](#your-first-plugin)
- [Your first helper](#your-first-helper)
- [What a flight contains](#what-a-flight-contains)
- [What the board answers](#what-the-board-answers)
- [Change the board itself](#change-the-board-itself)
- [Good manners](#good-manners)
- [Share it](#share-it)

## Choose a way

| Way | What it is | Choose it to |
|---|---|---|
| **Plugin** | A file in `plugins/`. The board runs it once a second, with the flights on screen | Keep a list, send a message, switch something on |
| **Helper** | A program of your own that asks the board what is on screen | Use another computer, another language, or anything slow or large |
| **Change to the board** | An edit to the board's own files | Add a view, a style or a source of data |

Start with a plugin or a helper. Both stay when the board updates itself. A change to the board's own files does not: see [Change the board itself](#change-the-board-itself).

Three examples are ready to copy, in `plugins/examples/`:

| File | What it does |
|---|---|
| `note_rare.py` | Plugin. Writes military flights and rare types in a text file |
| `send_alert.py` | Plugin. Sends a message to a web address when a military flight is near. Off until you fill in an address |
| `nearest_flight.py` | Helper. Prints the nearest flight, and can speak it |

## Your first plugin

### 1. Write it

On your computer, in the board's folder, save this as `plugins/my_first.py`:

```python
import logging

log = logging.getLogger("board.plugins.my_first")
seen = set()


def on_flights(flights, config):
    for f in flights:
        if f["hex"] not in seen:
            seen.add(f["hex"])
            log.info("%s is on screen, %.1f miles away", f["flight"], f["distance"])
```

`on_flights` is the only name the board looks for. `flights` is the list of flights on the page that is showing, not everything the radio hears. `config` holds the board's settings.

### 2. Try it with invented flights

```bash
python3 -m board --demo
```

Within a few seconds you see lines like these:

```
INFO board.plugins: plugin my_first loaded
INFO board.plugins.my_first: DL 295 is on screen, 5.2 miles away
```

Plugins are read only at the start. After each change, press Ctrl+C and start the board again.

A plugin with a mistake can't stop the board. If it can't be loaded, the message says `plugin my_first was skipped`. If it fails while running, the message says `plugin board_plugin_my_first failed in on_flights`, and it is tried again a second later. The lines below that say what went wrong.

### 3. Put it on the Pi

Change `pi` and `flightpi` to your own names. First copy the file over:

```bash
scp plugins/my_first.py pi@flightpi.local:/tmp/
```

Then sign in to the Pi with `ssh pi@flightpi.local` and run these there. The first one puts the file in place with the right owner:

```bash
sudo install -o flightboard -g flightboard -m 644 /tmp/my_first.py /opt/flight-board/plugins/
```

```bash
sudo systemctl restart flight-board
```

```bash
journalctl -fu flight-board
```

The last one shows the messages as they come. Press Ctrl+C to leave it. The board restarts in place; the Pi does not.

To remove a plugin, delete its file from `/opt/flight-board/plugins` and restart the board.

### What updates keep

- Every file directly in `plugins/` is kept, including text files that a plugin writes there.
- **Folders inside `plugins/` are not kept.** Keep a plugin in one file. `plugins/examples/` is replaced by the new version's examples, so change a copy, not the original.
- If a new version brings a file with the same name as yours, its file wins. Choose a name that is clearly your own.
- Files are copied when the update starts its tests. Lines that a plugin writes between then and the changeover, usually a few minutes, are lost.

## Your first helper

The board answers at `/api/board` with everything on screen, as JSON. Try it while the demo is running:

```bash
curl -s http://127.0.0.1:8090/api/board
```

### 1. Run the example

On the same computer as the board:

```bash
python3 plugins/examples/nearest_flight.py
```

```
Southwest Airlines, WN 1467, Boeing 737-800, from Atlanta to Chicago, 2.7 miles away
```

From another computer at home, name the board:

```bash
python3 nearest_flight.py http://flightpi.local:8090
```

Add `--say say` on a Mac to hear it. On Linux, use `--say espeak` if that program is installed.

### 2. If the board doesn't answer

- It answers only devices on your home network.
- Ask for it by number (`http://192.168.1.20:8090`), by a name without a dot (`http://flightpi:8090`), or by a name that ends in `.local`. Any other name gets error 403, even at home.
- With `web_page` set to `off`, only programs on the Pi itself get an answer.
- It is away for a moment during a restart or an update. Wait and ask again, as the example does.

Asking every 5 seconds is plenty. The board's own data changes once a second at most.

### 3. Run it on the Pi by itself

Do this on the Pi. A helper outside `/opt/flight-board` is never touched by updates.

1. Copy the program to a place of its own:

   ```bash
   sudo install -m 755 /opt/flight-board/plugins/examples/nearest_flight.py /usr/local/bin/nearest-flight
   ```

2. Create the service:

   ```bash
   sudo nano /etc/systemd/system/nearest-flight.service
   ```

   Paste this, then press Ctrl+O, Enter and Ctrl+X:

   ```ini
   [Unit]
   Description=Announce the nearest flight
   After=flight-board.service

   [Service]
   DynamicUser=yes
   ExecStart=/usr/bin/python3 /usr/local/bin/nearest-flight
   Restart=always
   RestartSec=30
   Nice=10

   [Install]
   WantedBy=multi-user.target
   ```

   `DynamicUser` gives it an account with no rights of its own. `Nice` lets the board go first.

3. Start it now and at every start:

   ```bash
   sudo systemctl daemon-reload
   ```

   ```bash
   sudo systemctl enable --now nearest-flight
   ```

4. Read what it says:

   ```bash
   journalctl -fu nearest-flight
   ```

To stop it for good, run `sudo systemctl disable --now nearest-flight` and delete the two files.

## What a flight contains

Plugins and `/api/board` give the same fields. `None` in Python is `null` in JSON. It means **not known**, so check before you use a value.

### Always there

| Field | Example | Meaning |
|---|---|---|
| `hex` | `ADD66C` | The aircraft's own number. Use it to recognize an aircraft |
| `flight` | `DL 2802` | What the board shows: flight number, else callsign, else registration, else `hex` |
| `type_name` | `Boeing 717-200` | `Type not known yet` when it isn't |
| `shape` | `jet` | `jet`, `light` or `helicopter` |
| `distance` | `3.1` | Miles from you |
| `bearing` | `320.4` | Direction from you, in degrees |
| `lat`, `lon` | `33.7`, `-84.4` | Where it is |
| `altitude` | `11500` | Feet |
| `ground` | `False` | Flights on the ground are not listed |
| `nearest` | `True` | The nearest one. `False` for all when only one is heard |
| `speed_kind` | `ground` | `airspeed` or `ground`: which speed was sent |
| `route_state` | `known` | `known`, `waiting` (still looking), `unknown`, or `private`, `military` or `police`, which have no route to look up |
| `more` | | See below |

### Can be `None`

| Field | Example | `None` when |
|---|---|---|
| `callsign` | `DAL2802` | It hasn't been sent |
| `airline` | `Delta Air Lines` | There is no airline or owner to name, as for many private aircraft |
| `kind` | `commercial` | It is too soon to tell. Otherwise `commercial`, `private`, `military` or `police` |
| `type`, `registration` | `B712`, `N991AT` | Not sent and not in the lists |
| `model`, `built`, `year`, `owner` | | Not in the aircraft lists. Always `None` in the demo |
| `rate` | `-900` | Feet per minute, not sent |
| `track` | `142` | Direction of flight in degrees, not sent |
| `speed` | `312` | Knots, not sent |
| `category` | `A3` | Size class, not sent |
| `signal`, `messages` | `-18.2`, `540` | The source doesn't tell. Always `None` in the demo |
| `route` | see below | See `route_state` |
| `airport` | `{"code", "name", "way"}` | There is a route, or it wasn't seen low at one of your airports |
| `picture` | `art/B712-DAL.webp` | There is no picture. A path under `web/` |

`route` looks like this. `home` is true for an airport on your list. `city`, `country` and `flag` can be `None`:

```json
{"origin": {"code": "BNA", "city": "Nashville", "lat": 36.1, "lon": -86.7, "country": "us", "flag": null, "home": false},
 "destination": {"code": "ATL", "city": "Atlanta", "lat": 33.6, "lon": -84.4, "country": "us", "flag": null, "home": true}}
```

`more` holds what only some aircraft send, and every part can be `None`: `age` (seconds since it was heard), `ias`, `mach`, `squawk`, `selected` (the altitude set in the cockpit), `wind`, `wind_from`, `oat` (outside temperature, Celsius), `toward`, `gps`, `placed` and `from`. A part can also be missing, so read it with `f["more"].get("squawk")`.

### Only in `/api/board`

The board adds these after the plugins have run:

| Field | Meaning |
|---|---|
| `new` | True for a type that was never heard before |
| `journey` | `way` (`arriving`, `departing`, `passing` or `None`), `took_off`, `lands` and `first` (seconds since 1970, or `None`), `messages`, and `points`: a list of `[time, altitude, signal]` |
| `weather` | `{"sky", "c", "wind"}` at the destination, or `None` |
| `more.closest` | The nearest it has been, in miles |
| `bars`, `quiet` | Signal strength from 1 to 5, or `None`, and how far it has faded, from 0 (just heard) to 5 |
| `homebound`, `outbound` | The code of your airport that it is going to, or came from, or `None` |
| `alert` | `True` for an emergency (squawk 7700), `"drill"` for a practice alert, else `None`. The part `alert` beside `rows` has the words on the display |
| `nearest`, `farthest`, `fastest`, `slowest` | `True` for the one flight that is. A part can be missing |

## What the board answers

These are the parts of `/api/board` that are meant for you. The rest serves the board's own web page and may change.

| Part | Meaning |
|---|---|
| `rows` | The flights on screen. **A free place is `null`**, so skip those |
| `status` | `ok`, `starting`, `no_data` (nothing comes from the receiver) or `settings` (no location yet). Trust `rows` only with `ok` |
| `source` | Where the data comes from: `receiver`, `demo`, or the name of a website |
| `page`, `pages`, `extra` | Which page is up, how many there are, and how many flights don't fit |
| `view` | What the display shows: `list`, `radar`, `airspace`, `airport` or `stats` |
| `night` | True while the night colors are on |
| `order`, `show`, `radius_mi` | The settings for the flight list |
| `panel` | `tracking` (aircraft heard now), `new_types`, `latest_type`, and `counts`: a list of [name, now, in the last 24 hours] |
| `version` | The board's version |

While the board is starting or has no location, some parts are missing. Read them with `.get()`.

## Change the board itself

An automatic update replaces the board's own files, and your changes with them. On a Pi, set `auto_update = off` in `flight-board.txt`, or [publish your own version](README.md#publish-your-own-version) and let your boards update from that.

The code uses Python and Pillow only. It has to stay quick on a Raspberry Pi 2. The table in [README.md](README.md#change-or-extend-it) says which file does what.

### Add a view

The airport view is the best one to copy: `board/airfield.py` gathers its facts and `board/fieldview.py` draws it.

1. **Name it.** In `board/look.py`, add it to `"view"` in `CHOICES`. Add it to `VIEWS` as well if it should take turns with the others, and to `_pick()` in `board/surprise.py` if **Surprise me** may show it.
2. **Gather its facts.** Write a new file in `board/`, without any drawing. Call it from `Board.step()` in `board/__main__.py` and put the result in `self.state`.
3. **Keep large facts off the web page.** `/api/board` sends all of `self.state` except the names left out in `do_GET`. Add yours there if it is large or private.
4. **Draw it.** In `board/direct.py`, `Painter.frame()` decides what fills the screen. For a still picture, add a branch beside the one for `s.get("day")`, which draws the stats. For a view with moving aircraft, make a class based on `View` in `board/scope.py`, add it to `make()` there, and add its name to the lists of views in `Painter.__init__`.
5. **Add it to the phone.** In `web/admin/index.html`, add it to `PARTS` and `THE` (words), `VIEW` (its small drawing) and `OPTIONS` (its settings under **Style & options**). A browser shows the new view by itself, as a picture.
6. **Look at it** at 1920x1200, 1200x1920, 768x1024 and 375x812.
7. **Add a test** to `tests/test_board.py`, then [run them all](#test-a-change).

### Add a style or a set of colors

1. In `board/look.py`, add the colors' name to `PALETTES`. A new style also goes in `ERAS`, with a short code of its own.
2. Give it colors. For a set of colors, that is `SHIFTS` in `board/scenery.py`. The 1970s have their own table there, `SEVENTIES`.
3. A new style needs an entry for its code in every table that has one per style: `FACE`, `PLAIN`, `PAPER`, `NIGHTS`, `STRIPES`, `ACCENT` and `BACKS` in `board/poster.py`, those in `board/scenery.py`, `ST` and `SUNS` in `board/sky.py`, and `SKINS` in `board/scope.py`. Search for `"20"` and `2020s` to find every place.
4. Make the sample pictures. A test fails without them:

   ```bash
   python3 tools/make-style-pictures.py
   ```

5. Look at the flight list, radar, 3D airspace and stats, by day and by night, wide and upright.

### Add a city

Casual posters show a landmark of the city where the flight goes, or where an arrival comes from. A city without one gets a small, medium or large skyline. `LARGE` and `MEDIUM` in `board/landmarks.py` list the airports of the bigger cities; every other airport counts as a small town.

1. **Give it a line** in `CITIES` in `board/landmarks.py`: its airport codes, the drawing, the land (`city`, `beach`, `mount` or `desert`), then the city and its symbol. An airport may stand on one line only, so take it off its old line. Several cities may share a drawing.

   ```text
   GRQ; tulip; city; Groningen: tulip
   ```

2. **Draw it**, if no drawing fits, as a function in `board/drawings.py`. It stands on the ground at 0, is about 1 tall and has its middle at 0. Letters take the place of colors, because each style has its own: the top of that file lists them.

   ```python
   def tulip(a):
       a.b("s", 0, 0, .05, .6)                               # stem: middle, lower edge, width, height
       a.two(lambda: a.p("s", 0, .05, .3, .45, .12, .1))     # a leaf and its mirror image
       a.p("a", -.22, .95, -.2, .6, 0, .5, .2, .6, .22, .95, .1, .8, 0, 1, -.1, .8)
       a.tower("b", -.6, .3, .5)                             # a building with windows, far behind
       a.tower("b", .6, .3, .4)
   ```

3. **Look at it** in all seven styles, by day and by night. Only the upper three quarters are sure to show above the plane, so put what people know the city by up there. Use no company logos and no real people.
4. [Run the tests](#test-a-change). They draw every landmark in every style.

### Add a source of data

If your receiver software writes an `aircraft.json` in the format of readsb or dump1090, no code is needed: see [Receiver](HELP.md#receiver).

1. **Ask for the right area.** If your source can limit its answer to a place, call `area(self.cfg)` from `board/area.py` before each request. It returns `lat`, `lon` and `miles`, the distance from the middle to the edge, with the owner's choice already in it. `read_online()` shows how.
2. **Read it.** In `board/feeds.py`, write a function like `read_receiver()`. It returns `parse(records)`. `parse()` in `board/aircraft.py` lists the names it understands, so translate your records to those.
3. **Choose it.** Add a branch to `Feed._fetch()` that returns a name for the source and the aircraft.
4. **Allow it.** Add its name to the check of `[data] source` in `board/__main__.py`.
5. **Decide what it counts for.** The logbook takes only `receiver` and `demo`, so that it holds what your own radio heard. Leave an online source out of it.
   **A service with a key**, such as FlightAware, goes in a file of its own. `board/fr24.py` is the example: a class with `fetch(lat, lon, miles)`, settings in a section of `config.example.toml`, and a limit on what it spends. Add the class to `KEYED` in `board/feeds.py`, check its settings in `load_config()`, and add its name to the sources that are not a radio in `board/direct.py` and `web/board.js`.
6. **Test it** with a saved example of its data, not with the network.

### Test a change

```bash
python3 -m unittest
```

Every test must pass. Boards run the same tests before they accept an update, so a test may never use the network or read the owner's settings.

## Good manners

- **Be quick.** The board waits for `on_flights`. Stay well under a tenth of a second. Anything that can take longer, such as the internet, a speaker or a large file, belongs in a thread. `send_alert.py` shows how.
- **Only look.** A plugin gets the board's own flights, so a changed field shows on the display and can end up in the logbook for good. Leave them as they are.
- **Don't invent data.** If something is `None`, leave it out or say that it isn't known.
- **Expect repeats.** The same flight comes again every second. Remember what you have already handled, by `hex`.
- **Keep keys to yourself.** A web address with a secret in it is a password. Fill it in only in the copy that you use, and never put it in a message or a log.
- **Remember where home is.** `config["location"]` is your home. So is any `lat` and `lon` together with `distance` and `bearing`. Don't send or publish those.
- **Never open a port to the internet**, for the board or for a helper. To get word when you are out, let the plugin send a message out, as `send_alert.py` does.

### Send alerts to your phone

`send_alert.py` works with any service that takes a plain text message at a web address, such as [ntfy](https://ntfy.sh).

1. Copy `plugins/examples/send_alert.py` to `plugins/`.
2. In that copy, fill in `ADDRESS` and set `ON` to `True`. On a public service, anyone who knows the address can read along, so make it long and hard to guess.
3. Restart the board.

## Share it

1. Try it with `python3 -m board --demo`, and then for a day with real flights.
2. Take out keys, addresses, your location and any lists it wrote.
3. Say at the top of the file what it does and what to fill in. Leave anything that sends data off until somebody turns it on.
4. Share that one file.

**Your own plugins stay out of a shared kit.** `card/make-kit.sh` packs only the plugins that come with the board. `tools/publish.sh` packs what you have committed to git, so don't commit one with a key in it.

Before you use somebody else's plugin, read it. It can do everything the board can, including reading your location.
