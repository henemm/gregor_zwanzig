# Adversary Dialog — dwd-neue-ablage-3878
Spec: docs/specs/modules/fix_3878_dwd_neue_ablage.md
Datum: 2026-12-16 08:16

## Checkliste
- [x] **Input:** Ort (Breite/Länge), Zeitfenster; Abruf von Daten-, CLAT- und CLON-Dateien der neuen DWD-Ablage.
- [x] **Output:** Gewittersignale (D2: 9, EU: 4 Größen) und Notfall-Grundvorhersage wie vor der Abschaltung; außerhalb des Gebiets oder bei Fehlwert keine Angabe (`None`).
- [x] **Side effects:** Koordinaten je Gitter im Prozess (≈ 10,5 MB für beide Gitter); ein zusätzlicher Abruf je Gitter und Prozess. Keine neuen Berechtigungen, Schlüssel oder Abhängigkeiten.
- [x] **AC-1:** Given eine echte Alpen-Gewitterlage der Aufzeichnung und die neue DWD-Ablage / When `de_direct` die Gewittersignale für einen Alpen-Ort abruft / Then liefert er alle 9 Größen mit denselben Werten wie vor dem Umstieg.
- [x] **AC-2:** Given dieselbe Gewitterlage in der neuen ICON-EU-Ablage / When `eu_direct` die Gewittersignale für einen Ort in Europa abruft / Then liefert er die 4 Größen (LPI_CON_MAX, CAPE_ML, CAPE_CON, CIN_ML) mit denselben Werten wie vor dem Umstieg.
- [x] **AC-3:** Given Open-Meteo ist vollständig ausgefallen / When die Grundvorhersage für einen Ort angefordert wird / Then liefert der DWD-Direktweg Temperatur, Wind und Regen je Stunde für 24 Stunden aus der neuen Ablage.
- [x] **AC-4:** Given echte neue Aufzeichnungen (CLAT, CLON, Daten) / When Werte für mindestens drei Orte abgerufen werden / Then stammen sie aus der unabhängig bestimmten nächsten Zelle; eine Verwechslung von Breite und Länge oder eine Verschiebung um eine Zelle fällt auf.
- [x] **AC-5:** Given ein Ort außerhalb des Gebiets (weiter als 3 km bzw. 9 km von der nächsten Zelle) oder eine Zelle mit Fehlwert / When abgerufen wird / Then gibt es keine Angabe, weder 0 noch den Randwert; in `de_direct` lädt ein erneuter Abruf nicht neu (`eu_direct` hat wie bisher keinen Datei-Zwischenspeicher).
- [x] **AC-6:** Given CLAT/CLON fehlen (404), sind gestört oder tragen eine falsche Gitterkennung / When Gewittersignale oder Grundvorhersage abgerufen werden / Then zählt der Abruf als gescheitert, es gibt keinen Lauf-Rückfall und keinen Wert, und der nächste Abruf erholt sich, sobald die Koordinaten wieder da sind.
- [x] **AC-7:** Given mehrere gleichzeitige Abrufe, ein neuer Lauf oder ein geändertes Gitter / When Werte für ein Gebiet abgerufen werden / Then werden CLAT/CLON je Gitter nur einmal geladen; eine neue Gitterkennung lädt neu.
- [x] **AC-8:** Given die Daten des neuesten Laufs liefern 404 / When Gewittersignale abgerufen werden / Then fällt der Abruf wie bisher auf den nächstälteren Lauf zurück (höchstens 2 Stufen).
- [x] **AC-9:** Given mehrere Segmente und Orte im selben Gebiet / When Gewittersignale abgerufen werden / Then wird jede Datei nur einmal geladen, und die Cache-Obergrenzen (2048 URLs, 8 je URL, 2800 gesamt, < 40 MB) gelten.
- [x] **AC-10:** Given der echte DWD-Dienst / When die Temperatur in 2 m Höhe für denselben Zeitpunkt an Orten in Deutschland und den Alpen (Berlin, Brocken, Zugspitze; ICON-D2) sowie auf Korsika (Calvi, Ajaccio; ICON-EU) über den neuen Leseweg gelesen wird / Then weicht sie an jedem dieser fünf Orte höchstens 3 °C vom Wert desselben Modells bei Open-Meteo ab, und jede der 9 bzw. 4 Gewittergrößen ist beim Dienst abrufbar und lesbar.
- [ ] **AC-11 (nachgelagert):** Given die Auslieferung auf Staging und Prod / When ein Bericht echt zugestellt wird und danach ein Lauf im Prod-Log betrachtet wird / Then enthält der Gewitterdaten-Abruf keinen 404 und das Prod-Log für einen Lauf keine 404 auf Modelldaten von `opendata.dwd.de`. — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** Alle betroffenen Testdateien gruen (415 Tests, einzeln nacheinander), AC-10 live gruen (D2 14, EU 8 Tests gegen den echten Dienst). Rund 40 Mutationen per String-Ersetzung mit externer Sicherung; rot u. a.: Breite/Laenge vertauscht, cos-Gewicht, Laengen-Umlauf, Zelle +1, Hoechstabstand, Kennungspruefung, Fehlwert, cin_ml-Marker, Sperre je Gitter, Frist beim Warten, Lauf der Koordinaten, Ausnahme-Abbildung. Befund F-A1 (MEDIUM, per Probe nachgestellt) und F-A2 (LOW). Ueberlebt: M15 (Ladesperre entfernt), M18 (Duplikaterkennung ohne Ort), M8 (Zellzahl bei bekanntem Gitter), G34/Z1 (Merker unbegrenzt), G36 (float64), E4 (NaN in EU). Verdict der Runde: AMBIGUOUS, vom Orchestrator als BROKEN gewertet und nachgebessert.
**Implementierer:** F-A1 behoben: eigener Merker `lauf_da` nach erfolgreichem Download, getrennt von `bestaetigt` (das liest das Vorwaermen als Erfolg). Acht neue Testfunktionen schliessen alle ueberlebenden Mutationen, jede einzeln rot nachgewiesen.
Code reference: src/providers/dwd_icon_gitter.py:71 (lies_datei; AC-1, AC-2, AC-4)
Code reference: src/providers/dwd_icon_gitter.py:96 (lade_gitter, Sperre und Kennung; AC-6, AC-7)
Code reference: src/providers/dwd_icon_gitter.py:136 (naechste_zelle, Hoechstabstand; AC-4, AC-5, F-A2)
Code reference: src/providers/dwd.py:606 (Grundvorhersage; AC-3)
Code reference: src/providers/dwd.py:652 (Lauf-Rueckfall; AC-6, AC-8)
Code reference: src/providers/dwd.py:329 (Fenster-Cache; AC-5, AC-9)
Code reference: src/providers/dwd_eu.py:240 (Punktwert ICON-EU ohne festen Fehlwert; AC-2, AC-5)

### Runde 2
**Adversary:** Probe zu F-A1 erneut: de_direct fragt nur noch den neuesten Lauf an, die Koordinatenluecke bleibt Luecke. Nebenlaeufigkeit, Cache-Treffer, Wechselwirkung mit `index` nach einem Rueckfall und Vorwaerm-Erfolg angegriffen, kein Befund. Alle frueher ueberlebenden Mutationen jetzt rot, dazu vier neue an der F-A1-Stelle (L1 bis L4) rot. Sechs Testdateien auf dem Endstand gruen, Live-Datei D2 gruen (docs/artifacts/dwd-neue-ablage-3878/adversary-testlauf.txt). Dateien danach bytegleich.
**Implementierer:** F-A2 bleibt bewusst offen: gedeckelt und nur bei einem Gitterwechsel des DWD wirksam. AC-11 wird nach der Auslieferung auf Staging und Prod belegt.
Code reference: src/providers/dwd.py:693 (Merker lauf_da)

## Findings

```json
[
 {
  "id": "F-A1",
  "severity": "MEDIUM",
  "category": "edge_case",
  "description": "de_direct: nach einem Koordinatenfehler galt der Lauf als unbestaetigt, ein spaeteres 404 loeste einen Lauf-Rueckfall aus (gemischte Laeufe). BEHOBEN: Merker lauf_da, in Runde 2 bestaetigt",
  "evidence": "src/providers/dwd.py:652, src/providers/dwd.py:693",
  "remediation": "erledigt, Test test_ac6_lauf_gilt_nach_der_ersten_geladenen_datei_als_vorhanden"
 },
 {
  "id": "F-A2",
  "severity": "LOW",
  "category": "edge_case",
  "description": "lru_cache haelt verdraengte Gitter fest (je ~5 MB), nur bei Gitterwechsel des DWD innerhalb eines Prozesslebens",
  "evidence": "src/providers/dwd_icon_gitter.py:136",
  "remediation": "bewusst offen, gedeckelt"
 }
]
```

## Herkunft der Vorbedingungen

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict

VERDICT: VERIFIED

## Geprüfte Dateien

- sha256:2aaa2f87061c9e7ef42535872958ca09e4ad0a5299c4da1402a4ef95d8985f40  src/providers/dwd.py
- sha256:9b031934cb519e54859b8d8295fc47f37fbe8b1626691692a672ac90f7bcfb12  src/providers/dwd_eu.py
- sha256:286c55c276ce009f8488da9a004f5c4e32487e46761efd87ffb49749ec126ee1  src/providers/dwd_icon_gitter.py

## Prüfbasis

- base: 6aa46855571972e99aee5751e1b6bb4ec0301c9c
- blob:260c3dc038fdff36dace408f2ad7d37a63bbe6d0  src/providers/dwd.py
- blob:262f3fcb13ac7571fc757bf3d4d61d6f45020229  src/providers/dwd_eu.py
- blob:555b42f63fe69578831fd6f3c591b09881d60109  src/providers/dwd_icon_gitter.py
- fp:d8bf1c74f5e40eb1ef55042b0a0a49c5cc4f0d674c0c2c591695b8197bf1c90d  src/providers/dwd.py
- fp:a8cadbcfbb222b218db66c13443a81c4844fca820e8c0b2a270bbe6d24805fdd  src/providers/dwd_eu.py
- fp:12dda9d53fa73b6ec325c80e29f95bb34239ae88bc840dbfec6a4e86ffe59512  src/providers/dwd_icon_gitter.py
