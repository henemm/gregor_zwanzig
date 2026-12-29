---
entity_id: pwa_geraete_fehlermeldung
type: module
created: 2026-12-28
updated: 2026-12-28
supersedes: []
status: draft
version: "1.0"
tags: [pwa, frontend, go-api, diagnose, issue-4135, epic-4125, pwa-25]
workflow: geraete-fehlermeldung
---

# PWA-25: Fehler und Hänger vom Gerät an den eigenen Dienst melden

Issue #4135 · Teil von Epic #4125 (freigegeben; PO-Entscheidung „entscheide nach best practise“, Leitstand 28.12.2026) · Vorbild `kotoba_line:client/src/trace.js#startTrace`, `kotoba_line:server/src/routes/device-log.js`

## Approval

- [x] Approved (Fast Track, PO-Freigabe am Issue)

## Purpose

Bleibt eine App auf dem Gerät eines Nutzers hängen oder wirft Fehler, merkt der Dienst nichts. Ein kleiner „Flugschreiber“ schreibt auf dem Gerät mit, was passiert ist (Fehler, nicht behandelte Fehler, Netz weg/da, App in den Hintergrund/zurück, Anfragen an den Dienst mit Dauer und Ausgang, Anfragen, die länger als 5 s offen sind), und schickt es beim nächsten Durchkommen an den eigenen Dienst. **Ohne Inhalte**: keine Eingaben, keine Seitentexte, keine Abfrageparameter, von Anfragepfaden nur die ersten zwei Segmente.

## Source

- **Go:** `internal/handler/device_log.go` — `DeviceLogHandler(s)`, Route `POST /api/device-log` in `internal/router/router.go` (nur angemeldet, Standard-Auth-Gruppe).
- **Frontend:** `frontend/src/lib/pwa/geraetelog.ts` (reine Funktionen + Recorder), gestartet in `frontend/src/routes/+layout.svelte` nur für angemeldete Nutzer (`data.userId`).

## Behavior

1. Recorder schreibt Zeilen `{s, t, k, d?}` (laufende Nummer, Zeit ms, Art ≤ 32 Zeichen, kleine Daten) in `localStorage` (synchron, hängt nie), höchstens 3000 Zeilen und 7 Tage.
2. Arten: `start`, `online`, `offline`, `shown`, `hidden`, `error`, `rejection`, `req` (Pfad, ms, Ausgang), `stuck` (Anfrage > 5 s offen, mit offenen Anfragen; nochmals bei 30 s und 2 min), `unstuck`.
3. Senden: beim Start und bei `online` (nicht nach der Uhr, nicht beim Sichtbarwerden: das stört die Nachweise zu Update-Erkennung und Offline-Sperre), nur Ungesendetes, in Paketen ≤ 500 über `POST /api/device-log` (`{device, lines}`), Gerätekennung zufällig, einmal erzeugt. Ein vom Dienst abgelehntes Paket (400/413) wird verworfen, sonst später erneut. Das Senden selbst erzeugt keine `req`-Zeilen.
4. Server: nur angemeldet (sonst 401); Nutzer aus dem Auth-Kontext, nie `default`; Ablage `data/users/<user_id>/device_log.jsonl`; Schema streng (Gerät 8–64 Zeichen `[A-Za-z0-9-]`, 1–500 Zeilen, Art `[a-z_]{1,32}`, Daten höchstens 2000 Bytes, Body höchstens 512 KB); doppelte `(device, s)` werden ignoriert; Zeilen älter als 60 Tage und über 20000 Zeilen fallen weg. Konto löschen entfernt die Datei mit dem Nutzerordner.

## Acceptance Criteria

- **AC-1:** Angemeldeter Nutzer sendet gültige Zeilen → 200, Zeilen liegen in seiner Datei.
- **AC-2:** Zwei Nutzer: Zeilen von A erscheinen nie bei B; ohne Anmeldung 401 und nichts geschrieben.
- **AC-3:** Ungültige Pakete (leer, > 500 Zeilen, Gerätekennung mit Pfadzeichen, Art mit Großbuchstaben, Daten > 2000 Bytes, unbekannte Felder) → 400, nichts geschrieben.
- **AC-4:** Wiederholtes Senden desselben Pakets speichert keine Doppelten.
- **AC-5:** Alte Zeilen (> 60 Tage) werden beim Schreiben entfernt; Obergrenze 20000.
- **AC-6:** Frontend: `logPfad` kürzt auf zwei Segmente und entfernt Abfrage und Fragment; `unsent`/`trimmed` pur; ein Fehler und ein hängender Abruf erscheinen als Zeilen und gehen beim Senden an `/api/device-log` (Test mit echtem Recorder, ersetztem `fetch`, ohne Browser).
- **AC-7:** Keine Inhalte: Abfrageparameter und lange Pfade tauchen in keiner Zeile auf.

## Scope

Ein Go-Endpunkt (1 Datei plus Route), ein Frontend-Modul, ein Einhängepunkt im Layout: 4 App-Dateien, unter 250 Zeilen. Keine neue Abhängigkeit, keine neue Berechtigung, keine Schlüssel im Gerätespeicher außer `trace.*` (`localStorage`).

## Test Plan

Go-Tests (`internal/handler/device_log_test.go`, echter Store im Temp-Ordner, zwei Nutzer) für AC-1 bis AC-5; Vitest (`frontend/src/lib/pwa/geraetelog.test.ts`, ohne Browser, ersetztes `fetch`) für AC-6 und AC-7. Alle zuerst rot. Browser-Nachweis nur über die CI; Staging-Abnahme durch den Leitstand (echte Anmeldung, Zeilen in der Nutzerdatei).

## Definition of Done

Go- und Frontend-Tests grün, CI grün, Staging: angemeldeter Aufruf von `/api/device-log` legt Zeilen unter dem eigenen Nutzer ab, anonym 401; Prod ausgeliefert; Issue geschlossen.

## Nicht im Scope

Anzeige im Konto („Diagnose“), Auswertungsskript, Hänger-Erkennung über Seitenelemente (Gregor hat kein einheitliches Ladeelement; Maßstab hier: offene Anfragen).
