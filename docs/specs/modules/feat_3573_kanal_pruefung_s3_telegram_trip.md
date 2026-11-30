---
entity_id: feat_3573_kanal_pruefung_s3_telegram_trip
type: feature
created: 2026-11-30
updated: 2026-11-30
status: approved
version: "1.0"
issue: 3573
epic: 3090
parent: 3047
workflow: feat-3090-kanal-soll-validator
tags: [validator, telegram, staging, mitschrift, trip]
---

# Kanal-Prüfung S3: Telegram-Prüfung für den Trip

## Approval

- [x] Approved (Freigabe: Auftrag des PO-Vorhabens #3047 / Epic #3090, Scheibe S3; Muster S1 #3571)

## Purpose

S1 (#3571) prüft SMS und Premium-SMS des Trips gegen die gespeicherte Konfiguration und schreibt auf Staging jede ausgehende Telegram-Nachricht mit (Staging-Mitschrift). Diese Scheibe (S3 von Epic #3090) prüft das echt ausgegangene Telegram-Briefing des Trips: Kurzübersicht mit allen Zeilen der Telegram-Liste, Segment-Tabelle mit den ersten 7 Zeilen, den Kappungshinweis in der Kontosprache, Roh/Einfach je Zeile, Sprache Deutsch/Englisch und den Kurzstil (`telegram_style = kurzform`, Text = SMS-Text, #3047 AC-22). Der Aufbau ist kontextneutral (Kontext `route`), damit S4 (#3574) den Orts-Vergleich nachzieht.

## Source

- **File:** `.claude/hooks/_telegram_pruefung.py` (neu), `.claude/hooks/kanal_validator.py`, `.claude/hooks/_kanal_parser.py`, `.claude/hooks/_soll_aus_konfiguration.py`, `.claude/tools/staging_kanal_pruefen.py`, `tests/helpers/einstellung_auslieferung_orakel.py`, `docs/reference/mail_validators.md`, `.claude/commands/e2e-verify.md`
- **Identifier:** `telegram_soll(trip)`, `pruefe_telegram(bubbles, soll, lang)`, `parse_telegram_rich`, `main()`

## Estimated Scope

- **LoC:** ca. 600 inklusive Tests (Quellcode über dem 250er-Richtwert: Orakel-Verlegung und neuer Prüfer sind ein Paket, Override durch den Auftrag)
- **Files:** 8 Quell-/Doku-Dateien plus Tests
- **Effort:** high

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `.claude/hooks/kanal_validator.py` (S1) | script | wird um `--kanal telegram` erweitert |
| `.claude/hooks/_soll_aus_konfiguration.py` | module | `sms_soll` (Kurzstil), neu `telegram_soll` |
| `src/output/channels/staging_mitschrift.py` (S1) | module | liefert die ausgegangenen Bubbles (eine Zeile je `sendMessage`) |
| `docs/reference/telegram_format.md` | doc | Format der Bubbles, Kappungshinweis |
| `src/i18n/messages/{de,en}/allgemein.json` | catalog | Hinweis `allgemein.telegram_limit.route.*`, Kopf `telegram.*` |

## Implementation Details

**Soll (`telegram_soll`).** Allein aus dem ROHEN `display_config.placements.rows` (Spalte `telegram`, `formats.telegram` je Zeile) und dem statischen, von Hand gepflegten Register (`_kanal_parser.TELEGRAM_*`, Drift-Wächter), nie über einen Produkt-Resolver. Ergebnis: Zeilen der Kurzübersicht in Tabellenfolge (Zeilen ohne Telegram-Haken, die vier Tagesfenster- und die Nachtgrößen ausgenommen; die Nachtgrößen sind höchstens optional), je Zeile Kürzel und Roh/Einfach (nur Größen mit zwei Telegram-Formen, Standard des Registers wenn nichts gespeichert), Spalten der Segment-Tabelle = die ersten 7, Anzahl `weitere` = Zeilen minus 7, Windrichtung in der Windzeile verschmolzen, wenn Wind und Windrichtung mit Einfach gewählt sind. Stil `kurzform` aus `report_config.telegram_style`.

**Prüfer (`_telegram_pruefung.py`).** Liest die Bubbles (HTML-Tags entfernt, Entities zurück), findet Kurzübersicht, Segment-Tabellen (Spaltenbreiten aus der Kopfzeile, nicht aus Wortgrenzen) und Hinweis. Die Prüfung ist kontextneutral: sie bekommt ein Soll (Zeilen, Tabellenlimit, Hinweis-Kontext), nichts Trip-Spezifisches außer dem Hinweisbaustein `route`; S4 liefert `vergleich`.

**Validator.** `kanal_validator.py --kanal telegram --konfig PFAD (--text-datei PFAD | --mitschrift PFAD [--user-id U] [--seit ISO]) --lang de|en [--kontext route] [--log-dir DIR]`. `--text-datei`: Bubbles getrennt durch eine Zeile `---`. Mitschrift-Modus: alle Telegram-Einträge des Nutzers ab `--seit` in Dateifolge. Bei Kurzstil: der jüngste Eintrag wird als SMS-Text mit den SMS-Regeln (höchstens 160 Zeichen, unübersetzte Kürzel) geprüft. `--lang` ist für den ausführlichen Stil Pflicht.

**Orchestrierung.** `staging_kanal_pruefen.py --kanal telegram` verbindet den Wegwerf-Nutzer mit einer erfundenen Chat-ID (Staging leitet auf den Test-Chat um), löst `POST /api/briefings/{id}/send?kind=route&channel=telegram` aus, liest alle Mitschrift-Einträge des Nutzers ab Auslösezeit und ruft den Validator. DE- und EN-Konto wie bei S1.

**Verlegung.** `parse_telegram_rich` und seine Hilfen wandern nach `_kanal_parser.py` (Handregister der Kompakt-Kürzel, ADR-0127); das Orakel importiert von dort; kein Hook importiert `tests/`.

## Expected Behavior

- **Input:** gespeichertes Trip-JSON, Bubbles des echten Versands.
- **Output:** Exit 0/1/2 mit lesbarer Meldung (nennt die Zeile) und YAML-Log `*_kanal_validation.yaml`.
- **Side effects:** keine; der Prüfer liest nur.

## Scope

Im Umfang: Telegram-Trip (ausführlich und Kurzstil), Validator und Orchestrierung, Verlegung des Telegram-Parsers, Doku.

## Out of Scope

- Orts-Vergleich Telegram: S4 (#3574). SMS/Premium-SMS Orte: S2 (#3572).
- Wetterwerte, Hervorhebungsmarken (`@h`), Ausblick, Warn-Bubbles, Aktionen-Bubble.
- Live-Lauf gegen Staging: offen (Server), siehe Issue.

## Test Plan

### Automated Tests (TDD RED, Kern-Schicht, ohne Netz, ohne Mock-Theater)

Echte Renderer-Ausgänge (`TripReportFormatter.format_email(...).telegram_bubbles` bzw. `render_telegram_bubbles`), Validator als Unterprozess; Fehlerfälle durch gezielte Verfälschung eines gültigen Textes.

- [ ] Bestanden: Folge ≠ Katalog, an/aus, Roh/Einfach, 7, 8 und 10 Zeilen, DE und EN.
- [ ] Verstöße einzeln: falsche Folge, fehlende Zeile, zusätzliche Zeile, Roh statt Einfach (Kurzübersicht und Tabelle), Zeile 8 in der Tabelle, Hinweis fehlt, falsche Zahl, deutscher Hinweis im EN-Konto, übersetztes Kürzel im Kurzstil.
- [ ] Exit 2: fehlendes `--lang`, `--kontext vergleich`, kein Telegram-Eintrag, kaputte Konfiguration.
- [ ] Mitschrift-Modus mit zwei Nutzern: nur die Bubbles des gefragten Nutzers.
- [ ] Orchestrierung: Telegram-Kanal, Konto verbunden, alle Bubbles, DE und EN, Aufräumen.
- [ ] Orakel-Tests bleiben grün (`test_3047_r7_kanaele_trip.py`, `test_3098_telegram_resolver.py`, `test_kanal_parser_register_drift.py`).

### Live-E2E (nur in /e2e-verify)

- [ ] `staging_kanal_pruefen.py --kanal telegram` gegen Staging, DE und EN, Exit 0. Offen (Server).

## Acceptance Criteria

- **AC-1:** Given ein Trip mit gespeicherter Telegram-Liste (Folge ≠ Katalog, an/aus) und das dazu ausgegangene ausführliche Briefing / When der Validator mit `--kanal telegram` läuft / Then bestätigt er, dass die Kurzübersicht genau alle Zeilen der Telegram-Liste in gespeicherter Folge enthält (Exit 0), und leitet das Soll nur aus rohem `placements.rows` und dem statischen Register ab, nie aus einem Produkt-Resolver.
  - Test: echte Bubbles zu mehreren Konfigurationen, Exit 0.

- **AC-2:** Given eine Telegram-Liste mit mehr als 7 Zeilen / When geprüft wird / Then trägt jede Segment-Tabelle genau die ersten 7 Zeilen der Liste als Spalten (eine Windrichtung in der Windzeile belegt keine Spalte), und eine Zeile 8 in der Tabelle, eine fehlende oder vertauschte Spalte ist ein Verstoß.
  - Test: 5, 7, 8, 10 Zeilen; Verfälschung mit achter Spalte, Exit 1 und Zeile genannt.

- **AC-3:** Given mehr als 7 Zeilen / When geprüft wird / Then steht in der Kurzübersicht der Hinweis „+N weitere Wettergrößen nur als Tageswert (Telegram-Limit)“ mit N = Zeilen − 7, im Wortlaut des Katalogs `allgemein.telegram_limit.route.*` in der Kontosprache (de/en); bei höchstens 7 Zeilen steht kein Hinweis. Fehlender, falsch gezählter, zusätzlicher oder deutscher Hinweis im englischen Konto ist ein Verstoß.
  - Test: 10 Zeilen DE und EN bestanden; Hinweis entfernt, N falsch, deutscher Text im EN-Konto: je Exit 1.

- **AC-4:** Given Zeilen mit zwei Telegram-Formen (Windrichtung, Bewölkung, Regenwahrscheinlichkeit, Niederschlag, Wind, Böen, Sonne) / When die Zeile auf Roh oder Einfach gespeichert ist / Then zeigen Kurzübersicht und Segment-Tabelle genau diese Form; die jeweils andere Form ist ein Verstoß, der die Zeile nennt. Ohne gespeicherte Wahl gilt der Standard des Registers.
  - Test: je Zeile Roh und Einfach bestanden; Text der anderen Form gegen die Konfiguration: Exit 1.

- **AC-5:** Given je ein Konto in Deutsch und Englisch / When geprüft wird / Then stehen Überschrift der Kurzübersicht, Kopf der Zeitspalte und Hinweis in der Kontosprache, die Kürzel der Zeilen bleiben gleich; eine andere Sprache ist ein Verstoß.
  - Test: DE-Briefing im EN-Konto geprüft: Exit 1.

- **AC-6:** Given `telegram_style = kurzform` / When geprüft wird / Then ist die eine Nachricht der SMS-Text zur SMS-Liste (Auswahl, Folge, Roh/Einfach, höchstens 160 Zeichen, Kürzung nur vom Listenende), in jeder Sprache gleich; ein übersetztes Kürzel ist ein Verstoß (#3047 AC-22, ADR-0104).
  - Test: Kurzstil-Text DE und EN bestanden; Kürzel übersetzt: Exit 1.

- **AC-7:** Given eine Nachricht mit einem der Verstöße aus AC-1 bis AC-6 / When der Validator läuft / Then endet er mit Exit 1 und einer Meldung, die die betroffene Zeile nennt; jeder Verstoß wird einzeln erkannt. Nicht lesbare Konfiguration, fehlende Argumente (bei ausführlichem Stil auch `--lang`), `--kontext vergleich` (folgt in S4) oder kein Telegram-Eintrag enden mit Exit 2; jeder Lauf schreibt `*_kanal_validation.yaml`.
  - Test: je ein Fall, Exit und Log geprüft.

- **AC-8:** Given Mitschrift mit Einträgen zweier Nutzer / When der Validator mit `--mitschrift --user-id --seit` läuft / Then prüft er nur die Bubbles des gefragten Nutzers ab dem Zeitpunkt und nie die eines anderen.
  - Test: zwei Nutzer, nur der fremde ist fehlerhaft: Exit 0 für den eigenen.

- **AC-9:** Given das Werkzeug `staging_kanal_pruefen.py` / When es mit Kanal `telegram` läuft / Then verbindet es den Wegwerf-Nutzer mit einer erfundenen Chat-ID, löst den Testversand `channel=telegram` aus, reicht alle Mitschrift-Einträge des Nutzers ab Auslösezeit samt Konto-Sprache und Stil an den Validator und räumt im finally alles auf; der Live-Lauf gegen Staging ist offen.
  - Test: Ersatz-Staging im Prozess (echte Klasse), DE und EN; Live-Lauf in /e2e-verify.

- **AC-10:** Given der Telegram-Parser im Test-Orakel / When er nach `.claude/hooks/_kanal_parser.py` verlegt ist / Then importiert das Orakel von dort, kein Hook importiert `tests/`, das Handregister der Kompakt-Kürzel ist durch einen Drift-Wächter gegen `app.metric_catalog` gesichert, und die bestehenden Orakel-Tests bleiben grün.
  - Test: `test_kanal_parser_register_drift.py` erweitert, Kettentests unverändert grün.

- **AC-11:** Given die Doku / When S3 geliefert ist / Then beschreibt `mail_validators.md` die Telegram-Prüfung, und `e2e-verify.md` nennt Telegram (Trip) nicht mehr als „nicht abgedeckt“ und den Live-Lauf als offen.
  - Test: Doku-Konformität (`# doc-compliance-test`).

## Definition of Done

- AC-1 bis AC-11 durch Kern-Tests grün belegt, bestehende Orakel-Tests grün.
- Adversary-Prüfung mit Mutations-Gegenprobe.
- Live-Lauf gegen Staging für DE und EN, Exit 0 (offen, Server).

## Known Limitations

- Bricht der Renderer eine zu breite Tabelle auf 32 Zeichen um, ist die Kopfzeile unvollständig; die Spalten werden dann nicht geprüft (Hinweis statt Verstoß), die Kurzübersicht schon.
- Wetterwerte, `@h`-Marken, Ausblick, Warn- und Aktionen-Bubble werden nicht geprüft.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Erweiterung des Prüfwerkzeugs nach ADR-0087, ADR-0095 und ADR-0127 (Handregister im Prüfer, Drift-Wächter).

## Changelog

- 2026-11-30: Initial spec created (S3 von Epic #3090)
