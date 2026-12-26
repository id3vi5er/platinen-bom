"""Platinen-BOM: one HTML page for picking, placing and testing the parts of a KiCad board."""
import sys

VERSION = "1.0.0"

if "pcbnew" in sys.modules:  # loaded by KiCad's plugin manager, not from the command line
    from .plugin import register

    register()
