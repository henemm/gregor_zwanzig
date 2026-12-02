# Kontext: feat-3626-deviation-staging (Issue #3626, Epic #3585, Scheibe S2)

## Request Summary
S1 (#3625, gemergt) hat den Prüfer `.claude/hooks/deviation_alert_mail_validator.py` geliefert
(Mailtyp `deviation-alert`, Pflicht `--konfig <Trip-/Vergleichs-JSON>`, optional `--kontext trip|vergleich`,
`--eml`, `--subject-contains`; Exit 0/1/2, leeres Postfach = 1). Bisher gibt es keinen Weg, auf Staging
gezielt einen Abweichungs-Alarm auszulösen und mit diesem Prüfer zu prüfen. S2 liefert:
1. `scripts/send_gate_test_mails.py --only deviation` (synthetischer Gate-Nachweis, Test-Postfach).
2. `.claude/tools/staging_mail_pruefen.py --typ deviation` (echter Staging-Weg über den Test-Alarm #3441), Trip und Orts-Vergleich.
3. Abschnitt in `.claude/commands/e2e-verify.md`.

## Related Files
- `.claude/hooks/deviation_alert_mail_validator.py` (S1, 639 Z.) — Argumente Z. 600–610; Muster `radar_alert_mail_validator.py`.
- `.claude/tools/staging_mail_pruefen.py` (~570 Z.) — Wegwerf-Nutzer (Plus-Adresse `gregor-test+<tag>@`), `MailApi` (Orte, Presets, Placements, `lies_objekt`, `sende_einzelversand` am Kern 8001 mit `X-GZ-Core-Auth`), `_fahre_pfad` → `_pruefe_mail` (mit `--konfig`: Objekt per GET lesen, privater Ordner 0700, `--to-contains +<tag>@`), `echter_validator_runner` (pollt IMAP nach Betreff-Marker + `X-GZ-Mail-Type`), `_VALIDATOREN`-Tabelle, `--typ trip|compare|beide`.
- `.claude/tools/staging_befehl_pruefen.py` (Basis `StagingApi`, `baue_trip`, IMAP-Helfer).
- `scripts/send_gate_test_mails.py` (603 Z.) — `--only official|briefing|compare|radar`, `Settings.for_testing()`, Token im Betreff, Herkunftssperre `--lang en` nur aus Staging-Checkout (#2813); Radar-Muster `build_radar_alert_message`/`send_radar_alert_mail` Z. 479–530.
- Test-Alarm: `api/routers/briefings_test_alert.py` (`POST /api/briefings/{id}/test-alert?kind=route|vergleich&user_id=`), Go-Route hinter Mengenbremse (`internal/router/briefing_test_alert_routes_test.go`); `src/services/alert_test_service.py` (`AlertTestService.senden`: Kanalmenge = `effective_alert_channels` ∩ bedienbar, sonst `keine_alarm_kanaele`; `ForecastBudgetGate` MANUAL; Trip braucht Segmente am Bezugstag; Vergleich braucht auflösbare Orte; `test=True` ⇒ Betreff `[TEST]`).
- `src/services/notification_service.py` `send_deviation_alert` (Z. ~1145, Betreff mit `trip.name`) und `send_multi_location_deviation_alert` (Z. ~1280, `target_name` = Ortsnamen mit Komma — NICHT der Preset-Name; die Ortsnamen `GZM <tag> Ort n` tragen den Tag).
- `.claude/commands/e2e-verify.md` Schritt 3b (Z. 90–245): Tabelle Pfad→Validator, Alarm-Pfade-Block (official/radar) Z. 190–205.
- Tests: `tests/tdd/test_staging_mail_pruefweg.py`, `test_3572_staging_kanal_pruefen_orte.py`, `test_gate_testmails_zweisprachig.py`, `test_gate_testmails_herkunftssperre_2813.py`, `test_radar_alert_validator_location_forms.py`.
- Specs: `docs/specs/modules/feat_3585_s1_deviation_alert_validator.md`, `feat_3441_test_alarm.md`, `fix_2774_staging_mailweg.md`.

## Existing Patterns
- Staging-Weg: Wegwerf-Nutzer → Objekt anlegen → Auslösen am Kern → IMAP-Poll auf Tag → unveränderter Validator → Aufräumen im `finally`; Exit 0/1/2 nach `bestimme_exit`.
- Gate-Weg: synthetische Fixture, `Settings.for_testing()`, Token im Betreff, Ausgabe `Token fuer diesen Lauf: …`.
- `--konfig`-Muster: gespeichertes Objekt per API lesen, privat ablegen, an Validator reichen (#3037/#3260).

## Dependencies / Dependents
- Hängt ab von: S1-Prüfer, Test-Alarm #3441, Staging-`.env` (`GZ_CORE_SHARED_SECRET`, `GZ_AUTH_*`, `GZ_TEST_IMAP_*`).
- Folge: S3 (#3627, Renderer-Gate), S4 (#3628).

## Risks
- Wegwerf-Nutzer/Trip ohne Alarm-Kanal E-Mail ⇒ `keine_alarm_kanaele`; ggf. Alarm-Kanal am Objekt setzen (Read-Modify-Write).
- Test-Alarm-Trip braucht Segmente am Bezugstag (Szenario B: Etappen ab heute — passt).
- Forecast-Kontingent (`ForecastBudgetGate` MANUAL) und Mengenbremse der Go-Route bei Wiederholungen.
- Vergleichs-Betreff enthält Ortsnamen, nicht Preset-Namen ⇒ Marker = Tag.
- Mailvertrauen (`_mail_trust`) und `--to-contains +<tag>@`, damit nur die eigene Mail geprüft wird.
- `send_gate_test_mails` braucht zur synthetischen Mail ein passendes `--konfig`-JSON (Prüfer verlangt es).
- Renderer-Commit-Gate: keine Renderer-Änderung geplant (nur Werkzeuge/Doku).

## Analysis

**Type:** Feature (Prüfwerkzeug, kein Produktcode).

### Gemessene Fakten
- Alarm-Kanal E-Mail ist für neue Trips (`report_config` None ⇒ `{"email"}`) und Vergleiche (`send_email` nicht false ⇒ `email`) geerbt: der Wegwerf-Nutzer braucht keine Kanal-Einstellung (`src/services/alert_channels.py:120-147`).
- Go-Route `POST /api/briefings/{id}/test-alert` (`internal/router/router.go:401`) liegt hinter der Mengenbremse je Nutzer; ein frischer Wegwerf-Nutzer je Lauf trifft sie nicht. Der Go-Weg setzt `user_id` aus der Anmeldung — prüft damit den echten Nutzerpfad (Mandantentrennung) statt am Kern vorbei.
- Prüfer nimmt KEIN `--mail-type` (argparse lehnt ab); `echter_validator_runner` liest den Mailtyp heute aus `--mail-type` im argv ⇒ Runner muss den Mailtyp anders erhalten.
- Prüfer verlangt immer `--konfig`; Kontext explizit per `--kontext trip|vergleich` übergeben (nicht aus Betreff raten).
- Betreff Vergleich = Ortsnamen (`GZM <tag> Ort n`), Trip = `GZM <tag>`; beide tragen den Tag ⇒ Marker = `<tag>` bzw. Trip-Name.

### Affected Files
| Datei | Change | Inhalt |
|---|---|---|
| `.claude/tools/staging_mail_pruefen.py` | MODIFY | `--typ deviation` (Trip+Vergleich), `deviation-trip`, `deviation-compare`; `MailApi.sende_testalarm(kind, id)` über Go-API (Sitzung); Validator-Tabelle um Prüfer `deviation_alert_mail_validator.py` mit `--konfig` (immer) + `--kontext`; Runner bekommt Mailtyp ohne `--mail-type` im Prüfer-Aufruf; Antwort ohne `email` in `sent_channels` ⇒ Exit 1 (versand_abgelehnt). |
| `scripts/send_gate_test_mails.py` | MODIFY | `--only deviation`: synthetischer Trip- und Vergleichs-Abweichungs-Alarm aus festen Fixture-JSONs über den echten Alarmweg (`send_deviation_alert` / `send_multi_location_deviation_alert`, `Settings.for_testing()`), Token im Betreff; druckt Prüfaufrufe mit `--konfig <fixture>`. `--lang de|en`. |
| `tests/fixtures/deviation_gate/*.json` | CREATE | Soll-Einstellung (Trip, Vergleich), von Sendeskript UND Prüferaufruf gelesen. |
| `.claude/commands/e2e-verify.md` | MODIFY | Abschnitt „Abweichungs-Alarm“ (Hauptweg Staging-Werkzeug, Gate-Weg, Exit-Codes). |
| `docs/reference/mail_validators.md` | MODIFY | Zuordnung `deviation-alert` → Sendeweg. |
| `tests/tdd/test_3626_*.py` | CREATE | Kern-Tests mit injiziertem Transport/Runner (Muster `test_staging_mail_pruefweg.py`), Fixture-Render gegen Prüfer per `--eml`-artigem Weg ohne Netz. |

### Scope/Risk
~5–6 Dateien, ~250–350 LoC inkl. Tests. Risiko niedrig–mittel: nur Prüfwerkzeuge, kein Produktpfad; Hook-Dateien nicht berührt (Prüfer bleibt unverändert).

### Technical Approach
- Staging: gleicher Ablauf wie Trip/Compare (Wegwerf-Nutzer, Objekt anlegen, Auslösen, IMAP-Poll auf Tag + `deviation-alert`, Prüfer mit gespeichertem Objekt als `--konfig`, `--kontext`, `--to-contains +<tag>@`, Aufräumen). Auslösen über Go-API-Test-Alarm (echter Nutzerpfad), nicht Kern-Einzelversand.
- Gate: Fixture-JSON ist die Soll-Quelle für beide Seiten; kein Import aus Produktlisten ins Soll.
- Varianten Auslöseweg: (A) Go-API mit Sitzung — echter Pfad inkl. Proxy/Isolation, Mengenbremse unkritisch bei Wegwerf-Nutzer; (B) Kern direkt mit Core-Secret — wie Einzelversand, umgeht Go. Empfehlung A.

### Dependencies
S1-Prüfer (unverändert), Test-Alarm #3441, Staging-`.env`.

### Open Questions
Keine Produktfrage; alles Werkzeug-intern.
