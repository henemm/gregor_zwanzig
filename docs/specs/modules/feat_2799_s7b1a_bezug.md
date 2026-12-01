---
entity_id: feat_2799_s7b1a_bezug
type: feature
created: 2026-12-01
updated: 2026-12-01
status: draft
version: "1.1"
issue: 2799
epic: 2791
workflow: feat-2799-s7b1-bezug
adr: [ADR-0106, ADR-0095]
tags: [ampel, vorbau, bezugshoehe, nullgradgrenze, schneefallgrenze, kanal-paritaet, epic-2791]
---

# Einstellungen neu S7, Teil-PR S7b1a: Bezugshöhe und Durchreichung im Trip-Briefing (#2799)

## Approval

- [ ] Approved

> Dieser Teil ist technisch, ohne sichtbare Änderung, und von der freigegebenen Gesamt-Spec `feat_2799_s7_ampel_weitere.md` gedeckt (Lieferplan-Zeile S7b1, Nachtrag Teil S7b1). Es ist keine neue PO-Freigabe nötig (PO-Auftrag 2026-12-01, wie bei S7a1).

## Purpose

Erste Hälfte von Lieferplan-Teil S7b1 der Gesamt-Spec. Vorbau ohne sichtbare Änderung: Die Bezugshöhe (höchster Wegpunkt der Etappe bzw. Ortshöhe) und die Umrechnung der relativ gespeicherten Grenzen von Nullgradgrenze und Schneefallgrenze in absolute Meter entstehen als zwei reine Funktionen. Das Trip-Briefing rechnet die Ampel einmal mit Bezug und reicht sie an Stundenzeilen, SMS/Premium-SMS, Telegram und Mail-HTML durch. Beide Metriken bleiben außerhalb von `AMPEL_LESER`, daher ändert sich heute keine Ausgabe. Die Aktivierung folgt in S7b2.

Aufteilung des Lieferplan-Teils S7b1 (Tech-Lead-Entscheidung, Lieferplan-Regel höchstens 5 Produktivdateien je Teil): S7b1a (dieser Teil: Funktionen und Trip-Durchreichung) und S7b1b (Folge-Teil: Trip-Mail Klartext und Kompakt sowie Orte).

Grundlage: `docs/context/feat-2799-s7b1-bezug.md`, Gesamt-Spec (AC-22, Schwellensemantik), ADR-0106 P6, ADR-0095.

## Source

- **File:** `src/app/ampel.py`
- **Identifier:** `def ampel_mit_bezug`, `def bezug_fuer`
- **Durchreichung:** `src/output/renderers/trip_report.py` (`_ampel`, ~Z. 192), `src/output/renderers/email/__init__.py` (`render_email`), `src/output/renderers/email/html.py` (`render_html`, ~Z. 872), `src/output/renderers/narrow.py` (`render_telegram_bubbles`, ~Z. 850)

> **Schicht-Hinweis:** Alles Python-Core. Kein Frontend, keine Go-API, keine Vorlagen-Zahlen (`src/app/ampel_templates.py` bleibt unverändert).
>
> **Trip/Ortsvergleich-Teilung (#1170):** `ampel_mit_bezug` und `bezug_fuer` sind EIN Code für beide Kontexte. In S7b1a wird nur der Trip angeschlossen; die Orte folgen in S7b1b über dieselben Funktionen, es entsteht kein Baustein mit Pendant.
>
> **Mandantentrennung:** Kein neuer Endpunkt und kein neuer Pfad für Nutzerdaten; die Ampel kommt wie bisher aus dem Abo des Nutzers, die Bezugshöhe aus dessen Etappe.
>
> **Kanäle:** Keine sichtbare Änderung in E-Mail, Telegram, SMS und Premium-SMS (ADR-0095).

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `feat_2799_s7_ampel_weitere.md` | Gesamt-Spec | Lieferplan, Nachtrag S7b1, AC-22, Schwellensemantik |
| `src/app/ampel.py` (`resolve_ampel`, `schwellen_aus_ampel`, `AMPEL_LESER`) | Modul | Basis-Ampel; Metriken außerhalb `AMPEL_LESER` liefern `{}` |
| `src/app/ampel_templates.py` | Vorlagen | relative Grenzen, z. B. Alpen-Trekking `freezing_level` unten rot −300, orange 0, gelb 300 (nur lesen) |
| `src/app/trip.py` (`Stage.highest_waypoint`, `Waypoint.elevation_m`) | Modul | Bezugshöhe Etappe (Waypoint-Objekt, `None` bei Pausen-Etappe) |
| `src/app/user.py` (`SavedLocation.elevation_m`) | Modul | Bezugshöhe Ort |
| `src/services/trip_report_scheduler.py` (`_compute_stage_stats`) | Modul | `max_elevation_m` = höchster Wegpunkt; `{}` bei weniger als 2 Wegpunkten |
| `tests/tdd/test_2799_s7a1_ampel_ableitung.py`, `tests/tdd/test_3237_golden_vier_kanaele.py` | Golden-Suiten | Nachweis Byte-Gleichheit |

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/app/ampel.py` | MODIFY | neu `ampel_mit_bezug`, `bezug_fuer` (ca. 30 LoC) |
| `src/output/renderers/trip_report.py` | MODIFY | `_ampel` einmal mit Bezug aus `stage_stats`; reicht an `render_email` und `render_telegram_bubbles` |
| `src/output/renderers/narrow.py` | MODIFY | neu `render_telegram_bubbles_mit_ampel(..., *, ampel)` (Pflicht, ohne Default); `render_telegram_bubbles` bleibt Einstieg und ruft ihn mit `resolve_ampel(dc)` |
| `src/output/renderers/email/__init__.py` | MODIFY | gemeinsamer Rumpf `_render_email(..., html_renderer)`; `render_email` setzt `render_html` ein (löst dort wie bisher auf, keine neue Auflösestelle), neu `render_email_mit_ampel(..., *, ampel)` setzt `render_html_mit_ampel` mit `ampel` ein; Klartext und Kompakt unverändert |
| `src/output/renderers/email/html.py` | MODIFY | neu `render_html_mit_ampel(..., *, ampel)`; `render_html` bleibt Einstieg mit `resolve_ampel(dc)` |
| `tests/tdd/test_2799_s7b1a_bezug.py` | CREATE | neue Tests (nicht im Limit) |

### Estimated Changes

- Files: 5 Produktivdateien (Limit 5 eingehalten), 1 Testdatei
- LoC: Produktivcode ca. +50/-5, Tests ca. 250

**In Scope:** die zwei Funktionen; Einmal-Auflösung der Ampel mit Bezug im Trip-Briefing; Durchreichung an Stundenzeilen, SMS/Premium-SMS (über `_sms_kwargs`), Telegram und Mail-HTML.

**Out of Scope:**
- S7b1b-Dateien: `email/plain.py`, `email/compact.py`, `comparison.py`, `email/compact_compare.py`, `email/compare_html.py` (Trip-Mail Klartext/Kompakt, Orte).
- Ausblick und `trend_zeile` je künftiger Etappe (S7b2, AC-12).
- Aktivierung von Nullgrad- und Schneefallgrenze, Anzeigewert, Hinweis „keine Höhe“ (S7b2).
- Alarm-, Befehls-, Vorschau- und CLI-Pfade (S7c1: Bezug je Segment).

## Implementation Details

1. **`ampel_mit_bezug(ampel, bezug_m)`** (`src/app/ampel.py`): reine Funktion, liefert eine tiefe Kopie, die Eingabe wird nie verändert. Für `freezing_level` und `snowfall_limit` wird jede gesetzte Grenze in `lower` (rot, orange, gelb) und `upper` (gelb, orange, rot) zu `bezug_m + Offset`; offene Grenzen (`None` bzw. fehlender Schlüssel) bleiben offen. Ist `bezug_m` `None`, werden beide Einträge aus `metrics` entfernt. Alle übrigen Schlüssel (`template`, `thunder`, übrige Metriken) bleiben unverändert. `0` ist ein gültiger Bezug (Ort auf Meereshöhe), nicht „ohne Höhe“.
2. **`bezug_fuer(quelle)`** (`src/app/ampel.py`): EINE Funktion für beide Kontexte. Quellen: Etappen-Kennzahlen als Mapping (`max_elevation_m`, aus `_compute_stage_stats`), `Stage` (`highest_waypoint` ist ein `Waypoint`-Objekt, die Höhe steht in `highest_waypoint.elevation_m`; bei Pausen-Etappe ist `highest_waypoint` `None`), `SavedLocation` (`elevation_m`). Alles andere (`None`, leeres Mapping, fehlender oder nichtnumerischer Wert, unbekannter Typ) liefert `None`.
3. **Trip-Briefing** (`trip_report.py`): `_ampel = ampel_mit_bezug(resolve_ampel(_dc_uncollapsed), bezug_fuer(stage_stats))`, genau einmal. Dieselbe Variable geht an `_extract_hourly_rows` und `_sms_kwargs` (wie heute), neu an `render_email(..., ampel=_ampel)` und `render_telegram_bubbles(..., ampel=_ampel)`.
4. **Renderer:** Die Ratsche F002 (`tests/tdd/test_profil_ampel_kette.py::test_jeder_ampel_parameter_in_src_output_ist_pflicht_und_keyword_only`) verbietet in `src/output` jeden `ampel`-Parameter mit Default (kein stiller Rückfall). Daher kein optionales `ampel=None`, sondern je Renderer ein zweiter Einstieg mit Pflicht-Schlüsselwort: `render_html_mit_ampel(..., *, ampel)`, `render_telegram_bubbles_mit_ampel(..., *, ampel)` und `render_email_mit_ampel(..., *, ampel)` (reicht nur an `render_html_mit_ampel`; Klartext und Kompakt lösen bis S7b1b selbst auf). Die bisherigen Einstiege `render_html` und `render_telegram_bubbles` reichen ihre Argumente durch (`**kwargs`, Pflichtparameter prüft die Zielfunktion) und rufen den neuen Einstieg mit `resolve_ampel(dc)`, wie bisher die Auflösung am Einstieg (Muster `comparison.py`). `render_email` löst nicht selbst auf, sondern setzt `render_html` als HTML-Renderer in den gemeinsamen Rumpf `_render_email` ein, weil die Ratsche `test_ampel_wird_nur_an_den_einstiegen_aufgeloest` die Zahl der Auflösestellen festlegt. Das Trip-Briefing (`trip_report.py`) ruft die `_mit_ampel`-Einstiege mit der bezugsbereinigten Ampel. Direktaufrufer und Tests bleiben unverändert.
5. **Byte-Gleichheit:** Die Renderer lesen Schwellen nur je `metric_id` über `schwellen_aus_ampel`/`severity_for`, und diese liefern für Metriken außerhalb `AMPEL_LESER | AMPEL_ABGELEITET` `{}`. Im Briefing-Pfad wird nicht über `ampel["metrics"]` iteriert (einzige Stelle `src/services/ampel_alarm.py:108` ist Alarmpfad und nicht berührt). Das Entfernen der beiden Metriken ändert deshalb keine Ausgabe.
6. **Bezugsquelle Trip:** `stage_stats["max_elevation_m"]` (= höchster Wegpunkt der Etappe, schon an `format_email` durchgereicht). Ein Etappenobjekt wird nicht nötig.
7. **Reihenfolge:** RED-Tests, `ampel.py`, Renderer-Parameter, `trip_report.py`, Goldens prüfen (müssen unverändert bleiben), Adversary.

## Expected Behavior

- **Input:** aufgelöste Ampel des Abos, Etappen-Kennzahlen (`stage_stats`) des Zieltags.
- **Output:** heute byte-gleiche Ausgaben aller Kanäle im Trip-Briefing; die Renderer erhalten eine Ampel, deren relative Metriken bezugsbereinigt (absolut) bzw. entfernt sind.
- **Side effects:** keine sichtbare Änderung, keine Datenmigration, keine neuen Alarme.

## Acceptance Criteria

- **AC-1:** Given die aufgelöste Ampel der Vorlage Alpen-Trekking (Nullgradgrenze unten rot −300, orange 0, gelb 300 relativ) und eine Bezugshöhe von 2400 m / When `ampel_mit_bezug(ampel, 2400)` aufgerufen wird / Then lauten die Grenzen der Nullgradgrenze unten rot 2100, orange 2400, gelb 2700, die der Schneefallgrenze (−500, 0, 300) rot 1900, orange 2400, gelb 2700, und die offene Seite oben bleibt offen
  - Test: Unit-Test mit echter Vorlagen-Ampel aus `resolve_ampel`; exakte Zahlen je Seite und Stufe.

- **AC-2:** Given dieselbe Ampel und keine Bezugshöhe (`None`) / When `ampel_mit_bezug(ampel, None)` aufgerufen wird / Then fehlen `freezing_level` und `snowfall_limit` in `metrics`, und alle übrigen Metriken, `template` und `thunder` sind gleich der Eingabe
  - Test: Unit-Test; Schlüsselmenge ohne die zwei Metriken, Rest per Gleichheit gegen die Eingabe.

- **AC-3:** Given die Bezugshöhe 0 (Ort auf Meereshöhe) / When `ampel_mit_bezug(ampel, 0)` aufgerufen wird / Then bleiben beide Metriken erhalten, und die Grenzen sind die Offsets selbst (−300, 0, 300), das heißt 0 gilt nicht als „ohne Höhe“
  - Test: Unit-Test mit 0 und Gegenprobe `None`; `bezug_fuer` mit `max_elevation_m = 0` und `elevation_m = 0` liefert 0, nicht `None`.

- **AC-4:** Given eine aufgelöste Ampel / When `ampel_mit_bezug` mit 2400 und mit `None` aufgerufen wird / Then ist die Eingabe-Ampel danach inhaltlich unverändert (tiefe Kopie), und die Rückgabe teilt keine veränderlichen Teile mit der Eingabe
  - Test: Unit-Test mit Tiefenkopie der Eingabe vorher und Gleichheitsvergleich nachher; Änderung an der Rückgabe wirkt nicht auf die Eingabe.

- **AC-5:** Given je eine Quelle als Etappen-Kennzahlen-Mapping (`max_elevation_m` 2400), als Etappe mit höchstem Wegpunkt 2400 m, als Ort mit `elevation_m` 1800, als Pausen-Etappe ohne Wegpunkte, als leeres Mapping (Etappe mit weniger als 2 Wegpunkten) und als `None` / When `bezug_fuer` aufgerufen wird / Then lauten die Ergebnisse 2400, 2400, 1800, `None`, `None` und `None`
  - Test: Unit-Test über echte `Stage`-, `Waypoint`- und `SavedLocation`-Objekte und echte Mappings aus `_compute_stage_stats`; keine Mocks.

- **AC-6:** Given ein Trip-Briefing, bei dem Nullgrad- und Schneefallgrenze zur Laufzeit in `AMPEL_LESER` aufgenommen werden und eine Etappe mit höchstem Wegpunkt 2400 m und Nullgradgrenze 2300 m / When Telegram und Mail-HTML über `format_email` erzeugt werden / Then tragen beide die Stufe orange der bezugsbereinigten Ampel (Grenze 2400 statt relativ 0), und ohne Höhenangabe in `stage_stats` bleibt die Metrik in beiden ungefärbt
  - Test: Trip-Briefing über den echten Formatter; `AMPEL_LESER` im Test zur Laufzeit erweitert und danach zurückgesetzt; Stufe in Telegram und Mail-HTML beobachtet, Gegenprobe mit leerem `stage_stats`.

- **AC-7:** Given die bisherigen Einstiege `render_html` und `render_telegram_bubbles` (Direktaufrufer, Signatur unverändert) und die neuen Einstiege `render_html_mit_ampel` und `render_telegram_bubbles_mit_ampel` / When beide Arten aufgerufen werden / Then liefern die bisherigen Einstiege dieselbe Ausgabe wie der neue Einstieg mit `ampel=resolve_ampel(dc)`, der neue Einstieg verwendet die übergebene Ampel tatsächlich, und jeder `ampel`-Parameter in `src/output` bleibt Pflicht-Schlüsselwort ohne Default (Ratsche F002 grün)
  - Test: Byte-Gleichheit bisheriger Einstieg gegen `_mit_ampel(ampel=resolve_ampel(dc))`; Wirkung mit von Hand absolut gesetzter Ampel (orange bzw. `FZ 2300@hh`); `tests/tdd/test_profil_ampel_kette.py` unverändert grün.

- **AC-8:** Given die Golden-Suiten für Trip und Orte (Mail HTML und Klartext, Telegram, SMS, Premium-SMS für `allgemein` und `alpen-trekking`) / When sie nach dem Teil laufen / Then sind alle Ausgaben aller Kanäle byte-gleich zum Stand vor dem Teil (Gesamt-Spec AC-22), ohne dass ein Golden neu geschrieben wird
  - Test: `tests/tdd/test_2799_s7a1_ampel_ableitung.py` und `tests/tdd/test_3237_golden_vier_kanaele.py` unverändert grün; Golden-Dateien im Diff unverändert.

## Test Plan

### Automated Tests (TDD RED)

Kein Mock-Theater: echte Aufrufe mit echten Vorlagen, Etappen und Orten; `uv run pytest` nur mit benannten Dateien.

- [ ] Neue Datei `tests/tdd/test_2799_s7b1a_bezug.py`: Umrechnung 2400 m (AC-1), ohne Höhe (AC-2), 0 m (AC-3), keine Mutation (AC-4), `bezug_fuer` je Quelle (AC-5), Durchreichung an Telegram und Mail-HTML (AC-6), Rückwärtskompatibilität (AC-7). RED zuerst: heute fehlen die Funktionen (Import-Fehler), und Telegram sowie Mail-HTML lösen die Ampel selbst auf.
- [ ] Golden-Gleichheit (AC-8): `tests/tdd/test_2799_s7a1_ampel_ableitung.py` und `tests/tdd/test_3237_golden_vier_kanaele.py` laufen unverändert grün, es wird kein Golden regeneriert.
- [ ] Prüfen, dass `_dc_telegram` und `_dc_uncollapsed` dieselbe Abo-Ampel tragen (sonst Abweichung der einmal aufgelösten gegen die bisherige Telegram-Auflösung); abgedeckt durch die Telegram-Goldens.
- [ ] **Mutations-Gegenproben für den Adversary** (String-Ersetzung mit externer Sicherungskopie, nie `git checkout/stash/reset`): (1) `+ bezug_m` durch Offset allein ersetzen, danach AC-1 rot; (2) bei `None` die Metriken behalten, danach AC-2 rot; (3) `if bezug_m` statt `is not None`, danach AC-3 rot; (4) Eingabe in place ändern, danach AC-4 rot; (5) `bezug_fuer` für Pausen-Etappe ohne `None`-Prüfung, danach AC-5 rot; (6) `ampel=` in `render_html` oder Telegram ignorieren, danach AC-6 rot.

### Live-E2E (nur `/e2e-verify` gegen Staging)

- [ ] Staging-Trip-Briefing (Mail, Telegram, SMS) unverändert gegenüber dem Stand vor dem Teil; `briefing_mail_validator.py` gegen echt zugestellte Staging-Mail grün (Exit 0).

## Definition of Done

- [ ] AC-1 bis AC-8 grün, Kern-Schicht 100 % grün, alle 6 CI-Checks grün.
- [ ] Renderer-Commit-Gate: Modus-Matrix-Test und `briefing_mail_validator.py` frisch grün.
- [ ] Adversary VERIFIED inklusive der sechs Mutations-Gegenproben.
- [ ] Staging-Lauf und `/e2e-verify` grün, Prod-Deploy mit Selftest Exit 0; Issue #2799 bleibt offen (S7b1b, S7b2 ff. folgen).

## Known Limitations

- Eine Etappe mit weniger als 2 Wegpunkten liefert über `stage_stats` keinen Bezug (`{}`); die sichere Richtung ist später ein Hinweis statt einer Farbe (S7b2).
- Der Ausblick künftiger Etappen und `trend_zeile` je Etappe (AC-12) werden weiter mit der Ampel der aktuellen Etappe gefärbt; Bezug je Etappe kommt in S7b2.
- Alarm-, Befehls-, Vorschau- und CLI-Pfade bleiben bei `resolve_ampel`; Bezug je Segment bringt S7c1.
- Trip-Mail Klartext und Kompakt sowie alle Orte-Renderer lösen die Ampel bis S7b1b selbst auf; solange beide Metriken außerhalb `AMPEL_LESER` stehen, ist das ohne Wirkung.
- Drei Höhenquellen im Trip widersprechen sich teils (Wegpunkte, Segmentpunkte, `max_elevation_m`); der Bezug nutzt genau eine: den höchsten Wegpunkt der Etappe, nicht das Geländeprofil.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue (ADR-0106 P6 und ADR-0095 werden umgesetzt, nicht geändert).
- **Rationale:** Aufteilung D (zwei Teile zu je 5 Produktivdateien) statt eines Teils mit 10 Dateien (verletzt das Dateilimit) oder dreier Teile (mehr Auslieferungen); jeder Teil ist allein byte-gleich und auslieferbar.

## Changelog

- 1.1 2026-12-01: Durchreichung über `_mit_ampel`-Einstiege mit Pflicht-`ampel` statt optionalem `ampel=None` (Ratsche F002, kein stiller Rückfall); AC-7 angepasst; `render_email` über eingesetzten HTML-Renderer (Ratsche Auflösestellen)
- 1.0 2026-12-01: Teil-Spec S7b1a (`ampel_mit_bezug`, `bezug_fuer`, Durchreichung Trip-Briefing) aus Analyse `docs/context/feat-2799-s7b1-bezug.md` und Lieferplan der Gesamt-Spec abgeleitet
