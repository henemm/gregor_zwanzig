# Adversary Dialog — fix-3939-telegram-nacht-fixture
Spec: docs/specs/bugfix/telegram_live_fixture_ortstag.md
Datum: 2026-12-26 04:04

## Checkliste
- [x] **Input:** optionaler UTC-Zeitpunkt `jetzt` (Default: aktuelle Zeit). — Beleg: Code reference: tests/tdd/_telegram_live_fixture.py:214
- [x] **Output:** Trip mit Etappen für Ortstag heute und morgen; Wetterablage deckt dieselben Tage ab; `active_trip_for` findet den Trip am Ortstag. — Beleg: Code reference: tests/tdd/_telegram_live_fixture.py:214
- [x] **Side effects:** keine; Produktcode, Nutzer-Oberfläche und Prozess-TZ bleiben unverändert. — Beleg: Code reference: tests/tdd/_telegram_live_fixture.py:214
- [x] **AC-1:** Given der gestellte Zeitpunkt 01:30 UTC (Prozesstag liegt einen Tag hinter dem Ortstag in Europe/Paris) / When die Fixture einen aktiven Trip anlegt (ohne Netz, `data_dir=tmp_path`) / Then enthält der Trip Etappen für den Ortstag heute und morgen und gilt am Ortstag als aktiv. — Beleg: Code reference: tests/tdd/_telegram_live_fixture.py:214
- [x] **AC-2:** Given der gestellte Zeitpunkt liegt zur Tagesmitte (z. B. 12:00 UTC, Prozess- und Ortstag identisch) / When dieselbe Fixture denselben Trip anlegt / Then entstehen unverändert Etappen für heute und morgen (kein Rückschritt). — Beleg: Code reference: tests/tdd/_telegram_live_fixture.py:214
- [x] **AC-3:** Given der Quelltext der Fixture nach dem Fix / When Trip-Tage und der Zieltag der Wetterablage bestimmt werden (Zieltag-Bestimmung als netzfreier Helfer, z. B. `_snapshot_zieltag(trip, jetzt)`) / Then stammen alle Tage aus dem Ortstag-Helfer und nirgends aus dem Prozesstag (`date.today()`). — Beleg: Code reference: tests/tdd/_telegram_live_fixture.py:214
- [ ] **AC-4 (nachgelagert):** Given der Staging-Lauf `staging_telegram_live.py` zwischen 00:00 und 03:30 UTC / When alle sieben Telegram-Befehle abgefragt werden / Then liefern alle sinnvolle Inhalte, auch `timeline_morgen`, ohne "noch keine Wetterdaten". — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** Tests: test_telegram_live_fixture_ortstag.py 8 passed; test_ac1_fixture (live-Marker, netzfrei) 1 passed. Code reference: tests/tdd/_telegram_live_fixture.py:214 (_ortstag, tz_for_coords statt date.today), :679 (_snapshot_zieltag nutzt _ortstag), :282/:404/:779 (ensure/active_trip_for/build nutzen _ortstag), tests/tdd/test_issue_686_telegram_functional_live.py:133-137 (Wächter nutzt _ortstag). required-files meldet keine Pflichtdateien. Mutation _ortstag->date.today(): rot. Mutation _snapshot_zieltag->date.today(): rot. Mutationen an ensure (:282), active_trip_for (:404), build (:779) einzeln auf date.today(): gruen (F001, LOW: Fenster start-1..end+2 toleriert 1 Tag Versatz, Heute/Morgen bleiben abgedeckt, Wirkung aequivalent). AC-4 nachgelagert, offen. Kein Produktcode geaendert.
**Implementierer:** n/a

### Runde 2
**Adversary:**
**Implementierer:**

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict

VERDICT: VERIFIED
AC-4 nachgelagert (Staging-Nachtfenster), offen, nicht als erfuellt gewertet. F001 LOW (Mutationen am Etappenfenster einzeln ungefangen).

Confirmation AC-1..AC-3:
  Code reference: tests/tdd/_telegram_live_fixture.py:214
Finding F001 (LOW, edge_case):
  Code reference: tests/tdd/_telegram_live_fixture.py:779

## Geprüfte Dateien

- sha256:e3c3cea8dad49511f5ba064d65798786b8eed43c8bf5e241a2e45a35eeccbcdd  tests/tdd/_telegram_live_fixture.py

## Prüfbasis

- base: b762275ee965a97bf5794c2f875c69a92d536166
- blob:0ee3c3366d0ed45887e762b0eb0380196a8cc2e7  tests/tdd/_telegram_live_fixture.py
- fp:72463f152838aeebd46326663297757e3c815ef9c96f1536324cb716cdc694af  tests/tdd/_telegram_live_fixture.py
