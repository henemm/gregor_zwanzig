# Adversary Dialog — ausnahmeliste-frontend-scheibe-c
Spec: docs/specs/fast/ausnahmeliste-frontend-scheibe-c1.md
Datum: 2026-12-28 01:32

## Checkliste
- [x] **Input:** Frontend-Stand nach B2 (Ausnahmeliste 11). — Beleg: Ausnahmeliste enthaelt nur corridorEditorState.ts (FRONTEND_LISTE 3, FRONTEND_VERZWEIGUNG 1) = 4
- [x] **Output:** Keine der sieben Stellen enthält mehr Katalog-Kennungen als Wörterbuch, Liste oder Verzweigung; Ausnahmeliste 4 (nur `corridorEditorState.ts`). — Beleg: Ausnahmeliste enthaelt nur corridorEditorState.ts (FRONTEND_LISTE 3, FRONTEND_VERZWEIGUNG 1) = 4
- [x] **Side effects:** Für Nutzer keine sichtbare Änderung: Design-System-Seiten und alle Wetter-Symbole sehen aus wie vorher. Keine neuen Abhängigkeiten, keine Speicherschlüssel. — Beleg: bleiben unveraendert, also identische Zeichnung
- [x] **AC-1:** Given der Symbolsatz `WIcon` / When die Symbole `bolt` und `breeze` gerendert werden / Then zeigen sie dieselbe Zeichnung (Blitz bzw. Windlinien) wie bisher `thunder` und `wind`, und kein Symbolname im Symbolsatz ist eine Metrik-Kennung des Katalogs. — Beleg: also identische Zeichnung
- [x] **AC-2:** Given eine `AlertRow` mit angegebenem `icon` und `tone` / When sie in der Variante „icon“ gerendert wird / Then erscheint genau dieses Symbol in der Farbe des angegebenen Tons (Gefahr rot, Warnung gelb), und ohne Angabe erscheint das Rückfall-Symbol `breeze` im Ton Warnung; `AlertRow` enthält keine Zuordnungstabelle von Metrik-Kennungen mehr. — Beleg: Mutation 2: Ton-Zeile in AlertRow auf konstant 'warn': node --test molecules + alertrow_4020: 2 Tests rot
- [x] **AC-3:** Given die Seite `/_design-system` / When sie geöffnet wird / Then zeigt die Alert-Galerie dieselben Symbole und Töne wie vor der Änderung (Gewitter-Zeilen mit Blitz im Ton Gefahr, Wind-Zeilen mit Windlinien, Regen mit Regensymbol), und die Symbolliste der Seite führt `bolt` und `breeze`. — Beleg: Gewitter-Zeile icon bolt/tone bad, Wind-Zeile breeze/warn, wie vorher
- [x] **AC-4:** Given die Vorschau `/_design-system/einstelltabelle` / When die Tabellen für Trip und Orte angezeigt und bedient werden (Haken, Darstellung Roh/Einfach, Umsortieren, Hinweise) / Then verhalten sie sich unverändert; die Zeilen tragen Ids mit Präfix `demo_`, die keine Katalog-Ids sind. — Beleg: beispieldaten.ts alle 21 Zeilen-Ids mit demo_; beide E2E-Dateien nur Id-Umbenennung
- [x] **AC-5:** Given die Ratsche „ein Katalog, eine Verarbeitung“ / When sie gegen das Frontend läuft / Then meldet sie genau 4 Funde (alle in `corridorEditorState.ts`), Ausnahmeliste und Höchststand stehen auf 4, und ein zusätzlicher Fund würde den Test rot machen. — Beleg: Mutation 1: in WIcon.svelte

## Dialog

### Runde 1
**Adversary:** Beweis fuer AC-1/AC-2/AC-3 und Zeichnung unveraendert. Ich pruefe den Diff gegen 135d16df7 und lasse die Tests laufen.
**Implementierer (Beleg):** Diff WIcon.svelte aendert nur die zwei Bedingungen (`kind === 'bolt'`, `kind === 'breeze'`); die Pfade `M12 14l-2 4h3l-2 4` und `M3 8h11a3 3 0 1 0-3-3M3 12h16a3 3 0 1 1-3 3M3 16h9` bleiben unveraendert, also identische Zeichnung. weatherUtils.ts-Typ und WICON_KINDS und _design/+page.svelte sind umbenannt. Grep nach `kind=thunder|wind`, `icon: 'thunder|wind'`, WIconKind in frontend/src und frontend/e2e: keine Restreferenz als WIcon-Kind (Treffer wie `metric_id: 'wind'`, Dot-Tone `thunder` sind andere Typen). AlertRow: TONE_MAP/KIND_MAP entfernt, `iconKind = alert.icon ?? 'breeze'`, Ton `bad` nur bei tone==='bad'. Design-System-Seite: Gewitter-Zeile icon bolt/tone bad, Wind-Zeile breeze/warn, wie vorher (thunder -> bad, wind -> warn). Variante dot/plain zeigen kein Symbol (Regen-Zeile ist dot), unveraendert. node --test (molecules, alertrow_4020, 577, compare_hourly_vocab, einstell_tabelle): 67 pass, 0 fail.
Code reference: frontend/src/lib/components/ui/wicon/WIcon.svelte:37
**Adversary-Gegenfrage:** Ist das Leeren von BEKANNTE_KOLLISIONEN berechtigt? **Antwort:** Der einzige Eintrag betraf AlertRow.svelte/thunder_level (TONE_MAP/KIND_MAP); beides entfernt, Test lief gruen mit leerer Liste (Teil der 67). Berechtigt.
Code reference: frontend/src/lib/components/molecules/AlertRow.svelte:55

### Runde 2
**Adversary:** Mutations-Gegenproben und AC-4/AC-5. Sicherung unter scratchpad, Rueckkopie per cp, kein git checkout/stash.
**Implementierer (Beleg):** Mutation 1: in WIcon.svelte `kind === 'bolt'` -> `'thunder'`: Ratsche-pytest rot (4 Tests fehlgeschlagen: zusaetzlicher Fund, abgebaute Stelle, erhoehter Hoechststand, neue Datei). Wiederhergestellt; unmutiert 38 Tests gruen (pytest tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py). Ausnahmeliste enthaelt nur corridorEditorState.ts (FRONTEND_LISTE 3, FRONTEND_VERZWEIGUNG 1) = 4, hoechststand 4, HOECHSTSTAND 4. Mutation 2: Ton-Zeile in AlertRow auf konstant 'warn': node --test molecules + alertrow_4020: 2 Tests rot, Wiederherstellung per cp, git status sauber (nur gate-events.jsonl untracked). AC-4: beispieldaten.ts alle 21 Zeilen-Ids mit demo_; beide E2E-Dateien nur Id-Umbenennung (Diff); EinstellTabelle.svelte und +page.svelte enthalten keine festen Metrik-Ids; Unit-Test einstell_tabelle nutzt eigene Ids und ist gruen. E2E selbst (Playwright) nicht ausgefuehrt; nur Id-Textersetzung geprueft, restliche E2E-Treffer mit 'wetter-zeile-wind_chill' betreffen den Trip-Editor, nicht die Demoseite.
Code reference: frontend/src/routes/_design-system/einstelltabelle/beispieldaten.ts:49
Code reference: frontend/src/lib/utils/weatherUtils.ts:14
Code reference: frontend/src/routes/_design-system/+page.svelte:691

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Alle 8 Punkte belegt; Tests gruen, Mutationen werden erkannt; E2E nur per Diff geprueft (Id-Umbenennung).

## Geprüfte Dateien

- sha256:8520eb4a5cb5c26c3c794b1150559e61c71666676ebb62472812df38af04bfe9  frontend/src/lib/components/molecules/AlertRow.svelte
- sha256:1f3185d3d144b63396127d25cf66f32a5b988243822dd57b8a5556a15710e4c2  frontend/src/lib/components/ui/wicon/WIcon.svelte
- sha256:5493d88851a4e57d5caeb55ca7d60a9f51a460640105a1fda5ad3c3895fb8d02  frontend/src/lib/utils/weatherUtils.ts
- sha256:bfe9473d5707bb1921401b2fddc2c99446b054979d9d7514e933720145b3cd73  frontend/src/routes/_design-system/+page.svelte
- sha256:28f605f2f6bf3cea6b1ffdc86615bac4ebe807f7389d4f32a6adc0b8e6aee190  frontend/src/routes/_design-system/einstelltabelle/beispieldaten.ts

## Prüfbasis

- base: 135d16df76f07aced9973a1fe832ccbdb496d416
- blob:5e89cc0714490c46e75a44afffdf701604ac333e  frontend/src/lib/components/molecules/AlertRow.svelte
- blob:c6709f195dfb0378806bce51b041939f0e2fe33f  frontend/src/lib/components/ui/wicon/WIcon.svelte
- blob:a67655cd5a9eee67eb3a11fecdfa77f9ff67fa58  frontend/src/lib/utils/weatherUtils.ts
- blob:5cc68c055869df0ef74fefd7c80ad18ba378b863  frontend/src/routes/_design-system/+page.svelte
- blob:3cc2299b5141c99777bc825db2698f255f3efdb8  frontend/src/routes/_design-system/einstelltabelle/beispieldaten.ts
- fp:78799219bad76469d4c0df3593ac9c66621cc3b172ecd5ae8f2e8e8e5b60db2f  frontend/src/lib/components/molecules/AlertRow.svelte
- fp:08f696c5c93c873907e41cd0e55a1fac85f65ea8ea0e96f39de6ac8bf91d068c  frontend/src/lib/components/ui/wicon/WIcon.svelte
- fp:2fdc1dba832327c900f71ca1191a10f488921cd325caceb4458cf10e8dc52199  frontend/src/lib/utils/weatherUtils.ts
- fp:84b66d16ce807b456f80bf4468db898042077786480fad6838c9d57fdf5991b4  frontend/src/routes/_design-system/+page.svelte
- fp:0d53cfbc6ffd062201b07c3684a509f8fbfa9bd5518be7cde2dca7fc7fe8c6a1  frontend/src/routes/_design-system/einstelltabelle/beispieldaten.ts
