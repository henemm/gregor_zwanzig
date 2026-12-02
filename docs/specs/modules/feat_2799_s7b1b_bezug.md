---
entity_id: feat_2799_s7b1b_bezug
type: feature
created: 2026-12-01
updated: 2026-12-01
status: draft
version: "1.0"
issue: 2799
epic: 2791
workflow: feat-2799-s7b1b-bezug
adr: [ADR-0106, ADR-0095]
tags: [ampel, vorbau, bezugshoehe, nullgradgrenze, schneefallgrenze, kanal-paritaet, epic-2791]
---

# Einstellungen neu S7, Teil-PR S7b1b: Bezugshöhe in Trip-Mail Klartext und Kompakt (#2799)

## Approval

- [ ] Approved

> Dieser Teil ist technisch, ohne sichtbare Änderung, und von der freigegebenen Gesamt-Spec `feat_2799_s7_ampel_weitere.md` gedeckt (Lieferplan-Zeile S7b1). Es ist keine neue PO-Freigabe nötig (PO-Auftrag 2026-12-01, wie bei S7a1 und S7b1a).

## Purpose

Zweiter Teil von Lieferplan-Teil S7b1 der Gesamt-Spec. Das Trip-Briefing übergibt die bezugsbereinigte Ampel (S7b1a) bereits an `render_email_mit_ampel`, doch Klartext und Kompakt der Trip-Mail lösen die Ampel bisher selbst auf und ignorieren sie. Dieser Teil lässt beide die übergebene Ampel übernehmen, damit Nullgrad- und Schneefallgrenze dort nach absoluten Grenzen gestuft werden, sobald S7b2 sie aktiviert. Beide Metriken bleiben außerhalb von `AMPEL_LESER`, daher ändert sich heute keine Ausgabe.

Aufteilung des Lieferplan-Teils S7b1 in drei Teile (Tech-Lead-Entscheidung, Lieferplan-Regel höchstens 5 Produktivdateien je Teil): S7b1a (Funktionen, Trip-HTML, Telegram, SMS), S7b1b (dieser Teil: Trip-Mail Klartext und Kompakt) und S7b1c (Folge-Teil: Orte, nicht Teil dieser Spec).

Grundlage: `docs/context/feat-2799-s7b1b-bezug.md` (Variante B), Gesamt-Spec (AC-22), `feat_2799_s7b1a_bezug.md`, ADR-0106 P6, ADR-0095.

## Source

- **File:** `src/output/renderers/email/__init__.py`
- **Identifier:** `_render_email`, `render_email_mit_ampel`
- **Renderer:** `src/output/renderers/email/plain.py` (`render_plain`), `src/output/renderers/email/compact.py` (`render_compact`)

> **Schicht-Hinweis:** Alles Python-Core. Kein Frontend, keine Go-API, keine Vorlagen-Zahlen.
>
> **Trip/Ortsvergleich-Teilung (#1170):** Es entsteht kein neuer Baustein mit Pendant; die Orte-Renderer folgen in S7b1c über dieselben Funktionen `ampel_mit_bezug` und `bezug_fuer`.
>
> **Mandantentrennung:** Kein neuer Endpunkt und kein neuer Pfad für Nutzerdaten.
>
> **Kanäle:** Keine sichtbare Änderung in E-Mail, Telegram, SMS und Premium-SMS (ADR-0095).

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `feat_2799_s7b1a_bezug.md` | Teil-Spec | `ampel_mit_bezug`, `bezug_fuer`, `render_email_mit_ampel`, Muster Ratsche F002 |
| `feat_2799_s7_ampel_weitere.md` | Gesamt-Spec | Lieferplan, Nachtrag S7b1, AC-22 |
| `src/app/ampel.py` (`resolve_ampel`, `AMPEL_LESER`) | Modul | Auflösung am Einstieg; Metriken außerhalb `AMPEL_LESER` liefern `{}` |
| `src/output/renderers/trip_report.py` | Modul | ruft `render_email_mit_ampel` mit bezugsbereinigter Ampel (unverändert) |
| `src/output/renderers/email/html.py` (~Z. 1655) | Modul | Vorbild Signatur-Spiegel per `inspect.signature` |
| `tests/tdd/test_profil_ampel_kette.py` | Ratsche | F002: `ampel`-Parameter in `src/output` Pflicht-Schlüsselwort, Auflösestellen |
| `tests/tdd/test_2799_s7a1_ampel_ableitung.py`, `tests/golden/email/test_email_compact_golden.py`, `tests/tdd/test_3237_golden_vier_kanaele.py` | Golden-Suiten | Nachweis Byte-Gleichheit |

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/output/renderers/email/plain.py` | MODIFY | neu `render_plain_mit_ampel(..., *, ampel)`; `render_plain` bleibt Einstieg mit `resolve_ampel(dc)`; Signatur-Spiegel |
| `src/output/renderers/email/compact.py` | MODIFY | neu `render_compact_mit_ampel(..., *, ampel)`; `render_compact` bleibt Einstieg mit `resolve_ampel(dc)`; Signatur-Spiegel |
| `src/output/renderers/email/__init__.py` | MODIFY | `_render_email` mit `plain_renderer`/`compact_renderer` (Default bisherige Einstiege); `render_email_mit_ampel` setzt html, plain, compact per `partial(..., ampel=ampel)`; Signatur-Spiegel filtert die Renderer-Parameter |
| `tests/tdd/test_2799_s7b1b_bezug.py` | CREATE | neue Tests (nicht im Limit) |

### Estimated Changes

- Files: 3 Produktivdateien (Limit 5 eingehalten), 1 Testdatei
- LoC: Produktivcode ca. +20/-30 bis +30, Tests ca. 150

**In Scope:** Übernahme der übergebenen Ampel in Klartext und Kompakt der Trip-Mail.

**Out of Scope:**
- Orte (`comparison.py`, `email/compact_compare.py`, `email/compare_html.py`): Teil S7b1c.
- Aktivierung von Nullgrad- und Schneefallgrenze, Anzeigewert, Hinweis „keine Höhe“ (S7b2).
- Ausblick und `trend_zeile` je künftiger Etappe (S7b2).
- Alarm-, Befehls-, Vorschau- und CLI-Pfade (S7c1).

## Implementation Details

1. **`plain.py` und `compact.py`:** je ein zweiter Einstieg `render_plain_mit_ampel(..., *, ampel)` bzw. `render_compact_mit_ampel(..., *, ampel)` mit Pflicht-Schlüsselwort ohne Default (Ratsche F002; ein optionales `ampel=` würde von `**_ignored` in `plain.py:181` und `compact.py:151` still geschluckt). Der bisherige Einstieg `render_plain` bzw. `render_compact` löst weiter `resolve_ampel(dc)` auf und ruft den neuen Einstieg. Die Signatur der bisherigen Einstiege spiegelt die des neuen ohne `ampel` (`inspect.signature`, Muster `html.py:1655`), Direktaufrufer bleiben unverändert.
2. **`email/__init__.py`:** `_render_email` erhält neben `html_renderer` auch `plain_renderer` und `compact_renderer`, Default sind die bisherigen Einstiege (`render_email` bleibt ohne neue Auflösestelle). `render_email_mit_ampel` setzt alle drei per `partial(..._mit_ampel, ampel=ampel)` ein. Der Signatur-Spiegel (`:244-252`) filtert `html_renderer`, `plain_renderer` und `compact_renderer` heraus, damit `render_email_mit_ampel` keine `*_renderer`-Parameter zeigt.
3. **Byte-Gleichheit:** Die Renderer lesen Schwellen nur je `metric_id` über `schwellen_aus_ampel`/`severity_for`, die für Metriken außerhalb `AMPEL_LESER | AMPEL_ABGELEITET` `{}` liefern. Das Entfernen bzw. die Bezugsbereinigung beider Metriken ändert deshalb keine Ausgabe.
4. **Reihenfolge:** RED-Tests, `plain.py`, `compact.py`, `__init__.py`, Goldens prüfen (müssen unverändert bleiben), Adversary.

## Expected Behavior

- **Input:** bezugsbereinigte Ampel aus `trip_report.py`, Etappen-Kennzahlen (`stage_stats`) des Zieltags.
- **Output:** heute byte-gleiche Mail; Klartext und Kompakt verwenden die übergebene statt einer selbst aufgelösten Ampel.
- **Side effects:** keine sichtbare Änderung, keine Datenmigration, keine neuen Alarme.

## Acceptance Criteria

- **AC-1:** Given ein Trip-Briefing mit zur Laufzeit in `AMPEL_LESER` aufgenommener Nullgradgrenze, Vorlage Alpen-Trekking und einer Etappe mit `stage_stats.max_elevation_m` 2400 / When die Mail über `format_email` erzeugt wird / Then stuft der Klartext die Nullgradgrenze nach den absoluten Grenzen 2100, 2400 und 2700 (nicht nach den relativen Offsets), und ohne Höhenangabe in `stage_stats` bleibt die Metrik im Klartext ungestuft
  - Test: Trip-Briefing über den echten Formatter; `AMPEL_LESER` im Test zur Laufzeit erweitert und danach zurückgesetzt; Stufe der Stundenzeile bei 2400 m Bezug gegen leeres `stage_stats` beobachtet.

- **AC-2:** Given dieselbe Konfiguration (Nullgradgrenze in `AMPEL_LESER`, Alpen-Trekking, 2400 m Bezug) / When die Kompakt-Mail über `format_email` erzeugt wird / Then trägt die Kompakt-Mail (Pille bzw. Trend-Token) die Stufe nach den absoluten Grenzen 2100, 2400 und 2700, und ohne Höhenangabe bleibt die Metrik ungestuft
  - Test: Trip-Briefing über den echten Formatter, Kompakt-Teil der Mail; Stufe bei 2400 m Bezug gegen leeres `stage_stats`.

- **AC-3:** Given die neuen Einstiege `render_plain_mit_ampel` und `render_compact_mit_ampel` sowie die bisherigen Einstiege `render_plain` und `render_compact` / When sie aufgerufen werden / Then verlangen die neuen Einstiege `ampel` als Pflicht-Schlüsselwort (TypeError ohne), und die bisherigen Einstiege liefern dieselbe Ausgabe wie der neue Einstieg mit `ampel=resolve_ampel(dc)`
  - Test: Aufruf ohne `ampel` löst TypeError aus; Byte-Gleichheit bisheriger Einstieg gegen `_mit_ampel(ampel=resolve_ampel(dc))`; Wirkung mit von Hand absolut gesetzter Ampel; `tests/tdd/test_profil_ampel_kette.py` grün.

- **AC-4:** Given die Golden-Suiten für Trip-Klartext, Trip-Kompakt (DE und EN) und die vier Kanäle / When sie nach dem Teil laufen / Then sind alle Ausgaben byte-gleich zum Stand vor dem Teil (Gesamt-Spec AC-22), ohne dass ein Golden neu geschrieben wird, und die Ratsche `test_profil_ampel_kette.py` bleibt grün
  - Test: `tests/tdd/test_2799_s7a1_ampel_ableitung.py`, `tests/golden/email/test_email_compact_golden.py`, `tests/tdd/test_3237_golden_vier_kanaele.py` und `tests/tdd/test_profil_ampel_kette.py` unverändert grün; Golden-Dateien im Diff unverändert.

- **AC-5:** Given `render_email` und `render_email_mit_ampel` / When ihre Signaturen geprüft werden / Then zeigt `render_email_mit_ampel` `ampel` als Pflicht-Schlüsselwort und keinen der Parameter `html_renderer`, `plain_renderer`, `compact_renderer`, und `render_email` bleibt in seiner Signatur unverändert
  - Test: Vergleich per `inspect.signature` der echten Funktionen.

## Test Plan

### Automated Tests (TDD RED)

Kein Mock-Theater: echte Aufrufe mit echten Vorlagen; `uv run pytest` nur mit benannten Dateien.

- [ ] Neue Datei `tests/tdd/test_2799_s7b1b_bezug.py`: Wirkung Klartext (AC-1), Wirkung Kompakt (AC-2), Pflicht-`ampel` und Rückwärtskompatibilität (AC-3), Signaturen (AC-5). RED zuerst: heute fehlen die `_mit_ampel`-Einstiege, und Klartext sowie Kompakt lösen die Ampel selbst auf.
- [ ] Golden-Gleichheit (AC-4): die drei Golden-Suiten und die Ratsche laufen unverändert grün, es wird kein Golden regeneriert; `tests/tdd/test_2799_s7b1a_bezug.py` bleibt grün.
- [ ] **Mutations-Gegenproben für den Adversary** (String-Ersetzung mit externer Sicherungskopie, nie `git checkout/stash/reset`): (1) `plain_renderer` in `render_email_mit_ampel` nicht einsetzen, danach AC-1 rot; (2) `compact_renderer` nicht einsetzen, danach AC-2 rot; (3) `ampel=` in `render_plain_mit_ampel` ignorieren und neu auflösen, danach AC-1 rot; (4) `ampel=` in `render_compact_mit_ampel` ignorieren, danach AC-2 rot; (5) Default von `ampel` setzen, danach AC-3 rot; (6) Renderer-Parameter im Signatur-Spiegel nicht filtern, danach AC-5 rot.

### Nachtrag Test-Beobachtung (Phase 5, 2026-12-01, technisch)

Befund beim Schreiben der RED-Tests: Die Nullgradgrenze trägt in Klartext und Kompakt heute keine sichtbare Stufe (ihre Pille ist fest neutral, `helpers.build_metrics_summary_pills` Zweig `freezing_level`; die Klartext-Tabelle hat keine Stufenmarken). Ihre Stufung nach 2100/2400/2700 wird dort erst mit S7b2 sichtbar. AC-1 und AC-2 werden deshalb so beobachtet: Die echte `ampel_mit_bezug` an der Bildungsstelle des Trip-Briefings bekommt bei vorhandenem Bezug zusätzlich eine scharfe Wind-Grenze als Kennzeichen; der Test prüft, dass die übergebene Ampel die Nullgradgrenze absolut (2100/2400/2700) trägt und dass Klartext (`Wind >5 km/h`) und Kompakt (`!!! Wind`) genau diese übergebene Ampel verwenden. Ohne Höhenangabe fehlt die Nullgradgrenze in der übergebenen Ampel. Mutations-Gegenproben (1) bis (4) bleiben damit wirksam.

### Live-E2E (nur `/e2e-verify` gegen Staging)

- [ ] Staging-Trip-Briefing (Mail Klartext und Kompakt) unverändert gegenüber dem Stand vor dem Teil; `briefing_mail_validator.py` gegen echt zugestellte Staging-Mail grün (Exit 0).

## Definition of Done

- [ ] AC-1 bis AC-5 grün, Kern-Schicht 100 % grün, alle 6 CI-Checks grün.
- [ ] Renderer-Commit-Gate: Modus-Matrix-Test und `briefing_mail_validator.py` frisch grün.
- [ ] Adversary VERIFIED inklusive der sechs Mutations-Gegenproben.
- [ ] Staging-Lauf und `/e2e-verify` grün, Prod-Deploy mit Selftest Exit 0; Issue #2799 bleibt offen (S7b1c, S7b2 ff. folgen).

## Known Limitations

- Orte-Renderer lösen die Ampel bis S7b1c selbst auf; solange beide Metriken außerhalb `AMPEL_LESER` stehen, ist das ohne Wirkung.
- Eine Etappe mit weniger als 2 Wegpunkten liefert über `stage_stats` keinen Bezug; die sichere Richtung ist später ein Hinweis statt einer Farbe (S7b2).
- Ausblick künftiger Etappen und `trend_zeile` je Etappe werden weiter mit der Ampel der aktuellen Etappe gefärbt (S7b2).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue (ADR-0106 P6 und ADR-0095 werden umgesetzt, nicht geändert).
- **Rationale:** Variante B (Teilung Trip / Orte) statt einer Scheibe mit sechs Produktivdateien (verletzt das Dateilimit); Selbstableitung aus `stage_stats` in plain/compact verworfen (doppelte Auflösung, Drift-Risiko, weicht vom Muster S7b1a ab). Jeder Teil ist allein byte-gleich und auslieferbar.

## Changelog

- 1.0 2026-12-01: Teil-Spec S7b1b (Trip-Mail Klartext und Kompakt übernehmen die bezugsbereinigte Ampel) aus Analyse `docs/context/feat-2799-s7b1b-bezug.md` abgeleitet
