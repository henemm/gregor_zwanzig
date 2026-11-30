---
spec_file: docs/specs/modules/feat_3588_orte_validator_untergrenze.md
spec_sha256: ebf2a89e9f823349db6319aa7fb9c4083d0d708b2dff37ccac89de515515d03a
spec_frozen_sha256: 0aa9f0bbc10608d9ae1181538b01b261f57482a578bb366ff6c96e643438ab40
---

# PO-Briefing: s6b-validator-untergrenze

- **Spec:** docs/specs/modules/feat_3588_orte_validator_untergrenze.md
- **Issue:** #3588
- **Erstellt:** 2026-11-30

## Was gebaut wird

Die Prüfung der Orte-Mail akzeptiert ohne Zusatzangabe schon einen einzelnen Ort statt mindestens drei.

## Definition of Done

Eine echte Ein-Ort-Mail besteht die Prüfung ohne Zusatzangaben, eine Mail ganz ohne Ort scheitert weiter, und die Referenz-Doku nennt die neue Regel.

## Wie geprüft wird

Automatische Tests ohne Netz prüfen Ein-Ort-Erfolg, Vorrang gesetzter Werte und Ablehnung ohne Ort; die Doku-Änderung wird nur bei der Abnahme kontrolliert.

## Kritische Anmerkungen

- Ohne Konfigurationsangabe fällt bei Mehr-Orte-Mails eine fehlende Ortsspalte nicht mehr auf; bewusste Folge der PO-Entscheidung, Doku empfiehlt die Konfiguration.
- Die Doku-Anforderung hat keinen automatischen Test, nur einen Punkt in der Abnahmeliste.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
