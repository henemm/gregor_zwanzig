---
spec_file: docs/specs/modules/fix_3774_risiko_eine_quelle.md
spec_sha256: e64e3af9e3293a7d3f17454513ff781edda7b23eb8611591420df4e090db94d0
spec_frozen_sha256: 6b1f2b78de88db841a6b9f049c3a3c8b10d45ab2c545cba372d43419047d1856
---

# PO-Briefing: fix-3774-orange-pille

- **Spec:** docs/specs/modules/fix_3774_risiko_eine_quelle.md
- **Issue:** #3774
- **Erstellt:** 2026-12-05

## Was gebaut wird

Ungenutzter Doppel-Code der Etappen-Ampel wird gelöscht, damit nur eine Stelle alle vier Stufen samt Orange anzeigt.

## Definition of Done

Etappen zeigen weiterhin „Kritisch“ in Orange (Deutsch und Englisch), alle Tests sind grün, auf Staging und Produktion unverändert.

## Wie geprüft wird

Tests belegen die Orange-Anzeige und dass keine zweite Zuordnung existiert; gelöschten Code kann niemand sichtbar abnehmen.

## Kritische Anmerkungen

- Ticket wollte Orange an vier Stellen ergänzen; Spec löscht drei Stellen, die vierte bleibt. Diese Abweichung entschied nur der Tech Lead.
- Nutzer sehen vorher wie nachher dasselbe; der Staging-Kontrollblick hängt vom Wetter ab.

## Freigabe-Frage

Ist es für dich in Ordnung, dass statt Orange-Ergänzung der ungenutzte Code gelöscht wird?

## Ampel

Ampel: rot
