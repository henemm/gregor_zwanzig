---
spec_file: docs/specs/modules/fix_3834_ensemble_kontingent.md
spec_sha256: e5948a7b3db27f6f9762a7d62e485a808ec41105dfc48c1e4197421bac7f360f
spec_frozen_sha256: ffbbec3522f3c0521269df99f4500093310feeefc3e72a00dbf6bfb6f360f372
---

# PO-Briefing: ensemble-kontingent-3834

- **Spec:** docs/specs/modules/fix_3834_ensemble_kontingent.md
- **Issue:** #3834
- **Erstellt:** 2026-12-12

## Was gebaut wird

Gregor ruft Ensemble-Wetterdaten seltener ab und pausiert bei erschöpftem Tageskontingent, damit Spread und Gewitteranteil nicht mehr ausfallen.

## Definition of Done

Auf Staging sinken die Ensemble-Abrufe von bis zu 386 auf etwa 60 bis 110 je Tag, mit höchstens einem Abbruch je Pause.

## Wie geprüft wird

Automatische Tests gegen einen lokalen Ersatzserver belegen Zwischenspeicher, Pause und Testsperre; die echte Tageszahl wird nur auf Staging gemessen.

## Kritische Anmerkungen

- Staging nutzt weiter dasselbe Kontingent wie Prod (nur gesenkt, nicht getrennt); bezahlter Schlüssel bleibt Rückfallebene.
- Die Meldung „Gregor bremst sich selbst“ kommt erst mit henemm-infra#648, nicht in dieser Änderung.
- Tageslimit-Erkennung beruht auf einem ungeprüften Antworttext; sonst greift nur 15 Minuten Pause.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
