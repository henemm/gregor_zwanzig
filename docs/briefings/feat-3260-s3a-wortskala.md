---
spec_file: docs/specs/modules/feat_3260_s3a_wortskala.md
spec_sha256: 560635f1cff6f3f75e5a467fb4a9e07659f96c50236344b69f1738ee1601ed55
spec_frozen_sha256: cbc3ef9549d8ef9580e76b77be0ab504b42f8e350b4f00eb6224f127e6caa14c
---

# PO-Briefing: feat-3260-s3a-wortskala

- **Spec:** docs/specs/modules/feat_3260_s3a_wortskala.md
- **Issue:** #3260
- **Erstellt:** 2026-12-01

## Was gebaut wird

Kurz-Zusammenfassung, Stundentabelle und Telegram-Sicht nennen für Wind, Regen und Sicht dasselbe Wort; „Sturm“ entfällt.

## Definition of Done

28 km/h heißt in Zusammenfassung und Tabelle „stark“, 45 km/h „sehr stark“, nirgends steht „Sturm“, und Tabellen- und Sichtwörter bleiben unverändert.

## Wie geprüft wird

Automatische Tests mit echten Briefings prüfen Grenzwerte, Deutsch, Englisch und zwei Nutzer; das Aussehen echter Mails wird nur auf Staging geprüft.

## Kritische Anmerkungen

- Information: Regenwort folgt der stärksten Stunde (Ihr Entscheid 01.12.); lange leichte Regenphasen heißen künftig „leichter Regen“.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
