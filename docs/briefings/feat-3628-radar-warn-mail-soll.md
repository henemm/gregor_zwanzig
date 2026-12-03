---
spec_file: docs/specs/modules/feat_3628_s4_radar_warn_mail_soll.md
spec_sha256: b4719b206e03b01b4ef555a26f1dde46fecbc7013193c644531ae833293283ec
spec_frozen_sha256: 24503ca741f9653297e5d16dc5bd6b10534f1074ae04e05527db36bac3970c44
---

# PO-Briefing: feat-3628-radar-warn-mail-soll

- **Spec:** docs/specs/modules/feat_3628_s4_radar_warn_mail_soll.md
- **Issue:** #3628 (gebündelt mit #3716)
- **Erstellt:** 2026-12-02

## Was gebaut wird

Radar- und Warn-Mail-Prüfung vergleicht Ruhezeit, Namen und Orte künftig mit der Nutzereinstellung.

## Definition of Done

Beide Prüfer melden bei falscher Ruhezeit, falschem Namen oder fremdem Ort einen Fehler; die beiden roten Staging-Tests sind wieder grün.

## Wie geprüft wird

Tests nutzen echt gerenderte Mails (Deutsch, Englisch), gut und verfälscht; Ruhezeit 0 bleibt ungeprüft.

## Kritische Anmerkungen

- Abweichung: Das Ticket verlangt den Vergleichsnamen in der Fußzeile; die Spec prüft „Orte", der Name steht nur im Betreff.
- Ruhezeit 0 oder leer bleibt offen (Folge-Issue #3720).
- Gate verlangt Abgleich auch für Warn-Mails; Alarm-Commits brauchen Staging-Lauf.

## Freigabe-Frage

Darf die Vergleichs-Warnmail in der Fußzeile „Orte" behalten, mit dem Vergleichsnamen nur im Betreff?

## Ampel

Ampel: rot
