---
spec_file: docs/specs/modules/mail_fusszeile_sprache.md
spec_sha256: cb4d08308ee78587ee10823dae3cbb1e572a66703aed01ac1bd64f70030b20ff
spec_frozen_sha256: 6f34c63765192fd2c144c0d06472f7da97c660eceebc7d2fab1cadb70b1afeed
---

# PO-Briefing: fix-3074-mail-fuss-de

- **Spec:** docs/specs/modules/mail_fusszeile_sprache.md
- **Issue:** #3074
- **Erstellt:** 2026-11-29

## Was gebaut wird

Deutsche Trip-Briefing-Mails zeigen in der Fußzeile „Erstellt:“ und „Daten:“ statt englischer Wörter; englische Mails bleiben unverändert.

## Definition of Done

Eine zugestellte deutsche Staging-Mail endet mit „Erstellt:“ und „Daten:“, die englische unverändert mit „Generated:“ und „Data:“, und der Prüfer meldet Erfolg.

## Wie geprüft wird

Automatische Tests prüfen Fuß in beiden Mailformaten und Sprachen sowie unveränderte englische Vorlagen; das Aussehen im Mailprogramm prüft niemand.

## Kritische Anmerkungen

- Risk-Legende der HTML-Mails (Teil von #3074) fehlt hier und folgt als #3576; #3074 allein ist nicht vollständig erledigt.
- „ORT“ in englischer Orte-Mail ist bereits durch #2923 erledigt, gehört nicht mehr zu dieser Arbeit.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
