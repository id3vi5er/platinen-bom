"""Optional: storage places and stock from an InvenTree server. Read-only, off unless enabled in the settings.

The token is only sent to the configured server and never ends up in the generated page.
"""
import datetime
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

CATEGORY = {"R": ("resist", "widerst"), "C": ("capacit", "kondensat"), "L": ("induct", "coil", "spule", "drossel")}
PART_FIELDS = ("ipn", "inventree", "partnumber", "mpn", "manufacturerpartnumber", "manufacturer_part_number")
UNIT = re.compile(r"((k|m|meg)?(ohm|ω|r)?|[pnuµμm]?[fh]|[mk]?(v|a|w|hz))", re.I)
SPLIT = re.compile(r"\s+|,(?=\s|$)|[()\[\];|/·*]")


class InvenTreeError(Exception):
    pass


class _SameHost(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlparse(newurl).hostname != urllib.parse.urlparse(req.full_url).hostname:
            raise InvenTreeError("the server redirects to another host")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class Client:
    def __init__(self, cfg):
        self.url = cfg["url"].strip().rstrip("/")
        if not re.match(r"https?://", self.url):
            raise InvenTreeError("no server address set")
        self.token = os.environ.get("INVENTREE_API_TOKEN", "").strip() or cfg["token"].strip()
        if not self.token and cfg["token_file"]:
            try:
                self.token = Path(cfg["token_file"]).expanduser().read_text(encoding="utf-8").strip()
            except OSError as e:
                raise InvenTreeError(f"token file: {e}") from e
        if not self.token:
            raise InvenTreeError("no API token set")
        self.opener = urllib.request.build_opener(_SameHost)

    def get(self, path, timeout=20, **query):
        url = f"{self.url}/api/{path}" + ("?" + urllib.parse.urlencode(query) if query else "")
        req = urllib.request.Request(url, headers={"Authorization": f"Token {self.token}", "Accept": "application/json"})
        try:
            with self.opener.open(req, timeout=timeout) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            raise InvenTreeError("the server rejects the token" if e.code in (401, 403) else f"HTTP {e.code} for {path}") from e
        except (OSError, ValueError) as e:
            raise InvenTreeError(str(getattr(e, "reason", e))) from e

    def all(self, path, **query):
        out = []
        while True:
            d = self.get(path, limit=500, offset=len(out), **query)
            if isinstance(d, list):
                return d
            out += d["results"]
            if not d["results"] or len(out) >= d["count"]:
                return out

    def optional(self, *calls):
        """First call that works; paths differ between InvenTree versions."""
        for path, query in calls:
            try:
                return self.all(path, **query)
            except InvenTreeError:
                pass
        return []


def check(cfg):
    """Quick test for the settings dialog. Returns the number of parts."""
    c = Client(cfg)
    d = c.get("part/", timeout=5, limit=1)
    return d["count"] if isinstance(d, dict) else len(d)


def words(text):
    """'2,2 kΩ, ±1 %' -> ['2.2kr', '1', '%']: a unit on its own is joined to the number before it."""
    out = []
    for w in SPLIT.split(str(text)):
        if w and out and re.fullmatch(r"[\d.,]+", out[-1]) and UNIT.fullmatch(w):
            out[-1] += w
        elif w:
            out.append(w)
    norm = (w.lower().replace("µ", "u").replace("μ", "u").replace("ω", "r").replace("ohm", "r").replace(",", ".").replace("±", "") for w in out)
    return [w for w in norm if w]


def matches(terms, hay):
    """Values (starting with a digit) only match at the start of a word, else '0r' would find '330r'."""
    return all(("|" + t) in hay if t[:1].isdigit() else t in hay for t in terms)


class Stock:
    def __init__(self, cfg):
        c = self.client = Client(cfg)
        c.get("part/", timeout=4, limit=1)  # fail fast if the server is away
        self.prefix = cfg["location_prefix"].strip("/")
        self.categories = {k["pk"]: k.get("pathstring") or k["name"] for k in c.all("part/category/")}
        self.places = {k["pk"]: k.get("pathstring") or k["name"] for k in c.all("stock/location/")}
        self.parts = c.all("part/")
        self.items, self.mpn, self.params = {}, {}, {}
        for s in c.all("stock/", in_stock="true"):
            self.items.setdefault(s["part"], []).append(s)
        for m in c.optional(("company/part/manufacturer/", {})):
            if m.get("MPN"):
                self.mpn.setdefault(m["part"], []).append(m["MPN"])
        for p in c.optional(("parameter/", {"model_type": "part.part"}), ("part/parameter/", {})):
            self.params.setdefault(p.get("model_id") or p.get("part"), []).append(p.get("data"))
        self.hay = {}
        for t in self.parts:
            fields = [t.get("name"), t.get("IPN"), t.get("description"), t.get("keywords"), self.category(t), *self.mpn.get(t["pk"], []), *self.params.get(t["pk"], [])]
            self.hay[t["pk"]] = "|" + "|".join(w for f in fields if f for w in words(f)) + "|"

    def category(self, part):
        return self.categories.get(part.get("category"), "")

    def place(self, pk):
        p = self.places.get(pk, "")
        return p[len(self.prefix) + 1:] if self.prefix and p.startswith(self.prefix + "/") else p

    def by_number(self, number):
        """Part with exactly this IPN, manufacturer number or name."""
        n = number.strip().lower()
        for names in (lambda t: [t.get("IPN")], lambda t: self.mpn.get(t["pk"], []), lambda t: [t.get("name")]):
            hits = [t for t in self.parts if any((x or "").strip().lower() == n for x in names(t))]
            if n and len(hits) == 1:
                return hits[0]
        return None

    def guess(self, ref, val, footprint):
        """The one part that fits value and package, otherwise nothing."""
        w, hints = words(val), CATEGORY.get(re.match(r"[A-Za-z]*", ref)[0].upper())
        if hints:
            size = re.search(r"(?<!\d)(01005|0201|0402|0603|0805|1206|1210|1812|2010|2512)(?!\d)", footprint)
            if not w or not size:
                return None

            def fits(t):
                hay = self.hay[t["pk"]]
                return (any(h in self.category(t).lower() for h in hints) and size[1] in hay
                        and any(x in (w[0], w[0] + "r", w[0] + "f", w[0] + "h") for x in words(t["name"])) and matches(w[1:], hay))
        else:
            if not any(len(x) >= 4 and re.search(r"\d", x) and re.search(r"[a-z]", x) for x in w):
                return None

            def fits(t):
                return matches(w, self.hay[t["pk"]])
        hits = [t for t in self.parts if not t.get("assembly") and fits(t)]
        return hits[0] if len(hits) == 1 else None


def lookup(cfg, board, parts, assembly=None):
    """{time, assembly, parts: {pk: …}, ref: {reference: [pk, guessed?]}} or {error}."""
    assembly = assembly or cfg["assemblies"].get(board)
    try:
        s = Stock(cfg)
        ref, need, known = {}, {}, {p["ref"] for p in parts}
        if assembly:
            a = s.by_number(assembly)
            if not a:
                raise InvenTreeError(f"no assembly {assembly}")
            for line in s.client.all("bom/", part=a["pk"]):
                hits = {t.strip().split(" ")[0] for t in re.split(r"[,;/]", line.get("reference") or "") if t.strip()} & known
                for r in hits:
                    ref[r] = [line["sub_part"], 0]
                if hits:
                    need[line["sub_part"]] = need.get(line["sub_part"], 0) + float(line["quantity"])

        def kind(p):
            return p["ref"].rstrip("0123456789"), p["val"], p["fp"]

        kinds = {}
        for p in parts:
            if p["ref"] in ref:
                kinds.setdefault(kind(p), ref[p["ref"]][0])
        for p in parts:
            if p["ref"] in ref:
                continue
            numbers = [v for k, v in p["fields"].items() if k.lower().replace(" ", "") in PART_FIELDS and v]
            exact = next((t for t in map(s.by_number, numbers) if t), None)
            if exact:
                ref[p["ref"]] = [exact["pk"], 0]
            elif kind(p) in kinds:
                ref[p["ref"]] = [kinds[kind(p)], 0]
            elif t := s.guess(p["ref"], p["val"], p["fp"]):
                ref[p["ref"]] = [t["pk"], 1]
            else:
                continue
            pk = ref[p["ref"]][0]
            need[pk] = need.get(pk, 0) + 1
        out = {}
        for t in s.parts:
            if t["pk"] in need:
                items = s.items.get(t["pk"], [])
                out[t["pk"]] = {"ipn": t.get("IPN") or "", "name": t["name"], "qty": sum(float(i["quantity"]) for i in items), "ordered": float(t.get("ordering") or 0),
                                "need": need[t["pk"]], "places": [[s.place(i.get("location")), float(i["quantity"])] for i in items]}
        ref = {r: v for r, v in ref.items() if v[0] in out}
        return {"time": datetime.datetime.now().strftime("%Y-%m-%dT%H:%M"), "assembly": assembly, "parts": out, "ref": ref}
    except InvenTreeError as e:
        return {"error": str(e)}
    except (KeyError, TypeError, ValueError) as e:
        return {"error": f"unexpected answer ({type(e).__name__}: {e})"}
