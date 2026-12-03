---
spec_file: docs/specs/modules/telegram_orte_steckbrief.md
spec_sha256: 4c617733ad79b802867349a7188f00507a9d0726cf9c694cf6678ee228f32a8c
spec_frozen_sha256: 14fd1c366989cdc36b6a1322443a06e9d6007fe07b4ebdf757be4f562ccf8448
---

# PO-Briefing: feat-3710-telegram-ohne-textwueste

- **Spec:** docs/specs/modules/telegram_orte_steckbrief.md
- **Issue:** #3710
- **Erstellt:** 2026-12-02

## Was gebaut wird

Orte-Briefings kommen in Telegram als kurze Kopf-Nachricht plus eine übersichtliche Nachricht je Ort, nichts wird abgeschnitten.

## Definition of Done

Ein echtes Orte-Briefing auf Staging kommt als Kopf plus je Ort eine Nachricht an und besteht die Staging-Prüfung.

## Wie geprüft wird

Automatische Tests ohne Attrappen decken alle 14 Kriterien ab, auch acht Orte und zwei Nutzer; die echte Zustellung prüft erst der Staging-Check.

## Kritische Anmerkungen

- Nur Scheibe A von #3710: Kurzform, Trip, Alarm und Warnung folgen später; Orte-Kurzform bleibt vorerst unverändert eine Nachricht.
- Umfang überschreitet bewusst die Grenzen (ca. 350–400 Zeilen, 12–14 Dateien), weil Versand und Prüfung mitgeliefert werden müssen.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
