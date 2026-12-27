# Adversary Dialog — s6d4b-wortfunktionen
Spec: docs/specs/fast/s6d4b-wortfunktionen.md
Datum: 2026-12-27 05:24

## Checkliste
- [x] **AC-1:** Given der Bestand, When die Ratsche „Ein Katalog“ läuft, Then hat `weather_metrics.py` keinen Fund `VERARBEITUNG_AUSSEN` für die zehn Funktionen mehr und `email/helpers.py` 4 weniger (17 insgesamt), Ausnahmeliste und Höchststand sind entsprechend gesenkt, die Ratsche ist grün. — Beleg: AC-1 VERIFIED, AC-2 VERIFIED, AC-3 VERIFIED, AC-4 Mail-Tests gruen
- [x] **AC-2:** Given beliebige Werte an den Bandgrenzen (Wind, Niederschlag Stunde/Tag, Regenwahrscheinlichkeit, Sonnenstunden, Nacht, DNI, Wolken, WMO-Codes, None), When `metric_format.wort`/`wetter_emoji`/`wetter_symbol` aufgerufen werden, Then liefern sie exakt die Ausgaben der bisherigen Funktionen (DE und EN). — Beleg: AC-1 VERIFIED, AC-2 VERIFIED, AC-3 VERIFIED, AC-4 Mail-Tests gruen
- [x] **AC-3:** Given die Altfunktionen in weather_metrics, When ein Aufrufer sie importieren will, Then existieren sie dort nicht mehr (keine Durchreicher, kein Umbenennen als Umgehung). — Beleg: AC-1 VERIFIED, AC-2 VERIFIED, AC-3 VERIFIED, AC-4 Mail-Tests gruen
- [x] **AC-4:** Given Mail-Zellen mit Wind, Niederschlag, Regenwahrscheinlichkeit und Wetter-Emoji im Einfach-Modus, When die Mail gerendert wird, Then ist die Ausgabe unverändert (bestehende Mail-Tests grün, Staging-Mail durch den Validator geprüft). — Beleg: AC-1 VERIFIED, AC-2 VERIFIED, AC-3 VERIFIED, AC-4 Mail-Tests gruen

## Dialog

### Runde 1
**Adversary:** Beweise: F001 behoben, Code unveraendert seit erstem Lauf, AC-1..AC-4 gelten weiter.
**Implementierer:** Drift-Test der Spec-Koepfe: 16 bestanden. Spec-Kopf enthaelt `supersedes: []`. SHA-256 der vier Code-Dateien identisch mit dem Block "Geprüfte Dateien" des ersten Protokolls. AC-1 VERIFIED, AC-2 VERIFIED, AC-3 VERIFIED, AC-4 Mail-Tests gruen aus Lauf 1 (Staging gehoert zu /e2e-verify).
Code reference: src/app/metric_catalog.py:1
Code reference: src/output/metric_format.py:1
Code reference: src/output/renderers/email/helpers.py:1
Code reference: src/services/weather_metrics.py:1

### Runde 2
**Adversary:** Gegenprobe: Paritaetstests, Ratsche, Mailtests neu laufen lassen; Mutation muss erkannt werden.
**Implementierer:** Paritaetstests test_4077: alle bestanden (Lauf bis 100 Prozent). Ratsche "Ein Katalog" und Mail-Tests test_3156: gruen. In test_fix_3877 scheitern 2 Faelle (test_ac7_regel_gilt_mit_dem_wert_des_ersatzmodells, fallback_metrics enthaelt zusaetzlich cape_ml_jkg; Blitzdichte-Abruf wegen gesperrtem Netz); dieselben 2 Faelle scheitern identisch auf dem Basisstand 9d917443d (temporaeres Worktree, danach entfernt) und beruehren die geaenderten Zeilen (get_weather_emoji zu wetter_emoji) nicht: vorbestehend, keine Regression. Mutation in src/output/metric_format.py (cloud_emoji: `pct is None` zu `pct is not None`, String-Ersetzung, Sicherung ausserhalb des Repos): Paritaetstest schlug fehl (test_wetter_emoji_liefert_das_emoji_der_altfunktion). Rueckspielen per cp, cmp ok, SHA-256 gleich 956ee1e0...e3de335a wie im Stempel.
Code reference: src/output/metric_format.py:388
Code reference: src/app/metric_catalog.py:1
Code reference: src/output/renderers/email/helpers.py:1
Code reference: src/services/weather_metrics.py:1

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

F001 behoben, Code unveraendert, Drift-Test gruen.

## Geprüfte Dateien

- sha256:af46527fe2b5e368aa9eabbdd3a9b61f8e2168e68a8a272825a3b49354eb326e  src/app/metric_catalog.py
- sha256:956ee1e0233014cf1d767342e3315a3d6f5ee77e039c4f4cce2958b8e3de335a  src/output/metric_format.py
- sha256:2c80484597edd74cc933fc8a77076f562c6f4db6413d26f9a865ebf4dd806ebf  src/output/renderers/email/helpers.py
- sha256:56f1564e58d5c76532e8ccf60486474c80af98569a34a62b83a7cb318d334afb  src/services/weather_metrics.py

## Prüfbasis

- base: 9d917443dbf3c6918917509dceb9a582a9771de5
- blob:190304c0bbb161c46e961529baa8d8d1871cf95e  src/app/metric_catalog.py
- blob:7ebe4e0ebe98161bab4e789206b1cfc7e7b9e55d  src/output/metric_format.py
- blob:08b9d6a1c0b11429be1b3c912d00a4a325f2196b  src/output/renderers/email/helpers.py
- blob:36325dc58e87e48e8dd5175f53c95c24ab18bc33  src/services/weather_metrics.py
- fp:87f7e2193aae20f9f0054dc28d0b2a11ea59f0b37e7a25f12491155fb414686d  src/app/metric_catalog.py
- fp:e604049fbeb6b57c76dde94c44f555f1e6bdb0b2d4a2a8630210839129cd3891  src/output/metric_format.py
- fp:d5071889b938b0f40b7c02b0aed2a55a42dc4008b5f37b9f074797a8191f1426  src/output/renderers/email/helpers.py
- fp:f9b6741925685d014b9da18c3e2792c7fdee57de40588f0ad718aa608b1df22c  src/services/weather_metrics.py

## Verdict
**VERIFIED**

F001 behoben, Code unveraendert, Gegenprobe und Mutation bestanden; 2 Fehlschlaege in test_fix_3877 vorbestehend (identisch auf Basis).

## Geprüfte Dateien

- sha256:af46527fe2b5e368aa9eabbdd3a9b61f8e2168e68a8a272825a3b49354eb326e  src/app/metric_catalog.py
- sha256:956ee1e0233014cf1d767342e3315a3d6f5ee77e039c4f4cce2958b8e3de335a  src/output/metric_format.py
- sha256:2c80484597edd74cc933fc8a77076f562c6f4db6413d26f9a865ebf4dd806ebf  src/output/renderers/email/helpers.py
- sha256:56f1564e58d5c76532e8ccf60486474c80af98569a34a62b83a7cb318d334afb  src/services/weather_metrics.py

## Prüfbasis

- base: 9d917443dbf3c6918917509dceb9a582a9771de5
- blob:190304c0bbb161c46e961529baa8d8d1871cf95e  src/app/metric_catalog.py
- blob:7ebe4e0ebe98161bab4e789206b1cfc7e7b9e55d  src/output/metric_format.py
- blob:08b9d6a1c0b11429be1b3c912d00a4a325f2196b  src/output/renderers/email/helpers.py
- blob:36325dc58e87e48e8dd5175f53c95c24ab18bc33  src/services/weather_metrics.py
- fp:87f7e2193aae20f9f0054dc28d0b2a11ea59f0b37e7a25f12491155fb414686d  src/app/metric_catalog.py
- fp:e604049fbeb6b57c76dde94c44f555f1e6bdb0b2d4a2a8630210839129cd3891  src/output/metric_format.py
- fp:d5071889b938b0f40b7c02b0aed2a55a42dc4008b5f37b9f074797a8191f1426  src/output/renderers/email/helpers.py
- fp:f9b6741925685d014b9da18c3e2792c7fdee57de40588f0ad718aa608b1df22c  src/services/weather_metrics.py
