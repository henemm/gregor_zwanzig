---
entity_id: fix_2924_alarm_mail_schriftgroesse
type: bugfix
created: 2026-11-28
updated: 2026-11-28
status: draft
version: "1.0"
workflow: fix-2924-alarm-mail-schrift
tags: [alert, email, html, i18n]
---

# Alarm-Mail: feste Schriftgrößen für Hinweiskasten und Fußzeile (#2924)

## Approval

- [ ] Approved

## Purpose

Der Cooldown-Hinweis und die Fußzeile „Stand: …“ der Abweichungs-/Radar-Alarm-Mails erscheinen in Apple Mail auf dem iPhone in viel zu großer Schrift, weil der Renderer keine `font-size` setzt und iOS das Text-Autosizing anwendet. Die Spec legt feste Inline-Größen fest und schaltet das Autosizing im Body ab.

## Source

- **File:** `src/output/renderers/alert/render.py`
- **Identifier:** `_box_html`, `_onset_mail`, `_render_email_onset_shift_only`, HTML der Abweichungs-Mail

Schicht: Python-Core (Renderer). Nur E-Mail-HTML; Klartext-Teil, SMS, Telegram und Premium-SMS bleiben unverändert (gleicher Inhalt in allen vier Kanälen, kein Texteingriff). Kein Nutzerdatenzugriff, kein Trip/Compare-Pendant.

## Estimated Scope

- **LoC:** ~7 Code, ~40 Test (Goldens zusätzlich neu erzeugt)
- **Files:** 3 (plus Golden-Dateien)
- **Effort:** low

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `src/output/renderers/alert/official_alerts.py` | module | Vorbild für feste px-Größen (14 px / 13.5 px) |
| `tests/helpers/alarm_fixture.py` | test helper | `render_fall`, `schreibe(lang)` für echten Renderer und Golden-Neuerzeugung |
| `tests/golden/test_alarm_golden.py` | test | Golden-Vergleich DE/EN |
| Renderer-Commit-Gate (#811) | gate | Modus-Matrix-Test und Validator vor Commit |

## Scope

| File | Change Type | Description |
|------|-------------|-------------|
| `src/output/renderers/alert/render.py` | MODIFY | `_box_html` mit `font-size:14px;line-height:1.4`; Fußzeilen-`<p>` (3 Stellen) mit `font-size:13px;line-height:1.4`; `<body>` der drei Alarm-Mails mit `-webkit-text-size-adjust:100%;text-size-adjust:100%` |
| `tests/golden/abweichungs_radar_alarm/*.html` | MODIFY | Neuerzeugung über `alarm_fixture.schreibe`; nur Stil-Diff, `.txt` byte-gleich |
| `tests/tdd/test_2924_alarm_mail_schriftgroesse.py` | CREATE | Tests mit echtem Renderer |

## Implementation Details

Feste px-Werte inline (Mail-Clients kennen keine CSS-Variablen), orientiert an `design_system.md` (13 px Caption) und der amtlichen Warnmail. Die Größen kommen an die drei Fußzeilen-Stellen (Onset-Shift-only, `_onset_mail`, Abweichungs-Mail) und in `_box_html` (Cooldown, Nachtrag #2018, Verschärfung #2848). Die Body-Attribute schalten das iOS-Autosizing ab, das lange Fließtextblöcke vergrößert. Keine Textänderung, kein neuer Katalogschlüssel.

## Expected Behavior

- **Input:** Alarm-Fälle des Renderers (Regen einzeln/Bündel, Nachtrag, Wind-Abweichung u. a.), DE und EN.
- **Output:** HTML mit fester Größe in Hinweiskasten und Fußzeile, Body ohne iOS-Autosizing; Klartext unverändert.
- **Side effects:** Golden-HTML-Dateien ändern sich (nur Stilattribute).

## Test Plan

### Automated Tests (TDD RED)

- [ ] Hinweiskasten: GIVEN Fälle `regen_einzel`, `regen_buendel`, `nachtrag` (je DE/EN) via `render_fall` WHEN HTML gerendert THEN Kasten trägt `font-size:14px`.
- [ ] Fußzeile: GIVEN Fall `abweichung_wind` und Onset-Mail WHEN gerendert THEN „Stand“-Zeile trägt `font-size:13px`.
- [ ] Body: GIVEN alle drei Alarm-Mail-Arten WHEN gerendert THEN `<body>` enthält `-webkit-text-size-adjust:100%`.
- [ ] Klartext: GIVEN dieselben Fälle WHEN gerendert THEN `.txt`-Golden byte-gleich, SMS/Telegram unverändert.
- [ ] Legacy: GIVEN `render_deviation_alert` WHEN gerendert THEN Ausgabe unverändert.

Keine Mocks; echter Renderer über `tests/helpers/alarm_fixture.py`. Test-Weg aus Nutzersicht: vor der Umsetzung rot (keine `font-size` im Kasten).

## Acceptance Criteria

- **AC-1:** Given eine Regen- oder Abweichungs-Alarm-Mail mit Hinweiskasten (Cooldown, Nachtrag oder Verschärfung) / When die Mail als HTML gerendert wird / Then hat der Hinweiskasten die feste Schriftgröße 14 px und wirkt nicht größer als der übrige Mailtext.
  - Test: Fälle `regen_einzel`, `regen_buendel`, `nachtrag` rendern und die Größe im Kasten prüfen.

- **AC-2:** Given eine Alarm-Mail mit Fußzeile „Stand: …“ (Onset-Shift-only, Onset-Mail, Abweichungs-Mail) / When die Mail gerendert wird / Then hat die Fußzeile die feste Schriftgröße 13 px.
  - Test: Fälle `abweichung_wind` und Onset-Fälle rendern, Fußzeile prüfen.

- **AC-3:** Given die drei Alarm-Mail-Arten / When die Mail in einem iPhone-Mailprogramm geöffnet wird / Then ist das automatische Text-Vergrößern abgeschaltet, weil der Body `-webkit-text-size-adjust:100%` trägt.
  - Test: alle drei Mail-Arten rendern, Body-Stil prüfen.

- **AC-4:** Given dieselben Alarm-Fälle / When sie nach der Änderung gerendert werden / Then bleiben Klartext-Teil, Texte, SMS und Telegram byte-gleich zu den bisherigen `.txt`-Goldens.
  - Test: Golden-Vergleich der `.txt`-Dateien und der Textkanäle ohne Neuerzeugung.

- **AC-5:** Given Nutzer mit Sprache Deutsch und Englisch / When die Alarm-Mail gerendert wird / Then gelten Größen und Autosizing-Abschaltung in beiden Sprachen gleichermaßen.
  - Test: jeder Fall wird mit `lang="de"` und `lang="en"` geprüft.

- **AC-6:** Given der ältere Pfad `render_deviation_alert` / When er gerendert wird / Then bleibt seine Ausgabe unverändert (außerhalb dieses Fixes).
  - Test: Ausgabe des Legacy-Renderers vor/nach Änderung identisch.

## Definition of Done

- Alle ACs durch `tests/tdd/test_2924_alarm_mail_schriftgroesse.py` grün belegt; vorher rot nachgewiesen.
- Goldens neu erzeugt, `.txt`-Dateien byte-gleich; `tests/golden/test_alarm_golden.py` grün.
- Adversary-Verdict VERIFIED inkl. Mutations-Gegenprobe; Renderer-Commit-Gate erfüllt.
- PR mit allen CI-Checks grün gemergt, Staging-Mail validiert, Prod-Deploy + Selftest grün, Issue #2924 geschlossen.

## Known Limitations

- Datenzeilen (Monospace) bleiben unverändert; nur Kasten, Fußzeile und Autosizing sind Teil des Befunds.
- Legacy-`render_deviation_alert` bleibt bewusst außen vor.
- Keine Prüfung in einem echten iOS-Mailprogramm möglich; belegt wird die ausgelieferte HTML-Form.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** reine Darstellungskorrektur im Inline-CSS, keine Entscheidungsfläche berührt.

## Changelog

- 2026-11-28: Initial spec created (#2924)
