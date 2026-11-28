---
entity_id: feat_2799_s7a3a_schneehoehe
type: feature
created: 2026-11-28
updated: 2026-11-28
status: draft
version: "1.0"
issue: 2799
epic: 2791
workflow: feat-2799-s7a3-nacht-schnee
adr: [ADR-0106, ADR-0095, ADR-0104, ADR-0042]
tags: [ampel, aktivierung, schneehoehe, sms, kanal-paritaet, epic-2791]
---

# Einstellungen neu S7, Teil-PR S7a3a: Ampel-Aktivierung Schneehöhe (#2799)

## Approval

- [ ] Approved

## Purpose

S7a3 der freigegebenen Gesamt-Spec `feat_2799_s7_ampel_weitere.md` wird geteilt, weil beide Hälften zusammen 7 bis 8 Produktivdateien brauchen (Limit 5). Diese Teil-Spec S7a3a deckt **nur die Schneehöhe** (`snow_depth`) ab: AC-2 und AC-3 (Färbung) sowie AC-23 für die Schneehöhe. Die Schneehöhe wird nach den Grenzen der Vorlage gefärbt, in allen vier Kanälen gleich (E-Mail Trip und Orte, Telegram, SMS, Premium-SMS). Alarm bleibt unverändert (S7c2). Der Vorbau S7a1 (`faerbt_an`) und die Aktivierung S7a2 sind gemergt.

**Teilungsentscheid (Tech Lead):** Die Nacht-Tiefsttemperatur (`temperature_night`) folgt in **S7a3b**. Sie braucht einen neuen sichtbaren Träger in der Trip-Mail (Pille „Nacht“); das ist ein PO-Entscheid, der vor der S7a3b-Spec per `AskUserQuestion` eingeholt wird (Varianten: Pille neu vs. AC-15 für die Mail zurücknehmen; Null-Form `N-` ausdrücklich vorlegen, weil der PO den Nachtwert am 2026-08-03 bewusst als eigene Wahl gefordert hat). **Befund gegen die gemergte Gesamt-Spec:** `temperature_night` ist im Orte-Vergleich weder wählbar noch sichtbar (`compare_metric_catalog.py`, `compare_hourly_metric_ids.py`, `orte_sms.py` `_IMMER_AUS`); AC-15 und AC-23 („Trip und Orte“) gelten für diese Metrik daher nur für Trip und werden in der S7a3b-Teil-Spec korrigiert.

Grundlage: `docs/context/feat-2799-s7a3-nacht-schnee.md` (Analyse und Tech-Lead-Entscheidungen), ADR-0106, ADR-0095 (Kanal-Parität), ADR-0104 (zweisprachig, Kürzel `SD` unübersetzt), ADR-0042.

## Source

- `src/app/ampel.py`: `AMPEL_LESER` (Zeile ~291), neue id `snow_depth`
- `src/output/tokens/builder.py`: `_wintersport` (~366-394) und Aufruf (~618), SD-Regel C; Vorbild für den Ampel-Zugriff ist das SU-Muster (~584)
- `.claude/hooks/briefing_mail_validator.py`: `_AMPEL_SPALTEN` (~1143)
- `.claude/hooks/_soll_aus_konfiguration.py`: `_ORTE_AMPEL` (~1014), optional
- `src/output/renderers/email/helpers.py:880`: Zellentext `"–"` bei 0 (nur Prüfstelle, voraussichtlich keine Änderung)

> **Schicht-Hinweis:** Alles Python-Core (`src/app/`, `src/output/`) plus Validator-Hooks. Kein Frontend, keine Go-API, keine Vorlagen-Zahlen (`src/app/ampel_templates.py` bleibt unverändert).
>
> **Trip/Ortsvergleich-Teilung:** Es entsteht kein neuer Baustein mit Pendant. Orte-Übersicht läuft über `faerbt_an("orte_uebersicht", …)`, Orte-Stunden über `hat_ampel`, beide ohne Codeänderung; Trip-Stundentabelle (`html.py`), Orte-Übersicht (`compare_html.py`) und Telegram-Trip-Marke (`narrow.py`) färben automatisch über die S7a1-Mechanik.
>
> **Mandantentrennung:** Kein neuer Endpunkt, kein neuer Pfad für Nutzerdaten; die Ampel kommt je Nutzer aus dessen aufgelöster Vorlage. Ein Test prüft trotzdem zwei Nutzer mit verschiedenen Vorlagen (AC-10). `user_id` immer aus dem Auth-Kontext, nie `"default"`.
>
> **Kanäle:** E-Mail (Trip und Orte), Telegram, SMS, Premium-SMS (folgt der SMS-Form, `premium_sms_format.md` verweist auf `sms_format.md` §3.2a).

## Estimated Scope

- **LoC:** Produktivcode ca. +30 in 3 bis 4 Dateien; Tests ca. 300 LoC plus angepasste Goldens
- **Files:** 3 Pflicht-Produktivdateien plus 1 optionale (Limit 5 eingehalten), dazu Tests und Docs
- **Effort:** mittel (SMS-Format ändert sich sichtbar nur unter Skitouren/Wintersport, Mail-Inhalt ändert sich)

## Scope

### Affected Files

| Datei | Änderung | LoC (ca.) |
|---|---|---|
| `src/app/ampel.py` | MODIFY: `"snow_depth"` in `AMPEL_LESER` (keine Bestandsausnahme: auch Stundenzelle, Orte-Übersicht und Telegram-Marke färben) | 2 |
| `src/output/tokens/builder.py` | MODIFY: `ampel` an `_wintersport` durchreichen (Aufruf ~618), SD-Regel C | 20 |
| `.claude/hooks/briefing_mail_validator.py` | MODIFY: `snow_depth` in `_AMPEL_SPALTEN` | 3 |
| `.claude/hooks/_soll_aus_konfiguration.py` | MODIFY (optional): `snow_depth` in `_ORTE_AMPEL`, sofern die Orte-Ampelzeilen es brauchen | 2 |
| `tests/tdd/test_2799_s7a3a_schneehoehe.py` | CREATE (nicht im Limit) | – |
| Kippende Bestandstests und Goldens (siehe Test Plan) | MODIFY (nicht im Limit) | – |
| `docs/reference/sms_format.md`, `premium_sms_format.md`, `renderer_email_spec.md`, ggf. `telegram_format.md` | MODIFY (Doku) | – |

Keine Änderung nötig: `email/html.py`, `email/compare_html.py`, `narrow.py`, `orte_sms.py`, `ampel_templates.py`, Alarm-Code (`ampel_alarm.py`, `alert/hours.py`).

**In Scope:** Aktivierung der Schneehöhe in allen vier Kanälen, SMS-Regel C für `SD`, 0-cm-Behandlung, Validator-Spalte, Ratschen, Verhaltenstest „kein Alarm“.

**Out of Scope:** Nacht-Tiefsttemperatur (S7a3b, PO-Entscheid offen), Nullgrad-/Schneefallgrenze (S7b), Alarm-Änderungen inkl. Schneehöhe als Alarmfeld (S7c2), Frontend, neue Grenzwerte, Orte-Telegram-Änderungen.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `feat_2799_s7_ampel_weitere.md` | Gesamt-Spec | Lieferplan, AC-2, AC-3, AC-23, Schwellensemantik |
| `feat_2799_s7a1_ampel_ableitung.md` (gemergt) | Vorbau | `faerbt_an`, `AMPEL_BESTANDSAUSNAHMEN` |
| `feat_2799_s7a2_ampel_aktivierung.md` (gemergt, PR #3525) | Vorgänger | SU-Muster (Null-Form), Validator-Ratsche |
| `src/app/ampel_templates.py` | Vorlagen | Schneehöhe unten: Skitouren (15, 30, 50), Wintersport (10, 20, 40), übrige fünf Vorlagen ohne Grenze; „Alarm ab“ Orange bzw. nie (nur lesen) |
| `src/services/ampel_alarm.py` | Alarm-Engine | `AMPEL_FELDER` ohne Schneehöhe, bleibt Sperre bis S7c2 |
| ADR-0095 / ADR-0104 / ADR-0042 | ADR | Kanal-Parität; Kürzel `SD` unübersetzt |
| `tests/tdd/test_ampel_vorlagen_gleich_einstellungen_doku.py` | Ratsche | Vorlagenzahlen gegen Doku |
| `briefing_mail_validator.py`, `email_spec_validator.py` | Validatoren | echte Staging-Mail |
| Renderer-Commit-Gate | Gate | Modus-Matrix-Test und Validator frisch grün |

## Implementation Details

1. **Aktivierung** über `AMPEL_LESER`: `snow_depth` kommt hinzu, ohne Eintrag in `AMPEL_BESTANDSAUSNAHMEN`. Damit färben automatisch Trip-Stundentabelle, Orte-Übersicht, Orte-Stunden und Ausblick (`hat_ampel`/`severity_for`) sowie die Telegram-Trip-Marke (`@h` zur Stunde des Minimums, da Schneehöhe „unten“ bewertet wird). **Orte-Telegram bleibt unverändert** (nur `STUNDEN_MARKE`, wie S7a2).
2. **Schwellensemantik** (Gesamt-Spec): unten gilt `Wert < Grenze`. Skitouren (15, 30, 50): 25 cm ist `< 30`, nicht `< 15`, also **orange**; 60 cm ist grün. Wintersport (10, 20, 40). Die fünf übrigen Vorlagen haben keine Grenze, also „immer grün“.
3. **SMS-/Premium-SMS-Regel C (Tech-Lead-Entscheidung, Formatfrage vom PO delegiert):** Das Token `SD` zeigt den Wert, wenn die Vorlage für Schneehöhe **keine Grenze** hat **oder** die Stufe **gelb oder schlechter** ist; andernfalls steht die Null-Form `SD-`. Kein `@h`, weil der Tageswert das Tagesmaximum ist. Begründung: Nur Skitouren und Wintersport haben Grenzen; die reine SU-Regel („unter Gelb `-`“) würde `SD` in den übrigen fünf Vorlagen wegen „immer grün“ dauerhaft ausblenden und damit einen bisher lesbaren Wert ohne Grund entfernen. Regel C trennt „Vorlage wertet nicht“ (Wert bleibt, wie heute) von „Vorlage wertet und es ist unauffällig“ (Null-Form, ADR-0095-Lesart wie SU/DP). Umsetzung: `ampel` an `_wintersport` durchreichen, für `SD` das SU-Muster (~584) mit `ampel_metrik_je_kuerzel` und `gelb_oder_schlechter` nutzen, mit Ausnahme „Vorlage ohne Grenze“. Der bestehende `spec.threshold`-Filter (Wert unter Mindestwert ausblenden) bleibt für nutzerdefinierte Grenzen erhalten.
4. **Tageswert** bleibt das Tagesmaximum (`snow_depth_cm`, Aggregation max).
5. **0 cm:** Zellentext bleibt `"–"` (`helpers.py:880`, `f"{val}" if val else "–"`), die Zelle wird aber nach der Stufe getönt (unter Skitouren rot, fachlich korrekt: 0 < 15). Die Tönung hängt am Wert `0`, nicht am Text; es darf kein `if val`-Guard die 0 vor der Tönung verschlucken. `None` bleibt neutral (keine Tönung, keine Token-Änderung).
6. **Alarm:** keine Codeänderung. Die Schneehöhe ist kein `AmpelFeld`; Alarm folgt erst in S7c2. Nachweis per Verhaltenstest.
7. **Validator:** `_AMPEL_SPALTEN` wird um `snow_depth` erweitert; die Gleichheitsratsche `test_ac10_validator_prueft_genau_die_stundentabellen_menge` (Validator-Liste == `faerbt_an("stundentabelle", …)`) bleibt die Drift-Sicherung. Falls `snow_depth` im Orte-Soll (`_ORTE_AMPEL`) als Ampelzeile fehlt, ebenfalls ergänzen. Lauf gegen frisch gerenderte Mail vor dem Push.
8. **Reihenfolge:** Teil-Spec, RED-Tests je Kanal, `ampel.py`, `builder.py`, Validatoren samt Lauf, Goldens regenerieren und prüfen, Docs, Adversary.

## Expected Behavior

- **Input:** Wetterdaten mit `snow_depth_cm`, aufgelöste Ampel des Nutzers (Vorlage), gewählte Metriken.
- **Output:** Die Schneehöhe trägt in E-Mail (Trip und Orte), Telegram (Trip), SMS und Premium-SMS dieselbe Stufe; SMS und Premium-SMS zeigen `SDxx` mit Wert bei Gelb oder schlechter bzw. bei Vorlage ohne Grenze, sonst `SD-`.
- **Side effects:** SMS-/Premium-SMS-Token `SD` zeigt unter Skitouren/Wintersport bei grüner Stufe `SD-` statt des Werts (sichtbare Formatänderung, dokumentiert); in Vorlagen ohne Schneehöhen-Grenze verliert die Telegram-Trip-Zeile `SD` ihre bisherige Spitzenmarke (`SD 5-45@13` wird `SD 5-45`, Folge von AC-7 und der Ampel-Regel „Marke nur ab Gelb“ aus S1c-4b); keine Datenmigration, keine neuen Alarme.

## Acceptance Criteria

- **AC-1:** Given Vorlage Skitouren (Schneehöhe unten rot unter 15, orange unter 30, gelb unter 50 cm) und eine Schneehöhe von 25 cm in der Trip-Etappe / When das Trip-Briefing als E-Mail erzeugt wird / Then ist die Schneehöhe in der Trip-Stundentabelle (Stundenzelle) orange; eine Schneehöhen-Pille gibt es nicht und entsteht nicht (`_PILL_CATALOG_ORDER`, `helpers.py:1532`)
  - Test: Trip-Briefing über den echten E-Mail-Renderer; Zelle der Spalte Schneehöhe auf die orange Stufe geprüft; keine Schneehöhen-Pille im Kopf.

- **AC-2:** Given Vorlage Skitouren und eine Schneehöhe von 25 cm in einem Orts-Briefing / When die Orte-Mail erzeugt wird / Then ist die Schneehöhe in der Orte-Übersicht (Tageswert) und in der Orte-Stundenansicht orange, und `email_spec_validator.py` besteht
  - Test: Orte-Briefing über den echten Renderer; Übersichts- und Stundenzelle geprüft; Staging-Mail durch `email_spec_validator.py`.

- **AC-3:** Given Vorlage Skitouren und eine Schneehöhe von 25 cm / When das Trip-Briefing als Telegram-Nachricht erzeugt wird / Then trägt die Schneehöhe die Stufenmarke mit `@h` der Stunde des Minimums, und die Orte-Telegram-Ausgabe bleibt gegenüber heute unverändert (nur `STUNDEN_MARKE`)
  - Test: Trip- und Orte-Telegram über die echten Renderer; Marke bzw. unveränderter Text geprüft.

- **AC-4:** Given Vorlage Skitouren und eine Schneehöhe von 25 cm / When das Briefing als SMS und Premium-SMS erzeugt wird / Then enthält das Token `SD` den Wert in der Form `SD25` (Stufe gelb oder schlechter, Regel C, kein `@h`), und SMS und Premium-SMS sind byte-gleich
  - Test: SMS-Renderer und Premium-SMS-Renderer; Token auf exakte Zeichenfolge `SD25`, Gleichheit der beiden Ausgaben.

- **AC-5:** Given Vorlage Wintersport (Schneehöhe unten rot unter 10, orange unter 20, gelb unter 40 cm) und Schneehöhen von 15 cm und 60 cm an zwei Tagen / When die Briefings erzeugt werden / Then ist 15 cm orange (E-Mail, Telegram, SMS `SD15`), und 60 cm ist grün mit Null-Form `SD-`
  - Test: Renderer-Test je Kanal mit zwei Tagen; Zelle, Marke und SD-Token auf exakte Zeichenfolge.

- **AC-6:** Given Vorlage Skitouren und eine Schneehöhe von 60 cm (grün) / When das Briefing erzeugt wird / Then steht im SMS- und Premium-SMS-Token `SD-` (Null-Form, kein Wert, kein `@h`), und in E-Mail und Telegram bleibt die Schneehöhe ungefärbt bzw. grün ohne Marke
  - Test: Renderer-Test je Kanal; SD-Token `SD-` auf exakte Zeichenfolge, keine Stufenfärbung und keine Telegram-Marke.

- **AC-7:** Given Vorlage Allgemein (Schneehöhe ohne Grenze) und eine Schneehöhe von 80 cm, die der Nutzer ins Briefing aufgenommen hat / When das Briefing in allen vier Kanälen erzeugt wird / Then bleibt die Schneehöhe überall neutral, die SMS zeigt weiterhin `SD80` (Regel C: Vorlage ohne Grenze), und es entsteht kein Alarm
  - Test: Renderer-Test je Kanal mit Vorlage Allgemein; Alarm-Lauf über die echte Alarm-Pipeline ohne Versand.

- **AC-8:** Given Vorlage Skitouren und eine Schneehöhe von 0 cm / When die Trip-Mail und die Orte-Mail erzeugt werden / Then zeigt die Zelle den Text „–“, ist aber rot getönt (0 < 15), und die Stufe wird nicht durch einen Null-Guard verschluckt; bei einer fehlenden Schneehöhe (`None`) bleibt die Zelle neutral und das SMS-Token unverändert
  - Test: Renderer-Test mit Werten 0 und `None`; Zellentext und Tönung getrennt geprüft.

- **AC-9:** Given eine echt gerenderte Trip-Mail mit gefärbter Schneehöhen-Spalte / When `briefing_mail_validator.py` prüft / Then enthält `_AMPEL_SPALTEN` die Schneehöhe, der Validator besteht ohne Fehlalarm, und die Validator-Spalten sind gleich der Menge aus `faerbt_an("stundentabelle", …)` (Ratsche, keine Drift)
  - Test: Validator-Lauf gegen frisch gerenderte Mail; Gleichheitsratsche `test_ac10_validator_prueft_genau_die_stundentabellen_menge` bleibt grün; Staging-Lauf in `/e2e-verify`.

- **AC-10:** Given zwei verschiedene Nutzer A (Vorlage Skitouren) und B (Vorlage Allgemein) mit derselben Schneehöhe von 25 cm / When für beide das Briefing erzeugt wird / Then ist die Schneehöhe bei A orange und bei B neutral, in der SMS bei A `SD25` und bei B `SD25` (Vorlage ohne Grenze), ohne Vermischung und ohne Fallback auf `"default"`
  - Test: Zwei-Nutzer-Test mit getrennten Datenverzeichnissen über die echten Renderer; Nutzer-Datenpfad sonst unverändert (kein neuer Endpunkt).

- **AC-11:** Given dieselben Eingaben (Vorlage Skitouren, 25 cm) in einem Trip- und einem Orte-Briefing / When E-Mail, Telegram, SMS und Premium-SMS erzeugt werden / Then tragen alle Kanäle dieselbe Farbstufe (orange; Kanal-Parität, AC-23 der Gesamt-Spec für die Schneehöhe), SMS und Premium-SMS sind byte-gleich, und das SMS-Gesamtbild bleibt bei höchstens 160 Zeichen
  - Test: Paritätstest über die vier Renderer; Zeichenbudget-Test der SMS mit `SD`-Token und Spitzenwerten.

- **AC-12:** Given ein Briefing in deutscher und in englischer Sprache mit Schneehöhe 25 cm unter Skitouren / When die SMS erzeugt wird / Then ist das Kürzel `SD` in beiden Sprachen identisch und unübersetzt (Protokoll-Token, ADR-0104), und das Token ist in beiden Fällen `SD25`
  - Test: SMS-Renderer mit `language=de` und `language=en`; Token auf exakte Zeichenfolge, Gleichheit beider Ausgaben im SD-Teil.

- **AC-13:** Given die Zuordnung der Ampel-Stellen / When die Ratsche die gefärbte Menge je Stelle bildet / Then ist `snow_depth` in `AMPEL_LESER` enthalten und an Stundentabelle, Orte-Übersicht, SMS und Telegram-Stunde gefärbt (die Stelle Pille wertet `snow_depth` mangels Pille nicht aus) (keine Bestandsausnahme), und die Doku-Ratsche der Vorlagen bleibt grün
  - Test: pytest-Ratsche über `faerbt_an` je Stelle; `test_ampel_vorlagen_gleich_einstellungen_doku.py` grün.

## Test Plan

### Automated Tests (TDD RED)

- [ ] Neue Datei `tests/tdd/test_2799_s7a3a_schneehoehe.py`: Färbung je Kanal über die echten Renderer (AC-1 bis AC-3, AC-5, AC-6, AC-11), SMS-Regel C (AC-4 bis AC-7), 0 cm und `None` (AC-8), Validator-Spalte (AC-9), Zwei-Nutzer-Test (AC-10), Sprache de/en (AC-12), Ratsche je Stelle (AC-13), Alarm-Lauf ohne Versand (AC-7). RED zuerst aus Nutzersicht: Zelle, Marke und Token sind heute ungefärbt bzw. `SD` zeigt den Wert immer.
- [ ] Kippende Bestandstests anpassen: `tests/tdd/test_token_builder.py:285-311` (`SD180` muss bei Vorlage ohne Grenze erhalten bleiben), `tests/tdd/test_2799_s7a1_ampel_ableitung.py` (Fixture `snow_depth_cm=25`, „ohne Aktivierung“-Gegentests, Goldens `tests/fixtures/s7a1_ampel/*` per `GOLDEN_S7A1_SCHREIBEN=1` regenerieren, Diff prüfen: nur Schneehöhe ändert sich), `tests/tdd/test_2799_s7a2_ampel_aktivierung.py` (um :729 und :816), `tests/tdd/test_sms_golden.py`, `tests/tdd/test_avalanche_report_sms.py:211`, Goldens `tests/golden/trip_briefing_aufbau/*`.
- [ ] Renderer-Commit-Gate: Modus-Matrix-Test und `briefing_mail_validator.py` bzw. `email_spec_validator.py` frisch grün vor dem Commit.
- [ ] **Mutations-Gegenproben für den Adversary** (String-Ersetzung mit externer Sicherungskopie, nie `git checkout/stash/reset`): (1) `snow_depth` aus `AMPEL_LESER` streichen, danach AC-1, AC-2, AC-3, AC-13 rot; (2) Regel C invertieren (Wert bei grün, `SD-` bei gelb oder schlechter, bzw. Vorlage ohne Grenze als `SD-`), danach AC-4, AC-6, AC-7 rot; (3) `ampel` nicht an `_wintersport` durchreichen, AC-4 bis AC-6 rot; (4) 0-cm-Guard (`if val`) vor die Tönung setzen, AC-8 rot; (5) `snow_depth` aus `_AMPEL_SPALTEN` entfernen, AC-9 rot (Gleichheitsratsche).

### Live-E2E (nur `/e2e-verify` gegen Staging)

- [ ] Echt zugestellte Trip-Mail durch `briefing_mail_validator.py`, Orte-Mail durch `email_spec_validator.py`; Telegram- und SMS-Ausgabe aus dem Staging-Lauf.

## Dokumentations-Nachzug

- `docs/reference/sms_format.md` (Wintersport-Tabelle um :466 und Changelog): `SD` mit Regel C, Beispiele `SD25`, `SD-`, `SD80`.
- `docs/reference/premium_sms_format.md` (um :37): Verweis auf §3.2a, Änderung benennen.
- `docs/reference/renderer_email_spec.md` (um :347 und :413): Schneehöhe in der Ampel-Metriken-Liste, 0-cm-Regel („–“ getönt).
- `docs/reference/telegram_format.md`: nur falls die SD-Marke dort erwähnt ist.

## Definition of Done

- [ ] AC-1 bis AC-13 grün in `tests/tdd/test_2799_s7a3a_schneehoehe.py`, kippende Bestandstests und Goldens angepasst, Kern-Schicht 100 % grün, alle 6 CI-Checks grün.
- [ ] Validatoren frisch grün (Renderer-Commit-Gate), Doku-Nachzug erledigt.
- [ ] Adversary VERIFIED inklusive der fünf Mutations-Gegenproben.
- [ ] Staging-Lauf und `/e2e-verify` grün, Prod-Deploy mit Selftest Exit 0; Issue #2799 bleibt offen (S7a3b folgt).

## Known Limitations

- SMS und Premium-SMS: Unter Skitouren und Wintersport zeigt `SD` bei grüner Stufe `SD-` statt des Werts; Empfänger, die den Wert dort bisher lasen, sehen ihn nur noch an auffälligen Tagen (bewusst, ADR-0095 Parität). In den übrigen fünf Vorlagen bleibt der Wert wie heute.
- Der Tageswert ist das Tagesmaximum; die Stunde des Minimums erscheint nur in der Telegram-Trip-Marke, nicht in der SMS.
- Die Nacht-Tiefsttemperatur ist nicht Teil dieses Teils (S7a3b, PO-Entscheid zur Pille „Nacht“ offen).
- Schneehöhe als Alarmgröße folgt erst in S7c2.
- Telegram-Trip: In Vorlagen ohne Schneehöhen-Grenze (allgemein, wandern usw.) trägt die Zeile `SD` keine Spitzenmarke `@h` mehr (vorher Stunde des Maximums); eine Marke gibt es nur bei Stufe gelb oder schlechter, an der Stunde des Minimums (Tech-Lead-Entscheid, Verhalten bleibt).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue (ADR-0106, ADR-0095, ADR-0104 und ADR-0042 werden umgesetzt, nicht geändert).
- **Rationale:** Regel C für `SD` ist ein Formatdetail innerhalb der bestehenden SMS-Ampel-Form und vom PO an den Tech Lead delegiert; kein Entscheidungsflächen-Wechsel.

## Changelog

- 2026-11-28: Teil-Spec S7a3a (Schneehöhe) aus Analyse `docs/context/feat-2799-s7a3-nacht-schnee.md` und Lieferplan der Gesamt-Spec abgeleitet; S7a3 in S7a3a/S7a3b geteilt
- 2026-11-28: Fix-Loop 1 (Adversary F001): Wegfall der Telegram-Spitzenmarke `SD` in Vorlagen ohne Schneehöhen-Grenze unter Side effects und Known Limitations dokumentiert; Verhalten unverändert
