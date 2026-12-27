---
entity_id: katalog_pillen_trip_mail_4092
type: fast
created: 2026-12-27
status: draft
supersedes: []
---

# Mini-Spec: Pillen der Trip-Mail aus dem Katalog (#4092)

**Issue #4092** (S6d5b), Teil von #4019 / #3825 (Fund-Arten `ID_SAMMLUNG` und
`ID_VERZWEIGUNG` auf null, AC-P1 aus #3260). Reiner Umbau ohne sichtbare
Änderung: Pillen in Mail, SMS und Telegram bleiben Zeichen für Zeichen gleich.

## Ist

16 Funde in `src/output/renderers/email/helpers.py` (Scan `tests/helpers/katalog_verarbeitung_scan.py`):

| Stelle | Fund | Was die Stelle heute weiß |
|---|---|---|
| `_PILL_CATALOG_ORDER` | ID_SAMMLUNG | welche 17 Metriken eine Pille haben und in welcher Reihenfolge |
| `_PILL_CLASS1`, `_PILL_CLASS2` | 2× ID_SAMMLUNG | Klasse 1 = Ereignis (mit Uhrzeit), Klasse 2 = Bereich/Kontext |
| `_AGGREGATION_PILL_METRICS` | ID_SAMMLUNG | Temperatur und gefühlte Temperatur: Feld, Präfix, Nachkommastellen |
| `metric_id in ("wind", "gust")` + `field = … if metric_id == "wind"` | ID_SAMMLUNG + ID_VERZWEIGUNG | Wind und Böen teilen eine Form, Feldwahl per Kennung |
| `if metric_id == …` in `_pill_for_metric` | 10× ID_VERZWEIGUNG | Wolken gesamt/tief, Taupunkt, UV, Sonne, Niederschlag, Regen-Wahrscheinlichkeit, Gewitter, Sicht, Feuchte |

## Soll

Das Wissen wird **Eigenschaft der Katalog-Metrik** (`src/app/metric_catalog.py`,
neue Felder an `MetricDefinition`); Ableitungen in `src/output/metric_format.py`;
`email/helpers.py` liest nur noch diese Ableitungen. Namen, die Tests importieren
(`_PILL_CATALOG_ORDER`), bleiben bestehen, werden aber aus dem Katalog gebildet.

- `pille_rang` (Ganzzahl, 17 Metriken, Werte = bisherige Listenposition): Weiße Liste
  und Reihenfolge. `_PILL_CATALOG_ORDER` = Kennungen nach Rang (Abfrage, kein Literal).
- `pille_klasse` (1 oder 2): ersetzt `_PILL_CLASS1`/`_PILL_CLASS2` (beide haben heute
  keinen Leser außer dem Scan; sie entfallen als Konstanten, die Eigenschaft bleibt
  als Katalogwissen, abfragbar über `metric_format.pille_klasse`).
- `pille_aggregation` (Tupel Feld, „gefühlt“-Präfix ja/nein, Nachkommastellen; Temperatur
  `("t2m_c", False, 0)`, gefühlte `("wind_chill_c", True, 1)`): ersetzt
  `_AGGREGATION_PILL_METRICS`; die Spannen-Pille wird gewählt, wenn die Metrik eine
  Aggregation führt.
- `pille_form` (Text): Form des Pillenbaus je Metrik; die Verzweigungskette fragt
  `metric_format.pille_form(metric_id)` statt die Kennung. Formnamen sind
  Darstellungsnamen, nie Kennungen: `bewoelkung_max` (Wolken gesamt), `bereich_prozent`
  (tiefe Wolken), `min_mit_zeit` (Taupunkt), `max_mit_zeit_ampel` (UV), `stundensumme`
  (Sonne), `wind_ereignis` (Wind **und** Böen, gemeinsame Form), `regen_ereignis`,
  `regenw_ereignis`, `gewitter_stufe`, `sicht_ereignis`, `feuchte_ereignis`.
- Die Feldwahl Wind/Böen liest das vorhandene Katalogfeld `dp_field` statt die Kennung
  zu vergleichen.

Ratsche: `tests/unit/ein_katalog_ausnahmen.json` neu erzeugt
(`uv run python -m tests.helpers.katalog_verarbeitung_scan --schreibe-ausnahmen`),
`email/helpers.py` von 6/17 auf 1/6 (ID_SAMMLUNG/ID_VERZWEIGUNG), `HOECHSTSTAND`
um 16 gesenkt mit Vermerk #4092 (nach Rebase: aktueller `main`-Stand minus 16).
Ältere Metrik-Listen-Ratsche (`tests/helpers/metrik_listen_scan.py`) verliert die
Zeilen der entfernten Listen.

## Alternativen (nicht gewählt)

- **Jede Form als eigene Funktion in `metric_format` verschieben:** sauberer, aber
  ~500 Zeilen Bewegung und Risiko für Wortlaut/Ton; würde gewählt, wenn ein späterer
  Schritt die Pillen für weitere Kanäle (ADR-0095) teilen will.
- **Formnamen weglassen, jede Kette über Katalogfelder entscheiden:** die Formen
  unterscheiden sich in Text und Zeitanker, nicht in einem einzelnen Feld.

## Scope

App-Code: `src/app/metric_catalog.py`, `src/output/metric_format.py`,
`src/output/renderers/email/helpers.py` (drei Dateien, grob 100–150 Zeilen netto).
Tests: Ratsche, Ausnahmeliste, `metrik_listen_scan.py`, neuer Gleichlauf-Test.
Keine neue Berechtigung, kein AppStorage-Schlüssel, keine Abhängigkeit, `data/` unberührt.
Nicht dabei: übrige Funde in `email/helpers.py` (Zeilen 78–193, 583), sichtbare Änderungen.

## Test Plan

- Gleichlauf gegen von Hand geführte Tabelle (Rang/Reihenfolge, Klasse, Aggregation,
  Form je Metrik), kein Import des Soll aus dem Produkt.
- Bestehende Pillen-Tests (`test_issue_664_metrics_summary`, `test_channel_metric_matrix`,
  `test_soll_register_drift`) bleiben ohne geänderte Erwartung grün.
- Ratsche und ältere Listen-Ratsche grün; Gegenprobe bestehend.
- Staging nach Deploy: Trip-Briefing-Validator (`briefing_mail_validator.py`) gegen echte Mail.

## Definition of Done

- AC-1 bis AC-5 durch Tests belegt, AC-6 nach Deploy per `workflow.py nachweis`; vor dem Merge auf aktuellen `main` gebracht, Ausnahmeliste neu erzeugt.

## Acceptance Criteria

- **AC-1:** Given der Katalog mit den neuen Eigenschaften, When für alle Metriken Pillen-Rang, Klasse, Aggregation und Form abgefragt werden, Then stimmen sie mit einer im Test von Hand geführten Tabelle der bisherigen Werte überein (17 Pillen-Metriken, Reihenfolge wie bisher).
- **AC-2:** Given ein Trip mit allen 17 Pillen-Metriken und Wetterdaten, When die Pillen gebaut werden, Then sind Text und Ton jeder Pille in DE und EN identisch zu vorher.
- **AC-3:** Given eine Metrik ohne Pillen-Rang (z. B. Windrichtung), When Pillen gebaut werden, Then entsteht keine Pille, und die Reihenfolge der Pillen folgt weiter der übergebenen Metrik-Liste.
- **AC-4:** Given Temperatur und gefühlte Temperatur, When die Pille gebaut wird, Then zeigt sie weiter die Spanne mit Ampel-Tönung, die gefühlte Temperatur mit dem Präfix „gef." bzw. dessen englischer Entsprechung und einer Nachkommastelle.
- **AC-5:** Given der Katalog-Scan und die Ratsche, When sie nach dem Umbau laufen, Then meldet `email/helpers.py` 1 ID_SAMMLUNG und 6 ID_VERZWEIGUNG, die Ausnahmeliste ist neu erzeugt, `HOECHSTSTAND` um 16 gesenkt und die ältere Listen-Ratsche grün.
- **AC-6 (nachgelagert):** Given der Stand auf Staging, When der Trip-Briefing-Validator gegen eine echt zugestellte Mail läuft, Then besteht er (Exit 0).
