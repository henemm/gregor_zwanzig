# Adversary Dialog — telegram-schmalform-alarm-katalog
Spec: docs/specs/fast/telegram-schmalform-alarm-katalog-4094.md
Datum: 2026-12-27 16:54

## Checkliste
- [x] **AC-1:** Given Schmalform und Alarm-Bausteine nach dem Umbau, When der Katalog-Scan über `narrow.py`, `alert/hours.py`, `alert/project.py` und `alert/render.py` läuft, Then meldet er dort keinen ID_SAMMLUNG- und keinen ID_VERZWEIGUNG-Fund mehr und die Ratsche ist mit gesenkter Ausnahmeliste und Höchststand (−13) grün. — Beleg: ist_stufenwert statt Kennungsvergleich (AC-1)
- [x] **AC-2:** Given der Katalog, When man die neuen Felder aller Größen liest, Then trägt nur `thunder` `stufenwert` und `hagel_aussage`, `tiefst_quelle` trägt nur Temperatur und deren Nachtwert (`"min"`) sowie gefühlte Temperatur und deren Nachtwert (`"gefuehlt"`), und `ampel_seite_label` tragen nur Temperatur, Tiefsttemperatur-Alarm und Niederschlag mit den bisherigen Schlüsseln. — Beleg: Felder tiefst_quelle/stufenwert/hagel_aussage/ampel_seite_label; tiefst_quelle an temperature, temperature_night, wind_chill, wind_chill_night (AC-2)
- [x] **AC-3:** Given die Konfig-Matrix des Vorher-Stands (Temperatur, gefühlte Temperatur, Nachtwerte, Gewitter, Windrichtung), When Telegram-Schmalform abends und morgens in Deutsch und Englisch gerendert wird, Then ist jede Nachricht Zeichen für Zeichen gleich der eingefrorenen Ausgabe. — Beleg: _nacht_wertzeile waehlt night_min/night_felt ueber tiefst_quelle (AC-3)
- [x] **AC-4:** Given Ampel-Alarme für Temperatur, Tiefsttemperatur, Niederschlag und Gewitter mit Hagel, When der Alarmtext in Deutsch und Englisch gebaut wird, Then stimmen Seitenbeschriftung, Gewitterstufe und Hagelhinweis Zeichen für Zeichen mit dem Vorher-Stand überein. — Beleg: _ampel_label liest ampel_seite_label (AC-4)
- [x] **AC-5:** Given eine Kopie des Katalogs mit einem verfälschten Feld (`wind_chill` mit `tiefst_quelle="min"`, `thunder` ohne `stufenwert`, `precipitation` ohne `ampel_seite_label`), When die Gleichheitstests laufen, Then wird jede dieser Verfälschungen von mindestens einem Test erkannt. — Beleg: die drei Verfaelschungen wurden zusaetzlich eigenhaendig mutiert und sind rot (AC-5)

## Dialog

### Runde 1
Runde 1 (Risiko hoch, Basis c5a43b0c0): Gezielte Tests laufen gruen (Ratsche, #4094-Gleichheitstests, 4081-Golden, Kanal-Matrix; Ausgabe docs/artifacts/telegram-schmalform-alarm-katalog/adversary-tests.txt). Mutations-Gegenprobe per String-Ersetzung mit externer Sicherung (scratchpad/bak): 19 Verfaelschungen (Katalogfelder tiefst_quelle an wind_chill/temperature/temperature_night/wind_chill_night, stufenwert/hagel_aussage an thunder, ampel_seite_label an allen drei Groessen; narrow.py Abend-Nachtwert, night_min/night_felt-Wahl, in_windzelle, Gewitter-Zweige; hours.py drei Zweige; project.py Hagel; render.py Seitenlabel) -> alle von mindestens einem Test erkannt. Einzige Ueberlebende in den Zielsuiten: hours._stage Gewitter-Zweig; wird von tests/tdd/test_alert_hour_rows.py (test_ac10) gefangen, also wirkend geprueft. Alle Dateien nach jeder Mutation identisch wiederhergestellt (diff gegen Sicherung leer, git status ohne Aenderung an Tracked-Dateien).

### Runde 2
Runde 2 (Aequivalenz der Ausgabe): Vergleich alt (git archive c5a43b0c0) gegen neu per _overview_line. temperature/wind_chill abends/morgens byte-gleich. Abweichung: Fuer temperature_night und wind_chill_night liefert _overview_teile jetzt Wanderextrema/Nachtwert (alt "N –", neu "N -1.0-9.0"), weil die Bedingung 'quelle' statt metric_id in (temperature, wind_chill) lautet und tiefst_quelle auch an *_night haengt. Produktiv unerreichbar: _blick_zeilen (narrow.py:1295) verlaesst *_night-Kennungen vor _overview_teile; weitere Aufrufer gibt es nur im Test (_overview_line). Latente Verhaltensaenderung, LOW. Kennungen nicht versteckt: im Quelltext der vier Dateien keine Variablen-Verschiebung; verbleibend nur nicht-gezaehlte Literale (narrow.py:1305/1306 'temperature_night'/'wind_chill_night' in enabled, :275, :1132 thunder), alle ausserhalb der 13 Fundstellen. Windrichtung/enabled-Ausdruecke unveraendert; in_windzelle ist aequivalent zu wind_direction (windzelle_richtung).

### Runde 3
Runde 3 (Code-Belege je AC):
Code reference: src/output/renderers/narrow.py:464 -- _overview_teile liest quelle = tiefst_quelle(metric_id), keine Kennungs-Verzweigung (AC-1)
Code reference: src/output/renderers/alert/hours.py:39 -- ist_stufenwert statt Kennungsvergleich (AC-1)
Code reference: src/app/metric_catalog.py:169 -- Felder tiefst_quelle/stufenwert/hagel_aussage/ampel_seite_label; tiefst_quelle an temperature, temperature_night, wind_chill, wind_chill_night (AC-2)
Code reference: src/output/metric_format.py:588 -- Leser tiefst_quelle, ist_stufenwert, traegt_hagel, ampel_seite_label (AC-2)
Code reference: src/output/renderers/narrow.py:1268 -- _nacht_wertzeile waehlt night_min/night_felt ueber tiefst_quelle (AC-3)
Code reference: src/output/renderers/narrow.py:1301 -- in_windzelle statt wind_direction (AC-3)
Code reference: src/output/renderers/alert/project.py:311 -- traegt_hagel (AC-4)
Code reference: src/output/renderers/alert/render.py:239 -- _ampel_label liest ampel_seite_label (AC-4)
Code reference: tests/tdd/test_schmalform_alarm_katalog_4094.py:228 -- test_ac5_verfaelschtes_katalogfeld_faellt_im_gleichheitstest_auf; die drei Verfaelschungen wurden zusaetzlich eigenhaendig mutiert und sind rot (AC-5)
Finding F001 (LOW, edge_case): src/output/renderers/narrow.py:464 -- tiefst_quelle an *_night-Kennungen aktiviert in _overview_teile Wanderextrema/Nachtwert (alt N - , neu N -1.0-9.0); produktiv unerreichbar, da _blick_zeilen *_night vorher abzweigt; kein Test bewacht das. Abhilfe: Zweig auf Kennungen ohne _night begrenzen oder Nachtkennungen im Test festhalten.

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Vorbedingung: eingefrorene Vorher-Ausgabe tests/fixtures/schmalform_alarm_4094_vorher.json (Commit 112bf5b47, vor Code-Aenderung 7f..a622950ca). Eingaben stammen aus festen Datenreihen ueber die echten Renderer (tests/tdd/_schmalform_alarm_4094_faelle.py), kein Mock; Gegenstand der Gleichheit ist nur Stand c5a43b0c0 -> HEAD.

## Verdict
**VERIFIED**

Alle 5 ACs belegt, 19 Mutationen in Katalog, Leser und Aufrufern von Tests gefangen, Ausgabe fuer produktive Pfade unveraendert. Einziger Befund F001 (LOW, latent, unerreichbar). Ausgabegleichheit durch Alt/Neu-Vergleich bestaetigt.

## Geprüfte Dateien

- sha256:559bd19e5568d196a0ce3d053dac9c28b4b6801098e88bd00531b3c2a5713e27  src/app/metric_catalog.py
- sha256:c7d8cb1525e37691825df6e956fdcffaf625fc2e44f5fee687d2e97a2117a991  src/output/metric_format.py
- sha256:7ace7351eecff4c5041249f7e28fe356c871470baa1e37594081ba265cfc8ebc  src/output/renderers/alert/hours.py
- sha256:491a65cfe009be49a09f1a83554973e3f14a8cf04dc0a3249fe9861da7dcd247  src/output/renderers/alert/project.py
- sha256:0f3e3cfe0a691f981f202f4fe91b22df67acd2ef822d0c301fe2dbfa10cefa47  src/output/renderers/alert/render.py
- sha256:4433cc4b8ae5ea918e597cc69dcce7fcfaefa7c71035f52ca3af3d95366fe3b8  src/output/renderers/narrow.py
- sha256:de8edfdff50380b82ab6b05be3b644b4a682dc327974b0b3a004d30551596da7  tests/tdd/test_schmalform_alarm_katalog_4094.py

## Prüfbasis

- base: c5a43b0c020ac29398b44f43a0d7af9277389b5a
- blob:7b8daf4399147de329da2e1b1967bf8a812d0111  src/app/metric_catalog.py
- blob:92d65dbc402b79feaeceb66babda19ef828c2857  src/output/metric_format.py
- blob:52fb11e15026a927913839612a068d91da04df16  src/output/renderers/alert/hours.py
- blob:07d188bb2ff81f30efb00d5b4ee5779ea0bbd69f  src/output/renderers/alert/project.py
- blob:e0f9ce36f4997c1bcdb4c2b575c1ba1bfdf6d16b  src/output/renderers/alert/render.py
- blob:8d86ca33551e23272dd4b554fe7f2ace08dab231  src/output/renderers/narrow.py
- blob:7aedaac0c26d6f0ea28cf391a45170a18eeca893  tests/tdd/test_schmalform_alarm_katalog_4094.py
- fp:b816e7cd457d16fdde5c50e4de09d65fdc49469e79c7863bc7207c7c5bc3adf6  src/app/metric_catalog.py
- fp:628ed713028d4924d6cad32c492a756010ad654990be8687e96ea7a3697824b8  src/output/metric_format.py
- fp:62bbc3f87467459a01f9620a6daad130a291b89eacf70ab13c7371ccc0c81975  src/output/renderers/alert/hours.py
- fp:0a5ab4bd7565b06133e158fbfe9e8deae522acf9a3b0d6fc52d1f0b8096246d2  src/output/renderers/alert/project.py
- fp:5118377ef4a70c635a0c13285be36187e1884b7fa48d6d69c17612420441c219  src/output/renderers/alert/render.py
- fp:c23f3e01521c4adecd1a23725f0058010f8cc66f30f98c8a3aea40c1f1c768af  src/output/renderers/narrow.py
- fp:489040b075c032b5ae4c769e73d3cdfdf5a46b3f97fc8722139bd8f1ac0ce039  tests/tdd/test_schmalform_alarm_katalog_4094.py
