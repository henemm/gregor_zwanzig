---
entity_id: feat_3184_sms_km_bereich
type: bugfix
created: 2026-11-30
updated: 2026-12-03
status: approved
version: "1.0"
workflow: feat-3184-sms-km-bereich
tags: [trip, sms, etappenname, km-bereich]
---

# Trip-SMS bewahrt den km-Bereich im Etappennamen (Issue #3184)

## Approval

- [x] Approved — Bug-Fix laut Issue-Beschluss (#3184). Kein Fachinhalt offen: die dokumentierte Regel (sms_format.md §3.1, km-Bereich bleibt vollständig) wird im Versandweg wieder eingehalten.

## Purpose

Der Etappenname „GR221 Mallorca km0-11“ wird in der Trip-SMS zu „GR221 Mall“; der km-Bereich geht verloren. Ursache: `_sms_stage_prefix` kürzt den gefalteten Namen auf 10 Zeichen, bevor `_sanitize_stage_name` den km-Teil bewahren kann. Soll: `GR221 Mall km0-11`.

## Source

- **File:** `src/output/renderers/sms_trip.py`
- **Identifier:** `_sms_stage_prefix`
- **Nebenstelle:** `src/output/tokens/builder.py::_sanitize_stage_name` (unverändert, kürzt den Namensteil vor „km“ auf 10 Zeichen)

## Scope

Nur der Kopf der Trip-SMS (auch Premium-SMS und Telegram-Kurzstil des Trips). Die Regel „Etappe N“ wird zu `EN` bleibt. Namen ohne „km“ werden weiter auf 10 Zeichen gekürzt.

## Estimated Scope

- **LoC:** ca. +4 Produktionscode, +40 Test
- **Files:** 1 Produktionsdatei, 1 Test, 1 Doku
- **Effort:** low

## Design

`_sms_stage_prefix`: Enthält der gefaltete Name „km“, wird er ungekürzt zurückgegeben (ohne abschließenden `:`); `_sanitize_stage_name` kürzt den Namensteil und bewahrt den km-Bereich.

## Acceptance Criteria

- **AC-1:** Given ein Etappenname „GR221 Mallorca km0-11“ / When die Trip-SMS über den echten Versandweg gebaut wird / Then beginnt sie mit `GR221 Mall km0-11 ` und der km-Bereich ist vollständig enthalten.
- **AC-2:** Given ein Etappenname ohne km-Bereich („Ballone Langname“) bzw. „Etappe 3: Kamm“ / When die Trip-SMS gebaut wird / Then beginnt sie weiterhin mit `Ballone La ` (10 Zeichen) bzw. `E3 `.
- **AC-3:** Given ein Etappenname, der „km“ nur als Wortteil enthält („Wanderung Okmulgee“, „Tagesetappe Parkmuseum Rundweg“) / When die Trip-SMS gebaut wird / Then gilt die normale 10-Zeichen-Kürzung („Wanderung “, „Tagesetapp “); als km-Bereich zählt nur das eigene Wort „km“ direkt vor einer Zahl (`km0-11`, `km 5-9`).

## Test Plan

- Neu: `tests/tdd/test_3184_sms_km_bereich.py` (echter Versandweg `SMSTripFormatter().format_sms`, kein Mock).

## Definition of Done

- AC-1 bis AC-3 durch `tests/tdd/test_3184_sms_km_bereich.py` über den echten Versandweg belegt (vorher rot, danach grün).
- Bestandstest `tests/tdd/test_3174_trip_sms_ohne_doppelpunkt.py` an den km-Kopf angepasst und grün.
- Doku `sms_format.md` §3.1 und Changelog nachgezogen.

## Doku

- `docs/reference/sms_format.md` §3.1 Beispiel, Changelog.

## Changelog

- 2026-11-30: Erstfassung.
- 2026-12-03: Nur Form an das Spec-Gate angepasst (AC-Liste, Test Plan, Definition of Done); Inhalt unverändert.
