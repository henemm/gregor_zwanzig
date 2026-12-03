---
entity_id: fix_3707_ausblick_minus_null
type: bugfix
created: 2026-12-03
status: draft
workflow: fix-3707-ausblick-minus-null
issue: 3707
parent_spec: docs/specs/modules/fix_3703_3707_telegram_format.md
---

# Mini-Spec: Kein „-0“ im 3-Tages-Ausblick (Nachtrag zu #3707)

## Anlass

Die Staging-Abnahme des gemergten Fixes #3703/#3707 (Merge 5d4b097) zeigte im
Telegram-Orts-Vergleich im 3-Tages-Ausblick die Zelle `So  Temp: -0/7`. Die Stelle
fehlte im Scope der Eltern-Spec (dort AC-3/AC-5 „kein -0“). Prod-Deploy ist bis zur
Korrektur zurückgehalten.

## Was ändert sich

- `src/output/renderers/compare_outlook_metric_ids.py`: `format_outlook_range_cell`
  (Spannen-Zelle „tief/hoch“, ca. Zeile 481-485) und `_outlook_text`
  (Einzelwert-Zelle, ca. Zeile 460-461) runden über `round_text` aus
  `src/output/metric_format.py` statt per f-String. Damit gilt dieselbe Regel wie in
  allen übrigen Kanälen: Werte zwischen -0.5 und 0 erscheinen als `0`, nie als `-0`.
- Wirkt in jedem Kanal, der diese Ausblick-Zellen nutzt (Telegram-Orte-Ausblick,
  Mail-Ausblick HTML/Klartext).

## Was darf sich nicht ändern

- Werte ab -0.5 abwärts behalten ihr Vorzeichen (`-0.6` → `-1`), positive Werte und
  Nachkommastellen-Einstellung unverändert.
- Einheiten, Spaltenbeschriftungen und Layout des Ausblicks bleiben unverändert
  (englische Kürzel im `<pre>`-Block sind Thema von #3705, nicht dieses Nachtrags).

## Acceptance Criteria

**AC-1:** Given eine Ausblick-Temperaturspanne mit Tiefstwert -0.3 und Höchstwert 7 bei 0 Nachkommastellen / When `format_outlook_range_cell` die Zelle formatiert / Then lautet sie „0/7“ und enthält kein „-0“; bei Tiefstwert -0.6 lautet sie „-1/7“

**AC-2:** Given ein Ausblick-Einzelwert von -0.3 bei 0 Nachkommastellen / When `_outlook_text` die Zelle formatiert / Then erscheint „0“ und nie „-0“

**AC-3:** Given ein Orts-Vergleich, dessen 3-Tages-Ausblick einen Tag mit Tiefstwert -0.3 enthält / When die Telegram-Orte-Nachricht gerendert wird / Then steht im Ausblick-Block kein „-0“ (Nachweis an der Stelle, wo die Zusicherung wirkt; Live-Gegenprobe in `/e2e-verify`)

## Manuelle Test-Schritte

1. Staging-Abnahme Telegram-Orte (`staging_kanal_pruefen.py --kanal telegram --kontext orte`, DE und EN) und Ausblick-Text auf „-0“ prüfen.
2. Orts-Vergleichsmail DE/EN (`staging_mail_pruefen.py --typ compare`) bleibt bestanden.

## Inline-Test (wird während Implementierung geschrieben)

- [ ] Test für AC-1/AC-2 direkt an den beiden Formatierern
- [ ] Test für AC-3 über den echten Orte-Telegram-Renderer
