# Adversary Dialog — schwelle-risk-befehl-kurzfassung
Spec: docs/specs/fast/schwelle-risk-befehl-kurzfassung-4044.md
Datum: 2026-12-27 01:43

## Checkliste
- [x] **AC-1:** Given eine Segment-Zusammenfassung mit hohem Wind-, Regen- oder Gewitterrisiko, When die Vorhersage-Sicherheit 39, 40 oder unbekannt ist, Then erscheint der Unsicherheits-Hinweis wie heute nur bei 39, und ohne hohes Risiko nie. — Beleg: test_ac1_* gruen; conf39, conf41, v_le und r_drop_check rot (src/services/risk_engine.py:191).
- [x] **AC-2:** Given ein Tag in der Telegram-Zeitleiste, When Wind 39/40, Regenwahrscheinlichkeit 29/30 oder Regenmenge 0,9/1,0 oder unbekannt sind, Then erscheinen die Detail-Knöpfe für Wind und Niederschlag genau wie heute (ab 40, ab 30, ab 1,0 einschließlich). — Beleg: test_ac2_* ueber TripCommandProcessor.process gruen; wind39/41, pop29/31, mm0.9/1.1, t_and, t_pop_id rot (src/services/trip_command_processor.py:2714).
- [x] **AC-3:** Given Regen in allen Stunden eines Tages, When die stärkste Stunde genau das Doppelte des Durchschnitts erreicht oder knapp darunter bleibt, Then nennt die Kurzfassung wie heute die Spitzenstunde bzw. „durchgehend“. — Beleg: test_ac3_* ueber format_stage_summary gruen; faktor1.99, faktor2.01, g_gt, k_swapped rot (src/output/renderers/compact_summary.py:506).
- [x] **AC-4:** Given der Katalog-Scan über `src/`, When er läuft, Then meldet er für die drei Dateien keinen SCHWELLE-Fund, die Ausnahmeliste ist um 4 kleiner und die Ratsche mit gesenktem Höchststand grün. — Beleg: Summe der Ausnahme-Eintraege 234 = hoechststand 234, origin/main steht auf 238; Scan-Test und Ratsche gruen.
- [ ] **AC-5 (nachgelagert):** Given der Stand ist auf Produktion ausgeliefert, When der Prod-Selftest läuft, Then endet er mit Exit 0 und Briefings sowie Befehls-Antworten entstehen weiter ohne Fehler. — NACHGELAGERT

## Dialog

### Runde 1
Tests und Mutations-Gegenprobe. Jede Grenze, jeder Vergleich und jeder Aufruf einzeln verfaelscht (String-Ersetzung, externe Sicherungskopie, danach byte-gleich geprueft).
Zielsuiten: 29 benannte Testdateien, 1059 bestanden, 2 uebersprungen (adversary-test-output.txt). ruff (uv run) auf den geaenderten Dateien ohne Befund.
Mutationen: 38, davon 36 gefangen (adversary-mutations.txt). Listen-Register-Eintrag AUFKLAPPEN_AB entfernt: test_metrik_listen_register_ratchet wird rot.
Ueberlebt: a_none_zero und k_no_peakguard.
AC-1 Beweis: test_ac1_* gruen; conf39, conf41, v_le und r_drop_check rot (src/services/risk_engine.py:191).
AC-2 Beweis: test_ac2_* ueber TripCommandProcessor.process gruen; wind39/41, pop29/31, mm0.9/1.1, t_and, t_pop_id rot (src/services/trip_command_processor.py:2714).
AC-3 Beweis: test_ac3_* ueber format_stage_summary gruen; faktor1.99, faktor2.01, g_gt, k_swapped rot (src/output/renderers/compact_summary.py:506).

### Runde 2
Nachfassen: Ueberlebende, Aequivalenz alt gegen neu, Wirkstelle.
a_none_zero ist aequivalent: alle Grenzen in AUFKLAPPEN_AB sind groesser 0, None als 0 liefert dasselbe Ergebnis.
k_no_peakguard ist aequivalent: _RAIN_DETECT = 0.1 > 0, bei nichtleeren rain_hours ist peak_hour immer gesetzt. Die Spec verlangt, dass die Pruefung an der Stelle bleibt; sie bleibt.
Aequivalenzraster (None, negativ, Grenzwerte, inf, nan): einzige Abweichung confidence = NaN (alt Hinweis bei hohem Risiko, neu keiner). Das Feld ist Optional[int] (src/app/models.py:540), NaN ist dort nicht erzeugbar; kein Finding.
Wirkstelle: die Aufrufer werden ueber assess_segment, process und format_stage_summary geprueft; eine lokale Kopie der Grenze im Aufrufer macht die Ratsche rot.
AC-4 Beweis: Summe der Ausnahme-Eintraege 234 = hoechststand 234, origin/main steht auf 238; Scan-Test und Ratsche gruen.

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

- confidence_pct_min: Optional[int], gesetzt in src/services/weather_metrics.py:876 und src/services/trip_report_scheduler.py:3080/3105.
- Tageswerte wind_max, pop, precip: src/services/trip_command_processor.py, _aggregate_day (um Zeile 2459-2466), gelesen aus dem gespeicherten Wetter-Snapshot; Tests legen ihn ueber WeatherSnapshotService an.
- peak_val, avg_rain: src/output/renderers/compact_summary.py, _find_rain_pattern, aus stuendlichen precip_1h_mm.
- Hohes Regenrisiko vergibt der Katalog heute nicht; der Test prueft diesen Fall direkt an _check_confidence.

## Verdict
**VERIFIED**

AC-1 bis AC-4 belegt, keine Befunde. AC-5 ist nachgelagert (nach Deploy).

Confirmation AC-1. Code reference: src/services/risk_engine.py:191 — Fruehausstieg ueber vorhersage_unsicher; Grenze 39/40/None und ohne hohes Risiko getestet, Mutationen rot.
Confirmation AC-2. Code reference: src/services/trip_command_processor.py:2714 — Knoepfe ueber aufklappen_lohnt; ueber den echten Befehlsweg getestet, Grenzen, or-Verknuepfung und Kennungen mutiert, alle rot.
Confirmation AC-3. Code reference: src/output/renderers/compact_summary.py:506 — Spitze ab doppeltem Schnitt; 2,99 gegen 3,0 bei echtem Satz getestet, Faktor 1.99 und 2.01 rot.
Confirmation AC-4. Code reference: src/output/metric_format.py:753 — Grenzen nur noch aus dem Katalog; Scan ohne SCHWELLE in den drei Dateien, Ratsche gruen mit 234.
Code reference: src/app/metric_catalog.py:860
Code reference: src/app/metric_catalog.py:864
Code reference: src/app/metric_catalog.py:871
Code reference: src/output/metric_format.py:763
Code reference: src/output/metric_format.py:771

## Geprüfte Dateien

- sha256:443d6909c2fcae5520e9a9e85e27d56d7b9392027eaab01019f1d839dc70263d  src/app/metric_catalog.py
- sha256:0d64486cf480fa0f33c5adea060c358e9322a03c79ebcee41abd0d9bab77c77d  src/output/metric_format.py

## Prüfbasis

- base: 66e9f6e54a962235d43f845fe9446b5bf185a6ef
- blob:64d83b9e35041a033c41ebadf5e8c6cff16544ec  src/app/metric_catalog.py
- blob:e7eb7d0a6228e1a0c43a8bc925e7b7a0e7fd1b87  src/output/metric_format.py
- fp:317b81ac03adc298e3a0260d10e8c6b6c30ab3a74f7050b1483519a52e2eddab  src/app/metric_catalog.py
- fp:fa3e9994fb90cf493dfc5ec5cda0bd2b12dbcaaa9f8554d98656f3c68ce0b890  src/output/metric_format.py

## Verdict
**VERIFIED**

AC-1 bis AC-4 belegt, keine Befunde. AC-5 ist nachgelagert (nach Deploy).

Confirmation AC-1: Fruehausstieg ueber vorhersage_unsicher; 39/40/None und ohne hohes Risiko getestet.
Code reference: src/services/risk_engine.py:191
Confirmation AC-2: Knoepfe ueber aufklappen_lohnt, ueber den echten Befehlsweg getestet.
Code reference: src/services/trip_command_processor.py:2714
Confirmation AC-3: Spitze ab doppeltem Schnitt, 2,99 gegen 3,0 am echten Satz getestet.
Code reference: src/output/renderers/compact_summary.py:506
Confirmation AC-4: Grenzen aus dem Katalog, Scan ohne SCHWELLE in den drei Dateien, Ratsche gruen mit 234.
Code reference: src/output/metric_format.py:753
Code reference: src/app/metric_catalog.py:860

## Geprüfte Dateien

- sha256:443d6909c2fcae5520e9a9e85e27d56d7b9392027eaab01019f1d839dc70263d  src/app/metric_catalog.py
- sha256:0d64486cf480fa0f33c5adea060c358e9322a03c79ebcee41abd0d9bab77c77d  src/output/metric_format.py
- sha256:e8199a24f206e7bc84db6a4df1407dc049838279287e474b9b33fb3dbd0fdc33  src/output/renderers/compact_summary.py
- sha256:a6d8a0a549915ae5dbd7c64b1384eb3f79aea4266f53eba26b44d055c270af80  src/services/risk_engine.py
- sha256:eb781bf5d5461d609a79067069f822bdcde368a6d76b366ca5feefa0fd0631cd  src/services/trip_command_processor.py

## Prüfbasis

- base: 66e9f6e54a962235d43f845fe9446b5bf185a6ef
- blob:64d83b9e35041a033c41ebadf5e8c6cff16544ec  src/app/metric_catalog.py
- blob:e7eb7d0a6228e1a0c43a8bc925e7b7a0e7fd1b87  src/output/metric_format.py
- blob:ee128f11ef9bc16dd911791c5eb529a15a337a37  src/output/renderers/compact_summary.py
- blob:0d30c289dcbd0e34d5896689e1986d3b3aabec52  src/services/risk_engine.py
- blob:4502b8e2bfc0ac79509fe9e84c10defb8f9561ad  src/services/trip_command_processor.py
- fp:317b81ac03adc298e3a0260d10e8c6b6c30ab3a74f7050b1483519a52e2eddab  src/app/metric_catalog.py
- fp:fa3e9994fb90cf493dfc5ec5cda0bd2b12dbcaaa9f8554d98656f3c68ce0b890  src/output/metric_format.py
- fp:9821066dc453e9a849526771f77d0f7d255fc4820e1a09ae0b11a240c8a76dff  src/output/renderers/compact_summary.py
- fp:405c3aef8a86c25f40e7e98fc916768bd93f3bb99f3472a586feb355487a746a  src/services/risk_engine.py
- fp:7a93ebb88364fcefcfe21bdb59f0e1d3aee287aafbec96a07364ce8a40589e91  src/services/trip_command_processor.py
