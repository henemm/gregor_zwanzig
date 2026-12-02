# Context: feat-3584-sms-befehlseingang

Issue #3584 — Normale SMS: Befehlseingang fehlt (Kanal-Parität, ADR-0095). Befund aus #3256 §2, ausgelagert über #3260 T9.

## Request Summary

Befehle (Abfragen, KUERZEL, zustandsändernde Befehle) lassen sich per E-Mail, Telegram und Premium-SMS an Gregor schicken, per normaler SMS nicht. ADR-0095 Nr. 1 verlangt, dass jeder Kanal jede Frage beantwortet. Ziel: Eine SMS von der **bestätigten Handynummer** eines Nutzers an die Gregor-Dienstnummer wird als Befehl verarbeitet und per normaler SMS beantwortet.

Im Issue offene Produktfragen: Eingangsnummer/Provider-Webhook, Zuordnung Absendernummer → Nutzer (Mandantentrennung), Kosten je Antwort-SMS.

## Ist-Stand (belegt)

### Eingang
- `src/services/inbound_sms_reader.py` pollt das seven.io-Journal (`GET /api/journal/inbound`, `:84, :491-509`), Dedup-Zeiger global `data/diagnostics/premium_sms_inbound.json` (`:92, :511-538`).
- Filter `message["to"] != SERVICE_NUMBER` (`:282-284`), `SERVICE_NUMBER = "4916092172595"` (`:89`).
- Jede Nachricht an die Dienstnummer → Go `POST /api/internal/premium-sms-learn` (`:286-297`; Go `internal/handler/premium_sms_connect.go:56-150`, Kandidaten nur aktive Premium-Konten `:85-91`, Treffer über frische Rückadresse oder Verknüpfungscode, sonst 409).
- 200 → `_verarbeite_befehl` unter `befehl_messung("premium_sms")` (`:308-336`) → `TripCommandProcessor().process(InboundMessage(channel="premium_sms"))` (`:415-465`) → `send_command_reply_premium_sms` (`:472`) → `melde_aenderung` (`:476`).
- 4xx → verworfen, Zeiger rückt vor (`:337-348`); 5xx/Netz → Zeiger bleibt (`:298-306, :349-357`).
- **Heute:** SMS von der bestätigten Handynummer an die Dienstnummer → 409 → verworfen.
- **Risiko heute:** enthält sie einen gültigen Verknüpfungscode, lernt Go die Handynummer als `premium_sms_reply_to` (überschreibt Garmin-Rückadresse). Muss bei der Trennung beider Eingänge beachtet werden.
- Push-Weg: `POST /api/webhooks/sms/{secret}` (`router.go:233`, `internal/handler/inbound_webhooks.go`, HMAC) stößt nur den Poll an (`push_kick.go:20`). Cron `*/5` Job `premium_sms_poll` (`internal/scheduler/scheduler.go:362, :944, :959`). Python-Endpunkt `api/routers/scheduler.py:246-285`.

### Absender normaler SMS
- `src/output/channels/sms.py:35-36`: `settings.sms_from or None`; `seven_io_base.py:206-210` setzt `from` nur wenn gesetzt, sonst seven.io-Standard.
- `.env.example`: `GZ_SMS_FROM=Gregor` (alphanumerisch → nicht beantwortbar). In `.env` nicht gesetzt; Prod-`/etc/gregor/mail-prod.env` nicht lesbar für diese Sitzung → in Analyse klären.
- Premium nutzt fest `PREMIUM_SMS_SENDER = "4916092172595"` (`premium_sms.py:34, :66`, ADR-0049).
- ⇒ Damit Antworten im Journal landen, muss normale SMS mit der Dienstnummer als Absender gehen (technische Entscheidung).

### Zuordnung Nummer → Nutzer
- `internal/model/user.go:61-71` (`SmsVerifiedNumber`, `SmsVerifiedAt`, `PendingSmsTo`), gesetzt `internal/handler/sms_verify.go:212-214`, zurückgesetzt `auth.go:1582, :1728`. Python wirksam nur wenn `sms_verified_number == sms_to` (`src/app/config.py:457-467`).
- **Kein Lookup Nummer → Nutzer** vorhanden. Vorlagen: `store.FindUserByTelegramChatID` (`internal/store/user.go:829-856`), Python `app/loader.py:1542 lookup_user_by_telegram_chat_id` (eindeutig, Kollision → None), `:1476 lookup_user_by_email`, `NormalizePremiumSmsNumber` (`model/premium_sms_nummer.go:11`).
- Telegram-Zuordnung komplett in Python (`inbound_telegram_reader.py:634-655`).
- Bestätigte Handynummer ist (anders als der Garmin-Pool) stabil und per Code bestätigt; Eindeutigkeit über Konten ist aber nicht erzwungen → Kollision fail-closed.

### Kontingente
- `src/services/sms_daily_limit.py`: Zähler `sms`, `premium_sms`, `<kind>_reply`, `premium_sms_change_notice`; Datei `data/users/<uid>/sms_daily_count.json`.
- `src/services/user_tier.py:12-20`: SMS 0/10/10 (Reserve 2), Premium-SMS 0/0/15 (Reserve 3), Premium-Antworten 0/0/15.
- `_cap` gibt für `kind=="sms", purpose="reply"` fest 0 (`:133-136`) → muss erweitert werden; kein `daily_sms_reply_limit`. `get_daily_usage` zeigt `reply_*` nur für Premium (`:373-374`).
- Antwortversand: E-Mail `notification_service.py:2366`, Premium `:2388-2416` (Gate premium_sms/reply, Kürzung ≤153, Rückgabe der Reservierung bei Fehler), Telegram `:2456`. **`send_command_reply_sms` fehlt.**

### Änderungsmitteilung (ADR-0116 Nr. 5)
- `src/services/premium_sms_aenderungshinweis.py` (`ZUSTANDSAENDERNDE_BEFEHLE :32`, Tagesgrenze 10 `:43-44`, `melde_aenderung :75`), Ziele `notification_service.py:2418-2454` (E-Mail bestätigt + Telegram). Fest auf Premium benannt.

### Command-Processor
- `src/services/trip_command_processor.py`: `InboundMessage.channel` kennt "sms" (`:182-198`), `_KURZFORM_KANAELE = ("premium_sms", "sms")` (`:876`).
- Premium-Sonderzweige (seitenweise Hilfe `:1543`, Kürzel `:1564`, `_unbekannt_text :1590`, Grenze 153 `:2302`); bei `sms` greift der allgemeine Pfad → Hilfe kann > 160 Zeichen werden. `:2504` blendet Herkunft für sms/premium aus.

## Existing Specs
- `docs/specs/modules/inbound_command_channels.md` §9 „SMS-Channel (Future)" (`:561ff`) skizziert `InboundSmsReader` für normale SMS.
- Premium-Rückkanal: `feat_1676_s1_premium_sms_rueckkanal.md`, `feat_2184_s4_premium_sms_kommandoverarbeiter.md`, `fix_2154_…`, `fix_2323_…`, `fix_2328_…`, `security_haertung_2026_11_premium_sms_rueckkanal.md`.
- `sms_daily_limit.md`, `sms_daily_usage_anzeige.md`, `sms_nummer_verifikation.md`, `fix_1412_s4b_empfaengervertrag_sms.md`, `feat_2439_befehle_push_eingang.md`, `feat_2417_befehle_e2e_echter_eingang.md`, `i18n_p10_inbound_2673.md`.
- `docs/reference/sms_format.md` §1a (`:61-77`) dokumentiert SMS als reinen Ausgangskanal → nach #3584 aktualisieren (Zeilenverweise dort veraltet).
- ADRs: 0049, 0095, 0116.

## Related Tests
`tests/unit/test_inbound_sms_reply_learning.py`, `tests/tdd/test_inbound_sms_learn_rejection.py`, `test_premium_sms_kommandopfad.py`, `test_premium_sms_rueckkanal_haertung.py`, `test_premium_sms_aenderungsmitteilung.py`, `test_sms_tageslimit.py`, `test_sms_daily_usage_anzeige.py`, `test_inbound_poll_lock.py`, `test_3133_premium_antwort_laenge.py`, `test_eingangsauswahl_trip_und_vergleich.py`, `_befehl_e2e_fixtures.py`, `tests/test_sms_versand_nur_bestaetigte_nummer.py`, `tests/test_befehl_antwortzeit.py`.

## Dependencies / Dependents
- seven.io (eine Dienstnummer für beide Eingänge), Go-Store (user.json, einziger Schreiber), Scheduler-Cron + Push-Webhook, NotificationService, Tageskontingente, Kontoanzeige (`reply_used/reply_limit`).
- E2E: Premium-SMS-Empfang über zweite seven.io-Nummer (Memory) — analog für normalen SMS-Eingang nutzbar.

## Risks
1. **Mandantentrennung:** falsche Zuordnung Nummer→Konto ⇒ fremde Befehle/Antworten. Nur bestätigte Nummer (`sms_verified_number == sms_to`), Kollision fail-closed, zwei Nutzer testen.
2. **Abgrenzung Premium vs. normal** am selben Journal/selber Nummer: Reihenfolge der Zuordnung, Verknüpfungscode darf Handynummer nicht als Garmin-Adresse lernen.
3. **Absender-SMS-Spoofing:** Absendernummer ist fälschbar → ADR-0116-Mitteilung für zustandsändernde Befehle auch hier sinnvoll.
4. **Kosten:** jede Antwort ist eine bezahlte SMS; eigenes Antwortkontingent nötig (Produktentscheidung zur Höhe je Tarif). Alarm-Kontingent darf nicht leiden (ADR-0116 Nr. 6).
5. **Länge:** Hilfe/Kürzel > 160 Zeichen auf dem allgemeinen Pfad.
6. **Absender-Umstellung** von „Gregor"/Standard auf Dienstnummer verändert Darstellung beim Empfänger (Produkt-sichtbar).
7. Neue ADR nötig (Entscheidungsfläche Kanäle), Doku `sms_format.md` §1a.

## Analysis

**Type:** Feature (neuer Eingangsweg auf bestehendem Kanal), Kanal-Parität ADR-0095.

### Technical Approach (Tech-Lead-Entscheidungen)
1. **Zuordnung in Python, im bestehenden Journal-Poll** (Telegram-Muster `inbound_telegram_reader.py:634-655`): nach Filter `to != SERVICE_NUMBER` (`inbound_sms_reader.py:282`), vor `post_internal(LEARN_PATH)` (`:292`) neuer Loader-Lookup `lookup_user_by_verified_sms_number` (Vorlage `loader.py:1542`), Treffer nur bei `sms_verified_number == sms_to` und SMS-Tarif.
   - genau 1 Treffer → Pfad „normale SMS“ (`InboundMessage(channel="sms")`), Go-Lernen wird NICHT aufgerufen.
   - >1 Treffer → fail-closed verwerfen, WARNING mit maskierter Nummer, keine Antwort.
   - 0 Treffer → bisheriger Premium-Pfad unverändert.
   - Bestätigte Handynummer hat Vorrang vor gelernter Garmin-Adresse (Testszenario Doppelrolle A-Handy/B-Garmin).
2. **Go-Absicherung** in `premium_sms_connect.go` (vor `resolvePremiumSmsTarget`, ~:104): `From` == `SmsVerifiedNumber` irgendeines Kontos → 409 `verified_phone`; Handynummer wird nie als `premium_sms_reply_to` gelernt (auch mit Verknüpfungscode).
3. **Absender normaler SMS = Dienstnummer** (`sms.py:35-36`, gemeinsame Konstante statt Duplikat `premium_sms.py:34` / `inbound_sms_reader.py:89`); Staging/Sandbox per Env getrennt halten (keine Staging-Antworten ins Prod-Journal). Prod-Wert `GZ_SMS_FROM` in `/etc/gregor/mail-prod.env` beim Deploy prüfen.
4. **Antwortkontingent** eigener Zähler `sms_reply` (`sms_daily_limit.py`, `_cap :133-136` Sonderregel entfernen), `daily_sms_reply_limit` in `user_tier.py`, Anzeige `reply_*` auch für SMS (`:373-374`, Go-DTO, Konto-Karte). Alarm-Kontingent unberührt (ADR-0116 Nr. 6).
5. **Antwort ≤153 Zeichen, seitenweise Hilfe/Kürzel wie Premium**: Premium-Sonderzweige `trip_command_processor.py:1543, :1564, :1590, :2302` auf `sms` erweitern; neuer `send_command_reply_sms` nach Muster `notification_service.py:2388-2416`.
6. **ADR-0116-Änderungsmitteilung auch für SMS-Eingang** (SMS-Absender fälschbar): `melde_aenderung` kanal-parametrisieren, Katalogtext DE/EN, Ziele E-Mail + Telegram.
7. **Unbekannte Absender, Kollision, erschöpftes Kontingent: stillschweigend verwerfen** (keine bezahlte Hinweis-SMS, kein Enumerations-/Kostenweg), loggen + zählen.
8. **Neuer ADR** (ergänzt 0049/0095/0116), Doku `sms_format.md` §1a, Spec `inbound_command_channels.md` §9.

### Affected Files
| Datei | Change |
|---|---|
| src/services/inbound_sms_reader.py | MODIFY (SMS-Pfad vor Premium-Lernen) |
| src/app/loader.py | MODIFY (Lookup bestätigte Nummer) |
| src/services/notification_service.py | MODIFY (send_command_reply_sms) |
| src/services/sms_daily_limit.py, src/services/user_tier.py | MODIFY (sms_reply) |
| src/output/channels/sms.py, premium_sms.py | MODIFY (Absender Dienstnummer) |
| src/services/trip_command_processor.py | MODIFY (sms in Seiten-/Längenzweigen) |
| src/services/premium_sms_aenderungshinweis.py | MODIFY (Kanalparameter) |
| src/i18n Katalog | MODIFY (Mitteilungstext SMS) |
| internal/handler/premium_sms_connect.go (+ store lookup) | MODIFY (verified_phone-Sperre) |
| Konto-Anzeige Frontend + Go-DTO | MODIFY (SMS-Antworten-Zeile) |
| docs/adr/NNNN-sms-befehlseingang.md | CREATE |
| docs/reference/sms_format.md, docs/specs/modules/inbound_command_channels.md | MODIFY |

### Scope / Risk
~700–900 LoC inkl. Tests, Go + Python + Frontend. Risiko hoch (Mandantentrennung, Kosten, Absender-Umstellung betrifft alle SMS). Schnitt (Tech Lead): Epic mit Kind-Issues — S1 Eingang+Antwort+Kontingent+Absender inkl. Go-Absicherung (Absicherung nie ohne Eingang live), S2 Änderungsmitteilung, S3 Anzeige + Doku/ADR.

### Dependencies
seven.io Journal + Dienstnummer, Go-Store (einziger Schreiber), Scheduler-Cron `premium_sms_poll` + Push-Webhook, Tageskontingente, NotificationService, Konto-Anzeige.

### Open Questions (Produkt, an PO)
1. Antwortkontingent je Tarif (Empfehlung free 0 / standard 10 / premium 15).
2. Absender aller SMS künftig die Dienstnummer statt „Gregor“ (Empfehlung: ja, sonst ist Antworten unmöglich).

### PO-Entscheidungen 2026-12-01 (ersetzen „Open Questions")
1. Antwort-SMS je Tag: **Free 0 · Standard 10 · Premium 15** (eigener Zähler `sms_reply`). Zusatz: mit öffentlichen Angaben der Webseite abgleichen → Funktionen-Seite (`frontend/src/lib/level_grenzen.json`, `levelGrenzen.ts`, `LevelTabelleInhalt.svelte`, Drift-Test `internal/model/tier_katalog_drift_test.go`) und Text `funktionen.befehle.kanaele` („Normale SMS wird nur empfangen …", DE/EN `frontend/src/lib/i18n/messages/*/funktionen.json:122`) → Kind-Issue #3653.
2. Absender: **alle normalen SMS von der Dienstnummer** (Rückfrage „warum nicht Gregor Zwanzig?" beantwortet: Name nicht beantwortbar, max. 11 Zeichen).

### Schnitt (LoC-Grenze 250 Prod-LoC je Workflow)
#3584 ist jetzt Epic (Teil von #3047). Kind-Issues:
- **#3652** Eingang, Zuordnung, Antwort per SMS (≤153, seitenweise), Kontingent `sms_reply`, Absender Dienstnummer (Staging getrennt), Go-Sperre `verified_phone`, Änderungsmitteilung für SMS-Eingang. Workflow `feat-3652-sms-befehlseingang`.
- **#3653** Funktionen-Seite (Zeile + Kanaltext DE/EN), Konto-Anzeige SMS-Antworten, Doku `sms_format.md` §1a, Spec §9, neues ADR.
