# Adversary Dialog — feat-3900-ausblick-tagesfenster
Spec: docs/specs/modules/orte_ausblick_tagesfenster_vollstaendig.md
Datum: 2026-12-17

## Checkliste (Stand nach Runde 2)
- [x] **Input/Output/Side effects**: belegt, mit Befund F001 (Zusatzabruf-Umfang)
- [x] **AC-1** PROVEN: test_3900 ac1 x4 Darstellungen; Mutation A3-A7 rot
- [x] **AC-2** PROVEN: Mutation A1, A3-A6, F7 rot
- [x] **AC-3** PROVEN: Fensterfilter vor summarize_points (compare_html.py:1508), Mutation A1 rot
- [x] **AC-4** PROVEN, Randstunde jetzt bewacht (Runde 3): B1, B2, F4b rot
- [x] **AC-5** PROVEN: Mutation C1-C4, C12 rot
- [x] **AC-6** PROVEN: C5, C6, C7, C10, C11 rot; C8b/C9b jetzt rot (Runde 3)
- [x] **AC-7** PROVEN (Runde 3): zuvor DISPROVEN (F001); jetzt kein Zusatzabruf bei end <= Modellende (Probe end05, end06, Berlin 06:59/07:30), Zusatzabruf nur bei end > Modellende (end07)
- [x] **AC-8** PROVEN: C13 rot
- [x] **AC-9** PROVEN: C14-C17, D1-D3 rot
- [x] **AC-10** PROVEN: B3, B5, B6, F1 rot
- [x] **AC-11** PROVEN: B7, B8 rot; B9b, G2b jetzt rot (Runde 3)
- [x] **AC-12** PROVEN: Mutation A3-A7 rot; test_ac12 zwei Nutzer
- [x] **AC-13** PROVEN: Trip-Zeilenbau (build_outlook_row) nicht im Diff; test_trip_outlook_parity gruen
- [ ] **AC-14** offen, Nachweis auf Staging mit echter Mail und Telegram (kein Befund) — NACHGELAGERT

## Dialog

### Runde 1 (Pruefung der Umsetzung)
**Adversary:** Tests gelaufen (alle benannten Dateien gruen, siehe unten). Diff gegen Spec gelesen, Bestandstests/Referenzen geprueft:
- test_compare_outlook_day_boundary 22-4 -> 22-0: begruendet (Fixture 72 h), AC-7 des Tests (beide Detailtage uebersprungen) bleibt unveraendert streng; Fenster ueber Mitternacht wird in test_3900/test_3901 mit Folgemorgen separat bewacht. Kein Abschwaechen der Zusicherung, aber das Bestandstest-Fenster 22-4 ist nicht mehr abgedeckt (LOW).
- _3869_orte_telegram_helfer 6-23 -> 0-23, test_compare_local_time_basis (0,23), test_thunder_origin_outlook (4,19): Fixtures an das neue Verhalten angepasst, Zusicherungen gleich; Referenzdateien golden_3237/feat_3373/ein_vokabular_3101: Beispielwerte folgen dem Beispielfenster 9-16 (placements_beispiel.py:23 VERSION 4); nachgerechnet gegen _punkt() (nasse Stunden 13-16 im Fenster -> "wechselhaft", Temperatur 16/20): kein eingefrorener Fehler. VERSION-Rueckdrehung wird vom Fingerabdruck-Test gefangen (G1).
- Zeitzonen-Waechter: neuer DAUERHAFT-Eintrag fuer compare_fetch_window::0 (tz=None = UTC-Tag); begruendet.
- Mutations-Gegenprobe: siehe Tabelle. Zwei Pflichtfragen: Zusicherung dort geprueft, wo sie wirkt? Ja fuer alle vier Darstellungen (je eigene Mutation A3-A7 rot) und fuer die Gewitterleiter (C16/C17/D1-D3 am Etappenweg und am Provider).
**Implementierer:** (kein Gegenpart in diesem Lauf; Antwort ausstehend)

### Runde 2 (Gegenprobe der Funde)
**Adversary:** Neue Proben, die Runde 1 nicht abdeckte:
1. Zusatzabruf-Haeufigkeit: Provider mit Erstmodell-Ende 18.12. 06 UTC, `end`=18.12. 05:00 abgerufen -> zweiter Abruf (`/v1/dwd-icon`, 18.12.-18.12.) und `extension_model=icon_eu`, obwohl der Aufrufer nichts nach 05:00 braucht. Ursache: `punkte_hinter_modellende(timeseries)` (openmeteo.py:549) wertet den ganzen Resttag der Antwort aus, nicht `end`. Trip/Alarm rufen mit Segmentende, nicht Tagesende. -> F001.
2. Aenderungsalarm bei weitergerueckter Modellgrenze: beide Richtungen mit festem CAPE kein Alarm (test_ac9). Echter Sprung ueber den Wechsel: cape_max_jkg 100 (ICON-EU, alt) -> 2500 (AROME, neu) wird unterdrueckt (Herkunft verschieden, weather_change_detection.py:878), thunder_level_max NONE -> LOW ebenfalls ohne Alarm; HIGH (Wettercode 99, CAPE 3000) loest ueber thunder_level_max aus (alt NONE/LOW -> HIGH). Entwarnung HIGH-frei LOW -> NONE ohne Alarm (bestehende Stufenregel). Ergebnis: kein verschluckter HOHER Alarm; leichte Stufen am Wechsel werden bewusst nicht gemeldet. -> F004 (LOW, AMBIGUOUS-Hinweis).
3. Mutationen mit weiteren Randfaellen (F3, F4, B9, C8, C9, G2) bleiben gruen -> F002/F003.
**Implementierer:** (Antwort ausstehend)

## Mutationstabelle
Zielsuite je Lauf: test_3900 + test_3901 (+ Randsuiten, wo vermerkt). Sicherung je Datei unter /tmp/claude-1000/s/375236417534/scratchpad/mut/bk, byte-genau zurueckgespielt; Arbeitsbaum- und Index-Pruefsumme identisch.

| ID | Verfaelschung | fangender Test |
|---|---|---|
| A1 | HTML-Ausblick ohne Fensterfilter | test_3900 ac2[html] |
| A2 | Fensterstunden nicht an `_outlook_row` | test_3900 ac1[html] |
| A3 | Klartext Fenster fest (0,23) | test_3900 ac2[klartext] |
| A4 | Telegram Fenster fest | test_3900 ac2[telegram] |
| A5 | Kompakt Fenster fest | test_3900 ac2[kompakt] |
| A6 | HTML-Block Fenster fest (compare_html.py:2147) | test_3900 ac2[html] |
| A7 | `_render_location_outlook` Fenster fest 4-19 | test_3900 ac1[html] |
| B1 | +48 h bei Mitternachtsfenster entfernt | test_3900 ac4 |
| B2 | Folgemorgen-Punkte entfernt | test_3900 ac4 |
| B3 | Vollstaendigkeitsregel aus | test_3901 ac10[21] |
| B4 | Versatz Mitternachtsfenster 0 | test_3901 ac10_fenster_ueber_mitternacht |
| B5 | `>=` -> `>` | test_3901 ac10[22] |
| B6 | Temperatur-Pruefung -> alle Punkte | test_3901 ac10[21] |
| B7 | Ortszone nicht an Abruf | test_3900 ac11_utc_minus_8 |
| B8 | kein Maximum im Abrufende | test_3900 ac11_maximum |
| B9 | `minutes=59` entfernt | NICHT GEFANGEN (F003) |
| C1 | Ergaenzungsaufruf entfernt | test_3901 ac5 |
| C2 | dni nicht in _PARAM_TO_FIELD | test_3901 ac5 |
| C3 | alle Punkte ergaenzt | test_3901 ac5 (Zeile 157) |
| C4 | Modellende-Stunde mit ergaenzt | test_3901 ac5 |
| C5 | Endpunkt-Dedupe weg | test_3901 ac6 |
| C6 | icon_d2 erlaubt | test_3901 ac6 icon_eu |
| C7 | kein Abbruch nach Abdeckung | test_3901 ac6 |
| C8 | Endpruefung `ende < fehlend[0]` weg | NICHT GEFANGEN (F003) |
| C9 | weitestreichende Reihe -> erste | NICHT GEFANGEN (F003) |
| C10 | ohne gemeinsame Frist | test_3901 ac6 Frist |
| C11 | Fehler werfen statt verschlucken | test_3901 ac5/ac6 |
| C12 | ganze Spanne statt ab Modellende | test_3901 ac6 |
| C13 | fallback_model gesetzt | test_3901 ac8 |
| C14 | extension_cape_hours leer | test_3901 ac9 |
| C15 | alle fehlenden Stunden als CAPE-ergaenzt | test_3901 ac9 |
| C16 | Leiter je Stunde aus | test_3901 ac9 |
| C17 | Erstmodell-Leiter fuer Ergaenzung | test_3901 ac9 |
| D1-D3 | cape_model_id immer Erst-/immer Ergaenzungsmodell/any | test_3901 ac9 (Zeilen 410/421) |
| F1 | Logmeldung entfernt | test_3901 ac10 (caplog) |
| F2 | leere Tageszeile erlaubt | test_3900 ac4 |
| F3 | `start >= end` als Mitternachtsfenster | NICHT GEFANGEN (F003) |
| F4 | Folgemorgen `< end_hour` statt `<=` | NICHT GEFANGEN (F002) |
| F6 | Default-Abrufende +1 Tag | test_3900 ac11 / cache-Test |
| F7 | Nachtzusatz-Fenster fest 4-19 | test_3900 ac1[html] |
| F8 | Vollstaendigkeit gegen start_hour | test_3901 ac10 |
| F9 | CAPE-Stunden aus allen fehlenden | test_3901 ac9 |
| F10 | fallback_reason zuruecksetzen | test_3901 (echter Ausfall) |
| G1 | placements VERSION 4 -> 3 | test_placements_tabelle_endpoint t7 Fingerabdruck |
| G2 | `ortstag` aus UTC statt Ortsdatum | NICHT GEFANGEN (F003, nur Ueberabruf im Westen) |

## Befunde
F001 HIGH spec_violation — Code reference: src/providers/openmeteo.py:549. `punkte_hinter_modellende(timeseries)` prueft den ganzen Antwort-Resttag, nicht das angefragte `end`. Spec AC-7: Reicht das Erstmodell bis zum Ende des Abrufzeitraums, kein Zusatzabruf. Probe: Erstmodell bis 06 UTC, end=05:00 -> Zusatzabruf. Wirkt bei Trip- und Alarm-Abrufen (Segmentende statt Tagesende, Alarm alle 15 min), nicht nur im Orte-Bericht. Remediation: `fehlend` auf `dp.ts <= end` (falls `end` gesetzt) begrenzen, Test mit end vor Modellende ergaenzen.
F002 MEDIUM edge_case — Code reference: src/services/comparison_engine.py:325 (Folgemorgen-Bedingung `hour <= end_hour`). Mutation `<` bleibt gruen: die letzte Fensterstunde des Folgemorgens (Rand, Fenster 20-6) ist nicht bewacht. Remediation: Test mit gewittertem/regnerischem Wert genau in end_hour.
F003 LOW anti_pattern — Code reference: src/providers/modellende.py:64 (und :66, comparison_engine.py:258, :60-70). Ungefangen: C8 (Kandidat ohne Reichweite hinter dem Ende wird als Quelle markiert), C9 (weitestreichende statt erste), F3 (Fenster mit Start = Ende als Mitternachtsfenster), B9/G2 (Halbstundenzonen, Ortsdatum). Remediation: je ein Test.
F004 LOW edge_case (Hinweis, kein Blocker) — Code reference: src/services/weather_metrics.py:1056 / weather_change_detection.py:878. Beim Wechsel der CAPE-Herkunft zwischen zwei Laeufen wird ein echter leichter Sprung unterdrueckt (Probe: 100 -> 2500 J/kg). HIGH ueber thunder_level_max wird gemeldet.

### Runde 3 (Nachpruefung der Behebungen)
**Adversary:** Neue Probe F001 am echten Anbieter (lokaler Transport, Erstmodell endet 18.12. 06 UTC): end 05:00 -> 1 Abruf; end 06:00 (gleiches Ende) -> 1 Abruf; end 07:00 -> 2 Abrufe, icon_eu liefert, Reihe bis 23:00 gefuellt; end 07:30 Berlin (=06:30 UTC) und 06:59 Berlin -> 1 Abruf (erste fehlende Stunde 07 UTC liegt nach end, korrekt); end am Vortag -> 1 Abruf. end=None (modellende.py:35): alle Stunden hinter dem Modellende gelten als fehlend (Mutation J1 rot).
Neue Verfaelschungen an den geaenderten Stellen, alle rot: H1 Grenze ignoriert, H2 `<` statt `<=`, H3 ohne to_utc (Zeitzone), H4 end nicht durchgereicht, H5/H6 Reststunden nicht bzw. nur bis end gefuellt, H7 end_date nur erster Tag, H9 Modellende-Stunde mitgefuellt, I1 CAPE-Reststunden gekappt, J1 end=None. Frueher ungefangene: F3b (Start=Ende), F4b (Folgemorgen-Randstunde), B9b (minutes=59), G2b (UTC-Ortsdatum), C8b, C9b jetzt je rot. H8 war ein ungueltiger Mutant (TypeError), durch I1 ersetzt.
Zwischenspeicher: weather_cache.py (`get` Zeile 138) deckt nach Segmentfenster [start,end], und dasselbe `end` geht an den Anbieter; ein spaeteres Segment mit groesserem end wird nicht aus einer kuerzer geholten Reihe bedient, daher kein Loch.
Neue Tests tragen echte Zusicherungen (je durch eine Mutation rot belegt, s. o.); day_boundary hat 22-4 wieder (test_midnight_window_22_4_shows_three_days...). Rueckschritte: 21 benannte Testdateien gruen, Arbeitsbaum, Index und Diff byteidentisch vor/nach.
**Implementierer:** F001: Ausloeser und Reichweite auf `end` begrenzt, dieselbe Antwort fuellt den Rest des Tages; F002/F003: neue Tests; F004: bewusst keine Aenderung (#1601), in ADR-0141 benannt. Adversary: belegt, F004 bleibt LOW-Hinweis, akzeptiert.

## Mutationen Runde 3
| ID | Verfaelschung | Ergebnis |
|---|---|---|
| H1 | Grenze `end` ignoriert | rot (test_3901 ac7 kein Zusatzabruf) |
| H2 | `ts < grenze` | rot (ac7) |
| H3 | end ohne Zonenumrechnung | rot (ac7 mit Zone) |
| H4 | end nicht an Ergaenzung | rot |
| H5 | Reststunden nicht gefuellt | rot (ac7_ende_hinter_dem_modellende) |
| H6 | Reststunden nur bis end | rot |
| H7 | end_date = erster Tag | rot (test_ac5_erstmodell_ganz_ohne_temperatur) |
| H9 | Modellende-Stunde gilt als fehlend | rot (ac5) |
| I1 | CAPE-Reststunden gekappt | rot (ac9 cape_schwelle) |
| J1 | end=None ergaenzt nichts | rot (ac5) |
| F3b, F4b, B9b, G2b, C8b, C9b | s. Runde 1/2 | alle rot (neue Tests) |

## Herkunft der Vorbedingungen
Alle Probedaten kommen aus dem lokalen Open-Meteo-Transport der Tests (tests/tdd/test_3901_modellende_ergaenzung.py) bzw. den Spec-Fixtures; keine Live-Daten.

## Code references (je Datei, aktuell)
Code reference: src/app/models.py:109
Code reference: src/output/renderers/comparison.py:372
Code reference: src/output/renderers/comparison.py:847
Code reference: src/output/renderers/email/compact_compare.py:248
Code reference: src/output/renderers/email/compare_html.py:1508
Code reference: src/output/renderers/email/compare_html.py:2147
Code reference: src/providers/modellende.py:35
Code reference: src/providers/modellende.py:72
Code reference: src/providers/openmeteo.py:550
Code reference: src/providers/openmeteo.py:574
Code reference: src/providers/thunder_enrichment.py:327
Code reference: src/services/comparison_engine.py:194
Code reference: src/services/placements_beispiel.py:23
Code reference: src/services/weather_metrics.py:1056

## Verdict
**VERIFIED**

Runde 3. F001 behoben und belegt, F002/F003 durch neue Tests bewacht (alle zuvor ungefangenen Verfaelschungen jetzt rot), F004 bewusst offen als LOW-Hinweis (Entscheidung #1601, in ADR-0141). AC-1 bis AC-13 belegt, AC-14 offen (Staging).

## Geprüfte Dateien

- sha256:aa597b9ae8aed5e814f547ada8a642ae670f2d3a7f28ab316824109a7ea2b0b0  src/app/models.py
- sha256:404c2d4104dca55237527155757a5d06226c48b6245c4bb12c5d740aed9c62c3  src/output/renderers/comparison.py
- sha256:451fe8cbfa24716cf751b760241e19a85c5c952ce4b0aeaa5a3dfac59b8a5cd8  src/output/renderers/email/compact_compare.py
- sha256:df9878fa6cb7fdef7f89a148a6de1460aebeed308d05fcbd372e0bbf3a730aea  src/output/renderers/email/compare_html.py
- sha256:e47519ff6c7351ac6f38f23dcd866bdd2f5e894f0281a8d2bb1c5d5c3942e581  src/providers/modellende.py
- sha256:26a4e9b2d74888a5e54d970623443e3e86202253def9eb9089414df3788c5a66  src/providers/openmeteo.py
- sha256:201f4c2411537ce00f7c917fbf9dccfe5697b252855047ba1e688efc450d9434  src/providers/thunder_enrichment.py
- sha256:391de5dc4cacbe1b419ffe9e11bc18d07a45357fe7d4b03f69d3bc10abaf70ba  src/services/comparison_engine.py
- sha256:f403ac9609a09083fbc17a313b96dcbf3190a8b84246a98382de8f607a244b29  src/services/placements_beispiel.py
- sha256:f1b0349e6d5a4b2b20e7a2d4de5ba031f8a647ae242cc828135f89924b95c987  src/services/weather_metrics.py

## Prüfbasis

- base: 4f14726cdbe0a8b36d8ab10a1d3a25e5da5bb3a2
- blob:40937b511d54cc418fba7a8809284575d18ca844  src/app/models.py
- blob:ea6d90737af61bd2b1435f5dcfc45a78574b00bd  src/output/renderers/comparison.py
- blob:cfc67038607f66853ffc089b43044be1bca21a4c  src/output/renderers/email/compact_compare.py
- blob:f578e368ee031198815873327a6f02249739334d  src/output/renderers/email/compare_html.py
- blob:fc58cae8de71a9c0cda45ec75aabb2c4b7e47331  src/providers/modellende.py
- blob:df6075f02f3dbb3953965323ac43b1c445d1c1c9  src/providers/openmeteo.py
- blob:af043bccbf8d4c24396b694a07680a7826ee4e84  src/providers/thunder_enrichment.py
- blob:2fba2d903a05ad6a033b4fccd387ceebe85760f9  src/services/comparison_engine.py
- blob:4c3704f74a3d44fd718be8c581c1027e551c8500  src/services/placements_beispiel.py
- blob:d80ebf262c7d57b270a0effbe82bd8e5a22c512e  src/services/weather_metrics.py
- fp:8b7033270b21d7cb3f6510a2c451e29a8a85b251400778b330db7e5257d59d10  src/app/models.py
- fp:e1eab31f553e49a92c66796230fe5440809c4dc0ee3ed6c7d155fd0b0cca1917  src/output/renderers/comparison.py
- fp:8f3f75e3095e6b915d608d3ed921fb858bab92827daebc8bc456b2b0028821aa  src/output/renderers/email/compact_compare.py
- fp:193ac4cd3c433ba7fdef335559008ba77eb3c521afbe511639a13b55643d0aba  src/output/renderers/email/compare_html.py
- fp:9c5946c18967b436c633f7a407ed9329f7d6d217c7850aa214f07d6c86002b72  src/providers/modellende.py
- fp:92537be42ed908990ae15acc03db77831daaf4f36797dbc046a3eb68422cd3d3  src/providers/openmeteo.py
- fp:5d72e62ccde0bdba0a452b24466efe46991e1d83e40f31587fed42037a608b01  src/providers/thunder_enrichment.py
- fp:906ca64ad27e505aee52c4f3d59096835acdf811cc44244cdbfa6c20d3a79798  src/services/comparison_engine.py
- fp:ad16f684746418f64dacf6da044c7bc58b2e2d4c132b7a96b2f9c59f04488833  src/services/placements_beispiel.py
- fp:98f61b50b52aeb463aa342333777d4a2edbdae9d2c7236fa763c8adc70a0eb54  src/services/weather_metrics.py

## Geprüfte Dateien

- sha256:aa597b9ae8aed5e814f547ada8a642ae670f2d3a7f28ab316824109a7ea2b0b0  src/app/models.py
- sha256:404c2d4104dca55237527155757a5d06226c48b6245c4bb12c5d740aed9c62c3  src/output/renderers/comparison.py
- sha256:451fe8cbfa24716cf751b760241e19a85c5c952ce4b0aeaa5a3dfac59b8a5cd8  src/output/renderers/email/compact_compare.py
- sha256:df9878fa6cb7fdef7f89a148a6de1460aebeed308d05fcbd372e0bbf3a730aea  src/output/renderers/email/compare_html.py
- sha256:e47519ff6c7351ac6f38f23dcd866bdd2f5e894f0281a8d2bb1c5d5c3942e581  src/providers/modellende.py
- sha256:26a4e9b2d74888a5e54d970623443e3e86202253def9eb9089414df3788c5a66  src/providers/openmeteo.py
- sha256:201f4c2411537ce00f7c917fbf9dccfe5697b252855047ba1e688efc450d9434  src/providers/thunder_enrichment.py
- sha256:391de5dc4cacbe1b419ffe9e11bc18d07a45357fe7d4b03f69d3bc10abaf70ba  src/services/comparison_engine.py
- sha256:f403ac9609a09083fbc17a313b96dcbf3190a8b84246a98382de8f607a244b29  src/services/placements_beispiel.py
- sha256:f1b0349e6d5a4b2b20e7a2d4de5ba031f8a647ae242cc828135f89924b95c987  src/services/weather_metrics.py

## Prüfbasis

- base: 4f14726cdbe0a8b36d8ab10a1d3a25e5da5bb3a2
- blob:40937b511d54cc418fba7a8809284575d18ca844  src/app/models.py
- blob:ea6d90737af61bd2b1435f5dcfc45a78574b00bd  src/output/renderers/comparison.py
- blob:cfc67038607f66853ffc089b43044be1bca21a4c  src/output/renderers/email/compact_compare.py
- blob:f578e368ee031198815873327a6f02249739334d  src/output/renderers/email/compare_html.py
- blob:fc58cae8de71a9c0cda45ec75aabb2c4b7e47331  src/providers/modellende.py
- blob:df6075f02f3dbb3953965323ac43b1c445d1c1c9  src/providers/openmeteo.py
- blob:af043bccbf8d4c24396b694a07680a7826ee4e84  src/providers/thunder_enrichment.py
- blob:2fba2d903a05ad6a033b4fccd387ceebe85760f9  src/services/comparison_engine.py
- blob:4c3704f74a3d44fd718be8c581c1027e551c8500  src/services/placements_beispiel.py
- blob:d80ebf262c7d57b270a0effbe82bd8e5a22c512e  src/services/weather_metrics.py
- fp:8b7033270b21d7cb3f6510a2c451e29a8a85b251400778b330db7e5257d59d10  src/app/models.py
- fp:e1eab31f553e49a92c66796230fe5440809c4dc0ee3ed6c7d155fd0b0cca1917  src/output/renderers/comparison.py
- fp:8f3f75e3095e6b915d608d3ed921fb858bab92827daebc8bc456b2b0028821aa  src/output/renderers/email/compact_compare.py
- fp:193ac4cd3c433ba7fdef335559008ba77eb3c521afbe511639a13b55643d0aba  src/output/renderers/email/compare_html.py
- fp:9c5946c18967b436c633f7a407ed9329f7d6d217c7850aa214f07d6c86002b72  src/providers/modellende.py
- fp:92537be42ed908990ae15acc03db77831daaf4f36797dbc046a3eb68422cd3d3  src/providers/openmeteo.py
- fp:5d72e62ccde0bdba0a452b24466efe46991e1d83e40f31587fed42037a608b01  src/providers/thunder_enrichment.py
- fp:906ca64ad27e505aee52c4f3d59096835acdf811cc44244cdbfa6c20d3a79798  src/services/comparison_engine.py
- fp:ad16f684746418f64dacf6da044c7bc58b2e2d4c132b7a96b2f9c59f04488833  src/services/placements_beispiel.py
- fp:98f61b50b52aeb463aa342333777d4a2edbdae9d2c7236fa763c8adc70a0eb54  src/services/weather_metrics.py
