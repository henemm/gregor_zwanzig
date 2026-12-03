# Context: feat-3342-orte-vortag-vergleich

## Request Summary

Issue #3342 (Epic #3047): Ein Orte-Abo soll wie ein Trip einen Block "Vergleich zum Vortag" im Briefing zeigen (E-Mail ausfuehrlich, Telegram ausfuehrlich). PO-Entscheidung 2026-11-30: nur E-Mail und Telegram, SMS/Premium-SMS ohne Vortag-Aussage; Schalter bei neuen Abos standardmaessig aus.

Hinweis zur Historie: Der Bau (PR #3609) entstand ohne regulaeren Workflow. Dieser Workflow holt Kontext, Spec-Freigabe, Rot-Nachweis und Validate nach.

## Related Files

- `src/services/day_comparison.py` (Delta-/Schwellenlogik, Trip + neuer Orte-Adapter)
- `src/services/compare_weather_snapshot.py` (Ablage; neu `save_vortag` / `load_vortag`)
- `src/services/compare_briefing_aufbau.py` (`compare_wetter_laden`, Vortag-Kontext)
- `src/services/scheduler_dispatch_service.py` (`_anchor_and_reset`, Schreibpfad)
- `src/services/report_config_resolver.py` (`CompareRenderOptions`)
- `src/output/renderers/comparison.py`, `src/output/renderers/email/compare_html.py`
- `frontend/src/lib/components/organisms/wetter-tab/WasStehtWoKarte.svelte`, `wasStehtWoSpeicherung.ts`
- `.claude/hooks/email_spec_validator.py`, `_soll_aus_konfiguration.py`

## Existing Patterns

- Trip: `WeatherSnapshotService.save_dated`, `trip_report_scheduler` Schritt 7b, `_tg_vortag_line`.
- Orte-Optionen per `display_config` (Praezedenz `email_format`/`telegram_style`, #3059).
- Geteilte Karte "Was steht wo" mit Kontext-Flag (Teilungs-Gate #1170).

## Dependencies

`DayComparisonService`, `weather_metrics.summarize_points`, `CompareWeatherSnapshotService`, ADR-0124 Nr. 6, ADR-0095, ADR-0104, ADR-0121.

## Existing Specs

`docs/specs/modules/feat_3342_orte_vortag_vergleich.md`, `feat_3122_was_steht_wo.md`, `feat_3059_orte_kompakt_mail.md`.

## Risks

- Bestandsabos muessen byte-gleich bleiben (Feld fehlt = aus).
- Mandantentrennung: Dateien nur unter `data/users/<user_id>/`.
- Fail-soft: Block darf nie einen Versand verhindern.

## Analysis

- **Type:** Feature
- **Affected Files:** siehe Spec, Abschnitt Affected Files (Store, Adapter, Resolver, Renderer Mail/Telegram, Versand-Schreibpfad, Validator, Editor-Schalter, Katalog, Doku).
- **Scope/Risk:** mittel bis hoch (Mail-Renderer, Mandantendaten, Editor); ca. 350 LoC Code plus Tests/Doku.
- **Technical Approach:** je planmaessigem Briefing Tagesaggregat je Ort ablegen (`__vortag_<Datum>`), am Folgetag gegen Aggregat von Zieltag-1 rechnen, gleiche Schwellen/Richtungswoerter wie Trip; Ausgabe nur ausfuehrliche Mail + ausfuehrliches Telegram.
- **Dependencies:** siehe oben.
- **Open Questions:** keine (Q1/Q2 vom PO am 2026-11-30 entschieden).

## Übernahme Mac-Sitzung (2026-12-03, Sammelauftrag #3648)

- PR #3609 per update-branch konfliktfrei auf aktuellen `main` gebracht (181 Commits Rückstand).
- Offen ist allein Staging-Abnahme (`email_spec_validator.py --konfig` mit/ohne Block, DE/EN; Vortag-Stand vorher durch planmäßiges Briefing schreiben lassen) und Livegang.
- Risiko Merge-Stand: seit dem Cloud-Bau geänderte Orte-Renderer auf `main` (#3091 Tagesfenster, #3604/#3739 SMS-Vorschau, Orte-Anlegen #3638) — Kern-Tests auf dem Merge-Stand neu laufen lassen, Adversary auf dem Merge-Stand.
- Analyse Merge-Stand: Feature-Kern-Tests (Vortag-Vergleich, Validator, Auflösungsverlust-Wächter) auf dem Merge-Stand 39/39 grün; Frontend-Tests über CI `frontend-test` nach update-branch. Keine neue offene Frage, Spec unverändert gültig.
