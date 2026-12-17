# Adversary Dialog — volllauf-sperre-3884
Spec: docs/specs/modules/volllauf_sperre_3884.md
Datum: 2026-12-16 19:48

## Checkliste
- [x] **Input:** pytest-Start mit Ziel Projektwurzel, `tests` oder `tests/tdd`.
- [x] **Output:** Ist die Sperre frei, startet der Lauf und hält sie. Ist sie belegt, nennt der Lauf sofort den Halter (Projekt, Prozessnummer), führt keinen Test aus und startet nach Freigabe von selbst.
- [x] **Side effects:** Sperrdatei unter `~/.openspec/volllauf/` (im Test per `OPENSPEC_VOLLLAUF_DIR` umgeleitet). Alle anderen Läufe unverändert.
- [x] **AC-1:** Given die Sperre ist von einem anderen Prozess belegt / When ein Gregor-Volllauf gestartet wird / Then nennt er sofort den Halter (Projekt, Prozessnummer), beginnt keinen Test und startet nach Freigabe der Sperre von selbst
- [x] **AC-2:** Given die Sperre ist belegt / When ein Lauf mit einzelnen Testdateien, `-k`, `--collect-only` oder einem kleinen Ordner wie `tests/golden/email` gestartet wird / Then startet er sofort, und ein absichtlich verfälschter Golden-Stand wird während eines fremden Volllaufs weiter vom Mail-Gate blockiert
- [x] **AC-3:** Given ein Volllauf hält die Sperre und startet selbst innere Testläufe / When diese beginnen / Then warten sie nicht, und ein kompletter Volllauf mit Sperre endet ohne Selbstblockade grün
- [x] **AC-4:** Given das Plugin fehlt, ist zu alt (ohne Sperrdatei) oder das Register ist kaputt / When ein Lauf gestartet wird / Then startet er normal ohne Sperre und ohne Absturz
- [x] **AC-5:** Given `openspec.yaml` mit `serial_run: true` und ein Register mit mehreren Einträgen / When `qa_gate.py` die Konfiguration liest und der Helfer den Plugin-Ordner wählt / Then ist `serial_run` true und der Eintrag mit scope `user` gewinnt
- [x] **AC-6:** Given Gregor-Volllauf und Volllauf von agent-os-openspec werden auf dem Server gleichzeitig gestartet / When beide laufen / Then laufen sie nacheinander und der zweite meldet das Warten

## Dialog

### Runde 1
**Adversary:** 32 Tests laufen grün (32 passed, 0 failed, 0 skipped, 51,7 s). Im verkleinerten Baum 14 Mutationen von Helfer, conftest-Aufruf und serial_run, jeweils per String-Ersetzung mit Sicherungskopie. Gefangen: M1, M2, M3, M4, M5, M8, M9, M10, M11, M12, M13, M14. Überlebt: M6 und M7 (äquivalent, siehe F001 und F002). Originalstand per `git diff HEAD --stat` belegt.
**Implementierer:** Umsetzung in 3a1adb53a, gezielter Testlauf in green-targeted.txt. Keine Nachbesserung nötig (nur LOW-Befunde).

Confirmation:
  AC: AC-1
  Code reference: tests/helpers/volllauf_anmeldung.py:44
  Evidence: `melde_volllauf_an` ruft das Plugin nur bei Volllauf-Ziel; Tests (drei Zielformen): Halter und PID genannt, kein Test, Start nach Freigabe.
  Status: CONFIRMED
Confirmation:
  AC: AC-2
  Code reference: tests/helpers/volllauf_anmeldung.py:21
  Evidence: `_ziel_enthaelt_tdd`: Datei, Node-ID, `-k`, `--collect-only`, golden/email, unit starten sofort; 9 Zielkombinationen geprüft. Mail-Gate-Test blockiert (Exit 2).
  Status: CONFIRMED
Confirmation:
  AC: AC-3 (innere Läufe)
  Code reference: tests/conftest.py:1046
  Evidence: Der innere Lauf erbt `OPENSPEC_VOLLLAUF_PID`, wartet nicht; Marke zweimal mit der äußeren PID.
  Status: CONFIRMED
Confirmation:
  AC: AC-4
  Code reference: tests/helpers/volllauf_anmeldung.py:49
  Evidence: `except Exception` fängt sieben Fälle (kein Register, kaputtes JSON, falsche Struktur, Eintrag ohne Pfad, Plugin ohne Sperrdatei, ohne Funktion, Syntaxfehler); Lauf endet normal.
  Status: CONFIRMED
Confirmation:
  AC: AC-5
  Code reference: openspec.yaml:293
  Evidence: `serial_run: true`; `qa_gate._serial_belegen` belegt die Sperre; der Eintrag mit scope user gewinnt (volllauf_anmeldung.py:35).
  Status: CONFIRMED
Confirmation:
  AC: Input, Output, Side effects
  Code reference: tests/helpers/volllauf_anmeldung.py:35
  Evidence: Ziel Wurzel, `tests` und `tests/tdd` melden an, Ablage per OPENSPEC_VOLLLAUF_DIR umgeleitet; andere Läufe unverändert; docs/reference/gates_und_ratschen.md:380 dokumentiert das Verhalten.
  Status: CONFIRMED

Finding:
  ID: F001
  Severity: LOW
  Category: edge_case
  Code reference: tests/helpers/volllauf_anmeldung.py:24
  Description: Die Auflösung relativ zu `invocation_params.dir` ist durch keinen Test unterscheidbar von der Auflösung relativ zu cwd (M6 überlebt).
  Spec requirement: AC-1 — Ziele relativ zu `invocation_params.dir`.
  Conflict: Der Unterschied ist praktisch äquivalent; kein Fehlverhalten.
  Remediation: Optional ein Test mit abweichendem Aufrufordner.
Finding:
  ID: F002
  Severity: LOW
  Category: anti_pattern
  Code reference: tests/helpers/volllauf_anmeldung.py:23
  Description: Der Rückfall `or ["."]` ist unerreichbar, weil `testpaths` in pyproject.toml immer Ziele liefert (M7 überlebt).
  Spec requirement: Input — Ziel Projektwurzel.
  Conflict: Toter, aber harmloser Code.
  Remediation: Beibehalten oder entfernen.

### Runde 2
**Adversary:** Belege geprüft: Serverlauf mit agent-os-openspec, erster und zweiter Gregor-Volllauf.
- Zeitreihe: agent-os-Lauf 22:20:37 bis 22:29:57 MEZ, Gregor hält ab 22:29:58 bis 23:07:35 (2255,88 s Laufzeit passen), kein Überlapp. Wartemeldungen "seit 11 s" und "seit 5 min" liegen vor.
- Roter Test im ersten Lauf: test_ac8_bug305 (Playwright, 30-s-Timeout im inneren Lauf, 47,9 s für 40 Tests). Das Ziel ist eine Datei, der Helfer und das Plugin lassen Dateiziele aus; `OPENSPEC_VOLLLAUF_PID` hat darauf keine Wirkung. Im zweiten Lauf am selben Code grün (31168 passed), einzeln 37 grün. Nach dem Code nicht änderungsbedingt, Lastursache wahrscheinlich, aber nicht bewiesen.
- Innere Läufe im grünen Lauf: kein "wartet" außer den zwei Meldungen beim Start hinter dem fremden Halter.
- F003 (Runde 1): Der Mail-Gate-Test würde rot, wenn der Golden-Lauf warten müsste. Gate `.claude/hooks/renderer_mail_gate.py:570-577` (timeout=60, fail-open gibt 0); Test erwartet Exit 2.
**Implementierer:** Serverlauf und zweiter Volllauf als Belege vorgelegt. Nachtrag zu F004 nach der Prüfung: serverlauf-zweiter-lauf-status.txt zeigt gregor_zwanzig (PID 92212) als Halter 19 s nach Beginn des zweiten Laufs.

Confirmation:
  AC: AC-3 (zweiter Teil)
  Code reference: tests/conftest.py:1046
  Evidence: Erster Gregor-Volllauf hielt die Sperre 22:29:58 bis 23:07:35 und lief durch (1 roter Fremd-Test, siehe F005); zweiter Lauf am selben Code über `qa_gate.py --run` komplett grün (31168 passed, 0 failed, serverlauf-gregor.txt:1004 und serverlauf-gregor-zweiter-lauf.txt:852). Kein innerer Lauf wartete.
  Status: CONFIRMED
Confirmation:
  AC: AC-6
  Code reference: openspec.yaml:293
  Evidence: serverlauf-protokoll.txt: Halter wechselt agent-os (22:20:38) zu gregor (22:29:58), danach "keiner" (23:07:35); Gregor meldete das Warten (serverlauf-gregor.txt:1-2).
  Status: CONFIRMED
Confirmation:
  AC: AC-2 (Mail-Gate, F003 erledigt)
  Code reference: tests/test_volllauf_sperre_3884.py:229
  Evidence: Geerbte Test-Sperre und echter Baum im Temp-Repo; würde der Golden-Lauf warten, träfe die 60-s-Grenze (renderer_mail_gate.py:570) zu, das Gate ließe durch, der Test erwartet Exit 2 und wäre rot.
  Status: CONFIRMED

Finding:
  ID: F004
  Severity: LOW
  Category: spec_violation
  Code reference: docs/artifacts/volllauf-sperre-3884/serverlauf-gregor-zweiter-lauf.txt:852
  Description: Der Beleg des zweiten Laufs enthält nur Pytest-Ausgabe; das Halten der Sperre ist dort nicht belegt. Das Protokoll endet um 23:07:35.
  Spec requirement: AC-3 — kompletter Volllauf mit gehaltener Sperre.
  Conflict: Teilbeleg über den ersten Lauf; der zweite ist grün, aber ohne Statuszeile.
  Remediation: `status`-Zeile mit Zeitstempel nachreichen oder die Formulierung in der Kurzfassung anpassen.
Finding:
  ID: F005
  Severity: LOW
  Category: edge_case
  Code reference: tests/tdd/test_xdist_worker_sicherheit.py:604
  Description: test_ac8_bug305 lief im ersten Volllauf in ein 30-s-Timeout (Browser-Lauf), im zweiten Lauf und einzeln grün. Die Änderung kann ihn nach dem Code nicht auslösen.
  Spec requirement: AC-3 — Volllauf endet ohne Selbstblockade.
  Conflict: Kein Widerspruch zum Code. Lastursache plausibel, nicht bewiesen.
  Remediation: Keine Änderung nötig. Bei Wiederholung die Last mit protokollieren.
Finding:
  ID: F006
  Severity: LOW
  Category: anti_pattern
  Code reference: tests/helpers/volllauf_anmeldung.py:44
  Description: Die Datei `~/.openspec/volllauf/warten-3494163.json` ist ein Rest des zweiten agent-os-Laufs. Der Prozess läuft nicht mehr.
  Spec requirement: Side effects — Sperrdatei unter `~/.openspec/volllauf/`.
  Conflict: Keiner; das Plugin ignoriert tote Wartende.
  Remediation: Keine.

## Herkunft der Vorbedingungen
kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**
Tests: 32 passed, 0 failed, 0 übersprungen (Datei tests/test_volllauf_sperre_3884.py). Gregor-Volllauf ab 23:45 MEZ: 31168 passed, 28 skipped, 7 xfailed, 1 xpassed, 0 failed.
Edge cases: alle geprüft, nichts gebrochen
Regressions: keine gefunden; der rote Test des ersten Volllaufs ist nicht änderungsbedingt (F005)
Checklist: 9/9 Punkte belegt (AC-6 und AC-3 zweiter Teil durch die Belege aus docs/artifacts/volllauf-sperre-3884/)

Nachtrag der Hauptsitzung: Urteil nur in die verlangte Schreibweise gesetzt. Die geprüfte Ausgabe des zweiten Laufs liegt jetzt unter serverlauf-gregor-zweiter-lauf.txt, weil ein dritter Volllauf am selben Code (17.12., ab 06:39 MEZ, 31168 bestanden, 0 rot, Sperre gehalten laut serverlauf-dritter-lauf-status.txt) test-run-output.txt neu geschrieben hat.

## Geprüfte Dateien

- sha256:a2185b585e92e042fd107d982e84a387bc3ae2073d6a5b215ff85d0d955134da  docs/artifacts/volllauf-sperre-3884/serverlauf-gregor-zweiter-lauf.txt
- sha256:df04765426bb45a8d8e8b4769f5b3bc07df17c6396431f4f43cb98453b9a31e7  openspec.yaml
- sha256:2748b623153270780a79282f7f0077ccc97b6c91149a9ec80e73ecbf0670348b  tests/conftest.py
- sha256:6177abc04d0d84ebbf352da47ed77efe84a90ae2c5ef50435b06fdb1c0d3cb57  tests/helpers/volllauf_anmeldung.py
- sha256:fd61aa3a8d494c113a6ef80bd8fc8f68679695bc4bbb7d323ab5d679b7aa2aed  tests/tdd/test_xdist_worker_sicherheit.py
- sha256:7aa288f87f909377bd99844927c92430bd4081e7c5d3a2fcdea3eeb374ef6294  tests/test_volllauf_sperre_3884.py

## Prüfbasis

- base: 10f05f7b13fa3fe7918176334537f9e5a2ca31e4
- blob:14f4798b6655c6abe4c19d560db331f14545936b  docs/artifacts/volllauf-sperre-3884/serverlauf-gregor-zweiter-lauf.txt
- blob:a0ce1bd16216f3889c6d991e266bc113ba33220f  openspec.yaml
- blob:a603f3cfa6d060d1a23aa09ad0d9b4957b55ddcd  tests/conftest.py
- blob:ce343cfa5ff4090eb84f11a57f6cf15f3925fa96  tests/helpers/volllauf_anmeldung.py
- blob:208257cc29a99242b5a1cee3a766767efc19bfda  tests/tdd/test_xdist_worker_sicherheit.py
- blob:565c9d969d3b7abaf1cb10eeda4b402648201ff0  tests/test_volllauf_sperre_3884.py
- fp:5762469036e0f6ed7f8dc5ec6df2af633f8487ff6cc87a8e90ff4b13513feda0  docs/artifacts/volllauf-sperre-3884/serverlauf-gregor-zweiter-lauf.txt
- fp:7cbd5f926515ca8753c9ce9736f4076d86750b7c431aeb9255331a804e1e9e39  openspec.yaml
- fp:ebc2ad35b7f93672617d22951baa1f403fb4018257a5faa9c7190b8e4841befd  tests/conftest.py
- fp:17d44a479b669c06d0266f0884d434d2a78fba557095cadaa06998426ac0745d  tests/helpers/volllauf_anmeldung.py
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  tests/tdd/test_xdist_worker_sicherheit.py
- fp:9b07b65df710fe179d5ca499d2993f3a9e576ddf1f34c5dbd0e2f775026408da  tests/test_volllauf_sperre_3884.py
