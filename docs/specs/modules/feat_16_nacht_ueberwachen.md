---
entity_id: feat_16_nacht_ueberwachen
type: module
created: 2026-11-30
updated: 2026-11-30
status: approved
version: "1.0"
workflow: feat-16-nacht-ueberwachen
tags: [trip, etappen, gewitter, nacht, ruhezeit, alarm, kanal-paritaet, i18n, zelt-biwak]
---

# Checkbox „Nacht überwachen": Nacht-Gewitter-Warnung je Etappe (#16)

## Approval

- [x] Approved (PO-Freigabe 2026-11-30 über Haupt-Sitzung: Häkchen je Etappe, Standard aus; Warnung darf Ruhezeit durchbrechen; Radar nachts als Folge-Ticket #3607)

## Purpose

Ob eine Warnung vor nächtlichen Gewittern gebraucht wird, hängt vom Schlafplatz ab: in der Hütte eher nicht, im Zelt oder Biwak unbedingt. Heute überwacht kein Alarm die Nacht (Analyse: `docs/context/feat-16-nacht-ueberwachen.md`): alle Pfade hängen an Wander-Segmenten, das letzte endet am Tagesfenster-Ende. Diese Spec gibt jeder Etappe im Reiter Etappen die Checkbox „Nacht nach dieser Etappe überwachen". Ist sie gesetzt, prüft der Alarmlauf die Nacht am Etappenziel (Ende des Ziel-Segments bis 06:00 Ortszeit Folgetag) auf Gewitter und warnt über dieselben Kanäle wie jeder andere Gewitter-Alarm, auch während der Ruhezeit.

PO-Vorgabe 2026-09-15: einfache Checkbox. Nicht Ziel: Übernachtungstyp Hütte/Zelt/Biwak, Frostgrenze, Nachtwind, Aufbau-Fenster.

Grundlagen: Issue #16, ADR-0095 und #1701 (Kanal-Parität, Alarme erreichen alle Kanäle), ADR-0021 und #1955 (Ruhezeit unbrechbar, hier eng ergänzt), ADR-0101 (Read-Modify-Write), ADR-0104 (zweisprachig), Muster optionales Etappenfeld `docs/specs/modules/feat_3197_tempo_je_etappe.md`.

## Entscheidungen (Tech Lead)

1. **Je Etappe, nicht je Trip.** Feld `Stage.night_watch` (bool, optional). Bedeutung: die Nacht NACH dieser Etappe, am Ziel dieser Etappe. Fehlt das Feld oder ist es `false`: unverändertes Verhalten. Kein Trip-weiter Schalter (Hütte an einem, Zelt am nächsten Abend wäre damit nicht abbildbar). Begründung und PO-Frage 1 unten.
2. **Nur Gewitter.** Eine Checkbox schaltet genau eine Gefahr dazu. Frost, Wind, Regen nachts bleiben wie heute (nur im Briefing-Nachtblock).
3. **Nachtfenster = Ende des Ziel-Segments (Alarm-Obergrenze, `segment.end_time`) bis 06:00 Ortszeit des Folgetags am Etappenziel.** Dasselbe Ende wie „Nacht am Ziel" im Briefing (`fetch_night_weather`, #2223), ein Zeitbegriff. Das Ziel-Segment selbst bleibt unverändert im Tagesalarm, es gibt keine Überlappung. Die Zone kommt vom Etappenziel (`location_tz`), nie von der Serveruhr.
4. **Auslöser absolut, nicht Δ.** Für die Nacht gibt es keinen Briefing-Anker zum Vergleichen. Der Alarm entsteht, wenn die höchste vorhergesagte Gewitterstufe in den noch kommenden Nachtstunden die Schwelle der **vorhandenen** Gewitter-Empfindlichkeit des Trips erreicht (`ORDINAL_LEVEL_BOUNDS`: entspannt und standard ab HIGH, sensibel ab MED; ist keine Empfindlichkeit gesetzt: standard). Keine zweite Einstellung.
5. **Einmal je Gewitter.** Wiederholung verhindert `check_event_identity_gate` (Gefahrenklasse Gewitter, Kennung `Nacht:<stage.id>`, Fenster). Neu gemeldet wird nur bei Verschärfung (höhere Stufe) oder neuem Beginn nach Entwarnung; sonst nichts. Sperrzeit und Tages-Obergrenze (#1070) gelten wie bei jedem Alarm.
6. **Ruhezeit-Ausnahme, eng.** Ein Nacht-Gewitter-Alarm für eine Etappe mit gesetzter Checkbox ignoriert `alert_quiet_from/to`. Alle anderen Alarme (Änderung, Radar, amtlich) bleiben in der Ruhezeit zurückgehalten wie bisher. Das ergänzt ADR-0021 / #1955 (dort: Ruhezeit ohne Akut-Ausnahme, Begründung Hütte) und braucht ein neues ADR (Phase 6, Nummer nach Stand `docs/adr/README.md`, voraussichtlich 0132), nur falls PO-Frage 2 bejaht wird.
7. **Alle vier Kanäle, ein Inhalt.** Kein eigener Versandweg: der Alarm geht durch `_effective_alert_channels` (inklusive metrikgenauer Kanäle für Gewitter, #1895) und `split_by_threshold`, dann `NotificationService.send_deviation_alert`. Premium-SMS ist Alarm-Kanal wie sonst (#2275). Die Zeile heißt „nachts ab HH" (bestehendes Muster `format_night_addendum`, Katalog-Schlüssel, de/en); SMS-Token bleiben unübersetzt.
8. **Ortsvergleich unberührt.** Er hat weder Etappen noch Übernachtung. Die Checkbox sitzt im Etappen-Reiter (nur Trip), es gibt kein Compare-Pendant, die Teilungsregel (#1170) ist nicht berührt.
9. **Verworfen:** (a) Nachtfenster als zusätzliches Segment in `convert_trip_to_segments`: würde Briefing-Tabellen und alle Renderer verändern; (b) Ruhezeit-Ausnahme für alle Alarmarten: widerspricht #1955 und geht über den Bedarf hinaus; (c) Δ-Auslöser mit Nacht-Anker: braucht einen zweiten Snapshot-Mechanismus für denselben Nutzen.

## Entschiedene Produktfragen (PO-Freigabe 2026-11-30)

Alle drei Empfehlungen angenommen: je Etappe; Ruhezeit-Ausnahme ja (ADR-0132); Radar nachts als Folge-Ticket #3607. Ursprüngliche Fragen:

1. Je Etappe (Empfehlung) oder ein Schalter für den ganzen Trip?
2. Ruhezeit-Ausnahme für diesen einen Alarm (Empfehlung: ja) oder Nachtwarnung wie alles andere in der Ruhezeit zurückhalten?
3. Auch den kurzfristigen Radar-Alarm („Gewitter in der nächsten Stunde") nachts am Zelt zuschalten? Empfehlung: ja, aber als zweite Scheibe nach dieser (eigenes Issue), weil anderer Datenweg. Diese Spec deckt nur die Vorhersage-Warnung ab.

## Source

- **File:** `internal/model/trip.go` (Go-API), `internal/handler/trip.go` (nur falls Dekodierfehler-Mapping nötig)
- **Identifier:** `Stage.NightWatch *bool` (`json:"night_watch,omitempty"`)
- **File:** `src/app/trip.py`, `src/app/loader.py` (Python-Core)
- **Identifier:** `Stage.night_watch`, `_parse_trip` (Parse), `save_trip`-Serialisierung der Etappen (nur schreiben, wenn `True`)
- **File:** `src/services/trip_alert.py` (Python-Core)
- **Identifier:** neu `TripAlertService.check_night_thunder(trip, cached, now_utc)`, aufgerufen in `check_all_trips` je Trip nach dem Abweichungs-Zweig (fail-soft, ein Fehler stoppt den Lauf der übrigen Trips nicht); `_is_quiet_hours` bleibt unverändert, die Ausnahme steht allein im neuen Pfad
- **File:** `src/services/segment_weather.py`
- **Identifier:** `fetch_night_weather` wird wiederverwendet; falls nötig Fensterende als Parameter, Verhalten für den Briefing-Aufruf unverändert
- **File:** `frontend/src/lib/components/edit/EditStagesPanelNew.svelte`, `frontend/src/lib/components/edit/etappenListe.ts`
- **Identifier:** Etappenzeile mit Checkbox (Muster Zeilenaktion `grundtempo_kmh`)
- **File:** `docs/reference/api_contract.md`, i18n-Katalog (`docs/reference/i18n_konventionen.md`), neues ADR

> **Schicht:** Go-API (Feld, Roundtrip), Python-Core (Alarmlogik, Loader), Frontend (Checkbox). Mandantentrennung: der Alarmlauf läuft je `user_id` aus dem Auth-Kontext (`TripAlertService(user_id=…)`), Zustand (Sperrzeit, Ereignis-Identität, Tageszähler) liegt je Nutzer; nie `"default"`.

## Estimated Scope

- **LoC:** ~280-380 inklusive Tests (Produktivcode ~170, Frontend ~60). Über dem 250-Limit: `loc_limit_override` nötig, Umsetzung in zwei Commits (1: Feld und Checkbox, 2: Alarm) in einem PR.
- **Files:** ca. 10 Produktiv, 6 Test
- **Effort:** medium

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `fetch_night_weather` (`segment_weather.py`) | intern | Stundenreihe Ziel bis 06:00 Ortszeit, ein Zeitbegriff mit dem Briefing |
| `check_event_identity_gate` (`alert_gate.py`) | intern | ein Gewitter einmal melden, bei Verschärfung neu |
| `ORDINAL_LEVEL_BOUNDS` (`alert_preset.py`) | intern | Schwelle aus vorhandener Gewitter-Empfindlichkeit |
| `_effective_alert_channels`, `split_by_threshold`, `send_deviation_alert` | intern | Kanäle, Dringlichkeits-Schwellen, Versand (ADR-0095) |
| `alert_daily_limit.is_allowed` | intern | Tages-Obergrenze, ankert am Kalendertag der Tour |
| `trip_pausiert`, `trip_local_today`, `anchor_tz` | intern | pausierter Trip schweigt, Ortstag und Zone je Trip |
| Muster #3197 | Spec | optionales Etappenfeld durch Go, Python, Frontend |

## Implementation Details

```
check_night_thunder(trip, now_utc):
  übersprungen wenn: trip_pausiert, keine Etappe mit night_watch == True
  für jede Etappe E mit night_watch True und Wegpunkten:
    ziel = Ziel-Segment von E (convert_trip_to_segments(trip, E.date))
    fenster = [ziel.end_time, 06:00 Ortszeit (Zone des Ziels) am Folgetag]
    nur wenn jetzt vor fenster.ende (Auswertung ab Ende des Ziel-Segments): sonst weiter
    reihe = fetch_night_weather(ziel-Wetter)          # fail-soft, Fehler -> Log + weiter
    stunden = Stunden der Reihe ab jetzt (volle Stunde abgerundet) bis Fensterende
    stufe = max(thunder_level) über stunden
    wenn thunder_ordinal(stufe) < reach_min(Empfindlichkeit): weiter
    Identität: check_event_identity_gate(gewitter, "Nacht:"+E.id, Stufe, Fenster) -> sonst weiter
    Sperrzeit (eigener Topf "nacht") und Tages-Obergrenze: wie Radar-Gate OHNE Ruhezeit-Stufe
    _is_briefing_imminent bleibt (ein Briefing in Minuten bringt die Lage ohnehin)
    WeatherChange(thunder_level_max, Beginn = erste Stunde >= Schwelle) -> _send_alert(...)
    Protokoll: alert_log-Eintrag (zugestellt oder Grund), Ruhezeit nie als Unterdrückungsgrund
```

Ruhezeit-Ausnahme: der Pfad ruft die Ruhezeit-Stufe bewusst nicht auf; alle anderen Pfade ändern sich nicht (Mutations-Gegenprobe: Ausnahme darauf begrenzt).

Roundtrip (ADR-0101): Go `Stage` trägt das Feld, damit ein Speichern aus dem Frontend es nicht verliert; Python schreibt es nur bei `True` und liest ein ungültiges (nicht-bool) Feld als `False`. Trips ohne Feld bleiben byteweise unverändert (kein `null`, kein `false` geschrieben).

## Expected Behavior

- **Input:** Trip mit Etappe 2 (`night_watch: true`), Ruhezeit 22:00 bis 07:00, Gewitter-Empfindlichkeit standard; Vorhersage am Etappenziel mit Gewitterstufe HIGH um 02:00.
- **Output:** spätestens im ersten Alarmlauf nach Ende des Ziel-Segments, notfalls auch um 02:00 mitten in der Ruhezeit, geht EINE Warnung „Gewitter nachts ab 02:00 am Etappenziel" an alle konfigurierten Kanäle des Nutzers.
- **Side effects:** Eintrag im Alarm-Protokoll, Ereignis-Identität und Tageszähler des Nutzers; keine Änderung an Briefing, Tagesalarm, Radar, amtlichen Warnungen.

## Acceptance Criteria

- **AC-1:** Given ein Trip mit mehreren Etappen / When der Nutzer im Reiter Etappen bei Etappe 2 „Nacht nach dieser Etappe überwachen" ankreuzt und speichert / Then bleibt die Checkbox nach Neuladen gesetzt, und bei den anderen Etappen bleibt sie aus.
  - Test: Frontend-Test der Etappenzeile; Roundtrip PUT→GET in Go (Feld `night_watch` bei Etappe 2 vorhanden, bei den übrigen fehlt es); E2E in `/e2e-verify` gegen Staging (Mac-Sitzung).

- **AC-2:** Given eine Etappe mit gesetzter Checkbox / When der Nutzer an derselben Etappe etwas anderes ändert (z. B. Startzeit oder Tempo) oder ein Python-Lauf den Trip speichert / Then bleibt `night_watch` unverändert erhalten (Read-Modify-Write, kein Datenverlust).
  - Test: Roundtrip-Tests Go-Speichern→Python-Laden→Python-Speichern→Go-Laden; `trip_schema_drift_test.go` kennt das Feld.

- **AC-3:** Given ein Bestandstrip ohne das Feld / When er geladen und wieder gespeichert wird / Then enthält die gespeicherte Datei kein `night_watch` (weder `null` noch `false`), und Briefings sowie Alarme verhalten sich wie vorher.
  - Test: Datei-Roundtrip mit Bestandsfixture, Vergleich der Etappen-Objekte; Verhaltensvergleich Alarmlauf ohne Etappe mit Checkbox (kein Abruf, kein Versand).

- **AC-4:** Given Etappe 2 hat die Checkbox, der Trip hat Gewitter-Empfindlichkeit „standard", es ist 21:00 Ortszeit am Etappenziel und die Vorhersage zeigt für 02:00 Gewitterstufe HIGH / When der Alarmlauf läuft / Then geht genau eine Gewitter-Warnung mit „nachts ab 02:00" an die Kanäle des Nutzers, und ein zweiter Lauf 15 Minuten später meldet nichts erneut.
  - Test: Alarmlauf mit deterministischer Stundenreihe (kein Netz), Zählen der Zustellungen je Kanal, zweiter Lauf ohne neue Zustellung.

- **AC-5:** Given dieselbe Lage, aber die Etappe hat die Checkbox NICHT / When der Alarmlauf nachts läuft / Then geht keine Nacht-Gewitter-Warnung raus und es wird kein Nachtabruf gemacht.
  - Test: Alarmlauf ohne Checkbox; Provider-Aufruf-Zähler bleibt 0, Zustellungen 0.

- **AC-6:** Given Ruhezeit 22:00 bis 07:00 und Etappe mit Checkbox, es ist 02:00 Ortszeit und das Gewitter ist HIGH / When der Alarmlauf läuft / Then geht die Nacht-Gewitter-Warnung trotz Ruhezeit sofort raus (nicht erst um 07:00), und das Protokoll nennt nicht „Ruhezeit" als Grund.
  - Test: Alarmlauf mit gesetzter Uhrzeit 02:00 und Ruhezeit; Zustellung sofort. (Entfällt bzw. kehrt sich um, falls PO-Frage 2 verneint wird.)

- **AC-7:** Given dieselbe Ruhezeit-Lage um 02:00 / When zugleich ein Änderungsalarm oder ein Radar-Alarm für die Tagessegmente fällig wäre / Then bleiben diese weiterhin in der Ruhezeit zurückgehalten (die Ausnahme gilt nur für die Nacht-Gewitter-Warnung).
  - Test: Mutations-Gegenprobe: Ausnahme probeweise auf alle Pfade ausgedehnt, der Test für Änderungs-/Radar-Zurückhaltung muss rot werden.

- **AC-8:** Given Gewitterstufe nur LOW oder MED bei Empfindlichkeit „standard" (Schwelle HIGH) / When der Alarmlauf läuft / Then keine Warnung; bei Empfindlichkeit „sensibel" (Schwelle MED) bei MED eine Warnung.
  - Test: Parametrisierter Test über Empfindlichkeit × Stufe (3×4 Fälle, Grenzen).

- **AC-9:** Given Etappe mit Checkbox, Gewitter außerhalb des Nachtfensters (z. B. um 15:00 am Folgetag oder nach 06:00) / When der Alarmlauf nachts läuft / Then löst es keine Nacht-Warnung aus; ein Gewitter um 05:00 Ortszeit dagegen schon.
  - Test: Fensterkanten 05:00 und 06:00 Ortszeit, auch in einer Zone ≠ Europe/Vienna (Zone vom Etappenziel, nicht Serveruhr).

- **AC-10:** Given ein Trip mit gesetzter Checkbox und ein zweiter Nutzer mit eigenem Trip ohne Checkbox, gleiche Wetterlage / When der Alarmlauf für beide läuft / Then erhält nur der erste Nutzer eine Warnung auf seinen Kanälen, Zustand (Ereignis-Identität, Tageszähler, Sperrzeit) liegt getrennt je Nutzer, und kein Pfad nutzt `"default"` als Nutzer.
  - Test: Zwei-Nutzer-Test mit getrennten Datenverzeichnissen.

- **AC-11:** Given der Nutzer hat E-Mail, Telegram, SMS und Premium-SMS als Alarm-Kanäle gewählt / When die Nacht-Gewitter-Warnung ausgelöst wird / Then enthalten alle vier Nachrichten dieselbe Aussage (Gewitter, nachts, ab welcher Stunde, Etappenziel), kanalgerecht kurz (SMS höchstens 160 Zeichen, Protokoll-Token unübersetzt); Kanäle unter ihrer Dringlichkeits-Schwelle bleiben wie bei jedem Alarm still.
  - Test: Kanal-Paritäts-Test über die vier Renderer plus E2E mit zugestellter Mail (Validator, Mac-Sitzung).

- **AC-12:** Given Nutzersprache Englisch / When die Warnung erzeugt wird / Then ist der Text englisch („at night from …"), über den Katalog, ohne harte Strings.
  - Test: Katalog-Test de/en; Drift-Test für neue Schlüssel.

- **AC-13:** Given die Wetterabfrage für das Nachtfenster scheitert oder der Trip ist pausiert / When der Alarmlauf läuft / Then bricht der Lauf für andere Trips nicht ab; bei Fehler steht eine benannte Log-Zeile, bei Pause keine Warnung.
  - Test: Provider-Ausfall simuliert, zweiter Trip wird trotzdem geprüft; pausierter Trip ohne Abruf.

- **AC-14:** Given der Nutzer hat Etappe 2 mit Checkbox und bearbeitet die Tour so, dass Etappe 2 gelöscht oder ohne Wegpunkte (Pausentag) wird / When der Alarmlauf läuft / Then entsteht keine Warnung und kein Fehler für diese Nacht.
  - Test: Trip mit Pausentag-Etappe und Checkbox.

## Scope

Im Umfang: Feld `night_watch` je Etappe (Go, Python, Frontend-Checkbox), Nacht-Gewitter-Alarm im Alarmlauf, Ruhezeit-Ausnahme nur dafür, Katalogtexte de/en, ADR-0132. Nicht im Umfang: Radar nachts (#3607), Frost, Nachtwind, Übernachtungstyp, Ortsvergleich.

## Definition of Done

Alle 14 ACs durch Tests belegt (Go-, Python-, Frontend-Tests grün), Mutations-Gegenprobe des Adversary ohne offenen Fund, ADR-0132 samt Index-Eintrag, `docs/reference/api_contract.md` kennt das Feld, PR mit allen 6 CI-Checks grün. Staging-Nachweis (zugestellte Mail) führt die Mac-Sitzung.

## Test Plan

Zwei Commits in einem PR: (1) Feld und Checkbox: `internal/store/trip_stage_night_watch_16_test.go`, `tests/tdd/test_feat16_night_watch_field.py`, Frontend-Test der Etappenzeile; (2) Alarm: Python-Tests für `check_night_thunder` mit deterministischer Stundenreihe (AC-4 bis AC-14: Empfindlichkeit × Stufe, Fensterkanten, Ruhezeit, Zwei-Nutzer, Kanal-Parität, de/en, Fehlerfall, Pausentag). Live-Nachweis in `/e2e-verify` (Mac-Sitzung).

## Known Limitations

- Die Zeit von 06:00 bis zum Start der Folgeetappe (Standard 08:00) bleibt unüberwacht, wie der Nachtblock im Briefing.
- Radar-Nowcast nachts (Gewitter in der nächsten Stunde) ist nicht Teil dieser Spec (PO-Frage 3, Folgescheibe).
- Die Vorhersage deckt nur Ereignisse bis zum Fensterende; eine Warnung entsteht frühestens ab Ende des Ziel-Segments, nie vor Ankunft.
- Staging- und Prod-Nachweis (zugestellte Mail) kann nur die Mac-Sitzung führen (Cloud ohne Staging-Zugang).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** neu, voraussichtlich ADR-0132 (nur bei Bejahung von PO-Frage 2), in Phase 6 mit `docs/adr/README.md`-Index (Drift-Test).
- **Rationale:** Die Ruhezeit-Ausnahme für Nacht-Gewitter bei gesetzter Etappen-Checkbox ergänzt ADR-0021 / #1955 (Ruhezeit ohne Akut-Ausnahme). Eine Entscheidung wird nie still rückgängig gemacht, daher dokumentierte, eng begrenzte Ausnahme statt Umgehung.

## Changelog

- 2026-11-30: Initial spec created (Analyse + Spec, Phase 1; wartet auf PO-Freigabe)
