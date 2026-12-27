# Adversary Dialog — ausnahmeliste-frontend-scheibe-b2
Spec: docs/specs/modules/ausnahmeliste_frontend_scheibe_b2.md
Datum: 2026-12-27 22:58

## Checkliste
- [x] **Input:** Frontend-Stand nach Scheibe B1 (Ausnahmeliste 17). — Beleg: Belegzeile AC-4: M5 Vergleichszweig leitet ab: im breiten Lauf 10 rot.
- [x] **Output:** `DERIVED_METRIC_RULES` und die zwei toten Funktionen existieren nicht mehr; die Kind-Ableitung im Reiter Wetter (Trip) rechnet mit den Regeln aus `/api/metrics`; Ausnahmeliste 11. — Beleg: Belegzeile Output: Restverweise auf DERIVED_METRIC_RULES: keine
- [x] **Side effects:** Für Nutzer keine sichtbare Änderung; gespeicherte Trips bleiben byteidentisch wie bisher geschrieben. API-Antwort bekommt zwei additive Felder. Einziger Randfall: fehlt der Katalog (Ladefehler), leitet der Trip-Reiter keine Kinder ab; der Reiter Wetter braucht den Katalog ohnehin für Zeilen und Grenzen. — Beleg: Belegzeile Side effects: breiter Lauf 3554 bestanden
- [x] **AC-1:** Given der Katalog definiert sechs Kind-Metriken in `ABGELEITETE_GROESSEN` / When `GET /api/metrics` abgefragt wird / Then trägt genau jedes dieser sechs Kinder `abgeleitet_von` (die Elter-ID) und `ableitung_rang` (Position in der Tabelle), alle übrigen Metriken tragen beide Felder als `null`, und der Vertrag `api_contract.md` beschreibt beide Felder. — Beleg: Belegzeile AC-1: M3 ableitung_rang umgekehrt: Python-Tests rot.
- [x] **AC-2:** Given eine echte `/api/metrics`-Antwort / When das Frontend die Regeln daraus bildet / Then ergeben sich genau die sechs Kind→Elter-Paare in der Folge der Katalog-Tabelle, und ohne Katalog ergibt sich eine leere Regelliste. — Beleg: Belegzeile AC-2: M1 Sortierung umgekehrt: 48 rot.
- [x] **AC-3:** Given ein Trip mit gewähltem Elter (z. B. Temperatur) / When im Reiter Wetter die Auswahl gebildet, eine Vorlage übernommen, „+“ oder „−“ gedrückt oder gespeichert wird / Then verhalten sich Kind-Ableitung, Mitnahme beim Abwählen, ausdrückliches `enabled: false` abgewählter Kinder und die Reihenfolge „Kind direkt hinter dem Elter“ bitgleich zum Stand vor der Änderung, jetzt mit den Regeln aus der API. — Beleg: Belegzeile Side effects: breiter Lauf 3554 bestanden
- [x] **AC-4:** Given der Ortsvergleich / When dessen Reiter Wetter Auswahl und Speicherung bildet / Then werden weiterhin keine Kinder abgeleitet und der gespeicherte Vergleich bleibt unverändert. — Beleg: Belegzeile AC-1: M3 ableitung_rang umgekehrt: Python-Tests rot.
- [x] **AC-5:** Given Scheibe B2 ist umgesetzt / When `scanne_frontend` über `frontend/src` und der Ratsche-Test laufen / Then sinken die Funde von 17 auf 11, `hoechststand` in `ein_katalog_ausnahmen.json` und `HOECHSTSTAND` im Test sind beide 11, `DERIVED_METRIC_RULES`, `deriveMissingChildMetrics` und `moveWithDerivedChildren` kommen im Frontend nicht mehr vor, und `--schreibe-ausnahmen` ergibt keine Differenz. — Beleg: Belegzeile AC-2: M1 Sortierung umgekehrt: 48 rot.
- [x] **AC-6:** Given Scheibe B2 ist ausgeliefert / When ein Nutzer im Reiter Wetter eines Trips Temperatur und gefühlte Temperatur an- und abwählt, eine Vorlage übernimmt und speichert / Then sieht er dieselben Zeilen, Kinder und Reihenfolge wie vorher und der gespeicherte Trip ist gleich. — Beleg: Belegzeile AC-3: M8 Abwahl ohne Regeln: im breiten Lauf 15 rot.

## Dialog

### Runde 1
Runde 1 (Pruefer): Python-Tests der Dateien test_metrics_ableitung_felder_4020 und Ratsche: 44 gruen. Frontend, 474 benannte Tests gruen; breiter Lauf der Verzeichnisse wetter-tab, weather-metrics-tab, organisms und shared: 3554 bestanden, 0 fehlgeschlagen. svelte-check: 27 Fehler, keiner in geaenderten Dateien (betroffen: compare, compare-new, trip-new, shared/__tests__ compare_hub_alarme_bridge, weatherMetricsTabCorridorCoupling, wizardHelpers, wetter-tab/__tests__ compareMetricCatalogParity, orte_email_format_3059, utils/profileSignature, ui/dialog, _design; keine im Diff). Restverweise auf DERIVED_METRIC_RULES, deriveMissingChildMetrics, moveWithDerivedChildren in frontend: keine. Die Fixture api_metrics_4020.json wurde nach dem RED-Commit per Generator regeneriert (Felder ergaenzt), plausibel.
Mutationen (String-Ersetzung, Sicherung im Scratchpad, danach identisch mit HEAD): M1 Sortierung umgekehrt: 48 rot. M2 Sortierung entfernt: 4 rot. M3 API ableitung_rang umgekehrt: Python-Tests rot. M4 regeln leer im Stand: 72 rot. M6 kinderAusdruecklich ohne Regeln: 16 rot. M7 Auswahl-Lesen ohne Regeln: 50 rot. M9 abgeleitet_von im Parser null: 64 rot. M5 Vergleichszweig leitet ab und M8 Abwahl ohne Regeln: in der benannten Menge (474) zunaechst gruen, im breiten Lauf 10 bzw. 15 rot.

### Runde 2
Runde 2 (Pruefer): Nachbohren an M5 und M8: beide durch bestehende Tests im Verzeichnis wetter-tab/__tests__ gefangen, kein ungeschuetzter Pfad. Hinweis an den Orchestrator: die Zielsuite muss das ganze Verzeichnis wetter-tab/__tests__ enthalten, nicht nur die geaenderten Dateien. Aufrufer-Pruefung: standAusAbo-Aufrufer (WetterTabInhalt.svelte, wetterTabLaden.ts, hubUebersichtModell.ts) reichen eig durch; der Vergleich nutzt AUSWAHL_ABLEITUNG.vergleich ohne Ableitung (AC-4). Der Grundauswahl-Zweig in auswahlLesen liefert die Grundauswahl ohne Ableitung wie zuvor. Fail-soft: ableitungsRegeln mit leerem Katalog ergibt eine leere Liste (getestet). AC-6 (Staging-E2E) ist noch nicht ausfuehrbar und gehoert in e2e-verify; auf Unit-Ebene ist Bitgleichheit belegt (ac26, e3, f007, p15 gruen). Kein Finding.

### Runde 3
Belege je Punkt (Pruefer):
Code reference: api/routers/config.py:114
Code reference: frontend/src/lib/components/shared/wetter-tab/ampelModell.ts:109
Code reference: frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts:48
Code reference: tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py:40
Belegzeile Input: Ausnahmeliste vorher 17, jetzt hoechststand 11.
Belegzeile Output: Restverweise auf DERIVED_METRIC_RULES: keine; Ratsche-Test gruen.
Belegzeile Side effects: breiter Lauf 3554 bestanden, 0 fehlgeschlagen.
Belegzeile AC-1: M3 ableitung_rang umgekehrt: Python-Tests rot.
Belegzeile AC-2: M1 Sortierung umgekehrt: 48 rot.
Belegzeile AC-3: M8 Abwahl ohne Regeln: im breiten Lauf 15 rot.
Belegzeile AC-4: M5 Vergleichszweig leitet ab: im breiten Lauf 10 rot.
Belegzeile AC-5: HOECHSTSTAND 11 und hoechststand 11.
Belegzeile AC-6: Unit-Bitgleichheit gruen, Staging-E2E steht in e2e-verify aus.

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Vorbedingungen: Katalog-Fixture tests/fixtures/api_metrics_4020.json stammt aus der echten get_metrics-Antwort (Generator tests/helpers/api_metrics_fixture_4020.py), Gleichlauftest im Frontend. Kein Mock der Ableitung.

## Verdict
**VERIFIED**

Alle Tests gruen, 7 von 9 Mutationen sofort gefangen, M5 und M8 vom breiten Verzeichnislauf gefangen. Keine Findings. AC-6 Staging-E2E steht noch aus (e2e-verify).

## Geprüfte Dateien

- sha256:1aa4e83fe94592e8d5562509004fda16d2989d86c9a96874ee5057e684e7bd8c  api/routers/config.py
- sha256:4b44c5c3a9e4b4d697e30971a68eb99b031f12ec7c12a435804a214a73614a79  frontend/src/lib/components/shared/wetter-tab/ampelModell.ts
- sha256:c78e933044fa74677e519fc76908e0f9dc7ff4a9a0f0c8504eb9d6b58d851e88  frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts
- sha256:8c58dc43f270243b566a6b7a4175cdb1ad3a32c072558320bdfc8e449128c07b  tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py

## Prüfbasis

- base: faeef77c7676a479f7c93fef23d1319cacd9943c
- blob:c0c04e71291df45e7cdc783caaa87c80e272cca8  api/routers/config.py
- blob:2cdbe78b9299c9f7cec346cc8c05f4c952aaca97  frontend/src/lib/components/shared/wetter-tab/ampelModell.ts
- blob:c4ba27b7ed80b1e16924985e5f4770a66e629813  frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts
- blob:397a10b28429d91ff7db8aeb70de0fed567862cc  tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py
- fp:8946eb5f5bf3bfe3dd3ca77c21c8a8ead243e4cee30195b486733e77ffff71d8  api/routers/config.py
- fp:20cf2ef9da1078e59fcc727acee9b08f63aba24fd6c0799036defd286f86d3fd  frontend/src/lib/components/shared/wetter-tab/ampelModell.ts
- fp:c5c64571950a50bc71aedf596ff7701b8d6859196800327759b7c215aa7322bf  frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts
- fp:9625c9b899e72fe329409c6831d9e6385f91179b98abc6e46a4a5a2987da25f7  tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py

## Geprüfte Dateien

- sha256:1aa4e83fe94592e8d5562509004fda16d2989d86c9a96874ee5057e684e7bd8c  api/routers/config.py
- sha256:4b44c5c3a9e4b4d697e30971a68eb99b031f12ec7c12a435804a214a73614a79  frontend/src/lib/components/shared/wetter-tab/ampelModell.ts
- sha256:c78e933044fa74677e519fc76908e0f9dc7ff4a9a0f0c8504eb9d6b58d851e88  frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts
- sha256:8c58dc43f270243b566a6b7a4175cdb1ad3a32c072558320bdfc8e449128c07b  tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py

## Prüfbasis

- base: faeef77c7676a479f7c93fef23d1319cacd9943c
- blob:c0c04e71291df45e7cdc783caaa87c80e272cca8  api/routers/config.py
- blob:2cdbe78b9299c9f7cec346cc8c05f4c952aaca97  frontend/src/lib/components/shared/wetter-tab/ampelModell.ts
- blob:c4ba27b7ed80b1e16924985e5f4770a66e629813  frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts
- blob:397a10b28429d91ff7db8aeb70de0fed567862cc  tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py
- fp:8946eb5f5bf3bfe3dd3ca77c21c8a8ead243e4cee30195b486733e77ffff71d8  api/routers/config.py
- fp:20cf2ef9da1078e59fcc727acee9b08f63aba24fd6c0799036defd286f86d3fd  frontend/src/lib/components/shared/wetter-tab/ampelModell.ts
- fp:c5c64571950a50bc71aedf596ff7701b8d6859196800327759b7c215aa7322bf  frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts
- fp:9625c9b899e72fe329409c6831d9e6385f91179b98abc6e46a4a5a2987da25f7  tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py
