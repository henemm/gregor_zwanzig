---
spec_file: docs/specs/fast/ausnahmeliste-frontend-scheibe-c2.md
spec_sha256: 42794c4a66f51ce38097b5bb81b8d3d9f4c9b7dd2b999159a7f7ba33744cee47
spec_frozen_sha256: b1190dc63393d29a93f7c33f766db1bfefcf29a8013625695eae995e3a8cdf5f
---

# PO-Briefing: ausnahmeliste-frontend-scheibe-c2

- **Spec:** docs/specs/fast/ausnahmeliste-frontend-scheibe-c2.md
- **Issue:** #4020
- **Erstellt:** 2026-12-28

## Was gebaut wird

Ungenutzter alter Code für Trip-Wertebereiche wird gelöscht, damit die Frontend-Ausnahmeliste der Metrik-Prüfung auf null sinkt.

## Definition of Done

Die Prüfung meldet null Funde, Ausnahmeliste und Höchststand stehen auf 0, und der Reiter Wetter in Trip und Ortsvergleich lädt und speichert weiter.

## Wie geprüft wird

Suche, Typprüfung, alle Frontend-Tests, Gleichlauf-Test und Ratsche belegen das; der Ortsvergleich auf Staging wird nur per Sichtprüfung abgenommen.

## Kritische Anmerkungen

- Ursprungsanfrage lag nur als Titel und Auftrag vor, Issue-Volltext nicht gelesen; Deckung nur gegen diese Angaben geprüft.
- Dass der Route-Code ungenutzt ist, behauptet die Spec; der Entwickler prüft vor dem Löschen und bricht sonst ab.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
