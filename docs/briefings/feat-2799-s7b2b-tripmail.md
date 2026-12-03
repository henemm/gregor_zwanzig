---
spec_file: docs/specs/modules/feat_2799_s7b2b_tripmail.md
spec_sha256: b52b04b471e535d3092b55b6bb7dd52a71740eb536a5c7f633e98f34c3a2e75a
spec_frozen_sha256: 800f7d624560b0ccdd7365ef73af5c5aa905d6b0cdc48c6baff1250317990ebb
---

# PO-Briefing: feat-2799-s7b2b-tripmail

- **Spec:** docs/specs/modules/feat_2799_s7b2b_tripmail.md
- **Issue:** #2799
- **Erstellt:** 2026-12-03

## Was gebaut wird

Die Trip-Mail zeigt Nullgrad- und Schneefallgrenze relativ zur höchsten Stelle der Etappe, mit Ampelfarbe.

## Definition of Done

Bei aktivierter Bewertung stimmen Pillentext, Zellenfarbe und Kompakt-Präfix; ohne Aktivierung bleibt jede bestehende Mail unverändert.

## Wie geprüft wird

Echte Mails in HTML, Klartext und Kompakt plus Prüfwerkzeug decken jede Anforderung ab; Telegram, SMS und Orte nicht.

## Kritische Anmerkungen

- Bis zur späteren Aktivierung (Teil S7b2f) ändert sich keine echte Mail; die Wirkung zeigt nur der Test.
- Telegram und SMS ziehen erst im Folgeteil nach, bis dahin unterscheiden sich die Kanäle.
- Das Ticket war nicht direkt lesbar; Abgleich erfolgte über das Kontextdokument.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
