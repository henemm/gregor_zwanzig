# Übergabe RED → Phase 6 (fix-3691-deviation-pruefer-echtmail)

RED-Lauf: 76 failed, 262 passed (`test-red-output.txt`). S1-Tests grün; in `test_3626_deviation_gate_testmails.py` 6 neue AC-11-Tests rot; neue Datei `test_deviation_alert_validator_schwelle.py` 70 rot / 3 grün. Rot-Gründe einzeln geprüft, keine Syntax-/Fixture-Fehler.

Fixtures erzeugt mit Scratch-Skript nach S1-Muster (nutzt `tests/helpers/gen_deviation_alert_fixtures.py`): Änderungen aus `AlertTestService("golden-schwelle", Settings().for_testing()).beispiel_aenderungen(...)` → `to_alert_message`/`to_multi_point_alert_message` → `render_channel_texts(prefix=TEST_PREFIX)` → `build_mime_message`. Zusätze über denselben Renderer: Unter-Schwelle-Ereignis (Niederschlag 1→3,5 gegen Schwelle 5) und Ampel-Ereignis der Mischmail.

## Beobachtete Wortlaute

Einzel-Karte (Trip, ein Ereignis), Text-Teil DE:
```
Böen · km/h: 40 km/h ↑ 100 km/h
Änderung 60 km/h: über Alarm-Schwelle 50 km/h ✗
Wo & wann: Segment 2
```
EN: `Gusts · km/h`, `Change 60 km/h: above alert threshold 50 km/h ✗`, `Where & when: Segment 2`.
HTML: jede Zeile eigene `<table>` mit `td align=left/right`; „Wo &amp; wann“ als Entity. **Über Schwelle = ✗, unter = ✓.** h1 `Böen 40 km/h → 100 km/h seit dem Briefing`, Urteilszeile `↑ Änderung über deiner Alarm-Schwelle (50 km/h)` / EN `Change above your alert threshold`.

Mehrfach über: `Böen · Segment 2 · Änderung 60 · Schwelle 50` / `40 ↑ 100 km/h über` (Einheit nur am Wert). Gewitter: `Änderung 2 Stufen · Schwelle 1 Stufe` / `kein ↑ mittel über`; EN `Change 2 levels · Threshold 1 level` / `none ↑ medium above`. Stufenwörter kein/leicht/mittel/hoch bzw. none/light/medium/high. Niederschlag mit Zusatzteil: `Niedersch · Segment 2 · mehr Regen als angekündigt · Änderung 6 · Schwelle 5`. Text-Teil: `Kopf: Wert`, Trennung am ersten `: `.

Mehrfach unter: `Niedersch · Segment 2 · mehr Regen als angekündigt · unter Schwelle` / `1 → 3,5 mm` (kein Seitenwort, keine Schwellenzahl).

Vergleich: Orts-Präfix `Innsbruck · Böen · Änderung 24 · Schwelle 20` nur ab 2 Orten. Labels DE: Gewitter, Böen, Niedersch, Nullgradgrenze, Temp (`10 ↓ 4 °C`), Wind, CAPE (`J/kg`), Sicht (`2.000 ↓ 800 m`), Neuschnee (`cm`); EN: Thunder, Gusts, Precip, Freezing lvl, Temp, Wind, CAPE, Visib, Fresh snow. Tausender `1.200` DE / `1,200` EN. **Im Prüfer fehlen bisher die Labels Temp, Nullgradgrenze/Freezing lvl, CAPE.** Vergleich ergänzt fehlende Levels mit „standard“ → jede Standard-Metrik feuert, außer Level „off“.

Kopfzählungen: „N Werte über der Alarm-Schwelle“ / „N values above the alert threshold“ zählt ALLE Ereignisse inkl. unter Schwelle. „↑ N über Schwelle“ (Betreff) zählt nur Schwellen-Ereignisse mit Urteil über (Ampel zählt nicht); Mischmail: „2 Änderungen seit dem Briefing“, „↑ 1 über Schwelle“. Tests prüfen nur Obergrenzen (Untergrenze kollidiert mit S1-Tests F016/f001).

Betreff hat `[TEST] `-Präfix → `_TRIP_BETREFF` würde als Vergleich erkennen; alle Tests und der Staging-Weg übergeben `--kontext` explizit.

Ortsprüfung (AC-4): Vergleichs-Konfig hat nur `location_ids`, keine Namen; Ortsnamen nur in der Mail (Betreff `[Innsbruck, Lienz]`, Zeile „Stand … · Innsbruck, Lienz“). Test setzt ersten Präfix auf Bozen/Meran, erwartet Exit 1 mit dem Namen.

Rückfall: Trip ohne aktive Regel erlaubt nur Böen (Schwelle 50).

## Meldungs-Vertrag (eine Meldungszeile enthält alles)

- AC-2: Metrik-Label + erwarteter Pfeil.
- AC-3: Label, Δ und Schwelle.
- AC-4: Label + falscher und richtiger Betrag; oder Label + falsche Einheit; oder fremder Ortsname.
- AC-5: Name der fehlenden Zeile („Wo & wann“, „Änderung“, „Where & when“), Metrik-Label, falsche Zahl („4 Werte“, „4 über Schwelle“, „17 values“); Betreff: Zeile mit „Betreff“ + „4 über Schwelle“.
- AC-7: „Kopfzeile ohne bekannte Metrik“ + „Hagel“ bzw. „Wechsel“; `Gewitter · Segment 2 · Wechsel 2 Stufen · Grenze 1 Stufe` darf nicht durch den Schwellen-Zweig rutschen.

## AC-11-Schnittstelle `send_gate_test_mails.py`

4 Mails in Reihenfolge: Trip-Ampel, Vergleich-Ampel, Trip-Schwelle, Vergleich-Schwelle; 4 Prüfaufruf-Zeilen, Schwellen mit `--konfig` auf `tests/fixtures/deviation_gate/trip_schwelle.json` / `vergleich_schwelle.json`. Statuszeilen `Abweichungs-Alarm <name> gesendet: <bool>`, `<name>` ohne Leerzeichen (z. B. `trip-schwelle`). Trip-Schwelle enthält „Wo & wann“, „Änderung 60 km/h“, „Alarm-Schwelle 50 km/h“ (EN „Where & when“, „Change 60 km/h“, „alert threshold 50 km/h“), kein Ampel-Farbpaar. Vergleich-Schwelle enthält „Änderung“ und „Schwelle“ (EN „Change“, „Threshold“). `vergleich_schwelle.json` liefert genau Böen 0→24 (Schwelle 20) und Gewitter 0→2 (Schwelle 1).

## AC-8 / Ratsche / AC-10

AC-8 verfälscht im Testprozess i18n `alarm.abweichung.*`, `alarm.einheit.stufe*`, `alarm.mail.wo_wann`, `get_metric`/`get_alert_label`, `_RUECKFALL.threshold`, `_PRESET_TABLE`, `_STANDARD_METRIC_LEVELS`; Prüferausgabe muss identisch bleiben. Ratsche: `scanne_validatoren([_deviation_schwelle.py, Prüfer]) == []`, keine Einträge in `ein_katalog_ausnahmen.json`. AC-10: Abschnitt zu `deviation_alert_mail_validator.py` in `docs/reference/mail_validators.md` muss enthalten: „Schwelle“, „Wo & wann“, „unter Schwelle“, „alert_rules“, „metric_alert_levels“, „Misch“, „_deviation_schwelle.py“, „#3692“.
