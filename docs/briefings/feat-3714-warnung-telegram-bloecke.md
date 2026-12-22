---
spec_file: docs/specs/modules/feat_3714_warnung_telegram_bloecke.md
spec_sha256: 8b42a6e8cd0bf39b907fa92918b1ede80a7a75a9cd53930a014504f8cd50c09a
spec_frozen_sha256: 11e00c69ab130d9d1407c6e7025ab7c92eee80a86932834d6ce932cb290f4df2
---

# PO-Briefing: feat-3714-warnung-telegram-bloecke

- **Spec:** docs/specs/modules/feat_3714_warnung_telegram_bloecke.md
- **Issue:** #3714
- **Erstellt:** 2026-12-04

## Was gebaut wird

Amtliche Warnungen erscheinen im Telegram je Warnung als eigener übersichtlicher Block, Links und Hinweise sind aufklappbar.

## Definition of Done

Auf dem Testsystem kommt eine echte Warnung im Blocklayout mit aufklappbaren Quellen an; E-Mail und SMS bleiben Zeichen für Zeichen gleich.

## Wie geprüft wird

Automatische Tests prüfen Aufbau, Sonderzeichen, Länge und unveränderte andere Kanäle; ob der Einzug auf jedem Handy gleich aussieht, zeigt nur der Testversand.

## Kritische Anmerkungen

- Abweichung: Das Ticket verlangt „Entwarnung analog“; die Spec lässt die Entwarnung unverändert, gestützt auf das bestätigte Konzeptbild.
- Zusatz: Sonderzeichen in Namen werden im Änderungs-Alarm abgesichert; niemand hat das verlangt, es verhindert Versandfehler.

## Freigabe-Frage

Soll die Entwarnung wie im bestätigten Konzept unverändert bleiben oder ebenfalls als Block dargestellt werden?

## Ampel

Ampel: rot
