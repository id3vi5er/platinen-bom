# Platinen-BOM

[English](README.md)

Macht aus einer KiCad-Platine eine HTML-Seite, die dich durch Heraussuchen, Bestücken und Durchmessen führt. Die Seite läuft offline im Browser und lässt sich komplett mit der Tastatur bedienen. Sie spricht Deutsch und Englisch.

![Bestücken: Liste links, Zoom in der Mitte, Karte und Bauteil rechts](images/assemble.jpg)

## Was es kann

- **Stückliste:** alle Bauteile nach Art und Wert, zum Abhaken beim Heraussuchen. Auf Wunsch mit Lagerort und Bestand aus InvenTree. ([Bild](images/parts-list.jpg))
- **Bestücken:** Bauteil für Bauteil, gleiche Werte nacheinander. Die Karte zeigt, wo du gerade bist, die Farben zeigen die Baugruppe im Schaltplan. Setzt du die Vias selbst, zum Beispiel auf einer gefrästen Platine, schalte sie mit <kbd>V</kbd> dazu: Sie stehen dann vor den Bauteilen in der Liste, heben sich auf der Karte ab und lassen sich einzeln abhaken.
- **Netze:** hervorheben, eingeblendet lassen und umfärben. Die Oberseite ist grün, die Unterseite blau. ([Bild](images/nets.jpg))
- **Testen:** geführter Durchgangstest. Prüfspitzen auf A und B, dann „Piept“ oder „Piept nicht“, und es geht zur nächsten Messung. ([Bild](images/test.jpg))

Es gibt drei Ansichten: **Werkbank**, **Fokus** und **Beide Seiten**. Der Fortschritt bleibt im Browser gespeichert. **Stand sichern** schreibt ihn in eine Datei, **Stand laden** holt ihn zurück, auch auf einem anderen Rechner.

## Einrichten

In KiCad die **Verwaltung für Erweiterungen und Inhalte** öffnen, auf **Verwalten…** klicken und dieses Repository hinzufügen:

```
https://raw.githubusercontent.com/id3vi5er/platinen-bom/main/repository/repository.json
```

Dann auswählen, **Platinen-BOM** installieren und die Änderungen anwenden. Alternativ das Zip aus den [Releases](https://github.com/id3vi5er/platinen-bom/releases) laden und aus der Datei installieren.

Gedacht für KiCad 8 bis 10, getestet mit KiCad 10 unter Windows. Ein weiteres Plugin ist nicht nötig.

## Benutzen

Platine speichern und im Platineneditor auf <img src="platinen_bom/icon.png" height="20" alt="das Platinen-BOM-Icon"> klicken. Der Browser öffnet sich mit der fertigen Seite. Sie liegt als `bom/assembly.html` neben der Platine, die selbst nie verändert wird. Nach Änderungen einfach noch einmal klicken.

**Ohne KiCad**, mit Python ab 3.8 und ohne weitere Pakete:

```
python -m platinen_bom pfad/zur/platine.kicad_pcb --open --lang de
```

Unter Windows geht es auch per Ziehen auf `Drop board here.bat`.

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
| <kbd>1</kbd> <kbd>2</kbd> <kbd>3</kbd> | Ansicht |
| <kbd>C</kbd> | Farben |
| <kbd>V</kbd> | Vias beim Bestücken ein / aus |
| <kbd>A</kbd> | alle Netze ausblenden |
| <kbd>Esc</kbd> | Netz abwählen |
| <kbd>D</kbd> | hell / dunkel |
| <kbd>L</kbd> | Deutsch / Englisch |
| <kbd>Strg</kbd>+<kbd>S</kbd> <kbd>Strg</kbd>+<kbd>O</kbd> | Stand als Datei sichern, Stand laden |

Auf Englisch heißen die Modustasten <kbd>P</kbd> <kbd>A</kbd> <kbd>N</kbd> <kbd>T</kbd>, und <kbd>H</kbd> blendet alle Netze aus.

## Einstellungen

Im Platineneditor unter **Werkzeuge → Externe Plugins → Platinen-BOM settings** (nach dem Umstellen auf Deutsch und einem Neustart „Platinen-BOM Einstellungen“). Gespeichert wird in `~/.config/platinen-bom/config.json`.

### Lagerorte aus InvenTree

Standardmäßig aus. Häkchen setzen, Serveradresse und API-Token eintragen, Verbindung testen. Ein Benutzer mit Leserechten reicht, das Plugin schreibt nie in InvenTree. Der Token bleibt in der Einstellungsdatei und kommt nie in eine Seite. Lagerorte und Teilenamen stehen dagegen in der Seite, also vor dem Weitergeben daran denken.

Zugeordnet wird in dieser Reihenfolge:

1. Stückliste einer InvenTree-Baugruppe, wenn du ihre IPN zur Platine einträgst.
2. Ein Feld am Bauteil namens `IPN`, `InvenTree`, `MPN` oder `Part Number`.
3. Wert und Bauform. Solche Vorschläge sind in der Liste gekennzeichnet.

Die Orte sind der Stand beim Erzeugen. Nur in der Datei gibt es `token_file` (Token aus einer anderen Datei lesen) und `location_prefix` (vorderen Teil der Lagerpfade ausblenden).

## Gut zu wissen

- **Baugruppen** kommen aus dem Schaltplan: Ein fett gesetzter Text ist ein Titel, und ein Bauteil gehört zum Titel links über ihm. Auf Unterblättern ohne Titel zählt der Blattname. Fehlt beides, zeigen die Farben die Bauteilart.
- Bauteile mit **Nicht bestücken** oder **Aus Stückliste ausschließen** fehlen auf der Seite.
- Kupferflächen vor dem Speichern füllen (<kbd>B</kbd>), sonst fehlen sie.
- Platinen aus KiCad 5 oder älter zuerst mit einem aktuellen KiCad öffnen und speichern.
- Nicht gezeigt werden Bilder, Tabellen, Bemaßungen und Barcodes im Bestückungsdruck.

[MIT-Lizenz](LICENSE)
