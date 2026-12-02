---
entity_id: fix_2935_amtliche_warnungen_neuanlage
type: fast
created: 2026-12-02
status: draft
---

# Mini-Spec: Neuer Trip – Schalter „Amtliche Warnungen“ und Briefing stimmen überein (Staging-Nachweis)

**Issue #2935** (Sammelauftrag #3648). Gemeldet: Bei der Neuanlage stand
`official_warnings.enabled=false`, `official_alerts_enabled` blieb leer; der Reiter
Wetter zeigte „aus“, das Briefing holte die Warnungen trotzdem.

**Stand main (5b5ed296f), am Code geprüft:** behoben durch #3047 Runde 7
(PO-Entscheidung 2026-11-16 „beides an“):

- Neuanlage Trip und Orts-Briefing schreiben beide Felder gleich
  (`internal/handler/trip.go` `amtlicheWarnungenNeuanlage`, Aufruf Z. 250;
  `internal/handler/compare_preset.go` Z. 256).
- Editor (`frontend/.../wetter-tab/amtlicheWarnungen.ts`) und Briefing/Alarm
  (`src/services/amtliche_warnungen_schalter.py`, genutzt in
  `trip_report_scheduler.py`, `trip_alert.py`) lesen dieselbe Regel
  „Briefing ODER Alarm an“. Damit sind auch Bestands-Trips im alten Mischzustand
  in Anzeige und Versand gleich („an“); eine Migration ist nicht nötig.
- Zwei-Nutzer-Go-Tests (`neuanlage_amtliche_warnungen_test.go`) grün.

**Was ändert sich:** kein Produktcode. Neu ist ein Staging-Test, der die Neuanlage
von außen nachstellt, damit #2935 mit Beleg geschlossen werden kann und der Fall
dauerhaft geprüft bleibt.

## Umfang

- Neue Datei `frontend/e2e/amtliche-warnungen-neuanlage-2935.staging.spec.ts`.
- Eigenes Projekt `2935` in `frontend/playwright.staging-gemeinsam.config.ts`
  (gemeinsamer Login, seriell). Lauf:
  `ssh henemm-pruefen spec-run playwright.staging-gemeinsam.config.ts e2e/amtliche-warnungen-neuanlage-2935.staging.spec.ts`.
- Der Test legt seine Objekte über die normale API des Prüfkontos an, wie die
  Oberfläche es tut (ohne Angaben zu amtlichen Warnungen), und räumt sie im
  `finally` wieder ab. Für das Orts-Briefing legt er vorher einen Test-Ort an
  (wird ebenfalls abgeräumt); das Orts-Briefing steht auf manuellem Versand, damit
  Staging nichts verschickt. Nur Staging (`assertNotProdBaseURL`).
- ≤ 2 Dateien, ≤ 150 LoC. Kein Mock.

## Acceptance Criteria

- **AC-1:** Given das Staging-Prüfkonto, When ein neuer Trip ohne Angaben zu amtlichen Warnungen angelegt und danach gelesen wird, Then sind `official_alerts_enabled` und `official_warnings.enabled` beide gesetzt und gleich (`true`).

- **AC-2:** Given derselbe neu angelegte Trip, When der Reiter Wetter im Trip-Editor geöffnet wird, Then steht der Schalter „Amtliche Warnungen“ auf an – passend zum gespeicherten Stand, den das Briefing liest.

- **AC-3:** Given das Staging-Prüfkonto, When ein neues Orts-Briefing ohne Angaben zu amtlichen Warnungen angelegt und gelesen wird, Then sind `official_alerts_enabled` und `official_warnings.enabled` ebenfalls beide gesetzt und gleich (`true`).

- **AC-4:** Given der Testlauf ist beendet (grün oder rot), When das Konto danach gelesen wird, Then sind die angelegten Testobjekte wieder entfernt.

## Nicht im Umfang

- Zwei-Nutzer-Nachweis: bleibt in den Go-Tests (Staging hat nur ein Prüfkonto).
- Änderungen an Regel, Editor oder Briefing.
