# Help guide

- [The display](#the-display): [flight list](#each-flight), [radar and 3D airspace](#radar-and-3d-airspace), [map and terrain](#the-map-on-the-ground), [airport view](#airport-view), [following a flight](#follow-a-flight), [DVR](#dvr), [remote or keyboard](#remote-or-keyboard), [flight details](#flight-details), [stats](#stats), [your airports](#your-airports)
- [The admin page](#the-admin-page): [remote, styles and memories](#display), [logbook](#logbook), [radio](#radio), [receiver](#receiver), [filed flight plans](#filed-flight-plans)
- [Use it away from home](#use-it-away-from-home)
- [Settings](#settings)
- [Updates](#updates)
- [Get a better signal](#get-a-better-signal)
- [Troubleshooting](#troubleshooting)
- [Privacy and safety](#privacy-and-safety)

To build and install the board, see the [build guide](BUILD.md).

The pictures show made-up flights around Atlanta.

## The display

The display shows one view at a time: the flight list, the radar, the 3D airspace, an airport or the stats. Choose under [Display](#display) on the admin page.

A faint antenna in the lower left corner means that what you see was received by radio.

### Each flight

![The board with five flights](guide/board.jpg)

| Part | Meaning |
|---|---|
| Picture and name | The aircraft's make and model, in the airline's colors when there is a picture |
| **New** | The first aircraft of its **type** that your antenna ever heard. The pill starts after a day of history, because until then nearly everything is new |
| Distance | How far it is from your location. The closest flight of all is marked **Nearest**, the one farthest away **Farthest** |
| Altitude, Direction | From the aircraft's own radio, refreshed about once a second |
| Ground speed or Airspeed | Aircraft always send ground speed and only sometimes airspeed. The label says which one you see. The fastest flight of all has a rabbit, the slowest a turtle. These two and **Farthest** show from three flights on |
| **Commercial**, **Private**, **Military**, **Police** | What kind of flight it is |
| From, To | The route, looked up by flight number. Aircraft don't broadcast it. International flights have a flag at both ends. [Your airports](#your-airports) stand out |

The newest flight comes in on the left, or at the top on an upright screen and on phones, and the others move over one place. Several that arrive together come in one at a time, about 8 seconds apart. Otherwise the cards stay where they are. When a flight is gone the gap closes, and the one that was pushed off last comes back. A flight that is heard again within five minutes gets its old place back.

When there are more flights than places, the bottom of the screen says how many more. To see them, turn the page under **Display**; the newest flights return after 45 seconds.

To see the closest flights first instead, choose **Nearest first** under **Display**, **Style & options**. Then the board turns the page every 15 seconds so every flight gets shown, and the nearest ones stay twice as long. A page holds still while it is up. In both orders a flight stays for 30 seconds after it was last heard, the same as on the radar.

- **The row color shows altitude.** The lower the aircraft, the lighter its row.
- **A flight that is heard may not be listed yet.** Some aircraft send no position, and those below 500 feet are left out. "Tracking now" counts them all.

- **Route not confirmed** means no known route fits where the aircraft is. The board says so rather than guess.
- **Private owners are not named.** Companies that own aircraft are.
- **Regional flights**, such as Delta Connection, show the plain aircraft, because the flight number doesn't tell how it is painted.

### Your airports

List your home airport and a few others nearby, and their codes stand out in color with a line under them: on the board, on the radar and 3D airspace, and under **Display**.

1. On the admin page, open **Settings** and find **Your airports**.
2. Type a code, such as `ATL`, and tap **Add**. Add up to six.
3. The first one is your home airport. To change it, tap **Make home** next to another.

![The list of home airports on a phone, and flights on the live board with the code ATL in color and underlined](guide/phone-airports.jpg)

Small airports work too, such as `PDK`. Outside the United States and Canada, use the four-letter code, such as `EGLL`.

- **Airline flights** match by their looked-up route.
- **Private flights** publish no route, so the board goes by what your antenna hears. A plane within about 7 miles of one of your airports, low, and coming down toward it says **Landing at**. One climbing away from it says **Took off from**. This is a good guess, not a record. It only works if your antenna hears planes that low there; hills and buildings often block them.

The board downloads each airport's position once, from a public list, and remembers it.

Flights to and from your airports are marked in every view, because you can [follow](#follow-a-flight) them:

| | Going to your airport | Came from your airport |
|---|---|---|
| Poster styles | **Homebound from**, a badge with a house and the code, and a frame or edge in color | A badge with an arrow up and the code |
| Classic | **Homebound**, and a solid orange edge | **From ATL**, and an outlined edge |
| Radar and 3D airspace | **to ATL** in the label, with a frame around it. A solid mark in the list | **from ATL**, with a line under it. An open mark in the list |
| Airport view | Every flight listed belongs to the airport. A ring, and a triangle in the list, mark those that are heard by your radio or heading your way | The same |
| **Phone** | **Follow to ATL** | **Follow from ATL** |

This needs a known route, or a private flight that says **Landing at** or **Took off from**. To turn the marks off, use **My airports' flights** under **Display**, **All views**.

### Live from the radio

![A 1960s poster board, the classic board, a 1960s radar and a 2020s 3D airspace, each with signal bars, and two silent flights faded](guide/signs.jpg)

- **Bars show how strong the signal is,** as on a phone, from one to five: above -30, -24, -18 and -12 dB there is one more. Nearby aircraft usually have more. The gauge looks the same everywhere, in the colors of your style: at the bottom of a flight's card or lane, at the upper left on the classic board, and in the label on the radar, 3D airspace and airport view.
- **A transmission comes in.** The bars of the aircraft that sent it light up at that moment. An aircraft sends several times a second, but your antenna doesn't catch everything. With labels off, the gauge appears above the aircraft for a moment.
- **A silent aircraft fades,** a little after 6 seconds and more up to 40. When it is heard again, it is back at once.
- Everything has the look of the style you chose. A phone or computer that shows the live board has the same signs.

To turn all this off, use **Live radio signs** under **Display**, **All views**. Only what your own radio or receiver hears has these signs. With [another receiver](BUILD.md#use-a-receiver-you-already-have), the board needs its port 30005 to see single messages. Without it, the signs follow once a second.

### Emergencies

![A 1970s board and a 2010s 3D airspace, both with a red alert](guide/alert.jpg)

Pilots set the code 7700 for a general emergency. When your radio hears it for more than 2 seconds, in more than one message:

1. The flight flashes red, in the style of the view.
2. An alert takes the place of the panel along the bottom, in every view and on phones.
3. The display switches to the 3D airspace with the flight's details open, and follows it. **Stop following** or choosing another view ends that, and the alert stays. A flight you followed before is followed again afterward.
4. The event is recorded, from 10 minutes before to 5 minutes after, and kept beyond the 24 hours of the [DVR](#dvr). The last 50 are kept. Play one back on the **DVR** tab, under **Emergencies**.

The alert ends when the aircraft sends another code, or 2 minutes after it was last heard. Codes are sometimes set by mistake, so an alert doesn't prove that something is wrong. Never rely on it for safety.

**Start a practice alert** under **System** shows all this on the nearest flight for a minute. It says that it is practice, and nothing is recorded. To end it sooner, tap **End practice alert**, in the same place or in the red box at the top.

### The panel along the bottom

It shows the date and time, how many aircraft the antenna hears now, how many types your antenna heard for the first time today. After that come counts, each with the number for the flights heard now and the number for the last 24 hours:

- **Arrivals** and **departures** of your home airport, which is the first one on [your list](#your-airports). Without a list, these are left out.
- **International**: flights between two countries.
- **Commercial / private**: how many aircraft of each kind.

All of it is what your own antenna heard, so it is not the airport's full traffic. A flight counts as an arrival, a departure or international only once its route is known, and routes are looked up only for flights that were on the flight list. The numbers for 24 hours are renewed every 20 seconds.

A faint antenna in the lower left corner means that what is on screen came in by radio. Without it, the flights are invented for the demo or come from the internet, and the panel says so. The small number at the lower right is the version of the board. It moves next to a QR code while one is shown.

Two QR codes open the live board and the admin page on a phone. They take turns over two minutes: a minute without a code, half a minute of **Live view**, then half a minute of **Admin**. While a pairing code is on screen, **Admin** stays. Under **Display**, **All views** you can show both all the time, or neither. They use the board's current number on your network and work only at home. Scanning **Admin** still needs the six-digit code from the display once. The same codes are under **System** on the admin page. The codes are left out when phones can't reach the board, such as when `web_page` is off.

### Radar and 3D airspace

![The radar with its list of flights](guide/radar.jpg)

![The 3D airspace](guide/airspace.jpg)

- On a wide screen both have a list of flights at the right, nearest first. The 3D airspace fills two thirds of the width and its list the rest. On an upright screen the radar's list is below it, and the 3D airspace has none.
- The list starts each line with the tail of the airline's aircraft, or with its two-letter code if the board has no picture of it. Private and military flights have neither.
- **Radar** shows every aircraft that sends a position around your home, with north at the top. Each label has the flight, altitude in hundreds of feet, speed, heading and type: `115↓ 312` means 11,500 feet, descending, at 312 knots. The list beside it says the same in full.
- **3D airspace** shows the same sky from a tilt, with north at the far side. Each flight stands on a post as tall as its altitude, in its airline's colors when there is a picture. Planes are drawn level, facing left or right as they fly. The arrow on the ground shows where each one is and exactly where it is headed. While a flight's details are open, they cover the list.
- **[Your airports](#your-airports)** are drawn where they really are, in a ring with their code, when they are within range. Other airports on the routes of current flights get a small cross.
- **Aircraft without a position** can't be placed. The screen says how many there are.
- An aircraft stays for 30 seconds after it was last heard, and the nearest 25 are drawn. Change both under **Display**, **Style & options**.
- **Automatic** range fits most aircraft, so one far away does not squeeze the rest together. Those farther out wait on the edge with their distance.
- To show a fixed area in place of Automatic, [choose its size](#the-area-on-the-map).
- With the beam on, an aircraft moves when the beam passes it, as on a real radar.
- The seven styles are inspired by equipment of the 1960s to the 2020s. They are not exact copies.

This is a picture made from what aircraft broadcast. Never use it to fly or to direct aircraft.

### The area on the map

Your location is the middle of the radar and the 3D airspace. **Area to show** says how many miles around it they reach, from 5 to 250. Both are on the admin page under **Settings**, **Location**, or in `flight-board.txt`:

```
latitude = 33.6407
longitude = -84.4277
area_miles = 40
```

- Left blank, the range follows the traffic, as described above.
- A distance under **Range** on the remote wins until you choose **Automatic** again, which returns to your area. Saving another area on the admin page does that by itself.
- Your radio hears as far as before, and the flight list still has every flight. Aircraft outside the area are not drawn.
- If the board takes its flights from the internet, it asks only for this area. With `show = overhead` it asks at least as far as `radius_miles` needs.
- If your display is set to kilometers or nautical miles, the area is converted and rounded.

### The map on the ground

![A 1960s radar and a 2010s 3D airspace around Atlanta, each with terrain, roads, rivers, lakes and state borders drawn in its own colors](guide/map.jpg)

The radar and the 3D airspace show coasts, lakes, rivers, borders and main roads under the planes, in the colors of the chosen style. Up to a range of 80 miles you see ordinary main roads too, and beyond that only highways.

It is on at first. To turn it off, use **Map** under **Style & options** on the [Display](#display) tab.

The map comes with the board. It works without the internet, and no map service is asked. It shows no streets or town names.

**Terrain** adds the hills and valleys of the land. In the 3D airspace they stand at their true height on the same scale as the planes. It has its own switch and is on at first. The heights are downloaded once for each range and kept. Each request covers a region some 80 miles wide or more, so it says little about where you live.

### Airport view

![Atlanta's airport from above, with its runways, planes on final approach, and lists of arrivals and departures](guide/airport.jpg)

Add an airport under [Your airports](#your-airports), then tap **Airport** on the [Display](#display) tab. Under **Style & options**, choose which one if you have several, and how much around it to show, from **On the ground** to 40 miles.

- **Outlined planes** come from the internet, from [adsb.lol](https://adsb.lol) or, as a backup, [adsb.fi](https://adsb.fi). **Filled planes, with a dot in the list,** are received by your own radio. The two never mix: online planes don't appear in the other views or in the logbook.
- **Landing on** and **Leaving from** are the runways that flights have used in the last half hour. While too few have, they are the ones that face the wind, and the panel says so.
- **Weather** is the airport's own latest report. **Delays** are what the FAA announces, so only for airports in the United States.
- **Arrivals** and **Departures** hold flights with a known route to or from the airport, and nearby ones that are clearly landing or leaving.
- **~6 min** beside a departure means your radio will probably hear it, about that many minutes after takeoff. See [Which departures will come your way](#which-departures-will-come-your-way).
- Private and military aircraft may be missing or have no route.
- This view always has an up-to-date look, because airports change with the decades. The [amount of detail](#display) still changes it: Elegant is plain, Casual is an illustrated map under the airport's own weather, and Dense labels more.

![The airport view in three amounts of detail: Elegant, Casual and Dense](guide/airport-looks.jpg)

It needs the internet, and asks only while this view is on or a flight is followed to an airport.

#### Which departures will come your way

The board compares each departure with your own logbook of the last 30 days:

| Mark | What it means |
|---|---|
| **Filled**, such as **~6 min** | Your radio has heard this same flight number from this airport before |
| **Outlined**, such as **~9 min** | It has heard other flights from this airport to the same city |
| None | Neither, or your radio hears the flight already. Then it has a dot |

- The minutes count from takeoff. They are the usual time after which your radio first heard that flight, or else flights to that city, or else any departure from this airport. The board works this out from where a flight was when it was first heard, so take it as an estimate.
- **soon** in place of minutes means there is nothing to base a time on yet.
- A flight number that now goes to another city doesn't count as the same flight.
- It is a likely guess, not a promise. Flights take other ways in other winds.
- The phone shows the same marks under **Display**, and the flight's details say why it has one. The longer your board runs, the more it knows.

### Follow a flight

![Two displays: a flight picked at the airport, and the same flight in the 3D airspace with its details open](guide/follow.jpg)

Tap a flight on the **Display** tab. Its details offer the ways it can be followed:

| Button | When | What happens |
|---|---|---|
| **Follow into my airspace** | The airport view is on | The airport view stays until your own radio hears the flight. Then the display switches to the 3D airspace with the flight's details open |
| **Follow to ATL**, or another code | The flight is going to one of [your airports](#your-airports) | The 3D airspace shows it while your radio hears it. When it is lost or nears the airport, the display switches to the airport view, down to the runway |
| **Follow it out of ATL**, or another code | The flight came from one of your airports | The 3D airspace stays with it, with its details open, for as long as your radio hears it |

- Your own radio always comes first. The 3D airspace never shows an online position.
- When nobody knows where the flight is, the display says **out of sight**. It doesn't guess.
- It ends by itself: 2 minutes after your radio loses a flight that you followed into your airspace, 5 minutes after a landing, or when nobody has heard the flight for a long time. The display then returns to the view you chose. **Stop following** or choosing another view ends it at once.
- A flight that never comes within reach of your radio never shows up in your airspace. Nobody can promise that it will.

### DVR

![The 3D airspace playing a recording at 4x, with the recorder's bar along the bottom: buttons, the hours of the day, and a graph of one hour](guide/replay.jpg)

![Three phone screens: the DVR tab, the same recorder on the live board, and the details of a flight opened there](guide/phone-dvr.jpg)

The board always records what your radio hears and keeps the last 24 hours. There is nothing to start. Recording goes on while you watch a recording, and after a restart.

**Where it is:** on the **DVR** tab of the [admin page](#the-admin-page), on the [live board](#on-a-phone-or-computer) in a bar behind the small handle at the bottom edge, and on the display with a [remote or keyboard](#remote-or-keyboard). They all steer the same playback, and everyone sees the same moment. Anyone at home can look at it; only [paired](#pair-a-phone) phones can steer.

| To do this | Use |
|---|---|
| Go to an hour | Tap it. Each hour shows its time and how busy it was |
| Go to a moment in that hour | Drag the slider on the graph. It moves in steps of 10 seconds. The graph counts the different aircraft heard in each minute |
| Play at normal speed, or pause | **Play** and **Pause** |
| Go forward or back faster | **Forward** or **Back**. The first press is 2x, the next 4x, then 8x. Changing direction starts at 2x again |
| Return to the present | **Live**, from anywhere |
| See one flight from start to end | Open its [details](#flight-details) and tap **Replay this flight** |

- **LIVE** or **RECORDED**, the time and the speed always show together, so nobody takes a recording for live.
- **No recording** is hatched: the board was off, or the receiver was silent. Playback skips it and says so. A flat line at zero means that the board was listening and heard nobody. **Nothing known** marks hours before the board kept count.
- A recording plays on the radar if that is on the display, and otherwise on the 3D airspace. Only positions that your own radio heard are shown, at most one every 2 seconds for each aircraft.
- Going back stops at the oldest moment. A recording that catches up with the present turns live.
- A day takes about 5 MB on the card with 10 aircraft in the air at a time, and about 32 MB with 60. The newest replaces the oldest, so it doesn't grow. A power cut loses at most the last minute.
- [Emergencies](#emergencies) are kept for longer than 24 hours. Play them back on the **DVR** tab.

### Remote or keyboard

A USB keyboard, or a USB or wireless remote that acts as one, works the display without a phone. Plug it into the Pi. There is nothing to set up.

The strip along the bottom normally shows the status panel. Your keys put one of two things in its place, never both: **Down** brings the [recorder](#dvr), **Up** brings the [menu](#the-menu-on-the-display). After 15 seconds without a key, the panel returns. While a recording plays, the recorder stays.

| Key | With the flights | In the recorder | In the menu |
|---|---|---|---|
| **Left**, **Right** | Chooses a flight, which gets a frame for a minute. With details open, shows the next flight's | Next button or hour. On the graph, one minute, or five while you hold the key | Next choice |
| **OK** or **Enter** | Opens the chosen flight's details, or closes them | Presses the button, plays the hour, or on the graph plays and pauses | Chooses |
| **Down** | Opens the recorder | From the buttons to the hours, then to the graph | Closes the menu. Press it again for the recorder |
| **Up** | Opens the menu | Back up, and from the buttons to the flights | Nothing |
| **Back**, **Esc** or **Backspace** | Closes the details | Closes open details first, then the recorder | Goes back one step, then closes |

These keys work at any time:

| Key | What it does |
|---|---|
| **Space**, or **Play/Pause** on a remote | Pauses, or plays again |
| **L**, or **Stop** on a remote | Returns to live |
| **Play**, **Pause**, **Forward**, **Rewind** | The recorder, if the remote or keyboard has these keys. While live, **Play** only opens it |
| **Menu** | Opens or closes the menu, if there is such a key |

**On the live board in a browser** the same keys work, except **Menu**. The recorder and the menu's buttons are in one tray there. **Down** opens it at the recorder and goes on down to those buttons; **Up** from the flights goes straight to them. It hides after 8 seconds without a key. On the graph, **Left** and **Right** move 10 seconds. With details open, **Up** and **Down** scroll them. The buttons are there on [paired](#pair-a-phone) phones and computers.

#### The menu on the display

Press **Up** from the flights. **Left** and **Right** move, **OK** chooses, **Back** goes back. It takes the place of the panel or the recorder along the bottom.

![The menu along the bottom of the 3D airspace: View, Range, Follow and Last emergency](guide/menu.jpg)

| Choice | What it does |
|---|---|
| **View** | Changes the view, also to **Take turns** or **Surprise me**. **Airport** is there once you have [an airport](#your-airports) |
| **Range** | Changes how far the radar, the 3D airspace or the airport view reaches. It stays open, so you can try several. The list and the stats have no range |
| **Follow** | [Follows](#follow-a-flight) the flight that you chose with **Left** and **Right**. Only flights to or from your airports can be followed. While one is followed, this says **Stop following** |
| **Last emergency** | Plays the newest recorded [squawk 7700](#dvr) |

On the live board in a browser, the same choices are buttons under the recorder, on [paired](#pair-a-phone) phones and computers. There, **Follow** is in the flight's details.

**With the TV's own remote:** many TVs pass their arrows, OK, Back and play keys on through the HDMI cable (HDMI-CEC, which TV makers sell under names such as Anynet+, Simplink or Bravia Sync). Switch it on in the TV's menu. Computer monitors usually don't have it. This way was tested only with simulated messages, not yet with a real TV.

### Flight details

![The display with a panel at the right that describes one flight](guide/flight.jpg)

![Three phone screens with the details of the same flight, from top to bottom](guide/phone-flight.jpg)

Tap a flight in any list. Its details slide in from the right on the display and open on the phone at once. These lists open them:

- **Display** tab: every flight listed, and arrivals and departures in the airport view.
- **DVR** tab: **Emergencies**.
- **Logbook** tab: **Aircraft**, the latest aircraft of a type, and the intercepts of a country.
- **Radio** tab: **Aircraft, strongest first**.
- The live board on a phone or computer: a flight in the list, a line beside the radar or the airport, or an aircraft on the map. The details open right there, live or during a recording. Close them with **✕**, a tap beside them, or **Back**. This works without [pairing](#pair-a-phone), and changes nothing on the display.
- The display itself, with a [remote or keyboard](#remote-or-keyboard).

During a recording the details show only what the radio heard then.

An aircraft that is not heard now shows what its latest flight here came to: closest, farthest, lowest, its route, and when it was last heard.

| Part | What it tells |
|---|---|
| Picture | A photograph of that very aircraft from [airport-data.com](https://www.airport-data.com), with the photographer's name, when there is one. Otherwise the board's own drawing |
| Live numbers | Distance, altitude, speed, heading, climb rate and squawk, the four-digit code the aircraft sends. They keep moving |
| **Signal and flight computer** | The altitude and heading the pilots have selected, wind, outside air, airspeed, how the position was found, signal strength, and more. Only what this aircraft sends, so small planes show less |
| **Route** or **Flight plan** | The usual route of the flight number, or the filed plan if you added a [FlightAware key](#filed-flight-plans) |
| **Aircraft** | Tail number, type, year built, when the type first flew, and the owner if it is a company. Private owners are never named |
| **Heard here before** | The first time, number of visits, closest distance, and the latest visits, from your logbook |

- On the radar and 3D airspace, corner marks show which aircraft it is.
- **Close** on the phone closes it on the display too. The display also closes it by itself after 3 minutes. The phone can then **Show on the display again**.
- When the aircraft is out of reach, the details stay and say when it was last heard.
- **Open in the logbook** shows the full record of that aircraft.
- The photograph and filed plan are looked up only when somebody opens a flight. No filed plan is looked up for an aircraft that is only in the logbook.

### Stats

![The stats of the last 24 hours](guide/stats.jpg)

| Part | Meaning |
|---|---|
| **Aircraft** | Different aircraft heard in the last 24 hours, each counted once |
| **First time heard** | How many of those your antenna had never heard before. On the first day that is all of them |
| **Models**, **Airlines**, **Countries** | How many different ones. Countries are where flights came from or were going |
| **Closest**, **Farthest** | The nearest and most distant flight that sent a position |
| **In the logbook** | Every aircraft ever heard |
| **Different aircraft heard each hour** | An aircraft heard in two hours counts in both. The fainter bar at the end is this hour so far |
| **Flights by destination** | By continent. Only flights with a known route are counted |

The numbers are counted again every 20 seconds. Hours before the logbook began say **No history yet**. The same graphs are under **Logbook** on the admin page.

### On a phone or computer

At home, open `http://NAME.local:8090`, where NAME is your Pi's name, such as `http://flightpi.local:8090`. A phone held upright shows each flight as a full-width lane in the style you chose. Sideways, and on a tablet or computer, you see the same picture as on the display.

Tap a flight for its [details](#flight-details). For the [recorder](#dvr) and its buttons, move the mouse to the very bottom edge of the page, or tap the small handle there. They hide again when the mouse leaves them, or after 8 seconds without a touch. While a recording plays, one line with the time and the buttons stays.

![The live board on two phones, in the 1970s and the 2010s style](guide/phone-board.jpg)

### The antenna's own live map

This is a separate web page, not the [map on the ground](#the-map-on-the-ground). The antenna software comes with it: [tar1090](https://github.com/wiedehopf/tar1090). At home, open `http://NAME.local/tar1090`. It shows every aircraft the antenna hears, with trails. With [another receiver](#receiver), use that receiver's own map instead. Anyone on your home network can open it, it shows about where you live, and `web_page = off` does not turn it off.

## The admin page

Open `http://NAME.local:8090/admin`, or scan the **Admin** code on the display.

### Pair a phone

The display shows a six-digit code for two minutes. Type it on the phone once, and that phone stays paired for a year. If the code is gone, tap **Show a new code on the display**. Five wrong codes lock pairing for ten minutes.

To remove every phone, use **System**, then **Forget all paired phones**.

### The tabs

| Tab | What you can do |
|---|---|
| **Display** | Choose what is on the display and how it looks, and tap a flight for its [details](#flight-details) |
| **DVR** | [Play back](#dvr) any moment of the last 24 hours, or a recorded [emergency](#emergencies) |
| **Logbook** | Browse every aircraft and type ever heard, and send any of it to the display |
| **Radio** | See whether the antenna works and what to fix |
| **Settings** | Change your location, [your airports](#your-airports), the [receiver](#receiver), the key for [filed flight plans](#filed-flight-plans), and the time zone |
| **System** | Check the Pi's health and version, choose whether updates install by themselves, restart or shut down, and start a [practice alert](#emergencies) |

**Live board**, **Update location** and **Update the software** are at the top of every tab. What you type in Update location is sent to OpenStreetMap to find it. Changes show on the display at once.

### Display

![Three phone screens: the buttons for the views above the flights, the radar's style and range, and the options for all views](guide/phone-remote.jpg)

The **Display** tab is the remote: what is on the display, and how it looks. Every tap works at once. A bar at the bottom says what changed, and **Undo** in it takes back that one change. The bar stays for 20 seconds, or until your next tap.

The buttons at the top choose the view: Flight list, Radar, 3D airspace, [Airport](#airport-view), Stats, **Take turns**, which gives the first three a minute each, or [**Surprise me**](#surprise-me). Below them are three parts:

- **Flights**: what is up there now.
- **Style & options**: how the view on the display looks, and what it shows.
- **All views**: what is the same everywhere.

#### Flights

| Control | What it does |
|---|---|
| **Previous page**, **Next page** | Turns the flight list by hand. With **Newest first** it returns by itself after 45 seconds |
| **On the display now**, and the flights below it | Tap one for its [details](#flight-details), on the phone and on the display. In the airport view, arrivals and departures come first |

#### Style & options

It shows the options of the view on the display. While views take turns, choose one under **Options of**.

![Three phone screens: a new style with its Undo button, one style for all views, and the three memories](guide/phone-look.jpg)

| Option | View | What it does |
|---|---|---|
| **Style** | All but the airport | The look of the 1960s through the 2020s. The flight list and Stats also have **Classic** |
| **Use this style for all views** | All but the airport | Without it, only the view on the display changes. The radar and 3D airspace have no Classic and use the 1960s instead |
| **Colors** | Flight list, Stats | Three or four sets for each style |
| **Amount of detail** | Flight list, airport | **Elegant** is plain, **Casual** is the full poster, **Dense** adds a compass and a dozen more readings |
| **Order** | Flight list | **Newest first**, or **Nearest first** with pages that turn |
| **Flights listed** | Flight list | Everything heard, or only what is overhead |
| **List** | Flight list | Flights on screen at once, seconds per page for **Nearest first**, and the lowest altitude. Classic fits 16; above 8, each flight takes one line. Posters fit 3 to 5 |
| **Range** | Radar, 3D airspace | How far the edge is, from 5 to 250. **Automatic** fits most aircraft and puts the farthest ones on the edge |
| **Tilt** | 3D airspace | Raises or lowers your view of it. North is always at the far side |
| **Show** | All but Stats | Flight list: weather, pills and signal details. Others: map, terrain, trails, and the radar's beam |
| **Labels** | Radar, 3D airspace, airport | Full, short or none |
| **Keep each aircraft** | Flight list, radar, 3D airspace | How long it stays after it was last heard, 5 seconds to 10 minutes |
| **Most aircraft shown** | Radar, 3D airspace | 1 to 100, nearest first |
| **Which airport**, **How much around it** | Airport | One from [your list](#your-airports), and from the ground to 40 miles |

Some options belong to more than one view, such as **Map**. Changing one changes it in all of them.

![The same flights in eight looks: Classic, and the 1960s through the 2020s](guide/styles.jpg)

Classic, and the seven decades.

![A 1970s flight list, a 2010s radar, a 1980s 3D airspace and 2020s stats](guide/styles-mixed.jpg)

Each view can have a style of its own.

#### Surprise me

![Two phone screens: Surprise me is on with its buttons, and the times between two surprises](guide/phone-surprise.jpg)

The board changes by itself, like a slideshow, for as long as this is on. Every 5 minutes it picks another view, decade and color set in random order. It also changes the amount of detail, how much the 3D airspace tilts, and which of your airports the airport view shows and how much around it.

- **No repeats in a row.** Every view, style and color set gets its turn before one comes back, and the same view never comes twice in a row.
- **Something else** moves on at once.
- **Keep this look** ends the slideshow and keeps what you see. **Save here** under **All views** puts it in a memory instead.
- **A new surprise every**, under **Style & options**, sets the time from 1 to 60 minutes.
- **It waits** while someone looks at a flight, the logbook or a recording, and during an [emergency](#emergencies).
- **What it leaves alone:** day or night, units, the order of the flights, the range of the radar, what is switched on or off, and how the screen hangs.
- **To stop it,** choose any view. Your own styles are as you left them.

The airport view joins in only when you have an airport on [your list](#your-airports). It is the one view that also shows positions from the internet.

#### All views

| Option | What it does |
|---|---|
| **Memories** | Three places for a combination you like: the style, colors and detail of every view. **Save here** or **Replace** stores what is on now, and **Use** brings it back |
| **Day or night** | Always day, always night, or by sunrise and sunset where you live |
| **Show** | [Live radio signs](#live-from-the-radio), the marks for [your airports' flights](#follow-a-flight), and the panel along the bottom |
| **QR codes** | Taking turns, always both, or never |
| **Units** | Distance, altitude, speed, temperature and the clock |
| **How the screen hangs** | For a TV or monitor hung upright or upside down |

**Switch between two units.** Every 10 seconds the numbers of the flights change to a second unit and back: miles and kilometers, feet and meters, knots and mph. The units you choose come first.

- They change in the flight list, the list beside the radar and the 3D airspace, the labels in the 3D airspace, the airport's list, Stats, and the details of a flight.
- Rings, ranges and the altitude wall keep your chosen units, and so do the short labels on the radar. Climb rate is always in feet per minute.
- It is on at first. The switch is under **Units**.

![The same flights as Elegant, Casual and Dense posters](guide/detail.jpg)

**Elegant**, **Casual** and **Dense**, from top to bottom.

![Four upright displays: two flight lists, the radar above its list, and the stats](guide/upright.jpg)

For a display that hangs upright, choose a portrait direction under **Display**, **All views**, **How the screen hangs**.

- **Casual posters show a landmark of the city** where the flight goes, or where an arrival comes from. Some places share one with their region. Every other city shows a small, medium or large skyline, by its size. A flight without a known route shows plain land. [Add your own](EXTEND.md#add-a-city).
- **Posters show the weather now at the airport where the flight lands.** It comes from the US National Weather Service. Without a recent report the sky is plain.
- **Landing times are estimates** from distance and speed. A takeoff time shows only if your antenna heard the flight climb out.
- **Company logos are not included**, because they belong to their owners. Names are written out instead. If you may use some, put them in a `logos` folder next to `board`; updates keep it. `MARKS` in `board/poster.py` lists the file names.
- **A wide browser window shows the same picture as the display** for the poster styles, and a tall window shows the upright layout.

### Logbook

![Four phone screens of the logbook: the last 24 hours, graphs, the list of aircraft types, and the record of one type](guide/phone-logbook.jpg)

Every aircraft your antenna identifies is kept for good, near or far. One stretch of hearing it is one **intercept**, which ends after 30 quiet minutes.

- **Last 24 hours** counts aircraft, airlines and countries, and names the closest and farthest flight. Its graphs show how many different aircraft were heard each hour, how many of each kind, where flights were going by continent, the top airlines and the ten most common models. Hours are in the board's own time zone. Destinations come from looked-up routes, so many private flights have none. Tap a bar for its number. **Show the stats on the display** puts them on the main screen, and so does **Stats** on the Remote tab. They stay until you choose something else there.
- Switch between **Types**, **Aircraft** and **Countries**, or search. **Filter and sort** changes the order, picks a kind of aircraft, or shows only what is new in the last 24 hours.
- **Countries** collects where flights come from and go to, with cities and airlines. A flight counts once for each country on its route. Flights without a known route are not counted, and collecting begins with version 2026.12.26.4.
- Tap an aircraft for its [details](#flight-details), and **Open in the logbook** there for its record. Tap a type or a country for its first and latest intercept, total intercepts, closest and farthest distance, and the date the type first flew.
- **Show this list on the main screen** or **Show on the main screen** puts it on the display. **Back to live flights** returns it. It also returns by itself after 15 minutes.

### Radio

The box at the top says whether the radio works and what to do if not. Below it, the most useful parts are:

| Look at | Good sign |
|---|---|
| Messages per second | Steady, not falling to zero |
| Reach by direction | Similar all around. A short side usually means something blocks the antenna |
| Signal above noise | Higher is better |
| Too strong | Below 5% |

A high unreadable share is normal.

### Receiver

Under **Settings**, **Receiver** shows where the flights come from: the radio in this Pi, or a receiver you already had. [How to use another receiver](BUILD.md#use-a-receiver-you-already-have)

### Filed flight plans

This is optional. Without it, [flight details](#flight-details) show the usual route of a flight number, which is not a filed plan. With your own [FlightAware AeroAPI](https://www.flightaware.com/commercial/aeroapi/) account they also show the filed route, times and gates.

1. Make an account at FlightAware and copy your key.
2. Under **Settings**, find **Filed flight plans** and enter it.
3. Choose **Most lookups in a month**. It starts at 500 and can be at most 1,000. The board stops there.
4. Tap **Save**.

A lookup costs about half a cent, and FlightAware gives personal accounts the first $5 a month free. These are its prices at the end of 2026, so check them. There is one lookup when a flight is opened, and none otherwise. The key stays on the Pi and is never shown again. **Remove the key** deletes it.

This has not been tried with a real key yet.

### System

- The installed version, the result of the last check, and a button to turn automatic updates on or off
- **Restart the board** takes a few seconds. **Restart the Pi** takes about a minute.
- **Shut down the Pi** before unplugging it. To start it again, unplug it and plug it back in.
- **Open on another phone** has codes for the live view and the admin page.
- **Sign in with SSH** has a code for a phone with an SSH app, and the command for a computer. It appears only if SSH is on and the Pi has a user account.

## Use it away from home

With [Tailscale](https://tailscale.com), your own phone and computer reach the live board and the admin page from anywhere. It makes a private, encrypted connection between your devices. No port is opened on your router, and nobody else can open the pages. You need a Tailscale account; for personal use it is free.

1. On the Pi, over SSH, install Tailscale as its [guide for Linux](https://tailscale.com/docs/install/linux) says. Then type `sudo tailscale up --accept-dns=false` and open the link it shows to approve the Pi.
2. Install the Tailscale app on your phone and sign in with the same account.
3. Type `tailscale ip -4` on the Pi. It shows a number that starts with `100.`
4. On the phone, open `http://NUMBER:8090` for the live board or `http://NUMBER:8090/admin` for the admin page.
5. **Pair the phone at this new address before you leave home.** It counts as a new page, and the code shows only on the display.

- The board's name in Tailscale works in place of the number, if MagicDNS is on in your Tailscale account.
- The QR codes on the display keep the address for at home.
- To let someone else look, share the Pi with their account in Tailscale. They can look at once, but steer only after pairing.
- Lost your phone? Remove it in Tailscale's list of machines, then tap **Forget all paired phones** on the admin page.
- Don't use Tailscale's **Funnel**: it would show the pages to the whole internet.

## Settings

Most settings are on the admin page. All of these are in `flight-board.txt`:

| Line | What it does | Default |
|---|---|---|
| `latitude`, `longitude` | Your location | Blank |
| `area_miles` | [How much to show](#the-area-on-the-map) around your location on the radar and the 3D airspace, from 5 to 250 miles. Blank or `auto` fits the range to the traffic | Blank |
| `airports` | Your home airport first, then others nearby, such as `ATL, PDK` | Blank |
| `receiver` | [Another receiver](BUILD.md#use-a-receiver-you-already-have): its address, or `here` for one on this Pi. Blank uses the Pi's own radio | Blank |
| `timezone` | Such as `America/Chicago` | The Pi's own |
| `radius_miles` | How far away counts as overhead, for `show = overhead` | 12 |
| `rows` | Flights on screen at once, 1 to 16 | 4 |
| `page_seconds` | How long each page stays with `order = nearest`. 0 never turns the page | 15 |
| `order` | `newest` or `nearest` first | newest |
| `show` | `all`, or `overhead` | all |
| `view` | What fills the display: `list`, `radar`, `airspace`, `airport`, `stats` or `turns` | list |
| `airport_shown`, `airport_range` | Which of your airports the airport view shows, from `1`, and how far around it: `2`, `5`, `10`, `20` or `40` | 1, 10 |
| `radar_style`, `radar_range` | A decade or `match`; `auto` or a distance such as `50` | match, auto |
| `radar_map` | `off` hides the [map on the ground](#the-map-on-the-ground) | on |
| `radar_terrain` | `off` hides the hills and valleys | on |
| `radar_seconds` | How long an aircraft stays on the flight list, radar and 3D airspace after it was last heard | 30 |
| `radar_flights` | The most aircraft drawn there, nearest first | 25 |
| `airspace_style`, `stats_style`, `stats_palette` | The same for the 3D airspace and Stats: a decade or `match`, which follows the flight list. Stats can also be `classic`, and its colors are 1 to 4 | match, match, 1 |
| `style`, `mode`, `palette`, `light`, `screen` | The look, as under **Display**: such as `1970s`, `casual`, `2`, `sun`, `landscape` | classic |
| `web_page` | `off` closes the live view and admin page to phones | on |
| `wifi_name`, `wifi_password`, `wifi_country` | Wi-Fi, for a Pi without a cable. The password is erased from the file once the Pi has joined | Blank, US |
| `board_name` | The Pi's name. Read at the first start only | Blank |
| `auto_update` | `off` stops the board from installing new versions by itself | on |

To edit it, shut down the Pi, put the card in a computer, and open the drive called `bootfs`. Over SSH, the file is `/boot/firmware/flight-board.txt`; restart the board afterward.

If you change the same setting in both places, the newest change wins.

## Updates

To update now, tap **Update the software** at the top of any admin tab. One tap checks, downloads, tests and installs, and the page shows how far it is.

The board also looks by itself, every 15 minutes, so a new version installs itself soon after it comes out. The display restarts briefly when that happens, at any time of day. To choose the moment yourself, turn automatic updates off on the **System** tab. Either way:

1. It downloads the new version next to the old one and checks that it arrived undamaged.
2. It runs all of the board's tests on your Pi. On a Pi 2 the whole update takes about two minutes. The display keeps working.
3. It changes over, which takes a few seconds.
4. It watches the new version. If it doesn't start properly within about 4 minutes, the old version comes back and the bad one is skipped.

Your settings, paired phones and logbook are kept. So are `web/custom.css`, plugins you added and your `logos` folder. **System** shows the result of the last check.

If a download goes wrong, it tries again after 6 hours, or at once when you tap the button.

This updates the board only. It does not update Raspberry Pi OS or the antenna software.

## Get a better signal

- **Place matters more than the antenna.** Try high up, upright, at a window, and away from metal.
- **Length:** aircraft use 1090 MHz. A simple whip works best at about 2.7 in (6.9 cm). A two-arm dipole needs about 2.6 in (6.5 cm) per arm, held upright. A longer antenna is not better.

To compare antennas or places, sign in over SSH and run these in `/opt/flight-board`:

```bash
sudo python3 tools/antenna_test.py "whip, office window"
```

Swap or move the antenna, run it again with another name, then list the results, best first:

```bash
python3 tools/antenna_test.py --results
```

Each test takes 10 minutes. It measures the share of aircraft known to be nearby that your antenna also hears, so changing traffic doesn't matter much. Change one thing at a time. For flights overhead, look at the `<30 mi` column.

## Troubleshooting

Start with the message on the display, then the box at the top of the **Radio** tab. Turning the Pi off and on again is safe, and setup carries on where it stopped.

### What the display says

| Message | What to do |
|---|---|
| **Starting up** | Wait a minute |
| **Set your location** | [Set it from your phone](BUILD.md#6-set-your-location). If the message names a problem, fix that line in `flight-board.txt` |
| **Waiting for the internet** | Check the network cable. For Wi-Fi, check the name and password in `flight-board.txt`. During setup, a Pi with Wi-Fi also asks on the display, and you can answer with a USB keyboard |
| **Something went wrong. Trying again in 30 seconds** | Usually a lost connection. Leave it for ten minutes. If it keeps coming back, check the cable |
| **No aircraft data** | During setup this is normal until the Pi restarts. After that, open **Radio**. If it names a receiver at an address, check that it is on |
| **No aircraft data**, with words about Flightradar24 | [Your key, credits or settings](README.md#use-flightradar24-instead-of-a-radio). The line names which one |
| **Clear skies** | Nothing is within your distance right now. If it never changes, see the next table |

### What you notice

| Problem | What to do |
|---|---|
| Always "Clear skies" | Open **Radio**. If it hears aircraft, check your location and raise **Overhead means within, in miles**. If not, move the antenna to a window |
| The display is blank | Turn the display on before the Pi and check its HDMI input. Then restart the Pi |
| Nothing about the flight board after 10 minutes, on a card made with the kit | The three items were copied after the first start, or into a folder. Write the card again |
| `NAME.local` won't open | Check that the phone is on your home network, not mobile data or a guest network. If it still fails, use the number from your router's device list, such as `http://192.168.1.20:8090` |
| The page won't open by number either | Check that `web_page` is `on`. The board only answers devices on the home network and your own [Tailscale](#use-it-away-from-home) devices |
| No QR codes on the display | `web_page` is off, or the Pi has no network |
| "That code has expired" | Tap **Show a new code on the display** |
| "Too many wrong codes" | Wait ten minutes |
| No flashes when aircraft send | Check that **Live radio signs** is on under **Display**, **All views** |
| No photograph in flight details | airport-data.com has none of that aircraft, or the internet is down. The drawing is shown instead |
| No filed plan in flight details | It needs your own [FlightAware key](#filed-flight-plans), and FlightAware must know the flight. The month's lookups may also be used up |
| Wrong route, or none | Free route lists are sometimes out of date. Nothing on your board is broken |
| Wrong time | Choose the time zone under **Settings** |
| A lightning bolt, or random restarts | The power supply is too weak. Use 5 V and at least 2 A, or what your Pi model asks for |
| An aircraft shows a plain picture | There is no picture for that airline and type yet |

### What the Radio tab says

| Message | What to do |
|---|---|
| The antenna software is still installing | Wait. It takes up to an hour on a Pi 2 |
| No receiver dongle is found | Unplug the dongle, plug it back in, and wait a minute. Try another USB port. If it never appears, see [which dongles work](README.md#usb-dongles) |
| The receiver software has stopped sending data | Restart the Pi |
| The receiver at an address is not answering | Check that it is on. If its address has changed, choose it again under **Settings** |
| **Look for a receiver at home** finds nothing | Check that the receiver is on and on the same network, then type its address |
| No aircraft are heard | Check that the antenna is screwed on, and move it near a window. A few old TV dongles [can't tune to aircraft at all](README.md#usb-dongles) |
| Too many signals arrive at full strength | The gain is too high. Over SSH, run `sudo readsb-gain auto`, or give a lower number, such as `sudo readsb-gain 30` |
| Some radio data was lost | Push the dongle in firmly, or try another USB port. Close other programs on the Pi |
| The power supply is too weak or the Pi is too hot | Use a stronger supply, and give the Pi some air |

### What an update says

| Message under System | Meaning |
|---|---|
| This is the newest version | All is well |
| The update address could not be reached | The internet was down. It tries again within 15 minutes |
| No published version was found | The update address is wrong, or nothing is published there |
| The new version did not pass its tests on this Pi | Nothing was changed. Wait for the next version |
| Did not start properly, so the board went back | Your old version is running. The bad one won't be tried again |
| There is not enough free space on the card | Use a larger card |

### Look closer over SSH

This checks power, dongle and its tuner, internet, board and screen, and changes nothing. It hides your location and addresses, so you can share the result when you ask for help.

```bash
cd /opt/flight-board && ./doctor.sh
```

| To see | Run |
|---|---|
| Setup progress | `journalctl -fu flight-board-setup` |
| The board's messages | `journalctl -u flight-board -n 50` |
| The antenna software | `systemctl status readsb` |
| Past updates | `journalctl -u flight-board-update -u flight-board-update-now` |
| Restart the board | `sudo systemctl restart flight-board` |
| Check for an update | `sudo systemctl start flight-board-update-now` |

### Start over

Write the card again. **This erases your logbook.** To keep it, sign in to the Pi first and pack it:

```bash
sudo systemctl stop flight-board
sudo tar -C /opt/flight-board -czf ~/logbook.tar.gz logbook
sudo systemctl start flight-board
```

Then copy it from your computer. Change `pi` and `flightpi` to your own names:

```bash
scp pi@flightpi.local:logbook.tar.gz .
```

After the new setup has finished, copy it back:

```bash
scp logbook.tar.gz pi@flightpi.local:
```

Then sign in to the Pi and unpack it:

```bash
sudo systemctl stop flight-board
sudo tar -C /opt/flight-board -xzf ~/logbook.tar.gz
sudo chown -R flightboard: /opt/flight-board/logbook
sudo systemctl start flight-board
```

This needs SSH, so it doesn't work with the ready-made image.

## Privacy and safety

- **Home only.** The board answers only devices on your home network and, if you set it up, in your own [Tailscale network](#use-it-away-from-home). Don't forward its port, or SSH, on your router.
- **Not encrypted.** The pages use plain `http`, so use them only on a network you trust. Tailscale encrypts them on the way.
- **What it sends out:** aircraft and flight numbers to look up routes and types, and the address you type in Update location. When somebody opens a flight, it asks airport-data.com for a photograph by the aircraft's ID, and FlightAware for the plan if you added a key. The map on the ground asks nobody. Terrain asks for the heights of a region some 80 miles wide or more. The airport view asks for the flights, weather, delays and map of the airport, not of your home. Your saved location stays on the Pi in normal use. Poster styles also download one weather file for all airports, which says nothing about your flights. Two things send it to free flight-tracking services: the antenna test, and `source` set to `online` or `auto` in `config.toml`, which is not the default. With `source` set to `flightradar24`, the area around your location goes to Flightradar24 with your key.
- **Automatic updates** run code from this project's repository. To decide for yourself, set `auto_update` to `off`.
