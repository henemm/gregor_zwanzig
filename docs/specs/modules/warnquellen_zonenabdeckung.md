---
entity_id: warnquellen_zonenabdeckung
type: feature
created: 2026-12-13
updated: 2026-12-13
status: implemented
supersedes: []
version: "1.0"
workflow: waechter-staging-journal-3852
tags: [warnquellen, zonen-drift, e2e-verify, staging-gate, dwd_cap]
---

# Warnquellen-Zonenabdeckung: Offline-Test und Live-Probe vor Prod

Bezug: Issue #3852, Refs #3848 #3842, Incident henemm-infra#672.

## Approval

- [ ] Approved

## Purpose

Ein Fehler wie #3848 (DWD-Binnensee-Zellen als Zonen-Drift gemeldet, Kern-Heartbeat aus) soll vor dem Live-Gang auffallen und die Auslieferung blocken, nicht erst durch den Prod-Waechter. Dazu pruefen ein deterministischer Offline-Test und eine Live-Probe in `/e2e-verify`, ob alle Zellen eines echten Warnfeeds der eingecheckten Zonenkarte bekannt sind.

**Abweichung vom Issue-Wortlaut (Tech-Lead-Entscheidung, Analyse in `docs/context/waechter-staging-journal-3852.md`):** Das Issue verlangt, das Staging-Warn-Journal seit dem Staging-Deploy auszuwerten (Variante A). Das ist verworfen, weil es nichts prueft: Der Egress-Guard (`src/app/egress_guard.py`, #1348) sperrt auf Staging alle echten Warn-Hosts (zamg, meteoalarm, meteofrance, avalanche.report, slf ...). Zonen-Drift entsteht erst nach erfolgreichem Abruf echter Warnungen und ist auf Staging daher strukturell 0. Einzige Ausnahme `opendata.dwd.de` (TEST_ACCESS) wurde nie abgefragt, weil das Pruefkonto keinen DE-Ort mit Schalter "amtliche Warnungen" hat (Beleg: im Staging-`warn_service_health` kein `dwd_cap`-Eintrag). Die Annahme "Staging hatte dieselben Daten" ist widerlegt; Variante A waere immer gruen (Scheinsicherheit). Umgesetzt wird stattdessen B (Offline-Abdeckungstest) plus C (Live-Probe des Gesamtfeeds).

Alternative und ADR-Bezug: Variante A wuerde erst tragen, wenn Staging echte Warn-Hosts erreicht (kippt die Egress-Entscheidung #1348) oder das Pruefkonto einen DE-Ort mit Warnschalter bekommt (Nebenbefund, eigenes Issue).

## Source

- **File:** `src/services/official_alerts/dwd_cap.py`
- **Identifier:** neue reine Funktion `unknown_cells(warnings)`, herausgeloest aus `_log_unknown_cells`
- Weitere neue Dateien: `.claude/tools/warnquellen_probe.py`, Untergate `_warnquellen_probe_gate` in `.claude/hooks/staging_gate.py`

Schicht: Python-Core (`src/services/`) plus Workflow-Werkzeuge (`.claude/`). Kein Frontend, keine Go-API.

- **Trip/Ortsvergleich-Teilung:** nicht betroffen (kein Editor-Baustein).
- **Mandantentrennung:** nicht betroffen, keine Nutzerdaten bewegt.
- **Kanaele:** nicht betroffen, kein Briefing-/Alarm-Inhalt geaendert.

## Estimated Scope

- **LoC:** App-Code ca. +/-60 (dwd_cap ca. 10, Probe ca. 80 und Untergate ca. 50 liegen in `.claude/`, Tooling), Tests zaehlen nicht zum Limit
- **Files:** 5 Nicht-Test-Dateien (dwd_cap.py, warnquellen_probe.py, staging_gate.py, e2e-verify.md, gates_und_ratschen.md) plus 2 Testdateien
- **Effort:** medium

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `services.official_alerts.dwd_cap` (`_parse_zip`, `_NO_DRIFT_PREFIXES`, `DWD_CAP_URL`) | module | Parser und Feed-URL; Quelle der Zellen |
| `services.official_alerts.dwd_zones.KNOWN_WARNCELLIDS` | module | eingecheckte Zonenkarte |
| `services.official_alerts` (`__init__`, `base._REGISTERED_SOURCES`) | module | Registrierung der Quellen fuer den Meta-Test |
| `src/app/egress_guard.py` (`INVENTORY`, `IsolationKind.TEST_ACCESS`) | module | Probe holt nur Hosts, die auf Staging erreichbar sind |
| `tests/fixtures/dwd_cap/Z_CAP_C_EDZW_LATEST_PVW_STATUS_PREMIUMDWD_DISTRICT_MUL.zip` | Fixture | Aufzeichnung 13.12.2026 fuer den Offline-Test |
| `.claude/hooks/staging_gate.py` (`write_verdict`) | hook | Einhaengepunkt des Untergates, Muster `_telegram_live_gate`, `_frontend_browser_gate` |
| `.claude/hooks/_e2e_paths` (`_git_diff_names`, Scope-Berechnung) | hook | Aenderungssatz fuer die Pflicht-Bedingung |
| `henemm-infra/scripts/check-gregor20.sh` (Abschnitt 2d) | extern | bleibt Prod-Waechter; keine Kopie der 2d-Logik |

## Implementation Details

**B, Kern-Schicht (deterministisch, ohne Netz):**
- In `dwd_cap.py` wird `unknown_cells(warnings: list[dict]) -> list[str]` herausgeloest: Zellen aus `warning["cells"]`, die weder in `dwd_zones.KNOWN_WARNCELLIDS` stehen noch mit `_NO_DRIFT_PREFIXES` (`501`, `2`) beginnen, je Zelle einmal, Reihenfolge stabil. `_log_unknown_cells` ruft die Funktion auf und schreibt je Zelle weiter `warn_egress.log_zone_drift(_SERVICE, cell, True, "unknown_warncell")`. Verhalten von `_log_unknown_cells` bleibt unveraendert.
- `tests/tdd/test_warnquellen_zonenabdeckung.py`: (1) Die Aufzeichnung `tests/fixtures/dwd_cap/*.zip` wird mit dem echten Parser (`_parse_zip` auf den Bytes) gelesen; `unknown_cells` liefert leer; die Binnensee-Zelle `203464000` und `501...`-Zellen sind korrekt ausgenommen (Stand #3848). (2) Gegenprobe: eine synthetisch ergaenzte unbekannte Zelle (z. B. `199999999`) wird gemeldet. (3) Meta-Test: Jede in `services.official_alerts` registrierte Quelle, deren Modul ein Zonen-Drift-Journal fuehrt (`log_zone_drift`) und eine Zonenkarte besitzt, steht in einer Abdeckungsliste im Test (Quelle -> Aufzeichnung + Pruefroutine). Quellen ohne Aufzeichnung duerfen nur mit ausdruecklicher, begruendeter Ausnahme dort stehen. Eine neue registrierte Quelle mit Zonenkarte ohne Eintrag macht den Test rot, mit Meldung, was zu ergaenzen ist.

**C, Live-Probe vor Prod:**
- `.claude/tools/warnquellen_probe.py` bestimmt die auf Staging erreichbaren Warnquellen (Host in `egress_guard.INVENTORY` als `TEST_ACCESS`, heute nur `dwd_cap` / `opendata.dwd.de`), holt deren Gesamtfeed ueber URL und Parser des Quellmoduls und wertet ihn mit derselben Funktion `unknown_cells` aus. Ausgabe: Befund je Quelle, bei Treffern die Zellliste. Exit 0 = keine unbekannte Zelle, Exit 1 = unbekannte Zelle(n), Exit 2 = Netz-/Abruffehler. Feed-URL und Zeitlimit sind per Parameter ueberschreibbar (testbar mit lokaler Fixture bzw. nicht erreichbarer URL).
- `_warnquellen_probe_gate(scope/changed, ...)` in `staging_gate.py`, aufgerufen in `write_verdict()` neben den uebrigen Untergates. Pflicht nur, wenn der Aenderungssatz `src/services/official_alerts/` beruehrt. Unbekannte Zelle: Verdict verweigert (Rueckgabe 1) mit Zellliste und Hinweis auf Notausgang. Netz-/Abruffehler: laute Warnung auf stderr, kein Block (Probe-Ergebnis "nicht erbracht", Verdict nicht blockiert). Probe-Modul nicht ladbar: fail-soft mit Warnung (#1558 AC-8). Notausgang `GZ_SKIP_WARNQUELLEN_PROBE=1` (exakt "1"), laut geloggt.
- Probe-Ergebnisse sind in das Untergate injizierbar (Parameter), damit Gate-Tests ohne Netz und ohne Mocks laufen.

**Doku:** `.claude/commands/e2e-verify.md` (Schritt mit Probe-Aufruf und Lesart der drei Ergebnisse), `docs/reference/gates_und_ratschen.md` (neues Untergate, Notausgang, Abgrenzung zu check-gregor20 2d).

**Nicht im Umfang:** Kopie der check-gregor20.sh-2d-Logik (bleibt in henemm-infra, Prod); Pruefkonto-DE-Ort mit Warnschalter auf Staging (Nebenbefund, eigenes Issue); Volllisten-Abgleich gegen die offizielle DWD-Zellliste (verworfen: 91 Kuestenkreise `1...` fehlen legitim, weil der Feed dort `9...`-Teilzellen nutzt, es braeuchte eine Abbildungstabelle).

## Expected Behavior

- **Input:** Aufzeichnung bzw. Live-Gesamtfeed der DWD-CAP-Warnungen; Aenderungssatz des Commits; Env `GZ_SKIP_WARNQUELLEN_PROBE`.
- **Output:** Liste unbekannter Warnzellen; Gate-Rueckgabe 0 (durchlassen, ggf. mit Warnung) oder 1 (Verdict verweigert, mit Zellliste).
- **Side effects:** Ein lesender HTTP-Abruf des DWD-Gesamtfeeds (ca. 4 MB) je `/e2e-verify`-Lauf, nur bei Beruehrung von `src/services/official_alerts/`. Keine Schreibzugriffe auf Nutzerdaten, keine Journal-Eintraege auf Staging, keine neuen Berechtigungen, keine neuen Abhaengigkeiten, keine geaenderten AppStorage-Schluessel.

## Acceptance Criteria

- **AC-1:** Given die Aufzeichnung des DWD-Warnfeeds vom 13.12.2026 in `tests/fixtures/dwd_cap/` / When `unknown_cells` auf die damit geparsten Warnungen angewendet wird / Then ist die Liste leer, und die Binnensee-Zelle `203464000` sowie Kuestenzellen `501...` gelten nicht als Zonen-Drift (Stand nach #3848).
  - Test: Echte Fixture-ZIP durch den echten Parser, Ergebnis leer; kein Mock.

- **AC-2:** Given Warnungen, in denen eine Zelle weder in der Zonenkarte steht noch zu den ausgenommenen Praefixen gehoert / When `unknown_cells` laeuft / Then wird genau diese Zelle (einmal, auch bei mehrfachem Vorkommen) gemeldet, und `_log_unknown_cells` schreibt weiterhin je Zelle einen Drift-Eintrag `unknown_warncell` wie vor der Aenderung.
  - Test: Fixture plus synthetisch ergaenzte Zelle `199999999`; Rueckgabe und Journal-Eintrag werden geprueft.

- **AC-3:** Given eine neu registrierte Warnquelle mit Zonenkarte, fuer die weder Aufzeichnung noch begruendete Ausnahme in der Abdeckungsliste steht / When der Meta-Test laeuft / Then schlaegt er fehl und nennt die Quelle, sodass eine neue Quelle nicht ohne Zonenabdeckungs-Nachweis in Produktion gehen kann. Fuer alle heute registrierten Quellen ist er gruen.
  - Test: Meta-Test gegen die echte Registrierung in `services.official_alerts`; Gegenprobe mit einer zusaetzlich registrierten Dummy-Quelle ohne Eintrag zeigt Rot.

- **AC-4:** Given der Aenderungssatz beruehrt `src/services/official_alerts/` und die Live-Probe findet im Gesamtfeed eine unbekannte Zelle / When `write_verdict` den Nachweis schreiben soll / Then wird das Verdict verweigert (Rueckgabe 1, kein Nachweis-Artefakt), die unbekannten Zellen stehen in der Fehlermeldung, und die Auslieferung ist geblockt (Ziel: ein Fehler wie #3848 wird vor dem Live-Gang gefangen).
  - Test: Gate mit injiziertem Probe-Ergebnis bzw. Fixture-Feed mit unbekannter Zelle und temporaerem Aenderungssatz; Rueckgabe 1 und Zellliste in stderr.

- **AC-5:** Given der Aenderungssatz beruehrt `src/services/official_alerts/` und der Gesamtfeed ist sauber / When `write_verdict` laeuft / Then laesst das Untergate durch (Rueckgabe 0) und der Nachweis wird geschrieben.
  - Test: Gate mit sauberem Probe-Ergebnis (Fixture-Feed vom 13.12.) und temporaerem Aenderungssatz; Rueckgabe 0.

- **AC-6:** Given der Aenderungssatz beruehrt `src/services/official_alerts/` nicht / When `write_verdict` laeuft / Then wird die Probe nicht ausgefuehrt und der Nachweis bleibt unbehindert, auch ohne Netz.
  - Test: Temporaerer Aenderungssatz ohne Bezug; Gate liefert 0 und startet keinen Abruf (Probe-Funktion nicht aufgerufen, geprueft ueber nicht erreichbare URL ohne Warnung).

- **AC-7:** Given der DWD-Feed ist nicht erreichbar oder liefert einen Fehler (Netz-/Abruffehler) / When das Untergate laeuft / Then erscheint eine laute Warnung, dass die Zonenpruefung nicht erbracht wurde, ohne den Nachweis zu blocken (Rueckgabe 0).
  - Test: Probe gegen eine nicht erreichbare URL; stderr enthaelt die Warnung, Rueckgabe 0.

- **AC-8:** Given das Probe-Modul ist nicht ladbar / When das Untergate laeuft / Then laeuft `write_verdict` mit Warnung durch (fail-soft, #1558 AC-8), ein kaputtes Gate sperrt nie alle Auslieferungen.
  - Test: Gate mit nicht vorhandenem Modulpfad; Rueckgabe 0, Warnung in stderr.

- **AC-9:** Given `GZ_SKIP_WARNQUELLEN_PROBE=1` ist gesetzt und die Probe wuerde eine unbekannte Zelle melden / When `write_verdict` laeuft / Then wird die Probe uebersprungen, laut als ungeprueft gewarnt und das Verdict nicht blockiert; jeder andere Wert (z. B. `0`, `true`) ist wirkungslos.
  - Test: Gate mit gesetzter/ungesetzter Variable und Befund-Probe; Rueckgabe 0 bzw. 1.

- **AC-10:** Given die Probe wird auf dem Server gegen den echten DWD-Feed ausgefuehrt / When `python3 .claude/tools/warnquellen_probe.py` laeuft / Then werden nur Hosts abgerufen, die in `egress_guard.INVENTORY` als `TEST_ACCESS` stehen (heute nur `dwd_cap`), Exit-Code und Ausgabe zeigen Befund je Quelle, und gesperrte Warn-Hosts werden nie angesprochen.
  - Test: Quellenauswahl der Probe gegen die echte `INVENTORY`; Test, dass kein BLOCKED-Host in der Auswahl steht.

## Scope

- **Im Umfang:** reine Funktion `unknown_cells` in `dwd_cap.py`; Offline-Abdeckungstest plus Meta-Test; Werkzeug `.claude/tools/warnquellen_probe.py`; Untergate `_warnquellen_probe_gate` in `staging_gate.write_verdict`; Doku in `e2e-verify.md` und `gates_und_ratschen.md`.
- **Nicht im Umfang:** Auswertung des Staging-Warn-Journals (Variante A, verworfen); Kopie der check-gregor20.sh-2d-Logik; Pruefkonto-DE-Ort mit Warnschalter (eigenes Issue); Live-Probe fuer auf Staging gesperrte Warn-Hosts; Volllisten-Abgleich gegen die offizielle DWD-Zellliste.
- **Aenderungssatz-Erkennung:** wie im Telegram-Untergate ueber `_e2e_paths._git_diff_names` (Commit-Diff gegen die Scope-Basis), nicht ueber den groben Scope-String; der Developer uebernimmt das bestehende Muster.

## Test Plan

- **Kern-Schicht (deterministisch, ohne Netz, ohne Mocks):** `tests/tdd/test_warnquellen_zonenabdeckung.py` deckt AC-1, AC-2, AC-3, AC-10 ab (echte Fixture-ZIP, echter Parser, echte Registrierung, echte `egress_guard.INVENTORY`).
- `tests/tdd/test_staging_gate_warnquellen_probe.py` deckt AC-4 bis AC-9 ab: Untergate mit injizierten Probe-Ergebnissen bzw. lokaler Fixture-URL (`file://` oder lokaler Server), nicht erreichbarer URL (z. B. `http://127.0.0.1:9/`), nicht vorhandenem Modulpfad, temporaerem Git-Repo als Aenderungssatz; Pruefung von Rueckgabe und stderr.
- **Mutations-Gegenprobe (Adversary):** Praefix-Ausnahme entfernen (AC-1 muss rot werden), Block bei Befund zu Warnung entschaerfen (AC-4 rot), Notausgang auf beliebigen Wert lockern (AC-9 rot), Pflicht-Bedingung entfernen (AC-6 rot).
- **Live:** in `/e2e-verify` dieses Workflows laeuft die Probe auf dem Server gegen den echten DWD-Feed (Aenderungssatz beruehrt `src/services/official_alerts/`); Ergebnis Exit 0 ist der Nutzernachweis.

## Definition of Done

- Alle ACs durch die genannten Tests belegt, zuerst rot (TDD), dann gruen; Kern-Schicht 100 % gruen.
- Adversary-Verdict VERIFIED inkl. Mutations-Gegenprobe.
- Live-Probe auf dem Server gegen den echten DWD-Feed mit Exit 0 im `/e2e-verify`-Lauf dieses Workflows; Nachweis-Artefakt geschrieben.
- Doku (`e2e-verify.md`, `gates_und_ratschen.md`) aktualisiert; Nebenbefund Pruefkonto-DE-Ort als eigenes Issue angelegt.
- Alle 6 CI-Checks gruen, gemerged, deployt, Prod-Selftest Exit 0, Issue #3852 geschlossen.

## Known Limitations

- Die Probe sieht nur den Feed-Stand des Pruefzeitpunkts; eine spaeter neu auftretende Zelle faengt weiter der Prod-Waechter (`check-gregor20.sh` 2d).
- Fuer alle anderen Warnquellen (zamg, meteoalarm, meteofrance ...) gibt es auf Staging keine Live-Probe (Hosts gesperrt); dort schuetzt nur der Offline-Test, sobald eine Aufzeichnung existiert. Fehlende Aufzeichnungen stehen als begruendete Ausnahmen in der Abdeckungsliste.
- Der Meta-Test erkennt "Quelle mit Zonenkarte" ueber das Zonen-Drift-Journal des Quellmoduls; eine Quelle ohne diesen Mechanismus wird nicht erfasst.
- Prod-Journal (`journal_read_error`, Frische-Logik) bleibt bei `check-gregor20.sh`.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue (Bezug ADR-0137 DWD direkt)
- **Rationale:** Werkzeug- und Testerweiterung innerhalb bestehender Entscheidungen (Egress-Guard #1348, Untergate-Muster #1558). Variante A (Staging-Journal) ist eine Abweichung vom Issue-Text, aber keine Rueckname einer ADR-Entscheidung; Begruendung steht im Purpose und in `docs/context/waechter-staging-journal-3852.md`.

## Changelog

- 2026-12-13: Initial spec created (Variante B + C, A verworfen)
