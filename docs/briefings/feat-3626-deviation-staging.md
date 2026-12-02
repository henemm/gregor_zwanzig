---
spec_file: docs/specs/modules/feat_3626_s2_deviation_staging_pruefweg.md
spec_sha256: e36553b8f08dcb51f4cc1c8d0bedaeaa7188d858969ff19a0802d696d74b28b5
spec_frozen_sha256: 991f69cd32662425893bfbf9c82a42f96a896ef714c5373013a077b89736c19d
---

# PO-Briefing: feat-3626-deviation-staging

- **Spec:** docs/specs/modules/feat_3626_s2_deviation_staging_pruefweg.md
- **Issue:** #3626
- **Erstellt:** 2026-12-01

## Was gebaut wird

Ein Abweichungs-Alarm für Trip und Orts-Vergleich wird auf der Test-Umgebung ausgelöst und seine zugestellte Mail automatisch gegen die Einstellung geprüft.

## Definition of Done

Der Prüflauf für Abweichungs-Alarme meldet in Deutsch und Englisch an echt zugestellter Test-Mail „bestanden“, und eine verfälschte Einstellung wird erkannt.

## Wie geprüft wird

Automatische Tests ohne Netz belegen Aufruf, Aufräumen und Fehlerfälle; die echte Zustellung zeigt nur der Live-Lauf, die Doku nur ein Textabgleich.

## Kritische Anmerkungen

- Der synthetische Prüfweg löst den Alarm direkt aus, nicht über den Test-Alarm-Endpunkt; nur der Staging-Weg nutzt ihn.
- Stundenwerte der Mail werden nur auf Form geprüft, nicht auf Richtigkeit.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
