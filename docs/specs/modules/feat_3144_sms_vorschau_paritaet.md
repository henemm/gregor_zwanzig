---
entity_id: feat_3144_sms_vorschau_paritaet
type: feature
created: 2026-11-30
updated: 2026-11-30
status: approved
version: "1.0"
workflow: feat-3144-sms-vorschau-paritaet
tags: [trip, sms, vorschau, paritaet, amtliche-warnungen, has-gap, nachtwetter]
---

# Trip-SMS-Vorschau zeigt wie die zugestellte SMS (Issue #3144)

## Approval

- [x] Approved — Ticket-Beschluss #3144 (Folge von #3128, Entscheidung #1743 „SMS-Vorschau = zugestellte SMS"). Reine Parität, keine neue Produktentscheidung: kein neues Token, kein neues Format.

## Purpose

Seit #3128 bauen Vorschau und Versand den Bericht im gemeinsamen Baustein `src/services/trip_briefing_aufbau.py`. Vier SMS-sichtbare Abweichungen blieben bewusst bestehen: die Vorschau lud keine amtlichen Warnungen, rechnete `has_gap` immer als False, holte Nachtwetter nur bei Bedarf und kannte den Test-Ersatz nicht. Diese Spec gleicht sie an, damit die Vorschau-SMS Byte für Byte der zugestellten SMS entspricht.

## Source

- **File:** `src/services/trip_briefing_aufbau.py`
- **Identifier:** neue Teilfunktionen `trip_segmente_mit_testersatz`, `trip_test_klemme`, `trip_amtliche_warnungen_laden`, `trip_has_gap`; angepasst `_vorschau_haupt_und_nacht`, `trip_briefing_bauen`
- **Nutzer:** `trip_report_scheduler._briefing_bauen_und_senden` (Versand, ruft dieselben Teilfunktionen), `notification_service.send_trip_report` (`has_gap` über `trip_has_gap`), `preview_service._build_report` (Parameter `allow_test_fallback`)

> **Schicht-Hinweis:** Python-Core. Kein Go-, kein Frontend-Code.

## Scope

Nur die Trip-SMS-Vorschau (und der durch dasselbe `report` gebaute Rest der Vorschau). Unverändert: `lang`, Vortag, Starkregen, Ensemble, undelivered, shortcode, stage_total, trip_url, Präfixe, Wind-Exposition (nicht SMS-relevant). Mehrlast je Vorschau: ein Open-Meteo-Abruf (Nachtwetter) plus parallele DWD-/Warn-Abrufe (kein Forecast-Kontingent).

## Estimated Scope

- **LoC:** ca. +90 / −45 Produktionscode, Tests
- **Files:** 4 Produktionsdateien, 1 neue Testdatei, 3 angepasste Testdateien, 3 Doku-Dateien
- **Effort:** low

## Design

1. `trip_amtliche_warnungen_laden`: Schalter `amtliche_warnungen_an_trip` (#3047 E4) prüfen, dann `scheduler._lade_amtliche_warnungen` (Fallback `official_alerts_unavailable=True`, #1348). Versand und Vorschau rufen dieselbe Funktion.
2. `trip_has_gap`: einziger Berechnungspunkt (Tagesfenster aus `report_config`, `compute_has_gap`); `send_trip_report` und die Vorschau rufen ihn.
3. `_vorschau_haupt_und_nacht`: Nachtwetter immer (wie Versand #1313), ohne `night_weather_needed`-Gate; `user_id` der Anfrage.
4. `trip_segmente_mit_testersatz` / `trip_test_klemme`: Test-Ersatz (#768) und Wetter-Klemme auf heute (#1325) als geteilte Teilfunktionen. Die Vorschau nutzt sie über `allow_test_fallback`, das `render_sms_preview` nur ohne ausdrücklichen Tag setzt; ein ausdrücklicher Tag ohne Etappe bleibt Fehler `vorschau_etappe_fehlt` (#990, #421).

## Acceptance Criteria

- **AC-1:** Given eine amtliche Gewitterwarnung am Etappenort und ein Trip mit eingeschalteten amtlichen Warnungen / When Versand und SMS-Vorschau desselben Trips laufen / Then zeigt die Vorschau denselben Warnblock (`!TS:M@5`) wie die zugestellte SMS.

- **AC-2:** Given die Warnquelle ist nicht abrufbar oder der Abruf wirft einen Fehler / When die SMS-Vorschau läuft / Then steht dort derselbe Ausfall-Marker (`X?`) wie in der zugestellten SMS und nie eine Entwarnung.

- **AC-3:** Given ein Teilausfall (Wetter für ein Segment fehlt) im Tagesfenster / When Versand und SMS-Vorschau laufen / Then tragen beide dieselben `?`-Token, weil die Vorschau `has_gap` über denselben Berechnungspunkt bestimmt.

- **AC-4:** Given ein Trip ohne Nacht-Anzeige (`night_weather_needed` False) / When die SMS-Vorschau läuft / Then holt sie das Nachtwetter wie der Versand, für den Nutzer der Anfrage, und die SMS ist byte-gleich zur zugestellten.

- **AC-5:** Given ein Trip, dessen einzige Etappe in der Vergangenheit liegt, und ein Test-Versand mit Etappen-Ersatz / When die SMS-Vorschau ohne ausdrücklichen Tag läuft / Then zeigt sie dieselbe SMS wie der Test-Versand (Wetter-Abruf auf heute geklemmt), und ein ausdrücklicher Tag ohne Etappe wirft weiter `vorschau_etappe_fehlt`.

- **AC-6:** Given zwei verschiedene Nutzer mit je eigenem Trip / When beide ihre SMS-Vorschau abrufen / Then entspricht jede ihrer eigenen zugestellten SMS, das Nachtwetter wird je für den Nutzer der Anfrage geholt (nie `default`, nie der andere), und der fremde Trip ist nicht abrufbar.

- **AC-7:** Given das Zielsegment fällt aus (Zielort-Reihe hat Lücken), das geholte Nachtwetter am Ziel ist aber vollständig / When Versand und SMS-Vorschau laufen / Then berechnen beide `has_gap` mit dem Nachtwetter, die SMS trägt keine `?`-Token und ist byte-gleich zur zugestellten.

## Test Plan

`tests/tdd/test_3144_sms_vorschau_paritaet.py` (AC-1 bis AC-7, über die echten Pfade `render_sms_preview` und `_send_trip_report_outcome`, Offline-Fixtures, Warnabruf als netzfreier Ersatz mit echten `OfficialAlert`-Werten); nachgezogen: `test_trip_briefing_aufbau.py::test_ac8_*` (Zielzustand), `test_trip_briefing_aufbau_luecken.py::test_ac5_alt_name_*`, Kommentar in `test_sms_preview_matches_sent.py`.

## Definition of Done

Für denselben Trip sind Vorschau-SMS und zugestellte SMS Zeichen für Zeichen gleich (AC-1 bis AC-7); bei ausgefallener Warnquelle steht in beiden derselbe Ausfall-Marker und nie eine Entwarnung.

## Changelog

- 2026-11-30: Initial spec created (Issue #3144)
