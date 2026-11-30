---
entity_id: bug_3363_abgeleitete_mit_abwaehlen
type: bugfix
created: 2026-11-30
updated: 2026-11-30
status: draft
version: "1.0"
workflow: "fix-3363-abgeleitete-mit-abwaehlen"
tags: [wetter-tab, abgeleitete-groessen, abwahl]
---

# Bug 3363 — „−" an Temperatur nimmt abgeleitete Größen mit

## Approval

- [x] Approved (PO-Entscheidung 2026-11-30 im Issue #3363, gilt als Freigabe)

## Purpose

Wer im Reiter Wetter die Temperatur (oder gefühlte Temperatur) mit „−" abwählt, soll auch Nacht-Tiefst, Tagestief und Tageshoch (bzw. die der gefühlten Temperatur) nicht mehr in Auswahl und Mail haben, wie #2454 AC-2 es verlangt.

## Source

- **File:** `frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts`
- **Identifier:** `ohneMetrik`

## Scope

- `ohneMetrik(stand, id, context)` entfernt im Trip zusätzlich die abgeleiteten Kinder des Elters, die lückenlos direkt hinter ihm stehen (mitgelaufen, Elter-Folge). Ein einzeln davor oder woanders stehendes Kind bleibt (DEC-6).
- Orts-Vergleich leitet nichts ab: dort entfernt „−" nur die eine Größe (Tabelle `ABWAHL_MIT_KINDERN`, keine Kontext-Weiche).
- `WetterTabInhalt.svelte` reicht den Kontext durch.
- Referenz-Fixture der Fälle `route|*|metrik_weg*`/`elter_weg*` (#2988) wird nachgezogen.
- Keine Python-Änderung: Die Mail folgt der gespeicherten Auswahl.

## Definition of Done

- Prüfstein `minus_elter_nimmt_mitgelaufene_kinder_mit` läuft ohne `todo` und unabgeschwächt grün.
- Alle Tests unter `shared/wetter-tab/__tests__` grün (außer dem fremden `todo` #3362).

## Test Plan

- `p5c_ableitung_hub_orte_ausgabe.test.ts`: Trip Temperatur (inkl. echter Python-Mail-Ausgabe), gefühlte Temperatur, Vergleich ohne Mitnahme.
- Zähler-/Rumpf-/Vorlagen-Referenztests (#2988) mit nachgezogener Referenz.

## Acceptance Criteria

- **AC-1:** Given ein Trip mit Temperatur, Nacht-Tiefst, Tagestief und Tageshoch in der Auswahl, When der Nutzer „−" an Temperatur drückt, Then stehen Tagestief und Tageshoch (mitgelaufen) weder in der Auswahl noch in der Mail.
- **AC-2:** Given ein Trip, in dem Nacht-Tiefst einzeln vor der Temperatur steht, When der Nutzer „−" an Temperatur drückt, Then bleibt Nacht-Tiefst in Auswahl und Mail stehen.
- **AC-3:** Given ein Trip mit gefühlter Temperatur und ihren abgeleiteten Größen, When der Nutzer „−" an gefühlter Temperatur drückt, Then gehen die mitgelaufenen abgeleiteten Größen mit, einzeln umgezogene bleiben.
- **AC-4:** Given ein Orts-Vergleich mit Temperatur in der Auswahl, When der Nutzer „−" an Temperatur drückt, Then wird nur die Temperatur entfernt und keine andere Größe.
