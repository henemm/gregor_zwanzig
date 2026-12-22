---
entity_id: feat_2799_s7b2f1_vorarbeit
type: feature
created: 2026-12-04
updated: 2026-12-04
status: draft
superseded_by: [feat-3924-telegram-sms-absolut (erwartete Texte)]
version: "1.0"
issue: 2799
epic: 2791
workflow: feat-2799-s7b2f-aktivierung
parent_spec: feat_2799_s7_ampel_weitere
adr: [ADR-0106, ADR-0095, ADR-0104]
tags: [ampel, aktivierung, vorarbeit, orte-sms, telegram-fuss, nullgradgrenze, bezugshoehe, fixtures, kanal-paritaet, epic-2791]
---

# Einstellungen neu S7, Teil-PR S7b2f1: Vorarbeit zur Aktivierung, Orte-SMS-Vorschau mit Bezug, Telegram-Fuß-Rückfall, Fixture-Bezüge (#2799)

## Approval

- [ ] Approved

> **Anzeige abgelöst 21.12.2026** durch `docs/specs/fast/feat-3924-telegram-sms-absolut.md` (PO-Entscheid: Nullgrad-/Schneefallgrenze immer absolut in m über Meer; mit und ohne bekannte Höhe wortgleich, ohne Hinweis und ohne Stern). Die relativen Texte und Token unten gelten nicht mehr.

> Dieser Teil ist technisch, byte-gleich und für den Nutzer unsichtbar, solange `AMPEL_LESER` unverändert ist. Er ist von der freigegebenen Gesamt-Spec `feat_2799_s7_ampel_weitere.md` gedeckt (Nachtrag Teil S7b2, Gesamt-AC-1, AC-9, AC-22, AC-23). Keine neue PO-Freigabe nötig (PO-Auftrag 2026-12-01, wie bei S7b2a bis S7b2e). Das PO-Briefing erzeugt der Workflow trotzdem.

## Purpose

Erster von drei Teilen der Aktivierung (S7b2f). Ein Messlauf mit testweise umgelegtem Schalter hat zwei echte Lücken und mehrere Testaufbauten ohne Höhenbezug gezeigt. Dieser Teil schließt sie, bevor der Schalter in S7b2f2 umgelegt wird, damit die Umschaltung selbst nur noch den Schalter und die sichtbaren Folgen (Goldens) enthält:

1. Die Orte-SMS-Vorschau in der Platzierungsansicht rechnet ohne Ortshöhe. Nach der Aktivierung zeigte sie `FZ…*@h` (Hinweisstern, nicht bewertet), die versendete Orte-SMS aber `FZ+…@h`. Vorschau und Versand müssen dasselbe Token zeigen.
2. Der Telegram-Tagesfuß verliert die Nullgradgrenze, wenn für das Tagesfenster keine Stundenwerte vorliegen, weil der relative Zweig nur Stundenwerte liest. Orte fallen in diesem Fall auf den Tageswert zurück (S7b2d1 AC-9); Trip-Telegram bekommt dasselbe.
3. Vier Testaufbauten (zwei Goldens, zwei Verhaltenstests) haben keine Höhe und würden nach der Aktivierung den Hinweis statt des Werts zeigen. Sie bekommen vorab einen Höhenbezug.

Bis S7b2f2 bleibt jede Ausgabe byte-gleich; keine Golden-Datei ändert sich, es gibt keinen `FREIGABE.json`-Eintrag. Wirkungstests aktivieren zur Laufzeit per `monkeypatch.setattr(app.ampel, "AMPEL_LESER", …)`.

Grundlage: `docs/context/feat-2799-s7b2f-aktivierung.md` (Abschnitt Analysis, „Entscheidung: dieser Workflow = f1“), Gesamt-Spec, `feat_2799_s7b2e_ausblick.md` und `feat_2799_s7b2d1_orte.md` (Muster, AC-9).

## Source

- **File:** `src/services/placements_view_service.py`
- **Identifier:** `_orte_sms_reihen` (Zeile 831)
- **Weitere Datei:** `src/output/renderers/narrow.py` (`_tg_bezug_teil` Zeilen 292-301, Aufrufstelle in `_tg_day_footer` Zeilen 395-405, `rep_freeze` aus dem Tagesaggregat Zeilen 346-347)

> **Schicht-Hinweis:** Python-Core (`src/services/`, `src/output/renderers/`). Kein Frontend, keine Go-API, kein Katalog (Texte `geteilt.bezug.*` und `telegram.fuss.*_bezug` liegen seit S7b2a bis S7b2c vor).
>
> **Trip/Ortsvergleich-Teilung (#1170):** Es entsteht kein Pendant. Der Bezug in der Vorschau folgt dem Muster der Orte-Renderer (`ampel_mit_bezug(ampel, bezug_fuer(loc.location))`, so in `src/output/renderers/comparison.py:1209`, `compare_html.py:789`); `_tg_bezug_teil` bleibt der eine Baustein des Telegram-Fußes.
>
> **Mandantentrennung:** Die Platzierungsansicht ist ein bestehender nutzergebundener Endpunkt; seine Nutzer-Isolation (`user_id` aus dem Auth-Kontext, kein Fallback) bleibt unverändert, es kommt kein Endpunkt und kein neuer Datenzugriff hinzu. Der bestehende Zwei-Nutzer-Test des Endpunkts deckt das ab und wird nicht neu geschrieben. Der Bezug kommt allein aus `elevation_m` des gerenderten Ortes.
>
> **Kanäle:** Orte-SMS (Vorschau und Versand) und Telegram-Fuß; gleiche Information je Kanal (ADR-0095). Premium-SMS ist vom SMS-Token abgeleitet und ändert sich mit.

## Estimated Scope

- **LoC:** Produktiv ca. +11, Fixtures ca. +12, neue Tests ca. 55 bis 65; insgesamt 75 bis 90
- **Files:** 2 Produktivdateien, 4 angepasste Testdateien, 1 neue Testdatei
- **Effort:** low

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `feat_2799_s7_ampel_weitere.md` | Gesamt-Spec | Nachtrag S7b2, Gesamt-AC-1, AC-9, AC-22, AC-23 |
| `feat_2799_s7b2a_vorbau.md` | Teil-Spec | `ampel_mit_bezug`, `bezug_fuer`, `fmt_bezug_wert`, Katalogschlüssel (live) |
| `feat_2799_s7b2c_telegram_sms.md` | Teil-Spec | relativer Zweig im Telegram-Fuß (`_tg_bezug_teil`), Quelle des Rückfall-Bedarfs |
| `feat_2799_s7b2d1_orte.md` | Teil-Spec | AC-9 Tageswert-Rückfall bei Orten, Orte-SMS mit Bezug (`FZ+…@h`) |
| `src/app/ampel.py` (`ampel_mit_bezug`, `bezug_fuer`, `AMPEL_LESER`, `AMPEL_RELATIV`, `faerbt_an`) | Modul | Bezug, Aktivierungsschalter |
| `src/output/renderers/orte_sms.py` (`orte_token_reihen`) | Modul | liefert die SMS-Token je Form; bleibt unverändert |
| `src/output/renderers/comparison.py` (Zeile 1209) | Modul | Referenzmuster für den Bezug je Ort |
| `src/output/metric_format.py` (`messwerte`) | Modul | Stundenwerte; leer löst den Rückfall aus |
| `tests/golden/*` | Tests | Byte-Gleichheit ohne Patch |

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/services/placements_view_service.py` | MODIFY | `_orte_sms_reihen` übergibt `ampel_mit_bezug(ampel, bezug_fuer(ort.location))` statt `ampel`; Import aus `app.ampel` |
| `src/output/renderers/narrow.py` | MODIFY | `_tg_bezug_teil` bekommt Rückfall-Wert; `_tg_day_footer` reicht `rep_freeze` für `freezing_level` durch |
| `tests/helpers/telegram_briefing_fixture.py` | MODIFY | Telegram-Golden-Aufbau bekommt Ampel mit Höhenbezug (`render_telegram_bubbles`, Z. 142; die Golden-Testdatei selbst bleibt unverändert) |
| `tests/golden/text_report/test_text_report_golden.py` | MODIFY | Zeile 87: `ampel=ampel_mit_bezug(AMPEL_ALLGEMEIN, <Höhe>)` |
| `tests/tdd/test_issue_912_pill_textformat.py` | MODIFY | `test_freezing_level_tausenderpunkt` (Zeile 510): Höhenbezug im Fixture |
| `tests/unit/test_trip_empty_metric_selection.py` | MODIFY | `test_ac1_seven_enabled_shows_exactly_the_seven_target_metrics` (Zeile 345): Höhenbezug im Fixture |
| `tests/tdd/test_2799_s7b2f1_vorarbeit.py` | CREATE | Wirkungstests (RED zuerst) |

Zwei Produktivdateien, innerhalb des Limits von 5.

### Estimated Changes

- Files: 2 Produktivdateien, 4 angepasste Tests, 1 neue Testdatei
- LoC: gesamt ca. 75 bis 90

**In Scope:** Bezug in der Orte-SMS-Vorschau, Tageswert-Rückfall im Telegram-Fuß für die Nullgradgrenze, Höhenbezug in vier Testaufbauten, neue Testdatei.

**Out of Scope (ausdrücklich):**
- Das Umlegen des Schalters `AMPEL_LESER` selbst, `_PILL_CATALOG_ORDER` (+ `snowfall_limit`), `_KACHEL_SCHLUESSEL`, Validator `_AMPEL_SPALTEN` in `briefing_mail_validator.py`, das Umschreiben der rund 25 inaktiven Wächter-Tests, Neuerzeugung der Goldens samt PO-Vorschau und `FREIGABE.json`: alles S7b2f2.
- Die fünf Referenzdokumente: S7b2f3.
- Das SMS-Golden `arlberg` bleibt bewusst ohne Höhenbezug; es ist das Golden für Hinweis/Stern (`SL1800*`).
- `snowfall_limit` im Telegram-Fuß: kein Tagesaggregat vorhanden, kein Rückfall, Verhalten unverändert.

## Implementation Details

1. **Orte-SMS-Vorschau:** `_orte_sms_reihen` (Zeile 831) übergibt an `orte_token_reihen` die Ampel `ampel_mit_bezug(ampel, bezug_fuer(ort.location))`. Der Versandpfad (`render_compare_sms`) rechnet bereits so; Vorschau und Versand benutzen damit dieselbe Funktion und dieselben Angaben. `ort.error is not None` wird vorher in `_orte_sms_werte` abgefangen. Ohne Höhe liefert `bezug_fuer` `None`; `ampel_mit_bezug` entfernt dann die relativen Metriken, wie im Versand.
2. **Telegram-Fuß-Rückfall:** `_tg_bezug_teil` bekommt einen optionalen Schlüsselwort-Parameter für einen Rückfallwert. Ist die Stundenliste leer und der Rückfallwert vorhanden, wird `[rückfall]` als einziger Wert bewertet. In `_tg_day_footer` wird für `mid == "freezing_level"` `rep_freeze` übergeben, für `snowfall_limit` nichts. Ohne Rückfallwert und ohne Stundenwerte bleibt das Ergebnis `None` wie heute.
3. **Fixture-Bezüge:** Die vier Testaufbauten setzen den Bezug über `ampel_mit_bezug(AMPEL_ALLGEMEIN, <Höhe>)` (bzw. die Höhe im Fixture). Die Bezüge werden nur hinter `faerbt_an` gelesen, solange `AMPEL_LESER` unverändert ist; die Ausgaben bleiben byte-gleich. Rest-Risiko: der Invers-Filter aus #873 auf der Schneefallgrenze wird im Lauf der Goldens geprüft; ändert sich eine Golden-Datei, ist der Hebel falsch und wird zurückgenommen, nicht die Golden-Datei angepasst.
4. **Reihenfolge:** RED-Tests, `placements_view_service.py`, `narrow.py`, Fixtures, Goldens und die vier angepassten Tests laufen lassen, Adversary.

## Expected Behavior

- **Input:** Orte-Abo mit einem Ort mit Höhe in der Platzierungsansicht; Trip-Telegram-Tagesfuß mit Nullgradgrenze nur im Tagesaggregat; jeweils bei zur Laufzeit gepatchtem `AMPEL_LESER`.
- **Output:** Die Vorschauzeile zeigt dasselbe `FZ+…@h` wie die gesendete Orte-SMS. Der Telegram-Fuß zeigt die Nullgradgrenze relativ zur höchsten Stelle aus dem Tageswert statt gar nichts.
- **Ohne Patch:** alle Ausgaben byte-gleich zum Stand vor S7b2f1.
- **Side effects:** keine, keine Datenmigration, keine neuen Alarme, keine neue Permission.

## Acceptance Criteria

Die Nummern AC-1 bis AC-6 gelten nur in dieser Teil-Spec. Bezug zur Gesamt-Spec: AC-1 und AC-2 bereiten Gesamt-AC-23 (Orte-Parität) vor, AC-3 und AC-4 bereiten Gesamt-AC-1 und AC-9 vor, AC-5 und AC-6 sichern Byte-Gleichheit (Gesamt-AC-22).

- **AC-1:** Given ein Orte-Abo mit einem Ort der Höhe 1800 m, Nullgradgrenze 2100 m, SMS-Metrik Nullgradgrenze gewählt, und `AMPEL_LESER` zur Laufzeit um die beiden relativen Metriken erweitert / When die Platzierungsansicht die Orte-SMS-Vorschau berechnet / Then zeigt die Vorschauzeile das Token mit Vorzeichen und Höhenmarke (`FZ+300@…`) und nicht `FZ2100*@…`, und es ist dasselbe Token, das `render_compare_sms` für denselben Ort versendet
  - Test: echte Platzierungsansicht und echter Orte-SMS-Renderer mit demselben Ort; Vorschau-Token und Token im gesendeten SMS-Text exakt gleich.

- **AC-2:** Given derselbe Ort ohne bekannte Höhe bei aktivem `AMPEL_LESER` / When Vorschau und Versand der Orte-SMS erzeugt werden / Then zeigen beide dasselbe neutrale Token (absoluter Wert mit Hinweisstern oder ohne Token, genau wie der Versand) ohne Fehler
  - Test: echter Aufruf ohne `elevation_m`; Vorschau-Token gleich Versand-Token, keine Ausnahme.

- **AC-3:** Given ein Trip-Telegram-Tagesfuß mit Nullgradgrenze 2100 m nur im Tagesaggregat, ohne Stundenwerte im Tagesfenster, höchste Stelle 1800 m und `AMPEL_LESER` zur Laufzeit um die Nullgradgrenze erweitert / When die Telegram-Bubbles erzeugt werden / Then enthält der Fuß die Nullgradgrenze relativ („+300 m über höchster Stelle (2100 m)“ in der Katalogform) und lässt sie nicht mehr weg
  - Test: echter `render_telegram_bubbles` ohne Stundenwerte; Fußzeile enthält den relativen Text exakt; Gegenprobe mit Stundenwerten ergibt weiter den Stundenwert-Text.

- **AC-4:** Given derselbe Fuß mit Schneefallgrenze aktiviert, aber ohne Stundenwerte und ohne Tagesaggregat für diese Metrik / When die Bubbles erzeugt werden / Then erscheint für die Schneefallgrenze wie bisher kein Teil, und Nullgradgrenze ohne Aggregat und ohne Stundenwerte bleibt ebenfalls ohne Teil
  - Test: echter Renderer; Fußzeile enthält keinen `snowfall_limit`-Teil und keinen Nullgrad-Teil ohne Datenbasis; kein Fehler.

- **AC-5:** Given `AMPEL_LESER` unverändert (ohne Nullgradgrenze und Schneefallgrenze, Stand bis S7b2f2) / When Orte-SMS-Vorschau, Orte-SMS und Telegram-Tagesfuß (mit und ohne Stundenwerte) erzeugt werden / Then ist jede Ausgabe byte-gleich zum Stand vor S7b2f1
  - Test: Render ohne Patch gegen den gespeicherten Vorher-Stand; Vorschau bleibt `FZ2100@…`-Form wie bisher, Fuß zeigt absolut wie bisher.

- **AC-6:** Given die vier angepassten Testaufbauten und die Goldens für Telegram-Briefing und Text-Bericht / When sie ohne Patch laufen / Then bleiben alle Golden-Dateien unverändert und grün, das SMS-Golden `arlberg` behält seinen Hinweisstern, und kein Eintrag in `FREIGABE.json` entsteht
  - Test: `tests/golden/test_telegram_briefing_golden.py`, `tests/golden/text_report/test_text_report_golden.py`, SMS-Golden, `test_issue_912_pill_textformat.py`, `test_trip_empty_metric_selection.py` grün; kein Golden wird neu geschrieben.

## Test Plan

### Automated Tests (TDD RED)

Kein Mock-Theater: echte Funktionen, echter Katalog, echte Renderer. Aktivierung per `monkeypatch.setattr(app.ampel, "AMPEL_LESER", app.ampel.AMPEL_LESER | frozenset(AMPEL_RELATIV))` wie in `tests/tdd/test_2799_s7b2e_ausblick.py`. `uv run pytest` nur mit benannten Dateien.

Neue Datei `tests/tdd/test_2799_s7b2f1_vorarbeit.py`. RED zuerst: heute zeigt die Vorschau mit Patch `FZ…*@h`, und der Telegram-Fuß lässt die Nullgradgrenze ohne Stundenwerte weg.

- [ ] `test_orte_sms_vorschau_gleich_versendetes_token_mit_hoehe` (AC-1)
- [ ] `test_orte_sms_vorschau_ohne_hoehe_gleich_versand_kein_fehler` (AC-2)
- [ ] `test_telegram_fuss_nullgrad_relativ_aus_tageswert_ohne_stundenwerte` (AC-3)
- [ ] `test_telegram_fuss_schneefallgrenze_und_ohne_datenbasis_ohne_teil` (AC-4)
- [ ] `test_ohne_patch_vorschau_und_fuss_byte_gleich` (AC-5)
- [ ] Goldens und die vier angepassten Tests unverändert grün (AC-6); Zwei-Nutzer-Test der Platzierungsansicht bleibt unverändert grün.
- [ ] **Mutations-Gegenproben für den Adversary** (String-Ersetzung mit externer Sicherungskopie, nie `git checkout/stash/reset`): (1) `bezug_fuer(ort.location)` durch `None` ersetzen, AC-1 rot; (2) Rückfallwert in `_tg_day_footer` weglassen, AC-3 rot; (3) Rückfall auch für `snowfall_limit` mit `rep_freeze` füttern, AC-4 rot; (4) Rückfall überschreibt vorhandene Stundenwerte, Gegenprobe in AC-3 rot.

### Live-E2E (nur `/e2e-verify` gegen Staging)

- [ ] Orts-Vergleich-Mail und Trip-Briefing echt zugestellt (Stalwart-Test-Postfach), bestehende Validatoren Exit 0 (inaktiv byte-gleich). Aktiv erst in S7b2f2.

## Definition of Done

- [ ] AC-1 bis AC-6 grün, Kern-Schicht 100 % grün, alle 6 CI-Checks grün.
- [ ] Goldens unverändert grün, Renderer-Commit-Gate (Modus-Matrix-Test und Validator frisch grün) erfüllt.
- [ ] Adversary VERIFIED inklusive der Mutations-Gegenproben.
- [ ] Staging-Lauf und `/e2e-verify` grün, Prod-Deploy mit Selftest Exit 0; Issue #2799 bleibt offen (S7b2f2 und S7b2f3 folgen).

## Known Limitations

- **Unsichtbar bis S7b2f2:** bis dahin sieht kein Nutzer eine Änderung; nur Kern-Tests beweisen die Korrekturen.
- **Schneefallgrenze im Telegram-Fuß:** ohne Stundenwerte weiterhin kein Teil, weil kein Tagesaggregat existiert.
- **Folge-Teile:** S7b2f2 (Schalter, Pillenreihenfolge, Kachel-Schlüssel, Validator, Wächter-Tests, Goldens mit PO-Vorschau) und S7b2f3 (fünf Referenzdokumente).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue (ADR-0106, ADR-0095 und ADR-0104 werden umgesetzt, nicht geändert).
- **Rationale:** Die Aktivierung hätte mit allen Folgen über 5 Produktivdateien und 250 LoC gelegen. Die byte-gleichen Voraussetzungen werden vorab geliefert (Variante C der Analyse), damit der Schalter-PR nur noch den Schalter und seine sichtbaren Folgen trägt.

## Changelog

- 1.0 2026-12-04: Teil-Spec S7b2f1 (Vorarbeit zur Aktivierung) aus Analyse `docs/context/feat-2799-s7b2f-aktivierung.md` abgeleitet
