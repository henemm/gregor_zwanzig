# Kontext: fix-3776-sommer-trekking-vorlage (Issue #3776)

## Request Summary

Ein Trip mit Aktivitätsprofil Sommer-Trekking (`ActivityProfile.SUMMER_TREKKING`, Wert
`"summer_trekking"`) und ohne eigene Anzeige-Einstellung bekommt im Briefing still die
Grundauswahl der Vorlage `allgemein` (8 Metriken) statt `alpen-trekking` (14 Metriken).
Ursache: `build_default_display_config_for_profile` schlägt `profile.value` direkt in
`WEATHER_TEMPLATES` nach; der Schlüssel heißt dort aber `"alpen-trekking"`. Die Ampel-Seite
übersetzt dagegen über `_PROFIL_ZU_VORLAGE` in `src/app/ampel.py:36`.

## Related Files

| Datei | Rolle |
|---|---|
| `src/app/metric_catalog.py:1716` | `build_default_display_config_for_profile` – Fehlerstelle (`WEATHER_TEMPLATES.get(profile.value, …allgemein)`) |
| `src/app/metric_catalog.py:1638` | `WEATHER_TEMPLATES` (Schlüssel `alpen-trekking`, `wandern`, `skitouren`, `wintersport`, `radtour`, `wassersport`, `allgemein`) |
| `src/app/ampel.py:36,156` | `_PROFIL_ZU_VORLAGE = {"summer_trekking": "alpen-trekking"}`, `template_for_profil` – bestehende korrekte Übersetzung |
| `src/app/ampel.py:201` | `_VORLAGE_ZU_PROFIL` – Rückrichtung |
| `src/app/loader.py:645-654` | einziger Aufrufer: Trip ohne `display_config` (oder nur `placements`) und ohne `weather_config` |
| `src/services/placements_view_service.py:463` | #3718: Reiter Wetter liest die Grundauswahl des Laders → Fix wirkt automatisch auch im Reiter |
| `src/app/profile.py:26` | Enum `ActivityProfile` (WINTERSPORT, WANDERN, SUMMER_TREKKING, ALLGEMEIN) |
| `tests/tdd/test_weather_templates.py:160ff` | bestehende Tests für die Funktion (nur `wandern`) |

## Existing Patterns

- Profil→Vorlage-Übersetzung existiert bereits genau einmal (`ampel._PROFIL_ZU_VORLAGE`).
  Best Practice: dieselbe Zuordnung wiederverwenden statt eine zweite Tabelle anzulegen
  (eine Quelle, kein Drift). Import-Richtung beachten: `metric_catalog` darf `ampel` nicht
  zyklisch importieren → Zuordnung in `metric_catalog` (bzw. neutralem Ort) definieren und
  in `ampel` wiederverwenden, oder lokaler Import in der Funktion.

## Dependencies / Dependents

- Wirkung: Briefing-Mail (Trip), Telegram/SMS-Grundauswahl, Reiter Wetter (via #3718),
  Karte – alle über den Lader.
- Kein Go-/Frontend-Code betroffen (Go kennt nur Enum-Namen, `compare_preset.go:104`).

## Existing Specs

- `docs/specs/modules/weather_templates.md` (build_default_display_config_for_profile liest WEATHER_TEMPLATES)
- `docs/specs/modules/feat_2792_s1_profil_ampel.md` (Profil→Vorlage der Ampel)

## Risks

- **Bestandsdaten:** Prod (`/var/lib/gregor`, 2026-12-04) geprüft: **kein** Trip mit
  Profil `summer_trekking` → keine Nutzer-sichtbare Mailänderung im Bestand, keine Migration
  nötig. Künftige Trips mit dem Profil bekommen die richtige Grundauswahl.
- Unbekannte/fehlende Profile müssen weiter auf `allgemein` fallen (fail-soft).
- Mutationsprobe: Test muss genau den Lader-Pfad (Trip-Dict ohne display_config, Profil
  summer_trekking) prüfen, nicht nur die Hilfsfunktion.

## Analysis

**Type:** Bug (nachgestellt 2026-12-04: `build_default_display_config_for_profile` liefert für
`summer_trekking` 8 aktive Metriken = `allgemein`; erwartet 14 = `alpen-trekking`.
wintersport 11 / wandern 10 / allgemein 8 sind korrekt.)

**Root Cause:** `src/app/metric_catalog.py:1723` `WEATHER_TEMPLATES.get(profile.value, …["allgemein"])`
– Enum-Wert `summer_trekking` ≠ Vorlagen-Schlüssel `alpen-trekking`. Die korrekte Übersetzung
existiert nur privat in `src/app/ampel.py:36` (`_PROFIL_ZU_VORLAGE`).

### Affected Files

| Datei | Change | Inhalt |
|---|---|---|
| `src/app/profile.py` | MODIFY | öffentliche Zuordnung `PROFIL_ZU_VORLAGE = {"summer_trekking": "alpen-trekking"}` + Hilfsfunktion `vorlage_fuer_profil(value) -> str` (eine Quelle) |
| `src/app/metric_catalog.py` | MODIFY | Lookup über die geteilte Zuordnung |
| `src/app/ampel.py` | MODIFY | `_PROFIL_ZU_VORLAGE` durch Import der geteilten Zuordnung ersetzen (kein Drift) |
| `tests/tdd/test_3776_sommer_trekking_vorlage.py` | CREATE | Lader-Pfad (Trip-Dict ohne display_config, Profil summer_trekking) → Alpen-Trekking-Metriken; alle Profile; unbekannt → allgemein |

**Scope/Risk:** 3 Produktdateien, ~15 LoC. Risiko niedrig: kein Bestandstrip auf Prod mit
diesem Profil (geprüft), Go/Frontend unberührt, Reiter Wetter folgt über #3718 automatisch.

**Technical Approach:** Zuordnung nach `app/profile.py` (von beiden Modulen bereits
importiert, keine Zyklen); `metric_catalog` und `ampel` nutzen sie. Fallback `allgemein`
für unbekannte Werte bleibt.

**Nachtrag Phase 5 (RED) – mitzuziehende Stellen:**
- `.claude/hooks/_soll_aus_konfiguration.py:462-495` `_PROFIL_GRUNDAUSWAHL` (Validator-Soll, von Hand
  aus WEATHER_TEMPLATES, Stand #3273) bildet den Fehler ab: `summer_trekking` → `allgemein`.
  Muss eigenen Eintrag mit der Alpen-Trekking-Liste bekommen, sonst Fehlalarme des Validators.
  Zeile 917 `_PROFIL_VORLAGE` ist bereits richtig.
- `tests/tdd/test_3273_trip_grundauswahl_ohne_metrics.py:35` erwartet `"summer_trekking": ALLGEMEIN`
  → auf Alpen-Trekking-Liste (Register-Folge) ändern.
- `tests/tdd/test_loader_display_config_default.py` auf summer_trekking-Erwartungen prüfen.

**Open Questions:** keine (Produktsoll ist eindeutig: Ampel-Seite übersetzt bereits so; keine Bestandsdaten betroffen, daher keine Migration).
