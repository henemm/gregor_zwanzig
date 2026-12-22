# Adversary Dialog — dwd-ausfall-erkennen-3879
Spec: docs/specs/modules/fix_3879_dwd_totalausfall.md
Datum: 2026-12-16 11:54

## Checkliste
- [x] **Input:** Abruf der Gewittersignale für einen Ort und ein Zeitfenster; Quelle antwortet nicht, nur mit 404, hängt, oder liefert gültig.
- [x] **Output:** Ausfall ⇒ Vertretung; fällt auch sie aus oder bleibt leer ⇒ Hinweis im Bericht (Mail, Telegram-Langform, Orte-Bericht) und Journal `unavailable`. Gültige Antwort ohne Gewitter ⇒ `ok`, kein Hinweis.
- [x] **Side effects:** zusätzliche Journalzeilen `thunder_<quelle>`; ein Totalausfall kostet zusätzlich den Vertretungsabruf (bis 25 s, ADR-0047 Entscheidung 6); neues Feld `failing_since` im Go-Status.
- [x] **AC-1:** Given die neue DWD-Ablage antwortet für `de_direct` auf jede Datei mit 404 und `eu_direct` liefert Werte / When ein Bericht für einen Ort in Deutschland erzeugt wird / Then springt die Vertretung `eu_direct` ein, der bestehende Hinweis auf die Ersatzquelle steht im Bericht und das Journal führt `thunder_de_direct` mit „unavailable“, `thunder_eu_direct` mit „ok“ sowie den Pfad `thunder` mit „fallback“ statt „ok“.
- [x] **AC-2:** Given beide DWD-Quellen sind tot (Dezemberfall: `de_direct` und `eu_direct` liefern nur 404) / When ein Bericht erzeugt wird / Then enthält er den Hinweis „Gewitterdaten fehlen: Quelle nicht erreichbar, Einschätzung nur aus der Grundvorhersage“ (englisch: „Thunderstorm data missing: source unreachable, assessment based on the general forecast only“) in Mail (HTML, Text und Kompakt), Telegram-Langform und Orte-Bericht, und das Journal führt `thunder` mit „unavailable“.
- [x] **AC-3:** Given `fr_direct` antwortet auf jede Datei mit 404 / When ein Bericht für einen Ort in Frankreich erzeugt wird / Then gilt die Quelle als ausgefallen und `eu_direct` übernimmt als Vertretung, mit Hinweis im Bericht.
- [x] **AC-4:** Given der Météo-France-Dienst hängt und verbraucht mit einem einzigen Abruf das gesamte Zeitbudget / When der Gewitterabruf endet / Then gilt das als Ausfall (nicht als leere Antwort) und die Vertretung greift; ist das Budget dagegen schon abgelaufen, bevor überhaupt abgefragt wurde, gibt es keinen Ausfall.
- [x] **AC-5:** Given die Primärquelle ist ausgefallen und die Vertretung antwortet gültig, liefert aber nur leere Werte / When ein Bericht erzeugt wird / Then führt das Journal „unavailable“ (nicht „ok“) und der Bericht trägt den Hinweis auf fehlende Gewitterdaten.
- [x] **AC-6:** Given der jüngste Modelllauf fehlt noch (404), der Lauf davor liefert / When ein Bericht erzeugt wird / Then gibt es keinen Hinweis, keine Vertretung und keine „unavailable“-Zeile; ebenso bei einer gültigen Antwort ohne Gewitter, bei einem Ort außerhalb des Modellgitters und bei einem Zeitfenster jenseits des Modellhorizonts.
- [x] **AC-7:** Given ein Trip mit mehreren Etappen, auf einer früheren Etappe trägt die Zeitreihe eine Ersatzquellen-Markierung, auf einer späteren fehlen die Gewitterdaten ganz / When der Bericht erzeugt wird / Then enthält er beide Aussagen: die Vertretung und den Hinweis auf fehlende Gewitterdaten.
- [x] **AC-8:** Given der Hinweis auf fehlende Gewitterdaten gilt für den Bericht / When SMS, Premium-SMS und Telegram-Kurzform erzeugt werden / Then bleiben sie unverändert ohne Hinweis und die SMS innerhalb von 160 Zeichen (S2b AC-7).
- [x] **AC-9:** Given der Dienst arbeitet in Frankreich normal, die DWD-Quellen sind tot / When Berichte für Orte in beiden Gebieten laufen / Then führt das Journal je Quelle eigene Pfade (`thunder_de_direct`, `thunder_eu_direct`, `thunder_fr_direct`), und der Erfolg in Frankreich verdeckt den DWD-Ausfall nicht.
- [x] **AC-10:** Given das Journal enthält je Pfad „ok“- und „unavailable“-Zeilen / When der Betriebsstatus abgefragt wird / Then nennt er je Pfad `failing_since` als ältesten Versuch ohne Erfolg (auch Betrieb über die Vertretung) nach dem letzten Erfolg, und `null`, wenn danach keiner folgte.
- [x] **AC-11:** Given eine selten befragte Quelle hat einen einzelnen Fehlversuch ohne Erfolg in den letzten 48 h / When die Betriebsprüfung läuft / Then löst das keinen Alarm aus; bei durchgehendem Ausfall über 48 h löst sie Alarm aus, und fehlt `failing_since` im Status, gilt die bisherige Regel. (nur Gregor-Teil: Feld `failing_since`; Skript in henemm-infra#745 hier nicht geprüft)

## Dialog

### Runde 1
**Adversary:** Beweis je Checklistenpunkt plus 50 Mutationen (46 rot, 4 grün: M16, M17, M18, G1). Roh-Ausgaben: `adversary-tests.txt`, `adversary-mutationen.txt`.
- AC-1, AC-5, AC-9: Vertretung, Markierung, Journal je Quelle.
Code reference: src/providers/thunder_enrichment.py:439
Code reference: src/providers/thunder_enrichment.py:551
Code reference: src/providers/thunder_enrichment.py:572
- AC-1, AC-6: Ausfallregel de_direct.
Code reference: src/providers/dwd.py:866
- AC-2, AC-9: eu_direct meldet Ausfall.
Code reference: src/providers/dwd_eu.py:445
- AC-3, AC-4: Ausfallregel und Budget-Ausstiege fr_direct.
Code reference: src/providers/meteofrance.py:714
Code reference: src/providers/meteofrance.py:777
Code reference: src/providers/meteofrance.py:846
- AC-2, AC-7: Hinweis, Kombination mehrerer Etappen, Sprache.
Code reference: src/output/renderers/fallback_notice.py:159
Code reference: src/output/renderers/fallback_notice.py:222
Code reference: src/output/renderers/email/html.py:302
Code reference: src/output/renderers/narrow.py:1538
- AC-2: Markierung an der Zeitreihe.
Code reference: src/app/models.py:102
- AC-8: Kurzformen rufen `build_fallback_lines` nicht auf; `test_ac8_*` grün.
- AC-10 und Gregor-Teil von AC-11:
Code reference: internal/scheduler/enrichment_health.go:62
Code reference: internal/scheduler/enrichment_health.go:239
- Vertrag der Ausnahme (Docstring).
Code reference: src/providers/base.py:155

Vier angepasste Bestandstests gegengelesen: keine Zusicherung verloren, die die Spec nicht ändert.

**Implementierer:** (nicht beteiligt, Kontext isoliert)

### Runde 2
**Adversary:** Gezielt gegen Schwachstellen (Horizont fr_direct, parallele Abrufe de_direct, ungefangene Ausnahmen, Verlust der Markierung beim Kopieren, gleiche Zeitstempel). Kein Funktionsfehler, Verdict AMBIGUOUS wegen Testlücken:
- F001 (MEDIUM, edge_case): Horizontgrenze und ihre Prüfung im Lauf-Rückfall unbewacht.
Code reference: src/providers/meteofrance.py:241
- F002 (LOW): gleicher Zeitstempel ungetestet.
Code reference: internal/scheduler/enrichment_health.go:66
- F003 (LOW, latent): Markierung wird nie zurückgesetzt.
Code reference: src/providers/thunder_enrichment.py:469

**Implementierer:** F001 mit drei `test_fr_*`-Tests, F002 mit vier Go-Fällen `gleichzeitig_*` geschlossen; sechs Mutationen rot (`fix-runde-mutationen.txt`). Am App-Code nur ein Docstring geändert.

### Nachprüfung
**Adversary:** VERIFIED. F001, F002 geschlossen; F003 nicht erreichbar, weil `enrich_thunder` nur aus `src/providers/openmeteo.py:1385` und je frischer Reihe einmal gerufen wird.

**Orchestrator (Vorbehalt):** Das Protokoll `adversary-nachpruefung.txt` nennt für alle Python-Mutationen dieselben drei roten Tests, auch wo das nicht sein kann (Ursache ungeklärt). Es zählt deshalb nicht als Mutationsbeleg. Ersatz ist der eigene Gegenlauf `gegenlauf-orchestrator.txt` (51→40, Rückfallprüfung entfernt, Go `>=`: alle rot, mit den erwarteten Tests), deckungsgleich mit `fix-runde-mutationen.txt`.

**Nachtrag Volllauf (Orchestrator, nicht vom Adversary geprüft):** Das neue Feld `thunder_unavailable` ändert den Fingerabdruck der Beispieldaten; `VERSION` auf 3 nachgezogen. Beleg: ohne das Feld ergibt sich exakt der alte Fingerabdruck. 218 gezielte Tests grün. PO-Entscheidung „override“ am 2026-12-16 nach zwei nicht bestandenen Volläufen.
Code reference: src/services/placements_beispiel.py:23

## Herkunft der Vorbedingungen

Echte Anbieterklassen gegen lokale HTTP-Server (`tests/helpers/gewitterquellen.py`), keine Mocks. Die Horizontgrenze 51 h ist am 2026-12-16 am echten Dienst gemessen (Spec, Punkt 1). Nicht hier belegt: echt zugestellte Mail und Betriebsstatus, folgen auf Staging.

## Verdict
VERDICT: VERIFIED

## Geprüfte Dateien

- sha256:65f5b7eacc962650d4e73a6576d6726c98de597967a3ea3a8013fffa0c25e0d8  internal/scheduler/enrichment_health.go
- sha256:d1b7c97af4501996701d327965f9e0604172d85611bac5c5951130581f7d0a95  src/app/models.py
- sha256:c01ea5767013f32ae7eb9e4bae81c8119c75dd7cc29d465720b53af402e86e11  src/output/renderers/email/html.py
- sha256:e0cdd3a9b964285d3ce7fa2d6d0997fcbf7faa0c80c7c54d7f3e6ce7c7a5ac65  src/output/renderers/fallback_notice.py
- sha256:424d23d70f352a9cb96eb9542ff2f53c693c64d65d76ec1f2b2d29071472c922  src/output/renderers/narrow.py
- sha256:df050acfa610fe7b7a284427a9b87d8be6ecf64f06d75985caf0bf91d8b810bd  src/providers/base.py
- sha256:51f51bf0d163b244e68fc0bf1523080d9dc575b9ba9ce56f77fa581ff661a32e  src/providers/dwd.py
- sha256:31c5fa31b7c6314e670aa6a0c2bc7f8beeaef730979712faae1bb57c1e0a9847  src/providers/dwd_eu.py
- sha256:0efc34d98bc4cb71184f14f68fdb7dec2b3eed2654fe6488174daf63bcf69eee  src/providers/meteofrance.py
- sha256:68e253094880dbbd129a04d890149abd66eb980fd278267eec89527d28365aec  src/providers/thunder_enrichment.py

## Prüfbasis

- base: d21465d372adc1a09bab24bdbe4ec2c2c54a9234
- blob:f17fe60e10ca28f77d893413773001765f1f5da0  internal/scheduler/enrichment_health.go
- blob:36b1a9d2096cca60487816a80acfa22a77014840  src/app/models.py
- blob:d1f4b6c797bae173ec6adf9d287184b57bbfa956  src/output/renderers/email/html.py
- blob:9774330703e57d4bafde67017557631449ff577a  src/output/renderers/fallback_notice.py
- blob:9fdec632862cbcfa9953ccd331369d8c82df9e01  src/output/renderers/narrow.py
- blob:11d799111e0531532c72254bf1594bf0d9b38a17  src/providers/base.py
- blob:ac8cee0b57960acb0b0bf7a3c20bc650af01cc3f  src/providers/dwd.py
- blob:499f70692e011a909eb483c3e0cb66718e300b7c  src/providers/dwd_eu.py
- blob:8882f519b288d5204a6c4a21ec0bba7774ba9e5e  src/providers/meteofrance.py
- blob:ed978378392e9740572a1386cabcc6e4e65d06e9  src/providers/thunder_enrichment.py
- fp:f00078742378f1d7731c4de749b43567250c815037e045e05d81101dcf4d55d5  internal/scheduler/enrichment_health.go
- fp:d6362b86507a365853159f1f5520c9883601f36e1abf2af52faee24799b70b07  src/app/models.py
- fp:99446131cbed618299cb59b91afc82745629ba5b635fc051f15682c0517e80c0  src/output/renderers/email/html.py
- fp:e6bb6548eb384249ce613904dcc20e6843cf06cc3b797deca8caf8cd7c59ce3d  src/output/renderers/fallback_notice.py
- fp:db4cc5c5e1ccf8447794f46fac3f63fb4cced7f9e9fa4ce219811225b8a5e51b  src/output/renderers/narrow.py
- fp:721dcba56697363c820ccab2ff441caad633d6d80fd748ff18fd64a4a81e8d1c  src/providers/base.py
- fp:4f05978788d6a14bfbfa67e06e69ceb0bfa257049ce0b61bf12480ac1f8267c2  src/providers/dwd.py
- fp:79633a08d57493302fadae0376cf9ce4864888e8c3b1c02d33dc12f50009d829  src/providers/dwd_eu.py
- fp:fad51a5dc015e669bd957a502e8787a78393dcc2cacb6fe5f0088c67afd55362  src/providers/meteofrance.py
- fp:a1211da584f4f003891b15f91c4bce50733d91d0f0cae4c24862e758d0a375a6  src/providers/thunder_enrichment.py

## Geprüfte Dateien

- sha256:65f5b7eacc962650d4e73a6576d6726c98de597967a3ea3a8013fffa0c25e0d8  internal/scheduler/enrichment_health.go
- sha256:d1b7c97af4501996701d327965f9e0604172d85611bac5c5951130581f7d0a95  src/app/models.py
- sha256:c01ea5767013f32ae7eb9e4bae81c8119c75dd7cc29d465720b53af402e86e11  src/output/renderers/email/html.py
- sha256:e0cdd3a9b964285d3ce7fa2d6d0997fcbf7faa0c80c7c54d7f3e6ce7c7a5ac65  src/output/renderers/fallback_notice.py
- sha256:424d23d70f352a9cb96eb9542ff2f53c693c64d65d76ec1f2b2d29071472c922  src/output/renderers/narrow.py
- sha256:df050acfa610fe7b7a284427a9b87d8be6ecf64f06d75985caf0bf91d8b810bd  src/providers/base.py
- sha256:51f51bf0d163b244e68fc0bf1523080d9dc575b9ba9ce56f77fa581ff661a32e  src/providers/dwd.py
- sha256:31c5fa31b7c6314e670aa6a0c2bc7f8beeaef730979712faae1bb57c1e0a9847  src/providers/dwd_eu.py
- sha256:0efc34d98bc4cb71184f14f68fdb7dec2b3eed2654fe6488174daf63bcf69eee  src/providers/meteofrance.py
- sha256:68e253094880dbbd129a04d890149abd66eb980fd278267eec89527d28365aec  src/providers/thunder_enrichment.py
- sha256:8d801bf973c2fdd04b4b81d9453842cfa39cb947d686813bbdf312c6f2187863  src/services/placements_beispiel.py

## Prüfbasis

- base: d21465d372adc1a09bab24bdbe4ec2c2c54a9234
- blob:f17fe60e10ca28f77d893413773001765f1f5da0  internal/scheduler/enrichment_health.go
- blob:36b1a9d2096cca60487816a80acfa22a77014840  src/app/models.py
- blob:d1f4b6c797bae173ec6adf9d287184b57bbfa956  src/output/renderers/email/html.py
- blob:9774330703e57d4bafde67017557631449ff577a  src/output/renderers/fallback_notice.py
- blob:9fdec632862cbcfa9953ccd331369d8c82df9e01  src/output/renderers/narrow.py
- blob:11d799111e0531532c72254bf1594bf0d9b38a17  src/providers/base.py
- blob:ac8cee0b57960acb0b0bf7a3c20bc650af01cc3f  src/providers/dwd.py
- blob:499f70692e011a909eb483c3e0cb66718e300b7c  src/providers/dwd_eu.py
- blob:8882f519b288d5204a6c4a21ec0bba7774ba9e5e  src/providers/meteofrance.py
- blob:ed978378392e9740572a1386cabcc6e4e65d06e9  src/providers/thunder_enrichment.py
- blob:962276d93c93fc806d5ce50116bf2b0288d3e25a  src/services/placements_beispiel.py
- fp:f00078742378f1d7731c4de749b43567250c815037e045e05d81101dcf4d55d5  internal/scheduler/enrichment_health.go
- fp:d6362b86507a365853159f1f5520c9883601f36e1abf2af52faee24799b70b07  src/app/models.py
- fp:99446131cbed618299cb59b91afc82745629ba5b635fc051f15682c0517e80c0  src/output/renderers/email/html.py
- fp:e6bb6548eb384249ce613904dcc20e6843cf06cc3b797deca8caf8cd7c59ce3d  src/output/renderers/fallback_notice.py
- fp:db4cc5c5e1ccf8447794f46fac3f63fb4cced7f9e9fa4ce219811225b8a5e51b  src/output/renderers/narrow.py
- fp:721dcba56697363c820ccab2ff441caad633d6d80fd748ff18fd64a4a81e8d1c  src/providers/base.py
- fp:4f05978788d6a14bfbfa67e06e69ceb0bfa257049ce0b61bf12480ac1f8267c2  src/providers/dwd.py
- fp:79633a08d57493302fadae0376cf9ce4864888e8c3b1c02d33dc12f50009d829  src/providers/dwd_eu.py
- fp:fad51a5dc015e669bd957a502e8787a78393dcc2cacb6fe5f0088c67afd55362  src/providers/meteofrance.py
- fp:a1211da584f4f003891b15f91c4bce50733d91d0f0cae4c24862e758d0a375a6  src/providers/thunder_enrichment.py
- fp:303d9394fb09ab7f23b2c24f0c92c70d891aa00e03054a331fb5bebada87da60  src/services/placements_beispiel.py
