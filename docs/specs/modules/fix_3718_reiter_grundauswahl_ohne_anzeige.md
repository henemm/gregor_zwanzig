---
entity_id: fix_3718_reiter_grundauswahl_ohne_anzeige
type: bugfix
created: 2026-12-04
updated: 2026-12-04
status: draft
version: "1.0"
workflow: fix-3718-reiter-ohne-anzeige
tags: [wetter-tab, grundauswahl, trip, epic-2791]
---

# Reiter Wetter: Grundauswahl für Trips ohne eigene Anzeige-Einstellung (Bug #3718)

## Approval

- [ ] Approved

## Purpose

Für einen Trip, dessen Anzeige-Einstellung fehlt oder nur die Tabelle "Was steht wo" enthält, zeigt der Reiter Wetter bisher den Register-Standard. Mail und Karte nehmen dagegen die Vorlage des Trip-Profils. Der Reiter soll künftig dieselbe Grundauswahl zeigen wie Karte und Mail, und ein Speichern im Reiter darf die Mail-Grundauswahl nicht still verändern.

## Source

- **File:** `src/services/placements_view_service.py` (Server-Feld), `frontend/src/lib/components/shared/wetter-tab/ampelModell.ts` (Auswahl im Reiter)
- **Identifier:** `build_placements_view` / `_antwort` (Feld `grundauswahl`); `auswahlLesen`, `standAusAbo` (route-Zweig)

Schicht-Hinweis: Python-Core (`src/services/`, `api/routers/`) liefert die Wahrheit, SvelteKit-Frontend (`frontend/src/...`) zeigt sie an. Die Go-API reicht die Antwort nur durch (wird geprüft, keine Änderung erwartet). Der Lader `src/app/loader.py` bleibt unverändert und ist die Produktregel.

Querschnitts-Prüfpunkte:
- **Trip/Ortsvergleich-Teilung:** Änderung nur im route-Zweig der geteilten Tabelle in `shared/wetter-tab/`; kein neues Bauteil, der Vergleich hat keinen "nur placements"-Fall und bleibt unberührt.
- **Mandantentrennung:** `user_id` kommt aus dem Auth-Kontext; Test mit zwei Nutzern, ein fremder Trip liefert 404.
- **Kanäle:** E-Mail, Telegram, SMS und Premium-SMS lesen weiter dieselbe Grundauswahl aus dem Lader; betroffen sind nur die Anzeige im Editor und der Speicherweg des Reiters.

## Estimated Scope

- **LoC:** ~150 inklusive Tests
- **Files:** 8 bis 10
- **Effort:** medium

## Scope

**In Scope:** Python-Feld `grundauswahl` an `GET /api/briefings/{id}/placements` (aus dem Lader-Ergebnis, Quelle `display_config`/`weather_config`/`profil`); Frontend route-Zweig von `standAusAbo`/`auswahlLesen` nutzt es bei fehlendem oder nur-`placements`-`display_config`; Erst-Hydration und `neuGeladen` im Reiter; Alarm-Zähler der Hub-Übersicht, falls er über die Auswahl zählt; `api_contract.md`; Ausnahme `BEFUND_B9` entfernen; neue Fixture-Fälle.

**Out of Scope:** Änderung des Laders (Mails bestehender Trips); Vergleich (`context="vergleich"`); Anlege-Kette (`alsVorlage`); Nebenbefund #3776 (summer_trekking).

## Test Plan

- **Python (pytest, ohne Mocks):** `grundauswahl` je Fall über echte Trip-JSONs: `display_config` fehlt (Profil wandern und allgemein), nur `placements`, `weather_config`, `{}`, `metrics: []`, `null`; gleich der Lader-Grundauswahl. Zwei Nutzer: fremder Trip 404 (AC-8).
- **Frontend (`node --test`):** `editor_standard_gleich_ausgabe_3020.test.ts` ohne `BEFUND_B9`, neue Fälle aus `editor_standard.json` (AC-1 bis AC-4); Speicherweg: Öffnen speichert nichts, eine Änderung speichert Grundauswahl ± diese Größe, `placements` gleich (AC-5, AC-6); Fehlschlag der Server-Antwort liefert keinen Register-Standard (AC-7).
- **Staging:** Trip ohne Anzeige-Einstellung mit Profil wandern im Reiter öffnen, Auswahl gleich Karte und Mail.

## Definition of Done

- Alle AC-1 bis AC-8 durch Tests belegt, die vor dem Fix rot waren (wo fachlich möglich).
- Ausnahme `BEFUND_B9` entfernt, Test grün.
- Lader unverändert; Vergleich und Anlege-Kette unverändert (bestehende Tests grün).
- `docs/reference/api_contract.md` beschreibt das Feld `grundauswahl`.
- Staging-Abnahme bestanden, Prod-Selftest Exit 0.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `src/app/loader.py` (Zeilen 627-656, `_nur_placements`, `_migrate_weather_config`) | module | Produktregel der Grundauswahl, unverändert, Hilfen werden wiederverwendet |
| `src/app/metric_catalog.py` (`WEATHER_TEMPLATES`, `build_default_display_config_for_profile`) | module | Profil-Vorlagen als Quelle "profil" |
| `src/services/placements_view_service.py` | module | Antwort von `GET /api/briefings/{id}/placements`, erhält Feld `grundauswahl` |
| `api/routers/placements.py` | module | reicht das Feld durch |
| Go-API (Proxy) | module | muss die Antwort unverändert durchreichen (prüfen) |
| `wetterZustand.ts` (`standAusAbo`) | module | Erst-Hydration des Reiters |
| `ampelModell.ts` (`auswahlLesen`, `AuswahlQuellen`) | module | Tabelle statt Weiche, Ratsche `context_herkunft_zweige_eingefroren` |
| `frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte`, `wetterTabLaden.ts` | module | Erst-Hydration und `neuGeladen` |
| `wetterTabSpeicherung.ts` (`tripNutzlast`), `ampelSchreiben.ts` | module | Speicherweg, Read-Modify-Write |
| `frontend/src/lib/components/shared/hub-uebersicht/hubUebersichtModell.ts` (Zeile 151) | module | Alarm-Zähler, prüfen und ggf. gleiche Quelle |
| `docs/reference/api_contract.md` | doc | neues Antwortfeld dokumentieren |

## Implementation Details

Produktregel (Lader, unverändert): fehlt `display_config` oder enthält sie nur `placements`, gilt zuerst die Migration aus `weather_config`, sonst `WEATHER_TEMPLATES[aggregation.profile]` (Rückfall `allgemein`). Ist `display_config` `{}`, `metrics: []` oder `null`, gilt der Register-Standard.

Entscheidung (Variante A2): Der Server liefert die vom Lader aufgelöste Grundauswahl als Feld `grundauswahl` an der Antwort `GET /api/briefings/{id}/placements`, in der Form `{quelle: "display_config" | "weather_config" | "profil", metrics: [ids in Lader-Folge]}`. Die Fallunterscheidung wird nicht neu geschrieben, sondern über die Lader-Hilfen bezogen.

Frontend: Im route-Zweig nimmt `auswahlLesen` diese Grundauswahl, wenn das Trip-Objekt keine eigene `metrics`-Liste trägt und `display_config` fehlt oder nur `placements` enthält. `standAusAbo` unterscheidet dazu "Schlüssel fehlt" von `{}`. Erst-Hydration und `neuGeladen` in `frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte` laden die Grundauswahl mit. Scheitert die Server-Antwort, zeigt der Reiter Ladezustand oder Fehler und fällt nicht still auf den Register-Standard zurück. Die Anlege-Kette (`alsVorlage`) und der Vergleich bleiben unberührt. Der Alarm-Zähler wird geprüft und bei Zählung über die Auswahl auf dieselbe Quelle gezogen.

Datenregel: Öffnen des Reiters speichert nichts. Eine Änderung speichert die Grundauswahl plus oder minus genau diese eine Größe, vorhandene `placements` bleiben erhalten (Read-Modify-Write, kein Replace).

Tests: Die Ausnahme `BEFUND_B9` in `editor_standard_gleich_ausgabe_3020.test.ts` entfällt. Neue Fälle in `tests/fixtures/einstellung_gleich_mail/editor_standard.json` (fehlt, nur placements, weather_config, Profil ungleich allgemein, `{}`/`metrics: []`/`null`), Python-Seite `tests/tdd/test_einstellung_gleich_mail_editor_standard.py`. Keine Mock-Tests; Frontend-Tests laufen mit `node --test`.

## Expected Behavior

- **Input:** Trip ohne `display_config`, mit nur `placements`, oder mit `weather_config`, geöffnet im Reiter Wetter.
- **Output:** Reiter zeigt dieselben Metriken in derselben Folge wie Karte und Mail. Antwortfeld `grundauswahl` mit `quelle` und `metrics`.
- **Side effects:** Keine beim Öffnen. Beim Ändern wird die Grundauswahl mit genau einer Änderung gespeichert, `placements` bleiben.

## Acceptance Criteria

- **AC-1:** Given ein Trip ohne eigene Anzeige-Einstellung mit Profil "wandern" / When der Nutzer den Reiter Wetter öffnet / Then zeigt der Reiter genau die Metriken der Profil-Vorlage in derselben Folge wie Karte und Mail
  - Test: Fixture-Fall "display_config fehlt" mit Profil wandern, Reiter-Auswahl gleich Mail-Auswahl, ohne Ausnahme BEFUND_B9

- **AC-2:** Given ein Trip, dessen Anzeige-Einstellung nur aus der Tabelle "Was steht wo" besteht / When der Nutzer den Reiter Wetter öffnet / Then entspricht die Auswahl der Profil-Vorlage und nicht dem Register-Standard
  - Test: Fixture-Fall "nur placements" über Weg Tabelle, Reiter gleich Karte gleich Mail

- **AC-3:** Given ein Trip mit alter Wetter-Konfiguration (weather_config) und ohne Anzeige-Einstellung / When der Nutzer den Reiter öffnet / Then zeigt der Reiter die aus der alten Konfiguration übernommene Auswahl wie die Mail
  - Test: Fixture-Fall weather_config, Feld grundauswahl mit quelle "weather_config", Reiter gleich Mail

- **AC-4:** Given ein Trip mit leerer Anzeige-Einstellung (`{}`, `metrics: []` oder `null`) / When der Nutzer den Reiter öffnet / Then zeigt der Reiter weiterhin den Register-Standard wie die Mail
  - Test: Fixture-Fälle `{}`, leere Liste und null, Reiter gleich Mail, Quelle "display_config"

- **AC-5:** Given ein Trip ohne eigene Anzeige-Einstellung / When der Nutzer den Reiter nur öffnet, ohne etwas zu ändern / Then wird am Trip nichts gespeichert
  - Test: Trip öffnen, gespeicherter Trip danach byteweise unverändert

- **AC-6:** Given ein Trip ohne Anzeige-Einstellung, aber mit Tabelle "Was steht wo" / When der Nutzer im Reiter genau eine Metrik hinzufügt oder entfernt / Then enthält die gespeicherte Auswahl die Profil-Grundauswahl plus oder minus genau diese Metrik und die Tabelle bleibt unverändert
  - Test: eine Größe ändern, gespeicherte metrics gleich Profil-Grundauswahl plus/minus diese Größe, placements gleich vorher

- **AC-7:** Given die Antwort der Server-Grundauswahl scheitert / When der Reiter Wetter geladen wird / Then zeigt er Ladezustand oder Fehler und nicht den Register-Standard
  - Test: Server-Antwort schlägt fehl, im Reiter erscheint kein Register-Standard als Auswahl

- **AC-8:** Given zwei verschiedene angemeldete Nutzer / When Nutzer B die Grundauswahl des Trips von Nutzer A abruft / Then erhält B den Status 404 und keine Daten von A, A erhält seine eigene Grundauswahl
  - Test: Abruf der placements-Antwort mit zwei Nutzern über echte Auth-Kontexte

## Known Limitations

- Nebenbefund #3776: `ActivityProfile.SUMMER_TREKKING` ("summer_trekking") hat in `WEATHER_TEMPLATES` den Schlüssel "alpen-trekking", der Lader fällt dort still auf `allgemein`. Nicht Teil dieser Spec; der Reiter bleibt dank A2 trotzdem gleich zur Mail.
- Keine Änderung des Laders (Mails bestehender Trips ändern sich nicht).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Die Produktregel (Lader) ist durch #3122 und #3273 entschieden. Die Änderung führt keine zweite Tabelle ein (ADR-0127 bleibt gewahrt), sondern reicht die Lader-Entscheidung als Feld durch.

## Changelog

- 2026-12-04: Initial spec created
