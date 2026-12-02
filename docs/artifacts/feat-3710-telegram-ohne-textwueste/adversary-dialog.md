# Adversary Dialog — feat-3710-telegram-ohne-textwueste
Spec: docs/specs/modules/telegram_orte_steckbrief.md
Datum: 2026-12-02 12:30

## Checkliste
- [x] **Input:** Orte-Abo (1 bis n Orte), Telegram-Stil Normalstil/Langform, Empfaenger des Nutzers.
- [x] **Output:** 1 Kopf-Nachricht + n Ort-Nachrichten (HTML), in dieser Reihenfolge.
- [x] **Side effects:** n+1 Telegram-Sendungen; Mitschrift auf Staging je Nachricht; bei Teilfehler Zusatzhinweis.
- [x] **AC-1:** Given ein Orte-Abo mit drei Orten und Telegram im Normalstil / When das Briefing erzeugt wird / Then entsteht eine Kopf-Nachricht mit Abo-Name, Briefing-Art und Datum sowie der Zeile "3 Orte: a, b, c", und danach genau eine Nachricht je Ort in der Reihenfolge des Abos.
- [x] **AC-2:** Given ein Abo mit genau einem Ort / When das Briefing erzeugt wird / Then erhaelt der Nutzer eine Kopf-Nachricht und genau eine Ortsnachricht, und in keiner Telegram-Orte-Nachricht kommt das Wort "Ortsvergleich" oder "Vergleich" (DE) bzw. "comparison" (EN) vor.
- [x] **AC-3:** Given ein Ort mit amtlicher Warnung und mehreren Werten / When seine Nachricht erzeugt wird / Then beginnt sie mit dem fetten Ortsnamen mit Pin-Symbol, nennt die Warnung mit Ampelpunkt, fettem Namen und Zeitraum und zeigt die Werte je eine Zeile "Symbol Label Wert".
- [x] **AC-4:** Given Werte mit gruener und mit gelber oder schlechterer Ampel / When die Ortsnachricht erzeugt wird / Then tragen nur Werte ab gelb Ampelpunkt und Fettdruck, und eine Stundenangabe erscheint als "· 14 Uhr" (DE) bzw. "· 14:00" (EN), nie als "@14".
- [x] **AC-5:** Given ein Ort mit mehr Werten als Zeilen, fehlenden Werten, 3-Tages-Ausblick und Ersatzquellen / When seine Nachricht erzeugt wird / Then stehen restliche Werte, "ohne Wert: ...", der Ausblick als Pre-Tabelle und der Ersatzquellen-Hinweis in einem aufklappbaren Block, und die Nachricht bleibt unter 4096 Zeichen.
- [x] **AC-6:** Given ein Abo mit acht Orten und allen Werten (heute schneidet die 4096-Grenze Orte ab) / When das Briefing erzeugt und versendet wird / Then kommen alle acht Orte an (neun Nachrichten), und die Menge der Werte je Ort ist gleich der Menge im bisherigen Format.
- [x] **AC-7:** Given ein Ortsname mit "<" und "&" / When die Nachricht erzeugt und gesendet wird / Then ist das HTML gueltig (Zeichen escaped) und bei HTTP 400 geht der Versand ohne HTML-Modus mit gleichem Inhalt erneut raus.
- [x] **AC-8:** Given eine Nachrichtenliste, bei der eine Zustellung fehlschlaegt / When der Versand durchlaeuft / Then gehen Kopf und Orte in dieser Reihenfolge raus, der Nutzer erhaelt den Hinweis "unvollstaendig", und eine vorhandene Tastatur haengt nur an der letzten Nachricht.
- [x] **AC-9:** Given zwei Nutzer mit je eigenem Orte-Abo und eigenen Empfaengern / When beide Briefings versendet werden / Then bekommt jeder Nutzer nur die Nachrichten seiner Orte an seinen Chat, und kein Ort des anderen taucht auf.
- [x] **AC-10:** Given dasselbe Orte-Briefing / When es ueber E-Mail, SMS, Premium-SMS und Telegram erzeugt wird / Then enthalten alle Kanaele denselben Inhalt (Orte, Werte), und der Telegram-Kurzform-Stil bleibt eine Nachricht mit dem SMS-Text, Zeichen fuer Zeichen unveraendert.
- [x] **AC-11:** Given ein Nachhol-Briefing (catch-up) und eine nicht abrufbare amtliche Warnquelle / When die Kopf-Nachricht erzeugt wird / Then stehen der Nachhol-Hinweis und "Warnungen nicht abrufbar" in der Kopf-Nachricht, nicht in den Ortsnachrichten.
- [x] **AC-12:** Given ein Nutzer mit Sprache Englisch / When das Briefing erzeugt wird / Then sind alle neuen Nutzertexte englisch ("N places: ..." o. ae. aus dem Katalog), Protokoll-Token und Kuerzel bleiben unuebersetzt, und der Katalog-Paritaetstest bleibt gruen.
- [x] **AC-13:** Given ein Orte-Abo im Frontend-Kanalvorschau-Dialog / When die Telegram-Vorschau angefordert wird / Then zeigt sie die Nachrichten (Kopf, dann Orte) mit je einer Leerzeile dazwischen.
- [x] **AC-14:** Given eine echt zugestellte Staging-Orte-Mitschrift mit Kopf und Ortsnachrichten / When der Staging-Validator `kanal_validator.py --kontext vergleich` laeuft / Then endet er mit Exit 0, und bei fehlendem Ort, fehlendem Kopf oder dem Wort "Vergleich" endet er mit Exit ungleich 0.

## Dialog

### Runde 1
**Adversary:** Testlaeufe (benannt, Kern-Schicht): Lauf 1 alle 55 geaenderten Testdateien (1195 Tests) gruen (`adversary-tests-run1.txt`); Lauf 2 3710-Trio + `test_3574_telegram_orte_validator` + `test_adr_index_drift` = 172 gruen (`adversary-tests-3710.txt`); Lauf 3 119 betroffene, vom Implementierer nicht angefasste Dateien gruen (`adversary-tests-run2-unmodified.txt`); Katalog-Paritaet DE/EN gruen.
Mutationen (String-Ersetzung, externe Sicherung, je Restore `filecmp` identisch, Diffstat vor/nach gleich 79 Dateien +2273/-1353; Rohdaten `adversary-mutations.txt`, `mutations-2..6.txt`): telegram_blocks.py (M01, M02, N12-N14 gefangen; N15 aequivalent), notification_service.py (M03-M06, N17 gefangen; N16 ueberlebt -> F002), compare_briefing_aufbau.py (M07, M08 gefangen), scheduler_dispatch/report_config_resolver/compare_preview/placements_view (N01-N05 gefangen), comparison.py (N06-N11, R01-R06, R09-R11 gefangen; R07 ueberlebt -> F001), Hooks _telegram_pruefung_orte/_kanal_parser/kanal_validator/staging-Werkzeug (V01-V09, K01-K03 gefangen).
**Implementierer:** (nicht anwesend)

### Runde 2
**Adversary:** Wirkort: Versandweg send_one_compare_preset -> _apply_catchup_hint -> send_compare_report -> _send_compare_telegram laeuft im versand-Test ueber den echten Sender gegen Fake-Telegram-Server (Tastatur, Teilfehler HTTP 500, 400-Fallback). Testehrlichkeit: AC-6-Renderertest prueft nur Teilmenge (F003). Kurzform-Golden und E-Mail/SMS-Goldens unveraendert. Kein neues default im Diff; Zwei-Nutzer-Test mit getrennten Chats. Eigener Versuch 7124 Zeichen mit blockquote+pre: _truncate_html liefert 4096 Zeichen mit geschlossenen Tags. Teilzustellung zaehlt wie beim Trip nicht als sent (notification_service.py:999-1005). Vorschau liefert rohe HTML-Tags, kein Frontend-Konsument (F004).
**Implementierer:** (nicht anwesend)

### Runde 3
**Adversary:** Re-Check nach Fix-Loop (nur Tests geaendert; `src/output/renderers/comparison.py` und `src/services/notification_service.py` per `cmp` identisch zur Sicherung aus Runde 1/2, Diffstat src/.claude/hooks 12 Dateien +833/-467 unveraendert). Neue Tests sind echt (kein Mock-Theater): F001 `test_ac7_fehlertext_eines_ortes_escaped_html_gueltig` ruft den echten Renderer mit Ort `error="<Response [500]> & timeout"`, prueft `&lt;...&gt; &amp;`, `html_fehler == []` und Lesbarkeit; F002 `test_fehlkonfiguration_telegram_wird_durchgereicht_nicht_als_gesendet` laeuft ueber echtes `NotificationService.send_compare_report` mit echtem Token-Guard (Test-Modus ohne Test-Bot-Token), erwartet `OutputConfigError`, kein Ergebnis, nichts am Fake-Server; F003 `test_ac6_...` jetzt `Counter(_wertzeilen(msg)) == Counter(erwartete_zellen)` (Gleichheit statt Teilmenge).
Wiederholte Mutationen (String-Ersetzung, Sicherung in scratchpad/mut2, je Restore `cmp` identisch): R07 esc entfernt -> `test_ac7_fehlertext_eines_ortes_escaped_html_gueltig` ROT; N16 raise -> pass -> `test_fehlkonfiguration_telegram_wird_durchgereicht_nicht_als_gesendet` ROT; D1 sichtbare Werte doppelt -> 6+ Tests rot (u.a. AC-6); D2 ein zusaetzlicher Wert im aufklappbaren Block -> nur `test_ac6_acht_orte_neun_nachrichten_wertemenge_gleich` ROT (beweist, dass die Verschaerfung wirkt, vorher waere D2 gruen geblieben). Lauf `adversary-tests-run3.txt`: 3710-Trio + test_3574_telegram_orte_validator + test_adr_index_drift = 174 gruen, 0 rot.
**Implementierer:** (nicht anwesend)

### Runde 4
**Adversary:** Anlass: Rebase auf origin/main (Upstream d8278f720, #2799 S7b1c, bezugsbereinigte Ampel je Ort) loeste einen Konflikt in `render_compare_telegram` (Pruefling `src/output/renderers/comparison.py` geaendert). Konfliktaufloesung gelesen (`git diff HEAD`, Bereich `src/output/renderers/comparison.py:751-828`): Kopf wird einmal gebaut (`_telegram_kopf`, Zeile 797-799 Bereich), danach je Ort in Abo-Reihenfolge das outlook-Tupel `(enabled, metrics, formats, ampel_ort)` mit `ampel_ort = None if ampel is None else ampel_mit_bezug(ampel, bezug_fuer(loc_result.location))` (comparison.py:800-804); `_telegram_ort_nachricht` liest `outlook[3]` fuer Wertzeilen (comparison.py:845) UND Ausblick (comparison.py:851, `_telegram_ausblick`). Beide Absichten erfuellt: #3710 (Rueckgabe `[kopf] + [je Ort eine Nachricht]`, kein Kuerzen) und S7b1c (Ampel je Ort mit Ortshoehe, ohne Preset `None`, `TypeError` bei Ausblick ohne Preset unveraendert Zeile 793). Fehlerort: Ampel wird berechnet, Nachricht bleibt Kopf + Fehlertext.
Mutation (a): bezugsbereinigte Ampel durch globale `ampel` ersetzt (String-Ersetzung, Sicherung mut4/comparison.py.orig) -> `test_ac2_telegram_einfach_und_ausblick_je_ort` ROT und `test_ac6_fehlerort_bleibt_na_gueltige_orte_je_ort` ROT (test_2799_s7b1c_orte.py); Restore per `cp`, `cmp` identisch.
Frage (b), Anpassung von test_2799_s7b1c_orte.py keine Abschwaechung: Der Test zeichnet an der Stelle auf, an der die Ampel je Ort in den Bau eingeht (Arg-Position 5, `args[5][3]`, unveraendert). Aenderungen: (1) Aufzeichnungsziel `_telegram_location_block` -> `_telegram_ort_nachricht`, die Funktion, die es nach #3710 an dieser Stelle gibt (der alte Name existiert nicht mehr, ein Monkeypatch liefe ins Leere); (2) `_telegram` verbindet `[1:]`, also nur Ortsnachrichten, da die Kopf-Nachricht keine Ampel kennt; Pruefung `_pruefe_je_ort` und alle Assertions unveraendert (`git diff HEAD`: nur Docstring, Funktionsname, `[1:]`). Beweis der Wirksamkeit: Mutation (a) faellt rot, also schuetzt der Test weiterhin den Bezug je Ort, auch in Telegram.
Lauf `adversary-tests-run4.txt` (benannte Dateien: 3710-Trio steckbrief/validator/versand, test_2799_s7b1c_orte, test_orte_kompakt_golden, test_3574_telegram_orte_validator, test_adr_index_drift, test_amtliche_warnungen_golden, test_scheduler_texte_golden, test_golden_freigabe): 217 passed, 0 failed.
**Implementierer:** (nicht anwesend)

## Herkunft der Vorbedingungen

Fixtures, Fake-Telegram-Server und Mitschrift stammen aus dem RED-Commit ca3e1270b; Goldens neu vom Implementierer erzeugt (Diff gelesen: nur Telegram-Texte). Einzige spiegelnde Quelle: _plain_metric_cell fuer AC-6 (F003).

## Structured Findings

Finding:
  ID: F001
  Severity: MEDIUM
  Category: edge_case
  Code reference: src/output/renderers/comparison.py:836
  Description: Fehlertext eines Ortes wird mit esc() in die Ortsnachricht gesetzt; Mutation ohne esc bleibt in Zielsuite und 9 weiteren Dateien gruen (R07).
  Spec requirement: AC-7 - Nutzertexte escaped, HTML gueltig.
  Conflict: Absicherung ungetestet; ein Fehlertext mit < oder & brache das Telegram-HTML.
  Remediation: Test mit Ort, dessen error "<Response [500]> & timeout" enthaelt; html_fehler(msg) == [].
  Status: RESOLVED Runde 3: R07 faengt jetzt test_ac7_fehlertext_eines_ortes_escaped_html_gueltig

Finding:
  ID: F002
  Severity: MEDIUM
  Category: regression
  Code reference: src/services/notification_service.py:1830
  Description: _send_compare_telegram reicht OutputConfigError per raise durch (Interlock #1288/#1290); Mutation raise -> pass ueberlebt (N16): Methode meldet True, telegram faelschlich in sent_channels, aeusserer except (Zeile 1753) unerreichbar.
  Spec requirement: Implementation Details - Versandschleife wie send_trip_report; permanente Fehlkonfiguration darf nicht verschwinden.
  Conflict: Neu eingefuegtes Verhalten nirgends getestet.
  Remediation: Test mit fehlkonfiguriertem Sender: send_compare_report wirft, telegram nicht in sent_channels.
  Status: RESOLVED Runde 3: N16 faengt jetzt test_fehlkonfiguration_telegram_wird_durchgereicht_nicht_als_gesendet

Finding:
  ID: F003
  Severity: LOW
  Category: anti_pattern
  Code reference: tests/tdd/test_3710_telegram_orte_steckbrief.py:240
  Description: AC-6-Renderertest prueft nur Teilmenge (alt in neu), Erwartung aus derselben Zellenquelle wie der Renderer.
  Spec requirement: AC-6 - Wertemenge je Ort gleich.
  Conflict: Zusaetzliche oder doppelte Werte fielen nicht auf (Staging-Validator faengt sie).
  Remediation: Zusaetzlich Anzahl der Wertzeilen gegen len(erwartete_zellen) pruefen.
  Status: RESOLVED Runde 3: Counter-Gleichheit, D2 faengt test_ac6_acht_orte_neun_nachrichten_wertemenge_gleich

Finding:
  ID: F004
  Severity: LOW
  Category: spec_violation
  Code reference: src/services/compare_preview_service.py:79
  Description: Vorschau liefert Telegram-HTML (b, blockquote, pre) mit Leerzeile verbunden als Klartextfeld.
  Spec requirement: AC-13 - Nachrichten mit Leerzeile dazwischen.
  Conflict: Entspricht dem Wortlaut; ein spaeterer Frontend-Konsument saehe rohe Tags. Nur Hinweis.
  Remediation: Keine in dieser Scheibe.
  Status: ACCEPTED (LOW, Hinweis, keine Aenderung noetig)

## Confirmations

Confirmation:
  AC: AC-1
  Code reference: src/output/renderers/comparison.py:749
  Evidence: render_compare_telegram liefert Kopf plus je Ort eine Nachricht in Abo-Reihenfolge; _telegram_kopf (comparison.py:804); test_ac1 gruen; N11, R04, R11, M08, N01 rot.
  Status: CONFIRMED

Confirmation:
  AC: AC-2
  Code reference: src/output/renderers/comparison.py:804
  Evidence: ein Ort = 2 Nachrichten, Einzahlform aus Katalog; kein Vergleich/comparison (test_ac2 DE/EN gruen, V01 rot).
  Status: CONFIRMED

Confirmation:
  AC: AC-3
  Code reference: src/output/renderers/comparison.py:899
  Evidence: _telegram_warn_zeilen baut Punkt, fetten Namen, Zeitraum; Ortsname fett mit Pin (comparison.py:824); R05, R06 rot.
  Status: CONFIRMED

Confirmation:
  AC: AC-4
  Code reference: src/output/renderers/telegram_blocks.py:36
  Evidence: wert_zeile setzt Punkt und Fett nur ab gelb; Stunde ueber stunde(); Stufe aus _telegram_stufe (comparison.py:884); M01, N10, N12 rot.
  Status: CONFIRMED

Confirmation:
  AC: AC-5
  Code reference: src/output/renderers/comparison.py:852
  Evidence: 7 sichtbare Werte, Rest, ohne Wert, Ausblick pre, Ersatzquellen in einem blockquote expandable; Laenge < 4096; R01, R09, R10, N07, N08, N13, N14 rot.
  Status: CONFIRMED

Confirmation:
  AC: AC-6
  Code reference: src/services/notification_service.py:1814
  Evidence: 8 Orte = 9 Nachrichten ueber echten Sender und Mitschrift; M04, M06 rot; Teilmengen-Schwaeche F003.
  Status: CONFIRMED

Confirmation:
  AC: AC-7
  Code reference: src/output/renderers/telegram_blocks.py:25
  Evidence: esc() fuer Ort-, Abo-, Warnnamen; 400-Fallback gegen Fake-Server gruen; M02, R02, R03 rot; Luecke F001.
  Status: CONFIRMED

Confirmation:
  AC: AC-8
  Code reference: src/services/notification_service.py:1824
  Evidence: Reihenfolge, Hinweis unvollstaendig, Tastatur nur an letzter; M03, M05, M06 rot; Luecke F002.
  Status: CONFIRMED

Confirmation:
  AC: AC-9
  Code reference: src/services/scheduler_dispatch_service.py:1046
  Evidence: Versand je Nutzer mit eigener user_id; kein neues default im Diff; Zwei-Nutzer-Test prueft beide Chats.
  Status: CONFIRMED

Confirmation:
  AC: AC-10
  Code reference: src/services/compare_briefing_aufbau.py:166
  Evidence: Kurzform = [sms] unveraendert (Golden nicht angefasst, M07 rot); E-Mail/SMS-Goldens unveraendert; Paritaetstest gruen.
  Status: CONFIRMED

Confirmation:
  AC: AC-11
  Code reference: src/services/scheduler_dispatch_service.py:349
  Evidence: Nachhol-Hinweis nur in telegram_bubbles[0]; Warnungen nicht abrufbar nur im Kopf (comparison.py:817); N03, N06 rot.
  Status: CONFIRMED

Confirmation:
  AC: AC-12
  Code reference: src/i18n/messages/en/vergleich.json:48
  Evidence: neue Schluessel DE und EN identisch, Paritaetstests gruen, EN-Test gruen, N01, R11 rot.
  Status: CONFIRMED

Confirmation:
  AC: AC-13
  Code reference: src/services/compare_preview_service.py:79
  Evidence: Vorschau mit Leerzeile; N04 rot; placements_view_service.py:895-907 liest Nachricht 2; N05 rot.
  Status: CONFIRMED

Confirmation:
  AC: AC-14
  Code reference: .claude/hooks/_telegram_pruefung_orte.py:610
  Evidence: gueltig Exit 0, fehlender Ort/Kopf, Wort Vergleich, Altformat Exit != 0; V01-V09, K01-K03 rot (.claude/hooks/_kanal_parser.py:451, .claude/hooks/kanal_validator.py:726). Live-Teil Staging in /e2e-verify.
  Status: CONFIRMED

Confirmation:
  AC: AC-14b
  Code reference: src/services/report_config_resolver.py:236
  Evidence: report_type bis in den Kopf durchgereicht; N01, M08 rot; n+1 Sendungen und Mitschrift je Nachricht im versand-Test.
  Status: CONFIRMED

Confirmation:
  AC: AC-14
  Code reference: .claude/hooks/_kanal_parser.py:451
  Evidence: Parser zerlegt Orte-Mitschrift in Kopf und Ortsnachrichten; K01 rot.
  Status: CONFIRMED

Confirmation:
  AC: AC-14
  Code reference: .claude/hooks/kanal_validator.py:726
  Evidence: Validator Kontext vergleich; K02 rot, Exit != 0 bei fehlendem Ort/Kopf.
  Status: CONFIRMED

Confirmation:
  AC: AC-13
  Code reference: src/services/placements_view_service.py:895
  Evidence: liest Nachricht 2 der Liste; N05 rot.
  Status: CONFIRMED

## Verdict

VERIFIED: F001, F002, F003 durch Tests geschlossen und per Mutation (R07, N16, D1, D2) bewiesen; F004 LOW Hinweis ohne Handlungsbedarf. Runde 4: Konfliktaufloesung comparison.py (Rebase #2799 S7b1c) geprueft, Mutation globale Ampel in test_2799_s7b1c_orte.py gefangen, 217 gruen.

═══════════════════════════════════════
VERDICT: VERIFIED
═══════════════════════════════════════
The implementation withstood adversary testing.
Tests: 217 passed, 0 failed (Runde 4)
Edge cases: All checked, none broken
Regressions: None found
Checklist: 14/14 points proven

## Geprüfte Dateien

- sha256:8af8388dcc7a0e2ee4c3a2496cb59d3a26bf418ac7ff9442d4d7ba0fdc908cf4  .claude/hooks/_kanal_parser.py
- sha256:d47254a2d98bc851d38687130cf617302254fcff3b2612c4f99d4f3d9f7eb92a  .claude/hooks/_telegram_pruefung_orte.py
- sha256:42039f28d95c7fbfaa3972fabb20cffc04121fce810fd3d1df9f15f9b6747553  .claude/hooks/kanal_validator.py
- sha256:e82a6be233b0b5190131c37081fc985acc05de8c4bbae060e0b6cc26ff8dd522  src/i18n/messages/en/vergleich.json
- sha256:2e84a9c5bb0a72c0c56b61b1e6154398099112d54a775312d127fc40f21e24c5  src/output/renderers/comparison.py
- sha256:19aa89e1bca0bede9c038b9cf3781d6ce6fc9629125560d6b249da94510f257e  src/output/renderers/telegram_blocks.py
- sha256:4b54c26ab4a56f40f977e3dc554d92ab57b27a9f70221cee49f8c2da9d3e33da  src/services/compare_briefing_aufbau.py
- sha256:ccab891978064d7694b4aea367e65d518dbe2b792fd253ef69065f2abbc914a7  src/services/compare_preview_service.py
- sha256:cbb621aba3caf955ef4e52a4c54a82d97b908020c5325d34cedc7725ab8d3aad  src/services/notification_service.py
- sha256:e5e831701027641adabcfdd2f8aa03bae084595675f866f2da8f1bc0b719b6e5  src/services/placements_view_service.py
- sha256:18b9f4ef46cc2a90a4a730259040ac20ef3d8f491f0af089c6376f284c411c3c  src/services/report_config_resolver.py
- sha256:8807b85a37173dee1f277b837cf298790fa76679c9d5d4b0558bd2aded9bd2b6  src/services/scheduler_dispatch_service.py
- sha256:aede3c6e90f2850c02a48036218bb7b92a31b7d5fc12f6b465ac634994d98612  tests/tdd/test_3710_telegram_orte_steckbrief.py

## Prüfbasis

- base: 4d96b1e31a9b649cfa4c2a3da2f53fcaf69d53f7
- blob:58f0ad6eb67ec0376c85e99a5308e516ddce0f36  .claude/hooks/_kanal_parser.py
- blob:28cc1f14a42ec2191272b2598d5a411b80274d11  .claude/hooks/_telegram_pruefung_orte.py
- blob:52a1b6ca0932738523b6e1c57b36b1006b7e27b6  .claude/hooks/kanal_validator.py
- blob:08f1499daceb4e82e6f87596156d12fe3cc5215b  src/i18n/messages/en/vergleich.json
- blob:ad90156f1ecaf9041b95167fd7800938bf8f2b84  src/output/renderers/comparison.py
- blob:89e0fcf55374ea74920de756b20ad150b2b13605  src/output/renderers/telegram_blocks.py
- blob:95d87f1a75a7caa2b7921d5a776b711d699509c0  src/services/compare_briefing_aufbau.py
- blob:2598b52d4de7b561ff32d5030be01054e6485eb2  src/services/compare_preview_service.py
- blob:0979296fc438b3f61de11469c38194c15df65fb2  src/services/notification_service.py
- blob:c31df2475fb4a520aae7808425a01327f157724e  src/services/placements_view_service.py
- blob:291f12a19e35fadec2a6d9192f6cd8241c664ea8  src/services/report_config_resolver.py
- blob:9ef761be873d03b3bea83224346c56214498e0a6  src/services/scheduler_dispatch_service.py
- blob:cbe04c87a998a7d716e4fe84876ce1759e2673d7  tests/tdd/test_3710_telegram_orte_steckbrief.py
- fp:0f60b5978fa68bce01cd449189d3fe646181505307e52418e69e054fe8708a4e  .claude/hooks/_kanal_parser.py
- fp:940a223ed1065e3363184adce12f53254aff5718e80281953fd6af89f3a99f18  .claude/hooks/_telegram_pruefung_orte.py
- fp:302f375c0a5ff6809ab70c125494fc04b05da4f4a0bf879b673787baef0907a2  .claude/hooks/kanal_validator.py
- fp:f745b6013340e7b35f64a5ab01aae181b752f57288015c2933a3d7b5b5473dab  src/i18n/messages/en/vergleich.json
- fp:b45e1347c99214c05eebcc97e837c7d5ae9be6bcd532b6bd902b15b512ddaeab  src/output/renderers/comparison.py
- fp:ab7c04220978c356e44a8a9bf629169455ad2e75d2f4e7966c6e350088175e0c  src/output/renderers/telegram_blocks.py
- fp:7bd71ad19b491daf6c229b3b3bf8793858913af8b2c1fae2cb9897cc8dd50868  src/services/compare_briefing_aufbau.py
- fp:ae4e3ce436ec88e764fdaf2b05888d66d4b4bfd468e9352e027866d49691ef3d  src/services/compare_preview_service.py
- fp:2ff5ad8720ed8c14b5acd88d2ba5188f4d48e36e4d7c2d01e08f545f6c69c089  src/services/notification_service.py
- fp:8dba5babc15b2886b9d031d76105894f4e0db18b39263a4e825ded6fc2f28dfa  src/services/placements_view_service.py
- fp:484a8cd306ab34802059423bf388d238624d0f3d97a8f3b8bcd27d95f53f09d6  src/services/report_config_resolver.py
- fp:66dbbdd517ace430838738a21c82e752808cc919947fbf357fe1c85cc937fcff  src/services/scheduler_dispatch_service.py
- fp:60e6743a735eddeab6c7897b87c40156bbdf5208e73fc50815cf213a366980d1  tests/tdd/test_3710_telegram_orte_steckbrief.py
