---
spec_file: docs/specs/modules/ausnahmeliste_frontend_null_scheibe_a.md
spec_sha256: 7ad7ffe9ee41f515d82cd654f8477117e62abea4c38842ac4ecaf6cc51a89168
spec_frozen_sha256: 50f0dc75fb54b49f23c695e7b0c295c4f96b1bb179ef4ba792726c0987183f95
---

# PO-Briefing: ausnahmeliste-frontend-null

- **Spec:** docs/specs/modules/ausnahmeliste_frontend_null_scheibe_a.md
- **Issue:** #4020
- **Erstellt:** 2026-12-27

## Was gebaut wird

Ungenutzter Metrik-Altcode im Frontend wird gelöscht und die Ausnahmeliste von 71 auf 57 gesenkt.

## Definition of Done

Der Prüfscanner meldet in den fünf Dateien nur noch die erwarteten Funde, die Liste steht auf 57, Staging-Prüfung von Trip-Detail und Konto-Seite besteht.

## Wie geprüft wird

Ratsche-, Frontend- und neue Konto-Seiten-Tests sowie Staging-Prüfung weisen unveränderte Funktion nach; die Scanner-Zahlen sind bisher nur hergeleitet, nicht gemessen.

## Kritische Anmerkungen

- Nur 14 von 35 Funden werden beseitigt; "auf null" erreicht erst Scheibe C, #4020 bleibt offen.
- Einzige sichtbare Änderung: Fällt die Vorlagen-Schnittstelle aus, zeigt die Konto-Seite keine eingebauten Vorlagen mehr.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
