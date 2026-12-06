# Context: fix-3788-offline-sperre-wettlauf

## Request Summary
Issue #3788: E2E AC-11 (`frontend/e2e/pwa-offline-sperre-und-mandant.spec.ts`, PWA-Zweitlauf) wechselnd rot.
Ursache im Issue-Kommentar 2026-12-04 14:04 per Playwright-Spuren belegt: echter Wettlauf im Produkt.
Eine vor `setOffline` abgeschickte Anfrage (Trip-Seite: `stages/weather`, `next-briefings`, `placements`)
antwortet erst danach; `api.ts` meldet `gz-abruf-gelungen`, der Verbindungs-Store setzt bedingungslos
`offline = false` → Sperre und Hinweis verschwinden, obwohl das Gerät offline ist.

## Related Files
- `frontend/src/lib/stores/verbindung.svelte.ts:110-113` — Handler `ABRUF_GELUNGEN` setzt `offline=false` ohne Bedingung (Fehlerort).
- `frontend/src/lib/api.ts:70,198,208` — `meldeAbrufAusgang(true|false)` per DOM-Ereignis.
- `frontend/src/lib/__tests__/verbindungProbe.test.ts`, `verbindungProbeStartOffline.test.ts` — Unit-Muster (node:test, echter Svelte-Compiler, window/document-Stand-ins).
- `frontend/e2e/pwa-offline-sperre-und-mandant.spec.ts:507-545` — AC-11.
- `frontend/playwright.config.ts:27` — `retries: 0` (bleibt; kein Verdecken).

## Existing Patterns
Store-Kopfkommentar: asymmetrisch, fail-closed. Negatives Gerätesignal (`offline`/`navigator.onLine===false`) ist verlässlich,
positives (`online`) nicht; entsperrt wird nur durch gelungenen Abruf. Der Fix setzt genau dieses Prinzip konsequent fort:
solange das Gerät selbst „offline“ meldet, entsperrt auch ein gelungener (verspäteter) Abruf nicht.

## Dependencies / Dependents
- Probe (#2361): `GET /api/health` alle 15 s, nur solange offline; bei `navigator.onLine===false` scheitert sie ohnehin.
- Nach Rückkehr des Netzes (`navigator.onLine===true`) entsperrt der nächste gelungene Abruf bzw. die Probe wie bisher.
- Specs: `docs/specs/modules/pwa_offline_ansicht_letzter_stand.md` (#2131, Abschnitt H), `docs/specs/modules/fix_2361_abruf_zeitlimit.md`.

## Risks
- `navigator` in node:test evtl. undefiniert → Guard `typeof navigator !== 'undefined'`.
- Falsch-negatives `navigator.onLine` (Gerät meldet offline, Server doch erreichbar) bleibt gesperrt bis `online`; entspricht der bestehenden Startlogik (`starte()` sperrt bei `onLine===false` ebenfalls).
- E2E-Nachweis: Wettlauf deterministisch machen (Antwort per `page.route` verzögern), sonst bleibt der Rot-Nachweis zufällig.

## Analysis

**Type:** Bugfix (Wettlauf im Verbindungs-Store; E2E-Flake ist nur das Symptom).

**Root Cause (belegt, Issue-Kommentar 14:04):** `verbindung.svelte.ts:110-113` entsperrt bei jedem
`gz-abruf-gelungen`, auch wenn die Antwort zu einer Anfrage gehört, die vor dem Netzverlust abgeschickt wurde
und erst danach eintrifft. Die Probe stoppt, die Sperre bleibt aufgehoben.

**Affected Files:**
| Datei | Change | Grund |
|---|---|---|
| `frontend/src/lib/stores/verbindung.svelte.ts` | MODIFY | Erfolgsmeldung ignorieren, solange `navigator.onLine === false` |
| `frontend/src/lib/__tests__/verbindungWettlauf.test.ts` | CREATE | Unit-Rot-Nachweis (node:test, Muster `verbindungProbe.test.ts`) |
| `frontend/e2e/pwa-offline-sperre-und-mandant.spec.ts` | MODIFY | AC-11 deterministisch: Antwort einer Lade-Anfrage zurückhalten, bis nach `setOffline` |

**Varianten:**
| Variante | LoC | Deckt verspätete Antwort bei Gerätemeldung offline | Deckt verspätete Antwort nach Abruf-Fehler ohne Gerätemeldung | Risiko |
|---|---|---|---|---|
| A: `navigator.onLine===false` → Erfolg ignorieren | ~3 | ja | nein (dort ist eine Antwort echter Erreichbarkeitsbeweis) | niedrig; deckungsgleich mit `api.ts:100` (AC-10) und `starte()` |
| B: Offline-Generationszähler, Anfrage merkt Generation beim Absenden | ~25, 2 Dateien | ja | ja | mittel; Ereignisprotokoll api.ts↔Store ändert sich |

**Empfehlung:** A. Das negative Gerätesignal gilt bereits an zwei Stellen als verlässlich (Schreibsperre `api.ts:100`,
Start `starte()`); A schließt die einzige Lücke. B löst ein nicht beobachtetes Problem (eine nach einem Abruf-Fehler
eintreffende Antwort beweist ja gerade, dass der Server antwortet) und vergrößert die Fläche.

**Scope/Risk:** 1 Produktdatei, ~3 LoC; Risiko niedrig. Kein Rückweg-Risiko: nach Rückkehr des Netzes
(`navigator.onLine===true`) entsperrt der nächste gelungene Abruf/Probe wie bisher.

**Technical Approach:** Im Handler `ABRUF_GELUNGEN` früh zurückkehren, wenn `typeof navigator !== 'undefined' && navigator.onLine === false`.
`retries: 0` bleibt. E2E-AC-11 hält per `page.route` eine Lade-Antwort der Trip-Seite zurück und gibt sie erst nach
`setOffline(true)` frei (macht den Wettlauf deterministisch, vorher rot).

**Open Questions:** keine (Produktverhalten folgt der freigegebenen Spec #2131 Abschnitt H: offline ⇒ gesperrt mit Hinweis).
