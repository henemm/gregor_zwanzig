---
spec_file: docs/specs/fast/schwelle-plausibilitaet-4041.md
spec_sha256: 2fc663b703dcf6477dc57033d34e192bef840760f44fcafde10076000f7b1d79
spec_frozen_sha256: 8efdf52e0f9cad9712f7a5dff939294a81dfc953471119b36573752ecce034ab
---

# PO-Briefing: schwelle-plausibilitaet-4041

- **Spec:** docs/specs/fast/schwelle-plausibilitaet-4041.md
- **Issue:** #4041
- **Erstellt:** 2026-12-26

## Was gebaut wird

Die Grenzen für unplausible Wetterwerte stehen künftig zentral im Katalog; die Warnungen bleiben gleich.

## Definition of Done

Dieselben Werte lösen dieselben Warnungen aus, die Ausnahmeliste ist um 16 kürzer und alles läuft in Produktion.

## Wie geprüft wird

Tests belegen gleiche Warnungen und Grenzverhalten, nicht aber, ob die bisherigen Grenzwerte fachlich sinnvoll sind.

## Kritische Anmerkungen

- Ticket nennt 15 Funde, gebaut werden 16: Temperatur wird zweimal geprüft.
- Acht weitere feste Zahlen derselben Datei (Wettersymbol, Wolkenbild) bleiben bewusst bestehen.
- Für unlesbare Zahlenwerte verspricht die Spec gleiches Verhalten, aber kein Abnahmekriterium nennt sie.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
