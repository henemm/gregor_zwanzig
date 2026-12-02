---
created: 2026-12-01
issue: 2889
status: draft
---
# Mini-Spec: fix-2889-alarm-test-user-id

Issue #2889 (Nebenbefund aus #2883), schließt #3655 mit ein. Reine Test-Reparatur, kein Produktionscode.

## Ursache (belegt)
- `tests/tdd/test_bug_338_openmeteo_call_counter.py::_make_alert_service` baut den
  `TripAlertService` per `__new__` und umgeht damit `__init__`.
- Seit #2387 liest `_segment_fetcher` (`src/services/trip_alert.py:3103`) `self._user_id`
  für den Budget-Topf je Nutzer → `AttributeError` im Live-Lauf (`-o addopts=""`),
  nachgestellt am 2026-12-01.
- Die Geschwister-Tests (`tests/unit/test_forecast_cache_sharing.py:504`,
  `tests/unit/test_alert_data_freshness.py:163`) setzen `_user_id` bereits von Hand.

## Was ändert sich
- `_make_alert_service()` setzt nach `__new__` eine echte Test-Nutzerkennung
  (`"nutzer_call_counter"`, nicht `"default"`) mit Kommentar nach dem Muster der Geschwister-Tests.
- Die drei Live-Tests der Datei (`test_ac1_fetch_forecast_appends_one_jsonl_line`,
  `test_ac2_alarm_path_sets_source_alarm`, `test_ac3_unwritable_log_target_is_swallowed`) erhalten
  `@pytest.mark.timeout(180)`; der Subprozess-Test
  `tests/tdd/test_issue_338_go_geosphere_counter.py::test_ac3_existing_six_tests_still_green`
  erhält `@pytest.mark.timeout(600)`, je mit Begründungskommentar (#3655).
  Grund (gemessen 2026-12-01): ein echter `fetch_forecast` lädt bei leerem Cache die
  DWD-Gewitter-Raster (ICON-D2-GRIB, je Stunde ~9 Felder) und dauert ~75 s; die Anreicherung ist
  bewusst ohne Schalter (#1448). Der globale 30-s-Wächter (pyproject, #1210) sieht für bekannte
  Langläufer genau diese deklarierte Ausnahme per Marker vor. Mit 300 s liefen alle 6 Tests der
  Datei grün (173,9 s gesamt).

## Was darf sich nicht ändern
- Kein Produktionscode; der globale Timeout (30 s) in pyproject bleibt unverändert.
- Keine Fallback-Kennung `"default"` für den Alarm-Dienst (Mandantentrennung).
- Testinhalte/Zusicherungen der Live-Tests bleiben unverändert.

## Acceptance Criteria
**AC-1:** Given der Live-Lauf mit `-o addopts=""`, When `test_ac2_alarm_path_sets_source_alarm` läuft, Then bricht er weder mit `AttributeError` zu `_user_id` noch per Zeitüberschreitung ab und weist einen Abruf mit Herkunft `alarm` nach.
**AC-2:** Given der Live-Lauf, When `tests/tdd/test_issue_338_go_geosphere_counter.py::test_ac3_existing_six_tests_still_green` läuft, Then ist er grün (alle 6 Tests der Datei bestehen im Subprozess).
**AC-3:** Given der Live-Lauf, When `test_ac1_fetch_forecast_appends_one_jsonl_line` und `test_ac3_unwritable_log_target_is_swallowed` laufen, Then sind sie grün statt per 30-s-Wächter abgebrochen.
**AC-4:** Given der Standardlauf (live abgewählt), When beide Dateien laufen, Then bleibt das Ergebnis grün.

## Manuelle Test-Schritte
1. (automatisiert) Beide Dateien mit `-o addopts=""` ausführen → grün.
2. (automatisiert) Beide Dateien im Standardlauf ausführen → grün.

## Inline-Test (wird während Implementierung geschrieben)
- [ ] Der bestehende Live-Test ist der Nachweis (vorher rot, nachher grün).
