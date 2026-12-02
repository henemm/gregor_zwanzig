# Context: fix-2408-alarm-metrik-aufloesung

Issue: #2408 (Refs #1895, #3026, #2793, #1459, ADR-0021, ADR-0077)

## Request Summary

Der Alarm-Renderer (`src/output/renderers/alert/project.py:234` `_resolve_metric_id`) hält eine
eigene Rückwärts-Auflösung `summary_field → metric_id` neben der Katalog-Primitive
`src/app/metric_catalog.py:1739` `metric_and_aggregation_for_field`. Zwei Punkte:

1. **Richtungs-Disambiguierung:** fachlich gewollt? Wenn ja, Spec-Entscheidung „Weg (i)“
   (`docs/specs/modules/alert_metric_channels.md:90` und `:329`) korrigieren und eine richtungsbewusste
   Primitive im Katalog anlegen, die alle Aufrufer teilen.
2. **Fail-soft:** unbekanntes `summary_field` → heute `KeyError`, der ganze Alarm scheitert.

## Befund (Stand 2026-11-30, Zeilen verschoben gegenüber Issue-Text)

- Einziges mehrdeutiges Feld im Katalog: `temp_min_c` → `temperature` (cmp „über“, selectable)
  und `temperature_cold` (cmp „unter“, nicht selectable). Gemessen per Skript über `_METRICS`.
- **Punkt 1 ist durch spätere Arbeit faktisch entschieden:**
  - #3026 (`tests/tdd/test_alert_metrik_richtung_tiefsttemperatur.py`) bewacht die Richtungsauflösung
    bereits (AC-1..AC-3, Mutations-Gegenprobe „über“→„ueber“). Die Nachweis-Pflicht „Richtung entfernen ⇒
    Test rot“ aus dem Issue ist damit teilweise schon erfüllt — prüfen, ob der Test auch rot wird, wenn
    `_resolve_metric_id` ganz auf die Katalog-Primitive umgestellt wird (decrease → `temperature_cold`).
  - #2793 S2b (`project.py:256` `_metric_id_of`): Ampel-Ereignisse auf `temp_min_c` meinen immer die
    Kälteseite — baut ausdrücklich auf der Richtungsauflösung auf.
  - ⇒ Die Spec-Entscheidung „Weg (i)“ (einfach auf Katalog-Primitive delegieren) ist unzutreffend; sie
    würde jeden Kältealarm auf `temperature` umetikettieren (Label/cmp falsch).
- **Weitere Aufrufer der Renderer-Funktion (privater Name, modulübergreifend genutzt):**
  - `src/services/alert_test_service.py:88,100,126,131` (Testalarm-Beispielwerte, Dedupe je Bezeichnung)
  - Tests: `test_alert_test_service.py`, `test_3462_testalarm_beispielwerte.py`,
    `test_alert_metrik_richtung_tiefsttemperatur.py`
- **Katalog-Primitive wird genutzt von:** `project.py:328,364` (Onset-Pfad), `alert_channels.py:162`,
  `alert_log.py:194`. Deren fail-soft-Verhalten (`None`) bleibt unverändert.
- **Fehlerpfad heute:** `to_alert_message` (`project.py:477`) ruft je Δ-Ereignis `_metric_id_of` →
  `_resolve_metric_id`; ein `KeyError` bricht die ganze Nachricht ab. Aufrufer
  `notification_service.py:1235` (`send_deviation_alert`) fängt nicht ab; die Nachricht trägt auch die
  amtlichen Warnungen (`official_notices`) — ein unbekanntes Feld lässt also auch die amtliche Warnung
  im selben Alarm ausfallen. Weitere Aufrufer: `validator_render_service.py:308,315`.
- **Woher `ch.metric` kommt:** `weather_change_detection.py:916,977,1085,1126` — Feldnamen aus
  `SegmentWeatherSummary`/Regeln. Unbekanntes Feld heute nur bei Katalog-Drift erreichbar (neues Feld im
  Detektor ohne Katalog-Eintrag), ist also ein Robustheits-, kein Alltagsfehler.
- Preview-Endpoint validiert Metriken bereits vorher (422, `test_alert_preview_input_validation.py`).

## Existing Patterns

- Fail-soft mit Log im Katalog: `metric_and_aggregation_for_field` (logger.warning, `None`).
- Testseam `_registry` für Katalog-Varianten (Issue #1459 AC-5) — erlaubt Tests der Auflösung ohne
  Katalog-Verfälschung.
- Charakterisierungstest + Mutations-Gegenprobe (#3026).

## Lösungsrichtung (Vorschlag für /20-analyse)

1. Neue richtungsbewusste Primitive im Katalog, z. B. `metric_id_for_field(field, direction, *, _registry=None)
   -> Optional[str]`: eindeutig → id; mehrdeutig → cmp nach Richtung; sonst `None` + Warn-Log.
2. `project.py`: `_resolve_metric_id` entfällt bzw. delegiert; `to_alert_message` lässt ein nicht
   auflösbares Δ-Ereignis aus (Log), statt den ganzen Alarm abzubrechen. Leere Ereignisliste: prüfen, wie
   `_dispatch_alert_message` damit umgeht (ohne amtliche Warnung kein Versand).
3. `alert_test_service.py` auf die Katalog-Primitive umstellen.
4. Spec `alert_metric_channels.md` Punkt 6 / Tabelle Zeile 90 korrigieren (Weg (i) abgelöst); prüfen, ob
   ADR-0077 die Entscheidung trägt — dann Nachtrag statt stiller Änderung.

## Risks

- Renderer-Mail-Gate: Änderung an `project.py` verlangt frischen `radar_alert_mail_validator.py`-Nachweis
  gegen echt zugestellte Staging-Mail.
- Verhaltensgleichheit: Byte-Identität der Alarmtexte für alle bekannten Felder muss erhalten bleiben
  (Kältealarm bleibt `temperature_cold`).
- Ein Alarm, dessen einziges Ereignis unbekannt ist, darf nicht als leere Mail rausgehen.
- Scope-Grenze ±250 LoC, ≤5 Dateien (ohne Tests).

## Analysis

**Type:** Bug (Robustheit im Alarm-Renderpfad) + Doku-Korrektur (Spec „Weg (i)“).

### Zusätzliche Befunde (bug-intake, Plan)
- `_metric_id_of` wird in BEIDEN Renderschleifen genutzt: `to_alert_message` (project.py:532) und
  `to_multi_point_alert_message` (:614, Orts-/Compare-Pfad über `alert_channel_texts.py:72,120`). Beide ohne Abfangen.
- Eine `AlertMessage` mit `events=()` UND `onset_shift_events=()` lässt alle vier Renderer crashen
  (`ValueError: min() iterable argument is empty`). Bloßes Überspringen erzeugt also einen neuen Crash, wenn
  alle Ereignisse unauflösbar sind. Nur-Onset-Nachrichten sind gültig (eigene Renderzweige).
- `send_deviation_alert(trip, weather, changes, effective_channels, official_notices, …)` (notification_service.py:1186)
  kennt `official_notices`; `send_official_alert(trip, notices, effective_channels, mail_sink, sms_sink,
  telegram_style, segment_km, allclears)` (:1429) existiert. Format-Übersetzung `official_notices`
  (Liste `(alert, segment_ids)`) → `notices`/`segment_km` beim Implementieren aus dem bestehenden
  Official-Aufrufer in `trip_alert.py` übernehmen.
- #3026-Test wird rot, wenn `decrease` auf `temp_min_c` nicht mehr `temperature_cold` ergibt → Richtungs-Nachweis
  existiert bereits. Fehlend: roter Test für den Fehlerpfad (unbekanntes Feld) im Renderer.
- ADR-0077 Ergänzung S2 (Z. 42-48) legt `temp_min_c ⇒ temperature` nur für den KANALPFAD fest — kein Widerspruch,
  aber kurzer Nachtrag nötig („Renderer löst richtungsbewusst auf“). Kein neues ADR.

### Entscheidungen (Tech Lead)
1. **Richtungsbewusste Primitive wandert in den Katalog** (`metric_catalog.py`, neben
   `metric_and_aggregation_for_field`, eigener Name z. B. `metric_id_for_field_direction(field, direction)`,
   strikt wie heute). `project._resolve_metric_id` bleibt als dünner Verweis darauf erhalten, damit
   `alert_test_service.py` und die vier Tests, die den Namen importieren, unberührt bleiben. Damit gibt es EINE
   Stelle im Katalog für beide Fragen (richtungsblind für Kanalpfad/Protokoll, richtungsbewusst für Text) —
   das erfüllt das Issue („zweite, richtungsbewusste Primitive, die beide Aufrufer teilen“). Abweichung von der
   Plan-Empfehlung („im Renderer lassen“): bewusst, weil #1481/ADR-0021 den Katalog als einzige Heimat der
   Metrik-Auflösung festlegen und der Mehraufwand ~15 LoC beträgt.
2. **Fail-soft je Ereignis:** in beiden Renderschleifen ein nicht auflösbares Δ-Ereignis überspringen + Warn-Log
   (kein stiller Wurf, kein Totalausfall). Bekannte Felder byte-identisch.
3. **Leere Nachricht:** in `send_deviation_alert` nach `to_alert_message`: keine Ereignisse und keine
   Beginn-Verschiebungen → mit amtlichen Warnungen über `send_official_alert` versenden, ohne → nichts senden
   (Ergebnis „nicht gesendet“, Warn-Log). Für den Orts-Pfad (`to_multi_point_alert_message`) die analoge Prüfung
   an seiner Sendestelle (`alert_channel_texts.py`/Aufrufer) — beim Spec-Schreiben genau verorten.
4. **Doku:** Spec `alert_metric_channels.md` Z. 90 und Punkt 6 (:329) korrigieren (Weg (i) abgelöst durch #2408),
   ADR-0077 Nachtrag.

### Affected Files
| Datei | Change | Zweck |
|---|---|---|
| src/app/metric_catalog.py | MODIFY | richtungsbewusste Primitive (~25 LoC) |
| src/output/renderers/alert/project.py | MODIFY | Verweis + Überspringen in beiden Schleifen (~25 LoC) |
| src/services/notification_service.py | MODIFY | Leer-Prüfung + Weiterleitung amtlich (~30 LoC) |
| Orts-Pfad-Sendestelle (alert_channel_texts.py o. Aufrufer) | MODIFY | Leer-Prüfung (~10 LoC) |
| docs/specs/modules/alert_metric_channels.md, docs/adr/0077-… | MODIFY | Korrektur/Nachtrag |
| tests/tdd/test_2408_*.py | CREATE | RED-Tests |

**Scope/Risk:** 4 Produktivdateien, ~90 LoC + Tests. Risiko mittel (Alarm-Versandpfad), Renderer-Mail-Gate
(`radar_alert_mail_validator.py` gegen Staging-Mail) Pflicht.

### Testideen (RED)
- `to_alert_message` mit einem bekannten + einem unbekannten Feld → Nachricht mit genau dem bekannten Ereignis.
- `to_multi_point_alert_message` analog.
- `send_deviation_alert` mit nur unbekanntem Feld + amtlicher Warnung → amtliche Warnung wird zugestellt (Mail-Sink),
  ohne amtliche Warnung → nichts versendet, kein Crash. Zwei Nutzer nicht nötig (kein Datenpfad), aber echte user_id.
- Katalog-Primitive: decrease→temperature_cold, increase→temperature, eindeutige Felder, unbekannt → KeyError
  (über `_registry`-Seam auch Mehrdeutigkeit ohne cmp → ValueError).

### Open Questions
Keine PO-Fragen (rein technische Robustheit; Verhalten „amtliche Warnung kommt trotzdem an, keine leere Nachricht“
folgt aus ADR-0095/#1701 „Alarme erreichen alle Kanäle“).
