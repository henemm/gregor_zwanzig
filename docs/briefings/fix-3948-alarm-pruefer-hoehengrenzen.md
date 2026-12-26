---
spec_file: docs/specs/fast/fix-3948-alarm-pruefer-hoehengrenzen.md
spec_sha256: 206481d13466d2ff3456b0f088a1df3583a911cffb771d7e578d55a64b855dbd
spec_frozen_sha256: 34328950c309967b8d322c5b0019cbc8744348ab060a1f3564f0bd7f4b7223a7
---

# PO-Briefing: fix-3948-alarm-pruefer-hoehengrenzen

- **Spec:** docs/specs/fast/fix-3948-alarm-pruefer-hoehengrenzen.md
- **Issue:** #3948
- **Erstellt:** 2026-12-26

## Was gebaut wird

Der Prüfer für Alarm-Mails erkennt bei Nullgrad- und Schneefallgrenze falsche Einheiten und die Höhe einer falschen Etappe.

## Definition of Done

Eine Alarm-Mail mit „km“ oder „°C“ statt „m“ oder mit der Höhe der morgigen Etappe fällt beim Prüfer durch.

## Wie geprüft wird

Neue Tests verfälschen echt erzeugte Mails und müssen rot melden; die Mails ohne Verfälschung und die bisherigen Prüfer-Tests bleiben grün.

## Kritische Anmerkungen

- „Stufe off“ aus dem Ticket entfällt bewusst, weil alte Stufen seit #3960/#3964 nichts mehr bewirken; im Ticket kommentiert.
- Hat keine Etappe das Datum der Mail, darf weiter jede Etappenhöhe passen; das ist eine bewusste Lockerung.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
