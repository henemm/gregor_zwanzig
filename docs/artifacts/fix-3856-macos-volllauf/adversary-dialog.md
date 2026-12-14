# Adversary Dialog — fix-3856-macos-volllauf
Spec: docs/specs/modules/macos_offline_volllauf.md
Datum: 2026-12-13 22:43

## Checkliste
- [ ] **Input:** Offline-Volllauf (`qa_gate.py --run`) auf dem iMac bzw. lokaler Offline-Form auf Linux mit `--loopback-own-ports`; Linux-CI mit `$TDD_EXCLUDES`.
- [ ] **Output:** 0 failed; auf macOS höchstens begründete skips (Gruppen A, C1, C2-Abstract-Socket); Linux-CI mit derselben skipped-Zahl wie main.
- [ ] **Side effects:** Keine. Kein App-Code, keine neuen Abhängigkeiten, keine Berechtigungen, keine AppStorage-/Datenschlüssel. Einzige Prod-nahe Datei ist `scripts/ci_prod_gate.sh` (nur Array-Expansion).
- [ ] **AC-1:** Given der iMac ohne passwortloses sudo / When die drei Tests aus `test_prod_selftest_1708c_dead_trips_guard.py` laufen / Then sind sie auf macOS mit Begründung übersprungen statt rot, und auf Linux (sudo mit NOPASSWD) werden sie unverändert ausgeführt und bestehen
- [ ] **AC-2:** Given macOS mit BSD-`date` / When `test_gestern_zone_hilfe.py::test_ac3…` (5 Tests) einen Zeitstempel in einer Fremdzone formatiert / Then läuft der Test auf Darwin mit `date -r` und auf Linux weiter mit `date --date=@`, und alle 5 bestehen auf beiden Plattformen
- [ ] **AC-3:** Given ein leeres `scope_args`-Array unter bash 3.2 mit `set -u` / When `scripts/ci_prod_gate.sh` ohne Scope-Angabe aufgerufen wird / Then bricht es nicht mit "unbound variable" ab, und unter bash 4/5 auf Linux ist Ablauf und Exit-Code identisch zu vorher
- [ ] **AC-4:** Given eine Plattform ohne `/proc/self/fd` (macOS) / When `test_f005_open_locked_rechecks_inode…` läuft / Then wird der Test mit Begründung übersprungen, und auf Linux wird er ausgeführt und besteht
- [ ] **AC-5:** Given macOS mit Socket-Pfadlimit von 104 Byte und ohne Abstract-Namespace / When `test_fixloop8_unix_socket…` läuft / Then besteht der Pfad-Test mit kurzem Socket-Pfad unter `/tmp`, der Abstract-Namespace-Test wird auf macOS übersprungen, und auf Linux laufen weiterhin beide Tests mit "2 passed"
- [ ] **AC-6:** Given `/home` ist auf macOS ein Symlink nach `/System/Volumes/Data/home` / When `test_checkout_root…` in `test_telegram_origin_guard.py` den Checkout-Pfad vergleicht / Then vergleicht der Test gegen den aufgelösten Pfad und besteht auf macOS wie auf Linux, ohne dass `src/app/origin_guard.py` geändert wird
- [ ] **AC-7:** Given ein echter Checkout, dessen letzter Commit das Frontend berührt / When die vier `--write-verdict`-Tests in `test_staging_gate.py` laufen / Then sind sie unabhängig vom HEAD des Checkouts grün, weil sie `--scope backend` explizit setzen, und die Scope-Ableitung bleibt durch die bestehenden Scope-Tests (`test_scope_detection_returns_valid_string`, `test_staging_gate_scope_basis.py` u. a.) abgedeckt
- [ ] **AC-8:** Given die lokale Offline-Form mit `--loopback-own-ports` / When `test_core_mail_egress_deny.py::test_ac6…` einen blockierten Verbindungsversuch auslöst / Then fängt der Test auch `SocketConnectBlockedError` ab und besteht, ohne die Zusicherung "kein EgressBlockedError" zu lockern
- [ ] **AC-9:** Given ein iMac unter hoher Last (Load ca. 17) / When `test_radar_parallel_fetch.py::test_ac12…` die Parallelität über die Wandzeit prüft / Then besteht der Test mit 1,0 s Verzögerung gegen die unveränderte Schwelle 0,6 und bleibt dabei ein Nachweis, dass parallel statt seriell abgerufen wird
- [ ] **AC-10:** Given die Änderung an den Tests und `scripts/ci_prod_gate.sh` / When die Linux-CI (alle 6 Checks) läuft / Then sind alle Checks grün und die Zahl der skipped Tests ist gleich der des aktuellen main, weil keine Plattformbedingung auf Linux greift
- [ ] **AC-11:** Given der Linux-Server mit lokaler Offline-Form (`--loopback-own-ports`) / When die neun betroffenen Testdateien gemeinsam laufen / Then ist das Ergebnis 0 failed
- [ ] **AC-12:** Given eine Sitzung auf dem iMac mit dem Stand dieses Branches / When der Volllauf über `qa_gate.py --run` (Befehl aus `openspec.yaml` `qa_gate.test_command`) ausgeführt wird / Then endet er mit 0 failed, Phase 6b besteht ohne getipptes `override`, und die Ausgabe liegt unter `docs/artifacts/fix-3856-macos-volllauf/`

## Dialog

### Runde 1
**Adversary:**
**Implementierer:**

### Runde 2
**Adversary:**
**Implementierer:**

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict

---
## Adversary-Ergebnis (Linux, Runde 1 + 2)
Testlauf: 180 passed, 0 failed, 0 skipped (10 Dateien, Offline-Form --loopback-own-ports). Artefakt: adversary-test-run-linux.txt

Runde 1 (Pruefung): AC-1..AC-11 gegen Diff; src/api/internal unveraendert (git diff leer); skipif-Bedingungen auf Linux falsch (0 skipped).
Runde 2 (Mutationen, alle per Sicherungskopie zurueckgenommen, git diff --stat identisch 9 Dateien/+66/-14):
- skipif erzwungen wahr (A: 3, C1: 1, C2-Abstract: 1): skipped steigt 0 -> 4 (+1 Abstract) , aeussere C2-Zusicherung "2 passed" wird rot -> Bedingung zaehlt. CONFIRMED
- G: DEFAULT_WORKERS=1 (seriell) -> test_ac12 rot. CONFIRMED
- F: _LOCALHOST_HOSTS leer -> test_ac6 rot. CONFIRMED
- D: Tiefe +1 -> rot (CONFIRMED); .resolve() im Produktcode entfernt -> gruen auf Linux (Symlink-Fall nur auf macOS beobachtbar, kein Defekt).
- E: write_verdict-Scope hart "frontend-only" -> alle 30 gruen: F-E1 (MEDIUM/LOW): das explizite --scope backend wird auf Linux von keinem Test bewacht (hier ist Browser-Gate-Nachweis erbringbar); Wirkung nur auf Rechner ohne Zugangsdaten (iMac) beobachtbar -> AC-12.
- B2: bash 5.2: leeres Array, [--scope backend] und Argumente mit Leerzeichen expandieren einzeln, set -euo pipefail ok; bash-3.2-Verhalten auf Linux nicht pruefbar -> AC-12.
AC-12: nicht belegbar hier (iMac-Sitzung) -> offen.

---
## Runde 2 (F-E1 nachgebessert)
Testlauf: 181 passed, 0 failed, 0 skipped (10 Dateien) -> docs/artifacts/fix-3856-macos-volllauf/adversary-test-run-linux-runde2.txt
Wiederherstellung: git diff nach allen Mutationen byte-identisch zum Stand vor Runde 2; `git diff .claude/` leer; src/api/internal ohne Aenderung.

Confirmation:
  AC: AC-7 / F-E1 (1) Mutation wirkt
  Code reference: tests/tdd/test_staging_gate.py:482
  Evidence: Mutation `.claude/hooks/staging_gate.py:617` -> `scope = "frontend-only"` macht test_scope_backend_override_umgeht_browser_gate_bei_frontend_head rot (`assert 1 == 0`, Zeile ~527). Vorher blieben alle 30 gruen. Datei wiederhergestellt.
  Status: CONFIRMED

Confirmation:
  AC: AC-7 (2) Gegenprobe rot aus dem richtigen Grund
  Code reference: tests/tdd/test_staging_gate.py:512
  Evidence: Eigener Probelauf des Aufbaus: Exit 1, stderr "Zugangsdaten fuer den Browserlauf fehlen ... Gate blockt" und "Scope 'frontend-only' beruehrt das Frontend ... Browserlauf ... nicht bestanden (Issue #1558). Verdict verweigert." Also Browser-Gate/Scope-Verweigerung, kein fehlendes Modul (Gate-Module werden bei :493-495 mitkopiert).
  Status: CONFIRMED

Confirmation:
  AC: AC-7 (3) Determinismus mit echten Zugangsdaten
  Code reference: tests/tdd/test_staging_gate.py:503-509
  Evidence: Leere Env-Werte gewinnen gegen setdefault (.claude/hooks/design_fidelity_diff.py:168); GZ_STAGING_ENV_PATH zeigt ins Leere (.claude/hooks/e2e_frontend_browser_gate.py:107-111); relative .env/validator.env liegen im Test-Repo (cwd). Lauf mit gesetzten GZ_VALIDATOR_*/GZ_AUTH_*/GZ_VALIDATION_URL (Staging) im Aussenprozess: Test bleibt gruen.
  Status: CONFIRMED

Confirmation:
  AC: AC-3, AC-10, AC-11 (4) Regression
  Code reference: scripts/ci_prod_gate.sh:54
  Evidence: 181 passed, 0 skipped; Skip-Bedingungen in Runde 1 mutiert und als wirksam belegt.
  Status: CONFIRMED

Offen, iMac-Nachweis folgt (laut Spec Known Limitations): AC-12 und die macOS-Anteile von AC-3 (bash 3.2), AC-1/2/4/5/6.

## Verdict
VERIFIED (Linux-Teil vollstaendig belegt; AC-12 offen, iMac-Nachweis folgt)

## Geprüfte Dateien

- sha256:5bae456d4a46129d510be8d333af2d8315a43c7c9df4ac1541c84c79e22c0dd4  scripts/ci_prod_gate.sh
- sha256:c8996f52e07fc98c306e8d6b76dcd0e54adc90965285a4733afb6865a6ba9699  tests/tdd/test_staging_gate.py

## Prüfbasis

- base: d370ccf5c38dd4462dcff7892572599050111592
- blob:09bd4a138bc8e0070e57d35ad3693504432d076f  scripts/ci_prod_gate.sh
- blob:dc83fa56262b34197da5e1f2deb1a676ddfead84  tests/tdd/test_staging_gate.py
- fp:454d472b7652a74575b53ac1e462b20c005e59e421adca163787fd17da693d36  scripts/ci_prod_gate.sh
- fp:6558a86f4541cd3c472d736a2e470ffc4d2b387d4c58aaadd49586d6d238697c  tests/tdd/test_staging_gate.py

## Geprüfte Dateien

- sha256:5bae456d4a46129d510be8d333af2d8315a43c7c9df4ac1541c84c79e22c0dd4  scripts/ci_prod_gate.sh
- sha256:c8996f52e07fc98c306e8d6b76dcd0e54adc90965285a4733afb6865a6ba9699  tests/tdd/test_staging_gate.py

## Prüfbasis

- base: d370ccf5c38dd4462dcff7892572599050111592
- blob:09bd4a138bc8e0070e57d35ad3693504432d076f  scripts/ci_prod_gate.sh
- blob:dc83fa56262b34197da5e1f2deb1a676ddfead84  tests/tdd/test_staging_gate.py
- fp:454d472b7652a74575b53ac1e462b20c005e59e421adca163787fd17da693d36  scripts/ci_prod_gate.sh
- fp:6558a86f4541cd3c472d736a2e470ffc4d2b387d4c58aaadd49586d6d238697c  tests/tdd/test_staging_gate.py
