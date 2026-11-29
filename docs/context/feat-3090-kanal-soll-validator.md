# Kontext: feat-3090-kanal-soll-validator (Issue #3090)

## Request Summary

Für E-Mail prüfen Staging-Validatoren die echt zugestellte Mail gegen die gespeicherte
Konfiguration (`--konfig`). Für Telegram, SMS und Premium-SMS fehlt das. Ziel: je Kanal ein Soll
aus der Konfiguration (Auswahl, Reihenfolge, Roh/Einfach je Zeile, Kürzung, Telegram ohne Wegfall,
Sprache) und Abgleich mit der tatsächlich auf Staging ausgehenden Nachricht. Ausgelagert aus
#3047 Runde 7 (Befund B-V6, Spec `feat_3047_einstellung_gleich_mail_pruefkatalog.md:328`).

## Kernbefund (bestimmt den Ansatz)

**Auf Staging gibt es heute keine Mitschrift ausgehender Kurznachrichten.**

- `src/app/config.py:421` `force_test = env=="staging"`; `for_testing()` (`:378-394`) setzt den
  seven.io-Sandbox-Schlüssel und den Telegram-Test-Bot samt Test-Chat.
- `seven_io_base.py:193-222` loggt nur „gesendet“, nicht den Text; `briefing_log.py` speichert nur Kanäle.
- Telegram-Live-Tests (`tests/.../_telegram_live_fixture.py:469-652`) prüfen im Prozess und nur
  `message_id`; gesendete Telegram-Texte werden nirgends gespeichert.
- `.claude/tools/seven_journal.py outbound` liest das seven.io-Journal; ob Sandbox-Sendungen dort
  erscheinen, ist **nicht nachgemessen** (offene Frage für die Analyse).
- Die Zweitnummer (Premium-Empfang) empfängt nur von Prod (Vorbild `chk_3181`, `test_premium_sms_empfang_live.py`).
- Im Test gibt es `tests/helpers/transport_mitschrift.py` (`Kanalmitschrift`, ersetzt die vier
  Ausgänge in `notification_service`), aber nur im Prozess.

⇒ Der Validator braucht eine **Quelle des zugestellten Texts**: entweder eine Staging-Mitschrift am
Transport-Ausgang (nur bei `force_test`, privat, rollierend) oder Rückgabe der Sandbox/Telegram-API
(`sendMessage` liefert den Text zurück).

## Related Files

- Mail-Validator-Vorbild: `.claude/hooks/briefing_mail_validator.py` (CLI `:1598-1693`, Exit 0/1/2,
  Log `_write_validation_log` `:1560-1595`), `.claude/hooks/email_spec_validator.py`,
  `.claude/hooks/_validator_log.py` (`place_exclusively`, Endung `*_<kind>_validation.yaml`).
- Soll-Ableitung: `.claude/hooks/_soll_aus_konfiguration.py` (`lade_soll` `:1165`, `soll_aus_daten` `:1126`,
  `trip_soll` `:730`, `orte_soll` `:1029`, `_TABELLEN_STELLEN` kennt `telegram`/`sms` `:625`).
  Liest nur rohes JSON + statisches Register (Spiegel-Test-Verbot, Kopf `:1-60`).
- Orchestrierung Staging: `.claude/tools/staging_mail_pruefen.py` (Wegwerf-Nutzer, `GET /api/trips/{id}`
  bzw. `/api/compare/presets/{id}`, `konfig.json` 0600, Aufräumen im `finally`).
- Testversand je Kanal: `POST /api/briefings/{id}/send?kind=route|vergleich&channel=telegram|sms|premium_sms`
  (`api/routers/briefings_send.py:160`, `_send_trip` `:60-87`, `trip_report_scheduler.py:1445`).
- Vorschau: `GET /api/preview/{trip_id}/sms` (`api/routers/preview.py:36`).
- Renderer: SMS Trip `trip_report.py:480-494`; Kürzung `output/tokens/render.py:63` `_truncate`;
  Orte `comparison.py:1140` `render_compare_sms`, `:754` `render_compare_telegram`, `orte_sms.py:241`;
  Telegram Trip `narrow.py:802`; Premium `services/premium_sms_pages.py:21` `kuerzen`.
- Parser (Test-Helfer, wiederverwendbar): `tests/helpers/einstellung_auslieferung_orakel.py`
  `parse_telegram_rich` `:446`, `parse_sms_artig` `:518`, `parse_kanal` `:564`.
- Doku: `docs/reference/mail_validators.md`, `.claude/commands/e2e-verify.md:269-271` („Nicht abgedeckt: SMS, Premium-SMS und Telegram“).

## Existing Patterns

- Validator = eigenständiges Skript unter `.claude/hooks/`, Eingabe Konfig-JSON + zugestellte Nachricht,
  Exit 0/1/2, YAML-Log über `_validator_log`.
- Soll nie über Produktcode (`resolve_channel_lists`) ableiten, sondern aus `placements.rows`
  (Spalten `sms`/`telegram`, `formats`).
- Kettentests der Kern-Schicht bestehen: `test_3047_r7_kanaele_trip.py`, `test_3047_runde7_orte_kanaele.py`,
  `test_3047_runde7_orte_sms_kuerzung.py`, `test_3047_runde7_telegram_tagesfenster.py`,
  `test_3098_telegram_resolver.py`, `test_3099_sms_resolver.py`, `test_3100_premium_sms_fallliste.py`;
  Falllisten `tests/fixtures/einstellung_gleich_mail/fallliste_{sms,premium_sms,telegram}.json`.

## Format-Regeln (Soll)

- SMS (`sms_format.md`): ≤160 Zeichen GSM-7; Folge = SMS-Liste, am Ende Warn-Block `!`, `X?`, `DBG`;
  Kürzung: DBG → hinterste Listenzeile ganz → amtlich nach Priorität (eins bleibt), `X?` nie;
  Orte: Listenzeilen aller Orte gleichmäßig, dann ganze Orte ohne Warnung (`+k Orte`). Kurzform nie sprachabhängig.
- Premium-SMS (`premium_sms_format.md` §1): **Grenze 153**, gleicher Text wie SMS, keine eigene Auswahl
  (ADR-0124 Nr. 8, ADR-0131). AC-23 (#3047) nennt 160 — Abweichung in der Spec klären (153 gilt).
- Telegram (`telegram_format.md`): Trip Multi-Bubble (Kurzübersicht alle Zeilen, Tabelle erste 7,
  „+N weitere“ in Kontosprache); Orte Plätze 1-7 Zeile 1, ab 8 Zeile 2, dann „3-Tages-Ausblick“/„3-day outlook“;
  Roh/Einfach je Zeile; Grenze 4096; Kurzstil = SMS-Text unübersetzt.
- AC-22/23/24 aus #3047 (Spec `:320-322`) sind die fachliche Messlatte.

## Dependencies / Dependents

- Abhängig: Konfig-Schema `placements`, Testversand-Endpunkt (#3440), `for_testing()`-Umschaltung.
- Abnehmer: `/e2e-verify` (Schritt-Doku), `mail_validators.md`, ggf. `renderer_mail_gate.py`-Analogon.

## Risks

- Eine Mitschrift im Produktpfad darf nie auf Prod schreiben (nur `force_test`) und keine
  Telefonnummern/Chat-IDs weltlesbar ablegen (Session-Artefakte nie weltlesbar, Datei 0600).
- Spiegel-Test-Gefahr: Soll darf nicht aus demselben Code kommen wie der Ist-Text.
- Umfang: drei Kanäle × Trip/Orte × DE/EN — vermutlich mehrere Scheiben (Epic mit Sub-Issues, PO-Regel).
- Wetterdaten ändern sich zwischen Konfig-Lesen und Versand nicht relevant; Soll prüft Struktur
  (Auswahl/Folge/Format/Kürzung/Sprache), keine Werte.

## Analysis

**Type:** Feature (Prüfwerkzeug + kleiner Staging-only-Eingriff im Produktpfad).

**Schnitt (PO-Regel Epic mit Sub-Issues):** #3090 ist jetzt Epic (Unter-Epic von #3047).
Dieser Workflow liefert **S1 = #3571** (Mitschrift + SMS-/Premium-SMS-Prüfung Trip).
Folgen: #3572 S2 SMS/Premium Orte · #3573 S3 Telegram Trip · #3574 S4 Telegram Orte.

**Messung 29.11.2026:** Staging-SMS/Premium (Sandbox-Schlüssel, Staging-Log „gesendet“
27.11. 23:24 und 29.11. 10:19) erscheinen NICHT im seven.io-Journal (`seven_journal.py outbound`
leer für diese Zeiten); Prod-Sendungen erscheinen mit Text. ⇒ Ohne eigene Mitschrift kein Ist-Text.

**Varianten:**

| Variante | Ist-Quelle | echt ausgegangen | Aufwand | Urteil |
|---|---|---|---|---|
| A Mitschrift am Transport-Ausgang (JSONL, 0600, nur `env=="staging"`) | exakt gesendeter Text | ja | ~70 LoC src + Tests | **gewählt** |
| B HTTP-Antwort | Sandbox liefert nur Code 100 | SMS nein | – | deckt SMS nicht |
| C Lese-Endpunkt | wie A | ja | A + ~80 | mehr Angriffsfläche ohne Gewinn |
| D Vorschau `/api/preview/{id}/sms` | Renderer | nein | 0 | prüft nicht die Zustellung, Spiegel |

### Affected Files (S1)

- CREATE `src/output/channels/staging_mitschrift.py`: schreibt nach Gateway-Erfolg eine JSONL-Zeile
  (Zeit, Kanal, user_id, Empfänger maskiert, Text); nur bei `settings.env == "staging"` (NICHT `force_test`,
  das auf Prod auch für Testnutzer gilt); Datei 0600, Verzeichnis 0700; rollierend; Fehler brechen den Versand nie.
- MODIFY `src/output/channels/seven_io_base.py` (`send` ~:193-222, SMS + Premium erben): Aufruf nach Erfolg.
- MODIFY `src/output/channels/telegram.py` (`send` :486, Erfolg :537): Aufruf nach Erfolg (Prüfung erst S3,
  Mitschrift schon jetzt, damit die Infrastruktur einmal entsteht).
- CREATE `.claude/hooks/_kanal_parser.py`: reine Textparser (`parse_sms_artig`, ggf. `parse_telegram_rich`) aus
  `tests/helpers/einstellung_auslieferung_orakel.py` hierher verschoben; Orakel importiert von dort (eine Quelle;
  kein Hook importiert `tests/`).
- MODIFY `.claude/hooks/_soll_aus_konfiguration.py`: Kanal-Soll für `sms`/`premium_sms` aus rohem
  `placements.rows` (Spalte `sms`, `formats`); Spiegel-Verbot beachten.
- CREATE `.claude/hooks/kanal_validator.py`: CLI `--kanal sms|premium_sms --konfig PFAD --mitschrift PFAD|--text-datei`,
  Exit 0/1/2, YAML-Log `*_kanal_validation.yaml` über `_validator_log`.
- CREATE `.claude/tools/staging_kanal_pruefen.py`: Muster `staging_mail_pruefen.py`: Wegwerf-Nutzer, Trip,
  Konfig lesen (0600), `POST /api/briefings/{id}/send?kind=route&channel=sms|premium_sms`, Mitschrift ab
  Trigger-Zeit lesen, validieren, im `finally` aufräumen.
- MODIFY `docs/reference/mail_validators.md` (Abschnitt Kurzkanäle), `.claude/commands/e2e-verify.md:269-271`.
- MODIFY `docs/specs/modules/feat_3047_einstellung_gleich_mail_pruefkatalog.md` AC-23: Premium-Grenze 153
  (Angleich an `premium_sms_format.md` §1, ADR-0124/0131); bestehende Entscheidung, keine PO-Frage.
- Tests: Mitschrift (schreibt auf Staging; nie bei env≠staging, auch nicht für Testnutzer auf Prod; 0600;
  Empfänger maskiert; Versand bricht bei Schreibfehler nicht) und Validator (echte SMS-Texte: richtig → 0;
  falsche Folge / fehlende Zeile / Roh statt Einfach / zu lang / falsche Kürzungsreihenfolge → 1).

**Scope/Risk:** ~8–10 Dateien, ~700–900 LoC inkl. Tests. Risiko mittel: Schreibpfad im Produktcode
(nur Staging, Prod-Negativtest Pflicht), Datenschutz (Nachrichtentext; ADR-0087: Empfänger maskiert).

**Technical Approach:** Ist = Mitschrift, Soll = rohe Konfiguration; Parser nur Leser (Kürzel→Metrik-ID über
statisches Register, nie Erwartung aus Produkt-Resolver). Prüfungen: Auswahl, Reihenfolge, Roh/Einfach je Zeile,
Länge (≤160 / ≤153), Kürzung nur von hinten, amtliche Warnungen zuletzt, `X?` fällt nie, Premium = SMS-Text
(ggf. Neukürzung auf 153), Kurzform unübersetzt (DE = EN).

**Dependencies:** Testversand je Kanal (#3440, `briefings_send.py:160`), `for_testing()`-Sandbox, `_validator_log`.

**Open Questions:** keine an den PO. Beim Bau zu klären: ob `parse_kanal` an die Test-Mitschrift gekoppelt ist
(dann nur reine Textparser verschieben).
