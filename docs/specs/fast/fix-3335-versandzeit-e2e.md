---
entity_id: fix_3335_versandzeit_e2e
type: fast
created: 2026-12-01
status: draft
---

# Mini-Spec: E2E Versandzeit — Hub-Fälle auf den Reiter Zustellung umstellen (Issue #3335)

**Ausgangslage.** `frontend/e2e/versandzeit-stundenwahl.spec.ts` prüft in zwei Hub-Fällen
(„AC-1/AC-2" und „Bug #1379") noch das Feld `[data-testid="versand-abschnitt"] [data-testid="report-morning-time"]`.
Diesen Abschnitt gibt es im Hub seit #2795 nicht mehr; die Briefing-Zeiten stehen im Reiter Zustellung
(`zustellung-morgen-zeit`, ein frei eintippbares Uhrzeitfeld im Viertelstunden-Raster). Die Fälle finden das Feld
nicht und scheitern bzw. prüfen nichts.

Die ursprüngliche Zusicherung von #1379 („24 volle Stunden aus einer Liste") ist durch die freigegebene Spec
`docs/specs/modules/feat_2795_s3b_teil1_zustellung.md` abgelöst (Viertelstunden-Raster, unzulässige Minute →
Inline-Fehler, kein Speichern). Der **Kern** von #1379 bleibt gültig: die Oberfläche bestätigt nie eine Uhrzeit,
die nach dem Neuladen anders dasteht (kein stilles Verfälschen).

## Was ändert sich

- Hub-Fall „AC-1/AC-2" → prüft im Reiter Zustellung (Trip): Morgen-Zeit 09:15 eintippen, Speichern abwarten,
  Neuladen → das Feld zeigt 09:15. Kein `input[type="time"]` mit `report-morning-time` mehr vorhanden.
- Hub-Fall „Bug #1379" → Nutzersicht des Ursprungsfehlers: 05:30 eintippen, Speichern abwarten, Neuladen →
  exakt 05:30 (nicht 05:00). Eine Minute außerhalb des Rasters (05:50) zeigt die Raster-Meldung und wird nie gesendet.
- Selektoren und Helfer aus `s3b2795-zustellung.helpers.ts` (`ZT`, `angezeigteZeit`, `warteAufSpeichern`)
  und `helpers.ts` (`tippeUhrzeit`) werden wiederverwendet; der Hilfscode `optionValues` entfällt, wenn ungenutzt.
- `docs/specs/modules/versandzeit_stundenwahl.md`: Changelog-Vermerk, dass AC-1 (Stundenliste) durch #2795
  abgelöst ist und die Hub-Fälle seit #3335 den Reiter Zustellung prüfen.

## Was darf sich nicht ändern

- Kein Produktcode (Frontend, Go, Python) wird geändert.
- Fall „AC-4" (Anlegen unter /trips/new, bereits in #3332 umgestellt) bleibt unverändert.
- Seed-Trip mit Präfix `E2E-GZ-`, Aufräumen per DELETE wie bisher; nie gegen Produktion.

## Acceptance Criteria

**AC-1:** Given ein Trip mit Morgen-Briefing 07:00 im Hub, When der Nutzer im Reiter Zustellung die Morgen-Zeit 09:15 eintippt, das Speichern abwartet und die Seite neu lädt, Then zeigt das Morgen-Zeitfeld 09:15 und auf der Seite existiert kein altes `versand-abschnitt`-Feld mehr.

**AC-2:** Given derselbe Trip im Reiter Zustellung, When der Nutzer 05:30 eintippt, die Seite die Änderung speichert und neu geladen wird, Then steht dort exakt 05:30 (keine stille Kappung auf 05:00 wie im Ursprungsfehler #1379).

**AC-3:** Given derselbe Trip im Reiter Zustellung, When der Nutzer 05:50 (außerhalb des Viertelstunden-Rasters) eintippt, Then erscheint die Raster-Meldung, kein Speichervorgang sendet 05:50 und nach dem Neuladen steht der zuvor gespeicherte Wert unverändert da.

## Test-Schritte (automatisiert)

1. `cd frontend && npx playwright test e2e/versandzeit-stundenwahl.spec.ts` gegen Staging (in `/e2e-verify`).
2. Gegenprobe: ein Fall muss rot werden, wenn das Feld nach Reload einen anderen Wert zeigt (Mutation im Test-Erwartungswert).

## Inline-Test

- [ ] Die drei umgestellten Fälle in `frontend/e2e/versandzeit-stundenwahl.spec.ts` (AC-1, AC-2, AC-3)
