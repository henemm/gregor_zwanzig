---
entity_id: feat_2799_s7a2_ampel_aktivierung
type: feature
created: 2026-11-28
updated: 2026-11-28
status: draft
superseded_by: [feat_3260_s3c_faerbung_eine_quelle (Ausnahmen von der Färbung)]
version: "1.0"
issue: 2799
epic: 2791
workflow: feat-2799-s7a2-aktivierung
adr: [ADR-0106, ADR-0010, ADR-0095, ADR-0104]
tags: [ampel, aktivierung, bewoelkung, taupunkt, sonnenstunden, sms, kanal-paritaet, epic-2791]
---

# Einstellungen neu S7, Teil-PR S7a2: Ampel-Aktivierung Bewölkung, tiefe Wolken, Taupunkt, Sonnenstunden (#2799)

## Approval

- [ ] Approved

## Purpose

Teil-PR S7a2 der freigegebenen Gesamt-Spec `feat_2799_s7_ampel_weitere.md` (Lieferplan; deckt deren AC-4 bis AC-8, AC-18 und AC-23 ab). Bewölkung (`cloud_total`), tiefe Wolken (`cloud_low`), Taupunkt (`dewpoint`) und Sonnenstunden (`sunshine`, nur Tageswert) werden nach den Grenzen der Vorlage gefärbt, in allen vier Kanälen gleich (E-Mail Trip und Orte, Telegram, SMS, Premium-SMS). Alarm bleibt für alle vier stumm (Vorboten nach ADR-0010, übrige `alarm_ab` = nie). Der Vorbau S7a1 (`faerbt_an`) ist gemergt; hier wird aktiviert.

Grundlage: `docs/context/feat-2799-s7a2-aktivierung.md` (Analyse und Tech-Lead-Entscheidungen), ADR-0106 (P5/P6), ADR-0010, ADR-0095 (Kanal-Parität), ADR-0104 (zweisprachig, Kürzel unübersetzt).

## Source

> **Überholt in diesem Punkt (#3260 S3c, 2026-12-04, Nachtrag ADR-0106):** Die Bestandsausnahmen für gefühlte Temperatur, UV und Neuschnee (ungefärbt in Stundentabelle, Orte-Übersicht, Orte-Stunden) sind aufgehoben; einzige Ausnahme bleibt Sonnenstunden stündlich. Spec: `docs/specs/modules/feat_3260_s3c_faerbung_eine_quelle.md`.

- `src/app/ampel.py`: `AMPEL_LESER` (vier neue ids), `AMPEL_BESTANDSAUSNAHMEN` (`stundentabelle` um `sunshine`, neue Stelle `telegram_stunde`)
- `src/output/tokens/metrics.py`: `_peak_per_ampel_stufe`, `render_threshold_peak_value` (Einfach-Form für CT/CL)
- `src/output/tokens/builder.py`: SU-Token (Tageswert mit Ampel-Stufe)
- `src/output/renderers/narrow.py`: Telegram-Stundenmarke über `faerbt_an("telegram_stunde", …)`, Sonnenstunden-Tageswert in `_overview_line`
- `.claude/hooks/briefing_mail_validator.py`: `_AMPEL_SPALTEN` aus `faerbt_an("stundentabelle", …)` abgeleitet

> **Schicht-Hinweis:** Alles Python-Core (`src/app/`, `src/output/`) plus Validator-Hook. Kein Frontend, keine Go-API, keine Vorlagen-Zahlen (`src/app/ampel_templates.py` bleibt unverändert).
>
> **Trip/Ortsvergleich-Teilung:** Es entsteht kein neuer Baustein mit Pendant. Orte-Übersicht läuft über `faerbt_an("orte_uebersicht", …)` und `build_cv2_metrics`, Orte-Stunden über `hat_ampel`, beide ohne Codeänderung (Analyse).
>
> **Mandantentrennung:** Kein neuer Endpunkt, kein neuer Pfad für Nutzerdaten; die Ampel kommt je Nutzer aus dessen aufgelöster Vorlage. Trotzdem prüft ein Test zwei Nutzer mit verschiedenen Vorlagen (AC-12). `user_id` immer aus dem Auth-Kontext, nie `"default"`.
>
> **Kanäle:** E-Mail (Trip und Orte), Telegram, SMS, Premium-SMS (Premium-SMS folgt der SMS-Form, `premium_sms_format.md` verweist auf `sms_format.md` §3.2a).

## Estimated Scope

- **LoC:** Produktivcode ca. +67 in 5 Dateien; Tests ca. 500 LoC plus angepasste Goldens
- **Files:** 5 Produktiv-Dateien (Limit eingehalten), dazu Tests und Docs
- **Effort:** mittel-hoch (Mail-Inhalt und SMS-Format ändern sich sichtbar)

## Scope

### Affected Files

| Datei | Änderung | LoC (ca.) |
|---|---|---|
| `src/app/ampel.py` | MODIFY: `cloud_total`, `cloud_low`, `dewpoint`, `sunshine` in `AMPEL_LESER`; `sunshine` in `AMPEL_BESTANDSAUSNAHMEN["stundentabelle"]`; neue Stelle `"telegram_stunde": {"sunshine"}` | 10 |
| `src/output/tokens/metrics.py` | MODIFY: `_peak_per_ampel_stufe` nimmt optional `stufe_fn`, `render_threshold_peak_value` reicht sie durch | 12 |
| `src/output/tokens/builder.py` | MODIFY: SU-Token wertet `ampel_stufe` des Tageswerts aus | 10 |
| `src/output/renderers/narrow.py` | MODIFY: Stundenmarke über `faerbt_an("telegram_stunde", …)`, Tagessumme Sonnenstunden in der Überblickszeile gegen die Ampel | 25 |
| `.claude/hooks/briefing_mail_validator.py` | MODIFY: `_AMPEL_SPALTEN` aus `faerbt_an("stundentabelle", …)` | 10 |
| `tests/tdd/test_2799_s7a2_ampel_aktivierung.py` | CREATE (nicht im Limit) | – |
| `tests/tdd/test_renderer_katalog_schwellen.py`, `tests/tdd/test_2799_s7a1_ampel_ableitung.py`, `tests/fixtures/s7a1_ampel/*`, ggf. `tests/helpers/metrik_listen_scan.py` | MODIFY (nicht im Limit) | – |
| `docs/reference/sms_format.md`, `premium_sms_format.md`, `telegram_format.md`, `renderer_email_spec.md`, `api_contract.md` | MODIFY (Doku) | – |

Keine Änderung nötig: `email/html.py`, `email/compare_html.py`, `email/outlook.py` (färben über `faerbt_an`/`severity_for`, Tageswerte des Ausblicks werden gewollt mitgefärbt), `email_spec_validator.py` (hängt an `ampel_zeilen`), Alarm-Code (`ampel_alarm.py`, `alert/hours.py`).

**In Scope:** Aktivierung der vier Metriken, Sonnenstunden nur als Tageswert, SMS-Formfragen (CT/CL, DP, SU), Validator-Ableitung, Ratschen, Verhaltenstest „kein Alarm“.

**Out of Scope:** Nacht-Tiefsttemperatur und Schneehöhe (S7a3), Nullgrad-/Schneefallgrenze (S7b), Alarm-Änderungen (S7c), Frontend, neue Grenzwerte.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `feat_2799_s7_ampel_weitere.md` | Gesamt-Spec | Lieferplan, AC-4 bis AC-8, AC-18, AC-23 |
| `feat_2799_s7a1_ampel_ableitung.md` (gemergt, PR #3505) | Vorbau | `faerbt_an`, `AMPEL_BESTANDSAUSNAHMEN` |
| `src/app/ampel_templates.py` | Vorlagen | Grenzen (nur lesen); „Alarm ab“ = NIE für alle vier |
| `src/services/ampel_alarm.py` | Alarm-Engine | `AMPEL_FELDER` ohne die vier, bleibt Sperre 1 |
| ADR-0010 | ADR | Vorboten (Taupunkt, Bewölkung) ohne Alarm |
| ADR-0095 / ADR-0104 | ADR | Kanal-Parität; Kürzel `CT`, `CL`, `DP`, `SU` unübersetzt |
| `tests/tdd/test_ampel_vorlagen_gleich_einstellungen_doku.py` | Ratsche | Vorlagenzahlen gegen Doku |
| `briefing_mail_validator.py`, `email_spec_validator.py` | Validatoren | echte Staging-Mail |
| Renderer-Commit-Gate | Gate | Modus-Matrix-Test und Validator frisch grün |

## Implementation Details

1. **Aktivierung** über `AMPEL_LESER`. Pille (Tageswert, schärfster Wert je Seite), Orte-Übersicht (`sunny_hours`, Tag), Ausblick und SMS färben automatisch über die S7a1-Mechanik.
2. **Sonnenstunden nur Tageswert:** die Spalte `sunshine` der Trip-Stundentabelle trägt stündlich `dni_wm2`; ohne Ausnahme wären Nacht- und trübe Stunden orange. Daher `sunshine` in der Bestandsausnahme `stundentabelle` und in der neuen Stelle `telegram_stunde` (kein zweiter Mechanismus). Orte-Stunden schließen `sunshine` schon über `HOURLY_EXCLUDED_METRIC_IDS` aus.
3. **Telegram-Tageswert:** `_overview_line` prüft die Tagessumme der Sonnenstunden gegen die Ampel und setzt die Marke wie bei anderen Tageswerten.
4. **SMS-Formen (Tech-Lead-Entscheidung, PO delegiert Formatfragen):**
   - CT/CL: Einfach-Form bleibt (`CT:SCT@10`, bei Verschlechterung `CT:SCT@10(OVC@14)`); der Zeitpunkt ist die erste gelbe Stunde. Technisch reicht `render_threshold_peak_value` die `stufe_fn` an `_peak_per_ampel_stufe` durch.
   - DP und SU folgen der SMS-Ampel-Form aller Ampel-Metriken: unter Gelb `DP:-` bzw. `SU:-`, sonst Wert (DP mit `@hh` der ersten gelben Stunde und Spitze, SU als Tageswert ohne Stunde, z. B. `SU:0`). Bewusste sichtbare Änderung gegenüber heute (`SU:8`, `DP:19@14`); Begründung: Kanal-Parität und einheitliche Lesart „nur Auffälliges steht im Token“.
5. **Alarm:** keine Codeänderung. Zwei unabhängige Sperren bestehen (`AMPEL_FELDER` ohne die vier; `alarm_ab` = nie in allen sieben Vorlagen), dazu ADR-0010 für die Vorboten. Nachweis nur per Verhaltenstest.
6. **Validator:** `_AMPEL_SPALTEN` wird aus `faerbt_an("stundentabelle", …)` abgeleitet (Drift-Freiheit, Gesamt-Spec AC-18); dadurch werden zusätzlich Temperatur und Sicht geprüft. Fehlalarme (Sicht-Einheit, Wolken-Symbolform) werden im Validator behoben. Lauf gegen frisch gerenderte Mail vor dem Push.
7. **Reihenfolge:** Teil-Spec, RED-Tests je Kanal, `ampel.py`, `metrics.py`, `builder.py`, `narrow.py`, Validator samt Lauf, Goldens regenerieren (`GOLDEN_S7A1_SCHREIBEN=1`) und prüfen, Docs, Adversary.

## Expected Behavior

- **Input:** Wetterdaten, aufgelöste Ampel des Nutzers (Vorlage), gewählte Metriken.
- **Output:** Bewölkung, tiefe Wolken, Taupunkt und der Sonnenstunden-Tageswert tragen in E-Mail, Telegram, SMS und Premium-SMS dieselbe Stufe; Stundenzellen für Sonnenstunden bleiben ungefärbt.
- **Side effects:** SMS-/Premium-SMS-Token `DP` und `SU` zeigen unter Gelb `-` (sichtbare Formatänderung, dokumentiert); keine Datenmigration, keine neuen Alarme.

## Acceptance Criteria

- **AC-1:** Given Vorlage Allgemein (Bewölkung oben gelb ab 60, orange ab 85 %) und ein Tag mit Bewölkung 70 % / When das Trip-Briefing als E-Mail, Telegram, SMS und Premium-SMS erzeugt wird / Then ist die Bewölkung in allen vier Kanälen gelb, in der Trip-Stundentabelle, der Pille und der Telegram-Marke `@h`, und im SMS-Token steht die Einfach-Form (`CT:SCT@10`) mit der ersten gelben Stunde
  - Test: Trip-Briefing über die echten Renderer aller vier Kanäle; Zelle, Pille, Marke und Token geprüft.

- **AC-2:** Given Vorlage Skitouren (tiefe Wolken oben gelb ab 40, orange ab 70, rot ab 90 %) und tiefe Wolken von 75 % / When das Briefing erzeugt wird / Then sind die tiefen Wolken in E-Mail, Telegram, SMS und Premium-SMS orange (SMS-Token `CL` in Einfach-Form mit Zeitpunkt der ersten gelben Stunde), und es entsteht kein Alarm
  - Test: Renderer-Test je Kanal mit Vorlage Skitouren; CL-Token auf exakte Zeichenfolge, nie Zahlform.

- **AC-3:** Given Vorlage Alpen-Trekking (Taupunkt oben gelb ab 16, orange ab 18, rot ab 21 °C) und ein Taupunkt von 19 °C / When das Briefing erzeugt wird / Then ist der Taupunkt in E-Mail (Trip und Orte), Telegram, SMS und Premium-SMS orange, und das SMS-Token `DP` zeigt Wert mit `@hh` der ersten gelben Stunde und Spitze, an einem Tag unter 16 °C dagegen `DP:-`
  - Test: Renderer-Test je Kanal mit zwei Tagen (19 °C und 12 °C); DP-Token auf exakte Zeichenfolge.

- **AC-4:** Given Vorlage Wandern (Sonnenstunden unten orange unter 1 h, gelb unter 3 h) und ein Tageswert von 0,5 Sonnenstunden / When das Briefing erzeugt wird / Then ist der Tageswert in Pille, Orte-Übersicht, Telegram-Überblickszeile, SMS und Premium-SMS orange, und die SMS-Form lautet `SU:0` (bei Tageswert ab 3 h `SU:-`)
  - Test: Renderer-Test je Kanal mit Tageswerten 0,5 h und 8 h; SU-Token und Überblickszeile geprüft.

- **AC-5:** Given Vorlage Wandern, eine Trip-Etappe mit Nachtstunden und trüben Stunden (stündlicher Strahlungswert 0) / When die Trip-Stundentabelle und die Telegram-Stundenzeilen erzeugt werden / Then ist keine Sonnenstunden-Zelle und keine Telegram-Stundenzeile orange oder rot gefärbt oder mit `@h` markiert, während der Tageswert gefärbt bleibt
  - Test: Trip-Mail und Telegram über die echten Renderer; Zellen der Spalte Sonne und Stundenzeilen ohne Färbung, Tageswert mit Färbung.

- **AC-6:** Given Vorlage Skitouren und ein Tag, an dem Bewölkung (100 %, orange), tiefe Wolken (95 %, rot), Taupunkt (24 °C, rot) und Sonnenstunden (0 h, orange) jeweils von grün auf ihre schärfste Stufe wechseln / When der Alarm-Lauf prüft / Then wird für Bewölkung, tiefe Wolken, Taupunkt und Sonnenstunden kein Alarm in irgendeinem der vier Kanäle versendet, ein gleichzeitiger Böen-Stufenwechsel alarmiert dagegen weiter
  - Test: Alarm-Lauf über die echte Alarm-Pipeline, Versand je Kanal beobachtet (kein Versand für die vier, Versand für Böen).

- **AC-7:** Given mittlere Wolken, hohe Wolken, Luftfeuchte, Luftdruck und Niederschlagsart mit Extremwerten (Wolken mittel 100 %, Feuchte 100 %) im Briefing / When E-Mail, Telegram, SMS und Premium-SMS erzeugt werden / Then bleiben diese Werte ungefärbt und lösen keinen Alarm aus (Abgrenzung zu den neu gefärbten Metriken)
  - Test: Renderer-Test je Kanal mit Extremwerten; Alarm-Lauf ohne Versand.

- **AC-8:** Given dieselben Eingaben für die vier Metriken in einem Trip- und einem Orte-Briefing / When E-Mail, Telegram, SMS und Premium-SMS erzeugt werden / Then tragen alle Kanäle je Metrik dieselbe Farbstufe (Kanal-Parität), SMS und Premium-SMS sind byte-gleich, und das SMS-Gesamtbild bleibt bei höchstens 160 Zeichen
  - Test: Paritätstest über die vier Renderer; Zeichenbudget-Test der SMS mit allen vier Tokens und Spitzenwerten.

- **AC-9:** Given die Zuordnung der Ampel-Stellen / When die Ratsche die gefärbte Menge je Stelle bildet / Then ist sie `AMPEL_LESER` minus der benannten Bestandsausnahme (Stundentabelle und Telegram-Stunde ohne Sonnenstunden, Pille und SMS ohne Ausnahme), und die vier Metriken sind in `AMPEL_LESER` enthalten
  - Test: pytest-Ratsche über `faerbt_an` je Stelle; Doku-Ratsche der Vorlagen bleibt grün.

- **AC-10:** Given eine echt gerenderte Trip-Mail mit gefärbten Spalten für Bewölkung, tiefe Wolken, Taupunkt, Temperatur und Sicht / When `briefing_mail_validator.py` prüft / Then leitet er seine Ampel-Spalten aus `faerbt_an("stundentabelle", …)` ab, besteht ohne Fehlalarm (Sicht-Einheit, Wolken-Symbolform), und eine nachträglich aufgenommene Metrik erscheint ohne Validator-Änderung in der Prüfung (keine Drift)
  - Test: Validator-Lauf gegen frisch gerenderte Mail; Test, dass die abgeleitete Spaltenmenge der Stundentabellen-Menge entspricht; Staging-Lauf in `/e2e-verify`.
  - Umsetzungshinweis (nach Rebase auf #3260 S1d): Der Validator führt seine Ampel-Spalten als handgeschriebene Liste (`_AMPEL_SPALTEN`, kein Produktimport, S1d-Prinzip „Validator-Soll von Hand"). Die Drift-Freiheit sichert die pytest-Gleichheitsratsche `test_ac10_validator_prueft_genau_die_stundentabellen_menge` (Validator-Liste == `faerbt_an("stundentabelle", …)`); `test_ac10_drift_ratsche_meldet_nachgeruestete_metrik` belegt, dass eine nur in `AMPEL_LESER` nachgerüstete Metrik die Ratsche rot macht.

- **AC-11:** Given die Orte-Übersicht eines Orts-Briefings mit Bewölkung, tiefen Wolken, Taupunkt und Sonnenstunden (Tag) sowie die Orte-Stundenansicht / When die Mail erzeugt wird / Then sind die Tageswerte der vier Metriken in der Übersicht gefärbt, in den Orte-Stunden Bewölkung, tiefe Wolken und Taupunkt gefärbt, Sonnenstunden dort nicht vorhanden, und `email_spec_validator.py` besteht
  - Test: Orte-Briefing über den echten Renderer; Staging-Mail durch `email_spec_validator.py`.

- **AC-12:** Given zwei verschiedene Nutzer A (Vorlage Wandern, Bewölkung gelb ab 70 %) und B (Vorlage Allgemein, Bewölkung gelb ab 60 %) mit derselben Wetterlage (Bewölkung 65 %) / When für beide das Briefing erzeugt wird / Then ist die Bewölkung bei A ungefärbt und bei B gelb, ohne Vermischung und ohne Fallback auf `"default"`
  - Test: Zwei-Nutzer-Test mit getrennten Datenverzeichnissen über die echten Renderer. Nutzer-Datenpfad ist sonst unverändert (kein neuer Endpunkt).

## Test Plan

### Automated Tests (TDD RED)

- [ ] Neue Datei `tests/tdd/test_2799_s7a2_ampel_aktivierung.py`: Färbung je Metrik und Kanal über die echten Renderer (AC-1 bis AC-5, AC-7, AC-8, AC-11), Alarm-Lauf ohne Versand für die vier Metriken (AC-6), Ratsche je Stelle (AC-9), Validator-Ableitung (AC-10), Zwei-Nutzer-Test (AC-12). RED zuerst aus Nutzersicht: Zelle, Marke und Token sind heute ungefärbt bzw. `SU:8`/`DP:19@14`.
- [ ] Kippende Bestandstests anpassen: `tests/tdd/test_renderer_katalog_schwellen.py:295-312` (`test_ac8_dewpoint_and_sunshine_pill_stay_neutral`), in `tests/tdd/test_2799_s7a1_ampel_ableitung.py` die „ohne Aktivierung“-Gegentests (um :439, :526, :532, :611 `HEUTE_GETOENT_STUNDENTABELLE`) und die Goldens `tests/fixtures/s7a1_ampel/*` (14 Dateien, per `GOLDEN_S7A1_SCHREIBEN=1` regeneriert und Diff geprüft: nur die vier Metriken ändern sich); `tests/helpers/metrik_listen_scan.py:298-302` (Register, falls neue Konstante).
- [ ] Renderer-Commit-Gate: Modus-Matrix-Test und `briefing_mail_validator.py` bzw. `email_spec_validator.py` frisch grün vor dem Commit.
- [ ] **Mutations-Gegenproben für den Adversary** (String-Ersetzung mit externer Sicherungskopie, nie `git checkout/stash/reset`): (1) Sonnenstunden-Ausnahme in `stundentabelle` bzw. `telegram_stunde` entfernen, danach muss AC-5 rot werden; (2) `stufe_fn` in `_peak_per_ampel_stufe` weglassen, AC-1 und AC-2 rot (Zahlform statt `CT:SCT@10`); (3) SU-Ampel im Token-Builder weglassen, AC-4 rot (`SU:8` statt `SU:0`/`SU:-`); zusätzlich eine der vier ids aus `AMPEL_LESER` streichen, AC-1 bis AC-4 und AC-9 rot.

### Live-E2E (nur `/e2e-verify` gegen Staging)

- [ ] Echt zugestellte Trip-Mail durch `briefing_mail_validator.py`, Orte-Mail durch `email_spec_validator.py`; Telegram- und SMS-Ausgabe aus dem Staging-Lauf.

## Dokumentations-Nachzug

- `docs/reference/sms_format.md` (Abschnitte um :252 und :265): Tokens `CT`/`CL` Einfach-Form mit Ampel-Zeitpunkt, `DP`/`SU` mit `-` unter Gelb, Beispiele `DP:-`, `SU:0`; `premium_sms_format.md` (Verweis auf §3.2a, Änderung benennen).
- `docs/reference/telegram_format.md` (:55, :153): Sonnenstunden nur als Tageswert gefärbt, nie `@h` an Stundenzeilen.
- `docs/reference/renderer_email_spec.md` (:332-346): Ampel-Metriken-Liste um die vier, Sonnenstunden-Ausnahme der Stundentabelle.
- `docs/reference/api_contract.md` (:862, :2503) samt Changelog-Eintrag.

## Definition of Done

- [ ] AC-1 bis AC-12 grün in `tests/tdd/test_2799_s7a2_ampel_aktivierung.py`, kippende Bestandstests und Goldens angepasst, Kern-Schicht 100 % grün, alle 6 CI-Checks grün.
- [ ] Validatoren frisch grün (Renderer-Commit-Gate), Doku-Nachzug erledigt.
- [ ] Adversary VERIFIED inklusive der drei Mutations-Gegenproben.
- [ ] Staging-Lauf und `/e2e-verify` grün, Prod-Deploy mit Selftest Exit 0; Issue #2799 bleibt offen (S7a3 folgt).

## Known Limitations

- SMS und Premium-SMS: `DP` und `SU` zeigen unter Gelb `-` statt des Werts; Empfänger, die den Wert bisher lasen, sehen ihn nur noch an auffälligen Tagen (bewusst, ADR-0095 Parität).
- Sonnenstunden werden nur als Tageswert gefärbt; Stundenzellen und Stundenzeilen bleiben ungefärbt.
- Das 3-Tage-Ausblick-Raster färbt die Tageswerte der vier Metriken mit (kein Sonderweg).
- Der Validator prüft durch die volle Ableitung zusätzlich Temperatur und Sicht; mögliche Fehlalarme werden im selben Teil behoben.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue (ADR-0106 P5/P6, ADR-0010, ADR-0095 und ADR-0104 werden umgesetzt, nicht geändert).
- **Rationale:** Die Formfragen CT/CL, DP, SU sind Formatdetails innerhalb der bestehenden SMS-Ampel-Form und vom PO an den Tech Lead delegiert; kein Entscheidungsflächen-Wechsel.

## Changelog

- 2026-11-28: Teil-Spec S7a2 aus Analyse `docs/context/feat-2799-s7a2-aktivierung.md` und Lieferplan der Gesamt-Spec abgeleitet
