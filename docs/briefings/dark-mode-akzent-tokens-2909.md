---
spec_file: docs/specs/fast/dark-mode-akzent-tokens-2909.md
spec_sha256: a727d9efc21f150d300a06e74f2ad0fd79190d34aff092dc29984dcc2cb63ebf
spec_frozen_sha256: 0acc8a882bd1362a1074b2e35e0e03a1ea2fcb8dda80e9a9770b24ccedd05f94
---

# PO-Briefing: dark-mode-akzent-tokens-2909

- **Spec:** docs/specs/fast/dark-mode-akzent-tokens-2909.md
- **Issue:** #2909
- **Erstellt:** 2026-12-26

## Was gebaut wird

Sechs Oberflächen zeigen im Dunkelmodus eine passende dunkle Orange-Tönung statt der festen hellen.

## Sichtbare Änderung

- **Heute:** Seitenleiste, Wegpunkt-Karte, Etappenzeile, Höhenprofil, Anlege-Reiter und Admin-Seite zeigen im Dunkelmodus dieselbe helle orange Tönung wie im Hellmodus.
- **Danach:** Im Dunkelmodus gelten eigene Tönungswerte, zum Beispiel Wegpunkt-Karte aktiv mit 10 statt 5 Prozent Orange. Der Hellmodus bleibt unverändert.
- **Was wegfällt oder schlechter wird:** Nichts.

## Definition of Done

Im Dunkelmodus erscheinen die sechs Stellen mit dunkler Tönung, die Farb-Ratsche hat dafür keine Ausnahmen mehr, und alles ist ausgeliefert.

## Wie geprüft wird

Automatische Tests prüfen Ratsche, Schriftkontrast sowie Hell- und Dunkelwerte; das echte Dunkelmodus-Aussehen prüft nur eine Sichtprüfung auf Staging.

## Kritische Anmerkungen

- Andere Ausnahmen der Ratsche (Scrims, Schatten, Switch) bleiben bestehen; die Liste wird nicht ganz leer, nur für diese sechs Dateien.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
