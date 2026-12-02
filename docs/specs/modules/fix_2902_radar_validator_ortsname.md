---
entity_id: fix_2902_radar_validator_ortsname
type: bugfix
created: 2026-12-01
updated: 2026-12-01
status: draft
version: "1.0"
workflow: fix-2902-radar-validator-ortsname
tags: [alerts, validator, radar, email, ortsvergleich]
---

# Radar-Mail-Wächter erkennt Ortsnamen von Ortsvergleich-Radar-Mails (#2902)

## Approval

- [ ] Approved

## Purpose

Der Radar-Alarm-Mail-Wächter prüft in P-1 („sagt die Mail, WO?") nur Trip-Ortsformen (Etappe, Segment, km, Ziel). Ortsvergleich-Radar-Mails nennen den Ort beim Namen und fallen deshalb fälschlich durch; `/e2e-verify` meldet einen Scheinbefund. Der Wächter soll den Ortsnamen als gültige Ortsangabe anerkennen, ohne P-1 aufzuweichen.

## Source

- **File:** `.claude/hooks/radar_alert_mail_validator.py`
- **Identifier:** `validate_message` (P-1), `_lang_patterns`

Schicht: reines Prüfwerkzeug (Hook-Skript). Keine Go-, Frontend- oder Produktwirkung, kein Prod-Deploy nötig. Kanäle: nur der E-Mail-Wächter betroffen; Inhalt der Alarme bleibt unverändert.

## Estimated Scope

- **LoC:** ca. 170 inkl. Tests
- **Files:** 4
- **Effort:** low

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `.claude/hooks/radar_alert_mail_validator.py` | MODIFY | Ortsnamen-Erkennung über Betreff-Klammer; P-1 = Segment-Form ODER Ortsname; Fehlermeldung nennt beide Formen |
| `tests/tdd/test_radar_alert_validator_location_forms.py` | MODIFY | Positiv- und Negativ-Tests über echte Pipeline |
| `docs/reference/mail_validators.md` | MODIFY | §5: ein Satz zu den P-1-Ortsformen und zum neuen Nachweis-Sender |
| `scripts/send_gate_test_mails.py` | MODIFY | neuer Pfad `--only radar-compare`: Ortsvergleich-Radar-Alarm (1 Ort und 2 Orte) über die echte Projektion `to_multi_location_onset_alert_message` mit `cooldown_display`, Versand an das Stalwart-Testpostfach (Echtzustellung inkl. P-4) |

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `to_multi_location_onset_alert_message` (`src/output/renderers/alert/project.py`) | function | echte Projektion der Ortsvergleich-Radar-Nachricht |
| `render_subject`, `render_email` (`src/output/renderers/alert/render.py`) | function | echter Betreff und Body |
| `build_mime_message` | function | echte Mail mit `mail_type=radar-alert`, `X-GZ-Lang` |
| `alarm.mail.wo_wann` (`src/i18n/messages/{de,en}/alarm.json`) | catalog | „Wo & wann" / „Where & when" je Sprache |
| `.claude/hooks/_mail_lang.py` | module | Katalogtexte je Sprache |
| `email.header` (stdlib) | module | Betreff dekodieren (RFC 2047) |

## Implementation Details

1. Betreff dekodieren (`decode_header`/`make_header`); Klammerinhalt = Text der führenden `[...]`. Bei Vergleichen enthält sie genau die Ortsnamen, kommagetrennt.
2. Kandidaten im Body: Zeilen der Form `<Wo & wann>: <Name> · …` (Katalogtext je Sprache) sowie Zeilen, die mit `<Name> · ` beginnen.
3. Treffer, wenn der Kandidat ein vollständiges Element oder eine zusammenhängende Elementfolge der kommagetrennten Klammer ist (Grenzen: Anfang, `, `, Ende). Ein Kandidat, der nur innerhalb eines Elements vorkommt, zählt nicht.
4. P-1 besteht, wenn Segment-Form ODER Ortsname trifft. Trip-Mails bleiben unberührt: der Trip-Name in der Klammer steht im Body nie an dieser Position.
5. Fehlermeldung von P-1 nennt zusätzlich die Ortsnamen-Form.
6. Nachweis-Sender: `send_gate_test_mails.py --only radar-compare` baut Ein-Ort- und Zwei-Orte-Vergleich-Radar-Nachrichten über die echte Projektion (synthetische Orte, Token im Ortsnamen) und versendet sie auf demselben Weg wie der Trip-Radar-Pfad (`send_radar_alert_email` bzw. `EmailOutput` mit `lang`). Der Default-Lauf ohne `--only` bleibt unverändert.

## Expected Behavior

- **Input:** echt gerenderte Radar-Mail (Trip oder Ortsvergleich, DE oder EN).
- **Output:** P-1 grün bei Segment-Form oder Ortsname aus der Betreff-Klammer; sonst rot mit Meldung, die beide Formen nennt.
- **Side effects:** keine.

## Test Plan

### Automated Tests (TDD RED)

- [ ] Ein-Ort- und Zwei-Orte-Mail (DE) über echte Pipeline: heute `P-1` rot, nach Fix grün
- [ ] Dasselbe EN mit `X-GZ-Lang: en`
- [ ] Ortsname mit Komma („Bozen, Südtirol")
- [ ] Negativ: kein Ortsbezug, Name nicht in Klammer, Betreff ohne Klammer, Teilstück innerhalb eines Elements
- [ ] Nachweis-Sender: die Bau-Funktion des Pfads `radar-compare` liefert 1-Ort- und 2-Orte-Nachricht aus der echten Projektion mit `cooldown_display`; deren gerenderte Mail besteht den Wächter (lokal, ohne Versand)
- [ ] Bestehende Tests (`test_issue_830_radar_alert_validator.py`, `test_alarm_validator_zweisprachig.py`, `test_alarm_mail_validatoren_sprache.py`) bleiben grün

Alle Tests laufen über Projektor, Renderer und `build_mime_message` mit gesetztem `cooldown_display` wie im echten Versand, ohne Mocks.

## Acceptance Criteria

- **AC-1:** Given eine echt projizierte Ein-Ort-Vergleich-Radar-Mail (Projektion, Betreff, Body, MIME mit `mail_type=radar-alert`, `cooldown_display` gesetzt) auf Deutsch / When der Radar-Wächter sie prüft / Then besteht sie alle Prüfungen inklusive P-1.
  - Test: Mail „[Ort Eins] Regen in 10 Min" mit Zeile „Wo & wann: Ort Eins · ab 20:25" geht durch den Wächter ohne Befund.

- **AC-2:** Given eine echt projizierte Zwei-Orte-Vergleich-Radar-Mail auf Deutsch / When der Radar-Wächter sie prüft / Then besteht sie alle Prüfungen inklusive P-1.
  - Test: Mail „[Ort Eins, Ort Zwei] Regen-Alarm: 2 Orte" mit je einer Zeile „Ort Eins · …" und „Ort Zwei · …" besteht.

- **AC-3:** Given dieselben Ein- und Zwei-Orte-Radar-Mails auf Englisch (`X-GZ-Lang: en`, „Where & when") / When der Radar-Wächter sie prüft / Then bestehen beide Mails inklusive P-1.
  - Test: EN-Mails mit einem und mit zwei Orten laufen ohne Befund durch.

- **AC-4:** Given ein Ortsname mit Komma, z. B. „Bozen, Südtirol", in Betreff-Klammer und Body / When der Radar-Wächter die Mail prüft / Then wird der Name als vollständige Ortsangabe erkannt und P-1 besteht.
  - Test: Ein-Ort-Mail für „Bozen, Südtirol" besteht; der Name wird nicht am Komma zerlegt abgelehnt.

- **AC-5:** Given Radar-Mails ohne gültige Ortsangabe / When der Radar-Wächter sie prüft / Then bleibt P-1 rot, nämlich bei (a) Body ohne jeden Ortsbezug, (b) einem Namen an Ortsposition, der nicht in der Betreff-Klammer steht, (c) Betreff ohne Klammer und ohne Segment-Form, (d) einem Kandidaten, der nur innerhalb eines Klammer-Elements vorkommt (z. B. „Ort" bei „[Ort Eins]").
  - Test: Vier verfälschte echte Mails fallen jeweils mit P-1 durch; ein Kandidat, der ein vollständiges Element oder eine zusammenhängende Elementfolge der Klammer ist, besteht.

- **AC-6:** Given bestehende Trip-Radar-Mails mit Etappe, Segment, km oder Ziel / When der Radar-Wächter sie prüft / Then bleiben sie unverändert grün und alle bestehenden Wächter-Tests bleiben grün.
  - Test: Die bestehenden Positiv-Tests der Trip-Ortsformen und die Wächter-Testdateien laufen unverändert durch.

- **AC-7:** Given eine Radar-Mail ohne gültige Ortsangabe / When P-1 fehlschlägt / Then nennt die Fehlermeldung neben den Segment-Formen auch die Ortsnamen-Form.
  - Test: Die P-1-Meldung der verfälschten Mail enthält einen Hinweis auf den Ortsnamen aus der Betreff-Klammer.

- **AC-8:** Given eine Ortsvergleich-Radar-Mail (ein Ort und zwei Orte), die über den Nachweis-Sender echt an das Staging-Testpostfach zugestellt wurde / When der Radar-Wächter die zugestellte Mail aus dem Postfach prüft / Then endet er mit Exit 0, insbesondere besteht P-4 (Cooldown-Hinweis) an der echt zugestellten Mail.
  - Test: Kern-Schicht: der Nachweis-Sender baut beide Nachrichten aus der echten Projektion mit gesetztem Cooldown, und ihre Mail besteht den Wächter. Live-Schicht (in `/e2e-verify`): Versand per `--only radar-compare`, danach Wächter-Lauf gegen das Postfach je Mail, Exit 0.

## Definition of Done

- [ ] Spec freigegeben, neue Tests vor der Umsetzung rot (P-1 für Ortsvergleich-Mails), danach grün
- [ ] Mutations-Gegenprobe: Ortsnamen-Zweig in P-1 entfernt bzw. Element-Grenzprüfung gelockert färbt die Tests rot
- [ ] Bestehende Wächter-Tests grün
- [ ] PR mit allen 6 CI-Checks grün; in `/e2e-verify` Ein-Ort- und Zwei-Orte-Vergleich-Radar-Mail per `--only radar-compare` echt zugestellt, Wächter Exit 0 (inkl. P-4)

## Known Limitations

- Der Wächter erkennt nur Ortsnamen, die in der Betreff-Klammer stehen; Mails ohne Klammer brauchen weiterhin eine Segment-Form.
- Die Prüfung ist an das heutige Zeilenformat (`Name · …`) gebunden; ändert sich das Format, muss der Wächter nachgezogen werden.
- Ein Ortsname, der selbst die Zeichenfolge `] ` enthält, wird an dieser Stelle abgeschnitten (die Klammer endet beim ersten `] `); solche Orte bestehen P-1 nur über eine Segment-Form. Ein nicht dekodierbarer Betreff gilt fail-closed als „kein Ortsname".

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Reines Prüfwerkzeug, additive Erweiterung von P-1 ohne Entscheidungsfläche; keine bestehende Entscheidung wird berührt.

## Changelog

- 2026-12-01: Initial spec created
- 2026-12-01: AC-8 ergänzt (Echtzustellung inkl. P-4, Nachweis-Sender `--only radar-compare`) nach Befund des PO-Briefings
