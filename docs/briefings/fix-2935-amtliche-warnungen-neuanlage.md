---
spec_file: docs/specs/fast/fix-2935-amtliche-warnungen-neuanlage.md
spec_sha256: 7e214e70c7c82733de29df99984a80fb1b0e9a2f855165d474fd3fac49aecfd2
spec_frozen_sha256: cb4e585eed34073bff82934f9619b95b45874fef441d620e2db65e4ea00b4a1e
---

# PO-Briefing: fix-2935-amtliche-warnungen-neuanlage

- **Spec:** docs/specs/fast/fix-2935-amtliche-warnungen-neuanlage.md
- **Issue:** #2935
- **Erstellt:** 2026-12-02

## Was gebaut wird

Ein automatischer Staging-Test beweist, dass neue Trips und Orts-Briefings „Amtliche Warnungen“ einheitlich eingeschaltet haben.

## Definition of Done

Der Staging-Test läuft grün: Neuer Trip und neues Orts-Briefing haben Warnungen an, der Wetter-Reiter zeigt „an“, Testdaten sind wieder entfernt.

## Wie geprüft wird

Der Test legt echte Objekte auf Staging an und liest sie zurück; der Zwei-Nutzer-Nachweis bleibt in den bestehenden Go-Tests.

## Kritische Anmerkungen

- Kein Produktcode wird geändert; Fehler gilt laut Prüfung als bereits behoben, entspricht Deinem Auftrag „Stichprobe, dann schließen“.
- Bestands-Trips mit altem Mischzustand werden nicht eigens getestet; die Spec begründet dies nur mit der gemeinsamen Regel.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
