---
spec_file: docs/specs/modules/feat_3439_abgleich_freigaben.md
spec_sha256: 57ff8c85a0ff7bee1360a8c08d9011dcca8707a423c12363297ce3342e3d57fb
spec_frozen_sha256: dc302d558182def57f51c664bbe9cba559d99e1b7b826896013c1eec9ecc0561
---

# PO-Briefing: feat-3439-abgleich-freigaben

- **Spec:** docs/specs/modules/feat_3439_abgleich_freigaben.md
- **Issue:** #3439
- **Erstellt:** 2026-11-28

## Was gebaut wird

Der Vergleich zwischen Mockup und Staging meldet in Deutsch und Englisch keine offenen Abweichungen mehr, ohne das Produkt zu ändern.

## Definition of Done

Der strenge Abgleich läuft auf Staging in Deutsch und Englisch mit null Abweichungen und null Zusatztexten ohne Besitzer durch.

## Wie geprüft wird

Automatische Tests prüfen Logik, Testdaten und Freigaben auch negativ; die Null-Messung auf Staging ist ein manueller Lauf, kein Dauertest.

## Kritische Anmerkungen

- Orts-Vergleich "Entwurf" wird freigegeben statt per Testdaten nachgestellt, weil das Datenmodell keinen Entwurf mit Orten zulässt (Entscheidung 27.11.).
- Status "Fertig" bleibt im Produkt; das Mockup zeigt "fertig", die Abweichung wird nur freigegeben.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
