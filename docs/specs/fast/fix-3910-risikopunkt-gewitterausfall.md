---
entity_id: fix-3910-risikopunkt-gewitterausfall
type: bugfix
created: 2026-12-18
status: draft
workflow: fix-3910-risikopunkt-gewitterausfall
issue: 3910
supersedes: []
---

# Mini-Spec: Risiko-Punkt neutral statt grün bei ausgefallenen Gewitterdaten (#3910)

## Problem

Fällt die Gewitterquelle aus (ganz, #3903, oder für einzelne Stunden, #3909), zeigt die
Stundentabelle der Trip-Mail (HTML) `?` in der Spalte „Thdr“, der Punkt in der Spalte
„Risiko“ derselben Zeile bleibt bei sonst ruhigem Wetter aber grün: falsche Entwarnung.

Ursache: `src/output/renderers/email/html.py` (Risiko-Spalte in `_render_html_table`)
färbt den Punkt allein aus `_row_risk` → `metric_format.zeilen_stufe`; das Zeilenmerkmal
`_thunder_gap` (gesetzt in `src/output/renderers/trip_report.py`, je Stunde aus
`ForecastDataPoint.thunder_gap`) wird dort nicht beachtet.

## Lösung

Nur in der Risiko-Spalte der HTML-Stundentabelle: ergibt die Zeilenbewertung „ok“ (grün)
und trägt die Zeile `_thunder_gap`, wird der Punkt neutral grau gezeichnet
(Füllung `#5c5a52` = `G_INK_MUTED`, Ring `rgba(92,90,82,0.18)`), gleiche Form und Größe
wie die übrigen Punkte. Gelb/Orange/Rot bleiben unverändert. `zeilen_stufe` selbst und
damit die Etappen-Pille bleiben unverändert (kein Wert wird erfunden, ADR-0140/0141).
Freigegebene Variante laut Vorschau `docs/artifacts/fix-3910-risikopunkt-gewitterausfall/`:
grauer Punkt (verworfen: leerer Ring, auf kleinen Bildschirmen schwerer zu sehen).

Betroffene Datei: `src/output/renderers/email/html.py` (ca. 10 Zeilen), Test neu.

## Scope

- In: Risiko-Spalte der HTML-Stundentabelle der Trip-Mail (`src/output/renderers/email/html.py`).
- Out: Bewertungsregel, Etappen-Pille, Orte-Mail, Text-/Kompakt-Mail, Telegram, SMS, Premium-SMS.

## Acceptance Criteria

- **AC-1:** Given die Gewitterquelle ist für den ganzen Tag ausgefallen (jede Stunde trägt `thunder_gap`) und das übrige Wetter ist ruhig / When die Trip-Mail als HTML erzeugt wird / Then zeigt der Risiko-Punkt jeder Stunde mit `?` die Farbe `#5c5a52` und keine Stunde der Stundentabelle einen grünen Risiko-Punkt.
- **AC-2:** Given die Gewitterquelle ist ausgefallen und eine Stunde hat Böen über der roten Schwelle / When die Trip-Mail als HTML erzeugt wird / Then behält diese Stunde ihren roten Risiko-Punkt, nur die ruhigen Stunden werden grau.
- **AC-3:** Given ein Teilausfall (#3909), bei dem nur einzelne Stunden `thunder_gap` tragen und das Wetter ruhig ist / When die Trip-Mail als HTML erzeugt wird / Then sind genau diese Stunden grau und alle Stunden mit echtem Gewitterwert behalten ihren bisherigen Punkt.
- **AC-4:** Given kein Ausfall, aber Gewitter ist abgewählt oder kein Wert vorhanden (Ort außerhalb des Gitters, Stunde hinter der Modellreichweite, also ohne `thunder_gap`) / When die Trip-Mail als HTML erzeugt wird / Then sind die Risiko-Punkte ruhiger Stunden grün wie bisher.
- **AC-5:** Given derselbe Ausfall wie in AC-1 / When Text-Mail, Kompakt-Mail, Telegram, SMS und Premium-SMS erzeugt werden / Then sind sie unverändert gegenüber dem Stand vor dem Fix (die Etappen-Bewertung bleibt dieselbe).

## Was darf sich nicht ändern

- Bewertungsregel `zeilen_stufe` und Etappen-Pille.
- Orte-Mail (hat keine Risiko-Spalte).
- Zelltönungen und Punkte der Wertespalten.

## Test Plan

Kern-Schicht, ohne Netz und ohne Mocks: echte Renderer über `trip_formate` mit echter
Reihe; Prüfung der Punktfarbe je Stunde und der übrigen Kanäle im Vergleich. Live-E2E:
Trip-Mail auf Staging, Validator `briefing_mail_validator.py`.

## Definition of Done

- Tests zu AC-1 bis AC-5 zuerst rot, dann grün; alle CI-Prüfungen grün.
- Staging-Mail geprüft, Auslieferung, Issue #3910 mit Nachweis geschlossen.

## Inline-Test (wird während Implementierung geschrieben)

- [ ] `tests/unit/test_risikopunkt_gewitterausfall_3910.py` über die echten Renderer
  (`tests/helpers/gewitterquellen.trip_formate` mit ruhiger `reihe`), AC-1 bis AC-5.
