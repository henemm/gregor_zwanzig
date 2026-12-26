# Adversary Dialog — fix-4023-sms-threshold
Spec: docs/specs/fast/fix-4023-sms-threshold.md
Datum: 2026-12-26 09:42

## Checkliste
- [x] **AC-1:** Given eine Trip- oder Orte-Abo-Datei, deren Metrik-Einträge `sms_threshold` tragen / When sie über einen Python-Speicherweg (Trip-Speichern, Versandstatus) gespeichert wird / Then steht `sms_threshold` in keinem Metrik-Eintrag mehr, alle anderen Felder der Einträge und der Datei sind unverändert. — Beleg: Mutationen aus Runde 1 und 2
- [x] **AC-2:** Given ein Abo mit `sms_threshold` in einem Metrik-Eintrag / When der Reiter Wetter im Frontend speichert (mit oder ohne Bedienung) / Then fehlt `sms_threshold` in der gesendeten Nutzlast, während `morning_enabled`, `evening_enabled`, `format_mode` und unbekannte Felder erhalten bleiben. — Beleg: Mutationen aus Runde 1 und 2
- [x] **AC-3:** Given zwei Nutzer A und B mit je einer Briefing-Datei mit `sms_threshold` / When der Datenlauf `migrate_3277_altfelder.py --ausfuehren` läuft / Then ist das Feld bei beiden entfernt, eine Sicherung liegt vor, alle übrigen Inhalte sind gleich, und `--nachzaehlen` meldet Exit 0. — Beleg: Mutationen aus Runde 1 und 2
- [x] **AC-4:** Given eine Datei, die nur `sms_threshold` und keine vollständige Tabelle `placements` hat / When der Datenlauf zählt / Then wird sie nicht blockiert, sondern bereinigt; die Blockade wegen fehlender `placements` greift weiter nur für die bisherigen Altfelder. — Beleg: Mutationen aus Runde 1 und 2
- [x] **AC-5:** Given dieselbe Trip-Konfiguration einmal mit und einmal ohne `sms_threshold` / When E-Mail, SMS, Telegram und Premium-SMS erzeugt werden / Then sind alle vier Ausgaben zeichengleich. — Beleg: Mutationen aus Runde 1 und 2
- [x] **AC-6:** Given der Backend-Quelltext / When der Feldnamen-Wächter läuft / Then ist `sms_threshold` als String-Literal und Modell-Attribut nur im Wert von `METRIK_ALTFELDER` und in befristeten Ausnahmen erlaubt. — Beleg: Mutationen aus Runde 1 und 2
- [ ] **AC-7 (nachgelagert):** Given der Code ist auf Staging und danach auf Prod ausgeliefert / When der Datenlauf mit Sicherung erst auf Staging, dann auf Prod läuft / Then meldet `--nachzaehlen` auf beiden Exit 0, und die Zahlen (Dateien, Einträge, Nutzer, Sicherungspfad) stehen im Issue. — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** Nachpruefung nach Rebase auf origin/main (2 fremde Commits, nur `.claude/commands/e2e-verify.md`) und Commit 3152c57d8. Diff 3152c57d8: genau eine Zeile `supersedes: []` im Frontmatter von `docs/specs/fast/fix-4023-sms-threshold.md`, kein Code, keine ACs veraendert: harmlos. Die beiden Flake-Dateien `tests/tdd/test_bug_397_output_localtime.py` und `tests/tdd/test_validator_log_unique_filenames.py` enthalten kein `sms_threshold` (grep: 0 Treffer je Datei); die erste prueft Orts-/Lokalzeit-Ausgabe des Trip-Renderers, die zweite eindeutige Dateinamen des Validator-Logs mit `time` (zeitabhaengig). Beide laufen einzeln gruen (in meinem Lauf mit den uebrigen Dateien, 0 FAILED/ERROR), also Last-/Zeit-Flakes. Gezielter Lauf: 10 Python-Dateien (Spec-Drift-Test, beide Flake-Dateien, Kern-Tests #4023, Waechter, Datenlauf, Gewitter-Tests) ohne Fehler (`adversary-pytest-nachpruefung.txt`), Frontend 36/36 gruen. Mutationen aus Runde 1 und 2 muessen nicht wiederholt werden: `src/` unveraendert seit dem verifizierten Stand (nur Rebase). AC-7 offen (nachgelagert).
**Implementierer:** keine Rueckfrage.

### Runde 2
**Adversary:** Zweite Gegenfrage: koennte der Rebase die Wirkung verschoben haben? Die 2 fremden Commits beruehren nur eine Kommando-Doku, kein Python, Go oder Frontend. Keine Findings.
**Implementierer:** keine.

## Herkunft der Vorbedingungen

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Findings

Confirmation:
  AC: AC-1
  Code reference: src/app/loader.py:155
  Evidence: Code unveraendert, Tests gruen (Kern-Datei test_4023 im Lauf).
  Status: CONFIRMED

Confirmation:
  AC: AC-2
  Code reference: frontend/src/lib/components/shared/wetter-tab/ampelSchreiben.ts:65
  Evidence: Frontend 36/36 gruen.
  Status: CONFIRMED

Confirmation:
  AC: AC-3
  Code reference: src/app/loader.py:152
  Evidence: Datenlauf-Tests gruen.
  Status: CONFIRMED

Confirmation:
  AC: AC-4
  Code reference: src/app/models.py:722
  Evidence: AC-4-Tests gruen, Modellfeld weiter entfernt.
  Status: CONFIRMED

Confirmation:
  AC: AC-5
  Code reference: frontend/src/lib/types.ts:251
  Evidence: test_3819 und Gewitter-Gegenproben gruen.
  Status: CONFIRMED

Confirmation:
  AC: AC-6
  Code reference: src/app/loader.py:152
  Evidence: Waechter gruen.
  Status: CONFIRMED

## Verdict

VERDICT: VERIFIED
Tests: gezielte Python-Dateien und Frontend gruen. Regressions: keine. AC-7 nachgelagert.

## Geprüfte Dateien

- sha256:e80ef0b797e6fdbfb9d1bb9c7d2d2370d51a9ee23f4c06bb08088041410ffd17  frontend/src/lib/components/shared/wetter-tab/ampelSchreiben.ts
- sha256:bf38afa075c9f63fd8d68d59de364d63d393da9988fac6cb25a64d2052e32283  frontend/src/lib/types.ts
- sha256:3621f61c00f2554dba7dfce7f6fa97612506cfdeb8979521cef63bfaa63f6c8e  src/app/loader.py
- sha256:6712533680790de82248ec2b66dd92bbee8348165f30e8d5d940f3ea2c8e3bbb  src/app/models.py

## Prüfbasis

- base: 46f2e011cf4868ae722ea79a30452ad35236a883
- blob:89e17b60dc8fb2ba15db575258cb4e0c6c74f151  frontend/src/lib/components/shared/wetter-tab/ampelSchreiben.ts
- blob:2b7d1decc0cccd68c4842b3b9aab6a482eed2d39  frontend/src/lib/types.ts
- blob:6641235db965c0b98f9ae8da15b01e08f3b1c3bd  src/app/loader.py
- blob:8e481199715166b573383e60979720f474870df5  src/app/models.py
- fp:77929cee0069f01931a6fa613b63b4d2992cfb72d44c4964d16023498ee55975  frontend/src/lib/components/shared/wetter-tab/ampelSchreiben.ts
- fp:bef7fd5ad50e7ce971980551a01b6169f0868bc70cbb3557ab6b45fc7b6e7790  frontend/src/lib/types.ts
- fp:e0a70c4e112d69ef0670ed289f6d27617697648cf54a8889342eb7ae153af22b  src/app/loader.py
- fp:e24a907b49916d3cad73a719fba077cb84984beb1651254e91b74a5ff51c35be  src/app/models.py
