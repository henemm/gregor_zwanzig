# Adversary Dialog — fix-3510-wsw-umbruch-griffe
Spec: docs/specs/modules/fix_3510_wsw_umbruch_griffe.md
Datum: 2026-11-28
Test-Ausgaben: docs/artifacts/fix-3510-wsw-umbruch-griffe/adversary-test-output.txt

## Checkliste
- [x] Input: Karte Wetter ab 1200 px, DE und EN — Browser-Tests laufen bei 1280 px, U-1 mit lang=de, U-1-EN mit lang=en (frontend/e2e/einstelltabelle-umbruch-griff-3510.spec.ts:142).
- [x] Output: Beispielwerte vollständig, nur an Leerzeichen oder Silbe umgebrochen, Griff mockup-gleich — 7 passed lokal in Runde 3.
- [x] Side effects: Griff-Atom geteilt (frontend/src/lib/components/shared/dnd/DragHandle.svelte:34), Sortier-Tests grün (82 passed).
- [x] AC-1: DE (U-1) und EN (U-1-EN, lang=en geprüft, Katalogwerte ersetzt, „Mixed precipitation“ bricht in „precipitation“ an Silbengrenze) grün; hyphens:auto entfernt macht beide rot.
- [x] AC-2: U-2 setzt 48 Zeichen ohne Trennstelle ein, kein Überlauf, Text vollständig; Mutation ellipsis+nowrap rot (Runde 1).
- [x] AC-3: G-1 misst Pixel bei DSF 1 gegen Mockup; r=1.6, 2.4, 2.6 rot, r=2.2 grün (Runde 1).
- [x] AC-4: einstell_tabelle, etappen_strip_sortierbaustein, was_steht_wo_karte 82 passed; Griff ist ein Atom, geändert nur r.
- [x] AC-5: Nachweis im Staging-Schritt /e2e-verify, lokal vorbereitet: Elementliste neu erzeugt (nur mockup_hash geändert, elementliste_aktuell 33 passed, Hash stimmt mit Datei überein); Bildabgleich gegen Staging bleibt Pflicht in /e2e-verify.
- [x] AC-6: U-4 bei 390 px, alle et-beispiel hidden (grün in Runde 3).

## Dialog

### Runde 1
**Adversary:**
Baseline 6 Browser-Tests grün. Mutationen (Backup im Scratchpad, String-Ersetzung, Rückspiel per diff identisch):
- hyphens:auto entfernt: U-1 rot (gefangen im Browser).
- ellipsis+nowrap in .et-beispiel: U-1 und U-2 rot.
- r=1.6, 2.4, 2.6: G-1 rot (obere und untere Schranke wirken).
- Mockup .kex ellipsis: U-3 rot. Mockup ohne lang="de": U-3 rot.
- overflow-wrap break-word zu anywhere: alle 6 Browser-Tests grün (nicht gefangen im Browser), aber was_steht_wo_karte.test.ts Test 11 rot (Regel-Prüfung fängt es) — akzeptabel, weil beide Werte bei hyphens:auto sichtbar gleich umbrechen.
Offen: kein EN-Nachweis.

**Implementierer:**
Vor Runde 2 keine Antwort vorhanden (Gerüst leer).

### Runde 2
**Adversary:**
Nachbohren: Mockup .cutn (frontend-fremd, docs/context/einstellungen_neu/seiten/mockup-hub-fassung4.html:224) ohne nowrap und mit flex 0 1 auto: ist notwendig, weil ein nowrap-Badge neben umbrechendem .kex die Zeile verbreitert; gerechtfertigt und ändert nur das Mockup, Hash und Elementliste sind nachgezogen. Elementliste: Diff nur mockup_hash. U-1 prüft Silbengrenzen nur gegen eine fest hinterlegte deutsche Liste (SILBEN) und die Seite hat nur ein lang; die Sprachumschaltung auf EN wird nirgends ausgeführt. Spec Test 2 (EN) ist damit nicht umgesetzt. Die Produktregel hängt an <html lang> (frontend/src/app.html:2 mit %lang%), daher ist EN-Verhalten plausibel, aber unbelegt.

**Implementierer:**
Offen.

### Runde 3
**Adversary:**
Ist U-1-EN echt? Ja, belegt durch Mutationen (Backup im Scratchpad, String-Ersetzung, Rückspiel per diff identisch):
- hyphens:auto aus EinstellTabelle.svelte:236 entfernt: U-1 UND U-1-EN rot. U-1-EN meldet „Mixed precipitation“ bricht mitten im Wort um („precipitatio / n“). Die Zusicherung wirkt also im EN-Lauf.
- Umschaltung `sprache(page,'en')` entfernt: U-1-EN rot mit „EN-Lauf ohne <html lang=en>“ — der Test prüft die Sprache wirklich und läuft nicht still mit de.
- Werte ersetzt: ersetzt-Zähler muss gleich Anzahl ORTE_EN sein (Assertion), Messung dieselbe Funktion pruefeBrueche wie in U-1.
- Profil danach: GET /api/auth/profile liefert language=de (finally und afterAll). Wiederholter Gesamtlauf: 7 passed; Node-Tests 82 passed. Vite-Server beendet.
Bekannte Grenze (großgeschriebenes „Precipitation“ in lang=en wird von Chromium nicht getrennt, harter Bruch, vollständig, nichts abgeschnitten): verletzt AC-1 nicht für die tatsächlich vorkommenden Werte, denn die Katalogwerte stehen kleingeschrieben im Satz („Mixed precipitation“, „Rain probability“); der Fall ist AC-2-Verhalten und wird als Known Limitation im Issue dokumentiert.
Restrisiko, kein Finding: U-1-EN ersetzt die Texte per DOM statt über den echten Katalog; dafür deckt der Staging-Bildabgleich in /e2e-verify.

**Implementierer:**
F001 behoben durch U-1-EN (Runde-3-Stand).

## Findings

Finding:
  ID: F001
  Severity: HIGH
  Category: spec_violation
  Code reference: frontend/e2e/einstelltabelle-umbruch-griff-3510.spec.ts:142
  Description: Status BEHOBEN. U-1-EN stellt das Profil auf en, prüft lang=en, ersetzt Werte durch englische Katalogwerte, prüft Silbengrenzen mit SILBEN_EN; Config frontend/playwright.3510-wsw-umbruch-griff.staging.config.ts:19 bleibt locale de-DE, Sprache kommt aus dem Profil. Mutation hyphens:auto entfernt macht U-1-EN rot.
  Spec requirement: AC-1 / Test 2 — DE und EN.
  Conflict: keiner mehr.
  Remediation: erledigt.

Finding:
  ID: F002
  Severity: LOW
  Category: edge_case
  Code reference: frontend/src/lib/components/molecules/EinstellTabelle.svelte:237
  Description: Status AKZEPTIERT. overflow-wrap break-word gegen anywhere nur vom Regel-Test (was_steht_wo_karte.test.ts) gefangen, kein Verhaltensunterschied im Browser.
  Spec requirement: Spec Test 4.
  Conflict: kein echter Mangel.
  Remediation: keine.

Finding:
  ID: F003
  Severity: LOW
  Category: edge_case
  Code reference: docs/context/einstellungen_neu/seiten/mockup-hub-fassung4.html:224
  Description: Status OFFEN, nicht blockierend: .cutn zusätzlich geändert (flex 0 1 auto, ohne nowrap), gerechtfertigt; Nachtrag in der Spec-Dateiliste empfohlen.
  Spec requirement: Scope-Liste.
  Conflict: Scope-Abweichung ohne Spec-Vermerk.
  Remediation: Zeile in der Spec ergänzen.

## Herkunft der Vorbedingungen
- Staging-Konto/Login: Setup-Projekt aus Validator-Env (/home/hem/gregor_zwanzig/.claude/validator.env) und Staging-.env; Vite-Dev-Server im Worktree auf Port 5391, API localhost:8091.
- Mockup-Messung: file://-Seite im Worktree. Vorschauseite /_design-system/einstelltabelle mit Beispieldaten im Worktree, kein Netz.
- Sicherungskopien der drei mutierten Dateien im Scratchpad; nach jeder Mutation zurückgespielt, Diff identisch.

**Belegstellen (Pflicht-Zitate, vom Orchestrator aus Runde 1–3 zusammengetragen):**

- Griff-Radius r=2.2 (AC-3, G-1 28 px gegen Mockup 24 px; Mutation r=1.6/2.4/2.6 rot).
  Code reference: frontend/src/lib/components/shared/dnd/DragHandle.svelte:34
- Lauf-Konfiguration der Browser-Tests (Staging-Login über Setup-Projekt, locale de-DE, EN über Profil).
  Code reference: frontend/playwright.3510-wsw-umbruch-griff.staging.config.ts:19

## Verdict

**VERIFIED**

## Geprüfte Dateien

- sha256:c6f099259faadb83f670123b0270de19c45bcb35e847454181e7c9cf4eea5c33  docs/context/einstellungen_neu/seiten/mockup-hub-fassung4.html
- sha256:534a393547c971f774c68d9f673b7728f067d80c6a41ec8b0816be6283cebd48  frontend/e2e/einstelltabelle-umbruch-griff-3510.spec.ts
- sha256:3759019febc8adc1bbf876e04be2fff78df72429e9440c8c3fee14f2bfe26a1b  frontend/src/lib/components/molecules/EinstellTabelle.svelte

## Prüfbasis

- base: a2c29bec564f128bf384185d5809bdb3ccab22e4
- blob:875c74d54bc0cad7718d2f31a4ddcb5ab59be660  docs/context/einstellungen_neu/seiten/mockup-hub-fassung4.html
- blob:54d4839ac5fd588faced8030755c5cb83af7ea61  frontend/e2e/einstelltabelle-umbruch-griff-3510.spec.ts
- blob:a642c96f770cf6d1ee0820dd07d3e1c98780a165  frontend/src/lib/components/molecules/EinstellTabelle.svelte

## Geprüfte Dateien

- sha256:c6f099259faadb83f670123b0270de19c45bcb35e847454181e7c9cf4eea5c33  docs/context/einstellungen_neu/seiten/mockup-hub-fassung4.html
- sha256:534a393547c971f774c68d9f673b7728f067d80c6a41ec8b0816be6283cebd48  frontend/e2e/einstelltabelle-umbruch-griff-3510.spec.ts
- sha256:d005a2acf708f8ec83c8568d8dfd8eec58aa306a21cbf91ef7dd4b4d24c9efae  frontend/playwright.3510-wsw-umbruch-griff.staging.config.ts
- sha256:3759019febc8adc1bbf876e04be2fff78df72429e9440c8c3fee14f2bfe26a1b  frontend/src/lib/components/molecules/EinstellTabelle.svelte
- sha256:ee4f8de4b8a2f570002600e82ef60c11c29089b67bfb389123eeadfca1e1e6e4  frontend/src/lib/components/shared/dnd/DragHandle.svelte

## Prüfbasis

- base: a2c29bec564f128bf384185d5809bdb3ccab22e4
- blob:875c74d54bc0cad7718d2f31a4ddcb5ab59be660  docs/context/einstellungen_neu/seiten/mockup-hub-fassung4.html
- blob:54d4839ac5fd588faced8030755c5cb83af7ea61  frontend/e2e/einstelltabelle-umbruch-griff-3510.spec.ts
- blob:61b61c5738078cedb4e6e11262a5424f2117e500  frontend/playwright.3510-wsw-umbruch-griff.staging.config.ts
- blob:a642c96f770cf6d1ee0820dd07d3e1c98780a165  frontend/src/lib/components/molecules/EinstellTabelle.svelte
- blob:15d2e1de42a75c57858ee5cdc1aa1c37c8d33d25  frontend/src/lib/components/shared/dnd/DragHandle.svelte
