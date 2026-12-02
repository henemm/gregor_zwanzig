# Adversary Dialog — fix-3363-abgeleitete-mit-abwaehlen
Spec: docs/specs/bugfix/bug_3363_abgeleitete_mit_abwaehlen.md
Datum: 2026-12-02 (Merge-Stand c567cba48, unabhängige Prüfung)

## Checkliste
- [x] **AC-1:** Given ein Trip, in dem Nacht-Tiefst, Tagestief und Tageshoch mit der Temperatur hinzugekommen sind (sie stehen direkt hinter ihr), When der Nutzer „−" an Temperatur drückt, Then stehen Temperatur, Nacht-Tiefst, Tagestief und Tageshoch weder in der Auswahl noch in der Mail.
- [x] **AC-2:** Given ein Trip, in dem Nacht-Tiefst einzeln vor der Temperatur steht, When der Nutzer „−" an Temperatur drückt, Then bleibt Nacht-Tiefst in Auswahl und Mail stehen.
- [x] **AC-3:** Given ein Trip mit gefühlter Temperatur und ihren abgeleiteten Größen, When der Nutzer „−" an gefühlter Temperatur drückt, Then gehen die mitgelaufenen abgeleiteten Größen mit, einzeln umgezogene bleiben.
- [x] **AC-4:** Given ein Orts-Vergleich mit Temperatur in der Auswahl, When der Nutzer „−" an Temperatur drückt, Then wird nur die Temperatur entfernt und keine andere Größe.

## Dialog

### Runde 1
**Adversary:** Testlauf benannter Dateien auf Merge-Stand: 1381 pass, 0 fail. Aufrufer-Suche über frontend/src (ts+svelte, ohne __tests__): `ohneMetrik` hat genau EINEN Produktiv-Aufrufer (WetterTabInhalt.svelte:203, `Z.ohneMetrik(stand!, id, context)`). Die durch den Merge (#3381/#3378/#3362/#3367) hinzugekommenen Pfade (Karte, Vorlagen-Wechsel, Ampel) rufen `ohneMetrik` nicht; die Karte meldet über den Reiter (`entfernen`). Vorlagen-Wechsel nutzt `AUSWAHL_ABLEITUNG[context]` (wetterZustand.ts:188/197), keine Abwahl. Kein neuer Abwahl-Pfad ohne Kontext. Mutationen M1–M9 (unten).
**Implementierer:** (nicht beteiligt, Kontextisolation)

### Runde 2
**Adversary:** Randfälle: Elter nicht in Auswahl (indexOf=-1 → Schleife startet bei 0, wird durch `i > 0` abgefangen), Kind eines anderen Elters direkt hinter Elter (wird nicht mitgenommen, `filter(parent===elter)`), Reihenfolge Tagestief/Tageshoch beliebig (Set), Kind nicht direkt dahinter (bleibt), Vergleich (kein Mitnehmen). Alle durch Tests oder Code abgedeckt. Überlebende Mutation M9 (siehe F001, LOW). Der Test trip_anlegen_karte_verdrahtung_3305 wurde angepasst (`bleibt` = Metrik ohne Präfix `weg`): akzeptabel, da die Abwahl semantisch jetzt Kinder mitnimmt; schwächt aber den Test nur im Auswahlkriterium (F002, LOW). Die Golden-Fixture ampel_zaehler_referenz_2988.json wurde per dokumentierter PO-Entscheidung (2026-11-30) von Hand nachgezogen.
**Implementierer:** (nicht beteiligt)

## Confirmations
Confirmation: AC-1 — Code reference: frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts:218 (`ohneMetrik` entfernt id + `mitgelaufeneKinder`, Zeile 203) ; Evidence: Test trip_minus_temperatur_nimmt_kinder_mit_verdrahtet (über echtes WetterTabInhalt `entfernen`) grün; Mutation M2/M8 rot. Status: CONFIRMED
Confirmation: AC-2 — Code reference: frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts:203-207 (nur lückenlos direkt hinter Elter); Evidence: minus_elter_nimmt_mitgelaufene_kinder_mit + minus_elter_laesst_kind_stehen_das_nicht_direkt_hinter_ihm_steht grün; Mutation M4 rot. Status: CONFIRMED
Confirmation: AC-3 — Code reference: frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts:204 (Kinder aus DERIVED_METRIC_RULES je Elter, wind_chill*); Evidence: minus_gefuehlte_temperatur_nimmt_ihre_kinder_mit_einzeln_umgezogene_bleiben grün; M6/M7 rot. Status: CONFIRMED
Confirmation: AC-4 — Code reference: frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte:203 (context durchgereicht) und wetterZustand.ts:213 (`vergleich: () => []`); Evidence: vergleich_minus_temperatur_nimmt_nur_temperatur_verdrahtet grün; M1 und M3 rot. Status: CONFIRMED

## Findings
Finding:
  ID: F001
  Severity: LOW
  Category: edge_case
  Code reference: frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts:205
  Description: `for (let i = auswahl.indexOf(elter) + 1; i > 0 && ...)` — Wächter `i > 0` für „Elter nicht in Auswahl". Mutation `i >= 0` bleibt grün: ohne Wächter würde bei fehlendem Elter ein Kind an Position 0 mitentfernt.
  Spec requirement: AC-2 — einzeln stehende Kinder bleiben
  Conflict: kein Test für ohneMetrik mit nicht gewähltem Elter. Über die UI nicht erreichbar („−" nur an gewählter Zeile), daher nur Härtungslücke.
  Remediation: Test `ohneMetrik(auswahl ['temperature_night','wind'], 'temperature')` bleibt unverändert.

Finding:
  ID: F002
  Severity: LOW
  Category: anti_pattern
  Code reference: frontend/src/lib/components/trip-new/__tests__/trip_anlegen_karte_verdrahtung_3305.test.ts:239
  Description: `bleibt = k.ids.find((id) => id !== weg && !id.startsWith(weg))` — Präfix-Heuristik statt expliziter ID.
  Spec requirement: AC-1 (Abwahl nimmt Kinder mit; Testdaten müssen dazu passen)
  Conflict: Test funktioniert, ist aber an Namensschema gekoppelt.
  Remediation: explizite Metrik-ID wählen.

## Mutationen (String-Ersetzung, Sicherung im Scratchpad, jeweils zurückgenommen)
- M1 Context in WetterTabInhalt.svelte:203 nicht durchreichen: ROT (vergleich_minus_temperatur…_verdrahtet)
- M2 route → keine Kinder: ROT (5 Tests)
- M3 vergleich → mit Kindern: ROT (2 Tests)
- M4 alle folgenden Einträge statt nur Kinder: ROT (5 Tests)
- M5 Kind-Filter wirkungslos: ROT (3 Tests)
- M6 parent-Filter invertiert: ROT (5 Tests)
- M7 Kinder aller Eltern: ROT (4 Tests)
- M8 nur id entfernt (Fix ausgebaut): ROT (5 Tests, auch verdrahtet)
- M9 `i > 0` → `i >= 0`: GRÜN (F001, LOW)
Wiederherstellung per `diff` gegen Sicherung belegt (wetterZustand.ts, WetterTabInhalt.svelte identisch).

## Herkunft der Vorbedingungen
- Auswahl-Fixtures (BESTAND_A/B) stammen aus bestehenden p5c-Tests; Golden-Sollwerte (zaehler-Referenz) per PO-Entscheidung 2026-11-30 von Hand nachgezogen, in `_quelle` dokumentiert.

## Verdict
**VERIFIED** — Tests: 1381 pass, 0 fail; 4/4 ACs bestätigt; 8 von 9 Mutationen gefangen, M9 (LOW, nicht UI-erreichbar) überlebt.

## Geprüfte Dateien

- sha256:fa8dd3c60685ca78bd94615f62f6e7556e9d6d9a42be3c297c6417c40a92f396  frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts
- sha256:c8c13a559fb0e4898cf04fc466f7fe76140cd1a9b7f215045f749f4edba615dc  frontend/src/lib/components/trip-new/__tests__/trip_anlegen_karte_verdrahtung_3305.test.ts

## Prüfbasis

- base: 67e9ff27bfa29466f8c9575131f3ca1c5fbb6248
- blob:e75b2ea4185357be4e828e42668c23a825ffb597  frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts
- blob:f58869c62fdcd5194bef0dbc4544c6ca5c229d0c  frontend/src/lib/components/trip-new/__tests__/trip_anlegen_karte_verdrahtung_3305.test.ts
- fp:20ff5e33379bc3689d552c7ab530b917e614a8e95e8ceab622828eed3fb3d095  frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts
- fp:1c42257ba6080deb8c7005b13cbb60bcff3bb4b29dcd325574d3facecff8623e  frontend/src/lib/components/trip-new/__tests__/trip_anlegen_karte_verdrahtung_3305.test.ts

## Geprüfte Dateien

- sha256:fa8dd3c60685ca78bd94615f62f6e7556e9d6d9a42be3c297c6417c40a92f396  frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts
- sha256:c8c13a559fb0e4898cf04fc466f7fe76140cd1a9b7f215045f749f4edba615dc  frontend/src/lib/components/trip-new/__tests__/trip_anlegen_karte_verdrahtung_3305.test.ts

## Prüfbasis

- base: 67e9ff27bfa29466f8c9575131f3ca1c5fbb6248
- blob:e75b2ea4185357be4e828e42668c23a825ffb597  frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts
- blob:f58869c62fdcd5194bef0dbc4544c6ca5c229d0c  frontend/src/lib/components/trip-new/__tests__/trip_anlegen_karte_verdrahtung_3305.test.ts
- fp:20ff5e33379bc3689d552c7ab530b917e614a8e95e8ceab622828eed3fb3d095  frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts
- fp:1c42257ba6080deb8c7005b13cbb60bcff3bb4b29dcd325574d3facecff8623e  frontend/src/lib/components/trip-new/__tests__/trip_anlegen_karte_verdrahtung_3305.test.ts
