"""Command line: python -m platinen_bom board.kicad_pcb"""
import argparse
import sys
import webbrowser
from pathlib import Path

from . import VERSION, config
from .board import BoardError
from .build import build


def main():
    a = argparse.ArgumentParser(prog="platinen_bom", description="Turns a KiCad board into one HTML page for picking, placing and testing its parts.")
    a.add_argument("board", help="the .kicad_pcb file (it is only read)")
    a.add_argument("-o", "--output", help="page to write, default bom/assembly.html next to the board")
    a.add_argument("--lang", choices=("en", "de"), help="first language of the page")
    a.add_argument("--open", action="store_true", help="open the page in the browser")
    a.add_argument("--assembly", metavar="IPN", help="InvenTree assembly whose BOM belongs to this board (remembered)")
    a.add_argument("--version", action="version", version=VERSION)
    arg = a.parse_args()
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    if not arg.board.endswith(".kicad_pcb"):
        a.error("please give a .kicad_pcb file")
    try:
        cfg = config.load()
        if arg.assembly:
            cfg["inventree"]["assemblies"][Path(arg.board).stem] = arg.assembly
            config.save(cfg)
        out, info = build(arg.board, arg.output, arg.lang, cfg=cfg)
    except (BoardError, RuntimeError, OSError) as e:
        sys.exit(f"Error: {e}")
    print(f"{out}\n{info['parts']} parts in {info['blocks']} blocks")
    if info["dnp"]:
        print("Left out, marked as do not populate:", ", ".join(info["dnp"]))
    if info["unfilled"]:
        print(f"{info['unfilled']} zones are not filled. Press B in the PCB editor and save to see them.")
    if not info["outline"]:
        print("The board has no outline on Edge.Cuts.")
    if info["stock"]:
        print("InvenTree: " + (info["stock"].get("error") or f"{len(info['stock']['ref'])} parts linked"))
    if arg.open:
        webbrowser.open(Path(out).as_uri())


if __name__ == "__main__":
    main()
