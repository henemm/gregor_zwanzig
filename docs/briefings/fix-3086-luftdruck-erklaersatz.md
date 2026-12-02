---
spec_file: docs/specs/modules/fix_3086_luftdruck_erklaersatz.md
spec_sha256: d39d5f5b8205ed5bd320096ec1cd706e977e0ac86020d1fd34b9d5da35598486
spec_frozen_sha256: 6c8f6473062b5be3f50a182947f8e8b4a2a12be88e56d60af95c81c2ac816c51
---

# PO-Briefing: fix-3086-luftdruck-erklaersatz

- **Spec:** docs/specs/modules/fix_3086_luftdruck_erklaersatz.md
- **Issue:** #3086
- **Erstellt:** 2026-12-02

## Was gebaut wird

Die Luftdruck-Zeile im Reiter Wetter erklärt sich ohne Widerspruch: Vorbote, keine Ampel, kein Alarm.

## Definition of Done

Luftdruck zeigt in Trip und Orte, Deutsch und Englisch, den neuen Satz ohne „gefärbt“; die anderen Vorboten zeigen unverändert ihren bisherigen Satz.

## Wie geprüft wird

Tests rendern die echte Zeile mit echten Metrik-Eigenschaften und prüfen Wortlaut und Katalog-Gleichstand; Gesamteindruck am Bildschirm bleibt ungeprüft.

## Kritische Anmerkungen

- Test Plan ordnet die Tests den sechs Kriterien nicht einzeln zu; AC-3 bis AC-6 sind nur indirekt als abgedeckt erkennbar.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
