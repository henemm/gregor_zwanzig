---
entity_id: fix_3642_gehzeit_label
type: bugfix
created: 2026-12-03
updated: 2026-12-03
status: draft
superseded_by: [feat_3260_s6c_tote_reste_sperrliste (HOURLY_EXCLUDED_METRIC_IDS aus dem Katalog abgeleitet statt handgepflegt)]
workflow: fix-3642-gehzeit-label
version: "1.0"
tags: [metric-catalog, i18n, trip-exklusiv]
---

# Fix #3642: Hinweis „(Gehzeit)“ an vier Temperatur-Tageswerten entfernen

## Approval

- [ ] Approved

## Purpose

Seit #3091 (PO-Entscheidung 2026-11-30, ADR-0035-Nachtrag) stammen alle Überblickswerte aus dem Tagesfenster. Der Zusatz „(Gehzeit)“ bzw. „(walking hours)“ an vier Temperatur-Metriken ist damit inhaltlich falsch und wird in DE und EN ersatzlos gestrichen. Der Zusatz war bisher zugleich der Anker der Trip-Exklusivitäts-Wache; dieser Anker wird durch ein Registerfeld `trip_exklusiv` ersetzt.

## Source

- **File:** `src/app/metric_catalog.py`
- **Identifier:** `MetricDefinition` (neues Feld `trip_exklusiv`), `_METRICS`-Einträge `temperature_day_low`, `temperature_day_high`, `wind_chill_day_low`, `wind_chill_day_high`, `_ENGLISH_NAMES`

Schicht: Python-Core (`src/app/`); Editor und Inbound-Hilfe lesen die Namen nur aus dem Register (`/api/metrics`), im Frontend wird nichts dupliziert (ADR-0104).

Querschnitt: Trip/Ortsvergleich-Teilung unberührt (die vier bleiben im Ortsvergleich ungeboten); keine Nutzerdaten bewegt (nur Kennungen gespeichert), daher kein Zwei-Nutzer-Test nötig; Kanäle: Hilfetext SMS/Telegram (Inbound) zeigt die neuen Namen, Briefing-Inhalt selbst ändert sich nicht.

## Estimated Scope

- **LoC:** +/- ca. 120 (< 150, überwiegend mechanische Textersetzung)
- **Files:** ca. 14
- **Effort:** low

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `src/app/metric_catalog.py` | module | Single Source der Bezeichnungen (label_de, `_ENGLISH_NAMES`) |
| `/api/metrics` | endpoint | liefert Namen an Editor-Metrikliste |
| Inbound-Hilfe (SMS/Telegram „Hilfe“) | module | liest Namen aus dem Register |
| `HOURLY_EXCLUDED_METRIC_IDS` | Konstante | bleibt unverändert (Obermenge, nicht Anker) |
| `scripts/elementliste_aus_mockup.ts` | Skript | erzeugt `elementliste.json` neu |
| #3091, #1848 (Scheibe C), #2662, #3154/#3204/#3250/#3419 | Issues | Kontext, Umbenennungsmuster, Mockup-Abgleichkette |

## Scope

### Affected Files

| Datei | Änderung | Beschreibung |
|---|---|---|
| `src/app/metric_catalog.py` | MODIFY | 4x label_de, 4x `_ENGLISH_NAMES`, Kommentare „Label-Suffix historisch“, Feld `trip_exklusiv: bool = False`, gesetzt auf den vier |
| `tests/unit/test_gehzeit_metriken_bleiben_trip_exklusiv.py` | MODIFY | AC-4 umkehren, F002 liest `trip_exklusiv`, Gegenproben auf Flag-Kopie |
| `tests/unit/test_metric_catalog_englische_namen.py` | MODIFY | Soll-Tabellen DE/EN |
| `tests/golden/inbound/hilfe_trip.de.txt`, `hilfe_trip.en.txt` | MODIFY | Golden-Hilfetexte |
| `docs/context/einstellungen_neu/daten/metriknamen.json` | MODIFY | Schnappschuss (Drift-Test `tests/test_2968_metriknamen_schnappschuss.py`) |
| `docs/context/einstellungen_neu/daten/metrik_namen.json` | MODIFY | Schnappschuss (von e2e gelesen) |
| `docs/context/einstellungen_neu/seiten/mockup-hub-fassung4.html` | MODIFY | Metrik-Zeilen Z. 338/339/342/343 |
| `docs/context/einstellungen_neu/elementliste.json` | REGENERATE | per `scripts/elementliste_aus_mockup.ts` (sha256-Bindung) |
| `frontend/src/lib/components/shared/weather-metrics-tab/__tests__/fixtures/f5_register_namen.json`, `metric_catalog_selectable.json` | MODIFY | Register-Schnappschüsse |
| `frontend/e2e/feat3154_karte_abgleich.test.ts` (ggf. `feat3204_*`) | MODIFY | Literal-Listen der Fensterzeilen |
| `docs/reference/i18n_glossar.md`, `sms_format.md`, `sms_briefing_overview.md` | MODIFY | Token-Tabellen/Glossar nachziehen; Historien-Zeilen in `sms_format.md` bleiben unverändert |
| `docs/specs/modules/feat_1848_c_waechter_gehzeit_trip_exklusiv.md` | MODIFY | nur Vermerk: AC-4 abgelöst durch #3642 (Historie nicht umgeschrieben) |

### Begründung der Überschreitung des 4-5-Dateien-Limits

Die Änderung ist ein einziges Wort-Streichen an einer Single Source. Die zusätzlichen Dateien sind erzwungene Spiegelstellen, die sonst Drift-Tests rot färben: Register-Schnappschüsse, Golden-Dateien, Mockup samt erzeugter Elementliste (Prüfsummenbindung), e2e-Literale und Doku. Gesamt unter 150 LoC, keine Logikänderung außer dem 6-LoC-Feld `trip_exklusiv`. Ein Split würde jeweils rote Zwischenstände erzeugen (Commit muss kompilieren/grün sein). Nicht Teil des Tickets und nicht zu stagen: uncommittete Änderungen an `mail_validators.md`, `renderer_email_spec.md` (#2799).

## Implementation Details

Neue Bezeichnungen (Zusatz ersatzlos gestrichen):

| Kennung | label_de | label_en |
|---|---|---|
| `temperature_day_low` | Tages-Tiefsttemperatur | Daytime low |
| `temperature_day_high` | Tages-Höchsttemperatur | Daytime high |
| `wind_chill_day_low` | Gefühlte Tages-Tiefsttemperatur | Feels-like daytime low |
| `wind_chill_day_high` | Gefühlte Tages-Höchsttemperatur | Feels-like daytime high |

Anker der Trip-Exklusivitäts-Wache: neues Feld `trip_exklusiv: bool = False` auf `MetricDefinition`, gesetzt auf genau diesen vier (Variante a; verworfen: `HOURLY_EXCLUDED_METRIC_IDS` als Anker, weil handgepflegte Obermenge mit sunshine/`*_night`; `col_key`/`dp_field`/Kürzel, weil Namensmuster; reines Literal ohne F002, weil Schrumpf-Schutz verloren geht). Der Wächter-Test `_register_gehzeit_ids` leitet die bewachte Menge aus `trip_exklusiv` ab, nicht aus dem Label. Echte Etappen-Gehzeit („Gehzeit 4:12“, Etappen-Tempo-Text, Mockup Z. 713/800/807) bleibt. Kollisionsfrei: `temperature_night`, `temperature_cold` tragen andere Namen.

Reihenfolge: RED (F002 auf Flag, AC-4 invertiert, Namens-Tabellen, Golden) → Register → Schnappschüsse/Fixtures → Mockup + Elementliste neu erzeugen → Doku + e2e-Literale → benannte Tests + `npm run elementliste:abgleich`.

## Test Plan

### Automated Tests (TDD RED, Kern-Schicht, keine Mocks)

Aufruf nur mit benannten Dateien (`uv run pytest` ohne Dateinamen ist gesperrt):

- [ ] `tests/unit/test_metric_catalog_englische_namen.py`: GIVEN Register WHEN Namen gelesen THEN DE/EN der vier wie in der Tabelle, alle Labels eindeutig
- [ ] `tests/unit/test_gehzeit_metriken_bleiben_trip_exklusiv.py`: GIVEN Register WHEN `trip_exklusiv` ausgewertet THEN genau die vier; Gegenproben (Literal geschrumpft, neue geflaggte Metrik außerhalb des Wächters) werden rot; Ortsvergleich-Katalog bietet keine der vier; kein Label enthält „(Gehzeit)“/„walking hours“
- [ ] Inbound-Golden-Test `tests/tdd/test_befehle_nutzersprache_antworten.py` für `tests/golden/inbound/hilfe_trip.{de,en}.txt`; Freigabe-Vermerk in `tests/golden/FREIGABE.json` nur über `tests/golden/freigabe.py`, Art **fachlich**, Beleg #3642 (Wächter `tests/test_golden_freigabe.py`)

### Golden-Freigabe (fachlich, Vorher/Nachher Hilfetext)

Die Spec-Freigabe durch den PO gilt zugleich als fachliche Golden-Freigabe für genau diese vier Zeilen je Sprache
(sonst nichts im Hilfetext ändert sich):

| vorher (DE) | nachher (DE) |
|---|---|
| `DayMin / L       – Tages-Tiefsttemperatur (Gehzeit) (°C)` | `DayMin / L       – Tages-Tiefsttemperatur (°C)` |
| `DayMax           – Tages-Höchsttemperatur (Gehzeit) (°C)` | `DayMax           – Tages-Höchsttemperatur (°C)` |
| `DayMinF / FL     – Gefühlte Tages-Tiefsttemperatur (Gehzeit) (°C)` | `DayMinF / FL     – Gefühlte Tages-Tiefsttemperatur (°C)` |
| `DayMaxF / FD     – Gefühlte Tages-Höchsttemperatur (Gehzeit) (°C)` | `DayMaxF / FD     – Gefühlte Tages-Höchsttemperatur (°C)` |

| vorher (EN) | nachher (EN) |
|---|---|
| `DayMin / L       – Daytime low (walking hours) (°C)` | `DayMin / L       – Daytime low (°C)` |
| `DayMax           – Daytime high (walking hours) (°C)` | `DayMax           – Daytime high (°C)` |
| `DayMinF / FL     – Feels-like daytime low (walking hours) (°C)` | `DayMinF / FL     – Feels-like daytime low (°C)` |
| `DayMaxF / FD     – Feels-like daytime high (walking hours) (°C)` | `DayMaxF / FD     – Feels-like daytime high (°C)` |
- [ ] `tests/test_2968_metriknamen_schnappschuss.py`: GIVEN `_METRICS` WHEN gegen `metriknamen.json` verglichen THEN kein Drift
- [ ] Frontend: `elementliste_aktuell.test.ts` (Prüfsumme), `elementliste_uebersicht_2969.test.ts`, `nicht_im_briefing_kontextkatalog.test.ts` per vitest auf benannte Dateien; e2e-Literale `feat3154_karte_abgleich.test.ts`, `feat3204_elementliste_anzeige_metriken.test.ts` im Staging-Lauf

## Acceptance Criteria

- **AC-1:** Given das Metrik-Register und die Editor-Metrikliste (`/api/metrics`) / When die Bezeichnungen der vier Temperatur-Tageswerte auf Deutsch gelesen werden / Then lauten sie „Tages-Tiefsttemperatur“, „Tages-Höchsttemperatur“, „Gefühlte Tages-Tiefsttemperatur“ und „Gefühlte Tages-Höchsttemperatur“ ohne den Zusatz „(Gehzeit)“.
  - Test: Abfrage des Registers/`/api/metrics` je Kennung, Vergleich mit Soll-Tabelle.

- **AC-2:** Given dieselben vier Metriken / When die englischen Bezeichnungen gelesen werden / Then lauten sie „Daytime low“, „Daytime high“, „Feels-like daytime low“ und „Feels-like daytime high“ ohne „(walking hours)“.
  - Test: Abfrage `label_en` je Kennung im Register und über `/api/metrics` mit Sprache EN.

- **AC-3:** Given ein Nutzer mit Sprache DE bzw. EN / When er per SMS oder Telegram „Hilfe“ sendet / Then zeigt der Hilfetext die vier neuen Namen in der jeweiligen Sprache ohne Gehzeit-Zusatz.
  - Test: Inbound-Hilfe rendern und gegen die Golden-Texte `hilfe_trip.de.txt`/`hilfe_trip.en.txt` vergleichen.

- **AC-4:** Given das neue Registerfeld `trip_exklusiv` / When die Trip-Exklusivitäts-Wache läuft / Then ist das Feld auf genau den vier Metriken gesetzt, die Wache wird rot, sobald das bewachte Literal schrumpft oder eine neue geflaggte Metrik nicht im Wächter steht, und die vier werden im Ortsvergleich weiterhin nie angeboten.
  - Test: Wächter gegen Register-Daten plus Gegenproben an Kopien (Literal ohne eine Kennung; zusätzliche geflaggte Metrik); Ortsvergleich-Metrikkatalog enthält keine der vier.

- **AC-5:** Given das gesamte Metrik-Register / When alle label_de und label_en geprüft werden / Then enthält keines „(Gehzeit)“ oder „walking hours“ mehr und alle Bezeichnungen bleiben je Sprache eindeutig.
  - Test: Durchlauf über alle Registereinträge (Teilstring-Prüfung auf Daten, Eindeutigkeit per Menge).

- **AC-6:** Given das Mockup Fassung 4 und die daraus erzeugte Elementliste / When die Metrikzeilen betrachtet werden / Then zeigen beide die neuen Namen und der Prüfsummen-Test der Elementliste ist grün.
  - Test: `elementliste_aktuell.test.ts` (Prüfsumme gegen Mockup) und Abgleich der Namen mit dem Register-Schnappschuss.

- **AC-7:** Given eine Trip-Etappe mit berechneter Gehzeit / When Etappenliste und Etappen-Tempo-Text erscheinen / Then bleibt die echte Etappen-Gehzeit (z. B. „Gehzeit 4:12“) unverändert.
  - Test: bestehende Etappenlisten-/Tempo-Tests laufen unverändert grün; Mockup-Zeilen 713/800/807 unverändert.

- **AC-8:** Given gespeicherte Trips und Orte mit den vier Metriken / When das Register umbenannt wird / Then bleiben die gespeicherten Nutzerdaten byte-identisch, weil nur Kennungen gespeichert sind.
  - Test: Trip-Konfiguration mit den Kennungen laden, Register-Namen ändern, Konfiguration unverändert und die vier weiterhin aktiv auflösbar.

## Definition of Done

- Alle ACs durch die benannten Testdateien grün belegt; AC-1 bis AC-5 vorher rot nachgewiesen.
- Golden-Hilfetexte DE/EN mit Freigabe-Vermerk (Art fachlich, Beleg #3642); `tests/test_golden_freigabe.py` grün.
- Elementliste aus dem Mockup neu erzeugt, Prüfsummen-Test und Mockup-Abgleich grün.
- Adversary-Verdict VERIFIED inkl. Mutations-Gegenprobe.
- PR mit allen CI-Checks grün gemergt, Staging-Abnahme (Editor-Metrikliste DE/EN) bestanden, Prod-Selftest Exit 0, Issue #3642 geschlossen.

## Known Limitations

- `HOURLY_EXCLUDED_METRIC_IDS` bleibt handgepflegte Obermenge; sie ist bewusst nicht der Anker.
- Historische Changelog-Zeilen in `docs/reference/sms_format.md` nennen weiter „(Gehzeit)“ (Historie).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine (folgt ADR-0035-Nachtrag aus #3091 und ADR-0104)
- **Rationale:** reine Textkorrektur an der Single Source; das Feld `trip_exklusiv` ersetzt nur den bisherigen Label-Anker der Wache, ohne Entscheidung rückgängig zu machen.

## Changelog

- 2026-12-03: Initial spec created (#3642). Löst AC-4 aus `feat_1848_c_waechter_gehzeit_trip_exklusiv.md` ab.
