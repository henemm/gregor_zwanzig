---
spec_file: docs/specs/fast/gate_3998_prod_neustart_sperre.md
spec_sha256: e0073a470fcee4c9dadd5f9338ae02e3e8b328b562fb3ba64f3f3c908f1d7ded
spec_frozen_sha256: 6f1f300c1edf6f59fbb17d7db01b326ecad3b71a920495d4ce44ffaab8ccc3ab
---

# PO-Briefing: sperre-prod-neustart

- **Spec:** docs/specs/fast/gate_3998_prod_neustart_sperre.md
- **Issue:** #3998
- **Erstellt:** 2026-12-25

## Was gebaut wird

Ein Tippfehler einer Claude-Sitzung kann die laufenden Gregor-Dienste nicht mehr anhalten oder neu starten; ein Notausweg bleibt.

## Definition of Done

Ein Stopp- oder Neustartbefehl für die Produktion wird vor der Ausführung abgewiesen, Staging und reguläre Auslieferung laufen weiter.

## Wie geprüft wird

Automatische Tests prüfen Blockieren, Durchlassen und Notausweg; Wirkung in frischer Sitzung und bei der nächsten Auslieferung wird erst nachgelagert nachgewiesen.

## Kritische Anmerkungen

- Die Kriterien zu frischer Sitzung und nächster Auslieferung haben keinen automatischen Test, nur nachgelagerte manuelle Abnahme.
- Schutz nur vor Versehen, nicht vor Absicht; Rechte bleiben unverändert (bewusst so entschieden).

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
