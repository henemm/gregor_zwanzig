---
entity_id: fix_3358_vorlage_folgt_fortbewegung
type: module
created: 2026-11-30
updated: 2026-11-30
status: draft
version: "1.0"
tags: [wetter-tab, trip-anlegen, tempo, vorlage]
---

# Vorlage im Reiter Wetter folgt der Fortbewegung (Anlegen)

## Approval

- [ ] Approved

## Purpose

Beim Anlegen eines Trips waehlt der Reiter Wetter die Vorlage passend zur gewaehlten Fortbewegung vor
(Spec feat_3196_trip_tempo_etappen.md, AC-7). Die Zuordnung ging mit dem Loeschen des alten Reiters verloren.

## Source

- **File:** `frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte`, `frontend/src/lib/components/shared/wetter-tab/vorlageFortbewegung.ts`
- **Identifier:** `vorlageFuerFortbewegung`, Effekt „Vorlage folgt Fortbewegung"

## Scope

Nur Frontend (SvelteKit), Reiter Wetter im Anlege-Modus (`createMode`) fuer den Trip. Zuordnung: zu Fuss ->
alpen-trekking, Rad -> radtour, MTB -> radtour, Ski -> skitouren. Der Reiter wendet die Vorlage nur an, solange der
Nutzer im Reiter nichts angefasst hat und der Start frisch ist (noch keine gemeldete Ampel). Bearbeiten und Orts-Vergleich bleiben unveraendert.

## Estimated Scope

- **LoC:** ~30
- **Files:** 3 (Reiter, neues Zuordnungsmodul, Testdatei)
- **Effort:** low

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `wetterZustand.mitVorlage` | function | Vorlage uebernehmen (Auswahl, Grenzen, Alarmstufen) |
| `TripNewEditor.wetterAnlegeTrip` | prop | reicht `tempo` an den Reiter |

## Implementation Details

```
FORTBEWEGUNG_ZU_VORLAGE: fuss/rad/mtb/ski -> Vorlagen-ID (nur wenn im Katalog)
Effekt im Reiter: createMode && stand && !angefasst && frischerStart
  -> id = vorlageFuerFortbewegung(trip.tempo, vorlagen); wenn id != stand.vorlageId: stand = mitVorlage(...), melden
aendern(neu, vomNutzer=true) setzt angefasst; der Effekt ruft mit vomNutzer=false.
```

## Expected Behavior

- **Input:** `trip.tempo.fortbewegung` im Anlege-Reiter
- **Output:** Vorlage und Metrikauswahl der Vorlage, im Anlege-POST als `weatherConfig.ampel.template`
- **Side effects:** keine (kein Netz, kein PUT)

## Test Plan

- **AC-1:** `trip-new/__tests__/vorlage_folgt_fortbewegung_3358.test.ts`, vier Anlege-Faelle (zu Fuss, Rad, MTB, Ski) mit dem echten Instanz-Skript des Reiters; zuerst rot (Reiter ohne Aenderung, `todo` entfernt), dann gruen.
- **AC-2:** `trip-new/__tests__/vorlage_folgt_fortbewegung_3358_ac2_ac4.test.ts`, zwei Faelle: selbst gewaehlte Vorlage (Skitouren) bleibt beim Wechsel auf MTB; entfernte Metrik bleibt beim Wechsel auf Ski entfernt. Nachweis an der Mutation: ohne die Bedingung `angefasst` faellt der Test rot.
- **AC-3:** gleiche Datei wie AC-1, Faelle E102 (Bearbeiten, Trip mit Rad: Metrikwahl bleibt, Oeffnen schreibt nichts, Gegenprobe mit PUT).
- **AC-4:** `..._ac2_ac4.test.ts`, Trip traegt schon die Ampel Skitouren, Fortbewegung Rad aendert sie nicht, der Anlege-POST traegt Skitouren. Nachweis an der Mutation: ohne die Bedingung `frischerStart` faellt der Test rot.
- Dazu die Nachbartests von Reiter Wetter, Trip-Anlegen und Trip-Detail als Regression.

## Definition of Done

- Die vier Anlege-Faelle sind ohne `todo` gruen, rot nachgewiesen vor der Umsetzung.
- Bearbeiten (E102) gruen: Metrikwahl bleibt, Oeffnen schreibt nichts.
- Nachbartests gruen, Qualitaets-Gate im Datei-Modus, Adversary mit Mutations-Gegenprobe.

## Acceptance Criteria

- **AC-1:** Given der Nutzer legt einen Trip an und hat im Reiter Wetter nichts geaendert / When er als Fortbewegung MTB waehlt / Then ist im Reiter Wetter die Vorlage Radtour vorgewaehlt und der Anlege-POST traegt sie (Rad ebenfalls Radtour, Ski Skitouren, zu Fuss Alpen-Trekking).
- **AC-2:** Given der Nutzer hat im Reiter Wetter beim Anlegen eine Metrik entfernt oder die Vorlage selbst gewaehlt / When er danach die Fortbewegung wechselt / Then bleiben seine Metrikwahl und Vorlage unveraendert.
- **AC-3:** Given ein vorhandener Trip mit Fortbewegung Rad / When der Nutzer ihn bearbeitet und den Reiter Wetter oeffnet / Then bleiben Vorlage und Metrikwahl stehen und das Oeffnen schreibt nichts.
- **AC-4:** Given der Reiter Wetter wird beim Anlegen neu aufgebaut (Wechsel Desktop/Mobil) / When bereits eine Ampel gemeldet ist / Then ueberschreibt die Fortbewegung die gemeldete Vorlage nicht.

## Known Limitations

- Eine Vorlage, die im Katalog fehlt, wird nicht angewandt; die Vorbelegung bleibt dann wie sie ist.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Wiederherstellung einer bestehenden, freigegebenen Zuordnung (feat_3196 AC-7), keine neue Entscheidungsflaeche.

## Changelog

- 2026-11-30: Initial spec created (#3358)
