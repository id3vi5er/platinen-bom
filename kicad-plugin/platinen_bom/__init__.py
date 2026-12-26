"""KiCad-Plugin: Klick auf das Icon baut die Bestückungsseite und öffnet sie im Browser.

Die eigentliche Arbeit macht erzeugen.py im Ordner aus pfad.txt (schreibt installieren.py).
"""
import os
import subprocess
import sys
import webbrowser
from pathlib import Path

import pcbnew

HIER = Path(__file__).resolve().parent


def baue(pcb):
    """Erzeugt bom/bestueckung.html neben der Platine. Gibt (Ziel, Fehlertext) zurück."""
    skript = Path((HIER / "pfad.txt").read_text(encoding="utf8").strip()) / "erzeugen.py"
    if not skript.is_file():
        return None, f"{skript} fehlt. Bitte installieren.py neu ausführen."
    python = Path(sys.executable).with_name("python.exe")
    if not python.is_file():
        return None, f"KiCad-Python fehlt: {python}"
    ziel = Path(pcb).parent / "bom" / "bestueckung.html"
    r = subprocess.run([str(python), str(skript), str(pcb), "-o", str(ziel)], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                       encoding="utf8", errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return (ziel, "") if r.returncode == 0 else (None, (r.stdout + r.stderr)[-1500:] or "Unbekannter Fehler")


class PlatinenBom(pcbnew.ActionPlugin):
    def defaults(self):
        self.name = "Bestücken und Durchmessen"
        self.category = "Read PCB"
        self.description = "Baut die Seite zum Bestücken und Durchmessen und öffnet sie im Browser"
        self.show_toolbar_button = True
        self.icon_file_name = self.dark_icon_file_name = str(HIER / "icon.png")

    def Run(self):
        import wx
        titel = "Bestücken und Durchmessen"
        pcb = pcbnew.GetBoard().GetFileName()
        if not pcb or not os.path.isfile(pcb):
            wx.MessageBox("Bitte die Platine zuerst speichern.", titel, wx.OK | wx.ICON_INFORMATION)
            return
        # Gelesen wird die gespeicherte Datei. KiCad zeigt Ungespeichertes mit * im Fenstertitel an.
        stamm = Path(pcb).stem
        if any(w.GetTitle().startswith("*") and stamm in w.GetTitle() for w in wx.GetTopLevelWindows()):
            if wx.MessageBox("Die Platine hat ungespeicherte Änderungen. Mit dem zuletzt gespeicherten Stand weitermachen?",
                             titel, wx.YES_NO | wx.ICON_QUESTION) != wx.YES:
                return
        with wx.BusyCursor():
            ziel, fehler = baue(pcb)
        if fehler:
            wx.MessageBox(fehler, titel, wx.OK | wx.ICON_ERROR)
        else:
            webbrowser.open(ziel.as_uri())


PlatinenBom().register()
