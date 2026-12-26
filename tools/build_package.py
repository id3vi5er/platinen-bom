#!/usr/bin/env python3
"""Builds everything needed for KiCad's Plugin and Content Manager.

    python tools/build_package.py

dist/platinen-bom-<version>-pcm.zip   the package; upload it to the GitHub release v<version>
dist/official/packages/<identifier>/  goes into a merge request to gitlab.com/kicad/addons/metadata
repository/                           our own repository; commit it, users add the URL of repository.json
"""
import copy
import hashlib
import io
import json
import subprocess
import sys
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SLUG = "id3vi5er/platinen-bom"
RAW = f"https://raw.githubusercontent.com/{SLUG}/main/repository"
FILES = ["__init__.py", "__main__.py", "board.py", "build.py", "config.py", "inventree.py", "plugin.py", "schematic.py", "sexpr.py", "page.html", "icon.png"]


def pack(entries):
    """Zip with fixed dates, so the same content always gives the same checksum."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in entries:
            info = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            info.compress_type, info.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            z.writestr(info, data, compresslevel=9)
    return buf.getvalue()


def dump(o):
    return (json.dumps(o, indent=2, ensure_ascii=False) + "\n").encode()


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def main():
    sys.path.insert(0, str(ROOT))
    from platinen_bom import VERSION
    meta = json.loads((ROOT / "pcm" / "metadata.json").read_text(encoding="utf-8"))
    ident, entry = meta["identifier"], meta["versions"][0]
    if entry["version"] != VERSION or len(meta["versions"]) != 1:
        sys.exit(f"pcm/metadata.json must hold exactly version {VERSION}, as in platinen_bom/__init__.py")
    icon = (ROOT / "pcm" / "icon.png").read_bytes()
    entries = [("plugins/" + f, (ROOT / "platinen_bom" / f).read_bytes()) for f in FILES]
    entries += [("plugins/LICENSE", (ROOT / "LICENSE").read_bytes()), ("resources/icon.png", icon), ("metadata.json", dump(meta))]
    package = pack(entries)
    zip_name = f"platinen-bom-{VERSION}-pcm.zip"
    release = {**entry, "download_url": f"https://github.com/{SLUG}/releases/download/v{VERSION}/{zip_name}",
               "download_sha256": hashlib.sha256(package).hexdigest(), "download_size": len(package), "install_size": sum(len(d) for _, d in entries)}

    # earlier releases stay available
    listing = ROOT / "repository" / "packages.json"
    old = json.loads(listing.read_text(encoding="utf-8"))["packages"][0]["versions"] if listing.is_file() else []
    before = next((v for v in old if v["version"] == VERSION), None)
    tagged = subprocess.run(["git", "tag", "-l", f"v{VERSION}"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    if tagged and before and before["download_sha256"] != release["download_sha256"]:
        sys.exit(f"v{VERSION} is already released with other content. Raise the version first.")
    public = copy.deepcopy(meta)
    public["versions"] = [release] + [v for v in old if v["version"] != VERSION]

    write(ROOT / "dist" / zip_name, package)
    official = ROOT / "dist" / "official" / "packages" / ident
    write(official / "metadata.json", dump(public))
    write(official / "icon.png", icon)

    now = int(time.time())
    # One static file has to serve every KiCad version, and for plugins schema v1 is understood by all of them.
    v1 = {**public, "$schema": "https://go.kicad.org/pcm/schemas/v1"}
    files = {"packages.json": dump({"packages": [v1]}), "resources.zip": pack([(f"{ident}/icon.png", icon)])}
    repo = {"$schema": "https://go.kicad.org/pcm/schemas/v1#/definitions/Repository", "name": "Platinen-BOM",
            "maintainer": meta["author"]}
    for key, name in (("packages", "packages.json"), ("resources", "resources.zip")):
        write(ROOT / "repository" / name, files[name])
        repo[key] = {"url": f"{RAW}/{name}", "sha256": hashlib.sha256(files[name]).hexdigest(), "update_timestamp": now,
                     "update_time_utc": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(now))}
    write(ROOT / "repository" / "repository.json", dump(repo))
    print(f"dist/{zip_name}  {len(package)} bytes  sha256 {release['download_sha256']}\ndist/official/packages/{ident}/\nrepository/")


if __name__ == "__main__":
    main()
