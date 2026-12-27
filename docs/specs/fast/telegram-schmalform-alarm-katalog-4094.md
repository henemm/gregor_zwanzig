---
entity_id: telegram_schmalform_alarm_katalog_4094
type: fast
created: 2026-12-27
status: draft
supersedes: []
---

# Mini-Spec: Telegram-Schmalform und Alarm-Bausteine aus dem Katalog (#4094)

**Issue #4094**, Teil von #4019 (S6d5d) und #3825 (Ratsche „ein Katalog, eine
Verarbeitung" auf null, AC-P1 aus #3260, ADR-0127). Reine Umstellung der
Regel-Herkunft: Ausgabe in Mail, SMS, Telegram und Alarm bleibt Zeichen für
Zeichen gleich.

## Ist

13 Fundstellen des Scanners `tests/helpers/katalog_verarbeitung_scan.py`
(Stand main `aafd2f42f`), in vier Dateien unter `src/output/renderers/`:

- `narrow.py` (1 × ID_SAMMLUNG, 7 × ID_VERZWEIGUNG):
  `_overview_teile` Z. 545/547 (Wanderextrema für `temperature` bzw.
  `wind_chill`), Z. 581/582 (Nachtwert ersetzt abends den Tiefstwert für
  `temperature`/`wind_chill`), Z. 612 (`thunder`-Sonderform bei fehlendem
  Zahlenwert); `_nacht_wertzeile` Z. 1276 (`temperature_night` →
  `night_min`, sonst `night_felt`); Übersichtsschleife Z. 1304
  (`wind_direction` steckt bei Zusammenführung in der Windzeile); `_zelle_ab_gelb`
  Z. 1322 (`thunder`-Stufe statt Zahl).
- `alert/hours.py` (3 × ID_VERZWEIGUNG): `_numeric` Z. 39, `_stage` Z. 48
  (Gewitter = Ordinale 0..3), Z. 176 (`col == "thunder"` → Stufenwort).
- `alert/project.py` (1 × ID_VERZWEIGUNG): `_hail_flag_for` Z. 310
  (nur Gewitter trägt eine Hagelaussage).
- `alert/render.py` (1 × ID_SAMMLUNG): `_AMPEL_SEITEN_LABEL` Z. 231
  (Seitenbeschriftung der Ampel-Alarme für `temperature`,
  `temperature_cold`, `precipitation`).

Befund zur Ableitbarkeit: Die Zuordnung Tiefstwert-Quelle (Temperatur vs.
gefühlte Temperatur), „Stufenwert statt Zahl" (nur Gewitter), „trägt
Hagelaussage" (nur Gewitter) und die Ampel-Seitenbeschriftung sind aus
vorhandenen Katalogfeldern nicht ableitbar → eigene Felder. Die
Windzeilen-Verschmelzung hat der Katalog schon: `windzelle_richtung`
(#4095, seit #4107 abgeleitet aus `in_spalte_von`) mit `metric_format.in_windzelle`.

## Soll

1. **Katalog** `src/app/metric_catalog.py`, vier neue Felder an
   `MetricDefinition` (Vorgabe leer bzw. `False`):
   - `tiefst_quelle: str = ""` — `"min"` (Temperatur) oder `"gefuehlt"`
     (gefühlte Temperatur); gesetzt an `temperature`, `temperature_night`
     (`"min"`), `wind_chill`, `wind_chill_night` (`"gefuehlt"`).
   - `stufenwert: bool = False` — Stundenwert ist eine Stufe (Ordinale),
     keine Zahl; gesetzt an `thunder`.
   - `hagel_aussage: bool = False` — Alarm trägt Hagel-Kennzeichen; gesetzt
     an `thunder`.
   - `ampel_seite_label: str = ""` — i18n-Schlüssel der Seitenbeschriftung
     im Ampel-Alarm; gesetzt an `temperature`
     (`alarm.ampel.label.temp_max`), `temperature_cold`
     (`alarm.ampel.label.temp_min`), `precipitation`
     (`alarm.ampel.label.precip`).
2. **Verarbeitung** `src/output/metric_format.py`, vier neue Funktionen
   `tiefst_quelle(metric_id)`, `ist_stufenwert(metric_id)`,
   `traegt_hagel(metric_id)`, `ampel_seite_label(metric_id)` (unbekannte
   Kennung oder Nicht-Text → `""`/`False`, wie die bestehenden Helfer).
3. **Aufrufer** fragen nur noch `metric_format`:
   - `narrow.py`: Wanderextrema und Nachtwert über `tiefst_quelle`; die
     Nachtwert-Zeile wählt `night_min`/`night_felt` über dieselbe Quelle;
     Gewitter-Zweige über `ist_stufenwert`; Verschmelzung der Windrichtung
     über `in_windzelle`.
   - `alert/hours.py`: drei Zweige über `ist_stufenwert`.
   - `alert/project.py`: `traegt_hagel`.
   - `alert/render.py`: `_AMPEL_SEITEN_LABEL` entfällt, `_ampel_label`
     liest `ampel_seite_label`.
4. **Ratsche mitsenken:** `tests/unit/ein_katalog_ausnahmen.json`
   `narrow.py` ID_SAMMLUNG −1 und ID_VERZWEIGUNG −7 (Eintrag entfällt bei 0),
   `alert/hours.py` −3, `alert/project.py` −1, `alert/render.py`
   ID_SAMMLUNG −1 (Einträge entfallen bei 0); `HOECHSTSTAND` in
   `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` −13 mit Vermerk
   `#4094`. Zahlen gelten relativ zum dann aktuellen main (andere Scheiben
   desselben Vorhabens ändern parallel Liste und Höchststand).
   Eine Kennung in einer Variable statt im Literal ist keine Lösung: die
   Fundstellen verschwinden, weil das Wissen im Katalog steht.

## Scope

- Geändert (App-Code, 6 Dateien, geschätzt +55/−45 Zeilen):
  `src/app/metric_catalog.py`, `src/output/metric_format.py`, `narrow.py`,
  `alert/hours.py`, `alert/project.py`, `alert/render.py`. Eine Datei über der
  Richtgrenze von 5, weil drei der Stellen je eine bis drei Zeilen sind;
  Zeilengrenze bleibt weit unterschritten.
- Geändert (Tests): Ausnahmeliste, Höchststand, neue Tests unter `tests/tdd/`.
- Nicht dabei: andere Dateien der Ratsche (S6d5a–c), neue i18n-Texte,
  Umformung von Ausgabetexten.
- Keine sichtbare Änderung, keine neuen Abhängigkeiten, keine Datenmigration
  (Katalog ist Code, kein gespeichertes Schema). Renderer-Mail-Gate: berührt
  wird nur `narrow.py` (Telegram) und Alarm; die Mail-Prüfung des Commit-Gates
  läuft auf dem Server gegen das Test-Postfach, falls das Gate sie verlangt.

## Test Plan

- **Vorher-Stand einfrieren (vor jeder Code-Änderung):** Fixture
  `tests/fixtures/schmalform_alarm_4094_vorher.json` aus dem unveränderten
  Stand erzeugen — Telegram-Schmalform (Abend und Morgen, de und en) für
  Konfig-Matrix: Temperatur, gefühlte Temperatur, ihre Nachtwerte einzeln
  an/aus; Gewitter mit und ohne Tagesstufe, mit Datenlücke; Windrichtung
  zusammengeführt und eigen; Ampel-Alarme für Temperatur, Tiefsttemperatur,
  Niederschlag und Gewitter mit Hagel (de und en). Eingabe: feste
  Datenreihen über die echten Renderer, kein Mock.
- **RED:** Ratsche mit gesenktem Höchststand und geschrumpfter Ausnahmeliste
  rot; Katalog- und `metric_format`-Tests rot (Felder/Funktionen fehlen).
- **GREEN:** neue Tests plus
  `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` und die
  bestehenden Tests zu Schmalform und Alarm (Namen mit `narrow`, `alert`,
  `telegram`).
- **Gegenprobe (Adversary):** Katalogfeld in einer Kopie verfälscht
  (`wind_chill` mit `tiefst_quelle="min"`, `thunder` ohne `stufenwert`,
  `precipitation` ohne `ampel_seite_label`) → Gleichheitstest rot.

## Acceptance Criteria

- **AC-1:** Given Schmalform und Alarm-Bausteine nach dem Umbau, When der Katalog-Scan über `narrow.py`, `alert/hours.py`, `alert/project.py` und `alert/render.py` läuft, Then meldet er dort keinen ID_SAMMLUNG- und keinen ID_VERZWEIGUNG-Fund mehr und die Ratsche ist mit gesenkter Ausnahmeliste und Höchststand (−13) grün.
- **AC-2:** Given der Katalog, When man die neuen Felder aller Größen liest, Then trägt nur `thunder` `stufenwert` und `hagel_aussage`, `tiefst_quelle` trägt nur Temperatur und deren Nachtwert (`"min"`) sowie gefühlte Temperatur und deren Nachtwert (`"gefuehlt"`), und `ampel_seite_label` tragen nur Temperatur, Tiefsttemperatur-Alarm und Niederschlag mit den bisherigen Schlüsseln.
- **AC-3:** Given die Konfig-Matrix des Vorher-Stands (Temperatur, gefühlte Temperatur, Nachtwerte, Gewitter, Windrichtung), When Telegram-Schmalform abends und morgens in Deutsch und Englisch gerendert wird, Then ist jede Nachricht Zeichen für Zeichen gleich der eingefrorenen Ausgabe.
- **AC-4:** Given Ampel-Alarme für Temperatur, Tiefsttemperatur, Niederschlag und Gewitter mit Hagel, When der Alarmtext in Deutsch und Englisch gebaut wird, Then stimmen Seitenbeschriftung, Gewitterstufe und Hagelhinweis Zeichen für Zeichen mit dem Vorher-Stand überein.
- **AC-5:** Given eine Kopie des Katalogs mit einem verfälschten Feld (`wind_chill` mit `tiefst_quelle="min"`, `thunder` ohne `stufenwert`, `precipitation` ohne `ampel_seite_label`), When die Gleichheitstests laufen, Then wird jede dieser Verfälschungen von mindestens einem Test erkannt.

## Definition of Done

- Build und alle betroffenen Tests grün (Ratsche, neue Gleichheitstests, bestehende Schmalform- und Alarm-Tests); Vorher-Fixture vor der ersten Code-Änderung eingefroren.
- Ausnahmeliste und Höchststand um 13 gesenkt, Scanner meldet in den vier Dateien nichts.
- Adversary-Gegenprobe (verfälschte Katalogfelder) bestanden; PR mit sechs grünen CI-Checks gemergt, Deploy, `/e2e-verify` und Selftest grün, Ergebnis als Issue-Kommentar, Issue geschlossen.
