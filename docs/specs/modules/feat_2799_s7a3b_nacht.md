---
entity_id: feat_2799_s7a3b_nacht
type: feature
created: 2026-11-29
updated: 2026-11-29
status: draft
version: "1.0"
issue: 2799
epic: 2791
workflow: feat-2799-s7a3b-nacht
adr: [ADR-0106, ADR-0095, ADR-0104, ADR-0042]
tags: [ampel, aktivierung, nacht-tiefsttemperatur, pille, kanal-paritaet, epic-2791]
---

# Einstellungen neu S7, Teil-PR S7a3b: Ampel-Aktivierung Nacht-Tiefsttemperatur (#2799)

## Approval

- [x] Approved (PO, 2026-11-29)

## Purpose

Zweite Hälfte von Lieferplan-Teil S7a3 der freigegebenen Gesamt-Spec `feat_2799_s7_ampel_weitere.md`; die erste Hälfte (Schneehöhe, S7a3a) ist gemergt und live. Diese Teil-Spec färbt die Nacht-Tiefsttemperatur (`temperature_night`, Skalar `day_window.night_temp_min_c`) nach den Grenzen der Vorlage, **nur im Trip**: AC-2, AC-3 (Färbung), AC-15 (nur Färbung, Alarm folgt S7c2) und AC-23 der Gesamt-Spec. Die Metrik ist im Orte-Vergleich weder wählbar noch sichtbar, daher entfällt dort jeder Eingriff.

**PO-Entscheid 2026-11-29** (AskUserQuestion, Issue-Kommentar #2799 issuecomment-7251889180):

1. **Trip-Mail:** neues Kästchen (Pille) „Nacht“ im Tagesüberblick, z. B. „Nacht −3°“, nach der Vorlagen-Ampel eingefärbt (Pillen-Muster wie andere Tageswerte, `_pille_ampelton`).
2. **SMS und Premium-SMS:** Der Nachtwert steht **immer mit Zahl** (`N4`, `N-3`), **keine** Null-Form `N-` bei Grün. Hervorhebung nur über die Ampel-Stufe, soweit das Medium sie zeigt.

Grundlage: `docs/context/feat-2799-s7a3b-nacht.md` (Analyse, Variante A), ADR-0106, ADR-0095 (Kanal-Parität), ADR-0104 (zweisprachig), ADR-0042.

## Source

- `src/app/ampel.py`: `AMPEL_LESER` (Zeile ~291), neue id `temperature_night`
- `src/output/renderers/email/helpers.py`: `_PILL_CATALOG_ORDER` (~1532), `_PILL_CLASS2` (~1545), `_pille_ampelton` (~1751), `_pill_for_metric` (~1762, Sonnen-Zweig ~1887 als Muster), `build_metrics_summary_pills` (~2130); neuer Helfer `_pille_nacht`
- `src/output/renderers/email/html.py` (~1312), `compact.py` (~225), `plain.py` (~255): Aufrufer von `build_metrics_summary_pills`, reichen `report_type` durch
- `src/i18n/messages/{de,en}/mail.json`: neuer Key `mail.pille.nacht`
- Wert: `src/.../day_window.py` `night_temp_min_c` (~303), derselbe Wert wie SMS-Token `N`

> **Schicht-Hinweis:** Alles Python-Core (`src/app/`, `src/output/`, `src/i18n/`). Kein Frontend, keine Go-API, keine Vorlagen-Zahlen (`src/app/ampel_templates.py` bleibt unverändert, alle sieben Vorlagen führen `temperature_night`).
>
> **Trip/Ortsvergleich-Teilung:** Es entsteht kein Baustein mit Orte-Pendant, weil die Metrik im Orte-Vergleich nicht geführt wird. Ein Test sichert, dass die Orte-Mail unverändert bleibt.
>
> **Mandantentrennung:** Kein neuer Endpunkt, kein neuer Pfad für Nutzerdaten; die Ampel kommt je Nutzer aus dessen aufgelöster Vorlage. Zwei-Nutzer-Test (AC-8). `user_id` immer aus dem Auth-Kontext, nie `"default"`.
>
> **Kanäle:** E-Mail (HTML, compact, plain) färbt/zeigt die Pille; SMS, Premium-SMS und Telegram nennen denselben Wert ohne Färbung (siehe Known Limitations).

## Estimated Scope

- **LoC:** Produktivcode ca. +60 in 5 Python-Dateien plus 2 Katalogeinträge; Tests ca. 300 LoC plus angepasste Goldens
- **Files:** 5 Produktivdateien (Limit 5 eingehalten), dazu Katalogdaten, Tests, Docs
- **Effort:** mittel (neuer sichtbarer Mail-Inhalt, Renderer-Commit-Gate)

## Scope

### Affected Files

| Datei | Änderung | LoC (ca.) |
|---|---|---|
| `src/app/ampel.py` | MODIFY: `"temperature_night"` in `AMPEL_LESER` (keine Bestandsausnahme) | 2 |
| `src/output/renderers/email/helpers.py` | MODIFY: Pillen-Liste, Klasse, neuer Helfer `_pille_nacht` (≤50 LoC), neues Kwarg `report_type` in `build_metrics_summary_pills` | 40 |
| `src/output/renderers/email/html.py` | MODIFY: `report_type` an `build_metrics_summary_pills` durchreichen | 6 |
| `src/output/renderers/email/compact.py` | MODIFY: dito | 6 |
| `src/output/renderers/email/plain.py` | MODIFY: dito | 6 |
| `src/i18n/messages/de/mail.json`, `en/mail.json` | MODIFY: Key `mail.pille.nacht` (de „Nacht {wert}°“, en „Night {wert}°“), Katalogdaten, nicht im Limit | 2 |
| `tests/tdd/test_2799_s7a3b_nacht.py` | CREATE (nicht im Limit) | – |
| Kippende Bestandstests und Goldens (siehe Test Plan) | MODIFY (nicht im Limit) | – |
| `docs/reference/renderer_email_spec.md`, `sms_format.md`, `premium_sms_format.md`, `telegram_format.md` | MODIFY (Doku) | – |

Keine Änderung nötig: `src/output/tokens/builder.py`, `src/output/renderers/narrow.py` (Telegram), `compare_html.py`, `src/output/renderers/orte_sms.py`, `ampel_templates.py`, Alarm-Code (`ampel_alarm.py`, `alert/hours.py`), `briefing_mail_validator.py` (`_AMPEL_SPALTEN` gleicht nur Stundenspalten ab; Nacht hat keine).

**In Scope:** Aktivierung von `temperature_night` in `AMPEL_LESER`, Pille „Nacht“ nur im Abendbriefing der Trip-Mail, Tönung beidseitig, de/en-Text, Tests zu SMS/Premium-SMS/Telegram (unverändert), Orte-Mail unverändert, Verhaltenstest „kein Alarm“.

**Out of Scope:** Alarm bei Stufenwechsel der Nacht-Tiefsttemperatur (S7c2), Schneefall-/Nullgradgrenze (S7b), `wind_chill_night` (`FN`/`TFN`, bleibt ungefärbt), Stundenmarke für den Nachtwert, Frontend, neue Grenzwerte, Orte-Vergleich.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `feat_2799_s7_ampel_weitere.md` | Gesamt-Spec | Lieferplan, AC-2, AC-3, AC-15, AC-23, Schwellensemantik |
| `feat_2799_s7a3a_schneehoehe.md` (gemergt, live) | Vorgänger | Teilungsentscheid, Aktivierungsmuster |
| `feat_2799_s7a1_ampel_ableitung.md`, `feat_2799_s7a2_ampel_aktivierung.md` (gemergt) | Vorbau | `faerbt_an`, `AMPEL_BESTANDSAUSNAHMEN`, Sonnen-Pille (Muster) |
| `src/app/ampel_templates.py` | Vorlagen | Nacht unten: Wandern/Alpen (−8/−3/0), Radtour (−5/0/5), Wassersport (0/5/8), Allgemein (−10/−5/0, Briefing-Flag False); beidseitig Skitouren/Wintersport (unten −25/−18/−12, oben 0/2/5); „Alarm ab“ nur lesen |
| `src/services/ampel_alarm.py` | Alarm-Engine | bleibt unverändert bis S7c2 |
| `src/output/tokens/builder.py` | SMS-Token `N` | nur Testbezug (Zahl immer) |
| ADR-0095 / ADR-0104 / ADR-0042 | ADR | Kanal-Parität; Protokoll-Token unübersetzt; Mail-Katalog |
| `tests/tdd/test_ampel_vorlagen_gleich_einstellungen_doku.py` | Ratsche | Vorlagenzahlen gegen Doku |
| `briefing_mail_validator.py` | Validator | echte Staging-Abendmail de und en |
| Renderer-Commit-Gate | Gate | Modus-Matrix-Test und Validator frisch grün |

## Implementation Details

1. **Aktivierung** über `AMPEL_LESER`: `temperature_night` kommt hinzu, ohne Eintrag in `AMPEL_BESTANDSAUSNAHMEN`. Stundentabelle, Orte-Übersicht und Telegram-Stundenzeile führen nie eine Nacht-Spalte (`NO_HOURLY_COLUMN_METRIC_IDS`), `pille` hat keine Ausnahme und färbt daher sofort.
2. **Pille „Nacht“:** Neue Helferfunktion `_pille_nacht` in `helpers.py` (Aufruf aus `_pill_for_metric`, weil diese Funktion schon lang ist). Sie berechnet den Wert aus den bereits übergebenen `night_weather` und `segments` per `night_temp_min_c(...)`, also derselbe Wert wie SMS `N`. Die Tönung läuft über `_pille_ampelton`; die Seite (unten/oben) und Schärfe bestimmt `ampel_schaerfe`, daher beidseitig ohne neuen Code. Text aus Katalog `mail.pille.nacht`. Einreihung in `_PILL_CATALOG_ORDER` und `_PILL_CLASS2`.
3. **Nur Abendbriefing:** `night_weather` wird für beide Briefing-Arten geholt (`src/services/trip_briefing_aufbau.py:114`). Ohne Sperre käme die Pille auch morgens. Daher neues Kwarg `report_type` in `build_metrics_summary_pills`; die drei Aufrufer (`html.py`, `compact.py`, `plain.py`) haben `report_type` bereits und reichen es durch. Das Morgenbriefing erzeugt keine Nacht-Pille, auch wenn die Metrik gewählt ist (Telegram sperrt ebenso, `src/output/renderers/narrow.py:953`).
4. **Datenlücke:** Fehlt der Nachtwert (`None`), entfällt die Pille ganz, kein Platzhalter.
5. **Minuszeichen:** HTML zeigt das typografische Minus (Pille „Nacht −4°“); compact und plain tragen dieselbe Stufe und denselben Text, in plain als ASCII-Minus (geprüft).
6. **SMS und Premium-SMS:** Kein Eingriff in `builder.py`. In Kurzkanälen zeigt sich die Ampel-Stufe nur als Stundenmarke `@h` oder als Null-Form; für `N` gilt beides nicht (kein Stundenbezug, Null-Form vom PO ausgeschlossen). Folge: `N` steht immer mit Zahl (`N4`, `N-3`) bei grün, gelb, orange und rot; bei Datenlücke bleibt die bisherige Form. Ein Test schreibt das fest.
7. **Telegram:** Die feste TN-Zeile (`src/output/renderers/narrow.py:952-959`) und die Untergrenze der T-Zeile (`lo_is_night`, `src/output/renderers/narrow.py:644-656`) bleiben unverändert (Wert, keine Marke). Nur Doku-Vermerk.
8. **Orte-Vergleich:** unverändert; ein Test sichert, dass die Orte-Mail gegenüber heute gleich bleibt.
9. **Alarm:** keine Codeänderung. Eine Färbung löst keinen Alarm aus; Alarm bei Stufenwechsel folgt S7c2. Nachweis per Verhaltenstest.
10. **Reihenfolge:** RED-Tests, Katalog-Keys, `AMPEL_LESER`, `helpers.py`, drei Aufrufer, Goldens regenerieren und prüfen, Doku, Validator-Lauf gegen Staging-Mail (de und en, Abend), Adversary.

## Expected Behavior

- **Input:** Wetterdaten mit Nachtwert (`night_temp_min_c`), aufgelöste Ampel des Nutzers (Vorlage), gewählte Metriken, Briefing-Art.
- **Output:** Im Abendbriefing der Trip-Mail erscheint die Pille „Nacht −4°“ (en „Night −4°“) in der Stufenfarbe der Vorlage; SMS, Premium-SMS und Telegram nennen denselben Wert ohne Färbung.
- **Side effects:** Neuer sichtbarer Mail-Inhalt (Pille) in Trip-Abendmails mit gewählter Metrik Nacht-Tiefsttemperatur; SMS-Text unverändert (Wert stand bisher schon immer); keine Datenmigration, keine neuen Alarme.

## Acceptance Criteria

- **AC-1:** Given Vorlage Wandern (Nacht unten rot unter −8, orange unter −3, gelb unter 0 °C), gewählte Metrik Nacht-Tiefsttemperatur und eine Nacht-Tiefsttemperatur von −4 °C / When die Trip-Abendmail erzeugt wird / Then enthält der Tagesüberblick die Pille „Nacht −4°“ in der Stufe orange (HTML), und compact und plain tragen dieselbe Stufe und denselben Text, in plain mit ASCII-Minus
  - Test: Trip-Abendbriefing über den echten E-Mail-Renderer in HTML, compact und plain; Pillentext und Stufe geprüft, in plain das Minuszeichen auf ASCII.

- **AC-2:** Given Vorlage Skitouren (Nacht unten rot unter −25, orange unter −18, gelb unter −12 °C; oben gelb ab 0, orange ab 2, rot ab 5 °C) / When die Trip-Abendmail für Nachtwerte −15 °C, +3 °C und −5 °C erzeugt wird / Then ist die Pille bei −15 °C gelb (unten), bei +3 °C orange (oben) und bei −5 °C grün
  - Test: Drei Renderer-Läufe über den echten Renderer; Stufe der Nacht-Pille je Lauf auf die erwartete Farbklasse geprüft (beide Seiten der beidseitigen Ampel).

- **AC-3:** Given eine Trip-Mail im Morgenbriefing mit gewählter Metrik Nacht-Tiefsttemperatur und vorhandenem Nachtwert / When das Morgenbriefing erzeugt wird / Then enthält der Tagesüberblick keine Nacht-Pille
  - Test: Morgenbriefing über den echten Renderer in HTML, compact und plain; keine Pille „Nacht“, Abendbriefing mit gleichen Daten dagegen mit Pille.

- **AC-4:** Given eine Trip-Abendmail ohne gewählte Metrik Nacht-Tiefsttemperatur, oder mit gewählter Metrik, aber ohne Nachtwert (Datenlücke) / When die Mail erzeugt wird / Then erscheint keine Nacht-Pille und kein Platzhalter wie „Nacht –°“
  - Test: Renderer-Lauf mit abgewählter Metrik und Renderer-Lauf mit leerem Nachtwert; Abwesenheit der Pille und jedes Platzhalters geprüft.

- **AC-5:** Given ein Nutzer mit englischer Sprache, Vorlage Wandern und Nachtwert −4 °C / When die Trip-Abendmail erzeugt wird / Then lautet die Pille „Night −4°“ in der Stufe orange, und der deutsche Nutzer sieht „Nacht −4°“
  - Test: Renderer-Lauf mit `language=en` und `language=de`; Pillentext und Stufe auf exakte Zeichenfolge geprüft.

- **AC-6:** Given die Nachtwerte +5 °C (Wandern, grün), −1 °C (Wandern, gelb), −4 °C (Wandern, orange), −20 °C (Wandern, rot) und +4 °C (Skitouren, orange oben) / When SMS und Premium-SMS erzeugt werden / Then steht das Token `N` immer mit Zahl (`N5`, `N-1`, `N-4`, `N-20`, `N4`), bei grün, gelb, orange und rot, es gibt keine Null-Form `N-` bei Grün und keine Stundenmarke `@h`, bei Datenlücke bleibt die bisherige Form, und SMS und Premium-SMS sind im `N`-Teil gleich
  - Test: SMS- und Premium-SMS-Renderer über echte Aufrufe; Token auf exakte Zeichenfolge je Stufe, Gegenprobe Datenlücke.

- **AC-7:** Given Vorlage Wandern und ein Nachtwert von −4 °C in einer Trip-Telegram-Nachricht / When Telegram erzeugt wird / Then bleibt die TN-Zeile unverändert (Wert, keine Stufenmarke, kein `@h`) und die T-Zeile ebenso
  - Test: Telegram-Renderer gegen die bisherige Ausgabe; exakter Textvergleich der TN-Zeile.

- **AC-8:** Given zwei verschiedene Nutzer A (Vorlage Wandern) und B (Vorlage Skitouren) mit derselben Nacht-Tiefsttemperatur von −15 °C / When für beide die Trip-Abendmail erzeugt wird / Then ist die Pille bei A rot (unter −8 °C) und bei B gelb (zwischen −18 und −12 °C), ohne Vermischung und ohne Fallback auf `"default"`
  - Test: Zwei-Nutzer-Test mit getrennten Datenverzeichnissen und echter `user_id` über den echten Renderer; Stufe je Nutzer geprüft.

- **AC-9:** Given ein Orte-Vergleich-Briefing, in dem die Metrik Nacht-Tiefsttemperatur nicht wählbar ist / When die Orte-Mail erzeugt wird / Then ist sie gegenüber der Ausgabe vor dieser Änderung unverändert und enthält keine Nacht-Pille
  - Test: Orte-Mail über den echten Compare-Renderer; Vergleich mit gesicherter Referenzausgabe.

- **AC-10:** Given Vorlage Wandern (Alarm ab Orange) und eine Nacht-Tiefsttemperatur, die von −1 °C (gelb) auf −4 °C (orange) wechselt / When Briefing und Alarm-Lauf ohne Versand ausgeführt werden / Then wird durch die Färbung kein Alarm ausgelöst (Alarm bei Nacht-Tiefsttemperatur folgt S7c2)
  - Test: Echte Alarm-Pipeline ohne Versand; keine Alarmmeldung, Alarmfelder (`AMPEL_FELDER`) enthalten die Metrik nicht.

- **AC-11:** Given eine echt zugestellte Staging-Abendmail mit gefärbter Nacht-Pille, einmal auf Deutsch und einmal auf Englisch / When `briefing_mail_validator.py` die Mail prüft / Then besteht der Validator (Exit 0) ohne Fehlalarm, in beiden Sprachen
  - Test: Staging-Lauf in `/e2e-verify` gegen zugestellte Mail im Stalwart-Test-Postfach; lokal vorab gegen frisch gerenderte Mail für das Renderer-Commit-Gate.

- **AC-12:** Given die Zuordnung der Ampel-Stellen / When die Ratsche die gefärbte Menge je Stelle bildet / Then ist `temperature_night` in `AMPEL_LESER` enthalten, an der Stelle Pille gefärbt und ohne Eintrag in `AMPEL_BESTANDSAUSNAHMEN`, und die Doku-Ratsche der Vorlagen bleibt grün
  - Test: pytest-Ratsche über `faerbt_an` je Stelle; `test_ampel_vorlagen_gleich_einstellungen_doku.py` grün.

## Test Plan

### Automated Tests (TDD RED)

Kein Mock-Theater: echte Renderer-Aufrufe mit konstruierten Wetterdaten; `uv run pytest` nur mit benannten Dateien.

- [ ] Neue Datei `tests/tdd/test_2799_s7a3b_nacht.py`: Pille je Stufe und Seite (AC-1, AC-2), Abend/Morgen (AC-3), keine Pille bei abgewählter Metrik und Datenlücke (AC-4), de/en (AC-5), SMS/Premium-SMS-Token `N` (AC-6), Telegram unverändert (AC-7), Zwei-Nutzer (AC-8), Orte-Mail unverändert (AC-9), kein Alarm (AC-10), Ratsche (AC-12). RED zuerst aus Nutzersicht: heute erscheint keine Pille, `temperature_night` ist nicht in `AMPEL_LESER`.
- [ ] Voraussichtlich kippende Bestandstests anpassen: `tests/tdd/test_profil_ampel_durchreichen.py:52` (`_OHNE_LESER`), `tests/tdd/test_2799_s7a1_ampel_ableitung.py` und `tests/tdd/test_2799_s7a2_ampel_aktivierung.py` und `tests/tdd/test_2799_s7a3a_schneehoehe.py` (Soll-Listen und Ausnahmelisten), `tests/tdd/test_ampel_vorlagen_gleich_einstellungen_doku.py` (Ratsche), Mail-Goldens mit Pillenleiste (Abend plus Nacht-Metrik, `tests/fixtures/s7a1_ampel/*` per `GOLDEN_S7A1_SCHREIBEN=1`, `tests/golden/trip_briefing_aufbau/*`; Diff prüfen: nur die Nacht-Pille ändert sich), `N`-Token-Tests (`tests/unit/test_token_builder.py`, `tests/golden/test_sms_golden.py`, Zahl bleibt immer).
- [ ] Renderer-Commit-Gate: Modus-Matrix-Test und `briefing_mail_validator.py` frisch grün vor dem Commit.
- [ ] **Mutations-Gegenproben für den Adversary** (String-Ersetzung mit externer Sicherungskopie, nie `git checkout/stash/reset`): (1) `temperature_night` aus `AMPEL_LESER` streichen, danach AC-1, AC-2, AC-12 rot; (2) `report_type`-Sperre entfernen, danach AC-3 rot; (3) Seite beim Tönen auf „nur unten“ festlegen, danach AC-2 (+3 °C) rot; (4) Datenlücke mit Platzhalter statt Weglassen, danach AC-4 rot; (5) `N` bei Grün auf Null-Form `N-` setzen, danach AC-6 rot; (6) Nutzer-Auflösung auf feste Vorlage, danach AC-8 rot.

### Live-E2E (nur `/e2e-verify` gegen Staging)

- [ ] Echt zugestellte Trip-Abendmail, de und en, durch `briefing_mail_validator.py` (AC-11); SMS-Ausgabe und Telegram-Text aus dem Staging-Lauf auf `N`-Zahl bzw. unveränderte TN-Zeile geprüft.

## Dokumentations-Nachzug

- `docs/reference/renderer_email_spec.md`: Pille „Nacht“ (Abendbriefing, beidseitige Tönung, Datenlücke ohne Pille, Katalog-Key).
- `docs/reference/sms_format.md`: `N` steht immer mit Zahl, keine Null-Form, keine Stufenmarke; Changelog.
- `docs/reference/premium_sms_format.md`: Verweis auf `sms_format.md`, Änderung benennen.
- `docs/reference/telegram_format.md`: Vermerk, dass die TN-Zeile keine Stufenmarke trägt (Nachtwert ohne Stunde).

## Definition of Done

- [ ] AC-1 bis AC-12 grün in `tests/tdd/test_2799_s7a3b_nacht.py`, kippende Bestandstests und Goldens angepasst, Kern-Schicht 100 % grün, alle 6 CI-Checks grün.
- [ ] Validatoren frisch grün (Renderer-Commit-Gate), Doku-Nachzug erledigt.
- [ ] Adversary VERIFIED inklusive der sechs Mutations-Gegenproben.
- [ ] Staging-Lauf und `/e2e-verify` grün, Prod-Deploy mit Selftest Exit 0; Issue #2799 bleibt offen (weitere Teile folgen).

## Known Limitations

- **Kurzkanäle ohne sichtbare Färbung:** SMS, Premium-SMS und Telegram zeigen die Ampel-Stufe nur über die Stundenmarke `@h` (oder eine Null-Form). Der Nachtwert hat keine Stunde, und die Null-Form `N-` ist vom PO ausgeschlossen (PO-Entscheid 2). Daher gibt es dort keine sichtbare Färbung der Nacht-Tiefsttemperatur.
- **Parität** (ADR-0095, AC-23) bedeutet hier: gleicher Wert in allen Kanälen; Farbe nur dort, wo das Medium Farbe hat (E-Mail).
- AC-15 der Gesamt-Spec: Der Alarmteil (Stufenwechsel gelb auf orange) gehört zu S7c2; hier nur Färbung.
- AC-15 und AC-23 der Gesamt-Spec nennen „Trip und Orte“; für diese Metrik gilt nur Trip, der Orte-Teil entfällt (Metrik im Orte-Vergleich weder wählbar noch sichtbar).
- Die Pille erscheint nur im Abendbriefing; im Morgenbriefing bleibt der Nachtwert im Zusammenfassungssatz (`src/output/renderers/compact_summary.py`) ungefärbt wie bisher.
- `wind_chill_night` (`FN`/`TFN`) bleibt ungefärbt (keine Vorlagenzeile).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue (ADR-0106, ADR-0095, ADR-0104 und ADR-0042 werden umgesetzt, nicht geändert).
- **Rationale:** Variante A (Kwarg `report_type` plus drei Aufrufer, ca. 60 LoC) ist korrekt für beide Briefing-Arten; Variante C (ohne Abendsperre) würde die Pille fälschlich auch morgens zeigen, Variante D (Sperre nur HTML) wäre kanalinkonsistent. Die Pille ist ein PO-Entscheid (2026-11-29), die SMS-Form eine Folge daraus; kein Entscheidungsflächen-Wechsel.

## Changelog

- 1.0 2026-11-29: Teil-Spec S7a3b (Nacht-Tiefsttemperatur, nur Trip) aus Analyse `docs/context/feat-2799-s7a3b-nacht.md`, PO-Entscheid 2026-11-29 und Lieferplan der Gesamt-Spec abgeleitet
