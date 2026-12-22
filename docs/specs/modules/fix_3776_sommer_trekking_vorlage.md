---
entity_id: fix_3776_sommer_trekking_vorlage
type: bugfix
created: 2026-12-04
updated: 2026-12-04
status: draft
version: "1.0"
workflow: fix-3776-sommer-trekking-vorlage
tags: [bugfix, profil, vorlage, briefing, issue-3776]
---

# Profil Sommer-Trekking bekommt Alpen-Trekking-Grundauswahl

## Approval

- [ ] Approved

## Purpose

Ein Trip mit dem Profil Sommer-Trekking und ohne eigene Anzeige-Einstellung soll im Briefing die Grundauswahl der Vorlage "Alpen-Trekking" (14 Metriken) bekommen statt still die der Vorlage "Allgemein" (8 Metriken). Die Zuordnung Profil zu Vorlage soll dafür genau einmal existieren und von Briefing-Grundauswahl und Profil-Ampel gemeinsam genutzt werden.

## Source

- **File:** `src/app/metric_catalog.py`
- **Identifier:** `build_default_display_config_for_profile`

Root Cause: Die Funktion schlägt `profile.value` (`summer_trekking`) direkt in `WEATHER_TEMPLATES` nach, der Schlüssel heißt dort aber `alpen-trekking`. Die Ampel (`src/app/ampel.py`, `_PROFIL_ZU_VORLAGE`) übersetzt bereits korrekt, aber nur privat.

Schicht: Python-Core (`src/app/`). Go-API und Frontend sind nicht betroffen (Go kennt nur die Enum-Namen).

Querschnitts-Prüfpunkte:
- **Trip/Ortsvergleich-Teilung:** kein UI-Baustein, kein Compare-Pendant betroffen.
- **Mandantentrennung:** keine Nutzerdaten werden bewegt oder geschrieben, nur die Grundauswahl beim Laden berechnet.
- **Kanäle:** Die Grundauswahl wirkt über den Lader in E-Mail, Telegram, SMS und Premium-SMS gleichermaßen sowie im Reiter Wetter (seit #3718 zeigt dieser die Lader-Grundauswahl).

## Estimated Scope

- **LoC:** ~15 Produktcode, dazu Tests
- **Files:** 3 Produktdateien + 1 Testdatei
- **Effort:** low

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `src/app/profile.py` (`ActivityProfile`) | module | Hält künftig die geteilte Zuordnung `PROFIL_ZU_VORLAGE` und `vorlage_fuer_profil` |
| `src/app/metric_catalog.py` (`WEATHER_TEMPLATES`) | module | Vorlagen mit den Schlüsseln `alpen-trekking`, `wandern`, `wintersport`, `allgemein` u. a. |
| `src/app/ampel.py` (`template_for_profil`) | module | Zweiter Nutzer der Zuordnung, Verhalten bleibt unverändert |
| `src/app/loader.py` | module | Einziger Aufrufer: Trip ohne `display_config` (oder nur `placements`) und ohne `weather_config` |
| `src/services/placements_view_service.py` | module | Reiter Wetter liest die Lader-Grundauswahl (#3718), wirkt automatisch mit |

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/app/profile.py` | MODIFY | Öffentliche Zuordnung `PROFIL_ZU_VORLAGE = {"summer_trekking": "alpen-trekking"}` und `vorlage_fuer_profil(value) -> str` mit Fallback `allgemein` |
| `src/app/metric_catalog.py` | MODIFY | Lookup in `build_default_display_config_for_profile` über `vorlage_fuer_profil` |
| `src/app/ampel.py` | MODIFY | Private `_PROFIL_ZU_VORLAGE` durch Import der geteilten Zuordnung ersetzen |
| `tests/tdd/test_3776_sommer_trekking_vorlage.py` | CREATE | Echte Lader-Aufrufe, kein Mock |

## Implementation Details

`app/profile.py` wird von `metric_catalog` und `ampel` bereits importiert, es entstehen keine Importzyklen. Dort liegt die einzige Zuordnung Profilwert zu Vorlagenschlüssel; alle Profile außer Sommer-Trekking haben gleichnamige Vorlagen. `vorlage_fuer_profil` liefert für unbekannte oder fehlende Werte `allgemein` (fail-soft, kein Absturz). `build_default_display_config_for_profile` nutzt diese Funktion, `ampel` ersetzt seine private Tabelle durch die geteilte, `template_for_profil` verhält sich unverändert.

Bestandsdaten: Prod wurde am 2026-12-04 geprüft, es gibt dort keinen Trip mit Profil `summer_trekking`. Eine Migration ist nicht nötig. Trips mit eigener Anzeige-Einstellung werden nicht angefasst (Bestandsregel: kein Replace, die Grundauswahl greift nur ohne eigene Einstellung).

## Expected Behavior

- **Input:** Trip-Dict mit Profil `summer_trekking`, ohne `display_config` (oder nur `placements`) und ohne `weather_config`, geladen über `src/app/loader.py`.
- **Output:** Aktive Metriken entsprechen genau der Vorlage Alpen-Trekking (14 statt 8).
- **Side effects:** Keine; die Grundauswahl wird nur beim Laden berechnet, nichts wird gespeichert.

## Test Plan

### Automated Tests (TDD RED)

Datei `tests/tdd/test_3776_sommer_trekking_vorlage.py`, echte Lader-Aufrufe, kein Mock:

- [ ] Test 1: GIVEN Trip-Dict mit Profil summer_trekking ohne display_config / WHEN über den Lader geladen / THEN aktive Metriken = Vorlage alpen-trekking (RED vor dem Fix: 8 = allgemein).
- [ ] Test 2: GIVEN dasselbe Trip-Dict mit nur `placements` in display_config / WHEN geladen / THEN ebenfalls Alpen-Trekking-Metriken.
- [ ] Test 3: GIVEN Profile wintersport, wandern, allgemein und fehlendes Profil / WHEN geladen / THEN je eigene Vorlage, fehlend gleich allgemein.
- [ ] Test 4: GIVEN unbekannter Profilwert / WHEN `vorlage_fuer_profil` bzw. Lader / THEN allgemein, kein Absturz.
- [ ] Test 5: GIVEN `ampel.template_for_profil` und `vorlage_fuer_profil` / WHEN für alle Profile verglichen / THEN identische Ergebnisse (eine Quelle).
- [ ] Test 6: GIVEN Trip mit Profil summer_trekking und eigener Anzeige-Einstellung / WHEN geladen / THEN eigene Einstellung unverändert.

## Acceptance Criteria

- **AC-1:** Given ein Trip mit Profil Sommer-Trekking ohne eigene Anzeige-Einstellung (keine display_config oder nur placements, keine weather_config) / When der Trip geladen wird / Then sind genau die Metriken der Vorlage "Alpen-Trekking" aktiv (14 statt der 8 von "Allgemein"), und damit in Mail, Telegram, SMS und im Reiter Wetter wirksam.
  - Test: Trip-Dict mit Profil summer_trekking durch den echten Lader schicken und die aktiven Metriken mit der Vorlage Alpen-Trekking vergleichen.

- **AC-2:** Given Trips mit Profil Wintersport, Wandern oder Allgemein ohne eigene Anzeige-Einstellung, sowie ein Trip ganz ohne Profil / When die Trips geladen werden / Then bekommt jeder die Grundauswahl seiner eigenen Vorlage, und der Trip ohne Profil die Vorlage "Allgemein".
  - Test: Je Profil ein Trip-Dict durch den echten Lader schicken und gegen die Metriken der jeweiligen Vorlage prüfen.

- **AC-3:** Given ein Trip mit unbekanntem Profilwert / When der Trip geladen wird / Then fällt er weiter auf die Vorlage "Allgemein" zurück, ohne Absturz und ohne Fehlermeldung.
  - Test: Trip-Dict mit nicht existierendem Profilwert laden und prüfen, dass das Laden gelingt und die Metriken denen von Allgemein entsprechen.

- **AC-4:** Given die Zuordnung von Profil zu Vorlage / When Briefing-Grundauswahl und Profil-Ampel sie verwenden / Then existiert sie genau einmal (geteilt), und die Profil-Ampel liefert für jedes Profil dieselbe Vorlage wie bisher.
  - Test: Für alle Profile das Ergebnis von `template_for_profil` mit der Briefing-Zuordnung vergleichen und gegen die bisherigen Ampel-Werte prüfen.

- **AC-5:** Given ein Trip mit eigener Anzeige-Einstellung (display_config mit Metriken oder weather_config), egal welches Profil / When der Trip geladen wird / Then bleibt seine Einstellung unverändert erhalten und wird nicht durch die Grundauswahl ersetzt.
  - Test: Trip-Dict mit Profil summer_trekking und eigener Metrikauswahl laden und prüfen, dass genau diese Auswahl erhalten bleibt.

## Definition of Done

- [ ] AC-1 bis AC-5 durch `tests/tdd/test_3776_sommer_trekking_vorlage.py` abgedeckt und grün (vor dem Fix nachweislich rot für AC-1).
- [ ] Bestehende Tests `tests/tdd/test_weather_templates.py`, `tests/tdd/test_ampel_modell_und_aufloesung.py`, `tests/tdd/test_3273_trip_grundauswahl_ohne_metrics.py` bleiben grün.
- [ ] Mutations-Gegenprobe: Zuordnung `summer_trekking → alpen-trekking` entfernt oder Lookup wieder auf `profile.value` macht mindestens einen Test rot.
- [ ] Staging: Ein Trip mit Profil Sommer-Trekking ohne eigene Anzeige-Einstellung zeigt im Reiter Wetter die Alpen-Trekking-Grundauswahl.

## Known Limitations

- Kein Trip auf Prod nutzt aktuell das Profil Sommer-Trekking (geprüft am 2026-12-04), die Änderung ist im Bestand daher nicht sichtbar; sie wirkt für künftige Trips.
- Weitere Vorlagen ohne eigenes Profil (Skitouren, Radtour, Wassersport) bleiben unberührt.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Reine Fehlerkorrektur. Die Produktentscheidung (Sommer-Trekking gleich Vorlage Alpen-Trekking) gilt in der Ampel bereits; es wird nur die doppelte Zuordnung zu einer einzigen zusammengeführt.

## Changelog

- 2026-12-04: Initial spec created (Issue #3776)
