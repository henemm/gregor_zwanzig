# Context: fix-3862-imac-zeitgrenzen (#3862)

## Request Summary
Der lokale Offline-Volllauf (`nice -n 10 uv run pytest -n 2 --dist loadgroup … --loopback-own-ports`) auf dem
iMac (macOS, M4, 10 Kerne, 16 GB) soll auch unter hoher Last ohne Rote durchlaufen, damit iMac-Sitzungen am
Phase-6b-Gate kein `override` brauchen. Linux und CI behalten ihre Prüfschärfe. Folge aus #3856 (Volllauf
14.12.2026 08:35 CET auf e4c7a9026: 27 failed / 30546 passed, Load 14–73).

## Die 27 Roten in zwei Klassen
| Klasse | Tests | Symptom |
|---|---|---|
| K1 Chromium-Tests (26) | `test_einstellung_gleich_mail_validatoren.py` (17), `test_briefing_validator_soll_je_bericht.py` (3), `test_2799_s7a2_ampel_aktivierung.py::test_ac10…` (2), `test_3047_r8py_luecken.py::test_t4…`, `test_einstellung_gleich_mail_soll_placements.py::test_ac12…`, `test_briefing_mail_inhalt.py::TestAC1MobileFirstVisible…`, `test_xdist_worker_sicherheit.py::test_ac8…` (innerer Lauf `test_bug305_mobile_email.py`) | `Timeout (>30.0s)` (pytest-timeout, globale Grenze `pyproject.toml:72`). Alle starten Chromium: Mail-Validator `briefing_mail_validator.py:540-571` (Launch + 2 Viewports + close je Lauf, über Fork-Server `tests/helpers/validator_server.py`) bzw. direkt Playwright; 3 Stacks hängen in `browser.close()` |
| K2 Wanduhr (1) | `tests/test_befehl_antwortzeit.py::test_ac6_vorwaermen…` (Z. 428-464) | `Gesamtzeit 4,11 s nicht < 0,75 × 5,03 s`; Log: `Retrying … _thunder_request in 2.0 seconds … ConnectError [Errno 54] Connection reset by peer` |

## Messungen (Ursache: Last oder echte Langsamkeit?)
| Ort / Last | Ergebnis |
|---|---|
| Server (Linux), Load ~1, seriell | Chromium-Tests 1,5–3,2 s je Test (langsamster 3,15 s) |
| iMac, Load ~30, seriell | langsamster 7,6 s |
| iMac, Load 130–160, seriell (3 Dateien) | langsamster 3,5 s |
| iMac, Load 120–140, `-n 2 --dist loadgroup`, 6 betroffene Dateien (260 Tests) | 260 passed, langsamster 11,4 s, kein Timeout (Serie `serie3862.sh`, Lauf 1; Läufe 2/3 siehe Artefakt) |
| #3856-Nachlauf, Load 15–55, 9 Dateien | 373 passed, nur K2 rot |

**Befund K1:** keine echte Langsamkeit (iMac ohne Druck so schnell wie der Server) und kein deterministischer
Hänger (dieselben Tests grün in jedem Nachlauf). Die Überschreitungen sind ein **zeitlich begrenztes Fenster**
(26 aufeinanderfolgende Tests derselben loadgroup-Dateien, ≈ 26 × 30 s / 2 Worker ≈ 7 min), in dem jeder
Chromium-Start/-Stopp > 30 s brauchte. Reine CPU-Last erklärt das nicht (Load 130 → max. 11 s). Plausibel:
Speicherdruck auf dem geteilten iMac (16 GB, 6,6 GB Swap belegt, 12 Mio. Pageouts, iOS-Simulator-UI-Tests
anderer Sitzungen) → Chromium-Binärdateien werden ausgelagert/nachgeladen. Unified Log ist ohne Rechte nicht
lesbar, das Fenster lässt sich nachträglich nicht weiter belegen.

**Befund K2 (Root Cause belegt):** der lokale Test-HTTP-Server `_Server(ThreadingHTTPServer)`
(`tests/tdd/test_dwd_thunder_parallel_fetch.py:129`) hat die Standard-Warteschlange `request_queue_size = 5`
(`socketserver.TCPServer`). Das Vorwärmen öffnet mehr gleichzeitige Verbindungen; nimmt der Server-Thread
unter Last nicht schnell genug an, antwortet **macOS mit RST** (Linux verwirft das SYN still und wiederholt) →
`ConnectError [Errno 54]` → tenacity wartet 2,0 s → Gesamtzeit-Verhältnis kippt.
Nachweis auf dem iMac (Load 90–120, je 8 Läufe von `test_ac6`):
- unverändert: RST in 6/8 Läufen, 2/8 rot (4,11 s / 5,19 s; 4,13 s / 5,24 s)
- nur `request_queue_size = 128` ergänzt: 0 RST, 8/8 grün.
Recherche: Errno 54 unter macOS als Listen-Backlog-Symptom bekannt (Racket-Liste 2008, ybrikman 2014,
CPython bpo-43943).

## Betroffene Stellen
- `pyproject.toml:68-72` globale Grenze `timeout = 30` (#1210: Sicherheitsnetz gegen Hänger; Ausnahmen per
  `@pytest.mark.timeout(N)`, 48 Dateien nutzen das).
- pytest-timeout bietet den Hook `pytest_timeout_set_timer(item, settings)` (firstresult) → plattformabhängige
  Skalierung ohne Änderung an `pyproject.toml` möglich (`tests/conftest.py`).
- 114 Testdateien nutzen `HTTPServer`/`ThreadingHTTPServer`; keine setzt `request_queue_size`.
- Gate: `broad_test_run_gate.py` sperrt `ssh imac '… pytest …'`; Messreihen laufen als benannte Skripte im
  eigenen iMac-Worktree `~/Developer/gregor_zwanzig/.claude/worktrees/3862-imac-messung` (origin/main e97accc98).

## Ähnliche Lösungen
- #3856 Gruppe G (`test_radar_parallel_fetch.py::test_ac12`): Verzögerung erhöht, Schwelle unverändert.
- CPython-Testsuite skaliert Zeitgrenzen je Host (`support.SHORT_TIMEOUT`/`LOOPBACK_TIMEOUT` aus `--timeout`).

## Risiken
- Zeitgrenzen-Skalierung darf auf Linux/CI nie greifen (Bedingung `sys.platform == "darwin"`).
- Ein echter Hänger würde auf dem iMac später (nicht gar nicht) erkannt.
- Backlog-Änderung wirkt auf alle Testserver; auf Linux verhaltensneutral (kein Verwerfen mehr bei > 5
  gleichzeitigen Verbindungen, eher schneller).

## Analysis

### Type
Bug (Test-Infrastruktur, nur macOS-Volllauf). App-Code: 0 Zeilen.

### Bug-Intake (gegen Code geprüft)
- K2 bestätigt: `_Server` (`tests/tdd/test_dwd_thunder_parallel_fetch.py:129`) ohne `request_queue_size`
  (Default 5); `tests/test_befehl_antwortzeit.py:143` importiert `_dwd_server`. Vorwärmen = 2 Fenster
  (`src/providers/dwd.py:168`) × Pool 5 (`dwd.py:165`) ≈ 10 gleichzeitige Connects > Backlog 5. Die serielle
  Referenz (max_parallel=1) bekommt keinen RST, nur die parallele Seite zahlt +2 s Retry → Verhältnis kippt.
- Timeouts: `pyproject.toml:72` `timeout = 30` (Signal-Methode); `tests/conftest.py` hat weder
  `pytest_timeout_set_timer` noch einen darwin-Sonderweg; 48 Dateien mit `@pytest.mark.timeout(N)`.
- Validator-interne Grenzen (`.claude/hooks/briefing_mail_validator.py:541/556`: launch Default 30 s,
  goto 10 s) haben im Volllauf **nicht** ausgelöst: alle 26 Roten sind pytest-timeout, 3 Stacks in
  `browser.close()` (ohne eigene Grenze). Bleiben unverändert (wirken auch im Staging-E2E).
- Mögliche Kaskade (abgebrochener Lauf lässt Chromium-/Fork-Kind bis 181 s zurück,
  `tests/helpers/validator_server.py:107`): plausibel, nicht belegt → Known Limitation.

### Varianten (Plan/Sonnet)
| | Dateien | LoC | K2 | K1 | Risiko Linux/CI | Nachweis |
|---|---|---|---|---|---|---|
| **A** Backlog 128 in `_Server` + darwin-Faktor 3 auf alle pytest-Timeouts (global + Marker) | 3 | ≈60 inkl. Tests | gelöst (8/8 statt 2/8 grün) | gedämpft | ≈0 (nur darwin) | K2 deterministisch rot; K1 nur Plattformlogik |
| B wie A + Backlog in 2 weiteren Servern | 5 | +2 | + Vorsorge | wie A | ≈0 | weitere ohne roten Beleg |
| C Chromium je Worker wiederverwenden | 3–5 | 80–150 | – | strukturell | mittel (Isolation #305) | ohne reproduzierbares K1 nicht beweisbar |
| D Gate: Volllauf nur bei geringer Last | 1–2 | 30–60 | – | umgangen | keins | Ziel „ohne override" verfehlt |

### Entscheidung (Tech Lead): Variante A
- **K2:** `request_queue_size = 128` in `_Server`. Roter Test verhaltensbasiert: `_Server` ohne
  `serve_forever`, 12 nicht-blockierende Connects, alle müssen binnen 1 s etabliert sein (Backlog 5 → rot,
  auch auf Linux).
- **K1:** reine Funktion `skaliere_timeout(sekunden, plattform)` in `tests/helpers/` (darwin ×3, sonst
  unverändert); `tests/conftest.py` setzt auf darwin in `pytest_collection_modifyitems` je Item einen
  vorangestellten `timeout`-Marker mit skaliertem Wert (aus eigenem Marker oder `config.getini("timeout")`,
  `method=` durchreichen). Kein Nachbau des Plugin-Timers.
- Verworfen: B (kein roter Beleg), C (Ursache nur plausibel, Isolationsrisiko), D (repariert nichts).
  Alternative, die kippen würde: wäre K1 auf dem iMac reproduzierbar mit Chromium-Start als Engpass, wäre C
  vorzuziehen.
- Ehrliche Grenze: K1 ist gedämpft, nicht bewiesen behoben. Abschlussbeleg = iMac-Volllauf unter Last.

### Betroffene Dateien
- MODIFY `tests/tdd/test_dwd_thunder_parallel_fetch.py` (1 Zeile)
- MODIFY `tests/conftest.py` (≈15 Zeilen)
- CREATE `tests/helpers/plattform_timeout.py` (≈10 Zeilen) + Tests

### Risiko
Niedrig: nur Testinfrastruktur, Linux/CI unverändert; ein echter Hänger wird auf macOS nach 90 statt 30 s erkannt.
