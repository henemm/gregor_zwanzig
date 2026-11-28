# Kontext: Abnahme #3009 — Elementliste DE+EN lückenlos, Ganzseitenbild, Soll/Ist an den PO

Workflow `abnahme-3009-strict` · Issue #3009 (letztes Sub-Issue von Epic #2913) · Stand 28.11.2026

## Request Summary

Abschlussabnahme der Einstellungen-neu-Seiten (Hub: Trip und Orts-Vergleich, alle Reiter inkl. Übersicht)
gegen das Mockup (heute Fassung 4, `docs/context/einstellungen_neu/seiten/mockup-hub-fassung4.html`):

1. `npm run elementliste:abgleich -- --strict --abnahme` auf Staging, Prüfkonto frisch geseedet, DE und EN:
   abweichend + nicht prüfbar = 0, ohne Besitzer = 0, Exit 0; keine Sammel-Einträge `{text}` in der Besitzer-Datei.
2. `mockup-bildpruefer` bestätigt Ganzseitenbilder **von oben** (Computer 1280 px und Handy 390 px; Trip, Orte,
   ein Ort; alle vier Reiter) ohne Abweichung ohne Besitzer.
3. Meldung mit Soll/Ist-Bild (links Mockup, rechts Staging) an den PO, danach #3009 und Epic #2913 schließen.

## Stand der Voraussetzungen

- Alle im Auftrag genannten Kinder sind geschlossen: #3435, #3241, #3022, #3436, #3437, #3438, #3439, #3440–#3443,
  #3458, #3462, #3463, #3510.
- #3439 (28.11.): Messung `--strict --abnahme` DE 0/0/0 (gefunden 2908, freigegeben 90), EN 0/0/0 (gefunden 2900,
  freigegeben 98), Exit 0. Danach hat #3510 Mockup (.kex/.cutn) und Elementliste neu erzeugt ⇒ Neumessung nötig.
- #3510 offen geblieben (niedrig): Ziehgriff-Punktspalten bei Orte/ein Ort etwas enger als im Mockup — hier zu beurteilen.
- Noch offene Kinder von #2913 außer #3009: **#3177** (typisierte Platzhalter im Abgleich) und **#3178**
  (Generator ↔ Liste in die CI) — beide `priority:low`, `nach-go-live`, reine Prüfwerkzeug-Verbesserungen aus dem
  Adversary-Dialog zu #2969, nicht Teil des PO-Auftrags. Thematisch passendes Epic: **#3466** „Werkzeuge und
  Lieferweg — Prüfzugang …“ (nach-go-live). Umhängen statt abspalten (Feedback „Epics themenweise abschließen“).

## Related Files

| Datei | Rolle |
|---|---|
| `scripts/elementliste_abgleich.ts`, `frontend/e2e/elementliste_abgleich_logik.ts` | Abgleich (`--strict --abnahme`, `--sprache en`) |
| `scripts/staging_pruefkonto_mockupdaten.py` | Seed Prüfkonto (Trip `gz2967-gr221-mallorca`, Orte `cp-…`) |
| `docs/runbooks/staging_pruefkonto_seed.md` | Aufruf Seed + Abgleich mit Prüfkonto-Login |
| `docs/context/einstellungen_neu/elementliste*.json` | Liste, Besitzer, Freigaben |
| `frontend/e2e/ganzseitenaufnahme.ts` | `ganzseite(page, datei)` — Ganzseitenbild, Breitenprüfung |
| `frontend/e2e/wsw-abnahme-3037.staging.spec.ts` + `playwright.3037-wsw-abnahme.staging.config.ts` | Vorbild: Abnahme-Bilder Trip/Orte/ort1 × DE/EN × 1280/390 (nur Reiter Wetter), Prüfkonto-Login einmal, Wegwerf-Abo für ein Ort, Zweitkonto |
| `frontend/e2e/pruefkontoZugang.ts`, `was-steht-wo.helpers.ts` | Login, Seed-IDs, `seedAbo(…,{orte:1})` |
| `scripts/soll_ist_bild.py` | Soll/Ist-Bild (Mockup links, Staging rechts); Dateimuster `staging-<ctx>-<lang>-<breite>.png`, ctx nur `[a-z0-9]+` |
| Mockup: `CTX`-Objekt Z. 360–364 | Reiter je Kontext: trip = uebersicht, etappen, wetter, zustellung; orte/ort1 = uebersicht, orte, wetter, zustellung; Umschaltung über Buttons `[data-ctx]` und `[data-tab]` |

## Existing Patterns

- Abnahme je Scheibe = Ganzseitenbild Mockup ↔ Staging gleicher Breite, Bildprüfer-Agent liest nur Bilder, jede
  Abweichung bekommt Besitzer (Issue/Spec/Freigabe) — ADR-0112, Feedback 12.11.
- Bilder nach `docs/artifacts/<workflow>/bilder`, Soll/Ist per `soll_ist_bild.py`, Versand an PO per SendUserFile.
- Elementlisten-Abgleich nur mit Prüfkonto-Login + Seed-IDs (sonst Scheinabweichungen).

## Dependencies / Dependents

- Staging muss auf aktuellem `main` (bd634279) stehen.
- Abhängig: Schließen von Epic #2913 (danach evtl. Elternepics #2791/#2795 prüfen, nicht Teil dieses Issues).

## Existing Specs

`feat_2913_abgleich_ganzseite.md` (Abschluss verlangt `--strict` grün), `feat_3439_abgleich_freigaben.md`,
`feat_3037_was_steht_wo_abnahme.md` (Muster der Abnahme-Spec), `feat_3510_*`.

## Risks

- Bisherige Bildabnahmen deckten nur Reiter Wetter bzw. Ausschnitte; Übersicht, Etappen/Orte, Zustellung als
  Ganzseite von oben noch nie zusammen geprüft ⇒ neue Befunde möglich (dann je Befund Fix oder Issue mit Besitzer).
- Registrierungs-/Login-Ratenbremse (429) bei vielen Läufen: einmal anmelden, Cookies teilen.
- Zeitabhängige Texte (Übersicht-Versandprotokoll) — durch #3439-Ausnahmen gedeckt.

## Analysis

**Type:** Feature (Abnahme; Prüfwerkzeug + Messung + Bildprüfung), kein Produktcode geplant.
Kontext und Analyse in einem Durchgang (Intake-Summe 2).

**Affected Files**

| Datei | Change | Grund |
|---|---|---|
| `frontend/e2e/abnahme-3009-ganzseite.staging.spec.ts` | CREATE | Ganzseitenbilder aller Reiter: Mockup (trip/orte/ort1 × 4 Reiter × 1280/390, DE) und Staging (dasselbe × DE/EN), Vorbild `wsw-abnahme-3037.staging.spec.ts` (Login einmal, Wegwerf-Abo für ein Ort, Zweitkonto-Gegenprobe, Aufräumen, Sprache zurück auf DE) |
| `frontend/playwright.3009-abnahme.staging.config.ts` | CREATE | Staging-Config nach Vorbild 3037 (Basic-Auth, workers 1, kein storageState) |
| `docs/artifacts/abnahme-3009-strict/` | CREATE | Bilder, Soll/Ist-Bilder, Messberichte |
| ggf. `scripts/soll_ist_bild.py` | unverändert | Dateiname `staging-<ctx><reiter>-<lang>-<breite>.png` (z. B. `tripuebersicht`) passt in das bestehende Muster `[a-z0-9]+` |

**Scope/Risk:** 2 neue Dateien, ca. 250–300 LoC Test, Risiko niedrig (nur Test-/Werkzeugschicht, nur Staging,
Prüfkonto). Produktfixes nur, falls Messung oder Bildprüfer eine Abweichung ohne Besitzer finden — dann klein im
selben Workflow (wenn ≤ 3 Dateien) oder eigenes Issue in Epic #2913 vor dem Schließen.

**Technical Approach (Reihenfolge)**
1. Messung `--strict --abnahme` DE/EN (Prüfkonto frisch geseedet) — läuft bereits in Phase 2.
2. Abnahme-Spec schreiben, rot (fehlt), Developer baut Bilder-Spec; Lauf gegen Staging erzeugt alle Bilder.
3. `mockup-bildpruefer` je Kontext × Breite (Reiter von oben), höchstens zwei Runden; jede Abweichung: gleich /
   Freigabe mit Spec-Stelle / Issue mit Besitzer.
4. `soll_ist_bild.py` → Soll/Ist-Bilder, Auswahl an PO per SendUserFile.
5. #3177/#3178 in Epic #3466 umhängen (thematisch Prüfwerkzeug, nach-go-live), dann #3009 und #2913 schließen.

**Dependencies:** Staging auf `bd634279` (= origin/main) ✅; Prüfkonto-Seed; Zweitkonto `GZ_ZWEITKONTO_*` bzw. `GZ_AUTH_*`.

**Open Questions:** keine Produktfrage. Mockup-Reiter Übersicht ist bewusst nicht in der Elementliste (#2969) —
dort zählt allein das Bild.
