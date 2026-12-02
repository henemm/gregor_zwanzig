---
entity_id: fix_3368_vorlage_reihenfolge
type: module
created: 2026-11-30
updated: 2026-11-30
status: approved
version: "1.0"
tags: [hub, reiter, wetter, vorlage, reihenfolge, epic-2791]
---

# „Vorlage übernehmen“ übernimmt die Reihenfolge der Vorlage (#3368)

## Approval

- [x] Approved (PO-Entscheidungen 2026-11-30 und 2026-12-01 im Issue #3368; Freigabe im Auto-Modus per auto-approve)

## Purpose

Im Hub (Trip und Orts-Vergleich) übernimmt „Vorlage übernehmen“ bzw. „Zurücksetzen“ (beides ausdrücklich entschieden: 2026-11-30 übernehmen, 2026-12-01 Zurücksetzen gleich) auch die Reihenfolge der Größen der Vorlage, nicht nur Auswahl und Grenzen. Das gilt auch, wenn das Abo schon eine eigene Metrik-Liste hat. #3047 AC-16 ist für diesen Fall gegen #2794 AC-37 entschieden (ADR-0109 Nachtrag 2026-11-30).

## Source

- **Files:** `frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts`, `ampelSchreiben.ts`, `wetterTabSpeicherung.ts`
- **Identifier:** `mitVorlage`, `WetterStand.folgeNeu`, `tripMetriken`, `vergleichMetriken`

Schicht: Frontend (SvelteKit). Keine Go- oder Python-Änderung; Go `displayConfigAusVorlage` (Anlegen) und der Python-Lader lesen `metrics[]` bzw. `active_metrics` unverändert.

> Querschnitt: geteilter Code unter `shared/wetter-tab/` für `context = route | vergleich` (keine neue Komponente, kein Pendant-Verstoß). Keine Nutzerdaten-Endpoints, keine neue Mandantenlogik. Kanäle: die gespeicherte Folge speist E-Mail, Telegram, SMS und Premium-SMS gleichermaßen.

## Estimated Scope

- **LoC:** ca. 40 Produktivcode, ca. 70 Test.

## Scope

- „Vorlage übernehmen“ und „Zurücksetzen“ setzen am Bearbeitungsstand ein Kennzeichen `folgeNeu`.
- Beim Speichern mit `folgeNeu` stehen die gewählten Größen in der Folge der Auswahl (= Folge der Vorlage): Trip `metrics[]` mit `bucket: primary` und fortlaufendem `order` (die Mail sortiert danach), nicht gewählte Einträge dahinter in ihrer bisherigen Folge; Orte `active_metrics` in Listenfolge der Auswahl, Auswertungen einer Größe bleiben beisammen.
- Ohne `folgeNeu` (Metrik entfernen/hinzufügen, Grenzen, Alarmstufe) bleibt #2794 AC-37: bestehende Folge, Neues hinten.
- Nebenwirkung, vom PO am 2026-12-01 gedeckt: Anlegen eines Orts-Vergleichs mit Vorlagenwechsel schreibt `active_metrics` in Vorlagen-Folge statt Katalog-Folge (geteilter Code).
- Nicht im Scope: „Eigene Vorlage übernehmen“, Anlege-Kette im Trip (Go schreibt die Folge bereits), Reihenfolge-Änderung in „Was steht wo“.

## Definition of Done

- [x] Katalogfall `D-trip_vorlage-reihenfolge-frontend` grün, Test deckt Trip ohne und mit eigener Liste ab, dazu Orts-Vergleich.
- [x] ADR-0109 Nachtrag, ADR-Index, Spec-Zeilen #2794 AC-37 und #3047 AC-16 angepasst.
- [ ] Kern-Tests (Frontend) grün, Qualitäts-Gate, Adversary mit Mutationsprobe, CI-Checks grün.

## Test Plan

Alle Frontend-Fälle in `frontend/src/lib/components/shared/wetter-tab/__tests__/editor_standard_gleich_ausgabe_3020.test.ts`, echte Funktionen (Stand, Speicher-Nutzlast, Python-Orakel für Mail und Karte), kein Mock:

| AC | Test |
|---|---|
| AC-1 | `frontend_seite_trip_vorlage_reihenfolge_eigene_liste` |
| AC-2 | `frontend_seite_orte_vorlage_reihenfolge_eigene_liste` |
| AC-3 | `frontend_seite_trip_vorlage_reihenfolge` (Katalogfall `D-trip_vorlage-reihenfolge-frontend`) |
| AC-4 | `frontend_seite_trip_ohne_vorlage_folge_bleibt`, `frontend_seite_orte_ohne_vorlage_folge_bleibt` (dazu die Regressionstests unter `shared/wetter-tab/__tests__`, u. a. `p5c_ableitung_hub_orte_ausgabe.test.ts`) |
| AC-5 | `tests/test_adr_nachtrag_3368.py` (Nachtrag und Spec-Verweise), `tests/test_adr_index_drift.py` (Index) |
| AC-6 | `frontend_seite_trip_zuruecksetzen_reihenfolge` |

- Regression: alle Tests unter `shared/wetter-tab/__tests__`, `src/lib/__tests__/rework_3020_rueckbau_waechter.test.ts`; Python `tests/tdd/test_einstellung_gleich_mail_fallliste.py`.
- RED zuerst: die Fälle mit eigener Liste schlugen vor der Umsetzung fehl; Mutation (Kennzeichen in `mitVorlage` entfernt) macht AC-1, AC-2, AC-6 rot.

## Acceptance Criteria

- **AC-1:** Given ein Trip mit eigener Metrik-Liste in der Folge Wind, Niederschlag, Temperatur, Böen und eine Vorlage mit der Folge Böen, Temperatur, Niederschlag, Wind / When der Nutzer im Hub „Vorlage übernehmen“ wählt und gespeichert wird / Then steht die gespeicherte Folge der Metriken und die Folge der Mail in der Vorlagen-Folge Böen, Temperatur, Niederschlag, Wind.
- **AC-2:** Given ein Orts-Vergleich mit eigener `active_metrics`-Liste in der Folge Wind, Niederschlag, Temperatur, Böen und dieselbe Vorlage / When der Nutzer „Vorlage übernehmen“ wählt und gespeichert wird / Then stehen die gespeicherten `active_metrics` und die Folge der Mail in der Vorlagen-Folge.
- **AC-3:** Given ein Trip ohne eigene Metrik-Liste / When die Vorlage übernommen und gespeichert wird / Then gilt unverändert die Vorlagen-Folge in Stand, Speicherung, Mail und Karte (Katalogfall `D-trip_vorlage-reihenfolge-frontend`).
- **AC-4:** Given ein Abo, in dem der Nutzer eine Metrik entfernt, hinzufügt oder eine Grenze ändert, ohne eine Vorlage zu übernehmen / When gespeichert wird / Then bleibt die Folge der bestehenden Liste und Neues steht hinten (#2794 AC-37 unverändert).
- **AC-5:** Given der ADR-Index und die Spec-Zeilen / When #3368 geliefert ist / Then trägt ADR-0109 den Nachtrag 2026-11-30 (mit Entscheidung 2026-12-01) und die Zeilen #2794 AC-37 und #3047 AC-16 verweisen darauf (keine stille Ablösung).
- **AC-6:** Given ein Trip, dessen Vorlage schon gilt, dessen gespeicherte Liste aber eine andere Folge trägt / When der Nutzer „Zurücksetzen“ wählt und gespeichert wird / Then steht die gespeicherte Folge in der Vorlagen-Folge, genau wie nach „Vorlage übernehmen“ (PO-Entscheidung 2026-12-01).

## Changelog

- 2026-11-30: Erstfassung (PO-Entscheidung 2026-11-30 im Issue #3368).
- 2026-12-01: AC-6 (Zurücksetzen) ergänzt, Test Plan je AC benannt (PO-Entscheidung 2026-12-01).
