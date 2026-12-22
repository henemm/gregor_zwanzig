---
entity_id: fix_3904_nachtgewitter_modellende
type: fast
created: 2026-12-18
status: implemented
issue: 3904
supersedes: []
---

# Mini-Spec: Nachtgewitter im Trip-Ausblick, wenn das Modell zwischen Ankunft und Mitternacht endet

**Issue #3904** (Teil von #2733, Nebenbefund aus #3901, ADR-0141 Punkt 2).

## Problem

Der Trip-Ausblick (`_build_stage_trend` und der Gewitter-Fallback, beide über
`_abrufe_fuer_etappen` → `_fetch_weather` → `SegmentWeatherService._load_raw`)
ruft den Anbieter mit `end = segment.end_time` (Ankunft) ab.
`OpenMeteoProvider._ergaenze_hinter_modellende` (`src/providers/openmeteo.py:541`)
ergänzt nur, wenn **bis zu diesem `end`** Stunden fehlen. Endet das Modell
zwischen Ankunft und Ortsmitternacht (Beispiel: Ankunft 16 Uhr, Modellende
20 Uhr, Gewitter 22 Uhr), gibt es keinen Zusatzabruf; die Abendstunden, die
`build_outlook_row` für den Nachtzusatz liest, bleiben leer. Der Bericht zeigt
das Gewitter nicht und nennt keine Lücke.

## Lösung (Empfehlung aus dem Issue)

Nur die Ausblick-Abrufe verschieben den **Auslöser** der Modellende-Ergänzung
auf das Ende des Ortstags der Ankunft (lokale Mitternacht, Zone der Etappe):

- Neuer optionaler Parameter `ergaenzen_bis: Optional[datetime] = None` durch
  `_abrufe_fuer_etappen` → `_fetch_weather` → `_fetch_segment_mit_wiederholung`
  → `SegmentWeatherService.fetch_segment_weather` → `_load_raw` →
  `OpenMeteoProvider.fetch_forecast`. Default `None` = heutiges Verhalten.
- `_ergaenze_hinter_modellende` prüft `punkte_hinter_modellende(timeseries,
  ergaenzen_bis or end)`. Das Aggregationsfenster des Segments bleibt
  `segment.start_time … segment.end_time` (keine Änderung an Etappenwerten).
- Liegt `ergaenzen_bis` hinter dem letzten Punkt der Hauptantwort (Ortszeit
  westlich von UTC: Ortsmitternacht im nächsten UTC-Tag), muss der Hauptabruf
  bzw. die Ergänzung die Stunden bis `ergaenzen_bis` mit abdecken
  (`end_date` mitziehen), sonst erkennt `punkte_hinter_modellende` die Lücke nicht.
- Cache (`src/services/weather_cache.py`): Ein Rohstand, der **ohne**
  Ergänzung bis Ortsmitternacht gecacht wurde (Hauptpfad, Alarmlauf), darf den
  Ausblick nicht bedienen. Dafür nimmt der Eintrag des Ausblicks
  `ergaenzen_bis` in Bucket bzw. `flight_key` auf (oder speichert sein Fenster
  bis `ergaenzen_bis`, sodass die bestehende Abdeckungsprüfung greift).
  Ein Ausblick-Eintrag darf den Hauptpfad bedienen (er enthält mehr).
- ADR-0141: Nachtrag „Punkt 2 erledigt durch #3904“ im bestehenden ADR
  (keine Entscheidungsänderung, nur Ausweitung des Auslösers auf den Ausblick).

**Alternative (verworfen):** Nachtlücke nur kennzeichnen wie #3888, ohne
Zusatzabruf. Verworfen, weil der Zusatzabruf nur im Ausblick und nur bei
Modellende vor Mitternacht entsteht (höchstens ein Abruf je Etappe und
Bericht) und der Nutzer das Gewitter dann tatsächlich sieht statt nur einer
Lücke. Würde ADR-0141 (Ergänzen statt Kennzeichnen) gekippt, wäre die
Alternative der Weg.

**Nicht Teil dieser Scheibe:** Stundenabfrage per Befehl (`drilldown`),
`/forecast` und das Trip-Fenster über Mitternacht (`_fetch_night_weather`). Sie
werden in Phase 6 per Codelektüre geprüft; zeigt einer dieselbe Lücke, wird ein
eigenes Issue unter #2733 angelegt und hier verlinkt.

## Scope

Dateien (App-Code, geschätzt ≤ 80 Zeilen):
- `src/providers/openmeteo.py` (`fetch_forecast`, `_ergaenze_hinter_modellende`)
- `src/services/segment_weather.py` (`fetch_segment_weather`, `_load_raw`)
- `src/services/weather_cache.py` (Bucket/`flight_key` bzw. Fenster)
- `src/services/trip_report_scheduler.py` (`_abrufe_fuer_etappen`, `_fetch_weather`, `_fetch_segment_mit_wiederholung`)
- Doku: `docs/adr/0141-*.md` (Nachtrag), Tests unter `tests/`

## Acceptance Criteria

- **AC-1:** Given ein Trip mit morgiger Etappe (Ankunft 16:00 Ortszeit, Europe/Paris), das Hauptmodell endet um 20:00 Ortszeit und das Ergänzungsmodell meldet um 22:00 Ortszeit ein Gewitter / When der Abendbericht den Trip-Ausblick erzeugt (gerenderter Bericht, alle Kanäle aus derselben Ausblickzeile) / Then die Ausblickzeile der Etappe enthält den Nachtzusatz mit dem Gewitter um 22 Uhr. Dieser Test ist vor dem Fix rot.
- **AC-2:** Given dieselbe Lage wie AC-1 / When die Gewitter-Vorschau (`_build_thunder_forecast`, Gewitter-Fallback über `_abrufe_fuer_etappen`) für diese Etappe berechnet wird / Then sie meldet das Gewitter am Abend des Ankunftstags.
- **AC-3:** Given dieselbe Lage wie AC-1 / When ein Alarmlauf (Gewitter-/Radar-Alarm) für diesen Trip läuft / Then die Zahl der Anbieterabrufe im Alarmlauf ist gleich wie vor dem Fix (kein Ergänzungsabruf, AC-7 aus #3901 bleibt grün).
- **AC-4:** Given das Hauptmodell reicht bis nach Ortsmitternacht des Ankunftstags / When der Trip-Ausblick erzeugt wird / Then entsteht kein zusätzlicher Anbieterabruf gegenüber heute (Ergänzung nur bei echter Lücke vor Mitternacht).
- **AC-5:** Given der Hauptpfad des Berichts hat denselben Ort kurz vorher ohne Ergänzung abgerufen und im geteilten Cache abgelegt / When danach der Trip-Ausblick denselben Ort abruft / Then bedient der Cache-Eintrag ohne Ergänzung den Ausblick nicht, und der Ausblick enthält das Gewitter um 22 Uhr wie in AC-1.
- **AC-6:** Given eine Etappe in einer Zone westlich von UTC (z. B. America/Denver, Ankunft 16:00, Modellende 20:00 Ortszeit, Gewitter 22:00 Ortszeit, also nach UTC-Mitternacht) / When der Trip-Ausblick erzeugt wird / Then enthält der Nachtzusatz das Gewitter um 22 Uhr Ortszeit.
- **AC-7:** Given die Ergänzung scheitert (Ergänzungsmodell liefert Fehler) / When der Trip-Ausblick erzeugt wird / Then wird der Bericht trotzdem zugestellt und die Etappenwerte des Tagesfensters sind unverändert (fail-soft wie #3901).

## Was darf sich nicht ändern

- Etappenwerte (Aggregat über `segment.start_time … segment.end_time`) im Ausblick und im Hauptbericht.
- Abrufzahl je Alarmlauf (AC-7 aus #3901) und je Bericht, wenn kein Modellende vor Mitternacht vorliegt.
- Aufrufer ohne `ergaenzen_bis` (Hauptpfad, Nacht-Abruf, Alarme, Ortsvergleich, Befehle) verhalten sich exakt wie heute.
- Mandantentrennung: `user_id` wird unverändert durchgereicht.

## Test Plan

- Kern-Schicht (ohne Netz): Anbieter-Attrappe auf HTTP-Transportebene liefert Hauptmodell bis 20:00 Ortszeit und Ergänzungsmodell mit Gewitter 22:00; geprüft wird der gerenderte Trip-Bericht (AC-1), die Gewitter-Vorschau (AC-2), die Abrufzählung im Alarmlauf und ohne Lücke (AC-3, AC-4), die Cache-Reihenfolge (AC-5), Zone westlich von UTC (AC-6), Ergänzungsfehler (AC-7). Bestehende Tests aus #3901 (Modellende, Abrufzählung) laufen mit.
- Live-Schicht: `/e2e-verify` mit Staging-Trip-Bericht; Validator `briefing_mail_validator.py` grün.

## Definition of Done

- AC-1 vorher rot, alle ACs grün; Tests aus #3901 grün.
- Staging-Bericht zugestellt und Validator grün; Prod-Deploy mit Selftest-Exit 0.
- ADR-0141-Nachtrag committet; Befund zu `drilldown`/`/forecast`/Nachtfenster im Issue dokumentiert (ggf. Folge-Issue).

## Manuelle Test-Schritte

Entfällt (keine manuellen Tests); Nachweis über Kern-Tests mit Anbieter-Attrappe auf Transportebene (kein Mock-Theater) und Staging-Bericht in `/e2e-verify`.

## Inline-Test (wird während Implementierung geschrieben)

- [ ] AC-1 rot am gerenderten Trip-Bericht (Modellende 20 Uhr, Gewitter 22 Uhr), dann grün
- [ ] AC-2 Gewitter-Vorschau
- [ ] AC-3/AC-4 Abrufzählung Alarmlauf und Bericht ohne Lücke
- [ ] AC-5 Cache-Reihenfolge Hauptpfad → Ausblick
- [ ] AC-6 Zone westlich von UTC
- [ ] AC-7 Ergänzung scheitert
