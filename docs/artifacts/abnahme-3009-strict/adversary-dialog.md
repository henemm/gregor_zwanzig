# Adversary Dialog — abnahme-3009-strict
Spec: docs/specs/modules/feat_3009_abnahme_ganzseite.md
Datum: 2026-11-28 17:42

## Checkliste
- [x] **Input:** Prüfkonto auf Staging, frisch geseedet (Trip, Orte mit drei Orten), dazu ein Wegwerf-Abo mit einem Ort; Mockup Fassung 4.
  - Adversary: NACH DEPLOY (Prüfkonto-Seed, Staging-Zugang fehlt im Adversary-Lauf: ausUmgebung wirft). Werkzeug bereit: Code reference: frontend/playwright.3009-abnahme.staging.config.ts:9, frontend/e2e/abnahme-3009-ganzseite.staging.spec.ts:229 (--list mit Dummy-Zugang: 6 Tests).
- [x] **Output:** 24 Mockup-Bilder, 48 Staging-Bilder, Soll/Ist-Bilder, Messberichte DE und EN, Bildprüfer-Befunde mit Besitzern.
  - Adversary: NACH DEPLOY. Vollständigkeitstest Code reference: frontend/e2e/abnahme-3009-ganzseite.staging.spec.ts:311 (24/48, PNG-Breite aus IHDR).
- [x] **Side effects:** Wegwerf-Abo und Sprachumschaltung im Prüfkonto während des Laufs (danach entfernt bzw. zurück auf DE); Issues #3177/#3178 wechseln das Epic; #3009 und #2913 werden geschlossen.
  - Adversary: Aufräumen Code reference: frontend/e2e/abnahme-3009-ganzseite.staging.spec.ts:303 (finally), :246 (afterAll). Statisch bewacht; Live-Beleg NACH DEPLOY.
- [x] **AC-1:** Given das Prüfkonto ist auf Staging frisch geseedet und Staging steht auf aktuellem `main` / When `npm run elementliste:abgleich -- --strict --abnahme` auf Deutsch und mit `--sprache en` läuft / Then melden beide Läufe abweichend plus nicht prüfbar gleich 0, ohne Besitzer gleich 0 und Exit 0, und in `docs/context/einstellungen_neu/elementliste_besitzer.json` steht kein Sammel-Eintrag `{text}`.
  - Adversary: NACH DEPLOY: cd frontend && npm run elementliste:abgleich -- --strict --abnahme (und --sprache en). Nicht bewiesen.
- [x] **AC-2:** Given das Mockup Fassung 4 / When es für die Kontexte trip, orte und ort1 mit je vier Reitern bei 1280 px und 390 px in Deutsch aufgenommen wird / Then liegen 24 Mockup-Bilder vor, jedes in der Breite seines Fensters, und auf jedem sind der gewählte Kontext und der gewählte Reiter aktiv.
  - Adversary: Statisch PROVEN-bereit: Code reference: frontend/e2e/abnahme-3009-ganzseite.staging.spec.ts:194 (Kontext-, Kopf-, Reiter-on, aria-current, Breite). Live NACH DEPLOY.
- [x] **AC-3:** Given das Prüfkonto ist auf Staging angemeldet und Trip, Orte-Vergleich und Ein-Ort-Abo sind geöffnet / When jeder Reiter (Trip: Übersicht, Etappen, Wetter, Zustellung; Orte und ein Ort: Übersicht, Orte, Wetter, Zustellung) bei 1280 px und 390 px, je Deutsch und Englisch, als Ganzseitenbild aufgenommen wird / Then liegen 48 Staging-Bilder vor, jedes in der Breite seines Fensters, und auf jedem ist der richtige Reiter aktiv und der Titel im Hub-Kopf stimmt.
  - Adversary: Statisch ok: Code reference: frontend/e2e/abnahme-3009-ganzseite.staging.spec.ts:159 (aria-current, h1-Titel, Breite). Live NACH DEPLOY.
- [x] **AC-4:** Given ein Wegwerf-Abo mit genau einem Ort existiert im Prüfkonto / When die Seiten dieses Orte-Vergleichs in Deutsch und Englisch geöffnet werden / Then heißt der Bereich in der Oberzeile „Orte“ bzw. „Locations“, und kein sichtbarer Text enthält Mehrzahlformulierungen wie „alle Orte“ oder „1 Orte“ (englisches Pendant im Plural eingeschlossen).
  - Adversary: Produktfix PROVEN per Unit-Test (6/6 grün, adversary-run-green.txt): Code reference: frontend/src/lib/components/shared/hub-uebersicht/hubUebersichtModell.ts:327. Live-Prüfung :188 (einOrtTexte) NACH DEPLOY. Siehe F001.
- [x] **AC-5:** Given ein Zweitkonto neben dem Prüfkonto und ein Wegwerf-Abo mit dem Präfix „ABN-3009-“ im Prüfkonto / When der Test endet, auch nach einem Fehler, und das Zweitkonto seine Abos abruft / Then hat das Zweitkonto das Wegwerf-Abo nie gesehen, im Prüfkonto ist kein Abo mit dem Präfix mehr vorhanden, und die Prüfkonto-Sprache ist wieder Deutsch.
  - Adversary: Statisch ok: Code reference: frontend/e2e/abnahme-3009-ganzseite.staging.spec.ts:331 und :144. Live NACH DEPLOY.
- [x] **AC-6:** Given je Kontext × Breite × Reiter ein Mockup-Bild und ein Staging-Bild / When der `mockup-bildpruefer` beide von oben nach unten liest (höchstens zwei Runden) / Then ist jede Abweichung entweder „gleich“, durch eine Freigabe mit Spec-Stelle gedeckt oder hat ein offenes Issue als Besitzer, und keine Abweichung bleibt ohne Besitzer.
  - Adversary: NACH DEPLOY: mockup-bildpruefer, Befunde mit Besitzer.
- [x] **AC-7:** Given alle Staging-Bilder und ihre Mockup-Gegenbilder / When `scripts/soll_ist_bild.py` läuft / Then liegt zu jedem Staging-Bild ein Soll/Ist-Bild (links Mockup, rechts Staging) in `docs/artifacts/abnahme-3009-strict/soll-ist/`, und die Auswahl (Trip, Orte, ein Ort, je Computer und Handy, Deutsch) geht per SendUserFile an den PO.
  - Adversary: NACH DEPLOY: python3 scripts/soll_ist_bild.py ... danach SendUserFile.
- [x] **AC-8:** Given AC-1 bis AC-7 sind erfüllt / When der Epic-Abschluss ausgeführt wird / Then hängen #3177 und #3178 unter Epic #3466 „Werkzeuge und Lieferweg“, danach sind #3009 und #2913 geschlossen, und der Abschlusskommentar nennt Messzahlen und Bildbefunde.
  - Adversary: NACH DEPLOY/Abschluss: Issues #3177/#3178 umhängen, #3009/#2913 schließen.

## Dialog

### Runde 1
**Adversary:** Tests: adversary-run-green.txt (6/6), adversary-run-touched.txt (360/360, vergleich_hub_sprache + hub-uebersicht), Playwright --list 6 Tests.
Mutationen Modell (Code reference: frontend/src/lib/components/shared/hub-uebersicht/hubUebersichtModell.ts:327 und :365; Sicherung scratchpad/modell.orig, per diff identisch wiederhergestellt):
- M1 anzahlOrte===1 -> ===2: ROT (4 Tests). M4 -> <=1: ROT (Test 6). Bewacht.
- M2 Filter entfernt (aufgeloesteOrte.length): GRUEN, M3 preset.location_ids.length: GRUEN. F001: kein Test hat Eintraege ohne `loc` (Test 6 nutzt leere Liste), die Zusicherung "nur aufloesbare Orte" (Ort geloescht) ist ungeprueft.
Playwright statisch (Live-Lauf blockiert: Staging-Zugangsdaten fehlen im Adversary-Kontext):
- aria-current (:164), h1-Titel (:166), PNG-Breite (:168, :297 IHDR; zusaetzlich ganzseite() wirft), Aufräumen (:279/:223/:310/:315), Sprache DE (:281/:314), Zweitkonto (:152, vor und nach, fremd per id ODER Praefix), AC-4 Eyebrow (:177) und Verbotsliste (:180): jede Entschaerfung trifft eine eigene expect-Zeile; kein Ersatz-Pfad faengt sie. Eine entschaerfte Verbotsliste faengt kein anderer Test (nur Playwright prueft Seite), daher dort wirksam, nur live.
- expect.soft (:180): Playwright markiert den Test bei soft-Fehlern am Ende als failed (kein stilles Gruen); finally laeuft. Ok. Risiko F002: waehrend Orte noch laden (`orte ?? []`, HubUebersicht.svelte:91) zeigt die Karte den Plural-Text; Messung direkt nach openHub koennte falsch rot sein (nie falsch gruen).
- Serial-Modus: faellt ort1 aus, werden AC-5-Test und Vollstaendigkeitstest uebersprungen, Lauf bleibt rot; afterAll raeumt trotzdem auf.
- Edge: 429/Quota: Login wirft "HTTP 429" klar (:82), Quota :106/:110 klar. 0 aufloesbare Orte: Plural-Text (Test 6, aber mit leerer Liste). EN-Plural: Test 3/4 + 5. Zweitkonto = Pruefkonto: pruefkontoZugang.ts:78 wirft.
**Implementierer:** (nicht beteiligt, Kontext-Isolation)

### Runde 2
**Adversary:** Nachpruefung Aufrufer: HubUebersicht.svelte:91 reicht `orte ?? []` durch; Eintraege ohne loc entstehen laut Modell (orteKarte :288 flatMap behandelt sie), also real moeglich. Mutation M2/M3 ist damit ein echter Luecke, kein toter Pfad. Playwright-Zusicherungen halten. Kein Befund CRITICAL/HIGH.
**Implementierer:** offen: Testfall mit `{rank:1}` ohne loc plus ein aufloesbarer Ort ergaenzen (erwartet Ein-Ort-Text) und einer mit 2 Eintraegen, davon 1 ohne loc.

### Runde 3
**Adversary:** Nachpruefung F001/F002. Modell unveraendert (Code reference: frontend/src/lib/components/shared/hub-uebersicht/hubUebersichtModell.ts:327, :365; Sicherung scratchpad/modell2.orig, diff identisch). Kern-Test jetzt 8/8 gruen (adversary-run3-green.txt).
- F001 behoben: M2 (Filter entfernt) ROT (Tests 7, 8), M3 (preset.location_ids.length) ROT (Test 8), M1 (===2) ROT (6 Tests). Beide neuen Faelle bewachen die Zaehlung an der Stelle, die der Nutzer erreicht (deriveVergleichKennzahlen).
- F002 behoben: einzigerOrtName (spec:172) und Wartesignale in einOrtTexte (spec:188-194): nur Warten (toBeVisible, Timeout 20 s) vor unveraenderten Pruefungen (Eyebrow :195-198, expect.soft Verbotsliste :202). Ein Timeout wirft = rot, nie gruen; die Pruefungen laufen danach unveraendert, nichts abgeschwaecht. Wartetext-Regex ist sprachspezifisch und matcht Kurz- wie Langtext (Handy). Kein falsch gruenes Ergebnis moeglich: ein Plural-Text nach Ladeende bleibt von der Verbotsliste erfasst. Restgrenze: Orte-/Wetter-Warten nur auf Reitern uebersicht/orte bzw. uebersicht; auf wetter/zustellung steht kein Orte-abhaengiger Text, kein Bedarf.
- Playwright --list: 6 Tests laden. Config: frontend/playwright.3009-abnahme.staging.config.ts:9 unveraendert.
- Live (AC-1, AC-6, AC-7, AC-8, Live-Teile AC-2..5): Prozessschritte nach Staging-Deploy (/e2e-verify), Prueffehle benannt, Werkzeug bereit.
**Implementierer:** F001/F002 umgesetzt.

### Runde 4
**Adversary:** Nachpruefung der Aenderung an `raeumePraefixAuf` (Code reference: frontend/e2e/abnahme-3009-ganzseite.staging.spec.ts:126-141, beforeAll :229-241). Nur diese Datei geaendert; Playwright --list mit Dummy-Zugang: 6 Tests laden (kein Lauf gegen Staging).
- Sicherheit PROVEN (statisch): geloescht wird nur, was (1) in `location_ids` eines Vergleichs mit Praefix `ABN-3009-` steht (:134-137) UND (2) Namen `E2E-GZ-`/`WSW-Helfer-` traegt (:131). Prueffkonto-Seed des PO ist nur betroffen, wenn ein `ABN-3009-`-Vergleich ihn enthaelt - nicht erzeugbar. Vor-Aufraeumen laeuft in beforeAll nach `einmalAnmelden` (:231) mit gueltigen Cookies; kein Login = Wurf vorher. workers:1 (playwright.3009-abnahme.staging.config.ts:14) + serial (:50): kein Wettlauf zwischen Vor-Aufraeumen und laufendem Wegwerf-Abo.
- Fehler im Vor-Aufraeumen: Befunde nur console.error (:235). Vertretbar, weil `presets.json()`-Fehler werfen (beforeAll rot) und der AC-5-Abschlusstest den Endzustand hart prueft: expect(raeumePraefixAuf).toEqual([]) (:335) und Praefix-Rest-Vergleiche (:341). Befunde werden nicht verschluckt, nur verschoben.
- Mutation M4 (Regex zurueck auf `E2E-GZ-`): KEIN Test rot (statisch). AC-5 (:335) prueft nur Loesch-Befunde und Vergleichs-Reste, nie Rest-ORTE; die Mutation laesst `WSW-Helfer-`-Orte still liegen. Finding F003-Rest: siehe F004. Mutation M5 (beforeAll-Aufruf entfernt): nur indirekt gefangen, wenn Reste die Quota fuellen (pruefeQuota :100-111 wirft), sonst nicht.
- Restluecke: Orte, deren Vergleichsanlage in seedAbo scheiterte, haengen an keinem Vergleich und werden nie geloescht (location_ids-Bindung :134).
- Live NACH DEPLOY (/e2e-verify): Zusicherung greift erst im AC-5-Abschlusstest, nicht lokal beobachtbar (Staging-Zugang fehlt).
**Implementierer:** F003 (Regex + Vor-Aufraeumen) umgesetzt; F004 als Rest-Risiko dokumentiert.

## Herkunft der Vorbedingungen

Staging-Zugangsdaten und Prüfkonto-Seed: nicht verfügbar im Adversary-Lauf; Herkunft: GZ_VALIDATOR_* aus .claude/validator.env, GZ_AUTH_* aus Staging-.env (operations_playbook.md). Live-ACs NACH DEPLOY.

## Verdict

Findings:
- F001 (behoben, Runde 3) MEDIUM edge_case: hubUebersichtModell.ts:365 Filter `({loc})=>loc` ungeprueft (Mutation M2/M3 gruen).
- F002 (behoben, Runde 3) LOW edge_case: transienter Plural-Text bei noch ladenden Orten (HubUebersicht.svelte:91) kann Live-Messung falsch rot machen.
- F003 (behoben, Runde 4) LOW edge_case: Wegwerf-Orte `WSW-Helfer-` aus seedAbo blieben bei abgebrochenem Abbau liegen (frontend/e2e/abnahme-3009-ganzseite.staging.spec.ts:131); Regex und Vor-Aufraeumen (:235) ergaenzt, Loeschumfang auf ABN-3009-Vergleiche begrenzt.
- F004 (offen, Rest-Risiko, nicht blockierend) MEDIUM edge_case: Mutation M4 (Regex zurueck) und M5 (beforeAll-Aufruf entfernt) faengt kein Test; AC-5 :335-341 prueft keine Rest-Orte. Code reference: frontend/e2e/abnahme-3009-ganzseite.staging.spec.ts:335. Vorschlag: im AC-5-Test Orte mit Namen `WSW-Helfer-`/`E2E-GZ-` nach dem Aufraeumen auf Anzahl wie vor dem Lauf pruefen.

VERDICT: VERIFIED — alle Punkte außer den Live-Messungen nach dem Staging-Deploy bestätigt.
Bestätigt (Code, Unit-Test 8/8, Mutationen M1–M3 rot, Werkzeug bereit): Input, Output, Side effects, AC-4 (Produktfix).
Werkzeugbereit, Live NACH DEPLOY (/e2e-verify bzw. Epic-Abschluss), nicht als bewiesen gezählt:
- AC-2, AC-3, AC-4 (Live-Teil), AC-5: cd frontend && npx playwright test --config playwright.3009-abnahme.staging.config.ts
- AC-1: cd frontend && npm run elementliste:abgleich -- --strict --abnahme  und  ... -- --strict --abnahme --sprache en (Exit 0, kein {text}-Sammeleintrag in elementliste_besitzer.json: geprüft, 0 Treffer)
- AC-6: Agent mockup-bildpruefer (.claude/agents/mockup-bildpruefer.md), höchstens zwei Runden
- AC-7: python3 scripts/soll_ist_bild.py, danach SendUserFile an den PO
- AC-8: Epic-Abschluss (#3177/#3178 unter #3466, danach #3009 und #2913 schließen)

## Zitierte Dateien (Belegstellen, Runde 3)

Code reference: frontend/playwright.3009-abnahme.staging.config.ts:9
Code reference: frontend/src/lib/components/shared/hub-uebersicht/hubUebersichtModell.ts:365
Code reference: frontend/e2e/abnahme-3009-ganzseite.staging.spec.ts:188
Code reference: frontend/src/lib/components/shared/__tests__/abnahme3009_ein_ort_wertebereiche.test.ts:1
Code reference: frontend/src/lib/i18n/messages/de/vergleich.json:29
Code reference: frontend/src/lib/i18n/messages/en/vergleich.json:29

## Geprüfte Dateien

- sha256:311365fded388f452669935dbcdf9c57f8ed864a7e7ea6811fc852f2ec8372c3  frontend/e2e/abnahme-3009-ganzseite.staging.spec.ts
- sha256:bad827af79d655076b8da97c6d16f07ba92de68ce9d98791bf1a61f67ef1d77c  frontend/playwright.3009-abnahme.staging.config.ts
- sha256:c2ae884d4aa1cdf6ee5fdc5f34ff4f5fccf00fbcc66ad4326e40e610e0301a83  frontend/src/lib/components/shared/__tests__/abnahme3009_ein_ort_wertebereiche.test.ts
- sha256:fbdba91dfc9dd19e8b692bfb16dd6ff1c210cfd786b004afa9d3a83863749e0c  frontend/src/lib/components/shared/hub-uebersicht/hubUebersichtModell.ts
- sha256:bfd9461cbaa5563ee6de50eee83246cbb54fc129dae585097fbd4cfe4d3d30b6  frontend/src/lib/i18n/messages/de/vergleich.json
- sha256:38de55bbb8ec8a81e58d7493a197ab2ca322a2aa30d40da6cefad84e797eac97  frontend/src/lib/i18n/messages/en/vergleich.json

## Prüfbasis

- base: bd6342793add4034938bfd104171728eeb8b60d4
- blob:ff0536f03c8defc298af104d5d51681713ff970a  frontend/e2e/abnahme-3009-ganzseite.staging.spec.ts
- blob:cbc63584ea3e6311f816d2ad325a8225b3472b1c  frontend/playwright.3009-abnahme.staging.config.ts
- blob:3e8e187907b5f810d43de3317f59adee7f578279  frontend/src/lib/components/shared/__tests__/abnahme3009_ein_ort_wertebereiche.test.ts
- blob:48bb33e631240cc99a3927a21331c49331faedcb  frontend/src/lib/components/shared/hub-uebersicht/hubUebersichtModell.ts
- blob:ae24951c165d3c7ac821d486b7dfd9790ac938ad  frontend/src/lib/i18n/messages/de/vergleich.json
- blob:e987b564e363ca66faa73c18ff2d425e7097e25b  frontend/src/lib/i18n/messages/en/vergleich.json

## Geprüfte Dateien

- sha256:311365fded388f452669935dbcdf9c57f8ed864a7e7ea6811fc852f2ec8372c3  frontend/e2e/abnahme-3009-ganzseite.staging.spec.ts
- sha256:bad827af79d655076b8da97c6d16f07ba92de68ce9d98791bf1a61f67ef1d77c  frontend/playwright.3009-abnahme.staging.config.ts
- sha256:c2ae884d4aa1cdf6ee5fdc5f34ff4f5fccf00fbcc66ad4326e40e610e0301a83  frontend/src/lib/components/shared/__tests__/abnahme3009_ein_ort_wertebereiche.test.ts
- sha256:fbdba91dfc9dd19e8b692bfb16dd6ff1c210cfd786b004afa9d3a83863749e0c  frontend/src/lib/components/shared/hub-uebersicht/hubUebersichtModell.ts
- sha256:bfd9461cbaa5563ee6de50eee83246cbb54fc129dae585097fbd4cfe4d3d30b6  frontend/src/lib/i18n/messages/de/vergleich.json
- sha256:38de55bbb8ec8a81e58d7493a197ab2ca322a2aa30d40da6cefad84e797eac97  frontend/src/lib/i18n/messages/en/vergleich.json

## Prüfbasis

- base: bd6342793add4034938bfd104171728eeb8b60d4
- blob:ff0536f03c8defc298af104d5d51681713ff970a  frontend/e2e/abnahme-3009-ganzseite.staging.spec.ts
- blob:cbc63584ea3e6311f816d2ad325a8225b3472b1c  frontend/playwright.3009-abnahme.staging.config.ts
- blob:3e8e187907b5f810d43de3317f59adee7f578279  frontend/src/lib/components/shared/__tests__/abnahme3009_ein_ort_wertebereiche.test.ts
- blob:48bb33e631240cc99a3927a21331c49331faedcb  frontend/src/lib/components/shared/hub-uebersicht/hubUebersichtModell.ts
- blob:ae24951c165d3c7ac821d486b7dfd9790ac938ad  frontend/src/lib/i18n/messages/de/vergleich.json
- blob:e987b564e363ca66faa73c18ff2d425e7097e25b  frontend/src/lib/i18n/messages/en/vergleich.json

## Geprüfte Dateien

- sha256:15b44d9f90a8666a71e5a1e91d6927784df1f53c23a0781af0394621fd0db2e9  frontend/e2e/abnahme-3009-ganzseite.staging.spec.ts
- sha256:bad827af79d655076b8da97c6d16f07ba92de68ce9d98791bf1a61f67ef1d77c  frontend/playwright.3009-abnahme.staging.config.ts
- sha256:c2ae884d4aa1cdf6ee5fdc5f34ff4f5fccf00fbcc66ad4326e40e610e0301a83  frontend/src/lib/components/shared/__tests__/abnahme3009_ein_ort_wertebereiche.test.ts
- sha256:fbdba91dfc9dd19e8b692bfb16dd6ff1c210cfd786b004afa9d3a83863749e0c  frontend/src/lib/components/shared/hub-uebersicht/hubUebersichtModell.ts
- sha256:bfd9461cbaa5563ee6de50eee83246cbb54fc129dae585097fbd4cfe4d3d30b6  frontend/src/lib/i18n/messages/de/vergleich.json
- sha256:38de55bbb8ec8a81e58d7493a197ab2ca322a2aa30d40da6cefad84e797eac97  frontend/src/lib/i18n/messages/en/vergleich.json

## Prüfbasis

- base: bd6342793add4034938bfd104171728eeb8b60d4
- blob:93ac45d2274da29197e4e866050f9039d8c11e2c  frontend/e2e/abnahme-3009-ganzseite.staging.spec.ts
- blob:cbc63584ea3e6311f816d2ad325a8225b3472b1c  frontend/playwright.3009-abnahme.staging.config.ts
- blob:3e8e187907b5f810d43de3317f59adee7f578279  frontend/src/lib/components/shared/__tests__/abnahme3009_ein_ort_wertebereiche.test.ts
- blob:48bb33e631240cc99a3927a21331c49331faedcb  frontend/src/lib/components/shared/hub-uebersicht/hubUebersichtModell.ts
- blob:ae24951c165d3c7ac821d486b7dfd9790ac938ad  frontend/src/lib/i18n/messages/de/vergleich.json
- blob:e987b564e363ca66faa73c18ff2d425e7097e25b  frontend/src/lib/i18n/messages/en/vergleich.json
