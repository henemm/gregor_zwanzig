# Adversary Dialog — feat-3945-alarm-schnee-nacht
Spec: docs/specs/fast/feat-3945-alarm-schnee-nacht.md
Datum: 2026-12-23 18:50

## Checkliste
- [x] **AC-1:** Given ein Trip mit Vorlage Skitouren und aktiver Schneehöhe / When sie von 35 cm (gelb) auf 25 cm (orange) fällt / Then kommt genau ein Alarm mit Stufe orange auf allen vier Kanälen, und ein zweiter Lauf mit gleichem Wert meldet nichts
- [x] **AC-2:** Given der gemeldete Alarm aus AC-1 / When die Schneehöhe auf 31 cm steigt / Then kommt wegen des Puffers noch keine Entwarnung, bei 35 cm kommt sie
- [x] **AC-3:** Given Vorlage Allgemein oder eine im Reiter Wetter abgewählte Schneehöhe / When sie von 35 cm auf 5 cm fällt / Then kommt kein Alarm, und der Alarmabruf fragt die Schneehöhe gar nicht erst ab
- [x] **AC-4:** Given ein Orts-Vergleich mit Vorlage Skitouren, aktiver Schneehöhe und zwei Orten / When sie nur am ersten Ort von 35 cm auf 25 cm fällt / Then nennt der Alarm nur den ersten Ort, und der Vergleichswert stammt aus dem Briefing-Anker, der die Schneehöhe jetzt mitspeichert
- [x] **AC-5:** Given Vorlage Wandern und eine Nacht-Tiefsttemperatur von −1 °C (gelb) im Briefing / When der frische Wert −4 °C (orange) ist / Then kommt ein Alarm „Nacht“ mit Stufe orange auf allen vier Kanälen, getrennt von der Tiefsttemperatur am Tag; steigt sie danach auf 1 °C, kommt die Entwarnung
- [x] **AC-6:** Given Vorlage Skitouren und eine Nacht-Tiefsttemperatur von −3 °C (grün) / When sie auf 3 °C (orange, zu warm) steigt oder auf −20 °C (orange, zu kalt) fällt / Then kommt je ein Alarm mit Stufe orange
- [x] **AC-7:** Given Vorlage Wintersport mit Alarm ab „nie“ oder eine abgewählte Nacht-Tiefsttemperatur / When sie von −1 °C auf −30 °C fällt / Then kommt kein Alarm, und es gibt keinen zusätzlichen Nachtabruf
- [x] **AC-8:** Given eine Etappe, deren Tagesstunden kälter oder wärmer sind als die Nacht / When der Nacht-Alarm auslöst / Then nennt er genau den Nachtwert, den das Briefing mit denselben Daten zeigt, ohne Stundenzeilen und ohne Uhrzeit des Tages
- [x] **AC-9:** Given ein Schnappschuss von vor dieser Änderung oder ein gescheiterter Schnee- oder Nachtabruf / When der Alarm-Lauf prüft und zugleich die Böen in den Alarmbereich steigen / Then alarmieren nur die Böen, ohne Fehler im Lauf
- [x] **AC-10:** Given ein gescheiterter Nachtabruf in einem Lauf, der wegen Böen alarmiert hat / When im nächsten Lauf die Nacht-Tiefsttemperatur von −1 °C auf −4 °C gefallen ist / Then kommt der Nacht-Alarm, weil der bisherige Vergleichswert erhalten blieb; dasselbe gilt für die Schneehöhe
- [x] **AC-11:** Given zwei Nutzer mit gleicher Vorlage Skitouren und verschiedenen Trips / When die Schneehöhe nur beim ersten von 35 cm auf 25 cm fällt / Then bekommt nur der erste Nutzer an seine eigenen Empfänger einen Alarm; dasselbe gilt für die Nacht-Tiefsttemperatur
- [x] **AC-12:** Given ein ausgelöster Alarm für eine der beiden Größen / When die Nachricht in DE und EN erzeugt wird / Then heißen die Größen „Schneehöhe“ / „Snow depth“ in cm und „Nacht“ / „Night“ in °C, in SMS und Premium-SMS `SD` und `N`, und der Alarm-Mail-Prüfer besteht gegen die zugestellte Staging-Mail
- [x] **AC-15:** Given ein Trip mit Vorlage Wandern, Ankunft um 15:00 Uhr und Vorgabe-Tagesfenster / When die Nacht-Tiefsttemperatur um 18:30 Uhr von −1 °C auf −4 °C gefallen ist / Then kommt der Alarm, nach dem Ende des Ziel-Abschnitts um 20:00 Uhr kommt keiner mehr
- [x] **AC-16:** Given eine bereits gemeldete rote Nacht-Tiefsttemperatur von −10 °C (Vorlage Wandern) / When sie um weniger als die Sprung-Schwelle der Tiefsttemperatur fällt / Then kommt kein weiterer Alarm, ab dieser Schwelle kommt „weiter rot“ als erneuter Alarm
- [x] **AC-13:** Given eine bereits gemeldete rote Schneehöhe von 14 cm / When sie auf 8 cm fällt / Then kommt kein weiterer Alarm, bei 4 cm (10 cm tiefer) kommt „weiter rot“ als erneuter Alarm
- [x] **AC-14:** Given ein Trip mit aktiver Nacht-Tiefsttemperatur und Schneehöhe / When das Briefing nach dieser Änderung erzeugt wird / Then ist es in allen vier Kanälen unverändert

## Dialog

### Runde 1
**Adversary:** Alle 16 ACs einzeln geprüft (55 neue Tests grün, 47 weitere Testdateien Exit 0, Golden-Test AC-14 auch auf 9db897c0b grün). 14 eigene Mutationen, davon 5 überlebend und relevant: F001 (0 gilt im Anker als fehlend), F002 (Nacht 0,0 °C), F003 (Zone UTC, nicht gleichwertig), F004 (UTC-Datum statt Ortstag), F007 (undatierter Schnappschuss). F005: Merker ohne Datum, Altverhalten. F006: Wortlaut Nachtbeginn bei später Ankunft. Vorläufig AMBIGUOUS.
**Implementierer:** Sechs neue Testfälle, Commit bb40b5ca9, jede der fünf Mutationen jetzt rot (mutationen-gesamt.txt, Nachtrag 2). F005 als #3952 abgelegt, F006 im Spec-Abschnitt „Klarstellungen“.

### Runde 2
**Adversary:** 61 Tests grün auf bb40b5ca9; die fünf Mutationen selbst wiederholt, alle rot. Eigener Angriff Schneeabruf-Cache in beiden Reihenfolgen: hält. Eigener Angriff Ausfall des Ziel-Abschnitts: F008, Altverhalten aller Größen, nicht durch #3945. Einziger offener Punkt F009: test_deviation_alert_mail_validator.py rot, bis #3951 im selben Stand liegt. Prüfer-Vorschlag auf einer Kopie: Exit 0.
**Implementierer:** F008 als #3953 abgelegt. F009 wird mit #3951 (eigener Workflow, PO-Regel) auf demselben Branch geschlossen, danach Nachprüfung.

### Nachprüfung
**Adversary:** F009 geschlossen: Mit dem Prüfer aus #3951 im selben Stand laufen beide test_3945-Dateien und test_deviation_alert_mail_validator.py grün (498 bestanden, 23.12.2026, 22:34 Uhr MEZ). Gegenprobe mit altem Prüfer: 133 rot.
**Implementierer:** Beide Änderungen werden gemeinsam ausgeliefert.

### Geprüfte Codestellen
Code reference: src/app/ampel.py:237
Code reference: src/app/metric_catalog.py:224
Code reference: src/app/models.py:510
Code reference: src/output/renderers/alert/project.py:456
Code reference: src/output/renderers/alert/render.py:185
Code reference: src/services/alert_test_service.py:145
Code reference: src/services/ampel_alarm.py:149
Code reference: src/services/compare_alert.py:825
Code reference: src/services/compare_location_weather_source.py:207
Code reference: src/services/placements_beispiel.py:23
Code reference: src/services/scheduler_dispatch_service.py:1313
Code reference: src/services/segment_weather.py:620
Code reference: src/services/staging_weather_anchor.py:259
Code reference: src/services/trip_alert.py:812
Code reference: src/services/trip_report_scheduler.py:2022

## Herkunft der Vorbedingungen

Mails und Nachrichten aus dem echten Alarm-Lauf mit Testtransporten, ohne Netz. Zugestellte Staging-Mails noch nicht geprüft (Anteil von AC-12, folgt in der gemeinsamen Abnahme).

## Verdict
**VERIFIED**

## Geprüfte Dateien

- sha256:6c0c4423d968ebd792de29facdd88c960144ba35eb6d8dc2b3d8a51b5e53ecd2  src/app/ampel.py
- sha256:d4d33f1f11d998f1e7110b6b8af8f66c4325b3eb4bb43296d293ce461c20d009  src/app/metric_catalog.py
- sha256:d698d184134b43a3c1cfd4313ac18a072f3e93b8c871bf07efa8b7b87dc70ac3  src/app/models.py
- sha256:701ac3c51616bfa8b049142f3f8ab206345c682f048900037769ae02bbf11ae8  src/output/renderers/alert/project.py
- sha256:6006a2a50e4a34fdc99bdc6d4b00ed81d953c81d232998b85efdb4304f9607a4  src/output/renderers/alert/render.py
- sha256:f0b27200eeb4b4b4bcb98bc57de23864c76320d3442baaea2bfc07ef4aa33953  src/services/alert_test_service.py
- sha256:d1d3df0bdf2bbdf6672bb7dce48ab0bacac5d008f3f09e173eff8d096c161f61  src/services/ampel_alarm.py
- sha256:bb6b7cfe66b7ecb53e4a964d1ab7cdfc01641919550d75f1b68f5ce8f8daf360  src/services/compare_alert.py
- sha256:dfd1522ad37223d49b86a39a64d697f9b06f9be76be659b6e18612c4c82757dd  src/services/compare_location_weather_source.py
- sha256:ef407d83d982606b22750a7eec78ce85264a83e41296385ba26edc7dbae8eced  src/services/placements_beispiel.py
- sha256:76588655981a68533395dcac640adebbbc20e8a6815b960605d644c85442df67  src/services/scheduler_dispatch_service.py
- sha256:a4ec8ad609d198692dedfa48e08cc4662a54a2599e3690528b2c805646958178  src/services/segment_weather.py
- sha256:1da1a4c66699a49654614c5d6b4203f3b012de9cf77ed7393836b1b6b4503b3d  src/services/staging_weather_anchor.py
- sha256:3438fbed20c78c0eb8ed4ba97966e67877ee0d353d8231d1901bba4ba2434946  src/services/trip_alert.py
- sha256:502641ec2f32fa8cc9ba750c685a0567064673ce1c419b77b6b7f50ecb4fc464  src/services/trip_report_scheduler.py

## Prüfbasis

- base: 9db897c0bfbcb079f9c735735ad8b1498d1781b9
- blob:2edefc0f07bf0d33e07b9b073fdfdab11bf8a84f  src/app/ampel.py
- blob:5b8102d83eb9f515ec953a29e2557ef7e306bbd3  src/app/metric_catalog.py
- blob:c19459eee3a4697b9f75554f46404e0587ecc617  src/app/models.py
- blob:cb6c7e5da4e4d442da0f55e05b12a8ee56b89d34  src/output/renderers/alert/project.py
- blob:0a5d65c6473db513dab3b60fb31ebe1eb1628ba2  src/output/renderers/alert/render.py
- blob:5b04cc94b2f963d4142a72b41b9045137e5eb951  src/services/alert_test_service.py
- blob:df53683b5a261023b171ef5d674d953ce99ca97f  src/services/ampel_alarm.py
- blob:b1a9fb6d980754f1dc8e10799ffba4607a01422b  src/services/compare_alert.py
- blob:d6f62abba6f1b835906c8cf7f612a3b9a4ee3cd6  src/services/compare_location_weather_source.py
- blob:8edf043dacbf541b77165bc4fb568c09fc69e5a9  src/services/placements_beispiel.py
- blob:b982d12c6e295bb9d9093f5bca4c3c8bf8e8ec6d  src/services/scheduler_dispatch_service.py
- blob:9b979ce1eda0cb3a3d3275969b08ce1e4625304c  src/services/segment_weather.py
- blob:835822705cd058e2c64bc3eeedc566e5a9ba6df6  src/services/staging_weather_anchor.py
- blob:d9dc18796e208253e59824ce6c1dbcb4d25890c3  src/services/trip_alert.py
- blob:ab5b2170982d5983efb36ba260a06779340f1b0e  src/services/trip_report_scheduler.py
- fp:2cd4035505e637a039c204205bcf3dbf365a44a494cdd877d26e9b505976e940  src/app/ampel.py
- fp:26e2a3d82d67b65690884920943877fb2870ecbcb8ad1d9041c0c93d4b09629a  src/app/metric_catalog.py
- fp:b3b285a023a3600248034be8d4647da8a4ee38ba1c16dc8a3eff5618d9b29dbc  src/app/models.py
- fp:0e7afabd15444a535a0959511e431d06ec654eb3ca35bab1a2b585f7293dc235  src/output/renderers/alert/project.py
- fp:bbf476d7a5eab1af372f6741c46fa1d48faf2bdb88d5bc5f4cc27e5909230d1e  src/output/renderers/alert/render.py
- fp:1819be010a770cf0013f9b646da554c144ff2d7e9f3513336222f48474741cb1  src/services/alert_test_service.py
- fp:d53016068dbedb37cd2d59f14fba88342fbe9dcdbcb86e641ee1429ef1ff30e6  src/services/ampel_alarm.py
- fp:0a79cbc148119c3338b14c6f461fe1e171335e84fa6e4394f05681e5487afc78  src/services/compare_alert.py
- fp:bb2940848f12b138ac674e2b8fcb6aa58e2e73eff91cbb4030706f6b98cf98b8  src/services/compare_location_weather_source.py
- fp:1945e0acb8ca26c656caaa726cf41471f2f330a37f786b69277b50dba21a5ba5  src/services/placements_beispiel.py
- fp:81329beffb665d0f021044cad9c80d3ddc31c5d95e894435662015bf4ce13655  src/services/scheduler_dispatch_service.py
- fp:a65e50d77c4c830d27f036ee8e5f980bdc4e9f8e79d348f895faca0c2958c5e6  src/services/segment_weather.py
- fp:ede4f6a4a86f50a37dcb3034ed1d06dbd0d7e0adc0d48248f4015028f588b99b  src/services/staging_weather_anchor.py
- fp:5f96bff2a67266be1b78484f1bd800d987017aae75b448d3008378d31321da25  src/services/trip_alert.py
- fp:fdddd75b8703b5a36292f4410a2f941e5502249f84fa99e4fae5143be9209c1f  src/services/trip_report_scheduler.py
