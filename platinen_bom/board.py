"""Reads everything the page needs straight from a .kicad_pcb file.

Works on the file alone, so neither pcbnew nor a running KiCad is required. The file is only read.
Units are millimetres, y points down, angles are degrees as stored by KiCad.
"""
import json
import math
import os
import re

from .sexpr import child, children, flag, load, numbers, value

SIDES = {"F.Cu": "F", "B.Cu": "B"}
SILK = {"F.SilkS": "F", "B.SilkS": "B", "F.Silkscreen": "F", "B.Silkscreen": "B"}
SHAPES = ("line", "arc", "circle", "rect", "poly", "curve")
TYPE_ORDER = ["C", "R", "L", "D", "U", "Y", "X", "F", "SW", "A", "~", "HS", "CNN", "J", "P", "NT", "MH"]
MIN_VERSION = 20200000  # KiCad 6 development; older files use a different layout


class BoardError(Exception):
    pass


def r3(v):
    return round(v, 4)


def unescape(name):
    """KiCad stores some characters of net names as {slash} and the like."""
    for code, char in (("slash", "/"), ("backslash", "\\"), ("space", " "), ("lt", "<"), ("gt", ">"), ("colon", ":"), ("dblquote", '"')):
        name = name.replace("{%s}" % code, char)
    return name


# ---------- geometry ----------
class Place:
    """Turns footprint coordinates into board coordinates."""

    def __init__(self, x=0.0, y=0.0, angle=0.0):
        self.x, self.y, self.angle = x, y, angle
        self.c, self.s = math.cos(math.radians(angle)), math.sin(math.radians(angle))

    def __call__(self, x, y):
        return [r3(self.x + x * self.c + y * self.s), r3(self.y - x * self.s + y * self.c)]


def arc_3p(a, m, b):
    """(cx, cy, radius, from, to) through three points; the arc runs with growing angle. None if they form a line."""
    d = 2 * (a[0] * (m[1] - b[1]) + m[0] * (b[1] - a[1]) + b[0] * (a[1] - m[1]))
    if abs(d) < 1e-9:
        return None
    q = [p[0] ** 2 + p[1] ** 2 for p in (a, m, b)]
    cx = (q[0] * (m[1] - b[1]) + q[1] * (b[1] - a[1]) + q[2] * (a[1] - m[1])) / d
    cy = (q[0] * (b[0] - m[0]) + q[1] * (a[0] - b[0]) + q[2] * (m[0] - a[0])) / d
    w = [math.degrees(math.atan2(p[1] - cy, p[0] - cx)) for p in (a, m, b)]
    if (w[1] - w[0]) % 360 <= (w[2] - w[0]) % 360:
        start, end = w[0], w[0] + (w[2] - w[0]) % 360
    else:
        start, end = w[2], w[2] + (w[0] - w[2]) % 360
    return cx, cy, math.hypot(a[0] - cx, a[1] - cy), start, end


def arc_of(node):
    a, b = (numbers(child(node, n) or [n]) for n in ("start", "end"))
    if child(node, "mid"):
        return arc_3p(a, numbers(child(node, "mid")), b), a, b
    # until KiCad 5: start = centre, end = first point, angle = sweep
    sweep = float(value(node, "angle", 0))
    w = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
    lo, hi = sorted((w, w + sweep))
    return (a[0], a[1], math.dist(a, b), lo, hi), a, b


def arc_points(arc, step=8):
    cx, cy, r, lo, hi = arc
    n = max(2, math.ceil((hi - lo) / step))
    return [[cx + r * math.cos(math.radians(lo + (hi - lo) * i / n)), cy + r * math.sin(math.radians(lo + (hi - lo) * i / n))] for i in range(n + 1)]


def points(node):
    """Corner list of a (pts …) block, arcs inside it become short lines."""
    out = []
    for p in child(node, "pts") or []:
        if not isinstance(p, list):
            continue
        if p[0] == "xy":
            out.append([float(p[1]), float(p[2])])
        elif p[0] == "arc":
            arc, a, b = arc_of(p)
            pts = arc_points(arc) if arc else [a, b]
            if math.dist(pts[0], a) > math.dist(pts[-1], a):
                pts.reverse()
            out += pts
    return out


def capsule(a, b, w):
    """Outline of a thick line with round ends."""
    d = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
    return arc_points((*b, w / 2, d - 90, d + 90), 15) + arc_points((*a, w / 2, d + 90, d + 270), 15)


def box_points(a, b, radius=0.0):
    x0, x1 = sorted((a[0], b[0]))
    y0, y1 = sorted((a[1], b[1]))
    r = min(radius, (x1 - x0) / 2, (y1 - y0) / 2)
    if r <= 0:
        return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
    return (arc_points((x1 - r, y0 + r, r, 270, 360), 15) + arc_points((x1 - r, y1 - r, r, 0, 90), 15)
            + arc_points((x0 + r, y1 - r, r, 90, 180), 15) + arc_points((x0 + r, y0 + r, r, 180, 270), 15))


def stroke(node):
    s = child(node, "stroke")
    return float(value(s if s else node, "width", 0) or 0)


def filled(node, default=False):
    v = value(node, "fill")
    return default if v is None else v in ("yes", "solid")


def shape(node, kind, at):
    """One graphic item in board coordinates, or None."""
    w = r3(stroke(node))
    if kind == "line":
        return {"type": "segment", "start": at(*numbers(child(node, "start"))), "end": at(*numbers(child(node, "end"))), "width": w}
    if kind == "arc":
        arc, a, b = arc_of(node)
        if not arc:
            return {"type": "segment", "start": at(*a), "end": at(*b), "width": w}
        cx, cy, r, lo, hi = arc
        return {"type": "arc", "start": at(cx, cy), "radius": r3(r), "startangle": r3(lo - at.angle), "endangle": r3(hi - at.angle), "width": w}
    if kind == "circle":
        c, e = numbers(child(node, "center")), numbers(child(node, "end"))
        return {"type": "circle", "start": at(*c), "radius": r3(math.dist(c, e)), "width": w, "filled": int(filled(node))}
    if kind == "curve":
        p = [at(*q) for q in points(node)]
        return {"type": "curve", "start": p[0], "cpa": p[1], "cpb": p[2], "end": p[3], "width": w} if len(p) == 4 else None
    if kind == "rect":
        p = box_points(numbers(child(node, "start")), numbers(child(node, "end")), float(value(node, "radius", 0)))
    else:
        p = points(node)
    if len(p) < 2:
        return None
    return {"type": "polygon", "polygons": [[at(*q) for q in p]], "width": w, "filled": int(filled(node, kind == "poly"))}


def extent(d):
    """Points spanning a graphic item, line width included."""
    if d["type"] == "circle":
        (x, y), r = d["start"], d["radius"] + d["width"] / 2
        return [[x - r, y - r], [x + r, y + r]]
    if d["type"] == "arc":
        p = arc_points((*d["start"], d["radius"], d["startangle"], d["endangle"]))
    elif d["type"] == "polygon":
        p = [q for poly in d["polygons"] for q in poly]
    elif d["type"] == "curve":
        p = [[sum(k * d[n][i] for k, n in zip((u ** 3, 3 * u * u * t, 3 * u * t * t, t ** 3), ("start", "cpa", "cpb", "end"))) for i in (0, 1)]
             for t, u in ((j / 16, 1 - j / 16) for j in range(17))]
    else:
        p = [d["start"], d["end"]]
    h = d["width"] / 2
    return [[x + s * h, y + s * h] for x, y in p for s in (-1, 1)]


def bounds(pts):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


# ---------- text ----------
def text(node, content, at, variables):
    """A silkscreen text, or None if it is hidden or empty."""
    effects = child(node, "effects") or []
    if flag(node, "hide") or flag(effects or [""], "hide"):
        return None
    content = re.sub(r"\$\{([^}]+)\}", lambda m: variables.get(m[1].upper(), m[0]), content)
    content = {"%R": variables.get("REFERENCE", ""), "%V": variables.get("VALUE", "")}.get(content, content)
    if not content.strip():
        return None
    font = child(effects, "font") or []
    size = numbers(child(font, "size") or ["size", "1", "1"])
    just = child(effects, "justify") or []
    pos = child(node, "at")
    x, y, *angle = numbers(pos)
    angle = angle[0] if angle else 0.0
    if at.keep_upright and not flag(pos, "unlocked") and not flag(node, "unlocked"):
        angle = (angle + 90) % 180 - 90 or 0.0
        if angle == -90:
            angle = 90.0
    return {"type": "text", "text": content, "pos": at(x, y), "angle": r3(angle), "h": size[0], "w": size[-1],
            "bold": int(flag(font or [""], "bold") or float(value(font, "thickness", 0) or 0) / (size[0] or 1) > 0.19),
            "italic": int(flag(font or [""], "italic")), "mirror": int("mirror" in just),
            "hj": -1 if "left" in just else 1 if "right" in just else 0, "vj": -1 if "top" in just else 1 if "bottom" in just else 0}


Place.keep_upright = False


# ---------- pads ----------
def pad_shape(node, base=None):
    """Size and outline of a pad, relative to its centre and before rotation."""
    kind = value(node, "shape") if base else node[3]
    size = numbers(child(node, "size") or child(base or node, "size"))
    w, h = size[0], size[-1]
    drill = child(base or node, "drill") or []
    offset = child(node, "offset") or child(drill, "offset")
    out = {"size": [w, h], "shape": kind}
    if offset:
        out["offset"] = numbers(offset)
    if kind in ("roundrect", "rect"):
        r = float(value(node, "roundrect_rratio", 0)) * min(w, h)
        corners = child(node, "chamfer") if kind == "roundrect" else None
        if corners and len(corners) > 1:
            c = float(value(node, "chamfer_ratio", 0)) * min(w, h)
            x, y, p = w / 2, h / 2, []
            for name, sx, sy, a in (("top_left", -1, -1, 180), ("top_right", 1, -1, 270), ("bottom_right", 1, 1, 0), ("bottom_left", -1, 1, 90)):
                if name in corners:
                    q = [[sx * x, sy * (y - c)], [sx * (x - c), sy * y]]
                    p += q if a in (180, 0) else q[::-1]
                elif r:
                    p += arc_points((sx * (x - r), sy * (y - r), r, a, a + 90), 15)
                else:
                    p.append([sx * x, sy * y])
            out.update(shape="custom", polygons=[p])
        elif r:
            out["radius"] = r3(r)
        else:
            out["shape"] = "rect"
    elif kind == "trapezoid":
        dy, dx = numbers(child(node, "rect_delta") or ["", "0", "0"])
        x, y = w / 2, h / 2
        out.update(shape="custom", polygons=[[[x + dx / 2, y - dy / 2], [-x - dx / 2, y + dy / 2], [-x + dx / 2, -y - dy / 2], [x - dx / 2, -y + dy / 2]]])
    elif kind == "custom":
        opt = child(node, "options") or child(base or node, "options") or []
        anchor = box_points([-w / 2, -h / 2], [w / 2, h / 2]) if value(opt, "anchor") == "rect" else arc_points((0, 0, min(w, h) / 2, 0, 360), 15)
        polys, at = [anchor], Place()
        for g in child(node, "primitives") or []:
            if not isinstance(g, list) or not g[0].startswith("gr_") or g[0][3:] not in SHAPES:
                continue
            d = shape(g, g[0][3:], at)
            if not d:
                continue
            if d["type"] == "polygon" and d["filled"]:
                polys += d["polygons"]
            elif d["type"] == "circle" and d["filled"]:
                polys.append(arc_points((*d["start"], d["radius"] + d["width"] / 2, 0, 360), 15))
                continue
            if not d["width"]:
                continue
            if d["type"] == "segment":
                line = [d["start"], d["end"]]
            elif d["type"] == "arc":
                line = arc_points((*d["start"], d["radius"], d["startangle"], d["endangle"]), 15)
            elif d["type"] == "circle":
                line = arc_points((*d["start"], d["radius"], 0, 360), 15)
            elif d["type"] == "polygon":
                line = d["polygons"][0] + d["polygons"][0][:1]
            else:
                continue
            polys += [capsule(a, b, d["width"]) for a, b in zip(line, line[1:]) if a != b]
        out["polygons"] = polys
    if "polygons" in out:
        # one winding direction for all, so overlapping outlines add up instead of cancelling out
        area = lambda p: sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(p, p[1:] + p[:1]))
        out["polygons"] = [[[r3(x), r3(y)] for x, y in (p if area(p) >= 0 else p[::-1])] for p in out["polygons"]]
    return out


def sides(layers):
    names = (layers or [])[1:]
    both = "*.Cu" in names or "F&B.Cu" in names
    return [s for n, s in SIDES.items() if both or n in names]


def pads(node, at, net):
    """One pad, or two if front and back differ."""
    x, y, *angle = numbers(child(node, "at"))
    hole = node[2] in ("thru_hole", "np_thru_hole")
    on = sides(child(node, "layers"))
    if not on and not hole:
        return []
    p = {"nr": node[1], "pos": at(x, y), "angle": angle[0] if angle else 0.0, "type": "th" if hole else "smd", "layers": on, "net": net(node)}
    if node[2] == "np_thru_hole":
        p["np"] = 1
    if hole:
        d = numbers(child(node, "drill") or ["", "0"]) or [0.0]
        p["drillsize"] = [d[0], d[1] if len(d) > 1 else d[0]]
    out = [{**p, **pad_shape(node)}]
    for layer in children(child(node, "padstack") or [], "layer"):
        if layer[1] == "B.Cu" and "B" in on and value(layer, "shape"):
            out[0]["layers"] = [s for s in on if s != "B"]
            out.append({**p, "layers": ["B"], **pad_shape(layer, node)})
    return [q for q in out if q["layers"] or hole]


# ---------- parts list ----------
def natural(s):
    return [(0, int(t), "") if t.isdigit() else (1, 0, t.lower()) for t in re.split(r"(\d+)", s) if t]


def norm_value(v, prefix=""):
    """For capacitors '100nF' = '100n' = '0.1u' counts as the same value; likewise H for coils and ohms for resistors."""
    unit = {"C": "F", "L": "H", "R": "Ω|Ohm|ohm|R"}.get(prefix, "(?!)")
    m = re.fullmatch(r"\s*(\d+(?:[.,]\d+)?)\s*([pnuµμmkKMGR]?)(\d*)\s*(?:%s)?\s*" % unit, v)
    if not m or (m[3] and (not m[2] or "." in m[1] or "," in m[1])):
        return v.strip().lower()
    num = float(m[1].replace(",", ".") + ("." + m[3] if m[3] else ""))
    return "%.6g" % (num * {"p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "μ": 1e-6, "m": 1e-3, "k": 1e3, "K": 1e3, "M": 1e6, "G": 1e9}.get(m[2], 1))


def parts_list(parts):
    """Same value and footprint form a group. Returns {side: [[(ref, footprint index), …], …]}."""
    def order(group):
        prefix = re.match(r"\D*", group[0][0])[0]
        return TYPE_ORDER.index(prefix if prefix in TYPE_ORDER else "~"), -len(group), natural(group[0][0])
    out = {}
    for side in ("F", "B"):
        groups = {}
        for p in parts:
            if p["side"] == side:
                groups.setdefault((prefix := re.match(r"\D*", p["ref"])[0], norm_value(p["val"], prefix), p["fp"]), []).append((p["ref"], p["i"]))
        out[side] = sorted((sorted(g, key=lambda r: natural(r[0])) for g in groups.values()), key=order)
    return out


# ---------- board ----------
def project_variables(pcb):
    try:
        with open(os.path.splitext(pcb)[0] + ".kicad_pro", encoding="utf-8") as f:
            return {k.upper(): str(v) for k, v in json.load(f).get("text_variables", {}).items()}
    except (OSError, ValueError, AttributeError):
        return {}


def read(pcb):
    """Everything the page draws. Also returns notes about things the user should know."""
    try:
        w = load(pcb)
    except (OSError, ValueError) as e:
        raise BoardError(f"{pcb}: {e}") from e
    if w[0] != "kicad_pcb":
        raise BoardError(f"{pcb} is not a KiCad board")
    if int(value(w, "version", 0)) < MIN_VERSION:
        raise BoardError(f"{os.path.basename(pcb)} was saved by KiCad 5 or older. Open and save it with a current KiCad first.")

    # KiCad 6 previews stored fills that still had to be outlined with a pen of min_thickness
    thick_fills = int(value(w, "version", 0)) < 20220000
    names = {n[1]: n[2] for n in children(w, "net") if len(n) > 2}

    def net(node):
        n = child(node, "net")
        if not n or len(n) < 2:
            return unescape(value(node, "net_name", "") or "")
        return unescape(n[2] if len(n) > 2 else names.get(n[1], n[1]))

    title = child(w, "title_block") or []
    variables = project_variables(pcb)
    variables.update({k: value(title, n, "") for k, n in (("TITLE", "title"), ("REVISION", "rev"), ("ISSUE_DATE", "date"), ("COMPANY", "company"))})
    variables["FILENAME"] = os.path.basename(pcb)
    stem = os.path.splitext(os.path.basename(pcb))[0]

    edges, silk, copper = [], {"F": [], "B": []}, {"F": [], "B": []}
    tracks, zones = {"F": [], "B": []}, {"F": [], "B": []}
    footprints, parts, fitted, dnp, unfilled = [], [], {}, [], 0
    board = Place()

    def graphic(node, kind, at, inside=None):
        layers = [value(node, "layer")] if child(node, "layer") else (child(node, "layers") or [])[1:]
        wanted = [n for n in layers if n in SIDES or n in SILK or n == "Edge.Cuts"]
        if not wanted:
            return
        d = shape(node, kind, at)
        if not d:
            return
        for n in wanted:
            if n == "Edge.Cuts":
                edges.append(d)
            elif n in SILK:
                silk[SILK[n]].append(d)
            elif inside is not None:
                inside.append({"layer": SIDES[n], "drawing": d})
            elif d["type"] == "segment":
                tracks[SIDES[n]].append({"start": d["start"], "end": d["end"], "width": d["width"], "net": net(node)})
            elif d["type"] == "polygon" and d["filled"]:
                zones[SIDES[n]].append({"polygons": d["polygons"], "net": net(node)})
            else:
                copper[SIDES[n]].append(d)

    def zone(node):
        nonlocal unfilled
        if child(node, "keepout"):
            return
        own = child(node, "layers") or child(node, "layer") or []
        fills = children(node, "filled_polygon")
        if not fills and (sides(own)):
            unfilled += 1
        by_side = {}
        for f in fills:
            for s in sides(child(f, "layer") or own):
                by_side.setdefault(s, []).append([[r3(x), r3(y)] for x, y in points(f)])
        for s, polygons in by_side.items():
            zones[s].append({"polygons": polygons, "net": net(node)})
            if thick_fills and value(node, "filled_areas_thickness") != "no":
                zones[s][-1]["width"] = float(value(node, "min_thickness", 0))

    for item in w:
        if not isinstance(item, list):
            continue
        name = item[0]
        if name == "segment":
            side = SIDES.get(value(item, "layer"))
            if side:
                tracks[side].append({"start": [r3(v) for v in numbers(child(item, "start"))], "end": [r3(v) for v in numbers(child(item, "end"))],
                                     "width": float(value(item, "width")), "net": net(item)})
        elif name == "arc":
            side = SIDES.get(value(item, "layer"))
            if side:
                arc, a, b = arc_of(item)
                t = {"width": float(value(item, "width")), "net": net(item)}
                if arc:
                    t.update(center=[r3(arc[0]), r3(arc[1])], radius=r3(arc[2]), startangle=r3(arc[3]), endangle=r3(arc[4]))
                else:
                    t.update(start=a, end=b)
                tracks[side].append(t)
        elif name == "via":
            p = [r3(v) for v in numbers(child(item, "at"))]
            for side in sides(child(item, "layers")):
                tracks[side].append({"start": p, "end": p, "width": float(value(item, "size")), "drillsize": float(value(item, "drill", 0) or 0), "net": net(item)})
        elif name == "zone":
            zone(item)
        elif name[:3] == "gr_" and name[3:] in SHAPES:
            graphic(item, name[3:], board)
        elif name in ("gr_text", "gr_text_box") and value(item, "layer") in SILK:
            if name == "gr_text_box":
                item = item + [["at", *(child(item, "start") or ["", "0", "0"])[1:], value(item, "angle", "0")]]
            t = text(item, item[1], board, variables)
            if t:
                silk[SILK[value(item, "layer")]].append(t)
        elif name in ("footprint", "module"):
            footprints.append(item)

    fps = []
    for f in footprints:
        fx, fy, *fa = numbers(child(f, "at"))
        at, local = Place(fx, fy, fa[0] if fa else 0.0), Place()
        at.keep_upright = True
        fields = {p[1]: p[2] for p in children(f, "property") if len(p) > 2 and isinstance(p[2], str)}
        for t in children(f, "fp_text"):
            if t[1] in ("reference", "value"):
                fields[t[1].capitalize()] = t[2]
        ref, val = fields.get("Reference", ""), fields.get("Value", "")
        own = {**variables, **{k.upper(): v for k, v in fields.items()}, "REFERENCE": ref, "VALUE": val}
        copper_items, box, plist = [], [], []
        for item in f:
            if not isinstance(item, list) or not item:
                continue
            name = item[0]
            if name == "pad":
                new = pads(item, at, net)
                plist += new
                for p in new:
                    x, y, *a = numbers(child(item, "at"))
                    q = Place(x, y, (a[0] if a else 0.0) - at.angle)
                    ox, oy = p.get("offset", [0, 0])
                    outline = [v for poly in p.get("polygons", []) for v in poly] or box_points([-p["size"][0] / 2, -p["size"][1] / 2], [p["size"][0] / 2, p["size"][1] / 2])
                    if p["shape"] == "circle":
                        q = Place(x, y)
                    box += [q(vx + ox, vy + oy) for vx, vy in outline]
            elif name[:3] == "fp_" and name[3:] in SHAPES:
                graphic(item, name[3:], at, copper_items)
                d = shape(item, name[3:], local) if re.search(r"Cu|Silk|Fab|CrtYd|Courtyard", value(item, "layer", "")) else None
                if d:
                    box += extent(d)
            elif name == "zone":
                zone(item)
            elif name in ("fp_text", "property") and value(item, "layer") in SILK and len(item) > 2 and isinstance(item[2], str):
                t = text(item, item[2], at, own)
                if t:
                    silk[SILK[value(item, "layer")]].append(t)
        side = SIDES.get(value(f, "layer"), "F")
        x0, y0, x1, y1 = bounds(box) if box else (-0.5, -0.5, 0.5, 0.5)
        attr = child(f, "attr") or []
        entry = {"ref": ref, "layer": side, "pads": sorted(plist, key=lambda p: p["nr"]), "drawings": copper_items,
                 "bbox": {"pos": [fx, fy], "relpos": [r3(x0), r3(y0)], "size": [r3(x1 - x0), r3(y1 - y0)], "angle": at.angle}}
        if "smd" in attr or "through_hole" in attr:
            entry["smd"] = int("smd" in attr)
        fps.append(entry)
        if "exclude_from_bom" in attr or "virtual" in attr or "board_only" in attr:
            continue
        if "dnp" in attr:
            dnp.append(ref)
            continue
        i = len(fps) - 1
        parts.append({"ref": ref, "val": val, "fp": f[1].split(":")[-1], "side": side, "i": i, "fields": fields})
        fitted[i] = [val, f[1].split(":")[-1]]

    if edges:
        x0, y0, x1, y1 = bounds([p for e in edges for p in extent(e)])
    else:
        everything = [p["pos"] for f in fps for p in f["pads"]] + [f["bbox"]["pos"] for f in fps]
        everything += [t[k] for s in tracks.values() for t in s for k in ("start", "end") if k in t]
        if not everything:
            raise BoardError(f"{os.path.basename(pcb)} is empty")
        x0, y0, x1, y1 = bounds(everything)
        x0, y0, x1, y1 = x0 - 3, y0 - 3, x1 + 3, y1 + 3
    data = {
        "edges_bbox": {"minx": r3(x0), "miny": r3(y0), "maxx": r3(x1), "maxy": r3(y1)}, "edges": edges,
        "drawings": {"silkscreen": silk, "copper": copper}, "footprints": fps, "tracks": tracks, "zones": zones,
        "bom": {**parts_list(parts), "fields": fitted},
        "metadata": {"title": re.sub(r"\$\{([^}]+)\}", lambda m: variables.get(m[1].upper(), m[0]), value(title, "title", "") or "") or stem, "revision": value(title, "rev", "") or ""},
    }
    return data, parts, {"dnp": sorted(dnp, key=natural), "unfilled": unfilled, "outline": bool(edges)}
