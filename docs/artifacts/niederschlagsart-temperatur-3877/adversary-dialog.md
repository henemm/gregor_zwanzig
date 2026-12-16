# Adversary Dialog — niederschlagsart-temperatur-3877
Spec: docs/specs/modules/fix_3877_niederschlagsart_temperatur.md
Datum: 2026-12-15 21:28

## Checkliste
- [x] **Input:** Zeitreihe nach dem Lückenfüllen mit `t2m_c`, `wmo_code`, `precip_type`.
  - Beleg: Aufruf nach Lückenfüllen und _enrich_thunder
Code reference: src/providers/openmeteo.py:1375
- [x] **Output:** `wmo_code` und `precip_type` je Stunde gemäß Regel; Tageswert, Wort, Kürzel, Symbol, MCP- und Vergleichsausgabe leiten daraus ab.
  - Beleg: eigenes Skript des Prüfers: 61/RAIN bei -10 °C → 71/SNOW, 73/SNOW bei 8 °C → 63/RAIN
Code reference: src/app/precip_consistency.py:32
- [x] **Side effects:** keine; kein neuer Abrufparameter, kein Cache-Eingriff.
  - Beleg: Diff nur Import und Aufruf
Code reference: src/providers/openmeteo.py:48
- [x] **AC-1:** Given die Quelle meldet bei strengem Frost (z. B. -10 °C) Regen / When das Briefing für diese Stunde erstellt wird / Then steht als Art Schnee und das Wettersymbol ist ein Schneesymbol, nie Regen.
  - Beleg: test_ac1_*, Mutationen der Tabelleneinträge gefangen
Code reference: src/app/precip_consistency.py:25
- [x] **AC-2:** Given die Quelle meldet ab 5 °C Schnee / When das Briefing erstellt wird / Then steht als Art Regen und das Symbol ist ein Regensymbol.
  - Beleg: test_ac2_*, Mutation 77→61 und 85 entfernt gefangen
Code reference: src/app/precip_consistency.py:28
- [x] **AC-3:** Given die Temperatur liegt im Übergangsbereich / When das Briefing erstellt wird / Then gilt die Angabe der Quelle; genau -2,0 °C und 4,9 °C bleiben unverändert, -2,1 °C und genau 5,0 °C werden angeglichen.
  - Beleg: Schwellen und Operatoren mutiert, alle gefangen
Code reference: src/app/precip_consistency.py:35
- [x] **AC-4:** Given die Quelle meldet gefrierenden Regen oder gefrierenden Niesel (Code 56, 57, 66, 67) / When das Briefing erstellt wird / Then bleiben Code und Art gefrierender Regen bei jeder Temperatur erhalten, denn die Warnung davor darf nie verschwinden.
  - Beleg: test_ac4_*, Mutation FREEZING_RAIN→SNOW gefangen
Code reference: src/app/precip_consistency.py:44
- [x] **AC-5:** Given ein Gewitter mit Niederschlag (Code 95, 96, 99, auch mit Hagel) bei Frost / When das Briefing erstellt wird / Then ist die Art Schnee, während Gewitterstufe, Hagelhinweis und Gewittersymbol bleiben.
  - Beleg: test_ac5_*, Mutation Gewitter mappen gefangen
Code reference: src/app/precip_consistency.py:25
- [x] **AC-6:** Given eine trockene Stunde, eine Stunde ohne Temperatur oder eine ohne Wettercode / When das Briefing erstellt wird / Then entsteht nie eine neue Art, alle Mengen bleiben unverändert und es gibt keinen Fehler; ohne Temperatur oder ohne Wettercode bleibt die Stunde ganz unverändert, bei einer trockenen Stunde (0,0 mm) passt sich nur ein vorhandenes Regen- oder Schneesymbol der Temperatur an.
  - Beleg: test_ac6_*, Mutationen Guard weg und Art neu anlegen gefangen
Code reference: src/app/precip_consistency.py:33
- [x] **AC-7:** Given Temperatur oder Wettercode fehlen im Hauptmodell und kommen erst aus dem Ersatzmodell / When das Briefing erstellt wird / Then gilt die Regel mit dem endgültigen Wert.
  - Beleg: test_ac7_*
Code reference: src/providers/openmeteo.py:1340
- [x] **AC-8:** Given ein Frostort und ein Wärmeort im Trip- und im Orte-Briefing / When Mail (Deutsch, Englisch), Telegram, SMS und Premium-SMS erzeugt werden / Then nennen alle vier Kanäle dieselbe passende Art (Wort bzw. Kürzel `PT:S`/`PT:R`); wo ein Kanal ein Wettersymbol zeigt, passt es dazu.
  - Beleg: Kanäle durch test_ac8_* und Staging-Vergleich vorher/nachher; Satz oben in der Trip-Mail vom Prüfer im Nachtrag selbst gerendert (Runde 3)
Code reference: src/output/renderers/compact_summary.py:458
Code reference: src/i18n/messages/de/mail.json:173
Code reference: src/i18n/messages/en/mail.json:173
Code reference: src/providers/openmeteo.py:1375
- [x] **AC-9:** Given Wetterdaten für eine Frost-Stunde werden über die MCP-Wetterausgabe oder die Vergleichs-API abgefragt / When die Antwort erzeugt wird / Then nennt sie einen zur Temperatur passenden Wettercode.
  - Beleg: belegt allein durch test_ac9_*
Code reference: src/providers/openmeteo.py:1375
- [x] **AC-10:** Given die Angleichung wurde schon einmal angewandt oder die Daten kommen aus der Offline-Datenquelle / When sie erneut angewandt wird bzw. das Briefing erstellt wird / Then ändert sich nichts mehr und die Offline-Quelle verhält sich wie die Live-Quelle.
  - Beleg: eigenes Skript: zweimal angewandt identisch für Codes 0 bis 99; Mutation Aufruf entfernt gefangen
Code reference: src/providers/fixture.py:167

## Dialog

Protokoll vom Orchestrator aus dem Bericht des implementation-validator übertragen; beide Runden liefen in einem Agentenlauf.

### Runde 1
**Adversary:** Alle 13 Punkte gegen Code und Verhalten geprüft, eigener Testlauf (110 bestanden, 0 rot, `adversary-test-output.txt`) und eigenes Skript für Randfälle (NaN, MIXED, Code 0/45 ohne Art). Kein Widerspruch zur Spec.
**Implementierer:** Keine Nacharbeit nötig.

### Runde 2
**Adversary:** 21 Mutationen einzeln, 20 gefangen. Überlebt: Aufruf vor statt nach `_enrich_thunder`. Umgehungswege gesucht: beide Rückgabewege von `fetch_forecast`, andere Anbieter, Aggregation, Schnappschüsse, Alarme. Befunde:
- F-ADV1 (LOW, edge_case), src/services/weather_snapshot.py:575: vor der Auslieferung gespeicherte Schnappschüsse behalten den Rohcode.
- F-ADV2 (LOW, anti_pattern), src/providers/openmeteo.py:1371: Reihenfolge gegenüber `_enrich_thunder` ohne Test, heute verhaltensgleich.
**Implementierer:** F-ADV1 als bekannte Folge in ADR-0139 ergänzt. F-ADV2 nachgeprüft: `_enrich_thunder` liest weder `wmo_code` noch `t2m_c` noch `precip_type`, die Mutation ist äquivalent und nicht testbar; der Kommentar an der Aufrufstelle nennt die Reihenfolge.

### Runde 3 (Nachtrag nach Staging-Befund, eigener Prüflauf 2026-12-16)
**Adversary:** Anlass: Auf Staging nannte der Satz oben in der Trip-Mail bei Frost weiter „leichter Regen“ (AC-8). Nachtrag `_precip_wort` über echten Abruf mit lokalem Server gerendert, DE und EN: Gewitter und Hagel bei Frost, Mengen unter 0,1 mm, Schnee-Code bei 8 °C, Übergangsbereich, gemischte Zeiträume, Nacht am Ziel. Satz und Stunden widersprachen sich nie. Regen-Fälle nutzen denselben Katalogschlüssel wie vorher.
**Implementierer:** Keine Nacharbeit nötig.

### Runde 4
**Adversary:** Kompakte Trip-Mail gerendert: enthält den Satz nicht und nennt keine Art. Rückfall auf den Mail-Klartext in `notification_service.py` nur gelesen, kein neuer Widerspruch. 15 Mutationen, alle gefangen; 678 Tests benannter Dateien grün. Befunde:
- F-A (LOW, edge_case), src/output/renderers/day_window.py:61: doppelte Stunde aus Segment und Nacht behält nur eine Art; nicht reproduzierbar.
- F-B (LOW), src/output/renderers/sms_trip.py:128: Alarm-Altweg nennt „Regen“ ohne Temperatur; kein Aufrufer in src und api gefunden.
**Implementierer:** Beide ohne Änderung hingenommen: F-A nicht erreichbar, F-B außerhalb der Spec.

## Herkunft der Vorbedingungen

- Regencode bei Frost: real von Open-Meteo geliefert (Messung 25 Orte, 38 Tage); die Tests speisen ihn über einen lokalen HTTP-Server in den echten `fetch_forecast`.
- Temperatur oder Code erst aus dem Ersatzmodell: entsteht in der echten Kette über `_merge_fallback`, ebenso im Test.
- Das Prüfer-Skript baut Datenpunkte direkt, nur als Ergänzung für Randfälle.

## Verdict
**VERIFIED**

## Geprüfte Dateien

- sha256:9cf365007e7d55765784f64bb75f15ea2a29494130bcb34bf0979b61363a1de7  src/app/precip_consistency.py
- sha256:227f92d5d2535a118894d3b7ba8434bca99ca9778bf69bcf4e9b3bbcd00b65af  src/providers/fixture.py
- sha256:f05cdf4806c33a01adf01f9c6f026e07e2c03bd3c52ed0fcf3540cc4988836ab  src/providers/openmeteo.py

## Prüfbasis

- base: 6aa46855571972e99aee5751e1b6bb4ec0301c9c
- blob:b161481d9245619b45caf2d0f323670328b9d29d  src/app/precip_consistency.py
- blob:43d815c4a54a09c440e3ac281a312d0b45319f3c  src/providers/fixture.py
- blob:6756a0fc9ee80218dbf21f46fae918a4509ccd59  src/providers/openmeteo.py
- fp:571baeff0d2230a3169c234bed306a97b4e06fe3cd0cd68541fbb1ef1c133d32  src/app/precip_consistency.py
- fp:2e25591ef03cb74033a9b377c5a7f9a5bb9d97c0e983286f2c4afb39c08a8b11  src/providers/fixture.py
- fp:cd9b5f6dee2916f92bd5d04aa3a23bf30598d8ca7e57adc5df909795990ba08f  src/providers/openmeteo.py

## Geprüfte Dateien

- sha256:9cf365007e7d55765784f64bb75f15ea2a29494130bcb34bf0979b61363a1de7  src/app/precip_consistency.py
- sha256:227f92d5d2535a118894d3b7ba8434bca99ca9778bf69bcf4e9b3bbcd00b65af  src/providers/fixture.py
- sha256:f05cdf4806c33a01adf01f9c6f026e07e2c03bd3c52ed0fcf3540cc4988836ab  src/providers/openmeteo.py

## Prüfbasis

- base: 6aa46855571972e99aee5751e1b6bb4ec0301c9c
- blob:b161481d9245619b45caf2d0f323670328b9d29d  src/app/precip_consistency.py
- blob:43d815c4a54a09c440e3ac281a312d0b45319f3c  src/providers/fixture.py
- blob:6756a0fc9ee80218dbf21f46fae918a4509ccd59  src/providers/openmeteo.py
- fp:571baeff0d2230a3169c234bed306a97b4e06fe3cd0cd68541fbb1ef1c133d32  src/app/precip_consistency.py
- fp:2e25591ef03cb74033a9b377c5a7f9a5bb9d97c0e983286f2c4afb39c08a8b11  src/providers/fixture.py
- fp:cd9b5f6dee2916f92bd5d04aa3a23bf30598d8ca7e57adc5df909795990ba08f  src/providers/openmeteo.py

## Geprüfte Dateien

- sha256:9cf365007e7d55765784f64bb75f15ea2a29494130bcb34bf0979b61363a1de7  src/app/precip_consistency.py
- sha256:227f92d5d2535a118894d3b7ba8434bca99ca9778bf69bcf4e9b3bbcd00b65af  src/providers/fixture.py
- sha256:f05cdf4806c33a01adf01f9c6f026e07e2c03bd3c52ed0fcf3540cc4988836ab  src/providers/openmeteo.py

## Prüfbasis

- base: 6aa46855571972e99aee5751e1b6bb4ec0301c9c
- blob:b161481d9245619b45caf2d0f323670328b9d29d  src/app/precip_consistency.py
- blob:43d815c4a54a09c440e3ac281a312d0b45319f3c  src/providers/fixture.py
- blob:6756a0fc9ee80218dbf21f46fae918a4509ccd59  src/providers/openmeteo.py
- fp:571baeff0d2230a3169c234bed306a97b4e06fe3cd0cd68541fbb1ef1c133d32  src/app/precip_consistency.py
- fp:2e25591ef03cb74033a9b377c5a7f9a5bb9d97c0e983286f2c4afb39c08a8b11  src/providers/fixture.py
- fp:cd9b5f6dee2916f92bd5d04aa3a23bf30598d8ca7e57adc5df909795990ba08f  src/providers/openmeteo.py

## Geprüfte Dateien

- sha256:9cf365007e7d55765784f64bb75f15ea2a29494130bcb34bf0979b61363a1de7  src/app/precip_consistency.py
- sha256:227f92d5d2535a118894d3b7ba8434bca99ca9778bf69bcf4e9b3bbcd00b65af  src/providers/fixture.py
- sha256:f05cdf4806c33a01adf01f9c6f026e07e2c03bd3c52ed0fcf3540cc4988836ab  src/providers/openmeteo.py

## Prüfbasis

- base: 6aa46855571972e99aee5751e1b6bb4ec0301c9c
- blob:b161481d9245619b45caf2d0f323670328b9d29d  src/app/precip_consistency.py
- blob:43d815c4a54a09c440e3ac281a312d0b45319f3c  src/providers/fixture.py
- blob:6756a0fc9ee80218dbf21f46fae918a4509ccd59  src/providers/openmeteo.py
- fp:571baeff0d2230a3169c234bed306a97b4e06fe3cd0cd68541fbb1ef1c133d32  src/app/precip_consistency.py
- fp:2e25591ef03cb74033a9b377c5a7f9a5bb9d97c0e983286f2c4afb39c08a8b11  src/providers/fixture.py
- fp:cd9b5f6dee2916f92bd5d04aa3a23bf30598d8ca7e57adc5df909795990ba08f  src/providers/openmeteo.py

## Geprüfte Dateien

- sha256:9cf365007e7d55765784f64bb75f15ea2a29494130bcb34bf0979b61363a1de7  src/app/precip_consistency.py
- sha256:227f92d5d2535a118894d3b7ba8434bca99ca9778bf69bcf4e9b3bbcd00b65af  src/providers/fixture.py
- sha256:f05cdf4806c33a01adf01f9c6f026e07e2c03bd3c52ed0fcf3540cc4988836ab  src/providers/openmeteo.py

## Prüfbasis

- base: 7a5acbdfcdc48ebcf063d5f43a7c4618d7652007
- blob:b161481d9245619b45caf2d0f323670328b9d29d  src/app/precip_consistency.py
- blob:43d815c4a54a09c440e3ac281a312d0b45319f3c  src/providers/fixture.py
- blob:6756a0fc9ee80218dbf21f46fae918a4509ccd59  src/providers/openmeteo.py
- fp:571baeff0d2230a3169c234bed306a97b4e06fe3cd0cd68541fbb1ef1c133d32  src/app/precip_consistency.py
- fp:2e25591ef03cb74033a9b377c5a7f9a5bb9d97c0e983286f2c4afb39c08a8b11  src/providers/fixture.py
- fp:cd9b5f6dee2916f92bd5d04aa3a23bf30598d8ca7e57adc5df909795990ba08f  src/providers/openmeteo.py

## Geprüfte Dateien

- sha256:c46faf967d2f525240f4de9075697fd5268fa7a8c8b67ffe057dbe53052e2975  src/app/precip_consistency.py
- sha256:200db66516349c35c9fac39e3bbc9f5c9c311862751995dae90e710549c46689  src/providers/fixture.py
- sha256:202890c09c1e6e48114e16a4e0d28362f17f03ce9c0fb7184a5c304c76a20f8e  src/providers/openmeteo.py

## Prüfbasis

- base: d21465d372adc1a09bab24bdbe4ec2c2c54a9234
- blob:420c31b6765259959e0e20450b5e476a139eb9ee  src/app/precip_consistency.py
- blob:62a699b1f95fe0adbce2da2628f7053aa99af034  src/providers/fixture.py
- blob:694cc573d8629a90243c56cc031f59427c12d8f6  src/providers/openmeteo.py
- fp:61fb343ff79815c482d2279ceb8c48e0a167fe4b189ebf291826f42933312a6a  src/app/precip_consistency.py
- fp:b6522cd50ba3fc4080f02b9a0b7d7b8664e787a0d711b46e785d840a3082519b  src/providers/fixture.py
- fp:2a04dd2d97f3aa63fbb164cf4d41cfa8c17056bfaf2ce06cf03a2c0faf3cffc2  src/providers/openmeteo.py

## Geprüfte Dateien

- sha256:c46faf967d2f525240f4de9075697fd5268fa7a8c8b67ffe057dbe53052e2975  src/app/precip_consistency.py
- sha256:207c6242d8c12721a642166aa4af09efbec9ce989987f48c9416c08d1700bee2  src/i18n/messages/de/mail.json
- sha256:a01d5441bce758776dfdab9ff6e091f2e5cc2ee8119617efadcbd4ecb380e988  src/i18n/messages/en/mail.json
- sha256:d2ab15f018d3574bca6eae1be759e0faa4c0c763716cd709ebc582f570602ee2  src/output/renderers/compact_summary.py
- sha256:200db66516349c35c9fac39e3bbc9f5c9c311862751995dae90e710549c46689  src/providers/fixture.py
- sha256:202890c09c1e6e48114e16a4e0d28362f17f03ce9c0fb7184a5c304c76a20f8e  src/providers/openmeteo.py

## Prüfbasis

- base: 1974b6da8fbe37fe7acd7c618a5b1807af7397ed
- blob:420c31b6765259959e0e20450b5e476a139eb9ee  src/app/precip_consistency.py
- blob:dd1a5e9f6eca1ede1b24995a921089b14c24a247  src/i18n/messages/de/mail.json
- blob:394089c669d323a524c5c1509796778f523f5709  src/i18n/messages/en/mail.json
- blob:a2e0407ef09e7408582e0b4d0fe685ab92f9a52b  src/output/renderers/compact_summary.py
- blob:62a699b1f95fe0adbce2da2628f7053aa99af034  src/providers/fixture.py
- blob:694cc573d8629a90243c56cc031f59427c12d8f6  src/providers/openmeteo.py
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  src/app/precip_consistency.py
- fp:14902870c0c5c52e2bb37f2f9297f895551e0ad8eeab3e8191ac0dc2bfe8ded6  src/i18n/messages/de/mail.json
- fp:b21f04c783208fbbff78cd1cc430de63598bbfaae7965ebd2bf891af6da0905b  src/i18n/messages/en/mail.json
- fp:018728384d0878185de012b3d0c45eceb51c0247edc70df1ae2718558dfd9d29  src/output/renderers/compact_summary.py
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  src/providers/fixture.py
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  src/providers/openmeteo.py
