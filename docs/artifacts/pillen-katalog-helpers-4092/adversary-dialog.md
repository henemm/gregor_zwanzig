# Adversary Dialog — pillen-katalog-helpers-4092
Spec: docs/specs/fast/katalog-pillen-trip-mail-4092.md
Datum: 2026-12-27 14:18

## Checkliste
- [x] **AC-1:** Given der Katalog mit den neuen Eigenschaften, When für alle Metriken Pillen-Rang, Klasse, Aggregation und Form abgefragt werden, Then stimmen sie mit einer im Test von Hand geführten Tabelle der bisherigen Werte überein (17 Pillen-Metriken, Reihenfolge wie bisher). — Beleg: BELEG-A1
- [x] **AC-2:** Given ein Trip mit allen 17 Pillen-Metriken und Wetterdaten, When die Pillen gebaut werden, Then sind Text und Ton jeder Pille in DE und EN identisch zu vorher. — Beleg: BELEG-A2
- [x] **AC-3:** Given eine Metrik ohne Pillen-Rang (z. B. Windrichtung), When Pillen gebaut werden, Then entsteht keine Pille, und die Reihenfolge der Pillen folgt weiter der übergebenen Metrik-Liste. — Beleg: BELEG-A3
- [x] **AC-4:** Given Temperatur und gefühlte Temperatur, When die Pille gebaut wird, Then zeigt sie weiter die Spanne mit Ampel-Tönung, die gefühlte Temperatur mit dem Präfix „gef." bzw. dessen englischer Entsprechung und einer Nachkommastelle. — Beleg: BELEG-A4
- [x] **AC-5:** Given der Katalog-Scan und die Ratsche, When sie nach dem Umbau laufen, Then meldet `email/helpers.py` 1 ID_SAMMLUNG und 6 ID_VERZWEIGUNG, die Ausnahmeliste ist neu erzeugt, `HOECHSTSTAND` um 16 gesenkt und die ältere Listen-Ratsche grün. — Beleg: BELEG-A5
- [ ] **AC-6 (nachgelagert):** Given der Stand auf Staging, When der Trip-Briefing-Validator gegen eine echt zugestellte Mail läuft, Then besteht er (Exit 0). — NACHGELAGERT

## Dialog

### Runde 1
Runde 1 (Nachpruefung nach Abgleich mit main, 16 Commits). Tests: 669 passed (docs/artifacts/pillen-katalog-helpers-4092/nachpruefung-tests.txt): test_pillen_katalog_4092, test_ein_katalog_eine_verarbeitung_ratsche, test_metrik_listen_register_ratchet, tdd/test_issue_664_metrics_summary, tdd/test_channel_metric_matrix, test_soll_register_drift, test_trip_mail_pille_textfluss, test_briefing_html_sprache.
Merge-Pruefung: keine Konfliktmarker; MetricDefinition ohne doppelte Felder (58 Felder, 0 Duplikate), genau ein _PILLE-Block und genau ein Ersetzungsdurchlauf; Felder aus #4091 (6 Treffer) und #4092 (pille_*) beide vorhanden. Ausnahmeliste: email/helpers.py nur noch ID_SAMMLUNG 1, ID_VERZWEIGUNG entfaellt (durch #4091 0, besser als Spec-Zielwert 6, Ratsche gruen). Keine Leser von _PILL_CLASS*/_AGGREGATION_PILL_METRICS mehr.
Mutations-Gegenprobe (String-Ersetzung, Sicherung ausserhalb von git, Diff nach jeder Mutation identisch): M1 wind-Form vertauscht -> 4 rot; M2 Rang von precipitation -> 1 rot; M3 Aggregation Nachkommastellen -> 5 rot; M4 Klasse dewpoint 2->1 -> 1 rot; M5 temperature_night entfernt -> 3 rot; M6 Feldwahl Wind/Boeen fest wind10m -> 6 rot; M7 gefuehlt-Praefix entfernt -> 4 rot; M8 _PILL_CATALOG_ORDER umgekehrt -> 4 rot. Keine ueberlebende Mutation. Hinweis niedrig: Klasse und Rang je nur durch 1 Test bewacht (Handtabelle), ausreichend.
AC-1..AC-5 bestaetigt, AC-6 nachgelagert (Staging).

### Runde 2
Confirmations:
AC-1 BELEG-A1 Katalog liefert Rang/Klasse/Aggregation/Form wie Handtabelle. Code reference: src/app/metric_catalog.py:1204
AC-2 BELEG-A2 Pillentexte unveraendert, tdd/test_issue_664_metrics_summary und test_trip_mail_pille_textfluss gruen. Code reference: src/output/renderers/email/helpers.py:1562
AC-3 BELEG-A3 Metrik ohne Rang (pille_rang None) ergibt keine Pille, Reihenfolge ueber pille_reihenfolge. Code reference: src/output/metric_format.py:547
AC-4 BELEG-A4 Aggregation mit gefuehlt-Praefix und Nachkommastelle, Mutationen M3/M7 gefangen. Code reference: src/output/renderers/email/helpers.py:1566
AC-5 BELEG-A5 Ratsche gruen, email/helpers.py nur ID_SAMMLUNG 1. Code reference: tests/unit/ein_katalog_ausnahmen.json:74
AC-6 BELEG-A6 nachgelagert, Staging-Validator nach Deploy.

### Runde 3
Code reference: src/app/metric_catalog.py:1204
Code reference: src/output/metric_format.py:547
Code reference: src/output/renderers/email/helpers.py:1566

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Vorbedingungen: Spec docs/specs/fast/katalog-pillen-trip-mail-4092.md; Ausgangslage Merge-Stand worktree-issue-4092-pillen-helpers nach Abgleich mit main.

## Verdict
**VERIFIED**

Alle gezielten Tests gruen (669), Merge ohne Duplikate/Konfliktreste, 8 Mutationen alle gefangen. AC-6 nachgelagert.

## Geprüfte Dateien

- sha256:99fe51b02056face0067d428da906579ebf10ede57b613cec4b9cf956acea88a  src/app/metric_catalog.py
- sha256:d736cdda81b6ae1ed9f384f05b13215604687446dccdf5c16262cdfe405cadf0  src/output/metric_format.py
- sha256:9c083dafea78808cb43499a34b0cb072d02ad8830e40ce799d93281b138e018f  src/output/renderers/email/helpers.py

## Prüfbasis

- base: 457c902e1cac5af019d28bd4ce480cc5dd6cc7af
- blob:acbee2e5dec36f0f55ec60b13d29ff9866591bf5  src/app/metric_catalog.py
- blob:acf82ec4e9e0476955c4824a54d8dd7cafff414f  src/output/metric_format.py
- blob:dac37919101447a1f44803fb90138937c112cf66  src/output/renderers/email/helpers.py
- fp:944c50e673b37953bf774619ad49f8840a32633d77d8f35d7ab767143c41d1fc  src/app/metric_catalog.py
- fp:75701390567a6e85d3bf9b8368876921ce13f3f6f511e5b6456096f1d4165611  src/output/metric_format.py
- fp:55d151873aa6a2af7b85fc3588fe63daec26be3aa4aca9b52f0cf13bbb6e2e21  src/output/renderers/email/helpers.py
