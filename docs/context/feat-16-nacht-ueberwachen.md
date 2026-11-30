# Analyse #16: Checkbox „Nacht überwachen" (Nacht-Gewitter-Warnung)

Stand 2026-11-30, nur Code-Lesung (kein Laufzeit-Messwert, Cloud-Sitzung ohne Staging).

## Frage 1: Was prüfen die Gewitter-Alarme heute nachts?

**Nichts.** Jeder Alarmpfad hängt an einem Trip-Segment mit Zeitfenster:

- Abweichungsalarm: `TripAlertService._fetch_fresh_weather` (`src/services/trip_alert.py`) holt nur Segmente
  mit `end_time >= jetzt`. Das letzte Segment des Tages („Ziel") endet am Tagesfenster-Ende
  (Standard 19 Uhr, inklusive Endstunde, also 20:00 Ortszeit; `trip_segments.py`, #1599) oder 1 h nach Ankunft.
  Danach gibt es bis zum Start der nächsten Etappe kein Segment, also keinen Abruf und keinen Vergleich.
- Radar-Nowcast: `resolve_current_segment` liefert nachts kein aktives Segment; die Vorschau auf morgen
  wird vom Horizont-Guard (`NOWCAST_HORIZON_MIN`) übersprungen.
- Amtliche Warnungen: `check_official_alert_triggers` überspringt Segmente mit `end_time < jetzt`.
- Zusätzlich blendet `weather_metrics._onset_of` den Gewitter-Beginn außerhalb des Tagesfensters aus.

Die Nacht erscheint nur im **Briefing** („Nacht am Ziel", `fetch_night_weather`: Ankunft bis 06:00 Ortszeit
Folgetag, `show_night_block`). Das ist Anzeige, kein Alarm. Das Nachtgewitter vom 31.08. kam in keinem
Alarmpfad vor, sondern höchstens als Zeile im Abend-Briefing.

## Frage 2: Verhältnis zur Ruhezeit

`alert_quiet_from/to` (je Trip) hält Alarme zurück: Änderungsalarm (`check_and_send_alerts`, Stufe 1),
Radar (`check_nowcast_gate`), amtliche Warnung (`check_official_alert_gate`). PO-Entscheid vom 2026-08-18
(#1955, ADR-0021): die Ruhezeit ist **unbrechbar**, ohne Akut-Ausnahme (Begründung damals: Gewitter nachts
auf der Hütte ist nicht handlungsrelevant). Für das Zelt gilt das Gegenteil. Ohne Ausnahme wäre die Checkbox
in jeder üblichen Konfiguration (Ruhezeit z. B. 22 bis 07 Uhr) wirkungslos: der Alarm würde bis morgens
zurückgehalten. Folge: die Ausnahme ist nötig, eng zugeschnitten (nur Nacht-Gewitter, nur für die Nacht,
deren Etappe die Checkbox trägt) und braucht ein neues ADR, weil sie ADR-0021 / #1955 ergänzt.

## Frage 3: je Trip oder je Etappe?

Je **Etappe**, gemeint als „die Nacht nach dieser Etappe, am Etappenziel". Gründe: Hütte an einem Abend, Zelt
am nächsten (Issue-Text); es gibt das Muster optionaler Etappenfelder (`grundtempo_kmh`, #3197) in Go,
Python und Frontend; ein Trip-weiter Schalter wäre das Gegenteil dessen, was der Bedarf verlangt.
Standard aus, Bestand bleibt unverändert.

## Frage 4: Kanäle

Der Nachtalarm läuft über dieselbe Kette wie jeder Gewitter-Alarm (`_effective_alert_channels` →
`split_by_threshold` → `NotificationService.send_deviation_alert`): E-Mail, Telegram, SMS, Premium-SMS
(ADR-0095, #1701, #2275). Es entsteht kein eigener Versandweg, nur ein neuer Auslöser.

## Frage 5: Ortsvergleich

Nicht betroffen: ein Ortsvergleich hat keine Etappen und keine Übernachtung. Die Checkbox gehört in den
Etappen-Reiter, den es nur beim Trip gibt, also kein Compare-Pendant (Teilungsregel nicht verletzt).

## Wiederverwendbar

- Nachtfenster-Abruf: `services.segment_weather.fetch_night_weather` (ein Zeitbegriff für „Nacht",
  ADR-0035: eine Quelle).
- Ereignis-Identität (`check_event_identity_gate`): ein Gewitter wird einmal gemeldet, nicht alle 15 Minuten.
- Schwelle: die vorhandene Gewitter-Empfindlichkeit des Trips (`metric_alert_levels`/Preset), keine zweite Einstellung.
- Optionales Etappenfeld inklusive Roundtrip-Schutz: Muster #3197 (`internal/model/trip.go` Stage,
  `src/app/loader.py` Parse und Serialisierung, `trip_schema_drift_test.go`).

## Risiken

- Go-`Stage` kennt unbekannte Felder nicht: fehlt das neue Feld dort, löscht jedes Speichern es still (Datenverlust,
  BUG-DATALOSS-Klasse). Deshalb Feld in Go **und** Python, Roundtrip-Tests.
- Ein Alarm um 03:00 weckt den Nutzer; das ist der Zweck, aber die Tages-Obergrenze (#1070) muss ihn begrenzen.
- Lücke 06:00 bis Start der Folgeetappe (Standard 08:00) bleibt wie im Briefing-Nachtblock unüberwacht.
