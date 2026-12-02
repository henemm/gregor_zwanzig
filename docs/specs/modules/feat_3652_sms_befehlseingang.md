---
entity_id: feat_3652_sms_befehlseingang
type: feature
created: 2026-12-01
updated: 2026-12-01
status: draft
version: "1.0"
workflow: feat-3652-sms-befehlseingang
tags: [sms, inbound, befehle, kanal-paritaet, mandantentrennung, kontingent]
---

<!-- Issue #3652, Kind von Epic #3584 (Teil von Epic #3047). Kanal-Parität ADR-0095. -->

# Normale SMS als Befehlseingang

## Approval

- [ ] Approved

## Purpose

Ein Nutzer kann Befehle (Abfragen, Kürzel, zustandsändernde Befehle) per normaler SMS von seiner
bestätigten Handynummer an Gregors Dienstnummer schicken und bekommt die Antwort per SMS. Damit
beantwortet auch der Kanal „SMS" jede Frage wie E-Mail, Telegram und Premium-SMS (ADR-0095). Alle
normalen SMS (Briefing, Alarm, Antwort) kommen dafür von der Dienstnummer, damit man auf sie
antworten kann.

## Source

- **Python-Core:** `src/services/inbound_sms_reader.py` (Zuordnung vor `post_internal(LEARN_PATH)`,
  neuer Pfad „normale SMS"), `src/app/loader.py` (neuer Lookup `lookup_user_by_verified_sms_number`),
  `src/services/notification_service.py` (neu `send_command_reply_sms`),
  `src/services/sms_daily_limit.py`, `src/services/user_tier.py` (Zähler/Grenze `sms_reply`),
  `src/output/channels/sms.py`, `src/output/channels/premium_sms.py` (gemeinsame Konstante
  Dienstnummer als Absender), `src/services/trip_command_processor.py` (Kanal `sms` in den
  Zweigen für seitenweise Hilfe, Kürzel, Unbekannt-Text, Grenze 153),
  `src/services/premium_sms_aenderungshinweis.py` (Kanalparameter), Katalog
  `src/i18n/messages/{de,en}/inbound.json`
- **Go-API:** `internal/handler/premium_sms_connect.go` (Sperre `verified_phone`), Store-Lookup
  „Nummer gehört einer bestätigten Handynummer" in `internal/store/`

> Querschnitt: **Mandantentrennung** — Zuordnung nur über die bestätigte Handynummer, `user_id` kommt
> aus dem Lookup, nie `"default"`; jeder datenbewegende Weg wird mit zwei Konten getestet.
> **Kanäle** — betrifft den Kanal SMS (Eingang und Antwort); Änderungsmitteilung geht über E-Mail und
> Telegram; Premium-SMS bleibt im Verhalten unverändert. **Trip/Vergleich-Pendant:** nicht
> betroffen (reiner Kanal-Eingang, kein Editor-Baustein).

## Scope

### In Scope (#3652)

Eingang, Zuordnung Nummer → Nutzer, Antwort per SMS (≤153 Zeichen, seitenweise), Antwort-Kontingent
`sms_reply`, Absender Dienstnummer für alle normalen SMS (Staging getrennt), Go-Sperre
`verified_phone`, Änderungsmitteilung nach ADR-0116 für den SMS-Eingang.

### Out of Scope (#3653)

Funktionen-Seite (`level_grenzen.json`, `LevelTabelleInhalt.svelte`, Drift-Test, Text
`funktionen.befehle.kanaele` DE/EN), Konto-Anzeige „SMS-Antworten" (Go-DTO `reply_*`, Konto-Karte,
`get_daily_usage` für SMS), Doku `docs/reference/sms_format.md` §1a, Spec
`inbound_command_channels.md` §9 und das neue ADR. Der Kontingentzähler wird hier schon geführt,
seine Anzeige folgt dort.

### Affected Files

| Datei | Änderung | Beschreibung | Prod-LoC (Schätzung) |
|-------|----------|--------------|----------------------|
| src/services/inbound_sms_reader.py | MODIFY | SMS-Pfad vor Premium-Lernen, Kollision/Unbekannt verwerfen, Log maskiert | +55 |
| src/app/loader.py | MODIFY | `lookup_user_by_verified_sms_number` (eindeutig, Kollision → Ergebnis „mehrdeutig") | +25 |
| src/services/notification_service.py | MODIFY | `send_command_reply_sms` (Gate, Kürzung 153, Rückgabe der Reservierung) | +40 |
| src/services/sms_daily_limit.py | MODIFY | Zähler `sms_reply`, Sonderregel in `_cap` entfernen | +10 |
| src/services/user_tier.py | MODIFY | `daily_sms_reply_limit` 0/10/15 | +8 |
| src/output/channels/sms.py | MODIFY | Absender = Dienstnummer (gemeinsame Konstante, Staging getrennt) | +10 |
| src/output/channels/premium_sms.py | MODIFY | Konstante aus gemeinsamer Stelle importieren (Duplikat entfällt) | +2/-2 |
| src/services/trip_command_processor.py | MODIFY | `sms` in Hilfe-/Kürzel-/Unbekannt-/Längenzweigen | +15 |
| src/services/premium_sms_aenderungshinweis.py | MODIFY | Kanalparameter, Katalogschlüssel je Kanal | +20 |
| src/i18n/messages/{de,en}/inbound.json | MODIFY | Mitteilungstext „per SMS" | +4 |
| internal/handler/premium_sms_connect.go | MODIFY | Sperre `verified_phone` (409) vor `resolvePremiumSmsTarget` | +12 |
| internal/store/ (Datei zu `premium_sms_reply.go`) | MODIFY | Prüfung „From == SmsVerifiedNumber irgendeines Kontos" | +20 |
| tests/unit/test_3652_sms_befehlseingang.py | CREATE | Kern-Schicht Python | Test |
| tests/unit/test_3652_sms_antwort_kontingent.py | CREATE | Kontingent, Länge, Absender | Test |
| internal/handler/premium_sms_connect_verified_phone_test.go | CREATE | Go-Test Sperre | Test |
| tests/e2e/test_3652_sms_eingang_staging.py | CREATE | E-2-E über zweite seven.io-Nummer | Test |

### Estimated Scope

- Files: 12 Produktivdateien, 4 Testdateien
- LoC: Produktivcode ca. +221/-2 (Grenze 250 je Workflow; wenig Spielraum, bei Überschreitung
  Änderungsmitteilung-Kanalparameter als eigenes Folge-Kind abtrennen), Tests ca. +450

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| ADR-0095 | ADR | Kanal-Parität, jeder Kanal jede Frage |
| ADR-0049 | ADR | Dienstnummer, Premium-SMS-Weg am selben Journal |
| ADR-0116 | ADR | Zuordnung, getrennte Kontingente, Änderungsmitteilung statt PIN |
| seven.io Journal | extern | Eingang (`GET /api/journal/inbound`), Versand, zweite Nummer für E2E |
| feat_1676_s1_premium_sms_rueckkanal | Spec | Journal-Poll, Lernen, Antwortversand-Muster |
| security_haertung_2026_11_premium_sms_rueckkanal | Spec | Antwort-Zähler, Mitteilung, Rückgabe der Reservierung |
| sms_nummer_verifikation | Spec | `sms_verified_number == sms_to` |
| sms_daily_limit | Spec | Tageszähler je Nutzer |
| TripCommandProcessor | Modul | Befehlsverarbeitung (`InboundMessage(channel="sms")`) |
| Go-Store (user.json) | Modul | Einziger Schreiber, Quelle der bestätigten Nummern |
| Scheduler-Cron `premium_sms_poll` + Push-Webhook | Modul | Stößt den Journal-Poll an, unverändert |

## Implementation Details

```
Poll (inbound_sms_reader), je Nachricht an SERVICE_NUMBER:
  Lookup bestaetigte Handynummer (sms_verified_number == sms_to, SMS-Tarif, normalisiert):
    genau 1 Konto -> Pfad "normale SMS": TripCommandProcessor(InboundMessage(channel="sms"),
                      user_id aus Lookup), Go-Lernen wird NICHT aufgerufen
    >1 Konten     -> verwerfen (fail-closed), WARNING mit maskierter Nummer, keine Antwort
    0 Konten      -> bisheriger Premium-Pfad (post_internal LEARN_PATH) unveraendert
  Vorrang: bestaetigte Handynummer vor gelernter Garmin-Adresse
Antwort (send_command_reply_sms): Gate sms/reply -> Zaehler sms_reply (Free 0/Standard 10/Premium 15),
  Kuerzung <=153 Zeichen, Hilfe/Kuerzel seitenweise wie Premium, Fehlversand gibt Reservierung zurueck
  Kontingent erschoepft / Free / unbekannt / Kollision -> still verwerfen, nur Log (maskierte Nummer)
Aenderungsmitteilung: melde_aenderung(kanal="sms") -> E-Mail (bestaetigt) + Telegram, Text nennt
  Kanal SMS, DE/EN ueber Katalog, Tageszaehler wie ADR-0116
Absender: gemeinsame Konstante Dienstnummer fuer sms.py und premium_sms.py; Staging setzt per Env
  einen anderen Absender bzw. keinen Prod-Wert; Staging liest nie das Prod-Journal
Go: premium_sms_connect.go: From (normalisiert) == SmsVerifiedNumber irgendeines Kontos
  -> 409 verified_phone, nie als premium_sms_reply_to gelernt (auch nicht mit gueltigem Code)
```

Erschöpftes Antwort-Kontingent (Tech-Lead-Festlegung nach Adversary F009): der Befehl wird
trotzdem ausgeführt, nur die Antwort-SMS entfällt (kein Versand, Zähler `sms_reply` unverändert) —
identisch zum Premium-Pfad (ADR-0116). „Still verwerfen" meint die Antwort; eine Änderung erfährt
der Nutzer über die Mitteilung per E-Mail/Telegram.

Tech-Lead-Festlegungen: Zuordnung in Python vor dem Premium-Lernen; nur bestätigte Nummer im
SMS-Tarif; Kollision fail-closed; 0 Treffer lässt den Premium-Pfad unverändert; die Handynummer
schlägt eine Garmin-Adresse; Alarm-Kontingent bleibt unberührt (ADR-0116 Nr. 6).

PO-Entscheidungen 2026-12-01 (wörtlich): **Antwort-SMS je Tag: Free 0 · Standard 10 · Premium 15**
(eigener Zähler `sms_reply`, getrennt vom Briefing- und Alarm-Kontingent). **Alle normalen SMS
(Briefing, Alarm, Antwort) gehen mit Gregors Dienstnummer als Absender.**

## Expected Behavior

- **Input:** SMS von der bestätigten Handynummer eines SMS-Konto-Inhabers an die Dienstnummer.
- **Output:** Befehlsantwort als normale SMS (≤153 Zeichen, ggf. Seiten); bei ändernden Befehlen
  zusätzlich Mitteilung per E-Mail/Telegram.
- **Side effects:** Zähler `sms_reply` in `sms_daily_count.json`; Journal-Zeiger rückt vor;
  Log-Zeilen mit maskierter Nummer bei verworfenen Nachrichten.

## Test Plan

### Automated Tests (TDD RED)

Kern-Schicht ohne Mock-Theater: echte Konto-Dateien und Loader in temporärem Datenbaum, das
seven.io-Journal als Fixture-Datenquelle über die bestehenden Test-Seams (Muster
`tests/unit/test_inbound_sms_reply_learning.py`); gesendete SMS werden am Transport-Seam
aufgefangen und inhaltlich geprüft, nicht der Aufruf.

- [ ] GIVEN zwei Konten mit je eigener bestätigter Nummer WHEN beide Befehle schicken THEN Antwort und Änderung nur im eigenen Konto
- [ ] GIVEN zwei Konten mit derselben bestätigten Nummer WHEN SMS eintrifft THEN keine Verarbeitung, keine Antwort, WARNING maskiert
- [ ] GIVEN Handy A (bestätigt) und Garmin B (gelernte Adresse dieselbe Nummer) WHEN SMS von der Nummer THEN Konto A
- [ ] GIVEN Code-Nachricht von bestätigter Handynummer WHEN verarbeitet THEN 409 `verified_phone`, keine Rückadresse gelernt (Go-Test)
- [ ] GIVEN Standard-Konto WHEN 10. und 11. Befehl am selben Tag THEN 10. beantwortet, 11. still verworfen
- [ ] GIVEN Free-Konto WHEN Befehl THEN keine Antwort-SMS
- [ ] GIVEN unbekannte Nummer WHEN SMS THEN Premium-Pfad wie bisher, keine Antwort
- [ ] GIVEN Hilfe-Befehl WHEN Antwort gebaut THEN jede SMS ≤153 Zeichen, Seiten nachfragbar
- [ ] GIVEN Briefing/Alarm/Antwort WHEN gesendet THEN Absender Dienstnummer; Staging-Konfiguration nie Prod-Nummer
- [ ] GIVEN Transport scheitert WHEN Antwort gesendet THEN Zähler `sms_reply` zurückgebucht, Alarm-Zähler unverändert
- [ ] GIVEN „pause 2d" per SMS WHEN verarbeitet THEN Mitteilung per E-Mail/Telegram, Text nennt SMS, nur dem eigenen Konto
- [ ] GIVEN Garmin-Nachricht WHEN verarbeitet THEN Verhalten wie vor der Änderung (Regression)

### Live-Schicht (Pflichtschritt nach dem Prod-Deploy, Produktion)

Staging hat keinen Eingangsweg: der Journal-Poll läuft außerhalb der Produktion nur als
Trockenlauf (kein Befehl, kein Versand), die Dienstnummer ist die Prod-Nummer, und Staging darf
das Prod-Journal nie verarbeiten (Adversary F010). AC-1 wird deshalb wie der Premium-Dialog
(`tests/tdd/test_premium_sms_empfang_live.py`, AC-27) **nach dem Prod-Deploy gegen Produktion**
nachgewiesen: `tests/e2e/test_3652_sms_eingang_live.py` (Opt-in `GZ_SMS_LIVE_DIALOG=1`, Nummern
und Zugänge nur aus der Umgebung). Der Test trägt die zweite seven.io-Nummer nur für seine Dauer
über die echten Wege (`PUT /api/auth/profile`, Code aus dem Journal, `POST /api/auth/sms/verify`)
als bestätigte Handynummer des Prod-Prüfkontos ein und räumt sie im `finally` wieder aus
(`sms_to` leer; Go räumt Bestätigung und Code mit ab). Vorbedingung: Prüfkonto im SMS-Tarif mit
aktivem Trip und ohne eigene Handynummer, sonst Abbruch vor jeder Änderung. Wechselwirkung: die
zweite Nummer ist zugleich die Garmin-Rückadresse des PO-Kontos; solange sie bestätigte
Handynummer ist, schlägt sie die Garmin-Zuordnung (AC-4), deshalb nie parallel zum
Premium-Dialog. Bekannte Falle InfoSMS (#2417): bleibt der Absender im Ausgangsjournal nicht
erhalten, bricht der Test mit Befund ab. Befehle gelten nur durch den echten Kanal-Eingang als
fertig. AC-12 bleibt im Kern nachgewiesen (Staging-Absender nie die Prod-Nummer).

## Acceptance Criteria

- **AC-1:** Given Nutzerin A hat im SMS-Tarif ihre Handynummer bestätigt / When sie von dieser Nummer „status" an die Dienstnummer schickt / Then bekommt sie innerhalb der Poll-Zeit eine Antwort-SMS mit dem Status ihrer eigenen Trips.
  - Test: `tests/e2e/test_3652_sms_eingang_live.py` — echter Eingang über die zweite seven.io-Nummer gegen PRODUKTION als Pflichtschritt nach dem Prod-Deploy (Staging hat keinen Eingangsweg, F010), Antwort kommt auf derselben Nummer an; Nummer nur für die Testdauer bestätigt, danach ausgetragen

- **AC-2:** Given Nutzerin A und Nutzer B haben je eine eigene bestätigte Nummer / When A „pause 2d" schickt / Then ist nur A pausiert, die Antwort geht nur an A's Nummer und B's Konto bleibt unverändert.
  - Test: Zwei-Nutzer-Test mit zwei Konten im temporären Datenbaum, Zustand und gesendete SMS beider Konten geprüft

- **AC-3:** Given zwei Konten tragen dieselbe bestätigte Handynummer / When von dieser Nummer ein Befehl eintrifft / Then wird kein Befehl ausgeführt, keine SMS gesendet und nur eine Warnung mit maskierter Nummer ins Log geschrieben.
  - Test: Kollisions-Fixture, Zustand beider Konten byte-gleich, kein ausgehender Versand

- **AC-4:** Given Nummer N ist bei Konto A die bestätigte Handynummer und bei Konto B die gelernte Garmin-Adresse / When von N ein Befehl eintrifft / Then wird er Konto A zugeordnet, B wird nicht berührt und die Antwort kommt als normale SMS.
  - Test: Doppelrollen-Fixture mit zwei Konten

- **AC-5:** Given Konto A sendet von seiner bestätigten Handynummer eine Nachricht mit gültigem Verknüpfungscode / When der Eingang sie verarbeitet / Then wird die Handynummer nicht als Garmin-Rückadresse gelernt (409 `verified_phone`) und A's bisherige Rückadresse bleibt erhalten.
  - Test: Go-Test mit Code-Nachricht von bestätigter Nummer, Konto vorher/nachher verglichen

- **AC-6:** Given ein Standard-Konto hat heute schon 10 Befehls-Antworten per SMS bekommen / When es einen 11. Befehl schickt / Then bleibt der 11. unbeantwortet, der 10. wurde noch beantwortet und das Alarm-Kontingent ist unverändert.
  - Test: Kontingent-Test mit Zählerdatei, 10. vs. 11. Antwort, Alarm-Zähler vorher/nachher

- **AC-7:** Given ein Premium-Konto / When es 15 Befehle sendet und einen 16. / Then werden 15 beantwortet und der 16. still verworfen; der Zähler `sms_reply` ist getrennt von Briefing- und Alarm-Zähler.
  - Test: Kontingent-Test mit Premium-Konto, Zähler `sms_reply` einzeln geprüft

- **AC-8:** Given ein Free-Konto mit bestätigter Handynummer / When es einen Befehl per SMS schickt / Then bekommt es keine Antwort-SMS und es entsteht keine Sendekosten.
  - Test: Free-Konto-Fixture, kein ausgehender Versand, Zähler `sms_reply` bleibt 0

- **AC-9:** Given eine SMS kommt von einer unbekannten Nummer (kein Konto) / When sie verarbeitet wird / Then geht keine SMS zurück und die Nachricht läuft wie bisher durch den Premium-Pfad (ohne Treffer wird sie verworfen).
  - Test: Fixture ohne passendes Konto, kein ausgehender Versand, Verhalten wie `test_inbound_sms_learn_rejection`

- **AC-10:** Given ein Nutzer schickt „hilfe" bzw. ein Kürzel-Befehl per SMS / When die Antwort gebaut wird / Then ist jede Antwort-SMS höchstens 153 Zeichen lang und weitere Inhalte kommen seitenweise auf Nachfrage.
  - Test: Längenprüfung an allen ausgehenden Teilen, Seitenfolge über echten Eingang

- **AC-11:** Given ein Nutzer bekommt ein Briefing, einen Alarm oder eine Befehlsantwort als normale SMS / When die SMS zugestellt wird / Then steht die Dienstnummer als Absender, auch bei Antwort-SMS, nie „Gregor".
  - Test: Absender am Transport-Seam für alle drei Arten; E2E-Empfang auf der zweiten Nummer zeigt die Dienstnummer

- **AC-12:** Given die Staging-Umgebung / When dort SMS versendet werden / Then nutzt sie nie die Prod-Dienstnummer als Absender und ihre Antworten landen nie im Prod-Journal.
  - Test: Staging-Konfiguration laden, Absender prüfen; Staging-Antwort erscheint nicht im Prod-Journal

- **AC-13:** Given die Antwort-SMS kann nicht gesendet werden (Transportfehler) / When der Versand scheitert / Then wird die Reservierung zurückgegeben und der Zähler `sms_reply` sinkt wieder auf den alten Stand.
  - Test: Transport-Seam wirft Fehler, Zähler vorher/nachher

- **AC-14:** Given Nutzer A hat eine bestätigte E-Mail-Adresse und Telegram verbunden / When A per SMS „pause 2d" schickt / Then bekommt A die SMS-Antwort sowie je eine Mitteilung per E-Mail und Telegram, deren Text den Kanal SMS nennt (DE bzw. EN nach Nutzersprache); ein lesender Befehl löst keine Mitteilung aus.
  - Test: zwei Konten, Mitteilungen nur beim eigenen Konto, Text DE/EN aus dem Katalog

- **AC-15:** Given ein Garmin-Gerät eines Premium-Kontos / When es wie bisher eine Nachricht oder einen Verknüpfungscode schickt / Then verhält sich der Premium-Pfad unverändert: Lernen, Befehl, Antwort per Premium-SMS und Antwort-Zähler `premium_sms_reply`.
  - Test: bestehende Tests `test_inbound_sms_reply_learning`, `test_premium_sms_kommandopfad`, `test_premium_sms_rueckkanal_haertung` bleiben grün

## Definition of Done

- AC-1 bis AC-15 durch benannte Kern-Tests grün (Python und Go), jeder vor der Umsetzung nachweislich rot; bestehende Premium-SMS-Tests unverändert grün (Regression).
- Mandantentrennung mit zwei verschiedenen Nutzern geprüft (Zuordnung, Antwort, Zähler, Änderungsmitteilung).
- Adversary mit Mutations-Gegenprobe (u. a. Kollision nicht mehr fail-closed, Go-Sperre entfernt, Zähler `sms_reply` auf Alarm-Zähler umgebogen, Absender zurück auf Name) ohne offenes Finding.
- Staging: echter Eingang über die zweite seven.io-Nummer, Befehl beantwortet per SMS von der Dienstnummer; Staging-Antworten erreichen nie das Prod-Journal.
- Prod-Deploy mit geprüfter/entfernter Absender-Einstellung, Selftest Exit 0; Funktionen-Seite und Konto-Anzeige folgen in #3653.

## Known Limitations

- Die Absendernummer ist fälschbar; Schutz ist die Änderungsmitteilung (ADR-0116), kein PIN.
- Die Anzeige der SMS-Antworten im Konto und auf der Funktionen-Seite folgt in #3653; bis dahin ist
  das Kontingent nur serverseitig sichtbar.
- Diese Spec ändert den Absender aller normalen SMS (sichtbare Umstellung beim Empfänger).

## Risiken, Rollback, Betrieb

- **Risiken:** falsche Zuordnung (Mitigation: nur bestätigte Nummer, Kollision fail-closed, Zwei-Nutzer-Tests);
  Kosten (Mitigation: Kontingent, stilles Verwerfen); Absender-Umstellung; Wechselwirkung mit Premium-Lernen
  (Mitigation: Zuordnung davor, Go-Sperre); Go-Sperre darf nie ohne den Eingang live sein, deshalb
  ein Workflow.
- **Rollback:** Auslieferung zurücknehmen genügt; Zählerdatei behält das zusätzliche Feld
  `sms_reply` unschädlich (alte Dateien bleiben lesbar); Absender fällt auf den vorherigen
  Wert zurück, wenn `GZ_SMS_FROM` wieder gesetzt wird.
- **Betriebshinweis (Deploy):** Prod-Wert `GZ_SMS_FROM` in `/etc/gregor/mail-prod.env` prüfen und
  entfernen bzw. auf die Dienstnummer setzen, sonst überschreibt er die neue Vorgabe; Staging-Env
  darf die Prod-Dienstnummer nicht enthalten.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** ADR-0095, ADR-0049, ADR-0116 (keine Änderung); neues ADR kommt mit #3653
- **Rationale:** Der Eingang setzt bestehende Entscheidungen zu Kanal-Parität, Dienstnummer und
  Zuordnung um; die zusammenfassende Entscheidung wird in #3653 als ADR festgehalten.

## Changelog

- 2026-12-01: Initial spec created (Issue #3652)
- 2026-12-01: Nach Adversary (F009, F010): erschöpftes Antwort-Kontingent = Befehl wirkt, nur
  Antwort entfällt; AC-1-Nachweis als Live-Dialog gegen Produktion nach dem Prod-Deploy
  (`tests/e2e/test_3652_sms_eingang_live.py`) statt Staging. Hinweis: Tabelle „Affected Files“
  und „Definition of Done“ (Zeile Staging) nennen noch Staging — eingefroren, beim nächsten
  Spec-Durchgang angleichen.
