---
entity_id: fix_3878_dwd_neue_ablage
type: bugfix
created: 2026-12-16
updated: 2026-12-16
status: implemented
workflow: dwd-neue-ablage-3878
supersedes: []
version: "1.0"
tags: [dwd, icon-d2, icon-eu, thunder, bugfix]
---

# DWD-Direktabruf aus der neuen Ablage (ICON-D2 + ICON-EU, Dreiecksgitter) – #3878

## Approval

- [x] Approved (Auto-Freigabe, Briefing-Ampel grün, 2026-12-16)

## Purpose

Der DWD hat die alte Ablage `weather/nwp/icon-*/grib/` zum 30.11.2026 abgeschaltet; `de_direct` (ICON-D2) und `eu_direct` (ICON-EU) bekommen nur noch 404, Gewittersignale und die Notfall-Grundvorhersage fehlen. Die Provider lesen künftig aus `weather/nwp/v1/m/…` (Dreiecksgitter, CCSDS-Kompression) ohne neue Abhängigkeit.

## Source

- **File:** `src/providers/dwd_icon_gitter.py` (neu), `src/providers/dwd.py`, `src/providers/dwd_eu.py`
- **Identifier:** `_build_url`, `_read_point_value`, `_RasterWindow`, `_decode_window`, `_PointWindowCache`, `_thunder_lade`, `_thunder_point` (neu: Gitter-Baustein)

Schicht: Python-Core (`src/providers/`). Kein Frontend-, kein Go-Anteil, keine Nutzerdaten (Mandantentrennung nicht berührt), kein Trip/Vergleich-Pendant. Kanäle: nur der Eingang der Gewittersignale ändert sich; Briefing-/Alarm-Inhalt je Kanal bleibt, alle vier Kanäle profitieren gleich.

## Scope

- **LoC:** App-Code ≤ 250 (neu ~130, `dwd.py` ~±80, `dwd_eu.py` ~±40); Tests, Fixtures, Doku zusätzlich
- **Files:** 1 neu + 2 geändert (App-Code)
- **Effort:** medium

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| rasterio/GDAL (vorhanden, 3.12) | library | GRIB lesen, CCSDS inklusive; keine neue Abhängigkeit |
| numpy, httpx | library | Zellabstand, Abruf (httpx lässt `%3A` unverändert, 16.12. geprüft) |
| `providers.http` (`capped_timeout_or_raise`, `stop_at_deadline`) | module | Frist `deadline_at`, Timeout/Retry je Provider |
| `providers.base` (`ProviderRequestError`) | module | Fehlerabbildung in `fetch_forecast` |
| `src/services/trip_report_scheduler.py:2742` | module | liest `BASE_URL`/`PRODUKTIV_BASE_URL` (Test-Naht), unverändert, solange die Namen bleiben |
| ADR-0047 | decision | Direktweg als Unabhängigkeit von Open-Meteo |

## Implementation Details

Messwerte und verworfene Alternativen: `docs/context/dwd-neue-ablage-3878.md`.

**1. Neu `src/providers/dwd_icon_gitter.py`** (von beiden Providern genutzt)
- Adresse: `<BASE_URL><PARAM GROSS>/r/<JJJJ-MM-TT>T<HH>%3A00/s/PT<HHH>H00M.grib2`; `BASE_URL` = `https://opendata.dwd.de/weather/nwp/v1/m/icon-d2/p/` bzw. `…/icon-eu/p/`. Die Namen `BASE_URL`, `PRODUKTIV_BASE_URL`, `_build_url` bleiben in den Providern.
- GRIB lesen: Abschnitt 3 im Speicher durch ein formales 1×N-Gitter (Template 3.0) ersetzen, dann rasterio/GDAL (Probe im Kontext). Kein bz2 mehr. Gitterkennung = Gitternummer + UUID aus dem ursprünglichen Abschnitt 3 (Bytes 14:35; D2 Gitter 47, EU Gitter 62; in Daten, CLAT und CLON identisch). Unerwartetes Template oder kaputte Datei = Parsing-Fehler → `None`, nicht gecacht, wie bisher.
- Koordinaten: `CLAT`/`CLON` desselben Laufs, Schritt `PT000H00M`, float32. Schlüssel = Gitterkennung (nicht Lauf, nicht Modellname); höchstens 4 Gitter im Prozess (LRU); Laden unter Sperre je Gitter; über den Abrufweg des jeweiligen Providers (gleicher Timeout/Retry) und dieselbe `deadline_at`. Passen Kennung oder Zellzahl nicht zu den Daten → Koordinatenfehler, nie ein Wert.
- Eigener Ausnahmetyp für Koordinatenfehler (kein `httpx.HTTPStatusError`): 404 auf CLAT/CLON löst keinen Lauf-Rückfall aus, zählt in `de_direct` als fehlgeschlagener Abruf (`fehlgeschlagen`), wird nicht gemerkt, nächster Abruf versucht neu. `fetch_forecast`: `ProviderRequestError`; `eu_direct`: `None` plus Warnung.
- Nächste Zelle: kleinster Abstand über alle Zellen (Längengrad mit cos(Breite) gewichtet, Längen-Umlauf beachtet), Ergebnis je (Gitter, Ort) gemerkt, begrenzt. Höchstabstand D2 3 km, EU 9 km, sonst `None`. Ersetzt das Klemmen auf den Rand in `dwd.py`.

**2. `dwd.py`:** Grundvorhersage (T_2M, U_10M, V_10M, TOT_PREC) und 9 Gewittergrößen aus der neuen Ablage. Koordinaten erst nach dem Datenabruf laden (Kennung steht in den Daten). Punkt-Fenster-Cache bleibt: Fenster = Zellnummern-Liste um die nächste Zelle (etwa ±0,4° wie bisher) plus float64-Werte; Liste je (Gitter, Mittelzelle) zwischen URLs geteilt; Duplikaterkennung über diese Identität statt `row0/col0`; Obergrenzen (2048 URLs, 8 je URL, 2800 gesamt, < 40 MB) bleiben. Ein Ort außerhalb des Gebiets ist cachebar (Wert `None`) und lädt nicht jedes Mal neu.

**3. `dwd_eu.py`:** vier Größen LPI_CON_MAX, CAPE_ML, CAPE_CON, CIN_ML. Kein fester Fehlwert, nur die Markierung der Datei.

**4. Unverändert:** Laufabstände 3 h/6 h, Rückfall auf ältere Läufe, Zeitbudgets, Fehlwertregeln (9999, `cin_ml` −999,9), Kumulationsrechnung (GRAU_GSP, TOT_PREC), LPI-Schwellen, Egress-Freigabe, Journal.

**5. Doku:** Modul-Docstrings, `docs/specs/modules/provider_dwd.md`, `docs/reference/decision_matrix.md` (Zeilen 73–85), neues ADR `docs/adr/0138-dwd-icon-neue-ablage-dreiecksgitter.md` samt README-Index (Nummer vor dem Ausliefern gegen `origin/main` prüfen).

**Nicht im Umfang:** #3877; #3879 (Totalausfall wird weiter als „kein Gewitter“ gebucht).

## Expected Behavior

- **Input:** Ort (Breite/Länge), Zeitfenster; Abruf von Daten-, CLAT- und CLON-Dateien der neuen DWD-Ablage.
- **Output:** Gewittersignale (D2: 9, EU: 4 Größen) und Notfall-Grundvorhersage wie vor der Abschaltung; außerhalb des Gebiets oder bei Fehlwert keine Angabe (`None`).
- **Side effects:** Koordinaten je Gitter im Prozess (≈ 10,5 MB für beide Gitter); ein zusätzlicher Abruf je Gitter und Prozess. Keine neuen Berechtigungen, Schlüssel oder Abhängigkeiten.

## Test Plan

### Automated Tests (TDD RED)
- [ ] Kern (ohne Netz, lokaler HTTP-Server): echte alte Gewitter-Aufzeichnungen (August 2026) über einen Test-Helfer in den neuen Rahmen (Abschnitt 3 → Template 3.101, Datenteil unverändert, CLAT/CLON aus Pixelmitten in Rohreihenfolge) und das neue Adressschema; ergibt dieselben Werte wie vor dem Umstieg (de_direct 9, eu_direct 4 Größen).
- [ ] Neue echte Aufzeichnungen der neuen Ablage (CLAT, CLON, je eine Größe pro Modell, mindestens drei Orte) gegen unabhängig bestimmte nächste Zelle.
- [ ] Koordinatenfehler (404, Störung, falsche Kennung, falsche Zellzahl), Ladeanzahl (parallele Threads, neuer Lauf, neue Kennung), Lauf-Rückfall bei 404 der Daten, Cache-Obergrenzen, Ort außerhalb des Gebiets, Fehlwerte.
- [ ] Keine Mocks, keine Dateiinhalt-Checks. Live-Tests getrennt (nur `/e2e-verify`/Deploy): echte Dienstwerte gegen Open-Meteo.

## Acceptance Criteria

- **AC-1:** Given eine echte Alpen-Gewitterlage der Aufzeichnung und die neue DWD-Ablage / When `de_direct` die Gewittersignale für einen Alpen-Ort abruft / Then liefert er alle 9 Größen mit denselben Werten wie vor dem Umstieg.
  - Test: Aufzeichnung über Test-Helfer im neuen Rahmen an lokalem Server; Werte gleich der Erwartung der alten Fassung.

- **AC-2:** Given dieselbe Gewitterlage in der neuen ICON-EU-Ablage / When `eu_direct` die Gewittersignale für einen Ort in Europa abruft / Then liefert er die 4 Größen (LPI_CON_MAX, CAPE_ML, CAPE_CON, CIN_ML) mit denselben Werten wie vor dem Umstieg.
  - Test: wie AC-1 für ICON-EU, ohne festen Fehlwert.

- **AC-3:** Given Open-Meteo ist vollständig ausgefallen / When die Grundvorhersage für einen Ort angefordert wird / Then liefert der DWD-Direktweg Temperatur, Wind und Regen je Stunde für 24 Stunden aus der neuen Ablage.
  - Test: `fetch_forecast` gegen lokalen Server; 24 Stundenwerte, Regen aus der Kumulationsrechnung.

- **AC-4:** Given echte neue Aufzeichnungen (CLAT, CLON, Daten) / When Werte für mindestens drei Orte abgerufen werden / Then stammen sie aus der unabhängig bestimmten nächsten Zelle; eine Verwechslung von Breite und Länge oder eine Verschiebung um eine Zelle fällt auf.
  - Test: Erwartungszelle per eigener Rechnung (Brute-Force, nicht die Produktivfunktion); Orte so gewählt, dass Nachbarzellen verschiedene Werte tragen.

- **AC-5:** Given ein Ort außerhalb des Gebiets (weiter als 3 km bzw. 9 km von der nächsten Zelle) oder eine Zelle mit Fehlwert / When abgerufen wird / Then gibt es keine Angabe, weder 0 noch den Randwert; in `de_direct` lädt ein erneuter Abruf nicht neu (`eu_direct` hat wie bisher keinen Datei-Zwischenspeicher).
  - Test: Ort außerhalb von D2/EU und Randzelle mit Fehlwert 9999; Ergebnis `None`; in `de_direct` Wiederholung ohne weitere Dateiabrufe.

- **AC-6:** Given CLAT/CLON fehlen (404), sind gestört oder tragen eine falsche Gitterkennung / When Gewittersignale oder Grundvorhersage abgerufen werden / Then zählt der Abruf als gescheitert, es gibt keinen Lauf-Rückfall und keinen Wert, und der nächste Abruf erholt sich, sobald die Koordinaten wieder da sind.
  - Test: Server liefert 404 auf CLAT, danach korrekt; erster Abruf `fehlgeschlagen` und keine älteren Läufe angefragt, zweiter liefert Werte.

- **AC-7:** Given mehrere gleichzeitige Abrufe, ein neuer Lauf oder ein geändertes Gitter / When Werte für ein Gebiet abgerufen werden / Then werden CLAT/CLON je Gitter nur einmal geladen; eine neue Gitterkennung lädt neu.
  - Test: parallele Threads gegen Server mit Zähler; Zähler 1 je Gitter, bei neuem Lauf unverändert, bei neuer Kennung +1.

- **AC-8:** Given die Daten des neuesten Laufs liefern 404 / When Gewittersignale abgerufen werden / Then fällt der Abruf wie bisher auf den nächstälteren Lauf zurück (höchstens 2 Stufen).
  - Test: Server mit 404 für neuesten Lauf; Werte stammen aus dem Vorlauf.

- **AC-9:** Given mehrere Segmente und Orte im selben Gebiet / When Gewittersignale abgerufen werden / Then wird jede Datei nur einmal geladen, und die Cache-Obergrenzen (2048 URLs, 8 je URL, 2800 gesamt, < 40 MB) gelten.
  - Test: Abrufzähler am Server; Cache-Größen nach Überlauf begrenzt.

- **AC-10:** Given der echte DWD-Dienst / When die Temperatur in 2 m Höhe für denselben Zeitpunkt an Orten in Deutschland und den Alpen (Berlin, Brocken, Zugspitze; ICON-D2) sowie auf Korsika (Calvi, Ajaccio; ICON-EU) über den neuen Leseweg gelesen wird / Then weicht sie an jedem dieser fünf Orte höchstens 3 °C vom Wert desselben Modells bei Open-Meteo ab, und jede der 9 bzw. 4 Gewittergrößen ist beim Dienst abrufbar und lesbar.
  - Test: Live, getrennt von den Kern-Tests; T_2M von ICON-EU wird nur für diesen Vergleich über den gemeinsamen Gitter-Baustein gelesen (`eu_direct` liefert sie nicht aus). Referenz je Modell: `icon_d2` bzw. `icon_eu`, gleicher Gültigkeitszeitpunkt.

- **AC-11 (nachgelagert):** Given die Auslieferung auf Staging und Prod / When ein Bericht echt zugestellt wird und danach ein Lauf im Prod-Log betrachtet wird / Then enthält der Gewitterdaten-Abruf keinen 404 und das Prod-Log für einen Lauf keine 404 auf Modelldaten von `opendata.dwd.de`.
  - Test: Staging-Bericht über Stalwart-Testpostfach mit Gewitterdaten; Log-Auswertung Prod (404 eines noch unveröffentlichten Laufs mit erfolgreichem Rückfall ausgenommen).

## Definition of Done

- [ ] AC-1 bis AC-9 durch Kern-Tests belegt (zuerst rot, dann grün), Adversary mit Mutations-Gegenprobe ohne offenen Befund
- [ ] AC-10 live gegen den echten Dienst belegt
- [ ] AC-11 auf Staging und danach auf Prod belegt; Nachweis im Issue #3878
- [ ] ADR, `provider_dwd.md`, `decision_matrix.md` und Modul-Docstrings aktualisiert

## Known Limitations

- Fällt CLAT/CLON des DWD aus, fehlen alle Werte dieses Anbieters bis zur Erholung; Totalausfall-Erkennung gehört zu #3879.
- Zellen können von Open-Meteo abweichen (z. B. München: andere Zelle, 6,5 gegen 8,1 °C); der Vergleich gilt nur an Orten gleicher Höhe.
- Eine Gitteränderung des DWD (ICON-EU am 06.10.2026 angekündigt) wird über die Gitterkennung erkannt, nicht durch festes Wissen.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** ADR-0138 (neu, `docs/adr/0138-dwd-icon-neue-ablage-dreiecksgitter.md`)
- **Rationale:** GDAL mit umgeschriebenem Abschnitt 3 statt `eccodes` (≈ 40 MB, zweite GRIB-Bibliothek, kippt „rasterio reicht“ #1143/#1144), statt Open-Meteo (nähme dem Direktweg seinen Zweck, ADR-0047) und statt eingecheckter Koordinaten (veralten still bei Gitteränderung).

## Changelog

- 2026-12-16: Initial spec created
