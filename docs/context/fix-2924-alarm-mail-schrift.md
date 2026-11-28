# Context: fix-2924-alarm-mail-schrift (Issue #2924)

## Request Summary

PO-Screenshot (iPhone, Apple Mail, Regen-Alarm „Radar-Nowcast“): der Cooldown-Hinweis
(„Cooldown: Du erhältst diese Warnung höchstens einmal in 10 Minuten …“) steht in viel zu
großer Schrift, ebenso die Fußzeile „Stand: heute 06:33“. Datenzeilen (Monospace) wirken
dagegen klein.

## Ursache (belegt)

`src/output/renderers/alert/render.py` setzt in den Abweichungs-/Radar-Alarm-Mails **keine
einzige `font-size`** (grep: 0 Treffer in der Datei):

- `_box_html` (Z. ~890): Hinweiskasten (Cooldown, Nachtrag #2018, Verschärfung #2848) —
  nur `font-family`/`color`, keine Größe.
- Fußzeilen-`<p>` „Stand: …“ an drei Stellen (Z. ~582 Onset-Shift-only, ~932 `_onset_mail`,
  ~1713 Abweichungs-Mail) — keine Größe.
- `<body>` ohne `-webkit-text-size-adjust`.

Folge: UI-Schrift erbt die Standardgröße 16 px, Monospace die Browser-Standardgröße 13 px;
zusätzlich vergrößert iOS Mail per Text-Autosizing lange Fließtextblöcke (der Cooldown-Satz
ist der längste Block der Mail) — deshalb wirkt gerade der Kasten riesig.

## Related Files

| Datei | Rolle |
|---|---|
| `src/output/renderers/alert/render.py` | `_box_html`, `_onset_mail`, `_render_email_onset_shift_only`, Abweichungs-Mail-HTML |
| `src/output/renderers/alert/official_alerts.py` | Vorbild: amtliche Warnmail mit festen Größen (facts 14 px, body-foot 13.5 px, Notizen 12.5 px) |
| `tests/golden/abweichungs_radar_alarm/*.html` | Byte-Goldens (#2667); Neuerzeugung über `tests/helpers/alarm_fixture.py::schreibe(lang)` |
| `tests/golden/test_alarm_golden.py` | Golden-Vergleich DE/EN |
| `.claude/hooks/radar_alert_mail_validator.py` | Staging-Validator Radar-Alarm-Mail (keine Größenregeln) |
| `docs/reference/design_system.md` §Typo | Skala: 13 px Caption, 15 px Body |

## Existing Patterns

- Amtliche Warnmail (`official_alerts.py`) setzt Größen inline in px (Mail-Clients kennen keine
  CSS-Variablen); Werte orientiert an der Design-Skala.
- Mail-HTML ist Inline-Style, Outlook-kompatibel (Tabellen statt Flex, #986).

## Dependencies / Dependents

- Renderer-Commit-Gate (#811): Commit an `src/output/renderers/alert/*.py` braucht frischen
  Modus-Matrix-Test + Validator (auf dem iMac seit #3503 erfüllbar).
- Golden-Dateien ändern sich zwangsläufig (nur Stilattribute, Text/Klartext unverändert).
- Telegram/SMS unberührt (nur E-Mail-HTML).

## Existing Specs

- `docs/specs/modules/i18n_p5_abweichungs_radar_alarme_2667.md` (Goldens)
- `docs/specs/modules/alert_render_foundation.md`

## Risks

- Golden-Neuerzeugung muss nur Stil-Diffs enthalten (Klartext `.txt` byte-gleich).
- Kein Text- oder Inhaltswandel; SMS/Telegram unverändert.

## Analysis

**Type:** Bugfix (Darstellung Alarm-Mail, nur E-Mail-HTML)

**Affected Files:**

| Datei | Change |
|---|---|
| `src/output/renderers/alert/render.py` | MODIFY — `_box_html` + `font-size:14px;line-height:1.4`; Fußzeilen-`<p>` (3×) + `font-size:13px;line-height:1.4`; `<body>` der drei Alarm-Mails (Onset-Shift-only, `_onset_mail`, Abweichungs-Mail) + `-webkit-text-size-adjust:100%;text-size-adjust:100%` |
| `tests/golden/abweichungs_radar_alarm/*.html` | MODIFY — Neuerzeugung (`alarm_fixture.schreibe`), nur Stil-Diff, `.txt` byte-gleich |
| `tests/tdd/test_2924_alarm_mail_schriftgroesse.py` | CREATE — echter Renderer: Kasten/Fußzeile mit fester Größe, Body mit text-size-adjust |

**Scope/Risk:** ~7 Zeilen Code + ~40 LoC Test; Risiko niedrig (nur Inline-CSS, Klartext/SMS/Telegram unverändert). Legacy-`render_deviation_alert` (~2103) bleibt außen vor (andere Mail, nicht im Befund).

**Technical Approach:** Variante B des Plan-Agenten: feste px-Größen (Vorbild amtliche Warnmail 14/13.5 px) + Abschaltung des iOS-Text-Autosizings am Body. Variante A (nur px) ließe iOS-Aufblähung zu; Variante C (alle Zeilen) wäre Scope-Creep.

**Dependencies:** Renderer-Commit-Gate (#811) → Modus-Matrix-Test + Validator vor Commit.

**Open Questions:** keine.
