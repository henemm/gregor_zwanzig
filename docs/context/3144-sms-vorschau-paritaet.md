# Context: 3144-sms-vorschau-paritaet

(Nachgeholter Workflow-Eintrag: Umsetzung lag vor dem Workflow-State vor, Inhalt aus Spec und Diff.)

## Request Summary

Issue #3144 (Folge von #3128, Entscheidung #1743 "SMS-Vorschau = zugestellte SMS"): Die Trip-SMS-Vorschau wich in vier SMS-sichtbaren Punkten von der zugestellten SMS ab: keine amtlichen Warnungen, `has_gap` immer False, Nachtwetter nur bei Bedarf, kein Test-Ersatz.

## Related Files

| File | Relevance |
|------|-----------|
| `src/services/trip_briefing_aufbau.py` | gemeinsamer Baustein von Vorschau und Versand; neue Teilfunktionen `trip_segmente_mit_testersatz`, `trip_test_klemme`, `trip_amtliche_warnungen_laden`, `trip_has_gap`; `_vorschau_haupt_und_nacht` |
| `src/services/trip_report_scheduler.py` | Versandweg, ruft jetzt dieselben Teilfunktionen |
| `src/services/notification_service.py` | `send_trip_report` berechnet `has_gap` ueber `trip_has_gap` |
| `src/services/preview_service.py` | `_build_report` mit Parameter `allow_test_fallback` |
| `tests/tdd/test_3144_sms_vorschau_paritaet.py` | neue Tests AC-1 bis AC-7 |
| `tests/tdd/test_trip_briefing_aufbau.py`, `test_trip_briefing_aufbau_luecken.py`, `tests/unit/test_preview_night_block.py`, `tests/tdd/test_sms_preview_matches_sent.py` | Erwartungen auf Zielzustand nachgezogen |

## Existing Patterns

Gemeinsamer Aufbau-Baustein aus #3128; Warnquelle ueber `scheduler._lade_amtliche_warnungen` mit Ausfall-Marker (#1348); Test-Ersatz #768; Wetter-Klemme auf heute #1325; Nachtwetter immer wie Versand #1313; Nutzerisolation ueber echte `user_id` (nie `default`).

## Risks

Mehrlast je Vorschau: ein Open-Meteo-Abruf (Nachtwetter) plus parallele DWD-/Warn-Abrufe. Ausdruecklicher Tag ohne Etappe muss weiter `vorschau_etappe_fehlt` werfen (#990, #421).

## Mac-Übernahme (2026-12-03, Sammelauftrag #3648)

Cloud-PR #3604 als ein Squash auf main `3f84b2f3a` übernommen (konfliktfrei, auch `trip_report_scheduler.py` automatisch gemergt). Offen am Mac: RED gegen aktuellen main, GREEN, Adversary auf dem Merge-Stand, PR (ersetzt #3604), CI, Merge, `/e2e-verify` gegen Staging, Livegang.

## Analysis

- **Type:** Bugfix (Vorschau weicht vom Versand ab), Umsetzung aus Cloud-PR #3604 übernommen.
- **Affected Files:** MODIFY `src/services/trip_briefing_aufbau.py` (gemeinsame Teilfunktionen), `trip_report_scheduler.py` (Versand nutzt sie), `notification_service.py` (`has_gap` über `trip_has_gap`), `preview_service.py` (`allow_test_fallback`); CREATE `tests/tdd/test_3144_sms_vorschau_paritaet.py`; vier bestehende Tests auf Zielzustand.
- **Scope/Risk:** 4 Quelldateien, +112/−51. Mittel: Versandweg wird auf geteilte Bausteine umgestellt (gleiches Verhalten erwartet), Vorschau holt zusätzlich Warnungen und Nachtwetter.
- **Main seit Cloud-Basis 804cd6df5:** einzig #3091 `_ab_jetzt_beschneiden` (nur `on_demand` + morning, nach `trip_wetter_laden`); berührt die #3144-Teilfunktionen nicht, Squash automatisch konfliktfrei. Vorschau bildet den Zeitplan-Versand ab, nicht den Befehls-Abruf; kein Paritätsbruch durch #3091.
- **Technical Approach:** Squash übernehmen, RED gegen main neu belegen, GREEN, Adversary + Mutations-Gegenprobe auf Merge-Stand, neuer PR ersetzt #3604.
- **Open Questions:** keine (Spec PO-freigegeben 2026-11-30).
