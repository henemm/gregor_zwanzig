---
entity_id: katalog_kennungen_dienste_4095
type: fast
created: 2026-12-27
status: draft
supersedes: []
---

# Mini-Spec: Metrik-Kennungen in Diensten und Kanal-Bausteinen aus dem Katalog (#4095)

**Issue #4095** (S6d5e), Teil von #4019 / #3825 (Fund-Arten `ID_SAMMLUNG` und
`ID_VERZWEIGUNG` auf null, AC-P1 aus #3260). Reiner Umbau ohne sichtbare
Änderung: Mail, SMS und Telegram bleiben Zeichen für Zeichen gleich.

## Ist

14 Funde außerhalb des Katalogs (Scan `tests/helpers/katalog_verarbeitung_scan.py`):

| Stelle | Fund | Was die Stelle heute weiß |
|---|---|---|
| `services/day_comparison.py:30` | `_METRIC_ID_TO_ENTRY_ATTR` | 15 Metriken → Feld des Vortagsvergleichs |
| `services/day_comparison.py:50` | `_DIRECTION_METRICS` | dieselben 15 Metriken haben ein Richtungswort |
| `services/day_comparison.py:236` | `_DISPLAY_SALIENCE_OVERRIDES` | 6 Metriken mit eigener Spürbarkeits-Schwelle |
| `services/day_comparison.py:302` | `mid == "thunder"` | Gewitter zählt ab Stufenänderung 0,5 statt über Schwelle |
| `services/day_comparison.py:314` | `m != "temperature"` | gefühlte Temperatur verdrängt Temperatur |
| `services/trip_command_processor.py:733` | `_DRILLDOWN_TOKEN_METRIC` | Telegram-Button-Token → Metrik |
| `services/trip_command_processor.py:763` | `dp_field == "precip_type"` | Niederschlagsart ist ein Aufzählungs-Text |
| `services/trip_command_processor.py:1968` | `field == "thunder_level"` | Gewitter-Abruf holt Hagel-Marker mit |
| `services/weather_change_detection.py:98,101` | zwei 2er-Tupel in `_ALERT_METRIC_TO_CATALOG_ID` | Kälte-Alarm und Schneegrenze hängen an zwei Katalog-Metriken |
| `services/weather_snapshot.py:57` | `_HOURLY_ENUM_FIELDS` | Stundenfelder, die beim Laden wieder Enums werden |
| `output/renderers/channel_layout.py:64` | `METRIC_PRIORITY` | Rang je Metrik für die Auto-Verteilung |
| `output/renderers/channel_layout.py:146` | `metric_id != "wind_direction"` | Windrichtung hat bei Zusammenführung keine eigene Spalte |
| `output/tokens/builder.py:291` | `INVERS_MIN_AMPEL_METRIK` | SMS-Kürzel VS/TF lesen eine Ampel |

## Soll

Jede dieser Aussagen wird **Eigenschaft der Katalog-Metrik** (`src/app/metric_catalog.py`,
neue Felder an `MetricDefinition`, gesetzt am Register); die Dienste lesen sie
über kleine Ableitungsfunktionen in `src/output/metric_format.py`. Die Stellen
behalten ihre Namen, wo andere Module sie importieren (`METRIC_PRIORITY`,
`_ALERT_METRIC_TO_CATALOG_ID`); ihr Inhalt wird aus dem Katalog gebildet
(Dict-Abfrage über `_METRICS`, kein Literal mit Kennungen).

- `vortag_feld` (15 Metriken): ersetzt `_METRIC_ID_TO_ENTRY_ATTR`; `_DIRECTION_METRICS`
  entfällt, „hat Richtungswort" = „hat `vortag_feld`" (die beiden Mengen sind heute gleich).
- `vortag_salienz` (Fließkommazahl): die 6 Überschreibungen plus **Gewitter = 0,5**.
  Damit entfällt der Sonderzweig `mid == "thunder"`: `_get_threshold("thunder")`
  liefert 0,5, die Prüfung `abs(avg) >= thr` ist wortgleich zur bisherigen
  Gewitter-Prüfung. Reihenfolge der Schwellen unverändert (Eigenwert → Katalog-
  Änderungsschwelle × 0,6 → 3,0).
- `vortag_verdraengt` (Tupel von Metrik-Kennungen): gefühlte Temperatur = `("temperature",)`.
  Die Verdrängung wird allgemein gebildet („entferne alle, die eine vorhandene
  Metrik verdrängt"); Ergebnis identisch zur bisherigen Wenn-beide-Regel.
- `drilldown_token` (`thunder`, `wind`, `precip`) und `drilldown_zusatzfeld`
  (Gewitter = `hail_flag`): ersetzen `_DRILLDOWN_TOKEN_METRIC` und den Zweig
  `field == "thunder_level"`. Button-Token bleiben Bestandstoken.
- `aufzaehlung` (Gewitter `ThunderLevel`, Niederschlagsart `PrecipType`; Name der
  Enum-Klasse aus `app.models`) und `aufzaehlung_i18n` (Niederschlagsart
  `inbound.niederschlagsart`): ersetzen `_HOURLY_ENUM_FIELDS` (`dp_field` →
  Enum-Klasse, gebildet aus dem Katalog) und den Zweig `dp_field == "precip_type"`
  (gilt für jede Metrik mit `aufzaehlung_i18n`; Gültigkeit der Namen weiter über
  `PRECIP_TYPE_LABEL_DE`, Wortlaut unverändert).
- `kanal_prioritaet` (25 Metriken, Werte unverändert): `METRIC_PRIORITY` bleibt als
  Name bestehen (Importe in Tests und Hook-Soll), wird aber aus dem Katalog gebildet.
  Metriken ohne Rang bleiben ohne Rang (`.get(…, 0)`).
- `windzelle_richtung` (Windrichtung = wahr): ersetzt den Vergleich mit
  `"wind_direction"` in `render_for_channel`. Seit #4107 entfallen: `in_windzelle`
  leitet aus `in_spalte_von == "wind"` (#4091) ab, eine Quelle im Katalog.
- `invers_min_ampel` (Sicht, gefühlte Temperatur = wahr): `INVERS_MIN_AMPEL_METRIK`
  wird zur Abfrage über das SMS-Kürzel der markierten Metrik (VS → visibility,
  TF → wind_chill).
- `ALARM_KATALOG_IDS` (Tabelle im Katalog, Schlüssel = Alarm-Wert als Text, Werte =
  Tupel von Katalog-Kennungen, **Reihenfolge je Eintrag und der Einträge unverändert**,
  denn das erste Element bestimmt die Vergleichsrichtung):
  `_ALERT_METRIC_TO_CATALOG_ID` wird daraus gebildet (`{AlertMetric(k): v …}`),
  bleibt unter dem Namen für `alert_preset`, `compare_alert`, `deviation_alert_engine`
  und `loader` erhalten.

Ratsche: `tests/unit/ein_katalog_ausnahmen.json` neu erzeugt
(`uv run python -m tests.helpers.katalog_verarbeitung_scan --schreibe-ausnahmen`),
sechs Dateien ohne ID-Fund (14 weniger), `HOECHSTSTAND` um 14 gesenkt mit Vermerk
#4095 (nach Rebase auf den dann aktuellen `main`: dessen Stand minus 14; andere
Teile von #4019 senken parallel, die Liste wird bei jedem Rebase neu erzeugt, nie
von Hand gemischt). Die ältere Metrik-Listen-Ratsche
(`tests/helpers/metrik_listen_scan.py`, `_BESTAND`) verliert die Zeilen der
entfernten Listen und bekommt für die neuen abgeleiteten Stellen keine Handlisten.

## Alternativen (nicht gewählt)

- **Alarm-Zuordnung aus den vorhandenen Katalogfeldern `alert_metrics` und
  `change_alert_metric` rückwärts ableiten** statt eigener Tabelle: würde die
  Reihenfolge der Tupel (erstes Element = Richtung) und die genau gleiche
  Reihenfolge der Schlüssel (von `alert_preset` genutzt) nicht sicher bewahren; die
  Tests `test_alert_metric_identity_delivery` und `…register_declaration` prüfen
  exakt diese Form. Würde kippen, wenn ein späteres Epic Alarme ganz aus Katalogfeldern
  baut (ADR-0127-Folgeschritt).
- **Stufen-Sonderzweig Gewitter über `is_level` statt `vortag_salienz`:** verworfen,
  weil `is_level` „Stufenleiter" meint und die 0,5 dann wieder im Code stünde.

## Scope

App-Code: `src/app/metric_catalog.py`, `src/output/metric_format.py`,
`src/services/day_comparison.py`, `trip_command_processor.py`,
`weather_change_detection.py`, `weather_snapshot.py`,
`src/output/renderers/channel_layout.py`, `src/output/tokens/builder.py`
(acht Dateien, mechanisch, grob 150–200 Zeilen netto; vom Issue so zugeschnitten,
Vorbild #4076). Tests: Ratsche und Ausnahmeliste, `tests/helpers/metrik_listen_scan.py`,
neuer Gleichlauf-Test. Keine neue Berechtigung, kein neuer AppStorage-Schlüssel,
keine neue Abhängigkeit, keine Datenänderung (`data/` unberührt).

Nicht dabei: andere Funde von #4019 (parallele Teile, u. a. `email/helpers.py` in #4086),
sichtbare Änderungen, Umbenennung von Kennungen.

## Test Plan

- **Gleichlauf gegen Handtabellen** (Soll von Hand im Test, kein Import aus dem
  Produkt): für alle 32 Metriken stimmen Vortags-Feld, Spürbarkeits-Schwelle
  (inkl. Gewitter 0,5), Verdrängung, Drilldown-Token (genau drei), Zusatzfeld,
  Enum-Felder (genau Gewitter und Niederschlagsart), Kanal-Rang (genau die 25 Werte),
  Windzellen-Richtung, Invers-Min-Kürzel und die komplette Alarm-Tabelle
  (Reihenfolge inklusive) mit den bisherigen Werten überein.
- **Verhalten:** bestehende Tests von Vortagsvergleich, Befehls-Drilldown
  (Gewitter mit Hagel, Niederschlagsart), Schnappschuss-Roundtrip, Kanal-Layout/Auto-Verteilung,
  Token-Builder (VS/TF/FZ), Alarm-Zuordnung (`test_alert_metric_*`,
  `test_soll_register_drift`) bleiben ohne Änderung ihrer Erwartungen grün.
- **Ratsche:** Scan der sechs Dateien meldet keinen `ID_SAMMLUNG`/`ID_VERZWEIGUNG`;
  Wiedereinführung einer Kennungs-Liste in einer Kopie wird erkannt (bestehende
  Gegenproben).
- **Staging:** `ssh henemm-pruefen` — `staging-deploy`, `mail-pruefen` (Trip-Briefing
  und Orte-Mail, beide Sprachen `[en]`), `telegram-live`, `write-verdict` mit den
  Ergebnissen dieser Läufe; nie von Hand, keine Staging-`.env` lesen. Blockt das
  Commit-Gate vor Staging: Patch in eigene Server-Arbeitskopie
  (`git worktree add ~/gregor_zwanzig/.claude/worktrees/issue-4095`), dort prüfen,
  committen, pushen. Ausliefern über `/70-deploy` vom gemergten `main`.

## Definition of Done

- AC-1 bis AC-6 durch Tests belegt, AC-7 nach Deploy per `workflow.py nachweis`;
  vor dem Merge auf aktuellen `main` gebracht, Ausnahmeliste neu erzeugt.

## Acceptance Criteria

- **AC-1:** Given der Katalog mit den neuen Eigenschaften, When für alle 32 Metriken Vortags-Feld, Spürbarkeits-Schwelle (Gewitter 0,5), Verdrängung, Drilldown-Token und Zusatzfeld, Enum-Feld, Kanal-Rang, Windzellen-Richtung und Invers-Min-Kürzel abgefragt werden, Then stimmen sie mit einer im Test von Hand geführten Tabelle der bisherigen Werte überein.
- **AC-2:** Given zwei Tage mit veränderten Werten (u. a. Gewitter-Stufe ±1, Temperatur und gefühlte Temperatur gleichzeitig über Schwelle), When der Vortagsvergleich den Zusammenfassungssatz bildet, Then ist der Satz in DE und EN identisch zu vorher (gefühlte Temperatur verdrängt Temperatur, Gewitter nur bei Stufenwechsel).
- **AC-3:** Given ein Gewitter- und ein Niederschlagsart-Abruf per Telegram-Button, When die Befehls-Antwort gebildet wird, Then ist ihr Wortlaut in DE und EN identisch zu vorher, der Gewitter-Abruf enthält weiter den Hagel-Hinweis, und alle drei Button-Token (`thunder`, `wind`, `precip`) lösen auf.
- **AC-4:** Given ein gespeicherter Schnappschuss mit Gewitterstufe und Niederschlagsart, When er geladen wird, Then sind beide Felder wieder Enum-Werte wie zuvor, und `_ALERT_METRIC_TO_CATALOG_ID` ist gleich der bisherigen Tabelle (gleiche Schlüsselfolge, gleiche Tupel-Reihenfolge).
- **AC-5:** Given ein Trip-Briefing mit zusammengeführter Windrichtung, Auto-Verteilung bei Platzmangel und Alarm-SMS mit Sicht und gefühlter Temperatur, When Layout und Token gebildet werden, Then sind Spaltenreihenfolge, Überlauf und die Token `VS`/`TF` (inkl. „-" bei grüner Ampel) identisch zu vorher.
- **AC-6:** Given der Katalog-Scan über `src/` und die Ratsche, When sie nach dem Umbau laufen, Then melden die sechs Dateien keinen `ID_SAMMLUNG`- oder `ID_VERZWEIGUNG`-Fund, die Ausnahmeliste ist neu erzeugt, `HOECHSTSTAND` um 14 gesenkt, die ältere Metrik-Listen-Ratsche grün, und eine in einer Kopie wieder eingeführte Kennungs-Liste lässt die Ratsche rot werden.
- **AC-7 (nachgelagert):** Given der Stand auf Staging, When Trip-Briefing und Orte-Mail (beide Sprachen), Telegram-Live und die Abnahmeläufe über `ssh henemm-pruefen` laufen, Then sind alle Validatoren grün und das Urteil ist per `write-verdict` mit genau diesen Ergebnissen geschrieben.
