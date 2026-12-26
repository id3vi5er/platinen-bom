"""Puts board, schematic and (optionally) stock into one self-contained HTML page."""
import hashlib
import json
import os
from pathlib import Path

from . import board, config, inventree, schematic

PAGE = Path(__file__).with_name("page.html")


def target(pcb, cfg):
    return os.path.join(os.path.dirname(pcb), *cfg["output"].replace("{name}", Path(pcb).stem).replace("\\", "/").split("/"))


def build(pcb, out=None, language=None, assembly=None, cfg=None):
    """Writes the page and returns (path, summary). The board is only read. Raises board.BoardError."""
    cfg = cfg or config.load()
    pcb = os.path.abspath(pcb)
    name = Path(pcb).stem
    data, parts, notes = board.read(pcb)
    blocks = schematic.blocks(os.path.splitext(pcb)[0] + ".kicad_sch")
    stock = inventree.lookup(cfg["inventree"], name, parts, assembly) if cfg["inventree"]["enabled"] else None
    extra = {"name": name, "id": hashlib.sha1(os.path.normcase(pcb).encode()).hexdigest()[:8], "lang": language or cfg["language"],
             "block": {p["ref"]: blocks[p["ref"]] for p in parts if p["ref"] in blocks}, "stock": stock, **notes}

    def js(o):
        return json.dumps(o, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")

    head, rest = PAGE.read_text(encoding="utf-8").split("/*DATA*/0")
    middle, tail = rest.split("/*EXTRA*/0")
    out = os.path.abspath(out or target(pcb, cfg))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(head + js(data) + middle + js(extra) + tail)
    return out, {**notes, "parts": len(parts), "blocks": len(set(extra["block"].values())), "stock": stock}
