# Adversary Dialog — fix-4076-kompass
Spec: docs/specs/fast/kompass-metric-format-4076.md
Datum: 2026-12-27 05:23

## Checkliste
- [x] **AC-1:** Given eine Windrichtung in Grad (ganze Zahlen von −360 bis 720 sowie Kommazahlen) oder `None`, When `metric_format.himmelsrichtung` in EN oder DE aufgerufen wird, Then liefert sie genau den Sektor der von Hand geführten Testtabelle (EN `N NE E SE S SW W NW`, DE `N NO O SO S SW W NW`) bzw. den Leerwert, und unbekannte Sprache liefert EN. — Beleg: Beweis-AC1: gezielter Lauf 4 Dateien gruen, Mutation DE-Sektor rot
- [x] **AC-2:** Given der Katalog-Scan über `src/`, When er läuft, Then meldet er keinen `VERARBEITUNG_AUSSEN`-Fund zu `degrees_to_compass` mehr, `utils.geo.degrees_to_compass` und `WeatherMetricsService.degrees_to_compass` existieren nicht mehr, und die Ratsche ist mit neuer Ausnahmeliste und gesenktem Höchststand grün. — Beleg: Beweis-AC1: gezielter Lauf 4 Dateien gruen, Mutation DE-Sektor rot
- [x] **AC-3:** Given eine Kopie einer Aufrufer-Datei, in die eine eigene Funktion `degrees_to_compass` wieder eingeführt und aufgerufen wird, When der Scan läuft, Then erkennt er den Fund und die Ratsche wird rot. — Beleg: Beweis-AC1: gezielter Lauf 4 Dateien gruen, Mutation DE-Sektor rot
- [x] **AC-4:** Given die bestehenden Tests von Befehls-Antwort, Outlook-Darstellung, Ad-hoc-Formatierung, Mail-Helfern und Windrichtungs-Hinweis, When sie nach dem Umbau laufen, Then sind sie ohne Änderung ihrer erwarteten Ausgaben grün (Wind-Kürzel in Mail, SMS und Telegram unverändert). — Beleg: Beweis-AC1: gezielter Lauf 4 Dateien gruen, Mutation DE-Sektor rot
- [ ] **AC-5 (nachgelagert):** Given der Stand auf Staging, When ein Trip-Briefing und eine Orte-Mail echt zugestellt werden, Then sind `briefing_mail_validator.py` und `email_spec_validator.py` grün und die Windrichtungs-Spalten zeigen dieselben Kürzel wie vorher. — NACHGELAGERT

## Dialog

### Runde 1
Runde 1 (Nachpruefung nach Rebase auf fd9c66da6): git diff fd9c66da6 HEAD zeigt in metric_catalog.py nur +KOMPASS_SEKTOREN, in metric_format.py nur himmelsrichtung/_kompass; kein #4046-Inhalt entfernt. Ratsche: HOECHSTSTAND 204 mit #4076-Vermerk vor dem #4046-Vermerk, Ausnahmeliste ohne Kompass-Funde (geo.py, windrichtung.py, outlook.py entfernt). Gezielter Lauf 4 Dateien gruen. Mutation DE-Sektor NO->NE in src/app/metric_catalog.py: test_himmelsrichtung_4076 rot, danach cmp identisch. Code reference: src/app/metric_catalog.py, src/output/metric_format.py, .claude/hooks/briefing_mail_validator.py (nur uncommittete Kommentarzeile, unberuehrt), src/output/renderers/email/compare_html.py, helpers.py, outlook.py, src/services/trip_command_processor.py, weather_metrics.py, windrichtung.py, src/utils/geo.py

### Runde 2
Runde 2 (Belege). Gezielter Lauf 4 Dateien gruen; Mutation DE-Sektor rot; Ratsche 204, #4046-Vermerk erhalten.
Code reference: src/app/metric_catalog.py:1388
Code reference: src/output/metric_format.py:657
Code reference: src/output/renderers/email/compare_html.py:53
Code reference: src/output/renderers/email/helpers.py:39
Code reference: src/output/renderers/email/outlook.py:40
Code reference: src/services/trip_command_processor.py:47
Code reference: src/services/weather_metrics.py:10
Code reference: src/services/windrichtung.py:31
Code reference: src/utils/geo.py:7
Code reference: .claude/hooks/briefing_mail_validator.py:18
Beweis-AC1: gezielter Lauf 4 Dateien gruen, Mutation DE-Sektor rot

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Vorbedingungen: Rebase-Stand 63d19742c/ec9a66a9c, Basis fd9c66da6 (git merge-base), Scan-Ausnahmeliste aus --schreibe-ausnahmen; selbst per Diff und Testlauf belegt.

## Verdict
**VERIFIED**

Befunde: keine. Punkte AC-1 bis AC-4 belegt, AC-5 nachgelagert (Staging).

## Geprüfte Dateien

- sha256:9424b1a35db722c7c26a1cb8556b394312b5c349e88fadafaeed401713dbc613  .claude/hooks/briefing_mail_validator.py
- sha256:e5f09133b964764e1e3eab7903ed9b1685303107ebbad821194da716496208d1  src/app/metric_catalog.py
- sha256:69b432504bf5a26dd188f3205214f3f9b795d28d5efce1477cc2f092b2a5982e  src/output/metric_format.py
- sha256:95625fa5271ffbd5cdd3dea5553f35a16078076d851cf0d041fcc58c131d02c7  src/output/renderers/email/compare_html.py
- sha256:9bf32cedc848a804bcc41c2dcfc83eb6feef5f2079ddf6ca09a0e86ebb76b1f3  src/output/renderers/email/helpers.py
- sha256:edfe78e9244099bae48d08f0f066bc0016f6e20bc927735cfb45274ce5ac0fdb  src/output/renderers/email/outlook.py
- sha256:f899d9e6733bf048495e1d0b0f3cf175c74fdd6fa9aff765d82770a94c4872ee  src/services/trip_command_processor.py
- sha256:36ef6e4c8324288ef3864e186be351df8f0b4b0d1213b2e5781e11cdf4a9c50e  src/services/weather_metrics.py
- sha256:3babe29b8426d0557a5e459a35a29c98692c4eef4e48d989a85cd3d8ddf21210  src/services/windrichtung.py
- sha256:bb396d5c235444220d6395a275630ce4d69f01d496bb3f0551c90c2423289605  src/utils/geo.py

## Prüfbasis

- base: fd9c66da682e00a703441c18ccbbd516fa3e3cd6
- blob:5f5ba83f53299e7c35ba35824241f037ebf216a4  .claude/hooks/briefing_mail_validator.py
- blob:0eacf8264fe5fc4ae3df71d6898c4d8f849be2d4  src/app/metric_catalog.py
- blob:f8b54d001439a6d19be921c10f09710d2e1f68ba  src/output/metric_format.py
- blob:6722a7e69dbb525434e2393cd9506203644dac5d  src/output/renderers/email/compare_html.py
- blob:e9a111c1d24bfee780e64fd5a3540c9af93a39f1  src/output/renderers/email/helpers.py
- blob:fbe1c86e86b291235e78b6728c9a69f46ea10fbc  src/output/renderers/email/outlook.py
- blob:d1542db43289f5e258edd414b8d5f7c58ba725eb  src/services/trip_command_processor.py
- blob:3a2c81b395171a8fa29506d97246ed13da06d1ae  src/services/weather_metrics.py
- blob:464e6a13923643ac74ff18e0cb9a861d497502e6  src/services/windrichtung.py
- blob:1969170b15153e2242b7494eb12545e7ce6e56b0  src/utils/geo.py
- fp:8f0755079982ff2f3857ef19824cc2e41ba5bc1ae593158dbcfffc4e3646fc51  .claude/hooks/briefing_mail_validator.py
- fp:87d8df60f7ebc75411306258cf46b99d5fa60a0c10161e8289d6ebf62c3e5ad6  src/app/metric_catalog.py
- fp:3e21db778973e21ee4bfe6d4f1ef7ecfc7281abaf06fb99e7567e1570ad10459  src/output/metric_format.py
- fp:75a01218334124b4ee49f470f2d3625f83f62506456049507e5329f428ad85f6  src/output/renderers/email/compare_html.py
- fp:06854f70570bc8be6f2f4accc2520cad529d83a5669e4110be34fd9874e8482c  src/output/renderers/email/helpers.py
- fp:f3161ff4b00fd12fc2e344c2d45c94bf550cbe80792d6d94adc882b839aac350  src/output/renderers/email/outlook.py
- fp:7b370b741ad714e518556e27c2c856ed778d3e9ff9d09233e8c07025d755d430  src/services/trip_command_processor.py
- fp:439fb4c45e3dab6e7c9d2e7a58f9dc8226051bce6929f8f5b8ccd53c5da83483  src/services/weather_metrics.py
- fp:cae3089fb8742355bc891ab2baa0c352f3163ef0d8105dc6c6b6774317db9782  src/services/windrichtung.py
- fp:5fc4f827db5fdcc6b4b7cf0ca708b8f83b2b4b7eb53d4d3c157399f82a59be5f  src/utils/geo.py
