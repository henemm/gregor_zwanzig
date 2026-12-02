---
spec_file: docs/specs/modules/fix_3691_deviation_pruefer_schwellen_aufbau.md
spec_sha256: b1c25aed2933644e9d72fab7db105f2350ac8820376007f868dd88fd33fbeee6
spec_frozen_sha256: 1fd9adedd221fec9f75748d99f37c733d69add4b0909a788cb177b9edcbeadcf
---

# PO-Briefing: fix-3691-deviation-pruefer-echtmail

- **Spec:** docs/specs/modules/fix_3691_deviation_pruefer_schwellen_aufbau.md
- **Issue:** #3691 (Paket mit #3692)
- **Erstellt:** 2026-12-02

## Was gebaut wird

Der Prüfer für Abweichungs-Alarm-Mails akzeptiert künftig auch die echte Schwellen-Mail, und die Testmails bilden diesen Aufbau ab.

## Definition of Done

Die Prüfung der echt zugestellten Staging-Alarm-Mail endet für Trip und Orts-Vergleich, deutsch und englisch, erfolgreich.

## Wie geprüft wird

Tests mit echten Mail-Vorlagen und gezielt eingebauten Fehlern belegen die Strenge des Prüfers; der Staging-Lauf gegen die zugestellte Mail erfolgt erst im Abnahmeschritt.

## Kritische Anmerkungen

- Das Ticket ließ offen, ob Prüfer oder Mail falsch ist; die Spec entscheidet: Prüfer war zu eng, die Mail bleibt unverändert.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
