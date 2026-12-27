---
spec_file: docs/specs/fast/orte-mail-metric-format-4079.md
spec_sha256: 27acd6914aa0ff70b6b61836d713f9afa7433180a99e431eea1f149c6e7da5d1
spec_frozen_sha256: e99b7683d9d737b10d35774497949ac46d1f6f3e65b3a8ba8454b937ee2e77c5
---

# PO-Briefing: orte-mail-metric-format

- **Spec:** docs/specs/fast/orte-mail-metric-format-4079.md
- **Issue:** #4079
- **Erstellt:** 2026-12-27

## Was gebaut wird

Die Zellen der Orte-Mail und die Ausblick-Texte werden intern auf die zentrale Formatierung umgestellt, Ausgaben bleiben gleich.

## Definition of Done

Die Ratsche meldet für diese Funde nichts mehr, und eine echte Orte-Mail auf Staging besteht die Prüfungen mit unverändertem Inhalt.

## Wie geprüft wird

Gleichheitstests vergleichen alte und neue Texte an Grenzwerten und die Ratsche läuft; die Staging-Mailprüfung folgt erst nach dem Merge.

## Kritische Anmerkungen

- Staging-Nachweis (AC-5) ist erst nach dem Merge möglich, vor der Freigabe also nicht belegt.
- Teile hängen an Ticket #4078; vor dem Merge muss die Ausnahmeliste neu erzeugt werden.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
