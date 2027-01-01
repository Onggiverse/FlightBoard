# Credits

This project's own code and guides are under the [MIT License](LICENSE). Everything below belongs to others and keeps its own terms.

## The original project

This is a changed copy of [MikeBengtson/flight-board](https://github.com/MikeBengtson/flight-board), MIT License, Copyright (c) 2026 The Flight board authors ([copy](LICENSE)).

## Aircraft pictures

From [flight-board](https://github.com/joemeyer76/flight-board) by joemeyer76, MIT License ([copy](web/art/LICENSE)). Its author made them with an AI image tool. The nameplates were cropped and the files converted to WebP. The label cropping, picture matching and 16-bit screen conversion follow that project's methods.

Airline names and liveries belong to their owners. No airline is affiliated with this board. Check the trademark position before selling or publishing anything built from it.

## Data

- [Natural Earth](https://www.naturalearthdata.com): coasts, lakes, rivers, borders and roads for the map on the ground, public domain, in `web/map.sqlite`
- [airport-data.com](https://www.airport-data.com): photographs of single aircraft, fetched only when somebody opens a flight. They belong to their photographers, who are named under each picture. None are included here
- [FlightAware AeroAPI](https://www.flightaware.com/commercial/aeroapi/): filed flight plans, only with your own account and key, under FlightAware's terms
- [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors: runways, taxiways and buildings in the airport view, under the [Open Database License](https://opendatacommons.org/licenses/odbl/), fetched through the [Overpass API](https://overpass-api.de). `board/atl.json.gz` is a copy of one airport for the demo
- [Terrain Tiles](https://registry.opendata.aws/terrain-tiles/) by Mapzen and Tilezen on AWS Open Data: heights of the land. United States 3DEP and global GMTED2010 and SRTM data courtesy of the U.S. Geological Survey; ETOPO1 from the U.S. National Oceanic and Atmospheric Administration. [All sources](https://github.com/tilezen/joerd/blob/master/docs/attribution.md)
- [FAA NAS Status](https://nasstatus.faa.gov): announced delays at airports in the United States, public domain
- [adsb.lol](https://adsb.lol): online positions and one route table, under the [Open Database License](https://opendatacommons.org/licenses/odbl/)
- [adsb.fi](https://adsb.fi): backup online positions, for personal, non-commercial use only
- [Mictronics aircraft database](https://www.mictronics.de/aircraft-database/), as published in [tar1090-db](https://github.com/wiedehopf/tar1090-db): types, military flags, owners and build years. Downloaded by each board, not included here
- [Wikidata](https://www.wikidata.org) and [Wikipedia](https://www.wikipedia.org): the dates aircraft types first flew
- [US National Weather Service](https://aviationweather.gov): weather at airports, public domain
- [Flagpedia](https://flagpedia.net): national flags, public domain, in `web/flags/`
- [OpenStreetMap](https://www.openstreetmap.org/copyright) Nominatim: finds an address when somebody uses Update location
- [adsbdb](https://www.adsbdb.com): routes and aircraft types
- [standing-data](https://github.com/vradarserver/standing-data) by the Virtual Radar Server project: airport names, positions and elevations (CC0)

## Software and font

- [readsb](https://github.com/wiedehopf/readsb) and [adsb-scripts](https://github.com/wiedehopf/adsb-scripts) by wiedehopf, installed separately
- [B612](https://b612-font.com), the Airbus cockpit typeface, SIL Open Font License ([copy](web/fonts/OFL.txt))
- [Jost](https://github.com/indestructible-type/Jost), [Nunito Sans](https://github.com/googlefonts/NunitoSans), [Kanit](https://github.com/cadsondemak/kanit) and [Bowlby One](https://fonts.google.com/specimen/Bowlby+One), SIL Open Font License (copies in `web/fonts/`)

## Similar projects worth a look

- [flight-board](https://github.com/joemeyer76/flight-board) (MIT): one plane at a time, with touch, weather, sky map and photo frame
- [FlightBoard](https://github.com/gonzalu/FlightBoard) (Apache 2.0): LED-panel look, radar dashboard, several receivers
- [ZenithBoard](https://github.com/regis57/ZenithBoard) (GPL 3.0): split-flap look, and feeds the tracking networks
