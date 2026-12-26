#!/usr/bin/env python3
"""Baut aus einer .kicad_pcb eine einzelne, offline nutzbare HTML-Seite zum Bestücken und Durchmessen.

    python erzeugen.py <platine.kicad_pcb> [-o ziel.html]

Ohne -o entsteht bom/bestueckung.html neben der Platine. Die Platine wird nur gelesen (Arbeit an einer Kopie).
Zugehörigkeit = fett gesetzte Blocktitel im Schaltplan; Bauteile gehören zum Titel links oben von ihnen.
"""
import argparse, glob, json, os, re, shutil, subprocess, sys, tempfile

HIER = os.path.dirname(os.path.abspath(__file__))


def kicad_python():
    orte = [os.environ.get("KICAD_PYTHON", ""), r"U:\Software\Kicad\10.0\bin\python.exe"]
    orte += sorted(glob.glob(r"C:\Program Files\KiCad\*\bin\python.exe"), reverse=True)
    for o in orte:
        if o and os.path.isfile(o):
            return o
    sys.exit("KiCad-Python nicht gefunden. Pfad in KICAD_PYTHON setzen.")


def plugin():
    m = os.path.expanduser(r"~\Documents\KiCad\*\3rdparty\plugins\org_openscopeproject_InteractiveHtmlBom")
    t = sorted(glob.glob(m), key=lambda p: float(re.search(r"KiCad[\\/](\d+\.\d+)", p)[1]), reverse=True)
    if not t:
        sys.exit("Plugin InteractiveHtmlBom nicht gefunden.")
    return os.path.join(t[0], "generate_interactive_bom.py")


# ---------- Schaltplan ----------
def sexpr(s):
    st = [[]]
    for m in re.finditer(r'"((?:[^"\\]|\\.)*)"|([()])|([^\s()"]+)', s):
        if m[2] == "(":
            st.append([])
        elif m[2] == ")":
            x = st.pop()
            st[-1].append(x)
        else:
            st[-1].append(re.sub(r"\\(.)", r"\1", m[1]) if m[1] is not None else m[3])
    return st[0][0]


def kinder(x, name):
    return [k for k in x if isinstance(k, list) and k and k[0] == name]


def bloecke(datei, gesehen=None):
    """{Bezeichner: Blocktitel} aus dem Schaltplan samt Unterblättern"""
    gesehen = set() if gesehen is None else gesehen
    datei = os.path.abspath(datei)
    if datei in gesehen or not os.path.isfile(datei):
        return {}
    gesehen.add(datei)
    w = sexpr(open(datei, encoding="utf8").read())
    pos = lambda k: tuple(float(v) for v in kinder(k, "at")[0][1:3])
    titel = []
    for t in kinder(w, "text"):
        font = kinder((kinder(t, "effects") or [[]])[0], "font")
        if font and (kinder(font[0], "bold") == [["bold", "yes"]] or "bold" in font[0]):
            titel.append((*pos(t), t[1].split("\n")[0].strip()))
    aus = {}
    for s in kinder(w, "symbol"):
        refs = {r[1] for i in kinder(s, "instances") for p in kinder(i, "project") for q in kinder(p, "path") for r in kinder(q, "reference")}
        refs |= {p[2] for p in kinder(s, "property") if p[1] == "Reference"}
        x, y = pos(s)
        ueber = [t for t in titel if t[1] <= y + 1 and t[0] <= x + 8]
        if ueber:
            zeile = max(t[1] for t in ueber)
            block = max((t for t in ueber if zeile - t[1] < 6), key=lambda t: t[0])[2]
            aus.update({r: block for r in refs if not r.startswith("#")})
    for b in kinder(w, "sheet"):
        for p in kinder(b, "property"):
            if p[1] in ("Sheetfile", "Sheet file"):
                aus.update(bloecke(os.path.join(os.path.dirname(datei), p[2]), gesehen))
    return aus


# ---------- Platine ----------
def main():
    sys.stdout.reconfigure(encoding="utf8")
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("platine")
    a.add_argument("-o", "--ziel")
    a.add_argument("--baugruppe", help="InvenTree-Baugruppe zu dieser Platine, z. B. B0188 (wird gemerkt)")
    arg = a.parse_args()
    try:
        import pcbnew
    except ImportError:
        sys.exit(subprocess.call([kicad_python(), os.path.abspath(__file__), *sys.argv[1:]]))
    pcb = os.path.abspath(arg.platine)
    if not pcb.endswith(".kicad_pcb") or not os.path.isfile(pcb):
        sys.exit("Bitte eine vorhandene .kicad_pcb angeben.")
    stamm = pcb[: -len(".kicad_pcb")]
    ziel = os.path.abspath(arg.ziel or os.path.join(os.path.dirname(pcb), "bom", "bestueckung.html"))
    with tempfile.TemporaryDirectory() as tmp:
        kopie = os.path.join(tmp, os.path.basename(pcb))
        shutil.copy(pcb, kopie)
        if os.path.isfile(stamm + ".kicad_pro"):
            shutil.copy(stamm + ".kicad_pro", tmp)
        r = subprocess.run([sys.executable, plugin(), "--no-browser", "--no-compression", "--include-tracks", "--include-nets",
                            "--dest-dir", tmp, "--name-format", "ibom", kopie], env={**os.environ, "INTERACTIVE_HTML_BOM_NO_DISPLAY": "1"},
                           capture_output=True, text=True, errors="replace")
        if not os.path.isfile(os.path.join(tmp, "ibom.html")):
            sys.exit("iBOM-Plugin fehlgeschlagen:\n" + r.stdout[-1500:] + r.stderr[-1500:])
        html = open(os.path.join(tmp, "ibom.html"), encoding="utf8").read()
        daten = json.JSONDecoder().raw_decode(html, re.search(r"var pcbdata = ", html).end())[0]
        pins = {}
        for f in pcbnew.LoadBoard(kopie).GetFootprints():
            pins.setdefault(f.GetReference(), []).extend(
                [p.GetNumber(), round(p.GetPosition().x / 1e6, 3), round(p.GetPosition().y / 1e6, 3)] for p in f.Pads())
    daten.get("drawings", {}).pop("fabrication", None)
    bl = bloecke(stamm + ".kicad_sch")
    bom = [x for g in daten["bom"]["both"] for x in g]
    felder = daten["bom"]["fields"]
    sys.path.insert(0, HIER)
    from lager import lagerorte
    lager = lagerorte(os.path.basename(stamm), [(x[0], *felder[str(x[1])][:2]) for x in bom], arg.baugruppe)
    extra = {"lager": lager, "pins": pins, "block": bl, "name": os.path.basename(stamm)}
    js = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    v = open(os.path.join(HIER, "vorlage.html"), encoding="utf8").read()
    v = v.replace("/*DATA*/0", js(daten), 1).replace("/*EXTRA*/0", js(extra), 1)
    os.makedirs(os.path.dirname(ziel), exist_ok=True)
    with open(ziel, "w", encoding="utf8", newline="\n") as f:
        f.write(v)
    refs = [x[0] for x in bom]
    print(f"{ziel}\n{len(refs)} Bauteile, {len({bl[r] for r in refs if r in bl})} Blöcke, ohne Block: {', '.join(r for r in refs if r not in bl) or 'keine'}")
    if "fehler" in lager:
        print("Ohne Lagerorte, InvenTree nicht abrufbar:", lager["fehler"])
    else:
        print(f"Lager: {len(lager['ref'])} Bauteile zugeordnet, ohne Teil: {', '.join(r for r in refs if r not in lager['ref']) or 'keine'}")


if __name__ == "__main__":
    main()
