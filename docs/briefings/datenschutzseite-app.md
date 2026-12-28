---
spec_file: docs/specs/fast/datenschutzseite-app-4133.md
spec_sha256: 96fabb8eda16ea9f1b59b4065cc8e0352fdc264dd69e0977f3f9025f0a254ee9
spec_frozen_sha256: 7a8ccd486ffebd6d7e1dfa79d94c93e4bb09c2d7cf8653912370965f87b120bd
---

# PO-Briefing: datenschutzseite-app

- **Spec:** docs/specs/fast/datenschutzseite-app-4133.md
- **Issue:** #4133
- **Erstellt:** 2026-12-28

## Was gebaut wird

Gregor bekommt eine eigene Datenschutzseite, die jeder ohne Anmeldung in der App öffnen kann.

## Sichtbare Änderung

- **Heute:** „Datenschutz" im Footer und auf der Registrierungsseite öffnet eine fremde Website (henemm.com) in einem neuen Tab.
- **Danach:** Der Link öffnet im selben Tab die App-Seite „Datenschutz" mit sieben Abschnitten (Konto, Planungen, Wetterdaten, Zustellung, Cookies, Weitergabe, Rechte), auf Deutsch oder Englisch. „← Zurück" führt zur Startseite.
- **Was wegfällt oder schlechter wird:** Nichts. Das Impressum bleibt extern.

## Definition of Done

Auf Staging und Produktion ist `/datenschutz` ohne Anmeldung auf Deutsch und Englisch erreichbar, und beide Datenschutz-Links führen dorthin.

## Wie geprüft wird

Automatische Tests prüfen Seite, Sprachen, Zugriffsschutz, Links und Empfängerliste; Aussehen am Handy wird nur per Staging-Browsertest nachgewiesen.

## Kritische Anmerkungen

- Das Abschnitt „Rechte" (AC-6) hat im Testplan keinen ausdrücklich genannten Test; er fällt nur unter „Abschnittsliste".
- Der Wortlaut stammt aus der PO-Vorschau; der bisherige externe Text auf henemm.com bleibt bestehen, sein Verbleib ist ungeklärt.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
