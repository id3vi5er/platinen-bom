"""python -m unittest discover tests"""
import json
import os
import re
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from platinen_bom import board, build, config, inventree  # noqa: E402

FP = '''(footprint "Lib:R_0805" (layer "{layer}") (at {at}) (property "Reference" "{ref}" (at 0 0 0) (layer "F.SilkS"))
 (property "Value" "{val}" (at 0 0 0) (layer "F.Fab")) {more} (attr {attr})
 (pad "1" smd rect (at -1 0 {a}) (size 1 2) (layers "{layer}") (net {n1})) (pad "2" thru_hole oval (at 1 0 {a}) (size 1 2) (drill oval 0.5 1) (layers "*.Cu") (net {n2})))'''


def fp(ref, val="10k", at="10 10", a=0, layer="F.Cu", attr="smd", n1='"A"', n2='"B"', more=""):
    return FP.format(ref=ref, val=val, at=at, a=a, layer=layer, attr=attr, n1=n1, n2=n2, more=more)


def page_of(*items, version=20260206):
    edge = '(gr_rect (start 0 0) (end 40 30) (stroke (width 0) (type solid)) (fill no) (layer "Edge.Cuts"))'
    return f'(kicad_pcb (version {version}) (title_block (title "Demo ${{REVISION}}") (rev "2")) {edge} {" ".join(items)})'


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.pcb = os.path.join(self.tmp.name, "demo.kicad_pcb")

    def read(self, *items, **kw):
        Path(self.pcb).write_text(page_of(*items, **kw), encoding="utf-8")
        return board.read(self.pcb)


class Board(Base):
    def test_rotated_footprint(self):
        d, _, _ = self.read(fp("R1", at="10 10 90", a=90))
        a, b = d["footprints"][0]["pads"]
        self.assertEqual((a["pos"], b["pos"]), ([10, 11], [10, 9]))  # 90° turns left, y points down
        self.assertEqual((a["type"], a["layers"], b["type"], b["layers"], b["drillsize"]), ("smd", ["F"], "th", ["F", "B"], [0.5, 1]))
        self.assertEqual(d["footprints"][0]["bbox"]["size"], [3, 2])
        self.assertEqual(d["edges_bbox"], {"minx": 0, "miny": 0, "maxx": 40, "maxy": 30})
        self.assertEqual(d["metadata"]["title"], "Demo 2")

    def test_numbered_nets_before_kicad_10(self):
        d, _, _ = self.read('(net 0 "") (net 1 "GND") (net 2 "/A{slash}B")', fp("R1", n1='1 "GND"', n2='2 "/A{slash}B"'),
                            '(segment (start 0 0) (end 1 1) (width 0.2) (layer "F.Cu") (net 1))', version=20221018)
        self.assertEqual([p["net"] for p in d["footprints"][0]["pads"]], ["GND", "/A/B"])
        self.assertEqual(d["tracks"]["F"][0]["net"], "GND")

    def test_parts_list(self):
        d, _, notes = self.read(fp("R10"), fp("R2"), fp("R3", val="10 kΩ"), fp("R4", val="1k"), fp("C1", val="0.1uF"), fp("C2", val="100n"),
                                fp("R5", attr="smd dnp"), fp("H1", attr="exclude_from_bom"), fp("R6", layer="B.Cu"))
        self.assertEqual([[r for r, _ in g] for g in d["bom"]["F"]], [["C1", "C2"], ["R2", "R3", "R10"], ["R4"]])
        self.assertEqual([[r for r, _ in g] for g in d["bom"]["B"]], [["R6"]])
        self.assertEqual(notes["dnp"], ["R5"])

    def test_arc_direction(self):
        for start, end in (("0 -1", "0 1"), ("0 1", "0 -1")):  # right half circle, drawn from either end
            d, _, _ = self.read(f'(arc (start {start}) (mid 1 0) (end {end}) (width 0.2) (layer "B.Cu") (net "A"))')
            t = d["tracks"]["B"][0]
            self.assertEqual((t["center"], t["radius"], t["startangle"], t["endangle"]), ([0, 0], 1, -90, 90))

    def test_zones(self):
        fill = '(filled_polygon (layer "{}") (pts (xy 0 0) (xy 1 0) (xy 1 1)))'
        d, _, notes = self.read('(zone (net "GND") (layers "F.Cu" "In1.Cu") ' + fill.format("F.Cu") + fill.format("In1.Cu") + ")", '(zone (net "GND") (layer "B.Cu"))')
        self.assertEqual([(z["net"], z["polygons"]) for z in d["zones"]["F"]], [("GND", [[[0, 0], [1, 0], [1, 1]]])])
        self.assertEqual(notes["unfilled"], 1)

    def test_hidden_text(self):
        def texts(more):
            return [t["text"] for t in self.read(fp("R1", more=more))[0]["drawings"]["silkscreen"]["F"]]
        self.assertEqual(texts('(fp_text user "${VALUE}!" (at 0 0) (layer "F.SilkS"))'), ["R1", "10k!"])
        self.assertEqual(texts('(fp_text user "x" (at 0 0) (layer "F.SilkS") hide) (fp_text user "y" (at 0 0) (layer "F.SilkS") (hide yes))'), ["R1"])

    def test_unusable_files(self):
        for content in ("", "(kicad_pcb (version 20260206)", "(kicad_sch)", page_of(version=20171130)):
            Path(self.pcb).write_text(content, encoding="utf-8")
            with self.assertRaises(board.BoardError):
                board.read(self.pcb)


class Page(Base):
    def test_page_is_complete_and_safe(self):
        Path(self.pcb).write_text(page_of(fp("R1", val="</script><b>")), encoding="utf-8")
        out, info = build.build(self.pcb, cfg=config.DEFAULTS)
        s = Path(out).read_text(encoding="utf-8")
        self.assertEqual((os.path.relpath(out, self.tmp.name).replace("\\", "/"), info["parts"], info["stock"]), ("bom/assembly.html", 1, None))
        self.assertNotIn("</script><b>", s)
        self.assertNotIn("/*DATA*/0", s)

    def test_translations_match(self):
        s = (ROOT / "platinen_bom" / "page.html").read_text(encoding="utf-8")
        en, de = s[s.index("\nen:{"):s.index("\nde:{")], s[s.index("\nde:{"):s.index("}};\nlet LANG")]
        texts = [dict(re.findall(r"(\w+):'([^']*)'", t)) for t in (en, de)]
        self.assertGreater(len(texts[0]), 100)
        self.assertEqual(texts[0].keys(), texts[1].keys())
        for k in texts[0]:
            self.assertEqual(sorted(re.findall(r"\{\d\}", texts[0][k])), sorted(re.findall(r"\{\d\}", texts[1][k])), k)
        self.assertEqual(set(re.findall(r"tr\('(\w+)'[,)]", s)) - texts[0].keys(), set())


DATA = {
    "part/category/": [{"pk": 1, "name": "Resistors", "pathstring": "Parts/Resistors"}],
    "stock/location/": [{"pk": 5, "name": "A1", "pathstring": "Lab/A1"}],
    "part/": [{"pk": 7, "IPN": "R-10K", "name": "10k 0805", "category": 1, "ordering": 0}, {"pk": 8, "IPN": "R-100K", "name": "100k 0805", "category": 1},
              {"pk": 9, "IPN": "ASM", "name": "Demo", "assembly": True}],
    "stock/": [{"part": 7, "quantity": 3, "location": 5}],
    "bom/": [{"sub_part": 8, "reference": "R2", "quantity": 1}],
}


class InvenTree(unittest.TestCase):
    def setUp(self):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                path, _, query = self.path.removeprefix("/api/").partition("?")
                offset = int(re.search(r"offset=(\d+)|$", query)[1] or 0)
                ok = self.headers["Authorization"] == "Token secret"
                self.send_response(200 if ok and path in DATA else 401 if not ok else 404)
                self.end_headers()
                if ok and path in DATA:  # one entry per page, to test paging
                    self.wfile.write(json.dumps({"count": len(DATA[path]), "results": DATA[path][offset:offset + 1]}).encode())

            def log_message(self, *a):
                pass
        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.cfg = {**config.DEFAULTS["inventree"], "url": f"http://127.0.0.1:{self.server.server_port}/", "token": "secret", "location_prefix": "Lab"}

    def part(self, ref, val="10k", **fields):
        return {"ref": ref, "val": val, "fp": "R_0805_2012Metric", "fields": fields}

    def test_matching(self):
        r = inventree.lookup(self.cfg, "demo", [self.part("R1"), self.part("R2", "x"), self.part("R3", "?", IPN="r-100k"), self.part("R4", "47k")], "ASM")
        self.assertEqual(r["ref"], {"R1": [7, 1], "R2": [8, 0], "R3": [8, 0]})
        self.assertEqual((r["parts"][7]["places"], r["parts"][7]["qty"], r["parts"][8]["need"]), ([["A1", 3.0]], 3.0, 2.0))

    def test_errors_do_not_stop_the_page(self):
        for change in ({"token": "wrong"}, {"token": ""}, {"url": "http://127.0.0.1:1"}, {"url": ""}):
            self.assertIn("error", inventree.lookup({**self.cfg, **change}, "demo", [self.part("R1")]))


if __name__ == "__main__":
    unittest.main()
