# Context: feat-3260-s3b2-pille-abo-ampel

Issue #3260, Schritt 3, Scheibe B2 (Kern): Die Etappen-Pille bewertet aus der Abo-Ampel des Trips (E5, T5) und liefert vier Stufen `green|yellow|orange|red`. Vorgänger S3b-1 (App kennt Orange „Kritisch"/„Critical") ist live (PR #3695).

Grundlage: `docs/context/feat-3260-s3b-etappen-pille.md` (Datei:Zeile-Landkarte, Risiken, offene Fragen, Zuschnitt S3b-1/S3b-2). Hier nur Stand-Abgleich (main e9e26b3b3) und Neues.

## Request Summary

- ACs aus #3260: AC-3.1 (Allgemein, Böen 46 → „Kritisch" orange, gleiche Farbe wie Böen-Zelle im Briefing), AC-3.2 (Orange-Grenze Böen auf 50 → „Achten"), AC-3.3 (vier Wörter, Kern liefert alle vier Werte), AC-3.6 (zwei Nutzer, eigene Ampel).
- T5: schlechteste Farbe, die das Briefing für die Etappe zeigt, aus `resolve_ampel`; `risk_thresholds`/`exposition_risk_thresholds` verlieren Wirkung auf die Pille.
- Pflicht-Nachtrag P1/P2: Bewertung über `src/output/metric_format.py`, keine neue Metrikliste, Ratsche darf nicht wachsen.

## Related Files (Ist, verifiziert)

| Datei | Rolle |
|---|---|
| `src/services/stage_weather.py:95-142` | `_compute_one_stage`: RiskEngine + Exposition + `has_any_risk` → g/y/r |
| `src/app/ampel.py:228` `resolve_ampel(subscription)`; `:237` `ampel_mit_bezug`; `:271` `bezug_fuer` (nimmt auch Stage); `:339` `AMPEL_LESER`; `:378` `faerbt_an` | Ampel-Auflösung, Trip direkt übergebbar (`Trip.display_config`) |
| `src/output/metric_format.py:150` `severity_for`; `:243` `escalate_pair_watch`; `:369` `_stufe`; `:462` `darstellung` | Wert+Ampel → Stufe |
| `src/output/renderers/email/html.py:207-265` `_row_risk` | Stunden-Risikopunkt des Briefings, aus der Ampel (Böen, Wind+Richtung, Regen, Regen-W., Sicht, Gewitter, Paar-Eskalation gelb→orange); Ratsche-Fund `ID_SAMMLUNG` html.py:250 |
| `src/output/renderers/trip_report.py:195` | Briefing: `ampel_mit_bezug(resolve_ampel(dc), bezug_fuer(stage_stats))` |
| `src/output/renderers/trip_report.py:745-789` `_dp_to_row`; `day_window.py:96-140` `segment_window_points` | Stundenzeilen + Fenster des Briefings, nur gewählte Metriken |
| `api/routers/internal.py:82-125` | Endpoint `/api/_internal/trips/{id}/stages-weather` |
| `internal/handler/proxy.go:224-258` | Go-Proxy 1:1, keine Änderung nötig |
| `frontend/src/lib/utils/stageRisk.ts` | kennt `orange` seit S3b-1 |

## Existing Patterns

- Briefing färbt ausschließlich nach Ampel; RiskEngine wirkt nicht auf Mail-Farben (`exposed_sections` in `email/` ungelesen).
- Kein vorhandener Helfer „schlechteste Farbe über alle Stunden einer Etappe"; nächstliegend `_row_risk` (je Stunde) und `_pille_ampelton` (`email/helpers.py:1758`, je Metrik/Tag).

## Dependencies / Dependents

- RiskEngine bleibt für SMS-`WE`-Token (`sms_trip.py:696, 794-807`) → `risk_engine.py`, Katalog-`risk_thresholds` nicht entfernen (Schritt 6).
- `trip_report.py:904-918` `_determine_risk` ohne Aufrufer (tot, nicht anfassen; Schritt 6).
- Frontend-Nebenbefunde (`riskTone` cockpitHelpers, `StagePill`, `StageDetailRow`): nicht gemountet/ungenutzt → außerhalb.

## Existing Specs

- `docs/specs/modules/stage_weather_python_endpoint.md` (Schritte 6/9, Vertrag g/y/r Z. 81, AC-2/3/4 Z. 92-99) → teilweise überholt.
- `docs/specs/modules/fix_1474b_gewitterschwelle_cockpit.md` (`has_any_risk`) → überholt.
- `docs/specs/_archive/modules/fix_1223_cockpit_stage_risk_colors.md` (drei Wörter) → schon in S3b-1 markiert.
- `docs/reference/api_contract.md:5153-5190` DTO nur g/y/r.
- ADR-0106 Nr. 3 (alle Leser eine Ampel) → Nachtrag „Etappen-Pille als Leser"; ADR-0127 nennt Pille als Verbraucher von `metric_format`.

## Tests, die Altes festschreiben (umschreiben)

- `tests/tdd/test_stage_weather_parity.py`: `in (g,y,r)` (134, 275, 344); AC-3 Wind 70 → yellow (187, unter Allgemein `>=` rot 70 → red); AC-4 Exposition (223-232, entfällt).
- `tests/tdd/test_stage_weather_endpoint.py`: `in (g,y,r)` (149, 177).
- `tests/tdd/test_cockpit_color_distinguishes_low_from_none.py`: Gewitter MED → yellow (167); unter Allgemein „mittel" = orange.
- `test_wind_exposition.py`, `test_configurable_thresholds.py`, `test_cape_ampel_thresholds.py`: keine Pillen-Aussage → bleiben (SMS-`WE` nutzt RiskEngine weiter).

## Risks (neu gegenüber Basis-Kontext)

1. **Abgewählte Metrik als 0.0 in `_row_risk`** (`html.py:237-258`, `_safe_float(None)` → 0.0, außer Sicht): bei Untergrenzen (z. B. Vorlage Wassersport Wind lower N/4/8, `ampel_templates.py:141`) färbt eine nicht gezeigte Windspalte orange; Temperatur 0.0 kann Paar-Eskalation auslösen. Wird die Funktion für die Pille geteilt, erbt die Pille den Fehler → beim Herauslösen `None` als „nicht bewerten" behandeln (Mail-Zeilenpunkt dadurch mitkorrigiert; Modus-Matrix/Validator prüfen).
2. Wind exakt 70 unter Allgemein: heute „Achten", neu „Risiko" (bewusste Verhaltensänderung, Briefing zeigt rot).
3. Exposition-Eskalation fällt für die Pille weg (Briefing bewertet sie nicht); SMS-`WE` unverändert.
4. Datenbasis-Abweichung stage_weather (`enrich_ensemble=False`, eigener Cache) vs. Briefing-Pfad; Gewitter-Anreicherung prüfen.
5. Offene Produktfrage Lesart T5 (A Stunden-Risikopunkt / B jede getönte Zelle) → vor der Spec per `AskUserQuestion`.

## Analysis

**Type:** Feature (Schritt 3, Scheibe B2; E5, T5; AC-3.1, 3.2, 3.3 Kernteil, 3.6)

**PO-Entscheid 2026-12-03 (Lesart T5, im Issue vermerkt):** Pille = schlechteste Farbe des **Stunden-Risikopunkts** des Briefings (Wind inkl. Richtung, Böen, Niederschlag, Regen-W., Sicht, Gewitter, Paar-Eskalation), nicht jeder getönten Zelle. Allgemein: Böen 46 → Kritisch; 85 % Bewölkung → OK.

### Technical Approach (Variante V2, Tech-Lead-Entscheid)

| Variante | Idee | Produkt-LoC | Kopplung | Ratsche |
|---|---|---|---|---|
| V1 | Briefing-Zeilenbau (`TripReportFormatter._dp_to_row`, dc-Kaskade) aus stage_weather aufrufen | ~+110 inkl. Herauslösen | hoch (services→renderers, private Methoden) | neutral |
| **V2** | Bewertung `zeilen_stufe` nach `metric_format`; stage_weather baut minimale Zeilen aus `output/renderers/day_window.segment_window_points` | ~190 bewegt, netto ≈ +20 | niedrig | sinkt (html.py −3…−5) |
| V3 | V2 + geteilter Zeilenbau auch für `_dp_to_row` | ~+300 | mittel | sinkt stärker, sprengt 250 LoC |

1. `src/output/metric_format.py` (in Ratsche erlaubt): neu `zeilen_stufe(row, ampel) -> green|yellow|orange|red` (Logik aus `html._row_risk`, Gewitter aus `_thunder_risk_level` inkl. Legacy-Zahlenpfad >20 rot/>0 orange, `mit_windrichtung` aus `email/helpers.py:733` hierher verschoben, Helper re-exportiert). Metrik→Zeilenschlüssel über `get_metric(mid).col_key`. **`None` = nicht bewertet** (behebt 0.0-Fehler bei abgewählter Metrik/Datenloch). Pillen-Metrikmenge nur hier.
2. `html._row_risk` → dünner Adapter `{green:ok, yellow:yellow, orange:watch, red:risk}[zeilen_stufe(r, ampel)]`; `_thunder_risk_level`, `_AMPEL_BAND_RISK`, `severities`-Dict raus. Bestehende `_row_risk`-Tests (~16 Dateien) laufen weiter.
3. `stage_weather._compute_one_stage`: RiskEngine, Exposition, `has_any_risk`, `_LEVEL_ORDER`, `_RISK_TO_COLOR`, `_DEFAULT_MIN_ELEVATION_M` raus. Neu `_stage_stufe`: `ampel_mit_bezug(resolve_ampel(trip), bezug_fuer(stage))`; Auswahl = `resolve_trip_view(rc, dc, "morning").email` enabled (Tech-Lead: Morgen-Briefing ist das Briefing des Etappentags; ist es aus, das erste eingeschaltete); Fenster `resolve_configured_window` + `display_tz`; je Segment Originalliste an `segment_window_points` (idx-Semantik!), Zeile `{col_key: getattr(dp, dp_field)}` + Seitenkanal `zeilen_wert_kmh(ampel, dp, segment_peilung_deg(seg))`; Maximum, ohne Zeilen „green"; fehlende Wetterbasis weiter `None`.
4. Gewitter: `dp.thunder_level` kommt aus `_enrich_thunder`, nicht an `enrich_ensemble` gekoppelt → verfügbar.
5. Ratsche: Scan neu erzeugen, `ein_katalog_ausnahmen.json` + `HOECHSTSTAND` senken.
6. Doku: ADR-0106-Nachtrag (Pille als Leser), `api_contract.md` (`orange`), `stage_weather_python_endpoint.md` AC-2/3/4 + `fix_1474b` als überholt, `risk_thresholds` wirkt nur noch auf SMS-`WE`.

### Affected Files

| Datei | Change |
|---|---|
| `src/output/metric_format.py` | MODIFY +~65 |
| `src/output/renderers/email/html.py` | MODIFY −~70/+~8 |
| `src/output/renderers/email/helpers.py` | MODIFY (Verschiebung `mit_windrichtung`) |
| `src/services/stage_weather.py` | MODIFY −~45/+~45 |
| `tests/unit/ein_katalog_ausnahmen.json`, Ratschen-Test | MODIFY (senken) |
| Tests: `test_stage_weather_parity.py`, `test_stage_weather_endpoint.py`, `test_cockpit_color_distinguishes_low_from_none.py` | MODIFY (umschreiben) |
| Tests neu: `test_feat_3260_s3b2_*` (zeilen_stufe, Pille = max Briefing-Zeilenpunkt über echten Briefing-Pfad, AC-3.1/3.2/3.6 zwei Nutzer) | CREATE |
| Doku: ADR-0106, `api_contract.md`, zwei Specs | MODIFY |

**Scope/Risk:** ~190 LoC Produkt bewegt (≤250), ~240 LoC Tests; Risiko mittel (geteilte Funktion ändert Mail-Zeilenpunkt bei fehlenden Werten – nur Korrektur des 0.0-Fehlers; Wind exakt 70 unter Allgemein gelb→rot gewollt; Exposition wirkt nicht mehr auf die Pille).

### Open Questions
Keine Produktfrage offen. Randnotizen für die Spec: Briefing bewertet Windrichtung auch bei abgewählter Spalte → Pille spiegelt das (Parität); Verwechslungsgefahr `app/day_window.segment_window_points` (falsch) vs. `output/renderers/day_window.segment_window_points` (richtig).
