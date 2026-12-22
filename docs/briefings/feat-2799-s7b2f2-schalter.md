---
spec_file: docs/specs/modules/feat_2799_s7b2f2a_absolut_mail.md
spec_sha256: 0fa11c221066bdbfea4a4159f3c618bad2aa4d95f75c8a4c810c50c6360d0cea
spec_frozen_sha256: 5720bc8b673564645e348077fdea0725ac08932f78971cc9cb23041e788de6f6
---

# PO-Briefing: feat-2799-s7b2f2-schalter

- **Spec:** docs/specs/modules/feat_2799_s7b2f2a_absolut_mail.md
- **Issue:** #3923
- **Erstellt:** 2026-12-21

## Was gebaut wird

Trip-Mail und Ausblick zeigen Nullgrad- und Schneefallgrenze immer als Höhe über Meer, gefärbt nach der Etappen-Höchststelle.

## Definition of Done

Bei ausgeschaltetem Schalter sieht die Mail unverändert aus; bei simuliert eingeschaltetem zeigt sie absolute Werte in Deutsch und Englisch.

## Wie geprüft wird

Echte Mail-Renderings prüfen Text und Farbe in beiden Sprachen; die Wirkung bei eingeschaltetem Schalter prüft erst der letzte Teilschritt auf Staging.

## Kritische Anmerkungen

- Neu ist eine Schneefallgrenze-Pille in der Mail; sie erscheint erst, wenn der Schalter später eingeschaltet wird.
- Ohne Bezugshöhe ist der Wert ungefärbt und ohne Hinweis; "nicht bewertet" erkennt man nur an fehlender Farbe.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
