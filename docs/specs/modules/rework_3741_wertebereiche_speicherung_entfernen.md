---
entity_id: rework_3741_wertebereiche_speicherung_entfernen
type: refactor
created: 2026-12-25
updated: 2026-12-25
status: draft
workflow: wertebereiche-speicherung-entfernen
supersedes: []
version: "1.0"
tags: [frontend, tote-exporte, loeschen, ratsche, "#3741", "#3067", "#3389", "#2509"]
---

# Rework #3741: Tote Wertebereiche-Speicherung im Orte-Vergleich entfernen

## Approval

- [ ] Approved

## Purpose

Das Modul `wetter-tab/wertebereicheVergleichSpeicherung.ts` enthält die frühere Speicherlogik des Wertebereiche-Reiters im Orte-Vergleich (`erstelleWertebereicheVergleichSpeicherung` samt Rollback). Seit dem Umbau auf `wetterTabSpeicherung.ts` (`vergleichSaveFn`) ruft sie kein Produktionscode mehr auf; nur Tests halten sie am Leben (gleiches Muster wie #3389). Diese Scheibe entfernt die toten Exporte samt aller Tests, Prüfstand-Teile, Zählstellen und Doku-Verweise, die nur an ihnen hängen. Für Nutzer ändert sich nichts Sichtbares. Lebend bleiben `sichereSelbstSpeichererVorReiterwechsel` (Aufrufer `CompareTabs.svelte:54`) und die von ihr gelesene Reiter-Liste `SELBST_SPEICHERNDE_VERGLEICH_REITER`.

## Source

- **File:** `frontend/src/lib/components/shared/wetter-tab/wertebereicheVergleichSpeicherung.ts` (Löschung von Exporten), `frontend/src/lib/__tests__/trip_pfad_altfeld_loeschnachweis_3297.test.ts` (neuer Block `#3741`)
- **Identifier:** die 10 Exportnamen der Tabelle unten; Block `describe('#3741 …')` mit Konstanten `GELOESCHT_3741` und `LEBEND_3741`

Schicht: ausschließlich Frontend (`frontend/src/...`) plus Doku (`gates_und_ratschen.md`, `frontend_components.md`, eine Referenz-Spec). Kein Go-, kein Python-Produktionscode, keine Hook-Änderung, keine Browser-Spec. Trip/Vergleich-Teilung: es entsteht kein Baustein. Mandantentrennung: keine Nutzerdaten betroffen. Kanäle: kein Briefing- und kein Alarm-Inhalt betroffen. i18n: das Modul enthält keinen `t(`-Aufruf und keinen Katalogschlüssel, es entfällt kein Schlüssel.

## Analyse-Ergebnis (gemessen auf dem Stand nach Merge #3978)

Das Modul bleibt bestehen und vom Waisen-Wächter erreichbar, weil `CompareTabs.svelte:54` `sichereSelbstSpeichererVorReiterwechsel` importiert. Importscan über `frontend/src` ohne Tests und `e2e`: kein weiterer Produktionsimport aus dem Modul (die Treffer in `CompareTabs.svelte:325` und `docs/reference/frontend_components.md:729` sind Kommentar bzw. Doku). Der Orte-Editor speichert über `wetterTabSpeicherung.ts` (`vergleichSaveFn`). Bestätigt in `refactor_2989_compare_default_order_ssot.md:149`.

## Zu löschende Exporte (10)

| Nr. | Name | Art | Begründung |
|---|---|---|---|
| 1 | `erstelleWertebereicheVergleichSpeicherung` | Funktion | kein Produktionsaufrufer |
| 2 | `WertebereicheVergleichSpeicherungOptionen` | Typ | nur intern von Nr. 1 genutzt |
| 3 | `rollbackCorridorSnapshot` | Funktion | nur von Nr. 1 und `corridorZustandsBruecke`-Kommentar genutzt |
| 4 | `flushPendingCorridorSave` | Funktion | nur von Nr. 1 und Tests |
| 5 | `baueWertebereichNutzlast` | Funktion | nur von Nr. 1/4 und Tests; die Nutzlast baut produktiv `wetterTabSpeicherung.ts` |
| 6 | `corridorSnapshotAus` | Funktion | nur von Nr. 1/3/5 und Tests |
| 7 | `CorridorSnapshot` | Typ | nur von Nr. 1-6 genutzt |
| 8 | `wertebereicheVergleichSpeicherungAktiv` | Funktion | kein Produktionsaufrufer; nur ein eigener Test |
| 9 | `corridorZustandsBruecke` | Funktion | kein Produktionsaufrufer |
| 10 | `WertebereicheZustand` | Typ | nur von Nr. 1/3/6/9 genutzt |

Mit ihnen entfällt die nicht exportierte Hilfe `felder`. **Lebend und unverändert bleiben** `sichereSelbstSpeichererVorReiterwechsel` und `SELBST_SPEICHERNDE_VERGLEICH_REITER` (Letztere wird von der Funktion gelesen und von drei lebenden Tests als Verhalten der Funktion geprüft; sie behält ihr `export`).

### Aufräumen der Importe

Im Modul bleibt nur `import type { SaveStatus }` (für `sichereSelbstSpeichererVorReiterwechsel`). Entfallen: `ActivityProfile`, `ComparePreset`, `Corridor`, `IdealRange`, `SaveFn`, `merkeNutzlast`, `PutClient`, `buildComparePresetSavePayload`, `waehleEigenfelder`, `materializeActiveMetricKeys`. Der Entwickler prüft per Importscan, dass keiner dieser Fremdbausteine dadurch zur Waise wird (`merkeNutzlast`, `waehleEigenfelder`, `buildComparePresetSavePayload`, `materializeActiveMetricKeys` haben weitere Produktionsnutzer; vor dem Commit messen). Der Kopfkommentar wird auf den verbleibenden Inhalt (Reiterwechsel-Guard) gekürzt.

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `frontend/src/lib/components/shared/wetter-tab/wertebereicheVergleichSpeicherung.ts` | MODIFY | 10 Exporte, Hilfe `felder` und Importe entfernt, Kopfkommentar gekürzt (268 auf rund 40 Zeilen) |
| `frontend/src/lib/__tests__/trip_pfad_altfeld_loeschnachweis_3297.test.ts` | MODIFY | neuer Block `#3741` (Lösch-Nachweis auf Exportebene) |
| Testdateien Gruppe „Löschen“ (7) | DELETE | prüfen nur tote Exporte |
| Testdateien Gruppe „Umbauen“ (5) | MODIFY | tote Fälle entfallen, lebende bleiben |
| `frontend/src/lib/components/shared/__tests__/compareReiterAufbauPruefstand.ts` | MODIFY | Reiter `wertebereiche` entfällt (nur `alarme` bleibt) |
| `frontend/src/lib/components/shared/wetter-tab/__tests__/wertebereicheVergleichPruefstand.ts` | MODIFY | nur Aufbauhilfen, die ohne Importeur sind, entfallen (`wertebereicheBedienung`, `hydrierterWs`, falls ungenutzt); `makePreset` u. a. bleiben (Importeure `zustellungSpeicherung.test.ts`, `kanalStilSpeicherung.test.ts`) |
| `frontend/src/lib/components/shared/__tests__/context_herkunft_zweige_eingefroren.test.ts` | MODIFY | Eintrag `wetter-tab/wertebereicheVergleichSpeicherung.ts:203` entfällt, `EINGEFROREN_SOLL_ANZAHL` 2 auf 1 |
| `frontend/src/lib/components/shared/__tests__/ac2_endbilanz_deckt_alle_47_ab.test.ts` | MODIFY | HERKUNFT-Erwartung 1 auf 0, Summe 2 auf 1 |
| `frontend/src/lib/components/shared/__tests__/endbilanz_summenzeile_stimmt.test.ts` | MODIFY | Kommentar/Erwartung HERKUNFT auf 0 (`HERKUNFT 1 seit #3389` wird zu `HERKUNFT 0 seit #3741`) |
| `docs/specs/modules/rework_2276_s6h_ac2_endbilanz.md` | MODIFY | HERKUNFT-Zeile `:203` entfällt, Summenzeile angepasst (Doku-Spiegel der Ratsche, vom Test gelesen) |
| `frontend/src/lib/components/compare/__tests__/totcode_rueckbau_speicherweg.test.ts` | MODIFY | Positivkontrolle für das Modul (Z. 119) von `'context'` auf `'sichereSelbstSpeichererVorReiterwechsel'` |
| `docs/reference/gates_und_ratschen.md` | MODIFY | Ratschenstand (Soll-Anzahl, Eintrag `:203`) auf den Stand nach #3741 |
| `docs/reference/frontend_components.md` | MODIFY | Z. 729: Beschreibung des Moduls auf den verbleibenden Guard kürzen |

Unverändert und danach grün zu laufen haben insbesondere `vergleich_flush_guard_neue_kennungen.test.ts`, `s3a2794_flush_hydration_kette.test.ts`, `alarme_vergleich_flush_beim_reiterwechsel.test.ts` (prüfen die lebende Guard-Funktion), `s3a2794_teil4a_umzug_waechter.test.ts` und `wertebereiche_logik_laedt_keine_compare_klebeschicht.test.ts` (Dateiliste, das Modul besteht weiter), `hardcode_scan.ts` / `keine_hartkodierten_nutzertexte.test.ts` (das Modul besteht weiter und bleibt gescannt), `altfeld_namen_sperre.test.ts` (nur Kommentar), `compare_hub_bridge_restlos_entfernt.test.ts` (nur Kommentar-Nennung).

### Estimated Scope (ehrlich)

- **Files:** 1 Produktionsdatei geändert, 7 Testdateien gelöscht, rund 8 Testdateien geändert (5 umgebaut, 2 Prüfstände, 1 Lösch-Nachweis) plus 4 Ratschen-/Zählstellen-Dateien, 3 Doku-Dateien; zusammen rund 23 Dateien.
- **LoC:** Produktion rund -230; Tests rund -1 400 bis -1 800 gelöscht oder gekürzt, rund +120 neu (Wächter-Block, umgebaute Fälle). Die genaue Zahl wird nach dem Löschen gemessen.
- **Scope-Grenzen:** die Standardgrenzen (5 Dateien, 250 LoC) werden bewusst und bekannt überschritten. Eine reine Löschscheibe ist nicht teilbar, weil jede Zwischenstufe rote Tests oder einen toten Prüfstand hinterließe; Muster #3389 und #3385.

## Die Testdateien

Entscheidung je Datei. Pfade relativ zu `frontend/src/lib/components/`. **Regel für jeden Fall in einer Umbau-Datei:** ruft er nur tote Exporte auf, entfällt er, sofern das Lebende schon am lebenden Speicherweg (`wetterTabSpeicherung.ts`, `zustellungSpeicherung.test.ts`, `alarme_vergleich_*`) geprüft wird; fehlt dieser Nachweis, wird der Fall auf den lebenden Speicherweg umgestellt, nie ersatzlos gestrichen. Die Messung je Fall steht im Commit.

### Löschen (7)

| Pfad | Begründung |
|---|---|
| shared/wetter-tab/__tests__/wertebereiche_nutzlast_verliert_keine_daten.test.ts | 3 Fälle, nur `baueWertebereichNutzlast`, `corridorSnapshotAus`, `erstelleWertebereicheVergleichSpeicherung` |
| shared/wetter-tab/__tests__/wertebereiche_vergleich_flush_vor_pausieren.test.ts | 1 Fall, nur `erstelleWertebereicheVergleichSpeicherung`; Pausieren-Flush lebt in `compare_hub_pausieren_flusht_vorher` |
| shared/wetter-tab/__tests__/wertebereiche_vergleich_speichert_einmal.test.ts | 7 Fälle, nur `erstelleWertebereicheVergleichSpeicherung` |
| shared/wetter-tab/__tests__/wertebereiche_vergleich_konflikt_nochmal_speichern.test.ts | 5 Fälle, nur `erstelleWertebereicheVergleichSpeicherung`; Konflikt-Retry lebt in `compare_konflikt_nutzlast_am_eintrag` und `hub_nochmal_speichern_ueber_reiterwechsel` (Alarme) |
| shared/wetter-tab/__tests__/wertebereiche_speicherung_nur_im_vergleich_hub.test.ts | 6 Fälle, nur `wertebereicheVergleichSpeicherungAktiv` |
| compare/__tests__/hub_idealwerte_fehlschlag_erreicht_speichertakt.test.ts | 2 Fälle, nur `erstelleWertebereicheVergleichSpeicherung` |
| shared/weather-metrics-tab/__tests__/wetter_metriken_und_wertebereiche_teilen_active_metric_keys.test.ts | 1 Fall, nur `erstelleWertebereicheVergleichSpeicherung` |

### Umbauen (5)

| Pfad | Was entfällt, was bleibt |
|---|---|
| shared/wetter-tab/__tests__/wertebereiche_und_alarme_teilen_den_speicherplatz.test.ts | Fälle AC-3 und AC-4, die `erstelleWertebereicheVergleichSpeicherung` aufrufen, entfallen bzw. werden auf den lebenden Wetter-Tab-Speicherer umgestellt (Regel oben); reine Guard-Fälle (Liste enthält wetter/zustellung, gleicher Reiter, ohne Controller) sind in `vergleich_flush_guard_neue_kennungen.test.ts` schon abgedeckt und entfallen als Duplikat |
| compare/__tests__/compare_hub_orte_idealwerte_persistenz.test.ts | Fälle um `flushPendingCorridorSave` (Z. 68-155, Cross-Tab-Fälle Z. 157-233 mit `erstelle…`) entfallen; Orte-Edit- und Toggle-Fälle (`buildToggleActivePutPayload`, Orte-Reorder) bleiben |
| compare/__tests__/kebab_toggle_delegation.test.ts | der Import `flushPendingCorridorSave`/`CorridorSnapshot` und die zwei Aufrufe (Z. 83, 141) entfallen; die Delegation an `buildToggleActivePutPayload` bleibt geprüft |
| compare/__tests__/hub_nochmal_speichern_ueber_reiterwechsel.test.ts | Wertebereiche-Seite der Zwei-Reiter-Fälle entfällt; was ohne zweiten Reiter keinen Sinn mehr ergibt, wird auf Alarme plus lebenden Zustellungs-Speicherer umgestellt oder entfällt, wenn `compare_konflikt_nutzlast_am_eintrag` es abdeckt |
| shared/__tests__/alarme_vergleich_kanalwahl_speicherweg.test.ts und compare/feat3276_vergleich_ohne_altfelder.test.ts | je nur die Fälle, die `baueWertebereichNutzlast`/`corridorSnapshotAus` aufrufen (AC-57 bzw. der Wertebereiche-Teil von „Alarm- und Wertebereiche-Speicherer sendet keinen Altschlüssel“); der Alarme-Teil bleibt. Die Altschlüssel-Freiheit des lebenden Wertebereiche-Pfads wird von `altfeld_namen_sperre.test.ts` und `trip_pfad_altfeld_loeschnachweis_3297.test.ts` erzwungen |

## Zählstellen und Ratschen (gemessen)

- `context_herkunft_zweige_eingefroren.test.ts`: der Eintrag `'wetter-tab/wertebereicheVergleichSpeicherung.ts:203'` (die Weiche in `wertebereicheVergleichSpeicherungAktiv`) wird mit der Funktion **ersatzlos gestrichen**, eine entfernte, keine verschobene Verzweigung. `EINGEFROREN_SOLL_ANZAHL` 2 auf 1; ein Kommentar `#3741: -1` ergänzt die Chronik.
- Die Endbilanz (`rework_2276_s6h_ac2_endbilanz.md`) führt die Weiche in der HERKUNFT-Tabelle; Tabelle und Summenzeile folgen (HERKUNFT 1 auf 0, gesamt 2 auf 1). `ac2_endbilanz_deckt_alle_47_ab.test.ts` und `endbilanz_summenzeile_stimmt.test.ts` lesen diese Tabelle und werden auf die neuen Zahlen gebracht; die Gegenprobe gegen einen vakuum-grünen Messaufbau (Anzahl > 0) bleibt erhalten.
- `totcode_rueckbau_speicherweg.test.ts`: die Positivkontrolle `'context'` verschwindet mit dem letzten Vorkommen im Modul; neue Kontrolle ist ein lebender Name derselben Datei.

## Wächter: Lösch-Nachweis auf Exportebene

Der Waisen-Wächter erkennt nur ganze Dateien; das Modul bleibt lebend. Darum erhält `trip_pfad_altfeld_loeschnachweis_3297.test.ts` einen Block `#3741` nach dem Muster `#3389`: Exportmenge des Moduls ist genau `[SELBST_SPEICHERNDE_VERGLEICH_REITER, sichereSelbstSpeichererVorReiterwechsel]`; die 10 gelöschten Namen kommen in keiner Quelldatei unter `frontend/src` (ohne Kommentare, wortgenau) mehr vor; die 7 gelöschten Testdateien existieren nicht; Produktionsaufrufer `CompareTabs.svelte` der lebenden Funktion ist gesichert. Der Block ist RED, solange ein gelöschter Name existiert (Verfälschungsprobe: einen Namen wieder einfügen, der Test wird rot).

## Nachtrag nach Merge #3982 (2026-12-25)

Nach dem Zusammenführen mit dem Hauptstand (#3982 entfernt `anlegeVorbelegung.ts`) hatte
`weather-metrics-tab/compareMetricOrder.ts` keinen Aufrufer aus `routes/` mehr (Waisen-Wächter rot):
sein letzter Produktions-Aufrufer war die hier entfernte Speicherung. Datei samt reiner Testfälle gelöscht
(`compareMetricOrder.test.ts`; Fälle in `vergleich_ladepfad_erfindet_keine_kindmetriken`, `outlookMetricIdSelection`,
`compareDefaultOrder2989` entfernt, unbenutzter Import in `fix_3061_hub_hydrierer`), Ein-Katalog-Ausnahme
(`ein_katalog_ausnahmen.json`, Höchststand 363 → 362) angepasst.

## Acceptance Criteria

- **AC-1:** Given der Quelltext von `wertebereicheVergleichSpeicherung.ts`, When die exportierten Namen ausgelesen werden, Then sind es genau `SELBST_SPEICHERNDE_VERGLEICH_REITER` und `sichereSelbstSpeichererVorReiterwechsel` und keiner der 10 gelöschten Namen.
- **AC-2:** Given alle Quelldateien unter `frontend/src` ohne Kommentare, When nach den 10 gelöschten Namen wortgenau gesucht wird, Then gibt es keinen Treffer außerhalb des Lösch-Nachweis-Blocks.
- **AC-3:** Given die 7 Testdateien der Gruppe „Löschen“, When der Dateibaum geprüft wird, Then existiert keine davon mehr, und kein Prüfstand enthält ungenutzte Aufbauhilfen für das gelöschte Modul.
- **AC-4:** Given ein Wechsel aus dem Reiter „wetter“ oder „zustellung“ mit ausstehender Änderung, When `sichereSelbstSpeichererVorReiterwechsel` aufgerufen wird, Then wird der Speicher-Controller vor der Freigabe des Wechsels geflusht, und die Tests `vergleich_flush_guard_neue_kennungen`, `s3a2794_flush_hydration_kette` und `alarme_vergleich_flush_beim_reiterwechsel` bleiben unverändert grün.
- **AC-5:** Given die Orte-Editor-Seite im Orte-Hub, When ein Wertebereich geändert und gespeichert wird, Then läuft das Speichern unverändert über `wetterTabSpeicherung.ts`; die Tests des lebenden Speicherwegs (`zustellungSpeicherung.test.ts`, `kanalStilSpeicherung.test.ts`, `compare_konflikt_nutzlast_am_eintrag`) bleiben unverändert grün.
- **AC-6:** Given die HERKUNFT-Ratsche `context_herkunft_zweige_eingefroren.test.ts`, When der Eintrag `wertebereicheVergleichSpeicherung.ts:203` gestrichen und `EINGEFROREN_SOLL_ANZAHL` auf 1 gesetzt ist, Then stimmen Ratsche, Endbilanz-Spec und die Tests `ac2_endbilanz_deckt_alle_47_ab` und `endbilanz_summenzeile_stimmt` überein und sind grün.
- **AC-7:** Given jede umgebaute Testdatei, When ein Fall entfällt, Then ist im Commit belegt, welcher lebende Test dasselbe Verhalten prüft, oder der Fall ist auf den lebenden Speicherweg umgestellt (keine ersatzlose Streichung eines Lebenden).
- **AC-8:** Given der Frontend-Testlauf, `svelte-check`, Lint und Build, When sie nach dem Rückbau laufen, Then sind alle grün, und es sind keine Waisen-Dateien oder ungenutzte Importe entstanden.
- **AC-9 (nachgelagert):** Given die Staging-Umgebung nach dem Deploy, When ein Wertebereich im Orte-Hub geändert und der Reiter gewechselt wird, Then bleibt die Änderung gespeichert (Reiterwechsel-Flush wirkt weiter) und es ändert sich nichts Sichtbares.

## Test Plan

- Lösch-Nachweis `#3741` RED vor der Löschung (Namen existieren, Dateien bestehen), GREEN danach; Verfälschungsprobe je Gruppe (Namen wieder einfügen, Datei wieder anlegen).
- Betroffene Tests einzeln: die Guard-Tests aus AC-4, der lebende Speicherweg aus AC-5, die Ratschen aus AC-6; danach `npm test` im Frontend (ohne Komplettlauf der Python-Schicht).
- Staging-Abnahme (AC-9) als Browser-Durchgang im Orte-Hub nach dem Deploy.

## Definition of Done

- Lösch-Nachweis #3741 grün, alle betroffenen Frontend-Tests, svelte-check, Lint und Build grün.
- Gegenprobe (Adversary) bestanden, Staging-Abnahme (AC-9) belegt, Doku und Issue #3741 aktualisiert.

## Risiken

- Ein „toter“ Test prüft doch etwas Lebendes: durch die Umbau-Regel (AC-7) abgefangen.
- Ratschen-Zahl stimmt nach der Streichung nicht: die drei Zählstellen aus AC-6 laufen in derselben Änderung und sind von den Tests selbst geprüft.
