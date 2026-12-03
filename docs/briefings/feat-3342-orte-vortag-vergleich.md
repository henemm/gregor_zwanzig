---
spec_file: docs/specs/modules/feat_3342_orte_vortag_vergleich.md
spec_sha256: b3d6c832bf1e4bf1d77f25abb0da95801da64d6ce4a3f8abd96da88c73ec2516
spec_frozen_sha256: 144de04e366efafd56ef314ac45ff65ba6f478960371b894df8ca89f4a90989f
---

# PO-Briefing: feat-3342-orte-vortag-vergleich

- **Spec:** docs/specs/modules/feat_3342_orte_vortag_vergleich.md
- **Issue:** #3342
- **Erstellt:** 2026-11-30

## Was gebaut wird

Orte-Abos können in ausführlicher E-Mail und Telegram je Ort zeigen, ob es gegenüber dem Vortag wärmer oder windiger wird.

## Definition of Done

Mit eingeschaltetem Schalter zeigt eine zugestellte Staging-Mail den Vortag-Block, ohne Schalter und bei Bestandsabos bleibt alles unverändert.

## Wie geprüft wird

Automatische Tests prüfen alle achtzehn Kriterien; die Validierung gegen echt zugestellte Staging-Mails erfolgt erst in der Mac-Sitzung.

## Kritische Anmerkungen

- SMS, Premium-SMS und Kompakt-Mail zeigen keinen Vortag; das ist von dir entschieden und entspricht dem Trip.
- Am ersten Tag nach dem Anlegen fehlt der Block ohne Hinweis, weil noch kein Vortag gespeichert ist.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
