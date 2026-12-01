# ADR-0132: SMS-Befehlseingang über die Dienstnummer — Zuordnung über die bestätigte Handynummer, eigenes Antwortkontingent

- **Status:** Akzeptiert (PO-Entscheidungen 2026-12-01, Issue #3652; nachgetragen mit Issue #3653)
- **Datum:** 2026-12-01
- **Bezug:** Issue #3652 (Umsetzung, Spec `docs/specs/modules/feat_3652_sms_befehlseingang.md`), Issue #3653 (öffentliche Texte, Konto-Anzeige, Doku, Spec `docs/specs/modules/feat_3653_sms_eingang_oeffentlich.md`), Epic #3584. **Ergänzt:** [ADR-0049](0049-premium-sms-vierter-kanal.md) (Dienstnummer, Premium-SMS am selben Journal), [ADR-0095](0095-kanal-paritaet-jeder-kanal-jede-frage.md) (jeder Kanal beantwortet jede Frage), [ADR-0116](0116-premium-sms-rueckkanal-eindeutige-zuordnung-getrennte-kontingente.md) (eindeutige Zuordnung, getrennte Kontingente, Mitteilung statt PIN). Ändert keine bestehende Entscheidung.

## Kontext

Bis #3652 war die normale SMS ein reiner Ausgangskanal: Briefings und Alarme gingen hinaus, ein Befehl per SMS kam nicht an. Damit war die Kanal-Parität (ADR-0095) für SMS-Nutzer ohne Garmin-Gerät unvollständig: Wer unterwegs nur Handyempfang hat, konnte keine Frage stellen. Premium-SMS hatte seit ADR-0116 einen Rückkanal über dasselbe seven.io-Journal an der Dienstnummer.

## Entscheidung

1. **Eingang an der Dienstnummer.** Normale SMS mit einem Befehl werden an Gregors Dienstnummer geschickt und im selben seven.io-Journal-Poll gelesen wie Premium-SMS (`src/services/inbound_sms_reader.py`). Der Befehl läuft als `InboundMessage(channel="sms")` durch denselben `TripCommandProcessor` wie E-Mail, Telegram und Premium-SMS.
2. **Zuordnung über die bestätigte Handynummer.** Ein Konto wird nur über `sms_verified_number == sms_to` (normalisiert, SMS-Tarif) gefunden. Genau ein Treffer ⇒ dieses Konto; mehrere ⇒ verwerfen (fail-closed, Log mit maskierter Nummer, keine Antwort); kein Treffer ⇒ unveränderter Premium-SMS-Lernpfad. Die bestätigte Handynummer hat Vorrang vor einer gelernten Garmin-Adresse; die Go-API lehnt es ab, eine bestätigte Handynummer als Premium-Rückadresse zu lernen (409 `verified_phone`).
3. **Absender Dienstnummer für alle normalen SMS.** Briefing, Alarm und Antwort kommen von derselben Dienstnummer, damit man auf sie antworten und sie im Telefonbuch als „Gregor Zwanzig“ speichern kann. Staging nutzt einen eigenen Absender und liest nie das Prod-Journal.
4. **Eigenes Antwortkontingent.** Antworten auf Befehle per SMS zählen im Tageszähler `sms_reply`, getrennt vom Briefing- und Alarm-Kontingent: Free 0 · Standard 10 · Premium 15 (`user_tier.daily_sms_reply_limit`). Ist es erschöpft, wird der Befehl trotzdem ausgeführt, nur die Antwort-SMS entfällt (wie ADR-0116). Ändernde Befehle lösen zusätzlich die Mitteilung per E-Mail/Telegram aus (ADR-0116).
5. **Sichtbarkeit.** Die Konto-Seite zeigt den Stand „SMS-Antworten auf Befehle X von Y“ (Antwortfelder `sms.reply_used`/`sms.reply_limit`, nur bei `reply_limit > 0`), die öffentliche Level-Tabelle die Zeile „Antworten per SMS pro Tag“ (Feld `sms_antworten_pro_tag` in `level_grenzen.json`, per Drift-Test in Python und Go an die Tarifgrenze gebunden). Öffentliche Texte nennen E-Mail, Telegram, SMS und Premium-SMS als Befehlskanäle.

## Verworfene Alternativen

- **Eigene Eingangsnummer nur für SMS-Befehle:** zweite Nummer, zweites Journal, Nutzer müssten zwei Nummern kennen.
- **Zuordnung über eine gelernte Absenderadresse ohne Bestätigung:** jede fremde Nummer könnte sich einem Konto zuordnen (Cross-User-Risiko).
- **Antworten aus dem Briefing-/Alarm-Kontingent bezahlen:** Fragen würden Alarme verdrängen (ADR-0116 Nr. 6).

## Konsequenzen

- SMS ist Eingangs- und Ausgangskanal; `sms_format.md` §1a und `inbound_command_channels.md` §9 beschreiben den Ist-Stand.
- Free-Konten haben kein SMS-Antwortkontingent und sehen weder Konto-Zeile noch Antworten.
- Jede Änderung der Grenze `_DAILY_SMS_REPLY_LIMIT` muss `level_grenzen.json` mitziehen (Drift-Tests `tests/test_level_grenzen_drift.py`, `internal/model/tier_katalog_drift_test.go`).
