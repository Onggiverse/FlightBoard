# Simulator

The board as a web page, for trying it on any phone or computer with no Pi, radio or key. It runs the board's own Python code in the browser with [Pyodide](https://pyodide.org) and shows invented flights.

To build it, unpack the npm package `pyodide`, take the Pillow wheel from the same Pyodide release, and run:

```bash
python3 simulator/build.py PYODIDE_FOLDER PILLOW_WHEEL OUT
```

`OUT` is then a folder that any web server can serve.

- `sim.py` starts the board without threads, other programs or a network, and picks routes that fit the chosen place.
- `worker.js` runs it away from the page. `shim.js` sends what the page asks the board for there. The files in `web/` are used unchanged, except that the two small signs in `board.css` become files.
- `controls.js`, `sim.css` and `page.html` are the row of buttons and the Setup panel.
