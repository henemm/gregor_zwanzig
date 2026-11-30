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
