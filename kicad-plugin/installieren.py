#!/usr/bin/env python3
"""Kopiert das Plugin in den KiCad-Benutzerordner (Standard: neueste Version, sonst z. B. `installieren.py 9.0`)."""
import shutil, sys
from pathlib import Path

hier = Path(__file__).resolve().parent
kicad = Path.home() / "Documents" / "KiCad"
version = sys.argv[1] if len(sys.argv) > 1 else max((p.name for p in kicad.iterdir() if p.name.replace(".", "").isdigit()), key=float)
ziel = kicad / version / "scripting" / "plugins" / "platinen_bom"
ziel.mkdir(parents=True, exist_ok=True)
for n in ("__init__.py", "icon.png"):
    shutil.copy(hier / "platinen_bom" / n, ziel / n)
(ziel / "pfad.txt").write_text(str(hier.parent), encoding="utf8")
print(ziel)
