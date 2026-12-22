---
spec_file: docs/specs/modules/feat_3260_s4a_oberflaeche_checkliste_kuerzel.md
spec_sha256: cbc5d4c6f67ff7c0922e79e074069610ec47f282f50a45c3fb4cfdc465c98e42
spec_frozen_sha256: 694a17a254c79b1e45a226f8708b5ed42993a9cf9e64ffb6082d3bdafcfb4224
---

# PO-Briefing: feat-3260-s4-oberflaeche

- **Spec:** docs/specs/modules/feat_3260_s4a_oberflaeche_checkliste_kuerzel.md
- **Issue:** #3813, #3814, #3815 (Teil 1)
- **Erstellt:** 2026-12-05

## Was gebaut wird

Die Startseite nennt nur noch Schritte, die es als Reiter gibt, und die Kürzel-Hilfe erklärt kein „C" mehr.

## Definition of Done

Auf Staging zeigt die Startseite je Trip und Vergleich die drei Schritte, KUERZEL antwortet ohne „C", und der Orte-Entwurfstext sagt nicht „Idealwerte".

## Wie geprüft wird

Automatische Tests mit echten Funktionen prüfen Schritte, Reihenfolge, Kürzel-Erreichbarkeit in SMS und Texte in Deutsch und Englisch; Optik prüft nur die Staging-Abnahme.

## Kritische Anmerkungen

- Aus #3815 fehlen bewusst Wirkungslos-Dialog der Orte-Liste und Korrektur von #2798; sie folgen als eigene Scheibe, #3815 bleibt offen.
- Neuer Schritt heißt „Zustellung" statt wörtlich „Reports"; der Trip hat nun drei, nicht fünf Schritte.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
