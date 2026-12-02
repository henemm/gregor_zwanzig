---
entity_id: feat_3628_s4_radar_warn_mail_soll
type: feature
issue: 3628
issues: [3628, 3716]
epic: 3585
created: 2026-12-02
updated: 2026-12-02
status: draft
version: "1.0"
tags: [issue-3585, issue-3628, issue-3716, mail-validatoren, renderer-gate, radar-alarm, amtliche-warnung, scheibe-4]
workflow: feat-3628-radar-warn-mail-soll
---

# Scheibe S4: Radar- und Warn-Mail gegen die Einstellung prüfen

## Approval

- [ ] Approved

## Purpose

Der Radar-Prüfer und der Warn-Mail-Prüfer prüfen heute nur die Struktur der echt zugestellten Mail. Ob die genannte Ruhezeit („höchstens einmal in …"), der Trip- oder Vergleichsname und die Ortsnamen zur Einstellung des Nutzers passen, prüft niemand. Diese Scheibe gibt beiden Prüfern einen optionalen Einstellungs-Abgleich mit einem von Hand geschriebenen Soll (T6, ADR-0127), lässt das Renderer-Gate nur noch Nachweise mit Abgleich gelten und baut die Staging-Testmails aus einer gemeinsamen Fixture-Einstellung. Dazu kommt die Reparatur zweier roter Staging-Tests (#3716, fehlender Kopf `X-GZ-Lang`). Scheibe S4 des Epics #3585 (Issues #3628 und #3716).

## Source

- **File:** `.claude/hooks/radar_alert_mail_validator.py` (MODIFY), `.claude/hooks/official_alert_mail_validator.py` (MODIFY), `.claude/hooks/renderer_mail_gate.py` (MODIFY), `scripts/send_gate_test_mails.py` (MODIFY)
- **Identifier:** `radar_alert_mail_validator.validate_message` und `main` (neu `--konfig`, `--kontext`), `official_alert_mail_validator.validate_message` und `main` (dito), `renderer_mail_gate._alert_log_ok`, `_radar_validator_log_ok`, `_official_validator_log_ok`, `_do_hook`; in `send_gate_test_mails.py` die Fälle `radar`, `radar-compare`, `official`, neu `official-compare`.
- Vorbild: `deviation_alert_mail_validator.py` (`--konfig`, `--kontext trip|vergleich`, Handtabelle, Exit 0/1/2) und `deviation_pruefaufruf` in `send_gate_test_mails.py`.

> Schicht: Werkzeug (`.claude/hooks/`, `scripts/`, `tests/`, `docs/`). Kein Produktcode in `api/`, `src/`, `internal/`, `frontend/`. Die Renderer und Versandwege (`radar_alert_service`, `compare_radar_alert`, `NotificationService`) werden nur benutzt, nicht geändert.

> Querschnitt: Trip/Vergleich-Pendant ist im Prüfer über `--kontext trip|vergleich` abgebildet (kein Frontend). Es werden keine Nutzerdaten bewegt, daher kein Zwei-Nutzer-Test; die Fixture trägt je einen Trip und einen Vergleich. Kanäle: betroffen ist nur der E-Mail-Prüfweg, Inhalt und Kanäle des Alarms bleiben unverändert. Zweisprachig: Soll-Tabelle und Tests decken DE und EN ab; Protokoll-Token werden nicht übersetzt.

> Bewusst nicht Teil dieser Scheibe: Ruhezeit 0 oder leer (Trip-Mail zeigt „2 Stunden", Vergleichs-Mail „0 Stunden"). Der Prüfer meldet dort „Soll nicht definiert (siehe #3720)"; die Produktfrage klärt das Folge-Issue #3720.

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `.claude/hooks/radar_alert_mail_validator.py` | MODIFY | `--konfig`, `--kontext`; Handtabelle Dauer und Namen (DE+EN); Log-Feld `einstellung_geprueft`; stderr-Hinweis ohne `--konfig` |
| `.claude/hooks/official_alert_mail_validator.py` | MODIFY | `--konfig`, `--kontext`; Handtabelle Betreff-Klammer, Fußzeile Zeile 1, Ortsnamen (DE+EN); Log-Feld `einstellung_geprueft` |
| `.claude/hooks/renderer_mail_gate.py` | MODIFY | `_alert_log_ok` bekommt Parameter `einstellung_pflicht`; Radar- und Warn-Nachweis zählen nur mit `einstellung_geprueft: true`; Fehlertext mit Abhilfe-Prüfaufruf |
| `scripts/send_gate_test_mails.py` | MODIFY | Fälle `radar`, `radar-compare`, `official` aus der Fixture über den echten Pfad; neuer Fall `official-compare`; Ausgabe des fertigen Prüfaufrufs |
| `tests/fixtures/alarm_soll/trip.json` | CREATE | `name`, `alert_cooldown_minutes: 90` |
| `tests/fixtures/alarm_soll/vergleich.json` | CREATE | `name`, `alert_cooldown_minutes: 120`, `location_ids`, `locations: [{id, name}]` |
| `tests/tdd/test_radar_warn_mail_einstellungs_abgleich.py` | CREATE | Prüfer gegen echt gerenderte Mails aus der Fixture, positiv und Verfälschungen, DE und EN |
| `tests/tdd/test_alarm_gate_abweichungs_nachweis.py` | MODIFY | Radar- und Warn-Nachweise in den Gate-Läufen tragen `einstellung_geprueft: true`; neue Gate-Fälle ohne/mit `false` |
| `tests/tdd/test_issue_830_radar_alert_validator.py` | MODIFY | #3716: beide Testmails (Zeilen ca. 194–268) erhalten `X-GZ-Lang: de` |
| `.claude/commands/e2e-verify.md` | MODIFY | Zeilen ca. 194/196: Prüfaufruf mit `--konfig`/`--kontext` (Ausgabe des Skripts) |
| `docs/reference/mail_validators.md` | MODIFY | §4 und §5: Einstellungs-Abgleich, Soll-Regeln, `einstellung_geprueft`, Gate-Pflicht |

## Estimated Scope

- **LoC:** Quellcode ca. +300/-30, Tests ca. +350, Doku ca. +40
- **Files:** 11 (3 CREATE, 8 MODIFY)
- **Effort:** high (Gate-Code, hohes Adversary-Risiko)

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `.claude/hooks/deviation_alert_mail_validator.py` (S1) | module | Vorbild für `--konfig`, `--kontext`, Exit-Konvention |
| `.claude/hooks/_validator_log.py`, `_e2e_paths.py`, `_mail_trust.py`, `_mail_lang.py` | module | Log-Ablage, Pfade, Vertrauensprüfung, Sprache aus `X-GZ-Lang` |
| `scripts/send_gate_test_mails.py` (S2, #3626) | script | Testmails und Prüfaufruf-Ausgabe |
| `fix_3627_alarm_gate_abweichung` (S3) | Spec | Gate-Nachweis-Logik `_alert_log_ok`, „No-Op ist kein Bestehen" |
| `src/services/radar_alert_service.py` (`_cooldown_display`, `cooldown_text`) | Produktcode (nur Aufruf) | Trip-Radar-Mail aus der Fixture auf dem echten Pfad |
| `src/services/compare_radar_alert.py` (`_format_cooldown_display`) | Produktcode (nur Aufruf) | Vergleichs-Radar-Mail |
| `src/services/notification_service.py` (`send_official_alert`, `send_multi_location_official_alert`) | Produktcode (nur Aufruf) | Warn-Mail Trip und Vergleich über den echten Versandpfad |
| `src/i18n/messages/{de,en}/alarm.json`, `mail.json`, `versand.json` | Katalog (nur lesen beim Abschreiben) | Wortlaute `alarm.dauer.*`, `alarm.radar.cooldown_praefix`, `mail.herkunft.amtliche_warnung`, `versand.kontext.ortsvergleich` |
| `tests/tdd/test_alarm_gate_abweichungs_nachweis.py`, `test_issue_830_radar_alert_validator.py` | Test | angepasste Bestandstests |

## Implementation Details

**Aufruf.** Beide Prüfer bekommen optional `--konfig <json>` und `--kontext trip|vergleich`. Ohne `--konfig` läuft die Strukturprüfung unverändert; stderr nennt „Einstellungs-Abgleich nicht geprüft", das Log trägt `einstellung_geprueft: false`. Mit `--konfig` läuft zusätzlich der Soll-Abgleich, das Log trägt `einstellung_geprueft: true`. Ein unlesbares Konfig-JSON oder ein fehlender Kontext bei gesetztem `--konfig` endet mit Exit 2.

**Soll als Handtabelle (T6).** Das Soll steht im Prüfer, nicht importiert aus `src/`; die Wortlaute sind aus den Katalogdateien abgeschrieben (Sprache aus `X-GZ-Lang`).

- Dauer: `alert_cooldown_minutes` ist Vielfaches von 60: DE „N Stunde" (N=1) oder „N Stunden", EN „N hour" oder „N hours"; sonst DE „N Minuten", EN „N minutes" (bei 1 Minute EN „1 minute"). Geprüft wird der Text unmittelbar nach dem Präfix (DE „höchstens einmal in", EN „at most once in"). Ruhezeit 0 oder fehlend: Exit 2 „Soll nicht definiert (siehe #3720)".
- Radar Trip: Betreff-Klammer gleich Trip-Name.
- Radar Vergleich: jedes Element der Betreff-Klammer ist ein Ort des Vergleichs (Namen aus `locations` der Fixture), und jeder genannte Ort steht an der Ortsposition im Body (bestehende Logik `_ortsname_treffer`).
- Warn-Mail Trip: Betreff-Klammer gleich Trip-Name; Fußzeile Zeile 1 gleich „{Trip-Name} · Amtliche Warnung" (EN „… · Official warning").
- Warn-Mail Vergleich: Betreff-Klammer gleich Vergleichsname; Fußzeile Zeile 1 gleich „Orte · Amtliche Warnung" (EN „Locations · Official warning"), ausdrücklich nicht der Vergleichsname (bestehende Regel #1241, die Fußzeile trägt fest den Kontext „Orte"); im Body genannte Ortsnamen sind Teilmenge der Orte des Vergleichs, mindestens einer ist genannt. Das Issue spricht vom Vergleichsnamen in der Fußzeile; dort steht er tatsächlich nur im Betreff, Soll folgt der geltenden Fußzeilen-Regel (Kommentar im Issue, keine stille Änderung).

**Gate.** `_alert_log_ok` bekommt `einstellung_pflicht`. `_radar_validator_log_ok` und `_official_validator_log_ok` setzen es auf wahr: ein Nachweis zählt dann nur, wenn zusätzlich zu `passed: true`, `workflow_id` und Frische die Zeile `einstellung_geprueft: true` im Log steht. Fehlendes oder falsches Feld blockt wie ein fehlender Nachweis (Exit 2). Der Abweichungs-Nachweis bleibt unverändert. Der Fehlertext für Radar und Warn-Mail nennt die Abhilfe: `scripts/send_gate_test_mails.py --only radar|radar-compare|official|official-compare`, dann den ausgegebenen Prüfaufruf mit `--konfig`, `--kontext`, `--subject-contains`. Die Pflicht gilt auch für den Warn-Nachweis, weil derselbe Mechanismus (`_alert_log_ok`) beide Nachweise führt und sonst ein Lauf ohne Abgleich die Warn-Mail-Änderung freigäbe (Grundsatz #1282 / #3627).

**Testmails.** Die Fixtures sind die einzige Quelle für Sende- und Prüferseite. `radar` und `radar-compare` bauen die Mail über `radar_alert_service._cooldown_display(trip)` bzw. `compare_radar_alert._format_cooldown_display(...)`; das harte `cooldown_display="2 Stunden"` entfällt. Der Trip-Wert 90 gibt „90 Minuten" (nicht die Vorgabe 120), der Vergleichs-Wert 120 den Stundenzweig. `official` nutzt weiter `send_official_alert`, `official-compare` neu `send_multi_location_official_alert`. Das Skript druckt je Fall den fertigen Prüfaufruf (Muster `deviation_pruefaufruf`).

**Tests (Kern-Schicht, ohne Netz).** Die Prüfer laufen als Unterprozess gegen echt gerenderte Mails (Renderer aus `src/` ist in den Tests erlaubt; der Prüfer importiert nicht aus `src/`). Je Regel ein positiver Fall und mindestens eine Verfälschung (falsche Dauer, Dauer an falscher Stelle, falscher Trip- oder Vergleichsname, fremder Ort, Vergleichsname in der Fußzeile), jeweils DE und EN. Gate-Läufe an einem temporären Git-Repo mit echten Nachweis-Dateien. Kein Mock-Theater. Adversary und Mutations-Gegenprobe sind Pflicht (String-Ersetzung mit externer Sicherung, nie `git checkout/stash/reset`).

**#3716.** Die zwei `-m staging`-Tests setzen `X-GZ-Lang: de` an beiden MIMEText-Testmails und laufen grün.

## Expected Behavior

- **Input:** Radar- oder Warn-Mail (`--eml` oder IMAP), optional Einstellung (`--konfig`) und Kontext.
- **Output:** Mit Einstellung Exit 0 nur, wenn Struktur und Soll stimmen; sonst Exit 1 mit Soll und Ist; ohne definierbares Soll Exit 2. Gate lässt Radar- und Warn-Änderungen nur mit Abgleich-Nachweis durch.
- **Side effects:** Log-Feld `einstellung_geprueft`; künftige Commits an Alarm-Renderern brauchen den Abgleich-Lauf gegen Staging.

## Acceptance Criteria

- **AC-1:** Given eine echt gerenderte Radar-Mail eines Trips mit Ruhezeit 90 Minuten (Fixture, DE und EN) / When der Radar-Prüfer mit `--konfig` und `--kontext trip` läuft / Then endet er mit Exit 0 und das Log trägt `einstellung_geprueft: true`.
  - Test: Prüfer als Unterprozess an der aus der Fixture gerenderten Mail; Exit-Code und Log-Feld, DE und EN.
- **AC-2:** Given dieselbe Radar-Mail / When die Dauer verfälscht wird (andere Zahl, Stunden statt Minuten, oder die richtige Dauer steht nicht unmittelbar nach „höchstens einmal in" bzw. „at most once in") / Then endet der Prüfer mit Exit 1 und nennt erwartete und gefundene Dauer.
  - Test: drei verfälschte Mails (falsche Zahl, falsche Einheit, Dauer an anderer Stelle), je Exit 1 und Meldung; DE und EN. Die volle Stunde (Vergleich, 120 Minuten) liefert „2 Stunden" bzw. „2 hours" und 60 Minuten „1 Stunde" bzw. „1 hour".
- **AC-3:** Given eine Radar-Mail eines Trips / When die Betreff-Klammer nicht dem Trip-Namen der Einstellung entspricht / Then endet der Prüfer mit Exit 1 und nennt Soll- und Ist-Namen.
  - Test: Mail mit fremdem Trip-Namen in der Klammer gegen die Fixture; Exit 1.
- **AC-4:** Given eine Radar-Mail eines Vergleichs mit den Orten der Fixture (DE und EN) / When der Prüfer mit `--kontext vergleich` läuft / Then besteht sie mit Exit 0; Given dieselbe Mail mit einem fremden Ort in der Betreff-Klammer oder einem Ort, der im Body nicht an der Ortsposition steht / Then endet er mit Exit 1 und nennt den Ort.
  - Test: positive Mail aus dem echten Vergleichs-Radar-Pfad und zwei Verfälschungen (fremder Ort, Ort fehlt im Body).
- **AC-5:** Given eine echt über `send_official_alert` gerenderte Warn-Mail eines Trips (DE und EN) / When der Warn-Prüfer mit `--konfig` und `--kontext trip` läuft / Then besteht sie mit Exit 0, Betreff-Klammer und Fußzeile Zeile 1 gleich „{Trip-Name} · Amtliche Warnung" bzw. „… · Official warning"; bei falschem Trip-Namen in Betreff oder Fußzeile endet der Prüfer mit Exit 1 und nennt die Stelle.
  - Test: positive Mail plus zwei Verfälschungen (Betreff, Fußzeile), DE und EN.
- **AC-6:** Given eine echt über `send_multi_location_official_alert` gerenderte Warn-Mail eines Vergleichs (DE und EN) / When der Prüfer mit `--kontext vergleich` läuft / Then besteht sie, wenn die Betreff-Klammer der Vergleichsname ist, Fußzeile Zeile 1 „Orte · Amtliche Warnung" bzw. „Locations · Official warning" lautet und mindestens ein im Body genannter Ort zu den Orten des Vergleichs gehört und kein fremder Ort genannt ist.
  - Test: positive Mail und Verfälschungen: Vergleichsname in der Fußzeile statt „Orte", fremder Ort im Body, falscher Vergleichsname im Betreff; je Exit 1.
- **AC-7:** Given Ruhezeit 0 oder fehlend in der Einstellung / When der Radar-Prüfer mit `--konfig` läuft / Then endet er mit Exit 2 und der Meldung „Soll nicht definiert (siehe #3720)", nicht mit Bestehen.
  - Test: Konfig mit `alert_cooldown_minutes: 0` und eine ohne das Feld; Exit 2 und Meldungstext.
- **AC-8:** Given eine gute Radar- bzw. Warn-Mail / When der Prüfer ohne `--konfig` läuft / Then verhält sich die Strukturprüfung unverändert (gültige Mail Exit 0, fehlerhafte Exit 1), stderr nennt „Einstellungs-Abgleich nicht geprüft" und das Log trägt `einstellung_geprueft: false`.
  - Test: Prüfer-Läufe ohne `--konfig` für beide Prüfer; Bestandstests der Struktur bleiben grün.
- **AC-9:** Given ein Alarm-Renderer (Radar-Muster) oder `official_alerts.py` ist gestaged und der jeweilige Nachweis ist frisch, bestanden und gehört zum aktiven Workflow, trägt aber `einstellung_geprueft: false` oder das Feld fehlt / When der Commit versucht wird / Then blockiert das Renderer-Gate mit Exit 2 und nennt als Abhilfe den Prüfaufruf aus `send_gate_test_mails.py` mit `--konfig`; mit `einstellung_geprueft: true` erlaubt es den Commit.
  - Test: echte Hook-Läufe an temporärem Git-Repo (Radar und Warn, je Feld fehlt, false, true); die Bestandsläufe in `test_alarm_gate_abweichungs_nachweis.py` tragen jetzt `true` und bleiben grün.
- **AC-10:** Given die Fixtures `tests/fixtures/alarm_soll/trip.json` und `vergleich.json` / When `send_gate_test_mails.py` die Fälle `radar`, `radar-compare`, `official` und `official-compare` aufbaut / Then stammen Namen, Orte und Ruhezeit aus der Fixture über den echten Versandpfad (kein hartes „2 Stunden"), und das Skript gibt den fertigen Prüfaufruf mit `--konfig`, `--kontext` und `--subject-contains` aus.
  - Test: Kern-Test, der die vom Skript gebauten Mails ohne Netz (Mail-Sink) an den Prüfer übergibt; Exit 0, und die Ruhezeit der Mail ändert sich, wenn die Fixture geändert wird.
- **AC-11:** Given der Prüfer und die Produktlisten (`cooldown_text`, Katalog, `build_origin_footer`) / When das Produkt-Soll im Testlauf verfälscht wird / Then bleibt das Prüfergebnis unverändert, weil das Soll nur aus der Handtabelle im Prüfer stammt (T6).
  - Test: Prüfer-Lauf mit im Testprozess verfälschten Produktfunktionen; Ergebnis gleich; zusätzlich enthält der Prüfer keinen Import aus `src/`.
- **AC-12:** Given die zwei Staging-Tests aus #3716 / When die Testmails den Kopf `X-GZ-Lang: de` tragen / Then laufen `test_ac2_validator_exit1_for_missing_segment_label` und `test_ac2_validator_exit0_for_valid_radar_alert_mail` mit `-m staging` grün.
  - Test: Lauf beider Tests mit `-m staging`; Exit 1 bei fehlendem Segment-Label, Exit 0 bei gültiger Mail.

## Test Plan

### Automated Tests (TDD RED)

Rot-Nachweis aus Werkzeugsicht: heute besteht eine Radar-Mail mit beliebiger Dauer und beliebigem Namen, `--konfig` ist unbekannt, und das Gate akzeptiert Nachweise ohne Abgleich.

- [ ] Test 1: GIVEN Radar-Mail Trip aus Fixture WHEN Prüfer mit `--konfig` THEN Exit 0, Log `true` (AC-1)
- [ ] Test 2: GIVEN verfälschte Dauer (Zahl, Einheit, Position) WHEN Prüfer THEN Exit 1 (AC-2)
- [ ] Test 3: GIVEN falscher Trip-Name in der Betreff-Klammer WHEN Prüfer THEN Exit 1 (AC-3)
- [ ] Test 4: GIVEN Vergleichs-Radar-Mail, fremder Ort oder Ort nicht im Body WHEN Prüfer THEN Exit 1 (AC-4)
- [ ] Test 5: GIVEN Warn-Mail Trip, falscher Name in Betreff oder Fußzeile WHEN Prüfer THEN Exit 1 (AC-5)
- [ ] Test 6: GIVEN Warn-Mail Vergleich, Vergleichsname in Fußzeile oder fremder Ort WHEN Prüfer THEN Exit 1 (AC-6)
- [ ] Test 7: GIVEN Ruhezeit 0 oder fehlend WHEN Prüfer THEN Exit 2 (AC-7)
- [ ] Test 8: GIVEN Lauf ohne `--konfig` WHEN Prüfer THEN Struktur unverändert, Log `false`, stderr-Hinweis (AC-8)
- [ ] Test 9: GIVEN Nachweis ohne oder mit `einstellung_geprueft: false` WHEN Gate THEN Exit 2; mit `true` Exit 0 (AC-9)
- [ ] Test 10: GIVEN Fixture-Änderung WHEN Testmails gebaut THEN Mail folgt der Fixture (AC-10)
- [ ] Test 11: GIVEN verfälschtes Produkt-Soll WHEN Prüfer THEN Ergebnis unverändert (AC-11)
- [ ] Test 12: GIVEN `X-GZ-Lang: de` an den Testmails WHEN beide Staging-Tests THEN grün (AC-12)

Alle Mails DE und EN; Adversary mit Mutations-Gegenprobe (z. B. Dauer-Vergleich entfernen, `einstellung_geprueft`-Prüfung im Gate entfernen, Fußzeilen-Soll auf Vergleichsname umdrehen).

## Definition of Done

- Neue Tests rot vor, grün nach der Änderung; angepasste Gate-Tests und alle Bestandstests der beiden Prüfer grün.
- AC-1 bis AC-12 je durch einen Test belegt; Adversary mit Mutations-Gegenprobe bestanden.
- `/e2e-verify`-Befehl und `mail_validators.md` §4/§5 nachgezogen; Issue-Kommentar zur Fußzeilen-Abweichung (Vergleichsname nur im Betreff) und Folge-Issue #3720 verlinkt.
- Nachweis: Werkzeug-Änderung; Kern-Schicht lokal, einmaliger Staging-Lauf der vier Fälle mit dem ausgegebenen Prüfaufruf.

## Known Limitations

- Ruhezeit 0 oder leer ist nicht definiert (Exit 2); die Produktfrage klärt #3720.
- Ohne `--konfig` bleibt der Prüfer zahnlos, das Gate akzeptiert den Lauf dann aber nicht mehr als Nachweis.
- Künftige Commits an Radar- und Warn-Renderern werden aufwendiger: Staging-Lauf mit Einstellung.
- Das Soll stammt nur aus der Fixture-Einstellung; eine abweichende Nutzer-Einstellung wird nur geprüft, wenn ihre JSON übergeben wird.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine (folgt ADR-0127 und T6)
- **Rationale:** Werkzeug-Detail in bestehender Linie (Handtabelle statt Import aus dem Produkt, Grundsatz „No-Op ist kein Bestehen" #1282/#3627); Variante B (optionales `--konfig`, Gate verlangt den Abgleich) hält Altaufrufer lauffähig und macht den Nachweisweg trotzdem streng.

## Changelog

- 2026-12-02: Testdatei umbenannt (Testnamen-Regel #1196, keine Issue-Nummer im Dateinamen).
- 2026-12-02: Initial spec created (Workflow feat-3628-radar-warn-mail-soll, Issues #3628 und #3716, Epic #3585).
