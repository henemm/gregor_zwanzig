# Kontext: #3260 Schritt 2, Scheibe S2d – Orts-Alarm folgt Roh/Einfach (AC-2.3)

## Request Summary

Auftrag #3260 (PO-Freigabe 2026-11-21, autark), Schritt 2 „Orte wie Trip", T3: „der Orte-Alarm folgt Roh/Einfach der Stelle E-Mail bzw. Telegram".

- **AC-2.3:** Given ein Orts-Vergleich mit Wind auf Einfach in der E-Mail / When ein Wind-Alarm als HTML-Mail erzeugt wird / Then zeigen die Stundenzeilen den Ampelpunkt wie das Briefing, und mit Wind auf Roh die Zahl.
- Befund #3256: „Orte-Alarm zeigt Stundenwerte immer roh, Trip-Alarm folgt Roh/Einfach (`notification_service.py:1295-1308`, `alert_channel_texts.py:61-74`). ADR-0124 Nr. 11 mehrdeutig („wie bisher")."
- Überholt laut Issue: `feat_1737` AC-5 („roh, keine Umschaltung"), Known Limitation #1256 S7.

Stand Schritt 2 (geprüft 2026-12-01):
- S2a (Zustellbilanz Orte), S2b1/S2b2 (Mail nachholen), S2c (UV-Alarm Orte, PR #3633, Prod cdab6c3e9 Selbsttest bestanden) live.
- AC-2.4 (E-Mail-Schalter beim Orte-Anlegen) bereits durch #3333 erledigt: `frontend/src/lib/components/compare/compareEditorSave.ts:390,581` sendet `send_email`. → in #3256 abhaken (kein Bau nötig).
- Damit ist S2d die letzte Scheibe von Schritt 2.

## Ist-Zustand (Code belegt)

- Trip-Alarm: `NotificationService.send_deviation_alert` (`src/services/notification_service.py` ~1247) übergibt `format_modes=_alert_format_modes(trip.display_config)` und `indicator_keys=_alert_indicator_keys(trip.display_config)` an `to_alert_message`.
- Helfer `_alert_kanal_metriken` / `_alert_format_modes` / `_alert_indicator_keys` (`notification_service.py:655-722`): lösen über `resolve_channel_lists(display_config, "trip", report_type)` die Zeilen je Kanal (email, telegram) auf, inkl. abgewählter Zeilen (`view.rows`), Format über `channel_metric_configs` + `_effective_format_mode`; Ergebnis `{kanal: {col_key: modus}}`. **Fläche ist fest `"trip"`**; `channel_metric_configs` braucht `dc.metrics` (Modell), Orte-`display_config` ist ein dict.
- `_alert_indicator_keys` nutzt `_AMPEL_CAPABLE_METRIC_IDS` (= `AMPEL_METRIC_IDS`) aus `email/helpers.py` – Metrik-Menge außerhalb Katalog (P1/P2-Thema).
- Orts-Alarm: `send_multi_location_deviation_alert` (`notification_service.py` ~1330) → `build_deviation_message` (`src/services/alert_channel_texts.py:64`) → `_project.to_multi_point_alert_message(...)` **ohne** `format_modes`/`indicator_keys` → alle Stundenzeilen roh. Docstring sagt „IMMER roh … (PO 2026-10-21, AC-5)" → überholt.
- `to_multi_point_alert_message` (`src/output/renderers/alert/project.py:579`) nimmt `format_modes`/`indicator_keys` schon an und legt sie in `AlertMessage` ab. Telegram-Fan-out je Ort `_group_bubble` (`alert_channel_texts.py`) reicht `msg.format_modes`/`indicator_keys` schon weiter.
- `build_deviation_message` ist laut #2986 derselbe Baustein wie die **Alarm-Vorschau** der Orte → Vorschau folgt automatisch mit.
- Darstellung der Stundenzellen: `alert/hours.py` `format_cell` → `fmt_val(... format_modes={key: mode}, indicator_keys=..., html_art="alarm_html")`; `mode_for` fehlend = `"raw"`. Render: `alert/render.py:1625,1692,1710,1715` (Mail), `:1755,1780` (Telegram).
- Orte-View: `resolve_channel_lists(display_config, "compare", report_type, enabled_reports=..., hourly_enabled=...)` (`src/services/report_config_resolver.py` ~281, `resolve_compare_render_options`); Orte-Zeilen tragen Katalog-ID + Format (`z.format == "simplified"`), `orte_renderer_zeilen` mappt auf Renderer-IDs. Ohne gespeicherte `placements` gilt `placements_aus_grundauswahl` (#3237).

## Related Files

- `src/services/notification_service.py` (Helfer 655-722, Orts-Alarm ~1330-1410)
- `src/services/alert_channel_texts.py` (`build_deviation_message`)
- `src/output/renderers/alert/project.py` (nur lesen)
- `src/output/renderers/alert/hours.py`, `render.py` (nur lesen)
- `src/services/channel_list_resolver.py`, `src/services/report_config_resolver.py` (nur lesen)
- `src/services/compare_alert.py` (Aufrufer Orts-Alarm; Vorschau-Pfad)
- Tests Vorbild: Trip-Alarm Roh/Einfach #1737/#3122 (`grep -rln "_alert_format_modes\|format_modes" tests/`)
- Specs: `docs/specs/modules/feat_1737*` (AC-5 überholt), `feat_3260_s2c_uv_alarm_orte.md` (Vorgänger), ADR-0124 Nr. 11, ADR-0127 (Ein Katalog, eine Verarbeitung)
- Ratsche: `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py`, Ausnahmen `tests/unit/ein_katalog_ausnahmen.json` (`alert/hours.py` hat Einträge; `notification_service.py`/`alert_channel_texts.py` keine)

## Existing Patterns

Trip-Pfad als Vorbild: dieselbe Auflösung je Kanal, nur Fläche `"compare"`. Kein neuer Code-Pfad im Renderer nötig (Parameter existieren). Ziel nach P1/P2: Helfer flächenneutral (`surface`-Parameter), gemeinsam von Trip und Orte genutzt; keine neue Metrik-Liste.

## Risks

- Orte-`display_config` ist dict → `channel_metric_configs` braucht `dc.metrics`; Lösung: Modell parsen oder Grundauswahl leer (Zeilenformat trägt Roh/Einfach).
- Ampelpunkt-Fähigkeit (`_AMPEL_CAPABLE_METRIC_IDS`) neu für Orte genutzt → darf Ratsche nicht wachsen lassen (Verschieben ändert ggf. Fundstellen-Zeilen; Ratsche zählt je Datei).
- Mandantentrennung: Formate nur aus dem Preset DIESES Nutzers (zwei-Nutzer-Test Pflicht).
- Vorschau und Versand müssen gleich bleiben (gemeinsamer Baustein).
- Mail-Validator für Alarm-Mails? prüfen, ob ein Alarm-Validator die Orts-Alarm-Stundenzeilen roh erwartet.
- Docstrings „IMMER roh" in `send_multi_location_deviation_alert` und `to_multi_point_alert_message` anpassen; `feat_1737` AC-5 als überholt markieren; ADR-0124 Nr. 11 präzisieren (Nachtrag).
