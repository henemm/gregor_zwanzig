# Kontext: #2799 Teil S7b1 — Bezugshöhe (`ampel_mit_bezug`, `bezug_fuer`) und Durchreichung, noch nicht aktiv

## Request Summary

Lieferplan-Zeile S7b1 der Gesamt-Spec `docs/specs/modules/feat_2799_s7_ampel_weitere.md`: reine Funktion `ampel_mit_bezug(ampel, bezug_m)` (relative Grenzen von `freezing_level`/`snowfall_limit` → absolut `bezug_m + Offset`; ohne Bezug beide Metriken entfernt), `bezug_fuer(...)` (Trip = höchster Wegpunkt der Etappe, Orte = `SavedLocation.elevation_m`) und Durchreichung der bezugsbereinigten Ampel zu allen Briefing-Renderern für Trip und Orte. Noch NICHT aktiv: beide Metriken bleiben außerhalb `AMPEL_LESER`. Nachweis AC-22 (alle Ausgaben aller Kanäle byte-gleich; Unit-Test `ampel_mit_bezug` mit 2400 m und ohne Höhe). Keine sichtbare Änderung → keine neue PO-Freigabe (Gesamt-Spec deckt S7b1).

## Related Files

**Datenquellen Bezugshöhe**
- `src/app/trip.py:75` `Waypoint.elevation_m: int`; `:124` `Stage.highest_waypoint` (None bei Pausen-Etappe); `:289` `Trip.get_stage_for_date`.
- `src/services/trip_report_scheduler.py:1380` `_compute_stage_stats` → `max_elevation_m` (= max der Wegpunkte; `{}` bei < 2 Wegpunkten).
- `src/services/trip_briefing_aufbau.py:123-125`: Etappe des Zieltags → `stage_stats` → `format_email(stage_stats=…)`. Das Stage-Objekt selbst wird nicht durchgereicht.
- `src/app/user.py:60` `SavedLocation.elevation_m: int`; erreicht jeden Orte-Renderer als `LocationResult.location` in `ComparisonResult.locations`.

**Ampel-Auflösung je Render-Einstieg (`resolve_ampel(...)`)**
- Trip-Briefing, zentral: `src/output/renderers/trip_report.py:192` (`_ampel`, geht an Stundenzeilen, Telegram-Zeilen, SMS/Premium-SMS über `_sms_kwargs`).
- Trip-Renderer, die NEU auflösen statt `_ampel` zu übernehmen: `email/html.py:872`, `email/plain.py:194`, `email/compact.py:225` (alle über `email/__init__.py:render_email`), `narrow.py:850` (Telegram). Nur von `trip_report.py` gerufen.
- Orte-Renderer, je Kanal eine Auflösung aus dem Preset, EINE Ampel für alle Orte: `comparison.py:225` (Klartext), `:831` (Telegram), `:1166` (SMS = Premium-SMS), `email/compare_html.py:1962` (HTML; Übersicht Zeilen = Metriken, Spalten = Orte, `sev` vorgebunden über `build_cv2_metrics(ampel)`), `email/compact_compare.py:222`.
- Nicht Briefing-Renderer (Alarm, Befehle, Vorschau, CLI): `notification_service.py:1250/2101`, `trip_alert.py:230/826`, `radar_alert_service.py:69`, `trip_command_processor.py:1937/2060/2103`, `validator_render_service.py:221/304/672`, `compare_alert.py:975`, `alert_channel_texts.py:77/92`, `cli.py:236`, `placements_view_service.py:476/816`, `trip_report_scheduler.py:456` (`trend_zeile`, je künftiger Etappe).

## Existing Patterns

- S7a1 (Vorbau ohne sichtbare Änderung): Golden byte-gleich über `NotificationService.send_trip_report` bzw. Orte-Versand, `tests/tdd/test_2799_s7a1_ampel_ableitung.py` mit `tests/fixtures/s7a1_ampel/` (Trip: Mail HTML/Klartext, Telegram, SMS, Premium-SMS für `allgemein` und `alpen-trekking`; Orte: Mail HTML/Klartext, Telegram, SMS). Weitere Golden-Suiten: `tests/tdd/test_3237_golden_vier_kanaele.py`, `tests/golden/...`.
- Eine Auflösung je Einstieg, Weitergabe als Parameter (`_ampel` → `_extract_hourly_rows(ampel=…)`), Muster aus #2792 S1c-4b und #1720 (Ausblick-Spalten genau einmal auflösen, ADR-0055 P4).
- `schwellen_aus_ampel` liefert `{}` für Metriken außerhalb `AMPEL_LESER | AMPEL_ABGELEITET` → solange Nullgrad-/Schneefallgrenze nicht in `AMPEL_LESER` stehen, wirkt eine geänderte Grenze nirgends auf Farbe.

## Dependencies

- Upstream: `resolve_ampel` (`src/app/ampel.py:228`), Vorlagen `src/app/ampel_templates.py` (relative Grenzen, z. B. Alpen-Trekking `freezing_level` unten −300/0/300).
- Downstream: S7b2 (Aktivierung, Anzeigewert, Hinweis „keine Höhe“), S7c1 (Alarm mit Bezug je Segment).

## Existing Specs

- Gesamt-Spec `docs/specs/modules/feat_2799_s7_ampel_weitere.md` (Lieferplan, Nachtrag S7a1 als Muster).
- Teil-Specs `feat_2799_s7a1_ampel_ableitung.md`, `…_s7a2_…`, `…_s7a3a_…`, `…_s7a3b_nacht.md`.

## Risks

- **Datei-Limit:** Durchreichung in alle Trip- und Orte-Renderer berührt ca. 10 Produktivdateien (ampel.py, trip_report.py, email/__init__.py, html.py, plain.py, compact.py, narrow.py, comparison.py, compare_html.py, compact_compare.py) bei kleinem LoC-Umfang. Lieferplan erlaubt ≤ 5 Dateien je Teil-PR → Aufteilung nötig (Analyse).
- **Drei Trip-Höhenquellen widersprechen sich in den Fixtures** (Wegpunkte 600/900 m, Segmentpunkte bis 1400 m, `stage_stats.max_elevation_m` 1400). Bezug muss genau eine Quelle haben (Spec: höchster Wegpunkt der Etappe).
- **Byte-Gleichheit:** Alles, was über `ampel["metrics"]` iteriert (z. B. `ampel_alarm.py:108`), sähe entfernte Metriken nicht mehr; im Briefing-Pfad prüfen. Alarmpfad ist nicht Teil von S7b1.
- **Ausblick/Trend:** Künftige Etappen werden heute mit der Ampel der aktuellen Etappe gefärbt; Bezug je Etappe im Ausblick (AC-12) ist S7b2-Thema, hier nur vermerken.
- **Orte:** Bezug je Ort → die eine Preset-Ampel muss je Ort-Schleife bezugsbereinigt werden (Übersicht mit vorgebundenen `sev` in `compare_html.py`).
- Ort auf Meereshöhe (`elevation_m = 0`) ist gültiger Bezug, nicht „ohne Höhe“.

## Analysis

**Type:** Feature (Vorbau, keine sichtbare Änderung)

**Entscheidung Aufteilung (Tech Lead, Lieferplan-Regel ≤5 Produktivdateien je Teil):** S7b1 berührt 10 Produktivdateien bei ca. 80 LoC. Varianten: A ein Teil (10 Dateien, verletzt Limit), B Trip/Orte (7 + 4, Trip verletzt Limit), C drei Teile (3/4/4), D zwei Teile zu je 5. **Gewählt: D**, weil zwei Auslieferungen statt drei und jeder Teil allein byte-gleich und auslieferbar ist:

| Teil | Produktivdateien | Inhalt |
|---|---|---|
| **S7b1a** (dieser Workflow `feat-2799-s7b1-bezug`) | `src/app/ampel.py` (MODIFY), `src/output/renderers/trip_report.py` (MODIFY), `src/output/renderers/narrow.py` (MODIFY), `src/output/renderers/email/__init__.py` (MODIFY), `src/output/renderers/email/html.py` (MODIFY) | `ampel_mit_bezug`, `bezug_fuer` (Trip und Orte); Trip-Briefing rechnet die Ampel EINMAL mit Bezug und reicht sie an Stundenzeilen, SMS/Premium-SMS, Telegram und Mail-HTML; diese lösen nicht mehr selbst auf |
| **S7b1b** (Folge-Workflow) | `email/plain.py`, `email/compact.py`, `comparison.py` (Orte-Klartext, -Telegram, -SMS = Premium-SMS), `email/compact_compare.py`, `email/compare_html.py` (Ortsabschnitte) | Trip-Mail Klartext/Kompakt übernehmen `ampel=`; Orte je Ort `ampel_mit_bezug(basis, bezug_fuer(ort))` |

Die Orte-Übersichtstabelle (Zeilen = Metriken, `sev` je Zeile vorgebunden) bekommt die Ampel je Spalte erst in S7b2, weil Nullgrad-/Schneefallgrenze dort erst mit der Aktivierung eine Zeile mit Farbe bekommen.

**Technical Approach S7b1a:**
- `ampel_mit_bezug(ampel, bezug_m)`: tiefe Kopie; für `freezing_level` und `snowfall_limit` jede gesetzte Grenze in `lower`/`upper` → `bezug_m + Offset`; `bezug_m is None` → beide Einträge aus `metrics` entfernt; alle übrigen Schlüssel (`template`, `thunder`, …) unverändert; Eingabe nie mutiert. `0` ist ein gültiger Bezug.
- `bezug_fuer(quelle)`: EINE Funktion für beide Kontexte: Etappen-Kennzahlen (`stage_stats`, Mapping mit `max_elevation_m` = höchster Wegpunkt, `trip_report_scheduler._compute_stage_stats`), Etappe (`Stage.highest_waypoint`) oder Ort (`SavedLocation.elevation_m`); sonst `None`.
- Trip: Quelle ist `stage_stats` in `format_email` (schon durchgereicht, = max der Wegpunkte). `trip_report.py:192`: `_ampel = ampel_mit_bezug(resolve_ampel(_dc_uncollapsed), bezug_fuer(stage_stats))`; `render_email(..., ampel=_ampel)` → `render_html(ampel=…)`; `render_telegram_bubbles(..., ampel=_ampel)`. Renderer: `ampel if ampel is not None else resolve_ampel(dc)` (rückwärtskompatibel für Direktaufrufer/Tests).
- Byte-Gleichheit: Renderer lesen Schwellen nur per `metric_id` über `schwellen_aus_ampel`/`severity_for`, die für Metriken außerhalb `AMPEL_LESER` `{}` liefern; keine Iteration über `ampel["metrics"]` im Briefing-Pfad (einzige: `ampel_alarm.py:108`, Alarmpfad, nicht berührt).

**Scope/Risk:** 5 Produktivdateien, ca. 50 LoC; Risiko niedrig-mittel (zentraler Render-Pfad, aber ohne sichtbare Wirkung; Golden-Suiten S7a1 und #3237 als Nachweis).

**Bekannte Grenzen:** Etappe mit < 2 Wegpunkten liefert über `stage_stats` keinen Bezug (sichere Richtung: später Hinweis statt Farbe). Ausblick künftiger Etappen und `trend_zeile` je Etappe (AC-12) bleiben S7b2. Alarm-, Befehls-, Vorschau- und CLI-Pfade bleiben bei `resolve_ampel` (S7c1 bringt Bezug je Segment).

**Tests (AC-22):** Unit `ampel_mit_bezug` mit 2400 m (Alpen-Trekking: `freezing_level` unten −300/0/300 → 2100/2400/2700), ohne Höhe (Metriken fehlen, Rest gleich), 0 m, keine Mutation; `bezug_fuer` je Quelle; Nahtstelle: `format_email` reicht die bezugsbereinigte Ampel an Telegram und Mail-HTML (Beobachtung über Testlauf mit zur Laufzeit aktivierter Metrik oder Durchreichungs-Nachweis); Golden byte-gleich (S7a1-Goldens, #3237).

**Dependencies:** keine neuen. **Open Questions:** keine (keine sichtbare Änderung, Gesamt-Spec deckt S7b1; Aufteilung ist technische Entscheidung).

## Auftrag des PO (2026-12-01, verbindlich für alle Folgesitzungen)

- S7b1 als eigener Teil-Workflow bis Produktion, wie S7a1 bis S7a3b. Teil-Spec als technischer Nachtrag in der Gesamt-Spec (Muster „Nachtrag Teil S7a1“) plus Teil-Spec-Datei `docs/specs/modules/feat_2799_s7b1a_bezug.md`; keine neue PO-Freigabe, da keine sichtbare Änderung und von der Gesamt-Spec gedeckt.
- Eltern-Workflow `feat-2799-ampel-weitere` NICHT weiterschalten. Issue #2799 bleibt nach Auslieferung offen (S7b2 ff.).
- Nach Auslieferung von S7b1a direkt den Folge-Workflow S7b1b (siehe Tabelle oben) starten und ebenfalls bis Produktion ausliefern; der Lieferplan-Eintrag S7b1 wird im Nachtrag in S7b1a/S7b1b aufgeteilt.

## Hinweise für die Umsetzung (aus Phase 5, RED)

- `AMPEL_LESER` wird nur in `src/app/ampel.py` gelesen (zur Laufzeit; Leser `schwellen_aus_ampel`, `hat_ampel`, `faerbt_an`); Tests patchen `app.ampel.AMPEL_LESER`.
- `render_html` UND `render_email` schlucken unbekannte Argumente per `**_ignored`: `ampel` muss in beiden ausdrücklich deklariert und in `render_html` wirklich genutzt werden (`ampel if ampel is not None else resolve_ampel(dc)`), sonst bleiben AC-6/AC-7 rot.
- Mail-HTML färbt über `severity_for(metric_id, numeric, ampel=ampel)` (`html.py` ~655), Orange = `#fbe3cc`; Telegram zeigt nur den Marker `FZ 2300@hh` (`gelb_oder_schlechter`).
- `render_telegram_bubbles` hat heute keinen `ampel`-Parameter (TypeError im Test).

## Stand Phase 6 (Übergabe 2026-12-01)

- Implementierung grün, aber **uncommittet im Worktree** (Commit-Gate verlangt Adversary VERIFIED): `src/app/ampel.py`, `src/output/renderers/{trip_report.py,narrow.py,email/__init__.py,email/html.py}`, `tests/tdd/test_2799_s7b1a_bezug.py` (AC-7 angepasst, ungenutzten Import entfernt), Spec 1.1.
- Testlauf: Spec-Tests, Goldens S7a1/#3237, Ratschen `test_profil_ampel_kette.py`, 25 Renderer-Dateien: 984 grün, 0 rot (`docs/artifacts/feat-2799-s7b1-bezug/test-green-output.txt`).
- Spec 1.1 (Ratsche F002: `_mit_ampel`-Einstiege mit Pflicht-`ampel`, `render_email` über eingesetzten HTML-Renderer) ⇒ **PO-Briefing ungültig:** po-briefer neu, `workflow.py set-briefing docs/briefings/feat-2799-s7b1-bezug.md`, ggf. `auto-approve`.
- Dann: `autonomy`/`auto-green`, `phase6b_adversary`, Adversary-Dialog (Mutation 6 jetzt in `render_html_mit_ampel`/`render_telegram_bubbles_mit_ampel`).
- `qa_gate.py --run` findet keine `qa_gate.test_command`-Konfiguration — in `docs/reference/gates_und_ratschen.md` nachsehen.
