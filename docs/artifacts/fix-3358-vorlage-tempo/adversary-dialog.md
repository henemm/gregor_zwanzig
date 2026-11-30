# Adversary Dialog — fix-3358-vorlage-tempo
Spec: docs/specs/modules/fix_3358_vorlage_folgt_fortbewegung.md
Datum: 2026-11-30 22:01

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
**Adversary:** Basislauf 9/9 gruen. Zuordnung gegen 71c27e1^ (WeatherMetricsTab Z. 647-660) identisch (fuss alpen-trekking, rad/mtb radtour, ski skitouren). Mutationen M1..M14 per String-Ersetzung, Sicherung im Scratchpad, danach Diff identisch.
Code reference: frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte:167
Code reference: frontend/src/lib/components/shared/wetter-tab/vorlageFortbewegung.ts:9
Code reference: frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte:139
Ergebnis: gefangen M1 (angefasst), M2 (frischerStart), M4/M8/M9/M10 (Tabelle), M7 (Aufruf entfernt), M12, M14. NICHT gefangen: M3 (createMode im Effekt entfernt), M13 (createMode in frischerStart entfernt), M5 (vomNutzer=true), M6 (Guard id!==vorlageId), M11 (Katalogpruefung).
Finding F001 (MEDIUM, edge_case): M5 vomNutzer=true blieb gruen; kein Test prueft, dass die Vorlage einem zweiten Wechsel (fuss, rad, ski) folgt und der POST die letzte traegt. Code reference: frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte:170
Finding F002 (LOW, edge_case): M11 Katalogpruefung blieb gruen; es gab keinen Einzeltest fuer vorlageFuerFortbewegung bei fehlender Vorlage. Code reference: frontend/src/lib/components/shared/wetter-tab/vorlageFortbewegung.ts:19
Finding F003 (LOW, anti_pattern): M3 und M13 einzeln aequivalent (doppelte Absicherung des Bearbeiten-Falls), Bearbeiten ohne gespeicherte Ampel war ungetestet. Code reference: frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte:168
Beobachtung F004 (LOW, Hinweis): M6 (Guard entfernt) im Pruefstand nicht fangbar, weil der Pruefstand Effekte einmalig ausfuehrt; in Svelte waere es eine Effekt-Schleife. Guard steht im Code, kein Handlungsbedarf. Code reference: frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte:170
Wirkung am Nutzerziel: TripNewEditor reicht tempo ueber wetterAnlegeTrip (Zeile 476 mit stubTrip) und handleWetterAnlegeStand uebernimmt weatherConfig.ampel in den POST; der Test prueft staende.at(-1).weatherConfig.ampel.template (die Nutzlast), nicht nur die Anzeige. Code reference: frontend/src/lib/components/trip-new/TripNewEditor.svelte:485
Orts-Vergleich: context vergleich uebergibt kein trip, trip?.tempo ist undefined, vorlageFuerFortbewegung liefert null, Effekt wirkungslos. Code reference: frontend/src/lib/components/compare-new/CompareNewEditor.svelte:560
**Implementierer:** (Adversary schliesst die Testluecken selbst.)

### Runde 2
**Adversary:** Drei Tests in vorlage_folgt_fortbewegung_3358_ac2_ac4.test.ts ergaenzt (Folgen bei zweitem Wechsel, Katalog fehlt, Bearbeiten ohne Ampel). Neu: M5 ROT, M11 ROT, Doppelmutation M3+M13 ROT; M3/M13/M6 einzeln bleiben aequivalent (Absicht: redundante Guards). Original gruen, 12/12. Metrikwahl bei ungesichertem Stand: E-Tests (inst.u.entfernen, Wechsel) bleiben gruen und M1 faengt es.
Code reference: frontend/src/lib/components/trip-new/__tests__/vorlage_folgt_fortbewegung_3358_ac2_ac4.test.ts:100
Hinweis F005 (MEDIUM, Produktgrenze, nicht Spec-Verstoss): Auf Mobil wird der Reiter neu aufgebaut; hat er schon eine Ampel gemeldet (z.B. Standard Fuss), folgt eine spaetere Fortbewegungsaenderung nicht (AC-4 so gewollt). Desktop haelt den Reiter gemountet und folgt. Code reference: frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte:139
**Implementierer:** keine Antwort noetig, Findings F001 bis F003 behoben.

Confirmation:
  AC: AC-1
  Code reference: frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte:167
  Evidence: Effekt wendet Vorlage der Fortbewegung an; Tests fuss/rad/mtb/ski und Nutzlast weatherConfig.ampel.template
  Status: CONFIRMED

Confirmation:
  AC: AC-2
  Code reference: frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte:153
  Evidence: aendern(neu, vomNutzer=true) setzt angefasst, Effekt bricht dann ab; M1 rot
  Status: CONFIRMED

Confirmation:
  AC: AC-3
  Code reference: frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte:168
  Evidence: createMode-Guard und frischerStart; E102 plus Test ohne Ampel, kein PUT
  Status: CONFIRMED

Confirmation:
  AC: AC-4
  Code reference: frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte:139
  Evidence: frischerStart nur ohne gemeldete Ampel; M2 rot
  Status: CONFIRMED

## Herkunft der Vorbedingungen

Testdaten: echte /api/metrics und /api/templates (live()), Ersatz-Server fuer Bearbeiten; keine Mocks der Pruefobjekte.

## Verdict
**VERIFIED**

Alle Punkte (Input, Output, Side effects, AC-1 bis AC-4) belegt; Findings F001 bis F003 durch Zusatztests geschlossen, F004/F005 Hinweise.

## Geprüfte Dateien

- sha256:6ac4355f43f28df59348ad86061113fe4ab217b4cea603808973910798ccf06d  frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte
- sha256:3ed9c6c641e30e4267e5ec50f51e70f1d9fdb6dd80efb11772157c864394f9e4  frontend/src/lib/components/shared/wetter-tab/vorlageFortbewegung.ts
- sha256:b882f23088943546cfd1758dd82e7ed6544d04a9291f8d11f5147e2559de150b  frontend/src/lib/components/trip-new/__tests__/vorlage_folgt_fortbewegung_3358_ac2_ac4.test.ts

## Prüfbasis

- base: f6b5152b0192c75794f2b5abed754f2d0e9fab59
- blob:abb6bc02b823a1b87d9ac3727589c328df9a1814  frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte
- blob:0e1481892a600a1480ea8edb6652bd48a489fadb  frontend/src/lib/components/shared/wetter-tab/vorlageFortbewegung.ts
- blob:5029049070ef2b8a1a11f6fb83e38937b1e762ae  frontend/src/lib/components/trip-new/__tests__/vorlage_folgt_fortbewegung_3358_ac2_ac4.test.ts

## Geprüfte Dateien

- sha256:6ac4355f43f28df59348ad86061113fe4ab217b4cea603808973910798ccf06d  frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte
- sha256:3ed9c6c641e30e4267e5ec50f51e70f1d9fdb6dd80efb11772157c864394f9e4  frontend/src/lib/components/shared/wetter-tab/vorlageFortbewegung.ts
- sha256:b882f23088943546cfd1758dd82e7ed6544d04a9291f8d11f5147e2559de150b  frontend/src/lib/components/trip-new/__tests__/vorlage_folgt_fortbewegung_3358_ac2_ac4.test.ts

## Prüfbasis

- base: f6b5152b0192c75794f2b5abed754f2d0e9fab59
- blob:abb6bc02b823a1b87d9ac3727589c328df9a1814  frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte
- blob:0e1481892a600a1480ea8edb6652bd48a489fadb  frontend/src/lib/components/shared/wetter-tab/vorlageFortbewegung.ts
- blob:5029049070ef2b8a1a11f6fb83e38937b1e762ae  frontend/src/lib/components/trip-new/__tests__/vorlage_folgt_fortbewegung_3358_ac2_ac4.test.ts
