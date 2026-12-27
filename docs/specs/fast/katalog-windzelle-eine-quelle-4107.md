---
entity_id: katalog_windzelle_eine_quelle_4107
type: fast
created: 2026-12-27
status: draft
supersedes: []
---

# Mini-Spec: Windrichtung in der Windspalte, eine Quelle im Katalog (#4107)

**Issue #4107**, Nebenbefund aus #4091/#4095, Teil von #4019 / #3260
(„ein Katalog, eine Verarbeitung“). Reine Umstellung der Regel-Herkunft: Mail, SMS
und Telegram bleiben Zeichen für Zeichen gleich.

## Ist

`src/app/metric_catalog.py` trägt an `wind_direction` dieselbe Tatsache zweimal:

- `windzelle_richtung=True` (#4095), gelesen von `metric_format.in_windzelle()` →
  `channel_layout.py` (Spaltenverteilung) und `narrow.py` (Windzeile);
- `in_spalte_von="wind"` (#4091), gelesen von `metric_format.in_fremder_spalte()` →
  Trip-Mail-Zeilenbildung.

Beide gelten nur für `wind_direction` und stimmen heute überein, können aber
auseinanderlaufen.

## Soll

- Feld `windzelle_richtung` an `MetricDefinition` und der Wert am Eintrag
  `wind_direction` entfallen.
- `in_windzelle(metric_id)` leitet das Ergebnis aus `in_spalte_von == "wind"` ab
  (unbekannte Kennung: `False`, wie bisher). Name und Aufrufer von `in_windzelle`
  bleiben unverändert.
- Test `tests/unit/test_katalog_kennungen_dienste_4095.py` (Feldtabelle, Docstring,
  `test_ac5_windzelle_richtung`) und Spec `katalog-kennungen-dienste-4095.md`
  (Zeile zu `windzelle_richtung`) werden nachgezogen.
- Umfang: 3 Quelldateien, wenige Zeilen, keine neue Abhängigkeit, keine
  Daten-/Schema-/Info.plist-Änderung.

## Acceptance Criteria

- **AC-1:** Given der Katalog, When man die Felder von `MetricDefinition` prüft, Then
  gibt es kein Feld `windzelle_richtung` mehr und `wind_direction` trägt weiterhin
  `in_spalte_von="wind"` als einzige Angabe dieser Tatsache.
- **AC-2:** Given jede bekannte Metrik-Kennung und eine unbekannte, When
  `in_windzelle` gefragt wird, Then ist es genau für `wind_direction` wahr, für alle
  anderen und die unbekannte Kennung falsch (Ergebnis identisch zu vorher).
- **AC-3:** Given der Katalog, When ein Eintrag künftig `in_spalte_von="wind"` bekommt,
  Then zählt `in_windzelle` ihn automatisch mit (eine Quelle, kein zweites Feld nötig).
- **AC-4:** Given ein Trip mit zusammengeführter Windrichtung, When Mail, SMS und
  Telegram gerendert werden, Then sind alle Ausgaben Zeichen für Zeichen gleich zum
  Stand vor der Änderung (Vorher-Fixture aus #4091 als Gleichlauf-Nachweis).
- **AC-5:** Given die Ratschen (`test_ein_katalog_eine_verarbeitung_ratsche`) und die
  Mail-Validatoren, When sie nach der Änderung laufen, Then bleiben sie grün
  (Höchststand nicht höher, Trip-Briefing-Mail auf Staging bestanden).

## Scope

`src/app/metric_catalog.py` (Feld und Wert entfernen), `src/output/metric_format.py`
(`in_windzelle` ableiten), Test und Spec von #4095 nachziehen. Nicht dabei: andere
Katalog-Felder, Renderer-Logik, Texte.

## Test Plan

- Unit: `test_katalog_kennungen_dienste_4095.py` angepasst (Feld weg, `in_windzelle`
  weiter genau für `wind_direction` wahr) plus ein Test, der die Ableitung aus
  `in_spalte_von` belegt (AC-3), zuerst rot.
- Gleichlauf: Vorher-Fixture aus #4091 (Mail/SMS/Telegram) unverändert grün.
- Ratsche `test_ein_katalog_eine_verarbeitung_ratsche` und Renderer-/Kanal-Tests der
  Windspalte laufen; Mail-Gate: Trip-Briefing-Validator gegen Staging-Mail.

## Definition of Done

Build und betroffene Tests grün, CI (6 Checks) grün, Mail-Validator bestanden,
Staging-Verifikation (`/e2e-verify`) und Deploy durch, Issue #4107 mit Ergebnis
kommentiert und geschlossen.
