---
entity_id: fix_2868_ampel_testluecken
type: bugfix
created: 2026-11-30
updated: 2026-11-30
status: draft
workflow: fix-2868-ampel-testluecken
version: "1.0"
tags: [alarm, ampel, tests, i18n]
---

# Alarm-Ampel: Testlücken und Label-Kürzung (Nebenbefunde aus #2860)

## Approval

- [ ] Approved

## Purpose

Härtet die Alarm-Ampel aus #2860 (S2b von #2793) gegen drei Testlücken (Sprung-Schwelle Temperatur oben, Dringlichkeit „gelb = gering", Richtung bei Stufen-Größen) und ersetzt im Ampel-Satz das abgekürzte Label „Niedersch" durch „Niederschlag" bzw. „Precipitation". SMS-Kopfzeile und Betreff behalten wegen des Zeichenbudgets die Kurzform.

## Source

- **File:** `src/services/ampel_alarm.py`
- **Identifier:** `_art` (Sprung-Zweig), `_FARBE_ZU_SCHWERE`
- **Weitere Stelle:** `src/output/renderers/alert/render.py`, `_AMPEL_SEITEN_LABEL` / `_ampel_label` / `_ampel_satz`

Bezug-Spec: `docs/specs/modules/feat_2793_s2_alarm_stufenwechsel.md` (D1-D4), ADR-0106, ADR-0104 (i18n).

Schicht: Python-Core (`src/services/`, `src/output/renderers/`, `src/i18n/`). Kein Frontend, keine Go-API.

> **Querschnitts-Prüfpunkte:**
> - **Trip/Ortsvergleich-Teilung:** unberührt, die Ampel-Logik und der Ampel-Satz sind bereits für beide Kontexte gemeinsam.
> - **Mandantentrennung:** keine Nutzerdaten bewegt; kein neuer Endpoint.
> - **Kanäle:** Der Ampel-Satz erscheint in E-Mail und Telegram (Label „Niederschlag"). SMS und Premium-SMS bleiben bei der Kurzform „Niedersch" (Zeichenbudget, unverändert); der Inhalt der Aussage bleibt in allen vier Kanälen gleich.

## Estimated Scope

- **LoC:** ~5 Produktivcode, ~100 Tests
- **Files:** 6 Dateien (4 Produktiv/Katalog: ampel_alarm.py, render.py, alarm.json de + en; 1 neue Testdatei, 1 angepasster Test)
- **Effort:** low

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/services/ampel_alarm.py` | MODIFY | `_art`: Richtung für Seite „stufe" wie „oben" (höher = schlechter) |
| `src/output/renderers/alert/render.py` | MODIFY | `_AMPEL_SEITEN_LABEL`: Eintrag `"precipitation": "alarm.ampel.label.precip"` |
| `src/i18n/messages/de/alarm.json` | MODIFY | `alarm.ampel.label.precip` = „Niederschlag" |
| `src/i18n/messages/en/alarm.json` | MODIFY | `alarm.ampel.label.precip` = „Precipitation" |
| `tests/tdd/test_2868_ampel_testluecken.py` | CREATE | Tests für F401, F402, F403, Label (kein `Mock()`/`patch()`) |
| `tests/tdd/test_alarm_ampel_quellen_gedaechtnis_und_grenzen.py` | MODIFY | Zeilen 434-445: Erwartung „Entwarnung Niederschlag: …" |

Nicht geändert: `alert_label` in `src/app/metric_catalog.py` (global, würde SMS-Kopfzeile/Betreff verlängern und Goldens brechen).

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `src/services/ampel_alarm.py` (`AmpelFeld`, `AMPEL_FELDER`, `_sprung`) | module | Sprung-Schwellen, Feld-Definition mit `seite` |
| `ChangeSeverity` (`MINOR`) | enum | Dringlichkeit „gering" für gelb |
| `src/output/renderers/alert/render.py` (`_ampel_satz`, `_deviation_label`) | module | Ampel-Satz (Mail, Telegram) vs. Kurzlabel (SMS, Betreff) |
| `src/i18n/messages/{de,en}/alarm.json` | katalog | Nutzertexte nur über Katalog (ADR-0104) |
| `tests/tdd/test_alarm_ampel_dringlichkeit_und_d4.py` | test | Vorlage für Rig mit echten Kanal-Gegenstellen |

## Implementation Details

1. **F401:** reine Testlücke. Produktivcode unverändert; Test belegt die Schwelle 6 °C (Spalte „standard") für Temperatur oben.
2. **F402:** reine Testlücke. Test im Ampel-Alarm-Pfad, dass ein Verschärfungs-Alarm auf Gelb `ChangeSeverity.MINOR` trägt.
3. **F403:** in `_art` wird die Bedingung `feld.seite == "oben"` zu `feld.seite in ("oben", "stufe")`. Für Seite „unten" bleibt `alt - neu`. Heute ohne Verhaltensänderung, weil Gewitter (Seite „stufe") keine Sprung-Schwelle hat; der Test prüft `_art()` direkt mit einem synthetischen `AmpelFeld(seite="stufe", sprung=1)`.
4. **Label:** ein Eintrag in `_AMPEL_SEITEN_LABEL` für `precipitation` plus Katalog-Key in de/en; `_ampel_label` greift nur im Ampel-Satz, `_deviation_label` (SMS-Kopfzeile, Betreff) bleibt unberührt.
5. Der bestehende Test (Zeilen 434-445) erwartet statt „Entwarnung Niedersch: …" künftig „Entwarnung Niederschlag: …". Vor Commit: `grep -rn "Niedersch" tests` auf Ampel-Satz-Erwartungen prüfen.

## Expected Behavior

- **Input:** Ampel-Alarm-Auswertung (Bezug/Neuwert pro Feld) bzw. Rendering eines Ampel-Ereignisses für Niederschlag.
- **Output:** Sprung-Alarm bei Temperatur oben ab +6 °C innerhalb Orange; Gelb-Alarm mit Dringlichkeit „gering"; Ampel-Satz mit ausgeschriebenem Niederschlag-Label.
- **Side effects:** keine; keine neuen AppStorage-Keys, keine Permissions.

## Test Plan

### Automated Tests (TDD RED)

- [ ] Test F401a: GIVEN Temperatur oben, Bezug und Neuwert in Orange, Alarm ab orange WHEN Neuwert = Bezug + 5 °C THEN kein Alarm
- [ ] Test F401b: GIVEN dieselbe Lage WHEN Neuwert = Bezug + 6 °C THEN ein Alarm mit `art == "sprung"`
- [ ] Test F402: GIVEN Verschärfung auf Gelb im Ampel-Alarm-Pfad WHEN Alarm erzeugt THEN `severity == ChangeSeverity.MINOR`
- [ ] Test F403a: GIVEN `AmpelFeld(seite="stufe", sprung=1)` WHEN `_art` bei Anstieg THEN „sprung"
- [ ] Test F403b: GIVEN dasselbe Feld WHEN `_art` bei Rückgang THEN `None`
- [ ] Test F403c: GIVEN Feld mit `seite="unten"` WHEN `_art` THEN Richtung unverändert (Rückgang = schlechter)
- [ ] Test Label-de/en: GIVEN Niederschlag-Ereignis (gestiegen, Sprung, Entwarnung) WHEN Mail und Telegram gerendert THEN „Niederschlag" (en „Precipitation"), nicht „Niedersch"
- [ ] Test Label-SMS/Betreff: GIVEN dasselbe Ereignis WHEN SMS-Kopfzeile und Betreff gerendert THEN „Niedersch" bleibt
- [ ] Angepasster Test (Zeilen 434-445): Erwartung „Entwarnung Niederschlag: …"

## Acceptance Criteria

- **AC-1:** Given Temperatur oben, Bezug und Neuwert liegen beide in Orange und der Alarm ist ab Orange aktiv / When die Temperatur um 5 °C steigt, bzw. um 6 °C steigt / Then löst +5 °C keinen Alarm aus und +6 °C einen Sprung-Alarm („weiter orange, großer Sprung") aus
  - Test: Ampel-Auswertung mit echten Werten; Bezug + 5 °C ergibt keinen Alarm, Bezug + 6 °C genau einen Sprung-Alarm.

- **AC-2:** Given ein Verschärfungs-Alarm auf die Stufe Gelb / When der Ampel-Alarm-Pfad den Alarm erzeugt / Then hat der Alarm die Dringlichkeit „gering" (`ChangeSeverity.MINOR`)
  - Test: Ampel-Alarm-Pfad mit echter Auswertung liefert für Gelb die Dringlichkeit MINOR.

- **AC-3:** Given eine Stufen-Größe (Seite „stufe", z. B. Gewitter) mit gesetzter Sprung-Schwelle / When die Stufe steigt bzw. fällt / Then gilt ein Anstieg als Verschlechterung für den Sprung-Zweig und ein Rückgang nie, während Felder mit Seite „unten" ihre bisherige Richtung behalten
  - Test: direkter Aufruf von `_art()` mit synthetischem Stufen-Feld (Anstieg = Sprung, Rückgang = kein Sprung) und Gegenprobe mit Seite „unten". Heute ohne Nutzer-Verhaltensänderung, da Gewitter keine Sprung-Schwelle hat.

- **AC-4:** Given ein Niederschlag-Ereignis im Ampel-Alarm (gestiegen, Sprung oder Entwarnung) / When der Ampel-Satz in E-Mail und Telegram gerendert wird / Then heißt die Größe „Niederschlag" (englisch „Precipitation") statt „Niedersch"
  - Test: gerenderte Mail und Telegram-Nachricht in Deutsch und Englisch enthalten den ausgeschriebenen Namen und nicht die Kurzform.

- **AC-5:** Given dasselbe Niederschlag-Ereignis / When SMS-Kopfzeile und Betreff gerendert werden / Then bleibt dort die Kurzform „Niedersch" unverändert (Zeichenbudget)
  - Test: gerenderte SMS-Kopfzeile und Betreff enthalten „Niedersch" und nicht „Niederschlag".

## Scope

- **In Scope:** Tests für F401, F402, F403; Richtungskorrektur Seite „stufe" in `_art`; ausgeschriebenes Niederschlag-Label im Ampel-Satz (Mail, Telegram, de/en).
- **Out of Scope:** `alert_label` im Metrik-Katalog, SMS-/Premium-SMS-Kopfzeile, Betreff, Δ-Zeilen und Goldens; Sprung-Schwelle für Gewitter (S7).

## Definition of Done

- Alle AC-1 bis AC-5 durch automatisierte Tests belegt, Tests vorher rot (wo Verhalten neu) und danach grün.
- Bestehende Ampel- und Alarm-Tests grün, inklusive angepasstem Test Zeilen 434-445.
- Mutationsgegenprobe: Sprung-Schwelle Temperatur oben 6 → 5 und Gelb-Dringlichkeit werden von Tests gefangen.
- CI (6 Checks) grün, Staging-E2E bestanden, Prod-Deploy mit Selftest-Exit 0.

## Known Limitations

- F403 ist eine latente Absicherung; ohne Sprung-Schwelle bei Gewitter ändert sich kein sichtbares Verhalten.
- Das ausgeschriebene Label gilt nur im Ampel-Satz; andere Stellen mit `alert_label` (Δ-Zeilen, Goldens) behalten „Niedersch".

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Kleine Korrektur und Test-Härtung innerhalb bestehender Entscheidungen (ADR-0106, ADR-0104); keine neue Entscheidungsfläche.

## Changelog

- 2026-11-30: Initial spec created (Issue #2868)
