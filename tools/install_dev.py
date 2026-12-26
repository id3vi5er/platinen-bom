#!/usr/bin/env python3
"""Copies the plugin from this checkout into KiCad, for trying out changes. Restart KiCad afterwards.

    python tools/install_dev.py [KiCad version, e.g. 10.0]

If you installed the plugin through KiCad's plugin manager as well, KiCad shows its button twice.
"""
import os
import re
import shutil
import sys
from pathlib import Path

home = Path.home()
if os.environ.get("KICAD_DOCUMENTS_HOME"):
    base = Path(os.environ["KICAD_DOCUMENTS_HOME"])
elif sys.platform.startswith("linux"):
    base = Path(os.environ.get("XDG_DATA_HOME") or home / ".local" / "share") / "kicad"
else:
    base = home / "Documents" / "KiCad"
versions = [p.name for p in base.iterdir() if re.fullmatch(r"\d+\.\d+", p.name)] if base.is_dir() else []
if len(sys.argv) < 2 and not versions:
    sys.exit(f"No KiCad folder found in {base}")
version = sys.argv[1] if len(sys.argv) > 1 else max(versions, key=lambda v: [int(n) for n in v.split(".")])
target = base / version / "scripting" / "plugins" / "platinen_bom"
source = Path(__file__).resolve().parent.parent / "platinen_bom"
target.mkdir(parents=True, exist_ok=True)
for f in source.iterdir():
    if f.is_file():
        shutil.copy(f, target / f.name)
print(target)
