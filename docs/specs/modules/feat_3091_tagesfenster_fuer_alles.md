---
entity_id: feat_3091_tagesfenster_fuer_alles
type: feature
created: 2026-11-30
updated: 2026-11-30
status: approved
version: "1.0"
workflow: feat-3091-tagesfenster-fuer-alles
tags: [trip, tagesfenster, gehzeit, sms, telegram, premium-sms, email, kanal-paritaet, adr-0035]
---

# Tagesfenster gilt für alles: Überblickswerte und Stundentabellen (Issue #3091)

## Approval

- [x] Approved — PO-Entscheidung 2026-11-30 (AskUserQuestion, festgehalten als Kommentar in Issue #3091): „Das Tagesfenster gilt für alles — alle Überblickswerte (auch Temperatur, Wolken, Feuchte) und die Stundentabellen folgen dem Tagesfenster, in E-Mail, SMS (N/D), Telegram und Premium-SMS gleich (ADR-0035, ADR-0095). Die Gehzeit-Aufteilung aus #1317/#1417 ist damit abgelöst.“

## Purpose

Bisher rechneten Temperatur, gefühlte Temperatur, Wolken und Feuchte (Mail-Pillen, Kurzzusammenfassung, SMS-Token `L`/`D`/`FL`/`FD`, Telegram-Kurzübersicht, Ausblick) über die Gehzeit der Etappe, Wind/Böen/Regen/Gewitter dagegen über das Tagesfenster. Bei Tagesfenster 10–14 zeigte die Mail „Max 08:00“ (Uhrzeit außerhalb des Fensters) neben „Böen ab 10:00“. Die Stundentabellen (Mail-Etappentabelle, Telegram-Segment-Bubbles) zeigten bei Fenster 10–19 weiter 08–12.

Künftig gibt es **eine** Fensterwahl: das Tagesfenster (`day_window.build_day_window_points`, Konfiguration `report_config.day_window_*`, Standard 4–19). Nachtwerte (`N`/`FN`, „Nacht am Ziel“) bleiben Nachtfenster.

## Source

- **Zentrale Fensterwahl:** `src/output/renderers/day_window.py` — `build_day_window_points` (Überblickswerte) und neu `segment_window_points` (Stundenzeilen je Etappenteil, dieselbe Segment-Regel, aus der auch `build_day_window_points` seinen Segment-Anteil bildet). `collect_hiking_window_points` entfällt.
- **Verbraucher:** `sms_trip.py`, `narrow.py`, `compact_summary.py`, `email/outlook.py`, `email/helpers.py` (`build_metrics_summary_pills`, `_DAY_WINDOW_PILL_IDS`), `trip_report.py` (`_extract_hourly_rows`), `email/helpers.py::extract_hourly_rows`.

> **Schicht-Hinweis:** nur Python-Core. Kein Go-, kein Frontend-Code.

## Scope

Trip-Briefings (Mail HTML/Klartext/Kompakt, SMS, Premium-SMS, Telegram) und Trip-Ausblick. Unverändert: Ortsvergleich (hat ein eigenes, schon tagesfensterbasiertes Fenster), Nachtfenster (`N`, `FN`, „Nacht am Ziel“), Alarme.

## Design

1. Überblickswerte (Temperatur Tief/Hoch, gefühlt, Wolken, Feuchte u. a.) lesen die Punkte aus `build_day_window_points(segments, night_weather, tz, start, end)`. Die Spalten-Zuordnung je Pille entfällt (`_DAY_WINDOW_PILL_IDS` weg: alle Pillen nutzen die Fensterpunkte).
2. Stundenzeilen je Etappenteil (Mail-Etappentabelle, Telegram-Segment-Bubble): nur Stunden im Tagesfenster; der erste Teil beginnt am Fensterstart (nicht an der Gehzeit-Startzeit), der letzte endet an der Ankunft (Anzeige-Ende) bzw. am Fensterende, wenn dieses früher liegt. Stunden nach der Ankunft stehen wie bisher im Block „Nacht am Ziel“.
3. Kanal-Parität: SMS, Premium-SMS (derselbe Text), Telegram und Mail nennen für dieselbe Etappe dieselben Temperaturextrema.
4. Fail-soft wie bisher: liegt keine Stunde im Fenster oder gibt es keine Zeitreihe, fällt der Wert auf das Etappenaggregat zurück (SMS) bzw. entfällt (Telegram-Übersicht).

## Acceptance Criteria

- **AC-1:** Given ein Trip mit Tagesfenster 10–19 und einer Etappe 08–12, deren kälteste Stunde um 08 Uhr liegt / When die Trip-SMS gebaut wird / Then beziehen `L`/`D`/`FL`/`FD` ihre Werte nur aus den Stunden 10–19 (nicht aus der Gehzeit 08–12), und die Premium-SMS trägt dieselben Werte.

- **AC-2:** Given dieselbe Etappe / When die Mail gerendert wird / Then zeigen die Pillen für Temperatur, Wolken und Feuchte nur Werte und Uhrzeiten innerhalb 10–19 (keine Uhrzeit „08:00“), und die Kurzzusammenfassung nennt dieselbe Temperaturspanne.

- **AC-3:** Given dieselbe Etappe / When die Telegram-Kurzübersicht gebaut wird / Then nennt sie für Temperatur und gefühlte Temperatur dieselbe Spanne wie SMS und Mail (Kanal-Parität, ADR-0095).

- **AC-4:** Given dasselbe Fenster / When die Mail-Etappentabelle und die Telegram-Segment-Bubble gebaut werden / Then enthalten beide nur Stundenzeilen innerhalb 10–19 (hier 10, 11, 12), keine Zeilen 08/09.

- **AC-5:** Given ein Abend-Briefing mit Nachtdaten / When es gebaut wird / Then bleibt `N`/`FN` der Nachtwert am Ziel und der Block „Nacht am Ziel“ unverändert (Nachtfenster, nicht Tagesfenster).

- **AC-6:** Given der Trip-Ausblick mit Tagesfenster 10–19 / When die Ausblick-Zeile gebaut wird / Then folgen die Temperaturzellen dem Tagesfenster statt der Gehzeit.

- **AC-7:** Given ein Trip ohne eigenes Fenster / When ein Briefing gebaut wird / Then gilt das Standardfenster 4–19 für alle genannten Werte und Tabellen gleichermaßen.

- **AC-8:** Given Tagesfenster 14–19 und Etappe 08–12 (Fenster beginnt nach der Ankunft) / When Mail und SMS gebaut werden / Then bleibt die Segmenttabelle leer (kein Mitternachtsüberlauf, nie Stunden nach der Ankunft aus der Segment-Zeitreihe) und die Werte stammen nur vom Ziel.

- **AC-9:** Given Tagesfenster 4–10 und Etappe 08–12 / When gebaut wird / Then zeigt die Tabelle 04–10 und Werte zählen nur bis 10.

- **AC-10:** Given Fenster 4–7 vor der Etappe 08–12 / Then Zeilen 04–07, nie Stunden ab der Ankunft. Ein Überlauf über Mitternacht gilt nur bei einer echten Mitternachtsetappe (Segmentstart > Segmentende).

- **AC-11:** Given Fenster 10–19 und 90 % Wolken um 08 Uhr / When die Kurzzusammenfassung gebaut wird / Then folgt der Wolkenmittelwert dem Fenster (50 %), nicht der Gehzeit (58 %).

- **AC-6b:** Given Fenster 4–10 / When die Ausblick-Zeile gebaut wird / Then zählen nur Werte bis 10 (Fenstergrenzen werden bis `_resolve_hiking_extrema` durchgereicht, ohne Standardwerte).

- **AC-12:** Given eine Mitternachtsetappe (22–02), ein Folgeteil (idx > 0) und ein Fenster über Mitternacht (20–10) / When `segment_window_points` die Stunden bestimmt / Then beginnt der erste Teil am Fensterstart (nicht am Segmentstart), ein Folgeteil an seinem eigenen Start, und ein Fenster 20–10 liefert bei einer Tagesetappe nur die Stunden bis zur Ankunft.

## Definition of Done

Alle Acceptance Criteria sind durch grüne Tests belegt; Überblickswerte und Stundentabellen folgen in Mail, SMS, Premium-SMS und Telegram demselben Tagesfenster, die Gehzeit-Aufteilung ist entfernt.

## Test Plan

- Neu: `tests/tdd/test_3091_tagesfenster_fuer_alles.py` (echte Renderer über `TripReportFormatter.format_email`, keine Mocks).
- Nachgezogen (zementierten die Gehzeit-Aufteilung): Tests/Goldens, die `collect_hiking_window_points`, die Gehzeit-Quelle oder Etappentabellen ab Gehzeit-Start betreffen.

## Doku

ADR-0035 Nachtrag (Aufteilung #1317/#1417 abgelöst), `docs/reference/sms_format.md` (Changelog, Gehzeit-Abschnitt), `api_contract.md`, `telegram_format.md`, `renderer_email_spec.md`, Katalog-Kommentare.

## Changelog

- 2026-11-30: Erstfassung (PO-Entscheidung „Tagesfenster für alles“).
