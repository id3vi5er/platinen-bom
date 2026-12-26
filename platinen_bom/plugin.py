"""KiCad side: a toolbar button that makes the page and opens it, and a settings dialog."""
import os
import webbrowser
from pathlib import Path

import pcbnew
import wx

from . import config, inventree
from .board import BoardError
from .build import build

HERE = Path(__file__).resolve().parent
NAME = "Platinen-BOM"
TEXT = {
    "en": {
        "run": "Assemble and test board (Platinen-BOM)", "run_tip": "Makes a page for picking, placing and testing the parts and opens it in the browser",
        "set": "Platinen-BOM settings", "set_tip": "Language, output file and InvenTree connection",
        "save_first": "Please save the board first.", "unsaved": "The board has unsaved changes. Continue with the last saved version?",
        "language": "Language", "output": "Page (relative to the board)", "enable": "Show storage places from InvenTree in the parts list",
        "url": "Server address", "token": "API token", "token_tip": "Create it in InvenTree under your user settings. A user with read access is enough. The token is stored in {0} and never put into a page.",
        "assembly": "Assembly for {0} (IPN, optional)", "assembly_tip": "The BOM of this InvenTree assembly links references to parts. Without it, parts are matched by IPN or MPN fields, then by value and package.",
        "test": "Test connection", "ok": "Connected, {0} parts found.",
    },
    "de": {
        "run": "Bestücken und Durchmessen (Platinen-BOM)", "run_tip": "Baut die Seite zum Heraussuchen, Bestücken und Durchmessen und öffnet sie im Browser",
        "set": "Platinen-BOM Einstellungen", "set_tip": "Sprache, Ausgabedatei und Verbindung zu InvenTree",
        "save_first": "Bitte die Platine zuerst speichern.", "unsaved": "Die Platine hat ungespeicherte Änderungen. Mit dem zuletzt gespeicherten Stand weitermachen?",
        "language": "Sprache", "output": "Seite (relativ zur Platine)", "enable": "Lagerorte aus InvenTree in der Stückliste zeigen",
        "url": "Serveradresse", "token": "API-Token", "token_tip": "In InvenTree in den Benutzereinstellungen erzeugen. Ein Benutzer mit Leserechten reicht. Der Token liegt in {0} und kommt nie in eine Seite.",
        "assembly": "Baugruppe zu {0} (IPN, optional)", "assembly_tip": "Die Stückliste dieser InvenTree-Baugruppe ordnet Bezeichner den Teilen zu. Ohne sie wird nach den Feldern IPN oder MPN gesucht, dann nach Wert und Bauform.",
        "test": "Verbindung testen", "ok": "Verbunden, {0} Teile gefunden.",
    },
}


def text(cfg):
    return TEXT.get(cfg["language"], TEXT["en"])


def load_config():
    """Settings, or None after telling the user why they cannot be read."""
    try:
        return config.load()
    except RuntimeError as e:
        wx.MessageBox(str(e), NAME, wx.OK | wx.ICON_ERROR)
        return None


class Settings(wx.Dialog):
    def __init__(self, parent, cfg, board):
        t = text(cfg)
        super().__init__(parent, title=t["set"], style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.cfg, self.board, self.t = cfg, board, t
        inv = cfg["inventree"]
        outer, grid = wx.BoxSizer(wx.VERTICAL), wx.FlexGridSizer(2, 8, 12)
        grid.AddGrowableCol(1)

        def row(label, ctrl, tip=None):
            grid.Add(wx.StaticText(self, label=label), 0, wx.ALIGN_CENTER_VERTICAL)
            grid.Add(ctrl, 1, wx.EXPAND)
            if tip:
                ctrl.SetToolTip(tip)
            return ctrl

        self.language = row(t["language"], wx.Choice(self, choices=["English", "Deutsch"]))
        self.language.SetSelection(1 if cfg["language"] == "de" else 0)
        self.output = row(t["output"], wx.TextCtrl(self, value=cfg["output"]))
        grid.AddSpacer(1)
        self.enable = wx.CheckBox(self, label=t["enable"])
        self.enable.SetValue(bool(inv["enabled"]))
        grid.Add(self.enable)
        self.url = row(t["url"], wx.TextCtrl(self, value=inv["url"], size=(420, -1)))
        self.url.SetHint("https://inventree.example.org")
        token_tip = t["token_tip"].format(config.FILE)
        self.token = row(t["token"], wx.TextCtrl(self, value=inv["token"], style=wx.TE_PASSWORD), token_tip)
        self.assembly = wx.TextCtrl(self, value=inv["assemblies"].get(board, "")) if board else None
        if board:
            row(t["assembly"].format(board), self.assembly, t["assembly_tip"])
        grid.AddSpacer(1)
        self.test = wx.Button(self, label=t["test"])
        grid.Add(self.test)
        outer.Add(grid, 0, wx.EXPAND | wx.ALL, 14)
        hint = wx.StaticText(self, label=token_tip)
        hint.Wrap(620)
        outer.Add(hint, 0, wx.LEFT | wx.RIGHT, 14)
        outer.Add(self.CreateButtonSizer(wx.OK | wx.CANCEL), 0, wx.EXPAND | wx.ALL, 14)
        self.SetSizerAndFit(outer)
        self.enable.Bind(wx.EVT_CHECKBOX, lambda _: self.update())
        self.test.Bind(wx.EVT_BUTTON, lambda _: self.check())
        self.update()

    def update(self):
        for c in (self.url, self.token, self.assembly, self.test):
            if c:
                c.Enable(self.enable.GetValue())

    def result(self):
        inv = self.cfg["inventree"]
        assemblies = dict(inv["assemblies"])
        if self.assembly:
            assemblies.pop(self.board, None)
            if self.assembly.GetValue().strip():
                assemblies[self.board] = self.assembly.GetValue().strip()
        return {**self.cfg, "language": "de" if self.language.GetSelection() else "en", "output": self.output.GetValue().strip() or config.DEFAULTS["output"],
                "inventree": {**inv, "enabled": self.enable.GetValue(), "url": self.url.GetValue().strip(), "token": self.token.GetValue().strip(), "assemblies": assemblies}}

    def check(self):
        try:
            with wx.BusyCursor():
                n = inventree.check(self.result()["inventree"])
        except (inventree.InvenTreeError, KeyError, TypeError) as e:
            wx.MessageBox(str(e), self.t["test"], wx.OK | wx.ICON_ERROR, self)
        else:
            wx.MessageBox(self.t["ok"].format(n), self.t["test"], wx.OK | wx.ICON_INFORMATION, self)


class MakePage(pcbnew.ActionPlugin):
    def defaults(self):
        t = start_text()
        self.name, self.description, self.category = t["run"], t["run_tip"], "Read PCB"
        self.show_toolbar_button = True
        self.icon_file_name = self.dark_icon_file_name = str(HERE / "icon.png")

    def Run(self):
        cfg = load_config()
        if not cfg:
            return
        t = text(cfg)
        pcb = pcbnew.GetBoard().GetFileName()
        if not pcb or not os.path.isfile(pcb):
            wx.MessageBox(t["save_first"], NAME, wx.OK | wx.ICON_INFORMATION)
            return
        # The page is made from the saved file. KiCad marks unsaved changes with * in the window title.
        if any(w.GetTitle().startswith("*") and Path(pcb).stem in w.GetTitle() for w in wx.GetTopLevelWindows()):
            if wx.MessageBox(t["unsaved"], NAME, wx.YES_NO | wx.ICON_QUESTION) != wx.YES:
                return
        try:
            with wx.BusyCursor():
                out, _ = build(pcb, cfg=cfg)
        except (BoardError, OSError) as e:
            wx.MessageBox(str(e), NAME, wx.OK | wx.ICON_ERROR)
        else:
            webbrowser.open(Path(out).as_uri())


class EditSettings(pcbnew.ActionPlugin):
    def defaults(self):
        t = start_text()
        self.name, self.description, self.category = t["set"], t["set_tip"], "Read PCB"
        self.show_toolbar_button = False
        self.icon_file_name = str(HERE / "icon.png")

    def Run(self):
        cfg = load_config()
        if not cfg:
            return
        pcb = pcbnew.GetBoard().GetFileName()
        dialog = Settings(wx.GetActiveWindow(), cfg, Path(pcb).stem if pcb else "")
        try:
            if dialog.ShowModal() == wx.ID_OK:
                config.save(dialog.result())
        except OSError as e:
            wx.MessageBox(str(e), NAME, wx.OK | wx.ICON_ERROR)
        finally:
            dialog.Destroy()


def start_text():
    try:
        return text(config.load())
    except RuntimeError:
        return TEXT["en"]


def register():
    MakePage().register()
    EditSettings().register()
