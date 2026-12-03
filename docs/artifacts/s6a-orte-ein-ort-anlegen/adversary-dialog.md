# Adversary Dialog — s6a-orte-ein-ort-anlegen (Nachprüfung nach BROKEN, Runde 2)
Spec: docs/specs/modules/feat_3587_orte_ein_ort_anlegen.md
Datum: 2026-12-02

## Checkliste
- [x] **Input:** Nutzer wählt im Anlege-Assistenten der Orte genau einen Ort.
- [x] **Output:** Schritt „Orte“ erledigt, „Weiter“/Reiter frei, Zähler „passt“, Status/Startseite „1 Ort“ / „1 location“; null Orte bleibt gesperrt.
- [x] **Side effects:** keine.
- [x] **AC-1:** CONFIRMED — anlegen_ein_ort_3587.test.ts (ac1, Instanz-Test); Code frontend/src/lib/utils/cockpitHelpers568.ts:116 (Startseiten-Checkliste), Assistenten-Mutationen M1/M2 aus Runde 1 gefangen.
- [x] **AC-2:** CONFIRMED — ac2_null_orte_bleibt_gesperrt_mit_neuem_text; keine „2 Orte“-Schwelle mehr in Frontend, Go, Python (Grep unten).
- [x] **AC-3:** CONFIRMED — ac3_zaehler_ein_ort_passt; M4-M6d aus Runde 1 gefangen.
- [x] **AC-4:** CONFIRMED — ac4_mit_standardwerten_anlegen_ab_einem_ort (abgefangener fetch, genau ein Ort).
- [x] **AC-5:** CONFIRMED — ac5 DE/EN; M8/M9 gefangen.
- [x] **AC-6:** CONFIRMED — ac6_en_texte; M10-M17 gefangen.
- [x] **F001 behoben:** CONFIRMED — Code reference: frontend/src/lib/utils/cockpitHelpers568.ts:116 (`locCount >= 1`), firstIncompleteCompare (Zeile ~162) nutzt setupStepCompare; 1-Ort-Abo gilt als vollständig, 0 Orte bleibt offen.
Code reference: frontend/src/lib/utils/cockpitHelpers568.ts:116 (`done: locCount >= 1`, F001-Fix; firstIncompleteCompare nutzt setupStepCompare)

## Dialog

### Runde 1
**Adversary:** 14 benannte Testdateien (alle mit Bezug #3587, inkl. issue_568_home_redesign.test.ts) laufen 411/411 grün (test-output-adversary.txt). Fix-Diff umfasst genau 2 Dateien (cockpitHelpers568.ts:82/116, vier neue Tests). Mutation M19 erneut:
- M19a `locCount >= 1` → `>= 2`: ROT (2 Tests fallen: die neuen #3587-Tests setupStepCompare/firstIncompleteCompare mit 1 Ort).
- M19b → `>= 0`: ROT (3 Tests; „0 Orte → offen“ greift).
- M19c → `done: true`: ROT (3 Tests).
- M19d Default bei fehlender location_ids-Liste `0` → `1`: ROT (1 Test).
Alle Mutationen per sed-String-Ersetzung mit externer Sicherung im Scratchpad, nach jeder zurückgespielt.
**Implementierer:** (nicht anwesend)

### Runde 2
**Adversary:** Suche nach weiteren „>= 2 Orte“-Schwellen: Grep auf location_ids/locations/orte-Längenvergleiche in frontend/src (ohne Tests), Go (internal, cmd), Python (src, api) sowie Texte „2 Orte“/„mindestens 2“/„at least two“. Treffer nur unbeteiligt: StageCardM.svelte (wpCount, Wegpunkte einer Etappe, nicht Orte-Abo), wasStehtWoAnsicht.ts:150 (SMS-Zeichenlimit-Hinweis bei mehreren Orten, rein erklärend, blockiert nichts), official_alerts.py (Betreffkürzung bei vielen Orten). Keine Schwelle widerspricht ADR-0107 Nr. 1. Restdiff nach Rückspielung: `git diff --stat` zeigt nur die 2 Fix-Dateien (+33/-2), `diff` gegen Sicherungskopie identisch.
**Implementierer:** (nicht anwesend)

## Herkunft der Vorbedingungen

Vorbedingung „1 Ort genügt“ stammt aus ADR-0107 Nr. 1 und Spec feat_3587 (Out-of-Scope-Lücke setupStepCompare aus Runde-1-Finding F001). Testdaten (comparePreset({location_ids:['l1']})) werden im Test selbst erzeugt, nicht aus Aufzeichnungen. Die Mutationsliste M1-M18 aus Runde 1 liegt in docs/artifacts/s6a-orte-ein-ort-anlegen/mutations.txt.

## Verdict
**VERIFIED**

## Geprüfte Dateien

- sha256:a17108a5535a9b8bfbf154a6ec4f11ed4ca62d3defcf2116def152230aa9ecca  frontend/src/lib/utils/cockpitHelpers568.ts

## Prüfbasis

- base: bc8449a60329797472e76568420debf14af72380
- blob:f76d3f81ddf4fccc8beb6225754ebe4ae0a29957  frontend/src/lib/utils/cockpitHelpers568.ts
- fp:79fb72386d20c933c2ce410cc13be4b37d3713dea579c06af96c3fb2dcffb066  frontend/src/lib/utils/cockpitHelpers568.ts

## Geprüfte Dateien

- sha256:a17108a5535a9b8bfbf154a6ec4f11ed4ca62d3defcf2116def152230aa9ecca  frontend/src/lib/utils/cockpitHelpers568.ts

## Prüfbasis

- base: bc8449a60329797472e76568420debf14af72380
- blob:f76d3f81ddf4fccc8beb6225754ebe4ae0a29957  frontend/src/lib/utils/cockpitHelpers568.ts
- fp:79fb72386d20c933c2ce410cc13be4b37d3713dea579c06af96c3fb2dcffb066  frontend/src/lib/utils/cockpitHelpers568.ts
