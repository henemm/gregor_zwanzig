# Adversary Dialog — fix-2901-hell-warn-kontrast
Spec: docs/specs/fast/fix-2901-hell-warn-kontrast.md
Datum: 2026-12-18 21:21

## Checkliste
- [x] **AC-1:** Given der Hellmodus, When eine Pill mit `tone="warn"` auf `--g-paper` oder `--g-card` dargestellt wird, Then hat ihre Schrift mindestens 4,5:1 Kontrast und der Kontrasttest führt keinen Bekannt-Eintrag mehr.
- [x] **AC-2:** Given Hell- oder Dunkelmodus, When ein Toast mit `kind="warn"` (und jeder andere kind) angezeigt wird, Then hat die Schrift auf der Toast-Fläche mindestens 4,5:1 Kontrast.
- [x] **AC-3:** Given Hell- oder Dunkelmodus, When der AvatarStack Nutzer ohne eigene Farbe zeigt, Then haben die Initialen auf jeder Standard-Pastellfläche mindestens 4,5:1 Kontrast.
- [x] **AC-4:** Given der Dunkelmodus, When Pill warn, Toast und AvatarStack dargestellt werden, Then bleiben alle bisherigen Dunkel-Kontrasttests grün (keine Verschlechterung im Dunklen).

## Dialog

### Runde 1
**Adversary:** Basislauf 4 Testdateien: pass 254 / fail 0.
Befund F001 (LOW, edge_case): keiner kritisch. Geprueft:
- AC-1: Code reference: frontend/src/app.css:284 (--g-warn-deep #805a0e), frontend/src/lib/__tests__/pill_toene_kontrast.test.ts:126 (BEKANNT = {} leer), :143 prueft g-paper und g-card. Mutation alter Wert #8a6210 -> rot (1 fail).
- AC-2: Code reference: frontend/src/lib/components/mobile/Toast.svelte:27 (warn bg --g-warn-deep), frontend/src/lib/__tests__/toast_avatar_kontrast.test.ts:98-111 (alle kinds x hell/dunkel). Mutation var(--g-warning) -> rot.
- AC-3: Code reference: frontend/src/app.css:313 (--g-on-pastel im :root), frontend/src/lib/components/atoms/AvatarStack.svelte:35,38 (Pastell-Formel + Schrift), toast_avatar_kontrast.test.ts:124-150 (Formel per Regex aus der Komponente gelesen, dieselbe Formel). Dunkelmodus: Umschaltung ausschliesslich ueber :root[data-theme="dark"] (app.css:331, app.html setzt data-theme, kein prefers-color-scheme-Block fuer Farben); der Dark-Block ueberschreibt --g-on-pastel nicht, Vererbung -> Token gilt auch dunkel. Mutationen on-accent / Token entfernt / on-pastel weiss / Pastell dunkler -> jeweils rot.
- AC-4: Mutation Dark --g-warn-deep auf #503a08 -> 3 fails (dark-Tests wirken). Basislauf dark_palette_kontrast und harte_farben_waechter gruen.
- Nebenwirkung --g-warn-deep: Code reference: app.css:726 (Pill warn Schrift auf 12% Amber), app.css:746 (Outline-Pill Schrift), Step2Orte.svelte:96 (Zaehlerfarbe als Schrift), Toast.svelte:27 (Flaeche mit heller Schrift). Nirgends Hintergrund mit dunkler Schrift; Hell wird ueberall nur dunkler, Schrift auf Hell besser. Dunkel unveraendert.
Mutationsergebnis: M1 alt #8a6210 rot; M2 Toast --g-warning rot; M3 AvatarStack --g-on-accent rot; M4 Token entfernt rot (2); M5 on-pastel weiss rot (2); M6 Pastell dunkler rot (2); M7 Dark warn-deep rot (3). Alle zurueckkopiert, diff identisch.
**Implementierer:** n/a

### Runde 2
**Adversary:** Eigene Zweifel: (a) Greift der Test im Dunklen wirklich oder nur dank Kaskaden-Fallback? Der Test loest Token im Dark-Block, sonst Hell-Block (Zeile ~60-65), wie CSS-Vererbung; M4/M5 zeigen, dass auch die Dunkel-Pruefung am Token haengt. (b) Spiegelt der Test die echte Pastell-Formel? Regex liest sie aus AvatarStack.svelte:35; M6 (Formel geaendert) wurde erkannt. (c) Nutzer mit eigener Farbe (u.color) sind nicht abgedeckt - ausserhalb AC-3 ("ohne eigene Farbe"), nicht beanstandet. (d) Warn-Toast Dunkel: #141412 auf #e0a83a ~8,6:1 unveraendert. Nachlauf nach Rueckkopieren: pass 254 / fail 0; git status nur zwei bekannte untracked .claude-Dateien.
Keine Befunde (F001 zurueckgezogen, nur Hinweis c).
**Implementierer:** n/a

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict

VERDICT: VERIFIED

## Code-Referenzen (Hash-Stempel)

Code reference: frontend/src/app.css:284
Code reference: frontend/src/app.css:313
Code reference: frontend/src/lib/components/mobile/Toast.svelte:27
Code reference: frontend/src/lib/components/atoms/AvatarStack.svelte:35
Code reference: frontend/src/lib/__tests__/pill_toene_kontrast.test.ts:126
Code reference: frontend/src/lib/__tests__/toast_avatar_kontrast.test.ts:98

## Geprüfte Dateien

- sha256:2cec13340cd40470ea501b7d42f68870a0eb19a29ba28ee721af890566e41fca  frontend/src/app.css
- sha256:cd5489a319fb53b6768b290fa8f8561314ed76d8d40829c2433dda3dd2b4c178  frontend/src/lib/__tests__/pill_toene_kontrast.test.ts
- sha256:a77396c1d750e19702045e2ce744fe6a1790ae5cfd193bde84f53e9f215ae34e  frontend/src/lib/__tests__/toast_avatar_kontrast.test.ts
- sha256:daddea65c17c5a37d48fc60f8cef5ecd7ab2df30b120059d391857f983c87d37  frontend/src/lib/components/atoms/AvatarStack.svelte
- sha256:31fca7bd4c0911d98245b6254e38dc3cedc8d2f23c0e90de66adf58bb81c11e8  frontend/src/lib/components/mobile/Toast.svelte

## Prüfbasis

- base: 8a6b32f613035f07f6b5254363ec07f5720541f1
- blob:a4c4a244bd7bb8c1c08cd89359eae9f55c7a5acd  frontend/src/app.css
- blob:a298c8f53856bdab4b39f3db84eb890033e1b5a0  frontend/src/lib/__tests__/pill_toene_kontrast.test.ts
- blob:dfe5f3929f1de256fa619863c998785fdfa4c8f5  frontend/src/lib/__tests__/toast_avatar_kontrast.test.ts
- blob:7276a70cda978628001521eb2a385afd6d87bbe8  frontend/src/lib/components/atoms/AvatarStack.svelte
- blob:231ea3df4bb26152342632d393fbd7560f3a4627  frontend/src/lib/components/mobile/Toast.svelte
- fp:4b5abcae80a465005ced032e8ca81a3adbaa659f06cce5d967304f9233234345  frontend/src/app.css
- fp:7cdd1a3e16dec3ba5d96619158e9abb85675a82d38877f991b8f6ed9642ba5e2  frontend/src/lib/__tests__/pill_toene_kontrast.test.ts
- fp:faf92896ad7addeaef0bc8d0768d2e28e830b022145e3d40321fb044d3a17ac5  frontend/src/lib/__tests__/toast_avatar_kontrast.test.ts
- fp:47405b387e19e9b6e34a52431581d182b1cd5815d1aafe80951906b4e9b6e4ae  frontend/src/lib/components/atoms/AvatarStack.svelte
- fp:5b51853afd2af0e9fa79643a4c0e632ad9d0c9b7a4f08bf9abe81bddf10ebe6e  frontend/src/lib/components/mobile/Toast.svelte
