---
entity_id: zeilenbildung_katalog_4091
type: fast
created: 2026-12-27
status: draft
supersedes: []
---

# Mini-Spec: Zeilenbildung der Trip-Mail aus dem Katalog (#4091)

**Issue #4091**, Teil von #4019 (S6d5a) und #3825 (Ratsche „ein Katalog, eine
Verarbeitung" auf null, AC-P1 aus #3260, ADR-0127). Reine Umstellung der
Regel-Herkunft: Ausgabe in Mail, SMS und Telegram bleibt Zeichen für Zeichen
gleich.

## Ist

Die Stundenzeilen und Nachtblöcke der Trip-Mail entscheiden an 13 Stellen
über Metrik-Kennungen im Code (Scanner `tests/helpers/katalog_verarbeitung_scan.py`,
Stand main `aaddcd124`):

- `src/output/renderers/email/helpers.py` (6 × ID_VERZWEIGUNG):
  `should_merge_wind_dir` Z. 80 (`"wind"`), Z. 82 (`"wind_direction"`);
  `dp_to_row` Z. 112 (`"wind_direction"`); `aggregate_night_block` Z. 171
  (`"wind_direction"`), Z. 190 (`dp_field == "thunder_level"` → `max_thunder`),
  Z. 195 (`dp_field == "precip_type"` → letzter Wert).
- `src/output/renderers/trip_report.py` (5 × ID_VERZWEIGUNG, Datei danach
  ohne Eintrag): SMS-Specs Z. 415 (`metric_id != "thunder"`);
  `_aggregate_night_block` Z. 656, 685, 690; `_dp_to_row` Z. 758 — dieselben
  Verzweigungen wie in `helpers.py`.
- `src/output/renderers/email/html.py` Z. 1077 und
  `src/output/renderers/email/plain.py` Z. 362 (je 1 × ID_SAMMLUNG):
  `mc.metric_id in ("temperature", "freezing_level")` für den Hinweis
  `mail.nacht.hinweis_minimum` („* Temperatur/Nullgradgrenze: Minimum im 2h-Block").

Befund zur Ableitbarkeit:
- Die Nacht-Regel „mehrere Aggregationen inkl. `min` → `min`" trifft
  `temperature`, `wind_chill`, `snowfall_limit`, `freezing_level`; der Hinweis
  nennt aber nur Temperatur und Nullgradgrenze. Die Hinweis-Menge ist also
  **nicht** aus `default_aggregations` ableitbar → eigenes Katalogfeld.
- `thunder` ist die einzige Kennung in `SMS_SYMBOL_BY_METRIC` **und**
  `SMS_MULTI_SYMBOLS_BY_METRIC`; die Bedingung `metric_id != "thunder"` ist
  gleichbedeutend mit `metric_id not in SMS_MULTI_SYMBOLS_BY_METRIC` (genau
  die Begründung im Code-Kommentar dort).
- Die Gewitter-Sonderregel (Maximum der Stufe) und die Niederschlagsart
  (letzter Wert) sind aus vorhandenen Feldern nicht sauber ableitbar
  (`precip_type` trägt `default_aggregations=("max",)`) → eigenes Katalogfeld.

## Soll

1. **Katalog** `src/app/metric_catalog.py`, drei neue Felder an
   `MetricDefinition` (Vorgabe leer bzw. `False`):
   - `nacht_aggregation: str = ""` — `""` = Regelfall, `"stufe_max"` (gesetzt
     an `thunder`), `"letzter"` (gesetzt an `precip_type`).
   - `nacht_hinweis_minimum: bool = False` — gesetzt an `temperature` und
     `freezing_level`.
   - `in_spalte_von: str = ""` — Kennung der Größe, in deren Spalte diese
     Größe im Format `scale` erscheint; gesetzt an `wind_direction` = `"wind"`.
2. **Verarbeitung** `src/output/metric_format.py`, drei neue Funktionen:
   - `nacht_wert(metric_def, values)` — Nacht-Aggregat eines 2h-Blocks aus
     `nacht_aggregation` bzw. dem Regelfall (mehrere Aggregationen inkl.
     `min` → `min`, sonst `default_aggregations[0]`: `min`/`max`/`sum`/`avg`,
     sonst erster Wert) — exakt die heutige Regel beider Zeilenbildungen.
   - `in_fremder_spalte(dc) -> frozenset[str]` — Kennungen, die in die Spalte
     einer anderen Größe wandern: eigene Größe aktiv, wirksames Format
     `scale` (bisherige Auflösung über `app.loader._resolve_format_mode`),
     Gastgeber-Größe `in_spalte_von` aktiv.
   - `nacht_hinweis_minimum(dc) -> bool` — eine aktive Größe trägt das Feld.
3. **Zeilenbildung** fragt nur noch `metric_format`:
   - `helpers.should_merge_wind_dir(dc)` = `bool(in_fremder_spalte(dc))`
     (Name und Aufrufer bleiben: `channel_layout.py`, `narrow.py`,
     `trip_report._should_merge_wind_dir`).
   - `dp_to_row`, `aggregate_night_block`, `_dp_to_row`,
     `_aggregate_night_block`: Überspringen über `mc.metric_id in
     in_fremder_spalte(dc)`, Aggregation über `nacht_wert(...)`. Die
     Wertesammlung je Datei bleibt, wie sie ist (`trip_report` filtert
     weiter mit `ist_kein_wert`, `helpers` nicht).
   - `trip_report` SMS-Specs: `metric_id not in SMS_MULTI_SYMBOLS_BY_METRIC`.
   - `html.py`/`plain.py`: Hinweis über `nacht_hinweis_minimum(dc)`.
4. **Ratsche mitsenken:** `tests/unit/ein_katalog_ausnahmen.json`
   `email/helpers.py` ID_VERZWEIGUNG −6, `trip_report.py` Eintrag entfällt,
   `email/html.py` ID_SAMMLUNG −1, `email/plain.py` ID_SAMMLUNG −1;
   `HOECHSTSTAND` in `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py`
   −13 mit Vermerk `#4091`. Zahlen gelten relativ zum dann aktuellen main.

Vor dem Bau und vor dem Merge auf aktuellen `origin/main` bringen: #4086
(#4078) und #4079–#4082 ändern parallel `helpers.py`, `html.py`, `plain.py`,
die Ausnahmeliste und den Höchststand.

## Scope

- Geändert (App-Code, 6 Dateien, geschätzt +60/−45 Zeilen):
  `src/app/metric_catalog.py`, `src/output/metric_format.py`,
  `src/output/renderers/email/helpers.py`, `src/output/renderers/trip_report.py`,
  `src/output/renderers/email/html.py`, `src/output/renderers/email/plain.py`.
  Eine Datei über der Richtgrenze von 5, weil zwei der Stellen je eine Zeile
  in `html.py`/`plain.py` sind; Zeilengrenze bleibt weit unterschritten.
- Geändert (Tests): Ausnahmeliste, Höchststand, neue Tests unter `tests/tdd/`.
- Nicht dabei: Zusammenlegen der doppelten Zeilenbildung `helpers` ↔
  `trip_report` (eigenes Thema; dort auseinandergelaufene Details wie
  `ist_kein_wert`, `_thunder_signals` bleiben), Seitenkanal `_wind_dir_deg`
  samt `"wind" in row`, die Kreismittel-Windrichtung, `narrow.py`
  (S6d5d, nur unveränderter Aufruf), eigene `_should_merge_wind_dir` in
  `comparison.py`/`compare_html.py` (S6d5c), i18n-Texte.
- Keine sichtbare Änderung, keine neuen Abhängigkeiten, keine Datenmigration
  (Katalog ist Code, kein gespeichertes Schema).

Nebenbefund (nicht in dieser Scheibe, nur gemeldet): Gefühlte Temperatur und
Schneefallgrenze zeigen nachts ebenfalls das Minimum, der Hinweis nennt sie
nicht. Ob der Hinweis sie nennen soll, ist eine Produktfrage für ein eigenes
Issue.

## Test Plan

- **Vorher-Stand einfrieren (vor jeder Code-Änderung):** Fixture
  `tests/fixtures/zeilenbildung_4091_vorher.json` aus dem unveränderten Stand
  erzeugen — Trip-Mail HTML und Text, Telegram-Blasen und Trip-SMS (de und en)
  für eine Konfig-Matrix: Wind + Windrichtung `scale` / Windrichtung `raw` /
  Wind aus + Windrichtung `scale` / Windrichtung aus; Gewitter und
  Niederschlagsart an/aus mit wechselnden Nachtwerten; Temperatur,
  Nullgradgrenze, gefühlte Temperatur, Schneefallgrenze einzeln an/aus.
  Eingabe: feste `ForecastDataPoint`-Reihen über die echten Renderer, kein Mock.
- **RED:** Ratsche mit gesenktem Höchststand und geschrumpfter Ausnahmeliste
  rot; Katalog- und `metric_format`-Tests rot (Felder/Funktionen fehlen);
  Fundstellen-Test für die genannten Funktionen rot.
- **GREEN:** neue Tests plus
  `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` und die
  bestehenden Tests der Zeilenbildung (`tests/` mit `night`, `wind_dir`,
  `thunder_origin_trip_hour_table`, `sms_trip`, `channel_layout` im Namen).
- **Gegenprobe (Adversary):** Katalogfeld in einer Kopie verfälscht
  (`precip_type` ohne `"letzter"`, `freezing_level` ohne Hinweis,
  `wind_direction` ohne `in_spalte_von`) → Gleichheitstest und Fachtest rot.

## Acceptance Criteria

- **AC-1:** Given die Zeilenbildung der Trip-Mail nach dem Umbau, When der Katalog-Scan über `email/helpers.py`, `trip_report.py`, `email/html.py` und `email/plain.py` läuft, Then meldet er in `should_merge_wind_dir`, `dp_to_row`, `aggregate_night_block`, `_dp_to_row`, `_aggregate_night_block`, im SMS-Spec-Block und beim Nacht-Hinweis keine ID_VERZWEIGUNG und keine ID_SAMMLUNG mehr, die Ausnahmeliste ist um genau diese 13 Einträge geschrumpft (`trip_report.py` ohne Eintrag) und die Ratsche ist mit um 13 gesenktem Höchststand grün.
- **AC-2:** Given der Katalog, When man die neuen Felder aller Größen liest, Then trägt nur `thunder` `nacht_aggregation="stufe_max"`, nur `precip_type` `"letzter"`, nur `temperature` und `freezing_level` `nacht_hinweis_minimum=True` und nur `wind_direction` `in_spalte_von="wind"`; alle anderen Größen haben die leere Vorgabe.
- **AC-3:** Given ein 2h-Nachtblock mit Gewitterstufen (keine, hoch, mittel), Niederschlagsart (Regen, dann Schnee), Temperatur (5, 3 °C) und Niederschlag (0,4 + 0,6 mm), When `aggregate_night_block` und `_aggregate_night_block` ihn zusammenfassen, Then zeigt die Zeile Gewitter hoch, Schnee, 3 °C und 1,0 mm wie vorher; When `nacht_wert` eine Größe mit `nacht_aggregation="letzter"` bekommt, die im Katalog sonst `max` trägt, Then liefert es den letzten Wert — die Regel wirkt aus dem Katalogfeld, nicht aus der Kennung.
- **AC-4:** Given die vier Wind-Konfigurationen (Wind und Windrichtung im Format `scale`; Windrichtung `raw`; Wind aus; Windrichtung aus), When Stundenzeilen und Nachtblöcke gebildet werden, Then erscheint die Himmelsrichtung genau im ersten Fall in der Windspalte und sonst als eigene Gradspalte bzw. gar nicht, in Mail und Telegram wie vorher.
- **AC-5:** Given eine Trip-Mail mit Nachtblock, When Temperatur oder Nullgradgrenze aktiv ist, Then steht der Hinweis „Minimum im 2h-Block" in HTML und Text (de und en); When nur gefühlte Temperatur oder Schneefallgrenze aktiv ist, Then fehlt er wie vorher.
- **AC-6:** Given die vor dem Umbau eingefrorene Konfig-Matrix (Trip-Mail HTML und Text, Telegram, Trip-SMS, de und en), When dieselben Eingaben nach dem Umbau gerendert werden, Then ist jede Ausgabe Zeichen für Zeichen gleich, insbesondere erscheint in der SMS das Gewitter-Kürzel `TH:` genau einmal wie vorher.
- **AC-7 (nachgelagert):** Given der Stand auf Staging, When über den Prüfzugang die Trip-Briefing-Mail (de und en) mit `briefing_mail_validator.py` und die Telegram-Ausgabe live geprüft werden, Then bestehen beide wie vorher und das Ergebnis wird per `write-verdict` festgehalten.

## Definition of Done

- AC-1 bis AC-6 durch Tests belegt, AC-7 nach dem Staging-Lauf per
  `workflow.py nachweis`.
- Alle 6 CI-Checks grün, auf aktuellem main.
