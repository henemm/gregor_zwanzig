# Adversary Dialog — waechter-staging-journal-3852
Spec: docs/specs/modules/warnquellen_zonenabdeckung.md
Datum: 2026-12-13 13:02

## Checkliste
- [x] **Input:** Aufzeichnung bzw. Live-Gesamtfeed der DWD-CAP-Warnungen; Aenderungssatz des Commits; Env `GZ_SKIP_WARNQUELLEN_PROBE`.
- [x] **Output:** Liste unbekannter Warnzellen; Gate-Rueckgabe 0 (durchlassen, ggf. mit Warnung) oder 1 (Verdict verweigert, mit Zellliste).
- [x] **Side effects:** Ein lesender HTTP-Abruf des DWD-Gesamtfeeds (ca. 4 MB) je `/e2e-verify`-Lauf, nur bei Beruehrung von `src/services/official_alerts/`. Keine Schreibzugriffe auf Nutzerdaten, keine Journal-Eintraege auf Staging, keine neuen Berechtigungen, keine neuen Abhaengigkeiten, keine geaenderten AppStorage-Schluessel.
- [x] **AC-1:** Given die Aufzeichnung des DWD-Warnfeeds vom 13.12.2026 in `tests/fixtures/dwd_cap/` / When `unknown_cells` auf die damit geparsten Warnungen angewendet wird / Then ist die Liste leer, und die Binnensee-Zelle `203464000` sowie Kuestenzellen `501...` gelten nicht als Zonen-Drift (Stand nach #3848).
- [x] **AC-2:** Given Warnungen, in denen eine Zelle weder in der Zonenkarte steht noch zu den ausgenommenen Praefixen gehoert / When `unknown_cells` laeuft / Then wird genau diese Zelle (einmal, auch bei mehrfachem Vorkommen) gemeldet, und `_log_unknown_cells` schreibt weiterhin je Zelle einen Drift-Eintrag `unknown_warncell` wie vor der Aenderung.
- [x] **AC-3:** Given eine neu registrierte Warnquelle mit Zonenkarte, fuer die weder Aufzeichnung noch begruendete Ausnahme in der Abdeckungsliste steht / When der Meta-Test laeuft / Then schlaegt er fehl und nennt die Quelle, sodass eine neue Quelle nicht ohne Zonenabdeckungs-Nachweis in Produktion gehen kann. Fuer alle heute registrierten Quellen ist er gruen.
- [x] **AC-4:** Given der Aenderungssatz beruehrt `src/services/official_alerts/` und die Live-Probe findet im Gesamtfeed eine unbekannte Zelle / When `write_verdict` den Nachweis schreiben soll / Then wird das Verdict verweigert (Rueckgabe 1, kein Nachweis-Artefakt), die unbekannten Zellen stehen in der Fehlermeldung, und die Auslieferung ist geblockt (Ziel: ein Fehler wie #3848 wird vor dem Live-Gang gefangen).
- [x] **AC-5:** Given der Aenderungssatz beruehrt `src/services/official_alerts/` und der Gesamtfeed ist sauber / When `write_verdict` laeuft / Then laesst das Untergate durch (Rueckgabe 0) und der Nachweis wird geschrieben.
- [x] **AC-6:** Given der Aenderungssatz beruehrt `src/services/official_alerts/` nicht / When `write_verdict` laeuft / Then wird die Probe nicht ausgefuehrt und der Nachweis bleibt unbehindert, auch ohne Netz.
- [x] **AC-7:** Given der DWD-Feed ist nicht erreichbar oder liefert einen Fehler (Netz-/Abruffehler) / When das Untergate laeuft / Then erscheint eine laute Warnung, dass die Zonenpruefung nicht erbracht wurde, ohne den Nachweis zu blocken (Rueckgabe 0).
- [x] **AC-8:** Given das Probe-Modul ist nicht ladbar / When das Untergate laeuft / Then laeuft `write_verdict` mit Warnung durch (fail-soft, #1558 AC-8), ein kaputtes Gate sperrt nie alle Auslieferungen.
- [x] **AC-9:** Given `GZ_SKIP_WARNQUELLEN_PROBE=1` ist gesetzt und die Probe wuerde eine unbekannte Zelle melden / When `write_verdict` laeuft / Then wird die Probe uebersprungen, laut als ungeprueft gewarnt und das Verdict nicht blockiert; jeder andere Wert (z. B. `0`, `true`) ist wirkungslos.
- [x] **AC-10:** Given die Probe wird auf dem Server gegen den echten DWD-Feed ausgefuehrt / When `python3 .claude/tools/warnquellen_probe.py` laeuft / Then werden nur Hosts abgerufen, die in `egress_guard.INVENTORY` als `TEST_ACCESS` stehen (heute nur `dwd_cap`), Exit-Code und Ausgabe zeigen Befund je Quelle, und gesperrte Warn-Hosts werden nie angesprochen.

## Dialog

### Runde 1
**Adversary:** Testlauf 39 passed (docs/artifacts/waechter-staging-journal-3852/adversary-testlauf.txt). Mutationen je per String-Ersetzung, Original danach identisch (diff gegen Sicherung, git diff --stat leer):
a Praefix-Ausnahme (beide einzeln und komplett) -> AC-1/2/3/10 rot; b Block->Warnung -> AC-4 + AC-9 rot; c Notausgang gelockert -> AC-9 rot; d Pflicht-Bedingung entfernt -> AC-6 rot (inkl. write_verdict-Test); e TEST_ACCESS-Filter -> AC-10 rot; f ImportError-Rueckfall -> Interpreter-Tests rot; g Aufruf in write_verdict entfernt -> write_verdict-Tests rot; h None-konservativ -> rot; i Abruffehler still -> AC-7 rot; j Ladefehler werfen -> AC-8 rot; k Dedupe -> AC-2 rot.
Live: `uv run python .claude/tools/warnquellen_probe.py` -> dwd_cap ok, Exit 0. Systempython3 direkt: ModuleNotFoundError httpx (dokumentiert; Gate faengt per Unterprozess ab).
**Implementierer:** Alle Mutationen gefangen; Belege:
Code reference: src/services/official_alerts/dwd_cap.py:151 (unknown_cells, Praefix-Ausnahme und Dedupe; AC-1/AC-2)
Code reference: src/services/official_alerts/dwd_cap.py:164 (_log_unknown_cells ruft unknown_cells; AC-2)
Code reference: .claude/hooks/staging_gate.py:358 (_beruehrt_warnquellen, None gilt als beruehrt; AC-4/AC-6)
Code reference: .claude/hooks/staging_gate.py:421 (_warnquellen_probe_ausfuehren, fail-soft und Unterprozess-Rueckfall; AC-7/AC-8)
Code reference: .claude/hooks/staging_gate.py:435 (_warnquellen_probe_gate, Block bei Befund; AC-4/AC-5)
Code reference: .claude/hooks/staging_gate.py:446 (Notausgang exakt "1"; AC-9)
Code reference: .claude/hooks/staging_gate.py:631 (Aufruf in write_verdict; Mutation g)
Code reference: .claude/tools/warnquellen_probe.py:41 (probe_sources, nur TEST_ACCESS; AC-10)

### Runde 2
**Adversary:** Vorbestehende Fehler (13 Tests in test_staging_gate/test_ci_prod_gate/test_e2e_nachweis_transport) entsprechen der Vorgabe; Mode-A-Ursache ist das Frontend-Browser-Gate (fehlende Zugangsdaten), nicht das neue Untergate. Restbefund F001 (LOW): neue TEST_ACCESS-Quelle ohne _CHECKS-Eintrag wird in probe() still uebergangen.
**Implementierer:** Vorbestehende Fehler bestaetigt, unabhaengig von dieser Aenderung. F001 (LOW) wird als Nebenbefund in einem eigenen Issue erfasst; heute folgenlos (dwd_cap einzige TEST_ACCESS-Quelle).
Code reference: .claude/tools/warnquellen_probe.py:74 (probe, F001)

## Findings

```json
[{"id": "F001", "severity": "LOW", "category": "edge_case", "description": "Neue TEST_ACCESS-Quelle ohne _CHECKS-Eintrag wird in probe() still uebergangen", "evidence": ".claude/tools/warnquellen_probe.py:74", "remediation": "Warnung oder Test, dass jede TEST_ACCESS-Quelle einen Pruefeintrag hat"}]
```

## Herkunft der Vorbedingungen

Keine Nutzer-Vorbedingungen: Probe-Gate wird vom Werkzeug selbst ausgeloest (Aenderungssatz), Feed ist der oeffentliche DWD-Gesamtfeed.

## Verdict

VERDICT: VERIFIED

## Geprüfte Dateien

- sha256:a590779c4f714b8f300efba20eb9a49009a9dfb7e18b2eb653bb44619ac5df89  .claude/hooks/staging_gate.py
- sha256:dfaabb57c2be45d5b3f071544c12f307a6d761ed7da6934abc656b680d6b6af1  .claude/tools/warnquellen_probe.py
- sha256:825cbd71789b3f205e4741df0c198a05399de207861aec2b9615138e1bbe9c7a  src/services/official_alerts/dwd_cap.py

## Prüfbasis

- base: 05fd3a2f733b0719c7fe27e100ba1afb18a6016f
- blob:cfa756f743d335fe6bfaaeabce51a7f7df0a4601  .claude/hooks/staging_gate.py
- blob:e7dd961404baa2f8a3e4f32cc8eb3a1f2f91d8f7  .claude/tools/warnquellen_probe.py
- blob:f78e3307f92a0b257082e3f3179568cf632a2000  src/services/official_alerts/dwd_cap.py
- fp:718101487e978603618a470b19cbeee1792acbe0fc0347478e239a917cd394b4  .claude/hooks/staging_gate.py
- fp:0396d4bea83730c6080926bd4818a175fb82ed626aa46cc4ce738d40f1c8df7f  .claude/tools/warnquellen_probe.py
- fp:cb718c51358ba10d68e0944c7a046c4ac1b45349c1e2bb6f14256d7129cecf79  src/services/official_alerts/dwd_cap.py
