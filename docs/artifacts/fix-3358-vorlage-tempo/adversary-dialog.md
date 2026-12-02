# Adversary Dialog — fix-3358-vorlage-tempo
Spec: docs/specs/modules/fix_3358_vorlage_folgt_fortbewegung.md
Datum: 2026-12-02 16:20

## Checkliste
- [x] **Input:** `trip.tempo.fortbewegung` im Anlege-Reiter
- [x] **Output:** Vorlage und Metrikauswahl der Vorlage, im Anlege-POST als `weatherConfig.ampel.template`
- [x] **Side effects:** keine (kein Netz, kein PUT)
- [x] **AC-1:** Given der Nutzer legt einen Trip an und hat im Reiter Wetter nichts geaendert / When er als Fortbewegung MTB waehlt / Then ist im Reiter Wetter die Vorlage Radtour vorgewaehlt und der Anlege-POST traegt sie (Rad ebenfalls Radtour, Ski Skitouren, zu Fuss Alpen-Trekking).
- [x] **AC-2:** Given der Nutzer hat im Reiter Wetter beim Anlegen eine Metrik entfernt oder die Vorlage selbst gewaehlt / When er danach die Fortbewegung wechselt / Then bleiben seine Metrikwahl und Vorlage unveraendert.
- [x] **AC-3:** Given ein vorhandener Trip mit Fortbewegung Rad / When der Nutzer ihn bearbeitet und den Reiter Wetter oeffnet / Then bleiben Vorlage und Metrikwahl stehen und das Oeffnen schreibt nichts.
- [x] **AC-4:** Given der Reiter Wetter wird beim Anlegen neu aufgebaut (Wechsel Desktop/Mobil) / When bereits eine Ampel gemeldet ist / Then ueberschreibt die Fortbewegung die gemeldete Vorlage nicht.

## Dialog

### Runde 1
**Adversary:** Tests (12) gruen, Regression wetter-tab + trip-new: 1665/1665 (adversary-tests-mac.txt, adversary-regression-mac.txt). Code reference: frontend/src/lib/components/shared/wetter-tab/vorlageFortbewegung.ts:8 (Zuordnung fuss/rad/mtb/ski) und :20 (null bei fehlendem Tempo/unbekannter Vorlage). Code reference: frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte:167 (Effekt) und :152 (aendern). Fragen: (a) setzen die neuen aendern()-Aufrufer aus main (#3363 entfernen/Abwahl :217, hinzufuegen :220, Was-steht-wo Karte, Alarm-ab :309/:325) `angefasst`? Ja, alle rufen aendern(...) mit Default vomNutzer=true (WetterTabInhalt.svelte:153); nur der Effekt ruft mit false (:170). Kein weiterer direkter `stand =`-Schreibzugriff ausser Initialisierung :137, aendern :157 und neuGeladen :174 (nur Bearbeiten-Pfad). (b) Schleife mit eigener Meldung? Effekt liest stand, daten, trip.tempo; mitVorlage setzt vorlageId=id (wetterZustand.ts:185-188), danach id===stand.vorlageId, Effekt beendet; Test "zu Fuss -> Rad -> Ski" belegt zwei Wechsel ohne Endlosschleife. (c) Orts-Vergleich: createMode wird nur im Trip-Anlegen gesetzt, Vergleich liefert trip undefined, Effekt kehrt zurueck (vorlageFuerFortbewegung(undefined) = null). (d) Kein Netz/PUT: Effekt ruft nur aendern -> melden (Anlege-Speicherer, kein PUT); Tests AC-3 pruefen kein PUT.
**Implementierer:** keine Einwaende.

### Runde 2
**Adversary:** Mutations-Gegenprobe (mutation-mac.txt): 13 Mutationen, 11 gefangen, 2 uebergelebt: createMode im Effekt allein (M5) bzw. in frischerStart allein (M11) entfernt, jeweils 12/12 gruen. Beides aequivalent, weil sich beide Bedingungen gegenseitig absichern (Doppelsicherung); gemeinsam entfernt faellt der AC-3-Test rot. Kein Finding, aber Hinweis. Fehlende Pruefung eines Orts-Vergleich-Tests: Vergleichs-Kontext hat kein tempo, Regressionssuite wetter-tab (1665) gruen. Zweite Pflichtfrage: Testdaten passen (Vorlagen alpen-trekking/radtour/skitouren im Test-Katalog, Wechsel mit zwei Aenderungen). Restrisiko: Effekt nutzt nicht-reaktive Merker; wenn Nutzer die Vorlage manuell auf dieselbe ID setzt, ist angefasst gesetzt (gewollt, AC-2).
**Implementierer:** nimmt Hinweis zu M5/M11 zur Kenntnis, kein Handlungsbedarf.

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict

Confirmation: AC-1 / Code reference: frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte:167 / Evidence: Effekt setzt Vorlage je Fortbewegung, Tests mtb/rad/ski/fuss gruen, M3/M8/M9 gefangen / Status: CONFIRMED
Confirmation: AC-2 / Code reference: frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte:153 / Evidence: angefasst-Merker, M1/M4/M10/M12 gefangen / Status: CONFIRMED
Confirmation: AC-3 / Code reference: frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte:139 / Evidence: frischerStart nur im createMode, Bearbeiten-Tests (kein PUT) gruen / Status: CONFIRMED
Confirmation: AC-4 / Code reference: frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte:139 / Evidence: frischerStart false bei gemeldeter Ampel, M2/M6 gefangen / Status: CONFIRMED
Confirmation: Zuordnung / Code reference: frontend/src/lib/components/shared/wetter-tab/vorlageFortbewegung.ts:8 / Evidence: vier Zuordnungen, M3/M8/M9 gefangen / Status: CONFIRMED

VERDICT: VERIFIED
Tests: 12 passed (Ziel), 1665 passed (Regression), 0 failed. Mutationen 11/13 gefangen, 2 aequivalent uebergelebt (nur gemeinsam wirksam, dann gefangen).

## Code-Referenzen

Code reference: frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte:167
Code reference: frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte:153
Code reference: frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte:139
Code reference: frontend/src/lib/components/shared/wetter-tab/vorlageFortbewegung.ts:8
Code reference: frontend/src/lib/components/shared/wetter-tab/vorlageFortbewegung.ts:20

## Geprüfte Dateien

- sha256:7a8435016deb209720ccc5498af614823c8bc73f30425a48df7b015f98193ef2  frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte
- sha256:3ed9c6c641e30e4267e5ec50f51e70f1d9fdb6dd80efb11772157c864394f9e4  frontend/src/lib/components/shared/wetter-tab/vorlageFortbewegung.ts

## Prüfbasis

- base: edfb013726007209b98a421d0fa812367226bdd5
- blob:aa542da9de20a0be55b935b58e1da65e1ddbda40  frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte
- blob:0e1481892a600a1480ea8edb6652bd48a489fadb  frontend/src/lib/components/shared/wetter-tab/vorlageFortbewegung.ts
- fp:612ffe2646db46b1798a6827aca9cae666847e32953221d566a9d2c4e1e6800d  frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte
- fp:fa61822ebb57a197e48fb4926e2e381d0fc847a8b512192022a0ce62cd7014c4  frontend/src/lib/components/shared/wetter-tab/vorlageFortbewegung.ts
