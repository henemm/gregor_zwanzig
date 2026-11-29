---
entity_id: feat_3571_kanal_pruefung_s1
type: feature
created: 2026-11-29
updated: 2026-11-29
status: draft
version: "1.0"
issue: 3571
epic: 3090
parent: 3047
workflow: feat-3090-kanal-soll-validator
tags: [validator, sms, premium-sms, telegram, staging, mitschrift]
---

# Kanal-Prüfung S1: Staging-Mitschrift und SMS-/Premium-SMS-Prüfung für den Trip

## Approval

- [ ] Approved

## Purpose

Für E-Mail prüfen die Staging-Validatoren die echt zugestellte Mail gegen die gespeicherte Konfiguration. Für SMS und Premium-SMS fehlt das, weil auf Staging nichts aufgezeichnet wird: Der Sandbox-Versand taucht auch im seven.io-Journal nicht auf (Messung 29.11.2026). Diese Scheibe (S1 von Epic #3090, Unter-Epic von #3047) baut eine Staging-Mitschrift ausgehender Kurznachrichten und einen Validator, der SMS und Premium-SMS des Trips gegen die rohe Konfiguration prüft (Auswahl, Reihenfolge, Roh/Einfach, Länge, Kürzung, Sprache).

## Source

- **File:** `src/output/channels/staging_mitschrift.py` (neu), `.claude/hooks/kanal_validator.py` (neu), `.claude/tools/staging_kanal_pruefen.py` (neu), `.claude/hooks/_kanal_parser.py` (neu); geändert: `src/output/channels/seven_io_base.py`, `src/output/channels/telegram.py`, `.claude/hooks/_soll_aus_konfiguration.py`, `tests/helpers/einstellung_auslieferung_orakel.py`, `docs/reference/mail_validators.md`, `.claude/commands/e2e-verify.md`, `docs/specs/modules/feat_3047_einstellung_gleich_mail_pruefkatalog.md`
- **Identifier:** `schreibe_mitschrift(...)`, `main()` (Validator), `main()` (Orchestrierung)

## Estimated Scope

- **LoC:** ca. 700-900 inklusive Tests
- **Files:** 10-12
- **Effort:** high

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `src/app/config.py` (`settings.env`, `for_testing()`) | module | Staging-Erkennung; `force_test` (:421) ist hier NICHT die Bedingung |
| `src/output/channels/seven_io_base.py` | module | Versand SMS und Premium-SMS (Hook nach Gateway-Erfolg) |
| `src/output/channels/telegram.py` | module | Versand Telegram (Hook nach Erfolg, Prüfung erst S3) |
| `.claude/hooks/_soll_aus_konfiguration.py` | module | Soll aus rohem JSON (`placements.rows`) plus statisches Register |
| `.claude/hooks/_validator_log.py` | module | YAML-Log `*_kanal_validation.yaml`, `place_exclusively` |
| `tests/helpers/einstellung_auslieferung_orakel.py` | test helper | gibt `parse_sms_artig` (und ggf. `parse_telegram_rich`) an `_kanal_parser.py` ab |
| `.claude/tools/staging_mail_pruefen.py` | tool | Vorbild für Wegwerf-Nutzer, Konfig-Datei 0600, Aufräumen |
| `api/routers/briefings_send.py:160` | endpoint | `POST /api/briefings/{id}/send?kind=route&channel=sms\|premium_sms` (#3440) |
| `docs/reference/sms_format.md` §1, §2, §6 | doc | Format- und Kürzungsregeln |
| `docs/reference/premium_sms_format.md` §1 | doc | Premium: gleicher Text, Grenze 153 |
| ADR-0124 Nr. 8, ADR-0131 | ADR | Premium ohne eigene Auswahl, Grenze 153 |
| ADR-0087 | ADR | Empfängerschutz: Empfänger nie im Klartext ablegen |

Querschnitts-Prüfpunkte: Trip/Orte-Pendant: Orte folgen in S2 (#3572), der Validator wird kanal- und kontextneutral aufgebaut. Mandantentrennung: Mitschrift trägt `user_id`, die Prüfung liest nur Einträge des Wegwerf-Nutzers; getestet mit zwei verschiedenen Nutzern. Kanäle: SMS und Premium-SMS werden geprüft, Telegram wird mitgeschrieben (Prüfung S3), E-Mail besteht bereits.

## Implementation Details

**Mitschrift (`staging_mitschrift.py`).** Nach erfolgreichem Gateway-Aufruf (nie davor, nie bei Fehler) hängt `seven_io_base.send` (SMS und Premium erben) und `telegram.send` eine JSON-Zeile an eine JSONL-Datei an: Zeit (UTC, ISO), Kanal, `user_id`, Empfänger maskiert (nur die letzten 3 Ziffern, davor Sternchen; Telegram-Chat-ID ebenso), exakter gesendeter Text. Bedingung ist `settings.env == "staging"`, ausdrücklich nicht `force_test`: `force_test` gilt laut `config.py:421` auch für Testnutzer auf Produktion und würde dort Nachrichtentext aufzeichnen. Datei 0600, Verzeichnis 0700, rollierend (feste Obergrenze der Größe, ältere Zeilen fallen weg). Jeder Fehler beim Schreiben wird abgefangen und nur als Warnung geloggt; der Versand wird weder verzögert noch abgebrochen. Datenschutz: Der Nachrichtentext enthält Wetterdaten, keine Empfängerdaten; der Empfänger wird nach ADR-0087 maskiert.

**Parser.** Die reinen Textparser (`parse_sms_artig`, ggf. `parse_telegram_rich`) wandern aus `tests/helpers/einstellung_auslieferung_orakel.py` nach `.claude/hooks/_kanal_parser.py`; das Orakel importiert von dort. Kein Hook importiert `tests/`. Ist `parse_kanal` an die Test-Mitschrift gekoppelt, wandert nur der reine Textteil.

**Soll (`_soll_aus_konfiguration.py`, erweitert).** Aus rohem `display_config.placements.rows` (Spalte `sms`, `formats` je Zeile) plus statischem Register: gewählte Zeilen, ihre Folge, Roh oder Einfach je Zeile. Nie über `resolve_channel_lists` oder andere Produkt-Resolver (Spiegel-Test-Verbot). Premium hat keine eigene Auswahl, sein Soll ist das der SMS.

**Validator (`kanal_validator.py`).** CLI `--kanal sms|premium_sms --konfig PFAD (--mitschrift PFAD | --text-datei PFAD)`, optional `--user-id`, `--seit`, `--lang`. Prüft: Auswahl, Reihenfolge, Roh/Einfach je Zeile, Länge (SMS höchstens 160, Premium höchstens 153), Kürzung nur vom Listenende (`sms_format.md` §6: DBG, hinterste Listenzeile als Ganzes, amtliche Bausteine zuletzt, einer bleibt, `X?` nie), Premium-Text gleich SMS-Text oder dessen Neukürzung auf 153, Kurzform in DE- und EN-Konto gleich (Kürzel unübersetzt). Exit 0 bestanden, 1 Verstoß, 2 Lade- oder Argumentfehler. Log `*_kanal_validation.yaml` über `_validator_log`. Meldungen benennen die betroffene Zeile.

**Orchestrierung (`staging_kanal_pruefen.py`).** Wegwerf-Nutzer auf Staging, Trip anlegen, Konfig lesen und mit 0600 ablegen, je Kanal `POST /api/briefings/{id}/send?kind=route&channel=sms|premium_sms` auslösen, Mitschrift-Einträge dieses Nutzers ab Auslösezeit lesen, validieren. Läuft für ein deutsches und ein englisches Konto. Im `finally`: Nutzer löschen, private Dateien entfernen, auch bei Fehlschlag; bleibt etwas zurück, steht die Kennung in der Ausgabe.

**Doku.** `mail_validators.md` erhält einen Abschnitt für Kurzkanäle; `e2e-verify.md:269-271` („Nicht abgedeckt") wird auf den neuen Stand gebracht (SMS und Premium-SMS Trip abgedeckt, Orte und Telegram folgen S2-S4); #3047-Spec AC-23 nennt für Premium 153 statt 160 (Angleich an `premium_sms_format.md` §1, ADR-0124/0131, bestehende Entscheidung).

## Expected Behavior

- **Input:** gespeichertes Trip-JSON des Testnutzers, Mitschrift-Einträge der ausgelösten Testnachricht.
- **Output:** Exit 0/1/2 mit lesbarer Meldung und YAML-Log.
- **Side effects:** Auf Staging entsteht eine private, rollierende Mitschrift-Datei; auf Produktion entsteht nichts.

## Scope

Im Umfang: Staging-Mitschrift ausgehender SMS, Premium-SMS und Telegram-Nachrichten (nur `env == "staging"`), Prüf-Skript für Trip-SMS und Trip-Premium-SMS gegen die gespeicherte Konfiguration, Werkzeug für den Staging-Lauf mit Wegwerf-Nutzer, Verlegung der Textparser, Doku-Angleich (siehe Source).

## Out of Scope

- Orte (Vergleich) für SMS und Premium-SMS: S2 (#3572).
- Telegram-Prüfung Trip: S3 (#3573), Orte: S4 (#3574). Die Telegram-Mitschrift selbst ist in S1 enthalten.
- Prüfung von Wetterwerten (Soll prüft Struktur, nicht Zahlen).
- Eigene Premium-Auswahl (nicht vorgesehen, ADR-0124 Nr. 8).

## Test Plan

### Automated Tests (TDD RED, Kern-Schicht, ohne Netz, ohne Mock-Theater)

Echte Objekte, `tmp_path`, Einstellungen über echte `Settings`-Werte (`env`), echte Beispieltexte aus dem Renderer-Ausgang.

- [ ] Mitschrift: GIVEN `env=staging` WHEN eine SMS, Premium-SMS und Telegram-Nachricht erfolgreich gesendet wird THEN je eine Zeile mit Zeit, Kanal, user_id, maskiertem Empfänger, exaktem Text.
- [ ] Mitschrift: GIVEN `env=production` mit Testnutzer (`force_test` wahr) WHEN gesendet wird THEN keine Datei, keine Zeile.
- [ ] Mitschrift: Rechte 0600/0700; Obergrenze greift; Schreibfehler (nicht beschreibbares Verzeichnis) lässt den Versand erfolgreich; Gateway-Fehler schreibt nichts.
- [ ] Mitschrift: zwei Nutzer, Einträge tragen jeweils die eigene `user_id`.
- [ ] Validator: richtige SMS gegen Konfig bestanden (Exit 0), DE und EN mit gleicher Kurzform; Premium bei 153 bestanden.
- [ ] Validator: falsche Folge, fehlende gewählte Zeile, zusätzliche nicht gewählte Zeile, Roh statt Einfach, zu lang, falsche Kürzungsreihenfolge, abgefallenes `X?`, Premium abweichend vom SMS-Text ergeben je Exit 1 mit Meldung, die die Zeile nennt.
- [ ] Validator: unlesbare Konfiguration und fehlende Argumente ergeben Exit 2.
- [ ] Bestehende Orakel-Tests (`test_3047_r7_kanaele_trip.py`, `test_3098_telegram_resolver.py`, `test_3099_sms_resolver.py`, `test_3100_premium_sms_fallliste.py`) bleiben grün nach dem Parser-Umzug.

### Live-E2E (nur in /e2e-verify)

- [ ] `staging_kanal_pruefen.py` läuft gegen Staging für DE- und EN-Konto, beide Kanäle, Exit 0; Aufräumen verifiziert.

## Acceptance Criteria

- **AC-1:** Given Staging (`env` ist staging) und ein erfolgreich über das Gateway gesendeter SMS-, Premium-SMS- oder Telegram-Versand / When die Nachricht den Transport verlässt / Then steht in der Mitschrift genau ein Eintrag mit Zeit, Kanal, user_id, maskiertem Empfänger (nur die letzten 3 Ziffern lesbar) und dem exakt gesendeten Text.
  - Test: Test-Versand auf einer Staging-Konfiguration, danach Mitschrift lesen; Text ist Byte für Byte der gesendete.

- **AC-2:** Given eine Umgebung, die nicht Staging ist, auch Produktion mit einem Testnutzer (force_test wahr, env production) / When SMS, Premium-SMS oder Telegram erfolgreich gesendet werden / Then wird weder Datei noch Eintrag angelegt.
  - Test: gleicher Versand mit `env=production`, Testnutzer; Mitschrift-Pfad bleibt leer und unangelegt.

- **AC-3:** Given die Mitschrift-Datei / When sie angelegt und über lange Zeit beschrieben wird / Then hat sie Rechte 0600, ihr Verzeichnis 0700, und sie bleibt durch die rollierende Obergrenze in der Größe begrenzt; ältere Zeilen fallen zuerst weg.
  - Test: Rechte prüfen; mehr Einträge schreiben als die Obergrenze erlaubt und Größe sowie Reihenfolge prüfen.

- **AC-4:** Given ein Schreibfehler der Mitschrift (z. B. nicht beschreibbares Verzeichnis) oder ein vom Gateway abgelehnter Versand / When gesendet wird / Then wird der erfolgreiche Versand weder abgebrochen noch verzögert und nur eine Warnung geloggt; bei Gateway-Fehler wird nichts aufgezeichnet.
  - Test: Versand mit gesperrtem Verzeichnis liefert Erfolg; Versand mit Gateway-Fehler liefert Fehler und keinen Eintrag.

- **AC-5:** Given ein Trip mit gespeicherter SMS-Liste und eine dazu gesendete SMS / When der Validator mit `--kanal sms` läuft / Then bestätigt er Auswahl, Reihenfolge, Roh/Einfach je Zeile, Länge höchstens 160 und die Kürzung nur vom Listenende (Exit 0); er leitet das Soll nur aus rohem `placements.rows` und dem statischen Register ab, nie aus einem Produkt-Resolver.
  - Test: echte SMS-Texte zu mehreren Konfigurationen (Folge ≠ Katalog, an/aus, Roh/Einfach), Exit 0.

- **AC-6:** Given eine Premium-SMS desselben Trips / When der Validator mit `--kanal premium_sms` läuft / Then verlangt er den SMS-Text oder dessen Neukürzung auf höchstens 153 Zeichen, mit gleicher Auswahl und Folge, und lehnt Texte über 153 ab.
  - Test: Premium-Text mit 153 bestanden, mit 154 Exit 1; Premium ≠ SMS-Text Exit 1.

- **AC-7:** Given je ein Konto in Deutsch und in Englisch mit gleicher Konfiguration / When die Kurznachricht geprüft wird / Then ist die Kurzform in beiden gleich (Kürzel unübersetzt); jede Übersetzung eines Kürzels ist ein Verstoß.
  - Test: DE-Text und EN-Text gleich, Exit 0; ein übersetztes Kürzel in EN, Exit 1.

- **AC-8:** Given eine Nachricht mit Verstoß, nämlich falsche Reihenfolge, fehlende gewählte Zeile, zusätzliche nicht gewählte Zeile, Roh statt Einfach, zu lang oder falsche Kürzungsreihenfolge (amtliche Warnung vor einer Listenzeile gekürzt, `X?` entfernt) / When der Validator läuft / Then endet er mit Exit 1 und einer lesbaren Meldung, die die betroffene Zeile nennt; jeder dieser Verstöße wird einzeln erkannt.
  - Test: je eine Fehlerfassung eines gültigen Textes; Exit 1 und Zeilenname in der Meldung.

- **AC-9:** Given eine nicht lesbare Konfiguration, eine fehlende Mitschrift oder fehlende Argumente / When der Validator läuft / Then endet er mit Exit 2 und einer Fehlermeldung, nicht mit Exit 0 oder 1; jeder Lauf schreibt das Log `*_kanal_validation.yaml` über `_validator_log`.
  - Test: kaputtes JSON, fehlender Pfad, fehlendes `--kanal`; Exit 2 und Log vorhanden.

- **AC-10:** Given das Werkzeug `staging_kanal_pruefen.py` und Staging / When es für ein deutsches und ein englisches Konto läuft / Then legt es einen Wegwerf-Nutzer mit Trip an, löst „Test schicken" je Kanal aus, liest nur dessen Mitschrift-Einträge ab Auslösezeit, validiert, und löscht im finally Nutzer und private Dateien, auch wenn die Prüfung scheitert.
  - Test: Live-Lauf in /e2e-verify Exit 0; erzwungener Fehler hinterlässt weder Nutzer noch Dateien.

- **AC-11:** Given die Parser zuvor im Test-Helfer / When sie nach `.claude/hooks/_kanal_parser.py` verlegt sind / Then importiert das Orakel von dort, kein Hook importiert `tests/`, und die bestehenden Orakel-Tests bleiben grün.
  - Test: bestehende Kettentests laufen unverändert grün.

- **AC-12:** Given die Doku / When S1 geliefert ist / Then beschreibt `mail_validators.md` die Kurzkanal-Prüfung, nennt `e2e-verify.md` SMS und Premium-SMS (Trip) nicht mehr als „nicht abgedeckt", und AC-23 der #3047-Spec nennt für Premium die Grenze 153.
  - Test: Doku-Konformität (`# doc-compliance-test`), kein Verhaltensnachweis.

## Definition of Done

- Alle AC-1 bis AC-12 durch Kern-Tests grün belegt (ohne Netz, ohne Mock-Theater), bestehende Orakel-Tests grün.
- Adversary-Prüfung mit Mutations-Gegenprobe ohne offenes Finding.
- Live-Lauf `staging_kanal_pruefen.py` auf Staging für SMS und Premium-SMS, DE- und EN-Konto, Exit 0; Wegwerf-Nutzer danach entfernt.
- Prod-Deploy mit Selftest-Exit 0; auf Prod entsteht keine Mitschrift-Datei.

## Known Limitations

- Die Sandbox-Zustellung selbst wird nicht nachgewiesen; die Mitschrift belegt den am Transport-Ausgang übergebenen Text.
- Wetterwerte werden nicht geprüft, nur Struktur.
- Orte und Telegram-Prüfung folgen in S2 bis S4.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Ein Prüfwerkzeug plus kleiner Staging-only-Hook folgt bestehenden Entscheidungen (ADR-0087, ADR-0124 Nr. 8, ADR-0131); die Premium-Grenze 153 ist bereits entschieden.

## Changelog

- 2026-11-29: Initial spec created (S1 von Epic #3090)
