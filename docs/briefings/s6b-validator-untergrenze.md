---
spec_file: docs/specs/modules/feat_3588_orte_validator_untergrenze.md
spec_sha256: 04d68f82a25a5601d8c8054c5d48a1e5b25cbbb0a07ba86d128c1b41acc51774
spec_frozen_sha256: 29933feb26450802db612c8e9a9b41b891262841e6a4e5c049798b6b14022913
---

# PO-Briefing: s6b-validator-untergrenze

- **Spec:** docs/specs/modules/feat_3588_orte_validator_untergrenze.md
- **Issue:** #3588
- **Erstellt:** 2026-11-30

## Was gebaut wird

Die Mail-Prüfung für Orts-Vergleiche akzeptiert künftig auch Mails mit nur einem Ort, ohne Zusatzangabe.

## Definition of Done

Eine echt gerenderte Ein-Ort-Mail besteht die Prüfung ohne Sonderangaben; Mails ganz ohne Ort scheitern weiterhin; die Dokumentation nennt die neue Regel.

## Wie geprüft wird

Automatische Tests mit echt gerenderten Mails belegen Ein-Ort, Vorrang gesetzter Werte, Konfiguration mit drei Orten und Mail ohne Ort; die Dokumentation prüft niemand automatisch.

## Kritische Anmerkungen

- Die Dokumentations-Anforderung (AC-5) hat keinen automatischen Test, nur manuelle Abnahme; Risiko gering.
- Eine Obergrenze von drei bei gelöschten Orten bleibt bewusst bestehen; vom Ticket nicht verlangt, aber unschädlich.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
