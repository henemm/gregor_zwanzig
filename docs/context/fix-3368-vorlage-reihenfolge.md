# Kontext: #3368 „Vorlage übernehmen“ übernimmt die Reihenfolge der Vorlage

## Befund (Issue #3368, #3020 R1)
- Hub, Reiter Wetter: „Vorlage übernehmen“ (und „Zurücksetzen“) setzt Auswahl und Ampel (`wetterZustand.ts` `mitVorlage`), die Auswahlliste des Stands steht in Vorlagen-Folge.
- Beim Speichern schreibt `ampelSchreiben.ts` (`tripMetriken`, `vergleichMetriken`) aber die Folge der **bestehenden** Liste (#2794 AC-37: „bestehende Folge, neue hinten“). Ein Abo mit eigener Liste behält darum die alte Folge in Speicherung und Mail. Ohne eigene Liste (leer) gilt die Vorlagen-Folge von selbst.
- Beim Anlegen aus Vorlage gilt die Vorlagen-Folge (Go `displayConfigAusVorlage`, #3047 AC-16).
- Widerspruch #3047 AC-16 gegen #2794 AC-37; PO-Entscheidung 2026-11-30 (Issue-Kommentar): Vorlage übernehmen übernimmt die Folge der Vorlage; #3047 AC-16 gilt für diesen Fall, per ADR-Nachtrag.

## Betroffener Code (geteilt, `context = route | vergleich`)
- `frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts`: `WetterStand`, `mitVorlage`.
- `frontend/src/lib/components/shared/wetter-tab/ampelSchreiben.ts`: `tripSpeicherPayload`/`tripMetriken` (Trip, `display_config.metrics[]` mit `bucket`/`order`; die Mail sortiert nach `order`, `models._sorted_by_layout`), `vergleichSpeicherPayload`/`vergleichMetriken` (Orte, `active_metrics` in Listenfolge).
- `frontend/src/lib/components/shared/wetter-tab/wetterTabSpeicherung.ts`: reicht den Stand an die Payload-Bauer.
- UI-Einstieg: `organisms/wetter-tab/WetterTabInhalt.svelte` (`onUebernehmen`, `onZuruecksetzen`).

## Prüfstein
- Katalogfall `D-trip_vorlage-reihenfolge-frontend` (`tests/fixtures/einstellung_gleich_mail/fallliste_editor.json`), Test `frontend_seite_trip_vorlage_reihenfolge` in `editor_standard_gleich_ausgabe_3020.test.ts`; er prüfte nur den Trip ohne eigene Liste.

## Auswirkung auf eingefrorene Referenzen
- `ampel_zaehler_referenz_2988.json` (Rümpfe) bleibt unverändert: die Fälle hydrieren den Stand ohne Folgenwechsel (Hilfsfunktion in `zaehlerFaelle2988.ts`).
- `ampel_laden_referenz_2988.json` (`anlegen`, Orts-Vergleich mit Vorlagenwechsel): `active_metrics` stehen künftig in Vorlagen-Folge (Menge gleich, von Hand umgestellt).

## Mandanten/Kanäle
- Reine Frontend-Speicherlogik, keine neuen Endpoints; Mail-, Telegram-, SMS-Inhalt folgt derselben gespeicherten Folge.

## Analysis

- **Type:** Bugfix (Regelwiderspruch per PO-Entscheid 2026-11-30/12-01 aufgelöst), Umsetzung aus Cloud-Sitzung, Mac-Abnahme 2026-12-02.
- **Affected Files:** `wetterZustand.ts` (MODIFY, Kennzeichen `folgeNeu` in `mitVorlage`), `ampelSchreiben.ts` (MODIFY, Folge der Auswahl bei `folgeNeu`), `wetterTabSpeicherung.ts` (MODIFY, Weitergabe), Tests/Fixtures, ADR-0109 Nachtrag, Specs #2794/#3047.
- **Scope/Risk:** ca. 40 LoC Produktivcode, niedrig; nur Editor Reiter Wetter (geteilt route/vergleich).
- **Wechselwirkung #3358 (seit 2026-12-02 auf main):** Der Anlege-Effekt in `WetterTabInhalt.svelte:170` ruft ebenfalls `mitVorlage` und setzt damit `folgeNeu`. Folge: beim Anlegen mit Fortbewegungs-Vorlage wird die Vorlagen-Folge geschrieben — deckungsgleich mit der PO-Regel „wie beim Anlegen“ (feat_2794 AC-37 / Go `displayConfigAusVorlage`). Kein Konflikt; Regressionsnachweis über die Kerntests beider Issues auf dem Merge-Stand.
- **Technical Approach:** unverändert aus Spec `fix_3368_vorlage_reihenfolge.md`.
- **Open Questions:** keine (beide PO-Fragen im Issue entschieden).
