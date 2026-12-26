"""Which functional block a part belongs to, taken from the schematic.

A bold text counts as the title of a block; a part belongs to the title above and to the left of it.
On sub-sheets without such titles the name of the sheet is used.
"""
import os

from .sexpr import child, children, flag, load, value


def blocks(path, name=None, seen=None):
    """{reference: block title} for a .kicad_sch file and its sub-sheets. Empty if there is no readable file."""
    seen = set() if seen is None else seen
    path = os.path.abspath(path)
    if path in seen or not os.path.isfile(path):
        return {}
    seen.add(path)
    try:
        w = load(path)
    except (OSError, ValueError):
        return {}

    def pos(k):
        return tuple(float(v) for v in child(k, "at")[1:3])

    titles = []
    for t in children(w, "text"):
        font = child(child(t, "effects") or [], "font")
        if font and flag(font, "bold") and t[1].strip():
            titles.append((*pos(t), t[1].strip().split("\n")[0].strip()))
    out = {}
    for s in children(w, "symbol"):
        refs = {r[1] for i in children(s, "instances") for p in children(i, "project") for q in children(p, "path") for r in children(q, "reference")}
        refs |= {p[2] for p in children(s, "property") if p[1] == "Reference"}
        x, y = pos(s)
        above = [t for t in titles if t[1] <= y + 1 and t[0] <= x + 8]
        block = name
        if above:
            row = max(t[1] for t in above)
            block = max((t for t in above if row - t[1] < 6), key=lambda t: t[0])[2]
        if block:
            out.update({r: block for r in refs if not r.startswith("#")})
    for b in children(w, "sheet"):
        fields = {p[1].replace(" ", ""): p[2] for p in children(b, "property")}
        if fields.get("Sheetfile"):
            out.update(blocks(os.path.join(os.path.dirname(path), fields["Sheetfile"]), fields.get("Sheetname"), seen))
    return out
