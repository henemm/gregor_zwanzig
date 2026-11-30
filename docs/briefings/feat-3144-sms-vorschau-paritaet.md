---
spec_file: docs/specs/modules/feat_3144_sms_vorschau_paritaet.md
spec_sha256: c02469cf9a9760a81cc7ae577170cab3c499ebeb89c59dbe4f8006312e0faf62
spec_frozen_sha256: 7854b0ab66fc3a288f2ad1b7e90825a74f103b3c7dc6f321a503d4eb558672f5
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
