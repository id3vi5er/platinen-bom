"""User settings in ~/.config/platinen-bom/config.json. A missing file means: all defaults."""
import copy
import json
import os
from pathlib import Path

FILE = Path(os.environ.get("PLATINEN_BOM_CONFIG") or Path.home() / ".config" / "platinen-bom" / "config.json")
DEFAULTS = {
    "language": "en",               # en or de: first language of the page and of the KiCad dialogs
    "output": "bom/assembly.html",  # relative to the board; {name} is the board's file name
    "inventree": {
        "enabled": False,           # look up storage places in an InvenTree server
        "url": "",
        "token": "",                # or token_file, or the environment variable INVENTREE_API_TOKEN
        "token_file": "",
        "location_prefix": "",      # leading part of location paths that is not worth showing
        "assemblies": {},           # {board name: IPN of the InvenTree assembly with its BOM}
    },
}


def merge(base, extra):
    out = copy.deepcopy(base)
    for k, v in extra.items():
        out[k] = merge(out[k], v) if isinstance(out.get(k), dict) and isinstance(v, dict) else v
    return out


def load():
    try:
        data = json.loads(FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        data = {}
    except (OSError, ValueError) as e:
        raise RuntimeError(f"{FILE}: {e}") from e
    if not isinstance(data, dict):
        raise RuntimeError(f"{FILE}: not a JSON object")
    return merge(DEFAULTS, data)


def save(cfg):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = FILE.with_suffix(".tmp")
    # the file may hold an API token, so only the user may read it (no effect on Windows)
    with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, FILE)
