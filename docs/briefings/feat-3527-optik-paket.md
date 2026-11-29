---
spec_file: docs/specs/modules/feat_3527_optik_paket.md
spec_sha256: 988383d100194983012dbb1329eedd502b635922734e586c65c54d5fbc042e95
spec_frozen_sha256: 54d9f4dd895415f140fa92a2f3140ceb7ebffb54f951ef9e6bf9558c4845bc35
---

# PO-Briefing: feat-3527-optik-paket

- **Spec:** docs/specs/modules/feat_3527_optik_paket.md
- **Issue:** #3527 (zusammen mit #3528, #3529, #3530)
- **Erstellt:** 2026-11-29

## Was gebaut wird

Etappen-, Wetter-, Kopf- und Zustellungsseiten sehen am Computer und Handy dem Mockup ähnlicher, Rest wird als Freigabe begründet.

## Definition of Done

Der Bildprüfer meldet auf Staging jede gelistete Abweichung als gleich oder als Freigabe mit Spec-Stelle, und die Tests sind grün.

## Wie geprüft wird

Automatische Tests prüfen Texte und Maße einzeln; das Gesamtbild belegt nur der Bildprüfer auf Staging, also Augenschein, nicht Messung.

## Kritische Anmerkungen

- Statt Umbau bleiben bewusst: Handy-Etappenkarten, Ziehgriff, Ampel-Gelb und -Felderteilung, Dringlichkeit „–“, Oberzeile „ORTE“, Chip-Zeilenabstand 18px (Touch-Ziele).
- Neu: Tempo-Eingabe akzeptiert „4,5“ und „4.5“, ungültige Werte werden verworfen; Handy-Tempo-Felder stehen nebeneinander.
- Sonnenstunden-Farbe wird erst auf Staging geprüft; nur bei Codefehler gibt es eine Korrektur.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
