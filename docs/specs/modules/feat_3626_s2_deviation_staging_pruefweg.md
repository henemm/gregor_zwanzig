---
entity_id: feat_3626_s2_deviation_staging_pruefweg
type: feature
issue: 3626
epic: 3585
created: 2026-12-01
updated: 2026-12-01
status: draft
version: "1.0"
tags: [issue-3585, issue-3626, mail-validatoren, abweichungs-alarm, staging, e2e-verify, scheibe-2]
workflow: feat-3626-deviation-staging
---

# Scheibe S2: Abweichungs-Alarm auf Staging auslösen und prüfen

## Approval

- [ ] Approved

## Purpose

Der Prüfer `deviation_alert_mail_validator.py` (S1, #3625) ist geliefert, aber es gibt keinen Weg, auf Staging gezielt einen Abweichungs-Alarm auszulösen und gegen die gespeicherte Einstellung zu prüfen. Diese Scheibe baut zwei Wege: den echten Staging-Weg (`staging_mail_pruefen.py --typ deviation`, Auslösen über den Test-Alarm #3441 mit der Sitzung eines Wegwerf-Nutzers, für Trip und Orts-Vergleich) und den synthetischen Gate-Weg (`send_gate_test_mails.py --only deviation`, feste Fixtures). Dazu kommen ein Abschnitt in `/e2e-verify` und die Zuordnung in `mail_validators.md`. Scheibe S2 des Epics #3585 (Issue #3626).

## Source

- **File:** `.claude/tools/staging_mail_pruefen.py` (MODIFY), `scripts/send_gate_test_mails.py` (MODIFY)
- **Identifier:** `main`, `_VALIDATOREN`, `baue_validator_aufruf`, `echter_validator_runner`, `MailApi.sende_testalarm` (neu); `send_gate_test_mails.main`, neue Funktion für `--only deviation`
- Ausgelöst wird `POST /api/briefings/{id}/test-alert?kind=route|vergleich` (`api/routers/briefings_test_alert.py`, Go-Route `internal/router/router.go:401`), geprüft wird mit dem unveränderten S1-Prüfer.

> Schicht: Werkzeug (`.claude/tools/`, `scripts/`, `tests/`, `docs/`, `.claude/commands/`). Kein Produktcode in `api/`, `src/`, `internal/`, `frontend/`, kein Renderer (Renderer-Commit-Gate wird nicht ausgelöst), Prüfer und Gate-Konfiguration unverändert.

> Querschnitt: Trip und Orts-Vergleich laufen über denselben Weg mit `kind=route|vergleich` und denselben Prüfer (`--kontext trip|vergleich`), kein Pendant-Doppel. Mandantentrennung: Auslösen nur mit der Sitzung des Wegwerf-Nutzers über die Go-API, `user_id` kommt aus der Anmeldung, nie `"default"` (der Weg über Kern-Port 8001 mit frei wählbarer `user_id` wird bewusst nicht genutzt). Kanäle: geprüft wird nur die E-Mail; die Kanalmenge des Test-Alarms bleibt unverändert, Telegram, SMS und Premium-SMS sind nicht Gegenstand (spätere Scheiben bzw. #3090).

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `.claude/tools/staging_mail_pruefen.py` | MODIFY | `--typ deviation\|deviation-trip\|deviation-compare`; `MailApi.sende_testalarm` über Go-API mit Sitzung; Prüfer-Eintrag mit `--konfig` und `--kontext`; Runner erhält Mailtyp ohne `--mail-type` im Prüfer-Aufruf |
| `scripts/send_gate_test_mails.py` | MODIFY | `--only deviation` (de/en), synthetischer Trip- und Vergleichs-Alarm über den echten Alarmweg, Ausgabe der Prüfaufrufe |
| `tests/fixtures/deviation_gate/trip.json` | CREATE | feste Soll-Einstellung Trip (Sende- und Prüferseite) |
| `tests/fixtures/deviation_gate/vergleich.json` | CREATE | feste Soll-Einstellung Orts-Vergleich |
| `tests/tdd/test_3626_deviation_staging_pruefweg.py` | CREATE | Kern-Tests Staging-Werkzeug mit injiziertem Transport/Runner |
| `tests/tdd/test_3626_deviation_gate_testmails.py` | CREATE | Kern-Tests Gate-Weg, Prüfer-Bestehen und Gegenprobe ohne Netz |
| `.claude/commands/e2e-verify.md` | MODIFY | Abschnitt „Abweichungs-Alarm“ |
| `docs/reference/mail_validators.md` | MODIFY | Zuordnung `deviation-alert` zu Sendewegen |

## Estimated Scope

- **LoC:** Werkzeuge ca. +200, Fixtures ca. +60 (zählen nicht), Tests ca. +250, Doku ca. +50. Liegt `workflow.py status` über 250, wird `loc_limit_override` nach Messung begründet gesetzt.
- **Files:** 8 (4 CREATE, 4 MODIFY)
- **Effort:** medium

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `.claude/hooks/deviation_alert_mail_validator.py` (S1, #3625) | module | unveränderter Prüfer; Argumente `--konfig` (Pflicht), `--kontext trip\|vergleich`, `--lang`, `--to-contains`, `--subject-contains`, `--eml`; kein `--mail-type` |
| `.claude/tools/staging_mail_pruefen.py` | module | Wegwerf-Nutzer, `MailApi`, `_fahre_pfad`, `_pruefe_mail`, `echter_validator_runner`, Exit-Logik |
| `.claude/tools/staging_befehl_pruefen.py` | module | `StagingApi`, IMAP-Helfer, `baue_trip` |
| `api/routers/briefings_test_alert.py`, `src/services/alert_test_service.py` (#3441) | module | Test-Alarm-Endpunkt, Kanalmenge, `[TEST]`-Betreff |
| `src/services/notification_service.py` | module | `send_deviation_alert`, `send_multi_location_deviation_alert` (nur aufgerufen) |
| `src/services/alert_channels.py` | module | Erbe: E-Mail ist Alarm-Kanal bei neuem Trip/Vergleich (kein Kanal-Setzen nötig) |
| `scripts/staging_e2e_user_en.py` (#2681) | script | fester Nutzer `en`, nie gelöscht |
| `feat_3585_s1_deviation_alert_validator`, `feat_3441_test_alarm`, `fix_2774_staging_mailweg` | Spec | Prüfer, Endpunkt, Werkzeug-Muster |
| `tests/tdd/test_staging_mail_pruefweg.py` | Test | Muster injizierter Transport/Runner |
| Staging-`.env` (`GZ_CORE_SHARED_SECRET`, `GZ_AUTH_*`, `GZ_TEST_IMAP_*`, `GZ_E2E_EN_*`) | Config | Zugang; Werte nie ausgeben |

## Implementation Details

**Staging-Werkzeug.** Neue `--typ`-Werte: `deviation` (Trip und Vergleich nacheinander), `deviation-trip`, `deviation-compare`; `trip|compare|beide` bleiben unverändert. Je Pfad: Wegwerf-Nutzer (de) bzw. fester Nutzer `en` (en) anmelden, Objekt anlegen (Trip mit Etappen ab heute; Vergleich mit Orten `GZM <tag> Ort n` und Preset), dann `MailApi.sende_testalarm(kind, id)` mit der Sitzung dieses Nutzers über die Go-API (`kind=route` bzw. `vergleich`). Enthält `sent_channels` der Antwort kein `email` (z. B. `keine_alarm_kanaele`, Mengenbremse, Fehler), endet der Lauf mit Exit 1 (Versand abgelehnt) ohne Prüferlauf. Sonst wartet der Runner im IMAP-Postfach auf eine Mail mit Tag-Marker im Betreff und `X-GZ-Mail-Type: deviation-alert`. Der Mailtyp kommt nicht mehr aus `--mail-type` im Prüfer-Argv, sondern aus dem Tabelleneintrag (Runner-Parameter), weil der Prüfer `--mail-type` ablehnt. Der Prüfer läuft unverändert mit dem frisch per GET gelesenen gespeicherten Objekt als `--konfig` (privater Ordner 0700, immer, auch ohne die Option `--konfig` des Werkzeugs), `--kontext trip|vergleich`, `--to-contains +<tag>@` (de) bzw. `--lang en --to-contains +en@` (en). Aufräumen im `finally` (bei `en` nur selbst angelegte Objekte). Exit 0/1/2 nach `bestimme_exit`, Bedeutung unverändert.

**Gate-Weg.** `send_gate_test_mails.py --only deviation` liest `tests/fixtures/deviation_gate/trip.json` und `vergleich.json`, baut daraus Trip und Vergleichsdaten, ruft `send_deviation_alert` bzw. `send_multi_location_deviation_alert` mit `Settings.for_testing()` auf, setzt einen Token in den Betreff und druckt `Token fuer diesen Lauf: …` sowie je Fall den fertigen Prüfaufruf mit `--konfig <fixture>`, `--kontext`, `--subject-contains <token>` und `--lang`. Die Fixtures sind die einzige Soll-Quelle für Sende- und Prüferseite (kein Import aus Produktlisten). `--lang en` bleibt hinter der Herkunftssperre (#2813). `deviation` steht nicht im Standardlauf ohne `--only`.

**Kern-Tests.** Muster `test_staging_mail_pruefweg.py`: injizierter Transport und Runner, kein Mock-Theater. Für „Prüfer besteht“ wird die gerenderte Alarm-Mail des Gate-Bausteins in einer Mail-Senke aufgefangen, als `.eml` abgelegt und vom echten S1-Prüfer per `--eml` mit der Fixture als `--konfig` geprüft (kein Netz). Gegenprobe: dieselbe Mail gegen eine verfälschte Einstellung (z. B. Form einer Metrik gewechselt) ⇒ Exit 1.

**Doku.** `/e2e-verify` bekommt einen Abschnitt „Abweichungs-Alarm“ (Hauptweg Staging-Werkzeug, Gate-Weg, Exit-Codes, Hinweis auf Mengenbremse und Wegwerf-Nutzer); `mail_validators.md` ordnet `deviation-alert` den beiden Sendewegen zu.

## Expected Behavior

- **Input:** `--typ deviation|deviation-trip|deviation-compare [--lang de|en] [--timeout N] [--ohne-cleanup]` bzw. `--only deviation [--lang de|en]`.
- **Output:** Exit 0 nur, wenn der S1-Prüfer an der echt zugestellten Mail „E2E bestanden“ meldet; Exit 1 bei Prüfer-Fehlschlag, abgelehntem Versand oder fehlender Mail; Exit 2 bei ungültigem Aufruf bzw. Umgebung. Gate-Weg gibt Token und Prüfaufrufe aus.
- **Side effects:** Staging: Wegwerf-Nutzer, Objekte und Test-Alarm-Mails, im `finally` entfernt. Kein Eingriff in Daten bestehender Nutzer.

## Acceptance Criteria

- **AC-1:** Given das Staging-Werkzeug mit injiziertem Transport / When `--typ deviation`, `deviation-trip` oder `deviation-compare` gewählt wird / Then läuft Trip und Vergleich, nur Trip bzw. nur Vergleich, und die bisherigen Werte `trip`, `compare` und `beide` verhalten sich unverändert.
  - Test: je `--typ` die Reihenfolge der Pfade und der Prüfer-Aufrufe am injizierten Runner prüfen; Bestandstests von `test_staging_mail_pruefweg.py` bleiben grün.
- **AC-2:** Given ein frischer Wegwerf-Nutzer mit angelegtem Trip bzw. Vergleich / When der Test-Alarm ausgelöst wird / Then geschieht das über die Go-API mit `kind=route` bzw. `kind=vergleich` und der Sitzung dieses Nutzers, nie am Kern vorbei und nie mit `user_id` `default`.
  - Test: am injizierten Transport Pfad, `kind` und Sitzungs-Kopf der Anfrage prüfen; Zwei-Nutzer-Lauf: zweiter Nutzer löst nur mit eigener Sitzung aus, die Anfrage trägt nie die Kennung des anderen oder `default`.
- **AC-3:** Given die Antwort des Test-Alarms nennt `email` nicht in `sent_channels` (etwa `keine_alarm_kanaele` oder Ablehnung) / When das Werkzeug weiterläuft / Then endet es mit Exit 1 und der Meldung „Versand abgelehnt“, ohne dass der Prüfer gestartet wird.
  - Test: Transport liefert Antwort ohne `email`; Exit 1, Runner wird nie aufgerufen, Aufräumen lief trotzdem.
- **AC-4:** Given der Test-Alarm wurde mit `email` angenommen / When der Runner das Postfach liest / Then nimmt er nur eine Mail, deren Betreff den Marker `GZM <tag>` enthält (Trip: Trip-Name; Vergleich: Ortsnamen `GZM <tag> Ort n`, nie der Preset-Name `GZM <tag> Vergleich`), und `X-GZ-Mail-Type: deviation-alert`, und trifft keine solche Mail innerhalb der Wartezeit ein, endet der Lauf mit Exit 1.
  - Test: injizierte IMAP-Fabrik mit fremder Mail, Mail ohne Tag und Mail mit passendem Tag; nur die letzte wird geprüft, ohne passende Mail Exit 1.
- **AC-5:** Given eine zugestellte Alarm-Mail / When der Prüfer aufgerufen wird / Then enthält der Aufruf immer das frisch gelesene gespeicherte Objekt als `--konfig`, `--kontext trip` bzw. `vergleich` und `--to-contains +<tag>@` (de) bzw. `--lang en --to-contains +en@` (en), aber niemals `--mail-type` und niemals `--orte` (der Prüfer kennt beide nicht; im Abweichungs-Pfad wird keine `orte.json` geschrieben), und `--subject-contains` ist der Marker `GZM <tag>`.
  - Test: Argv des Prüfer-Aufrufs für Trip und Vergleich, de und en prüfen; `--konfig` zeigt auf eine Datei in privatem Ordner (0700) mit dem gespeicherten Objekt.
- **AC-6:** Given ein Lauf endet erfolgreich, mit Prüfer-Fehlschlag oder durch eine Ausnahme / When das Werkzeug beendet / Then sind Wegwerf-Nutzer samt Objekten gelöscht; beim festen Nutzer `en` werden nur selbst angelegte Objekte gelöscht und der Nutzer nie. Die Exit-Codes bleiben 0 (bestanden), 1 (Prüfung fehlgeschlagen), 2 (Aufruf/Umgebung).
  - Test: drei Läufe (grün, Prüfer rot, Ausnahme im Runner): Löschaufrufe am Transport vorhanden, `en` ohne Nutzer-Löschung, Exit-Codes je Lauf.
- **AC-7:** Given `send_gate_test_mails.py --only deviation` (de oder en) / When es läuft / Then wird je ein synthetischer Trip- und Vergleichs-Abweichungs-Alarm über `send_deviation_alert` bzw. `send_multi_location_deviation_alert` mit `Settings.for_testing()` aus den festen Fixture-JSONs versendet, der Token steht im Betreff, und ausgegeben werden die fertigen Prüfaufrufe mit `--konfig <fixture>` und `--kontext`.
  - Test: Lauf mit Mail-Senke; Betreff trägt den Token, ausgegebene Aufrufe verweisen auf die Fixtures unter `tests/fixtures/deviation_gate/`, Sprache de und en.
- **AC-8:** Given `--lang en` ohne Staging-Checkout, bzw. ein Lauf ohne `--only` / When das Skript startet / Then bleibt die Herkunftssperre für `en` bestehen und der Standardlauf sendet keinen Abweichungs-Alarm.
  - Test: bestehende Herkunftssperre-Tests grün; Standardlauf-Auswahl enthält `deviation` nicht.
- **AC-9:** Given die gerenderte Alarm-Mail des Gate-Bausteins / When der echte S1-Prüfer sie per `--eml` mit der Fixture als `--konfig` prüft / Then besteht sie mit Exit 0 (Trip und Vergleich, de und en), und dieselbe Mail gegen eine verfälschte Einstellung endet mit Exit 1.
  - Test: Kern-Test ohne Netz mit Prüfer als Unterprozess; Verfälschung per String-Ersetzung an der Fixture-Kopie (Mutations-Gegenprobe).
- **AC-10:** Given die Doku / When `/e2e-verify` und `mail_validators.md` gelesen werden / Then beschreibt `/e2e-verify` den Abschnitt „Abweichungs-Alarm“ (Staging-Werkzeug als Hauptweg, Gate-Weg, Exit-Codes) und `mail_validators.md` ordnet `deviation-alert` beiden Sendewegen zu.
  - Test: Doku-Abgleich als `# doc-compliance-test` (kein Verhaltensnachweis); der Verhaltensnachweis ist der Live-Lauf in `/e2e-verify` an echt zugestellter Staging-Mail.

## Test Plan

### Automated Tests (TDD RED)

Rot-Nachweis aus Nutzersicht: heute lehnt das Werkzeug `--typ deviation` ab (argparse) und `--only deviation` ist unbekannt; es gibt keinen Weg, einen Abweichungs-Alarm zu erzeugen und zu prüfen.

- [ ] Test 1: GIVEN injizierter Transport WHEN die drei neuen `--typ` THEN richtige Pfade, alte unverändert (AC-1)
- [ ] Test 2: GIVEN zwei Wegwerf-Nutzer WHEN Test-Alarm THEN Go-Pfad, `kind`, eigene Sitzung, nie `default` (AC-2)
- [ ] Test 3: GIVEN Antwort ohne `email` WHEN Lauf THEN Exit 1, kein Prüferlauf (AC-3)
- [ ] Test 4: GIVEN fremde und passende Mails WHEN Runner THEN nur Marker `GZM <tag>` plus `deviation-alert`, Vergleich nicht mit Preset-Namen (AC-4)
- [ ] Test 5: GIVEN Trip/Vergleich, de/en WHEN Prüfer-Aufruf THEN `--konfig`, `--kontext`, To-Filter, Marker `GZM <tag>`, kein `--mail-type`, kein `--orte` (AC-5)
- [ ] Test 6: GIVEN grüner, roter und abgebrochener Lauf WHEN Ende THEN Aufräumen und Exit-Codes (AC-6)
- [ ] Test 7: GIVEN `--only deviation` WHEN Lauf mit Mail-Senke THEN Token, Fixtures, Prüfaufrufe (AC-7)
- [ ] Test 8: GIVEN Herkunftssperre und Standardlauf WHEN Start THEN unverändert (AC-8)
- [ ] Test 9: GIVEN Gate-Mail WHEN S1-Prüfer THEN Exit 0, verfälschte Einstellung Exit 1 (AC-9)
- [ ] Test 10: GIVEN Doku WHEN Abgleich THEN Abschnitt und Zuordnung vorhanden, `# doc-compliance-test` (AC-10)

Adversary und Mutations-Gegenprobe sind Pflicht (z. B. Kanalprüfung `email` entfernen, `--kontext` weglassen, Go-Weg durch Kern-Weg ersetzen, `--mail-type` wieder anhängen). Live-Nachweis: `staging_mail_pruefen.py --typ deviation` in `/e2e-verify` an echt zugestellter Staging-Mail, de und en.

## Definition of Done

- Neue Tests rot vor, grün nach der Änderung (rot nachgewiesen: heute kennt das Staging-Werkzeug kein `--typ deviation*` und das Gate-Skript kein `--only deviation`); alle Bestandstests der betroffenen Dateien grün, insbesondere `trip|compare|beide` und die bisherigen `--only`-Werte.
- AC-1 bis AC-10 je durch einen Test belegt; Adversary mit Mutations-Gegenprobe bestanden, jede unbemerkte Verfälschung als Finding behoben oder mit Issue-Nummer geführt.
- Live-Nachweis in `/e2e-verify`: `staging_mail_pruefen.py --typ deviation` (de und en) und `send_gate_test_mails.py --only deviation` mit Prüfer Exit 0 an echt zugestellter Staging-Mail.
- Kein Produktcode, kein Prüfer-Umbau, keine Gate-Konfiguration geändert; keine Schritte mit menschlicher Sperre (override).

## Known Limitations

- Der Test-Alarm trägt `[TEST]` im Betreff und deterministische Kopfzeilenwerte (1,2-fache Schwelle); die Stundenwerte stammen aus der Live-Reihe und werden vom Prüfer nur auf Form und Struktur geprüft (Grenze des S1-Prüfers).
- Der Staging-Weg hängt an Forecast-Kontingent (`ForecastBudgetGate` MANUAL) und Mengenbremse der Go-Route; ein Wegwerf-Nutzer je Lauf trifft die Bremse nicht, Dauerwiederholung am selben Nutzer schon.
- Der Vergleichs-Betreff trägt Ortsnamen statt Preset-Namen; Marker für beide Abweichungs-Pfade ist deshalb `GZM <tag>` (nicht der Preset-Name, den die bestehenden Compare-Pfade nutzen).
- Nur E-Mail wird geprüft. Renderer-Gate (S3, #3627) und Radar-/Warn-Mail (S4, #3628) sind ausdrücklich nicht Teil dieser Scheibe; ebenso keine Änderung am Prüfer, an Produktcode oder Gate-Konfiguration.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** reine Werkzeugerweiterung nach bestehendem Muster (#2774); Auslösen über die Go-API (Variante A) statt Kern-Direktweg, damit Anmeldung und Mandantentrennung mitgeprüft werden; keine Entscheidungsfläche ändert sich.

## Changelog

- 2026-12-01: Initial spec created (Workflow feat-3626-deviation-staging, Issue #3626, Epic #3585).
