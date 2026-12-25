# AC-9 lokal belegt: Reiterwechsel-Flush im Orte-Hub (#3741)

Workflow `wertebereiche-speicherung-entfernen`, Spec `docs/specs/modules/rework_3741_wertebereiche_speicherung_entfernen.md` (AC-9).
Der Staging-Nachweis folgt in /e2e-verify; dieses Artefakt ist der lokale Browser-Beleg.

- **Zeitpunkt:** 2026-12-25, 10:36 bis 10:38 (lokale Zeit)
- **Commit (Worktree-Stand des Laufs):** `898aaa756b1d488011fddf1a4ace1f8ac3bd76e1` (Branch `worktree-fizzy-discovering-parasol`)
- **Werkzeug:** Playwright 1.59.1, Chromium Headless Shell (Projektkonfiguration `frontend/playwright.config.ts`, Desktop 1280x900, helles Farbschema)

## Aufbau (isoliert, lokal)

Isolierter Offline-Stack nach dem Muster `frontend/e2e/ci-stack.sh`, auf freien Ports, mit eigener Datenwurzel im Sitzungs-Scratchpad. Kein Staging, keine Produktion, kein Gerät.

| Teil | Start | Port |
|---|---|---|
| Python-Core | `uv run uvicorn api.main:app` mit `GZ_TEST_FIXTURE_DIR=fixtures/openmeteo` (offline) | 18101 |
| Go-API | `go build ./cmd/server` aus diesem Worktree, Seed-Konto `admin` | 18191 |
| Frontend | `e2e/start-preview.sh` (`npm run build` + `vite preview` aus diesem Worktree), `GZ_API_BASE=http://localhost:18191` | 4173 |

Die Testdaten legt der Fall selbst an (`seedGrenzen`, Wegwerf-Abo `E2E-GZ-…` vom Typ Orte-Vergleich) und räumt sie im `finally` ab. Alle selbst gestarteten Server sind danach beendet; die Verknüpfung `chromium_headless_shell-1217 -> chromium_headless_shell-1260` war nur für den Lauf angelegt und ist wieder entfernt.

## Schritte (Fall `ac9-3741-lokal.spec.ts`, Quelltext: `ac9-3741-lokal.spec.ts.txt`)

1. Orte-Abo anlegen (Vorlage „Wandern“), Hub öffnen, Reiter **Wetter**.
2. Zeile „Böen“: „Grenzen ändern“, Feld *orange* (oben) auf **50**, „Fertig“.
3. Sofort (innerhalb des 700-ms-Entprell-Fensters) auf den Reiter **Zustellung** klicken.
4. Sobald der Reiter Zustellung sichtbar ist: zählen, wie viele Speichervorgänge des Reiters Wetter schon beantwortet sind.
5. Serverstand lesen, Seite neu laden, Reiter Wetter öffnen, Feld *orange* von „Böen“ lesen und abfotografieren.

## Beobachtung

| Zeitpunkt | Beobachtung |
|---|---|
| vorher (Server) | `gust.upper = {}`, also keine eigene Grenze (Vorlage) |
| nach „Fertig“ | 0 Speichervorgänge gesendet (Entprellung läuft noch) |
| Reiter Zustellung sichtbar (135 ms nach „Fertig“) | **1** Speichervorgang bereits beantwortet. Der Guard hat vor dem Wechsel gesendet. |
| nach dem Wechsel (Server) | `gust.upper = {"orange":50,"red":75,"yellow":40}` |
| nach Neuladen (Anzeige) | Feld orange = **50**; die Grenze wurde genau einmal gesendet |

Screenshot nach dem Neuladen (hell): `ac9-lokal-nach-neuladen.png`

Zusätzlich lief der bestehende Fall `hub-wertebereiche-speichert-selbst.spec.ts` WS-3 (vergleich) grün: Grenze ändern, sofort zu „Zustellung“, dort Alarm ändern. Beide Änderungen sind gespeichert, die Grenze genau einmal, die Altfelder sind unverändert.

## Mutationsprobe (Guard ohne Flush)

In `wertebereicheVergleichSpeicherung.ts` wurde `await saveController.flush();` durch `return;` ersetzt, das Frontend neu gebaut und derselbe Fall gefahren. Danach wurde die Datei aus der Sicherungskopie zurückgeschrieben und ist byte-gleich geprüft.

| | Guard aktiv | Guard ohne Flush |
|---|---|---|
| beantwortete Speichervorgänge, wenn Reiter Zustellung sichtbar ist | 1 | **0** |
| Ergebnis des Falls | bestanden | **rot**: „AC-9: die Grenzen-Änderung muss VOR dem Reiterwechsel gespeichert sein (Flush-Guard)“, Expected >= 1, Received 0 |

Ohne den Flush ist die Änderung beim Reiterwechsel noch nicht gespeichert; der Fall erkennt das. Grenze der Probe: sie misst den Zeitpunkt des Speicherns. Ob die Änderung ohne Guard später per Entprell-Takt doch noch ankäme, misst sie nicht, weil der Fall an der ersten Zusicherung abbricht.

## Ergebnis

**AC-9 lokal belegt.** Im Orte-Hub wird eine Wertebereich-Änderung (Ampel-Grenze im Reiter Wetter) beim Reiterwechsel vor der Freigabe des Wechsels gespeichert. Nach dem Neuladen steht der Wert unverändert, und sichtbar ändert sich nichts. Die Mutationsprobe zeigt, dass der Beleg am Guard hängt.

Test-Ausgaben (beide Läufe): `ac9-lokal-browser-output.txt`
