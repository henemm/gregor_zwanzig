# Adversary Dialog — dark-mode-akzent-tokens-2909
Spec: docs/specs/fast/dark-mode-akzent-tokens-2909.md
Datum: 2026-12-26 13:05

## Checkliste
- [x] **AC-1:** Given die sechs Dateien, When die Ratsche läuft, Then zählt sie dort 0 harte Akzentfarben und die Ausnahmeliste enthält keinen dieser Einträge mehr. — Beleg: Confirmation AC-1: Code reference:
- [x] **AC-2:** Given Hell- oder Dunkelmodus, When Akzentschrift auf einer der verwendeten Tönungen (Seitenleiste, Zähler-Chip, Admin, Anlege-Reiter) über Karte oder Papier steht, Then hat sie mindestens 4,5:1 Kontrast. — Beleg: Confirmation AC-2: Code reference:
- [x] **AC-3:** Given der Dunkelmodus, When Seitenleiste, Wegpunkt-Karte, Etappenzeile, Höhenprofil, Anlege-Reiter und Admin-Seite dargestellt werden, Then liefern die verwendeten Tönungs-Tokens im Dunkelblock andere Werte als im Hellblock (automatisch geprüft), und die Ratsche belegt, dass keine helle Festfarbe mehr in den Dateien steht. — Beleg: Confirmation AC-3: Code reference:
- [x] **AC-4:** Given die bisherigen Frontend-Tests zu Seitenleisten-Kontrast und Farb-Ratsche, When sie nach der Änderung laufen, Then bleiben sie grün. — Beleg: Confirmation AC-4: Code reference:
- [x] **AC-5:** Given der Hellmodus, When die sechs Stellen dargestellt werden, Then sind die aufgelösten Tönungswerte identisch zu den bisherigen Festfarben (kein sichtbarer Unterschied im Hellen). — Beleg: Confirmation AC-5: Code reference:

## Dialog

### Runde 1
Runde 1: Testlauf 3 Dateien 66/66 gruen (docs/artifacts/dark-mode-akzent-tokens-2909/adversary-testlauf.txt). Diff gelesen: sechs Dateien nutzen nur Tokens, rgba(196 in .svelte nirgends mehr (grep leer). Alle Tokens (faint/soft/strong/sidebar-active-bg) in :root und :root[data-theme=dark] definiert; kein var() auf undefiniertes Token.

### Runde 2
Runde 2: 10 Mutationen per String-Ersetzung mit Sicherungskopie (soft dunkel=hell, strong dunkel 0,30, faint hell 0,04, strong dunkel entfernt, Festfarbe in BrandSidebar/WaypointCard/ElevSparkline, Chip auf --g-nav-active (4,33), Admin undefiniertes Token, Wegpunkt aktiv falsches Token): jede machte mindestens einen Test rot; Dateien danach per cmp identisch, Lauf wieder 66/66. Rand: ElevSparkline fill=var() als SVG-Attribut funktioniert in Browsern (LOW, Sichtpruefung Staging laut Spec ohnehin geplant).

### Runde 3
Runde 3: Bestaetigungen.
Confirmation AC-1: Code reference: frontend/src/lib/__tests__/harte_farben_waechter.test.ts:84 — Ausnahmeliste ohne die sechs Dateien, BrandSidebar n 1 nur fremdes rgba(26,26,24,0.05); Mutationen Festfarbe zurueck machen den Test rot.
Confirmation AC-2: Code reference: frontend/src/lib/__tests__/akzent_toenung_kontrast.test.ts:152 — Kontrast hell und dunkel ueber Karte und Papier mindestens 4,5; Mutation Chip auf nav-active wird rot.
Confirmation AC-3: Code reference: frontend/src/app.css:370 — Dunkelwerte der Toenungs-Tokens verschieden vom Hellblock; Mutation soft dunkel gleich hell wird rot.
Confirmation AC-4: Code reference: frontend/src/lib/__tests__/sidebar_aktiv_kontrast.test.ts:1 — bestehende Tests gruen, 66 von 66 bestanden.
Confirmation AC-5: Code reference: frontend/src/app.css:280 — Hellwerte 0,03 0,05 0,10 0,12 identisch zu bisherigen Festfarben; Mutation faint hell 0,04 wird rot.

### Runde 4
Runde 4: Code-Referenzen (Zeilenform).
  Code reference: frontend/src/lib/__tests__/harte_farben_waechter.test.ts:84
  Code reference: frontend/src/lib/__tests__/akzent_toenung_kontrast.test.ts:152
  Code reference: frontend/src/app.css:370
  Code reference: frontend/src/app.css:280
  Code reference: frontend/src/lib/brand/BrandSidebar.svelte:65

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Adversary-Sitzung Sonnet, Kontext isoliert: nur Spec + Diff + Tests.

## Verdict
**VERIFIED**

Alle AC belegt, Mutationen gefangen, keine Findings.

## Verdict
**VERIFIED**

Alle ACs belegt, 10 Mutationen gefangen, keine Findings.

## Geprüfte Dateien

- sha256:9fdf88f5f2a44e812daf4e3414a07bdd0c4e88f17ada5b387f5a6a35188d129e  frontend/src/app.css
- sha256:460ed0e0647b7a2bd12a1c89731475976f0a79b45060b4dcfcd6513af0363ed7  frontend/src/lib/__tests__/akzent_toenung_kontrast.test.ts
- sha256:e6e63ca9f53c2daf51d9fd95ce4f0b23240f2be2211a909032f2dba6ea7a3aae  frontend/src/lib/__tests__/harte_farben_waechter.test.ts
- sha256:933b800860d25d5624876703c3289c08e7df1676ac52823e7bc425fc7f4324c8  frontend/src/lib/brand/BrandSidebar.svelte

## Prüfbasis

- base: 46e6dd20f6020e371b628c6382fdecc74d885e96
- blob:ed188774fa7f88235738335104e74414b1fb4680  frontend/src/app.css
- blob:89d8f99cf01c7037ea610a7a42f9d011e4425413  frontend/src/lib/__tests__/akzent_toenung_kontrast.test.ts
- blob:c444b4104c3e65028cd5eb2924789ab38a21032f  frontend/src/lib/__tests__/harte_farben_waechter.test.ts
- blob:0de9ef7932bfb472c2aeaf778658ba6c8b037c48  frontend/src/lib/brand/BrandSidebar.svelte
- fp:3b4b0d9e5ecec06d8904950da3ee4b14f77ac0d4ddd7c2c719d6ad8b6b5b9ec5  frontend/src/app.css
- fp:bd132dee6b5913c45e23e39e30f1179191464c8e89392c924e228fca5fe4e54b  frontend/src/lib/__tests__/akzent_toenung_kontrast.test.ts
- fp:46e1f096f6bb30bfbf8a8d3c90b5a0267857e8c0e1f80c15c08be6d097a02f8d  frontend/src/lib/__tests__/harte_farben_waechter.test.ts
- fp:693865428ff69d33e16ddc015a7f1b2c120f1d438f9693be46e1c4ea09f96ada  frontend/src/lib/brand/BrandSidebar.svelte
