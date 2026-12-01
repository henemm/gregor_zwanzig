---
spec_file: docs/specs/modules/env_sammel_waechter_3582.md
spec_sha256: 8ee9b99fbf718d4ab06730756a31456526514785fb09a2a777884300367648d5
spec_frozen_sha256: 982c40f1424158306766b6d551de8952b3b87dbb341499af10acc4d096b01125
---

# PO-Briefing: fix-3582-test-env-leck

- **Spec:** docs/specs/modules/env_sammel_waechter_3582.md
- **Issue:** #3582
- **Erstellt:** 2026-12-01

## Was gebaut wird

Testläufe werden stabil: Umgebungseinstellungen einzelner Testdateien beeinflussen andere Tests nicht mehr, zwei langsame Tests erhalten mehr Zeit.

## Definition of Done

Der vollständige Offline-Testlauf ist grün, die vier bisher wackelnden Tests bestehen auch im Volllauf, und alle sechs CI-Prüfungen sind grün.

## Wie geprüft wird

Echte Testläufe mit Sondermodulen belegen die Isolierung samt Gegenprobe ohne Schutz; das ursprüngliche Server-Leck selbst ist auf dem Mac nicht nachstellbar.

## Kritische Anmerkungen

- Ursache ist nur über Nachbildung belegt; die echte Server-Konfiguration fehlt lokal, Bestätigung erst im Volllauf. Information, keine Entscheidung.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
