# Context: fix-3120-delta-alarm-tz (Issue #3120)

## Request Summary

Der Abweichungs-Alarm (Δ) des Ortsvergleichs leitet seine Zeitzone in Versand und Vorschau
per `tz_for_coords` aus den Koordinaten ab und ignoriert ein am Ort gesetztes
`SavedLocation.timezone`. Radar- und amtliche Alarme des Ortsvergleichs nutzen bereits den
EINEN Aufloeser `resolve_location_tz()` (#1378 E3, #1402). Ziel: Δ-Alarm angleichen.
Nebenbefund aus #2986 (dort bewusst ausgeklammert, Spec `alert_channel_texts.md` Z. 83).

## Root Cause (belegt)

1. `src/services/alert_channel_texts.py:69-71` — `build_deviation_message()` bildet
   `tz = tz_for_coords(first.lat, first.lon)` aus dem Wetterpunkt `groups[0][2]`; der Ort
   selbst (mit `.timezone`) ist dort gar nicht bekannt. Gemeinsamer Baustein fuer Versand
   (`notification_service.py:1370`) und Vorschau (`compare_alert_preview_service.py:135`).
2. `src/services/compare_alert.py:499-503` — `reference_at` (Fusszeile „Vergleichsbasis“)
   formatiert mit `tz_for_coords(first_loc.lat, first_loc.lon)`, obwohl `first_loc`
   (SavedLocation) vorliegt.

Zum Vergleich korrekt: `build_onset_message()` (`alert_channel_texts.py:80-92`):
`tz`-Override > `resolve_location_tz(erster Ort)` > UTC.

## Related Files

| Datei | Rolle |
|---|---|
| `src/services/alert_channel_texts.py` | `build_deviation_message` (Zeitzone bilden) |
| `src/services/notification_service.py:1321-1400` | `send_multi_location_deviation_alert` (Versand) |
| `src/services/compare_alert.py:484-503` | Versand-Aufrufer, kennt `group[0]["loc"]`, bildet `reference_at` |
| `src/services/compare_alert_preview_service.py:112-140` | Vorschau, kennt `all_locations[ordered[0]]` |
| `src/utils/timezone.py:56-91` | `resolve_location_tz`, `location_tz`, `first_resolvable_tz` |
| `src/app/user.py:49ff` | `SavedLocation.timezone: Optional[str]` |

## Existing Patterns

- `build_onset_message(..., tz=None)`: optionaler Override, sonst `resolve_location_tz(ort)`.
- Amtlicher Ortsvergleich-Alarm: `resolve_location_tz(first_loc) or UTC`.
- „Erster Ort“ des Δ-Alarms = erster Ort der Buendel-Gruppe (Versand) bzw. `ordered[0]`
  (Vorschau) — identisch zu `groups[0]` heute; daran aendert sich nichts.

## Analyse / Loesungsansatz (Summe 1: Kontext + Analyse kombiniert)

- `build_deviation_message` bekommt optionalen `tz`-Parameter (analog Onset). Reihenfolge:
  `tz` > `tz_for_coords(Punkt)` (bisheriges Verhalten als Rueckfall).
- Versand: `compare_alert.py` bildet einmal `first_tz = resolve_location_tz(first_loc) or
  tz_for_coords(first_loc.lat, first_loc.lon)`, nutzt sie fuer `reference_at` und reicht sie
  als neuen Keyword-Parameter `tz` an `send_multi_location_deviation_alert` → `build_deviation_message`.
- Vorschau: `tz=resolve_location_tz(all_locations[ordered[0]])` (None → Rueckfall wie bisher).
- Ohne gesetztes `.timezone` bleibt das Verhalten byte-gleich (resolve faellt auf dieselben
  Koordinaten zurueck; Koordinaten→UTC-Sonderfall faellt ueber `tz_for_coords` wieder auf UTC).
- Scope: 4 Quelldateien, ~25 LoC, plus Tests. Kein Datenmodell-, Kanal- oder API-Wechsel.

## Dependencies / Dependents

- `plan_telegram(..., tz=tz)` in der Vorschau nutzt das zurueckgegebene `tz` → wirkt mit.
- `_dispatch_alert_message(alert_tz=...)` im Versand → SMS/Telegram/Mail/Premium-SMS-Zeiten.
- Trip-Δ-Alarm (`notification_service.py:1222`, Segment-Startpunkt) ist NICHT betroffen (Trip
  hat keine Orts-Zeitzone) — nicht anfassen.

## Existing Specs

- `docs/specs/modules/alert_channel_texts.md` (Z. 83-85 dokumentieren den Ist-Stand; nach Fix anpassen).

## Risks

- Paritaet Vorschau = Versand (`tests/tdd/test_alert_preview_compare_paritaet.py`) muss gruen bleiben.
- Bestehende Tests, die `send_multi_location_deviation_alert` positional aufrufen: neuer Parameter
  nur als Keyword mit Default `None`.
- Test-Nachweis aus Nutzersicht: Ort mit Koordinaten in Europa/Vienna, `timezone="America/New_York"`
  → Zeitangaben in SMS/Mail des Δ-Alarms (Versand UND Vorschau) in New-York-Zeit.

## Analysis

**Type:** Bugfix (kleine Verhaltensaenderung, bewusst aus #2986 ausgeklammert)

**Affected Files (Change Type):**

| Datei | Change | Was |
|---|---|---|
| `src/services/alert_channel_texts.py` | MODIFY | `build_deviation_message(..., tz=None)`: `tz or tz_for_coords(punkt)` |
| `src/services/notification_service.py` | MODIFY | `send_multi_location_deviation_alert(..., *, tz=None)` reicht an `build_deviation_message` |
| `src/services/compare_alert.py` | MODIFY | `first_tz = resolve_location_tz(first_loc) or tz_for_coords(first_loc.lat, first_loc.lon)` EINMAL je Buendel-Gruppe; fuer `reference_at` UND `tz=` (auch wenn `anchor_fetched_at` None) |
| `src/services/compare_alert_preview_service.py` | MODIFY | `tz=resolve_location_tz(all_locations[ordered[0]])` |
| `src/services/alert_test_service.py` | MODIFY | Test-Alarm (`_vergleich_senden`, Z. 285): `tz=resolve_location_tz(orte[0])` — sonst Test-Alarm ≠ echter Alarm (Befund Plan-Agent) |
| `docs/specs/modules/alert_channel_texts.md` | MODIFY | AC-8 (Z. 135-136) und Known Limitations (Z. 140) sowie Z. 83 umschreiben: Δ nutzt jetzt `resolve_location_tz` |
| `tests/tdd/test_3120_delta_alarm_ortszeitzone.py` | CREATE | RED-Test aus Nutzersicht |

**Scope/Risk:** 5 Quelldateien, ~30 LoC + Spec + 1 Testdatei. Risiko niedrig: ohne gesetztes `.timezone` byte-gleich (Rueckfall auf dieselben Koordinaten); ungueltiger Zonenname faengt `resolve_location_tz` ab.

**Technical Approach (Variante A, empfohlen):** keyword-only `tz`-Parameter mit Default `None` (Muster `build_onset_message`). Verworfen: B (SavedLocation in `groups`-Tupel — bricht viele Tests, `groups` wird von `plan_telegram`/`_project` mitbenutzt), C (Aufloesung aus `entities` im Versand — dort nur Wetterpunkt bzw. im Test-Alarm-Rueckfall der Ort selbst, fragil). Die Zone wird vom selben Ort aufgeloest, der `groups[0]` bildet (Versand `group[0]["loc"]`, Vorschau `ordered[0]`, Test-Alarm `orte[0]`).

**RED-Test-Plan:** Ort mit Wiener Koordinaten und `timezone="America/New_York"`, feste Zeiten. Pruefen: Δ-Alarm-SMS und Mail (Versand), Vorschau-Kanaltexte und Test-Alarm zeigen New-York-Ortszeit (Stundenzeilen, Stand, Vergleichsbasis); Versand = Vorschau. Kontrolle ohne `.timezone` → Wiener Zeit. Vorbilder: `tests/tdd/test_alert_preview_compare_paritaet.py`, `tests/tdd/test_alarmvorschau_versandbaustein.py`.

**Regression-Schutznetz:** `test_s1c4a_vorbau_byte_gleich.py`, `test_alert_preview_compare_paritaet.py`, `test_alert_reference_timestamp.py`, `test_compare_alert_channel_delivery.py`, `test_compare_alert_telegram_per_location.py`, `test_alert_hour_rows.py`, `test_compare_channel_anchor_delivery.py`, `tests/unit/test_compare_alert_premium_sms.py`, `test_alarmvorschau_versandbaustein.py`.

**Dependencies:** `plan_telegram` und `_dispatch_alert_message` nehmen die zurueckgegebene Zone → automatisch mit abgedeckt. Trip-Δ-Pfad (`notification_service.py:1222`) unberuehrt.

**Nebenbefund (nicht in Scope):** `compare_official_alert.py:581` (`_day_window_end`, Tagesfenster des amtlichen Ortsvergleich-Alarms) nutzt ebenfalls `tz_for_coords(loc)` → als Nebenbefund melden (#1199).

**Open Questions:** keine (Produktverhalten folgt der PO-Entscheidung #1378 E3: EIN Aufloeser fuer alle Orts-Zeitzonen).
