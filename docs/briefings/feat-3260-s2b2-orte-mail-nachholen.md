---
spec_file: docs/specs/modules/feat_3260_s2b2_orte_mail_nachholen.md
spec_sha256: 564c201ccb444bac89c5d728ba3be484fecc33a6849a93cdc3c26c961d9f3c6e
spec_frozen_sha256: 4d2825605fe58fc5a9a449c324fd167f1c02a8c7d47801ce05d0c1df9af4abf0
---

# PO-Briefing: feat-3260-s2b2-orte-mail-nachholen

- **Spec:** docs/specs/modules/feat_3260_s2b2_orte_mail_nachholen.md
- **Issue:** #3260
- **Erstellt:** 2026-11-30

## Was gebaut wird

Scheitert bei einem Orts-Vergleich nur die Mail, wird sie später allein nachgeschickt, mit Nachgeliefert-Hinweis, wie beim Trip.

## Definition of Done

Fällt nur die Mail aus, kommt sie später genau einmal nach; Telegram und SMS erhalten nichts doppelt, andere Nutzer bleiben unberührt.

## Wie geprüft wird

Automatische Tests mit echten Versandwegen decken alle zehn Kriterien ab; ein echter Mail-Ausfall ist auf Staging nicht nachstellbar, dort läuft nur der Normalfall.

## Kritische Anmerkungen

- Hebt bewusst frühere Regel auf (kein Nachholen bei Teilerfolg); durch deinen Entscheid vom 30.11. gedeckt.
- Nachgeliefert-Hinweis fehlt weiter in SMS und Premium-SMS; für die Mail ohne Folge.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
