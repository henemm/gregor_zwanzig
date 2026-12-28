# Context: #4128 PWA-07 „Kein Netz“ und „Dienst gestört“ trennen

Teil von Epic #4125 (freigegeben). Analyse + Vorschau (Variante A) im Issue-Kommentar; Vorschau: `docs/artifacts/issue-4128-dienst-gestoert/vorschau.html`.

## Ist-Stand
- `frontend/static/offline.html` (+ `offline.js`): eigenständige Seite, nur DE, „Keine Verbindung“, Dark-Werte konsistent zu `app.css` (Test `src/lib/__tests__/offline_dark_konsistenz.test.ts`).
- `frontend/src/service-worker.ts`: `OFFLINE_SEITE = '/offline.html'`; fetch-Handler Regel 1 (`/api/` vorbei), Regel 2 (Positivliste Trip/Vergleich: `netzSonstSpeicher`, legt nur Status 200 ab), Regel 3 (übrige Navigationen: nur Netz, bei Fehler `offlineUebersicht()`; Antwort mit Status ≥ 500 wird heute durchgereicht), Regel 4 Programmdateien.
- Keine `src/routes/+error.svelte` vorhanden.
- `/api/health` ist ohne Auth erreichbar (`internal/middleware/auth.go:42`); App-seitig `lib/stores/verbindung.svelte.ts` fragt es ab.
- Katalog i18n: `src/lib/i18n/messages/{de,en}`.
- Verwandte Specs: `pwa_installierbar_offline_start.md`, `pwa_offline_ansicht_letzter_stand.md`, ADR-0061.

## Ziel (Variante A)
1. `static/stoerung.html` + `stoerung.js`: eigenständig, DE/EN nach Gerätesprache, hell/dunkel, Health-Abfrage alle 15 s (Zeitgrenze 10 s), Neuladen erst bei echter Dienstantwort.
2. Service Worker: Navigationen mit Status ≥ 500 (Regel 2 und 3) liefern die Störungsseite (Status 503, nicht ablegen); 200/404 unverändert; Störungsseite im Vorab-Speicher.
3. `offline.html` auf „Kein Netz“, DE/EN.
4. `+error.svelte` für Status ≥ 500 über Katalog; andere Fehler unverändert.

## Risiken
- Service Worker trifft alle Seitenaufrufe → Regressionstest für 200/404.
- Regel 2: bei 5xx darf ein vorhandener abgelegter Stand weiter Vorrang haben (offline-Ansicht) – in Analyse klären.
- Dark-Konsistenztest muss auch `stoerung.html` abdecken.
- Browser-Läufe nicht auf dem MacBook (CI/Staging).

## Analysis (Phase 2, Ergänzung)
- Entscheidung Regel 2 (Positivliste Trip/Vergleich): Antwort ≥ 500 → abgelegter Stand hat Vorrang (wie offline), nur ohne Stand Störungsseite. Regel 3: ≥ 500 → Störungsseite (503, nicht ablegen).
- Weiche als reine Funktion (`istDienstStoerung(status)` o. Ä.) in `src/lib/pwa/` auslagern → Unit-Test mit `node --test`, ohne Browser.
- `stoerung.html`/`.js` in `PROGRAMMDATEIEN` aufnehmen (Vorab-Speicher), damit sie auch bei Ausfall verfügbar ist.
- Variante A (empfohlen); B (Zweizeilen-Diagnose) verworfen: mehr Text/Bauteil. Keine ADR gekippt (ADR-0061 bleibt).
- Risiko: mittel (Service Worker trifft alle Navigationen) → Regressionstest 200/404 unverändert.
- Umfang: ~6 Dateien (stoerung.html/js, offline.html, service-worker.ts, Weichen-Modul, +error.svelte, Katalog de/en) plus Tests; Grenze 4–5 App-Dateien knapp → in Spec als Aufteilung prüfen (Seiten statisch vs. SW-Weiche vs. +error).
