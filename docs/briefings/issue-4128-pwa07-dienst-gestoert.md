---
spec_file: docs/specs/modules/pwa_dienst_gestoert.md
spec_sha256: 629a03677b7aad5047984a4431a1e9da66765c6055ec7b927ad8b9964fcd87db
spec_frozen_sha256: 3535c5d8ccc5e01ae1dcde5e1a705e1a71fa7868a0e8b68f22c29569cae13bce
---

# PO-Briefing: issue-4128-pwa07-dienst-gestoert

- **Spec:** docs/specs/modules/pwa_dienst_gestoert.md
- **Issue:** #4128
- **Erstellt:** 2026-12-28

## Was gebaut wird

Bei Serverausfall sieht der Nutzer eine verständliche Seite „Dienst gestört“, getrennt von „Kein Netz“, die selbst neu lädt.

## Definition of Done

Bei simuliertem Serverfehler erscheint „Dienst gestört“ statt der Webserver-Fehlerseite, ohne Netz „Kein Netz“, und die Seite lädt bei Erholung selbst neu.

## Wie geprüft wird

Unit-Tests für die Entscheidungslogik und Browser-Tests für alle zehn Kriterien; Browser-Läufe nur in CI/Staging, nicht auf dem MacBook.

## Kritische Anmerkungen

- Neben der Störungsseite werden auch „Kein Netz“-Text und App-interne Fehlerseite umgebaut; vom Titel gedeckt, aber mehr als der Issue-Text nennt.
- Umfang überschreitet die Grenze (9 Dateien); in zwei Lieferungen geteilt, Issue schließt erst nach Teil 2.
- Bricht die Verbindung ganz ab, statt Fehler zu liefern, erscheint weiter „Kein Netz“ (dokumentierte Grenze).

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
