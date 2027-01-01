#!/usr/bin/env python3
"""Builds the simulator, a web page that runs the board with invented flights: simulator/build.py PYODIDE_FOLDER PILLOW_WHEEL OUT

PYODIDE_FOLDER is the unpacked npm package "pyodide"; PILLOW_WHEEL is the Pillow of the same Pyodide release.
"""
import gzip
import json
import re
import shutil
import sqlite3
import struct
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT, WEB = HERE.parent, HERE.parent / "web"
ENGINE = "pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "pyodide-lock.json"
UNUSED = "pydoc_data", "_pyrepl", "turtle.py", "turtledemo", "unittest", "xmlrpc", "wsgiref", "idlelib", "ensurepip"   # of Python's own library


def texts(pairs):
    """Many text files as one: {its path: its words}."""
    return json.dumps({str(name): data.decode() for name, data in sorted(pairs, key=lambda one: str(one[0]))}, ensure_ascii=False)


def assets():
    """The pictures, lettering and flags that the simulator can need. A phone has to load them, so no more than that."""
    from board import demo
    mine = (HERE / "sim.py").read_text()
    flown = {(n[0][:3], n[1]) for n in demo.FLIGHTS + demo.LANDING + demo.LEAVING + demo.PARKED} | set(re.findall(r'^    \("([A-Z]{3})\d+", "([A-Z0-9]{4})", ', mine, re.M))
    for kind in {k for _, k in flown}:
        yield from WEB.glob(f"art/**/{kind}.webp")
    from board import fins
    for line, kind in flown:
        yield from WEB.glob(f"art/**/{kind}-{line}.webp")
        if line in fins.painted():
            yield fins.painted()[line]   # for the tail fin in the lists
    for land in set(re.findall(r'"([a-z]{2})"\)', mine)):
        yield WEB / "flags" / f"{land}.png"
    yield from WEB.glob("fonts/*.[tw][to]f*")


def ground(out):
    """The map of the whole world, as numbers: for each line its kind, its edges, where it starts, and its steps."""
    rows = []
    for kind, *edges, blob in sqlite3.connect(WEB / "map.sqlite").execute("SELECT kind, west, south, east, north, points FROM pieces"):
        rows.append([kind, *(round(e, 5) for e in edges), *struct.unpack(f"<2i{(len(blob) - 8) // 2}h", blob)])
    out.write_text("[" + ",\n".join(json.dumps(r, separators=(",", ":")) for r in rows) + "]")


def main(engine, pillow, out):
    engine, pillow, out = Path(engine), Path(pillow), Path(out)
    shutil.rmtree(out, ignore_errors=True)
    (out / "pyodide").mkdir(parents=True)
    for name in ENGINE:
        shutil.copy(engine / name, out / "pyodide" / name)
    sys.path[:0] = [str(ROOT)]
    with zipfile.ZipFile(engine / "python_stdlib.zip") as z:
        (out / "python.json").write_text(texts((n, z.read(n)) for n in z.namelist() if not n.endswith("/") and n.split("/")[0] not in UNUSED))
    with zipfile.ZipFile(pillow) as z:
        names = [n for n in z.namelist() if not n.endswith("/")]
        parts = {n: f"pyodide/{Path(n).name.split('.')[0]}.wasm" for n in names if n.endswith(".so")}   # a library for Python is a WebAssembly file
        for n, name in parts.items():
            (out / name).write_bytes(z.read(n))
        (out / "pillow.json").write_text(texts((n, z.read(n)) for n in names if n.endswith((".py", "LICENSE", "METADATA"))))
    code = [f for f in ROOT.glob("board/*") if f.suffix in (".py", ".json")] + [HERE / "sim.py", ROOT / "config.example.toml", ROOT / "VERSION", ROOT / "LICENSE", ROOT / "CREDITS.md", WEB / "index.html", WEB / "art/index.json", WEB / "art/lettering.json"]
    atl = ROOT / "board/atl.json.gz"
    (out / "board.json").write_text(texts([(f.relative_to(ROOT), f.read_bytes()) for f in code] + [("board/atl.json", gzip.decompress(atl.read_bytes()))]))
    ground(out / "map.json")
    there = sorted({f.relative_to(WEB) for f in assets()})
    for f in there:
        (out / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(WEB / f, out / f)
    size = lambda name: (out / name).stat().st_size
    (out / "files.json").write_text(json.dumps({"python": "python.json", "pillow": "pillow.json", "board": "board.json", "map": "map.json", "libraries": parts, "web": list(map(str, there)),
                                                "size": sum(map(size, ["python.json", "pillow.json", "board.json", "map.json", *parts.values(), *map(str, there)]))}, indent=1))
    for name in ("board.css", "dvr.css", "board.js", "dvr.js", "watch.js"):
        shutil.copy(WEB / name, out / name)
    from board import signs
    css = (out / "board.css").read_text()
    for name in ("rabbit", "turtle"):   # the two signs that the style sheet asks the board for
        (out / f"{name}.png").write_bytes(signs.png({"kind": name, "h": "48"}))
        css = css.replace(f"sign.png?kind={name}&h=48", f"{name}.png")
    (out / "board.css").write_text(css)
    for name in ("sim.css", "shim.js", "controls.js", "worker.js"):
        shutil.copy(HERE / name, out / name)
    shutil.copy(WEB / "art" / "B712-DAL.webp", out / "loading.webp")
    whole = sum(f.stat().st_size for f in out.rglob("*") if f.is_file()) / 1e6
    page = (WEB / "index.html").read_text()
    page = page.replace("<title>Flight board</title>", '<title>Flight board simulator</title>\n<meta name="claude:search" content="A simulator of a home flight board with invented flights. Switch between the flight list, radar, 3D airspace, airport and stats, tap flights for details, set coordinates and the size of the area, and try decade styles. Dark blue sky look, like an airport departures display or a flight tracker.">')
    page = page.replace('<link rel="stylesheet" href="custom.css">', '<link rel="stylesheet" href="sim.css">\n<script src="shim.js"></script>')
    page = page.replace('<script src="board.js">', (HERE / "page.html").read_text().replace("SIZE", str(round(whole))) + '<script src="board.js">').replace('<script src="watch.js"></script>', '<script src="watch.js"></script>\n<script src="controls.js"></script>')
    (out / "index.html").write_text(page)
    print(f"{out}: {whole:.1f} MB")


if __name__ == "__main__":
    main(*sys.argv[1:4])
