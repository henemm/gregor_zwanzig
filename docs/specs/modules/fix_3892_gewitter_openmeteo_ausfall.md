---
entity_id: fix_3892_gewitter_openmeteo_ausfall
type: bugfix
created: 2026-12-16
updated: 2026-12-16
status: implemented
workflow: gewitter-bei-openmeteo-ausfall-3892
supersedes: []
version: "1.0"
tags: [openmeteo, thunder, totalausfall, enrichment, fail-soft]
---

# Gewitterdaten auch bei Komplettausfall von Open-Meteo (#3892)

## Approval

- [ ] Approved

## Purpose

Fällt Open-Meteo komplett aus und liefert `de_direct` oder `fr_direct` die Grundvorhersage, fragt Gregor die Gewittersignale bisher nicht oder nur halb ab: Werte, Ersatzquelle, Journalzeile und der Hinweis „Gewitterdaten fehlen“ bleiben still aus. Künftig läuft der gemeinsame Gewitter-Anschluss auch in diesem Fall vollständig, sodass Werte kommen oder der Hinweis aus #3879 erscheint (Issue #3892, Refs #3879).

## Source

- **File:** `src/providers/openmeteo.py`
- **Identifier:** `OpenMeteoProvider.fetch_forecast` (Totalausfall-Weiche, Zeilen 1221-1251), `_abschliessen`, `_enrich_thunder`
- **Gegenstelle (unverändert):** `src/providers/thunder_enrichment.py` `enrich_thunder`, `_fetch_lightning_density`, `_fetch_primaerquelle`

## Estimated Scope

- **LoC:** ca. 15 App-Code (zusätzlich Testcode)
- **Files:** 3
- **Effort:** low

> **Schicht:** reiner Python-Core (`src/providers/`); kein Frontend, keine Go-API.
>
> **Querschnitt:**
> - Trip/Ortsvergleich-Teilung: nicht betroffen; der Abruf liegt im gemeinsamen Wetterabruf, Trip, Ortsvergleich und Alarme lesen dieselbe Reihe; keine neue UI-Komponente.
> - Mandantentrennung: keine Nutzerdaten, nur Wetterabruf je Ort.
> - Kanäle: Gewitterwerte kommen in allen vier Kanälen an (dieselbe Zeitreihe, ADR-0095). Der Hinweistext erscheint wie seit #3879 in E-Mail, Telegram-Langform und Orte-Bericht; SMS, Premium-SMS und Telegram-Kurzform bleiben ohne Hinweistext (bestehende Regel, #3879 AC-8).

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `providers.thunder_enrichment.enrich_thunder` | function | gemeinsamer Anschluss; Parameter `bereits_befragt` bleibt unverändert bestehen |
| `providers.thunder_routing` (`thunder_providers_for`, `thunder_vertretung_for`) | module | Zuständigkeit und Vertretung (`de_direct` → `eu_direct`, `fr_direct` → `eu_direct`) |
| `providers.region_routing.direct_provider_for` | function | wählt den Direktanbieter der Grundvorhersage |
| `providers.enrichment_health` | module | Journalzeilen (`ok`, `fallback`, `unavailable`) |
| `output.renderers.fallback_notice` | module | Hinweistexte aus #3879, unverändert |
| `tests/helpers/gewitterquellen.py` | test helper | lokale HTTP-Server für `de`, `eu`, `fr` (`gewitterdienste`, `journal`, `vorhersage`) |
| `tests/tdd/test_issue_1141_cross_provider_fallback.py` | test | Naht `_total_outage_seam` (Open-Meteo 503) |
| ADR-0018, ADR-0047, ADR-0140 | adr | Ausfälle nicht kaschieren, Vertretungsregel, Ausfallmeldung |

## Implementation Details

**Ursache (am Code bestätigt):** `openmeteo.py:1243-1245` übergibt `bereits_befragt=direct_name` mit der Annahme, der Direktanbieter habe seine Reihe selbst um Gewittersignale angereichert. Das stimmt für `de_direct` nie (`dwd.py` `fetch_forecast` fragt keine Gewittersignale) und für `fr_direct` nur, wenn der eigene Abruf gelang (`meteofrance.py` `fetch_forecast` schluckt `ThunderSourceUnavailableError`). `thunder_enrichment._fetch_lightning_density` (Zeile 628) überspringt deshalb die Primärquelle mit Namensgleichheit samt Abruf, Vertretung (Zeile 550), Journal und Ausfallmarkierung.

**Gewählte Variante A:** In `src/providers/openmeteo.py` wird an der Totalausfall-Stelle `bereits_befragt` nicht mehr übergeben. Dadurch entfällt das dann ungenutzte Durchreichen: Parameter `bereits_befragt` aus `_abschliessen` und `_enrich_thunder` sowie das Argument im Aufruf `enrich_thunder(...)` werden entfernt; Kommentar an der Weiche entsprechend angepasst. `enrich_thunder(bereits_befragt=…)` selbst bleibt (Vertrag des Anschlusses, von mehreren Tests genutzt, kein Drive-by-Umbau). Gegen doppelten Abruf schützt weiter der Füll-Wächter `_primaerquelle_bereits_gefuellt`: hat `fr_direct` selbst geliefert, wird nicht nochmals abgefragt.

**Verworfene Varianten:**
- **B (`fr_direct` reichert nicht mehr selbst an):** kein Zweitversuch bei totem `fr_direct`, aber der Rohwert `hail_potential_mf` entfiele, und die freigegebenen Aussagen aus #1457 S2a AC-5 und #1507 S5c AC-2 kippten; 2 Dateien plus Umbau bestehender Tests.
- **C (`fr_direct` meldet den eigenen Ausfall, dann direkt `eu_direct`):** 3 Dateien und ein neues Meta-Feld; schafft einen zweiten Vertretungsweg neben dem gemeinsamen Anschluss (ADR-0047 verlangt EINEN).

**Tests:** neue Datei `tests/unit/test_gewitter_bei_openmeteo_ausfall.py`; echte Anbieter gegen lokale HTTP-Server (`gewitterdienste`, `_total_outage_seam`), Open-Meteo antwortet 503, keine Mocks.

**Bestandstests:** `tests/tdd/test_dwd_direct_fallback.py` und `tests/tdd/test_issue_1141_cross_provider_fallback.py` enthalten Totalausfall-Tests, die künftig auch die Gewitterquelle anfragen. Vor dem Ausliefern gezielt laufen lassen und auf fehlende lokale Server achten. Kein Volllauf, solange #3891 oder #3884 läuft (`uv run pytest` immer mit benannten Dateien).

## Expected Behavior

- **Input:** Vorhersageabruf für einen Ort, bei dem Open-Meteo vollständig ausfällt (alle Modelle 5xx/Timeout) und `direct_provider_for` einen Direktanbieter nennt.
- **Output:** Grundvorhersage vom Direktanbieter, vollständig; Gewittersignale wie im Regelbetrieb (Primärquelle, bei Ausfall Vertretung, bei Doppelausfall Hinweis „Gewitterdaten fehlen“).
- **Side effects:** Journalzeilen `thunder` (`ok` / `fallback` / `unavailable`); zusätzliche Netzabrufe an die Gewitterquelle bei Totalausfall.

## Scope

**Enthalten:** Totalausfall-Weiche in `openmeteo.py`; Known Limitation in `fix_3879_dwd_totalausfall.md` als behoben markieren.

**Nicht enthalten:** Änderungen an `dwd.py`, `meteofrance.py`, `thunder_enrichment.py`, Hinweistexten; `at_direct` und Straßburg (Grund `de_direct`, Gewitter `fr_direct`) werden schon heute abgefragt (Gegenprobe).

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/providers/openmeteo.py` | MODIFY | `bereits_befragt` an der Ausfallstelle entfernt, Durchreichen in `_abschliessen`/`_enrich_thunder` entfällt (unter 25 Zeilen) |
| `tests/unit/test_gewitter_bei_openmeteo_ausfall.py` | CREATE | sechs Ausfallfälle, Hängefall, Gegenproben |
| `docs/specs/modules/fix_3879_dwd_totalausfall.md` | MODIFY | Known Limitation „Open-Meteo komplett tot“ als behoben (#3892) markieren |

## Test Plan

### Automated Tests (TDD RED)

- [ ] Test 1: GIVEN Open-Meteo 503, Berlin, `de` liefert WHEN die Vorhersage geholt wird THEN stehen Gewitterwerte (22 Stunden) in der Reihe, das Journal hat `thunder` / `ok`, kein Ausfallhinweis
- [ ] Test 2: GIVEN Open-Meteo 503, Berlin, `de` tot, `eu` liefert WHEN abgerufen wird THEN stammen die Werte aus `eu`, Journal `fallback`, `fallback_metrics` gesetzt, Ersatzquellen-Hinweis in den Ausgaben
- [ ] Test 3: GIVEN Open-Meteo 503, Berlin und Korsika, jeweils beide Gewitterquellen tot WHEN abgerufen wird THEN `thunder_unavailable` gesetzt, Hinweis „Gewitterdaten fehlen“ in den Ausgaben, Grundvorhersage vollständig, `fallback_reason` = `cross_provider_total_outage`
- [ ] Test 4: GIVEN Open-Meteo 503, Korsika, `fr` liefert WHEN abgerufen wird THEN 24 Stunden mit Werten und derselbe Abrufzähler am `fr`-Server wie vor der Änderung (48), kein Doppelabruf
- [ ] Test 5: GIVEN Open-Meteo 503, Korsika, `fr` tot, `eu` liefert WHEN abgerufen wird THEN Werte aus `eu`, Journal `fallback`, Ersatzquellen-Hinweis
- [ ] Test 6: GIVEN Open-Meteo 503, Korsika, `fr` nimmt Verbindungen an und antwortet nie (Fristen per Monkeypatch verkürzt) WHEN abgerufen wird THEN endet der Abruf innerhalb des begrenzten Budgets und die Grundvorhersage kommt
- [ ] Test 7: GIVEN Open-Meteo 503 bei `at_direct` und Straßburg bzw. Open-Meteo gesund WHEN abgerufen wird THEN Ergebnis und Abrufzahlen wie vor der Änderung

## Acceptance Criteria

- **AC-1:** Given Open-Meteo ist komplett ausgefallen und ein Ort in Deutschland wird abgefragt, der DWD liefert / When die Vorhersage geholt wird / Then stehen die Gewitterwerte in der Vorhersage und das Journal meldet die Gewitterquelle als `ok`, ohne Ausfallhinweis.
  - Test: Berlin, Open-Meteo 503, lokaler `de`-Server liefert; 22 Stunden mit Werten, Journal `thunder` / `ok`, keine Hinweiszeile in den Ausgaben.

- **AC-2:** Given Open-Meteo ist komplett ausgefallen, ein Ort in Deutschland, die DWD-Gewitterquelle ist tot, die Ersatzquelle `eu_direct` liefert / When die Vorhersage geholt wird / Then stammen die Gewitterwerte aus der Ersatzquelle und E-Mail und Telegram-Langform tragen den Ersatzquellen-Hinweis.
  - Test: Berlin, `de` tot, `eu` liefert; Werte vorhanden, Journal `fallback` mit Detail `eu_direct`, Hinweiszeile in E-Mail und Telegram-Langform sichtbar.

- **AC-3:** Given Open-Meteo ist komplett ausgefallen und beide Gewitterquellen fallen aus (Deutschland und Korsika) / When die Vorhersage geholt wird / Then erscheint der Hinweis, dass Gewitterdaten fehlen, die Grundvorhersage bleibt vollständig und der bestehende Hinweis zum Ausfall der Grundvorhersage bleibt erhalten.
  - Test: Berlin und Korsika mit toten Gewitterquellen; `thunder_unavailable` gesetzt, Hinweis „Gewitterdaten fehlen“ in den Ausgaben, alle Grundmetriken vorhanden, Ausfallhinweis zur Grundvorhersage (`cross_provider_total_outage`) unverändert sichtbar.

- **AC-4:** Given Open-Meteo ist komplett ausgefallen, Korsika, `fr_direct` liefert die Grundvorhersage samt Gewitterwerten / When die Vorhersage geholt wird / Then bleiben die Werte unverändert und die Gewitterquelle wird nicht ein zweites Mal abgefragt.
  - Test: Abrufzähler am lokalen `fr`-Server ist gleich dem Wert vor der Änderung (48), 24 Stunden mit Werten wie bisher.

- **AC-5:** Given Open-Meteo ist komplett ausgefallen, Korsika, `fr_direct` ist für die Gewitterdaten tot, `eu_direct` liefert / When die Vorhersage geholt wird / Then stammen die Gewitterwerte aus der Ersatzquelle und E-Mail und Telegram-Langform tragen den Ersatzquellen-Hinweis.
  - Test: Korsika, `fr` tot, `eu` liefert; Werte aus `eu`, Journal `fallback`, Hinweis in den Ausgaben.

- **AC-6:** Given Open-Meteo ist komplett ausgefallen und die Gewitterquelle von `fr_direct` hängt / When die Vorhersage geholt wird / Then endet der Abruf innerhalb des begrenzten Zeitbudgets und die Grundvorhersage kommt trotzdem vollständig an.
  - Test: lokaler `fr`-Server nimmt an und schweigt, Fristen per Monkeypatch verkürzt; gemessene Dauer unter der Obergrenze aus Zweitversuch plus Vertretung, Grundmetriken vollständig, kein Fehler nach außen.

- **AC-7:** Given Orte mit `at_direct` oder Straßburg (Grund `de_direct`, Gewitter `fr_direct`) sowie der Normalbetrieb ohne Ausfall / When die Vorhersage geholt wird / Then verhalten sie sich unverändert, mit denselben Werten und Abrufzahlen wie vor der Änderung.
  - Test: Gegenproben mit Open-Meteo 503 für `at_direct` und Straßburg sowie Open-Meteo gesund; Werte, Journalzeilen und Abrufzähler gleich dem Stand vor der Änderung.

## Definition of Done

- [ ] AC-1 bis AC-7 durch Tests belegt, die vor der Umsetzung rot waren (AC-4 und AC-7 sichern Bestandsverhalten und dürfen vorher grün sein)
- [ ] `test_dwd_direct_fallback.py` und `test_issue_1141_cross_provider_fallback.py` gezielt grün
- [ ] Mutations-Gegenprobe durch den Adversary ohne ungefangene Verfälschung
- [ ] Alle CI-Checks grün
- [ ] Known Limitation in `fix_3879_dwd_totalausfall.md` als behoben markiert
- [ ] Produktion ausgeliefert, Selbsttest ohne Fehler, Issue #3892 mit Ergebnis geschlossen

## Known Limitations

- Bei hängendem `fr_direct` im Doppelausfall kostet der Abruf bis 45 s zusätzlich für den Zweitversuch und bis 25 s für die Vertretung; begrenzt, nur beim Doppelausfall.
- Totes `fr_direct` wird zweimal versucht (einmal in der Grundvorhersage, einmal im gemeinsamen Anschluss; im Test 24 zusätzliche Abrufe).
- Liefert `fr_direct` selbst, entsteht wie bisher keine Journalzeile.
- Deutschland: neuer Abruf mit bis 150 s Budget, wie im Regelbetrieb.
- Liefert `fr_direct` nur Hagel, aber keine Blitzdichte, lässt der Füll-Wächter den Abruf zu (`hail_potential_mf` gehört nicht zu `_bekannte_felder()`); kein stiller Rest.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Kein neues ADR nötig. Die Änderung stellt die Vorgaben von ADR-0047 (EIN Anschluss mit Vertretung), ADR-0018 (Ausfälle nicht kaschieren) und ADR-0140 (Ausfallmeldung) auch im Totalausfall her; Varianten B und C würden freigegebene Aussagen aus #1457/#1507 ändern und sind verworfen.

## Changelog

- 2026-12-16: Initial spec created (Issue #3892, Refs #3879, Variante A)
