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

### Runde 5
**Adversary:** Anlass: Nachbefund des Orchestrators — AC-3 („Werte je eine Zeile 'Symbol Label Wert'“, PO-Konzept #3710 Regel 2) war in Runde 1–4 faelschlich bestaetigt (Selbstkorrektur F005: Ampelpunkt/Fett/Label geprueft, Symbol nie an echter Ausgabe gelesen; Tests verlangten es nicht). Nachzug: Feld `symbol` im Metrik-Katalog fuer alle 32 Metriken (src/app/metric_catalog.py:112, Tabelle :1035, `replace` :1051), Renderer `wert_zeile` (src/output/renderers/telegram_blocks.py:36, :47-51), `_telegram_symbol`/`_telegram_wertzeilen` (src/output/renderers/comparison.py:883, :890), Editor-Beispielzellen strippen das Symbol (src/services/placements_view_service.py:914), Staging-Parser/-Validator mit Hand-Register und Soll/Ist-Symbolpruefung (.claude/hooks/_kanal_parser.py:297, :462, :548; .claude/hooks/_telegram_pruefung_orte.py:395) nach PO-override.
AC-3 an echter Renderer-Ausgabe (`compare_kanaltexte_rendern`, DE+EN, Ampel >= gelb, aufklappbarer Block): jede sichtbare und aufklappbare Wertzeile beginnt mit dem Katalog-Symbol (`🌡️ Temp max 11°C`, `💨 Wind 26 km/h`); ab gelb Ampelpunkt vor Symbol, Fett nur um „Label Wert“ (`🟡 🌧️ <b>Regen 2.4 mm</b>`, `🟠 ☔ <b>Rain probability 70%</b>`). AC-10: `git diff HEAD -- tests/golden` nur 8 Telegram-Dateien; alle 240 geaenderten Golden-/Fixture-Zeilen nach Entfernen von „Symbol + Leerzeichen“ identisch zu HEAD; kein SMS-/Mail-/Kurzform-/Premium-Golden im Diff.
Mutationen (mutations-7.txt, Sicherung scratchpad/mut5, je `cp` zurueck + `cmp` identisch): M1 Symbol im Renderer weg 53 rot; M2 falsches Wind-Symbol im Katalog 49 rot inkl. Drift-Waechter `test_telegram_wert_symbole_gleich_katalog_je_groesse`; M3 Symbol nur sichtbar 31 rot; M4 Ampelpunkt/Symbol vertauscht 63 rot; M4b Symbol im Fett 1 rot; M7 Strip in placements_view_service weg 6 rot; M9 `_telegram_symbol` leer 54 rot; M10/M11 Boeen ohne/mit falschem Symbol je 49 rot; M13 `replace` im Katalog weg 56 rot. test_3574-Anpassung (Regex `^((?:💨 )?)Wind \S+`) keine Abschwaechung: ersetzt weiter nur den Wert, `assert kaputt != msgs` und „Roh statt Einfach“ unveraendert.
Hook-Mutationen nicht gelaufen (F007 LOW, Schreibsperre fuer Pfade unter .claude/hooks im Adversary-Kontext); Soll/Ist-Pruefung durch `test_ac14_falsches_symbol_faellt_durch` und `test_ac14_fehlendes_symbol_im_aufklappbaren_block_faellt_durch` (Exit != 0, Meldung nennt „Symbol“) abgedeckt; Hand-Register durch Drift-Waechter (M2 rot).
Lauf `adversary-tests-run5.txt`: 834 passed, 0 failed (3710-Trio, test_3574, Register-Drift, test_compare_channel_layouts_3039(+fixloop), Einstellung-Auslieferung-Kette, test_2799_s7b1c_orte, Golden-Tests, test_golden_freigabe, test_adr_index_drift, Placements-Tests).
**Implementierer:** (nicht anwesend)

### Runde 6
**Adversary:** Anlass: Rebase auf main brachte #3342 (Orte Vortag-Vergleich, Mail ausfuehrlich + Telegram); Konflikte in comparison.py, compare_briefing_aufbau.py, report_config_resolver.py aufgeloest. Vortag-Zeile steht in jeder Ort-Nachricht unter den sichtbaren Wertzeilen, vor dem aufklappbaren Block, nie im Kopf (src/output/renderers/comparison.py:876, :888); `report_type` laeuft Resolver (src/services/report_config_resolver.py:318) -> Aufbau (src/services/compare_briefing_aufbau.py:273) -> Renderer (src/output/renderers/comparison.py:823). Test-Anpassung test_orte_vortag_vergleich_3342.py (Diff a3e2a5de1..fbfbf41bf gelesen) verschaerft AC-10 (genau 1x je Ort, nie im Kopf), F003 unveraendert.
Mutationen (Sicherung scratchpad/mut6, cp + cmp identisch): M1 Zeile weg, M4 in Kopf, M5 Slot fest evening, M6 Kopf-report_type gekappt, M7 vortag=None je Ort, M8 report_type=None im Aufbau, M9 vortag={} im Aufbau, M10 Resolver-Feld weg, M11 Schalter ignoriert -> alle rot. M12 aequivalent (narrow.py:400). M2 (unescaped), M3 (Position), M13 (Vorschau-Default) nicht rot -> F-R6-1..3 LOW.
Lauf `adversary-tests-run6.txt`: 76 passed, 0 failed. Entwickler-Lauf nach Rebase `test-rebase-3342-output.txt`: 2647 passed, 0 failed (99 benannte Dateien).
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

Confirmation:
  AC: AC-3 (Runde 5, Selbstkorrektur F005)
  Code reference: src/app/metric_catalog.py:1035
  Code reference: src/output/renderers/telegram_blocks.py:47
  Code reference: src/output/renderers/comparison.py:883
  Evidence: Symbol je Wertzeile an echter Renderer-Ausgabe DE+EN, sichtbar und aufklappbar; M1/M3/M4/M9/M13 rot.
  Status: CONFIRMED

Confirmation:
  AC: AC-14 (Runde 5, Symbolpruefung im Staging-Validator)
  Code reference: .claude/hooks/_telegram_pruefung_orte.py:395
  Code reference: .claude/hooks/_kanal_parser.py:462
  Code reference: .claude/hooks/kanal_validator.py:726
  Evidence: test_ac14_falsches_symbol_faellt_durch, test_ac14_fehlendes_symbol_im_aufklappbaren_block_faellt_durch (Exit != 0); Drift-Waechter Hand-Register == Katalog (M2 rot).
  Status: CONFIRMED

Confirmation:
  AC: AC-13 (Runde 5, Editor-Beispielzellen)
  Code reference: src/services/placements_view_service.py:914
  Evidence: Symbol-Strip entfernt -> test_placements_tabelle_endpoint, test_3373, test_3101 rot (M7).
  Status: CONFIRMED

Finding:
  ID: F-R6-1
  Severity: LOW
  Category: edge_case
  Code reference: src/output/renderers/comparison.py:876
  Description: Position der Vortag-Zeile (unter Wertzeilen, vor aufklappbarem Block) von keinem Test bewacht (M3 gruen).
  Spec requirement: #3342 AC-10 verlangt nur "in jedem Ortsblock"; Position ohne AC.
  Conflict: keine Spec-Verletzung, Testluecke.
  Remediation: Positionspruefung in test_ac10_telegram_zeile_je_ort.

Finding:
  ID: F-R6-2
  Severity: LOW
  Category: security
  Code reference: src/output/renderers/comparison.py:888
  Description: esc() der Vortag-Zeile ungeprueft (M2 gruen); Zeile enthaelt heute nur feste Labels und Zahlen.
  Spec requirement: Telegram-HTML-Konvention.
  Conflict: reine Vorsorge, heute nicht wirksam.
  Remediation: Test mit '&' im Label oder akzeptieren.

Finding:
  ID: F-R6-3
  Severity: LOW
  Category: edge_case
  Code reference: src/services/compare_briefing_aufbau.py:273
  Description: Vorschau-Default report_type "morning" ohne Test (M13 gruen); konsistent mit Versand am Ortstag (scheduler_dispatch_service.py:262) und #3342 AC-8.
  Spec requirement: #2983 Vorschau == Versand.
  Conflict: keine Verletzung.
  Remediation: Test fuer compare_kanaltexte_rendern mit report_type=None.

Confirmation:
  AC: Runde 6 #3342 AC-10 je Ort, nie im Kopf
  Code reference: src/output/renderers/comparison.py:876
  Evidence: M1, M4, M7, M9, M11 rot.
  Status: CONFIRMED

Confirmation:
  AC: Runde 6 #3342 F003 Slot-Folge
  Code reference: src/services/report_config_resolver.py:318
  Evidence: M5, M8, M10 rot (test_f003).
  Status: CONFIRMED

Confirmation:
  AC: Runde 6 #3342 AC-1/AC-11 Schalter aus, Kurzform byte-gleich
  Code reference: src/services/compare_briefing_aufbau.py:94
  Evidence: M11 rot; test_ac11_sms_premium_und_kurzform_byte_gleich gruen (Kurzform-Zweig compare_briefing_aufbau.py:262).
  Status: CONFIRMED

## Verdict

VERIFIED: F001, F002, F003 durch Tests geschlossen und per Mutation (R07, N16, D1, D2) bewiesen; F004 LOW Hinweis ohne Handlungsbedarf. Runde 4: Konfliktaufloesung comparison.py (Rebase #2799 S7b1c) geprueft. Runde 5: F005 (AC-3 Symbol, HIGH) behoben und per 10 Mutationen bewiesen; F006 LOW (Notiz-Feld in FREIGABE.json) und F007 LOW (Hook-Mutationen nicht gelaufen, durch AC-14-Tests und Drift-Waechter abgedeckt) offen ohne Blockade. Runde 6: Zusammenfuehrung mit #3342 (Vortag-Vergleich) per 10 Mutationen bewiesen; F-R6-1..3 LOW (Testluecken, keine Spec-Verletzung). F006 behoben (Notiz an den Telegram-Freigabe-Eintraegen, PO-go 2026-12-03).

═══════════════════════════════════════
VERDICT: VERIFIED
═══════════════════════════════════════
The implementation withstood adversary testing.
Tests: 76 passed, 0 failed (Runde 6); 2647 passed, 0 failed (Rebase-Lauf)
Edge cases: All checked, none broken
Regressions: None found
Checklist: 14/14 points proven

## Geprüfte Dateien

- sha256:ed9e2d4a922d49529bceecfac1a3e824aa7841dad67dcb2d926d180a20fd7176  .claude/hooks/_kanal_parser.py
- sha256:cbc664b94c23f05ddfc307d894dfbb1575b73946245360a144e90d5fe4095ddc  .claude/hooks/_telegram_pruefung_orte.py
- sha256:42039f28d95c7fbfaa3972fabb20cffc04121fce810fd3d1df9f15f9b6747553  .claude/hooks/kanal_validator.py
- sha256:7352df289a3448ebd2bd1b89403f47b0a73217b0b1bcf2ac80ef06e975bf4ea1  src/app/metric_catalog.py
- sha256:e82a6be233b0b5190131c37081fc985acc05de8c4bbae060e0b6cc26ff8dd522  src/i18n/messages/en/vergleich.json
- sha256:ecbc913a5bbe94404a43a3c9ce53762f0526927b559ed45cd6536270c6b0b388  src/output/renderers/comparison.py
- sha256:e915a607dc25950520ed340af6895172506715c86e5a3d4006d6f5c8b682ca38  src/output/renderers/telegram_blocks.py
- sha256:4b54c26ab4a56f40f977e3dc554d92ab57b27a9f70221cee49f8c2da9d3e33da  src/services/compare_briefing_aufbau.py
- sha256:ccab891978064d7694b4aea367e65d518dbe2b792fd253ef69065f2abbc914a7  src/services/compare_preview_service.py
- sha256:cbb621aba3caf955ef4e52a4c54a82d97b908020c5325d34cedc7725ab8d3aad  src/services/notification_service.py
- sha256:69cd05689fd621dcba00138c3ec71c8c4c38e9229fc2cd1ece884afd6e849143  src/services/placements_view_service.py
- sha256:18b9f4ef46cc2a90a4a730259040ac20ef3d8f491f0af089c6376f284c411c3c  src/services/report_config_resolver.py
- sha256:8807b85a37173dee1f277b837cf298790fa76679c9d5d4b0558bd2aded9bd2b6  src/services/scheduler_dispatch_service.py
- sha256:d1cedd38489463e9aeae6705452a3c9f1a2165e0e3775430c47fc74b65439e33  tests/tdd/test_3710_telegram_orte_steckbrief.py

## Prüfbasis

- base: c73833bee6e28368cacb3cdb6f65d39ddd686855
- blob:87397868e219019e6f3b19f22357187928ae0d05  .claude/hooks/_kanal_parser.py
- blob:ddd7e507d0e2c5de56ef0c67043c4075c2c9857f  .claude/hooks/_telegram_pruefung_orte.py
- blob:52a1b6ca0932738523b6e1c57b36b1006b7e27b6  .claude/hooks/kanal_validator.py
- blob:5a5c273712c1184ef78da474f7fc10d2ca0c7134  src/app/metric_catalog.py
- blob:08f1499daceb4e82e6f87596156d12fe3cc5215b  src/i18n/messages/en/vergleich.json
- blob:b21f510a17549285c56e3b61d697a450c87acd03  src/output/renderers/comparison.py
- blob:145b3eb493b5e8de1fe9e18e0b8ac4d652f99b35  src/output/renderers/telegram_blocks.py
- blob:95d87f1a75a7caa2b7921d5a776b711d699509c0  src/services/compare_briefing_aufbau.py
- blob:2598b52d4de7b561ff32d5030be01054e6485eb2  src/services/compare_preview_service.py
- blob:0979296fc438b3f61de11469c38194c15df65fb2  src/services/notification_service.py
- blob:a0f0a62b83240fc16e07739c94b786462a82f355  src/services/placements_view_service.py
- blob:291f12a19e35fadec2a6d9192f6cd8241c664ea8  src/services/report_config_resolver.py
- blob:9ef761be873d03b3bea83224346c56214498e0a6  src/services/scheduler_dispatch_service.py
- blob:ee78cf95cbe29174aae0c718883b6585eea652d7  tests/tdd/test_3710_telegram_orte_steckbrief.py
- fp:2751cf1bbe9efb01b10e76e239cacc9fbe603e7f25bd2df05a02b893b23447b0  .claude/hooks/_kanal_parser.py
- fp:00672292dd660fd013ac0f28bc853070f66f6ec028fab108d0ac7a7bf827b0d8  .claude/hooks/_telegram_pruefung_orte.py
- fp:302f375c0a5ff6809ab70c125494fc04b05da4f4a0bf879b673787baef0907a2  .claude/hooks/kanal_validator.py
- fp:5c297a99fa4b1347ab220d1a5263e38480f461becb95346b68ff01616046e948  src/app/metric_catalog.py
- fp:f745b6013340e7b35f64a5ab01aae181b752f57288015c2933a3d7b5b5473dab  src/i18n/messages/en/vergleich.json
- fp:8a39552b2054de85c32ccd61bbca8856f1ed48b896c75b685fc0ee98b113fd84  src/output/renderers/comparison.py
- fp:81479e138fa0f59bee9ad2ea92dedaeafdae7a3788bae5b85e1666726364abce  src/output/renderers/telegram_blocks.py
- fp:7bd71ad19b491daf6c229b3b3bf8793858913af8b2c1fae2cb9897cc8dd50868  src/services/compare_briefing_aufbau.py
- fp:ae4e3ce436ec88e764fdaf2b05888d66d4b4bfd468e9352e027866d49691ef3d  src/services/compare_preview_service.py
- fp:2ff5ad8720ed8c14b5acd88d2ba5188f4d48e36e4d7c2d01e08f545f6c69c089  src/services/notification_service.py
- fp:ba43e7e6b7e4a3ad3311bff7f1c7c4855eed80c3cc62eaea6fe26d533e1b587b  src/services/placements_view_service.py
- fp:484a8cd306ab34802059423bf388d238624d0f3d97a8f3b8bcd27d95f53f09d6  src/services/report_config_resolver.py
- fp:66dbbdd517ace430838738a21c82e752808cc919947fbf357fe1c85cc937fcff  src/services/scheduler_dispatch_service.py
- fp:7340385e22d9358e0e50923e799bcc245e38e972fcbe2bdbeb6256d48b39ace5  tests/tdd/test_3710_telegram_orte_steckbrief.py

## Geprüfte Dateien

- sha256:ed9e2d4a922d49529bceecfac1a3e824aa7841dad67dcb2d926d180a20fd7176  .claude/hooks/_kanal_parser.py
- sha256:cbc664b94c23f05ddfc307d894dfbb1575b73946245360a144e90d5fe4095ddc  .claude/hooks/_telegram_pruefung_orte.py
- sha256:42039f28d95c7fbfaa3972fabb20cffc04121fce810fd3d1df9f15f9b6747553  .claude/hooks/kanal_validator.py
- sha256:fd2529981fb75bb01d33eeff2df0b9dfba83da3d02a68ad2763478bd6f88c6e4  src/app/metric_catalog.py
- sha256:9ab29d77484f15c8f5e976a367e08fae5102bee529f1b547afda9b67fedcf87f  src/i18n/messages/en/vergleich.json
- sha256:f86e7162738d0a3a4e4115a517dde7efa78c4233592271e05532c95bfe8b5dcc  src/output/renderers/comparison.py
- sha256:e915a607dc25950520ed340af6895172506715c86e5a3d4006d6f5c8b682ca38  src/output/renderers/telegram_blocks.py
- sha256:2b1a0b9995229569bca46706fa70bed7f242e574e53b0ed7b8e537c6cc75a167  src/services/compare_briefing_aufbau.py
- sha256:ccab891978064d7694b4aea367e65d518dbe2b792fd253ef69065f2abbc914a7  src/services/compare_preview_service.py
- sha256:fbfec3afcf8c0230e391cf84bb3f9eda8917e8288312f66e1fd412bb44e9c30f  src/services/notification_service.py
- sha256:d0461e319db916f1a241f03967bc2ae56abb1f0259959b865e25586983ab49da  src/services/placements_view_service.py
- sha256:d826a8f7fbc258ee9a40f46550bf0458069650ff99c916c7ea5f44ab5671cec2  src/services/report_config_resolver.py
- sha256:697d1665542e6df8ebcb5009006fc1dd5cc35b52374cfb8506ba3419bc95338a  src/services/scheduler_dispatch_service.py
- sha256:d1cedd38489463e9aeae6705452a3c9f1a2165e0e3775430c47fc74b65439e33  tests/tdd/test_3710_telegram_orte_steckbrief.py

## Prüfbasis

- base: b6d979b80a813d68a60ea86147f5ffe3dd02b58b
- blob:87397868e219019e6f3b19f22357187928ae0d05  .claude/hooks/_kanal_parser.py
- blob:ddd7e507d0e2c5de56ef0c67043c4075c2c9857f  .claude/hooks/_telegram_pruefung_orte.py
- blob:52a1b6ca0932738523b6e1c57b36b1006b7e27b6  .claude/hooks/kanal_validator.py
- blob:632737eeacadfa94cf513ce77cf1068310d5b9a8  src/app/metric_catalog.py
- blob:598074f31b7c8dd84fe3449343eddc85221a8e5c  src/i18n/messages/en/vergleich.json
- blob:d2b75196a598f84400a06994fd663f35475c062e  src/output/renderers/comparison.py
- blob:145b3eb493b5e8de1fe9e18e0b8ac4d652f99b35  src/output/renderers/telegram_blocks.py
- blob:74ba680b05965c5f6edd5186f2cb86d3fcf4b447  src/services/compare_briefing_aufbau.py
- blob:2598b52d4de7b561ff32d5030be01054e6485eb2  src/services/compare_preview_service.py
- blob:fd43d48f79199a0c9662aa1014c766684654bff5  src/services/notification_service.py
- blob:6eeddb7362251b23d5815cc5b78e9341bc560a01  src/services/placements_view_service.py
- blob:dbb5680c1526e47509f0a8a2502a9d7a23a9ab4f  src/services/report_config_resolver.py
- blob:d8e3d32b0a9769f8723a96f29e13ab605f97db17  src/services/scheduler_dispatch_service.py
- blob:ee78cf95cbe29174aae0c718883b6585eea652d7  tests/tdd/test_3710_telegram_orte_steckbrief.py
- fp:2751cf1bbe9efb01b10e76e239cacc9fbe603e7f25bd2df05a02b893b23447b0  .claude/hooks/_kanal_parser.py
- fp:00672292dd660fd013ac0f28bc853070f66f6ec028fab108d0ac7a7bf827b0d8  .claude/hooks/_telegram_pruefung_orte.py
- fp:302f375c0a5ff6809ab70c125494fc04b05da4f4a0bf879b673787baef0907a2  .claude/hooks/kanal_validator.py
- fp:5c297a99fa4b1347ab220d1a5263e38480f461becb95346b68ff01616046e948  src/app/metric_catalog.py
- fp:f745b6013340e7b35f64a5ab01aae181b752f57288015c2933a3d7b5b5473dab  src/i18n/messages/en/vergleich.json
- fp:b5d1f4dc67451d1ca9ead3fd7c2056b9ba10a8790b4911b1d48db0ff48ea9ac3  src/output/renderers/comparison.py
- fp:81479e138fa0f59bee9ad2ea92dedaeafdae7a3788bae5b85e1666726364abce  src/output/renderers/telegram_blocks.py
- fp:343898cc162a8928f8faf46438a8538b91c1bb36d5e544c7f0fd0789edd1a5a9  src/services/compare_briefing_aufbau.py
- fp:ae4e3ce436ec88e764fdaf2b05888d66d4b4bfd468e9352e027866d49691ef3d  src/services/compare_preview_service.py
- fp:2ff5ad8720ed8c14b5acd88d2ba5188f4d48e36e4d7c2d01e08f545f6c69c089  src/services/notification_service.py
- fp:ba43e7e6b7e4a3ad3311bff7f1c7c4855eed80c3cc62eaea6fe26d533e1b587b  src/services/placements_view_service.py
- fp:484a8cd306ab34802059423bf388d238624d0f3d97a8f3b8bcd27d95f53f09d6  src/services/report_config_resolver.py
- fp:66dbbdd517ace430838738a21c82e752808cc919947fbf357fe1c85cc937fcff  src/services/scheduler_dispatch_service.py
- fp:7340385e22d9358e0e50923e799bcc245e38e972fcbe2bdbeb6256d48b39ace5  tests/tdd/test_3710_telegram_orte_steckbrief.py
