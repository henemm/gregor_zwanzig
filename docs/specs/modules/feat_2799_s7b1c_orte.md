---
entity_id: feat_2799_s7b1c_orte
type: feature
created: 2026-12-02
updated: 2026-12-02
status: draft
version: "1.0"
issue: 2799
epic: 2791
workflow: feat-2799-s7b1c-orte
adr: [ADR-0106, ADR-0095]
tags: [ampel, vorbau, bezugshoehe, nullgradgrenze, schneefallgrenze, kanal-paritaet, ortsvergleich, epic-2791]
---

# Einstellungen neu S7, Teil-PR S7b1c: Bezugshöhe je Ort in den Orte-Renderern (#2799)

## Approval

- [ ] Approved

> Dieser Teil ist technisch, ohne sichtbare Änderung, und von der freigegebenen Gesamt-Spec `feat_2799_s7_ampel_weitere.md` gedeckt (Lieferplan-Zeile S7b1). Es ist keine neue PO-Freigabe nötig (PO-Auftrag 2026-12-01, wie bei S7a1, S7b1a und S7b1b).

## Purpose

Dritter und letzter Teil von Lieferplan-Teil S7b1 der Gesamt-Spec. Die Orte-Renderer (Ortsvergleich) lösen die Ampel bisher einmal je Vergleich aus der Vorlage auf. Dieser Teil bildet je Ort die bezugsbereinigte Ampel `ampel_mit_bezug(resolve_ampel(preset), bezug_fuer(loc_result.location))` mit der Ortshöhe (`SavedLocation.elevation_m`) als Bezug. Damit werden Nullgrad- und Schneefallgrenze je Ort nach absoluten Grenzen gestuft, sobald S7b2 sie aktiviert. Beide Metriken bleiben außerhalb von `AMPEL_LESER`, daher ändert sich heute keine Ausgabe.

Aufteilung des Lieferplan-Teils S7b1 in drei Teile (Lieferplan-Regel höchstens 5 Produktivdateien je Teil): S7b1a (Funktionen, Trip-HTML, Telegram, SMS), S7b1b (Trip-Mail Klartext und Kompakt) und S7b1c (dieser Teil: Orte).

Grundlage: `docs/context/feat-2799-s7b1c-orte.md`, Gesamt-Spec (AC-22), `feat_2799_s7b1a_bezug.md`, `feat_2799_s7b1b_bezug.md`, ADR-0106 P6, ADR-0095.

## Source

- **File:** `src/output/renderers/comparison.py`
- **Identifier:** `render_comparison_text`, `render_compare_telegram`, `render_compare_sms` (`_render_compare_sms_body`, `_sms_location_variants`)
- **Weitere Renderer:** `src/output/renderers/email/compact_compare.py` (Orte-Kompakt), `src/output/renderers/email/compare_html.py` (`_per_location`)

> **Schicht-Hinweis:** Alles Python-Core. Kein Frontend, keine Go-API, keine Vorlagen-Zahlen.
>
> **Trip/Ortsvergleich-Teilung (#1170):** Es entsteht kein neuer Baustein und kein Pendant. Die Orte-Renderer nutzen dieselben Funktionen `ampel_mit_bezug` und `bezug_fuer` wie das Trip-Briefing (S7b1a).
>
> **Mandantentrennung:** Kein neuer Endpunkt, kein neuer Pfad für Nutzerdaten, reine Durchreichung im Renderer.
>
> **Kanäle:** Keine sichtbare Änderung in E-Mail, Telegram, SMS und Premium-SMS (ADR-0095); alle Kanäle des Ortsvergleichs übernehmen dieselbe Ampel je Ort.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `feat_2799_s7b1a_bezug.md` | Teil-Spec | `ampel_mit_bezug`, `bezug_fuer` (live) |
| `feat_2799_s7b1b_bezug.md` | Teil-Spec | Trip Klartext/Kompakt, Muster Wirkungstest |
| `feat_2799_s7_ampel_weitere.md` | Gesamt-Spec | Lieferplan, Nachtrag S7b1, AC-22 |
| `src/app/ampel.py` (`resolve_ampel`, `ampel_mit_bezug`, `bezug_fuer`, `AMPEL_LESER`) | Modul | Auflösung und Bezugsbereinigung; Metriken außerhalb `AMPEL_LESER` liefern `{}` |
| `src/app/user.py` (`SavedLocation.elevation_m`) | Modul | Pflichtfeld, Bezugshöhe je Ort |
| `tests/golden/test_vergleichs_mail_golden.py`, `tests/helpers/vergleichs_mail_fixture.py` | Golden-Suite | Orte HTML/Klartext DE/EN, Telegram/SMS; Nachweis Byte-Gleichheit |
| `tests/tdd/test_orte_kompakt_mail.py`, `test_3172_orte_sms_token_zeile.py`, `test_3047_runde7_orte_kanaele.py` | Tests | bestehende Orte-Verhaltenstests |
| `tests/tdd/test_profil_ampel_kette.py` | Ratsche | Auflösestellen der Ampel in `src/output` |

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/output/renderers/comparison.py` | MODIFY | Klartext: je Ort `ampel_ort` in der Ortsschleife für Stundenzellen und Ausblick; Telegram: je Ort `ampel_mit_bezug` im Ausblick-Tupel, nur wenn `ampel is not None`; SMS: je Ort `ampel_mit_bezug(ampel, bezug_fuer(loc.location))` vor `_sms_location_variants` |
| `src/output/renderers/email/compact_compare.py` | MODIFY | Ausblickzeile je Ort mit `ampel_ort` |
| `src/output/renderers/email/compare_html.py` | MODIFY | `_per_location`: einmal `ampel_ort` je Ort für Stundentabelle und Ausblick; Kopf (`vorlage_label`) und Übersichtstabelle bleiben bei `ampel` |
| `tests/golden/vergleichs_mail/ortsvergleich_3orte_kompakt.de.txt`, `…kompakt.en.txt` und `tests/golden/test_orte_kompakt_golden.py` | CREATE | Byte-Golden der Orte-Kompakt-Mail aus dem heutigen Code, vor der Änderung als eigener Commit |
| `tests/tdd/test_2799_s7b1c_orte.py` | CREATE | RED-Wirkungstests je Kanal |

### Estimated Changes

- Files: 3 Produktivdateien (Limit 5 eingehalten), neue Testdateien und Golden
- LoC: Produktivcode ca. +15 bis +25, Tests ca. 150

**In Scope:** Übernahme der je Ort bezugsbereinigten Ampel in Orte-Klartext, Orte-Telegram, Orte-SMS und Premium-SMS, Orte-Kompakt und Orte-HTML (Stundentabelle und Ausblick je Ort); vorab ein Byte-Golden der Orte-Kompakt-Mail.

**Out of Scope:**
- Übersichtstabelle (Spalten = Orte) und Kopf (Vorlagen-Label) bleiben bei der Preset-Ampel (S7b2).
- Aktivierung von Nullgrad- und Schneefallgrenze, Anzeigewert, Hinweis „keine Höhe“, SMS-Verhaltenstest (S7b2).
- Alarm-, Befehls- und Vorschau-Pfade (`compare_alert.py`, `alert_channel_texts.py`, `placements_view_service.py`) bleiben bei `resolve_ampel(preset)` (S7c1).
- Keine Änderung an Schema, Endpunkten oder Datenmodell.

## Implementation Details

1. **Je Ort einmal rechnen:** an der Stelle, an der heute `ampel` in den Ortsblock geht, entsteht `ampel_ort = ampel_mit_bezug(ampel, bezug_fuer(loc_result.location))` und wird an Stundenzellen und Ausblick dieses Orts durchgereicht. Keine neue Funktion.
2. **Telegram ohne Preset:** ist `ampel is None`, wird `None` durchgereicht und `ampel_mit_bezug` nicht aufgerufen (sonst `dict(None)` mit TypeError).
3. **SMS:** die Ampel wird je Ort vor dem Bau der Varianten gesetzt, nicht global; der Kürzungspfad `_sms_fit_locations` bekommt Varianten je Ort.
4. **Fehler-Orte:** ein Ort mit `error` bekommt die Ampel ebenfalls je Ort (unschädlich), rendert aber weiter nur `n/a`.
5. **Übersicht und Kopf:** `_render_overview_table` und `vorlage_label` in `compare_html.py` sowie die entsprechenden Übersichtsteile in Klartext und Telegram nutzen weiter die Preset-Ampel.
6. **Byte-Gleichheit:** `ampel_mit_bezug` entfernt oder verschiebt nur die relativen Metriken, die außerhalb `AMPEL_LESER` niemand liest. Deshalb bleibt jede Ausgabe byte-gleich.
7. **Reihenfolge:** erst das Orte-Kompakt-Golden aus heutigem Code (eigener Commit), dann RED-Tests, dann `comparison.py`, `compact_compare.py`, `compare_html.py`, Goldens prüfen (unverändert), Adversary.

## Expected Behavior

- **Input:** Preset-Ampel des Ortsvergleichs, je Ort `elevation_m`.
- **Output:** heute byte-gleiche Ausgabe; je Ort wird die bezugsbereinigte Ampel verwendet.
- **Side effects:** keine sichtbare Änderung, keine Datenmigration, keine neuen Alarme.

## Acceptance Criteria

- **AC-1:** Given ein Ortsvergleich mit zur Laufzeit in `AMPEL_LESER` aufgenommener Nullgradgrenze, einer Vorlage mit relativer Grenze und zwei Orten mit gleichen Wetterdaten, aber verschiedener Höhe (`elevation_m`) / When die Orte-Mail als HTML, Klartext und Kompakt erzeugt wird / Then stuft die Stundentabelle bzw. der Ausblick je Ort nach der eigenen Ortshöhe, sodass sich die Stufe der beiden Orte unterscheidet
  - Test: Ortsvergleich über die echten Renderer; `AMPEL_LESER` per monkeypatch erweitert; Stufe von Ort A gegen Ort B in HTML-Stundentabelle und -Ausblick, Klartext und Kompakt-Ausblickzeile beobachtet.

- **AC-2:** Given derselbe Ortsvergleich mit zwei Orten verschiedener Höhe und gleichen Wetterdaten / When Telegram und SMS (inklusive Premium-SMS) erzeugt werden / Then unterscheiden sich Einfach-Zelle und Ausblick im Telegram sowie die `@h`-Marke in der SMS je Ort nach der Ortshöhe
  - Test: echte Aufrufe von `render_compare_telegram` und `render_compare_sms`; Zeile bzw. Marke je Ort verglichen.

- **AC-3:** Given derselbe Ortsvergleich mit aktivierter Nullgradgrenze / When die Übersichtstabelle (Spalten = Orte) und der Kopf mit dem Vorlagen-Label erzeugt werden / Then bleiben beide unverändert bei der Preset-Ampel, gleich der Ausgabe ohne Bezug je Ort
  - Test: Übersichtstabelle und Kopf der echten Mail gegen den Stand mit direkt aufgelöster Preset-Ampel verglichen.

- **AC-4:** Given ein Telegram-Ortsvergleich ohne Preset (Ampel `None`) / When er erzeugt wird / Then entsteht die Nachricht fehlerfrei und ohne Ampelstufen, und `ampel_mit_bezug` wird nicht aufgerufen
  - Test: `render_compare_telegram` ohne Preset über echte Orte; kein TypeError, Ausgabe ohne Stufenzeichen.

- **AC-5:** Given die Golden-Suiten für Orte (HTML und Klartext DE und EN, Telegram, SMS) und das neue Orte-Kompakt-Golden DE und EN ohne Aktivierung der neuen Metriken / When sie nach dem Teil laufen / Then sind alle Ausgaben byte-gleich zum Stand vor dem Teil (Gesamt-Spec AC-22), ohne dass ein Golden neu geschrieben wird
  - Test: `tests/golden/test_vergleichs_mail_golden.py`, neues Kompakt-Golden, `test_3172_orte_sms_token_zeile.py`, `test_orte_kompakt_mail.py`, `test_3047_runde7_orte_kanaele.py` und `test_profil_ampel_kette.py` grün; bestehende Golden-Dateien im Diff unverändert, das Kompakt-Golden stammt aus einem früheren eigenen Commit.

- **AC-6:** Given ein Ortsvergleich mit einem Fehler-Ort (`error`) neben einem gültigen Ort / When die Mail und die Kanaltexte erzeugt werden / Then zeigt der Fehler-Ort weiter `n/a` und der gültige Ort wird unverändert gestuft
  - Test: Vergleich mit einem Ort mit gesetztem `error`; Fehler-Ort zeigt `n/a` in jedem Kanal, gültiger Ort trägt seine Stufe.

## Test Plan

### Automated Tests (TDD RED)

Kein Mock-Theater: echte Aufrufe mit echten Vorlagen und echten `SavedLocation`; `uv run pytest` nur mit benannten Dateien.

- [ ] Vorab (eigener Commit): Byte-Golden der Orte-Kompakt-Mail DE und EN aus dem heutigen Code mit Golden-Test; muss vor und nach der Änderung grün sein.
- [ ] Neue Datei `tests/tdd/test_2799_s7b1c_orte.py`: Wirkung HTML, Klartext, Kompakt (AC-1), Telegram und SMS (AC-2), Übersicht unverändert (AC-3), Telegram ohne Preset (AC-4), Fehler-Ort (AC-6). RED zuerst: heute nutzen die Orte-Renderer die Preset-Ampel für alle Orte, die beiden Orte stufen gleich.
- [ ] Golden-Gleichheit (AC-5): Orte-Goldens, neues Kompakt-Golden, `test_3172_orte_sms_token_zeile.py`, `test_orte_kompakt_mail.py`, `test_3047_runde7_orte_kanaele.py`, Ratsche `test_profil_ampel_kette.py`, `test_2799_s7b1a_bezug.py` und `test_2799_s7b1b_bezug.py` laufen unverändert grün; es wird kein Golden regeneriert.
- [ ] **Mutations-Gegenproben für den Adversary** (String-Ersetzung mit externer Sicherungskopie, nie `git checkout/stash/reset`): (1) in `compare_html.py` `ampel_ort` durch `ampel` ersetzen, danach AC-1 rot; (2) im Klartext Stundenzellen oder Ausblick wieder mit `ampel` rufen, danach AC-1 rot; (3) in `compact_compare.py` `ampel_ort` durch `ampel` ersetzen, danach AC-1 rot; (4) im Telegram den Bezug weglassen, danach AC-2 rot; (5) in der SMS die Ampel global statt je Ort setzen, danach AC-2 rot; (6) im Telegram `ampel_mit_bezug` ohne `None`-Prüfung rufen, danach AC-4 rot; (7) Übersichtstabelle auf `ampel_ort` umstellen, danach AC-3 rot.

### Live-E2E (nur `/e2e-verify` gegen Staging)

- [ ] Staging-Orte-Mail (DE und EN) unverändert gegenüber dem Stand vor dem Teil; `email_spec_validator.py` gegen echt zugestellte Staging-Mail grün (Exit 0); Telegram-Live unverändert.

## Definition of Done

- [ ] AC-1 bis AC-6 grün, Kern-Schicht 100 % grün, alle 6 CI-Checks grün.
- [ ] Renderer-Commit-Gate: Modus-Matrix-Test und `email_spec_validator.py` frisch grün.
- [ ] Adversary VERIFIED inklusive der sieben Mutations-Gegenproben.
- [ ] Staging-Lauf und `/e2e-verify` grün, Prod-Deploy mit Selftest Exit 0; Issue #2799 bleibt offen (S7b2 folgt).

## Known Limitations

- Übersichtstabelle und Kopf (Vorlagen-Label) nutzen bis S7b2 die Preset-Ampel; je Spalte bezugsbereinigt wird erst dort.
- Alarm-, Befehls- und Vorschau-Pfade lösen die Ampel weiter ohne Bezug auf (S7c1); solange beide Metriken außerhalb `AMPEL_LESER` stehen, ist das ohne Wirkung.
- Ein Ort ohne brauchbare Höhe liefert keinen Bezug; die sichere Richtung ist später ein Hinweis statt einer Farbe (S7b2).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue (ADR-0106 P6 und ADR-0095 werden umgesetzt, nicht geändert).
- **Rationale:** Variante B (Teilung Trip / Orte) statt einer Scheibe mit zu vielen Produktivdateien; je Ort einmal rechnen mit denselben Funktionen wie beim Trip (#1170) statt einer eigenen Orte-Ableitung. Jeder Teil ist allein byte-gleich und auslieferbar.

## Changelog

- 1.0 2026-12-02: Teil-Spec S7b1c (Orte-Renderer übernehmen je Ort die bezugsbereinigte Ampel) aus Analyse `docs/context/feat-2799-s7b1c-orte.md` abgeleitet
