# Adversary Dialog — fix-2889-alarm-test-user-id
Spec: docs/specs/fast/fix-2889-alarm-test-user-id.md
Datum: 2026-12-01

## Checkliste
- AC-1: PROVEN (live grün, Mutation 1 und 2 rot)
- AC-2: PROVEN (live grün, Mutation 3 rot)
- AC-3: PROVEN (live grün)
- AC-4: PROVEN (5 passed, 5 deselected)
- Invarianten: PROVEN (kein "default" im Alarm-Helfer, pyproject timeout=30 unverändert, Zusicherungen unverändert, kein Produktionscode geändert)

## Dialog

### Runde 1
**Adversary:** Live-Lauf `-m live -o addopts=""` der call_counter-Datei: 3 passed in 224,72 s (live-call-counter.txt). Geosphere-Datei live: 4 passed in 231,58 s inkl. test_ac3_existing_six_tests_still_green (live-geosphere.txt). Standardlauf beider Dateien: 5 passed, 5 deselected (standard.txt). `git diff --stat -- src api internal pyproject.toml` leer: kein Produktionscode, Timeout 30 s unverändert (pyproject.toml:72). Diff enthält keine geänderte assert-Zeile.
**Implementierer:** Keine Gegenrede nötig, Belege liegen vor.

### Runde 2
**Adversary:** Mutationen per String-Ersetzung, Sicherung im Scratchpad, danach shasum -c OK und git diff --stat identisch.
M1: `svc._user_id = ...` entfernt, Alarm-Test rot mit `AttributeError: 'TripAlertService' object has no attribute '_user_id'` (mutation1-no-user-id.txt). Fängt die Ursache.
M2: timeout-Marker am Alarm-Test entfernt, rot mit `Timeout (>30.0s)` (mutation2-no-timeout-marker.txt).
M3: timeout(600) am Subprozess-Test entfernt, rot mit `Timeout (>30.0s)` nach 30,16 s (mutation3-geosphere-no-timeout.txt).
Rest-Risiken (kein Finding): (a) beide Live-Läufe liefen parallel, beide grün; (b) 180 s hat bei gemessenen ~75 s je Test ca. 2,4-fache Reserve, bei kaltem Netz knapper aber nicht Spec-widrig; (c) `svc._user_id = "default"` in `_make_scheduler` (Zeile 95) ist unverändert und nicht der Alarm-Helfer.
**Implementierer:** Bestätigt.

## Herkunft der Vorbedingungen

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`). Reine Test-Reparatur, keine Produktions-Schreibstellen betroffen.

## Verdict
**VERIFIED**

Confirmation:
  AC: AC-1
  Code reference: tests/tdd/test_bug_338_openmeteo_call_counter.py:105
  Evidence: `_user_id` wird gesetzt (Kennung "nutzer_call_counter"); Marker Zeile 193; Live grün, M1 und M2 rot.
  Status: CONFIRMED

Confirmation:
  AC: AC-2
  Code reference: tests/tdd/test_issue_338_go_geosphere_counter.py:112
  Evidence: timeout(600) am Subprozess-Test; live grün, M3 rot.
  Status: CONFIRMED

Confirmation:
  AC: AC-3
  Code reference: tests/tdd/test_bug_338_openmeteo_call_counter.py:128
  Evidence: Marker an test_ac1 (128) und test_ac3 (339); live grün.
  Status: CONFIRMED

Confirmation:
  AC: AC-4
  Code reference: tests/tdd/test_bug_338_openmeteo_call_counter.py:30
  Evidence: Standardlauf 5 passed, 5 deselected, 0 failed.
  Status: CONFIRMED

## Geprüfte Dateien

- sha256:7fdecf1a00cca20c3d37fb11ace8cb94a1950fbd9388b567cd3655e02b87b199  tests/tdd/test_bug_338_openmeteo_call_counter.py
- sha256:60c9a5fd12b39601cde6a9647b251318825cd7b7abf4ae063ae64e3eee4575e7  tests/tdd/test_issue_338_go_geosphere_counter.py

## Prüfbasis

- base: c1dd425be4eadf16fd94d091387fe713be47dcc2
- blob:0cb7f315f4913208fa4cd86f23e93a44a0aae066  tests/tdd/test_bug_338_openmeteo_call_counter.py
- blob:20021b7816e786dc2aa565d3b0bac1317261a1b0  tests/tdd/test_issue_338_go_geosphere_counter.py

## Geprüfte Dateien

- sha256:7fdecf1a00cca20c3d37fb11ace8cb94a1950fbd9388b567cd3655e02b87b199  tests/tdd/test_bug_338_openmeteo_call_counter.py
- sha256:60c9a5fd12b39601cde6a9647b251318825cd7b7abf4ae063ae64e3eee4575e7  tests/tdd/test_issue_338_go_geosphere_counter.py

## Prüfbasis

- base: c1dd425be4eadf16fd94d091387fe713be47dcc2
- blob:0cb7f315f4913208fa4cd86f23e93a44a0aae066  tests/tdd/test_bug_338_openmeteo_call_counter.py
- blob:20021b7816e786dc2aa565d3b0bac1317261a1b0  tests/tdd/test_issue_338_go_geosphere_counter.py
