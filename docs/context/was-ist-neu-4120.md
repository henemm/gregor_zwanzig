# Kontext: „Was ist neu“ – Versionshinweise je Version (Issue #4120)

Workflow `was-ist-neu-4120` · Phase 1 · 28.12.2026

## Auftrag

PO-Wunsch (27.12.2026): „ich will nachvollziehen können, was bei einer neuen Software-Version an neuen Features dabei ist. Kotoba-Line hat das schon.“
PO-Entscheidung Umfang (27.12.2026): „alles neue soll gemeldet werden“ – Einträge für alles, was Nutzer bemerken, auch Mail, Telegram, SMS; unsichtbare Umbauten ohne Eintrag.
Kein Epic; direkter Auftrag des PO. Intake: voller Ablauf, Vorschau Heute/Entwurf in /20-analyse.

## PWA-Standard (verbindlich, `docs/pwa-standard.md`)

- **PWA-27** „Was ist neu“ in Alltagssprache. Vorbilder: `event-planer:paula/web/app.js#notizenVon`, `kotoba_line:client/src/whats-new.js#notesSince`.
- **BED-01** Hinweis als Karte unten über der Navigation: Titel, ein Satz, höchstens zwei Knöpfe; „Später“ blendet aus, neue Version meldet sich beim nächsten Öffnen wieder.
- **BED-02** nie zwei Hinweise zugleich; Rangfolge Neue Version → „Aktualisiert“ → Installieren → Rest.
- **BED-09** Konto-Menü-Reihenfolge: Einstellungen, Claude-Verbindungen, Geräte/Zugänge, Als App installieren, **Was ist neu**, Daten/Datenschutz, Abmelden, Konto löschen, zuletzt **Version mit „Nach neuer Version suchen“**.
- Gregor-Ausnahme **PWA-03** (`docs/pwa-standard.json`, seit 2026-12-27): neue Version wird erst nach dem Tipp geladen (Datenvolumen). Folge: die Notizen der wartenden Version liegen vor dem Tipp **nicht** im Vorrat (anders als Paula), sie müssen klein separat geholt oder im Service Worker mitgeliefert werden.

## Vorbilder im Detail

**Kotoba-Line** (`client/changelog.json`, `client/src/whats-new.js`, Issue kotoba_line#93/#114):
- Einträge `{version: "vN", summary, notes[]}`; Versionen sind ganze Zahlen `vN`, CI lehnt Client-Änderung ohne Versionssprung ab.
- `notesSince(changelog, from, to)`: alle Einträge zwischen gesehener und neuer Version, neueste zuerst (übersprungene Versionen inklusive).
- `sheetSummary`: ein Eintrag → sein Satz; mehrere → „N Aktualisierungen auf einmal:“ + bis zu 4 Sätze, Rest gezählt.
- `startingPoint`: Gerät ohne Merker, aber mit Daten → letzte Version zeigen; neues Gerät → nichts.
- Nur Deutsch.

**Paula** (`event-planer`, Issue #24/#70, Spec `docs/specs/feature/aenderungsnotizen.md`):
- Notizen **im zweisprachigen Textkatalog**: `app.notiz.<n>.satz`, `.punkt.<k>`, `.datum`; lückenlose Nummern ab 1, gleiche Nummern DE/EN, keine Platzhalter, einzeilig.
- Pflichtprüfung `tests/notizen_stand.json`: „Stand der App“ → höchste Notiznummer, streng steigend; App-Änderung ohne neue Notiz → Test rot mit Meldung, was einzutragen ist.
- Hinweis klappt „Mehr erfahren“ auf (Variante A); Liste „Was ist neu“ nach Tag gruppiert in den Einstellungen; Merker `paula.notiz` (höchste gesehene Nummer) in localStorage; „Aktualisiert“ einmalig nach stillem Update; Lesen der Liste setzt den Merker.
- Notiztexte nur per `textContent` (kein HTML).

Kopien liegen im Scratchpad der Sitzung (nicht im Repo).

## Ist-Stand Gregor

- **Update-Hinweis** (#2316): `frontend/src/routes/+layout.svelte:298-338` (`data-testid="update-hinweis"`, Texte `bausteine.hinweis.update_verfuegbar`, `.spaeter`, `.aktualisieren`, `.update_fehlgeschlagen`), Init Z. 172-200. Logik `frontend/src/lib/pwa/serviceWorkerUpdate.ts` (Drossel 60 s, Intervall 30 min, „Später“ nur im Modul, keine Persistenz; wartet Speichern ab, PWA-04).
- **Service Worker** `frontend/src/service-worker.ts`: Cache `gz-${version}` aus `$service-worker` (SvelteKit-Zeitstempel, `svelte.config.js` setzt kein `kit.version`). Neuer Worker installiert ohne Vorladen, lädt erst im `message`-Zweig vor `skipWaiting()`.
- **Konto-Menü** `frontend/src/lib/components/ui/sidebar/KontoSheet.svelte` (Basis `components/mobile/Sheet.svelte`): Kanäle & Empfänger, Einstellungen, System-Status, Hilfe, Dunkles Design, Admin, Datenexport, Abmelden; Fuß Z. 90 `nav.konto_sheet.version` = fester Text „V0.20 · Wetter-Briefing“ (`messages/de/nav.json:20`, EN „V0.20 · Weather briefing“); Test-Anker `frontend/src/routes/__tests__/f4KatalogAnker.ts:236`. Kein „Was ist neu“, kein „Nach neuer Version suchen“.
- **Versionsnummer:** keine echte; `frontend/package.json` `0.0.1` ungenutzt, kein `define` in `vite.config.ts`. Go hat `gitCommit` per ldflags (`cmd/server/main.go:25`).
- **i18n:** `frontend/src/lib/i18n/messages/{de,en}/<bereich>.json`, `$t()` / `tr()` / `trFor()`, Parität-Test `frontend/src/lib/i18n/__tests__/paritaet_de_en.test.ts`, Regeln `docs/reference/i18n_konventionen.md` (ADR-0104). Sprache: Profil > Cookie `gz_lang` > Accept-Language.
- **Dialoge:** `components/mobile/Sheet.svelte` (mobil), `components/ui/dialog/` (Desktop).
- **Kein** Changelog, keine Release-Notes vorhanden.
- **CI** `.github/workflows/ci.yml`: test, go-test, frontend-test, svelte-check, lint (enthält „PWA-Standard (nur Hinweis)“ `docs/pwa_pruefen.py`), e2e (Positivliste `.github/ci_e2e_specs.txt`), deploy. Keine Pfad-Filter.
- **Tests:** Unit `serviceWorkerUpdate.test.ts` (node:test), E2E `frontend/e2e/pwa-update-erkennung.spec.ts`, `pwa-update-und-abmelden.spec.ts`, `systemhinweise-unter-konto-sheet.spec.ts`.

## Relevante Specs / ADRs

- `docs/specs/modules/pwa_update_erkennung.md`, `pwa_installierbar_offline_start.md`, `pwa_offline_ansicht_letzter_stand.md`, `speicherung_beim_neuladen.md`
- ADR-0061 (PWA-Service-Worker-Bauform), ADR-0104 (Zweisprachigkeit), ADR-0095 (Kanal-Gleichrang)
- Konto-Sheet-Konzept: `docs/design-requests/mobile_shell_ohne_topbar.md` §3, §8

## Offene Punkte für /20-analyse

1. **Ablage der Einträge:** JSON-Datei wie Kotoba vs. Katalogschlüssel wie Paula (zweisprachig, Parität-Test vorhanden). Paula-Weg passt zu ADR-0104.
2. **Notizen der wartenden Version vor dem Tipp** trotz PWA-03-Ausnahme: kleine Datei frisch vom Server holen (wenige KB) oder im Service Worker einbetten.
3. **Version je Build vs. Version je Eintrag:** jede Auslieferung erzeugt einen neuen Service-Worker-Stand und damit heute den Hinweis, auch bei unsichtbaren Umbauten. Zu klären: Hinweis nur zeigen, wenn neue Einträge vorliegen (sonst still im Hintergrund?) oder weiter mit Standardsatz. Sichtbare Versionsnummer = höchste Eintragsnummer, nicht der Build-Zeitstempel.
4. **Pflichtprüfung:** Wie erkennt CI „sichtbare Änderung ohne Eintrag“? Pfadregel (Frontend-Komponenten, Renderer, Kanal-Formate, Katalogtexte) vs. Paula-Stand-Datei. Gefahr von Fehlalarmen bei mehrmals täglicher Auslieferung und parallelen Sitzungen (Konflikte in einer gemeinsamen Stand-Datei).
5. **Kanal-Neuerungen** (Mail/Telegram/SMS) in derselben Liste; Kennzeichnung nach Kanal?
6. Konto-Menü nach BED-09 ergänzen: „Was ist neu“ und Versionsblock mit „Nach neuer Version suchen“ (letzteres ggf. eigener Schnitt).
7. Erste Einträge: rückwirkend die letzten sichtbaren Neuerungen oder Start mit dieser Funktion.

## Risiken

- Kundenwirkung: alle Nutzer sehen den Hinweis; falsche Rangfolge kann den Update-Weg (#2316/#2128) stören – bestehende E2E-Tests müssen grün bleiben.
- Umfang: mehrere Module (Layout, Konto-Menü, Service Worker/Update-Logik, Katalog, CI-Prüfung) – Grenze 4–5 Dateien / ±250 Zeilen App-Code beachten, ggf. Schnitt in Scheiben.
- Pflege-Disziplin: ohne harte Prüfung veraltet die Liste.

## Analysis (Zwischenstand 28.12.2026, Sitzung 2)

**Exploration (bestätigt):** Update-Hinweis `+layout.svelte` L233-235 `updateHinweisSichtbar = updateBereit && !iosHinweisSichtbar && !passkeyAngebotSichtbar && !istAnlegeSeite` → Update hat heute den NIEDRIGSTEN Rang (BED-02 verlangt den höchsten) = Bestand-Lücke, eigenes Issue. Service Worker: `/api/` am Worker vorbei; `static/` cache-first (nach Update veraltet, daher ungeeignet für Notizen der wartenden Version); SvelteKit-Route außerhalb `/api` = Netz ohne Ablage. Konto-Menü: `links`-Array L40-46, Fuß L90 `nav.konto_sheet.version` (gepinnt: `deutsch_unveraendert.test.ts:155`, `f4KatalogAnker.ts:236`, dazu „V0.20“ in `navigation_und_speicheranzeige_sprache.test.ts`, `en_restbegriffe_2919.test.ts`). Desktop-Benutzermenü `Sidebar.svelte` ~L160-205 ohne Hilfe/Version. Listen-Vorbild `routes/hilfe/+page.svelte` (iteriert `Object.keys(de).filter(regex)`, Kommentar `// i18n-dynamic: hilfe.befehle.` für den Verwaisten-Test). Anker `f12KatalogAnker.ts:23-25` pinnt `bausteine.hinweis.*`. E2E nutzen `getByTestId('update-hinweis')` und Knopf „Aktualisieren“ exakt. CI ohne Pfadfilter, Checkout flach; Pflichtprüfung braucht Fetch der PR-Basis.

**Strategische Bewertung (Plan):**
- Ablage: Katalog wie Paula (`neuigkeiten.<n>.satz/.punkt.<k>/.datum`, de+en, lückenlos), sichtbare Versionsnummer = höchste Eintragsnummer.
- Notizen der wartenden Version vor dem Tipp: kleine Route (Netz, ohne Ablage, `?lang=`, mit Build-Kennung zur Gegenprüfung), ohne Anmeldung erreichbar (Auth-Positivliste). Nicht im Service Worker einbetten (wird bei jeder Update-Prüfung geladen, wächst).
- Pflichtprüfung: CI-Schritt im PR, Pfadregel inkl. Renderer in `src/` (Mail/Telegram/SMS), Vermerk „Neuigkeit: keine – <Grund>“ im PR-Text; erst Hinweis, dann hart. Nummernkollision paralleler PRs = gewollter Konflikt.
- Schnitt (Epic, 4 Scheiben): S1 Katalog + reine Logik + Seite „Was ist neu“ + Konto-Menü-Punkt mobil/Desktop + echte Versionsnummer (5 Dateien, ~230 LoC); S2 Pflichtprüfung + erste Einträge (3, ~120); S3 Notizen-Route + Inhalt im Update-Hinweis („Mehr erfahren“) (4, ~220); S4 „Aktualisiert“ einmalig + „Nach neuer Version suchen“ (3, ~150). Rangfolge-Issue vor S3.
- Erste Einträge: Nr. 1 = diese Funktion plus höchstens 2-3 jüngste echte Neuerungen, kein rückwirkendes Aufarbeiten.

**Produktfragen an den PO (offen, mit Vorschau):**
1. Auslieferung ohne neuen Eintrag: Hinweis mit Standardsatz „Kleine Fehlerbehebungen und Verbesserungen.“ (Paula AC-09, PWA-Standard) vs. still beim nächsten Kaltstart (Plan-Empfehlung: weniger Störung/Datenvolumen bei mehreren Auslieferungen täglich; wäre Abweichung vom Standard → Regel/Ausnahme in `pwa-standard.json`).
2. Kanal-Kennzeichnung in der Liste: A ohne Etikett (Satz nennt den Kanal) vs. B Etikett App/Mail/Telegram/SMS je Eintrag.

**Vorschau:** „Heute“-Bilder von Staging (393 px, hell, Testkonto leer, Name durch „Anna Beispiel“ ersetzt) liegen unter `docs/artifacts/was-ist-neu-4120/heute-hinweis.png`, `heute-konto.png`; Werkzeug `werkzeug/heute.mjs` (läuft auf dem Server, `~/claude-4120-shot`, Zugang aus `validator.env` + Staging-`.env`; Anmeldung im Desktop-Kontext, Cookies in den Mobil-Kontext). Hinweis-Karte „Heute“ ist 1:1 aus dem Markup von `+layout.svelte` nachgebaut (echter Fall nicht auslösbar). Entwürfe: gleiches Werkzeug, Entwurfs-Markup in die echte Staging-Seite einspritzen (echte Farben/Schriften): Hinweis mit einer Neuerung, aufgeklappt mit mehreren, Konto-Menü mit „Was ist neu“ + echter Version, Liste A/B (auf `/hilfe` den Inhalt ersetzen). Dann Übersicht-HTML + Bild, committen (`git add -f`), Kommentar im Issue mit eingebettetem Bild, PO-Fragen per AskUserQuestion.

**Vorschau (fertig, 28.12.2026):** `docs/artifacts/was-ist-neu-4120/vorschau.html` + `vorschau.png` (Commit cbd1c154), Entwurfsbilder `entwurf-*.png`, Werkzeug `werkzeug/entwurf.mjs`, `werkzeug/vorschau.mjs` (Server `~/claude-4120-shot`). Im Issue eingebettet (Kommentar 8148138391).

**PO-Entscheidungen 28.12.2026:** (1) Auslieferung ohne neuen Eintrag → Hinweis mit Standardsatz „Kleine Verbesserungen und Fehlerbehebungen.“ (standardkonform, keine Ausnahme). (2) Liste „Was ist neu“ → Variante B mit Kanal-Etikett je Eintrag (APP/MAIL/TELEGRAM/SMS, mehrere möglich) → Katalog-Eintrag braucht Feld `kanaele`. Wortlaut aller sichtbaren Texte im Issue-Kommentar „PO-Entscheidungen“.

**Epic-Schnitt (erledigt 28.12.2026):** #4120 trägt `epic`; Unter-Issues #4147 Rangfolge BED-02 (vor S3), #4148 S1, #4149 S2, #4150 S3, #4151 S4. `epic:freigegeben` setzt PO/Leitstand. Weiter mit `/30-write-spec #4120` (Spec über das ganze Vorhaben, Umsetzung je Scheibe).
