# Adversary Dialog — ausnahmeliste-frontend-null
Spec: docs/specs/modules/ausnahmeliste_frontend_null_scheibe_a.md
Datum: 2026-12-27 17:03

## Checkliste
- [x] **Input:** Frontend-Stand von #4020 mit Ausnahmeliste 71. — Beleg: Alle 8 Punkte geprüft
- [x] **Output:** Fünf Dateien ohne die toten Symbole; Scanner meldet in den vier Dateien `weatherUtils.ts`, `cockpitHelpers.ts`, `types.ts`, `account/+page.server.ts` 0 Funde und in `metricsEditor.ts` 7 (nur noch die lebenden Symbole); Ausnahmeliste und Höchststand 57. — Beleg: Einträge nur geschrumpft
- [x] **Side effects:** Für Nutzer keine Änderung. Einzige Verhaltensänderung: Antwortet `/api/templates` nicht, zeigt die Konto-Seite statt sieben fest eingebauter Vorlagen die leere Liste mit Hinweistext (ADR-0127: kein zweiter Datenbestand im Frontend). Keine neuen Abhängigkeiten, keine Info.plist/Speicher-Schlüssel. — Beleg: Mutation 1: Fallback auf
- [x] **AC-1:** Given die Löschung ist umgesetzt / When `scanne_frontend` über `frontend/src` läuft / Then meldet er für `weatherUtils.ts`, `cockpitHelpers.ts`, `types.ts` und `account/+page.server.ts` 0 Funde und für `metricsEditor.ts` genau die 7 Funde der lebenden Symbole (`CATEGORY_ORDER`, sechs Regeln aus `DERIVED_METRIC_RULES`). — Beleg: Alle 8 Punkte geprüft. Scanner-Zahlen belegt
- [x] **AC-2:** Given Ausnahmeliste und Test-Konstante sind gesenkt / When `test_ein_katalog_eine_verarbeitung_ratsche.py` läuft / Then ist er grün, `hoechststand` in `ein_katalog_ausnahmen.json` und `HOECHSTSTAND` im Test sind gleich der Summe der Einträge (erwartet 57, vorher 71) und keine Datei hat mehr Einträge als auf `origin/main`. — Beleg: hoechststand 57 = Summe, HOECHSTSTAND 57
- [x] **AC-3:** Given die toten Symbole sind gelöscht / When die Frontend-Tests (`node --test` der betroffenen Dateien, danach die volle Frontend-Testsuite) und `svelte-check` laufen / Then sind alle grün, und kein Test oder Produktcode importiert eines der gelöschten Symbole (`wmoToWIconKind`, `weatherSummary`, `ForecastDataPoint`, `ForecastMeta`, `ForecastResponse`, `FALLBACK_TEMPLATES`, `INDICATOR_MAP`, `indicatorCapable`, `buildPresetSummary`, `CATEGORY_LABELS`, `METRIC_PRIORITY`, `autoAssign`, `computeInitialBuckets`). — Beleg: Importprüfung: grep der 13 gelöschten Symbole
- [x] **AC-4:** Given der Nutzer ruft die Konto-Seite auf / When `/api/templates` eine Liste von Vorlagen liefert / Then zeigt die Seite genau diese Vorlagen aus der API; When `/api/templates` einen Fehler liefert oder nicht antwortet / Then ist die Vorlagenliste leer und die Seite zeigt den Hinweis „Keine Vorlagen vorhanden" (Katalogtext `konto.templates.keine`) statt eingebauter Vorlagen. — Beleg: Test deckt API ok / 500 / Netzfehler
- [x] **AC-5:** Given Scheibe A ist ausgeliefert / When Trip-Hub (Wetter-Zusammenfassung, Metrik-Namen), Wetter-Reiter (Ampel mit Kind-Metriken), Layout-Reiter (Telegram-Spaltenbudget 7) und Startseite im Browser benutzt werden / Then verhalten sie sich unverändert zu vorher. — Beleg: AC-5 Browser/Staging-Teil bleibt für E2E-Phase

## Dialog

### Runde 1
Runde 1: Alle 8 Punkte geprüft. Scanner-Zahlen belegt (siehe Herkunft). Ratsche: hoechststand 57 = Summe, HOECHSTSTAND 57; Einträge nur geschrumpft. Konto-Seite: Code Code reference frontend/src/routes/account/+page.server.ts:38 nutzt `Array.isArray(apiTemplates) ? apiTemplates : []`; Test deckt API ok / 500 / Netzfehler. Importprüfung: grep der 13 gelöschten Symbole in frontend/src und e2e liefert nur Kommentare und den Namen eines gelöschten Pfads (trip_pfad_altfeld_loeschnachweis_3297.test.ts:252). Mutation 1: Fallback auf [{id:"x"}] zurückgebaut: Konto-Test 2 rot, 1 grün (gefangen); zurückgestellt, git diff leer. Mutation 2: metricsEditor-Eintrag 7 auf 8: Ratsche rot (gefangen); per Kopie zurückgestellt, cmp gleich. Code reference tests/unit/ein_katalog_ausnahmen.json:17, frontend/src/lib/components/trip-detail/metricsEditor.ts:14, frontend/src/lib/types.ts, frontend/src/lib/utils/weatherUtils.ts:1, frontend/src/routes/_home/cockpitHelpers.ts:8.

### Runde 2
Runde 2: Nachbohren. (a) FRONTEND_SCHWELLE in OHNE_BESTAND (test_ein_katalog_eine_verarbeitung_ratsche.py:50): sachlich korrekt, Scan zeigt keinen FRONTEND_SCHWELLE-Fund mehr; Zeile 88 würde bei neuem Bestand rot (Pflicht "streichen"), die Belegtests (Z.195, 203) existieren. Aber Preis: eine neu eingeschleppte FRONTEND_SCHWELLE würde nun hart fehlschlagen statt Liste zu füllen - gewollt (Null-Ziel). Bewertung: richtig, kein Finding. (b) metricsEditor.ts: reine Löschung (nur '-' Zeilen bei Exporten), CATEGORY_ORDER (Z.14) und DERIVED_METRIC_RULES (Z.187) bleiben. (c) Randfall: API liefert Nicht-Array (z. B. Objekt) -> [] (isArray). (d) AC-5 Browser/Staging-Teil bleibt für E2E-Phase; unit-seitig volle Suite grün. (e) Spec nennt 5 Dateien; Diff berührt 5 App-Dateien, Zeilen -200 metricsEditor, aber A1/A2 getrennte Commits, Grenze je Teilschritt eingehalten.

### Runde 3
Bestätigungen (je gelistete Datei):
Code reference: frontend/src/lib/components/trip-detail/metricsEditor.ts:14
Code reference: frontend/src/lib/types.ts:1
Code reference: frontend/src/lib/utils/weatherUtils.ts:1
Code reference: frontend/src/routes/_home/cockpitHelpers.ts:8
Code reference: frontend/src/routes/account/+page.server.ts:38

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Reine Löschung toter Symbole (Diff gegen origin/main, 18 Dateien). Eigene Läufe: Ratsche-Test (exit 0), scanne_frontend (21 Funde gesamt, 0 in weatherUtils/cockpitHelpers/types/account, 7 in metricsEditor), neuer Konto-Test 3/3, volle Frontend-Suite 12058 Tests, 0 fail, svelte-check 27 Fehler nur in nicht berührten Dateien (Compare-/Trip-new-Tests, dialog-content, _design), keine zu gelöschten Symbolen.

## Verdict
**VERIFIED**

Alle 8 Punkte belegt; Tests grün (Ratsche, Konto-Test 3/3, Frontend 12058/0 fail); beide Mutationen gefangen und rückgestellt. Offen nur: Browser/Staging für AC-5 in der E2E-Phase; svelte-check hat 27 bereits bestehende Fehler in nicht berührten Dateien.

## Geprüfte Dateien

- sha256:11fd8c797f4d000afd027a8d361a8f2932c5218d07e75232475d58b4ac9b0e8b  frontend/src/lib/components/trip-detail/metricsEditor.ts
- sha256:7967698667f6cf08f9c9284f456621bb0870368dc2b34224992a2e7ad28b5ec2  frontend/src/lib/types.ts
- sha256:3291fadda2bbd6e18b6ef259716ad44200981926fcfb26d92ec00f66f469f2ad  frontend/src/lib/utils/weatherUtils.ts
- sha256:7c062200f2d6cc17c0fa05a097d270b2e7794e839def2b7749b96823251af026  frontend/src/routes/_home/cockpitHelpers.ts
- sha256:0eef477abeb4f996772d2905ed2791032de8ea5da63dc2959cfafaa264f78460  frontend/src/routes/account/+page.server.ts

## Prüfbasis

- base: 8a0a37bc933f5f29497cdb7d709f99d5ccd29f5f
- blob:fac916913855dbd75599c0c144d4335cbfd51149  frontend/src/lib/components/trip-detail/metricsEditor.ts
- blob:e56b07136c742472008cff9b24e754f65d26e7ce  frontend/src/lib/types.ts
- blob:0b4aa830299bede6fb70ab9843877b1bc476571e  frontend/src/lib/utils/weatherUtils.ts
- blob:94ed1ccf7a3457f0bbe0c5ba06e70160bd3751ac  frontend/src/routes/_home/cockpitHelpers.ts
- blob:4fbb1206502b6188f43d2c9d352877733f0c61cc  frontend/src/routes/account/+page.server.ts
- fp:c60fec6809e9dac389c69d2a42f874402974b0c955a678cd7da17cf2d4e4ece5  frontend/src/lib/components/trip-detail/metricsEditor.ts
- fp:2f98b985bbcde648675f82e27dd8158122fbfc692fbf2160d9e249e5b012f971  frontend/src/lib/types.ts
- fp:a95d55246a4cdf1648aa145d73aea6c722124f8760f89b1d9f9bf4b1cb2f3e83  frontend/src/lib/utils/weatherUtils.ts
- fp:64025f63999821d37cd973ab5a30f356a750a3a50354692dddb57c8928947fdd  frontend/src/routes/_home/cockpitHelpers.ts
- fp:95ea6979fabedfaa336f9dfb2ac86a80c49c14a9d5255efeaa5c4bb7bd0c279a  frontend/src/routes/account/+page.server.ts
