---
spec_file: docs/specs/modules/feat_3712_trip_telegram_achtung.md
spec_sha256: 322d79ce053705b97ae37dcbdce42041072ecb96810b5b11f9f4b3df0054b997
spec_frozen_sha256: 7e0d0f1314be08129fb30bf82504ca714c12506625ec2d9c56f1097e5fd1bc9b
---

# PO-Briefing: feat-3712-trip-telegram-achtung

- **Spec:** docs/specs/modules/feat_3712_trip_telegram_achtung.md
- **Issue:** #3712
- **Erstellt:** 2026-12-04

## Was gebaut wird

Die erste Telegram-Nachricht eines Trips zeigt oben „Achtung“ mit den schlimmsten Werten oder „nichts Auffälliges“, darunter je Wert eine Zeile.

## Definition of Done

Ein echt zugestelltes Trip-Telegram auf Staging zeigt Achtung oder Haken, eine Zeile je Wert, aufklappbare Datenhinweise, Ausblick als Tabelle.

## Wie geprüft wird

16 Tests mit echtem Renderer prüfen Aufbau, Zahlengleichheit zur SMS und Nutzertrennung; wie es in Telegram aussieht, zeigt nur die Staging-Prüfung.

## Kritische Anmerkungen

- Route-Zeile, Segment-Zeitfenster und Wegfall der Aktionen-Nachricht aus dem gezeigten Konzept fehlen bewusst; Ihr Konzeptbild weicht dort ab.
- Das Staging-Prüfwerkzeug muss mitgeändert werden und braucht Ihr override; sonst ist keine Auslieferung möglich.

## Freigabe-Frage

Erlauben Sie die nötige Änderung am Staging-Prüfwerkzeug im selben Auslieferungsschritt wie die neue Nachricht?

## Ampel

Ampel: rot
