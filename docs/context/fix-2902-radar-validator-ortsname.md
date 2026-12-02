# Context: fix-2902-radar-validator-ortsname (Issue #2902)

## Request Summary

Der Radar-Alarm-Mail-Wächter (`.claude/hooks/radar_alert_mail_validator.py`) prüft in
P-1 („sagt die Mail, WO?“) nur Trip-Ortsformen (`Etappe N`, `km X–Y`, `Segment`, `Ziel`).
Ortsvergleich-Radar-Mails nennen den Ort beim Namen und fallen deshalb fälschlich durch
(Exit 1). Folge: `/e2e-verify` gegen eine echt zugestellte Ortsvergleich-Radar-Mail meldet
einen Scheinbefund; das Renderer-Mail-Gate ist nur mit einer Trip-Radar-Mail erfüllbar.

## Reproduktion (2026-12-01, echter Renderer, `main` fc6458597)

Projektion `to_multi_location_onset_alert_message` → `render_subject`/`render_email` →
`build_mime_message(mail_type="radar-alert")` → `validate_message`:

- **1 Ort:** Betreff `[Ort Eins] Regen in 10 Min`, Body `Wo & wann: Ort Eins · ab 20:25`
  → `(False, ["P-1: Kein Segment-Label …"])`
- **2 Orte:** Betreff `[Ort Eins, Ort Zwei] Regen-Alarm: 2 Orte`, Body-Zeilen
  `Ort Eins · Regen in 10 Min: ab 20:25 · Leichter Regen` → `(False, ["P-1: …"])`
- P-2, P-3, P-4 bestehen in beiden Fällen (Cooldown-Zeile erscheint, sobald
  `cooldown_display` gesetzt ist — wie im echten Versand).

## Related Files

| Datei | Rolle |
|---|---|
| `.claude/hooks/radar_alert_mail_validator.py` (Z. 50–110, 134–197) | `_SEGMENT_RE`, `_lang_patterns`, `validate_message` P-1 |
| `tests/tdd/test_radar_alert_validator_location_forms.py` | bestehende Zähne-Tests der Ortsformen (#1744): 3 Positiv über echten Renderer + 1 Negativ |
| `src/output/renderers/alert/project.py:672-772` | `to_multi_location_onset_alert_message`: `trip_short` = Ortsname bzw. `", ".join(Namen)` (Reihenfolge nach Beginn); 1 Ort ⇒ `location_label` = Name |
| `src/output/renderers/alert/render.py` | `render_subject` `[{trip_short}] …`, `render_email` |
| `src/i18n/messages/{de,en}/alarm.json` | `alarm.mail.wo_wann` = „Wo & wann“ / „Where & when“ |
| `docs/reference/mail_validators.md` §5 | Kurzeintrag des Validators |
| `.claude/hooks/_mail_lang.py` | `vorlage`/`erwartet` — Katalogtexte je Sprache |

## Existing Patterns

- Sprachabhängige Erwartungen über `_lang_patterns(lang)` aus dem Katalog (#2663).
- Erweiterungen von P-1 sind additiv; Gegenprobe „Body ohne Ortsbezug bleibt rot“ (#1744).
- Positiv-Tests laufen über ECHTEN Renderer + `build_mime_message`, nicht über Wunsch-Strings.

## Design-Ansatz (Vorschlag für Analyse)

Ortsname-Quelle = Betreff-Klammer `[…]` (enthält bei Vergleichen genau die Ortsnamen,
kommagetrennt, ungekürzt). P-1 besteht zusätzlich, wenn
- eine Body-Zeile `<Wo & wann>: <Name> · …` lautet, oder
- eine Body-Zeile mit `<Name> · ` beginnt,
und `<Name>` ein vollständiges Element der Betreff-Klammer ist (Grenzen: Anfang/`, `/Ende).
Trip-Mails: Betreff-Klammer trägt den Trip-Namen, der nie in dieser Position im Body steht
⇒ keine Aufweichung für Trips.

## Dependencies / Dependents

- Aufrufer: `/e2e-verify`, Renderer-Commit-Gate (`email_spec_validator.py`/`e2e_browser_test.py`
  dispatchen), Tests in `tests/tdd/test_issue_830_radar_alert_validator.py`,
  `tests/test_alarm_validator_zweisprachig.py`, `tests/unit/test_alarm_mail_validatoren_sprache.py`.
- Keine Produktionswirkung (nur Prüfwerkzeug).

## Risks

- Aufweichung: P-1 darf nicht alles durchwinken → Negativ-Tests (kein Ortsbezug; Name im Body,
  der nicht in der Betreff-Klammer steht; Mail ohne Betreff-Klammer).
- Ortsnamen mit Komma (`Bozen, Südtirol`) → Element-Grenzprüfung statt naivem Split.
- Kodierter Betreff (RFC 2047, Umlaute) → `email.header` dekodieren.
- EN-Mails: „Where & when“ aus dem Katalog.
- P-4 im reinen Render ohne `cooldown_display` fehlt → Tests setzen `cooldown_display` wie der echte Versand.

## Analysis

**Type:** Bugfix (Prüfwerkzeug, keine Produktwirkung). Ursache belegt:
`.claude/hooks/radar_alert_mail_validator.py:167-172` (P-1) prüft nur `w["segment"]`
(`_lang_patterns`, Z. 97-108); Ortsvergleich-Mails tragen keine dieser Formen.
Reproduziert DE und EN (EN mit `X-GZ-Lang: en`), 1 Ort und 2 Orte, auch mit Komma im
Ortsnamen (`Bozen, Südtirol`).

### Affected Files

| Datei | Change |
|---|---|
| `.claude/hooks/radar_alert_mail_validator.py` | MODIFY: Hilfsfunktion „Ortsname aus Betreff-Klammer an Ortsposition im Body“; P-1 = Segment-Form ODER Ortsname; Kopfkommentar; Fehlermeldung nennt beide Formen (~35 LoC) |
| `tests/tdd/test_radar_alert_validator_location_forms.py` | MODIFY: Positiv 1 Ort / 2 Orte (DE+EN, Komma-Name) über echten Projektor+Renderer+MIME; Negativ: Name nicht in Klammer, Body ohne Ortsbezug, Betreff ohne Klammer (~80 LoC) |
| `docs/reference/mail_validators.md` §5 | MODIFY: ein Satz zu P-1-Ortsformen |

### Scope / Risk

3 Dateien, ~120 LoC inkl. Tests. Risiko: Gate-Code (Validator) ⇒ Adversary-Risiko hoch
(Aufweichung). Gegenmittel: Name muss vollständiges Element der Betreff-Klammer sein
(Grenzen Anfang/`, `/Ende) UND an Ortsposition stehen (`<Wo & wann>: <Name> · ` bzw.
Zeilenanfang `<Name> · `). Trip-Mails bleiben unberührt (Trip-Name steht nie an dieser
Position).

### Technical Approach

1. Betreff dekodieren (`email.header.decode_header`/`make_header`), Klammerinhalt
   = Text zwischen führendem `[` und dem letzten `] ` vor dem Betreff-Rest.
2. Kandidaten im Body: Zeilen `^{wo_wann}:\s*(.+?)\s·\s` und `^(.+?)\s·\s` (erstes ` · `).
3. Treffer, wenn Kandidat == Klammer oder Klammer beginnt mit `Kandidat, ` / endet mit
   `, Kandidat` / enthält `, Kandidat, `.
4. `wo_wann` aus Katalog `alarm.mail.wo_wann` je Sprache (`_ml().erwartet`).

### Dependencies

Bestehende Validator-Tests (`test_issue_830_radar_alert_validator.py`,
`test_alarm_validator_zweisprachig.py`, `test_alarm_mail_validatoren_sprache.py`,
`test_validatoren_lang_*`) müssen grün bleiben.

### Open Questions

Keine (keine Produktentscheidung berührt; reines Prüfwerkzeug). P-4 ist im echten Versand
mit `cooldown_display` erfüllt (Repro) — Tests setzen `cooldown_display` wie der Versand.
