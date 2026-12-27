---
entity_id: telegram_schmalform_gewitter_fuss_4081
type: fast
created: 2026-12-27
status: draft
supersedes: []
---

# Mini-Spec: Gewitter-Stufe und Tagesfuß der Telegram-Kurzform über metric_format (#4081)

**Issue #4081**, Teil von #4018 (VERARBEITUNG_AUSSEN auf null, #3825, AC-P1 aus #3260).

## Problem

`src/output/renderers/narrow.py` rechnet die Gewitterstufe und die Tagesfuß-Zeile
der Telegram-Kurzform mit eigenen Funktionen (`_thunder_severity`,
`_day_window_thunder_severity`, `_tg_day_footer`, dazu die Rück-Tabelle
`_SEV_TO_THUNDER_LEVEL`). Das sind 10 Funde der Art VERARBEITUNG_AUSSEN in der
Ausnahmeliste. Die Regeln gehören an eine Stelle: `src/output/metric_format.py`.

## Lösung

- `_thunder_severity` entfällt (reiner Wrapper um `thunder_ordinal`). Aufrufer
  vergleichen Stufen (`ThunderLevel`) statt Ordinalzahlen.
- Neue Funktion `metric_format.tagesfenster_gewitter(punkte) -> ThunderLevel`
  (schlimmste Stufe, über `max_thunder`; ohne Punkte `ThunderLevel.NONE`).
  `_day_window_thunder_severity` und `_SEV_TO_THUNDER_LEVEL` entfallen;
  `day_thunder_sev` (int) in der Kurzübersicht wird `day_thunder_level`
  (`ThunderLevel`), Wort und Ampelband über `thunder_label` und `thunder_ampel_band`.
- Der Rumpf von `_tg_day_footer` zieht nach `metric_format` (`tg_tagesfuss`,
  in Teilfunktionen je <= 50 Zeilen; mit ihm `_tg_grenze_m`,
  `_day_window_hail_note`, `_day_window_thunder_gap`, soweit der Fuß sie braucht).
  `narrow.py` ruft nur noch die neue Stelle; Tests, die `_tg_day_footer`
  importieren, zeigen auf die neue Stelle.
- Ausnahmeliste: `narrow.py` VERARBEITUNG_AUSSEN 13 -> 3 (Stand beim Anlegen; nach dem Zusammenführen mit #4086, das die drei `fmt_val`-Funde schon entfernte: 0, `HOECHSTSTAND` 132).
- Keine Umbenennung als Umgehung: die Erkennung läuft über den Namen
  (`VERARBEITUNGS_FUNKTIONEN`); die Funktionen sind weg, nicht umbenannt.

## Nebenwirkungen

Geänderte Dateien: `narrow.py`, `metric_format.py`, `ein_katalog_ausnahmen.json`,
Ratschen-Test, rund 8 Testdateien (Importe). Keine neuen Berechtigungen,
Speicherschlüssel, Abhängigkeiten oder Texte. Mail, SMS und andere Kanäle unberührt.

## Acceptance Criteria

- **AC-1:** Given ein Trip mit Gewitterstufe LOW, MED, HIGH oder NONE im Tagesfenster und jede Kombination aus Datenlücke (`has_gap`, Lücke im Fenster) und Hagelhinweis, When die Telegram-Kurzform gerendert wird, Then ist der Text (Fußzeile und Kurzübersicht) Zeichen für Zeichen identisch mit dem Stand vor der Änderung (Gegenprobe vorher/nachher je Fall).
- **AC-2:** Given der Quelltext nach der Änderung, When der Katalog-Scanner (`scanne_python`) über `narrow.py` läuft, Then meldet er VERARBEITUNG_AUSSEN höchstens 3 Mal, und `_thunder_severity`, `_day_window_thunder_severity`, `_tg_day_footer` sind in `narrow.py` weder definiert noch aufgerufen.
- **AC-3:** Given die Ausnahmeliste und die Ratsche, When `test_ein_katalog_eine_verarbeitung_ratsche.py` läuft, Then ist sie grün mit `narrow.py` VERARBEITUNG_AUSSEN höchstens 3 (nach Zusammenführung mit main: 0) und `HOECHSTSTAND` passend dazu (132, Stand nach #4079).
- **AC-4:** Given Punkte mit gemischten Stufen (NONE, LOW, HIGH, None), When `metric_format.tagesfenster_gewitter` aufgerufen wird, Then liefert sie die höchste Stufe in kanonischer Ordnung (HIGH), bei leerer Menge oder nur None `ThunderLevel.NONE`.
- **AC-5:** Given die bestehenden Telegram-, SMS- und Mail-Tests (Footer, Gewitter-Wortskala, Kurzübersicht), When sie nach Umstellung der Importe laufen, Then sind sie grün.

## Scope

`narrow.py` (Funktionen entfernen bzw. auf `metric_format` umstellen), `metric_format.py`
(neue Funktionen `tagesfenster_gewitter`, `tg_tagesfuss` samt Teilfunktionen), Ausnahmeliste
und Höchststand der Ratsche, Test-Importe. Nicht: Mail, SMS, andere Telegram-Teile,
andere Funde in `narrow.py` (ID_SAMMLUNG 1, ID_VERZWEIGUNG 7, die übrigen 3 VERARBEITUNG_AUSSEN).

## Test Plan

Zuerst rot: Test für `metric_format.tagesfenster_gewitter` (AC-4), Scanner-Test auf `narrow.py`
(AC-2) und Ratsche mit gesenktem Höchststand (AC-3). Gegenprobe (AC-1): Telegram-Text für die
Kombinationen vor der Änderung festhalten, danach vergleichen. Betroffene Tests aus AC-5 laufen
grün (Kurzlauf, kein Komplettlauf).

## Definition of Done

AC-1 bis AC-5 belegt; jede neue Funktion <= 50 Zeilen; Build/Lint grün; Issue #4081 mit
Beleg kommentiert; Auslieferung per Pull Request mit grünen Prüfungen, danach Deploy und Selftest.
