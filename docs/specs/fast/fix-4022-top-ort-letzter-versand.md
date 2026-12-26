---
entity_id: fix-4022-top-ort-letzter-versand
type: fast
created: 2026-12-26
status: draft
issue: 4022
epic: 3260
supersedes: []
---

# Mini-Spec: Gespeichertes Feld `top_ort_letzter_versand` entfernen (#4022)

Teil von #3260 (Schritt 6 – Aufräumen), abgetrennt aus #3829 (Analyse 2026-12-26, Variante II;
Kontext `docs/context/feat-3829-wirkungslose-felder.md`, Abschnitt Analysis).

## Problem

`top_ort_letzter_versand` wird bei jedem Versand eines Orte-Abos von
`save_compare_preset_status` (`src/services/scheduler_dispatch_service.py`, `_mutate`) in die
Briefing-Datei geschrieben, aber nirgends gelesen (kein Renderer, kein Frontend-Anzeigeort, kein
Kanal). Der Go-Store behält dem Modell unbekannte Felder (`mergeUnknownTopLevel`, ADR-0101), das
Feld verschwindet also ohne Datenlauf nie aus dem Bestand.

## Scope

App-Code (geschätzt ≤ 40 Zeilen netto, überwiegend Löschungen): `src/app/loader.py`, `src/app/models.py`, `src/services/scheduler_dispatch_service.py`, `internal/model/compare_preset.go`, `internal/handler/compare_preset.go`, `frontend/src/lib/types.ts`. Dazu Doku `docs/reference/api_contract.md`, Wächter und Tests. Nicht im Scope: übrige Felder aus #3829/#4023, sichtbare Änderungen.

## Ansatz

- Das Feld wird der 11. Eintrag der zentralen Entfernungsliste `app.loader.ALTFELDER`
  (Docstring „zehn“ → „elf“). Damit verwirft jedes Python-Speichern (RMW) es, und der bestehende
  Datenlauf `scripts/migrate_3277_altfelder.py` (Sicherung, Sperre, atomar, `--nachzaehlen`)
  bereinigt den Bestand, ohne zweites Skript.
- Schreiber entfällt: `_mutate` schreibt nur noch `letzter_versand`; der Parameter `top_ort` von
  `save_compare_preset_status` entfällt. Der Rückgabewert `(top_ort, empfaenger)` von `_versand`
  bleibt (Aufrufer nutzen ihn für Log und Antwort).
- Modell und Lesestellen entfallen: `src/app/models.py` (`ComparePreset.top_ort_letzter_versand`),
  `src/app/loader.py` (Lesezeile), Go `internal/model/compare_preset.go` (Feld
  `TopOrtLetzterVersand`), `internal/handler/compare_preset.go` (Nil-Setzen beim Anlegen,
  Restaurieren beim Ändern), `frontend/src/lib/types.ts`.
- Feldnamen-Wächter `tests/test_altfeld_namen_sperre.py`: Name in `ALTFELD_NAMEN` aufnehmen,
  zusätzlich als Go-JSON-Tag gesperrt.
- Doku `docs/reference/api_contract.md`: alle Stellen zum Feld streichen bzw. umformulieren
  (Struct-Auszug, Server-Managed-Liste, Seiteneffekte, Beispiel-JSON, Feldtabelle); Changelog-
  Einträge der Historie bleiben.
- Tests mit Altstand anpassen (u. a. `test_3277_altfelder_entfernen.py`,
  `test_compare_vergleich_cutover.py`, `test_compare_preset_loader.py`,
  `unit/test_compare_versand_parallel.py`, `test_3818_doku_abgeloeste_regeln.py`, Go
  `compare_preset_put_server_fields_test.go`, Frontend-Fixtures und
  `goMergeServerPruefstand.ts`).
- Datenlauf nach Auslieferung des Codes: erst Staging, dann Prod, je mit Sicherung und
  `--nachzaehlen` Exit 0; Zahlen als Kommentar ins Issue.
  Bestand (lesend gezählt 2026-12-26): Prod 6 Briefings + 1 Altdatei (1 Nutzer), Staging
  1 Briefing + 2 Altdateien; alle Briefings mit vollständiger `placements`-Tabelle (kein
  fail-closed-Block).

## Acceptance Criteria

- **AC-1:** Given ein Orte-Abo eines Nutzers mit Empfängern / When es versendet wird (Zeitplan oder „Jetzt senden“) / Then die Briefing-Datei trägt danach einen aktualisierten `letzter_versand`, aber keinen Schlüssel `top_ort_letzter_versand`, und alle übrigen Felder der Datei sind unverändert erhalten.
- **AC-2:** Given eine Briefing-Datei, die noch `top_ort_letzter_versand` und ein dem Modell unbekanntes Fremdfeld trägt / When Python sie speichert (Versandstatus oder Änderung über den Loader) / Then `top_ort_letzter_versand` ist entfernt, das Fremdfeld und alle übrigen Felder bleiben erhalten.
- **AC-3:** Given zwei Nutzer A und B mit je einem Orte-Abo, deren Dateien `top_ort_letzter_versand` tragen / When der Datenlauf `migrate_3277_altfelder.py --ausfuehren` läuft / Then bei beiden Nutzern ist das Feld aus Briefings und Altdatei `compare_presets.json` entfernt, eine Sicherung liegt vor, übrige Inhalte sind byte-gleich bis auf den entfernten Schlüssel, und `--nachzaehlen` endet mit Exit 0.
- **AC-4:** Given ein Client sendet beim Anlegen oder Ändern eines Orte-Abos über die Go-API ein Feld `top_ort_letzter_versand` / When der Server speichert und antwortet / Then der Client-Wert landet weder in der Datei noch in der Antwort; ein noch vorhandener Altwert in der Datei wird durch den Go-Pfad nicht verändert (Bereinigung erfolgt über Python-Speichern bzw. Datenlauf).
- **AC-5:** Given der Feldnamen-Wächter / When irgendwo in Python-Code der Schlüssel `top_ort_letzter_versand` als Literal oder in Go als JSON-Tag neu auftaucht (außer der Entfernungsliste und Wächter/Tests) / Then der Wächtertest schlägt fehl.
- **AC-6:** Given dieselben Orte-Abos vor und nach der Änderung / When Mail, Telegram, SMS und Premium-SMS erzeugt werden / Then die Kanal-Ausgaben sind zeichengleich (keine sichtbare Änderung).
- **AC-7 (nachgelagert):** Given der Code ist auf Staging und danach auf Prod ausgeliefert / When der Datenlauf mit Sicherung auf Staging und danach auf Prod läuft / Then `--nachzaehlen` meldet auf beiden Umgebungen Exit 0 und kein Altfeld übrig; die Zahlen (Dateien, Nutzer, Sicherungspfad) stehen als Kommentar im Issue.

## Was darf sich nicht ändern

- Inhalt aller vier Kanäle (Mail, Telegram, SMS, Premium-SMS) zeichengleich.
- `letzter_versand` wird weiter bei jedem erfolgreichen Versand geschrieben.
- Fremde/unbekannte Felder der Dateien bleiben erhalten (RMW mit Merge, ADR-0101, #102).
- Rückgabe und Log des Versands (`top_ort` als erster Ortsname im Rückgabewert) bleiben.
- Mandantentrennung: jeder Lauf und jedes Speichern nur im Ordner des jeweiligen Nutzers.

## Test Plan

1. Gezielte Kern-Tests: Versandstatus-RMW, Loader, Wächter, Datenlauf mit zwei Nutzern.
2. Go-Test `compare_preset_put_server_fields_test.go` (Client-Wert wird nicht übernommen).
3. Kanal-Gleichheit (AC-6): bestehende Modus-Matrix-/Kanal-Snapshot-Tests der Orte-Ausgabe (Mail, Telegram, SMS, Premium-SMS) laufen unverändert grün; dazu ein Test, der dasselbe Abo mit und ohne Altfeld in der Datei rendert und zeichengleiche Ausgaben verlangt.
4. Frontend-Typprüfung und betroffene Frontend-Tests.
5. Nach Auslieferung: Datenlauf Staging, dann Prod, `--nachzaehlen`, Zahlen ins Issue.

## Definition of Done

- AC-1 bis AC-6 durch gezielte Tests belegt (Zwei-Nutzer-Test für den Datenlauf), betroffene Kern-, Go- und Frontend-Tests grün, alle 6 CI-Checks grün.
- Ausgeliefert auf Staging und Prod, Selftest Exit 0.
- Datenlauf Staging und Prod mit Sicherung, `--nachzaehlen` Exit 0, Zahlen im Issue (AC-7).

## Inline-Test (wird während Implementierung geschrieben)

- [ ] Versand schreibt kein `top_ort_letzter_versand` mehr, erhält Fremdfelder (AC-1, AC-2)
- [ ] Datenlauf mit zwei Nutzern entfernt das Feld, Nachzählung Exit 0 (AC-3)
- [ ] Go-Anlegen/Ändern übernimmt keinen Client-Wert (AC-4)
- [ ] Wächter sperrt den Namen (AC-5)
- [ ] Kanal-Ausgaben mit/ohne Altfeld zeichengleich (AC-6)
