# Adversary Dialog — feat-3934-eine-zahl-je-grenze
Spec: docs/specs/fast/feat-3934-eine-zahl-je-grenze.md
Datum: 2026-12-22

## Checkliste
- [x] **AC-1:** Schalter AUS byte-gleich — 54 Szenarien plus 60 Fälle mit ausgefallenen Abschnitten gegen HEAD, Golden-Tests; Bewachung jetzt durch Tests (M24, M34 gefangen)
- [x] **AC-2:** Trip Skitouren `FZ3300@9`, Fuß 3300 m
- [x] **AC-3:** Ort Skitouren, alle Orte-Kanäle 3300 m orange
- [x] **AC-4:** Schneefallgrenze überall dieselbe Zahl, auch mit ausgefallenen Abschnitten
- [x] **AC-5:** grüner Tag, kleinster Stundenwert, früheste Stunde (Fenster über Mitternacht: F005)
- [x] **AC-6:** ohne Höhe kleinster Stundenwert ohne Stufe
- [x] **AC-7:** Tageswert ohne Stundenwerte, Werte <= 0 kein Wert
- [x] **AC-8:** zwei Nutzer, Zahl und Stufe je eigene Höhe

## Dialog

### Runde 1
**Adversary:** Fünf Kern-Testdateien (154 grün), Golden-Tests (153 grün), S7a/S7b-Regression (252, grün bzw. skip). Schalter AUS: 54 Szenarien (Trip mit/ohne Höhe, zwei Vorlagen, DE/EN, Werte 0/negativ/None; Orte Mail HTML und Klartext, Telegram, Kompakt, SMS, Premium-SMS) gegen `git archive HEAD` gerendert, kein Unterschied. Schalter AN: Zufallsfälle gegen ein unabhängiges Orakel (150 Orte, 120 Trips, Fenster 4-19, 6-15, 0-23, 9-11), Kanalgleichheit ohne Abweichung.

Geprüfte Stellen:
Code reference: src/output/metric_format.py:462
Code reference: src/output/tokens/builder.py:294
Code reference: src/output/tokens/builder.py:401
Code reference: src/output/renderers/email/compare_html.py:781
Code reference: src/output/renderers/narrow.py:321
Code reference: src/output/renderers/sms_trip.py:504
Code reference: src/output/renderers/orte_sms.py:147
Code reference: src/output/tokens/dto.py:77

**Implementierer:** keine Antwort im Prüflauf (Kontext-Trennung).

### Runde 2
**Adversary:** 34 Verfälschungen (String-Ersetzung, Sicherung außerhalb von git), dazu gezielter Fall "erster Abschnitt fehlerhaft". Überlebt: M01 und M17 (gleichwertig, `schwellen_aus_ampel` liefert ohne `bezug_m` ohnehin keine Grenzen, kein Finding), M24, M34, M27.
**Implementierer:** keine Antwort im Prüflauf.

### Runde 3 (Nachprüfung der Behebung)
**Implementierer:** F001 bis F004 behoben (`grenz_segmente` in `_tg_day_footer`, neue Tests, Helfer `_lauf` mit `umbau`). F005 bleibt bewusst (Zahl gleich, Bestand).
**Adversary:** F001-Reproduktion: Fuß jetzt `2800 m · 2280 m` wie SMS und Blick. Zufallsfälle: 150 Trips mit 2-3 Abschnitten (109 mit Ausfall, auch alle ausgefallen), SMS, Premium-SMS und Fuß gegen eigenes Orakel ohne Abweichung. Schalter AUS: 54 + 60 Fälle byte-gleich zu HEAD. 5 Testdateien 160 grün, Fuß- und Golden-Tests 166 (grün bzw. skip). 41 Verfälschungen: M24, M27, M34 und N1, N2, N3, N6, N7 an narrow.py gefangen. Überlebt nur M01, M17, N4, N5 (gleichwertig: ohne `bezug_m` keine Grenzen; ausgefallene Abschnitte tragen eine leere Zusammenfassung, ihre Tageswerte sind `None`). `src/` danach byte-gleich.

## Findings

Keine offenen Findings, die eine Änderung verlangen.

### F001 — MEDIUM — BEHOBEN
Code reference: src/output/renderers/narrow.py:1335
Der Fuß bildet Stundenpunkte und Tageswerte für FZ/SL aus derselben ungefilterten Abschnittsliste wie SMS und Übersicht (`narrow.py:433`). Gewitterteil und Schalter AUS unverändert.

### F002 — MEDIUM — BEHOBEN
Code reference: src/output/renderers/sms_trip.py:504
M34 wird gefangen.

### F003 — LOW — BEHOBEN
Code reference: src/output/tokens/builder.py:325
M24 wird gefangen.

### F004 — LOW — BEHOBEN
Code reference: src/output/tokens/builder.py:298
M27 wird gefangen.

### F005 — LOW — Hinweis, bewusst ohne Änderung
Code reference: src/output/metric_format.py:489
Bei Tagesfenstern über Mitternacht nennt `FZ@h` bei Gleichstand die kleinste Stundenzahl. Die Zahl ist in allen Kanälen gleich; die Sortierung bestand schon.

## Bestätigungen
Confirmation: AC-1
Code reference: src/output/renderers/narrow.py:438
Alle Aufrufe der neuen Regel liegen hinter `faerbt_an` bzw. `_bezug_aktiv`; HEAD-Vergleich byte-gleich.

Confirmation: AC-2, AC-5, AC-6
Code reference: src/output/metric_format.py:489
Runden, dann schärfster ab gelb, sonst kleinster.

Confirmation: AC-2 (FZ-Token), AC-7 (SL-Token)
Code reference: src/output/tokens/builder.py:401
Beide Token lesen `tagesgrenze_m`.

Confirmation: AC-3, AC-8
Code reference: src/output/renderers/email/compare_html.py:795
Zahl aus `tagesgrenze_m`, Stufe zur selben Zahl, Ampel je Ort.

Confirmation: AC-4
Code reference: src/output/renderers/narrow.py:443
Fuß liest dieselben Stunden wie SMS.

Confirmation: AC-7
Code reference: src/output/renderers/sms_trip.py:504
Werte <= 0 werden vor dem Minimum verworfen.

Nur Kommentar geändert, kein Verhalten:
Code reference: src/output/renderers/orte_sms.py:147
Code reference: src/output/tokens/dto.py:77

## Herkunft der Vorbedingungen

| Vorbedingung | Herkunft |
|---|---|
| `has_error=True` am Etappenabschnitt | Produktiv gesetzt in `src/services/segment_weather.py:326` und `:345` sowie `src/services/trip_report_scheduler.py:231` |
| `snowfall_limit_m = 0` als Tageswert | `_compute_snowfall_limit` bildet das Minimum ohne Filter (`src/services/weather_metrics.py:998`) |

## Verdict
**VERIFIED**

VERDICT: VERIFIED

## Geprüfte Dateien

- sha256:fa21b9bc1cd046832684d89f362a3e4cfeb44b923723f10a07cf1973c31b256b  src/output/metric_format.py
- sha256:0e45b1ee04f4d5edd9e2d9244a1bda95c5e1728a42cd5d85ce7120c3a9eceb1e  src/output/renderers/email/compare_html.py
- sha256:6cf634df9ef48288fe527aba69defc77b57673a0cc334eaf038b5a83d23f1fbd  src/output/renderers/narrow.py
- sha256:7c8a24b0c4ca88832ffd96907bda93ca864b2f2f45fa9e4c13fa83b0c53d830f  src/output/renderers/orte_sms.py
- sha256:fa7ccc0683289afcfec8bf28ea868b55202bd1c1291600fc2a6c43392ec8286d  src/output/renderers/sms_trip.py
- sha256:a0d920ce7f94faf76b9e48e4939330e2ab012e3f8866299a997e934af0ce8e90  src/output/tokens/builder.py
- sha256:5f222009d3c09699ae2c44e720be09a18a020821339b6faa996d6fe4dad104f5  src/output/tokens/dto.py

## Prüfbasis

- base: 400e668b9e6a82e3f33a578749a0d7d530bd748d
- blob:f795eb989c4d5566ae4a34fe353518a01aa0d32a  src/output/metric_format.py
- blob:a432631301a288d9294475388061630e488d3dd8  src/output/renderers/email/compare_html.py
- blob:8c39ac7eb69fbd52d789d4a6d15fc0e12ea53a26  src/output/renderers/narrow.py
- blob:28c12e885721cc6fac8a8dc0f852378938d34e52  src/output/renderers/orte_sms.py
- blob:d53bb19ca9b51a938e2b3dbaa580b597cb8e02f2  src/output/renderers/sms_trip.py
- blob:48d243fb0b00ad978cec1796af3d243990399408  src/output/tokens/builder.py
- blob:9d9675e046fe10b5a93e9431cfe72ed2ef39ad85  src/output/tokens/dto.py
- fp:251903a053898770bdf1b5c163294ee9340632ff11d744ce3f476aeaad697f03  src/output/metric_format.py
- fp:5e324a0d9299e1d163a3413b1b9c7f5bdb7fa9292b7617b2f5248d9c0b0ff976  src/output/renderers/email/compare_html.py
- fp:c2a2c72acfd5b34071c96f4a2f686cd189f781b2106737f37beeac5764f4ddde  src/output/renderers/narrow.py
- fp:80114874dfa45cdc8f25c6155f7aecb3d6102e9da92d495c805175f10c1ad47d  src/output/renderers/orte_sms.py
- fp:3bb48a9bb9f624546081bb3a44141658b9f1b8aa1be92479443ec5b038559483  src/output/renderers/sms_trip.py
- fp:8c5ccbdeaed1ea28674facbecb5a0a4e0aab4893075a4e2d776334e513016727  src/output/tokens/builder.py
- fp:fb72456932c00cc91d53f0a78bbfba8d69e04e46d3c1b340da686efdf3009523  src/output/tokens/dto.py
