---
entity_id: fix_3647_telegram_live_sperre
type: module
created: 2026-12-01
updated: 2026-12-01
status: draft
version: "1.0"
workflow: fix-3647-telegram-live-sperre
tags: [tooling, staging, telegram, e2e-verify, gate, tests, bugfix]
---

# Telegram-Live-Nachweis: exklusive Sperre gegen gleichzeitige Läufe (#3647)

## Approval

- [ ] Approved

## Purpose

Der Telegram-Live-Nachweis (`.claude/tools/staging_telegram_live.py`, `/e2e-verify` Schritt 3c) darf nie zweimal gleichzeitig laufen. Überlappende Läufe setzen sich über die Rücksetz-Fixture (#2813) gegenseitig `data/users/tg-live-e2e` zurück und erzeugen falsche Befunde („kein neuer briefing_log-Eintrag"), was den Prod-Nachweis blockiert. Das Werkzeug nimmt deshalb eine exklusive, nicht-blockierende Sperre; ein zweiter Start bricht sofort mit Exit 2 ab, statt den ersten zu stören.

## Source

- **Files:**
  - `.claude/tools/staging_telegram_live.py` (MODIFY)
  - `tests/tdd/test_staging_telegram_live.py` (MODIFY)
  - `.claude/commands/e2e-verify.md` (MODIFY, Schritt 3c)
- **Identifier:** `main()` im Werkzeug (Sperre nach der Vorprüfung, vor HEAD-Lesen, Fingerabdruck und Testlauf).

> Schicht-Hinweis: Reines Werkzeug-, Test- und Doku-Gebiet (`.claude/`, `tests/`). `src/`, `api/`, `internal/`, `frontend/` bleiben unverändert. Trip/Ortsvergleich-Teilung: nicht betroffen. Mandantentrennung: es werden keine Nutzerdaten bewegt, die Sperre schützt nur den Fixture-Nutzer `tg-live-e2e`. Kanäle: betrifft nur die Prüfung des Telegram-Kanals; Inhalte der vier Kanäle ändern sich nicht.

## Scope

**Im Scope:** exklusive, nicht-blockierende Sperre in `staging_telegram_live.py`, Kern-Tests dazu, Exit-2-Erläuterung in `/e2e-verify` Schritt 3c.

**Nicht im Scope:** Live-Testdateien und Rücksetz-Fixture selbst, `staging_gate.py`, direkte Live-Testaufrufe am Werkzeug vorbei, #3646.

## Estimated Scope

- **LoC:** ca. 60 (Werkzeug ca. +20, Tests ca. +40; Doku zählt nicht)
- **Files:** 3 (alle MODIFY)
- **Effort:** low

| Datei | Änderung | Beschreibung |
|---|---|---|
| `.claude/tools/staging_telegram_live.py` | MODIFY | exklusive Sperre in `main()`, Docstring Exit 2 ergänzen |
| `tests/tdd/test_staging_telegram_live.py` | MODIFY | Kern-Tests mit echtem zweiten Prozess und Sperr-Prüfung während des Laufs |
| `.claude/commands/e2e-verify.md` | MODIFY | Schritt 3c, Exit-2-Erläuterung um „anderer Lauf aktiv" ergänzen |

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `fcntl.flock` (Standardbibliothek) | Upstream | exklusive, nicht-blockierende Sperre (`LOCK_EX \| LOCK_NB`); im Projekt etabliert (`src/services/file_lock.py`) |
| Staging-Checkout `/home/hem/gregor_zwanzig_staging` | Upstream | für alle Sitzungen identischer Sperrort (Verzeichnis-Deskriptor) |
| `tests/tdd/_telegram_live_fixture.py` (`tg_live_datenwurzel_zuruecksetzen_autouse`, #2813) | Ursache | setzt `data/users/tg-live-e2e` nach jedem Test zurück; Quelle der Überlappungs-Störung |
| `_fake_staging()`, `_fake_uv()` in `tests/tdd/test_staging_telegram_live.py` | Test-Harness | echtes Fake-Staging-Git-Repo und echtes ausführbares Ersatz-uv, ohne Mock |
| `.claude/tools/staging_telegram_live.py` (#2541) | Basis | Werkzeug, Spec `fix_2541_telegram_live_messskript.md` |
| `.claude/hooks/staging_gate.py` (`--write-verdict`) | Downstream | liest den Nachweis; unverändert |

## Implementation Details

**Root Cause:** `briefing_log` schreibt gesperrt und ohne Obergrenze, ist also nicht die Ursache. Die Fixture `tg_live_datenwurzel_zuruecksetzen_autouse` setzt nach jedem Test den Baum `data/users/tg-live-e2e` auf den Stand vor dem Test zurück. Läuft ein zweiter Live-Lauf überlappend, löscht dessen Rücksetzen die Einträge, während der erste Lauf zwischen Vorher-Zählung und Nachzählung steht. Folge: „kein neuer briefing_log-Eintrag" (mal `heute`, mal `morgen`) sowie Fixture-/Menü-Fehler. Ein Lauf ohne Überlappung war vollständig grün (Exit 0). Das Werkzeug hatte bisher keinen Schutz gegen gleichzeitige Läufe.

**Lösung:** In `main()` nach der Vorprüfung (Staging-Checkout vorhanden) und vor HEAD-Lesen, Fingerabdruck und pytest-Lauf öffnet das Werkzeug das Staging-Checkout-Verzeichnis selbst (`os.open(staging, os.O_RDONLY)`) und nimmt darauf `fcntl.flock(fd, LOCK_EX | LOCK_NB)`. Keine neue Datei (kein `git status`-Rauschen, nichts unter `data/`, Datenbaum-Wächter #2226 unberührt). Die Sperre wird bis zum Ende von `main()` gehalten und vom Kernel bei Prozessende freigegeben, auch nach Absturz oder Abbruch (kein verwaister Lock).

Ist die Sperre belegt: Meldung auf stderr mit „anderer Telegram-Live-Lauf aktiv" und der Empfehlung, zu warten und erneut zu starten; Exit 2; letzte stdout-Zeile `UMGEBUNGSFEHLER`; kein Nachweis; pytest/uv wird nicht gestartet. Der Docstring beschreibt Exit 2 künftig auch für diesen Fall. Alle bestehenden Pfade (Exit 0/1/2 sonst) bleiben unverändert.

## Expected Behavior

- **Input:** `python3 .claude/tools/staging_telegram_live.py`, entweder allein oder während ein anderer Lauf auf demselben Staging-Checkout aktiv ist.
- **Output:** Einzellauf wie bisher (Exit 0/1/2). Bei aktivem anderem Lauf: Exit 2, stderr-Meldung „anderer Telegram-Live-Lauf aktiv", letzte stdout-Zeile `UMGEBUNGSFEHLER`.
- **Side effects:** keine; weder Datei noch Nachweis bei belegter Sperre, der laufende erste Lauf bleibt ungestört.

## Acceptance Criteria

- **AC-1:** Given ein erster Telegram-Live-Lauf hält die Sperre auf dem Staging-Checkout / When ein zweiter Lauf des Werkzeugs gestartet wird / Then endet er sofort mit Exit 2, letzter stdout-Zeile `UMGEBUNGSFEHLER` und der Meldung „anderer Telegram-Live-Lauf aktiv", ohne uv/pytest zu starten und ohne Nachweis zu schreiben.
  - Test: Kern, echter zweiter Python-Prozess hält `flock` auf das Fake-Staging-Verzeichnis; `main()` liefert Exit 2, Ersatz-uv nicht gestartet (`fake_uv_env.json` fehlt), kein Nachweis.

- **AC-2:** Given ein einzelner Live-Lauf ist gestartet und der Testlauf (Ersatz-uv) läuft / When dabei geprüft wird, ob das Staging-Verzeichnis per `LOCK_NB` sperrbar wäre / Then ist die Sperre belegt, sie wirkt also über die gesamte Dauer des Testlaufs.
  - Test: Kern, Ersatz-uv versucht selbst `flock(LOCK_EX|LOCK_NB)` auf das Staging-Verzeichnis und legt das Ergebnis (belegt) ab; der Test liest es nach `main()`.

- **AC-3:** Given ein anderer Lauf hat die Sperre gehalten und ist beendet (auch durch Abbruch, da der Kernel die Sperre freigibt) / When das Werkzeug erneut mit demselben Aufruf gestartet wird / Then läuft es normal durch und endet mit Exit 0 (BESTANDEN).
  - Test: Kern, nach Beenden des Halteprozesses liefert derselbe `main()`-Aufruf Exit 0 und Schlusszeile BESTANDEN.

- **AC-4:** Given kein anderer Lauf ist aktiv / When das Werkzeug allein läuft / Then verhalten sich alle bestehenden Fälle (Exit 0 bei Erfolg, Exit 1 bei Befund, Exit 2 bei Umgebungsfehler) unverändert.
  - Test: Kern, die vorhandenen Exit-0/1/2-Tests in `tests/tdd/test_staging_telegram_live.py` bleiben unverändert grün.

## Test Plan

Alle Tests in der Kern-Schicht (deterministisch, ohne Netz, ohne Mock) in `tests/tdd/test_staging_telegram_live.py`, auf dem vorhandenen Harness `_fake_staging()` / `_fake_uv()`:

1. **Doppelstart (AC-1):** Ein echter zweiter Python-Prozess hält `flock` auf das Fake-Staging-Verzeichnis; `main()` → Exit 2, Schlusszeile `UMGEBUNGSFEHLER`, Meldung „anderer Telegram-Live-Lauf aktiv", `fake_uv_env.json` fehlt, kein Nachweis.
2. **Sperre während des Laufs (AC-2):** Ersatz-uv prüft selbst per `LOCK_NB`, ob das Staging-Verzeichnis gesperrt ist, und legt das Ergebnis ab; erwartet: belegt.
3. **Freigabe nach Ende (AC-3):** Halteprozess beendet → derselbe Aufruf liefert Exit 0 und BESTANDEN.
4. **Regression (AC-4):** bestehende Exit-0/1/2-Tests der Datei unverändert grün.

RED-Nachweis: Tests 1 und 2 sind vor der Implementierung rot (kein Schutz vorhanden).

## Definition of Done

- AC-1 bis AC-4 durch die Kern-Tests oben grün nachgewiesen; die ganze Testdatei grün.
- Mutations-Gegenprobe des Adversary: Entfernen der Sperre oder `LOCK_NB` → mindestens ein Test rot.
- `/e2e-verify` Schritt 3c beschreibt den neuen Exit-2-Fall.
- PR mit allen CI-Checks grün gemergt; auf Staging läuft der Telegram-Live-Nachweis mit dem neuen Werkzeug mit Exit 0.

## Known Limitations

- Direkte Live-Testaufrufe am Werkzeug vorbei (ohne `staging_telegram_live.py`) bleiben ungeschützt; sie erzeugen keinen Nachweis und sind nicht im Scope.
- Die Sperre gilt pro Staging-Checkout (Kernel-Sperre auf dem Verzeichnis); sie wirkt nur zwischen Prozessen auf demselben Rechner und demselben Checkout, was dem realen Einsatz (gemeinsamer Checkout auf dem Server) entspricht.
- #3646 hat wahrscheinlich dieselbe Ursache und wird nur referenziert, nicht in dieser Spec bearbeitet.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Rein internes Prüfwerkzeug, ein zusätzlicher Exit-2-Fall innerhalb der bestehenden Test-/Deploy-Strategie; Kanäle, Provider, Datenmodell, Auth und Editor-Paradigma bleiben unverändert.

## Changelog

- 2026-12-01: Initial spec created (Issue #3647). Exklusive nicht-blockierende Sperre gegen gleichzeitige Telegram-Live-Läufe.
