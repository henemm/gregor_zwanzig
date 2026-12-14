# Context: fix-3856-macos-volllauf (#3856)

## Request Summary
Ein lokaler Offline-Volllauf auf dem iMac (macOS) soll das Phase-6b-Gate (`qa_gate.py --run`, Befehl aus
`openspec.yaml` `qa_gate.test_command`) ohne getipptes `override` bestehen. Heute 26 rot (25 umgebungsabhängig
+ 1 Zeit-Flake), auch auf unverändertem main. Linux-CI bleibt unverändert Pflicht.

## Datenbasis
macOS-Volllauf aus #3854, Commit 5797fcf8d (`docs/artifacts/fix-3854-health-token/test-run-output.txt`,
26 failed / 30508 passed, iMac). Gegenprobe Linux (Server, dieser Worktree auf d370ccf5c, lokale Offline-Form
mit `--loopback-own-ports`): von den neun betroffenen Dateien ist nur
`test_core_mail_egress_deny.py::test_ac6…` auch hier rot.

## Ursachen je Gruppe (Belege)
| Gruppe | Test(s) | Ursache | Stelle |
|---|---|---|---|
| A sudo | `tests/tdd/test_prod_selftest_1708c_dead_trips_guard.py` (3) | echter `sudo -n find`; iMac ohne NOPASSWD → SKIPPED statt PASS/FAIL | `.claude/hooks/prod_selftest.py:983-994` |
| B GNU date | `tests/tdd/test_gestern_zone_hilfe.py::test_ac3…` (5) | `date --date=@ts` nur GNU; BSD: `date -r ts` | Testdatei Z. 22-29 |
| B bash 3.2 | `tests/test_ci_prod_gate.py` (5), `tests/test_e2e_nachweis_transport.py` (3) | `"${scope_args[@]}"` bei leerem Array + `set -u` → „unbound variable“ in macOS-bash 3.2 | `scripts/ci_prod_gate.sh:49-54` |
| C /proc | `tests/tdd/test_prod_send_release.py::test_f005_open_locked_rechecks_inode…` | `/proc/self/fd` existiert nur unter Linux | Testdatei Z. 476-484 |
| C AF_UNIX | `tests/tdd/test_loopback_port_guard_offline_lauf.py::test_fixloop8_unix_socket…` | macOS: Socket-Pfad > 104 Byte im `/private/var/folders`-tmp; Abstract Namespace (`\0…`) nur Linux | Testdatei Z. 552-622 |
| D Symlink | `tests/tdd/test_telegram_origin_guard.py::test_checkout_root…` | `/home` → `/System/Volumes/Data/home`; `checkout_root` nutzt `resolve()` | `src/app/origin_guard.py:30-32`, Test Z. 214-221 |
| E Checkout-Stand | `tests/tdd/test_staging_gate.py` (4, `--write-verdict` ohne `--scope`) | Scope aus HEAD~1..HEAD des ECHTEN Checkouts; berührt der letzte Commit das Frontend → Browser-Gate verlangt Zugangsdaten → Exit 1. Nicht macOS-, sondern Stand-abhängig | `.claude/hooks/staging_gate.py:134-230, 617-627` |
| F Loopback-Wächter | `tests/tdd/test_core_mail_egress_deny.py::test_ac6…` | lokale Offline-Form hat `--loopback-own-ports` (CI nicht): `SocketConnectBlockedError` ist kein `OSError` → Test rot, auch lokal Linux | Testdatei Z. 179-187, `tests/_loopback_port_guard.py:101,135` |
| G Zeit-Flake | `tests/tdd/test_radar_parallel_fetch.py::test_ac12…` | Wandzeit 2,29 s statt < 1,8 s unter Last (iMac-Load ~17), einzeln grün | Testdatei Z. 1318-1338 |

## Gate-Mechanik
- `qa_gate.py` wertet die pytest-Summary aus: `failed>0` → rot; `skipped` ist erlaubt, solange `passed>0`
  (`qa_gate.py:239-262`). → `skipif` mit Begründung ist für das Gate wirksam.
- Lokaler Befehl ≠ CI-Befehl: lokal `--loopback-own-ports`, CI `$TDD_EXCLUDES` (`.github/workflows/ci.yml:72-80`).
- Plugin-Bug: `config_loader` liest im Worktree evtl. `openspec.yaml` des Haupt-Checkouts (henemm/agent-os-openspec#885, offen) — nicht Teil dieses Tickets.
- Ein Volllauf per `ssh imac '…pytest…'` ist durch `broad_test_run_gate.py:127` (verschachtelte Shell) gesperrt;
  der macOS-Nachweis muss in einer Sitzung auf dem iMac laufen.

## Ähnliche Lösungen im Repo
- `tests/tdd/test_loopback_port_guard_offline_lauf.py:612` nutzt bereits `@pytest.mark.skipif(not hasattr(socket, "AF_UNIX"), reason=…)`.

## Risiken
- `scripts/ci_prod_gate.sh` ist das Prod-Gate in der CI: Änderung nur an der Array-Expansion, Verhalten auf Linux identisch.
- `skipif` darf auf Linux-CI nie greifen (sonst stille Lücke); Bedingungen müssen auf Linux-CI falsch sein (GitHub-Runner: NOPASSWD-sudo, /proc, GNU date).
- Gruppe E/F/G sind keine macOS-Themen; E und F machen auch lokale Linux-Läufe stand- bzw. formabhängig rot.

## Analysis

### Typ
Bug (Testsuite, umgebungs- und formabhängig rot). Keine Nutzerwirkung, kein App-Code in `src/`.

### Ansatz je Gruppe (Variante 1: Tests/Skript reparieren)
| Gruppe | Maßnahme | Linux-Verhalten |
|---|---|---|
| A sudo | `skipif(sys.platform == "darwin" and sudo -n true scheitert)`; Test prüft weiter den echten Prod-Pfad | unverändert, Skip greift nie |
| B1 GNU date | Plattformweiche im Test: Linux `date --date=@ts`, Darwin `date -r ts` (bleibt unabhängiger Prozess mit `TZ=`) | unverändert |
| B2 bash 3.2 | `scripts/ci_prod_gate.sh`: `${scope_args[@]+"${scope_args[@]}"}` (eine Zeile, bash 4/5 identisch); löst 8 Tests | identisch |
| C1 /proc | `skipif(not os.path.isdir("/proc/self/fd"))` | unverändert |
| C2 AF_UNIX | Pfad-Test: kurzer Socket-Pfad (`tempfile.mkdtemp(dir="/tmp")`); Abstract-Namespace-Test: `skipif(not linux)`; äußere Zusicherung `"2 passed"` plattformabhängig (Darwin `1 passed, 1 skipped`) | `2 passed` wie bisher |
| D Symlink | Erwartung als `Path(...).resolve()` vergleichen; `# gz-main-path`-Marker erhalten; Produktcode unverändert | identisch |
| E Checkout-Stand | `--write-verdict`-Tests geben `--scope backend` explizit mit (Scope-Ableitung ist nicht Testgegenstand; vorher prüfen, ob eigene Tests die Auto-Ableitung abdecken) | entkoppelt vom echten HEAD |
| F Loopback-Wächter | `test_ac6` fängt zusätzlich `SocketConnectBlockedError` (Import aus `pytest_socket`, in CI- und lokaler Form vorhanden); Zusicherung „kein EgressBlockedError" bleibt | lokal Linux jetzt grün |
| G Zeit-Flake | Verzögerung 0,5 s → 1,0 s, Schwelle 0,6 bleibt (Fixkosten fallen relativ weniger ins Gewicht) | ~+0,5 s Laufzeit |

### Varianten
| Variante | Testdateien | Prod-Dateien | Zeilen | Linux-CI-Risiko | Ergebnis macOS |
|---|---|---|---|---|---|
| 1 Alle Gruppen reparieren (gewählt) | 9 | 1 Shellskript | 40–70 | niedrig | 0 rot, wenige skipped |
| 2 Nur echte Defekte reparieren, Rest skipif | 9 | 1 | 30–50 | niedrig, mehr Skips | 0 rot, mehr skipped |
| 3 Gate gegen main-Basislinie (Plugin) | 0 | 0 (Plugin) | Plugin | Gate aufgeweicht („nicht schlechter als main") | formal grün, Tests bleiben kaputt |

Variante 3 verworfen: verschiebt das Problem, braucht Basislinie je Plattform/Stand, kollidiert mit offenem henemm/agent-os-openspec#885. Kippen würde die Entscheidung, wenn der iMac-Lauf nach der Reparatur immer wieder neue plattformgebundene Rote zeigt (dann Basislinien-Gate als Folge-Ticket im Plugin).

### Risiken
- Kein skipif darf auf Linux-CI greifen: Bedingungen an `darwin` bzw. fehlendes `/proc` binden; im PR die `skipped`-Zahl des CI-Laufs gegen main vergleichen (Soll: gleich).
- `scripts/ci_prod_gate.sh` ist das Prod-Gate: nur die Array-Expansion ändert sich.
- macOS-Nachweis nur in einer Sitzung auf dem iMac (ssh-Volllauf gesperrt). Weitere bisher maskierte macOS-Rote möglich → dann Folge-Issue, nicht Scope-Ausweitung.

### Reihenfolge
1. F, G, E, D (Linux lokal belegbar) → 2. B2 Skript → 3. A, B1, C1, C2 (Plattformweichen, Linux: 0 neue Skips) → 4. Volllauf auf dem iMac (eigene Sitzung), Ausgabe unter `docs/artifacts/fix-3856-macos-volllauf/`, Phase 6b ohne override.

### Scope
9 Testdateien + 1 Shellskript, kein `src/`-Code. Ein Ticket, kein Epic.
