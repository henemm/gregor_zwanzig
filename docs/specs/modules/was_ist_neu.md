---
entity_id: was_ist_neu
type: module
created: 2026-12-28
updated: 2026-12-28
status: draft
supersedes: []
version: "1.1"
tags: [pwa, frontend, i18n, pwa-27, bed-02, bed-09, epic-4120]
---

# Was ist neu (Versionshinweise je Version)

Issue #4120 (Epic) · Scheiben #4147, #4148, #4149, #4150, #4151 · Fortschreibung `pwa_update_erkennung.md` (#2316), ADR-0061, ADR-0104, ADR-0095

## Approval

- [ ] Approved

## Purpose

Nutzer erfahren bei jeder neuen Version in Alltagssprache, was sich für sie geändert hat, in der App und in Mail, Telegram und SMS (PWA-27). Die Neuerungen stehen als zweisprachige Einträge im Sprachkatalog, erscheinen im Update-Hinweis, auf einer Seite „Was ist neu“ im Konto-Menü und als einmaliges „Aktualisiert“. Unsichtbare Umbauten bekommen keinen Eintrag; Push-Mitteilungen gibt es nicht.

## Source

- **File:** `frontend/src/lib/neuigkeiten/neuigkeiten.ts` (neu, reine Logik)
- **Identifier:** `eintraege`, `seit(gesehen, aktuell)`, `zusammenfassung`, `aktuelleVersion`
- **Schicht:** Frontend (SvelteKit) für alles Sichtbare; die Pflichtprüfung (S2) läuft als CI-Schritt. Kein Go-Anteil, kein Python-Anwendungscode (Python-Renderer werden nur als Pfadregel der Prüfung gelesen). Kanal-Neuerungen (Mail/Telegram/SMS) stehen als Katalogeinträge im Frontend-Katalog mit Kanal-Etikett; die Kanäle selbst ändern sich nicht.

## Estimated Scope

- **LoC:** ca. 720 App-Code über fünf Issues (Tests nicht gezählt)
- **Files:** ca. 18 über alle Scheiben, je Scheibe höchstens 5
- **Effort:** high (Schnitt in Scheiben wegen Grenze 4-5 Dateien / ±250 Zeilen)

### Scheiben (je eigenes Issue, Reihenfolge: #4147 vor #4150)

| Issue | Scheibe | Inhalt | Dateien (Plan) | Schätzung |
|-------|---------|--------|----------------|-----------|
| #4147 | S0 | Rangfolge BED-02: Update-Hinweis bekommt den höchsten Rang (heute niedrigster, `+layout.svelte` `updateHinweisSichtbar`) | `frontend/src/routes/+layout.svelte`, ggf. kleines Hilfsmodul, E2E `frontend/e2e/pwa-update-erkennung.spec.ts` | ~2-3 Dateien, ~60 LoC |
| #4148 | S1 | Katalog `neuigkeiten.json` (de/en), reine Logik, Seite „Was ist neu“, Menüpunkt mobil und Desktop, echte Versionsnummer im Menüfuß | `frontend/src/lib/i18n/messages/{de,en}/neuigkeiten.json`, `frontend/src/lib/neuigkeiten/neuigkeiten.ts`, `frontend/src/routes/neuigkeiten/+page.svelte`, `KontoSheet.svelte`, `Sidebar.svelte`, `messages/{de,en}/nav.json` | ~5 Dateien, ~230 LoC |
| #4149 | S2 | Pflichtprüfung im PR, erste Einträge, Doku Liefer-Workflow | `.github/workflows/ci.yml`, Prüfskript unter `scripts/` oder `.github/`, `docs/reference/operations_playbook.md`, Einträge in `neuigkeiten.json` | ~3 Dateien, ~120 LoC |
| #4150 | S3 | Notizen-Route (Netz, ohne Ablage) und Inhalt im Update-Hinweis mit „Mehr“/„Weniger“ | `frontend/src/routes/version-notizen/+server.ts`, `frontend/src/hooks.server.ts` (Positivliste), `frontend/src/routes/+layout.svelte`, `frontend/src/lib/pwa/serviceWorkerUpdate.ts` | ~4 Dateien, ~220 LoC |
| #4151 | S4 | „Aktualisiert“ einmalig nach Update ohne Hinweis, „Nach neuer Version suchen“ | `+layout.svelte`, `KontoSheet.svelte`, `Sidebar.svelte`, `serviceWorkerUpdate.ts` | ~3 Dateien, ~150 LoC |

Nicht dabei: Push-Mitteilungen, Einträge für unsichtbare Umbauten, rückwirkende Aufarbeitung älterer Versionen, Zähler-Abzeichen am Menüpunkt.

## Scope

**Dabei:** Katalog der Neuerungen (DE/EN, mit Kanal-Etiketten), Seite „Was ist neu“, Menüpunkt mobil und Desktop, echte Versionsnummer, Inhalt im Update-Hinweis mit „Mehr“/„Weniger“, Notizen-Route für die wartende Version, einmaliges „Aktualisiert – das ist neu“, „Nach neuer Version suchen“, Rangfolge der Hinweise nach BED-02, Pflichtprüfung im Pull Request, erste Einträge.

**Nicht dabei:** Push-Mitteilungen, Einträge für unsichtbare Umbauten, rückwirkende Aufarbeitung älterer Versionen, Zähler-Abzeichen am Menüpunkt, Änderungen an Mail-, Telegram- oder SMS-Inhalten selbst.

Umsetzung je Scheibe in eigenem Issue (Tabelle unter „Estimated Scope“); jede Scheibe wird einzeln ausgeliefert und abgenommen, Reihenfolge S0 → S1 → S2 → S3 → S4 (S0 zwingend vor S3).

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `frontend/src/routes/+layout.svelte` | Modul | Update-Hinweis (`data-testid="update-hinweis"`), Rangfolge, „Aktualisiert“ |
| `frontend/src/lib/pwa/serviceWorkerUpdate.ts` | Modul | Update-Ablauf, Prüfung, Drossel 60 s; neue sofortige Prüfung ohne Drossel (S4) |
| `frontend/src/service-worker.ts` | Modul | bleibt unverändert; `/api/` und Netz-Routen am Worker vorbei, kein Einbetten der Notizen |
| `frontend/src/lib/components/ui/sidebar/KontoSheet.svelte` | Modul | mobiles Konto-Menü (BED-09) |
| `frontend/src/lib/components/ui/sidebar/Sidebar.svelte` | Modul | Desktop-Benutzermenü |
| `frontend/src/lib/i18n/messages/{de,en}/` | Katalog | neuer Bereich `neuigkeiten`; `nav.konto_sheet.version` wird abgelöst |
| `frontend/src/lib/i18n/__tests__/paritaet_de_en.test.ts` | Test | Parität DE/EN erzwingt gleiche Schlüssel |
| `frontend/src/routes/hilfe/+page.svelte` | Vorbild | Listen aus Katalogschlüsseln (`Object.keys(de).filter(regex)`, Marker `// i18n-dynamic:`) |
| `frontend/src/hooks.server.ts` (`publicPaths`) | Auth-Positivliste | Notizen-Route ohne Anmeldung erreichbar |
| `.github/workflows/ci.yml` | CI | Schritt Pflichtprüfung (S2), flacher Checkout braucht Fetch der PR-Basis |
| `docs/pwa-standard.md` / `docs/pwa-standard.json` | Standard | PWA-27, BED-01, BED-02, BED-09; Ausnahme PWA-03 (Update wird erst nach dem Tipp geladen) |
| `docs/reference/i18n_konventionen.md` | Regeln | ADR-0104: Katalog, Parität, keine Protokoll-Token |
| ADR-0061, ADR-0104, ADR-0095 | ADR | Service-Worker-Bauform, Zweisprachigkeit, Kanal-Gleichrang |
| Bestehende Test-Anker `deutsch_unveraendert.test.ts:155`, `f4KatalogAnker.ts:236`, `navigation_und_speicheranzeige_sprache.test.ts`, `en_restbegriffe_2919.test.ts` | Tests | pinnen „V0.20 · Wetter-Briefing“; werden mit S1 auf die echte Version umgestellt |

## Implementation Details

**Ablage der Einträge (wie Vorbild Paula):** im Katalog, Bereich `neuigkeiten`, je Eintrag `neuigkeiten.<n>.satz` (Pflicht), `.punkt.<k>` (optional, Einzelpunkte), `.datum` (Datum der Version), `.kanaele` (Liste aus APP, MAIL, TELEGRAM, SMS, mehrere möglich). Nummern lückenlos ab 1, in DE und EN gleiche Nummern, einzeilig, ohne Platzhalter, Ausgabe nur als Text (kein HTML). Die Etiketten sind Nutzertext und kommen über den Katalog DE/EN, nicht als Protokoll-Token.

**Versionsnummer:** sichtbare Version = höchste Eintragsnummer (nicht der Build-Zeitstempel). Sie ersetzt den festen Text „V0.20 · Wetter-Briefing“ im Menüfuß; die Katalogschlüssel `nav.konto_sheet.version` und ihre Test-Anker werden angepasst.

**Reine Logik (`neuigkeiten.ts`):** Einträge aus dem Katalog lesen (Schlüsselmuster), neueste zuerst; `seit(gesehen, aktuell)` liefert alle Einträge nach der gesehenen bis einschließlich der aktuellen Nummer, übersprungene Versionen eingeschlossen; `zusammenfassung`: ein Eintrag → sein Satz, mehrere → „{n} Neuerungen seit deinem letzten Besuch.“; kein Eintrag in diesem Bereich → Standardsatz „Kleine Verbesserungen und Fehlerbehebungen.“ (EN-Pendant im Katalog, z. B. „Small improvements and bug fixes.“).

**Merker:** zuletzt gesehene Version im Gerät (localStorage). Ohne Merker (Erstbesuch, neues Gerät) wird nichts gezeigt; der Merker wird still auf die aktuelle Version gesetzt. Das Öffnen der Liste, „Aktualisieren“ und „OK“ setzen den Merker.

**Seite „Was ist neu“** (`/neuigkeiten`, nur für angemeldete Nutzer): Titel „Was ist neu“, Einleitung „Alles, was sich für dich geändert hat, in der App und in Mail, Telegram und SMS.“, je Eintrag Kopfzeile „Die Version „{n}“ · {Datum}“, Satz, optionale Punkte, Etikett(e) je Kanal (Variante B, PO 28.12.2026). Kein Zähler-Abzeichen am Menüpunkt.

**Konto-Menü (mobil `KontoSheet.svelte`) und Desktop-Benutzermenü (`Sidebar.svelte`):** Punkt „Was ist neu“ an der Stelle laut BED-09; Fuß „Die Version „{n}“ · {Datum}“ mit Knopf „Nach neuer Version suchen“ (S4).

**Notizen der wartenden Version (S3):** wegen der Gregor-Ausnahme PWA-03 liegt die neue Version vor dem Tipp nicht im Vorrat. Eine kleine SvelteKit-Route (`/version-notizen`, außerhalb `/api`) liefert frisch vom Netz (nicht im Service-Worker-Speicher) die Einträge der wartenden Version, sprachabhängig über `?lang=`, mit Build-Kennung zur Gegenprüfung, dass die Notizen zur wartenden Version passen. Ohne Anmeldung erreichbar (Eintrag in `publicPaths` in `hooks.server.ts`). Nicht im Service Worker eingebettet. Ist die Route nicht erreichbar oder passt die Kennung nicht, zeigt der Hinweis den Standardsatz; „Aktualisieren“ bleibt möglich.

**Update-Hinweis (BED-01/BED-02):** Titel „Die Version „{n}“ ist bereit“, Satz (Zusammenfassung), „Mehr“/„Weniger“ klappt die Einzelpunkte auf bzw. zu, Knöpfe „Später“ und „Aktualisieren“ (bestehende Texte und `data-testid="update-hinweis"` bleiben). Rangfolge: Neue Version, „Aktualisiert“, Installieren, übrige Angebote; nie zwei Hinweise zugleich; nie über ungespeicherten Eingaben (Anlege-Seite bleibt Ausnahme, wie heute).

**„Aktualisiert“ (S4):** nach einem Update, das ohne Hinweis stattfand (Kaltstart), einmalig Karte „Aktualisiert auf die Version „{n}“ – das ist neu“ mit Knopf „OK“.

**Nach neuer Version suchen (S4):** stößt die Update-Prüfung sofort an (ohne Drossel) und meldet das Ergebnis: neue Version → Update-Hinweis; keine → kurze Rückmeldung (Text im Katalog).

**Pflichtprüfung (S2):** CI-Schritt im Pull Request. Berührt der PR nutzersichtbaren Code (`frontend/src/` außer Tests, Renderer und Kanal-Formate in `src/` für Mail/Telegram/SMS), braucht er einen neuen Katalog-Eintrag unter `neuigkeiten` oder im PR-Text den Vermerk `Neuigkeit: keine – <Grund>`. Zuerst nur Hinweis, nach einer Woche hart. Nummernkollision paralleler PRs ist ein gewollter Konflikt. Der CI-Checkout ist flach, die Basis des PR wird zusätzlich geholt. Doku im Liefer-Workflow (`docs/reference/operations_playbook.md`).

**Erste Einträge (S2):** Nr. 1 = „Was ist neu“ selbst, dazu höchstens 2-3 jüngste echte Neuerungen, kein rückwirkendes Aufarbeiten.

**Versions-Nennung (PO-Vorgabe 28.12.2026 für alle PWAs, Vorbild henemm/buha#346):** Wo die App ihre Version nennt, steht immer „die Version“ davor und die Nummer in Anführungszeichen, z. B. „Du benutzt jetzt die Version „12“.“; DE mit „…“, EN mit “…” („the version “{n}”“). Gilt für Update-Hinweis, „Aktualisiert“, Seite „Was ist neu“ und Menüfuß.

**Wörtliche Texte (DE):** „Die Version „{n}“ ist bereit“ · „{n} Neuerungen seit deinem letzten Besuch.“ · „Mehr“ / „Weniger“ · „Später“ · „Aktualisieren“ · „Aktualisiert auf die Version „{n}“ – das ist neu“ · „OK“ · Menüpunkt „Was ist neu“ · „Die Version „{n}“ · {Datum}“ · „Nach neuer Version suchen“ · Seitentitel „Was ist neu“ · Einleitung wie oben · „Kleine Verbesserungen und Fehlerbehebungen.“ Alle neuen Texte mit EN-Pendant im Katalog (ADR-0104); EN-Wortlaut: “The version “{n}” is ready” · “Updated to the version “{n}” – here’s what’s new” · “The version “{n}” · {date}”.

## Expected Behavior

- **Input:** neue Auslieferung der App; Nutzer öffnet App, Konto-Menü oder die Seite „Was ist neu“.
- **Output:** Hinweis mit Inhalt der Neuerungen, Liste der Neuerungen mit Kanal-Etiketten, echte Versionsnummer im Menüfuß, einmaliges „Aktualisiert“.
- **Side effects:** neuer localStorage-Schlüssel für die zuletzt gesehene Version; neue öffentliche Route `/version-notizen`; neuer Katalogbereich `neuigkeiten`; neuer CI-Schritt. Keine neuen Abhängigkeiten, keine Berechtigungen, keine Nutzerdaten bewegt (Mandantentrennung nicht berührt; die Notizen-Route liefert nur öffentliche Texte, keinen Nutzerbezug).

## Test Plan

### Automated Tests (TDD RED, je Scheibe)

- **S0 (#4147):** E2E Rangfolge (AC-1, AC-2) in `frontend/e2e/` gegen den Hinweis-Zustand; bestehende E2E `pwa-update-erkennung.spec.ts`, `pwa-update-und-abmelden.spec.ts`, `systemhinweise-unter-konto-sheet.spec.ts` bleiben grün.
- **S1 (#4148):** Unit-Tests der reinen Logik `neuigkeiten.ts` (AC-7 Versionsnummer, AC-8 `seit()` inkl. übersprungener Versionen und Zusammenfassung, AC-9 Erstbesuch, AC-10 Merker); Katalog-Paritätstest DE/EN mit lückenlosen Nummern (AC-6); Katalogtest Versions-Nennung über alle Texte mit Versionsnummer, wächst mit S3/S4 mit (AC-28); Komponententest Textausgabe ohne HTML (AC-11); E2E Menüpunkt mobil 393 px und Desktop, Seite mit Einleitung, Reihenfolge und Etiketten (AC-3, AC-4, AC-5).
- **S2 (#4149):** Tests des Prüfskripts mit erfundenen Datei-Listen und PR-Texten: sichtbarer Code ohne Eintrag/Vermerk → Meldung (AC-12), nur Tests/Doku → keine Meldung (AC-13), Vermerk `Neuigkeit: keine – <Grund>` → keine Meldung; Katalogtest erste Einträge (AC-15). AC-14 belegt der Lückenlos-Test (doppelte Nummer ⇒ rot). AC-27 nachgelagert per `workflow.py nachweis`.
- **S3 (#4150):** Unit-Tests der Abruf- und Rückfalllogik (AC-18 nicht erreichbar / falsche Build-Kennung, AC-19 ohne neuen Eintrag); Server-Test der Route ohne Anmeldung, ohne Nutzerdaten, mit `Cache-Control: no-store` und am Service Worker vorbei (AC-20); E2E Hinweis mit Satz, „Mehr“/„Weniger“, „Später“ (AC-16, AC-17, AC-21).
- **S4 (#4151):** Unit-Tests Merker und „Aktualisiert“ einmalig (AC-22), Rangfolge mit Installationsangebot (AC-23), sofortige Prüfung trotz Drossel (AC-24, AC-25); E2E Karte „Aktualisiert“ und Knopf „Nach neuer Version suchen“. AC-26 nachgelagert nach Deploy.

Mutations-Gegenprobe je Scheibe durch den `implementation-validator`.

## Acceptance Criteria

Kennzeichnung: [S0] = #4147, [S1] = #4148, [S2] = #4149, [S3] = #4150, [S4] = #4151.

- **AC-1:** [S0] Given ein neuer Update-Hinweis ist bereit und zugleich wäre ein Installations- oder Passkey-Angebot fällig / When die App geöffnet ist / Then zeigt sie nur den Update-Hinweis (Kennung `update-hinweis`), nie zwei Hinweise zugleich.
  - Test: E2E mit gleichzeitig fälligem Angebot; sichtbar ist nur der Update-Hinweis, nach „Später“ erscheint das andere Angebot.

- **AC-2:** [S0] Given der Nutzer hat auf der Anlege-Seite ungespeicherte Eingaben / When eine neue Version bereit ist / Then bleibt der Update-Hinweis wie heute zurückgehalten und die Eingaben gehen nicht verloren.
  - Test: E2E auf der Anlege-Seite mit getippter Eingabe; kein Hinweis über der Eingabe, Eingabe unverändert.

- **AC-3:** [S1] Given die App ist geöffnet, mobil oder am Rechner / When der Nutzer das Konto-Menü bzw. das Benutzermenü öffnet / Then steht dort der Punkt „Was ist neu“ an der Stelle laut BED-09 und führt zur Seite „Was ist neu“.
  - Test: E2E mobil (393 px) und Desktop; Menü öffnen, Punkt antippen, Seite mit Titel „Was ist neu“ ist offen.

- **AC-4:** [S1] Given es gibt mehrere Neuerungen im Katalog / When der Nutzer die Seite „Was ist neu“ öffnet / Then sieht er die Einleitung „Alles, was sich für dich geändert hat, in der App und in Mail, Telegram und SMS.“ und die Einträge, neueste zuerst, je mit „Die Version „{n}“ · {Datum}“ und Satz.
  - Test: E2E; Reihenfolge der Kopfzeilen absteigend, Einleitung sichtbar.

- **AC-5:** [S1] Given eine Neuerung betrifft Mail und SMS / When sie auf der Seite angezeigt wird / Then trägt sie die Etiketten MAIL und SMS (mehrere möglich, Variante B) und in englischer Sprache die englischen Etiketten aus dem Katalog.
  - Test: Seite mit Testeintrag in beiden Sprachen; Etiketten je Kanal sichtbar, kein Etikett für nicht betroffene Kanäle.

- **AC-6:** [S1] Given der Nutzer hat die Sprache Englisch / When er die Seite „Was ist neu“ und das Menü öffnet / Then erscheinen alle neuen Texte auf Englisch, und DE/EN haben exakt dieselben Eintragsnummern.
  - Test: Paritätstest DE/EN grün; E2E mit Sprache Englisch.

- **AC-7:** [S1] Given der Menüfuß zeigte bisher „V0.20 · Wetter-Briefing“ / When der Nutzer das Konto-Menü öffnet / Then steht im Fuß „Die Version „{n}“ · {Datum}“ mit der höchsten Eintragsnummer des Katalogs, nicht mehr der feste Text.
  - Test: E2E; angezeigte Nummer gleicht der höchsten Katalognummer; bestehende Test-Anker sind angepasst.

- **AC-8:** [S1] Given Einträge mit den Nummern 1 bis 5 und der Nutzer hat zuletzt Version 2 gesehen / When die Logik `seit(2, 5)` ausgewertet wird / Then liefert sie die Einträge 5, 4, 3 (neueste zuerst, übersprungene Versionen inklusive) und die Zusammenfassung „3 Neuerungen seit deinem letzten Besuch.“; bei genau einem Eintrag liefert sie dessen Satz.
  - Test: Unit-Test der reinen Logik mit lückenhaftem Merker, mit Merker = aktuell (leer) und mit einem Eintrag.

- **AC-9:** [S1] Given ein Erstbesuch oder ein neues Gerät ohne Merker / When der Nutzer die App öffnet / Then erscheint kein Hinweis und kein „Aktualisiert“, und die Seite „Was ist neu“ bleibt über das Menü erreichbar.
  - Test: E2E mit leerem localStorage; kein Hinweis, Seite per Menü erreichbar.

- **AC-10:** [S1] Given die Nutzerin öffnet die Seite „Was ist neu“ / When sie danach die App neu lädt / Then gilt die aktuelle Version als gesehen und es erscheint kein Hinweis auf bereits gelesene Neuerungen.
  - Test: E2E; Merker vorher auf alte Version, Seite öffnen, Neuladen, kein Hinweis.

- **AC-11:** [S1] Given der Katalog enthält Texte mit Sonderzeichen wie `<` / When die Seite sie anzeigt / Then erscheinen sie als reiner Text, ohne HTML-Auswertung.
  - Test: Seite mit Testeintrag `<b>x</b>`; sichtbar als wörtlicher Text.

- **AC-12:** [S2] Given ein Pull Request ändert nutzersichtbaren Code (`frontend/src/` außer Tests oder Renderer für Mail/Telegram/SMS) / When die CI läuft / Then meldet der Schritt Pflichtprüfung einen fehlenden neuen Katalog-Eintrag bzw. fehlenden Vermerk `Neuigkeit: keine – <Grund>` mit der Anleitung, was einzutragen ist (zunächst als Hinweis, nach einer Woche als harter Fehler).
  - Test: CI-Probelauf mit zwei Beispiel-PRs, einer mit Eintrag oder Vermerk (grün), einer ohne (Hinweis bzw. rot); Basis des PR wird trotz flachem Checkout gefunden.

- **AC-13:** [S2] Given ein Pull Request ändert nur Tests, Doku oder unsichtbare Umbauten / When die CI läuft / Then verlangt die Pflichtprüfung keinen Eintrag und meldet keinen Fehler.
  - Test: CI-Probelauf mit reinem Testcode-PR; Schritt grün ohne Hinweis.

- **AC-14:** [S2] Given zwei parallele Pull Requests tragen dieselbe neue Eintragsnummer ein / When der zweite gemerged werden soll / Then entsteht ein Konflikt, der die Nummernvergabe neu erzwingt (gewollt).
  - Test: Probe mit zwei Zweigen; zweiter Merge meldet Konflikt in der Katalogdatei.

- **AC-15:** [S2] Given die Auslieferung enthält die ersten Einträge / When ein Nutzer die Seite „Was ist neu“ öffnet / Then steht Eintrag 1 zu „Was ist neu“ selbst, dazu höchstens drei weitere jüngste echte Neuerungen, in Alltagssprache und in DE und EN.
  - Test: E2E auf Staging; Eintrag 1 sichtbar, höchstens vier Einträge, keine technischen Begriffe.

- **AC-16:** [S3] Given eine neue Version mit einer Neuerung wartet / When der Update-Hinweis erscheint / Then steht darin der Titel „Die Version „{n}“ ist bereit“ und der Satz der Neuerung, bevor der Nutzer „Aktualisieren“ tippt, ohne dass die Programmdateien der neuen Version geladen wurden (PWA-03-Ausnahme bleibt).
  - Test: E2E mit zwei Versionen; Hinweis zeigt Satz der wartenden Version, Netzprotokoll zeigt kein Vorladen der Programmdateien.

- **AC-17:** [S3] Given der Nutzer hat zwei Versionen übersprungen / When der Hinweis erscheint / Then steht dort „{n} Neuerungen seit deinem letzten Besuch.“ und „Mehr“ klappt die Einzelpunkte auf, „Weniger“ klappt sie zu.
  - Test: E2E; „Mehr“ zeigt die Punkte, „Weniger“ blendet sie aus, Knopf wechselt den Text.

- **AC-18:** [S3] Given die Notizen-Route ist nicht erreichbar oder liefert eine andere Build-Kennung / When die neue Version bereit ist / Then zeigt der Hinweis den Satz „Kleine Verbesserungen und Fehlerbehebungen.“ und „Aktualisieren“ funktioniert trotzdem.
  - Test: E2E mit blockierter Route und mit abweichender Kennung; Standardsatz sichtbar, Update gelingt.

- **AC-19:** [S3] Given eine Auslieferung ohne neuen Katalog-Eintrag / When die Nutzerin die App öffnet / Then erscheint der Hinweis wie heute bei jeder neuen Version mit dem Satz „Kleine Verbesserungen und Fehlerbehebungen.“ (englisch „Small improvements and bug fixes.“).
  - Test: E2E mit Version ohne Eintrag; Hinweis sichtbar mit Standardsatz in Deutsch und Englisch.

- **AC-20:** [S3] Given der Nutzer ist nicht angemeldet / When die Notizen-Route aufgerufen wird / Then antwortet sie ohne Weiterleitung auf die Anmeldung, nur mit den öffentlichen Neuigkeitstexten, ohne Nutzerdaten, und wird nicht im Service-Worker-Speicher abgelegt.
  - Test: HTTP-Test ohne Sitzung (Status 200, kein Redirect), Antwort mit Header gegen Zwischenspeicherung; Positivlisten-Test erweitert; zweiter Nutzer sieht dieselbe Antwort.

- **AC-21:** [S3] Given der Nutzer tippt „Später“ / When er die App später erneut öffnet / Then meldet sich der Hinweis wieder (BED-01), und „Aktualisieren“ lädt weiterhin erst nach dem Tipp.
  - Test: E2E; Später, Neuladen, Hinweis wieder da; bestehende Update-E2E (`update-hinweis`, „Aktualisieren“) bleiben grün.

- **AC-22:** [S4] Given ein Update wurde ohne Hinweis durchgeführt (Kaltstart mit neuer Version, Merker älter) / When die App startet / Then erscheint einmalig die Karte „Aktualisiert auf die Version „{n}“ – das ist neu“ mit „OK“, nach „OK“ und nach erneutem Start nicht mehr.
  - Test: E2E mit Merker alt und neuer Version; Karte einmal sichtbar, nach „OK“ und Neuladen nicht mehr.

- **AC-23:** [S4] Given „Aktualisiert“ und ein Installationsangebot sind beide fällig / When die App öffnet / Then zeigt sie zuerst „Aktualisiert“ und erst nach „OK“ das Installationsangebot, nie beide zugleich.
  - Test: E2E mit beiden Bedingungen; Reihenfolge Neue Version, „Aktualisiert“, Installieren.

- **AC-24:** [S4] Given der Nutzer öffnet das Konto-Menü und es gibt eine neue Version / When er „Nach neuer Version suchen“ tippt / Then prüft die App sofort (auch innerhalb der 60-s-Drossel) und zeigt den Update-Hinweis.
  - Test: E2E mit wartender Version, Tipp direkt nach vorheriger Prüfung; Hinweis erscheint.

- **AC-25:** [S4] Given es gibt keine neue Version / When der Nutzer „Nach neuer Version suchen“ tippt / Then erscheint eine kurze Rückmeldung (Text aus dem Katalog, DE und EN) und kein Update-Hinweis.
  - Test: E2E ohne neue Version; Rückmeldung sichtbar, kein Hinweis.

- **AC-26:** [S4] Given die Zahlen und Texte von S1 bis S4 sind ausgeliefert / When der Nutzer eine echte neue Auslieferung nach Deploy erlebt (nachgelagert) / Then sieht er Hinweis, Liste und Menüfuß mit derselben Versionsnummer und denselben Neuerungen. (nachgelagert)
  - Test: Nach Deploy auf Staging und Produktion eine Auslieferung mit Eintrag beobachten; Nummer im Hinweis, Menüfuß und Liste stimmt überein.

- **AC-27:** [S2] Given eine Woche nach Einführung der Pflichtprüfung / When ein PR ohne Eintrag und ohne Vermerk eingereicht wird / Then schlägt die CI hart fehl (nicht nur Hinweis). (nachgelagert)
  - Test: Nach Ablauf der Wochenfrist (ab 04.01.2027 prüfen) Probe-PR; Schritt rot.

- **AC-28:** [S1, S3, S4] Given ein neuer Text von #4120 nennt die Versionsnummer (Update-Hinweis, „Aktualisiert“, Seite „Was ist neu“, Menüfuß) / When er in Deutsch oder Englisch angezeigt wird / Then steht „die Version“ davor und die Nummer in Anführungszeichen, z. B. „Die Version „12“ ist bereit“ bzw. “The version “12” is ready”, nie die nackte Nummer.
  - Test: Katalogtest über alle Schlüssel mit Platzhalter der Versionsnummer in DE und EN (Muster „die Version „{n}““ bzw. “the version “{n}””, Groß-/Kleinschreibung am Satzanfang frei); E2E prüft den sichtbaren Text je Ort mit echter Nummer.

## Definition of Done

- Je Scheibe: rote Tests vor der Umsetzung, danach alle zugeordneten ACs grün, alle sechs CI-Prüfungen grün.
- Staging-Abnahme je sichtbarer Scheibe aus Nutzersicht (mobil 393 px und Desktop, DE und EN), Nachweis `.claude/e2e_verified/<sha>.json`; Produktion mit Selftest-Exit 0.
- Neue Texte nur über den Katalog, Paritätstest DE/EN grün; bestehende Kennungen `update-hinweis` und Knopf „Aktualisieren“ unverändert.
- Grenze je Scheibe eingehalten (höchstens 5 Dateien, ±250 Zeilen App-Code).
- Doku nachgeführt (Liefer-Workflow mit Pflichtprüfung, `pwa_update_erkennung.md` mit Inhalt und Rangfolge); nachgelagerte ACs (AC-26, AC-27) mit Nachweis.
- Epic #4120 erst geschlossen, wenn #4147–#4151 erledigt sind.

## Known Limitations

- Die Notizen-Route liefert die Texte der wartenden Version nur bei Netz; ohne Netz gilt der Standardsatz.
- Eine Auslieferung ohne Eintrag zeigt den Hinweis weiter bei jeder neuen Version (PO 28.12.2026); die Datenvolumen-Frage ist über die Ausnahme PWA-03 abgedeckt.
- Nur Einträge ab Nummer 1 (diese Funktion); ältere Versionen werden nicht rückwirkend aufgearbeitet.
- Sprache der Notizen folgt `?lang=`; ohne Angabe gilt die Auflösung aus ADR-0104.
- Merker pro Gerät, nicht pro Konto.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue; setzt ADR-0061 (Service-Worker-Bauform), ADR-0104 (Katalog, Zweisprachigkeit) und ADR-0095 (Kanal-Gleichrang) um.
- **Rationale:** Katalogablage statt JSON-Datei (Alternative Kotoba-Line) passt zu ADR-0104 und nutzt den vorhandenen Paritätstest. Notizen-Route statt Einbetten im Service Worker (Alternative), weil der Worker bei jeder Prüfung geladen würde und wüchse. Kippen würde dies nur, falls PWA-03 für Gregor wieder auf Vorladen umgestellt wird; dann könnten die Notizen im Vorrat liegen.

## Changelog

- 2026-12-28: Initial spec created (Epic #4120, Scheiben #4147-#4151)
- 2026-12-28: v1.1 PO-Vorgabe Versions-Nennung („die Version „{n}““, Leitstand, Kommentar an #4120, Vorbild henemm/buha#346): Texte in Implementation Details, AC-4/7/16/22 angepasst, AC-28 neu
- 2026-12-28: S1 umgesetzt (#4148): Eintrag 1 kommt schon mit S1, weil die Versionsnummer ihn braucht; Platzhalter `{version}` für die Versionsnummer, `{n}` nur für Anzahlen (AC-28); Etikett MAIL heißt englisch EMAIL
- 2026-12-28: S3 umgesetzt (#4150): Route `/version-notizen` (Kennung `build` = `version` aus `$app/environment`, Gegenprüfung: gleiche Kennung wie die laufende Fassung → Notizen verworfen, Standardsatz), Logik in `frontend/src/lib/pwa/versionNotizen.ts`; Titelzeile nur bei neuem Eintrag, der bestehende Satz „Neue Version verfügbar. Wird erst auf Antippen geladen.“ bleibt als Zeile im Hinweis (bestehende E2E); Eintrag 4 im Katalog
- 2026-12-29: S4 umgesetzt (#4151): Merker nach „Aktualisieren“ über `sessionStorage` (`gz-update-angetippt`), damit nach dem Neuladen kein „Aktualisiert“ auf einen bereits gezeigten Hinweis folgt; die Suche hebt ein früheres „Später“ auf; Menü schließt bei „neue Version“ (sonst verdeckt es den Hinweis); zusätzlicher Katalogtext für nicht mögliche Prüfung (offline)
