---
spec_file: docs/specs/fast/fix-3953-ausgefallener-abschnitt.md
spec_sha256: 1e7c2553f8eb7f301f5e5d332484f6ed620ee57aa36b8b6fbca5bfad30f9f23b
spec_frozen_sha256: 804e03a48d250d0e5149d36626ffff451282e54007da4126fa278be1151cff52
---

# PO-Briefing: fix-3953-ausgefallener-abschnitt

- **Spec:** docs/specs/fast/fix-3953-ausgefallener-abschnitt.md
- **Issue:** #3953
- **Erstellt:** 2026-12-24

## Was gebaut wird

Nach einem gescheiterten Wetterabruf wird der betroffene Abschnitt weiter überwacht und gemeldet.

## Sichtbare Änderung

- **Heute:** Scheitert der Abruf fürs Ziel, während ein anderer Abschnitt alarmiert, bleibt das Ziel bis zum nächsten Briefing stumm.
- **Danach:** Beispiel: Briefing um 12:00, Abruf fürs Ziel scheitert. Klappt er wieder und bringt −9 °C Nachtfrost, kommt der Alarm, mit Vergleichsstand 12:00.
- **Was wegfällt oder schlechter wird:** Es verschwindet nichts. Meldet ein Alarm mehrere Abschnitte, steht nur die älteste Vergleichszeit da.

## Definition of Done

Nach gescheitertem Abruf am Ziel kommt später der Frostalarm auf allen vier Kanälen an, auch im Live-System.

## Wie geprüft wird

Automatische Tests stellen den Ausfall nach und prüfen Alarme, Uhrzeiten und Nutzertrennung, auch im Orts-Vergleich.

## Kritische Anmerkungen

- Bei mehreren gemeldeten Abschnitten wirkt die eine Vergleichszeit für jüngere Abschnitte zu alt.
- Ein ausgefallener Abschnitt kann gegen einen über vier Stunden alten Stand verglichen werden.
- Fällt der Abruf dauerhaft aus, bleibt der Abschnitt weiterhin unbewertet.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
