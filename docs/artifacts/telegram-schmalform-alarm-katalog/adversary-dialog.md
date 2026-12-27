# Adversary Dialog — telegram-schmalform-alarm-katalog
Spec: docs/specs/fast/telegram-schmalform-alarm-katalog-4094.md
Datum: 2026-12-27 17:31

## Checkliste
- [x] **AC-1:** Given Schmalform und Alarm-Bausteine nach dem Umbau, When der Katalog-Scan über `narrow.py`, `alert/hours.py`, `alert/project.py` und `alert/render.py` läuft, Then meldet er dort keinen ID_SAMMLUNG- und keinen ID_VERZWEIGUNG-Fund mehr und die Ratsche ist mit gesenkter Ausnahmeliste und Höchststand (−13) grün. — Beleg: Mutationen rot, Tests gruen
- [x] **AC-2:** Given der Katalog, When man die neuen Felder aller Größen liest, Then trägt nur `thunder` `stufenwert` und `hagel_aussage`, `tiefst_quelle` trägt nur Temperatur und deren Nachtwert (`"min"`) sowie gefühlte Temperatur und deren Nachtwert (`"gefuehlt"`), und `ampel_seite_label` tragen nur Temperatur, Tiefsttemperatur-Alarm und Niederschlag mit den bisherigen Schlüsseln. — Beleg: Mutationen rot, Tests gruen
- [x] **AC-3:** Given die Konfig-Matrix des Vorher-Stands (Temperatur, gefühlte Temperatur, Nachtwerte, Gewitter, Windrichtung), When Telegram-Schmalform abends und morgens in Deutsch und Englisch gerendert wird, Then ist jede Nachricht Zeichen für Zeichen gleich der eingefrorenen Ausgabe. — Beleg: Mutationen rot, Tests gruen
- [x] **AC-4:** Given Ampel-Alarme für Temperatur, Tiefsttemperatur, Niederschlag und Gewitter mit Hagel, When der Alarmtext in Deutsch und Englisch gebaut wird, Then stimmen Seitenbeschriftung, Gewitterstufe und Hagelhinweis Zeichen für Zeichen mit dem Vorher-Stand überein. — Beleg: Mutationen rot, Tests gruen
- [x] **AC-5:** Given eine Kopie des Katalogs mit einem verfälschten Feld (`wind_chill` mit `tiefst_quelle="min"`, `thunder` ohne `stufenwert`, `precipitation` ohne `ampel_seite_label`), When die Gleichheitstests laufen, Then wird jede dieser Verfälschungen von mindestens einem Test erkannt. — Beleg: Mutationen rot, Tests gruen

## Dialog

### Runde 1
Runde 1 (Nachpruefung): Fixture-Aenderung read_text -> open/json.load ist inhaltsgleich (src/../tests/tdd/test_schmalform_alarm_katalog_4094.py:35-38). Mutation A thunder stufenwert=False (src/app/metric_catalog.py:583): AC-3 gewitter-Faelle rot. Mutation B hagel_aussage=False: AC-2 und AC-4 rot. Beide per Sicherung exakt zurueck (diff leer). _AMPEL_SEITEN_LABEL: grep in src leer, nur Negativtest, Katalogfeld ampel_seite_label existiert (metric_catalog.py:172,210,241,521); Register-Austrag tests/helpers/metrik_listen_scan.py:405 berechtigt. Gruen: test_schmalform_alarm_katalog_4094, test_metrik_listen_register_ratchet, test_765_backend_hygiene_compliance (nachpruefung-tests.txt, 0 Fehler).

### Runde 2
Belege (Mutation thunder ohne stufenwert und hagel_aussage=False rot, Rueckfall exakt):
Code reference: src/app/metric_catalog.py:583
Code reference: src/output/metric_format.py:1
Code reference: src/output/renderers/alert/hours.py:39
Code reference: src/output/renderers/alert/project.py:1
Code reference: src/output/renderers/alert/render.py:1
Code reference: src/output/renderers/narrow.py:609
Code reference: tests/tdd/test_schmalform_alarm_katalog_4094.py:35
Code reference: tests/helpers/metrik_listen_scan.py:405
Beweis-AC-1: Mutationen rot, Tests gruen

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Vorbedingungen: Rebase auf origin/main, Commit 7a80d64ce; Tests laufen im Worktree; Vorher-Fixture tests/fixtures/schmalform_alarm_4094_vorher.json unveraendert (nicht im Diff HEAD~1..HEAD).

## Verdict
**VERIFIED**

Beide Aenderungen sind inhaltsneutral bzw. berechtigt; Mutationen werden gefangen.

## Geprüfte Dateien

- sha256:559bd19e5568d196a0ce3d053dac9c28b4b6801098e88bd00531b3c2a5713e27  src/app/metric_catalog.py
- sha256:c7d8cb1525e37691825df6e956fdcffaf625fc2e44f5fee687d2e97a2117a991  src/output/metric_format.py
- sha256:7ace7351eecff4c5041249f7e28fe356c871470baa1e37594081ba265cfc8ebc  src/output/renderers/alert/hours.py
- sha256:491a65cfe009be49a09f1a83554973e3f14a8cf04dc0a3249fe9861da7dcd247  src/output/renderers/alert/project.py
- sha256:0f3e3cfe0a691f981f202f4fe91b22df67acd2ef822d0c301fe2dbfa10cefa47  src/output/renderers/alert/render.py
- sha256:4433cc4b8ae5ea918e597cc69dcce7fcfaefa7c71035f52ca3af3d95366fe3b8  src/output/renderers/narrow.py
- sha256:c96aa5dd0646c358b4b151b2769bdc0eeb4d9ed71dcf4b4a60ddea7875d5aad5  tests/helpers/metrik_listen_scan.py
- sha256:65d86604e2609e0e91bade4239e497dd2297a595042dd40803c6d038174f5c21  tests/tdd/test_schmalform_alarm_katalog_4094.py

## Prüfbasis

- base: 8a0a37bc933f5f29497cdb7d709f99d5ccd29f5f
- blob:7b8daf4399147de329da2e1b1967bf8a812d0111  src/app/metric_catalog.py
- blob:92d65dbc402b79feaeceb66babda19ef828c2857  src/output/metric_format.py
- blob:52fb11e15026a927913839612a068d91da04df16  src/output/renderers/alert/hours.py
- blob:07d188bb2ff81f30efb00d5b4ee5779ea0bbd69f  src/output/renderers/alert/project.py
- blob:e0f9ce36f4997c1bcdb4c2b575c1ba1bfdf6d16b  src/output/renderers/alert/render.py
- blob:8d86ca33551e23272dd4b554fe7f2ace08dab231  src/output/renderers/narrow.py
- blob:111485039c0c951e584ae60a1c8db479438f0adb  tests/helpers/metrik_listen_scan.py
- blob:ee4bc45dbfbb01f825821d80ec7979f5963ed270  tests/tdd/test_schmalform_alarm_katalog_4094.py
- fp:b816e7cd457d16fdde5c50e4de09d65fdc49469e79c7863bc7207c7c5bc3adf6  src/app/metric_catalog.py
- fp:628ed713028d4924d6cad32c492a756010ad654990be8687e96ea7a3697824b8  src/output/metric_format.py
- fp:62bbc3f87467459a01f9620a6daad130a291b89eacf70ab13c7371ccc0c81975  src/output/renderers/alert/hours.py
- fp:0a5ab4bd7565b06133e158fbfe9e8deae522acf9a3b0d6fc52d1f0b8096246d2  src/output/renderers/alert/project.py
- fp:5118377ef4a70c635a0c13285be36187e1884b7fa48d6d69c17612420441c219  src/output/renderers/alert/render.py
- fp:c23f3e01521c4adecd1a23725f0058010f8cc66f30f98c8a3aea40c1f1c768af  src/output/renderers/narrow.py
- fp:8d514c50fecccecd647ded48c7e74ff67cf1bd0e3ae42b77ac24a4d3dfe9ba7a  tests/helpers/metrik_listen_scan.py
- fp:b7b86a2567bccee0e50eaabddf44489a561601e616ed1df371b57b996b81a4fe  tests/tdd/test_schmalform_alarm_katalog_4094.py
