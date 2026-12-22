# Context: fix-3774-orange-pille (#3774)

## Request Summary

Issue #3774 meldet: Startseite und Etappen-Kurzpille zeigen die vierte Ampelstufe `orange` („Kritisch“) neutral, weil vier Stellen im Frontend nur `green|yellow|red` kennen. Nachzug zu #3260 S3b2 (Kern liefert seit Prod 9a949b69a vier Stufen).

## Befund der Kontext-Recherche (wichtig: Nutzerwirkung anders als im Issue)

Die vier genannten Stellen sind **nicht** im Nutzerpfad:

| Stelle | Kennt orange? | Wird von einer Route gerendert/aufgerufen? |
|---|---|---|
| `frontend/src/routes/_home/cockpitHelpers.ts:95-103` `riskTone()` + Typ `RiskPillTone` | nein | **nein** — kein Import außer Datei selbst; letzte Nutzung in `+page.svelte` verschwand mit #568 (`f14d3a7cc`). Kein Test. Toter Code. |
| `frontend/src/lib/components/trip-detail/StageDetailRow.svelte:37-56` (eigenes Mapping, Wörter `trip.risiko.gering/mittel/hoch`) | nein | **nein** — nur über `StageList.svelte`, und `StageList` wird von keiner Route importiert (nur `trip-detail/index.ts`-Export und Tests `f9Pruefstand.ts:120-199`). |
| `frontend/src/lib/components/trip-detail/StageList.svelte` (eigener Fetch `/stages/weather`) | — | **nein** (s. o.) |
| `frontend/src/lib/components/molecules/StagePill.svelte:47-53` | eigenes Modell `high|med|low` (nicht `risk`-Enum) | nur `routes/_design-system/+page.svelte:604-610` (Bausteine-Schaufenster) |

Die Startseite (`routes/+page.svelte`) zeigt **keine** Etappen-Risiko-Pille (Hero-Pills: Live-Tag + Profil).

Die tatsächlich sichtbaren Etappen-Pillen laufen bereits über die gemeinsame Quelle `frontend/src/lib/utils/stageRisk.ts:21` `riskToPill()` (vier Stufen inkl. `orange` → Ton `orange`, Wort `bausteine.risiko.orange` „Kritisch“/„Critical“, aus #3260 S3b1):
- `trip-detail/TripStageRow.svelte` (Hub-Übersicht `HubOverview.svelte`)
- `mobile/StageCardM.svelte`
- `edit/EditStagesPanelNew.svelte`, `StageTimeField`, `StageDateField` (über `fetchStageRisk`)

→ Der beschriebene Falsch-Neutral tritt für Nutzer heute nicht auf. Risiko besteht latent: tote Parallel-Mappings (drei Wortschätze, drei Ton-Modelle) widersprechen dem #3260-Ziel „ein Katalog, eine Verarbeitung“ und würden bei Wiederverwendung orange verschlucken.

## Related Files

- `frontend/src/lib/utils/stageRisk.ts` — SSOT `riskToPill`, `StageRisk`, `fetchStageRisk`
- `frontend/src/lib/utils/__tests__/stageRisk.test.ts`, `frontend/src/lib/utils/__tests__/hilfstexte_sprache.test.ts:31`
- `frontend/src/lib/components/trip-detail/__tests__/etappen_pille_vier_stufen_3260.test.ts` (SSR-Render TripStageRow/StageCardM)
- `frontend/src/lib/components/trip-detail/__tests__/f9Pruefstand.ts:120-199` (rendert StageList/StageDetailRow für i18n-Prüfstand)
- `frontend/src/lib/__tests__/bausteine_waechter_regeln.ts:596-597, 731` (Listen mit StageDetailRow/StageList/StagePill)
- `frontend/src/app.css:726` Pill-Ton `orange`; Tokens `--g-ampel-orange(-text)` 236/239/378/381
- `frontend/src/lib/types.ts:670` `StageWeatherResult.risk` inkl. `'orange'`
- Spec Vorgänger: `docs/specs/modules/feat_3260_s3b1_etappen_pille_vier_stufen.md`, `feat_3260_s3b2_pille_abo_ampel.md`

## Existing Patterns

- Eine Quelle für Risiko→Pille: `riskToPill` (#3260 E5). Neue Nutzer importieren sie, keine eigenen Mappings.
- Frontend-Tests laufen über `node --test` (kein Vitest), SSR-Render via `svelte/server`.

## Dependencies / Dependents

- `StageList`/`StageDetailRow` hängen am i18n-Prüfstand (`f9Pruefstand.ts`) und am Bausteine-Wächter; Löschen erfordert Anpassung dort und ggf. im i18n-Katalog-Anker (`f9KatalogAnker.ts:125`, Schlüssel `trip.risiko.*` evtl. nur dort genutzt).
- `StagePill` gehört zum Design-System-Schaufenster (#372), anderes Datenmodell; Bezug zu Etappen-Risiko nur nominell.

## Risks

- Löschen toter Komponenten kann Katalog-/Prüfstand-Tests brechen (verwaiste i18n-Schlüssel, Wächter-Listen).
- Alternative „nur auf riskToPill umstellen“ hält toten Code am Leben.
- Abnahme „Staging per Playwright DE/EN“ aus dem Issue ist für nicht gerenderte Komponenten gegenstandslos; sichtbare Pfade (Hub-Übersicht) sind bereits durch #3260 S3b1/S3b2 nachgewiesen. Neuer Nachweis gehört auf die Hub-Übersicht mit `orange`.

## Offene Entscheidung für /20-analyse

Tech-Lead-Entscheidung (kein PO-Thema): toten Code entfernen (riskTone/RiskPillTone; StageList+StageDetailRow) vs. auf `riskToPill` umstellen; Umgang mit `StagePill` (Schaufenster, eigenes Modell).

## Analysis

**Type:** Bugfix (latent) / Aufräumen — Nutzerwirkung heute keine (nachgeprüft durch Plan-Agent: alle sichtbaren Etappen-Pillen laufen über `riskToPill`, Startseite hat keine Risiko-Pille).

### Varianten

| | A: nur `orange` ergänzen | B: `riskTone` löschen, `StageDetailRow` auf `riskToPill` | C: `StageList` + `StageDetailRow` + `riskTone` löschen |
|---|---|---|---|
| Wirkung | drei Wortschätze bleiben, Nachweis nur an totem Code | eine Quelle, aber neuer Test für nie gerenderte Komponente | toter Code weg, eine Quelle bleibt übrig |
| Dateien | 4 + Tests | ~6 | ~9 |
| LoC | ~+25 | netto ~−30 | ~−370 (fast nur Löschung) |
| Risiko | niedrig, dauerhaft Duplikat | niedrig–mittel | mittel (Prüfstand, Wächter, Katalog) — durch bestehende Tests vollständig abgesichert |

### Entscheidung (Tech Lead): Variante C

Begründung: Das Ziel von #3260 ist „ein Katalog, eine Verarbeitung“. Toten Code umzubauen und dafür eigene Tests zu schreiben (B) hält Code am Leben, den kein Nutzer sieht; ein Folge-Issue nur zum Löschen widerspricht der PO-Vorgabe „Epics themenweise abschließen, nicht abspalten“. Löschen ist der kleinste dauerhafte Zustand. `StagePill` (Design-System-Schaufenster, eigenes Modell high/med/low, nicht der Risiko-Enum) bleibt unverändert.

### Affected Files

| Datei | Change |
|---|---|
| `frontend/src/routes/_home/cockpitHelpers.ts` | MODIFY: `RiskPillTone` + `riskTone()` (Z. 95-103) löschen; ggf. ungenutzten Import `StageWeatherResult` entfernen |
| `frontend/src/lib/components/trip-detail/StageList.svelte` | DELETE |
| `frontend/src/lib/components/trip-detail/StageDetailRow.svelte` | DELETE |
| `frontend/src/lib/components/trip-detail/index.ts` | MODIFY: zwei Exporte raus |
| `frontend/src/lib/components/trip-detail/__tests__/f9Pruefstand.ts` | MODIFY: `K.StageList`, `K.StageDetailRow` und Aufrufe in `etappenRendern()` raus |
| `frontend/src/lib/components/trip-detail/__tests__/f9KatalogAnker.ts` | MODIFY: Anker verwaister Schlüssel raus, Kommentar Z. 125 anpassen |
| `frontend/src/lib/__tests__/bausteine_waechter_regeln.ts` | MODIFY: zwei Listeneinträge (Z. 596-597) raus |
| `frontend/src/lib/i18n/messages/{de,en}/trip.json` | MODIFY: verwaiste Schlüssel raus — sicher `trip.risiko.gering|mittel|hoch`, `trip.etappe.hm`, `trip.etappe.wind`; `trip.etappe.max_hoehe`, `trip.etappe.segmente` prüfen. Maßgeblich: `katalog_schluessel_haben_verwender.test.ts` |
| ggf. Referenz-Snapshots, die `etappenRendern()` vergleichen | MODIFY |

Nicht verwaist (Verwender woanders): `trip.etappe.distanz|aufstieg|abstieg`, `trip.wegpunkte`, `trip.hub.keine_etappen`.

### Test-Nachweis

- Orange-Zusicherung wirkt in `TripStageRow`/`StageCardM`: bereits durch `etappen_pille_vier_stufen_3260.test.ts` (SSR via svelte/server, kein Mock) und `stageRisk.test.ts` belegt — bleibt grün.
- RED-Nachweis dieser Scheibe: ein Wächtertest „es gibt genau eine Risiko→Pille-Abbildung“ — keine weitere Datei unter `frontend/src` (außer `stageRisk.ts` und dem Schaufenster-Molekül `StagePill`) bildet den Risiko-Enum `'green'|'yellow'|'orange'|'red'` selbst auf einen Pillen-Ton ab; plus: `riskTone` ist aus `cockpitHelpers` nicht mehr exportiert und `StageList`/`StageDetailRow` existieren nicht. Verhaltensnachweis an realen Modulen (Import/Dateisystem), kein Mock.
- Regressionsschutz: komplette Frontend-Suite (`node --test`), `svelte-check`.

### Open Questions

Keine Produktfrage: Nutzer sehen keine Veränderung. Staging-Abnahme aus dem Issue: Hub-Übersicht mit einer `orange`-Etappe DE/EN als Kontrollblick, da gelöschte Komponenten nicht abnehmbar sind.
