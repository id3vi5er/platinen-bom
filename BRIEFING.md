# Briefing: Bestückungs- und Durchgangstest-Oberfläche für Platinen

## Ziel
Eigene HTML-Oberfläche nach dem Vorbild von „Interactive HTML BOM“ (KiCad-Plugin). Sie hilft beim Bestücken von Hand und beim Durchmessen einer Platine. Sie muss für beliebige Platinen funktionieren, nicht nur für das Beispiel. Gesucht sind zuerst mehrere Layout-Vorschläge.

## Gewünscht
1. **Bestücken wie in der iBOM:** Stückliste mit Bezeichner, Wert, Bauform; Bauteil auf der Platine markiert; abhakbar.
2. **Netze:** anzeigen, einzeln ein- und ausblenden, hervorheben.
3. **Durchgangstest-Modus:** Netz ist markiert, Messpunkte anpiepen, mit Pfeiltaste zum nächsten Schritt.
4. **Tastatur zuerst:** links/rechts = voriges/nächstes Bauteil, alles Wichtige ohne Maus.
5. **Leichter Zoom** auf das aktuelle Bauteil, dazu eine **große Übersichtskarte** mit der aktuellen Position.
6. **Ober- und Unterseite** jederzeit klar unterscheidbar.

## Ideen von Claude (noch nicht abgestimmt)
- Tasten: ←/→ Schritt, ↑/↓ Gruppe oder Netz, Leertaste = erledigt/piept, X = Fehler, F = Seite wechseln, N = Netze, T = Testmodus.
- Durchgangstest führt Punkt A → Punkt B, mit Ergebnis je Schritt und Fehlerliste am Ende.
- Unterseite gespiegelt zeigen, so wie man sie nach dem Wenden sieht; eigene Farbe je Seite.
- Zusätzlicher Test für Lötaugen: Oberseite gegen Unterseite, weil gefräste Platinen keine Durchkontaktierung haben.
- Zusätzlich Kurzschlusstest zwischen benachbarten Netzen.
- Fortschritt lokal speichern, eine einzige HTML-Datei, offline nutzbar.

## Beispielplatine: Steuerplatine Handscanner v3
- 87,5 × 55 mm, untere linke Ecke abgeschrägt, rundes Loch Ø 14, 2 Lagen, selbst gefräst (keine Durchkontaktierung).
- 51 Bauteile in 34 Stücklistenzeilen: 47 oben, 4 unten (C13, R14, R15, J13). Dazu 6 Befestigungslöcher. J7/J8 sind laut Projektdoku nur Reserve und bleiben unbestückt.
- 39 Netze mit mindestens 2 Pads, dazu 11 einzelne unbenutzte Pads. 150 Pads an den 39 Netzen, das ergibt 111 Messungen (Pad zu Pad je Netz).
- 46 Lötaugen zwischen den Lagen.
- Größte Netze: GND (32 Pads), VBAT_SW (14), +5V (7), +3V3 (6), IMU_3V3 (5). Die meisten haben nur 2 bis 4 Pads.
- Bauteile: SMD 0805, SOT-23, SMA/SMB/SMC, Elkos, JST-XH-Stecker, XT60, Drahtlötaugen, Module (ESP32-C3 SuperMini, TMC2209, IMU, 5-V-Wandler).

## Daten
- Quelle ist die `pcbdata`-Struktur der iBOM (v2.12.0): Umriss, Bestückungsdruck, Footprints mit Pads (Lage, Größe, Form, Netz), Leiterbahnen, Masseflächen, Netzliste, Stückliste. Einheit mm, y nach unten.
- **Die normale iBOM enthält keine Netze und Leiterbahnen.** Beim Erzeugen müssen „Include tracks/zones“ und „Include nets“ an sein (`--include-tracks --include-nets`).
- Beigelegt: `beispiel/handscanner-v3_pcbdata.json` (Rohdaten) und `beispiel/handscanner-v3_ibom_mit_netzen.html` (fertige iBOM mit Netzen).
- **Pin-Nummern fehlen in den iBOM-Daten** (nur Reihenfolge der Pads). Sie stehen in `beispiel/handscanner-v3_pins.json`: je Bauteil [Pin, Funktion, x, y], direkt aus der `.kicad_pcb`.
- Bedienbarer Entwurf mit drei Layouts: `entwurf/layouts.html` (Quelle `vorlage.html`, bauen mit `node bauen.js`).

## Noch offen
- Einsatzgerät (PC-Monitor, Laptop oder Tablet am Lötplatz), hell oder dunkel, Name des Werkzeugs.
