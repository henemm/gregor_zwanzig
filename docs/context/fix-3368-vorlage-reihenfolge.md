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
