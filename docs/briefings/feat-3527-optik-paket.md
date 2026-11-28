---
spec_file: docs/specs/modules/feat_3527_optik_paket.md
spec_sha256: fb274233d6bdc28adc5f43918318a7fca3cd7b0219fe16c1178cbfcb8ffce42e
spec_frozen_sha256: 238f8082d801cdce4a7d743b7d8fb45e747f07bf2fb3245bf80c2b51930d48a3
---

# PO-Briefing: feat-3527-optik-paket

- **Spec:** docs/specs/modules/feat_3527_optik_paket.md
- **Issue:** #3527 (zusammen mit #3528, #3529, #3530)
- **Erstellt:** 2026-11-28

## Was gebaut wird

Etappen-, Wetter-, Kopf- und Zustellungsseiten sehen am Computer und Handy dem Mockup ähnlicher, Rest wird als Freigabe begründet.

## Definition of Done

Der Bildprüfer meldet auf Staging jede gelistete Abweichung als gleich oder als Freigabe mit Spec-Stelle, und die Tests sind grün.

## Wie geprüft wird

Automatische Tests prüfen Texte und Maße einzeln; das Gesamtbild belegt nur der Bildprüfer auf Staging, also Augenschein, nicht Messung.

## Kritische Anmerkungen

- Statt Umbau bleiben bewusst: Handy-Etappenkarten, Ziehgriff, Ampel-Gelb und -Felderteilung, Dringlichkeit „–“, Oberzeile „ORTE“. Alles bestehende Entscheide.
- Zustellung-Überschrift am Handy wird einzeilig wie im Mockup; das Ticket beschreibt „zweizeilig“ nur als Ist-Zustand.
- Sonnenstunden-Farbe wird erst auf Staging geprüft; nur bei Codefehler gibt es eine Korrektur.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
