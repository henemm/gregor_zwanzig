---
entity_id: premium_sms_format
type: reference
version: "1.7"
status: active
created: 2026-10-21
updated: 2026-12-05
tags: [premium-sms, garmin, inreach, sms, channel, inbound, reference]
---

# Premium-SMS-Format (Garmin inReach) — Referenz (Ist-Stand)

> **Hinweis (PO 2026-10-31, ADR-0104):** Die Kurzform (Token-Zeile) von SMS, Premium-SMS und Telegram ist nie sprachabhängig: sie bleibt in jeder Sprache (Konto-Sprache de/en) unverändert und wird nicht übersetzt.

Beschreibt den vierten Kanal **`premium_sms`** (Satellitengerät Garmin inReach, Versand über
seven.io). Reiner Ist-Stand aus dem Code (Stand 2026-10-21), keine Bewertung. Entscheidungen:
ADR-0049 (eigener Kanal), ADR-0095 (Kanal-Parität, Alarm-Kanal in Trip und Ortsvergleich), ADR-0022
(ASCII-Faltung). **Inhalt und Token-Vertrag sind die der normalen SMS** — SSOT bleibt
`docs/reference/sms_format.md`; hier stehen nur die Unterschiede.

## 1. Format

| Eigenschaft | Wert |
|---|---|
| Nachrichtentext | **der SMS-Text** (`report.sms_text` bzw. SMS-Alarmtext) — kein eigener Renderer, damit SMS und Premium-SMS inhaltlich nicht auseinanderlaufen. Trip-Briefing: `report.premium_sms_text` ist derselbe Text, solange er ≤ 153 Zeichen hat; sonst derselbe Formatter mit Grenze 153 (#3100) |
| Länge Trip-Briefing | ≤ 153 Zeichen (`CHANNEL_LIMITS["premium_sms"]`, #3100; vorher 160). Ist der SMS-Text länger, kürzt derselbe Formatter vom Listenende (`sms_format.md` §6); die amtliche Warnung bleibt erhalten |
| Länge Vergleich/sonst | `CHANNEL_LIMITS["premium_sms"]` = 153 Zeichen, 0 Tabellenspalten (Vorsorge, damit kein Pfad auf die Telegram-Grenzen 4096 zurückfällt) |
| Zeichensatz | ASCII/GSM-7 über `fold_ascii()` (ADR-0022): Umlaut-Digraphen, dann `anyascii`; nicht faltbar → `?`. Ein GSM-7-fremdes Zeichen schaltete auf UCS-2 und halbierte das Budget |
| Ad-hoc-Verlauf (Befehl) | Kurzform `sms_format.md` §5a, immer **genau eine** Nachricht (`_KURZFORM_KANAELE = ("premium_sms", "sms")`); Grenze für `premium_sms` 153 (`CHANNEL_LIMITS`, #3133), für `sms` weiter 160 |
| Befehlsantworten | **genau eine** Nachricht ≤ 153 Zeichen nach `fold_ascii()` (#3133). HILFE/HELP und KUERZEL/CODES seitenweise, alle übrigen Antworten zentral gekürzt (s. §4 „Antwortlänge") |
| Mehrteilig | nein — jede Sendung ist ein einzelner seven.io-Aufruf |

> **Hinweis (2026-11-17, [ADR-0124](../adr/0124-was-steht-wo-eine-tabelle.md) Nr. 8, Issue #3122):** „Unverändert der SMS-Text“ ist vom PO vorerst bestätigt: In der Tabelle „Was steht wo“ (Reiter Wetter) hat die Premium-SMS keine eigene Spalte, sie folgt der Spalte SMS. Eine eigene Auswahl für die Premium-SMS kommt erst mit S9 (#2801). Bis dahin gilt das hier Beschriebene.

> **Endgültig (2026-11-28, [ADR-0131](../adr/0131-alarm-schwelle-vorbelegung-je-kanal.md), Issue #2801):** Die Premium-SMS bekommt endgültig denselben Inhalt wie die SMS, ohne eigene Auswahl und ohne eigene Spalte (von hinten auf 153 Zeichen gekürzt, amtliche Warnungen zuletzt). Bei Alarmen unterscheidet sie sich allein über die Dringlichkeits-Schwelle: ohne gesetzten Wert meldet die Premium-SMS nur bei „hoch“, die SMS ab „mittel“, E-Mail und Telegram ab „gering“. Ein gesetzter Wert gilt unverändert.

**Hervorhebung (#2792 S1c-4b):** Da der Text der SMS entspricht, gilt auch hier die Profil-Ampel des Abos: Spitzenwerte `@{h}` ab gelb oder schlechter (beidseitig), Gewitter ab „leicht“, Temperatur mit Stunde nur ab Gelb. Die Regeln stehen in `sms_format.md` §3.2 und §3.2a; `sms_threshold` wirkt nicht mehr (seit #4023 beim Speichern verworfen, per Datenlauf #4023 entfernt). Seit #2799 S7a2 folgen auch `CT`, `CL`, `DP` und `SU` der Ampel (unter Gelb `-`, z. B. `SU-`, `DP-`; `CT70@10` mit der ersten gelben Stunde) — byte-gleich zur SMS (`sms_format.md` §3.2a, v2.51). Seit #2799 S7a3a folgt auch die Schneehöhe `SD` der Ampel (Regel C): Wert bei Vorlage ohne Grenze oder ab Gelb (`SD25`, `SD80`), sonst `SD-`, kein `@h` (`sms_format.md` §3.6, v2.52). Seit #2799 S7a3b ist die Nacht-Tiefsttemperatur Ampel-Metrik der Mail; `N` steht wie in der SMS immer mit Zahl (`N4`, `N-3`), ohne Null-Form und ohne `@h` (`sms_format.md` v2.54). Seit #3816 (#3260 Schritt 5) steht die Bewölkung (`CT`/`CL`/`CM`/`CH`) wie in der SMS immer als Zahl (`CT70@13`, `CT70@13(95@16)`), ohne Wahl und ohne Stufenform (`sms_format.md` v2.60).

## 2. Unterschiede zur normalen SMS

| | SMS (`sms`) | Premium-SMS (`premium_sms`) |
|---|---|---|
| Absender | `sms_from`, Standard seit #3652 die Dienstnummer `4916092172595` (damit man auf jede SMS antworten kann; Staging nie die Prod-Nummer) | **fest** Dienstnummer `4916092172595` (`PREMIUM_SMS_SENDER`, gemeinsame Konstante `SERVICE_SENDER_NUMBER`) |
| Empfänger | `sms_to`, nur wenn bewiesen (`sms_verified_number`, #2406); `SmsRecipient.for_user` liest frisch aus `user.json`, nie `GZ_SMS_TO` (#1412 S4b) | **ausschließlich die gelernte Rückadresse** `premium_sms_reply_to` (`PremiumSmsRecipient.for_user`, #1412 S4b); `sms_to` wird nie gelesen |
| Fehlt das Ziel | Kanal gilt als nicht konfiguriert | **fail-closed mit Grund** (`ChannelBlockedError` → `blocked_channels`): `premium_sms_no_reply_address`, `premium_sms_reply_address_stale` (älter 30 Tage oder Zeitstempel in der Zukunft) |
| Tarif | `standard` + `premium` | **nur `premium`** (eigenes Gate `premium_sms_allowed`) |
| Tageskontingent | Zähler `sms` (Briefings + Alarme); Befehlsantworten zählen in den eigenen Zähler `sms_reply` (seit #3652: Free 0 / Standard 10 / Premium 15) | eigener Zähler `premium_sms` (Briefings + Alarme); Befehlsantworten zählen in den eigenen Zähler `premium_sms_reply` (15/Tag bei Premium) und verbrauchen nie das Alarm-Kontingent (`purpose="reply"`, ADR-0116; vorher Reply-Reserve +3 auf demselben Zähler, #2412) |
| Befehlseingang | **ja** seit #3652 von der bestätigten Handynummer eines SMS-Kontos an die Dienstnummer, Antwort per SMS (`sms_format.md` §1a, Stand dort noch vor #3652) | **ja**, s. §4 (Garmin-Rückkanal) |
| Transport | `SevenIoChannelBase.send` (gemeinsam, inkl. Sandbox-/Herkunftssperren) | dieselbe Basis |

## 3. Varianten

| Variante | Inhalt | Verdrahtung |
|---|---|---|
| Trip-Briefing | SMS-Briefingzeile | `Trip.report_config.send_premium_sms` |
| Ortsvergleich-Briefing | Orte-SMS-Text (`render_compare_sms`), je Ort die Token-Zeile der Trip-SMS (`O1 D15/19 W30@10(43@16) O2 …`, `sms_format.md` §5b, ADR-0125 seit #3172); über 153 Zeichen mit Grenze 153 neu gekürzt (wie Trip, #3100); Ampel je Ort mit Ortshöhe als Bezug (seit #2799 S7b1c, Text wie SMS, `sms_format.md` §3.2 und §5b) | `ComparePreset.send_premium_sms` (#2275) |
| Alarme (Änderung, Radar/Regen, amtlich, Entwarnung) | SMS-Alarmtext | `alert_channels.premium_sms`, Trip **und** Ortsvergleich, geteilte Auflösung `services/alert_channels.py` (ADR-0095); ohne gesetzte Schwelle nur Alarme der Dringlichkeit „hoch“ (Vorbelegung `HIGH`, ADR-0131) |
| Befehlsantwort | `CommandResult.confirmation_body` | `send_command_reply_premium_sms` |

**Änderungs-Alarm (#1737):** Der SMS-Alarmtext trägt am Ereignis-Token die Zeitspanne der betroffenen Stunden als `HH-HH` (ASCII-Bindestrich, GSM-7; Stufen-Tokens unverändert, ≤ 160 Zeichen). Stundenzeilen gibt es hier nicht; Vertrag in `sms_format.md` §3.4f.

**Radar-Verschärfung (#2848):** Ein Trip-Radar-Alarm, der per Mengen-Durchbruch (#2065) gegen einen Radar-Alarm desselben Ereignisses durchkommt, trägt nach dem Ortskopf und vor dem Radar-Token das Token `UP <Y>><X> ` (zuletzt gemeldete > jetzt gemessene Menge in mm, z. B. `UP 3.1>7.3`; ASCII/GSM-7, nie übersetzt). Der Platz ist vom Limit reserviert, Zonen-Kürzel weichen zuerst; die Premium-SMS-Grenze (153) bleibt eingehalten. Vertrag in `sms_format.md` §3.4g.

**Farbpaar (#2793 S2b):** Der Änderungs-Alarm trägt am Ereignis-Token das Farbpaar `:{X}>{Y}` (G/Y/O/R, z. B. `G40->55:Y>O`, Entwarnung `G55->35:O>Y`), vor `@HH-HH`, nie übersetzt, GSM-7; Gewitter (`TH:M->H`) und Beginn-Verschiebung ohne Suffix. Die Premium-SMS-Grenze (153) bleibt eingehalten. Seit #3556 trägt die Token-Zahl die Anzeige-Rundung der Metrik (Niederschlag `R4.6->5.4:Y>O`, Punkt-Dezimal). Vertrag in `sms_format.md` §3.4h.

**Radar-Alarm im Ortsvergleich mit mehreren Orten (#1767):** Lösen mehrere Orte gleichzeitig aus, nennt der Alarmtext jeden Ort mit Ortsnummer, sortiert nach Beginn (`1:R@14:05 3:R@14:40`), ohne Namenskopf; bei Platzmangel ` +k` am Ende (k = nicht genannte Orte). Derselbe Text wie SMS und Telegram-Kurzform, gerendert mit 140 Zeichen. Ein auslösender Ort unverändert (`Zermatt: R@14:05`). Vertrag in `sms_format.md` §3.4i.

## 4. Befehlseingang (Rückkanal)

- **Weg:** Garmin-Gerät schreibt an die Dienstnummer → seven.io-Journal. `premium_sms_poll`
  (Go-Cron `*/5`, zusätzlich Push-Kick über `POST /api/webhooks/sms/{secret}`, ADR-0088) →
  `POST /api/scheduler/inbound-sms` → `InboundSmsReader._poll_journal`.
- **Filter:** nur Journal-Einträge mit `to == SERVICE_NUMBER` (#2323); alles andere wird
  übersprungen.
- **Vorrang normale SMS (#3652):** Eine Nachricht an die Dienstnummer, deren Absender die bestätigte
  Handynummer genau eines SMS-Kontos ist, wird vor dem Lernen als normaler SMS-Befehl dem Konto
  zugeordnet (Antwort per SMS). Kollision mehrerer Konten → verworfen (fail-closed). Der Lernpfad
  unten läuft nur, wenn keine bestätigte Nummer passt; Go lehnt eine bestätigte Handynummer
  zusätzlich mit 409 `verified_phone` ab (`api_contract.md`, `POST /api/internal/premium-sms-learn`).
- **Zuordnung (ADR-0116):** Python meldet die Absendernummer (+ optional Verknüpfungs-Code am
  Textanfang: neu `XX`+5 Buchstaben+3 Ziffern, Bestandscodes `XX`+3 Buchstaben+3 Ziffern bleiben
  gültig; ohne I/L/O/0/1, Groß-/Kleinschreibung egal) an `POST /api/internal/premium-sms-learn`. Go
  löst auf **Premium-Konten** auf: ein **gültiger Code gewinnt immer**, auch gegen einen frischen
  Treffer eines anderen Kontos (Garmin vergibt Nummern aus einem Pool neu); sonst genau ein frischer
  Treffer auf gespeicherte `premium_sms_reply_to` → dieser Nutzer (ein Vertipper im Code kippt die
  eigene Zuordnung nicht); nie Fallback auf `default`. Bei Erfolg wird die Rückadresse gelernt und
  bei **allen anderen Konten entfernt** (eine Nummer gehört höchstens einem Konto). Ausgehend sendet
  `PremiumSmsRecipient.for_user` nur, wenn die Nummer genau einem Konto gehört (sonst
  `premium_sms_no_reply_address`).
- **Code:** mehrfach verwendbar, ohne Ablauf (unterwegs der einzige Weg zur Neuverknüpfung);
  „Code erneuern" im Konto entwertet den alten. Bremse gegen Durchprobieren: 3 Fehlversuche je
  Absendernummer und 30 insgesamt je gleitender Stunde.
- **Verbindung trennen:** `DELETE /api/auth/premium-sms-reply` (Konto-Karte) löscht Rückadresse und
  Zeitstempel; der Code bleibt bis zum Erneuern.
- **Mitteilung bei Änderungen (ADR-0116):** ein per Premium-SMS ausgeführter zustandsändernder
  Befehl (`pause`, `stop`, `weiter`, `ruhetag`, `startdatum`, `skip`) löst zusätzlich eine kurze
  Mitteilung per E-Mail (nur bestätigte Adresse) und Telegram (falls verbunden) aus: was, wann, über
  welchen Kanal, wie zurücknehmen. Höchstens 10 je Nutzer und Tag, fail-soft; lesende Befehle lösen
  nichts aus (`src/services/premium_sms_aenderungshinweis.py`).
- **Journal-Abruf:** `limit=100` je Abruf. Ist die Seite voll und überlappt nicht mit dem
  Lesezeiger, steht eine Warnung „möglicherweise abgeschnitten" im Log (Verhalten unverändert).
- **Befehl:** Text vor `inreachlink.com` (ohne Code) → `TripCommandProcessor`
  (`channel="premium_sms"`); ohne Namen wird das Ziel (Trip/Vergleich) aufgelöst, mehrdeutig →
  Hinweisantwort. Antwort per Premium-SMS an die gelernte Rückadresse.
- **Antwortlänge (#3133, PO-Entscheidung 2026-11-20):** jede Befehlsantwort ist genau **eine**
  Nachricht von höchstens 153 Zeichen; jede Antwort belegt genau einen Kontingentplatz
  (`premium_sms_reply`, ADR-0116). Keine automatische Aufteilung, kein Rest per Mail.
  - **Seiten:** `HILFE`/`HELP` (Trip und Orte) und `KUERZEL`/`CODES` kommen seitenweise
    (`src/services/premium_sms_pages.py`, `seiten`). Geschnitten wird nur zwischen ganzen
    Einträgen (Befehlszeile bzw. Kürzel-Eintrag); der Verweis auf die nächste Seite steht am Ende
    und zählt ins Budget, die letzte Seite trägt keinen. Nur ein einzelner Eintrag, der selbst
    länger als das Budget ist, wird hart mit `~` gekürzt (Grenzfall, Sicherheitsnetz). Folgeseite per Seitenzahl:
    `HILFE 2`, `KUERZEL 3` (auch mit vorangestelltem Namen und im ziellosen Zweig).
  - **Verweis für alle Konten englisch** (ADR-0104 Nr. 5, PO-Entscheidung 2026-11-20; Katalog
    `inbound.seite.*`, auf Premium immer `en`): „more: HELP 2" / „more: CODES 2". Jede Seite ist für
    de- und en-Konten byte-gleich. Deutsche Befehlswörter (`HILFE 2`, `KUERZEL 2`) werden weiter
    verstanden. Die de-Katalogtexte stehen nur für die Katalog-Parität und sind auf Premium unbenutzt.
  - **Ungültige Seitenzahl:** nicht numerisch oder ≤ 0 → Seite 1; größer als die Seitenzahl N →
    „HELP: pages 1-N" bzw. „CODES: pages 1-N" (alle Konten).
  - **Unbekannter Befehl:** eine englische Kurzfassung für alle Konten, „Unknown command. HELP
    lists all commands, CODES the codes." (`inbound.unbekannt.premium`), keine Seiten.
  - **Sicherheitsnetz:** `send_command_reply_premium_sms` (`notification_service.py`) faltet jeden Text
    (`fold_ascii`) und kürzt über 153 Zeichen hart mit `~` als letztem Zeichen (im Budget). Trifft
    datenabhängige Antworten (STATUS, JETZT, STRECKE o. Ä.; die Mehrdeutig-Rückfrage nur im Grenzfall
    unten); Inhalt geht dann verloren, das `~` zeigt es an.
  - **Mehrdeutig-Rückfrage (#3200, behoben 2026-11-20):** Der Rückfragetext für mehrdeutige Ziele
    (`antwort.mehrdeutig`, `_rueckfrage_text` in `src/services/trip_selection.py`) wird mit dem
    Kanal-Budget `CHANNEL_LIMITS["premium_sms"]` (153) gebaut, nicht mehr mit 160. Die Namen werden
    also so kurz gekürzt, dass Kandidaten und Antwort-Hinweis vollständig in 153 Zeichen passen; der
    zentrale Versand kürzt sie dann nicht mehr mit `~`. Rest-Limitation (bewusst hingenommen,
    Eindeutigkeit vor Länge): Werden Namen erst bei mehr Zeichen eindeutig, als in 153 passen, bleibt
    die kürzeste eindeutige Länge; dann kürzt der Versand mit `~` und die Liste kann abgeschnitten
    sein. Telegram-Rückfrage bleibt ungekürzt mit vollen Namen.
  - Das Seitenargument steht bewusst **nicht** in `_COMMAND_SPECS`; Telegram- und E-Mail-Wortlaut
    von HELP/CODES/unbekanntem Befehl bleiben unverändert.
  - **Ablösung (#2417):** Für `premium_sms` ersetzen die Seiten die früheren Segmentgrenzen aus
    `feat_2417_kurzform_englisch.md` (AC-8 HELP ≤ 3 Segmente, AC-9 CODES ≤ 5, Known Limitation
    „Segmentgrenze HELP/CODES"). Der Wortlaut gilt in der Vereinigung aller Seiten. Telegram und
    E-Mail bleiben unverändert. Die Spec von #2417 ist eingefroren und wird nicht editiert.
- **Koordinaten (#2327, ADR-0102):** Garmin hängt hinter den Link die Position an, z. B.
  `Heute inreachlink.com/gS5ySf-2sYCWmJQksXnjeHw  (46.6370, 12.7678)`. `extract_position` liest
  die **letzte** Klammer `(<lat>, <lon>)` mit Dezimalpunkt (tolerant gegen Leerzeichen, negative
  Werte, andere Nachkommastellen; Unsinn oder `|lat| > 90` / `|lon| > 180` → kein Fix). Der
  Befehlstext vor dem Link bleibt unverändert. Erst **nach** der Zuordnung durch Go und **vor** der
  Befehlsantwort ruft `_verarbeite_befehl` `record_position_fix` (`src/services/position_fix.py`):
  liegt der Punkt höchstens **100 m** neben der Strecke der Heute-Etappe **genau eines** Trips des
  Nutzers (Abstand zur Strecke, nicht zum Trackpunkt), wird der Lotfußpunkt in
  `data/users/<user_id>/position_fix.json` gespeichert (Read-Modify-Write, ein älterer
  Journal-Zeitstempel ersetzt keinen jüngeren). Wirkung: die Positionsquelle
  (`trip_segments.position_at_time` / `points_with_passage_times`, Keyword `user_id`) rechnet ab
  dem Fix statt ab der Planposition — zum Meldezeitpunkt am Fix selbst, danach nach Plan-Tempo
  seit der Meldung fortgeschrieben (begrenzt auf das Etappenende; nach Ankunft oder am Folgetag
  wieder Planposition) — für Briefing, Alarm, Radar und Befehle in
  allen vier Kanälen gleich. Eine **reine Positions-SMS** (kein Befehlstext) nimmt den Fix auf und
  wird **nicht** beantwortet.

## Sprache

Der Premium-SMS-Kanal ist Kurzform-Kanal (`_KURZFORM_KANAELE = ("premium_sms", "sms")`,
`src/services/trip_command_processor.py`). Die Kurzform ist in jeder Konto-Sprache unverändert
(ADR-0104, Präzisierung 2026-10-31; ADR-0042 Platzgrenze).

**Was bleibt:** Token-Zeile, Kürzel, `sms_code`, `compact_label`, `col_label`. Das Zeichenbudget in
GSM-7 ist für `sms` 160 Zeichen, für `premium_sms` 153 Zeichen (Premium-SMS-Trip-Briefing und alle
Premium-Befehlsantworten, #3100, #3133). Die Antworten auf Rückkanal-Befehle sind wie bisher englisch,
unabhängig vom Konto, auch Seitenverweis, Bereichsantwort und Unbekannt-Hinweis (#3133).

**Was sich ändert:** nur die Eingabe. Jedes Befehlswort wird in der deutschen oder englischen Form
erkannt (`wort` und `wort_en` in `_COMMAND_SPECS`).

**Woher:** Kürzel-Bedeutungen aus `sms.*` im Katalog (`src/i18n/messages/{de,en}/sms.json`).

**Prüfung:** Golden-Tests für die Kurzform (`tests/golden/sms/`, `tests/test_sms_golden.py`) und der
Token-Wächter `tests/test_metric_tokens_eingefroren.py`.

## 5. Quelle im Code

| Was | Datei:Zeile |
|---|---|
| Kanal, fester Absender, TTL 30 Tage | `src/output/channels/premium_sms.py:33`, `:49` |
| Empfänger-Auflösung / Sperrgründe | `src/output/channels/premium_sms.py:64` |
| Gemeinsamer seven.io-Transport | `src/output/channels/seven_io_base.py:166` |
| Zeichenbudget 153 | `src/output/renderers/channel_layout.py:55` |
| Trip-Briefing: SMS-Text (160) und Premium-Text (153) | `src/output/renderers/trip_report.py:477` (SMS), `:484–490` (`premium_sms_text`) |
| ASCII-Faltung | `src/utils/ascii_fold.py:51` |
| Kurzform-Kanäle | `src/services/trip_command_processor.py:782` |
| Tarif-Gate / Kontingent | `src/services/user_tier.py:73`, `:82`; `internal/model/tier.go:23` |
| Versand Briefing / Vergleich / Alarme | `src/services/notification_service.py:761`, `:1461`, `:1331`, `:1583`, `:2085` |
| Befehlsantwort (Sicherheitsnetz 153) | `src/services/notification_service.py:2260` (`send_command_reply_premium_sms`) |
| Seiten HILFE/KUERZEL, Verweis, Bereichsantwort (#3133) | `src/services/premium_sms_pages.py` (`seiten`, `paginate`, `kuerzen`); Weiche `src/services/trip_command_processor.py:1572` (`_premium_seite`) |
| Journal-Poll, Dienstnummer-Filter, Code-Zerlegung | `src/services/inbound_sms_reader.py:85`, `:96`, `:193`, `:239`, `:316` |
| Lern-Endpunkt (Go) | `internal/handler/premium_sms_connect.go:54`; TTL `internal/model/premium_sms.go:24` |
| Push-Kick | `internal/handler/inbound_webhooks.go:98` |
