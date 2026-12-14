# Adversary Dialog — fix-3856-macos-volllauf
Spec: docs/specs/modules/macos_offline_volllauf.md
Datum: 2026-12-13 22:43

## Checkliste
- [x] **Input:** Offline-Volllauf (`qa_gate.py --run`) auf dem iMac bzw. lokaler Offline-Form auf Linux mit `--loopback-own-ports`; Linux-CI mit `$TDD_EXCLUDES`.
  Code reference: scripts/ci_prod_gate.sh:54
  Beleg: Linux-Offline-Form (--loopback-own-ports) fuer die 10 Dateien: 181 passed; macOS-Lauf siehe AC-12 (offen).
- [x] **Output:** 0 failed; auf macOS höchstens begründete skips (Gruppen A, C1, C2-Abstract-Socket); Linux-CI mit derselben skipped-Zahl wie main.
  Code reference: tests/tdd/test_prod_selftest_1708c_dead_trips_guard.py:50
  Beleg: Linux: 181 passed, 0 failed, 0 skipped; Skip-Bedingungen (A, C1, C2-Abstract) nur auf darwin/ohne /proc wahr, erzwungen wahr steigt skipped. macOS-Skips: iMac-Nachweis folgt.
- [x] **Side effects:** Keine. Kein App-Code, keine neuen Abhängigkeiten, keine Berechtigungen, keine AppStorage-/Datenschlüssel. Einzige Prod-nahe Datei ist `scripts/ci_prod_gate.sh` (nur Array-Expansion).
  Code reference: scripts/ci_prod_gate.sh:54
  Beleg: git diff unter src/, api/, internal/ leer; einzige Prod-nahe Aenderung ist die Array-Expansion.
- [x] **AC-1:** Given der iMac ohne passwortloses sudo / When die drei Tests aus `test_prod_selftest_1708c_dead_trips_guard.py` laufen / Then sind sie auf macOS mit Begründung übersprungen statt rot, und auf Linux (sudo mit NOPASSWD) werden sie unverändert ausgeführt und bestehen
  Code reference: tests/tdd/test_prod_selftest_1708c_dead_trips_guard.py:50
  Beleg: skipif nur darwin und ohne NOPASSWD-sudo; Linux: 3 passed, 0 skipped. macOS-Teil: iMac-Nachweis folgt.
- [x] **AC-2:** Given macOS mit BSD-`date` / When `test_gestern_zone_hilfe.py::test_ac3…` (5 Tests) einen Zeitstempel in einer Fremdzone formatiert / Then läuft der Test auf Darwin mit `date -r` und auf Linux weiter mit `date --date=@`, und alle 5 bestehen auf beiden Plattformen
  Code reference: tests/tdd/test_gestern_zone_hilfe.py:27
  Beleg: darwin: date -r, sonst date --date=@; Linux: 5 Tests gruen. macOS-Teil: iMac-Nachweis folgt.
- [x] **AC-3:** Given ein leeres `scope_args`-Array unter bash 3.2 mit `set -u` / When `scripts/ci_prod_gate.sh` ohne Scope-Angabe aufgerufen wird / Then bricht es nicht mit "unbound variable" ab, und unter bash 4/5 auf Linux ist Ablauf und Exit-Code identisch zu vorher
  Code reference: scripts/ci_prod_gate.sh:54
  Beleg: bash 5.2 set -euo pipefail: leeres Array expandiert zu nichts, (--scope backend) und ("--x y" z) je Argument einzeln; 8 Skript-Tests gruen. bash-3.2-Teil: iMac-Nachweis folgt.
- [x] **AC-4:** Given eine Plattform ohne `/proc/self/fd` (macOS) / When `test_f005_open_locked_rechecks_inode…` läuft / Then wird der Test mit Begründung übersprungen, und auf Linux wird er ausgeführt und besteht
  Code reference: tests/tdd/test_prod_send_release.py:455
  Beleg: skipif(not isdir('/proc/self/fd')); Linux: Test laeuft und besteht, erzwungen wahr -> skipped. macOS-Teil: iMac.
- [x] **AC-5:** Given macOS mit Socket-Pfadlimit von 104 Byte und ohne Abstract-Namespace / When `test_fixloop8_unix_socket…` läuft / Then besteht der Pfad-Test mit kurzem Socket-Pfad unter `/tmp`, der Abstract-Namespace-Test wird auf macOS übersprungen, und auf Linux laufen weiterhin beide Tests mit "2 passed"
  Code reference: tests/tdd/test_loopback_port_guard_offline_lauf.py:636
  Beleg: Kurzer /tmp-Pfad (:594), Abstract-Skip, Linux erwartet '2 passed'; erzwungener Skip macht die aeussere Zusicherung rot (Mutation). macOS-Teil: iMac.
- [x] **AC-6:** Given `/home` ist auf macOS ein Symlink nach `/System/Volumes/Data/home` / When `test_checkout_root…` in `test_telegram_origin_guard.py` den Checkout-Pfad vergleicht / Then vergleicht der Test gegen den aufgelösten Pfad und besteht auf macOS wie auf Linux, ohne dass `src/app/origin_guard.py` geändert wird
  Code reference: tests/tdd/test_telegram_origin_guard.py:218
  Beleg: Vergleich gegen .resolve(); src/app/origin_guard.py unveraendert; Tiefen-Mutation rot. Symlink-Fall nur auf macOS: iMac.
- [x] **AC-7:** Given ein echter Checkout, dessen letzter Commit das Frontend berührt / When die vier `--write-verdict`-Tests in `test_staging_gate.py` laufen / Then sind sie unabhängig vom HEAD des Checkouts grün, weil sie `--scope backend` explizit setzen, und die Scope-Ableitung bleibt durch die bestehenden Scope-Tests (`test_scope_detection_returns_valid_string`, `test_staging_gate_scope_basis.py` u. a.) abgedeckt
  Code reference: tests/tdd/test_staging_gate.py:482
  Beleg: --scope backend in 4 Tests (:404,:428,:475,:891); neuer Test TestWriteVerdictScopeOverrideEntkoppelt faellt mit Mutation staging_gate.py:617 rot (Runde 2), Gegenprobe scheitert am Browser-Gate.
- [x] **AC-8:** Given die lokale Offline-Form mit `--loopback-own-ports` / When `test_core_mail_egress_deny.py::test_ac6…` einen blockierten Verbindungsversuch auslöst / Then fängt der Test auch `SocketConnectBlockedError` ab und besteht, ohne die Zusicherung "kein EgressBlockedError" zu lockern
  Code reference: tests/tdd/test_core_mail_egress_deny.py:187
  Beleg: faengt SocketConnectBlockedError; Zusicherung EgressBlockedError bleibt; Mutation _LOCALHOST_HOSTS leer -> rot.
- [x] **AC-9:** Given ein iMac unter hoher Last (Load ca. 17) / When `test_radar_parallel_fetch.py::test_ac12…` die Parallelität über die Wandzeit prüft / Then besteht der Test mit 1,0 s Verzögerung gegen die unveränderte Schwelle 0,6 und bleibt dabei ein Nachweis, dass parallel statt seriell abgerufen wird
  Code reference: tests/tdd/test_radar_parallel_fetch.py:1325
  Beleg: 1,0 s, Schwelle 0,6 unveraendert; Mutation DEFAULT_WORKERS=1 (seriell) -> rot.
- [x] **AC-10:** Given die Änderung an den Tests und `scripts/ci_prod_gate.sh` / When die Linux-CI (alle 6 Checks) läuft / Then sind alle Checks grün und die Zahl der skipped Tests ist gleich der des aktuellen main, weil keine Plattformbedingung auf Linux greift
  Code reference: scripts/ci_prod_gate.sh:54
  Beleg: PR #3861 Run 49230860396, alle 6 Checks success; Job test: 30132 passed, 81 skipped. main (Basis 56841080e, Run 49226081022): 30133 passed, 79 skipped; weitere main-Laeufe 81 und 79 skipped -> main streut selbst zwischen 79 und 81, 81 liegt in der Spanne (selbst nachgezaehlt via gh api Job-Logs). Die Differenz von 2 laesst sich nicht Tests zuordnen (Job-Log listet keine SKIPPED-Zeilen); lokal Linux: 0 skipped ueber alle geaenderten Dateien, keine Plattformbedingung greift auf Linux (Mutation erzwungen-wahr hob skipped). Bewertung: 'gleich main' im Rahmen der main-Streuung belegt, nicht bitgenau.
- [x] **AC-11:** Given der Linux-Server mit lokaler Offline-Form (`--loopback-own-ports`) / When die neun betroffenen Testdateien gemeinsam laufen / Then ist das Ergebnis 0 failed
  Code reference: tests/tdd/test_staging_gate.py:482
  Beleg: 10 Dateien gemeinsam in Offline-Form: 181 passed, 0 failed (docs/artifacts/fix-3856-macos-volllauf/adversary-test-run-linux-runde2.txt).
- [x] **AC-12:** Given eine Sitzung auf dem iMac mit dem Stand dieses Branches / When der Volllauf über `qa_gate.py --run` (Befehl aus `openspec.yaml` `qa_gate.test_command`) ausgeführt wird / Then endet er mit 0 failed, Phase 6b besteht ohne getipptes `override`, und die Ausgabe liegt unter `docs/artifacts/fix-3856-macos-volllauf/`
  Code reference: docs/artifacts/fix-3856-macos-volllauf/test-run-output-imac.txt:1
  Vermerk (TEILWEISE ERFUELLT): Ziel der Gruppen A-G erreicht (26 -> 0), woertliches '0 failed' wegen Last-Timeouts NICHT erreicht, Folge-Issue #3862. Selbst geprueft: iMac-Volllauf (Darwin, Commit e4c7a9026) 27 failed, 30546 passed, 54 skipped; alle 27 Rote 'Timeout (>30.0s)' bei Load 14-73; Schnittmenge mit den 26 RED-Tests aus test-red-output.txt ist leer. Gezielter Nachlauf der 9 Dateien (imac-nachlauf-timeouts.txt): 1 failed, 373 passed; rot nur test_befehl_antwortzeit.py::test_ac6_vorwaermen (Wanduhr-Schwelle 4,11 s vs 0,75*5,03 s bei Load 55), eine nicht geaenderte Datei. Phase 6b ohne override: nicht belegt.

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

## Verdict: AMBIGUOUS
Begruendung: Linux-Teil und AC-10 belegt; AC-12 woertlich verfehlt (iMac-Volllauf 27 failed, alle Last-Timeouts, keiner der 26 RED-Tests mehr rot; Nachlauf der 9 Dateien 1 failed, Wanduhr-Flake bei Load 55). Ziel der Gruppen A-G erreicht, 0 failed nicht; Folge-Issue #3862. Kein Fehler der Implementierung, aber Spec-Wortlaut nicht erfuellt: Entscheidung beim Orchestrator (override-ambiguous).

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

## Geprüfte Dateien

- sha256:5bae456d4a46129d510be8d333af2d8315a43c7c9df4ac1541c84c79e22c0dd4  scripts/ci_prod_gate.sh
- sha256:c8996f52e07fc98c306e8d6b76dcd0e54adc90965285a4733afb6865a6ba9699  tests/tdd/test_staging_gate.py

## Prüfbasis

- base: 56841080e7180a7b9fb81b32a0455eb3e4dcff21
- blob:09bd4a138bc8e0070e57d35ad3693504432d076f  scripts/ci_prod_gate.sh
- blob:dc83fa56262b34197da5e1f2deb1a676ddfead84  tests/tdd/test_staging_gate.py
- fp:454d472b7652a74575b53ac1e462b20c005e59e421adca163787fd17da693d36  scripts/ci_prod_gate.sh
- fp:6558a86f4541cd3c472d736a2e470ffc4d2b387d4c58aaadd49586d6d238697c  tests/tdd/test_staging_gate.py

---
## Runde 2 (Nachtrag: rebase auf origin/main, Commits b1a99b6f0 und e4c7a9026)

Confirmation:
  AC: Umgebungsleck-Fix (e4c7a9026)
  Code reference: tests/tdd/test_frontend_browser_gate.py:82
  Evidence: hostile-Fixture sichert os.environ (`vorher = dict(os.environ)`) und stellt es nach dem Test wieder her. Lauf `test_frontend_browser_gate.py` dann `test_issue_1014_live_optin.py`, `-p no:randomly`, ohne -n: 26 passed. Mutation (Teardown-Block entfernt, nur `yield`): test_issue_1014_live_optin.py::test_with_optin_gate_returns_true_and_sources_env rot mit RuntimeError "Vorgesetzter Wert aktiv: GZ_TELEGRAM_CHAT_ID" (tests/tdd/_telegram_live_fixture.py:174). Datei wiederhergestellt (git diff HEAD tests/ leer). Fix wirkt dort, wo der Leck gemessen wird.
  Status: CONFIRMED

Confirmation:
  AC: Regeltest #3663 kennt Projekt 2935 (b1a99b6f0)
  Code reference: tests/unit/test_3663_staging_config_zusammen.py:169
  Evidence: nur Test-Erwartung (SPEC_JE_PROJEKT :35, actionTimeout/screenshot-Schranke fuer 2935 wie 1393); kein App-Code; 8 passed. Kein Bezug zu AC-1..12, Linux-neutral.
  Status: CONFIRMED

Offen: AC-10 (CI-Job test PR #3861 lief noch), AC-12 (iMac-Volllauf).

## Geprüfte Dateien

- sha256:5bae456d4a46129d510be8d333af2d8315a43c7c9df4ac1541c84c79e22c0dd4  scripts/ci_prod_gate.sh
- sha256:d3618092626737e9f6126686b372e0065733a25aafc74f8c47a41017abd01766  tests/tdd/test_core_mail_egress_deny.py
- sha256:f9bae0600abddbf7efa769c4ea4be70c2c5ecdd35f33b0f5521f286ee68cdbde  tests/tdd/test_frontend_browser_gate.py
- sha256:5ed80855d9a1f387020d33b1d61912de7926ae000d60f646001fa938dba7d2a6  tests/tdd/test_gestern_zone_hilfe.py
- sha256:554eba368e804354ebb6a8085337da89169ac9ea7cf01924c91e9e8848808b22  tests/tdd/test_loopback_port_guard_offline_lauf.py
- sha256:40ab25cfd7a82a3a515847bcfe9e95fe3fe93a93fe3233366279c065ea21f306  tests/tdd/test_prod_selftest_1708c_dead_trips_guard.py
- sha256:bc41cb73142c58d155655e1c31cd1ba62a4acd7abc1ef9bda6d29647709f1296  tests/tdd/test_prod_send_release.py
- sha256:908cef2f3812405e06841227ee37358e4157d62643b26dc44938bf5e32f2b78d  tests/tdd/test_radar_parallel_fetch.py
- sha256:c8996f52e07fc98c306e8d6b76dcd0e54adc90965285a4733afb6865a6ba9699  tests/tdd/test_staging_gate.py
- sha256:9cc5261b51321e21a01f9561bfe31c90f0616fe24b009a4e8c3283c3ddf25b95  tests/tdd/test_telegram_origin_guard.py
- sha256:df12017097dabb1139bd32a1bc0941cf9a4ccecfa3f7ea1ffa543836c8e1efe7  tests/unit/test_3663_staging_config_zusammen.py

## Prüfbasis

- base: 56841080e7180a7b9fb81b32a0455eb3e4dcff21
- blob:09bd4a138bc8e0070e57d35ad3693504432d076f  scripts/ci_prod_gate.sh
- blob:66584f03a83f3fd0b578506a748ffc6e41dfe0fd  tests/tdd/test_core_mail_egress_deny.py
- blob:c5406aea228b9b3797e50ef2eb58ab56b0938b53  tests/tdd/test_frontend_browser_gate.py
- blob:19af6057908a33a926f1371f82e6cdc63906b541  tests/tdd/test_gestern_zone_hilfe.py
- blob:5e50b170f592550b6ee5f4cc31d21878b856307e  tests/tdd/test_loopback_port_guard_offline_lauf.py
- blob:2dd924cd35c32b840823efdf8d64831046d1cdf1  tests/tdd/test_prod_selftest_1708c_dead_trips_guard.py
- blob:fafd3185cfc774badf36024293dff3ad13e734d9  tests/tdd/test_prod_send_release.py
- blob:b41e6ec6cbc766814d65882f5062d34f664f368d  tests/tdd/test_radar_parallel_fetch.py
- blob:dc83fa56262b34197da5e1f2deb1a676ddfead84  tests/tdd/test_staging_gate.py
- blob:d764d85c61a607031a3abf2925926138203eb3c2  tests/tdd/test_telegram_origin_guard.py
- blob:e8abdb572e3bee1ef1a86572769c1f6163d93b2e  tests/unit/test_3663_staging_config_zusammen.py
- fp:454d472b7652a74575b53ac1e462b20c005e59e421adca163787fd17da693d36  scripts/ci_prod_gate.sh
- fp:3b5188a6f442df45c9ad6759c0401cd360ff8dd795e8598686f153cdd91b61c9  tests/tdd/test_core_mail_egress_deny.py
- fp:b17c48d3595706e61a6de2ce627f93828c30fdeb07b263cc0b2c1bc6a026a39e  tests/tdd/test_frontend_browser_gate.py
- fp:fd5299666f227f4bc5ee6d5fc698319d3e9e5735ad9c8476aee705c2a38a5c02  tests/tdd/test_gestern_zone_hilfe.py
- fp:b680fa1377a13f353003ac959f642e5825b66eb24c365d71a8b21c54c472b3bc  tests/tdd/test_loopback_port_guard_offline_lauf.py
- fp:b6092cfc84679baf2669b4b101adbbe005d341c3a2538d46e5eb45071a219f76  tests/tdd/test_prod_selftest_1708c_dead_trips_guard.py
- fp:0c76c74b3e56623c2027f308cc5d058e9188306fe1ad26a22378d8e0718ae90a  tests/tdd/test_prod_send_release.py
- fp:ac3885e8e0e9ff6f2872952dc83e7a3e8bb490e0ede77b2d98e45424526a49f7  tests/tdd/test_radar_parallel_fetch.py
- fp:6558a86f4541cd3c472d736a2e470ffc4d2b387d4c58aaadd49586d6d238697c  tests/tdd/test_staging_gate.py
- fp:5c103a97bb7c7787815dedc8bee51d4d43ed964cd98afaa2c878bef91cf314fc  tests/tdd/test_telegram_origin_guard.py
- fp:561a0ebb9783f51ae56a8b5d3a9d33fbc11181347070dec3e7d2e36347a6855b  tests/unit/test_3663_staging_config_zusammen.py

## Geprüfte Dateien

- sha256:b32d4beda49eaf2415268969208ba902f8a5444774e32db67bfeef40d5bb5710  docs/artifacts/fix-3856-macos-volllauf/test-run-output-imac.txt
- sha256:5bae456d4a46129d510be8d333af2d8315a43c7c9df4ac1541c84c79e22c0dd4  scripts/ci_prod_gate.sh
- sha256:d3618092626737e9f6126686b372e0065733a25aafc74f8c47a41017abd01766  tests/tdd/test_core_mail_egress_deny.py
- sha256:f9bae0600abddbf7efa769c4ea4be70c2c5ecdd35f33b0f5521f286ee68cdbde  tests/tdd/test_frontend_browser_gate.py
- sha256:5ed80855d9a1f387020d33b1d61912de7926ae000d60f646001fa938dba7d2a6  tests/tdd/test_gestern_zone_hilfe.py
- sha256:554eba368e804354ebb6a8085337da89169ac9ea7cf01924c91e9e8848808b22  tests/tdd/test_loopback_port_guard_offline_lauf.py
- sha256:40ab25cfd7a82a3a515847bcfe9e95fe3fe93a93fe3233366279c065ea21f306  tests/tdd/test_prod_selftest_1708c_dead_trips_guard.py
- sha256:bc41cb73142c58d155655e1c31cd1ba62a4acd7abc1ef9bda6d29647709f1296  tests/tdd/test_prod_send_release.py
- sha256:908cef2f3812405e06841227ee37358e4157d62643b26dc44938bf5e32f2b78d  tests/tdd/test_radar_parallel_fetch.py
- sha256:c8996f52e07fc98c306e8d6b76dcd0e54adc90965285a4733afb6865a6ba9699  tests/tdd/test_staging_gate.py
- sha256:9cc5261b51321e21a01f9561bfe31c90f0616fe24b009a4e8c3283c3ddf25b95  tests/tdd/test_telegram_origin_guard.py
- sha256:df12017097dabb1139bd32a1bc0941cf9a4ccecfa3f7ea1ffa543836c8e1efe7  tests/unit/test_3663_staging_config_zusammen.py

## Prüfbasis

- base: 56841080e7180a7b9fb81b32a0455eb3e4dcff21
- blob:fec3c3086d85738c29164cc6dd303ebba9319ef9  docs/artifacts/fix-3856-macos-volllauf/test-run-output-imac.txt
- blob:09bd4a138bc8e0070e57d35ad3693504432d076f  scripts/ci_prod_gate.sh
- blob:66584f03a83f3fd0b578506a748ffc6e41dfe0fd  tests/tdd/test_core_mail_egress_deny.py
- blob:c5406aea228b9b3797e50ef2eb58ab56b0938b53  tests/tdd/test_frontend_browser_gate.py
- blob:19af6057908a33a926f1371f82e6cdc63906b541  tests/tdd/test_gestern_zone_hilfe.py
- blob:5e50b170f592550b6ee5f4cc31d21878b856307e  tests/tdd/test_loopback_port_guard_offline_lauf.py
- blob:2dd924cd35c32b840823efdf8d64831046d1cdf1  tests/tdd/test_prod_selftest_1708c_dead_trips_guard.py
- blob:fafd3185cfc774badf36024293dff3ad13e734d9  tests/tdd/test_prod_send_release.py
- blob:b41e6ec6cbc766814d65882f5062d34f664f368d  tests/tdd/test_radar_parallel_fetch.py
- blob:dc83fa56262b34197da5e1f2deb1a676ddfead84  tests/tdd/test_staging_gate.py
- blob:d764d85c61a607031a3abf2925926138203eb3c2  tests/tdd/test_telegram_origin_guard.py
- blob:e8abdb572e3bee1ef1a86572769c1f6163d93b2e  tests/unit/test_3663_staging_config_zusammen.py
- fp:86b7c7553a5d12b3a2df08b5085e867a29195117a8a36fe2b88c2d5c4fa5dd11  docs/artifacts/fix-3856-macos-volllauf/test-run-output-imac.txt
- fp:454d472b7652a74575b53ac1e462b20c005e59e421adca163787fd17da693d36  scripts/ci_prod_gate.sh
- fp:3b5188a6f442df45c9ad6759c0401cd360ff8dd795e8598686f153cdd91b61c9  tests/tdd/test_core_mail_egress_deny.py
- fp:b17c48d3595706e61a6de2ce627f93828c30fdeb07b263cc0b2c1bc6a026a39e  tests/tdd/test_frontend_browser_gate.py
- fp:fd5299666f227f4bc5ee6d5fc698319d3e9e5735ad9c8476aee705c2a38a5c02  tests/tdd/test_gestern_zone_hilfe.py
- fp:b680fa1377a13f353003ac959f642e5825b66eb24c365d71a8b21c54c472b3bc  tests/tdd/test_loopback_port_guard_offline_lauf.py
- fp:b6092cfc84679baf2669b4b101adbbe005d341c3a2538d46e5eb45071a219f76  tests/tdd/test_prod_selftest_1708c_dead_trips_guard.py
- fp:0c76c74b3e56623c2027f308cc5d058e9188306fe1ad26a22378d8e0718ae90a  tests/tdd/test_prod_send_release.py
- fp:ac3885e8e0e9ff6f2872952dc83e7a3e8bb490e0ede77b2d98e45424526a49f7  tests/tdd/test_radar_parallel_fetch.py
- fp:6558a86f4541cd3c472d736a2e470ffc4d2b387d4c58aaadd49586d6d238697c  tests/tdd/test_staging_gate.py
- fp:5c103a97bb7c7787815dedc8bee51d4d43ed964cd98afaa2c878bef91cf314fc  tests/tdd/test_telegram_origin_guard.py
- fp:561a0ebb9783f51ae56a8b5d3a9d33fbc11181347070dec3e7d2e36347a6855b  tests/unit/test_3663_staging_config_zusammen.py

## Geprüfte Dateien

- sha256:b32d4beda49eaf2415268969208ba902f8a5444774e32db67bfeef40d5bb5710  docs/artifacts/fix-3856-macos-volllauf/test-run-output-imac.txt
- sha256:5bae456d4a46129d510be8d333af2d8315a43c7c9df4ac1541c84c79e22c0dd4  scripts/ci_prod_gate.sh
- sha256:d3618092626737e9f6126686b372e0065733a25aafc74f8c47a41017abd01766  tests/tdd/test_core_mail_egress_deny.py
- sha256:f9bae0600abddbf7efa769c4ea4be70c2c5ecdd35f33b0f5521f286ee68cdbde  tests/tdd/test_frontend_browser_gate.py
- sha256:5ed80855d9a1f387020d33b1d61912de7926ae000d60f646001fa938dba7d2a6  tests/tdd/test_gestern_zone_hilfe.py
- sha256:554eba368e804354ebb6a8085337da89169ac9ea7cf01924c91e9e8848808b22  tests/tdd/test_loopback_port_guard_offline_lauf.py
- sha256:40ab25cfd7a82a3a515847bcfe9e95fe3fe93a93fe3233366279c065ea21f306  tests/tdd/test_prod_selftest_1708c_dead_trips_guard.py
- sha256:bc41cb73142c58d155655e1c31cd1ba62a4acd7abc1ef9bda6d29647709f1296  tests/tdd/test_prod_send_release.py
- sha256:908cef2f3812405e06841227ee37358e4157d62643b26dc44938bf5e32f2b78d  tests/tdd/test_radar_parallel_fetch.py
- sha256:c8996f52e07fc98c306e8d6b76dcd0e54adc90965285a4733afb6865a6ba9699  tests/tdd/test_staging_gate.py
- sha256:9cc5261b51321e21a01f9561bfe31c90f0616fe24b009a4e8c3283c3ddf25b95  tests/tdd/test_telegram_origin_guard.py
- sha256:df12017097dabb1139bd32a1bc0941cf9a4ccecfa3f7ea1ffa543836c8e1efe7  tests/unit/test_3663_staging_config_zusammen.py

## Prüfbasis

- base: 56841080e7180a7b9fb81b32a0455eb3e4dcff21
- blob:fec3c3086d85738c29164cc6dd303ebba9319ef9  docs/artifacts/fix-3856-macos-volllauf/test-run-output-imac.txt
- blob:09bd4a138bc8e0070e57d35ad3693504432d076f  scripts/ci_prod_gate.sh
- blob:66584f03a83f3fd0b578506a748ffc6e41dfe0fd  tests/tdd/test_core_mail_egress_deny.py
- blob:c5406aea228b9b3797e50ef2eb58ab56b0938b53  tests/tdd/test_frontend_browser_gate.py
- blob:19af6057908a33a926f1371f82e6cdc63906b541  tests/tdd/test_gestern_zone_hilfe.py
- blob:5e50b170f592550b6ee5f4cc31d21878b856307e  tests/tdd/test_loopback_port_guard_offline_lauf.py
- blob:2dd924cd35c32b840823efdf8d64831046d1cdf1  tests/tdd/test_prod_selftest_1708c_dead_trips_guard.py
- blob:fafd3185cfc774badf36024293dff3ad13e734d9  tests/tdd/test_prod_send_release.py
- blob:b41e6ec6cbc766814d65882f5062d34f664f368d  tests/tdd/test_radar_parallel_fetch.py
- blob:dc83fa56262b34197da5e1f2deb1a676ddfead84  tests/tdd/test_staging_gate.py
- blob:d764d85c61a607031a3abf2925926138203eb3c2  tests/tdd/test_telegram_origin_guard.py
- blob:e8abdb572e3bee1ef1a86572769c1f6163d93b2e  tests/unit/test_3663_staging_config_zusammen.py
- fp:86b7c7553a5d12b3a2df08b5085e867a29195117a8a36fe2b88c2d5c4fa5dd11  docs/artifacts/fix-3856-macos-volllauf/test-run-output-imac.txt
- fp:454d472b7652a74575b53ac1e462b20c005e59e421adca163787fd17da693d36  scripts/ci_prod_gate.sh
- fp:3b5188a6f442df45c9ad6759c0401cd360ff8dd795e8598686f153cdd91b61c9  tests/tdd/test_core_mail_egress_deny.py
- fp:b17c48d3595706e61a6de2ce627f93828c30fdeb07b263cc0b2c1bc6a026a39e  tests/tdd/test_frontend_browser_gate.py
- fp:fd5299666f227f4bc5ee6d5fc698319d3e9e5735ad9c8476aee705c2a38a5c02  tests/tdd/test_gestern_zone_hilfe.py
- fp:b680fa1377a13f353003ac959f642e5825b66eb24c365d71a8b21c54c472b3bc  tests/tdd/test_loopback_port_guard_offline_lauf.py
- fp:b6092cfc84679baf2669b4b101adbbe005d341c3a2538d46e5eb45071a219f76  tests/tdd/test_prod_selftest_1708c_dead_trips_guard.py
- fp:0c76c74b3e56623c2027f308cc5d058e9188306fe1ad26a22378d8e0718ae90a  tests/tdd/test_prod_send_release.py
- fp:ac3885e8e0e9ff6f2872952dc83e7a3e8bb490e0ede77b2d98e45424526a49f7  tests/tdd/test_radar_parallel_fetch.py
- fp:6558a86f4541cd3c472d736a2e470ffc4d2b387d4c58aaadd49586d6d238697c  tests/tdd/test_staging_gate.py
- fp:5c103a97bb7c7787815dedc8bee51d4d43ed964cd98afaa2c878bef91cf314fc  tests/tdd/test_telegram_origin_guard.py
- fp:561a0ebb9783f51ae56a8b5d3a9d33fbc11181347070dec3e7d2e36347a6855b  tests/unit/test_3663_staging_config_zusammen.py

## Freigabe trotz AMBIGUOUS

PO-override 14.12.2026 (weiter trotz fremder Rote). AMBIGUOUS nur wegen AC-12 woertlich '0 failed': iMac-Volllauf 26 Ziel-Rote -> 0, verbleibende 27 = pytest-timeout unter Load 14-73, Nachlauf 373/374 gruen, Folge-Issue #3862. Linux-Gesamtlauf 0 failed, CI 6/6 gruen.

(workflow.py override-ambiguous, 2026-12-14T08:45:47)

## Geprüfte Dateien

- sha256:b32d4beda49eaf2415268969208ba902f8a5444774e32db67bfeef40d5bb5710  docs/artifacts/fix-3856-macos-volllauf/test-run-output-imac.txt
- sha256:5bae456d4a46129d510be8d333af2d8315a43c7c9df4ac1541c84c79e22c0dd4  scripts/ci_prod_gate.sh
- sha256:d3618092626737e9f6126686b372e0065733a25aafc74f8c47a41017abd01766  tests/tdd/test_core_mail_egress_deny.py
- sha256:f9bae0600abddbf7efa769c4ea4be70c2c5ecdd35f33b0f5521f286ee68cdbde  tests/tdd/test_frontend_browser_gate.py
- sha256:5ed80855d9a1f387020d33b1d61912de7926ae000d60f646001fa938dba7d2a6  tests/tdd/test_gestern_zone_hilfe.py
- sha256:554eba368e804354ebb6a8085337da89169ac9ea7cf01924c91e9e8848808b22  tests/tdd/test_loopback_port_guard_offline_lauf.py
- sha256:40ab25cfd7a82a3a515847bcfe9e95fe3fe93a93fe3233366279c065ea21f306  tests/tdd/test_prod_selftest_1708c_dead_trips_guard.py
- sha256:bc41cb73142c58d155655e1c31cd1ba62a4acd7abc1ef9bda6d29647709f1296  tests/tdd/test_prod_send_release.py
- sha256:908cef2f3812405e06841227ee37358e4157d62643b26dc44938bf5e32f2b78d  tests/tdd/test_radar_parallel_fetch.py
- sha256:c8996f52e07fc98c306e8d6b76dcd0e54adc90965285a4733afb6865a6ba9699  tests/tdd/test_staging_gate.py
- sha256:9cc5261b51321e21a01f9561bfe31c90f0616fe24b009a4e8c3283c3ddf25b95  tests/tdd/test_telegram_origin_guard.py
- sha256:df12017097dabb1139bd32a1bc0941cf9a4ccecfa3f7ea1ffa543836c8e1efe7  tests/unit/test_3663_staging_config_zusammen.py

## Prüfbasis

- base: 56841080e7180a7b9fb81b32a0455eb3e4dcff21
- blob:fec3c3086d85738c29164cc6dd303ebba9319ef9  docs/artifacts/fix-3856-macos-volllauf/test-run-output-imac.txt
- blob:09bd4a138bc8e0070e57d35ad3693504432d076f  scripts/ci_prod_gate.sh
- blob:66584f03a83f3fd0b578506a748ffc6e41dfe0fd  tests/tdd/test_core_mail_egress_deny.py
- blob:c5406aea228b9b3797e50ef2eb58ab56b0938b53  tests/tdd/test_frontend_browser_gate.py
- blob:19af6057908a33a926f1371f82e6cdc63906b541  tests/tdd/test_gestern_zone_hilfe.py
- blob:5e50b170f592550b6ee5f4cc31d21878b856307e  tests/tdd/test_loopback_port_guard_offline_lauf.py
- blob:2dd924cd35c32b840823efdf8d64831046d1cdf1  tests/tdd/test_prod_selftest_1708c_dead_trips_guard.py
- blob:fafd3185cfc774badf36024293dff3ad13e734d9  tests/tdd/test_prod_send_release.py
- blob:b41e6ec6cbc766814d65882f5062d34f664f368d  tests/tdd/test_radar_parallel_fetch.py
- blob:dc83fa56262b34197da5e1f2deb1a676ddfead84  tests/tdd/test_staging_gate.py
- blob:d764d85c61a607031a3abf2925926138203eb3c2  tests/tdd/test_telegram_origin_guard.py
- blob:e8abdb572e3bee1ef1a86572769c1f6163d93b2e  tests/unit/test_3663_staging_config_zusammen.py
- fp:86b7c7553a5d12b3a2df08b5085e867a29195117a8a36fe2b88c2d5c4fa5dd11  docs/artifacts/fix-3856-macos-volllauf/test-run-output-imac.txt
- fp:454d472b7652a74575b53ac1e462b20c005e59e421adca163787fd17da693d36  scripts/ci_prod_gate.sh
- fp:3b5188a6f442df45c9ad6759c0401cd360ff8dd795e8598686f153cdd91b61c9  tests/tdd/test_core_mail_egress_deny.py
- fp:b17c48d3595706e61a6de2ce627f93828c30fdeb07b263cc0b2c1bc6a026a39e  tests/tdd/test_frontend_browser_gate.py
- fp:fd5299666f227f4bc5ee6d5fc698319d3e9e5735ad9c8476aee705c2a38a5c02  tests/tdd/test_gestern_zone_hilfe.py
- fp:b680fa1377a13f353003ac959f642e5825b66eb24c365d71a8b21c54c472b3bc  tests/tdd/test_loopback_port_guard_offline_lauf.py
- fp:b6092cfc84679baf2669b4b101adbbe005d341c3a2538d46e5eb45071a219f76  tests/tdd/test_prod_selftest_1708c_dead_trips_guard.py
- fp:0c76c74b3e56623c2027f308cc5d058e9188306fe1ad26a22378d8e0718ae90a  tests/tdd/test_prod_send_release.py
- fp:ac3885e8e0e9ff6f2872952dc83e7a3e8bb490e0ede77b2d98e45424526a49f7  tests/tdd/test_radar_parallel_fetch.py
- fp:6558a86f4541cd3c472d736a2e470ffc4d2b387d4c58aaadd49586d6d238697c  tests/tdd/test_staging_gate.py
- fp:5c103a97bb7c7787815dedc8bee51d4d43ed964cd98afaa2c878bef91cf314fc  tests/tdd/test_telegram_origin_guard.py
- fp:561a0ebb9783f51ae56a8b5d3a9d33fbc11181347070dec3e7d2e36347a6855b  tests/unit/test_3663_staging_config_zusammen.py
