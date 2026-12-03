---
spec_file: docs/specs/modules/feat_3144_sms_vorschau_paritaet.md
spec_sha256: 9b8f99b7d7b34ad9262db04a789c67c977eff464830a6cee078fdacd735c1c9e
spec_frozen_sha256: 4d0bd98862306a4004d00a33ff95509a6133e524cb55e3faa9f3871e55f837d2
---

# PO-Briefing: feat-3144-sms-vorschau-paritaet

- **Spec:** docs/specs/modules/feat_3144_sms_vorschau_paritaet.md
- **Issue:** #3144
- **Erstellt:** 2026-11-30

## Was gebaut wird

Die SMS-Vorschau zeigt jetzt genau die SMS, die wirklich zugestellt wird: mit amtlichen Warnungen, mit Datenlücken-Hinweis, mit Nachtwetter und mit dem Ersatz beim Test-Versand.

## Definition of Done

Für denselben Trip sind Vorschau-SMS und zugestellte SMS Zeichen für Zeichen gleich; bei ausgefallener Warnquelle steht in beiden derselbe Ausfall-Hinweis und nie eine Entwarnung.

## Wie geprüft wird

Tests bauen Vorschau und Versand über die echten Wege und vergleichen beide SMS, auch mit zwei verschiedenen Nutzern; der Warnabruf ist dabei ein netzfreier Ersatz, ein Live-Abruf ist nicht Teil der Tests.

## Kritische Anmerkungen

- Jede Vorschau macht einen zusätzlichen Wetterabruf für das Nachtwetter, dazu Abrufe der Warnquellen.
- Der Warnabruf wurde nur mit einem Ersatz getestet, nicht gegen die echten Warnquellen.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
