# Adversary Dialog — fix-3880-testrobustheit
Spec: docs/specs/fast/fix-3880-testrobustheit.md
Datum: 2026-12-16 07:15

## Checkliste
- [x] **AC-1:** Given der Server antwortet dreimal sofort mit 429 / When das Bot-Menü geprüft wird / Then ist die Ereignisfolge exakt Anfrage, Pause 0,2 s, Anfrage, Pause 0,4 s, Anfrage, ohne Pause davor oder danach.
- [x] **AC-2:** Given eine Mutation der Wiederholung (Pause vor dem ersten Versuch, keine Verdopplung, zusätzliche Pause am Ende) / When der Pausentest läuft / Then wird er in jedem der drei Fälle rot.
- [x] **AC-3:** Given eine Plugin-Liste mit mehreren Einträgen / When der Setup-Block in bash und in zsh läuft / Then nennt er genau den Pfad des Eintrags für den Nutzer und `deploy-config` meldet `DEPLOY_CONFIGURED=yes`.
- [x] **AC-4:** Given eine Mutation des Setup-Blocks, die einen falschen Pfad wählt / When der Setup-Test läuft / Then wird er in jeder vorhandenen Shell rot.
- [x] **AC-5:** Given künstliche CPU-Last und ein Wechsel des installierten Plugin-Pfads mitten im Lauf / When beide Tests wiederholt laufen / Then sind alle Durchläufe grün, ohne Überspringen, Wiederholen bei Rot oder hochgesetzte Zeitgrenzen.

## Dialog

### Runde 1
**Adversary:** Diff gegen Spec gelesen; Belege (red-old-state, green-targeted, mutationen, green-unter-last) nachgelesen, Tests selbst gelaufen: beide Dateien gruen (41 passed, 1 skipped = zsh fehlt; docs/artifacts/fix-3880-testrobustheit/adversary-run1.txt).
Eigene Mutationen (String-Ersetzung am echten Quelltext, externe Sicherung /tmp/claude-1000/s/824569897273/scratchpad/adv, danach `cmp` identisch + sha256 gleich):
- M1 Verdopplung falsch (`2**(attempt-1)`): ROT [0.4, 0.8]
- M2 erste Pause entfaellt (`attempt > 2`): ROT
- M3 Pause ueber `threading.Event().wait` statt time.sleep (bekannte Grenze, Pause wandert ab): ROT, Folge ohne Pausen
- M5 zusaetzliche Pause 0,01 s im 429-Zweig: ROT
- N1 Setup-Block waehlt scope=project: ROT (bash)
- N2 Plugin-Schluessel-Filter entfernt (fremdes Plugin): ROT
- N3 Scope-Auswahl ersetzt durch v[0]: ROT
- N4 Fallback .claude/hooks statt Plugin-Pfad: ROT
- N5 aequivalente Mutation (`; :`): GRUEN, wie erwartet (Kontrolle, Test nicht ueberstreng)
Code reference: tests/tdd/test_selftest_bot_menu_retry.py:459-478 (Ereignisfolge, Zeile 478), tests/tdd/test_workflow_deploy_status_sidebar.py:162-196 (eigenes HOME, Zeilen 189-196).
#3483 (F005, Pause vor erstem Abruf unter 0,15-s-Schranke): in mutationen.txt (a2) 0,1-s-Pause vor Versuch 1 mit neuem Test ROT, mit altem Test GRUEN; selbst bestaetigt durch M2-Gegenstueck (Reihenfolge exakt). Befund ausgeschlossen, auch bei beliebig kleiner Pause, weil die Folge exakt verglichen wird.
Wandzeit-Abhaengigkeit: keine time.monotonic-Pruefung mehr; MENU_TIMEOUT=60 per monkeypatch.
**Implementierer:** (nicht beteiligt, Adversary-Kontextisolation)

### Runde 2
**Adversary:** Gezielt versucht zu widerlegen:
- AC-5: green-unter-last.txt zeigt 20/20 gruen unter Last mit Umschalter A->B; red-old-state zeigt, dass der alte Stand unter derselben Probe rot wird (Exit 1, Pfad B). Test liest nur das eigene HOME, die echte Liste wird nicht mehr beruehrt. Keine skip/retry/rerun im Diff, kein hochgesetztes Limit ausser MENU_TIMEOUT=60 (Zeitlimit je Versuch, vom Spec ausdruecklich so vorgesehen; kein Zeitgrenzen-Anstieg einer Zusicherung).
- Restabhaengigkeit: `WORKFLOW_PY` wird beim Import fixiert und zur Testzeit per copytree (4 MB) kopiert. Verschwindet der Cache-Ordner dieser Plugin-Version zwischen Import und Test (Plugin-Update loescht alte Version), schlaegt copytree fehl: kleines Restrisiko, siehe F001.
- zsh: nicht installiert, AC-3/AC-4 nur fuer bash bewiesen; zsh-Pruefung ist laut Auftrag getrennt. Test skippt dann (`pytest.skip`), kein stilles Gruen.
- Spec-Abweichung geprueft: AC-3 verlangt "genau den Pfad des Eintrags fuer den Nutzer": Zeile 195 vergleicht exakt `str(hooks)`; Eintraege "projekt" (scope project) steht vorne, Ordner existiert, damit kein Fallback maskiert. In Ordnung.
**Implementierer:** (nicht beteiligt)

### Nachtrag zsh (Orchestrator, nicht Adversary)
Der Adversary hatte AC-3/AC-4 mit [~] markiert (zsh fehlt auf dem Server). Danach auf macOS mit echter zsh nachgeholt, Ausgabe in zsh-macos.txt: neuer Stand bash und zsh gruen, Mutationen v[0] und beliebiges erstes Plugin in beiden Shells rot. Haken deshalb auf [x] gesetzt.

## Befunde
- id: F001
  severity: LOW
  category: edge_case
  evidence: Code reference: tests/tdd/test_workflow_deploy_status_sidebar.py:44 (WORKFLOW_PY beim Import fixiert) und :169 (`shutil.copytree(WORKFLOW_PY.parent, ...)`). Wird der Plugin-Cache-Ordner nach dem Import entfernt, schlaegt der Test mit FileNotFoundError statt gruen.
  remediation: copytree bei FileNotFoundError mit pytest.skip beantworten oder Plugin-Hooks beim Import in eine Sitzungs-Kopie legen. Kein Blocker: Fenster minimal (Import bis Testlauf), in green-unter-last 20/20 nicht aufgetreten.
- id: F002
  severity: LOW
  category: edge_case
  evidence: Code reference: tests/tdd/test_selftest_bot_menu_retry.py:466-477. Pausen ausserhalb von `ps.time.sleep` (z. B. asyncio/Event.wait) sieht der Test nur indirekt (M3 zeigt: fehlt die erwartete Pause, rot; eine zusaetzliche daneben bliebe unsichtbar). In Spec als bekannte Grenze dokumentiert.
  remediation: keine, dokumentiert.
- Hinweis: zsh auf diesem Server nicht vorhanden; zsh-Teil von AC-3/AC-4 offen (getrennt zu pruefen).

## Herkunft der Vorbedingungen
Eigenes HOME und Plugin-Kopie entstehen im Test selbst (tmp_path); nicht aus der Umgebung. Die Pausen sind angeforderte Werte, keine gemessene Zeit.

## Verdict
VERDICT: VERIFIED (bash vollstaendig; zsh-Teil von AC-3/AC-4 mangels zsh offen und getrennt zu pruefen)

## Geprüfte Dateien

- sha256:f95954357e10caf4011702fa691de704dda761b065d53f991b609c410df1b76c  tests/tdd/test_selftest_bot_menu_retry.py

## Prüfbasis

- base: 6aa46855571972e99aee5751e1b6bb4ec0301c9c
- blob:9101d73c8569a526a6c9a4735ff1ac1d93534bb2  tests/tdd/test_selftest_bot_menu_retry.py
- fp:edcf55004bfdc65a54272e2243ef616cc24e61ee3b9238833e783242452b7f24  tests/tdd/test_selftest_bot_menu_retry.py

## Geprüfte Dateien

- sha256:f95954357e10caf4011702fa691de704dda761b065d53f991b609c410df1b76c  tests/tdd/test_selftest_bot_menu_retry.py

## Prüfbasis

- base: 6aa46855571972e99aee5751e1b6bb4ec0301c9c
- blob:9101d73c8569a526a6c9a4735ff1ac1d93534bb2  tests/tdd/test_selftest_bot_menu_retry.py
- fp:edcf55004bfdc65a54272e2243ef616cc24e61ee3b9238833e783242452b7f24  tests/tdd/test_selftest_bot_menu_retry.py
