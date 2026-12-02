---
entity_id: feat_3260_s2c_uv_alarm_orte
type: module
created: 2026-11-30
updated: 2026-11-30
status: approved
version: "1.0"
workflow: feat-3260-s2c-uv-alarm-orte
supersedes: [issue_1191_compare_alert_deactivated_metric (Ausschluss des UV-Index vom Orte-Alarm)]
tags: [orts-vergleich, alarm, uv-index, ein-katalog, kanal-paritaet, issue-3260]
---

# UV-Alarm bei Orten, Orte-Alarmaktivierung aus einer Quelle (Issue #3260, Schritt 2, Scheibe C)

## Approval

- [x] Approved

PO-Freigabe 2026-11-21, Issue #3260 (E1-E5, T1-T9, Pflicht-Nachtrag P1-P3; Auftrag autark).

## Purpose

Bei Orts-Vergleichen bleibt der UV-Alarm stumm, obwohl die Ampel „Alarm ab" gesetzt ist, weil die Orte-Alarmaktivierung eine eigene ID-Tabelle (`_SUMMARY_KEY_TO_CATALOG_ID`) ohne UV führt. Diese Scheibe leitet die Aktivierung für Orte aus denselben Quellen wie beim Trip ab (Katalog `alert_metric_for` und `AMPEL_FELDER`), sodass UV bei Orten wie beim Trip alarmiert und die zweite Liste entfällt (Orte wie Trip, ADR-0095/0097; ein Katalog, eine Verarbeitung, ADR-0127).

## Source

- **File:** `src/services/compare_alert.py`
- **Identifier:** `CompareAlertService._display_config_from_active_metrics`, neue private Ableitung `_aktive_alarm_katalog_ids`; entfernt: `_SUMMARY_KEY_TO_CATALOG_ID`
- **Weitere Stelle:** `src/output/renderers/compare_metric_catalog.py` (Drift-Wächter `_alarm_keys` entfällt)

## Estimated Scope

- **LoC:** ca. 25 Prod-LoC netto in zwei Prod-Dateien, Tests ca. 150-180 LoC
- **Files:** 2 Prod-Dateien, 1 neue und 3 geänderte Testdateien, Ratsche-Daten (2 Dateien + 1 Helfer), 1 archivierte Spec (nur Kopf)
- **Effort:** medium (Alarmpfad Orte; Engine `ampel_alarm` bleibt unverändert)

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/services/compare_alert.py` | MODIFY | `_SUMMARY_KEY_TO_CATALOG_ID` und den überholten Kommentar „bewusst KEIN Mapping" löschen. Neue private Ableitung `_aktive_alarm_katalog_ids(renderer_ids)`: (1) je Renderer-ID `katalog_paar(rid)` -> `alert_metric_for(*paar)` -> erste ID aus `_ALERT_METRIC_TO_CATALOG_ID[AlertMetric(am)]` (TEMPERATURE_MIN -> `temperature_cold`, wie bisher); (2) je `AMPEL_FELDER`-Feld mit `aktivierung is None` dessen `catalog_id`, wenn `FRONTEND_TO_RENDERER_METRIC_ID[feld.summary_key]` in der Auswahl steht. Gelistete IDs = IDs aus `_ALERT_METRIC_TO_CATALOG_ID` vereinigt mit `AMPEL_FELDER.catalog_id`, damit `uv_index` explizit gelistet ist. |
| `src/output/renderers/compare_metric_catalog.py` | MODIFY | Import der gelöschten Tabelle, Drift-Wächter `_alarm_keys` und Kommentarverweise entfernen. `alarmCapable` bleibt unverändert (Delta-Vokabular). |
| `tests/tdd/test_feat_3260_s2c_uv_alarm_orte.py` | CREATE | Neue Tests aller ACs über den echten `CompareAlertService`-Pfad. |
| `tests/unit/test_alert_metric_identity_delivery.py`, `tests/unit/test_alert_metric_register_declaration.py`, `tests/unit/test_compare_alert_active_metrics_formats.py` | MODIFY | Import der gelöschten Tabelle durch handgeschriebenes Soll bzw. die neue Ableitung ersetzen. |
| `tests/unit/ein_katalog_ausnahmen.json`, `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py`, `tests/helpers/metrik_listen_scan.py` | MODIFY | Eintrag `compare_alert.py ID_SAMMLUNG` entfällt, HOECHSTSTAND 403 -> 402, Registereintrag in `metrik_listen_scan.py` (:407) entfällt. |
| `docs/specs/_archive/modules/issue_1191_compare_alert_deactivated_metric.md` | MODIFY | Nur Kopf: Vermerk `superseded_by` und Hinweis, dass der UV-Ausschluss überholt ist. |

Nicht betroffen: Go-API, Frontend, Gate-Config, `ampel_alarm.py` (Engine), `weather_change_detection.py`, Datenschema.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `src/services/ampel_alarm.py` (`AMPEL_FELDER`, `alarmfaehige_felder`, `ampel_changes`) | Modul | Gemeinsame Alarm-Engine von Trip und Orten; liefert die Ampel-Alarmfelder inkl. UV |
| `src/output/renderers/compare_metric_ids.py` (`katalog_paar`, `FRONTEND_TO_RENDERER_METRIC_ID`) | Modul | Renderer-ID zu Katalog-Paar bzw. Summary-Key zu Renderer-ID |
| `src/app/metric_catalog.py` (`alert_metric_for`) | Modul | Einzige Katalog-Angabe zur Alarm-Identität einer Größe |
| `src/services/weather_change_detection.py` (`_ALERT_METRIC_TO_CATALOG_ID`) | Modul | AlertMetric -> Katalog-IDs, erste ID gilt |
| `src/services/channel_list_resolver.py` (`grundauswahl`) | Modul | Grundauswahl des Orts-Vergleichs |
| `docs/adr/0106-profil-ampel-einzige-bewertung.md`, `0127-ein-katalog-eine-verarbeitung.md`, `0095-kanal-paritaet-jeder-kanal-jede-frage.md` | ADR | Ampel als einzige Bewertung, eine Quelle, Alarme erreichen alle Kanäle |
| `feat_3260_s1a_ratsche_ein_katalog` | Spec | Ratsche, deren Ausnahmeliste schrumpft |
| `issue_1191_compare_alert_deactivated_metric` (archiviert) | Spec | Wird in Bezug auf den UV-Ausschluss abgelöst |

Kanäle: Alarme gehen an alle Alarm-Kanäle des Nutzers (E-Mail, Telegram, SMS, Premium-SMS) über die bestehende Kanal-Auflösung; diese Scheibe ändert keinen Transport.

## Implementation Details

Ursache: Die synthetische `display_config` der Orte (`_display_config_from_active_metrics`) listet nur IDs aus `_ALERT_METRIC_TO_CATALOG_ID` und aktiviert nur über `_SUMMARY_KEY_TO_CATALOG_ID` (ohne `uv_index_max`). `ampel_alarm._aktiv` wertet für UV (aktivierung `None`) `not metrics or is_metric_enabled("uv_index")`: `metrics` ist nicht leer und enthält kein `uv_index`, also ist UV inaktiv. Nur Legacy-Presets (`nie_eingestellt` -> `None`) ergänzen und aktivieren UV.

Lösung (Variante V2): `uv_index` wird immer explizit in die gelisteten IDs aufgenommen; aktiv ist es genau dann, wenn UV in der Grundauswahl des Vergleichs steht. Die Aktivierung der übrigen Größen kommt wie beim Trip aus dem Katalog (`alert_metric_for`). Eine zweite ID-Tabelle gibt es nicht mehr; eine neue Ampel-Alarmgröße in `AMPEL_FELDER` wirkt damit ohne weitere Datei auch für Orte (AC-P3). Reine Vergleichsgrößen (Sonnenstunden, Bewölkung, Schneehöhe, Luftfeuchte) kennen weder `alert_metric_for` noch `AMPEL_FELDER` und bleiben stumm. Legacy-Presets ohne gespeicherte Grundauswahl bleiben unberührt. Die Reihenfolge `[0]` im Tupel wird durch einen Test gesichert (TEMPERATURE_MIN aktiviert nur `temperature_cold`).

Überholt: Der Kommentar in `compare_alert.py` („haben bewusst KEIN Mapping", UV) und die Begründung des UV-Ausschlusses in der archivierten Spec #1191 gelten ab dieser Scheibe nicht mehr.

## Expected Behavior

- **Input:** Orts-Vergleich mit Ampel „Alarm ab" auf UV, UV in der Grundauswahl; UV-Index steigt gegenüber dem Anker von Grün auf Gelb.
- **Output:** Ein Alarm an alle Alarm-Kanäle dieses Nutzers, wie beim Trip mit derselben Ampel.
- **Side effects:** Keine Änderung an gespeicherten Daten oder Schema; kein neuer Nutzertext.

## Test Plan

### Automated Tests (TDD RED)

Neue Datei `tests/tdd/test_feat_3260_s2c_uv_alarm_orte.py`: echter `CompareAlertService`-Pfad mit den DI-Nähten `weather_source=` und `mail_sink=` (Vorlage `tests/tdd/test_alarm_ampel_randpfade.py:287-343`) sowie echten lokalen Kanal-Servern (Vorlage `tests/tdd/test_compare_alert_channel_delivery.py`). Kein `Mock()`, kein `patch()`, kein Dateiinhalt-Check; Zustandsvergleich vorher/nachher.

- [ ] GIVEN UV in der Grundauswahl und „Alarm ab Gelb" WHEN UV von Grün auf Gelb steigt THEN genau ein Alarm an alle Alarm-Kanäle des Nutzers.
- [ ] GIVEN UV nicht in der Grundauswahl, sonst gleiche Ampel WHEN UV auf Gelb steigt THEN kein UV-Alarm.
- [ ] GIVEN nur Vergleichsgrößen (Sonnenstunden, Bewölkung, Schneehöhe, Luftfeuchte) mit Ampel WHEN sie die Stufe wechseln THEN kein Alarm.
- [ ] GIVEN Legacy-Preset ohne gespeicherte Grundauswahl WHEN UV steigt THEN Verhalten wie bisher (UV aktiv).
- [ ] GIVEN nur Tagestiefst-Temperatur ausgewählt THEN ist nur `temperature_cold` aktiv, nicht der Hitze-Alarm.
- [ ] GIVEN eine zusätzliche Ampel-Alarmgröße in `AMPEL_FELDER` (Testkopie der Felderliste über die Engine-Naht) THEN wirkt sie für Orte ohne weitere Datei.
- [ ] GIVEN zwei Nutzer A und B WHEN bei A UV auf Gelb steigt THEN Alarm nur an Kanäle und Empfänger von A, B unverändert.

Angepasste Alt-Tests: `tests/unit/test_alert_metric_identity_delivery.py`, `tests/unit/test_alert_metric_register_declaration.py`, `tests/unit/test_compare_alert_active_metrics_formats.py` (handgeschriebenes Soll statt Import der gelöschten Tabelle).

Regression (grün): `tests/tdd/test_alarm_ampel_randpfade.py`, `tests/tdd/test_2799_s7a2_ampel_aktivierung.py`, `tests/tdd/test_fix_3556_alarm_schwellen_puffer.py`, `tests/tdd/test_compare_metric_catalog_endpoint.py` (alarmCapable bleibt 9 Keys, UV false), `tests/tdd/test_alert_metric_mapping_parity.py`, `tests/tdd/test_alertable_metrics_vocab_2994.py`, Ratsche `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` mit HOECHSTSTAND 402.

## Acceptance Criteria

- **AC-1:** Given ein Orts-Vergleich mit UV-Index in der Grundauswahl und „Alarm ab Gelb" / When der UV-Index gegenüber dem Anker von Grün auf Gelb steigt / Then wird ein Alarm an alle Alarm-Kanäle dieses Nutzers gesendet, genau wie bei einem Trip mit derselben Ampel.
  - Test: Echter Alarm-Lauf des Orts-Vergleichs mit Wetterquelle Grün -> Gelb; Zustellung an allen lokalen Kanal-Servern des Nutzers zählen.

- **AC-2:** Given ein Orts-Vergleich mit „Alarm ab Gelb" auf UV, aber UV-Index nicht in der Grundauswahl / When der UV-Index von Grün auf Gelb steigt / Then wird kein UV-Alarm gesendet.
  - Test: Gleicher Lauf ohne UV in der Grundauswahl; keine Zustellung an irgendeinem Kanal.

- **AC-3:** Given ein Orts-Vergleich mit Ampel auf reinen Vergleichsgrößen (Sonnenstunden, Bewölkung, Schneehöhe, Luftfeuchte) / When diese Größen die Stufe wechseln / Then wird nie ein Alarm ausgelöst.
  - Test: Lauf mit Stufenwechsel nur bei diesen Größen; keine Zustellung.

- **AC-4:** Given ein Legacy-Preset ohne gespeicherte Grundauswahl / When der UV-Index von Grün auf Gelb steigt / Then verhält sich der Alarm unverändert wie bisher.
  - Test: Lauf mit Legacy-Preset; Alarm wird wie vor der Änderung zugestellt, keine Verhaltensabweichung.

- **AC-5:** Given ein Orts-Vergleich, in dem nur die Tagestiefst-Temperatur ausgewählt ist / When die Alarm-Aktivierung berechnet wird / Then ist nur der Kälte-Alarm aktiv, nicht der Hitze-Alarm (bisheriges Verhalten bleibt).
  - Test: Lauf mit Hitze-Auslöser ohne Alarm und Kälte-Auslöser mit Alarm.

- **AC-6:** Given die Orte-Alarmaktivierung / When eine neue Ampel-Alarmgröße in `AMPEL_FELDER` ergänzt wird / Then wirkt sie ohne weitere Datei auch für Orte, es gibt keine eigene Liste von Metrik-Kennungen in der Orte-Alarmaktivierung mehr, und die Ratsche-Ausnahmeliste schrumpft (`compare_alert.py` ID_SAMMLUNG entfällt, HOECHSTSTAND 403 -> 402).
  - Test: Lauf mit zusätzlicher Alarmgröße über die Engine-Naht löst für Orte aus; die Ratsche läuft grün mit HOECHSTSTAND 402.

- **AC-7:** Given zwei verschiedene Nutzer A und B mit je einem Orts-Vergleich mit UV-Alarm / When bei A der UV-Index von Grün auf Gelb steigt / Then geht der Alarm nur an die Kanäle und Empfänger von A, B erhält nichts und sein Zustand bleibt unverändert, ohne Daten-Übersprechen.
  - Test: Zwei Nutzerverzeichnisse mit eigenen Kanal-Zielen; Zustellungen und Zustand von B vor/nach dem Lauf vergleichen.

## Definition of Done

- Neue Kern-Tests (AC-1 bis AC-7) rot vor, grün nach der Änderung; angepasste Alt-Tests und Regressionstests grün; Ratsche mit HOECHSTSTAND 402 grün.
- Nachweis auf Staging per `/e2e-verify` als Regressionsnachweis (Orts-Vergleich-Alarm läuft weiterhin).

## Known Limitations

- `alarmCapable` in `/api/compare/metrics` bleibt das Delta-Vokabular (Typ B); UV steht dort weiter auf false. Das Frontend zeigt weiterhin den Hinweis „nicht alarmfähig" für UV. Zusammenführung der Begriffe und der Go-/Frontend-Listen „alarmfähig" (`AlertableMetrics`, `ALERTABLE_METRICS`, `alarmAbAnzeige.ts`) folgt in einer Folgescheibe bzw. Schritt 6.
- AC-2.3 (Alarm-Stundenwerte Roh/Einfach) und AC-2.4 (E-Mail-Schalter beim Anlegen) sind eigene Scheiben.
- Kein Schema- oder Datenbestand betroffen (kein Backup-Hook, keine Migration).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** kein neues ADR; stützt sich auf ADR-0106, ADR-0127 und ADR-0095
- **Rationale:** Die Ableitung aus Katalog und `AMPEL_FELDER` setzt ADR-0127 (eine Quelle) für die Orte-Alarmaktivierung um. Die Abweichung vom Ausschluss in der archivierten Spec #1191 wird per `superseded_by` dokumentiert, nicht still geändert.

## Changelog

- 2026-11-30: Initial spec created (Scheibe S2c: UV-Alarm bei Orten, Orte-Alarmaktivierung aus einer Quelle)
