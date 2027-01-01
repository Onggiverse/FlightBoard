# Flight board

Shows the planes over your house on a display, using a Raspberry Pi and a small antenna.

| You want to | Go to |
|---|---|
| Build one, step by step | **[Build guide](BUILD.md)**: [parts](BUILD.md#1-what-you-need), [where to buy](BUILD.md#2-where-to-get-it), [Pi setup](BUILD.md#3-set-up-the-pi), [assembly](BUILD.md#4-put-it-together), [first start](BUILD.md#5-first-start) |
| Install it on a Pi you already have | [Install](#install) |
| Use the receiver you already have | [Without a second radio](BUILD.md#use-a-receiver-you-already-have) |
| Check that your Pi or dongle works | [Compatibility](#compatibility) |
| Use it, change it or fix it | **[Help guide](HELP.md)**: [remote and look](HELP.md#display), [flight details](HELP.md#flight-details), [logbook](HELP.md#logbook), [updates](HELP.md#updates), [troubleshooting](HELP.md#troubleshooting) |
| Work on the code | [Build it yourself](#build-it-yourself), [Change or extend it](#change-or-extend-it) |
| Reuse or share it | [License](#license) |

This is a copy of [MikeBengtson/flight-board](https://github.com/MikeBengtson/flight-board) with two additions: [choose the area on the map](#choose-the-area-on-the-map), and [Flightradar24](#use-flightradar24-instead-of-a-radio) as a source of flights. It installs and updates from this repository, not from the original.

## What it shows

Choose what fills the display from the [remote](#phone-remote) on your phone. The pictures show the board as it is now, with made-up flights around Atlanta.

### Board

![Five flights as travel posters, each with its picture, flight number, make and model, route, distance, altitude, heading and speed](guide/board.jpg)

Every flight your antenna can place is listed, and each new one slides in ahead of the others. Each has the aircraft in its airline's colors when there is a picture, its make and model, distance, altitude, direction, speed, flight number, and where it came from and is going. The panel along the bottom counts what you hear now and heard in the last 24 hours, with the arrivals and departures of your home airport. The flights come from your own antenna. The internet adds only supporting details such as routes, owners and weather. [More about the board](HELP.md#each-flight)

### Radar

![A round radar scope with a turning beam and labeled aircraft, next to a list of the same flights](guide/radar.jpg)

Aircraft around your home, with north at the top. Each label has altitude, speed, heading and type, and the list beside it says the same in full, with each airline's tail. [More about the radar](HELP.md#radar-and-3d-airspace)

### 3D airspace

![The sky from a tilt, with each aircraft on a post as tall as its altitude](guide/airspace.jpg)

The same sky from a tilt. The taller the post, the higher the plane, and the arrow on the ground shows where it is headed. The list beside it has every flight, nearest first. [More about the 3D airspace](HELP.md#radar-and-3d-airspace)

### Stats

![Counts and graphs of the last 24 hours: aircraft each hour, top models, kinds, top airlines and destinations](guide/stats.jpg)

The last 24 hours in numbers: aircraft each hour, models, airlines, destinations, and the closest and farthest flight. [More about the stats](HELP.md#stats)

### Live from the radio

![A 1960s poster board, the classic board, a 1960s radar and a 2020s 3D airspace, each with signal bars, marks for flights of the home airport, and two silent flights faded](guide/signs.jpg)

You see the very moment a transmission comes in, on the aircraft that sent it: its signal bars light up. The bars show how strong each signal is, as on a phone, and an aircraft that falls silent slowly fades. They take the colors of your style. Flights to and from your airports are marked, so you know which ones you can follow, and the farthest, fastest and slowest flights get a mark as the nearest does. [More about these signs](HELP.md#live-from-the-radio)

### Emergencies

![A 1970s board and a 2010s 3D airspace, both with a red alert about a flight that reports an emergency](guide/alert.jpg)

When an aircraft reports an emergency (squawk 7700), it flashes red, an alert fills the bottom of the display, and the board follows it. The event is always recorded, so you can play it back later. [More about emergencies](HELP.md#emergencies)

### Airport view

![Atlanta's airport from above, with its runways, planes on final approach, and lists of arrivals and departures](guide/airport.jpg)

See what is landing, leaving and waiting at one of your airports: runways in use, arrivals and departures, weather and announced delays. Your radio can't hear that far down, so this view adds positions from the internet. They are drawn as outlines, and planes that your own radio hears are filled. Departures that will probably come your way carry a mark such as **~6 min**: how long after takeoff your radio should hear them, judged from your own logbook. [More about the airport view](HELP.md#airport-view)

### Follow a flight

![Two displays: a flight picked at the airport, and the same flight in the 3D airspace with its details open](guide/follow.jpg)

Pick a flight at the airport and follow it into your own sky. The moment your radio hears it, the display switches to the 3D airspace with its details open. It works the other way too: follow a flight overhead to your airport, down to the runway, or stay with one that has just left it. [More about following](HELP.md#follow-a-flight)

### DVR

![The 3D airspace playing a recording at 4x, with the recorder's bar along the bottom: buttons, the hours of the day, and a graph of one hour](guide/replay.jpg)

![Three phone screens: the DVR tab, the same recorder on the live board, and the details of a flight opened there](guide/phone-dvr.jpg)

The board always records the last 24 hours of what your radio hears. Go to any hour, slide to the moment, and play it at normal speed or at 2x, 4x and 8x in both directions. One press returns to live. It works from a phone, on the live board, and on the display with a USB remote or keyboard. The same remote changes the view and the range, follows a flight, and plays the last emergency. [More about the DVR](HELP.md#dvr) and [the remote](HELP.md#remote-or-keyboard)

### Map and terrain

![A 1960s radar and a 2010s 3D airspace around Atlanta, each with terrain, roads, rivers, lakes and state borders drawn in its own colors](guide/map.jpg)

The radar and 3D airspace show coasts, lakes, rivers, borders and main roads under the planes, and the hills and valleys of the land, in the colors of the style you chose. The map comes with the board. Terrain is downloaded once, in pieces some 80 miles wide or more, so nobody learns where you live. [More about the map](HELP.md#the-map-on-the-ground)

### Phone remote

![Three phone screens: the buttons for the views above the flights, the radar's style and range, and the options for all views](guide/phone-remote.jpg)

Your phone is the remote. Switch views, change styles, turn things such as the map, labels or weather on and off, turn pages, and set the range. Every tap works at once and can be undone. There is no app to install. [More about the remote](HELP.md#display)

### Flight details

![The flight details tray on the display: a panel at the right that describes one flight](guide/flight.jpg)

Tap a flight in any list on your phone, also in the logbook or on the live board, and its details slide in on the display and open on the phone: live numbers, what its flight computer is set to, the route, the aircraft's own record, and every time you heard it before. When airport-data.com has a photograph of that very aircraft, it is shown with the photographer's name. With your own FlightAware key, the filed flight plan is there too. [More about flight details](HELP.md#flight-details)

![The same details on a phone, in three screens from top to bottom](guide/phone-flight.jpg)

The phone tells the board which flight you tapped, and the board shows it in both places. **Close** on the phone closes it on the display too.

### Your airports

![The list of home airports on a phone, and flights on the live board with the code ATL in color and underlined](guide/phone-airports.jpg)

Name your home airport and a few nearby, and their codes stand out everywhere. For private flights, which publish no route, the board says when one seems to be landing there or to have just taken off. [More about your airports](HELP.md#your-airports)

### Logbook

![Four phone screens of the logbook: the last 24 hours, graphs, the list of aircraft types, and the record of one type](guide/phone-logbook.jpg)

Every aircraft, type and country your antenna ever heard is kept, with first and latest time, closest and farthest distance, and graphs of the last day. Search it on your phone, or put any of it on the display. A type you never heard before gets a **New** mark on the board. [More about the logbook](HELP.md#logbook)

### Styles

![The same flights in eight looks: Classic, and the 1960s through the 2020s](guide/styles.jpg)

Choose classic rows, or travel posters in the style of any decade from the 1960s to the 2020s. Each has several color sets, three amounts of detail, and a day and a night look. Casual posters show a landmark of the city, such as the arch for St Louis, or a small, medium or large skyline.

![A 1970s flight list, a 2010s radar, a 1980s 3D airspace and 2020s stats](guide/styles-mixed.jpg)

Each view can have a style of its own, and three memories keep the combinations you like. A sample picture shows every choice. [More about styles](HELP.md#display)

### Surprise me

![Two phone screens: Surprise me is on with its buttons, and the times between two surprises](guide/phone-surprise.jpg)

Let the board choose. Like a slideshow, it moves to another view, decade, color set and amount of detail every few minutes, in random order. When you like what you see, tap **Keep this look**. [More about it](HELP.md#surprise-me)

### Upright displays and phones

![Four upright displays: two flight lists, the radar above its list, and the stats](guide/upright.jpg)

![The live board on two phones, in the 1970s and the 2010s style](guide/phone-board.jpg)

Every view also has a layout for a display that hangs upright. Phones and computers at home can open the same live board. [More about phones](HELP.md#on-a-phone-or-computer)

### Also

- **Already have a receiver?** The board can show what your PiAware, ADSB.im, Ultrafeeder, tar1090 or readsb hears, and needs no second radio. [How](BUILD.md#use-a-receiver-you-already-have)
- **Two units in turn.** Distance, altitude and speed change every 10 seconds between miles and kilometers, feet and meters, knots and mph. One tap turns it off. [How](HELP.md#display)
- **It updates itself.** Each new version is tested on your Pi first, and the old one comes back if the new one doesn't start. [More about updates](HELP.md#updates)
- **It helps you place the antenna**, with a map of how far you hear in each direction and a test for comparing places. [How](HELP.md#get-a-better-signal)
- **Your own additions** go in small plug-in files, or in a program of your own that reads what is on the display. [How](EXTEND.md)
- **How it differs** from similar projects: [the comparison](COMPARISON.md)

## What you need

A Raspberry Pi with its power supply, a microSD card, a USB radio dongle with an antenna, a display, and internet at home. If you [already have a receiver](BUILD.md#use-a-receiver-you-already-have), you need no dongle or antenna. The [build guide](BUILD.md#1-what-you-need) lists what to look for, [where to get it](BUILD.md#2-where-to-get-it), and which cables your Pi needs.

## Compatibility

This is a new project. It runs on a real Pi 2; the other models have not been tried yet, so the tables say what to expect.

### Raspberry Pi

| Model | Works? | Good to know |
|---|---|---|
| **Pi 2 Model B** | Yes, tested | No Wi-Fi: use a network cable or a USB Wi-Fi adapter |
| **Pi 3 B, 3 B+** | Expected to | Wi-Fi built in |
| **Pi 4, Pi 400, Pi 5, Pi 500** | Expected to | Needs a micro-HDMI cable or adapter. The fastest setup |
| **Pi 3 A+** | Expected to | 512 MB of memory is enough. No network socket, so use Wi-Fi |
| **Pi Zero 2 W** | Expected to | See below |
| **Pi Zero, Zero W, Pi 1** | No | See below |
| **Pi Pico** | No | It can't run Raspberry Pi OS |

**Pi Zero 2 W.** It has four processor cores, and the board fits in its 512 MB. You need:

- a mini-HDMI cable or adapter
- a micro-USB OTG adapter for the dongle, in the port marked **USB**, not the one marked **PWR**
- Wi-Fi that works on 2.4 GHz, because it has no 5 GHz

**The first Pi Zero, Zero W and Pi 1 do not work.** Their older ARMv6 processor can't run the picture library that Raspberry Pi OS supplies, so the board stops as soon as it opens an aircraft picture. This was found on Raspberry Pi OS with an emulated processor of that kind. The installer checks for it and stops before changing anything. A Zero 2 W is the same size.

**Checked so far:** the whole setup from the SD card on a Pi 2 Model B v1.1 with an R820T dongle, showing real flights. The one-command installer has been run on a clean Debian system but not on a real Pi, and the board fits within 512 MB of memory.

**Not tried yet:**

- Installing on a Pi without a radio, and next to PiAware, ADSB.im or Ultrafeeder. Reading another receiver was tried on a Mac, with the real Pi 2 as the receiver.
- Filed flight plans with a real FlightAware key.

### System

Use **Raspberry Pi OS Lite** based on Debian 13 (trixie), from November 2025 or later. 32-bit works on every model above. 64-bit also works on a Pi 3, 4, 5 and Zero 2 W, if you install with the command. The ready-made card image is 32-bit.

### USB dongles

The board uses [librtlsdr](https://osmocom.org/projects/rtl-sdr/wiki), the standard library for dongles with a Realtek RTL2832U chip. It recognizes more than 40 models by itself, with nothing to set up.

| Dongle | Works? |
|---|---|
| RTL-SDR Blog V3, and other RTL-SDR.com R820T2 dongles | Yes |
| RTL-SDR Blog V4 | Yes, with no extra driver on the system above |
| RTL-SDR Blog V4L | Not tried. Its maker says it needs a driver update |
| Nooelec NESDR family | Yes |
| FlightAware Pro Stick and Pro Stick Plus | Yes. Made for aircraft |
| Unbranded "DVB-T + FM + DAB" TV dongles | Usually. It depends on the tuner chip |
| Airspy, HackRF, SDRplay and other radios without the RTL2832U | No |

If you have an unbranded or old one, the tuner chip decides. `./doctor.sh` tells which one you have:

| Tuner | Hears aircraft? |
|---|---|
| R820T, R820T2, R828D, R860 | Yes, best choice |
| E4000 | Yes, usually less sensitive |
| FC0013 | At the edge of its range. May hear only strong signals |
| FC0012, FC2580 | No. They can't tune to 1090 MHz |

With several dongles plugged in, the board uses the first one.

### Receivers you already have

The board reads readsb, tar1090, PiAware, ADSB.im and Ultrafeeder over your home network, or on the same Pi. So far it has been tried only with readsb, as the list above says. [How to use one](BUILD.md#use-a-receiver-you-already-have)

### Displays and phones

- **Display:** any TV or monitor with HDMI, wide or upright.
- **Phones and computers:** any current browser on the same home network, or [away from home](HELP.md#use-it-away-from-home) through Tailscale.

## Install

Both ways install the newest version and keep it up to date. Setup takes up to an hour on a Pi 2, and the Pi restarts once at the end.

- **A new or empty card:** write the ready-made image, `flight-board.img.xz` from the [newest release](https://github.com/Onggiverse/FlightBoard/releases/latest), and start the Pi. It does the rest. [Steps](BUILD.md#3a-the-ready-made-card)
- **A Pi that already runs Raspberry Pi OS Lite:** sign in to it and run the line below. [Steps, and what it asks](BUILD.md#3b-a-pi-you-already-use)

  ```bash
  curl -fsSL https://github.com/Onggiverse/FlightBoard/releases/latest/download/install.sh | bash
  ```

The display then shows a web address and a six-digit code. Open the address on your phone and [set your location](BUILD.md#6-set-your-location).

**Does the Pi already run the original board?** Run the same line on it once. Your settings and logbook stay, and later updates come from this repository. If its `/opt/flight-board/config.toml` has a `from` line under `[updates]`, change that to the address in [config.example.toml](config.example.toml) first.

### Choose the area on the map

The radar and the 3D airspace are centered on your coordinates. Set them, and how many miles around them to show, in one of these places:

- **Admin page:** open **Settings**, and fill in **Latitude**, **Longitude** and **Area to show** under **Location**. The display changes at once.
- **SD card:** fill in `latitude`, `longitude` and `area_miles` in `flight-board.txt`.
- **On a computer:** copy `config.example.toml` to `config.toml`, which git ignores, and fill in this part. Then start the board again.

  ```toml
  [location]
  lat = 33.6407
  lon = -84.4277
  area_mi = 40    # 5 to 250. Leave it out to fit the range to the traffic
  ```

Coordinates are in decimal degrees: latitude from -90 to 90, longitude from -180 to 180, with a minus sign for south and west. The board has no place of its own, so it asks for one until both are set. [More about the area](HELP.md#the-area-on-the-map)

### Choose where the flights come from

Set `source` under `[data]` in `config.toml`, then restart the board. On a Pi, the file is `/opt/flight-board/config.toml` and the restart is `sudo systemctl restart flight-board`. You have to sign in for that, so [install it on a Pi you already use](BUILD.md#3b-a-pi-you-already-use). Nobody can sign in to the ready-made card.

| `source` | Flights come from | Needs | Cost |
|---|---|---|---|
| `"receiver"` (default) | Your own radio | An antenna and dongle, or [another receiver at home](BUILD.md#use-a-receiver-you-already-have) | Free |
| `"online"` | [adsb.lol](https://adsb.lol), or [adsb.fi](https://adsb.fi) as a backup, every 5 seconds | Only internet | Free |
| `"auto"` | Your own radio, and the free online source whenever the radio stops | Radio and internet | Free |
| `"flightradar24"` | [Flightradar24](#use-flightradar24-instead-of-a-radio) | Your own API key | Paid, by the aircraft |

To run without a radio for free, copy `config.example.toml` to `config.toml` if you have none yet, and set:

```toml
[location]
lat = 33.6407
lon = -84.4277

[data]
source = "online"
```

The logbook, stats, DVR, signal bars and emergency alerts count only what your own radio hears, so they stay empty with an online source. An online source is sent the area around your location.

### Use Flightradar24 instead of a radio

Without a radio, the board can take its flights from the official [Flightradar24 API](https://fr24api.flightradar24.com). **It costs money for every aircraft in every answer, and the smallest plan does not pay for a board that runs all day.** To run all day for free, set `source = "online"` under `[data]` instead. It needs no key, and asks adsb.lol and adsb.fi every 5 seconds.

1. Make an account at [fr24api.flightradar24.com](https://fr24api.flightradar24.com) and choose a plan. A normal Flightradar24 subscription does not include the API.
2. Under **Key management**, create a token. It is shown only once. A sandbox token does not work here.
3. Copy `config.example.toml` to `config.toml` if you have none yet, and change these parts. Git ignores that file.

   ```toml
   [location]
   lat = 33.6407
   lon = -84.4277

   [data]
   source = "flightradar24"   # "receiver" goes back to your radio

   [flightradar24]
   key = "your token"
   poll_seconds = 60          # how often to ask, 10 or more
   max_flights = 20           # the most aircraft to pay for in one answer. Explorer never gives more than 20
   monthly_credits = 30000    # what your plan includes
   ```

   The key can also be in the environment variable `FR24_API_TOKEN`. It stays on the computer that runs the board: no page and no message ever holds it.
4. Try it once. This spends the credits of one answer, lists the aircraft, and says what your settings would cost:

   ```bash
   python3 -m board.fr24
   ```

5. Start the board with `python3 -m board`, or restart it if it is running.

**What it costs.** Each aircraft in an answer costs 6 credits, and an answer without aircraft costs 1. Around the clock for 30 days:

| Ask every | 1 aircraft nearby | 3 aircraft | 10 aircraft |
|---|---|---|---|
| 10 seconds | 1,555,200 | 4,665,600 | 15,552,000 |
| **60 seconds** (default) | **259,200** | **777,600** | **2,592,000** |
| 5 minutes | 51,840 | 155,520 | 518,400 |
| 30 minutes | 8,640 | 25,920 | 86,400 |

| Plan | Price a month | Credits | Runs each day at 60 seconds with 3 aircraft |
|---|---|---|---|
| Explorer | $9 | 30,000 | About 55 minutes |
| Essential | $90 | 333,000 | About 10 hours |
| Advanced | $900 | 4,050,000 | All day |

These are the prices of January 2027, so [check them](https://fr24api.flightradar24.com/docs/credit-overview).

- **The board never spends more than a day's share**, 1/31 of `monthly_credits`. Then the display says so, and flights come back at midnight UTC. Set `monthly_credits` to what your plan includes. The count is the board's own, so other programs with the same account are not in it.
- **It asks for a small area:** the `area_mi` you [chose](#choose-the-area-on-the-map), or else just over `radius_mi`, which is 12 miles. A larger area costs more. When there are more aircraft than `max_flights`, Flightradar24 decides which ones you get, not always the nearest.
- **Heights the board hides are not paid for:** it asks only for those between `min_altitude_ft` and `max_altitude_ft`.
- Between two answers the flights stand still on the map.
- The logbook, stats, DVR, signal bars and emergency alerts count only what your own radio hears, so they stay empty.

**Not tried yet:** the real service with a real key. The tests use made-up answers in the form that its documents describe.

## Build it yourself

### Try it without a Pi

Needs Python 3.11 or newer, and nothing else.

```bash
git clone https://github.com/Onggiverse/FlightBoard.git
cd FlightBoard
python3 -m board --demo
```

Open http://127.0.0.1:8090 to see invented flights.

To use a real antenna on a Mac, plug in the dongle, run `brew install readsb` once, then `tools/try-on-mac.sh`.

### Build the SD card image

Needs Linux with `curl`, `xz-utils`, `mtools` and `python3`. It downloads the official Raspberry Pi OS Lite, checks it, and adds the board. No administrator rights are needed.

```bash
card/build-image.sh flight-board.img.xz
```

On a Mac or Windows PC with Docker, run this in the project folder instead:

```bash
docker run --rm -v "$PWD:/board" -w /board debian:trixie bash -c "apt-get update && apt-get install -y ca-certificates curl xz-utils mtools python3 && card/build-image.sh flight-board.img.xz"
```

Allow about 10 GB of free space. The image holds no username, Wi-Fi or location.

### Run the tests

```bash
python3 -m unittest
```

### Publish your own version

Boards update from the newest release at the address under `[updates]` in `config.example.toml`, never straight from the code. In this repository, a raised number in `VERSION` on `main` is enough: GitHub Actions tests it and publishes the release.

To run boards from another repository:

1. Raise the number in `VERSION`, such as `2026.12.27.1`. Boards install only a higher number.
2. Commit, then run `tools/publish.sh OWNER/NAME` with your own public repository. It makes a clean copy in `dist/public` that points at that repository. It has none of your private history, and the tool stops if it finds an email address, a password, a key, or a word from your own `private-words.txt`.
3. Push that copy. GitHub Actions tests it and publishes the update, the installer and the card image under **Releases**.

To try a version first, `tools/release.sh some-folder` packs it. Serve that folder on the Pi, and point the installer at it with `FLIGHT_BOARD_FROM=http://127.0.0.1:9000`.

Whoever controls that repository controls what every board runs. Protect the account with two-step sign-in.

## Change or extend it

**[EXTEND.md](EXTEND.md)** shows step by step how to add something of your own: a plugin, a helper program, a view, a style or a source of data. This table says where things are.

| To change | Edit |
|---|---|
| Classic look of the HDMI screen | `board/direct.py` |
| Poster styles | `board/poster.py` for the layouts, `board/scenery.py` and `board/sky.py` for the pictures, `board/look.py` for the choices. Then run `tools/make-style-pictures.py` |
| Landmarks of cities | `board/landmarks.py` for which airport has which, `board/drawings.py` for the drawings. See [Add a city](EXTEND.md#add-a-city) |
| Look in a browser | `web/custom.css`, or `web/board.css` and `web/board.js` |
| Radar and 3D airspace | `board/scope.py` for the drawing and `SKINS`, `board/radar.py` for the positions, `board/sweep.py` for the turning beam |
| Airport view | `board/airfield.py` for the facts, `board/fieldview.py` for the drawing |
| Following a flight | `board/follow.py` |
| DVR | `board/tracks.py` for the recording and playback, `board/tape.py` for the bar on the display, `web/dvr.js` for the one in a browser |
| Remote and keyboard | `board/remote.py` for the keys, `board/watch.py` for what they do, `web/watch.js` in a browser |
| Terrain | `board/terrain.py` |
| Map on the ground | `board/chart.py`. `tools/make-map.py` makes `web/map.sqlite` from Natural Earth's files |
| Flight details | `board/detail.py` for the facts, `tray` in `board/direct.py` for the display |
| Receivers you already have | `board/receivers.py`. `python3 -m board.receivers` lists those on your network |
| Behavior, alerts, extra sources | a file in `plugins/`, see [EXTEND.md](EXTEND.md) |
| Admin page | `web/admin/index.html`, `board/admin.py` and `board/radio.py` |
| Status panel | `footer` in `board/direct.py`, `drawPanel` in `web/board.js`, and `board/qr.py` for the codes |
| Logbook | `board/logbook.py` and `board/pages.py` |
| Aircraft types, military names, police | `board/airframes.py` |
| Airline names | `board/airlines.py` |
| Pictures | `web/art/` and its `index.json` |

`http://127.0.0.1:8090/api/board` returns everything on the screen as JSON, for use by other programs.

## Watch a Pi from your computer

```bash
python3 tools/watch-pi.py flightpi
```

Then open http://127.0.0.1:8767. It shows each setup step, the Pi's health, the flights on the display and the Pi's messages, and refreshes by itself. It needs an SSH sign-in without a password, as set up below. It only reads, and only your own computer can open it.

## Let Claude help over SSH

Claude Code needs a 64-bit processor and 4 GB of memory, so it can't run on a Pi 2. Run it on a computer on the same home network and let it connect to the Pi.

1. On the computer, make a key for this Pi and copy it over. The last command asks for the Pi's password once. Change `pi` and `flightpi.local` to your own names.

   ```bash
   ssh-keygen -t ed25519 -f ~/.ssh/flightpi
   ssh-copy-id -i ~/.ssh/flightpi.pub pi@flightpi.local
   ```

   On Windows, `ssh-copy-id` is missing. Use this in PowerShell instead:

   ```powershell
   type $env:USERPROFILE\.ssh\flightpi.pub | ssh pi@flightpi.local "mkdir -p ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 700 ~/.ssh && chmod 600 ~/.ssh/authorized_keys"
   ```

2. Add this to `~/.ssh/config` on the computer:

   ```
   Host flightpi
     HostName flightpi.local
     User pi
     IdentityFile ~/.ssh/flightpi
   ```

3. Check that `ssh flightpi` signs in without the Pi's password.
4. Open this folder in Claude Code **on the computer** as a local session, and ask: "SSH to flightpi, run doctor.sh and help me finish the setup." `CLAUDE.md` gives it the background.

Don't use the desktop app's "Add SSH connection" for this Pi, because that installs Claude Code on it. Don't open SSH to the internet on your router; none of this needs it. To end access, remove the key's line from `~/.ssh/authorized_keys` on the Pi.

## License

This project's own code and guides are under the [MIT License](LICENSE): use, change and share them, and keep the notice. It does not cover what comes from others. The aircraft pictures, fonts, map data and online services keep their own terms, listed in [CREDITS.md](CREDITS.md).

## Credits

The aircraft pictures, data sources and software this builds on are in [CREDITS.md](CREDITS.md). Airline names and liveries belong to their owners.
