---
entity_id: refactor_4078_fmt_val_metric_format
type: refactor
created: 2026-12-27
updated: 2026-12-27
status: draft
workflow: fmt-val-metric-format
supersedes: []
version: "1.0"
tags: [ratsche, adr-0127, metric_format, mail, alarm, telegram]
---

# Zellformatierung `fmt_val` in `metric_format` (#4078)

## Approval

- [ ] Approved

## Purpose

Die Zellformatierung der Trip-Mail (HTML und Text), des Alarms und der
Telegram-Schmalform läuft heute über `fmt_val` in `email/helpers.py`, also
außerhalb des erlaubten Verarbeitungsorts. Der Rumpf wandert nach
`src/output/metric_format.py` (ADR-0127: „ein Katalog, eine Verarbeitung“),
die Ausgabe bleibt Zeichen für Zeichen gleich. Das ist Teil von #4018 / #3825
(AC-P1 aus #3260); die Ratsche „VERARBEITUNG_AUSSEN“ sinkt um die Funde der
Funktion samt ihrer Hilfsaufrufe.

## Source

- **File:** `src/output/renderers/email/helpers.py` (Ist, Z. 745–940) →
  `src/output/metric_format.py` (Soll)
- **Identifier:** `def fmt_val(key, val, *, friendly_keys, html, row,
  format_modes, indicator_keys, lang, ampel, html_art) -> str`

## Ist-Befund (aus dem Code gelesen)

- `fmt_val` hat ~195 Zeilen (Z. 745–940) und eine Kette von `if key == …`.
  Sie nutzt `_thunder_band` (helpers Z. 1553), `_ampel_dot_severity`
  (helpers Z. 693) und `_AMPEL_KEY_TO_METRIC_ID` (helpers Z. 733). Schon in
  `metric_format` liegen `_ampel_dot_css`, `mit_windrichtung`,
  `sicht_km_text`, `format_value`, `cloud_emoji`, `format_hail_note`,
  `precip_type_label`, `severity_for`, `mit_luecke` (Re-Export aus
  `app.thunder_scale`). helpers importiert `_ampel_dot_css` und
  `mit_windrichtung` bereits von dort zurück (Re-Export, Muster #3260 S3b2).
- **Zirkelimport-Wächter #1365** betrifft die Domänenschicht (`app/`):
  `metric_format` darf nichts aus `output.renderers.*` auf Modulebene
  importieren. Die neuen Teilfunktionen brauchen nur `app.*`, `utils.geo`
  und `services.weather_metrics` (die zwei letzten wie bisher lokal in der
  Funktion). Neue Re-Exports zeigen nur von helpers nach metric_format
  (helpers importiert metric_format schon auf Modulebene), nie zurück: kein
  Kreis.
- **Aufrufer von `fmt_val` im Produktcode:** `alert/hours.py` (2 Aufrufe,
  Import Z. 172), `email/html.py` (1 Aufruf Z. 525), `email/plain.py` (2
  Aufrufe Z. 127/142), `narrow.py` (3 Aufrufe Z. 123/771/773),
  `email/compare_html.py` (2 Aufrufe Z. 889/894, in
  `_friendly_overview_html`). `comparison.py` nutzt `fmt_val` bewusst nicht
  (Test `test_thunder_origin_trip_hour_table`, Z. 454).
- **`darstellung()`** (metric_format Z. 672) wird heute schon genutzt in
  `compact_summary.py` (Z. 574, 668), `compare_outlook_metric_ids.py`
  (Z. 367, 437), `compare_html.py` (Z. 1292) und `narrow.py` (Z. 622) — dort
  jeweils für Werte ohne Seitenkanal.

## Zählung der Ratsche (von Hand am Code nachgerechnet)

Der Scan zählt je `Name`-/`Attribute`-Lesezugriff und je `def` mit einem Namen
aus `VERARBEITUNGS_FUNKTIONEN` einen Fund; ein `from … import fmt_val` zählt
nicht (Import-Alias, kein `Name`). Heute VERARBEITUNG_AUSSEN je Datei und
was nach der Änderung bleibt:

| Datei | heute | Funde der Änderung | danach |
|-------|------:|--------------------|-------:|
| `alert/hours.py` | 2 | 2 Aufrufe Z. 179/185 | 0 |
| `email/helpers.py` | 7 | `def fmt_val` (1) und die 6 Aufrufe im Rumpf: `format_wind_strength`, `degrees_to_compass` (2×), `format_precip_intensity`, `get_weather_emoji`, `format_rain_probability_scale` | 0 |
| `email/html.py` | 1 | Aufruf Z. 525 | 0 |
| `email/plain.py` | 2 | Aufrufe Z. 127/142 | 0 |
| `narrow.py` | 13 | Aufrufe Z. 123/771/773 | 10 |
| `email/compare_html.py` | 8 | Aufrufe Z. 889/894 | 6 |
| **Summe** | | | **−17** |

Wichtig: Der Issue nennt 9 Funde (helpers „1“). Zieht nur die Definition
um, bleiben die 6 Aufrufe im Rumpf in helpers; erst der **Umzug des ganzen
Rumpfs** entfernt alle 7 helpers-Funde. Entfernt man `fmt_val` aus
`VERARBEITUNGS_FUNKTIONEN` (siehe Entscheidung 2), fallen zusätzlich die 2
Aufrufe in `compare_html.py` weg: 9 + 6 + 2 = **17**.

Daneben verschwinden beim Umzug die Verzweigungen und Sammlungen, die im
Rumpf auf Kennungen vergleichen (`key == "thunder"`, `key == "wind"` 2×,
`"precip_type"`, `"sunshine"`, `"humidity"`, `"pressure"`, `"cape"`,
`"visibility"`; Sammlung `("wind", "gust")` und das Dict
`_AMPEL_KEY_TO_METRIC_ID`), weil `metric_format` nicht gescannt wird. Von
Hand gezählt: `helpers.py` ID_VERZWEIGUNG −9 (26 → 17), ID_SAMMLUNG −2
(8 → 6). Diese zwei Zahlen sind nicht am Scan bestätigt (in dieser Sitzung
konnte der Scan nicht laufen); maßgeblich ist der Scan der Umsetzung (Regel b
der Ratsche meldet jede Abweichung als rot). Erwarteter Höchststand nach
beiden Scheiben: 223 − 17 = **206** sicher, mit den ID-Funden
223 − 28 = **195** erwartet.

## Entscheidungen

1. **Rumpf verlegen statt umbenennen.** `fmt_val` zieht samt Rumpf nach
   `metric_format` (Name bleibt `fmt_val`, Signatur und Pflicht-Parameter
   `ampel` keyword-only ohne Default unverändert). Der Name allein wäre
   keine Lösung (Issue-Wortlaut); hier ändert sich der Ort der Verarbeitung.
   Die Definition außerhalb von `metric_format` entfällt ersatzlos, **kein**
   Re-Export in helpers im Endzustand.
2. **`fmt_val` aus `VERARBEITUNGS_FUNKTIONEN` streichen**
   (`tests/helpers/katalog_verarbeitung_scan.py` Z. 85). Begründung: Die Liste
   benennt Verarbeitung *außerhalb* des Moduls; `metric_format` ist erlaubter
   Ort. Bliebe der Name drin, zählten die Aufrufe in den Renderern weiter,
   obwohl die Verarbeitung nicht mehr dort liegt. Den Schutz gegen eine
   erneute Definition außerhalb übernimmt ein neuer Test (AC-5).
3. **compare_html.py:** Die zwei Aufrufe in `_friendly_overview_html` zeigen
   auf `output.metric_format.fmt_val` (Import in der Funktion bleibt lokal).
   Weitere Funde dieser Datei (6 VERARBEITUNG_AUSSEN, ID_*) gehören nicht
   zu #4078 und bleiben in der Ausnahmeliste.
4. **Zerlegung wegen der Funktionslänge (≤ 50 Zeilen).** Der Rahmen
   `fmt_val` prüft Lücke und `None`, bestimmt Modus, `use_friendly` und
   Ampel-Entscheid und ruft dann per Tabelle (Dict `col_key` → Handler)
   eine private Teilfunktion je Zellart. Die vom Rahmen berechneten Werte
   tragen eine kleine `@dataclass(frozen=True)` (`_ZellKontext`: `mode`,
   `html`, `row`, `lang`, `ampel`, `html_art`, `use_friendly`, `use_ampel`,
   `luecke`). Handler: `_z_precip_type`, `_z_thunder` (+ `_z_thunder_text`),
   `_z_nachkomma` (temp/felt/dewpoint/pressure), `_z_wind` (wind/gust),
   `_z_precip`, `_z_schnee`, `_z_wolken`, `_z_sonne` (+ `_z_sonne_emoji`),
   `_z_feuchte`, `_z_pop`, `_z_cape`, `_z_sicht`, `_z_nullgrenze`,
   `_z_windrichtung`. Nicht gelistete Schlüssel liefern wie heute `str(val)`.
   Jede Teilfunktion ≤ 50 Zeilen; Reihenfolge der Zweige spielt keine Rolle,
   weil alle Bedingungen sich gegenseitig ausschließende Gleichheiten auf
   `key` sind.
5. **Hilfen ziehen mit:** `_thunder_band` (helpers Z. 1553) und
   `_ampel_dot_severity` (Z. 693) wandern nach `metric_format`; helpers
   re-exportiert `_thunder_band` (importiert von `html.py`, `outlook.py`,
   `compare_html.py` und drei Tests) wie schon `_ampel_dot_css`. Das Dict
   `_AMPEL_KEY_TO_METRIC_ID` entfällt: für wind/gust liefert
   `get_metric_by_col_key(key).id` dieselbe Kennung (`col_key == id` laut
   Katalog), der Eintrag in `tests/helpers/metrik_listen_scan.py` Z. 387 wird
   gestrichen. Nach dem Umzug nicht mehr genutzte Importe in helpers
   (`degrees_to_compass`, ggf. `sicht_km_text`) entfernen, soweit ruff sie
   meldet und keine Tests sie über helpers beziehen.
6. **Alternative verworfen: `fmt_val` je Aufrufer durch `darstellung()`
   ersetzen.** `fmt_val` mischt drei Modus-Quellen (`format_modes`,
   `friendly_keys`, `indicator_keys`), liest Seitenkanäle der Zeile
   (`_wind_dir_deg`, `_hail_flag`, `_thunder_signals`, Lücken-Felder) und hat
   Eigenheiten (Temperatur `.1f`, Sonne roh als `_sunny_hours`). `darstellung()`
   wählt die Form allein aus dem Katalog; jeder Aufrufer würde sich ändern,
   Zeichengleichheit wäre in fünf Dateien und vier Kanälen neu zu beweisen
   (Mail-Gate!). Das gehört in einen Folge-Schritt je Zellart, nicht in den
   Umzug. Im Rumpf selbst wird `darstellung()` in dieser Spec **nicht**
   neu genutzt (keine Ausgabeänderung zulässig).
7. **Zwei Scheiben, ein Workflow.** Der Umfang liegt über der Grenze
   (siehe Scope). Empfehlung: Scheibe A = Umzug in metric_format +
   Übergangs-Re-Export in helpers (2 Dateien App-Code); Scheibe B = fünf
   Aufrufer umstellen, Re-Export löschen, Ratsche. Beide Scheiben sind
   einzeln grün (Scheibe A hält `fmt_val` noch in der Liste; der Alias-Import
   zählt nicht).

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `app.metric_catalog` (`LUECKEN_FELD`, `NULL_KEIN_WERT`, `form`, `get_metric_by_col_key`) | module | Spalten↔Kennung, Ausgabeform, Null-Regel |
| `app.thunder_scale` (`mit_luecke`, `thunder_label`, `format_hail_note`) | module | Gewitter-Wort und Lücken-Zusatz |
| `output.metric_format` (`format_value`, `severity_for`, `mit_windrichtung`, `_ampel_dot_css`, `cloud_emoji`, `sicht_km_text`, `precip_type_label`) | module | bestehende Bausteine, bleiben |
| `services.weather_metrics` | module | Wort-/Emoji-Skalen, lokaler Import wie heute |
| `utils.geo.degrees_to_compass` | function | Kompass, lokaler Import |
| `tests/helpers/katalog_verarbeitung_scan.py`, `tests/unit/ein_katalog_ausnahmen.json`, `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` | test | Ratsche, ADR-0127 |
| `tests/helpers/metrik_listen_scan.py` | test | Listen-Register (Eintrag `_AMPEL_KEY_TO_METRIC_ID` entfällt) |

## Scope

Kanäle: betroffen ist die Zellformatierung von E-Mail (HTML und Text),
Alarm-Mail und Telegram-Schmalform; SMS und Premium-SMS rufen `fmt_val` nicht
auf. Gleicher Inhalt, gleiche Form, keine Änderung. Trip/Compare-Teilung: die
zwei compare_html-Aufrufe nutzen dieselbe Funktion wie die Trip-Mail (bereits
heute geteilt); nichts Neues einseitig.

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/output/metric_format.py` | MODIFY | `fmt_val` samt Teilfunktionen, `_thunder_band`, `_ampel_dot_severity`, `__all__` |
| `src/output/renderers/email/helpers.py` | MODIFY | `fmt_val`, `_ampel_dot_severity`, `_AMPEL_KEY_TO_METRIC_ID` entfernen; `_thunder_band` als Re-Export; tote Importe |
| `src/output/renderers/alert/hours.py` | MODIFY | Import-Pfad, 2 Aufrufe unverändert |
| `src/output/renderers/email/html.py` | MODIFY | Import-Pfad (Z. 52) |
| `src/output/renderers/email/plain.py` | MODIFY | Import-Pfad (Z. 44) |
| `src/output/renderers/narrow.py` | MODIFY | Import-Pfad (Z. 63) |
| `src/output/renderers/email/compare_html.py` | MODIFY | Import-Pfad (Z. 882) |
| `tests/helpers/katalog_verarbeitung_scan.py` | MODIFY | `"fmt_val"` aus `VERARBEITUNGS_FUNKTIONEN` |
| `tests/helpers/metrik_listen_scan.py` | MODIFY | Eintrag `_AMPEL_KEY_TO_METRIC_ID` streichen |
| `tests/unit/ein_katalog_ausnahmen.json` | MODIFY | Einträge senken (siehe Ratsche) |
| `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` | MODIFY | `HOECHSTSTAND` senken, Kommentar `#4078: −17 …` |
| `tests/tdd/test_4078_fmt_val_metric_format.py` | CREATE | Zeichengleichheit gegen Bestandsaufnahme, Struktur, Gegenprobe |
| `tests/fixtures/fmt_val_matrix_4078.json` | CREATE | Ausgabe des alten `fmt_val` je Fall (einmal vor dem Umbau erzeugt) |
| ca. 25–30 Testdateien unter `tests/` | MODIFY | nur der Import `…email.helpers import fmt_val` → `output.metric_format` (u. a. `test_issue_759_email_ampel`, `test_issue_810_raw_format_ampel`, `test_thunder_origin_trip_hour_table`, `test_weather_metrics_ux`, `test_profil_ampel_durchreichen` Liste `_INTERN`); vollständige Liste per `grep fmt_val tests/` bei der Umsetzung |
| `docs/reference/metric_output_matrix.md`, `docs/reference/telegram_format.md` | MODIFY | Verweis `helpers.fmt_val` → `metric_format.fmt_val` |

Ausnahmeliste `tests/unit/ein_katalog_ausnahmen.json` (Zeilen der heutigen
Datei): `alert/hours.py` Z. 72 `VERARBEITUNG_AUSSEN: 2` entfällt (Zeile Z. 71
verliert das Komma), `compare_html.py` Z. 99 `8 → 6`, `email/helpers.py`
Z. 104 `VERARBEITUNG_AUSSEN: 7` entfällt (Z. 102/103 `ID_SAMMLUNG 8 → 6` und
`ID_VERZWEIGUNG 26 → 17`, falls der Scan es bestätigt), `email/html.py`
Z. 109 entfällt (Z. 108 verliert das Komma), `email/plain.py` Z. 116
entfällt (Z. 115 verliert das Komma), `narrow.py` Z. 124 `13 → 10`,
`hoechststand` Z. 166 `223 → 206` (mit ID-Funden erwartet 195). Maßgeblich
ist die Neuerzeugung mit `uv run python -m
tests.helpers.katalog_verarbeitung_scan --schreibe-ausnahmen`; danach
`HOECHSTSTAND` in der Ratsche-Datei (Z. 39, Kommentarkette vorn um
`#4078: -N (…)` ergänzen) auf denselben Wert.

### Estimated Changes

- Dateien App-Code: 7 (Scheibe A: 2, Scheibe B: 5), dazu Tests/Doku.
- LoC App-Code ehrlich: `metric_format.py` +~285 (Rahmen, Kontext, Tabelle,
  ~14 Teilfunktionen mit Docstrings, `_thunder_band`, `_ampel_dot_severity`),
  `helpers.py` −~235 (+~3 Re-Export), fünf Aufrufer je ±2–3 Zeilen
  (~±14). Brutto ~±550 Zeilen, netto +~65; davon verschoben statt neu
  erfunden ~200. Das liegt **über** der Grenze (≤ 4–5 Dateien / ±250 Zeilen)
  — daher die Aufteilung in Scheibe A (≈ +290/−240, 2 Dateien, reiner Umzug)
  und Scheibe B (≈ ±30 App-Code in 5 Dateien plus Tests/Ratsche).
- Tests: ~+120 Zeilen neu, ~±60 Zeilen Import-Anpassungen, Fixture (nicht
  als App-Code gezählt).

## Implementation Details

1. **Vorher (auf unverändertem Stand):** Skript im Scratchpad ruft das
   heutige `helpers.fmt_val` für eine Matrix auf (Schlüssel: alle Zweige
   inkl. unbekannter Schlüssel × Werte `None`/0/Grenzwerte/Bruchzahlen ×
   `format_modes` raw/simplified/scale und `friendly_keys`-Pfad × `html`
   an/aus × `indicator_keys` None/enthalten/nicht enthalten × `row` ohne
   Seitenkanal, mit `_wind_dir_deg` und `_wind_unerwuenscht_kmh`, mit
   `_hail_flag`, `_thunder_signals`, Lücke × `lang` de/en × `html_art`
   `html`/`alarm_html`) und schreibt Fall → Ausgabe nach
   `tests/fixtures/fmt_val_matrix_4078.json`. Echte Funktion, kein Mock.
2. **Scheibe A:** Handler und Rahmen in `metric_format.py` anlegen
   (Ausdrücke und Reihenfolge der Bedingungen wörtlich übernehmen, nur
   umhängen); `_thunder_band` und `_ampel_dot_severity` dorthin; `fmt_val`
   in `__all__`; in helpers `from output.metric_format import fmt_val,
   _thunder_band  # Re-Export (Übergang)`; die alte Definition und das Dict
   löschen. Kein neuer Modulebenen-Import aus `output.renderers`.
3. **Scheibe B:** die fünf Aufrufer importieren aus `output.metric_format`;
   Re-Export von `fmt_val` aus helpers löschen; Testimporte anpassen;
   `"fmt_val"` aus `VERARBEITUNGS_FUNKTIONEN` streichen; Ausnahmeliste neu
   erzeugen und `HOECHSTSTAND` senken; Listen-Register-Eintrag streichen;
   Doku-Verweise.
4. Mail-Renderer-Commit-Gate: Die Änderung berührt Mail-Inhaltspfade
   (Trip-Briefing, Alarm, Telegram). Vor dem Commit müssen der
   Modus-Matrix-Test (`tests/tdd/test_issue_811_mode_matrix.py`, ruft
   `fmt_val` je Verzweigung) und der Briefing-Validator
   (`briefing_mail_validator.py` gegen die echte Staging-Mail im
   Stalwart-Testpostfach) frisch grün sein; kein Mock, kein Gmail.

## Test Plan

### Automated Tests (TDD RED)

- [ ] Test 1: GIVEN die Bestandsaufnahme des alten `fmt_val` (Fixture) WHEN
  `output.metric_format.fmt_val` mit denselben Eingaben läuft THEN ist jede
  Ausgabe gleich dem Fixture-Wert, Zeichen für Zeichen (RED: Import
  `metric_format.fmt_val` fehlt, ImportError).
- [ ] Test 2: GIVEN der Quelltext unter `src/` WHEN per AST nach
  `def fmt_val` gesucht wird THEN gibt es genau eine Definition, und zwar in
  `src/output/metric_format.py`; `email/helpers.py` enthält weder Definition
  noch Re-Export (nach Scheibe B).
- [ ] Test 3: GIVEN `metric_format.py` WHEN die Funktionslängen per AST
  gemessen werden THEN hat jede Teilfunktion der Zellformatierung höchstens
  50 Zeilen und das Modul importiert auf Modulebene nichts aus
  `output.renderers` (Wächter #1365).
- [ ] Test 4: GIVEN eine echte Trip-Stundenzeile mit Wind, Böen, Regen,
  Gewitter (Hagel) und Windrichtung WHEN `render_email`, der Alarm
  (`alert/hours.format_cell`) und die Telegram-Schmalform sie rendern THEN
  stimmen die Ausgaben mit den heutigen Golden-Dateien/Erwartungen überein
  (bestehende Tests `test_issue_759_email_ampel`, `test_alert_hour_rows`,
  `test_issue_811_mode_matrix`, `test_issue_831_mobile_einfach`,
  `test_thunder_origin_trip_hour_table`, `test_feat_3228_windrichtung_mail`
  bleiben ohne inhaltliche Änderung grün).
- [ ] Test 5: GIVEN die Ratsche mit gesenkter Ausnahmeliste und gesenktem
  `HOECHSTSTAND` WHEN `test_ein_katalog_eine_verarbeitung_ratsche.py` läuft
  THEN ist sie grün; Gegenprobe: die Ausnahmeliste auf dem alten Stand
  meldet Regel (b) „RUECKGANG“ für die sechs Dateien.
- [ ] Test 6: Gegenprobe (Mutation): GIVEN im neuen `_z_wind` die
  Windrichtungs-Anhängung entfernt (nur lokal, nicht eingecheckt) WHEN
  Test 1 läuft THEN ist er rot — beweist, dass die Matrix die
  Seitenkanäle wirklich trifft.
- [ ] Test 7: GIVEN `tests/unit/test_issue_*` und `tests/tdd/*` mit
  `fmt_val`-Bezug WHEN die gesamte Suite läuft THEN bleiben sie grün; die
  Signaturprüfung `_INTERN` in `test_profil_ampel_durchreichen` zeigt auf
  `output.metric_format.fmt_val` und findet `ampel` keyword-only ohne
  Default.

## Acceptance Criteria

- **AC-1:** Given dieselben Eingaben (Metrik-Schlüssel, Wert, Modus, Zeile mit Seitenkanälen, Sprache, Ampel) / When die Zelle über `output.metric_format.fmt_val` gebildet wird / Then ist die Ausgabe Zeichen für Zeichen gleich der des bisherigen `helpers.fmt_val` (Matrix-Fixture, alle Zweige).
  - Test: `tests/tdd/test_4078_fmt_val_metric_format.py`, echte Aufrufe, keine Mocks.
- **AC-2:** Given eine Trip-Mail (HTML und Text), eine Alarm-Mail und eine Telegram-Schmalform mit Wind, Böen, Regen, Gewitter und Windrichtung / When sie nach dem Umzug erzeugt werden / Then sind Aussehen und Inhalt jeder Zelle unverändert, die bestehenden Renderer- und Modus-Matrix-Tests bleiben ohne inhaltliche Änderung grün.
- **AC-3:** Given der Quelltext unter `src/` / When per AST nach der Definition `fmt_val` gesucht wird / Then liegt sie genau einmal in `src/output/metric_format.py`; weder `email/helpers.py` noch ein Renderer definiert oder re-exportiert sie.
- **AC-4:** Given die Funktionen der Zellformatierung in `metric_format.py` / When ihre Länge und die Modul-Importe geprüft werden / Then hat jede höchstens 50 Zeilen, und das Modul importiert auf Modulebene nichts aus `output.renderers` (kein Zirkelimport, Wächter #1365).
- **AC-5:** Given die Compare-Mail (`compare_html._friendly_overview_html`) und die Trip-Mail / When beide die Zelle bilden / Then rufen beide dieselbe Funktion `output.metric_format.fmt_val`; die Compare-Mail-Ausgabe ist unverändert, und ein erneutes `def fmt_val` in einem Renderer macht den Strukturtest rot.
- **AC-6:** Given der Katalog-Scan über `src/` und `api/` / When er mit gestrichenem `fmt_val` in `VERARBEITUNGS_FUNKTIONEN` läuft / Then sinkt VERARBEITUNG_AUSSEN um 17 (hours 2, helpers 7, html 1, plain 2, narrow 3, compare_html 2), die Ausnahmeliste ist entsprechend kleiner (nur gesenkt, nie erhöht) und `HOECHSTSTAND` steht auf dem neu erzeugten Wert (mindestens −17, also höchstens 206).
- **AC-7 (nachgelagert):** Given der Stand ist auf Staging ausgeliefert / When `briefing_mail_validator.py` gegen die echte zugestellte Staging-Mail läuft / Then endet er mit Exit 0 und Briefing-, Alarm- und Telegram-Zellen sehen aus wie vorher.

## Definition of Done

- Build und alle betroffenen Unit-Tests grün (Matrix-Fixture, Ratsche, bestehende Renderer-Tests).
- `fmt_val` existiert nur noch in `output.metric_format`; Ausnahmeliste und Höchststand sind laut Scan gesenkt.
- Mail-Renderer-Gate: Modus-Matrix-Test und Briefing-Validator gegen die Staging-Mail frisch grün (AC-7, nachgelagert).
- Doku und Issue #4078 aktualisiert.

## Known Limitations

- `metric_format.py` wächst auf rund 1500 Zeilen. Eine Aufteilung in das
  schon erlaubte Paket `src/output/metric_format/` ist ein eigenes Thema und
  nicht Teil dieses Umzugs.
- Die Umstellung der Zellen auf `darstellung()` (Form allein aus dem
  Katalog) bleibt Folgearbeit je Zellart; sie braucht je Zweig einen
  Zeichenvergleich und ist hier bewusst ausgeschlossen.
- Die ID-Funde in `helpers.py` (ID_VERZWEIGUNG, ID_SAMMLUNG) sinken
  voraussichtlich mit; die genauen Zahlen liefert der Scan der Umsetzung.
- Der Scan lief beim Schreiben dieser Spec nicht; die Zahl −17 ist am Code
  nachgezählt und wird beim Umsetzen mit `--schreibe-ausnahmen` bestätigt.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** ADR-0127 (bestehend, „Ein Katalog, eine Verarbeitung“)
- **Rationale:** Der Umzug setzt ADR-0127 Nr. 2 um (Verarbeitung nur in
  `metric_format`); kein neuer Grundsatz, daher keine neue ADR.

## Changelog

- 2026-12-27: Initial spec created
