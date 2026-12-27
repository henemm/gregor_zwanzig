---
entity_id: orte_mail_metric_format_4079
type: fast
created: 2026-12-27
status: draft
supersedes: []
---

# Mini-Spec: Zellen der Orte-Mail und Ausblick-Texte über metric_format (#4079)

**Issue #4079** (S6d4d), Teil von #4018 / #3825 (VERARBEITUNG_AUSSEN auf null, AC-P1 aus #3260,
ADR-0127). Keine sichtbare Änderung: Mail, SMS und Telegram bleiben für jeden Eingabewert gleich.

## Ist

Die Ratsche meldet Verarbeitungsfunktionen außerhalb von `metric_format`:

- `compare_outlook_metric_ids.py` 3: `_friendly_outlook_text` (Tageswort, ruft `darstellung`),
  `format_outlook_value` (Definition und Aufruf; enthält Formwahl `_einfach_zelle` und den
  Zahlen-Rückfall mit `round_text`/`mit_einheit`).
- `comparison.py` 3: `_plain_metric_cell` (Definition, Aufruf) und Aufruf `_friendly_outlook_text`.
- `email/compare_html.py` 7: `_friendly_overview_html`, `_hour_einfach_text` (je Definition und Aufruf),
  Aufruf `_friendly_outlook_text`, zwei `fmt_val`-Aufrufe (Eigentum von #4078, siehe unten).

## Soll

1. `metric_format` bekommt die Formwahl: `tageswort(metric_id, zahl, lang)` (Einfach-Wort eines
   Tageswerts oder `None`), `ausblick_zelle(wert, spalte, ...)` (Einfach-Zelle je Ausgabeart, bisher
   `_einfach_zelle`), `ausblick_zahl_text(zahl, spalte)` (Rohzahl-Zelle), `stunden_einfach(...)`
   (Einfach-Zelle einer Stundenspalte je Ausgabeart, bisher Kern von `_hour_einfach_text`).
2. `_friendly_outlook_text`, `_einfach_zelle` und `_hour_einfach_text` entfallen; Aufrufer rufen
   `metric_format` direkt.
3. `format_outlook_value`, `_friendly_overview_html`, `_plain_metric_cell` enthalten nach dem Umbau
   keine Formwahl mehr (nur Zusammenbau aus Ort/Zeile); sie heißen künftig
   `outlook_zellentext`, `_uebersicht_einfach_html`, `_wertzeile`. Alle Aufrufer samt Tests folgen.
4. Die `fmt_val`-Aufrufe (compare_html) wandern mit #4078; vor dem Merge auf aktuellen `origin/main`
   bringen, Ausnahmeliste neu erzeugen, `HOECHSTSTAND` auf den neuen Wert senken (Vermerk `#4079`).

## Scope

- `src/output/metric_format.py`
- `src/output/renderers/compare_outlook_metric_ids.py`
- `src/output/renderers/comparison.py`
- `src/output/renderers/email/compare_html.py`
- Tests (Umbenennungen), `tests/unit/ein_katalog_ausnahmen.json`,
  `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py`, `tests/tdd/test_4079_orte_zellen.py` (neu)

Nicht dabei: geänderte Ausgabetexte, `fmt_val` (#4078), `degrees_to_compass` (#4076).

## Acceptance Criteria

- **AC-1:** Given ein Tageswert (Wind, Niederschlag, Bewölkung, Sonne) einer Einfach-Spalte, When
  `metric_format.tageswort` und die Ausblick-Zelle aufgerufen werden, Then ist der Text zeichengleich
  zum Stand vor dem Umbau und für eine Größe ohne Wortform `None` (Rückfall Zahl).
- **AC-2:** Given Ausblick-Spalten (Roh, Einfach, Gewitter, Niederschlagsart, fehlender Wert), When
  `outlook_zellentext` und `outlook_zellen` rendern, Then bleiben Text, HTML, Telegram und ASCII
  zeichengleich zum Stand vor dem Umbau.
- **AC-3:** Given eine Stundenspalte im Einfach-Modus, When die Stundenzellen der Orte-Mail (HTML,
  Klartext, Telegram) gebaut werden, Then bleibt jede Zelle zeichengleich; Roh-Spalten bleiben `None`.
- **AC-4:** Given die Ratsche „Ein Katalog, eine Verarbeitung“, When sie läuft, Then meldet sie in den
  drei Dateien keinen Fund mehr für `_friendly_outlook_text`, `format_outlook_value`,
  `_hour_einfach_text`, `_friendly_overview_html`, `_plain_metric_cell`; Ausnahmeliste und
  Höchststand sind um genau diese Funde gesenkt.
- **AC-5 (nachgelagert):** Given Staging nach dem Merge, When eine echte Orte-Mail zugestellt und mit den Mail-
  Validatoren geprüft wird, Then bestehen sie (Exit 0) mit unverändertem Inhalt.

## Test Plan

Bestehende Verhaltenstests der Ausblick-, Stunden- und Klartext-Zellen laufen unverändert grün
(nur Funktionsnamen angepasst). `tests/tdd/test_4079_orte_zellen.py`: Gleichheit Alt/Neu für
`tageswort`, `ausblick_zahl_text`, `stunden_einfach` an Grenzwerten (echte Funktionen, keine Mocks),
dazu die Ratsche.

## Definition of Done

- Bestehende Tests der betroffenen Zellen grün, neue Gleichheitstests grün, Ratsche grün mit
  gesenktem Höchststand.
- Staging: echte Orte-Mail, Validatoren Exit 0, Nachweis über `/e2e-verify`.
- Live per `/70-deploy`, Issue #4079 geschlossen.
