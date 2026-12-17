# Adversary Dialog — gewitter-bei-openmeteo-ausfall-3892
Spec: docs/specs/modules/fix_3892_gewitter_openmeteo_ausfall.md
Datum: 2026-12-16 21:52

## Checkliste
- [x] **Input:** Vorhersageabruf für einen Ort, bei dem Open-Meteo vollständig ausfällt (alle Modelle 5xx/Timeout) und `direct_provider_for` einen Direktanbieter nennt.
  - Beleg: `tests/unit/test_gewitter_bei_openmeteo_ausfall.py` (Open-Meteo 503 via `_total_outage_seam`), Code reference: src/providers/openmeteo.py:1221-1245
- [x] **Output:** Grundvorhersage vom Direktanbieter, vollständig; Gewittersignale wie im Regelbetrieb (Primärquelle, bei Ausfall Vertretung, bei Doppelausfall Hinweis „Gewitterdaten fehlen“).
  - Beleg: AC-1..AC-6 gruen, `_assert_grundvorhersage` (24 Stunden, keine Luecken, `cross_provider_total_outage`); Mutationen M1/M2/M10/M12 rot
- [x] **Side effects:** Journalzeilen `thunder` (`ok` / `fallback` / `unavailable`); zusätzliche Netzabrufe an die Gewitterquelle bei Totalausfall.
  - Beleg: Journal-Asserts in AC-1/2/3/5/7; M7/M16 rot; zusaetzliche Abrufe an `de`/`fr`/`eu` gezaehlt (AC-1 `_gewitterabrufe`, AC-6 `len(abrufe)==2`)
- [x] **AC-1:** Given Open-Meteo ist komplett ausgefallen und ein Ort in Deutschland wird abgefragt, der DWD liefert / When die Vorhersage geholt wird / Then stehen die Gewitterwerte in der Vorhersage und das Journal meldet die Gewitterquelle als `ok`, ohne Ausfallhinweis.
  - Beleg: Test gruen; M1, M2, M7, M10, M11, M12 rot
- [x] **AC-2:** Given Open-Meteo ist komplett ausgefallen, ein Ort in Deutschland, die DWD-Gewitterquelle ist tot, die Ersatzquelle `eu_direct` liefert / When die Vorhersage geholt wird / Then stammen die Gewitterwerte aus der Ersatzquelle und E-Mail und Telegram-Langform tragen den Ersatzquellen-Hinweis.
  - Beleg: Test gruen; M1, M4, M8, M16, M18 rot
- [x] **AC-3:** Given Open-Meteo ist komplett ausgefallen und beide Gewitterquellen fallen aus (Deutschland und Korsika) / When die Vorhersage geholt wird / Then erscheint der Hinweis, dass Gewitterdaten fehlen, die Grundvorhersage bleibt vollständig und der bestehende Hinweis zum Ausfall der Grundvorhersage bleibt erhalten.
  - Beleg: Test gruen (berlin, korsika); M5, M9, M17 rot
- [x] **AC-4:** Given Open-Meteo ist komplett ausgefallen, Korsika, `fr_direct` liefert die Grundvorhersage samt Gewitterwerten / When die Vorhersage geholt wird / Then bleiben die Werte unverändert und die Gewitterquelle wird nicht ein zweites Mal abgefragt.
  - Runde 3: nachgebessert; M3 jetzt rot (`(69, ['ok']) == (48, [])`), Zaehler und Journal bewachen den Doppelabruf
- [x] **AC-5:** Given Open-Meteo ist komplett ausgefallen, Korsika, `fr_direct` ist für die Gewitterdaten tot, `eu_direct` liefert / When die Vorhersage geholt wird / Then stammen die Gewitterwerte aus der Ersatzquelle und E-Mail und Telegram-Langform tragen den Ersatzquellen-Hinweis.
  - Beleg: Test gruen; M1, M4, M8, M16, M18 rot
- [x] **AC-6:** Given Open-Meteo ist komplett ausgefallen und die Gewitterquelle von `fr_direct` hängt / When die Vorhersage geholt wird / Then endet der Abruf innerhalb des begrenzten Zeitbudgets und die Grundvorhersage kommt trotzdem vollständig an.
  - Runde 3: Standardfristen (45.0, 25.0) festgenagelt, M13/M14 rot; M6 rot ueber pytest-timeout (siehe F003, akzeptiert); Haengen der Vertretung selbst bleibt ungetestet (LOW)
- [x] **AC-7:** Given Orte mit `at_direct` oder Straßburg (Grund `de_direct`, Gewitter `fr_direct`) sowie der Normalbetrieb ohne Ausfall / When die Vorhersage geholt wird / Then verhalten sie sich unverändert, mit denselben Werten und Abrufzahlen wie vor der Änderung.
  - Beleg: 3 Gegenproben gruen; M7, M10, M12 rot

## Dialog

### Runde 1
**Adversary:** Alle Zusicherungen gegen den Code gelesen und selbst ausgefuehrt. Lauf mit CI-Netzsperren: `tests/unit/test_gewitter_bei_openmeteo_ausfall.py`, `tests/tdd/test_dwd_direct_fallback.py`, `tests/tdd/test_issue_1141_cross_provider_fallback.py`, `tests/tdd/test_thunder_radar_override_onset_window.py` = 24 Punkte, alle gruen (`adversary-pytest-run1.txt`); dazu `test_gewitterausfall_journal_je_quelle.py`, `test_gewitterquelle_totalausfall_anbieter.py`, `test_geosphere_thunder_routing_multi_source.py`, `test_gewitterausfall_hinweis_im_bericht.py` + neue Datei: 94 gruen. Frage 1: Ist die Aenderung dort geprueft, wo sie wirkt (echter Abruf `OpenMeteoProvider.fetch_forecast` mit Open-Meteo 503)? Ja, Tests laufen ueber `_total_outage_seam`, keine Mocks. Frage 2: Bewacht der Zaehler 48 in AC-4 den Fuell-Waechter? Probe M3 (Waechter `return False`): neue Datei bleibt GRUEN. Ein Ad-hoc-Test zeigt: Zaehler bleibt 48 (Zwischenspeicher von Meteo-France verschluckt den zweiten Abruf), aber das Journal bekommt eine zusaetzliche Zeile `ok` (Spec: bei Eigenlieferung keine Journalzeile). Frage 3: Bewacht AC-6 die Zeitbudgets? M13 (Frist 45 s auf 450 s) und M14/M15 ueberleben in der neuen Datei; die Frist ist per Monkeypatch auf 0.5 s gesetzt, die Obergrenze nutzt die Modulkonstante von `dwd_eu` selbst. Frage 4: Wurden Bestandstests/Helfer abgeschwaecht? `git diff -- tests`: (a) `ascii_form` um `é` erweitert: macht nur den Kompakt-Mail-Vergleich fuer 'Météo-France' moeglich, `mit_text` sucht jetzt zusaetzlich ASCII-Form (strenger, nicht schwaecher), 94 gruen; (b) in `test_ac7_ortsvergleich_pfad_...` entfiel `bereits_befragt=` (Signatur geaendert); die Tests setzen Blitzdichte, daher fragt `_primaerquelle_bereits_gefuellt` die Quelle weiterhin nicht; der urspruengliche Schutz vor einem Abruf ist nun der Waechter statt der Parameter (gleichwertig fuer diesen Test, kein Befund).
**Implementierer:** (nicht beteiligt; Kontext-Isolation)

### Runde 2
**Adversary:** Frage 5: Wirkt der Waechter M3 vielleicht an anderer Stelle gepruefte Tests (bestehende)? Lauf von `test_thunder_source_substitution.py`-Familie nicht noetig; M3 gegen die neue Datei plus Ad-hoc-Test: nur die zusaetzliche Journalzeile faellt auf, kein bestehender benannter Test deckt AC-4-Journal ab (Spec-Aussage 'keine Journalzeile bei Eigenlieferung' steht nur in den Known Limitations). Frage 6: Hinweistext dort geprueft, wo er wirkt? M17 (Gewitter-fehlt-Zeile aus) und M18 (Ersatzquellen-Zeile aus) schlagen in AC-2/3/5/6 an, Pruefung ueber echte Renderer (Mail HTML/Kompakt, Telegram, Orte-Text/HTML/Telegram) mit `count == 1`. Ein Rest: `ERSATZQUELLE` wird aus dem Katalog `t(...)` gelesen, der Wortlaut selbst steht dort also nicht fest (`ERSATZ` mit Literal existiert im Helfer, wird hier nicht benutzt); liegt ausserhalb dieser Scheibe (3879 bewacht). Frage 7: Ränder ausserhalb der Tests: (a) wirft `_abschliessen` im `try` etwas ausser den drei Fangklassen? `enrich_thunder` faengt `Exception` selbst (M9 zeigt, dass ohne den Fang AC-3 rot wird). (b) Doppeltes Fragen von `fr_direct` bei Haengen: Zweitversuch begrenzt, Test zaehlt genau 2 Abrufe. (c) Hagel-only von `fr_direct`: laut Known Limitation zugelassen, nicht getestet (kein Nutzereffekt: Vertretung fuellt nur fehlende Felder). (d) Alle Aufrufer von `_abschliessen`/`_enrich_thunder`/`bereits_befragt` per grep: nur openmeteo.py:1245/1354/1371 und die bereits angepasste Testdatei; `enrich_thunder(bereits_befragt=)` bleibt fuer 5 weitere Testdateien. (e) Bestandstest `test_successful_direct_provider_sets_fallback_meta` (Muenchen/at_direct) versucht echte DWD-Adressen und wird nur durch die Netzsperre gestoppt; das war schon vorher so (de_direct != at_direct), also keine Regression.
**Implementierer:** (nicht beteiligt)

### Runde 3 (nach Nachbesserung von AC-4/AC-6, nur `tests/unit/test_gewitter_bei_openmeteo_ausfall.py` geaendert)
**Adversary:** Neu eingebaut, mit externer Sicherung (`scratchpad/bak2`, md5 + `git diff` + `git status`), danach identisch (`IDENTISCH`, 0 md5-Abweichungen): M3 jetzt ROT mit `assert (69, ['ok']) == (48, [])`: Doppelabruf zeigt sich als 69 statt 48 Abrufen UND als Journalzeile, also zwei unabhaengige Belege. M13 ROT (`(450.0, 25.0) == (45.0, 25.0)`), M14 ROT (`(45.0, 250.0) == ...`), M1, M6, M16 weiter rot. Test-Gruen-Lauf der Datei ohne Mutation: alle gruen. Pruefung der neuen Testteile: (a) Zwischenspeicher-Wechsel (`get_shared_thunder_window_cache` -> frischer `ThunderWindowCache`, im Verbraucher `meteofrance` gepatcht, dort steht der Import `meteofrance.py:73`, Nutzung Zeile 744): der Patch wirkt (sonst waere M3 nicht rot geworden); er verfaelscht AC-4 nicht, sondern verschaerft sie, weil der geteilte Speicher in Produktion einen Doppelabruf verdeckt; der Grundwert 48 bleibt unveraendert. (b) Festgenagelte Fristen sind reine Konstanten-Pins (nicht tautologisch, Literal 45.0/25.0), die Obergrenze `dauer < 26.0` ist ein Literal; sie ist jedoch nur eine Obergrenze fuer den Weg mit sofort liefernder `eu`: sie prueft nicht, dass ein Haengen von `eu` begrenzt wird (kein Test mit haengender Vertretung), das schuetzt nur der Pin 25.0. (c) Zeitabhaengigkeit: nominell ~1-3 s gegen 26 s Grenze, Zeit eingefroren mit `tick=True`; geringes Flakerisiko, nur bei >23 s Last. 
**F003-Bewertung:** M6 faellt nur ueber `pytest-timeout` (120 s) durch. Der Fang ist deterministisch (die Mutation haengt wirklich 2x60 s), kostet im Fehlerfall 120 s statt einer Meldung. Als akzeptabel eingestuft, Befund geschlossen (LOW, kein Handlungsbedarf).

## Mutationstabelle
Sicherung ausserhalb von git: /tmp/claude-1000/s/644574161472/scratchpad/bak/ (md5 + `git diff` + `git status`); Mutation per String-Ersetzung, danach zurueckgeschrieben; nach den Laeufen `md5sum -c` ohne Abweichung und `git diff`/`git status` identisch zur Sicherung (Ausgabe `IDENTISCH`).

| Nr | Verfaelschung (Datei) | Gefangen von (neue Datei, Meldung) |
|---|---|---|
| M1 | `bereits_befragt=fallback_model` wieder an `enrich_thunder` (openmeteo.py:1389) | AC-1 "die Gewitterquelle wurde nie gefragt", AC-2, AC-3 (beide), AC-5, AC-6 (`assert {} == {4: 42.0,...}`) |
| M2 | `return ts` statt `_abschliessen` (openmeteo.py:1245) | AC-1, AC-2, AC-3, AC-5, AC-6, AC-7 oesterreich (`assert 0 == 21`) |
| M3 | Fuell-Waechter `_primaerquelle_bereits_gefuellt` immer False (thunder_enrichment.py) | Runde 1: NICHT GEFANGEN; Runde 3: GEFANGEN von AC-4 `(69, ['ok']) == (48, [])` |
| M4 | Vertretung aus (thunder_enrichment.py `if True:`) | AC-2, AC-5, AC-6 |
| M5 | `_melde_ausfall` setzt `thunder_unavailable` nicht | AC-3 berlin/korsika (`assert False`) |
| M6 | Frist von `fr_direct` unbegrenzt (meteofrance.py:743) | AC-6 nur ueber pytest-timeout (>120 s), keine Assertion |
| M7 | Journalzeile `ok` entfernt | AC-1, AC-7 strassburg/oesterreich/normal (`[] == ['ok']`) |
| M8 | `fallback_metrics` nicht gefuellt | AC-2, AC-5, AC-6 |
| M9 | Fang in `enrich_thunder` wirft weiter | AC-3 (`ThunderSourceUnavailableError`) |
| M10 | Ausfallweiche nur fuer `fr_direct` | AC-1, AC-2, AC-3, AC-7 strassburg |
| M11 | `fallback_reason` nicht gesetzt | alle Ausfall-Tests (`None == 'cross_provider_total_outage'`) |
| M12 | `_enrich_thunder` im Regelpfad entfernt (openmeteo.py:1371) | AC-1,2,3,5, AC-7 oesterreich/normal |
| M13 | Standardfrist `fr` 45 s auf 450 s | Runde 1: NICHT GEFANGEN; Runde 3: GEFANGEN von AC-6 `(450.0, 25.0) == (45.0, 25.0)` |
| M14 | Standardfrist `eu` 25 s auf 250 s | Runde 1: nur Fremddatei; Runde 3: GEFANGEN von AC-6 `(45.0, 250.0) == (45.0, 25.0)` |
| M15 | Standardfrist `dwd` 150 s auf 1500 s | neue Datei NICHT; gefangen von `test_dwd_thunder_parallel_fetch.py:566` (`== 150.0`, laut Code gelesen, nicht gelaufen) |
| M16 | Journal `ok` auch bei Vertretung | AC-2, AC-5, AC-6 (`[('ok', None)] == [('fallback','eu_direct')]`) |
| M17 | Hinweis "Gewitterdaten fehlen" aus (fallback_notice.py) | AC-3 berlin/korsika |
| M18 | Ersatzquellen-Hinweis aus (fallback_notice.py) | AC-2, AC-5, AC-6 |

## Herkunft der Vorbedingungen
- Open-Meteo-Ausfall: lokaler HTTP-Server 503 ueber `_total_outage_seam` (echter Provider, echter Netzpfad zum lokalen Server), nicht gesetzt per Monkeypatch am Ergebnis.
- Gewitterquellen `de`/`eu`/`fr`: lokale HTTP-Server aus `tests/helpers/gewitterquellen.py` (`gewitterdienste`); Werte 42.0/0.25 selbst vorgegeben, Zeit eingefroren (freezegun 2026-12-16T13:20Z), Zeitgrenze von `fr` per Monkeypatch auf 0.5 s (AC-6) verkuerzt.
- Journal: echtes `enrichment_health`-Journal, ausgelesen ueber `journal()`.
- Berichte: echte Renderer (`trip_ausgaben`, `orte_ausgaben`) mit dem `meta` der Reihe aus dem Abruf; Texte aus dem Katalog bzw. Literal `FEHLT`.
- AT-Fall: `_Geosphere`-Ersatzklasse ohne Gewittersignale (nachgebildet, wie der echte Anbieter nach Spec) – Vorbedingung nachgebaut, nicht echt.
- Eigene Vorbedingungen des Prueflaufs: Sicherungskopien im Scratchpad, temporaere Testdatei `tests/unit/test_adv_tmp_3892.py` (nach dem Lauf geloescht, Status identisch).

## Befunde

```
Finding:
  id: F001
  severity: MEDIUM
  category: anti_pattern
  Code reference: src/providers/openmeteo.py:1245
  description: Die Spec verspricht, dass bei Eigenlieferung von fr_direct nicht ein zweites Mal gefragt wird (AC-4), geschuetzt durch `_primaerquelle_bereits_gefuellt`. Der Test zaehlt Abrufe am fr-Server (48), aber der Zwischenspeicher von Meteo-France verschluckt den zweiten Abruf. Mutation M3 (Waechter immer False) laesst die gesamte neue Datei gruen; Effekt der Mutation: zusaetzliche Journalzeile `thunder/ok`.
  evidence: M3 gruen in test_gewitter_bei_openmeteo_ausfall.py; Ad-hoc-Test `assert z == []` rot mit `[('ok', None)] == []`, Zaehler bleibt 48.
  remediation: In AC-4 zusaetzlich `assert [z for z in journal() if z["path"]=="thunder"] == []` (Spec: keine Journalzeile bei Eigenlieferung) und/oder Zwischenspeicher leeren/Abrufe der Gewitterpunkte getrennt zaehlen.

Finding:
  id: F002
  severity: LOW
  category: edge_case
  Code reference: src/providers/meteofrance.py:120
  description: Die Spec-Aussage "Zweitversuch bis 45 s + Vertretung bis 25 s" ist in den Tests nicht festgenagelt. AC-6 verkuerzt die Frist per Monkeypatch und die Obergrenze liest `dwd_eu.THUNDER_FETCH_DEADLINE_SECONDS` aus dem Modul (Tautologie). M13 (45 -> 450 s) wird von keiner Testdatei gefangen; M14 nur von einer fremden Datei.
  evidence: M13 rc=0 in neuer Datei sowie in test_dwd_eu_thunder_time_budget.py und test_hail_budget_shared_with_lightning.py.
  remediation: In AC-6 die Standardwerte (45.0/25.0) asserten oder die Obergrenze als Literal setzen.

Finding:
  id: F003
  severity: LOW
  category: anti_pattern
  Code reference: tests/unit/test_gewitter_bei_openmeteo_ausfall.py:180
  description: Die Haengefall-Zusicherung bei unbegrenzter Frist (M6) wird nur durch pytest-timeout (120 s) gefangen, nicht durch eine Assertion; wegen `assert dauer < ...` nach dem Abruf laeuft der Test voll in den Timeout.
  evidence: M6 -> "Failed: Timeout (>120.0s) from pytest-timeout".
  remediation: Optional; akzeptabel, falls Timeout als Schutz gewollt ist.
```

## Verdict
**VERIFIED**

Befundstatus: F001 behoben (M3 rot), F002 behoben (M13/M14 rot; Rest-Beobachtung LOW: eine haengende Vertretung `eu` hat keinen eigenen Test, nur den Konstanten-Pin), F003 als akzeptiert geschlossen. In Runde 3 alle zuvor ungefangenen AC-4/AC-6-Mutationen gefangen, Arbeitsbaum nach den Mutationen identisch. Keine Fehlfunktion der Umsetzung gefunden.

Code reference: src/providers/openmeteo.py:1245

## Geprüfte Dateien

- sha256:c00dfe6d6a4e9877a958d5a087d9edef99eff3c2758e7db9def7f41ce928b1f7  src/providers/openmeteo.py

## Prüfbasis

- base: a094a2fac048e2be53d84d931f46bbbe6b864554
- blob:c618b8d106cc07b9aa35c6c5e89571f2f2508a74  src/providers/openmeteo.py
- fp:c87928024d0f158fb44d014e6a23250bf6e5bcb12649a2ca871531bb79101890  src/providers/openmeteo.py

## Geprüfte Dateien

- sha256:c00dfe6d6a4e9877a958d5a087d9edef99eff3c2758e7db9def7f41ce928b1f7  src/providers/openmeteo.py

## Prüfbasis

- base: a094a2fac048e2be53d84d931f46bbbe6b864554
- blob:c618b8d106cc07b9aa35c6c5e89571f2f2508a74  src/providers/openmeteo.py
- fp:c87928024d0f158fb44d014e6a23250bf6e5bcb12649a2ca871531bb79101890  src/providers/openmeteo.py
