---
entity_id: fix-4023-sms-threshold
type: fast
created: 2026-12-26
status: draft
issue: 4023
epic: 3260
supersedes: []
---

# Mini-Spec: Gespeichertes Feld `sms_threshold` je Metrik entfernen (#4023)

Teil von #3260 (Schritt 6 – Aufräumen), abgetrennt aus #3829 (Analyse 2026-12-26, Variante II,
Scheibe B2). Schwester-Scheibe B1 ist #4022 (`top_ort_letzter_versand`, parallel).

## Problem

`sms_threshold` in `display_config.metrics[]` (Trip und Orte-Abo) wirkt seit #2792 S1c-4b (E1)
und #3819 nirgends mehr (keine Rechnung, keine Kanalausgabe). Es bleibt trotzdem gespeichert:
Python liest und schreibt es (`loader.py` Metrik-Serialisierung, `MetricConfig.sms_threshold`),
`altfelder_entfernen` greift nicht in Listenelemente, und das Frontend reicht jeden
Metrik-Eintrag unverändert durch (Gate `feld_erhalt_ohne_ausnahme.test.ts`, #3020 R1). Ohne
Code-Änderung und Datenlauf bliebe das Feld für immer im Bestand.

Bestand (gezählt 2026-12-26, read-only per `sudo -n -u claude-gregor grep`): Prod 1 Datei
(`users/<uid>/briefings/*.json`), 3 Einträge, 1 Nutzer; Staging 0. Keine Trip-Datei betroffen.

## Scope

App-Code (4–5 Dateien, deutlich unter ±250 Zeilen): `src/app/models.py`, `src/app/loader.py`,
`scripts/migrate_3277_altfelder.py`, `frontend/src/lib/types.ts`, ein Frontend-Speicherweg des
Reiters Wetter (`wetter-tab/wetterZustand.ts` oder `wetterTabSpeicherung.ts`, je nachdem, wo der
Metrik-Eintrag zusammengesetzt wird). Dazu Tests, Fixtures, Vertrag und Doku.

## Ansatz

1. **Python-Modell und Loader:** Feld `MetricConfig.sms_threshold` streichen; Lesen
   (`mc_data.get("sms_threshold")`) und Schreiben (nur-wenn-gesetzt-Block) entfallen.
2. **Eine zentrale Entfernungsliste je Metrik-Eintrag:** in `loader.py` neben `ALTFELDER` eine
   Liste `METRIK_ALTFELDER = ("sms_threshold",)`; `altfelder_entfernen` entfernt diese Namen
   zusätzlich aus jedem dict in `display_config.metrics` (Liste). Damit räumt jeder
   Python-Speicherweg (`save_trip`-Merge, Versandstatus-RMW in `scheduler_dispatch_service`)
   das Feld mit ab, alle übrigen Schlüssel bleiben (Read-Modify-Write, ADR-0101).
   Gemeinsamer Teil mit #4022 (`ALTFELDER`, Wächter, Datenlauf-Skript): vor jeder Änderung
   frischen `origin/main` holen, Ergänzung additiv halten.
3. **Frontend:** Typ `sms_threshold?: number` aus `types.ts` streichen; der Speicherweg des
   Reiters Wetter lässt `sms_threshold` an jedem Metrik-Eintrag gezielt fallen, alle übrigen
   (auch unbekannte, künftige) Felder bleiben erhalten. Gate `feld_erhalt_ohne_ausnahme.test.ts`
   wird umgeschrieben: `sms_threshold` fällt weg, `morning_enabled`/`evening_enabled`/
   `format_mode`/unbekannte Felder bleiben weiter erhalten.
4. **Datenlauf:** `scripts/migrate_3277_altfelder.py` meldet und entfernt zusätzlich
   `METRIK_ALTFELDER` in `display_config.metrics[]` (Fund-Ebene `display_config.metrics`), über
   `altfelder_entfernen` (kein zweites Skript). Sicherung (tar), Sperre, atomares Schreiben,
   `--nachzaehlen` wie bisher. Die fail-closed-Prüfung auf `placements` gilt nur für die
   bisherigen Altfelder; ein Abo mit nur `sms_threshold` wird nicht blockiert.
5. **Wächter:** `tests/test_altfeld_namen_sperre.py` sperrt `sms_threshold` als String-Literal
   und Modell-Attribut im Backend (Ausnahme: Wert der Liste `METRIK_ALTFELDER`); historisches
   `scripts/migrate_2792_profil_ampel.py` als befristete Ausnahme mit Grund.
6. **Vertrag und Doku:** `api_contract.md` (Stellen ~888, ~1460, ~5458), `sms_format.md`,
   `telegram_format.md`, `premium_sms_format.md`, `operations_playbook.md`, ADR-0106-Hinweis:
   „wird beim Speichern verworfen, per Datenlauf #4023 entfernt" statt „bleibt gespeichert".
7. **Fixtures:** Golden-Fixtures `tests/fixtures/einstellung_auslieferung/*.json` mit
   `sms_threshold` – Eingangs-Fixtures dürfen das Feld als Altbestand behalten; Erwartungen
   „nach Speichern" führen es nicht mehr. Bestehende Tests, die Erhalt prüfen
   (`test_3819_tote_reste_sperrliste.py` Test 2, Frontend-Tests `fixloop6_*`, `bericht_flags_3364`),
   werden auf „fällt weg / ohne Wirkung" umgestellt.

## Acceptance Criteria

- **AC-1:** Given eine Trip- oder Orte-Abo-Datei, deren Metrik-Einträge `sms_threshold` tragen / When sie über einen Python-Speicherweg (Trip-Speichern, Versandstatus) gespeichert wird / Then steht `sms_threshold` in keinem Metrik-Eintrag mehr, alle anderen Felder der Einträge und der Datei sind unverändert.
- **AC-2:** Given ein Abo mit `sms_threshold` in einem Metrik-Eintrag / When der Reiter Wetter im Frontend speichert (mit oder ohne Bedienung) / Then fehlt `sms_threshold` in der gesendeten Nutzlast, während `morning_enabled`, `evening_enabled`, `format_mode` und unbekannte Felder erhalten bleiben.
- **AC-3:** Given zwei Nutzer A und B mit je einer Briefing-Datei mit `sms_threshold` / When der Datenlauf `migrate_3277_altfelder.py --ausfuehren` läuft / Then ist das Feld bei beiden entfernt, eine Sicherung liegt vor, alle übrigen Inhalte sind gleich, und `--nachzaehlen` meldet Exit 0.
- **AC-4:** Given eine Datei, die nur `sms_threshold` und keine vollständige Tabelle `placements` hat / When der Datenlauf zählt / Then wird sie nicht blockiert, sondern bereinigt; die Blockade wegen fehlender `placements` greift weiter nur für die bisherigen Altfelder.
- **AC-5:** Given dieselbe Trip-Konfiguration einmal mit und einmal ohne `sms_threshold` / When E-Mail, SMS, Telegram und Premium-SMS erzeugt werden / Then sind alle vier Ausgaben zeichengleich.
- **AC-6:** Given der Backend-Quelltext / When der Feldnamen-Wächter läuft / Then ist `sms_threshold` als String-Literal und Modell-Attribut nur im Wert von `METRIK_ALTFELDER` und in befristeten Ausnahmen erlaubt.
- **AC-7 (nachgelagert):** Given der Code ist auf Staging und danach auf Prod ausgeliefert / When der Datenlauf mit Sicherung erst auf Staging, dann auf Prod läuft / Then meldet `--nachzaehlen` auf beiden Exit 0, und die Zahlen (Dateien, Einträge, Nutzer, Sicherungspfad) stehen im Issue.

## Was darf sich nicht ändern

- Keine sichtbare Änderung an Mail, SMS, Telegram, Premium-SMS oder Editor.
- Andere Felder der Metrik-Einträge und unbekannte Felder bleiben erhalten (kein Replace).
- Bisherige Altfeld-Bereinigung (`ALTFELDER`, #3277) und #4022 bleiben unberührt.
- Nutzertrennung: Datenlauf und Speicherwege arbeiten nur in der Datei des jeweiligen Nutzers.

## Test Plan

1. Gezielte Kern-Tests: `altfelder_entfernen` mit Metrik-Liste, Loader-Roundtrip, Datenlauf mit
   zwei Nutzern (tmp_path), AC-4-Fall, Wächter.
2. Zeichengleichheit: `test_3819_tote_reste_sperrliste.py` (mit/ohne), `test_3237_golden_vier_kanaele.py`.
3. Frontend: umgeschriebenes `feld_erhalt_ohne_ausnahme.test.ts`, angepasste Golden-Tests.
4. CI alle 6 Checks grün, Staging-Verifikation.
5. Datenlauf Staging (Trockenlauf, ggf. leer), dann Prod mit Sicherung, `--nachzaehlen`, Zahlen ins Issue.

## Definition of Done

- AC-1 bis AC-6 durch gezielte Tests belegt, betroffene Kern-, Go- und Frontend-Tests grün,
  alle 6 CI-Checks grün, Staging und Prod ausgeliefert.
- Datenlauf Staging und Prod mit Sicherung, `--nachzaehlen` Exit 0, Zahlen im Issue (AC-7).
- Vertrag und Doku nachgezogen.
