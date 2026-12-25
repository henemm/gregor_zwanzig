---
entity_id: fix_3941_schneefallgrenze
type: fast
created: 2026-12-25
status: draft
supersedes: []
---

# Mini-Spec: Schneefallgrenze bekommt im Normalbetrieb einen Wert

**Issue #3941** (gefunden bei #3926, Teil von #2733).

## Problem

Die Schneefallgrenze ist in Trip und Orten wählbar, steht aber in jeder Nachricht als „–“.
`src/providers/openmeteo.py:1142` setzt `snowfall_limit_m=None` fest; Trip und Orts-Vergleich
holen ihre Grundvorhersage immer über Open-Meteo. Echte Werte liefert heute nur GeoSphere
(`src/providers/geosphere.py:878`), und das nur beim Totalausfall von Open-Meteo. Damit bleiben
auch die Ampelfarbe aus #3926 und der Alarm zur Schneefallgrenze wirkungslos.

## Lösung (Weg 1 aus dem Issue, über Open-Meteo statt GeoSphere)

Open-Meteo liefert die stündliche Größe `snowfall_height`, gemessen am 25.12.2026 nur aus dem
DWD-ICON-Endpunkt (`/v1/dwd-icon`, Modelle `icon_d2`, `icon_eu`; auch Korsika abgedeckt),
nicht aus `meteofrance`, `metno`, `ecmwf` (dort `null`, wie `freezing_level_height`).

1. `snowfall_height` in die Hauptabfrage (`hourly`-Liste in `_build_params`/Abfrage, Zeile ~1220),
   in `PROBE_PARAMS` und in `_PARAM_TO_FIELD` (→ `snowfall_limit_m`) aufnehmen.
2. `_parse_response` liest `snowfall_limit_m=get_val("snowfall_height", i)` statt fest `None`.
3. Wo das Hauptmodell keinen Wert hat, füllt der bestehende Metrik-Rückgriff (WEATHER-05b,
   `_find_fallback_model` + `merge_missing_fields`) aus ICON nach, genau wie heute die
   Nullgradgrenze. Kein neuer Abrufweg.
4. Ein vorhandener Verfügbarkeits-Cache (`model_availability.json`), der `snowfall_height` in
   keinem Modell führt (weder `available` noch `unavailable`), gilt als veraltet: er wird wie
   ein fehlender Cache behandelt und neu geprobt, damit der Rückgriff sofort greift und nicht
   erst nach Ablauf der Cache-Frist. Allgemein: fehlt ein Eintrag aus `PROBE_PARAMS` im Cache,
   ist der Cache veraltet.
5. Metrik-Katalog `snowfall_limit`: `providers={"openmeteo": True, "geosphere": True}`.

**Verworfene Alternative:** GeoSphere-`snowlmt` als Zusatzabruf (Muster `fetch_snowgrid_zusatz`).
Deckt nur das AROME-Gitter um Österreich ab und braucht je Ort einen zweiten Dienst; ICON
liefert dieselbe Größe flächig in Europa über den vorhandenen Rückgriff.

**Grenze:** Außerhalb der ICON-Abdeckung (nur ECMWF) bleibt die Größe leer („–“), wie die
Nullgradgrenze heute. Die Auswahl bleibt dort trotzdem angeboten (wie bei der Nullgradgrenze).

## Scope

- `src/providers/openmeteo.py`: Abfrage, `PROBE_PARAMS`, `_PARAM_TO_FIELD`, Parsen, Cache-Veraltung.
- `src/app/metric_catalog.py`: `providers["openmeteo"]` für `snowfall_limit`.
- Neue Kern-Tests; Größenordnung unter 40 Zeilen App-Code.
- Nicht dabei: neue Darstellung der Schneefallgrenze, GeoSphere-Zusatzabruf, eigene Berechnung aus Nullgradgrenze.

## Acceptance Criteria

- **AC-1:** Given ein Ort in den Alpen im ICON-D2-Gebiet (z. B. 47.26/11.39) und eine Open-Meteo-Antwort mit `snowfall_height`-Werten / When die Vorhersage über `OpenMeteoProvider` geholt und geparst wird / Then trägt jeder Stundenpunkt `snowfall_limit_m` mit dem Wert aus `snowfall_height` (kein festes `None` mehr).
- **AC-2:** Given ein Ort, dessen Hauptmodell `snowfall_height` nicht liefert (z. B. Korsika 42.2/9.1 mit Hauptmodell `meteofrance_arome`) und ein Verfügbarkeits-Cache, der `snowfall_height` für `icon_eu` als verfügbar führt / When die Vorhersage geholt wird / Then füllt der Metrik-Rückgriff `snowfall_limit_m` aus ICON nach und `meta.fallback_metrics` enthält `snowfall_height`; vorhandene Werte des Hauptmodells werden nie überschrieben.
- **AC-3:** Given ein Verfügbarkeits-Cache von heute, in dem `snowfall_height` bei keinem Modell vorkommt (Stand vor diesem Fix) / When die Vorhersage geholt wird / Then gilt der Cache als veraltet, wird neu geprobt und der Rückgriff aus AC-2 greift im selben Abruf.
- **AC-4:** Given ein Ort außerhalb der ICON-Abdeckung (nur ECMWF, `snowfall_height` überall `null`) / When die Vorhersage geholt und gerendert wird / Then bleibt `snowfall_limit_m` leer, die Nachricht zeigt wie bisher „–“ und es entsteht kein Fehler.
- **AC-5:** Given der Metrik-Katalog / When `snowfall_limit` nachgeschlagen wird / Then meldet er `providers["openmeteo"] == True`, und ein Trip-Briefing aus Open-Meteo-Daten mit Schneefallgrenze zeigt die Zahl (gerundet, Einheit m) statt „–“.
- **AC-6 (nachgelagert):** Given Staging mit einem Trip und einem Orte-Vergleich in den Alpen, beide mit gewählter Schneefallgrenze / When echte Nachrichten über E-Mail, Telegram, SMS und Premium-SMS versendet werden / Then steht in allen vier Kanälen eine Höhe in m statt „–“, und die Ampelfarbe aus #3926 ist in der Mail sichtbar belegt.

## Was darf sich nicht ändern

- Nullgradgrenze und alle anderen Rückgriff-Größen verhalten sich wie bisher.
- Der GeoSphere-Weg (Totalausfall, `snowlmt`) bleibt unverändert und liefert weiter seine Werte.
- Darstellung, Kürzel (`SL`), Rundung und Format der Schneefallgrenze in allen Kanälen bleiben gleich.
- `NULL_KEIN_WERT` (Wert ≤ 0 = kein Wert) bleibt gültig.
- Hinter dem Modellende (#3901) wird die Größe wie jede andere über `_PARAM_TO_FIELD` mitergänzt.

## Test Plan

1. Kern-Tests mit aufgezeichneten Open-Meteo-Antworten (echte Struktur, kein Mock-Theater) für AC-1 bis AC-5.
2. Betroffene bestehende Provider-, Rückgriff- und Katalog-Tests laufen grün.
3. AC-6 per `/e2e-verify` auf Staging, Beleg mit `workflow.py nachweis`.

## Definition of Done

- AC-1 bis AC-5 durch Kern-Tests belegt (zuerst rot, dann grün), betroffene Bestandstests grün.
- CI grün, ausgeliefert auf Staging, AC-6 mit echten Nachrichten in allen vier Kanälen belegt, Prod-Deploy mit Selbsttest grün.

## Inline-Test (wird während Implementierung geschrieben)

- [ ] Parsen: `snowfall_height` → `snowfall_limit_m`
- [ ] Rückgriff füllt `snowfall_limit_m` aus ICON, Hauptwerte bleiben
- [ ] Alter Cache ohne `snowfall_height` wird neu geprobt
- [ ] Ohne ICON-Abdeckung bleibt „–“, kein Fehler
- [ ] Katalog `providers["openmeteo"]` True
