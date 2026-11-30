---
entity_id: alert_metric_resolution
type: bugfix
created: 2026-11-30
updated: 2026-11-30
status: draft
version: "1.0"
workflow: fix-2408-alarm-metrik-aufloesung
tags: [alert, renderer, metric-catalog, robustness, "#2408"]
---

# Alarm-Metrik-Auflösung: richtungsbewusste Katalog-Primitive und fail-soft Alarm-Renderer

## Approval

- [ ] Approved

## Purpose

Der Alarm-Renderer hält in `project.py` eine eigene Rückwärts-Auflösung `summary_field -> metric_id`, die nur dort zuhause ist und bei einem unbekannten Feld mit `KeyError` den ganzen Alarm samt amtlicher Warnung abbricht. Diese Spec legt die richtungsbewusste Auflösung als zweite Primitive in den Katalog (EINE Heimat der Metrik-Auflösung, ADR-0021, #1481) und macht den Renderer fail-soft, ohne dass je eine leere Alarm-Nachricht rausgeht.

## Source

- **File:** `src/app/metric_catalog.py` (neue Primitive), `src/output/renderers/alert/project.py` (Verweis + Überspringen), `src/services/notification_service.py` (Leer-Prüfung)
- **Identifier:** `metric_id_for_field_direction` (neu), `_resolve_metric_id`, `_metric_id_of`, `to_alert_message`, `to_multi_point_alert_message`, `NotificationService.send_deviation_alert`, `NotificationService.send_multi_location_deviation_alert`

> **Schicht:** ausschließlich Python-Core (`src/app/`, `src/output/`, `src/services/`). Kein Go-, kein Frontend-Code.
>
> **Trip/Ortsvergleich-Teilung:** beide Pfade (Trip: `to_alert_message`, Orts-/Compare-Pfad: `to_multi_point_alert_message`) bekommen dieselbe Katalog-Primitive und dasselbe Überspringen; keine neue Komponente mit Pendant.
>
> **Mandantentrennung:** keine Nutzerdaten werden bewegt oder neu gespeichert; Tests nutzen eine echte `user_id`, kein Fallback `"default"`. Ein Zwei-Nutzer-Test ist nicht nötig (kein Datenpfad), die vorhandene Isolation bleibt unberührt.
>
> **Kanäle:** Betrifft Alarm-Inhalt in allen vier Kanälen (E-Mail · Telegram · SMS · Premium-SMS). Die Kanal-Renderer lesen dieselbe `AlertMessage`; das Überspringen eines Ereignisses wirkt dadurch in allen vier Kanälen gleich, die Texte bekannter Felder bleiben je Kanal byte-identisch.

## Estimated Scope

- **LoC:** ca. +90/-15 Produktiv (Obergrenze ±250 inkl. Tests nicht überschritten), dazu Tests
- **Files:** 3 Produktivdateien + 2 Doku-Dateien (Grenze: höchstens 5), Funktionen je höchstens 50 LoC
- **Effort:** medium (Alarm-Versandpfad)

## Scope

- **Drin:** richtungsbewusste strikte Primitive in `src/app/metric_catalog.py`; `_resolve_metric_id` als Verweis darauf und Auslassen unauflösbarer Δ-Ereignisse in beiden Renderschleifen (`src/output/renderers/alert/project.py`); Leer-Prüfung samt Weiterleitung amtlicher Warnungen in `src/services/notification_service.py` (Trip- und Orts-Pfad); Doku-Korrektur `docs/specs/modules/alert_metric_channels.md` und Nachtrag ADR-0077; neue Tests `tests/tdd/test_2408_*.py`.
- **Nicht drin:** `src/services/alert_test_service.py`, der richtungsblinde `metric_and_aggregation_for_field` und der Kanalpfad (`alert_channels.py`, `alert_log.py`), Renderer-Leerzweige, Detektor-Logik.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `src/app/metric_catalog.py` (`_METRICS`, `get_metric`, `metric_and_aggregation_for_field`, `_registry`-Seam) | module | Heimat der richtungsblinden Primitive; die neue richtungsbewusste Primitive steht daneben |
| `src/output/renderers/alert/project.py` | module | Renderer-Projektion `WeatherChange -> AlertEvent`, beide Renderschleifen |
| `src/output/renderers/alert/official_alerts.py` | module | amtliche Warnungen (`build_official_alert_notices`) für die Weiterleitung |
| `NotificationService.send_official_alert` | method | Zustellung der amtlichen Warnung, wenn kein Δ-Ereignis übrig bleibt |
| `NotificationService._dispatch_alert_message` | method | gemeinsamer Versandweg; bleibt unverändert |
| `src/services/alert_channel_texts.py` (`build_deviation_message`) | module | Aufrufer von `to_multi_point_alert_message` (Alarm-Vorschau und Versand teilen sich den Baustein) |
| `src/services/compare_alert.py` | module | Orts-Alarm: einziger produktiver Aufrufer von `send_multi_location_deviation_alert` |
| `src/services/trip_alert.py` | module | Trip-Alarm: Aufrufer von `send_deviation_alert`, reicht `official_notices` mit |
| #3026 (`tests/tdd/test_alert_metrik_richtung_tiefsttemperatur.py`) | test | bewacht die Richtungsauflösung (Kältealarm bleibt `temperature_cold`) |
| #2793 S2b | issue | Ampel-Sonderregel `_metric_id_of` auf `temp_min_c` |
| ADR-0021, ADR-0077, ADR-0095, #1701 | adr | Katalog als einzige Heimat; Kanalpfad richtungsblind; Alarme erreichen alle Kanäle |

## Befund (Analyse, Stand 2026-11-30)

- Einziges mehrdeutiges Feld im Katalog: `temp_min_c` -> `temperature` (cmp „über“, wählbar) und `temperature_cold` (cmp „unter“, nicht wählbar).
- Die frühere Spec-Entscheidung „Weg (i)“ (`alert_metric_channels.md` Z. 90 und Implementation Details (S2) Punkt 6: Renderer delegiert einfach auf die richtungsblinde Primitive) ist unzutreffend: sie etikettierte jeden Kältealarm auf `temperature` um (falsches Label/cmp). #3026 und #2793 S2b bauen ausdrücklich auf der Richtungsauflösung auf. Diese Spec löst Weg (i) ab.
- Eine `AlertMessage` mit `events=()` UND `onset_shift_events=()` lässt alle vier Renderer mit `ValueError: min() iterable argument is empty` abstürzen. Bloßes Überspringen unauflösbarer Ereignisse erzeugte also einen neuen Absturz, wenn alle Ereignisse unauflösbar sind; deshalb gehört die Leer-Prüfung zum Fix.

## Implementation Details

1. **Katalog (`metric_catalog.py`):** neue Primitive `metric_id_for_field_direction(field, direction, *, _registry=None) -> str`, strikt wie bisher `_resolve_metric_id`: eindeutiges Feld liefert die ID; mehrdeutig wählt die Metrik per cmp (`decrease` -> „unter“, sonst „über“); unbekanntes Feld -> `KeyError`; mehrdeutig ohne cmp-Treffer -> `ValueError`. `metric_and_aggregation_for_field` bleibt unverändert richtungsblind (Kanalpfad/Protokoll, ADR-0077), fail-soft mit `None`.
2. **Renderer (`project.py`):** `_resolve_metric_id(field, direction)` bleibt als dünner Verweis mit identischem Verhalten und Namen (importiert von `alert_test_service.py` und vier Tests; `alert_test_service.py` wird NICHT geändert). `_metric_id_of` bleibt mit der Ampel-Sonderregel (`art` gesetzt und `temp_min_c` -> immer `decrease`).
3. **Fail-soft je Ereignis:** in `to_alert_message` und `to_multi_point_alert_message` wird ein Δ-Ereignis, dessen `_metric_id_of` mit `KeyError`/`ValueError` scheitert, ausgelassen und per `logger.warning` protokolliert. Übrige Ereignisse und die Texte bekannter Felder bleiben byte-identisch. Der Renderer selbst wirft bei leerer Nachricht nicht neu; die Leer-Entscheidung trifft der Sender.
4. **Leer-Prüfung Trip-Pfad (`send_deviation_alert`):** Nach `to_alert_message` gilt: ohne Δ-Ereignisse und ohne Beginn-Verschiebungen wird nicht über `_dispatch_alert_message` gerendert. Mit amtlichen Warnungen (`official_notices`, Paare `(alert, segment_ids)`) geht die Zustellung über `send_official_alert` (Format der `notices` ist dasselbe wie im bestehenden Aufrufer in `trip_alert.py`; `segment_km` wie dort über `measured_segment_km` der Wetter-Segmente). Ohne amtliche Warnung: nichts senden, Warn-Log, Rückgabe einer `NotificationResult` mit `sent=False` und ohne Kanäle.
5. **Leer-Prüfung Orts-Pfad (`send_multi_location_deviation_alert`):** Sendestelle ist `NotificationService.send_multi_location_deviation_alert` (Aufrufer `compare_alert.py:504`; `build_deviation_message` in `alert_channel_texts.py` ruft `to_multi_point_alert_message` und wird auch von der Alarm-Vorschau genutzt, deshalb sitzt die Prüfung am Sender). Dieser Pfad trägt KEINE amtlichen Warnungen (kein `official_notices`-Parameter; amtliche Orts-Warnungen laufen getrennt über `send_multi_location_official_alert`). Daher gilt: bleiben nach dem Überspringen weder Ereignisse noch Beginn-Verschiebungen übrig, wird nichts versendet, Warn-Log, `sent=False`, kein Absturz.
6. **Doku:** `docs/specs/modules/alert_metric_channels.md` Zeile 90 und Implementation Details (S2) Punkt 6 werden als „abgelöst durch #2408“ markiert (Renderer löst richtungsbewusst über die Katalog-Primitive auf; kein zweiter Rückwärts-Lookup im Renderer, aber auch keine Umetikettierung). ADR-0077 (`docs/adr/0077-metrik-genaue-kanal-schicht-als-top-level-map.md`) erhält einen Nachtrag: „Renderer löst richtungsbewusst auf, Kanalpfad bleibt richtungsblind“. Kein neues ADR, da ADR-0077 `temp_min_c => temperature` nur für den Kanalpfad festlegt.

## Expected Behavior

- **Input:** `WeatherChange`-Listen mit bekannten und/oder unbekannten `metric`-Feldern, optional amtliche Warnungen.
- **Output:** Alarm-Nachricht mit allen auflösbaren Ereignissen; unauflösbare werden ausgelassen. Kältealarm bleibt `temperature_cold`, Tageshoch `temperature`.
- **Side effects:** Warn-Log je ausgelassenem Ereignis und bei unterdrücktem Leer-Versand. Keine leere Mail, kein Totalausfall, keine Änderung an gespeicherten Daten.

## Test Plan

### Automated Tests (TDD RED) — `tests/tdd/test_2408_*.py`

Kern-Schicht, deterministisch, ohne Netz; keine Mocks, die nur die eigene Annahme spiegeln. Unbekannte Felder entstehen als `WeatherChange(metric="gibt_es_nicht")` direkt (legitimer Testweg, keine Katalog-Verfälschung); Katalog-Varianten über den `_registry`-Seam.

- [ ] Test 1: GIVEN `temp_min_c` WHEN `decrease` / `increase` THEN `temperature_cold` / `temperature`; eindeutige Felder unverändert
- [ ] Test 2: GIVEN unbekanntes Feld WHEN strikte Primitive THEN `KeyError`; GIVEN mehrdeutiges Feld ohne cmp-Treffer (via `_registry`) THEN `ValueError`
- [ ] Test 3: GIVEN ein bekanntes und ein unbekanntes Ereignis WHEN `to_alert_message` THEN genau das bekannte Ereignis, Text byte-identisch zum Lauf ohne das unbekannte
- [ ] Test 4: dasselbe für `to_multi_point_alert_message`
- [ ] Test 5: GIVEN nur unbekannte Δ-Ereignisse und eine amtliche Warnung WHEN `send_deviation_alert` THEN amtliche Warnung kommt im Mail-Sink an
- [ ] Test 6: GIVEN nur unbekannte Δ-Ereignisse ohne amtliche Warnung THEN nichts im Sink, `sent=False`, kein Absturz
- [ ] Test 7: GIVEN nur unbekannte Ereignisse WHEN `send_multi_location_deviation_alert` THEN nichts versendet, kein Absturz
- [ ] Test 8: GIVEN Ampel-Ereignis auf `temp_min_c` THEN Kälteseite (#2793 S2b), auch bei `increase`-Entwarnung

### Nachweis-Pflichten

- **Renderer-Mail-Gate:** Änderung an `project.py` verlangt vor „E2E bestanden“ einen frischen Lauf von `radar_alert_mail_validator.py` gegen eine echt zugestellte Staging-Mail im Stalwart-Test-Postfach (`gregor-test@henemm.com`), kein Mock, kein Gmail.
- **Mutations-Gegenprobe** (String-Ersetzung mit externer Sicherungskopie, nie `git checkout/stash/reset`): (a) Richtungsauflösung entfernen => der #3026-Test wird rot; (b) Überspringen im Renderer entfernen => Test 3/4 rot; (c) Leer-Prüfung in `send_deviation_alert` bzw. `send_multi_location_deviation_alert` entfernen => Test 5/6/7 rot.

## Acceptance Criteria

- **AC-1:** Given das mehrdeutige Feld `temp_min_c` und eindeutige Felder wie `wind_max_kmh` / When die richtungsbewusste Katalog-Primitive mit `decrease` bzw. `increase` aufgerufen wird / Then liefert `decrease` die Kälte-Metrik `temperature_cold` (cmp „unter“), `increase` die Metrik `temperature` (cmp „über“) und eindeutige Felder ihre einzige Metrik unverändert; `_resolve_metric_id` in `project.py` bleibt als Verweis mit gleichem Verhalten bestehen.
  - Test: Aufruf der Primitive und des Verweises für beide Richtungen und ein eindeutiges Feld; Ergebnisse identisch zum bisherigen Verhalten.

- **AC-9:** Given ein unbekanntes Feld oder ein (per `_registry`-Seam erzeugtes) mehrdeutiges Feld ohne cmp-Treffer / When die strikte Primitive aufgerufen wird / Then entsteht ein definierter Fehler (`KeyError` bei unbekannt, `ValueError` bei mehrdeutig ohne cmp), kein stiller Fallback.
  - Test: beide Fehlerfälle werden mit dem erwarteten Fehlertyp ausgelöst; der richtungsblinde `metric_and_aggregation_for_field` liefert weiter `None` mit Warn-Log.

- **AC-2:** Given ein Trip-Alarm mit einem bekannten und einem unbekannten Δ-Ereignis (`WeatherChange(metric="gibt_es_nicht")`) / When `to_alert_message` rendert / Then enthält die Nachricht genau das bekannte Ereignis, das unbekannte wird mit Warn-Log ausgelassen und der Text des bekannten Feldes ist byte-identisch zur Nachricht ohne das unbekannte Ereignis.
  - Test: Vergleich beider Nachrichten (Ereignisliste und gerenderte Texte aller vier Kanäle) sowie Log-Eintrag.

- **AC-3:** Given ein Orts-/Compare-Alarm mit einem bekannten und einem unbekannten Δ-Ereignis / When `to_multi_point_alert_message` rendert / Then wird das unbekannte Ereignis ausgelassen (Warn-Log), die übrigen Ereignisse und Texte bekannter Felder bleiben unverändert.
  - Test: wie AC-2 für den Mehr-Orte-Pfad, inklusive eines Orts, dessen sämtliche Ereignisse bekannt sind (byte-identisch).

- **AC-4:** Given ein Trip-Alarm, dessen Δ-Ereignisse alle unauflösbar sind, ohne Beginn-Verschiebungen, aber mit einer amtlichen Warnung / When `send_deviation_alert` versendet / Then wird die amtliche Warnung über `send_official_alert` an die konfigurierten Kanäle zugestellt und es entsteht kein Absturz.
  - Test: echte `user_id`, Mail-Sink erhält die amtliche Warnung; das Ergebnis meldet Zustellung.

- **AC-5:** Given ein Trip-Alarm, dessen Δ-Ereignisse alle unauflösbar sind, ohne Beginn-Verschiebungen und ohne amtliche Warnung / When `send_deviation_alert` versendet / Then wird nichts versendet (keine leere Mail), es gibt keinen Absturz, ein Warn-Log wird geschrieben und das Ergebnis lautet „nicht gesendet“ (`sent=False`).
  - Test: Mail-Sink bleibt leer, Ergebnis `sent=False`, kein `ValueError`.

- **AC-6:** Given ein Orts-Alarm im Compare-Pfad (Sendestelle `send_multi_location_deviation_alert`, der keine amtlichen Warnungen mitführt), dessen sämtliche Ereignisse unauflösbar sind / When der Alarm versendet werden soll / Then wird nichts versendet, es gibt keinen Absturz und das Ergebnis lautet „nicht gesendet“; sind andere Orte des Bündels auflösbar, wird der Alarm mit ihnen versendet.
  - Test: Bündel mit nur unbekanntem Feld -> Sink leer, `sent=False`; Bündel mit einem bekannten und einem unbekannten Ort-Ereignis -> Mail kommt an.

- **AC-7:** Given ein Ampel-Ereignis auf `temp_min_c` (auch die Entwarnung mit steigendem Wert) / When der Renderer die Metrik auflöst / Then bleibt es bei der Kälteseite (`temperature_cold`, #2793 S2b), unabhängig von der Richtung.
  - Test: bestehender Ampel-Test bleibt grün; zusätzlich Entwarnung mit `increase` liefert `temperature_cold`.

- **AC-8:** Given die Doku-Stellen zu „Weg (i)“ / When #2408 umgesetzt ist / Then ist `alert_metric_channels.md` (Zeile 90 und Implementation Details (S2) Punkt 6) als „abgelöst durch #2408“ gekennzeichnet und ADR-0077 trägt den Nachtrag „Renderer löst richtungsbewusst auf, Kanalpfad bleibt richtungsblind“.
  - Test: `# doc-compliance-test` (Ausnahme Dateiinhalt-Check, da reine Doku-Konsistenz); Verhaltensnachweise stehen in AC-1 bis AC-7. `tests/test_adr_index_drift.py` bleibt grün.

## Definition of Done

- Alle ACs durch Tests grün belegt; neue Tests vorher rot nachgewiesen.
- Bestehende Tests zur Richtungsauflösung (#3026), Testalarm (#3462) und Alarm-Renderern bleiben grün; Alarmtexte bekannter Felder byte-identisch.
- Adversary-Verdict VERIFIED inkl. Mutations-Gegenprobe (Richtung, Auslassen, Leer-Prüfung).
- Renderer-Mail-Gate: `radar_alert_mail_validator.py` frisch grün gegen echt zugestellte Staging-Mail.
- PR mit allen CI-Checks grün gemergt, Prod-Deploy + Selftest Exit 0, Issue #2408 mit Ergebnis-Kommentar geschlossen.

## Known Limitations

- Ein unbekanntes Feld ist nur bei Katalog-Drift erreichbar (neues Feld im Detektor ohne Katalog-Eintrag); es ist ein Robustheits-, kein Alltagsfehler. Das Auslassen ist bewusst still für den Nutzer (nur Log); der Katalog-Drift-Fehler bleibt für Betreiber im Log sichtbar.
- Amtliche Orts-Warnungen reisen im Deviation-Alert des Orts-Pfads nicht mit; das ist Bestand und wird nicht verändert.
- Der Preview-Endpoint validiert Metriken bereits vorher (422); unverändert.

**Scope-Grenzen (hart):** höchstens 5 Produktivdateien, ±250 LoC, Funktionen höchstens 50 LoC. NICHT geändert werden `src/services/alert_test_service.py`, der richtungsblinde `metric_and_aggregation_for_field` und der Kanalpfad (`alert_channels.py`, `alert_log.py`). Keine neuen AppStorage-/Daten-Schlüssel, keine Permissions, keine Audio-Dateien.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue; Nachtrag zu ADR-0077
- **Rationale:** ADR-0077 legt `temp_min_c => temperature` nur für den Kanalpfad fest; der Renderer-Text braucht die Richtung. Das ist eine Ergänzung, kein Widerspruch (kein stilles Rückgängigmachen, daher kein „Abgelöst durch“).

## Changelog

- 2026-11-30: Initial spec created (Issue #2408; löst Spec-Entscheidung „Weg (i)“ aus `alert_metric_channels.md` ab)
