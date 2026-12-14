# Adversary Dialog — fix-3862-imac-zeitgrenzen
Spec: docs/specs/modules/macos_test_zeitgrenzen.md
Datum: 2026-12-14 (Adversary, Sonnet 5.5)

## Testlauf (Linux-Server, Worktree)
Aufruf: tests/tdd/test_3862_macos_zeitgrenzen.py, tests/tdd/test_dwd_thunder_parallel_fetch.py, tests/test_befehl_antwortzeit.py, rc=0, 84 Tests gruen (Vor-/Nachlauf identisch; Ausgabe: /tmp/claude-1000/s/296605425363/scratchpad/run.txt).

## Checkliste
- [x] **Input** PROVEN. Code reference: tests/conftest.py:991 (Zweig nur bei sys.platform == "darwin").
- [x] **Output** PROVEN fuer die Funktionsebene (tests/helpers/plattform_timeout.py:15-43, AC-1..5-Tests). Wirkung im Hook auf darwin nur indirekt: siehe F001/F002.
- [x] **Side effects** PROVEN. Code reference: tests/tdd/test_dwd_thunder_parallel_fetch.py:132 (request_queue_size = 128); AC-6-Test rot bei 5.
- [x] **AC-1** CONFIRMED. tests/helpers/plattform_timeout.py:17-18, Test test_ac1; M2a rot.
- [x] **AC-2** CONFIRMED. plattform_timeout.py:12,19, Test test_ac2; M1 rot.
- [x] **AC-3** CONFIRMED. plattform_timeout.py:17 (not sekunden), Test test_ac3; M6a rot.
- [x] **AC-4** CONFIRMED (Funktionsebene). plattform_timeout.py:22-43, Test test_ac4; M1, M2b, M3a, M4, M7 rot. pytest-timeout nimmt den vorangestellten Marker tatsaechlich: .venv/lib/python3.12/site-packages/pytest_timeout.py:392-394 `_get_item_settings` nutzt `item.get_closest_marker("timeout")`; `add_marker(append=False)` stellt den Marker vor die eigenen Marker, Marker-Werte schlagen CLI/Env/ini (Zeile 398-401: ini/Env nur bei timeout is None).
- [x] **AC-5** CONFIRMED. plattform_timeout.py:28-29; Test test_ac5 + Verdrahtungstest test_ac4_konftest_hook...; M2b rot.
- [x] **AC-6** CONFIRMED. Test test_ac6_server_nimmt_zwoelf...; M5 (Backlog 5) rot, auch auf Linux.
- [x] **AC-7** CONFIRMED. Schwelle 0,75 unveraendert (tests/test_befehl_antwortzeit.py:432ff, kein Diff), Test gruen.
- [ ] **AC-8** OFFEN, wird in Phase 7 auf dem iMac nachgewiesen (nicht auf Linux ausfuehrbar, kein Finding). — NACHGELAGERT

## Mutationstabelle (String-Ersetzung, Sicherung im Scratchpad bak/, nach jeder Mutation diff identisch)
| # | Mutation | Ergebnis |
|---|---|---|
| M1 | DARWIN_FAKTOR 3 -> 1 | rot: test_ac2, test_ac4 |
| M2a | darwin-Bedingung in skaliere_timeout invertiert | rot: test_ac1, test_ac2, test_ac4 |
| M2b | darwin-Bedingung in wende_plattform_timeouts_an invertiert | rot: test_ac4, test_ac5 |
| M3a | kwargs (method) verworfen | rot: test_ac4 |
| M4 | append=False -> True | rot: test_ac4 |
| M5 | Backlog 128 -> 5 | rot: test_ac6 (nur dieser) |
| M6a | 0/None-Schutz in skaliere_timeout entfernt | rot: test_ac3 |
| M6b | `if not wert: continue` in wende_plattform_timeouts_an entfernt | UEBERLEBT (F003) |
| M7 | global_timeout ignoriert (None) | rot: test_ac4 |
| M8 | darwin-Zweig in tests/conftest.py (Verdrahtung) deaktiviert | UEBERLEBT (F001) |

## Findings
Finding:
  ID: F001
  Severity: MEDIUM
  Category: anti_pattern
  Code reference: tests/conftest.py:991-998
  Description: Der darwin-Zweig im Hook laeuft nur auf macOS. Mutation M8 (Zweig tot) laesst alle 84 Tests gruen: kein Test prueft die Verdrahtung (getini -> Float-Parsing -> Aufruf mit sys.platform). Die Haupt-Zusicherung "Hook wirkt dort, wo der Nutzer ihn erreicht" ist nur auf dem iMac (AC-8) belegbar. Auch das Parsen `float(roh)` ist ungetestet.
  Spec requirement: AC-4 — "Collection-Hook wird mit simulierter Plattform darwin angewendet"
  Conflict: Getestet wird die Hilfsfunktion, nicht der Hook; die Plattform-Abfrage steht hartverdrahtet im Hook.
  Remediation: Hook-Rumpf in eine Funktion mit Plattform-Parameter auslagern (z. B. wende_plattform_timeouts_an_config(config, items, plattform) inkl. ini-Parsing) und per echtem Lauf (Pytester, kein Mock) mit plattform="darwin" pruefen, dass pytest-timeout den Wert 90/360 effektiv nimmt (pytest_timeout._get_item_settings). Alternativ als bewusstes Restrisiko dokumentieren und in AC-8 auf dem iMac mit einem Test pruefen, dessen Marker-Wert dort 90 ergibt.

Finding:
  ID: F002
  Severity: LOW
  Category: edge_case
  Code reference: tests/helpers/plattform_timeout.py:33-41
  Description: Positional uebergebene Marker-Argumente jenseits args[0] gehen verloren. pytest-timeout akzeptiert `@pytest.mark.timeout(10, "thread")` (pytest_timeout.py:434-437, method = args[1]); die Funktion liest nur args[0] und baut den Ersatzmarker ohne method: auf darwin faellt die Methode still auf den Default zurueck. Aktuell nutzt kein Test diese Form (grep ohne Treffer), daher latent.
  Spec requirement: AC-4 — "method bleibt erhalten"
  Conflict: Nur die kwargs-Form wird durchgereicht.
  Remediation: args[1:] mitnehmen (pytest.mark.timeout(skaliert, *marker.args[1:], **kwargs)) und Test mit positionalem method ergaenzen.

Finding:
  ID: F003
  Severity: LOW
  Category: edge_case
  Code reference: tests/helpers/plattform_timeout.py:40-41
  Description: Mutation M6b (Ueberspringen bei ausgeschalteter Grenze entfernen) ueberlebt: es gibt keinen Test von wende_plattform_timeouts_an mit global_timeout 0/None bzw. Marker 0. Verhalten ist aequivalent (skaliere_timeout(0/None) bleibt 0/None, ein timeout(None)-Marker faellt auf den Standard zurueck), ein timeout(0)-Marker wuerde aber ein ini-Timeout bewusst abschalten, was korrekt, aber ungeschuetzt ist.
  Spec requirement: AC-3 — "keine kuenstliche Grenze"
  Conflict: AC-3 ist nur an der reinen Funktion, nicht am Item-Weg geprueft.
  Remediation: Test: wende_plattform_timeouts_an([item], 0, "darwin") und ([item], None, "darwin") -> kein neuer Marker; Marker timeout(0) bleibt 0.

Finding:
  ID: F004
  Severity: LOW
  Category: edge_case
  Code reference: tests/conftest.py:995
  Description: Der Hook liest nur den ini-Wert (config.getini("timeout")). Ein `--timeout=N` auf der Kommandozeile bzw. PYTEST_TIMEOUT wird auf macOS vom vorangestellten Marker (ini x3) ueberstimmt, da Marker vor CLI/Env gelten (pytest_timeout.py:392-401). Der Volllauf-Weg nutzt `--timeout` nicht, daher kein akuter Schaden.
  Spec requirement: Expected Behavior — "macOS: globale Grenze verdreifacht"
  Conflict: Eine bewusst gesetzte kuerzere CLI-Grenze waere auf macOS wirkungslos.
  Remediation: Wirksamen Grundwert aus config._env_timeout (bzw. option timeout) nehmen oder Einschraenkung in der Spec dokumentieren.

## Dialog

### Runde 1
**Adversary:** Lauf gruen (84). Alle ACs gegen Code gelesen, Mutationen M1-M8 gefahren. Ueberlebende: M8 (Verdrahtung), M6b. Plugin-Quelltext geprueft: Marker wird ueber get_closest_marker gelesen und schlaegt ini/CLI/Env, damit wirkt der vorangestellte Marker tatsaechlich.
**Implementierer:** (nicht beteiligt, Kontextisolation)

### Runde 2
**Adversary:** Randfaelle: Klassen-/Modul-Marker (pytestmark = timeout(180)) werden ueber get_closest_marker korrekt als Grundwert genommen, der Item-Marker steht davor; positionale method-Form (F002); CLI-Override (F004); globaler Wert "0" -> float 0.0 -> uebersprungen, korrekt; leerer ini-String -> None, korrekt. Ein Simulations-Lauf der Verdrahtung mit gefaelschtem sys.platform wurde von der Sandbox abgelehnt und nicht umgangen; die Aussage zur Verdrahtung stuetzt sich auf Quelltext-Lektuere und M8.
**Implementierer:** (nicht beteiligt)

## Herkunft der Vorbedingungen
Alle Vorbedingungen (Zeitwerte 30/90/120/360, Plattformstrings, Backlog) stammen aus der Spec und dem Quelltext; keine Fremddaten.

## Runde 2

Lauf (benannte Dateien, test_3862 + test_dwd_thunder_parallel_fetch + test_befehl_antwortzeit): 91 Tests gruen, 0 rot. Sicherungskopien: /tmp/claude-1000/s/296605425363/scratchpad/bak/ (plattform_timeout.py, conftest.py). Nach jeder Mutation Wiederherstellung per String-Ersetzung bzw. Kopie, am Ende `diff` gegen die Sicherung: identisch. Kein git checkout/stash/reset.

### Beweis je Finding aus Runde 1

- F001 (darwin-Verdrahtung ungetestet): TEILWEISE geschlossen. Die Entscheidungslogik liegt jetzt in `wende_auf_config_an` und wird mit dem echten `request.config` auf "darwin" und "linux" getestet (test_f001_f004_config_weg_darwin, test_f001_config_weg_linux_unveraendert). Der Ein-Zeilen-Aufruf im conftest (tests/conftest.py:991-994) bleibt auf Linux strukturell unbeobachtbar: Mutationen "Aufruf entfernt" und "sys.platform durch 'linux' ersetzt" bleiben gruen. Das ist das vereinbarte Restrisiko; es ist dank der Verlagerung auf eine Zeile ohne eigene Plattformabfrage klein und gehoert in AC-8 (iMac-Volllauf, Phase 7). Als Restrisiko vertretbar, kein Finding. AC-8 offen, Phase 7 iMac.
- F002 (positionale Methode): GESCHLOSSEN. Mutation `args[1:]` verworfen -> test_f002_positionale_methode_bleibt rot. Plugin akzeptiert max. 2 positionale Argumente (pytest_timeout.py:431-437), `rest` bildet das korrekt ab.
- F003 (Abschalten am Item-Weg): GESCHLOSSEN. Mutation "Skip bei ausgeschalteter Grenze entfernt" -> test_f003_ausgeschaltet_ergaenzt_keinen_marker[0] rot; None-Check in skaliere_timeout entfernt -> test_ac3 rot. test_f003_marker_null_bleibt_null bleibt gruen (Marker 0 wird nicht angefasst, korrekt).
- F004 (--timeout/PYTEST_TIMEOUT/ini): NUR ZUR HALFTE GESCHLOSSEN. Die Funktion `ermittle_grundwert` implementiert die Vorrangfolge korrekt (Abgleich mit get_env_settings des Plugins). Die Tests belegen aber nur den ini-Zweig (siehe F005).

### Tautologie-Pruefung F004-Tests

`_erwarteter_grundwert` im Test ist eine unabhaengige Nachimplementierung (nicht dieselbe Funktion), also formal kein Selbstorakel. Wirkung aber vergleichbar: im regulaeren Lauf sind weder `--timeout` noch `PYTEST_TIMEOUT` gesetzt, daher durchlaeuft Orakel wie Pruefling nur den ini-Zweig (Grundwert 30). Die Vorrangfolge selbst bleibt ungeprueft (F005).

### Mutationstabelle

| # | Mutation | Ergebnis |
|---|---|---|
| R1-M1 | DARWIN_FAKTOR 3 -> 2 | rot (test_ac2_darwin_verdreifacht) |
| R1-M2 | Guard `plattform != "darwin"` in wende_plattform_timeouts_an entfernt | rot (test_ac5_linux_laesst_marker_unveraendert) |
| R1-M3 | Skip bei ausgeschalteter Grenze (`if not wert: continue`) entfernt | rot (test_f003_..[0]) |
| R1-M4 | `not sekunden` in skaliere_timeout entfernt | rot (test_ac3) |
| R1-M5 | kwargs `method` weglassen bzw. args[1:] verworfen | rot (test_f002_positionale_methode_bleibt) |
| R1-M6 | ini-Zweig in ermittle_grundwert -> None | rot (test_f001_f004_config_weg_darwin) |
| R1-M7 | Conftest-Aufruf entfernt (frueher M8) | GRUEN, strukturell unbeobachtbar auf Linux; Restrisiko AC-8 |
| R2-M1 | Aufruf im conftest entfernt (`pass`) | GRUEN, wie R1-M7 |
| R2-M2 | conftest: `sys.platform` fest "linux" | GRUEN, wie R1-M7 |
| R2-M3 | `if plattform != "darwin": return` in wende_auf_config_an entfernt | GRUEN, aequivalent: der gleiche Guard steht doppelt in wende_plattform_timeouts_an (R1-M2 dort rot) |
| R2-M4 | Vorrangfolge vertauscht (ini vor --timeout) | GRUEN -> F005 |
| R2-M5 | `--timeout`-Zweig -> None | GRUEN -> F005 |
| R2-M6 | `PYTEST_TIMEOUT`-Zweig -> None | GRUEN -> F005 |
| R2-M7 | `kwargs.pop("timeout", None)` entfernt | GRUEN -> F006 |
| R2-M8 | Leerstring nicht als None behandeln | GRUEN -> F005 (Teil) |

### Neue Findings

```
Finding:
  id: F005
  severity: LOW
  category: edge_case
  description: Die Vorrangfolge --timeout > PYTEST_TIMEOUT > ini in ermittle_grundwert ist nur im ini-Zweig getestet. Entfernen des --timeout- oder PYTEST_TIMEOUT-Zweigs, Vertauschen der Reihenfolge und die Leerstring-Behandlung lassen alle Tests gruen.
  evidence: tests/helpers/plattform_timeout.py:58-66; Mutationen R2-M4/M5/M6/M8 gruen; Test tests/tdd/test_3862_macos_zeitgrenzen.py:200-223 (Orakel prueft im Normallauf nur ini = 30)
  remediation: Unit-Test von ermittle_grundwert mit einem Config-Stub (getoption/getini) und monkeypatch.setenv("PYTEST_TIMEOUT"): (a) --timeout=7 und ini 30 -> 7, (b) nur Env 9 -> 9, (c) Leerstring -> ini, (d) alles leer -> None.

Finding:
  id: F006
  severity: LOW
  category: edge_case
  description: Die Form `@pytest.mark.timeout(timeout=N)` (nur kwargs) ist ungetestet; ohne `kwargs.pop("timeout")` entstuende `timeout(skaliert, timeout=N)` und pytest-timeout wirft TypeError "Multiple values". Im Repo ist die Form ungenutzt (grep ohne Treffer), daher latent.
  evidence: tests/helpers/plattform_timeout.py:42; Mutation R2-M7 gruen; Plugin pytest_timeout.py:430-431
  remediation: Test mit Item `timeout(timeout=120)` auf darwin -> Marker args (360,), kwargs ohne "timeout".
```

### Code reference je geaenderter Datei

- Code reference: tests/helpers/plattform_timeout.py:24-48 (wende_plattform_timeouts_an, args[1:] bei Zeile 35), :58-66 (ermittle_grundwert), :69-73 (wende_auf_config_an)
- Code reference: tests/conftest.py:991-994 (Aufruf `wende_auf_config_an(config, items, sys.platform)`)
- Code reference: tests/tdd/test_3862_macos_zeitgrenzen.py:182-257 (sechs neue Tests F001-F004)
- Code reference: tests/tdd/test_dwd_thunder_parallel_fetch.py (geaendert, im Lauf gruen; Server-Warteschlange AC-6 unveraendert gegen Runde 1)

### Bewertung AC-8 / Restrisiko

Die conftest-Verdrahtung ist auf Linux nicht beobachtbar; die Entscheidungslogik ist vollstaendig in testbare Funktionen verlagert, die Zeile im Hook enthaelt keine eigene Logik. Das Restrisiko ist vertretbar, solange AC-8 (iMac-Volllauf in Phase 7) tatsaechlich laeuft: **AC-8 offen, Phase 7 iMac.** Besteht dieser Lauf nicht, ist die Wirkung unbewiesen.

## Runde 3 (Nachpruefung F005/F006)

Lauf (benannte Dateien test_3862 + test_dwd_thunder_parallel_fetch + test_befehl_antwortzeit): rc=0, 97 Tests gruen. Produktionscode unveraendert (`diff` gegen Sicherung im Scratchpad nach allen Mutationen: identisch; kein git checkout/stash/reset).

Pruefung `_FesteConfig` (tests/tdd/test_3862_macos_zeitgrenzen.py:265-277): echtes Testdatenobjekt, keine Mock/patch-Verwendung; es liefert nur feste Werte ueber dieselbe Schnittstelle (getoption/getini), die `ermittle_grundwert` an der echten pytest-Config nutzt. Die Umgebung wird mit monkeypatch.setenv/delenv gesetzt (Verbraucher liest os.environ direkt, daher wirkt der Patch). Orakel sind feste Literalwerte (7.0/8.0/9.0/None), keine Nachimplementierung: nicht tautologisch.

| Mutation | Ergebnis |
|---|---|
| Option und Umgebung vertauscht | rot (test_f005 [7-8-9-7.0]) |
| Umgebung und ini vertauscht | rot (test_f005 [None-8-9-8.0]) |
| ini zuerst | rot (2 Faelle) |
| `--timeout`-Zweig entfernt | rot (test_f005) |
| `PYTEST_TIMEOUT`-Zweig entfernt | rot (test_f005) |
| ini-Zweig entfernt | rot (2, u. a. test_f001_f004_config_weg_darwin) |
| Leerstring nicht als None | rot (test_f005 Leerstring-Fall, 2 rot) |
| `kwargs.pop("timeout")` entfernt | rot (test_f006_kwarg_form_wird_skaliert) |
| `args[1:]` verworfen (Gegenprobe) | rot (test_f002) |

Alle neun Mutationen rot; F005 und F006 sind geschlossen. Keine neuen Findings.

- Code reference: tests/helpers/plattform_timeout.py:58-66 (ermittle_grundwert), :42 (kwargs.pop), :35 (args[1:])
- Code reference: tests/tdd/test_3862_macos_zeitgrenzen.py:265-277 (_FesteConfig), :292-301 (test_f005), :305-319 (test_f006)
- Code reference: tests/conftest.py:991-994 (Verdrahtung, Restrisiko)

Restrisiko: Der Aufruf im conftest ist auf Linux strukturell unbeobachtbar (Mutationen "Aufruf entfernt"/"Plattform fest linux" bleiben gruen). AC-8 (iMac-Volllauf in Phase 7) deckt es ab und ist **offen bis Phase 7 auf dem iMac**.

## Verdict
VERDICT: VERIFIED — F001-F006 geschlossen, 97 Tests gruen, alle Mutationen rot; ausdrückliches Restrisiko: conftest-Verdrahtung auf Linux unbeobachtbar, abgedeckt durch AC-8 (iMac-Volllauf Phase 7, offen).

## Geprüfte Dateien

- sha256:374de99093d00163bb838f7f4f2f69d6a0567ace13a725c4ae9b0b7c661909ba  tests/conftest.py
- sha256:c7a53aacb57ef5fdebea79272375eb8740aaad75dac68a43538456d793f3f37c  tests/helpers/plattform_timeout.py

## Prüfbasis

- base: e97accc9887fa47edc2b35cf1245e570944058af
- blob:6b40352fca1401d642fce0a5622eb93c1d371fcf  tests/conftest.py
- blob:a716688bd111c89ff6681d02c76b961d6f49c8d1  tests/helpers/plattform_timeout.py
- fp:628a7c17b4e6f7f3e72735b0fc5e51a14ee4ad0ee067aaf51aa703bd9a8e4ae7  tests/conftest.py
- fp:a5764543809f3cce862f30484a259259c4444c86f243aeeb57a315d43e99a1ad  tests/helpers/plattform_timeout.py

## Geprüfte Dateien

- sha256:374de99093d00163bb838f7f4f2f69d6a0567ace13a725c4ae9b0b7c661909ba  tests/conftest.py
- sha256:c7a53aacb57ef5fdebea79272375eb8740aaad75dac68a43538456d793f3f37c  tests/helpers/plattform_timeout.py

## Prüfbasis

- base: e97accc9887fa47edc2b35cf1245e570944058af
- blob:6b40352fca1401d642fce0a5622eb93c1d371fcf  tests/conftest.py
- blob:a716688bd111c89ff6681d02c76b961d6f49c8d1  tests/helpers/plattform_timeout.py
- fp:628a7c17b4e6f7f3e72735b0fc5e51a14ee4ad0ee067aaf51aa703bd9a8e4ae7  tests/conftest.py
- fp:a5764543809f3cce862f30484a259259c4444c86f243aeeb57a315d43e99a1ad  tests/helpers/plattform_timeout.py

## Freigabe trotz AMBIGUOUS

Begruendung (Orchestrator): Der Offline-Volllauf ueber qa_gate --run endete mit Exit 0; die Fortschrittsmarker in test-run-output.txt zeigen 30616 bestanden, 25 skipped, 7 xfailed, 1 xpassed, 0 F, 0 E. AMBIGUOUS entsteht allein, weil pytest im grossen xdist-Lauf seit dem qa_gate.test_command vom 13.12. (#3840) keine Summenzeile mehr ausgibt; derselbe Befund bei #3856. Inhaltlich hat der Adversary nach drei Runden VERIFIED gesetzt (F001-F006 geschlossen, alle Mutationen rot), AC-8 ist nachgelagert (iMac-Volllauf). Ursache der fehlenden Summenzeile: #3863.

(workflow.py override-ambiguous, 2026-12-14T12:59:29)

## Geprüfte Dateien

- sha256:374de99093d00163bb838f7f4f2f69d6a0567ace13a725c4ae9b0b7c661909ba  tests/conftest.py
- sha256:c7a53aacb57ef5fdebea79272375eb8740aaad75dac68a43538456d793f3f37c  tests/helpers/plattform_timeout.py

## Prüfbasis

- base: e97accc9887fa47edc2b35cf1245e570944058af
- blob:6b40352fca1401d642fce0a5622eb93c1d371fcf  tests/conftest.py
- blob:a716688bd111c89ff6681d02c76b961d6f49c8d1  tests/helpers/plattform_timeout.py
- fp:628a7c17b4e6f7f3e72735b0fc5e51a14ee4ad0ee067aaf51aa703bd9a8e4ae7  tests/conftest.py
- fp:a5764543809f3cce862f30484a259259c4444c86f243aeeb57a315d43e99a1ad  tests/helpers/plattform_timeout.py
