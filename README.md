# Platinen-BOM

Macht aus einer KiCad-Platine eine HTML-Seite, die dich durch Heraussuchen, Bestücken und Durchmessen führt. Eine Datei je Platine, läuft offline im Browser und lässt sich komplett mit der Tastatur bedienen.

![Bestücken: Liste links, Zoom in der Mitte, Karte und Bauteil rechts](bilder/bestuecken.png)

## Was es kann

### Stückliste
Alle Bauteile nach Art und Wert, zum Abhaken beim Heraussuchen. Auf Wunsch mit Lagerort und Bestand aus InvenTree.

![Stückliste mit Lagerorten](bilder/stueckliste.png)

### Bestücken
Bauteil für Bauteil, gleiche Werte nacheinander. Die Karte zeigt, wo auf der Platine du gerade bist. Die Farben stehen für die Baugruppe im Schaltplan. (Bild ganz oben)

### Netze
Netze einzeln hervorheben, eingeblendet lassen und umfärben. Die Oberseite ist grün, die Unterseite blau.

![Netze auf beiden Seiten](bilder/netze.png)

### Testen
Führt durch den Durchgangstest: Prüfspitzen auf A und B, dann „Piept“ oder „Piept nicht“, und es geht zur nächsten Messung.

![Durchgangstest mit den Messpunkten A und B](bilder/testen.png)

Jeder Modus außer der Stückliste hat drei Ansichten: **Werkbank**, **Fokus** und **Beide Seiten**. Der Fortschritt bleibt im Browser gespeichert.

## Einrichten

Du brauchst Windows, KiCad und darin das Plugin [Interactive HTML BOM](https://github.com/openscopeproject/InteractiveHtmlBom) aus dem KiCad-Paketmanager. Getestet mit KiCad 10.

```
git clone https://github.com/id3vi5er/platinen-bom.git
cd platinen-bom
python kicad-plugin/installieren.py
```

Danach KiCad neu starten. Den Ordner nicht verschieben, sonst das Installationsskript noch einmal ausführen.

## Benutzen

**In KiCad:** Platine speichern und im Platineneditor auf das Icon <img src="kicad-plugin/platinen_bom/icon.png" height="20" alt="Bestücken und Durchmessen"> klicken. Der Browser öffnet sich mit der fertigen Seite.

**Ohne KiCad-Fenster:** Die `.kicad_pcb` auf `Platine hierher ziehen.bat` ziehen, oder:

```
python erzeugen.py pfad/zur/platine.kicad_pcb
```

Die Seite liegt danach als `bom/bestueckung.html` neben der Platine. Die Platine selbst wird nur gelesen. Nach Änderungen einfach neu erzeugen.

## Tasten

| Taste | Wirkung |
|---|---|
| <kbd>S</kbd> <kbd>B</kbd> <kbd>N</kbd> <kbd>T</kbd> | Stückliste, Bestücken, Netze, Testen |
| <kbd>←</kbd> <kbd>→</kbd> | zurück, weiter |
| <kbd>↑</kbd> <kbd>↓</kbd> | andere Bauteilsorte, anderes Netz oder andere Zeile |
| <kbd>Leertaste</kbd> | erledigt, Netz einblenden oder „piept“ |
| <kbd>X</kbd> | piept nicht |
| <kbd>F</kbd> | Platine wenden |
| <kbd>+</kbd> <kbd>−</kbd> | Zoom |
| <kbd>1</kbd> <kbd>2</kbd> <kbd>3</kbd> | Ansicht wechseln |
| <kbd>C</kbd> | Farben |
| <kbd>Esc</kbd> | Netz abwählen |
| <kbd>D</kbd> | hell / dunkel |

## Gut zu wissen

- **Farben nach Baugruppe:** Sie kommen aus fett gesetzten Titeln im Schaltplan. Ein Bauteil gehört zum Titel links über ihm. Ohne Titel wird nach Bauteilart gefärbt.
- **Lagerorte:** Beim ersten Mal die InvenTree-Baugruppe angeben, zum Beispiel `--baugruppe B0188`. Sie wird je Platine gemerkt. Die Orte sind der Stand beim Erzeugen. Die Abfrage nutzt ein eigenes lokales Hilfsskript, das nicht in diesem Repo liegt. Ohne das Skript entsteht die Seite ohne Lagerorte.
- **KiCad an einem anderen Ort:** Pfad zur `python.exe` von KiCad in der Umgebungsvariable `KICAD_PYTHON` angeben.
- **Aussehen ändern:** Alles steckt in `vorlage.html`.
