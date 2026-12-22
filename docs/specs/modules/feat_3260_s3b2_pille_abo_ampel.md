---
entity_id: feat_3260_s3b2_pille_abo_ampel
type: feature
created: 2026-12-03
updated: 2026-12-03
status: approved
supersedes: [stage_weather_python_endpoint (Schritte 6 und 9, Vertrag g/y/r, AC-2 bis AC-4), fix_1474b_gewitterschwelle_cockpit (has_any_risk), configurable_thresholds (risk_thresholds als Bewertungsquelle der Pille), wind_exposition (exposition_risk_thresholds als Bewertungsquelle der Pille)]
version: "1.0"
workflow: feat-3260-s3b2-pille-abo-ampel
tags: [etappen-pille, ampel, metric-format, stage-weather, issue-3260]
---

# Etappen-Pille bewertet aus der Abo-Ampel, vier Stufen (Issue #3260, Schritt 3, Scheibe B2)

## Approval

- [x] Approved

PO-Freigabe 2026-11-21, Issue #3260 (Entscheid E5, Festlegung T5, AC-3.1, AC-3.2, AC-3.3, AC-3.6, Pflicht-Nachtrag P1 bis P3).
PO-Entscheid 2026-12-03 Lesart T5 (Stunden-Risikopunkt): Die Pille ist die schlechteste Farbe des Stunden-Risikopunkts des Briefings, nicht jeder getönten Zelle. Auftrag autark, keine erneute Freigabe-Frage.

## Purpose

Die Etappen-Pille der App bewertet heute mit der RiskEngine, festen Schwellen und Exposition und kennt nur grün, gelb und rot. Das Briefing färbt dagegen nach der Abo-Ampel des Trips und kennt vier Farben. Diese Scheibe lässt die Pille aus derselben Ampel bewerten, mit derselben Bewertungsfunktion wie der Stunden-Risikopunkt des Briefings, und liefert vier Stufen `green|yellow|orange|red`. Damit zeigt die Pille nie eine Farbe, die das Briefing der Etappe nicht zeigt.

## Source

- **File:** `src/services/stage_weather.py`
- **Identifier:** `_compute_one_stage`, neu `_stage_stufe`
- **Weitere Stellen:** `src/output/metric_format.py` (neu `zeilen_stufe`, `mit_windrichtung`, `zeilen_wert_kmh`), `src/output/renderers/email/html.py` (`_row_risk` wird dünner Adapter), `src/output/renderers/email/helpers.py` (Re-Export `mit_windrichtung`)

Schicht: Python-Core (`src/services/`, `src/output/`). Kein Frontend, keine Go-API, kein Go-Proxy. Das Frontend kennt `orange` seit S3b-1 (PR #3695), der Go-Proxy reicht 1:1 durch.

## Estimated Scope

- **LoC:** Produkt ca. 190 bewegt, netto ca. +20 (Grenze 250); Tests ca. 240
- **Files:** 4 Produktdateien (Grenze 5), dazu Ratschen-Ausnahmeliste, Tests, Doku
- **Effort:** medium

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/output/metric_format.py` | MODIFY | Neu `zeilen_stufe(row, ampel) -> green\|yellow\|orange\|red` (Logik aus `html._row_risk`: Böen, Wind inkl. Richtung, Regen, Regen-Wahrscheinlichkeit, Sicht, Gewitter inkl. Legacy-Zahlenpfad, Paar-Eskalation gelb nach orange). Metrik zu Zeilenschlüssel über `get_metric(mid).col_key`. `None` heißt „nicht bewertet“. `mit_windrichtung` hierher verschoben, `zeilen_wert_kmh` als Seitenkanal-Helfer. Die Pillen-Metrikmenge steht nur hier. |
| `src/output/renderers/email/html.py` | MODIFY | `_row_risk` wird dünner Adapter `{green: ok, yellow: yellow, orange: watch, red: risk}[zeilen_stufe(r, ampel)]`; `_thunder_risk_level`, `_AMPEL_BAND_RISK` und das lokale `severities`-Dict entfallen. |
| `src/output/renderers/email/helpers.py` | MODIFY | `mit_windrichtung` re-exportiert aus `metric_format` (bestehende Importe bleiben gültig). |
| `src/services/stage_weather.py` | MODIFY | RiskEngine, Exposition, `has_any_risk`, `_LEVEL_ORDER`, `_RISK_TO_COLOR`, `_DEFAULT_MIN_ELEVATION_M` entfallen. Neu `_stage_stufe` (siehe Implementation Details). |
| `tests/unit/ein_katalog_ausnahmen.json`, `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` | MODIFY | Scan neu erzeugen; Ausnahmeliste und `HOECHSTSTAND` senken (html.py-Funde entfallen), nie erhöhen. |
| `tests/tdd/test_stage_weather_parity.py` | MODIFY | Umschreiben: vier Stufen statt `in (g,y,r)` (Z. 134, 275, 344); AC-3 Wind 70 unter Allgemein erwartet red (Z. 187); AC-4 Exposition entfällt (Z. 223 bis 232). |
| `tests/tdd/test_stage_weather_endpoint.py` | MODIFY | Umschreiben: Vierer-Menge statt `in (g,y,r)` (Z. 149, 177). |
| `tests/tdd/test_cockpit_color_distinguishes_low_from_none.py` | MODIFY | Umschreiben: Gewitter „mittel“ unter Allgemein = orange statt yellow (Z. 167). |
| `tests/tdd/test_feat_3260_s3b2_pille_abo_ampel.py` | CREATE | Neue Tests mit echten Objekten, ohne RiskEngine-Pfad, zwei Nutzer. |
| `docs/adr/0106-*.md`, `docs/reference/api_contract.md`, `docs/specs/modules/stage_weather_python_endpoint.md`, `docs/specs/modules/fix_1474b_gewitterschwelle_cockpit.md` | MODIFY | Doku, siehe „Überholt“. |

Kanäle: Die Scheibe ändert die App-Pille und den Mail-Stundenpunkt (nur Korrektur des 0.0-Fehlers). Telegram, SMS (inkl. `WE`-Token) und Premium-SMS bleiben inhaltlich unverändert.

Nicht betroffen: `risk_engine.py` und Katalog-`risk_thresholds` (SMS-`WE`, Entfernung gehört zu Schritt 6), `_determine_risk` in `trip_report.py` (ohne Aufrufer, Schritt 6), Frontend-Nebenbefunde (`riskTone`, `StagePill`, `StageDetailRow`), Go-Proxy.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `src/app/ampel.py` (`resolve_ampel`, `ampel_mit_bezug`, `bezug_fuer`) | Modul | Abo-Ampel des Trips, Bezug (Ortshöhe) je Etappe |
| `src/output/metric_format.py` (`severity_for`, `escalate_pair_watch`, `get_metric`) | Modul | eine Bewertung Wert plus Ampel zu Stufe |
| `src/output/renderers/day_window.py` (`segment_window_points`) | Modul | Fenster und Stundenpunkte des Briefings. Nicht `app/day_window` (gleicher Name, falsche Semantik). |
| `resolve_trip_view`, `resolve_configured_window`, `display_tz` | Funktionen | Auswahl des Briefings und Fenster wie im Briefing |
| `src/output/renderers/trip_report.py:195` | Referenz | Briefing-Pfad `ampel_mit_bezug(resolve_ampel(dc), bezug_fuer(stage_stats))`, gegen den die Parität geprüft wird |
| ADR-0127 (Ein Katalog, eine Verarbeitung), ADR-0106 (Profil-Ampel) | ADR | keine zweite Metrikliste; Wörter beschreiben, Farbe bewertet |
| S3b-1 (`feat_3260_s3b1_etappen_pille_vier_stufen`) | Spec | Frontend zeigt `orange` bereits als „Kritisch“ |

## Implementation Details

Variante V2 (Tech-Lead-Entscheid der Analyse): Die Bewertung wandert nach `metric_format`, stage_weather baut nur minimale Zeilen. Kein Aufruf privater Briefing-Methoden aus dem Service.

1. **`zeilen_stufe(row, ampel)`** in `src/output/metric_format.py`: Ergebnis ist die schlechteste Stufe der bewerteten Metriken einer Stundenzeile, inklusive Paar-Eskalation und Gewitter (`thunder_level` oder Legacy-Zahl: größer 20 rot, größer 0 orange). Ein Wert `None` wird nicht bewertet (kein Rückfall auf 0.0). Das behebt den Fehler, dass eine abgewählte Metrik oder ein Datenloch als 0.0 zählt und bei Untergrenzen (z. B. Vorlage Wassersport, Wind unter N/4/8) färbt.
2. **`html._row_risk`** bleibt als Name und Signatur bestehen (rund 16 Testdateien), ist aber nur noch Zuordnung der vier Stufen auf `ok|yellow|watch|risk`.
3. **`stage_weather._stage_stufe(trip, stage, ...)`**:
   - Ampel: `ampel_mit_bezug(resolve_ampel(trip), bezug_fuer(stage))`.
   - Auswahl des Briefings: `resolve_trip_view(rc, dc, "morning").email`, sofern aktiviert; ist das Morgen-Briefing aus, das erste eingeschaltete E-Mail-Briefing.
   - Fenster: `resolve_configured_window` mit `display_tz`; je Segment wird die ursprüngliche Segmentliste (Index-Semantik) an `output/renderers/day_window.segment_window_points` gegeben.
   - Zeile je Stundenpunkt: `{col_key: getattr(dp, dp_field)}` nur für gewählte Metriken, plus Seitenkanal `zeilen_wert_kmh(ampel, dp, segment_peilung_deg(seg))` für Wind mit Richtung.
   - Ergebnis: Maximum der `zeilen_stufe` über alle Zeilen; ohne Zeilen `green`; fehlende Wetterbasis bleibt `None` (Pille „—“).
4. **Gewitter:** `dp.thunder_level` kommt aus `_enrich_thunder` und ist nicht an `enrich_ensemble` gekoppelt, daher auch ohne Ensemble-Anreicherung verfügbar.
5. **Ratsche:** Scan neu erzeugen; `ein_katalog_ausnahmen.json` und `HOECHSTSTAND` sinken, da die html.py-Funde (u. a. `ID_SAMMLUNG`, `html.py:250`) entfallen. Es kommt kein neuer Fund in `metric_format.py` (dort erlaubt) oder `stage_weather.py` hinzu.
6. Alle neuen Funktionen höchstens 50 Zeilen; keine Änderung an Frontend und Go.

Überholt:

- `docs/specs/modules/stage_weather_python_endpoint.md`: Schritte 6 und 9 (RiskEngine, Exposition), Vertrag g/y/r (Z. 81) und AC-2, AC-3, AC-4 (Z. 92 bis 99) werden als überholt markiert; Vertrag ist `green|yellow|orange|red`.
- `docs/specs/modules/fix_1474b_gewitterschwelle_cockpit.md`: `has_any_risk` entfällt; Gewitter wird über die Ampel (`thunder_level`) bewertet.
- `risk_thresholds` und `exposition_risk_thresholds` wirken nicht mehr auf die Pille, nur noch auf den SMS-`WE`-Token.
- ADR-0106 bekommt einen Nachtrag: Die Etappen-Pille ist Leser der Ampel; das Wort beschreibt, die Farbe bewertet.
- `docs/reference/api_contract.md`: Stage-Weather-DTO `risk` bekommt `orange`.

## Expected Behavior

- **Input:** Trip eines Nutzers mit Abo-Ampel (Vorlage oder eigene Schwellen), Etappe mit Wetterbasis, gewähltes E-Mail-Briefing mit Metrikauswahl.
- **Output:** `risk` je Etappe aus `green|yellow|orange|red` (oder fehlend ohne Wetterbasis), gleich der schlechtesten Farbe des Stunden-Risikopunkts, den das Briefing derselben Etappe zeigt. Unter Allgemein: Böen 46 km/h ergibt orange („Kritisch“), Böen-Orange-Grenze 50 ergibt gelb („Achten“), 85 % Bewölkung ergibt grün, Wind exakt 70 ergibt rot.
- **Side effects:** Mail-Stundenpunkt: eine abgewählte Metrik oder ein fehlender Wert färbt nicht mehr (Korrektur). Wind exakt 70 unter Allgemein ist jetzt „Risiko“ statt „Achten“ (gewollt, das Briefing zeigt rot). Exposition eskaliert die Pille nicht mehr; SMS-`WE` unverändert. Kein Schema-, Daten- oder Speicherformat betroffen.

## Test Plan

### Automated Tests (TDD RED)

Neue Datei `tests/tdd/test_feat_3260_s3b2_pille_abo_ampel.py` mit echten Objekten (echte Trips, Stunden-Datenpunkte, echter Briefing-Pfad), kein Mock-Theater, kein RiskEngine-Pfad. Soll-Werte als Literale.

- [ ] GIVEN Allgemein-Ampel, Stunde mit Böen 46 WHEN `zeilen_stufe` und Pille THEN orange; Briefing-Zelle zeigt dieselbe Farbe.
- [ ] GIVEN Allgemein mit Orange-Grenze Böen 50, Böen 46 WHEN Pille THEN yellow.
- [ ] GIVEN Etappe mit Stunden aller vier Schweregrade (je ein Test grün, gelb, orange, rot) WHEN Pille THEN genau diese Stufe (Kern liefert alle vier Werte).
- [ ] GIVEN reales Briefing derselben Etappe WHEN schlechtester Stunden-Risikopunkt aus dem Briefing-Pfad gelesen wird THEN gleich Pille (Parität, mehrere Etappen).
- [ ] GIVEN Vorlage mit niedrigen Wind-Schwellen und abgewählter Windspalte, Wind-Wert fehlt WHEN Mail-Stundenpunkt und Pille THEN beide ohne Farbe (green), nicht orange.
- [ ] GIVEN Allgemein, Bewölkung 85 % WHEN Pille THEN green.
- [ ] GIVEN Etappe mit hoher Exposition, sonst ruhiges Wetter WHEN Pille THEN green; SMS-`WE` für dieselbe Etappe unverändert.
- [ ] GIVEN Allgemein, Wind exakt 70 WHEN Pille THEN red.
- [ ] GIVEN zwei Nutzer mit verschiedenen Ampel-Vorlagen und identischer Wetterlage WHEN je Nutzer die Pille gebaut wird THEN je eigene Stufe, keine Vermischung; `user_id` aus dem Kontext, nie `default`.
- [ ] GIVEN Morgen-Briefing aus, Abend-Briefing an WHEN Pille THEN Auswahl nimmt das erste eingeschaltete E-Mail-Briefing.
- [ ] GIVEN Etappe ohne Wetterbasis WHEN Pille THEN fehlend (kein Falsch-Grün).
- [ ] GIVEN Ratsche „Ein Katalog, eine Verarbeitung“ WHEN sie läuft THEN Ausnahmeliste kleiner als vorher, `HOECHSTSTAND` gesenkt, kein neuer Fund.
- [ ] Umgeschriebene Tests (Parität, Endpoint, Cockpit-Farbe) und die rund 16 bestehenden `_row_risk`-Testdateien sowie Modus-Matrix und Mail-Validator grün.

Staging: `/e2e-verify` prüft nur, dass der Endpoint Werte der Vierer-Menge liefert; ein bestimmtes Wetter lässt sich auf Staging nicht erzwingen.

## Acceptance Criteria

- **AC-1:** Given ein Trip mit der Ampel „Allgemein“ und eine Etappe mit Böen von 46 km/h / When die Etappen-Pille berechnet wird / Then lautet die Stufe orange („Kritisch“), in derselben Farbe wie die Böen-Zelle im Briefing.
  - Test: Kern-Test mit echtem Trip und Stunden-Datenpunkt; Pille gegen Zellfarbe aus dem echten Briefing-Pfad.

- **AC-2:** Given ein Trip, dessen Ampel die Orange-Grenze für Böen auf 50 km/h setzt, und Böen von 46 km/h / When die Pille berechnet wird / Then lautet die Stufe gelb („Achten“).
  - Test: Kern-Test mit eigener Ampel am Trip; Soll gelb als Literal.

- **AC-3:** Given Etappen mit jeweils harmlosem, gelbem, orangem und rotem schlechtesten Stundenwert / When die Pille berechnet wird / Then liefert der Kern je genau eine der vier Stufen `green`, `yellow`, `orange`, `red`.
  - Test: vier Fälle, Soll als Literale; Endpoint-Test akzeptiert die Vierer-Menge.

- **AC-4:** Given zwei Nutzer mit verschiedenen Ampeln und gleicher Wetterlage / When für beide die Pille derselben Art von Etappe berechnet wird / Then bewertet jeder nach seiner eigenen Ampel und sieht keine Stufe des anderen.
  - Test: zwei Nutzer mit je eigenem Trip, `user_id` aus dem Kontext, nie `default`; unterschiedliche Stufen belegt.

- **AC-5:** Given eine Etappe mit echtem Briefing / When Pille und Briefing verglichen werden / Then entspricht die Pille der schlechtesten Farbe der Stunden-Risikopunkte, die das Briefing für dieselbe Etappe zeigt.
  - Test: Parität über mehrere Etappen und Wetterlagen; Referenz aus dem echten Briefing-Pfad, nicht aus der neuen Funktion allein.

- **AC-6:** Given eine Vorlage mit niedrigen Wind-Schwellen, bei der die Windspalte abgewählt ist / When Pille und Mail-Stundenpunkt berechnet werden / Then wird die abgewählte Metrik nicht bewertet und färbt weder Pille noch Stundenpunkt (kein 0.0-Wert, auch nicht bei Temperatur-Paar-Eskalation).
  - Test: Zeile mit `None` für Wind und Temperatur; Soll green in `zeilen_stufe` und `_row_risk`.

- **AC-7:** Given die Ampel „Allgemein“ und eine Etappe mit 85 % Bewölkung, sonst ruhig / When die Pille berechnet wird / Then lautet die Stufe grün („OK“).
  - Test: Kern-Test mit Bewölkung 85; Soll green.

- **AC-8:** Given eine Etappe mit hoher Exposition und ruhigem Wetter / When die Pille berechnet wird / Then eskaliert die Exposition die Pille nicht, während der SMS-`WE`-Token der Etappe unverändert bleibt.
  - Test: gleiche Etappe, Pille green; SMS-Token vor und nach der Änderung gleich.

- **AC-9:** Given die Ampel „Allgemein“ und Wind von genau 70 km/h / When die Pille berechnet wird / Then lautet die Stufe rot („Risiko“), wie das Briefing sie zeigt (bewusste Änderung gegenüber „Achten“).
  - Test: Kern-Test Wind 70; Soll red; umgeschriebener Altfall AC-3 der Parität.

- **AC-10:** Given die Ratsche „Ein Katalog, eine Verarbeitung“ / When sie nach der Änderung läuft / Then ist die Ausnahmeliste (html.py-Funde) kleiner und `HOECHSTSTAND` niedriger als zuvor, und es entsteht kein neuer Fund.
  - Test: `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` mit gesenkter Liste grün, Scan neu erzeugt.

- **AC-11:** Given eine Etappe ohne Wetterbasis / When die Pille berechnet wird / Then erscheint sie ohne Stufe („—“) und nie als Falsch-Grün.
  - Test: Kern-Test ohne Datenpunkte; Soll fehlend.

## Definition of Done

- Neue und umgeschriebene Tests rot vor, grün nach der Änderung; Kern-Schicht komplett grün; Modus-Matrix und Mail-Validator frisch grün (Renderer-Gate, da der Mail-Stundenpunkt eine gemeinsame Funktion nutzt).
- Adversary mit Mutations-Gegenprobe (Wirkort der Zusicherung: `zeilen_stufe` und `_stage_stufe`).
- Doku: ADR-0106-Nachtrag, `api_contract.md`, beide Specs als überholt markiert; Issue #3260 Schritt 3 Teilpunkt „Pille aus der Abo-Ampel“ abgehakt.
- Deploy: Staging-Poll, `/e2e-verify` (Endpoint liefert Werte der Vierer-Menge), Prod-Deploy, Selftest.

## Known Limitations

- Morgen- gegen Abend-Briefing: Die Pille folgt dem Morgen-Briefing als Briefing des Etappentags; ist es aus, dem ersten eingeschalteten E-Mail-Briefing. Zeigen mehrere Briefings abweichende Fenster, gilt die genannte Auswahl.
- Das Briefing wertet die Windrichtung als Seitenkanal auch aus, wenn die Windrichtungs-Spalte abgewählt ist. Die Pille spiegelt das bewusst (Parität mit dem Briefing).
- Staging kann kein bestimmtes Wetter erzwingen. Die Nachweise der ACs laufen deshalb über Kern-Tests mit echten Objekten (kein Mock-Theater); Staging prüft nur, dass der Endpoint Werte der Vierer-Menge liefert.
- Datenbasis: stage_weather nutzt `enrich_ensemble=False` und eigenen Cache, das Briefing den vollen Pfad. Gewitter-Stufe ist davon unabhängig (siehe Implementation Details 4); bei anderen Abweichungen der Rohdaten kann die Pille minimal vom Briefing abweichen, die Bewertung ist aber dieselbe Funktion.
- `_determine_risk` (tot), `risk_engine.py` und `risk_thresholds` bleiben bis Schritt 6 bestehen.
- Kein Schema- oder Datenbestand betroffen (kein Backup-Hook, keine Migration).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue; Nachtrag zu ADR-0106 (Pille als Leser der Ampel); setzt ADR-0127 um
- **Rationale:** Eine Bewertungsfunktion `zeilen_stufe` in `metric_format` für Briefing-Stundenpunkt und Pille verhindert eine zweite Metrikliste (Pflicht-Nachtrag P1 bis P3) und senkt die Ratsche. V1 (Briefing-Zeilenbau aus dem Service) wurde wegen hoher Kopplung services nach renderers verworfen, V3 (geteilter Zeilenbau auch für das Briefing) sprengt die 250 LoC.

## Changelog

- 2026-12-03: Initial spec created (Scheibe S3b-2: Etappen-Pille aus der Abo-Ampel, vier Stufen; PO-Freigabe 2026-11-21, PO-Entscheid Lesart T5 2026-12-03)
