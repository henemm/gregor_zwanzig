---
entity_id: macos_test_zeitgrenzen
type: bugfix
created: 2026-12-14
updated: 2026-12-14
status: implemented
workflow: fix-3862-imac-zeitgrenzen
supersedes: []
version: "1.0"
tags: [tests, macos, zeitgrenzen, infrastruktur]
---

# macOS-Testlauf: Zeitgrenzen und Warteschlange (#3862)

## Approval

- [ ] Approved

## Purpose

Der lokale Offline-Volllauf auf dem iMac (macOS, unter hoher Last) soll ohne Rote durchlaufen, damit iMac-Sitzungen am Phase-6b-Gate kein `override` brauchen. Dazu wird der Test-HTTP-Server gegen Verbindungsabbrueche unter macOS gehaertet und die pytest-Zeitgrenzen werden nur auf macOS vergroessert; Linux und CI behalten ihre Pruefschaerfe. Folgearbeit aus #3856, Bezug: `docs/specs/modules/macos_offline_volllauf.md`.

## Source

- **File:** `tests/helpers/plattform_timeout.py` (neu), `tests/conftest.py`, `tests/tdd/test_dwd_thunder_parallel_fetch.py`
- **Identifier:** `skaliere_timeout`, `pytest_collection_modifyitems`, `_Server.request_queue_size`

> **Schicht-Hinweis:** Reine Testinfrastruktur (`tests/`). App-Code (`api/`, `src/`, `internal/`, `frontend/`) bleibt unveraendert, 0 Zeilen. Kein Trip/Compare-Pendant, keine Nutzerdaten, kein Briefing- oder Alarm-Inhalt, daher keine Kanal- oder Mandantenfrage.

## Estimated Scope

- **LoC:** ca. 60 inkl. Tests (App-Code 0)
- **Files:** 3 Dateien plus Testdateien
- **Effort:** low

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `pytest-timeout` | plugin | liefert globalen Wert (`timeout = 30`, `pyproject.toml:72`) und `@pytest.mark.timeout(N, method=...)` |
| `tests/test_befehl_antwortzeit.py::test_ac6_vorwaermen` | test | importiert `_dwd_server`; Schwelle 0,75 bleibt unveraendert |
| `socketserver.TCPServer.request_queue_size` | stdlib | Listen-Backlog, Default 5 |
| `.claude/hooks/briefing_mail_validator.py`, `tests/helpers/validator_server.py` | Validator | interne Grenzen bleiben unveraendert |
| #3856 / `macos_offline_volllauf` | Spec | Vorarbeit, iMac-Volllauf-Regeln |

## Implementation Details

Analyse und Messungen: `docs/context/fix-3862-imac-zeitgrenzen.md` (Entscheidung Variante A).

**K2 (Wanduhr, belegt):** `_Server(ThreadingHTTPServer)` in `tests/tdd/test_dwd_thunder_parallel_fetch.py` erhaelt `request_queue_size = 128`. Der Default 5 ist kleiner als die ca. 10 gleichzeitigen Connects des Vorwaermens; macOS antwortet bei vollem Backlog mit RST (`ConnectError [Errno 54]`), Linux verwirft das SYN still. Messung iMac: vorher RST in 6/8 Laeufen, danach 0 RST, 8/8 gruen.

**K1 (Chromium-Timeouts, gedaempft):** reine Funktion `skaliere_timeout(sekunden, plattform)` in `tests/helpers/plattform_timeout.py`. Bei `plattform == "darwin"` Faktor 3, sonst unveraendert; `0` und `None` (kein Timeout) bleiben unveraendert. `tests/conftest.py` setzt nur auf darwin in `pytest_collection_modifyitems` je Item einen vorangestellten `timeout`-Marker mit skaliertem Wert (aus eigenem Marker, sonst `config.getini("timeout")`; `method=` wird durchgereicht). Kein Nachbau des Plugin-Timers. Auf Linux/CI tut der Hook nichts.

**Verworfen:** B (weitere Server ohne roten Beleg), C (Chromium je Worker wiederverwenden: Ursache nur plausibel, Isolationsrisiko #305), D (Gate nur bei geringer Last: umgeht statt zu reparieren). C wuerde vorzuziehen, sobald K1 auf dem iMac reproduzierbar mit Chromium-Start als Engpass ist.

## Expected Behavior

- **Input:** Testlauf auf Linux/CI bzw. auf macOS (`sys.platform == "darwin"`).
- **Output:** Linux/CI: alle Zeitgrenzen exakt wie bisher (30 s global, Marker-Werte unveraendert). macOS: Grenzen verdreifacht (90 s global, Marker-Wert x3).
- **Side effects:** Ein echter Haenger wird auf macOS erst nach 90 statt 30 s erkannt. Der Test-HTTP-Server nimmt bis zu 128 wartende Verbindungen an.

## Acceptance Criteria

- **AC-1:** Given die Funktion `skaliere_timeout` / When sie mit der Plattform `linux` und einem Wert von 30 Sekunden aufgerufen wird / Then liefert sie unveraendert 30 (Faktor 1), sodass Linux und CI ihre Pruefschaerfe behalten.
  - Test: Unit-Test ruft `skaliere_timeout(30, "linux")` und `skaliere_timeout(120, "linux")` auf und prueft den unveraenderten Rueckgabewert.

- **AC-2:** Given die Funktion `skaliere_timeout` / When sie mit der Plattform `darwin` und einem Wert von 30 Sekunden aufgerufen wird / Then liefert sie 90, und ein Marker-Wert von 120 Sekunden wird zu 360.
  - Test: Unit-Test prueft `skaliere_timeout(30, "darwin") == 90` und `skaliere_timeout(120, "darwin") == 360`.

- **AC-3:** Given ein Timeout von 0 oder kein Timeout (None), also Zeitgrenze ausgeschaltet / When `skaliere_timeout` auf darwin aufgerufen wird / Then bleibt der Wert 0 beziehungsweise None und es entsteht keine kuenstliche Grenze.
  - Test: Unit-Test prueft `skaliere_timeout(0, "darwin") == 0` und `skaliere_timeout(None, "darwin") is None`.

- **AC-4:** Given ein Testlauf auf macOS mit globalem `timeout = 30` und einem Test mit eigenem `@pytest.mark.timeout(120, method="thread")` / When die Tests eingesammelt werden / Then gilt fuer den globalen Fall 90 Sekunden und fuer den Marker-Test 360 Sekunden, und `method="thread"` bleibt erhalten.
  - Test: Der Collection-Hook wird mit simulierter Plattform darwin auf Beispiel-Items angewendet; geprueft werden der wirksame Marker je Item (Wert und `method`).

- **AC-5:** Given ein Testlauf auf Linux (oder CI) / When die Tests eingesammelt werden / Then bleiben alle Items ohne zusaetzlichen oder geaenderten `timeout`-Marker, also 30 Sekunden global und Marker-Werte unveraendert.
  - Test: Der Collection-Hook wird mit Plattform linux auf Beispiel-Items angewendet; die Marker-Liste jedes Items ist identisch zum Ausgangszustand.

- **AC-6:** Given der Test-HTTP-Server `_Server` ohne laufendes `serve_forever` / When 12 nicht-blockierende Verbindungen gleichzeitig aufgebaut werden / Then sind alle 12 binnen 1 Sekunde etabliert (Backlog 128 statt 5), ohne Verbindungsabbruch.
  - Test: Verhaltenstest oeffnet 12 Non-Blocking-Connects gegen `_Server` und prueft, dass alle binnen 1 s etabliert sind; mit dem alten Backlog 5 ist er rot, auch auf Linux (TDD RED).

- **AC-7:** Given der Antwortzeit-Test `test_ac6_vorwaermen` / When er nach der Aenderung laeuft / Then bleibt die Schwelle unveraendert bei 0,75 (Gesamtzeit unter 0,75 mal serielle Zeit) und der Test ist gruen.
  - Test: `tests/test_befehl_antwortzeit.py::test_ac6_vorwaermen` laeuft ohne Aenderung an Schwelle und Testlogik; Pruefung der Konstante 0,75 im Test per Review und Lauf.

- **AC-8 (nachgelagert):** Given der lokale Offline-Volllauf auf dem iMac unter hoher Last / When er nach der Aenderung ausgefuehrt wird / Then endet er ohne Rote in den beiden bekannten Klassen (Chromium-Timeouts, Vorwaermen-Zeitverhaeltnis), und der Beleg wird im Issue festgehalten.
  - Test: iMac-Volllauf (`nice -n 10 uv run pytest -n 2 --dist loadgroup ... --loopback-own-ports`) durch den dafuer vorgesehenen Weg; Ergebnis mit Load-Angabe im Issue. Tritt eine neue macOS-Rote auf, wird dazu ein Folge-Issue angelegt.

## Scope

- **In Scope:** `request_queue_size = 128` in `_Server` (`tests/tdd/test_dwd_thunder_parallel_fetch.py`); neue reine Funktion `skaliere_timeout` (`tests/helpers/plattform_timeout.py`); darwin-Zweig in `pytest_collection_modifyitems` (`tests/conftest.py`); zugehoerige Tests.
- **Out of Scope:** App-Code (`api/`, `src/`, `internal/`, `frontend/`); `pyproject.toml` (globaler Wert 30 bleibt); Validator-interne Grenzen; die uebrigen Testserver; Chromium-Wiederverwendung (Variante C); Last-Pruefung im Gate (Variante D).

## Test Plan

- **TDD RED:** neue Testdatei `tests/tdd/test_3862_macos_zeitgrenzen.py`: AC-1 bis AC-3 (reine Funktion, schlaegt ohne Modul fehl), AC-4/AC-5 (Collection-Hook mit simulierter Plattform per `pytester` bzw. Aufruf mit Beispiel-Items, keine Mocks), AC-6 (12 Non-Blocking-Connects gegen `_Server` ohne `serve_forever`, rot mit Backlog 5 auch auf Linux).
- **Regression:** `tests/test_befehl_antwortzeit.py` und `tests/tdd/test_dwd_thunder_parallel_fetch.py` gezielt gruen (AC-7).
- **Abschluss:** iMac-Volllauf unter Last ueber den vorgesehenen Weg im iMac-Worktree (AC-8), Ergebnis mit Load-Angabe im Issue.
- **Mutations-Gegenprobe:** Faktor 3 → 1, darwin-Bedingung invertiert, `method` verworfen, Backlog 128 → 5: jede Verfaelschung muss einen Test rot machen.

## Definition of Done

- Alle AC-1 bis AC-7 durch automatisierte Tests gruen, Kern-Schicht 100 % gruen, CI (6 Checks) gruen.
- Linux/CI-Verhalten nachweislich unveraendert (AC-5).
- Adversary-Verdict VERIFIED inkl. Mutations-Gegenprobe.
- iMac-Volllauf-Beleg (AC-8) im Issue #3862; neue macOS-Rote als Folge-Issue einsortiert.

## Known Limitations

- K1 ist gedaempft, nicht bewiesen behoben: die Ursache (zeitlich begrenztes Fenster, vermutlich Speicherdruck auf dem geteilten iMac) ist nur plausibel, nicht belegt. Ein sauberer Nachweis ist nur durch den iMac-Volllauf unter Last (AC-8) moeglich.
- Ein echter Haenger wird auf macOS erst nach 90 s statt 30 s erkannt.
- Moegliche Chromium-Kaskade (abgebrochener Lauf laesst Chromium-/Fork-Kind bis 181 s zurueck, `tests/helpers/validator_server.py:107`) ist plausibel, aber nicht belegt.
- Validator-interne Grenzen (`briefing_mail_validator.py`, Launch 30 s, goto 10 s) bleiben unveraendert, da sie auch im Staging-E2E wirken.
- Variante C (Chromium je Worker wiederverwenden) ist verworfen; sie wird vorzuziehen, falls K1 reproduzierbar mit Chromium-Start als Engpass wird.
- Der Backlog 128 wirkt nur im Server aus `test_dwd_thunder_parallel_fetch.py`; weitere der rund 114 Testserver haben keinen roten Beleg und bleiben unveraendert.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Reine Testinfrastruktur ohne Entscheidungsflaeche (Kanaele, Provider, Datenmodell, Auth, Editor, Deploy-Strategie); keine fruehere Entscheidung wird abgeloest. Die Abwaegung der Varianten A bis D steht im Analyse-Dokument.

## Changelog

- 2026-12-14: Initial spec created (Issue #3862, Variante A)
- 2026-12-14: AC-8 als nachgelagert markiert (nur auf dem iMac nach Merge belegbar, Inhalt unveraendert)
