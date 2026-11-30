# Context: fix-2868-ampel-testluecken (Issue #2868)

## Request Summary

Nebenbefunde aus Adversary-Runde 5 zu #2860 (Alarm-Ampel, S2b von #2793), alle LOW:

- **F401:** Sprung-Schwelle Temperatur oben (6 °C, Spalte „standard" der `_PRESET_TABLE`) ist in den Ampel-Tests nicht geprüft; Mutation 6→5 bleibt grün.
- **F402:** Regel „gelb = gering" (`_FARBE_ZU_SCHWERE["yellow"] = MINOR`, `src/services/ampel_alarm.py:34`) wird nur in `tests/tdd/test_alert_change_urgency_grading.py` geprüft; Test in `test_alarm_ampel_dringlichkeit_und_d4.py` ergänzen.
- **F403:** Sprung-Zweig `_art()` (`ampel_alarm.py:193-196`): `schlechter = neu - alt if seite == "oben" else alt - neu` → für `seite == "stufe"` (Gewitter) falsche Richtung. Latent, weil Gewitter `sprung=None` hat. Absichern: Richtung für „stufe" wie „oben" (höher = schlechter).
- **Label:** Ampel-Satz im Mehr-Ereignis-Alarm zeigt „Niedersch von gelb auf orange gestiegen" (Kurzlabel `alert_label="Niedersch"`, `src/app/metric_catalog.py:453`).

## Related Files

| Datei | Rolle |
|---|---|
| `src/services/ampel_alarm.py` | `AMPEL_FELDER`, `_sprung()`, `_art()` (F401, F403), `_FARBE_ZU_SCHWERE` (F402) |
| `src/output/renderers/alert/render.py:231-252` | `_AMPEL_SEITEN_LABEL`, `_ampel_label()`, `_ampel_satz()` – Label im Ampel-Satz |
| `src/i18n/messages/{de,en}/alarm.json` | Keys `alarm.ampel.label.temp_max/temp_min` – Muster für `alarm.ampel.label.precip` |
| `src/app/metric_catalog.py:453` | `alert_label="Niedersch"` (global, NICHT ändern – siehe Risiken) |
| `tests/tdd/test_alarm_ampel_dringlichkeit_und_d4.py` | Ziel für F402 (Rig mit echten Kanal-Gegenstellen) |
| `tests/tdd/test_alarm_ampel_quellen_gedaechtnis_und_grenzen.py:434-445` | erwartet heute „Entwarnung Niedersch: …" → anpassen |
| `tests/tdd/test_alert_change_urgency_grading.py` | bisher einziger Test für gelb=gering |

## Existing Patterns

- Seitenspezifisches Ampel-Label über `_AMPEL_SEITEN_LABEL` (Temperatur → „Tageshöchst"/„Tagestief", Katalog-Keys). Precip-Eintrag fügt sich dort ein (Katalog-Pflicht laut ADR-0104).
- `_ampel_satz` wird verwendet in: E-Mail-Zeile (`_email_line`), Verdict Einzel-Ereignis, Telegram-Zeilen (render.py ~1651, ~1768). SMS-Kopfzeile (render.py:1376/1391) und Betreff nutzen `_deviation_label` → bleiben bei „Niedersch" (Zeichenbudget).

## Dependencies / Dependents

- `_ampel_label` → `_deviation_label` → `get_alert_label` (Katalog). Precip-Override greift nur im Ampel-Satz.
- Golden-Dateien (`tests/golden/abweichungs_radar_alarm/*`, `tests/fixtures/alert_corridor_removal_2230/*`) enthalten „Niedersch" in Δ-Zeilen (kein Ampel-Satz) → unberührt.

## Existing Specs

- `docs/specs/modules/feat_2793_s2_alarm_stufenwechsel.md` (§1-§4, D1-D4)
- ADR-0106 (P4, D5 Nachtrag), ADR-0104 (i18n)

## Risks

- Globale Änderung von `alert_label` würde SMS-Kopfzeile/Betreff verlängern und viele Goldens brechen → bewusst nur Ampel-Satz.
- F403 Fix ändert heute kein Verhalten (Gewitter `sprung=None`); Test muss die Richtung direkt über `_art()` mit einem Feld mit gesetztem Sprung prüfen.
- Englisch: „Precip" analog → `alarm.ampel.label.precip` = „Precipitation".

## Analysis

**Type:** Feature (Test-Härtung + latente Korrektur + Label), Score 1, Risiko niedrig.

### Affected Files

| Datei | Change |
|---|---|
| `src/services/ampel_alarm.py` (`_art`, ~Z.194) | MODIFY: `feld.seite in ("oben", "stufe")` → Ordinal höher = schlechter |
| `src/output/renderers/alert/render.py` (`_AMPEL_SEITEN_LABEL`) | MODIFY: `"precipitation": "alarm.ampel.label.precip"` |
| `src/i18n/messages/de/alarm.json` / `en/alarm.json` | MODIFY: `alarm.ampel.label.precip` = „Niederschlag" / „Precipitation" |
| `tests/tdd/test_alarm_ampel_dringlichkeit_und_d4.py` (o. neue Testdatei `tests/tdd/test_2868_ampel_testluecken.py`) | CREATE/MODIFY: F401, F402, F403, Label-Tests |
| `tests/tdd/test_alarm_ampel_quellen_gedaechtnis_und_grenzen.py:434-445` | MODIFY: Erwartung „Entwarnung Niederschlag: …" |

Scope: ~5 LoC Produktivcode, ~80-110 LoC Tests.

### Technical Approach (Reihenfolge)

1. RED: F401 (Temp oben, Rang Orange gleich: +5 °C stumm, +6 °C → `art=="sprung"`), F402 (gelb → `ChangeSeverity.MINOR` im Ampel-Modul), F403 (`_art()` direkt mit synthetischem `AmpelFeld(seite="stufe", sprung=1)`: Anstieg → sprung, Abfall → None; Gegenprobe `seite="unten"` unverändert), Label (Ampel-Satz de „Niederschlag", en „Precipitation"; Betreff + SMS-Kopf behalten „Niedersch").
2. GREEN: `_art()`-Einzeiler, Label-Eintrag + Katalog.
3. Bestehenden Test 434-445 anpassen; vor Commit `grep -rn "Niedersch" tests | grep -E "von .* auf|Entwarnung|gestiegen|Sprung|weiter"`.

### Befunde Plan-Agent

- `_ampel_satz` erreicht nur Mail-Zeile, Verdict Einzel, Mail-Datenzeilen, Telegram — kein SMS/Betreff. Absicherung per Test (Betreff/SMS bleibt „Niedersch").
- metric_id für Niederschlag = `precipitation` (Katalog-id).

### Open Questions

Keine (Formatdetail Label vom PO delegiert, „verständlich > Fachkürzel").
