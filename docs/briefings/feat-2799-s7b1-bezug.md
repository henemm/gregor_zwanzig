---
spec_file: docs/specs/modules/feat_2799_s7b1a_bezug.md
spec_sha256: acbaa1be7b28de40199c7a67d097bbe234efb452c757d49586056849c4563594
spec_frozen_sha256: 699e99a836f9db194ffe71ce85fea0c821769cbf24654b4e3a6ccc148fbfde92
---

# PO-Briefing: feat-2799-s7b1-bezug

- **Spec:** docs/specs/modules/feat_2799_s7b1a_bezug.md
- **Issue:** #2799
- **Erstellt:** 2026-12-01

## Was gebaut wird

Unsichtbarer Vorbau: Nullgrad- und Schneefallgrenze werden künftig auf die Höhe der Etappe bezogen, im Trip-Briefing bereits durchgereicht.

## Definition of Done

Alle Briefings in E-Mail, Telegram, SMS und Premium-SMS sind unverändert, und die Umrechnung der Grenzen auf absolute Höhen ist nachgewiesen.

## Wie geprüft wird

Tests prüfen die Höhenumrechnung und die Durchreichung an Telegram und Mail sowie unveränderte Ausgaben; sichtbare Wirkung kommt erst mit späterer Aktivierung.

## Kritische Anmerkungen

- Durchreichung weicht technisch von der Gesamt-Spec ab (Pflicht- statt optionaler Parameter); für Nutzer ohne Auswirkung.
- Trip-Mail Klartext, Kompakt und Orte folgen erst im Folgeteil; bis dahin ohne Wirkung.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
