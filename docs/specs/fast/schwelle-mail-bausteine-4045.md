---
entity_id: schwelle_mail_bausteine_4045
type: fast
created: 2026-12-27
status: draft
supersedes: []
---

# Mini-Spec: Grenzen der Mail-Bausteine html.py und helpers.py in den Katalog (#4045)

**Issue #4045** (S6d3g), Teil von #4017 / #3825 (Ratsche „ein Katalog, eine
Verarbeitung" auf null, AC-P1 aus #3260, ADR-0127). Muster wie #4043. Keine
sichtbare Änderung: Mail-Inhalt bleibt für jeden Eingabewert gleich.

## Ist

Die Erkennung meldet 4 Funde SCHWELLE:

- `src/output/renderers/email/html.py` `_confidence_dot_color`: Konfidenz
  `>= 80` grün, `>= 60` orange, sonst rot. 2 Funde.
- `src/output/renderers/email/helpers.py` `build_confidence_hint`: Hinweis nur
  bei Konfidenz `< 60` (`>= 60` wird übersprungen). 1 Fund.
- `src/output/renderers/email/helpers.py` `fmt_val` (Sicht): ab `10000` m ganze
  km, darunter eine Nachkommastelle. 1 Fund.

## Soll

1. **Katalog** `src/app/metric_catalog.py` (Daten, genau die heutigen Zahlen):
   `KONFIDENZ_STUFE_AB = {"hoch": 80, "mittel": 60}` (einschließlich),
   `SICHT_GANZE_KM_AB_M = 10000` (einschließlich).
2. **Verarbeitung** `src/output/metric_format.py`: `konfidenz_stufe(pct)` →
   `hoch`/`mittel`/`niedrig`; `sicht_km_text(meter)` → km-Text.
3. **Bausteine** rufen diese Funktionen; keine festen Zahlen, keine benannten
   Konstanten als Umgehung.
4. **Ratsche:** `KONFIDENZ_STUFE_AB` in `tests/helpers/metrik_listen_scan.py`
   registrieren; `SCHWELLE` der zwei Dateien in
   `tests/unit/ein_katalog_ausnahmen.json` auf 0, `hoechststand` und
   `HOECHSTSTAND` 231 → 227 (Vermerk `#4045`).

Vor dem Merge auf aktuellen `origin/main` bringen (#4044 ändert dieselbe Liste).

## Scope

- `src/app/metric_catalog.py`
- `src/output/metric_format.py`
- `src/output/renderers/email/html.py`
- `src/output/renderers/email/helpers.py`
- `tests/helpers/metrik_listen_scan.py`
- `tests/tdd/test_4045_mail_bausteine.py` (neu)
- `tests/unit/ein_katalog_ausnahmen.json`
- `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py`

Nicht dabei: geänderte Grenzwerte oder Texte, übrige Arten der Ratsche.

## Test Plan

- `tests/tdd/test_4045_mail_bausteine.py`: echte Funktionen, keine Mocks.
  Bestand an jeder Grenze (knapp unter / genau auf / knapp über) über
  `build_confidence_hint`, `fmt_val("visibility")` und die Stufen-Funktion;
  Katalog-Wirksamkeit durch geänderte Katalogdaten (monkeypatch auf Daten).
- Ratsche, Metrik-Listen-Wächter, E-Mail-Spec-Validator gegen Staging-Mail,
  bestehende Mail-Renderer-Tests.

## Definition of Done

- AC-1 bis AC-4 belegt, Ratsche grün, CI grün, auf Staging und Produktion
  ausgeliefert, Selbsttest Exit 0, Stand in #4045 und #4017 vermerkt.

## Acceptance Criteria

- **AC-1:** Given eine Konfidenz knapp unter, genau auf und knapp über 60 sowie 80 Prozent, When die Konfidenz-Punkte der Trend-Mail und der Verlässlichkeits-Hinweis gebildet werden, Then sind Farbe und Hinweis für jeden Wert dieselben wie vor dem Umbau.
- **AC-2:** Given eine Sichtweite knapp unter, genau auf und knapp über 10000 Metern, When die Mail-Zelle gebildet wird, Then ist der km-Text für jeden Wert derselbe wie vor dem Umbau.
- **AC-3:** Given eine im Katalog geänderte Grenze, When Konfidenz-Stufe, Hinweis oder Sicht-Zelle gebildet werden, Then folgt das Ergebnis dem Katalog statt einer Zahl im Baustein.
- **AC-4:** Given der Stand nach dem Umbau, When die Ratsche „ein Katalog, eine Verarbeitung" läuft, Then ist sie grün mit 0 SCHWELLE-Funden in html.py und helpers.py und einem entsprechend gesenkten Höchststand.
