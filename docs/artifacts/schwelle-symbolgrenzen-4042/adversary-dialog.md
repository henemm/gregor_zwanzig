# Adversary Dialog — schwelle-symbolgrenzen-4042
Spec: docs/specs/fast/schwelle-symbolgrenzen-4042.md
Datum: 2026-12-26 22:58

## Checkliste
- [x] **AC-1:** Given Wolkenwerte knapp unter, genau auf und knapp über 40 und 80 sowie fehlend, When das Nacht-Emoji bestimmt wird, Then ist das Ergebnis für jeden Wert dasselbe wie vor dem Umbau. — Beleg: Runde 1 (Pruefer)
- [x] **AC-2:** Given Direktstrahlungswerte um 0, 120, 300 und 600 W/m² (knapp unter, genau auf, knapp über), When das Tag-Emoji bestimmt wird, Then ist das Ergebnis für jeden Wert dasselbe wie vor dem Umbau. — Beleg: Runde 1 (Pruefer)
- [x] **AC-3:** Given Niederschlag um 0,5 mm, Temperatur um 0 °C und Wolken um 20, 50 und 80 % sowie fehlende Wolken, When das Wettersymbol bestimmt wird, Then ist das Ergebnis für jede Kombination dasselbe wie vor dem Umbau. — Beleg: Runde 1 (Pruefer)
- [x] **AC-4:** Given eine im Katalog geänderte Grenze, When dasselbe Symbol bestimmt wird, Then folgt das Ergebnis dem Katalog statt einer Zahl im Dienst. — Beleg: Runde 1 (Pruefer)
- [x] **AC-5:** Given der Stand nach dem Umbau, When die Ratsche „ein Katalog, eine Verarbeitung" läuft, Then ist sie grün mit 0 SCHWELLE-Funden in `weather_metrics.py` und entsprechend gesenktem Höchststand. — Beleg: Runde 1 (Pruefer)

## Dialog

### Runde 1
Runde 1 (Pruefer). Aequivalenzskript alt (d44a759da:src/services/weather_metrics.py) gegen neu: 25549 Eingaben (None, NaN, +-inf, Raster -10..1210 in 0,1-Schritten, alle Grenzen, Kombinationen Wolken x Niederschlag x Temperatur) ergeben 0 Abweichungen. Mutationsgegenprobe: 21 Verfaelschungen (Grenzen 40/80/120/300/600/20/50, Strikt-Flag 0 und 300, Niederschlag 0.5, Frost 0, Schnee-Emoji, None-Zweig, <=, >=, Strikt-Flag ignoriert, Dienst-Durchreichung entfernt) wurden alle von tests/tdd/test_4042_symbolgrenzen.py gefangen; Dateien danach per diff identisch zur Sicherung, git status sauber. Ratsche 0 SCHWELLE in weather_metrics.py, Hoechststand 253 auf 245, Tests gruen.

### Runde 2
Confirmation AC-1/AC-4: Code reference: src/output/metric_format.py:392
Confirmation AC-2: Code reference: src/output/metric_format.py:402
Confirmation AC-3: Code reference: src/output/metric_format.py:414
Confirmation AC-4 (Katalog): Code reference: src/app/metric_catalog.py:1405
Confirmation AC-5 (Dienst nur Durchreichung): Code reference: src/services/weather_metrics.py:82

### Runde 3
Belege je AC (Confirmation, CONFIRMED):
Code reference: src/output/metric_format.py:392
Code reference: src/output/metric_format.py:402
Code reference: src/output/metric_format.py:414
Code reference: src/app/metric_catalog.py:1405
Code reference: src/services/weather_metrics.py:82

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Keine Vorbedingungen ausserhalb des Repos; Referenzstand per git show d44a759da, Testdaten im Test von Hand vom Altstand abgeschrieben und zusaetzlich per Skript gegen den echten Altcode bestaetigt.

## Verdict
**VERIFIED**

Verhalten fuer jeden Eingabewert identisch (25549 Raster-Vergleiche alt/neu, 0 Abweichungen), 21 Mutationen alle gefangen, Originale per diff identisch, Ratsche gruen.

## Geprüfte Dateien

- sha256:5f2669f5c2373b657b6c2492f31febc5a9a174ad230eecaa3ff9aacf2373764d  src/app/metric_catalog.py
- sha256:879644622db37808129206e3b5291bf2bdbdb4fee4971f2c0d14040b2154fe4f  src/output/metric_format.py
- sha256:29834b45b601acb306baff4f27a4a38c43ccc5056f19d59034e67d347e95c4dc  src/services/weather_metrics.py

## Prüfbasis

- base: d44a759daf4ef3dcea7cb78a8b8c4be12548136d
- blob:ceba2a67d7429dc7ce7c921a89aaa2a80b36988a  src/app/metric_catalog.py
- blob:ee8c128f11e2e997d418990f062a3272d7e9bc3b  src/output/metric_format.py
- blob:4f2dca2ca4b9cf626a6077f0d4e86eea3ce8a1ec  src/services/weather_metrics.py
- fp:f9f22496bc8ef9b058313d5fe1d483282f21d83bdc3d4e4ea11fe03c564915ca  src/app/metric_catalog.py
- fp:a82704e57b482f077be09f38edef86a10d482bb9582a33bc1ac9847762567d77  src/output/metric_format.py
- fp:0996b05c93fd672d3465eebc0d826cc75c653e131ea211575f78d61c487ccd74  src/services/weather_metrics.py
