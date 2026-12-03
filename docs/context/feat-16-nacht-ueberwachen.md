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

## Übernahme Mac-Sitzung (2026-12-03, Sammelauftrag #3648)

- PR #3636 (Branch `claude/16-nacht-ueberwachen`) mit 198 neueren main-Commits konfliktfrei zusammengeführt (Merge 79d47ae1b).
- main brachte #3720 (eine Auflösung der wirksamen Sperrzeit: `TripAlertService._effective_cooldown`,
  `radar_alert_service.effective_cooldown_minutes`). `trip_alert_night._check_stage` löst die Sperrzeit noch
  selbst auf (gleiches Ergebnis, aber zweite Quelle) → auf `service._effective_cooldown(trip)` umstellen.
- CI `test` im PR rot, Ursache gemessen: `test_ac13_lauf_prueft_weitere_trips_trotz_ausfall_eines_trips` nutzt die echte
  Uhr in Reykjavik (UTC+0). Das Nachtfenster beginnt am Ende des Ziel-Segments, das am Tagesfenster-Ende
  (20:00 Ortszeit) liegt; der Test ist daher nur zwischen 20:00 und ~04:00 UTC grün. Auch vor dem Merge rot
  (Gegenprobe auf 5e1377a67). Fix: Ort so wählen, dass dessen Ortszeit gerade im Nachtfenster liegt
  (Reykjavik 0 / Perth +8 / Pitcairn −8, je ohne Sommerzeit, decken je 8 h ab), Gewitter eine Stunde nach jetzt.

## Analysis

**Type:** Feature (Übernahme eines fertig geprüften Cloud-Stands; die fachliche Analyse oben gilt unverändert,
Spec `docs/specs/modules/feat_16_nacht_ueberwachen.md` mit 14 ACs ist PO-freigegeben, 2026-11-30).

**Affected Files (nur Nachzug auf dem Merge-Stand):**
- `src/services/trip_alert_night.py` — MODIFY: Sperrzeit über `service._effective_cooldown(trip)` (#3720, eine Quelle).
- `tests/tdd/test_feat16_night_watch_alarm.py` — MODIFY: AC-13-Lauftest zeitunabhängig (Ort nach aktueller Ortszeit wählen).
- Übrige 30 Dateien des PR unverändert.

**Scope/Risk:** 2 Dateien, ~30 LoC Nachzug. Risiko niedrig für den Nachzug; die Gesamtänderung (Alarmpfad,
Ruhezeit-Ausnahme ADR-0133) wird auf dem Merge-Stand erneut per Adversary + Mutations-Gegenprobe geprüft.

**Technical Approach:** RED gegen main-Quellcode belegen (Feature-Tests rot ohne Feature), Nachzug durch Developer,
Adversary auf Merge-Stand, CI 6/6, Merge, Staging-Abnahme (Etappen-Häkchen im Editor, Trip-Mail-Validator), Prod.

**Dependencies:** #3720 (Sperrzeit-Auflösung), #3091 (Tagesfenster, bestimmt Ende Ziel-Segment = Nachtfensterbeginn).

**Open Questions:** keine (PO-Entscheidungen vom 2026-11-30 in der Spec). Handy-Etappenkarte-Golden „fachlich“ wird
bei der Abnahme gezeigt (Sammelauftrag #3648).

## Stand Übergabe (2026-12-03, nach Phase 6)

- Adversary auf dem Merge-Stand: Runde 1 AMBIGUOUS (keine Fehlfunktion, 7 Testlücken F001–F007), Lücken per Tests geschlossen,
  Runde 2 VERIFIED (11 Mutationen rot). Protokoll `docs/artifacts/feat-16-nacht-ueberwachen/adversary-dialog.md` (committet).
- PR #3636 Branch `claude/16-nacht-ueberwachen` gepusht; nächster Schritt `/60-validate #16`, danach CI 6/6, Merge, `/70-deploy`
  (Staging-Abnahme: Etappen-Häkchen im Editor, Handy-Etappenkarte dem PO zeigen laut #3648, Trip-Mail-Validator).
- Im Worktree liegt ein ungetrackter Symlink `frontend/node_modules` (vom Adversary für vitest angelegt, harmlos).

## Stand Übergabe (2026-12-03, nach Phase 6, zweite Mac-Sitzung)

- Aufteilung `_check_stage` (≤50 Z.) + Testlücken der Adversary-Runden 3–6 geschlossen (98 Tests), Runde 7 VERIFIED (PO-Override nach 2× BROKEN), committet a48bc7474, main eingemischt (e6bef6fd5), gepusht.
- Phase `phase7_validate`; nächster Schritt `/60-validate #16`, danach CI 6/6, Merge, `/70-deploy` (Staging-Abnahme laut #3648).
- Nebenbefund #3746 (Renderer „nachts ab vor N Tagen“) angelegt, außerhalb Scope. F-R7-1 (LOW, `night_watch is True` vs `is not None`, über Loader unerreichbar) bewusst offen.
- Projekt hat kein `qa_gate.test_command`; QA-Gate lief im Datei-Modus mit `--checklist`.

## Umfang Ist-Stand (Phase 7, 2026-12-03)

Die Spec schätzte ~170 LoC Produktivcode in ca. 10 Dateien (`loc_limit_override` vorgesehen). Ist: 18 Produktivdateien, ~440 LoC (ohne Tests/Doku), davon 312 LoC im neuen Modul `src/services/trip_alert_night.py`. Gründe: `check_night_thunder` wurde aus `trip_alert.py` in ein eigenes Modul ausgelagert und in Adversary-Runde 3–7 in Hilfsfunktionen (≤50 LoC je Funktion) aufgeteilt; Alarm-Renderer (`src/output/renderers/alert/{model,project,render}.py`), `notification_service.py`, `src/app/models.py`, Mobil-Etappenkarte `StageCardM.svelte` und `types.ts` kamen für Kanal-Parität (AC-11) und Mobil-Ansicht (AC-1) hinzu. Keine Funktionsänderung außerhalb der ACs.
