---
entity_id: fix_3788_offline_sperre_wettlauf
type: bugfix
created: 2026-12-04
updated: 2026-12-04
status: draft
version: "1.0"
workflow: fix-3788-offline-sperre-wettlauf
tags: [pwa, offline, verbindung, wettlauf, e2e]
---

# Fix #3788: Verspaetete Erfolgsantwort hebt die Offline-Sperre nicht auf

## Approval

- [ ] Approved

## Purpose

Meldet das Geraet „offline", darf eine danach eintreffende Antwort einer noch vor dem Netzverlust abgeschickten Anfrage die Offline-Sperre nicht aufheben. Heute entsperrt der Verbindungs-Store bei jedem `gz-abruf-gelungen` bedingungslos; Sperre und Hinweis verschwinden, obwohl das Geraet offline ist (E2E AC-11 deshalb wechselnd rot).

## Source

- **File:** `frontend/src/lib/stores/verbindung.svelte.ts`
- **Identifier:** `Verbindung.starte()` (Handler fuer `ABRUF_GELUNGEN`)

> **Schicht:** Frontend (`frontend/src/...`). Kein Go-/Python-Anteil. Kein Trip/Vergleich-Pendant (geteilter Verbindungs-Store). Keine Nutzerdaten bewegt, keine Kanaele betroffen.

## Estimated Scope

- **LoC:** ~3 Produktcode, ~90 Tests
- **Files:** 3
- **Effort:** low

## Scope

Nur der Verbindungs-Store wird geändert; kein Backend, keine Gate-Config, `retries: 0` bleibt.

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `frontend/src/lib/stores/verbindung.svelte.ts` | MODIFY | `gz-abruf-gelungen` ignorieren, solange `navigator.onLine === false` |
| `frontend/src/lib/__tests__/verbindungWettlauf.test.ts` | CREATE | Unit-Nachweis (node:test, echter Svelte-Compiler) |
| `frontend/e2e/pwa-offline-sperre-und-mandant.spec.ts` | MODIFY | AC-11 deterministisch machen |

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `frontend/src/lib/api.ts` | module | meldet Abruf-Ausgang per `gz-abruf-gelungen`/`gz-abruf-fehlgeschlagen`; unveraendert |
| `docs/specs/modules/pwa_offline_ansicht_letzter_stand.md` (#2131) | spec | Sperrverhalten offline: gesperrt mit sichtbarem Hinweis, kein Schreibversuch (AC-10/AC-11) |
| `docs/specs/modules/fix_2361_abruf_zeitlimit.md` (#2361) | spec | Probe `GET /api/health` alle 15 s gegen die Sperr-Sackgasse; bleibt intakt |
| `frontend/src/lib/__tests__/verbindungProbe.test.ts` | test pattern | Testaufbau (Loader, window/document-Stand-ins) |

## Implementation Details

Ursache (belegt per Playwright-Spuren, Issue #3788): Eine Anfrage der Trip-Seite (`stages/weather`, `next-briefings`, `placements`) wird vor `setOffline` abgeschickt und antwortet erst danach. `api.ts` meldet `gz-abruf-gelungen`, der Store setzt `offline = false`, die Probe stoppt, die Sperre ist weg.

Variante A (entschieden): Im Handler fuer `ABRUF_GELUNGEN` frueh zurueckkehren, wenn `typeof navigator !== 'undefined' && navigator.onLine === false`. Die Probe laeuft dann weiter (sie wird nicht abgeglichen/gestoppt). Das setzt das Prinzip des Store-Kopfkommentars fort: ein negatives Geraetesignal ist verlaesslich und gilt schon in `api.ts` (Schreibsperre) und in `starte()`. Mit `onLine === true` entsperrt ein gelungener Abruf bzw. die Probe unveraendert (#2361). Verworfen: Variante B (Generationszaehler, ~25 LoC, aendert das Ereignisprotokoll api.ts/Store) — eine Antwort nach einem Abruf-Fehler ohne Geraetemeldung beweist Erreichbarkeit und ist kein Problem. Der Kopfkommentar des Stores wird um diesen Satz ergaenzt. `playwright.config.ts` `retries: 0` bleibt.

Unit-Test `verbindungWettlauf.test.ts`: Aufbau wie `verbindungProbe.test.ts` (Loader `layout-ssr-hooks.mjs`, `window`/`document` als `EventTarget`-Stand-ins, kurzes Probe-Intervall, fetch-Ersatz fuer `/api/health`). Zusaetzlich ein `navigator`-Stand-in mit veraenderbarem `onLine` (per `Object.defineProperty` auf `globalThis`, da `navigator` in neueren Node-Versionen ein Getter ist), vor dem Laden des Moduls gesetzt und im Aufraeumen zurueckgesetzt. Kein `Mock()`/`patch()`; es werden echte Store-Ereignisse ausgeloest und der echte Store beobachtet.

E2E AC-11: Per `page.route` wird die Antwort einer Lade-Anfrage der Trip-Seite (z. B. `**/stages/weather*`) zurueckgehalten (Promise, das der Test selbst aufloest). Ablauf: Seite laden, Ausgangslage bedienbar messen, sicherstellen, dass die Anfrage eingetroffen aber unbeantwortet ist, `context.setOffline(true)`, danach die zurueckgehaltene Antwort freigeben (`route.fulfill`/`continue`), dann Sperre und Hinweis pruefen. Keine `networkidle`-Wartebedingung, die den Fehler verdecken wuerde. Ohne Fix ist der Test deterministisch rot.

## Expected Behavior

- **Input:** `gz-abruf-gelungen` trifft ein, waehrend `navigator.onLine === false`.
- **Output:** `verbindung.offline` bleibt `true`; Probe laeuft weiter; Hinweis bleibt sichtbar.
- **Side effects:** keine; nach `onLine === true` entsperrt der naechste gelungene Abruf bzw. die Probe wie bisher.

## Test Plan

### Automated Tests (TDD RED)

- [ ] `verbindungWettlauf.test.ts`: GIVEN Store offline, `navigator.onLine=false` WHEN `gz-abruf-gelungen` THEN `offline` bleibt `true` (rot vor Fix)
- [ ] `verbindungWettlauf.test.ts`: GIVEN wie oben WHEN Wartezeit mehrerer Intervalle THEN weiterhin `GET /api/health`-Proben
- [ ] `verbindungWettlauf.test.ts`: GIVEN Store offline, `onLine=true` WHEN `gz-abruf-gelungen` THEN `offline=false`
- [ ] `verbindungWettlauf.test.ts`: GIVEN gesperrt bei `onLine=false`, dann `onLine=true` WHEN Probe gelingt THEN entsperrt
- [ ] E2E AC-11 (`pwa-offline-sperre-und-mandant.spec.ts`): zurueckgehaltene Lade-Antwort, nach `setOffline(true)` freigegeben, Sperre bleibt (rot vor Fix)
- [ ] Regression: `verbindungProbe.test.ts` und `verbindungProbeStartOffline.test.ts` bleiben gruen

## Acceptance Criteria

- **AC-1:** Given das Geraet meldet offline (`navigator.onLine` ist false) und die App ist gesperrt / When danach eine verspaetete Erfolgsmeldung eines Abrufs eintrifft / Then bleibt die App gesperrt und die Probe laeuft weiter
  - Test: Unit — Store offline setzen, `onLine=false`, `gz-abruf-gelungen` senden; `offline` bleibt true und `/api/health` wird weiter angefragt

- **AC-2:** Given das Geraet meldet online (`navigator.onLine` ist true) und die App ist gesperrt / When ein Abruf gelingt / Then wird die App entsperrt wie bisher
  - Test: Unit — `onLine=true`, `gz-abruf-gelungen` senden; `offline` ist false, Probe stoppt (#2361 bleibt intakt)

- **AC-3:** Given die App ist bei gemeldetem Offline gesperrt und das Geraet meldet danach wieder online / When die Probe oder der naechste Abruf gelingt / Then wird die App entsperrt
  - Test: Unit — `onLine` von false auf true, fetch-Ersatz antwortet 200; nach dem Probe-Intervall ist `offline` false

- **AC-4:** Given eine live geladene Trip-Seite mit einer noch unbeantworteten Lade-Anfrage / When das Netz wegfaellt und die Antwort erst danach eintrifft / Then bleibt die Seite gesperrt, der Hinweis ist sichtbar und es ging kein Schreibversuch raus
  - Test: E2E AC-11 — Antwort per `page.route` zurueckhalten, `setOffline(true)`, Antwort freigeben; Bedienelement bleibt deaktiviert, Hinweis sichtbar, Schreibmitschnitt leer

## Definition of Done

- [ ] Spec freigegeben (`approved`/`freigabe` oder Auto-Freigabe bei grüner Briefing-Ampel)
- [ ] RED-Nachweis: neuer Unit-Test (AC-1) und deterministisches E2E AC-11 (AC-4) vor dem Fix rot
- [ ] Fix im Verbindungs-Store, Unit-Tests und bestehende Probe-Tests (`verbindungProbe.test.ts`, `verbindungProbeStartOffline.test.ts`) grün
- [ ] Adversary und Mutations-Gegenprobe (Entfernen des Guards wird vom Unit- und E2E-Test gefangen)
- [ ] CI (6 Checks) grün, inkl. PWA-Zweitlauf
- [ ] Staging-Verifikation, Prod-Deploy, Selftest Exit 0

## Known Limitations

- Meldet das Geraet faelschlich offline, obwohl der Server erreichbar ist, bleibt die App gesperrt, bis das Geraet wieder online meldet; entspricht der bestehenden Startlogik in `starte()`.
- Eine verspaetete Antwort nach einem Abruf-Fehler ohne Geraetemeldung entsperrt weiterhin (gilt als Erreichbarkeitsbeweis).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Konsequente Anwendung des bestehenden Prinzips (negatives Geraetesignal verlaesslich, #2131 Abschnitt H) auf eine Luecke; keine neue Entscheidungsflaeche.

## Changelog

- 2026-12-04: Initial spec created (Issue #3788)
