# Platinen-BOM: Bestücken, Netze, Durchgangstest

Eine HTML-Datei je Platine, offline nutzbar. Vorbild ist Interactive HTML BOM.

- **Erzeugen:** `python erzeugen.py <platine.kicad_pcb>` oder die `.kicad_pcb` auf `Platine hierher ziehen.bat` ziehen. Ergebnis: `bom/bestueckung.html` neben der Platine (`-o` für ein anderes Ziel). Nach Änderungen an der Platine neu erzeugen, der Fortschritt bleibt im Browser erhalten.
- **Aus KiCad:** Icon „Bestücken und Durchmessen“ in der Leiste des Platineneditors. Baut die Seite aus der gespeicherten Platine und öffnet den Browser. Einrichten: `python kicad-plugin/installieren.py`, danach KiCad neu starten. Das Plugin ruft diesen Ordner auf; wird er verschoben, neu installieren.
- **Stückliste (S):** alle Bauteile nach Art und Wert zum Heraussuchen, eigene Haken getrennt vom Bestücken. Klick auf ein Kürzel zeigt das Bauteil auf der Platine. Strg+P druckt sie.
- **Lagerorte:** kommen beim Erzeugen aus InvenTree im Heimnetz (nur lesend, Stand steht in der Spalte). Einmal je Platine `--baugruppe B0188` angeben, das merkt sich `baugruppen.json`. Bauteile ohne Eintrag in der Baugruppe werden nach Wert und Bauform gesucht und als Vorschlag markiert. Ohne Heimnetz entsteht die Seite ohne Lagerorte.
- **Braucht:** KiCad (Pfad sonst in `KICAD_PYTHON`) und das Plugin InteractiveHtmlBom. Die Platine wird nur gelesen.
- **Zugehörigkeit (Farben):** kommt aus den fett gesetzten Blocktiteln im Schaltplan; ein Bauteil gehört zum Titel links über ihm. Ohne Titel wird nach Bauteilart gefärbt.
- **Oberfläche ändern:** `vorlage.html`, danach neu erzeugen. `entwurf/` ist der alte Layout-Entwurf.

Tasten: ←/→ weiter, ↑/↓ andere Sorte oder anderes Netz, Leertaste = bestückt / einblenden / piept, X = piept nicht, C = Farben (Liste) bzw. Netzfarbe, Esc = Netz abwählen, F = Seite, +/− = Zoom, 1/2/3 = Ansicht, S/B/N/T = Modus, D = dunkel.
