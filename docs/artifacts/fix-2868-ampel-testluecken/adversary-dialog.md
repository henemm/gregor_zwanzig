# Adversary Dialog — fix-2868-ampel-testluecken
Spec: docs/specs/modules/fix_2868_ampel_testluecken.md
Datum: 2026-11-30 22:19

## Checkliste
- [x] **Input:** Ampel-Alarm-Auswertung (Bezug/Neuwert pro Feld) bzw. Rendering eines Ampel-Ereignisses für Niederschlag.
- [x] **Output:** Sprung-Alarm bei Temperatur oben ab +6 °C innerhalb Orange; Gelb-Alarm mit Dringlichkeit „gering"; Ampel-Satz mit ausgeschriebenem Niederschlag-Label.
- [x] **Side effects:** keine; keine neuen AppStorage-Keys, keine Permissions.
- [x] **AC-1:** Given Temperatur oben, Bezug und Neuwert liegen beide in Orange und der Alarm ist ab Orange aktiv / When die Temperatur um 5 °C steigt, bzw. um 6 °C steigt / Then löst +5 °C keinen Alarm aus und +6 °C einen Sprung-Alarm („weiter orange, großer Sprung") aus
- [x] **AC-2:** Given ein Verschärfungs-Alarm auf die Stufe Gelb / When der Ampel-Alarm-Pfad den Alarm erzeugt / Then hat der Alarm die Dringlichkeit „gering" (`ChangeSeverity.MINOR`)
- [x] **AC-3:** Given eine Stufen-Größe (Seite „stufe", z. B. Gewitter) mit gesetzter Sprung-Schwelle / When die Stufe steigt bzw. fällt / Then gilt ein Anstieg als Verschlechterung für den Sprung-Zweig und ein Rückgang nie, während Felder mit Seite „unten" ihre bisherige Richtung behalten
- [x] **AC-4:** Given ein Niederschlag-Ereignis im Ampel-Alarm (gestiegen, Sprung oder Entwarnung) / When der Ampel-Satz in E-Mail und Telegram gerendert wird / Then heißt die Größe „Niederschlag" (englisch „Precipitation") statt „Niedersch"
- [x] **AC-5:** Given dasselbe Niederschlag-Ereignis / When SMS-Kopfzeile und Betreff gerendert werden / Then bleibt dort die Kurzform „Niedersch" unverändert (Zeichenbudget)

## Dialog

### Runde 1
**Adversary:** Tests gelaufen (3 Dateien, 42 passed, Exit 0, `pytest-output.txt`). Prüfung des Codes:
- Code reference: src/services/ampel_alarm.py:193 (Sprung-Zweig, `sprung is not None`), src/services/ampel_alarm.py:195 (`feld.seite in ("oben", "stufe")`, AC-3), src/services/ampel_alarm.py:35 (`yellow: MINOR`, AC-2), src/services/ampel_alarm.py:50 (Sprung = Spalte „standard"; Temp oben 6, alert_preset.py:66).
- Code reference: src/output/renderers/alert/render.py:233 (precipitation -> `alarm.ampel.label.precip`), src/output/renderers/alert/render.py:241-244 (`_ampel_label` nur im Ampel-Satz), src/output/renderers/alert/render.py:1377 (SMS-Kopfzeile nutzt weiter `_deviation_label`, AC-5).
- Katalog: de „Niederschlag", en „Precipitation" in alarm.json (Paritaet vorhanden).
- Die Tests laufen für AC-1/2/4/5 über den echten Trip-Einstieg und echte Kanal-Gegenstellen (kein Mock): Zusicherung wird dort geprüft, wo sie wirkt.
**Implementierer:** (n/a, Kontextisolation)

### Runde 2 — Mutations-Gegenprobe (String-Ersetzung, externe Sicherung, nach jeder Mutation diff identisch)
| # | Mutation | Ergebnis |
|---|---|---|
| M1 | alert_preset.py Temp-Max standard 6 -> 5 | rot: test_ac1_..._plus_5_bleibt_stumm |
| M2 | _FARBE_ZU_SCHWERE yellow MINOR -> MODERATE | rot: test_ac2_..._dringlichkeit_gering |
| M3 | ampel_alarm.py:195 `in ("oben","stufe")` -> `== "oben"` | rot: test_ac3_stufe_anstieg_ist_sprung |
| M3b | Richtung auf `("unten",)` | rot: test_ac1_..._plus_6 (+ AC-3) |
| M4 | precip-Eintrag in _AMPEL_SEITEN_LABEL entfernt | rot: test_ac4 (de/en x 3 Fälle) |
| M5 | `_label` global „Niederschlag" (SMS/Betreff) | rot: test_ac5 |
| M7 | `_ampel_label` immer Kurzform | rot: test_ac4 |
| M8 | Sprung `>=` -> `>` | rot: test_ac1 (+6) |
| M6 | SMS-Kopfzeile ohne Label (`X`) | **NICHT von test_2868 gefangen** (nur von test_ac12_nullgradgrenze... in anderer Datei) |

Finding F001 (LOW, edge_case): Code reference: tests/tdd/test_2868_ampel_testluecken.py (test_ac5, letzte Zeilen) und src/output/renderers/alert/render.py:1377. AC-5 verlangt, dass die Kurzform „Niedersch" bleibt; der Test prüft nur Abwesenheit von „Niederschlag", nicht Anwesenheit von „Niedersch". Mutation M6 überlebt in der Zieldatei (wird nur durch fremde Tests gefangen). Kein Produktfehler, Testschwäche. Remediation: zusätzlich `assert "Niedersch" in texte[kanal]` für SMS/Premium-SMS/Betreff.

Weitere Randprüfung: `precipitation` -> Label gilt nur für diese metric_id; „temperature"-Pfade unverändert; Δ-Zeilen/Goldens nutzen `_deviation_label` und bleiben kurz (Known Limitation der Spec). Kein Seiteneffekt, keine Keys/Permissions.
**Implementierer:** (n/a)

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict

VERDICT: VERIFIED (mit 1 LOW-Finding F001, Testschärfe AC-5)

## Nachtrag F001 (Orchestrator)

F001 behoben (nur Testdatei, keine zitierte Produktivdatei geändert): `test_ac5_sms_und_betreff_behalten_die_kurzform` prüft jetzt zusätzlich, dass der Betreff „Niedersch" enthält und SMS/Premium-SMS das Token `R2->6:Y>O` tragen (die SMS nennen die Größe nur als Protokoll-Token „R", nie als Wort). Lauf: 42 passed, Exit 0 (`test-run-output.txt`).

## Code-Referenzen (maschinenlesbar)

Code reference: src/services/ampel_alarm.py:195
Code reference: src/services/ampel_alarm.py:35
Code reference: src/output/renderers/alert/render.py:233
Code reference: src/output/renderers/alert/render.py:1377

## Geprüfte Dateien

- sha256:036ca686353039b00a1dfcadc861b7836402949ff40afd7d268387ca88a598da  src/output/renderers/alert/render.py
- sha256:61c363207bd7bc1c43a1cb6061101ddc8a9e0e7b11ef203e6c84324545c71c7e  src/services/ampel_alarm.py

## Prüfbasis

- base: f6b5152b0192c75794f2b5abed754f2d0e9fab59
- blob:841ebc1c1b93653d92fce87d913386220cb7ca40  src/output/renderers/alert/render.py
- blob:77ae4d7fc5a4d3fdf48b8c367f2d90f719898a50  src/services/ampel_alarm.py
