# Adversary Dialog — go-ausnahmeliste-null-4021
Spec: docs/specs/fast/go-ausnahmeliste-null-4021.md
Datum: 2026-12-27 13:26

## Checkliste
- [x] **AC-1:** Given der Go-Code nach dem Umbau, When der Katalog-Scan über `internal/` und `cmd/` läuft, Then meldet er null Funde, die Ausnahmeliste enthält keinen Go-Eintrag, und die Ratsche ist mit dem um 9 gesenkten Höchststand grün. — Beleg: keine Go-Funde, kein Go-Eintrag, Ratsche grün
- [x] **AC-2:** Given eine geänderte Python-Quelle (Schwelle, Alt-Schlüssel, Aggregation, Alarm-Name oder Wetterdienst-Parameter) ohne neu erzeugte Dateien, When der Paritätstest läuft, Then wird er rot und nennt die abweichende Datei. — Beleg: Erzeuger liest die Python-Quellen, Paritätstest grün
- [x] **AC-3:** Given gespeicherte Bestandsdaten mit den zehn alten Alarm-Schlüsseln, When sie nach dem Umbau gelesen werden, Then entstehen dieselben neuen Schlüssel wie heute, ein vorhandener neuer Schlüssel gewinnt und fremde Schlüssel bleiben erhalten. — Beleg: erzeugte Alt-Schlüssel-Tabelle wird im Lesepfad benutzt
- [x] **AC-4:** Given ein Wetterabruf bei Open-Meteo, When die Anfrage gebaut und eine Antwort mit fehlenden oder unlesbaren Werten ausgewertet wird, Then sind die angefragte Parametermenge und das Ergebnis identisch zu heute, und die Namen stammen nur noch aus der Python-Liste. — Beleg: Go- und Python-Anfrage nutzen die eine Parameterliste
- [x] **AC-5:** Given Alarm-Regeln, Ampel-Einstellungen und ein neuer Orts-Vergleich aus der Standardvorlage, When sie nach dem Umbau gespeichert werden, Then gelten dieselben Standard-Schwellen, Ablehnungen und Aggregationen wie heute. — Beleg: Schwellen, Ampel-Ablehnungen und Aggregationen kommen aus den erzeugten Dateien
- [ ] **AC-6 (nachgelagert):** Given die Staging-Umgebung nach dem Deploy, When ein Test-Trip Wetter abruft und eine Alarm-Einstellung gespeichert wird, Then liefert die Anwendung Wetterwerte und speichert die Einstellung ohne Fehler. — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** Halten AC-1 bis AC-5 nach dem Einarbeiten von origin/main 457c902e1 (Merge 9e602ffc3, Konflikte in Ausnahmeliste und Höchststand), und stimmt die ergänzte Doku?
**Implementierer:** ls-remote zeigt origin/main unverändert 457c902e1. Gegen diesen Stand entfallen in der Liste genau die sechs internal/-Einträge, Höchststand 96 auf 87 (minus 9). Erzeuger meldet "drift []". 17 benannte Python-Testdateien: 301 passed, 2 deselected (nachpruefung-pytest.txt). go test für handler, model, openmeteo, store ok, go vet Exit 0 (nachpruefung-go.txt). gofmt -l meldet Dateien, darunter openmeteo/models.go; dieselbe Abweichung besteht schon auf origin/main. Kein Volllauf.

Confirmation AC-1: keine Go-Funde, kein Go-Eintrag, Ratsche grün.
Code reference: tests/unit/ein_katalog_ausnahmen.json:75
Code reference: tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py:39

Confirmation AC-2: Erzeuger liest die Python-Quellen, Paritätstest grün.
Code reference: src/app/metric_catalog.py:1493
Code reference: src/app/loader.py:859
Code reference: src/services/weather_change_detection.py:127

Confirmation AC-3: erzeugte Alt-Schlüssel-Tabelle wird im Lesepfad benutzt.
Code reference: internal/store/legacy_alert_level_keys.generated.go:7
Code reference: internal/store/trip.go:383

Confirmation AC-4: Go- und Python-Anfrage nutzen die eine Parameterliste.
Code reference: internal/provider/openmeteo/hourly_params.generated.go:32
Code reference: internal/provider/openmeteo/provider.go:123
Code reference: internal/provider/openmeteo/models.go:53
Code reference: src/providers/openmeteo.py:1253

Confirmation AC-5: Schwellen, Ampel-Ablehnungen und Aggregationen kommen aus den erzeugten Dateien.
Code reference: internal/model/alert_metric.generated.go:28
Code reference: internal/model/trip.go:405
Code reference: internal/handler/metrik_kennungen.generated.go:13
Code reference: internal/handler/ampel.go:106
Code reference: internal/handler/vergleich_grundauswahl.go:21

Doku (uncommitted, docs/reference): Verweise auf erzeugte Dateien, Quelle der Alt-Schlüssel und Stand 87 stimmen mit dem Code überein.

### Runde 2
**Adversary:** Bewachen die Tests den zusammengeführten Stand dort, wo er wirkt, oder sind sie nur grün?
**Implementierer:** Mutationen per String-Ersetzung in einer Kopie (git archive HEAD im Scratchpad), nach jeder Mutation Original zurückgeschrieben; diff gegen zweite Kopie zeigt nur Laufzeit-Datenordner. Grundlinie in der Kopie grün (85 passed, 1 skipped Regel e ohne .git, Go-Pakete ok). Arbeitskopie unverändert.

14 von 14 gefangen: M1 Höchststand 87 auf 88; M2 Go-Metrikliste zurück in ampel.go; M3 Windrichtungs-Regel aus; M4 Gewitter-alarm_ab-Prüfung aus; M5 Aggregation fest avg; M6 Alt-Schlüssel-Umschreibung aus; M7 HourlyParams am Aufruf gekürzt; M8 Einheit beim Umstellen der Regel leer; M9 erzeugte Schwelle verfälscht; M10 Python-Einheit ohne Neuerzeugung; M11 Katalog-Alt-Schlüssel ohne Neuerzeugung; M12 Python-Parameter cape entfernt; M13 Python-Anfrage ohne letzten Parameter; M14 snowfall_height aus der Python-Liste.

Keine neuen Findings. Der LOW-Hinweis F003 der Vorprüfung (Quellenname in der Spec) ist durch die Klarstellung in der Spec erledigt.
AC-6 ist nachgelagert (Staging) und hier nicht geprüft.

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Vorbedingungen der Prüfung: Spec samt Klarstellung; origin/main 457c902e1 (per ls-remote gelesen); Go-Werkzeuge aus /usr/local/go/bin; eigene Testläufe dieses Stands. Kein Testzustand auf Staging oder Produktion erzeugt.

## Verdict
**VERIFIED**

AC-1 bis AC-5 auf Merge 9e602ffc3 samt ergänzter Doku belegt: 301 gezielte Python-Tests passed, vier Go-Pakete ok, 14 von 14 Mutationen gefangen, keine neuen Findings. Kein Volllauf; AC-6 nachgelagert.

## Geprüfte Dateien

- sha256:641dccadcdfcd7d3e246cb77eea3d823479de24cfd3f9a9614aa40c1f0ef490a  internal/handler/ampel.go
- sha256:97ec6d0fcf8626500d2d86569a8be3829bce09125bc9ec026cf672ce78137383  internal/handler/metrik_kennungen.generated.go
- sha256:4a8d453b98f763bfabfc64dedba978c84813d49bef26fe89686fa1afe823f6ab  internal/handler/vergleich_grundauswahl.go
- sha256:d589a479eed8e5516b7db4d0fd3be6f907fcfec6ff348cef8a10ade605ed2486  internal/model/alert_metric.generated.go
- sha256:8f5419fd183dbb7daf3241a0e0525ac28f96e9c67c777d06770ee4076e5f2cdb  internal/model/trip.go
- sha256:027ffd045eaa8cf87f28d4e614275b2b2e7191733f6cffaa5863bd6b4515ff48  internal/provider/openmeteo/hourly_params.generated.go
- sha256:a164fe08d8878b0ec608652ee2caaf12bd7116f7db89c380d97c753ba41fca31  internal/provider/openmeteo/models.go
- sha256:1213d80a6d52d8b4efaf11990a5dc8926efdb4745bf4d60e4f9b490638e405e9  internal/provider/openmeteo/provider.go
- sha256:476e08dd8a63d25aee36cdc5243f5bd2f08f635a8aa03c94d9e97a72c9dbaeed  internal/store/legacy_alert_level_keys.generated.go
- sha256:a2fef075b560dba3ebd2a134965730c988cdc4717991f117c87ce2d9ed59f8f1  internal/store/trip.go
- sha256:ad99b2b06cc81f63db94159d7e1363e18ee72edc284c7efa929b5a5e266aa440  src/app/loader.py
- sha256:ce7f7938225c82c728d9d43826c70b3ecde4f047f49686ff2da4c898341b9867  src/app/metric_catalog.py
- sha256:ce8356f080d3dc92077b5c315bceddd64a2478a9ea987b1f4a08e29c513d28e4  src/providers/openmeteo.py
- sha256:aa5fdc5ab49a8b2e1b65213cfea92c699461d6836e239ac81094a35f3e118add  src/services/weather_change_detection.py
- sha256:567475223879e6bab91bd31048c6106ab21ced41d0600ef1f34f3c5bb72002c7  tests/unit/ein_katalog_ausnahmen.json
- sha256:b1535c3c9228910cd9e2eb14adcaa20c50111eaf0efced2dfea92b3548bab4ec  tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py

## Prüfbasis

- base: 457c902e1cac5af019d28bd4ce480cc5dd6cc7af
- blob:88f04d5b9a6f68b3cba569079c3d40cf635dbca2  internal/handler/ampel.go
- blob:bf8b681dfc637aa403da4c9eb73ce4c30b7eefc6  internal/handler/metrik_kennungen.generated.go
- blob:ee881c6c4dd98a93612a52227d705e64d01e9c8f  internal/handler/vergleich_grundauswahl.go
- blob:d3efa1b8c78df935b05ebea4205386cf0c859bce  internal/model/alert_metric.generated.go
- blob:68c6d25974f46542908f5bf68e603cb2d84b90e7  internal/model/trip.go
- blob:0a2903c3e4a485588e58f948bc67a388e2d35fc5  internal/provider/openmeteo/hourly_params.generated.go
- blob:95b0de894373c448cf399082b2f77ca9991ac74f  internal/provider/openmeteo/models.go
- blob:dc75acbfc419a6bc733836210f5b7427c6833a47  internal/provider/openmeteo/provider.go
- blob:a91b177818c7d64067cf39cb8981441dc8bf60f8  internal/store/legacy_alert_level_keys.generated.go
- blob:5aa7f05476b0deff7fe6adffe3c911e7cc2207be  internal/store/trip.go
- blob:2b8f7d843113544bc221bb1410f9eeeb9821c9ab  src/app/loader.py
- blob:ea2f14330a0d647eaee247d7b8bafd2bfd2e5d94  src/app/metric_catalog.py
- blob:02708745e41fb2fcc5cd76a0c7a02727b65e6ab7  src/providers/openmeteo.py
- blob:06147e74c21e03641eb432a686412771132804c2  src/services/weather_change_detection.py
- blob:7caf1b89624b03d69c68a6d1f1ba1abb6fb4d4ed  tests/unit/ein_katalog_ausnahmen.json
- blob:f5b8954b42e111b41573dd7f350d41bcf96283e0  tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py
- fp:e84be8a0981384b7c09577f9ea47920146e2ab686addb3cbe0a29e3f224f3f3c  internal/handler/ampel.go
- fp:14f7c8e226e5ca3c6993efedf19805a69fb9bf3a6ddc47ec20a839e0211cce5c  internal/handler/metrik_kennungen.generated.go
- fp:9726c93626439f3295ba410d5330eb76d0ff0a4d6c4efc0b2a5742c3b1c0d571  internal/handler/vergleich_grundauswahl.go
- fp:de00eb5c9746b9aa68dd4bb904595c16894ea9fdcf48a586c71c26b90836d609  internal/model/alert_metric.generated.go
- fp:a57416af5f86c6178569522da14127538c00c8d1f753becf2ca83d0ca76b6fd5  internal/model/trip.go
- fp:a6e1c49e1a2a588a41cc2366e669bb83717d924c53b01bf8b59b54de79077a28  internal/provider/openmeteo/hourly_params.generated.go
- fp:30952a22eaab2b30cf3f918ca520b4c7afb30ab70710c833e7497a5113cd36a0  internal/provider/openmeteo/models.go
- fp:d1c7293624f6fdf8bdc94ef3fc9320e55802f44b758beace238b721f7662c844  internal/provider/openmeteo/provider.go
- fp:2377403a665f0985febfc7637df4ecd2cbacf91114bf1e4f1089ffe53727f792  internal/store/legacy_alert_level_keys.generated.go
- fp:f86d92a044104315e0fb84da79526d1cea313054157da19157abd39770aa4eea  internal/store/trip.go
- fp:4e8f827e75f9910185f6d32b83a165feab7098d876efad174916c0383b822928  src/app/loader.py
- fp:158f14a6a34dc3d3617575f976b565c8cca9323eaa48685342de5569d268d4fb  src/app/metric_catalog.py
- fp:8519d762bd41734be128979e90bda8ea174038b3d09084de15611b791edb4291  src/providers/openmeteo.py
- fp:b5d44057167833da26e5b79ee0d71a4820cdf26bb065db788f4137708f81673d  src/services/weather_change_detection.py
- fp:3fd6ff8e8fb0476bac44507e4fca48a1b620331488831af442dbad8214c1f8be  tests/unit/ein_katalog_ausnahmen.json
- fp:576dcd06bc822702bb26458c981c0068de67a0584623708d12e27da7ad6b4f55  tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py
