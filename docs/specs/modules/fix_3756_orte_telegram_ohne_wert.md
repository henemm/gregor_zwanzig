---
entity_id: fix_3756_orte_telegram_ohne_wert
type: bugfix
created: 2026-12-04
updated: 2026-12-04
status: draft
version: "1.0"
workflow: fix-3756-orte-ohne-wert
tags: [telegram, orte, ortsvergleich, bugfix, "3756", "3047"]
---

# Fix #3756: Orte-Telegram zeigt "ohne Wert" ohne gespeicherte Auswahl

## Approval

- [ ] Approved

## Purpose

Der Orte-Telegram (rich) schreibt je Ort "ohne Wert: ..." (EN "no value: ..."), auch wenn der Nutzer nie eine Werte-Auswahl gespeichert hat. Nach Regel #3047 B-L4 entfallen fehlende Zeilen in diesem Fall ohne Hinweis, wie in der Mail. Der Hinweis bleibt nur bei gespeicherter Auswahl (#3710 AC-5, ADR-0134).

## Source

- **File:** `src/output/renderers/comparison.py`
- **Identifier:** `render_compare_telegram` (Parameter `zaehle_fehlende`)
- **Weitere Stellen:** `CompareRenderOptions` und `resolve_compare_render_options` in `src/services/report_config_resolver.py`; Aufrufer in `src/services/compare_briefing_aufbau.py`

Schicht: Python-Core (`src/services/`, `src/output/`). Kein Frontend, keine Go-API.

Ursache: Der Renderer leitet `zaehle_fehlende` aus `enabled_metrics is not None` ab. Seit #3122 B1b / #3237 liefert der Resolver die Telegram-Liste immer aus dem View-Model (Grundauswahl-Tabelle), die Liste ist also praktisch nie `None`, und der Hinweis steht immer. Das Signal "nie eingestellt" gibt es schon (`Grundauswahl.nie_eingestellt` in `src/services/channel_list_resolver.py`), es erreicht den Telegram-Renderer aber nicht.

Querschnitts-Prüfpunkte:
- **Trip/Ortsvergleich-Teilung:** Nur der Compare-Telegram-Renderer ist betroffen. Der Trip-Telegram hat kein "ohne Wert"-Pendant in dieser Form. Keine neue Komponente, keine Teilungsfrage.
- **Mandantentrennung:** Es werden keine Nutzerdaten bewegt oder gespeichert. Die Auswahl kommt wie bisher aus dem Preset des Nutzers im Aufbau-Pfad. Tests nutzen zwei verschiedene Presets (nie eingestellt vs. gespeichert).
- **Kanäle:** Betroffen ist nur Telegram. Mail und SMS (inkl. Premium-SMS) bleiben unverändert (AC-4).

## Estimated Scope

- **LoC:** ca. 12 Produktivcode, dazu ein Testmodul
- **Files:** 3 Produktivdateien, 1 Testdatei
- **Effort:** low

## Scope

- **Im Scope:** Hinweis „ohne Wert“ im Orte-Telegram (rich) nur noch bei gespeicherter Werte-Auswahl; Signal aus dem Resolver (`CompareRenderOptions.auswahl_eingestellt`) bis zum Renderer durchreichen.
- **Nicht im Scope:** Prüfer `.claude/hooks/_telegram_pruefung_orte.py` (bleibt Soll-Quelle), Mail, SMS, Premium-SMS, Orte-Telegram-Kurzform, Testversand-Fehler 422/Zeitüberschreitung (#3769).

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `grundauswahl` / `Grundauswahl.nie_eingestellt` (`src/services/channel_list_resolver.py`) | module | Quelle des Signals "nie eingestellt" und der Randfall-Regeln |
| `resolve_compare_render_options` / `CompareRenderOptions` (`src/services/report_config_resolver.py`) | module | trägt das neue Feld `auswahl_eingestellt` |
| `compare_briefing_aufbau` (`src/services/compare_briefing_aufbau.py`) | module | einziger Produktiv-Aufrufer von `render_compare_telegram` |
| `.claude/hooks/_telegram_pruefung_orte.py` | tool | Prüfer, Soll-Quelle der Regel B-L4, bleibt unverändert |
| `.claude/tools/staging_kanal_pruefen.py` | tool | Staging-Abnahme (Telegram/Orte, DE und EN) |
| `docs/specs/modules/telegram_orte_steckbrief.md` | spec | #3710 AC-5 (Hinweis bei gespeicherter Auswahl) |
| ADR-0134 | adr | Telegram-Orte-Steckbrief |

## Implementation Details

Variante A: Das Signal wird aus dem Resolver positiv benannt durchgereicht. Verworfen: B (Renderer liest das Preset, Schichtbruch) und C (Prüfer ändern, falsch, der Prüfer kodiert die Regel).

1. `src/services/report_config_resolver.py`: `CompareRenderOptions` bekommt das Feld `auswahl_eingestellt: bool = True`. `resolve_compare_render_options` füllt es aus demselben `grundauswahl(...)`-Aufruf wie `unaufloesbar`, also als `not nie_eingestellt`.
2. `src/output/renderers/comparison.py`: `render_compare_telegram(..., zaehle_fehlende: bool | None = None)`. `None` behält die bisherige Ableitung (`enabled_metrics is not None`), damit bestehende Test-Aufrufer unverändert laufen. Ein Wert `True`/`False` gilt direkt.
3. `src/services/compare_briefing_aufbau.py`: reicht `zaehle_fehlende=opts.auswahl_eingestellt` durch.
4. Neuer Test `tests/tdd/test_3756_orte_telegram_ohne_wert.py` über den echten Aufbau-Pfad (Preset nie eingestellt vs. gespeichert, Ort ohne Niederschlagsart), DE und EN. Zuerst rot nachweisen.

Randfälle (Prüfer und Resolver identisch):
- `active_metrics` fehlt oder `None`: nie eingestellt.
- Leere Liste `[]`, nur unauflösbare Einträge (z. B. `["unbekannt"]`), Objektform: gespeichert.
- Nicht-Liste (z. B. `"kaputt"`): nie eingestellt.

Nicht im Scope: HTTP 422 / Zeitüberschreitung beim Testversand (Nebenbefund, Issue #3769, Epic #3047). Alarm- und Vorschau-Pfade ohne `render_compare_telegram` bleiben unberührt.

Abschluss-Nachweis (Staging, nach dem Push): `python3 .claude/tools/staging_kanal_pruefen.py --kanal telegram --kontext orte --lang de` und `--lang en`, je Exit 0. Danach Gesamtlauf aller Kanäle, damit #3706 (Trip-Telegram-Kurzform, bereits auf main) gemeinsam live gehen kann.

## Expected Behavior

- **Input:** Orte-Vergleich mit Telegram-Briefing (rich), ein Ort hat für eine ausgewählte Größe keinen Wert.
- **Output:** Nie eingestellt: keine Zeile "ohne Wert: ..." / "no value: ...". Gespeicherte Auswahl: Hinweis mit genau den fehlenden Größen.
- **Side effects:** keine.

## Acceptance Criteria

- **AC-1:** Given ein Orts-Vergleich, für den der Nutzer nie eine Werte-Auswahl gespeichert hat, und ein Ort ohne Wert für eine Größe (z. B. Niederschlagsart) / When das Orte-Telegram (rich) auf Deutsch und auf Englisch gebaut wird / Then enthält die Nachricht keinen Hinweis "ohne Wert" bzw. "no value", die fehlenden Zeilen entfallen stillschweigend.
  - Test: Aufbau-Pfad mit Preset ohne `active_metrics`, Ort ohne Niederschlagsart; DE und EN geben je Ort keinen Hinweis aus.

- **AC-2:** Given ein Orts-Vergleich mit gespeicherter Werte-Auswahl, bei der für einen Ort ein ausgewählter Wert fehlt / When das Orte-Telegram (rich) gebaut wird / Then bleibt der Hinweis "ohne Wert: ..." (EN "no value: ...") bestehen und nennt genau die fehlenden Größen, nicht mehr und nicht weniger.
  - Test: Aufbau-Pfad mit gespeichertem `active_metrics`; der Hinweis enthält exakt die fehlenden Namen (Regression #3710 AC-5).

- **AC-3:** Given Randfälle der gespeicherten Auswahl / When die Orte-Telegram-Nachricht gebaut wird / Then gelten eine leere Liste, eine Liste nur mit unauflösbaren Einträgen und die Objektform als gespeichert (Hinweis bleibt), eine Nicht-Liste (z. B. Text) und ein fehlender Wert als nie eingestellt (kein Hinweis), genau wie im Prüfer.
  - Test: parametrisierter Test über `[]`, `["unbekannt"]`, Objektform, `"kaputt"` und `None`; Ergebnis stimmt mit der Entscheidung des Prüfers `_telegram_pruefung_orte.py` überein.

- **AC-4:** Given dieselbe Orts-Vergleich-Konfiguration wie in AC-1 und AC-2 / When die Mail und die SMS (inkl. Premium-SMS) gebaut werden / Then ist deren Inhalt unverändert gegenüber vorher (Mail ohne Hinweis bei nie eingestellt, SMS unberührt).
  - Test: bestehende Tests `tests/tdd/test_3047_runde7_orte_kanaele.py`, `tests/test_selection_conservation_rendered.py`, `tests/tdd/test_2799_s7b1c_orte.py` und `tests/tdd/test_compare_channel_render_neutrality.py` bleiben grün.

- **AC-5:** Given der Fix liegt auf Staging / When die Staging-Abnahme `staging_kanal_pruefen.py --kanal telegram --kontext orte` für `--lang de` und `--lang en` läuft / Then enden beide Läufe mit Exit 0, und der anschließende Gesamtlauf aller Kanäle ist ebenfalls grün.
  - Test: echte Staging-Abnahme gegen `https://staging.gregor20.henemm.com`, Exit-Codes DE, EN und Gesamtlauf je 0.

## Test Plan

- **Kern-Schicht (ohne Netz):** neues Modul `tests/tdd/test_3756_orte_telegram_ohne_wert.py` über den echten Aufbau-Pfad (`compare_briefing_aufbau` mit echtem `resolve_compare_render_options`, Vergleichsergebnis ohne Niederschlagsart an einem Ort), AC-1 bis AC-3; vorher rot (Hinweis steht bei nie eingestellt). Bestandstests aus AC-4 bleiben grün.
- **Live-Schicht:** Staging-Abnahme `python3 .claude/tools/staging_kanal_pruefen.py --kanal telegram --kontext orte --lang de|en` und Gesamtlauf `--kanal alle` (AC-5).

## Definition of Done

- AC-1 bis AC-4 durch Kern-Tests grün, Mutations-Gegenprobe des Adversary gefangen.
- CI 6/6 grün, gemergt, Staging-Abnahme DE+EN Exit 0 und Staging-Verdict geschrieben (deckt auch #3706 ab).
- Prod-Deploy mit Selftest Exit 0; #3756, #3710-Restpunkt und #3706 mit Ergebniskommentar geschlossen.

## Known Limitations

- Testversand Orte-Telegram kann transient mit HTTP 422 oder Zeitüberschreitung scheitern (Telegram-Netz). Eigenes Issue #3769, nicht Teil dieses Fixes. Bei einem solchen Ausfall wird die Abnahme wiederholt, die Prüfregel wird nicht gelockert.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Der Fix stellt die bestehende Regel #3047 B-L4 und ADR-0134 wieder her, es entsteht keine neue Entscheidung. Das Signal liegt bereits im Resolver.

## Changelog

- 2026-12-04: Initial spec created
