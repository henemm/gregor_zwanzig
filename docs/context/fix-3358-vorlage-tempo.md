# Kontext: fix-3358-vorlage-tempo

Issue #3358 (Epic #2791): Trip anlegen, die Vorlage im Reiter Wetter folgt nicht der Fortbewegung (#3196 AC-7).

## Befund

- Der Reiter Wetter beim Anlegen ist `organisms/wetter-tab/WetterTabInhalt.svelte` (`createMode`), eingebunden
  von `trip-new/TripNewEditor.svelte` ueber `shared/WetterTab.svelte`. Der Editor reicht `tempo` ueber
  `wetterAnlegeTrip` (Stub-Trip) als `trip` an den Reiter.
- Die Zuordnung Fortbewegung -> Vorlage stand im geloeschten `WeatherMetricsTab.svelte` (#3357, Commit 71c27e1^):
  `FORTBEWEGUNG_TO_TEMPLATE` fuss=alpen-trekking, rad=radtour, mtb=radtour, ski=skitouren; nur createMode, nur wenn
  nicht isDirty. Im neuen Reiter gibt es keinen Treffer fuer `tempo`.
- Messaufbau liegt vor: `trip-new/__tests__/vorlage_folgt_fortbewegung_3358.test.ts` (echtes Instanz-Skript des
  Reiters), die vier Anlege-Faelle standen als `todo`.

## Randbedingungen

- Der Reiter bleibt beim Reiterwechsel gemountet (display:none); bei Neuaufbau (Desktop/Mobil, Zustellungs-Geste)
  liest er die zuletzt gemeldete Ampel aus der Abo-Sicht zurueck. Ein Neuaufbau darf die Wahl nicht ueberschreiben.
- Bearbeiten (createMode=false) bleibt unangetastet; Trip/Orts-Vergleich teilen den Reiter (kein Vergleichs-Tempo).
- Mandantentrennung: keine Daten bewegt, kein Netz, keine user_id betroffen.

## Mac-Übernahme (2026-12-02, Sammelauftrag #3648)

- PR #3637 serverseitig auf aktuellen `main` gebracht (Merge 423881b54, konfliktfrei, inkl. #3363 Abwahl abgeleiteter Größen
  im selben Reiter). Die neuen `aendern(...)`-Aufrufer aus main laufen alle mit `vomNutzer=true` (Default) und setzen damit
  korrekt `angefasst`; der Effekt ruft als einziger mit `false`.
- Offen und Gegenstand dieser Sitzung: RED am main-Stand bestätigen, GREEN auf Merge-Stand, Adversary mit Mutations-Gegenprobe
  auf Merge-Stand, Staging-Abnahme im echten Browser (Cloud konnte das nicht: Anlegen mit MTB → Radtour im Reiter Wetter,
  POST trägt Vorlage; Bearbeiten unverändert), Merge, Pull-Deploy, Issue schließen.
- Risiko: Desktop/Mobil-Neuaufbau (AC-4) nur nachgestellt; im Browser auf Staging mitprüfen.

## Analysis

- **Type:** Bugfix (Wiederherstellung feat_3196 AC-7)
- **Affected Files:** `organisms/wetter-tab/WetterTabInhalt.svelte` (MODIFY, +15), `shared/wetter-tab/vorlageFortbewegung.ts` (CREATE, 22),
  zwei Testdateien unter `trip-new/__tests__/` (MODIFY/CREATE). Neu am Mac: eine eingecheckte Staging-Abnahme (Playwright) für AC-1/AC-3.
- **Datenfluss geprüft:** `TripNewEditor` → `stubTrip.tempo = selectedTempo` → `wetterAnlegeTrip` ($derived) → `trip.tempo` im Reiter.
  Der Reiter meldet beim Start sofort (`melden()`), danach trägt `wetterAnlegeTrip.display_config.ampel` die Vorlage; `frischerStart` wird
  aber nur beim ersten Aufbau bestimmt, darum hält ihn die eigene Meldung nicht auf. Ein späterer Neuaufbau (Mobil, Reiterwechsel)
  sieht die gemeldete Ampel und folgt nicht mehr (AC-4, gewollt).
- **Scope/Risk:** klein; nur Anlegen (`createMode`), Bearbeiten und Orts-Vergleich unberührt (kein `tempo` dort). Risiko niedrig-mittel.
- **Technical Approach:** Cloud-Umsetzung unverändert übernehmen, auf Merge-Stand nachweisen; Staging-Abnahme im Browser ergänzen.
- **Open Questions:** keine (Spec und Ampel grün aus der Cloud).
