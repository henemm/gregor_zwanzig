---
spec_file: docs/specs/fast/fix-3968-alarm-stunde-im-abschnitt.md
spec_sha256: 4ff0f9b5526e9018f98006e4a6c65a54b81b8c4967c0618542415d80612845ed
spec_frozen_sha256: bec7d59db73aea2bc3708a4ba2f2d3b5299ec21b04655828da6e5d442ba4f062
---

# PO-Briefing: fix-3968-alarm-stunde-im-abschnitt

- **Spec:** docs/specs/fast/fix-3968-alarm-stunde-im-abschnitt.md
- **Issue:** #3968
- **Erstellt:** 2026-12-25

## Was gebaut wird

Alarm-Nachrichten nennen als stärkste Stunde nur noch eine Uhrzeit innerhalb des Abschnitts beziehungsweise des Tagesfensters.

## Sichtbare Änderung

- **Heute:** Der Alarm nennt eine stärkste Stunde, die außerhalb des Abschnitts liegen kann, etwa 01:00 bei einem Abschnitt von 14:48 bis 16:48.
- **Danach:** Die genannte Stunde liegt im Abschnitt, bei Orten im Tagesfenster, zum Beispiel 15:00.
- **Was wegfällt oder schlechter wird:** Nichts.

## Definition of Done

Die stärkste Stunde im Alarm liegt immer im Abschnitt oder Tagesfenster; neue Tests laufen erst rot, dann grün, Auslieferung bis Produktion.

## Wie geprüft wird

Vier Tests prüfen die Ereigniszeit für Trip, Orte und beide Aufrufer, nicht aber den fertigen Text je Kanal.

## Kritische Anmerkungen

- Die Kanäle (E-Mail, Telegram usw.) werden nicht einzeln getestet; die Spec stützt sich darauf, dass die Zeit vor der Aufteilung entsteht.
- Der Orte-Vergleich wird nur auf Logik-Ebene getestet, nicht über den echten Einstieg.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
