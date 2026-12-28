---
entity_id: pwa_dienst_gestoert
type: module
created: 2026-12-28
updated: 2026-12-28
status: implemented
supersedes: []
version: "1.0"
tags: [pwa, frontend, service-worker, offline, i18n, issue-4128, epic-4125, pwa-07]
workflow: issue-4128-pwa07-dienst-gestoert
---

# PWA-07: „Kein Netz“ und „Dienst gestört“ trennen

Issue #4128 · Teil von Epic #4125 (freigegeben) · Workflow `issue-4128-pwa07-dienst-gestoert`

## Approval

- [ ] Approved

## Purpose

Heute sieht ein Nutzer bei einem Serverausfall die rohe Fehlerseite des Webservers (z. B. „502 Bad Gateway“, Englisch, ohne Hilfe) oder eine leere Standardseite — und ohne Netz die Offline-Seite „Keine Verbindung“. Beides soll sich eindeutig unterscheiden: „Kein Netz“ nennt das Gerät als Ursache, „Dienst gestört“ sagt, dass es nicht am Netz des Nutzers liegt, fragt selbst nach und lädt neu, sobald der Dienst wirklich wieder antwortet (PWA-07 aus `docs/pwa-standard.md`). Es gibt nie eine leere Seite, auch nicht beim Start der installierten App.

## Source

- **File:** `frontend/src/service-worker.ts` (fetch-Regeln 2 und 3), neu `frontend/static/stoerung.html` + `frontend/static/stoerung.js`, `frontend/src/lib/pwa/stoerung.ts`, `frontend/src/routes/+error.svelte`
- **Identifier:** `istDienstStoerung(status)` und `antwortWahl(...)` (reine Weiche), fetch-Handler Regel 2 `netzSonstSpeicher` und Regel 3 (Navigation)
- **Schicht:** Frontend (SvelteKit + statische Seiten). Kein Go-Anteil, kein Python-Anwendungscode. `/api/health` bleibt unverändert (ohne Auth erreichbar, `internal/middleware/auth.go:42`).

> Gewählt ist Variante A der Vorschau (`docs/artifacts/issue-4128-dienst-gestoert/vorschau.html`): zwei klar getrennte Seiten gleicher Gestaltung. Variante B (eine Seite mit Zweizeilen-Diagnose „Dein Gerät / Gregor-Dienst“) ist verworfen: mehr Text und ein zusätzliches Bauteil.

**Querschnitts-Prüfpunkte:** Kein Trip/Ortsvergleich-Pendant (Seiten-Infrastruktur, keine Editor-Komponente). Keine Nutzerdaten bewegt, die Störungsseite wird weder je Nutzer abgelegt noch trägt sie Nutzerdaten (Mandantentrennung unberührt, ADR-0003). Briefing-/Alarm-Inhalt wird nicht geändert, nur der Hinweistext nennt, dass Alarme verzögert sein können.

## Scope

Zwei Lieferungen in diesem Workflow: **Teil 1** Störungsseite und Weiche (AC-1 bis AC-7, AC-10), **Teil 2** „Kein Netz“ und App-interne Fehlerseite (AC-8, AC-9). Nicht im Scope: Zweizeilen-Diagnose, neue Abhängigkeiten, Änderung an `/api/health`.

## Estimated Scope

- **LoC:** ca. 320 App-Code (stoerung.html ~120, stoerung.js ~70, stoerung.ts ~35, service-worker.ts ~+25, offline.html/offline.js ~+35, +error.svelte ~35, Katalog de/en ~+10), dazu ~200 Testcode (zählt nicht gegen das Limit).
- **Files:** 9 App-Dateien (3 neu im Kern: stoerung.html, stoerung.js, stoerung.ts; 1 neu: +error.svelte; 5 geändert: service-worker.ts, offline.html, offline.js, messages/de/fehler.json, messages/en/fehler.json) plus Tests.
- **Effort:** medium bis high (Risiko mittel: der Service Worker trifft jeden Seitenaufruf).

> **Grenzüberschreitung (ehrliche Schätzung):** Die Grenze „höchstens 4–5 App-Dateien, ±250 Zeilen“ wird mit 9 Dateien und ca. 320 Zeilen überschritten. **Vorschlag zur Aufteilung in zwei Lieferungen (Entscheidung Tech Lead 2026-12-28: so umgesetzt, zwei Lieferungen nacheinander in diesem Workflow):**
> - **Teil 1 — Störungsseite und Weiche:** `stoerung.html`, `stoerung.js`, `lib/pwa/stoerung.ts`, `service-worker.ts` (4 Dateien, ca. 250 Zeilen). Liefert den sichtbaren Kern: Serverfehler zeigen die Störungsseite.
> - **Teil 2 — „Kein Netz“ und App-interne Fehlerseite:** `offline.html`, `offline.js`, `+error.svelte`, `messages/de|en/fehler.json` (5 Dateien, ca. 100 Zeilen).
> Die ACs sind so geschnitten, dass AC-1 bis AC-7 und AC-10 zu Teil 1, AC-8, AC-9 zu Teil 2 gehören.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `frontend/src/service-worker.ts` (#2128, #2131) | Modul | Fetch-Regeln 1–5; wird in Regel 2 und 3 erweitert, `PROGRAMMDATEIEN` nimmt `stoerung.html` über `files` automatisch auf |
| `frontend/static/offline.html`, `offline.js` (#2128, #2961) | Statische Seite | Vorbild für Gestaltung, Dark-Kopf-Skript (`gz-dark`), eigenständigen Aufbau ohne `app.css`; wird auf „Kein Netz“ und DE/EN umgestellt |
| `frontend/src/lib/pwa/standDokument.ts` (#2652) | Modul | `offlineListe` liest die Sprache aus `<html lang>` der Offline-Seite; muss mit der zweisprachigen Seite weiter funktionieren |
| `frontend/src/lib/__tests__/offline_dark_konsistenz.test.ts` (#2400) | Test | Prüft Dark-Werte gegen `app.css`; wird um `stoerung.html` erweitert |
| `frontend/src/lib/i18n/messages/{de,en}/fehler.json` | Katalog | Texte der App-internen Fehlerseite (ADR-0104, neue Nutzertexte nur über den Katalog) |
| `GET /api/health` | Endpunkt (unverändert) | Gesundheitsprüfung der Störungsseite; ohne Auth erreichbar |
| ADR-0061 | Entscheidung | Service-Worker-Konzept (handgeführt, keine Workbox, Positivliste); bleibt unverändert gültig |
| `docs/pwa-standard.md` PWA-07 | Standard | Vorbild `netz.js` (trennt Fehler ohne `status` von Status ab 500) und `unified-inbox-app:…#pruefen` |

## Implementation Details

### A. Reine Weiche `frontend/src/lib/pwa/stoerung.ts`

Datei ohne Browser-Abhängigkeit, einzeln mit `node --test` prüfbar (Vorbild `ansicht.ts`/`ansicht.test.ts`):

- `istDienstStoerung(status: number): boolean` — `true` genau für Status ≥ 500 (ganzzahlig, 500–599; alles andere, auch 200, 3xx, 404, `NaN`, `0`, `undefined`, ist `false`).
- `antwortWahl({ status, hatAbgelegt }): 'durchreichen' | 'abgelegt' | 'stoerung'` — Entscheidung für die Positivliste (Regel 2): Status < 500 → `durchreichen`; Status ≥ 500 und abgelegter Stand vorhanden → `abgelegt`; Status ≥ 500 ohne Stand → `stoerung`. Für Regel 3 genügt `istDienstStoerung`.

### B. Service Worker (`service-worker.ts`)

- Konstante `STOERUNG_SEITE = '/stoerung.html'`; die Datei liegt in `static/` und kommt über `files` in `PROGRAMMDATEIEN` und damit beim Erstinstallieren in den Vorab-Speicher (kein neuer Ladeweg).
- **Regel 3** (übrige Navigationen): Liefert `fetch` eine Antwort mit Status ≥ 500, wird stattdessen die Störungsseite aus dem Speicher geliefert, mit Status **503** und `cache-control: no-store`. Die Antwort wird **nie abgelegt**. `nachMandantRaeumen` läuft wie bisher nur für Antworten < 500.
- **Regel 2** (Positivliste Trip/Vergleich): Bei Status ≥ 500 wird **nicht** abgelegt (die bestehende Bedingung `status === 200` bleibt). Ist ein abgelegter Stand vorhanden, hat er **Vorrang** (gleiche Behandlung wie ohne Netz, inklusive Stand-Meldung `meldeStand`); sonst Störungsseite wie oben. Für Nicht-Navigationen der Positivliste (`__data.json`) ändert sich nichts.
- **Unverändert:** Regel 1 (`/api/` vorbei), Regel 4, Regel 5, Antworten 200 und 404 jeder Navigation, `skipWaiting` nur im `message`-Zweig.
- Fehlt die Störungsseite im Speicher (Speicher vom Betriebssystem geleert), wird die ursprüngliche Antwort durchgereicht statt eine leere Seite zu erzeugen.

### C. Störungsseite `static/stoerung.html` + `stoerung.js`

Eigenständig wie `offline.html`: Inline-CSS, System-Schriften, kein `app.css`, keine Fremdanfragen (PWA-13). Dasselbe Dark-Kopf-Skript (`gz-dark`) und dieselben Dark-Werte wie `app.css`; hell/dunkel konsistent. Skript liegt in `stoerung.js` (kein Inline-Handler, strenge CSP).

- Sprache nach Gerätesprache (`navigator.language` beginnt mit `de` → Deutsch, sonst Englisch); `<html lang>` und `<title>` werden entsprechend gesetzt. Ohne Skript bleibt Deutsch sichtbar.
- Health-Abfrage: `fetch('/api/health', { cache: 'no-store' })` sofort beim Laden und danach alle **15 s**, mit **10 s Zeitgrenze** (`AbortController`). „Jetzt erneut versuchen“ löst sofort eine Abfrage aus.
- **Neuladen** (`location.reload()`) **nur**, wenn der Dienst mit einer echten 2xx-Antwort antwortet. Das Browser-Ereignis `online` allein löst kein Neuladen aus. Zeitüberschreitung, Netzfehler und Status ≥ 500 zählen als „noch gestört“.
- Statuszeile: „Letzter Versuch HH:MM · nächster in N s“ (DE) bzw. „Last try HH:MM · next in N s“ (EN).

### D. „Kein Netz“ (`offline.html`, `offline.js`)

Überschrift und Text nennen das Gerät als Ursache; DE/EN nach Gerätesprache, Umschalten im Skript `offline.js` (bestehendes Neuladen bleibt). `<html lang="de">` bleibt der Ausgangswert; die Offline-Liste der vorgehaltenen Ansichten behält ihr Verhalten (`offlineListe` liest `<html lang>`), das Skript setzt `lang` bei englischem Gerät für den sichtbaren Teil mit.

### E. `src/routes/+error.svelte`

Zeigt für `page.status >= 500` denselben Text wie die Störungsseite über den Katalog (Schlüssel in `messages/de|en/fehler.json`, Sprache aus dem Nutzer, ADR-0104). Für alle anderen Status (z. B. 404, 403) bleibt das bisherige Standardverhalten erhalten: kein eigener Inhalt, es wird derselbe Text wie vor der Änderung gezeigt (kein Drive-by-Umbau).

### F. Sichtbare Texte (wörtlich)

**„Kein Netz“ (offline.html)**

| | Deutsch | Englisch |
|---|---|---|
| Überschrift | Kein Netz | No connection |
| Text | Dein Gerät hat gerade keine Verbindung. Die App liegt auf dem Gerät; Inhalte kommen, sobald wieder Empfang da ist. | Your device has no connection right now. The app is stored on your device; content returns as soon as you have signal again. |
| Hinweis | Alarme sind ohne Netz nicht abrufbar. Was hier fehlt, heißt nicht „keine Warnung“ — es heißt „nicht abgefragt“. | Alerts cannot be fetched without a connection. Missing here does not mean “no warning” — it means “not checked”. |
| Knopf | Erneut versuchen | Try again |

**„Dienst gestört“ (stoerung.html, `+error.svelte` ohne Knopf-Zeile und Statuszeile)**

| | Deutsch | Englisch |
|---|---|---|
| Überschrift | Dienst gestört | Service unavailable |
| Text | Dein Netz ist in Ordnung, aber Gregor Zwanzig antwortet gerade nicht. Das liegt nicht an dir. Wir fragen automatisch weiter und laden die Seite, sobald der Dienst wieder da ist. | Your connection is fine, but Gregor Zwanzig is not responding right now. It is not your fault. We keep checking and reload as soon as the service is back. |
| Hinweis (rot) | Alarme und Briefings können gerade verzögert sein. Was hier fehlt, heißt nicht „keine Warnung“. | Alerts and briefings may be delayed. Missing here does not mean “no warning”. |
| Knopf | Jetzt erneut versuchen | Try again now |
| Status | Letzter Versuch 14:32 · nächster in 10 s | Last try 14:32 · next in 10 s |

(Uhrzeit und Sekunden sind Beispielwerte der Vorschau; angezeigt werden die echten Werte.)

## Expected Behavior

- **Input:** Seitenaufruf (Navigation), dessen Antwort vom Server Status ≥ 500 trägt; oder Seitenaufruf ohne Netz.
- **Output:** Bei Status ≥ 500 die Störungsseite mit Status 503 (nicht abgelegt); ohne Netz die Offline-Übersicht „Kein Netz“; bei Status 200/404 die Antwort wie bisher. Die Störungsseite lädt selbst neu, sobald `/api/health` mit 2xx antwortet.
- **Side effects:** `stoerung.html`/`stoerung.js` kommen zusätzlich in den Vorab-Speicher (wenige KB). Keine neuen Berechtigungen, keine neuen Abhängigkeiten, keine geänderten Speicherschlüssel.

## Test Plan

### Automated Tests (TDD RED)

- [ ] Unit (`node --test`, `frontend/src/lib/pwa/stoerung.test.ts`): GIVEN Status 500, 502, 503, 599 WHEN `istDienstStoerung` THEN `true`; GIVEN 200, 204, 301, 404, 499, `NaN` THEN `false`.
- [ ] Unit: GIVEN Status 503 und `hatAbgelegt` WHEN `antwortWahl` THEN `abgelegt`; ohne Stand THEN `stoerung`; GIVEN Status 200/404 THEN `durchreichen`.
- [ ] Unit/Konsistenz (`offline_dark_konsistenz.test.ts` erweitert): GIVEN `stoerung.html` WHEN Dark-Regel gelesen THEN dieselben Werte wie `app.css` (paper, card, ink, ink-muted, border) und unveränderte helle Werte.
- [ ] Unit: GIVEN die Texte DE/EN für „Kein Netz“, „Dienst gestört“ und `+error.svelte` WHEN Katalog-Paritätstest THEN jeder Schlüssel existiert in `de` und `en` (`paritaet_de_en.test.ts`), kein neuer Hardcode-Treffer (`keine_hartkodierten_nutzertexte.test.ts`).
- [ ] Browser (Playwright, läuft in CI/Staging, **nie auf dem MacBook**): GIVEN Service Worker aktiv und Server liefert 502 für eine Seite WHEN der Nutzer die Seite öffnet THEN erscheint „Dienst gestört“ (Status 503) statt der Webserver-Fehlerseite; und GIVEN der Server antwortet wieder WHEN die Seite per Health-Abfrage wieder 2xx bekommt THEN lädt sie von selbst neu.
- [ ] Browser: GIVEN `online`-Ereignis bei weiter gestörtem Dienst WHEN es auslöst THEN bleibt die Störungsseite stehen.
- [ ] Browser-Regression: GIVEN Service Worker aktiv WHEN eine Seite mit 200 und eine nicht vorhandene Seite mit 404 geöffnet werden THEN kommen beide unverändert an (kein Störungsbild).
- [ ] Browser: GIVEN ein vorher abgelegter Trip-Stand und Server-Status 502 für `/trips/<id>` WHEN der Nutzer ihn öffnet THEN erscheint der abgelegte Stand mit Stand-Zeile; ohne abgelegten Stand erscheint die Störungsseite.
- [ ] Browser: GIVEN Gerät ohne Netz WHEN Seite geöffnet THEN „Kein Netz“ (nicht „Dienst gestört“), auf englischem Gerät auf Englisch.
- [ ] Browser: GIVEN Gerätesprache Englisch und Dark-Wahl `gz-dark=1` WHEN Störungsseite geladen THEN englischer Text und dunkle Darstellung.

## Acceptance Criteria

- **AC-1:** Given der Service Worker ist aktiv und der Server beantwortet einen Seitenaufruf mit Status 502 / When der Nutzer die Seite öffnet / Then sieht er die Seite „Dienst gestört“ in seiner Gerätesprache statt der rohen Webserver-Fehlerseite.
  - Test: Playwright auf Staging/CI: Antwort 502 für eine Seite simulieren, erwartet Überschrift „Dienst gestört“ bzw. „Service unavailable“.

- **AC-2:** Given die Störungsseite ist sichtbar und der Dienst antwortet weiter nicht / When 15 Sekunden vergehen oder der Nutzer „Jetzt erneut versuchen“ antippt / Then fragt die Seite `/api/health` mit höchstens 10 Sekunden Wartezeit ab und zeigt die Uhrzeit des letzten Versuchs samt Zeit bis zum nächsten.
  - Test: Playwright mit abgefangener Health-Route (Zähler der Anfragen, Statuszeile sichtbar).

- **AC-3:** Given die Störungsseite ist sichtbar / When `/api/health` zum ersten Mal mit einer echten 2xx-Antwort antwortet / Then lädt die Seite von selbst neu und zeigt die normale App.
  - Test: Playwright: erst 503, dann 200 auf Health; erwartet Neuladen und App-Inhalt.

- **AC-4:** Given die Störungsseite ist sichtbar und der Dienst ist weiter gestört / When das Gerät das Ereignis „wieder online“ meldet / Then bleibt die Störungsseite stehen und lädt nicht neu.
  - Test: Playwright: `online`-Ereignis auslösen bei Health-Status 503, Seite bleibt, keine Navigation.

- **AC-5:** Given Seitenaufrufe, die keine Positivlisten-Ansicht sind / When der Server mit 200 oder 404 antwortet oder die Anfrage keine Seitennavigation ist / Then erscheint die Antwort wie bisher, ohne Störungsseite.
  - Test: Playwright-Regression (200-Seite, 404-Seite, `/api/`-Aufruf, Programmdatei); Unit der Weiche für 200/404.

- **AC-6:** Given der Nutzer hat eine Trip- oder Vergleichs-Ansicht zuvor geladen und der Server antwortet für sie jetzt mit 5xx / When er sie öffnet / Then sieht er den abgelegten Stand mit Stand-Kennzeichnung; gibt es keinen abgelegten Stand, sieht er die Störungsseite.
  - Test: Unit der Weiche (`abgelegt` vs. `stoerung`) und Playwright mit erst 200, dann 502 für dieselbe Ansicht.

- **AC-7:** Given der Server antwortete mit 5xx / When der Service Worker die Störungsseite liefert / Then trägt sie Status 503 und wird weder im Inhalts- noch im Programmspeicher neu abgelegt; die Störungsseite selbst liegt dank Vorab-Speicher auch bei Ausfall bereit.
  - Test: Playwright: nach 502-Lauf sind Speicherinhalte unverändert; Störungsseite ist aus dem Programmspeicher erreichbar.

- **AC-8:** Given das Gerät hat keine Verbindung / When der Nutzer die App oder eine Seite öffnet / Then sieht er „Kein Netz“ (bzw. „No connection“) mit dem Hinweis, dass das Gerät keine Verbindung hat, und nie die Seite „Dienst gestört“.
  - Test: Playwright mit abgeschaltetem Netz (`context.setOffline(true)`), deutsches und englisches Gerät.

- **AC-9:** Given die App-interne Fehlerseite wird gerendert / When der Status ≥ 500 ist / Then zeigt sie denselben Text wie die Störungsseite in der Nutzersprache aus dem Katalog; bei anderen Status (z. B. 404) bleibt die bisherige Fehleranzeige unverändert.
  - Test: Playwright mit Seitenfehler 500 und 404; Katalog-Paritätstest DE/EN.

- **AC-10:** Given der Nutzer hat im Gerät die dunkle Darstellung gewählt / When die Störungsseite erscheint / Then ist sie dunkel mit denselben Farbwerten wie die App und gut lesbar (hoher Kontrast).
  - Test: Unit-Konsistenztest der Dark-Werte von `stoerung.html` gegen `app.css`; Playwright mit `gz-dark=1`.

## Definition of Done

- Alle ACs erfüllt, je Teil Unit-Tests und Browser-Test in CI grün (rot vor grün).
- Dark-Konsistenztest deckt `stoerung.html` ab; 200/404-Regression des Service Workers belegt.
- Auf Staging abgenommen; Beleg (Bild) im Issue; Issue geschlossen erst nach Teil 2.

## Known Limitations

- Bei einem Ausfall des Webservers, der überhaupt keine Antwort liefert (Verbindungsabbruch statt 5xx), greift weiter die bestehende „Kein Netz“-Behandlung des Service Workers; die Unterscheidung beruht auf dem Status der Antwort (Vorbild `netz.js`, PWA-06). Eine Diagnose über zwei Zeilen („Gerät / Dienst“, Variante B) gibt es bewusst nicht.
- Die Liste vorgehaltener Ansichten auf „Kein Netz“ nutzt weiter `<html lang>` für das Datumsformat; sie bleibt Deutsch, solange der Ausgangswert `de` ist, auch wenn die Texte oben dank `offline.js` englisch erscheinen (Datumsformat der Liste, nicht Sprache der Hauptaussage).
- Browser-Läufe nicht auf dem MacBook (henemm-infra#1019); Nachweise über CI/Staging.
- Nicht-Ziele: keine Zweizeilen-Diagnose, keine neuen Abhängigkeiten, keine Änderung an `/api/health`, keine Änderung an Regel 1/4/5 des Service Workers, kein Ablegen von Störungsantworten.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine (ADR-0061 bleibt unverändert gültig)
- **Rationale:** Erweiterung der bestehenden Fetch-Regeln um eine Statusweiche innerhalb des Rahmens von ADR-0061 (handgeführter Service Worker, Positivliste). Keine Entscheidung wird gekippt: Alarm-Routen bleiben ungespeichert, Update erst auf Antippen unverändert.

## Changelog

- 2026-12-28: Initial spec created (Issue #4128, Variante A, Aufteilungsvorschlag in zwei Lieferungen)
