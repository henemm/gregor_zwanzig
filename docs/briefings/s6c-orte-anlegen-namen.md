---
spec_file: docs/specs/modules/feat_3639_orte_namen_oberflaeche.md
spec_sha256: d813f9908597f14983ba74ac8722a5e415434e32778d97ab05aada21d0e0441e
spec_frozen_sha256: 685dc52aca6a74456fa2d112ff7f354c32d07d0dbeb5948d1eb6346f6e602640
---

# PO-Briefing: s6c-orte-anlegen-namen

- **Spec:** docs/specs/modules/feat_3639_orte_namen_oberflaeche.md
- **Issue:** #3639
- **Erstellt:** 2026-12-01

## Was gebaut wird

Menü, Orte-Liste, Archiv, Startseite und Anlege-Assistent nennen den Bereich einheitlich „Orte“ statt „Vergleich“, auf Deutsch und Englisch.

## Definition of Done

In beiden Sprachen steht in diesen Oberflächen nirgends mehr „Vergleich“; stattdessen „Orte“ bzw. „Orte-Abo“, und die Frontend-Tests sind grün.

## Wie geprüft wird

Automatische Tests rendern die echten Bildschirme in DE und EN und prüfen die neuen Texte; Hilfetexte sind nicht abgedeckt.

## Kritische Anmerkungen

- Hilfe- und Erklärtexte mit „Ortsvergleich“ bleiben bewusst alt; der Bereichsname ist danach noch nicht überall einheitlich.
- Ursprungsanfrage nur über Kontext-Dokument geprüft, Issue-Wortlaut selbst lag nicht vor.
- Erster Anlege-Reiter heißt künftig „Name“ statt „Vergleich“; das ist eine Umdeutung, keine reine Umbenennung.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
