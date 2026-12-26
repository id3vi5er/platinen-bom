"""Lagerorte aus dem InvenTree im Heimnetz (nur lesend). Der Token bleibt lokal und kommt nicht in die Seite."""
import datetime, json, os, re, socket, sys, urllib.parse
from pathlib import Path

HELFER = Path.home() / ".claude" / "skills" / "bauteil-inventar" / "scripts"
MERKER = Path(__file__).with_name("baugruppen.json")
ART = {"R": "widerst", "C": "kondensat", "L": "spule"}


def baugruppe(platine, neu=None):
    """InvenTree-Baugruppe zu einer Platine; --baugruppe merkt sie sich in baugruppen.json."""
    d = json.loads(MERKER.read_text(encoding="utf8")) if MERKER.is_file() else {}
    if neu:
        d[platine] = neu.upper()
        MERKER.write_text(json.dumps(d, indent=1, ensure_ascii=False) + "\n", encoding="utf8")
    return d.get(platine)


def vorschlag(inv, i, ref, wert, bauform):
    """Genau ein Teil passt zu Wert und Bauform, sonst nichts."""
    w = i.woerter(wert)
    kat = ART.get(re.match(r"[A-Za-z]*", ref)[0].upper())
    if kat:
        groesse = re.search(r"(?<!\d)(0201|0402|0603|0805|1206|1210)(?!\d)", bauform)
        if not w or not groesse:
            return None
        def ok(t):
            tok = i.woerter(t["name"])
            heu = inv.heuhaufen(t)
            return kat in inv.katpfad(t).lower() and groesse[1] in heu and any(x in (w[0], w[0] + "r", w[0] + "f") for x in tok) and i.passt(w[1:], heu)
    else:
        if not any(len(x) >= 4 and re.search(r"\d", x) and re.search(r"[a-z]", x) for x in w):
            return None
        def ok(t):
            return i.passt(w, inv.heuhaufen(t))
    treffer = [t for t in inv.teile if not t.get("assembly") and ok(t)]
    return treffer[0] if len(treffer) == 1 else None


def lagerorte(platine, teile, neu=None):
    """teile = [(Bezeichner, Wert, Bauform)] -> {stand, teile: {IPN: …}, ref: {Bezeichner: [IPN, Vorschlag?]}} oder {fehler}"""
    ipn = baugruppe(platine, neu)
    try:
        sys.path.insert(0, str(HELFER))
        import inventar as i
        u = urllib.parse.urlparse(i.SERVER)
        socket.create_connection((u.hostname, u.port or 80), timeout=3).close()
        inv = i.Inventar()
        ref, bedarf, da = {}, {}, {t[0] for t in teile}
        if ipn:
            for z in i.alle("bom/", part=inv.finde(ipn)["pk"]):
                treffer = {t.strip().split(" ")[0] for t in re.split(r"[,;/]", z.get("reference") or "") if t.strip()} & da
                for r in treffer:
                    ref[r] = [z["sub_part"], 0]
                if treffer:
                    bedarf[z["sub_part"]] = bedarf.get(z["sub_part"], 0) + float(z["quantity"])
        # gleiche Sorte = gleiches Teil, danach Suche nach Wert und Bauform
        sorte = {}
        for r, w, b in teile:
            if r in ref:
                sorte.setdefault((r.rstrip("0123456789"), w, b), ref[r][0])
        for r, w, b in teile:
            if r in ref:
                continue
            k = (r.rstrip("0123456789"), w, b)
            if k in sorte:
                ref[r] = [sorte[k], 0]
            elif t := vorschlag(inv, i, r, w, b):
                ref[r] = [t["pk"], 1]
            else:
                continue
            bedarf[ref[r][0]] = bedarf.get(ref[r][0], 0) + 1
        aus = {}
        for t in inv.teile:
            if t["pk"] in bedarf:
                aus[t["pk"]] = {"ipn": t.get("IPN"), "name": t["name"], "menge": inv.menge(t), "bestellt": float(t.get("ordering") or 0),
                                "bedarf": bedarf[t["pk"]], "orte": [[inv.ortname(s.get("location")), float(s["quantity"])] for s in inv.bestand.get(t["pk"], [])]}
        return {"stand": datetime.datetime.now().strftime("%d.%m., %H:%M"), "baugruppe": ipn, "teile": aus, "ref": ref}
    except (OSError, ImportError, SystemExit, KeyError, ValueError) as e:
        return {"fehler": f"{type(e).__name__}: {e}"}
