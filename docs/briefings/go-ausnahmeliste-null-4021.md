---
spec_file: docs/specs/fast/go-ausnahmeliste-null-4021.md
spec_sha256: 3ee15d537d10ba91927479bf4424d873900041187c9fea620011fe13cfe55e11
spec_frozen_sha256: f1e21ed4150a5bc6c76b9fb3d658f55684ac2edf4f5c8062a4a66c95ca17d989
---

# PO-Briefing: go-ausnahmeliste-null-4021

- **Spec:** docs/specs/fast/go-ausnahmeliste-null-4021.md
- **Issue:** #4021
- **Erstellt:** 2026-12-27

## Was gebaut wird

Der Server pflegt keine eigenen Angaben zu Wettergrößen mehr; für Nutzer ändert sich nichts.

## Definition of Done

Die automatische Prüfung meldet keine Server-Ausnahme mehr, und auf der Testumgebung funktionieren Wetterabruf und Speichern einer Alarm-Einstellung.

## Wie geprüft wird

Tests belegen unverändertes Verhalten und melden veraltete Kopien; die Testumgebung wird erst nach dem Einspielen geprüft.

## Kritische Anmerkungen

- Nicht alles kommt aus dem zentralen Katalog; manche Angaben stammen aus anderen Stellen im Wetterkern.
- Der Wetterkern wird dafür geringfügig ergänzt, obwohl sein Umbau nicht Teil dieses Tickets ist.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
