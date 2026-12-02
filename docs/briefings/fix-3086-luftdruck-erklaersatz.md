---
spec_file: docs/specs/modules/fix_3086_luftdruck_erklaersatz.md
spec_sha256: 90daed21b2d791f6097f98ef31999f4a0021e146c82fed94d7a371ec27919312
spec_frozen_sha256: 8f3968c6dca2ae8c32d9aeec5a68a948b8119b37551f375ecf9c3e2b83719c76
---

# PO-Briefing: fix-3086-luftdruck-erklaersatz

- **Spec:** docs/specs/modules/fix_3086_luftdruck_erklaersatz.md
- **Issue:** #3086
- **Erstellt:** 2026-11-30

## Was gebaut wird

Die Luftdruck-Zeile im Wetter-Reiter zeigt einen widerspruchsfreien Erklärsatz, auf Deutsch und Englisch.

## Definition of Done

Luftdruck zeigt in Trip und Orten in beiden Sprachen den neuen Satz; die anderen Vorboten behalten ihren bisherigen Satz.

## Wie geprüft wird

Ein Test zeigt die echte Zeile mit echten Metrikdaten und prüft Satztext, beide Sprachen und unveränderte Nachbarzeilen, nicht aber die Optik.

## Kritische Anmerkungen

- Issue #3086 war nicht abrufbar; Abgleich nur mit dem Kontext-Dokument, nicht mit dem Originaltext.
- Der Satz verweist zusätzlich auf „Was steht wo“ für Roh oder Einfach; das ist Formulierung der Spec, kein Ticket-Wortlaut.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
