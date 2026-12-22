---
spec_file: docs/specs/modules/orte_ausblick_tagesfenster_vollstaendig.md
spec_sha256: 24b3d28d11b1a8d2b2520fe7c338d1ce904a2277d9beb1bf7dce66140fe1ae94
spec_frozen_sha256: ec882d08734cc2278c1d47baa4f0b528027c55b83c2258f1753e577fd7d3547e
---

# PO-Briefing: feat-3900-ausblick-tagesfenster

- **Spec:** docs/specs/modules/orte_ausblick_tagesfenster_vollstaendig.md
- **Issue:** #3900 (zusammen mit #3901)
- **Erstellt:** 2026-12-17

## Was gebaut wird

Der 3-Tages-Ausblick im Orte-Bericht rechnet nur im eingestellten Tagesfenster und zeigt keine angebrochenen Tage mehr als vollständig.

## Definition of Done

Abendgewitter im Fenster erscheint, Nachtwerte stören nicht, fehlende Stunden kommen aus dem nächsten Modell, und Telegram sowie Mail zeigen es auf Staging als Handybild.

## Wie geprüft wird

Automatische Tests belegen Fensterrechnung, Ergänzung und Wegfall unvollständiger Tage in allen vier Darstellungen; das Handybild auf Staging folgt erst nach der Umsetzung.

## Kritische Anmerkungen

- Zusätzlich enthalten: Abrufende für Orte weit westlich von Mitteleuropa wird verlängert (Zusatzbefund, nicht verlangt, aber nötig für vollständigen dritten Tag).
- Beim Wechsel zwischen zwei Modellen sind kleine Wertsprünge möglich; bewusst hingenommen.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
