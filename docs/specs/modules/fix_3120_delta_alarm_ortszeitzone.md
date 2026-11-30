---
entity_id: fix_3120_delta_alarm_ortszeitzone
type: bugfix
created: 2026-11-30
updated: 2026-11-30
status: draft
version: "1.0"
workflow: fix-3120-delta-alarm-tz
tags: [alert, ortsvergleich, zeitzone, delta-alarm]
---

# Δ-Alarm Ortsvergleich: Zeitzone aus Ort-Einstellung (Issue #3120)

## Approval

- [ ] Approved

## Purpose

Der Abweichungs-Alarm (Δ) des Ortsvergleichs zeigt seine Uhrzeiten heute in der Zeitzone, die aus den Koordinaten abgeleitet wird, und ignoriert die am Ort eingestellte Zeitzone (`SavedLocation.timezone`). Radar- und amtliche Alarme nutzen dafuer bereits den einen Aufloeser `resolve_location_tz` (#1378 E3); der Δ-Alarm wird daran angeglichen, damit alle Alarmarten desselben Ortes dieselbe Ortszeit zeigen.

## Source

- **File:** `src/services/alert_channel_texts.py`
- **Identifier:** `build_deviation_message` (Zeitzone bilden); Aufrufer `send_multi_location_deviation_alert` (`src/services/notification_service.py`), `src/services/compare_alert.py`, `src/services/compare_alert_preview_service.py`, `src/services/alert_test_service.py` (`_vergleich_senden`)

> **Schicht:** ausschliesslich Python-Core (`src/services/`). Kein Frontend-, Go-API- oder Datenmodell-Anteil.

> **Querschnitts-Pruefpunkte:**
> - **Trip/Ortsvergleich-Teilung:** Der Trip-Δ-Alarm (`notification_service.py` Segment-Startpunkt) hat keine Orts-Zeitzone und bleibt unberuehrt. Es entsteht keine neue Komponente mit Pendant.
> - **Mandantentrennung:** Es werden keine Nutzerdaten bewegt oder gespeichert, `user_id` und alle Pfade bleiben unveraendert. Nur die Formatierung von Uhrzeiten aendert sich. Ein Zwei-Nutzer-Test ist daher nicht noetig.
> - **Kanaele:** SMS, E-Mail, Telegram und Premium-SMS teilen sich `alert_tz` aus `_dispatch_alert_message` und sind damit alle abgedeckt (gleicher Inhalt, kanalgerechte Form).

## Estimated Scope

- **LoC:** ~30 (Quellcode) plus Tests und Spec-Anpassung
- **Files:** 5 Quelldateien + 1 Testdatei + 1 Spec-Anpassung
- **Effort:** low

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `utils.timezone.resolve_location_tz` | function | EIN Aufloeser fuer die Orts-Zeitzone (faengt ungueltige Namen ab) |
| `utils.timezone.tz_for_coords` | function | Rueckfall, wenn keine Orts-Zeitzone gesetzt ist |
| `app.user.SavedLocation.timezone` | field | Optionale Orts-Zeitzone (`Optional[str]`) |
| `services.alert_channel_texts.build_onset_message` | function | Vorbild fuer den `tz`-Override |
| `services.notification_service._dispatch_alert_message` | function | Verteilt `alert_tz` auf SMS, Mail, Telegram, Premium-SMS |
| `services.alert_channel_texts.plan_telegram` | function | Nutzt die zurueckgegebene Zone in der Vorschau |

## Implementation Details

Variante A (Muster `build_onset_message`): `build_deviation_message(..., tz=None)` und `send_multi_location_deviation_alert(..., *, tz=None)` erhalten einen keyword-only Parameter `tz` mit Default `None`. Reihenfolge in `build_deviation_message`: `tz` > `tz_for_coords(Punkt von groups[0])` (bisheriges Verhalten als Rueckfall). Bestehende positionale Aufrufe bleiben gueltig.

Aufrufer loesen die Zone vom selben Ort auf, der `groups[0]` bildet:

- Versand (`compare_alert.py`): einmal je Buendel-Gruppe `first_tz = resolve_location_tz(first_loc) or tz_for_coords(first_loc.lat, first_loc.lon)`; dieselbe Zone fuer `reference_at` („Vergleichsbasis") UND als `tz=` an `send_multi_location_deviation_alert` (auch wenn `anchor_fetched_at` None ist).
- Vorschau (`compare_alert_preview_service.py`): `tz=resolve_location_tz(all_locations[ordered[0]])`; `None` faellt auf Koordinaten zurueck.
- Test-Alarm (`alert_test_service.py`, `_vergleich_senden`): `tz=resolve_location_tz(orte[0])`, damit Test-Alarm = echter Alarm.

Ohne gesetztes `.timezone` faellt alles auf dieselben Koordinaten zurueck: Ausgabe byte-gleich wie vorher. Verworfen: Variante B (SavedLocation in `groups`-Tupel, bricht viele Tests) und C (Aufloesung aus `entities`, fragil).

## Expected Behavior

- **Input:** Ortsvergleich-Δ-Alarm (Versand, Vorschau, Test-Alarm) fuer einen Ort mit oder ohne `SavedLocation.timezone`.
- **Output:** Alle Uhrzeiten (Stundenzeilen, „Stand", „Vergleichsbasis") in der Orts-Zeitzone, sonst in der Koordinaten-Zone.
- **Side effects:** keine; keine Speicherung, keine Datenmigration, keine neuen Permissions oder AppStorage-Keys.

## Test Plan

### Automated Tests (TDD RED)

Neue Datei `tests/tdd/test_3120_delta_alarm_ortszeitzone.py`. Keine `Mock()`/`patch()`/`MagicMock`: echte `SavedLocation`-Objekte mit Wiener Koordinaten und `timezone="America/New_York"`, feste Zeiten, die echten Render-Pfade. Vorbilder: `tests/tdd/test_alert_preview_compare_paritaet.py`, `tests/tdd/test_alarmvorschau_versandbaustein.py`.

- [ ] Test 1: GIVEN Ort mit `timezone="America/New_York"` / WHEN Δ-Alarm-Versand rendert (SMS, Mail, Telegram, Premium-SMS; zugestellte Texte ueber die echten lokalen Kanal-Senken) / THEN jeder der vier Kanaltexte zeigt Stundenzeilen, „Stand" und (wo der Kanal sie fuehrt) „Vergleichsbasis" in New-York-Zeit, nicht in Wiener Zeit.
- [ ] Test 2: GIVEN dieselbe Konstellation / WHEN Vorschau-Kanaltexte gebaut werden / THEN identische Zeiten wie im Versand.
- [ ] Test 3: GIVEN dieselbe Konstellation / WHEN Test-Alarm (`alert_test_service`) laeuft / THEN gleiche Zone wie echter Alarm.
- [ ] Test 4: GIVEN Ort ohne `timezone` / WHEN Versand und Vorschau rendern / THEN Wiener Zeit, Ausgabe unveraendert.
- [ ] Test 5: GIVEN `timezone="Kein/Gueltig"` / WHEN Δ-Alarm rendert / THEN Rueckfall auf Koordinaten, kein Fehler.
- [ ] Test 6: GIVEN Trip-Δ-Alarm / WHEN gerendert / THEN weiterhin Zeit aus Segment-Koordinaten.

Regression-Schutznetz (muss gruen bleiben): `test_s1c4a_vorbau_byte_gleich.py`, `test_alert_preview_compare_paritaet.py`, `test_alert_reference_timestamp.py`, `test_compare_alert_channel_delivery.py`, `test_compare_alert_telegram_per_location.py`, `test_alert_hour_rows.py`, `test_compare_channel_anchor_delivery.py`, `tests/unit/test_compare_alert_premium_sms.py`, `test_alarmvorschau_versandbaustein.py`.

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/services/alert_channel_texts.py` | MODIFY | `build_deviation_message(..., tz=None)`: `tz or tz_for_coords(Punkt)` |
| `src/services/notification_service.py` | MODIFY | `send_multi_location_deviation_alert(..., *, tz=None)` reicht `tz` durch |
| `src/services/compare_alert.py` | MODIFY | `first_tz` einmal je Gruppe; fuer `reference_at` und `tz=` |
| `src/services/compare_alert_preview_service.py` | MODIFY | `tz=resolve_location_tz(all_locations[ordered[0]])` |
| `src/services/alert_test_service.py` | MODIFY | Test-Alarm `tz=resolve_location_tz(orte[0])` |
| `docs/specs/modules/alert_channel_texts.md` | MODIFY | AC-8 (Z. ~135-136), Z. ~83 und Known Limitations (Z. ~140) auf neues Verhalten umschreiben: Δ nutzt `resolve_location_tz` |
| `tests/tdd/test_3120_delta_alarm_ortszeitzone.py` | CREATE | RED-Tests aus Nutzersicht |

### Estimated Changes

- Files: 7 (5 Quellcode, 1 Spec, 1 Test)
- LoC: +~30/-~3 Quellcode, plus Test und Spec-Text

## Acceptance Criteria

- **AC-1:** Given ein Ort mit Wiener Koordinaten und gesetzter Orts-Zeitzone America/New_York / When der Δ-Alarm des Ortsvergleichs versendet wird / Then zeigen SMS, E-Mail, Telegram und Premium-SMS alle Uhrzeiten einschliesslich „Stand" und „Vergleichsbasis" in New-York-Ortszeit.
  - Test: Echter Render-Pfad des Versands mit festen Zeiten; die tatsaechlich zugestellten Texte aller vier Kanaele (SMS, E-Mail, Telegram, Premium-SMS) enthalten je die New-York-Stunden und nicht die Wiener.

- **AC-2:** Given derselbe Ort mit gesetzter Orts-Zeitzone / When die Alarmvorschau des Ortsvergleichs erzeugt wird / Then zeigen die Vorschau-Kanaltexte dieselben Uhrzeiten wie der echte Versand.
  - Test: Vorschau und Versand mit identischen Eingaben rendern; die Zeitangaben beider Texte stimmen ueberein (Paritaet).

- **AC-3:** Given derselbe Ort mit gesetzter Orts-Zeitzone / When ein Test-Alarm des Ortsvergleichs ausgeloest wird / Then verwendet der Test-Alarm dieselbe Orts-Zeitzone wie der echte Alarm.
  - Test: Test-Alarm ueber `alert_test_service` mit echtem Ort; die Uhrzeiten entsprechen der New-York-Zeit des echten Alarms.

- **AC-4:** Given ein Ort ohne gesetzte Orts-Zeitzone / When Δ-Alarm (Versand, Vorschau, Test-Alarm) gerendert wird / Then bleibt die Ausgabe unveraendert in der aus den Koordinaten abgeleiteten Zeit, byte-gleich zum bisherigen Ergebnis.
  - Test: Kontrolllauf ohne `timezone` zeigt Wiener Zeit; das bestehende Schutznetz (`test_s1c4a_vorbau_byte_gleich.py`) bleibt gruen.

- **AC-5:** Given ein Ort mit ungueltiger Zeitzonen-Angabe / When der Δ-Alarm gerendert wird / Then faellt die Zeit auf die Koordinaten-Zone zurueck und der Alarm wird ohne Fehler erzeugt.
  - Test: Ort mit `timezone="Kein/Gueltig"`; Render laeuft durch und zeigt Wiener Zeit.

- **AC-6:** Given ein Trip mit Δ-Alarm / When der Trip-Δ-Alarm gerendert wird / Then bleibt sein Verhalten unveraendert (Zeit aus Segment-Koordinaten, keine Orts-Zeitzone).
  - Test: Trip-Δ-Alarm-Render vor und nach der Aenderung identisch (bestehende Trip-Alarm-Tests gruen).

## Definition of Done

- Alle Acceptance Criteria AC-1 bis AC-6 durch Kern-Tests belegt; AC-1 bis AC-3 vorher rot aus Nutzersicht (Zeitangaben im Alarmtext), danach gruen.
- Regressions-Schutznetz (Paritaet Vorschau = Versand, byte-gleicher Vorbau, Referenzzeitpunkt, Kanal-Zustellung) gruen.
- Adversary mit Mutations-Gegenprobe: Weglassen der Orts-Zeitzone in Versand, Vorschau oder Test-Alarm wird von einem Test gefangen.
- `docs/specs/modules/alert_channel_texts.md` (AC-8, Known Limitations) an das neue Verhalten angepasst.
- Auf Staging laeuft der Ortsvergleich-Abweichungs-Alarm ohne Fehler im Log; Prod-Selftest Exit 0.

## Known Limitations

- Mandantentrennung: keine Datenbewegung, `user_id` unveraendert; kein Zwei-Nutzer-Test noetig.
- Nebenbefund, ausserhalb dieses Fixes (Meldung als Nebenbefund #1199): `src/services/compare_official_alert.py:581` (`_day_window_end`, Tagesfenster des amtlichen Ortsvergleich-Alarms) nutzt ebenfalls `tz_for_coords(loc)` statt `resolve_location_tz`.
- Die Spec `alert_channel_texts.md` (AC-8, Z. ~83, Known Limitations Z. ~140) beschreibt heute den Ist-Stand `tz_for_coords` und wird mit diesem Fix angepasst.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Folgt der bestehenden PO-Entscheidung #1378 E3 (EIN Aufloeser fuer Orts-Zeitzonen); es entsteht keine neue Entscheidungsflaeche.

## Changelog

- 2026-11-30: Initial spec created (Issue #3120)
