---
entity_id: feat_2799_s7b2c_telegram_sms
type: feature
created: 2026-12-03
updated: 2026-12-03
status: draft
superseded_by: [feat-3924-telegram-sms-absolut (relative Anzeige in Fuß und Token)]
version: "1.0"
issue: 2799
epic: 2791
workflow: feat-2799-s7b2c-telegram-sms
adr: [ADR-0106, ADR-0095, ADR-0104, ADR-0042]
tags: [ampel, telegram, sms, premium-sms, nullgradgrenze, schneefallgrenze, bezugshoehe, marker, i18n, kanal-paritaet, epic-2791]
---

# Einstellungen neu S7, Teil-PR S7b2c: Trip Telegram und SMS/Premium-SMS, Nullgrad-/Schneefallgrenze relativ zur höchsten Stelle (#2799)

## Approval

- [ ] Approved

> **Anzeige abgelöst 21.12.2026** durch `docs/specs/fast/feat-3924-telegram-sms-absolut.md` (PO-Entscheid: Nullgrad-/Schneefallgrenze immer absolut in m über Meer; mit und ohne bekannte Höhe wortgleich, ohne Hinweis und ohne Stern). Die relativen Texte und Token unten gelten nicht mehr.

> Dieser Teil ist technisch, bis zur Aktivierung (S7b2f) byte-gleich, und von der freigegebenen Gesamt-Spec `feat_2799_s7_ampel_weitere.md` gedeckt (E2, Nachtrag Teil S7b2 Entscheide 1 bis 4, AC-1, AC-9 (SMS-Teil), AC-11, AC-22). Es ist keine neue PO-Freigabe nötig (PO-Auftrag 2026-12-01, wie bei S7b2a und S7b2b). Das PO-Briefing erzeugt der Workflow trotzdem.
>
> **Festlegung der SMS-Form des AC-9-Hinweises:** Die gesamte Spec delegiert die SMS-Form des Hinweises „keine Höhe bekannt, nicht bewertet“ an S7b2c (Darstellungs-Entscheid 3). Hier wird sie als Marker `*` direkt hinter dem absoluten Wert festgelegt (`FZ2650*@14`, `SL2280*`). Formatdetails sind vom PO an Claude delegiert; der Wortlaut passt weder ins SMS-Budget noch zu ADR-0042 (Kürzel unübersetzt).

## Purpose

Dritter Teil von Lieferplan-Zeile S7b2 (`docs/context/feat-2799-s7b2-aktivierung.md`). Telegram, SMS und Premium-SMS des **Trips** werden Verbraucher von Marker `bezug_m`, `bezug_rel_sms` und den Formatierern `fmt_bezug_wert`/`fmt_bezug_hinweis` aus S7b2a:

1. **SMS-Token `FZ` und `SL`:** zeigen bei aktiver Bewertung den Wert relativ zur höchsten Stelle mit Pflicht-Vorzeichen und ganzen Metern (`FZ+250@14`, `SL-120`); ohne Bezug den absoluten Wert plus Marker `*`, ungefärbt. Premium-SMS nutzt dieselbe Token-Zeile und ist damit paritätisch.
2. **Telegram-Tagesfuß:** zeigt die Nullgradgrenze relativ mit absolutem Wert in Klammern bzw. den Hinweis ohne Höhe, und neu die Schneefallgrenze nach demselben Muster (Parität zur Mail-Pille aus S7b2b).
3. **Telegram-Kurzübersicht und Stundentabelle:** bleiben im Code unverändert; absolute Zellen, `@h` nach relativer Stufe über die bereinigte Ampel. Das wird per Wirkungstest festgehalten.

Bis S7b2f stehen beide Metriken nicht in `AMPEL_LESER`; alle Ausgaben bleiben byte-gleich. Alle Wirkungstests patchen `app.ampel.AMPEL_LESER` zur Laufzeit.

Grundlage: `docs/context/feat-2799-s7b2c-telegram-sms.md` (Abschnitt `## Analysis`, Technical Approach Punkte 1 bis 6 sind verbindlich; Entscheid 3 der älteren Liste ist durch Punkt 3 der Analysis ersetzt), Gesamt-Spec, `feat_2799_s7b2a_vorbau.md`, `feat_2799_s7b2b_tripmail.md`, ADR-0106, ADR-0095, ADR-0104, ADR-0042.

## Source

- **File:** `src/output/tokens/builder.py`
- **Identifier:** `_mk_inverse_min_metric` (Token `FZ`), `_wintersport` (Token `SL`), Schleife in `build_token_line`
- **Weitere Dateien:** `src/output/tokens/dto.py` (`DailyForecast.snowfall_limit_hourly`), `src/output/renderers/sms_trip.py`, `src/output/renderers/narrow.py` (`_tg_day_footer`), `src/i18n/messages/{de,en}/telegram.json` (nur falls für die Schneefallgrenze im Tagesfuß ein Schlüssel nötig ist)

> **Schicht-Hinweis:** Python-Core (`src/output/tokens/`, `src/output/renderers/`, `src/i18n/`). Kein Frontend, keine Go-API, kein Hook-Validator (der SMS-/Telegram-Validator-Umfang ist nicht Teil dieses Teils).
>
> **Trip/Ortsvergleich-Teilung (#1170):** Es entsteht kein Pendant. `build_token_line` wird von der Orte-SMS geteilt; die Änderung wirkt dort automatisch (inaktiv byte-gleich, aktiv mit Ortshöhe aus S7b1c). Den Orte-Teil prüft S7b2d1.
>
> **Mandantentrennung:** Kein Endpunkt, keine Nutzerdaten bewegt; der Bezug kommt aus den Etappen des jeweiligen Trips über die schon durchgereichte `ampel`.
>
> **Kanäle:** Betrifft Telegram, SMS und Premium-SMS (E-Mail ist mit S7b2b live). Gleiche Stufe und gleiche Information, kanalgerechte Form (ADR-0095).
>
> **i18n:** Texte nur über den Katalog (ADR-0104); Protokoll-Token und Marker `*` nie übersetzt (ADR-0042).

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `feat_2799_s7_ampel_weitere.md` | Gesamt-Spec | E2, Nachtrag S7b2 Entscheide 1 bis 4, AC-1, AC-9, AC-11, AC-22 |
| `feat_2799_s7b2a_vorbau.md` | Teil-Spec | Marker `bezug_m`, Wächter, `bezug_rel_sms`, `fmt_bezug_wert`, `fmt_bezug_hinweis` (live) |
| `feat_2799_s7b2b_tripmail.md` | Teil-Spec | Muster der Mail-Pille (schärfster Wert, gerundeter Bezug, Ton aus ungerundeten Grenzen), live |
| `src/app/ampel.py` (`AMPEL_LESER`, `faerbt_an`, `bezug_rel_sms`, `schlimmster_index`/`ampel_schaerfe`) | Modul | Aktivierungsschalter, Wächter, Relativwert |
| `src/output/renderers/email/helpers.py` (`fmt_bezug_wert`, `fmt_bezug_hinweis`, `messwerte`) | Modul | Formatierer (Import in `narrow.py`, Bestandsmuster wie `fmt_val`), Quelle der Tagesfenster-Werte |
| `src/output/tokens/metrics.py` (`render_inverse_min_value`) | Modul | Format `{min}@{h}`, unverändert |
| `src/output/renderers/orte_sms.py` | Modul | teilt `build_token_line`, unverändert |
| `src/output/renderers/trip_report.py` (l.195, 380, 485) | Modul | liefert bezugsbereinigte `_ampel` an Telegram und SMS |
| `src/i18n/messages/{de,en}/telegram.json`, `geteilt.json` | Katalog | Tagesfuß-Schlüssel, Bezugstexte |
| `tests/golden/test_sms_golden.py`, `test_telegram_briefing_golden.py`, `test_orte_kompakt_golden.py`, `tests/tdd/test_2799_s7b2a_vorbau.py`, `test_2799_s7b2b_tripmail.py` | Tests | Byte-Gleichheit, Muster `_aktiviert` |

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/output/tokens/builder.py` | MODIFY | `FZ` und `SL` bei `faerbt_an("sms", …)`: mit Bezug relativ (`bezug_rel_sms`, gerundeter Bezug), ohne Bezug absolut plus Marker `*`; Invers-Filter #873 entfällt im aktiven Fall von `SL` |
| `src/output/tokens/dto.py` | MODIFY | neues Feld `DailyForecast.snowfall_limit_hourly` (Standard leer) |
| `src/output/renderers/sms_trip.py` | MODIFY | Schneefallgrenze-Stundenproben des Tagesfensters aus `dp.snowfall_limit_m`, Werte `<= 0` gefiltert, ins DTO |
| `src/output/renderers/narrow.py` | MODIFY | `_tg_day_footer` mit `ampel`; Nullgradgrenze und neu Schneefallgrenze relativ bzw. Hinweis; Import `fmt_bezug_wert`/`fmt_bezug_hinweis` aus `output.renderers.email.helpers` |
| `src/i18n/messages/de/telegram.json`, `src/i18n/messages/en/telegram.json` | MODIFY (nur falls nötig) | Schlüssel für die Schneefallgrenze im Tagesfuß; zählt als ein Katalog |
| `tests/tdd/test_2799_s7b2c_telegram_sms.py` | CREATE | Wirkungstests (RED zuerst) |

`tokens/metrics.py`, `app/ampel.py`, `email/helpers.py` (nur Import-Quelle) und `orte_sms.py` bleiben unverändert. Kurzübersicht und Stundentabelle in `narrow.py` bleiben im Code unverändert.

### Estimated Changes

- Files: höchstens 5 Produktivdateien (Katalog de/en als eine; Limit eingehalten), 1 neue Testdatei
- LoC: Produktivcode ca. +150 bis +190, Tests ca. 300

**In Scope:** SMS-Token `FZ`/`SL`, Marker `*`, DTO-Feld und Stundenproben, Telegram-Tagesfuß mit Schneefallgrenze, Wirkungstest für Kurzübersicht und Premium-SMS.

**Out of Scope:**
- Orte (S7b2d1/d2), Ausblick (S7b2e), Alarm-, Befehls- und CLI-Pfade (S7c1).
- Aktivierung `AMPEL_LESER`, Goldens, Doku in `docs/reference/sms_format.md` (inklusive Marker `*`), `premium_sms_format.md`, `telegram_format.md` (alles S7b2f).
- Mail (S7b2b, live).

## Implementation Details

1. **SMS `FZ`, aktiv mit Bezug** (`faerbt_an("sms", "freezing_level")` wahr, `ampel["bezug_m"]` vorhanden): `FZ{bezug_rel_sms(wert, round(bezug_m))}@{h}`. Wert und Stunde sind der schärfste Wert nach Ampel (wie die Mail-Pille; bei nur unterer Grenze der Tiefstwert, also die heutige Stunde). Der Zeit-Anhang bleibt (E2). Keine Null-Form bei grün: der Wert bleibt immer sichtbar, weil `FZ-` neben `FZ-120` zweideutig läse und `FZ` heute immer einen Wert zeigt.
2. **SMS `SL`, aktiv mit Bezug:** `SL{rel}` ohne Stunde (Format bleibt Tageswert). Wert ist der schärfste Stundenwert des Tagesfensters aus dem neuen Feld `snowfall_limit_hourly` (Werte `<= 0` gefiltert, Darstellungs-Entscheid 4), damit die Stufe der Mail-Pille gleicht (ADR-0095). Der Invers-Filter über `spec.threshold` (#873) entfällt im aktiven Fall (die Ampel ersetzt die Schwelle, E1). Ohne Stundenwert Rückfall auf den Tageswert.
3. **Aktiv ohne Bezug (ersetzt den älteren Entscheid 3):** absoluter Wert wie bisher plus Marker `*` direkt hinter dem Wert, ungefärbt, Token entfällt nicht: `FZ2650*@14`, `SL2280*`. Begründung: Gesamt-AC-9 verlangt den Hinweis ausdrücklich auch in SMS und Premium-SMS; der Wortlaut (ca. 30 bis 35 Zeichen) passt nicht in das Budget von 160/153 Zeichen und wäre übersetzter Text in der Token-Zeile (ADR-0042). `*` ist ein GSM-7-Grundzeichen (1 Zeichen) und in SMS-Token bisher unbelegt. Ein Relativwert trägt immer ein Vorzeichen, der absolute nie, die Form ist zusätzlich eindeutig.
4. **Nicht-Kollision:** `!` ist der reservierte Warn-Block-Marker („Vorhersage-Tokens tragen nie ein `!`“, `sms_format.md` §3.4c, `tokens/render.py`), `?` bedeutet Datenlücke (#1328). `*` kollidiert mit keinem von beiden; deshalb wurden beide als Marker verworfen.
5. **Telegram-Tagesfuß:** `_tg_day_footer` erhält `ampel`. Aktiv mit Bezug: „0°C-Grenze {fmt_bezug_wert(…)}“ mit dem schärfsten Wert der Tagesfenster-Punkte (gleiche Quelle wie die Mail-Pille, `messwerte`) und Minus U+2212 (Entscheid 2). Aktiv ohne Bezug: „0°C-Grenze keine Höhe bekannt, nicht bewertet“ über `fmt_bezug_hinweis` (EN „Freezing level no elevation known, not rated“). Neu: Teil Schneefallgrenze bei aktiver und gewählter Metrik nach demselben Muster. Inaktiv: Bestand byte-gleich. Prüfpunkt für die Implementierung: liefert `messwerte` die Schneefallgrenze-Stundenwerte aus `dp.snowfall_limit_m`, nutzen Telegram-Fuß und SMS dieselbe Quelle (keine Dublette).
6. **Kurzübersicht und Stundentabelle (Telegram):** keine Code-Änderung; Zellen absolut über `fmt_val`, `@h` nur an Hälften gelb oder schlechter über `faerbt_an("telegram_stunde")` mit der bereinigten Ampel (Entscheid 1).
7. **Premium-SMS:** nutzt dieselbe Token-Zeile (kürzer gekappt) über `sms_trip`/`orte_sms`; Test über den echten Premium-Pfad.
8. **Reihenfolge:** RED-Tests, DTO, `sms_trip.py`, `builder.py`, Katalog, `narrow.py`, Goldens unverändert prüfen, Adversary.

## Expected Behavior

- **Input:** Trip-Briefing mit bezugsbereinigter Ampel (`bezug_m`), Stundenwerten für Nullgrad- und Schneefallgrenze; zur Laufzeit gepatchtes `AMPEL_LESER`.
- **Output:** SMS und Premium-SMS mit `FZ+250@14`, `SL-120`; Telegram-Tagesfuß mit relativem Wert und absolutem Wert in Klammern; ohne Bezug SMS mit `*`-Marker, Telegram mit Hinweistext. Ohne Patch: alle Ausgaben byte-gleich.
- **Side effects:** keine, keine Datenmigration, keine neuen Alarme.

## Acceptance Criteria

Die Nummern AC-1 bis AC-9 gelten nur in dieser Teil-Spec. Bezug zur Gesamt-Spec: AC-2 bis AC-4 und AC-6 betreffen Gesamt-AC-1 und AC-11, AC-5 den SMS-/Telegram-Teil von Gesamt-AC-9, AC-1 und AC-8 sichern Gesamt-AC-22, AC-7 und AC-9 sichern die Kanal-Parität (Gesamt-AC-1) und die Marker-Eindeutigkeit. Die Teile Orte und Ausblick folgen in S7b2d1 bis e.

- **AC-1:** Given `AMPEL_LESER` ohne Nullgradgrenze und Schneefallgrenze (Stand bis S7b2f) / When Trip-SMS, Premium-SMS und Telegram erzeugt werden / Then sind alle Ausgaben byte-gleich zum Stand vor dem Teil (Gesamt-AC-22), und kein Golden wird neu geschrieben
  - Test: echte `build_token_line`, `SMSTripFormatter` und `render_telegram_bubbles_mit_ampel` ohne Patch, Vergleich mit und ohne `bezug_m`; bestehende Goldens `test_sms_golden.py` und `test_telegram_briefing_golden.py` unverändert grün.

- **AC-2:** Given Trip mit höchster Stelle 2400 m und Nullgradgrenze 2650 m, `AMPEL_LESER` zur Laufzeit um die beiden Metriken erweitert / When Trip-SMS und Premium-SMS in DE und EN erzeugt werden / Then enthält die Token-Zeile `FZ+250@{h}` mit der Stunde des schärfsten Werts, Premium-SMS ist identisch, und DE und EN sind gleich
  - Test: echter Render beider Sprachen und des Premium-Pfads; Token exakt `FZ+250@{h}`; Stunde gleich Stunde des schärfsten Werts bei mehreren Stunden; kein `FZ-`-Form bei grünem Wert (immer Wert sichtbar).

- **AC-3:** Given Schneefallgrenze 2280 m bei höchster Stelle 2400 m, aktiv, mehrere Stundenwerte im Tagesfenster, darunter ein Wert `<= 0` / When die SMS erzeugt wird / Then lautet das Token `SL-120` ohne Stunde, der Wert ist der schärfste Stundenwert des Tagesfensters (Werte `<= 0` gefiltert), und ohne Stundenwerte gilt der Tageswert
  - Test: echter Render mit `snowfall_limit_hourly`; Token exakt `SL-120`; Variante mit Wert 0 in einer Stunde ändert das Token nicht; Variante ohne Stundenreihe liefert das Token aus dem Tageswert.

- **AC-4:** Given Nullgradgrenze 2300 m bei höchster Stelle 2400 m und Vorlage mit gelb unter 300, orange unter 0, rot unter −300 / When SMS, Premium-SMS und Telegram erzeugt werden / Then lautet das SMS-Token `FZ-100` und die Hervorhebung ist orange (gleiche Stufe wie in der Mail, Gesamt-AC-1)
  - Test: echter Render; Token `FZ-100`; Stufe aus der bereinigten Ampel gleich Orange; Telegram-Fuß trägt „−100 m unter höchster Stelle (2300 m)“ mit U+2212.

- **AC-5:** Given aktiv, aber ohne bekannte Höhe (`bezug_m` fehlt) / When SMS, Premium-SMS und Telegram erzeugt werden / Then lauten die SMS-Token `FZ2650*@14` und `SL2280*` (absoluter Wert, Marker `*` direkt hinter dem Wert, ungefärbt, Token entfällt nicht), und der Telegram-Tagesfuß zeigt „0°C-Grenze keine Höhe bekannt, nicht bewertet“ bzw. „Freezing level no elevation known, not rated“
  - Test: Render mit Ampel ohne Marker in DE und EN; Token exakt; keine Stufenfarbe; Telegram-Text beider Sprachen exakt.

- **AC-6:** Given Telegram-Tagesfuß, aktiv mit Bezug 2400 m, Nullgradgrenze 2650 m und gewählter Schneefallgrenze 2280 m / When der Telegram-Text DE und EN erzeugt wird / Then zeigt der Fuß den Text von `fmt_bezug_wert` („+250 m über höchster Stelle (2650 m)“ bzw. „+250 m above highest point (2650 m)“) und einen Teil Schneefallgrenze mit „−120 m unter höchster Stelle (2280 m)“ (U+2212); ist die Schneefallgrenze nicht gewählt, entfällt dieser Teil
  - Test: echter `render_telegram_bubbles_mit_ampel` mit und ohne gewählte Schneefallgrenze; Text beider Sprachen exakt; Minuszeichen ist U+2212.

- **AC-7:** Given aktiv mit Bezug, Telegram-Kurzübersicht und Stundentabelle / When der Telegram-Text erzeugt wird / Then zeigen die Zellen den absoluten Wert, und `@h` steht nur an Hälften der relativen Stufe gelb oder schlechter (bereinigte Ampel), ohne dass dafür Code geändert wurde
  - Test: echter Render mit Nullgradgrenze 2300 m (orange) und 2800 m (grün; 2650 m wäre bei 2400 m Bezug gelb, +250 < 300); absolute Zellen; `@h` nur im orangen Fall.

- **AC-8:** Given Orte-SMS, die `build_token_line` teilt, ohne Patch / When der Orte-Golden-Lauf erfolgt / Then bleibt die Orte-SMS byte-gleich zum Bestand
  - Test: `test_orte_kompakt_golden.py` und Orte-SMS-Golden unverändert grün; Orte-Render ohne Patch gleich vor und nach dem Teil.

- **AC-9:** Given eine SMS mit Marker `*` / When die Token-Zeile geprüft wird / Then ist `*` weder ein `!` (Warn-Block) noch ein `?` (Datenlücke), steht höchstens einmal je Token direkt hinter dem Wert, und die SMS bleibt im GSM-7-Zeichensatz mit unveränderter Länge plus je ein Zeichen
  - Test: Render ohne Bezug; die Zeile enthält `*` nur hinter `FZ`/`SL`-Wert, kein `!` im Vorhersage-Teil, kein `?` neu; GSM-7-Prüfung bestanden; Länge gleich Länge ohne Marker plus Anzahl Marker.

## Test Plan

### Automated Tests (TDD RED)

Kein Mock-Theater: echte `build_token_line`, `SMSTripFormatter`, `render_telegram_bubbles_mit_ampel`, echter Katalog; Aktivierung per `monkeypatch.setattr(app.ampel, "AMPEL_LESER", app.ampel.AMPEL_LESER | frozenset(RELATIV))` wie in `tests/tdd/test_2799_s7b2b_tripmail.py:55`. `uv run pytest` nur mit benannten Dateien.

- [ ] Neue Datei `tests/tdd/test_2799_s7b2c_telegram_sms.py`: AC-1 bis AC-9. RED zuerst: heute zeigt `FZ` immer den absoluten Wert, `SL` hat keine Stundenreihe, der Tagesfuß kennt keine Ampel und keine Schneefallgrenze.
- [ ] Byte-Gleichheit (AC-1, AC-8): `test_sms_golden.py`, `test_telegram_briefing_golden.py`, `test_orte_kompakt_golden.py` unverändert grün.
- [ ] Ratschen grün: bestehende Tests zu Token-Kürzeln und SMS-Format (keine neue Ratsche in diesem Teil).
- [ ] **Mutations-Gegenproben für den Adversary** (String-Ersetzung mit externer Sicherungskopie, nie `git checkout/stash/reset`): (1) `faerbt_an`-Bedingung in `builder.py` entfernen, danach AC-1 rot; (2) Vorzeichen von `bezug_rel_sms` vertauschen, danach AC-2 und AC-3 rot; (3) Bezug nicht runden, danach AC-4 rot; (4) Werte `<= 0` im Stundenfeld nicht filtern, danach AC-3 rot; (5) Marker `*` weglassen, danach AC-5 und AC-9 rot; (6) Marker `!` statt `*`, danach AC-9 rot; (7) Telegram-Fuß ohne U+2212 (ASCII `-`), danach AC-4 und AC-6 rot; (8) Schneefallgrenze-Teil im Fuß unabhängig von der Metrikwahl, danach AC-6 rot; (9) EN-Schlüssel entfernen, danach AC-5 und AC-6 rot.

### Live-E2E (nur `/e2e-verify` gegen Staging)

- [ ] Staging-Trip-Telegram und -SMS unverändert gegenüber dem Stand vor dem Teil; wegen der Katalogänderung in `src/i18n` Telegram-Live-Nachweis auf dem Server wie bei S7b2b.

## Definition of Done

- [ ] AC-1 bis AC-9 grün, Kern-Schicht 100 % grün, alle 6 CI-Checks grün.
- [ ] Goldens unverändert grün (Trip-SMS, Trip-Telegram, Orte).
- [ ] Adversary VERIFIED inklusive der neun Mutations-Gegenproben.
- [ ] Staging-Lauf und `/e2e-verify` grün, Prod-Deploy mit Selftest Exit 0; Issue #2799 bleibt offen (S7b2d1 bis f folgen).

## Known Limitations

- Der Wortlaut des AC-9-Hinweises steht in der SMS nur als Marker `*`; die Bedeutung („absolut, nicht bewertet, keine Höhe bekannt“) wird in `sms_format.md` und `premium_sms_format.md` beschrieben (S7b2f). Bis dahin ist der Marker nur in der Spec dokumentiert.
- Der Orte-Teil (Ortshöhe fehlt, Marker `*` im Orte-SMS) wird in S7b2d1 geprüft; der Builder wirkt dort bereits, inaktiv byte-gleich.
- `SL` wechselt aktiv vom Minimum der Segment-Aggregate auf den schärfsten Stundenwert; bei Skitouren (obere Seite) kann das ein höherer Wert sein, gewollt (Parität zur Mail).
- Der Telegram-Fuß nutzte bisher den ersten Segmentwert; aktiv wird es der schärfste Tagesfenster-Wert (Parität zur Mail).
- Doku-Änderungen (`sms_format.md` inklusive Marker `*`, `premium_sms_format.md`, `telegram_format.md`) folgen in S7b2f.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue (ADR-0106, ADR-0095, ADR-0104 und ADR-0042 werden umgesetzt, nicht geändert).
- **Rationale:** Marker `*` statt Hinweiswortlaut in der SMS, weil `!` und `?` belegt sind und übersetzter Text in der Token-Zeile ADR-0042 widerspräche. Telegram nutzt die Formatierer aus S7b2a per Import aus `email/helpers` (Bestandsmuster, +1 LoC) statt eines Umzugs (+25 bis 40 LoC, drei Dateien mehr).

## Changelog

- 1.0 2026-12-03: Teil-Spec S7b2c (Trip Telegram und SMS/Premium-SMS) aus Analyse `docs/context/feat-2799-s7b2c-telegram-sms.md` abgeleitet; SMS-Form des AC-9-Hinweises als Marker `*` festgelegt
