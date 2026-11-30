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

**Nachtrag Phase 6 (2026-11-30):** Die Umsetzung hat zwei weitere Ursachen gefunden, ohne die AC-1 bis AC-3 nicht erfuellbar sind:
1. **Python-Ablage verliert die Orts-Zeitzone.** `load_all_locations` (`src/app/loader.py`) liest `timezone` nicht ein, `save_location` schreibt sie nicht. Go schreibt das Feld (`internal/model/location.go`, `json:"timezone,omitempty"`). Damit ist `SavedLocation.timezone` in Python immer `None`, bei jedem Ortsvergleich-Alarm (auch Radar und amtliche Warnung, die den Aufloeser schon nutzen).
2. **Stundenzeilen nutzen die Zone des frischen Wetterpunkts.** `to_multi_point_alert_message` (`src/output/renderers/alert/project.py`) bildet je Gruppe `_tz_for_location(point, tz)`. `point` ist der `PointWeatherData` ohne `.timezone`, also gewinnen die Koordinaten, und das Buendel-`tz` ist nur Rueckfall. Ein Buendel mit mehreren Orten braucht ausserdem je Ort eine eigene Zone.

## Source

- **File:** `src/services/alert_channel_texts.py`
- **Identifier:** `build_deviation_message` (Zeitzone bilden); Aufrufer `send_multi_location_deviation_alert` (`src/services/notification_service.py`), `src/services/compare_alert.py`, `src/services/compare_alert_preview_service.py`, `src/services/alert_test_service.py` (`_vergleich_senden`)

> **Nachtrag Phase 6:** zusaetzlich `src/app/loader.py` (`load_all_locations`, `save_location`) und `src/output/renderers/alert/project.py` (`to_multi_point_alert_message`); in `alert_channel_texts.py` ausserdem `plan_telegram`/`_group_bubble`, in `notification_service.py` `_dispatch_alert_message`.

> **Schicht:** ausschliesslich Python-Core (`src/app/`, `src/services/`, `src/output/`). Kein Frontend- oder Go-API-Anteil; das Datenfeld `timezone` existiert bereits (Go und `SavedLocation`).

> **Querschnitts-Pruefpunkte:**
> - **Trip/Ortsvergleich-Teilung:** Der Trip-Δ-Alarm (`notification_service.py` Segment-Startpunkt) hat keine Orts-Zeitzone und bleibt unberuehrt. Es entsteht keine neue Komponente mit Pendant.
> - **Mandantentrennung:** Der Nachtrag aendert Laden und Speichern der Ort-Dateien unter `data/users/<user_id>/locations/` (`load_all_locations`, `save_location`). `user_id` bleibt Pflichtparameter aus dem Aufrufer, Pfadbildung unveraendert, kein Fallback auf `"default"`. AC-7 wird mit **zwei verschiedenen Nutzern** getestet (Zeitzone von Nutzer A taucht bei Nutzer B nicht auf). `save_location` arbeitet Read-Modify-Write fuer `timezone` (#102).
> - **Kanaele:** SMS, E-Mail, Telegram und Premium-SMS teilen sich `alert_tz` aus `_dispatch_alert_message` und sind damit alle abgedeckt (gleicher Inhalt, kanalgerechte Form).

## Estimated Scope

- **LoC:** ~80 (Quellcode) plus Tests und Spec-Anpassung
- **Files:** 7 Quelldateien + 1 Testdatei + 1 Spec-Anpassung (Nachtrag Phase 6)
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

Ergaenzung (Nachtrag Phase 6):

- **Ablage (`src/app/loader.py`):** `load_all_locations` setzt `timezone=data.get("timezone")`. `save_location` schreibt `timezone` nur, wenn gesetzt (`omitempty` wie Go); eine vorhandene Datei wird dabei nicht um ein von Go gesetztes `timezone` gebracht (Read-Modify-Write: `timezone` aus der bestehenden Datei uebernehmen, wenn das Objekt keins traegt, #102).
- **Zone je Ort (`src/output/renderers/alert/project.py`):** `to_multi_point_alert_message(..., location_tzs=None)` erhaelt eine additive Zuordnung `{ortsname: ZoneInfo}`. Reihenfolge je Gruppe: `location_tzs[ortsname]` > `_tz_for_location(point, tz)` (bisher). Ohne Zuordnung bleibt alles byte-gleich.
- **Durchreichen (festgelegt):** `build_deviation_message(..., location_tzs=None)` gibt die Zuordnung an `to_multi_point_alert_message`. Fuer die Telegram-Blase je Ort denselben Weg wie `telegram_groups` (#1467): `send_multi_location_deviation_alert(..., *, tz=None, location_tzs=None)` → `_dispatch_alert_message(..., telegram_location_tzs=None)` → `plan_telegram(..., location_tzs=None)` → `_group_bubble(..., location_tzs)` → `to_multi_point_alert_message([group], ..., location_tzs=location_tzs)`. Alle neuen Parameter keyword-only mit Default `None`; die anderen Aufrufer (Trip-Δ, Trip-Radar, Compare-Radar) bleiben unveraendert. Keine neue Komponente, kein neues Feld an `AlertMessage`.
- **Zuordnung bilden:** Versand (`compare_alert.py`, je Buendel-Gruppe), Vorschau (`compare_alert_preview_service.py`, an `build_deviation_message` UND `plan_telegram`) und Test-Alarm (`alert_test_service.py`) bilden `{loc.name: z for loc in orte if (z := resolve_location_tz(loc))}` aus ihren `SavedLocation`s, mit demselben Ortsnamen, der in `groups` steht. Orte ohne gueltige Zone fehlen → bisheriger Rueckfall. Der Versand uebergibt `tz=first_tz` und `location_tzs=` an `send_multi_location_deviation_alert`; der Test-Alarm ebenso.
- **Wirkung ueber den Δ-Alarm hinaus:** Durch die Ablage-Korrektur greift eine gesetzte Orts-Zeitzone auch bei Radar- und amtlichen Ortsvergleich-Alarmen und ueberall, wo `resolve_location_tz` bereits genutzt wird. Das ist die gewollte Wirkung von #1378 E3, kein neues Verhalten.

Ohne gesetztes `.timezone` faellt alles auf dieselben Koordinaten zurueck: Ausgabe byte-gleich wie vorher. Verworfen: Variante B (SavedLocation in `groups`-Tupel, bricht viele Tests) und C (Aufloesung aus `entities`, fragil).

## Expected Behavior

- **Input:** Ortsvergleich-Δ-Alarm (Versand, Vorschau, Test-Alarm) fuer einen Ort mit oder ohne `SavedLocation.timezone`.
- **Output:** Alle Uhrzeiten (Stundenzeilen, „Stand", „Vergleichsbasis") in der Orts-Zeitzone, sonst in der Koordinaten-Zone.
- **Side effects:** Ort-Dateien behalten bzw. erhalten das optionale Feld `timezone` (nur wenn gesetzt, wie Go); keine Datenmigration, keine neuen Felder, keine neuen Permissions. Eine gesetzte Orts-Zeitzone wirkt nach der Ablage-Korrektur auch bei Radar- und amtlichen Ortsvergleich-Alarmen (siehe Known Limitations).

## Test Plan

### Automated Tests (TDD RED)

Neue Datei `tests/tdd/test_3120_delta_alarm_ortszeitzone.py`. Keine `Mock()`/`patch()`/`MagicMock`: echte `SavedLocation`-Objekte mit Wiener Koordinaten und `timezone="America/New_York"`, feste Zeiten, die echten Render-Pfade. Vorbilder: `tests/tdd/test_alert_preview_compare_paritaet.py`, `tests/tdd/test_alarmvorschau_versandbaustein.py`.

- [ ] Test 1: GIVEN Ort mit `timezone="America/New_York"` / WHEN Δ-Alarm-Versand rendert (SMS, Mail, Telegram, Premium-SMS; zugestellte Texte ueber die echten lokalen Kanal-Senken) / THEN jeder der vier Kanaltexte zeigt Stundenzeilen, „Stand" und (wo der Kanal sie fuehrt) „Vergleichsbasis" in New-York-Zeit, nicht in Wiener Zeit.
- [ ] Test 2: GIVEN dieselbe Konstellation / WHEN Vorschau-Kanaltexte gebaut werden / THEN identische Zeiten wie im Versand.
- [ ] Test 3: GIVEN dieselbe Konstellation / WHEN Test-Alarm (`alert_test_service`) laeuft / THEN gleiche Zone wie echter Alarm.
- [ ] Test 4: GIVEN Ort ohne `timezone` / WHEN Versand und Vorschau rendern / THEN Wiener Zeit, Ausgabe unveraendert.
- [ ] Test 5: GIVEN `timezone="Kein/Gueltig"` / WHEN Δ-Alarm rendert / THEN Rueckfall auf Koordinaten, kein Fehler.
- [ ] Test 6: GIVEN Trip-Δ-Alarm / WHEN gerendert / THEN weiterhin Zeit aus Segment-Koordinaten.
- [ ] Test 7 (Nachtrag): GIVEN Ort-Datei mit `timezone` / WHEN `load_all_locations` und `save_location` (Objekt ohne `timezone`) / THEN Zone geladen und in der Datei erhalten; Datei ohne Feld bleibt ohne Feld.
- [ ] Test 8 (Nachtrag): GIVEN Buendel aus zwei Orten (New York / ohne Zone) / WHEN Mail und Telegram je Ort gerendert / THEN Stundenzeilen je Ort in der eigenen Zone.

Regression-Schutznetz (muss gruen bleiben): `tests/tdd/test_s1c4a_vorbau_byte_gleich.py`, `tests/tdd/test_alert_preview_compare_paritaet.py`, `tests/tdd/test_alert_reference_timestamp.py`, `tests/tdd/test_compare_alert_channel_delivery.py`, `tests/tdd/test_compare_alert_telegram_per_location.py`, `tests/tdd/test_alert_hour_rows.py`, `tests/tdd/test_compare_channel_anchor_delivery.py`, `tests/unit/test_compare_alert_premium_sms.py`, `tests/tdd/test_alarmvorschau_versandbaustein.py`.

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/services/alert_channel_texts.py` | MODIFY | `build_deviation_message(..., tz=None, location_tzs=None)`: `tz or tz_for_coords(Punkt)`; `plan_telegram`/`_group_bubble` reichen `location_tzs` durch |
| `src/services/notification_service.py` | MODIFY | `send_multi_location_deviation_alert(..., *, tz=None, location_tzs=None)`; `_dispatch_alert_message(..., telegram_location_tzs=None)` an `plan_telegram` |
| `src/services/compare_alert.py` | MODIFY | `first_tz` einmal je Gruppe; fuer `reference_at` und `tz=` |
| `src/services/compare_alert_preview_service.py` | MODIFY | `tz=resolve_location_tz(all_locations[ordered[0]])` |
| `src/services/alert_test_service.py` | MODIFY | Test-Alarm `tz=resolve_location_tz(orte[0])` |
| `src/app/loader.py` | MODIFY | `timezone` laden und (merge-sicher) speichern (Nachtrag) |
| `src/output/renderers/alert/project.py` | MODIFY | additive `location_tzs` je Ort fuer die Stundenzeilen (Nachtrag) |
| `docs/specs/modules/alert_channel_texts.md` | MODIFY | AC-8 (Z. ~135-136), Z. ~83 und Known Limitations (Z. ~140) auf neues Verhalten umschreiben: Δ nutzt `resolve_location_tz` |
| `tests/tdd/test_3120_delta_alarm_ortszeitzone.py` | MODIFY (vorhanden, um AC-7/AC-8 erweitern) | RED-Tests aus Nutzersicht |

### Estimated Changes

- Files: 9 (7 Quellcode, 1 Spec, 1 Test) — ueber der Faustregel von 5 Dateien, weil die zwei Nachtrags-Ursachen ohne eigene Ticket-Trennung nicht testbar sind (AC-1 bis AC-3 haengen von beiden ab)
- LoC: +~80/-~10 Quellcode, plus Test und Spec-Text (unter 250)

## Acceptance Criteria

- **AC-1:** Given ein Ort mit Wiener Koordinaten und gesetzter Orts-Zeitzone America/New_York / When der Δ-Alarm des Ortsvergleichs versendet wird / Then zeigen SMS, E-Mail, Telegram und Premium-SMS alle Uhrzeiten einschliesslich „Stand" und „Vergleichsbasis" in New-York-Ortszeit.
  - Test: Echter Render-Pfad des Versands mit festen Zeiten; die tatsaechlich zugestellten Texte aller vier Kanaele (SMS, E-Mail, Telegram, Premium-SMS) enthalten je die New-York-Stunden und nicht die Wiener.

- **AC-2:** Given derselbe Ort mit gesetzter Orts-Zeitzone / When die Alarmvorschau des Ortsvergleichs erzeugt wird / Then zeigen die Vorschau-Kanaltexte dieselben Uhrzeiten wie der echte Versand.
  - Test: Vorschau und Versand mit identischen Eingaben rendern; die Zeitangaben beider Texte stimmen ueberein (Paritaet).

- **AC-3:** Given derselbe Ort mit gesetzter Orts-Zeitzone / When ein Test-Alarm des Ortsvergleichs ausgeloest wird / Then verwendet der Test-Alarm dieselbe Orts-Zeitzone wie der echte Alarm.
  - Test: Test-Alarm ueber `alert_test_service` mit echtem Ort; die Uhrzeiten entsprechen der New-York-Zeit des echten Alarms.

- **AC-4:** Given ein Ort ohne gesetzte Orts-Zeitzone / When Δ-Alarm (Versand, Vorschau, Test-Alarm) gerendert wird / Then bleibt die Ausgabe unveraendert in der aus den Koordinaten abgeleiteten Zeit, byte-gleich zum bisherigen Ergebnis.
  - Test: Kontrolllauf ohne `timezone` zeigt Wiener Zeit; das bestehende Schutznetz (`tests/tdd/test_s1c4a_vorbau_byte_gleich.py`) bleibt gruen.

- **AC-5:** Given ein Ort mit ungueltiger Zeitzonen-Angabe / When der Δ-Alarm gerendert wird / Then faellt die Zeit auf die Koordinaten-Zone zurueck und der Alarm wird ohne Fehler erzeugt.
  - Test: Ort mit `timezone="Kein/Gueltig"`; Render laeuft durch und zeigt Wiener Zeit.

- **AC-6:** Given ein Trip mit Δ-Alarm / When der Trip-Δ-Alarm gerendert wird / Then bleibt sein Verhalten unveraendert (Zeit aus Segment-Koordinaten, keine Orts-Zeitzone).
  - Test: Trip-Δ-Alarm-Render vor und nach der Aenderung identisch (bestehende Trip-Alarm-Tests gruen).

- **AC-7:** Given eine Ort-Datei, in der eine Orts-Zeitzone gespeichert ist / When Python die Orte des Nutzers laedt und einen Ort wieder speichert / Then traegt der geladene Ort diese Zeitzone, und nach dem Speichern steht sie weiterhin in der Datei (auch wenn das gespeicherte Objekt selbst keine Zeitzone traegt).
  - Test: Ort-Datei mit `"timezone": "America/New_York"` anlegen, `load_all_locations` liefert sie; `save_location` eines Objekts ohne `timezone` laesst das Feld in der Datei stehen; Ort ohne Feld bleibt ohne Feld. Zwei Nutzer: die Zone des Ortes von Nutzer A erscheint nicht in den Orten von Nutzer B.

- **AC-8:** Given ein Δ-Alarm-Buendel mit zwei Orten, einer mit Orts-Zeitzone America/New_York und einer ohne / When der Alarm (Mail und Telegram je Ort) gerendert wird / Then zeigt jeder Ort seine Stundenzeilen in seiner eigenen Zone (New York bzw. Koordinaten-Zone).
  - Test: Zwei echte `SavedLocation`s, gemeinsamer Versandpfad; Mail-Text und die Telegram-Blase je Ort enthalten die jeweils richtigen Stunden.

## Definition of Done

- Alle Acceptance Criteria AC-1 bis AC-8 durch Kern-Tests belegt; AC-1 bis AC-3, AC-7 und AC-8 vorher rot aus Nutzersicht (Zeitangaben im Alarmtext bzw. geladene Orts-Zeitzone), danach gruen.
- Regressions-Schutznetz (Paritaet Vorschau = Versand, byte-gleicher Vorbau, Referenzzeitpunkt, Kanal-Zustellung) gruen.
- Adversary mit Mutations-Gegenprobe: Weglassen der Orts-Zeitzone in Versand, Vorschau oder Test-Alarm wird von einem Test gefangen.
- `docs/specs/modules/alert_channel_texts.md` (AC-8, Known Limitations) an das neue Verhalten angepasst.
- Auf Staging laeuft der Ortsvergleich-Abweichungs-Alarm ohne Fehler im Log; Prod-Selftest Exit 0.

## Known Limitations

- Mandantentrennung: Laden/Speichern der Ort-Dateien aendert sich nur um das Feld `timezone`; Zwei-Nutzer-Test in AC-7.
- Wirkung auf Radar- und amtliche Ortsvergleich-Alarme: Diese nutzen `resolve_location_tz` bereits (#1378 E3, bestehende Tests mit gesetztem `SavedLocation.timezone`). Die Ablage-Korrektur sorgt nur dafuer, dass das Feld ankommt; ihr Verhalten bei gesetzter Zone ist damit das bereits spezifizierte. Ohne gesetzte Zone (heute der Normalfall) bleibt alles unveraendert. Kein eigenes AC, aber im Adversary-Lauf ausdruecklich zu belegen (bestehende Radar-/Amtlich-Tests gruen).
- Ueber der Faustregel von 4–5 Dateien je Aenderung (7 Quelldateien): Die zwei Nachtrags-Ursachen sind Voraussetzung fuer AC-1 bis AC-3; eine Trennung in eigene Tickets liesse #3120 ohne Wirkung. LoC bleiben unter 250.
- Nebenbefund, ausserhalb dieses Fixes (Meldung als Nebenbefund #1199): `src/services/compare_official_alert.py:581` (`_day_window_end`, Tagesfenster des amtlichen Ortsvergleich-Alarms) nutzt ebenfalls `tz_for_coords(loc)` statt `resolve_location_tz`.
- Die Spec `alert_channel_texts.md` (AC-8, Z. ~83, Known Limitations Z. ~140) beschreibt heute den Ist-Stand `tz_for_coords` und wird mit diesem Fix angepasst.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Folgt der bestehenden PO-Entscheidung #1378 E3 (EIN Aufloeser fuer Orts-Zeitzonen); es entsteht keine neue Entscheidungsflaeche.

## Changelog

- 2026-11-30: Initial spec created (Issue #3120)
- 2026-11-30: Nachtrag aus Phase 6 — Ablage-Luecke (`loader.py`) und Zone je Ort fuer Stundenzeilen (`project.py`), AC-7 und AC-8 ergaenzt
