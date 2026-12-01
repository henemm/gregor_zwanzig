# Context: feat-3260-s2c-uv-alarm-orte

Issue #3260, Schritt 2 („Orte wie Trip“), Scheibe C. PO-Freigabe 2026-11-21 (E1–E5, T1–T9, Pflicht-Nachtrag P1–P3).

## Request Summary

- **AC-2.2:** Given ein Orts-Vergleich mit UV-Index in der Grundauswahl und „Alarm ab Gelb“ / When der UV-Index gegenüber dem Anker von Grün auf Gelb steigt / Then wird ein Alarm an alle Alarm-Kanäle dieses Nutzers gesendet, genau wie bei einem Trip mit derselben Ampel.
- Issue-Text: „UV-Alarm löst bei Orten aus; die Menge alarmfähiger Größen kommt für Trip und Orte aus einer Quelle (heute fünf Listen, #3256 Abschnitt 5).“
- T3: jede Größe mit „Alarm ab“ löst auch bei Orten aus.
- P1/P3: keine zweite Liste außerhalb `src/app/metric_catalog.py`; Ratsche `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` (Ausnahmeliste `tests/unit/ein_katalog_ausnahmen.json`, HOECHSTSTAND 403) darf nicht wachsen, soll schrumpfen.
- Überholt (zu markieren): Kommentar „haben bewusst KEIN Mapping“ in `compare_alert.py:92-95`; archivierte Spec `docs/specs/_archive/modules/issue_1191_compare_alert_deactivated_metric.md` (Begründung für Ausschluss).
- Nicht in dieser Scheibe: AC-2.3 (Alarm-Stundenwerte Roh/Einfach), AC-2.4 (E-Mail-Schalter beim Anlegen) → eigene Scheiben.

## Root Cause (am Code bestätigt)

1. `src/services/ampel_alarm.py:79` `AMPEL_FELDER` hat UV (`uv_index`, `uv_index_max`, aktivierung=None).
2. `_aktiv` (`ampel_alarm.py:84-95`): bei aktivierung None → `not display_config.metrics or display_config.is_metric_enabled("uv_index")`.
3. Orte bauen `display_config` synthetisch in `CompareAlertService._display_config_from_active_metrics` (`src/services/compare_alert.py:955-1006`): gelistet werden nur IDs aus `weather_change_detection._ALERT_METRIC_TO_CATALOG_ID.values()` (kein `uv_index`), aktiv nur über `_SUMMARY_KEY_TO_CATALOG_ID` (`compare_alert.py:96-107`, ohne `uv_index_max`).
4. ⇒ `metrics` nicht leer, enthält kein `uv_index` ⇒ UV inaktiv ⇒ kein Alarm, obwohl Abo-Ampel `alarm_ab` gesetzt. Nur Legacy-Presets (`nie_eingestellt`) → `None` → ergänzen=True → UV aktiv.
5. Trip: `display_config.metrics` aus dem Wetter-Reiter enthält `uv_index` → UV alarmiert (Beleg `tests/tdd/test_alarm_ampel_randpfade.py:478-501`).

## Listen „alarmfähig“ (Bestand)

| Liste | Ort | Inhalt/Zweck |
|---|---|---|
| `_REITER_WETTER` alertable-Flag | `metric_catalog.py:1428-1475` | einzige Katalog-Angabe „alarmfähig“ (uv_index True); über `/api/metrics` (`api/routers/config.py:177-179`) ans Frontend (`ampelModell.ts`) |
| `MetricDefinition.alert_metrics`/`change_alert_metric` | `metric_catalog.py:46-54` | AlertMetric-Identität je Größe/Auswertung; UV ohne |
| `AMPEL_FELDER` | `ampel_alarm.py:67-80` | 9 Ampel-Alarmfelder, Trip+Orte |
| `_ALERT_METRIC_TO_CATALOG_ID` | `weather_change_detection.py:96-120` | AlertMetric → Katalog-IDs (Δ/Onset-Regeln), kein UV |
| `_ALERTABLE_METRIC_VALUES` | `weather_change_detection.py:132-139` | Quelle für Go-Generat (`internal/model/alertable_metrics.generated.json`) |
| `_SUMMARY_KEY_TO_CATALOG_ID` | `compare_alert.py:96-107` | Orte: Summary-Key → Katalog-ID, kein UV; auch Drift-Wächter in `compare_metric_catalog.py:78,211-217` |
| `compare_metric_catalog` `alarmCapable` | `compare_metric_catalog.py:411-440` | aus `alert_metric_for(...) is not None` → UV False |
| Go `AlertableMetrics`, `DefaultDeltaThreshold` | `internal/model/trip.go:260-300` | Δ-Regel-Vokabular (generiert + Handkopie) |
| Frontend `ALERTABLE_METRICS` | `frontend/src/lib/components/alerts-tab/alertMetricTable.ts:91-108` | 15 AlertMetrics, kein UV; Hinweis „nicht alarmfähig“ im Alarme-Reiter |
| Frontend `alarmAbAnzeige.ts:44-56` | D4/Vorboten/Kein-Auslöser-Listen |

Zwei Begriffe vermischt: (A) Ampel-Alarm „Alarm ab“ (ADR-0106, `AMPEL_FELDER`), (B) Δ-/Onset-Regeln über `AlertMetric`. AC-2.2 betrifft (A).

## Related Files

- `src/services/compare_alert.py` (Fix-Ort), `src/services/ampel_alarm.py`, `src/services/weather_change_detection.py`, `src/app/metric_catalog.py`, `src/output/renderers/compare_metric_catalog.py`, `src/output/renderers/compare_metric_ids.py:30` (`uv_index_max`→`uv_max`), `src/services/channel_list_resolver.py` (`grundauswahl`).
- Ratsche: `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py`, `tests/unit/ein_katalog_ausnahmen.json`, `tests/helpers/katalog_verarbeitung_scan.py`.

## Existing Patterns

- Trip-Gate und Orte nutzen dieselbe Engine `ampel_alarm.alarmfaehige_felder`/`ampel_changes` → einheitlicher Weg existiert; Orte unterscheiden sich nur im synthetischen `display_config`.
- Katalog liefert bereits `reiter_wetter_eigenschaften` mit `alertable`.

## Tests (betroffen)

- Halten altes Verhalten fest: `tests/tdd/test_compare_metric_catalog_endpoint.py:278-295` (alarmCapable genau 9 Keys, kein UV), `tests/unit/test_alert_metric_identity_delivery.py`, ggf. `tests/unit/test_compare_alert_active_metrics_formats.py`.
- Trip-Verhalten (bleibt): `tests/tdd/test_alarm_ampel_randpfade.py`, `test_2799_s7a2_ampel_aktivierung.py`, `test_fix_3556_alarm_schwellen_puffer.py`.
- Vokabular-Parität Go/Python: `test_alert_metric_mapping_parity.py`, `test_alertable_metrics_vocab_2994.py`.

## Existing Specs / ADRs

- `docs/adr/0106-profil-ampel-einzige-bewertung.md`, `docs/adr/0127-ein-katalog-eine-verarbeitung.md`, ADR-0097/0095 (Orte wie Trips).
- `feat_1435_e1a_alarmfaehigkeit_register.md`, `compare_metric_ssot_final.md`, `trip_alert.md`, `feat_3260_s1a_ratsche_ein_katalog.md`, `_archive/.../issue_1191_compare_alert_deactivated_metric.md`.

## Risks

- Kreuz-Nutzer: Alarm nur an Kanäle/Empfänger des eigenen Nutzers; Test mit zwei Nutzern (Pflicht).
- Andere vergleichs-only Größen (sunny_hours, cloud_avg, snow_depth) dürfen nicht unbeabsichtigt alarmieren: Maßstab ist „hat `alarm_ab` in der Ampel und ist in AMPEL_FELDER/Katalog alarmfähig“.
- `alarmCapable` im Orte-Katalog-Endpunkt beeinflusst Editor-Hinweise; Änderung muss Frontend-Verhalten (Hinweis „nicht alarmfähig“) konsistent halten.
- Umfang „fünf Listen auf eine“ quer über Go/Frontend sprengt ±250 LoC → Scheibe auf Python-Pfad (Orte-Aktivierung aus Katalog) begrenzen; Go/Frontend-Listen in Folgescheibe/Schritt 6, sofern nicht berührt.
- Ratsche: neue Liste verboten; Ausnahmeliste muss schrumpfen (Ziel: `_SUMMARY_KEY_TO_CATALOG_ID` entfällt).

## Analysis

**Type:** Feature (Orte wie Trip, AC-2.2) mit Bug-Charakter (UV-Alarm stumm bei Orten).

### Varianten

| | Produkt-LoC | Produktdateien | Ratsche | P1-konform |
|---|---|---|---|---|
| V1: `uv_index_max` in `_SUMMARY_KEY_TO_CATALOG_ID` ergänzen | ~2 | 1 | unverändert | nein (zweite Liste wächst) |
| **V2: Aktivierung aus Katalog + `AMPEL_FELDER` ableiten, Tabelle löschen** | ~25 netto | 2 | −1 (403→402) | ja |
| V3: UV-Sonderpfad in der Engine | ~15 | 2–3 | 0 | teilweise |

**Empfehlung V2.**

### Affected Files

| Datei | Change | Grund |
|---|---|---|
| `src/services/compare_alert.py` | MODIFY | `_SUMMARY_KEY_TO_CATALOG_ID` (+Kommentar „bewusst KEIN Mapping“) löschen; neue private Ableitung `_aktive_alarm_katalog_ids(renderer_ids)`: (1) je Renderer-ID `katalog_paar(rid)` → `alert_metric_for(*paar)` → `_ALERT_METRIC_TO_CATALOG_ID[AlertMetric(am)][0]` (erste ID; TEMPERATURE_MIN → `temperature_cold`, wie bisher); (2) je `AMPEL_FELDER`-Feld mit `aktivierung is None` dessen `catalog_id`, wenn `FRONTEND_TO_RENDERER_METRIC_ID[feld.summary_key]` in der Auswahl. `all_catalog_ids` = IDs aus `_ALERT_METRIC_TO_CATALOG_ID` ∪ `AMPEL_FELDER.catalog_id` → `uv_index` immer explizit gelistet. |
| `src/output/renderers/compare_metric_catalog.py` | MODIFY | Import + Drift-Wächter `_alarm_keys` (Z. 78, 211-217) und Kommentarverweise entfernen. `alarmCapable` bleibt (Δ-Vokabular, Typ B). |
| `tests/tdd/test_feat_3260_s2c_uv_alarm_orte.py` | CREATE | echter `CompareAlertService`-Pfad (DI-Naht `weather_source=`, `mail_sink=`, Vorlage `tests/tdd/test_alarm_ampel_randpfade.py:287-343`, Kanal-Fixtures `test_compare_alert_channel_delivery.py`): UV grün→gelb → Alarm an alle Alarm-Kanäle; ohne UV in Auswahl stumm; nur Vergleichs-Größen stumm; Legacy unverändert; temp_min aktiviert nur `temperature_cold`; zwei Nutzer. |
| `tests/unit/test_alert_metric_identity_delivery.py`, `tests/unit/test_alert_metric_register_declaration.py`, `tests/unit/test_compare_alert_active_metrics_formats.py` | MODIFY | Import der gelöschten Tabelle durch handgeschriebenes Soll (T6) bzw. neue Ableitung ersetzen. |
| `tests/unit/ein_katalog_ausnahmen.json`, `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py`, `tests/helpers/metrik_listen_scan.py:407` | MODIFY | Eintrag `compare_alert.py ID_SAMMLUNG 1` weg, HOECHSTSTAND 403→402, Registereintrag weg. |

### Scope / Risk

- ~25 LoC Produkt, ~150–180 LoC Test, 2 Produktdateien. Risiko mittel (Alarmpfad Orte), aber Engine unverändert.
- Legacy-Presets (`nie_eingestellt` → `None`) unberührt.
- Vergleichs-only-Größen (Sonnenstunden, Bewölkung, Schneehöhe, Feuchte) kennen weder `alert_metric_for` noch `AMPEL_FELDER` → bleiben stumm.
- Tupel-Reihenfolge `[0]` durch Test gesichert.

### Technical Approach

Orte-Aktivierung = dieselben Quellen wie Trip (Katalog `alert_metric_for` + `AMPEL_FELDER`), keine eigene ID-Tabelle mehr (P1, AC-P3: neue Ampel-Alarmgröße in `AMPEL_FELDER` wirkt automatisch für Orte).

### Dependencies

`compare_metric_ids.katalog_paar` (Z. 290), `FRONTEND_TO_RENDERER_METRIC_ID`, `metric_catalog.alert_metric_for` (Z. 1063), `weather_change_detection._ALERT_METRIC_TO_CATALOG_ID`, `ampel_alarm.AMPEL_FELDER`, `channel_list_resolver.grundauswahl`.

### Überholt

Kommentar `compare_alert.py:92-95`; `docs/specs/_archive/modules/issue_1191_compare_alert_deactivated_metric.md` (Ausschluss UV) → in Spec als überholt vermerken.

### Open Questions / Folgepunkte

- Keine PO-Frage. Folgepunkt (nicht diese Scheibe): Begriffe `alarmCapable` (Δ-Vokabular) vs. „Alarm ab“ (Ampel) im Frontend-Hinweis „nicht alarmfähig“ zusammenführen; Go-/Frontend-Listen „alarmfähig“ (`AlertableMetrics`, `ALERTABLE_METRICS`, `alarmAbAnzeige.ts`) → Folgescheibe/Schritt 6.
