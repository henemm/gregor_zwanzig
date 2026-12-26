---
entity_id: stundenwert_zaehlt_4039_tests
type: tests
created: 2026-12-26
updated: 2026-12-26
status: approved
supersedes: []
version: "1.0"
tags: [tests, sms, trip, katalog, ratsche, issue-4039]
---

# Tests: Null-Regel der Trip-SMS-Stundenwerte im Katalog (Issue #4039)

## Freigabe

Freigegeben über die Fast-Spec `docs/specs/fast/schwelle-sms-trip-4039.md`
(Issue #4039, AC-1 bis AC-4). Dieses Dokument benennt die Testfunktionen.

## Purpose

Die Trip-SMS legt heute selbst fest, welcher Stundenwert für die Stunden-Token
zählt (`> 0`). Die Regel wandert in den Katalog (`STUNDENWERT_NUR_UEBER_NULL`)
und ihre eine Verarbeitung nach `metric_format.stundenwert_zaehlt`. Ein
Vorher-Nachher-Vergleich sichert, dass die SMS Zeichen für Zeichen gleich bleibt.

## Source

- **File:** `tests/unit/test_stundenwert_zaehlt_4039.py`
- **Identifier:** Funktionen mit Prefix `test_*`

## Test-Strategie

- Echte DTOs aus `app.models`, echter Renderer `SMSTripFormatter.format_sms`,
  kein Mock/patch (CLAUDE.md, Test-Politik).
- Golden-Texte einmal auf dem unveränderten Stand aufgezeichnet und als Literal
  eingetragen (kein selbstschreibender Snapshot).
- Zwei Ampeln: Vorlage „allgemein“ und eine Ampel, unter der jeder Stundenwert
  gelb ist (nur dort wird die Null-Regel im Text sichtbar).
- Gegenprobe: `> 0` zu `>= 0` verfälscht macht den Golden-Vergleich rot.

## Covered Test Functions

- `ac1_katalogmenge_genau_13_echte_kennungen`
- `ac2_stundenwert_zaehlt_nur_ueber_null`
- `ac2_stundenwert_zaehlt_ohne_null_filter`
- `ac3_trip_sms_zeichengleich_vorher_nachher`

### `ac1_katalogmenge_genau_13_echte_kennungen`

- **Given:** der Katalog
- **When:** `STUNDENWERT_NUR_UEBER_NULL` gelesen wird
- **Then:** frozenset mit genau den 13 Kennungen, jede eine echte Katalog-Kennung

### `ac2_stundenwert_zaehlt_nur_ueber_null`

- **Given:** `stundenwert_zaehlt` und eine Kennung der Menge
- **When:** Aufruf mit 0, -1, None, 0.1
- **Then:** False, False, False, True

### `ac2_stundenwert_zaehlt_ohne_null_filter`

- **Given:** `stundenwert_zaehlt` und visibility, freezing_level oder wind_chill
- **When:** Aufruf mit 0, -5, None
- **Then:** True, True, False

### `ac3_trip_sms_zeichengleich_vorher_nachher`

- **Given:** feste Trip-Eingaben (Stundenreihe mit leer/negativ/0/positiv je Metrik; Etappen ohne Stundenreihe), alle Metriken aktiv
- **When:** Trip-SMS morning und evening erzeugt
- **Then:** Text gleich dem vor dem Umbau aufgezeichneten Text
