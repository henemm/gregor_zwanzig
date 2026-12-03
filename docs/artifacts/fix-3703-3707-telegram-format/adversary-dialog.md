# Adversary Dialog — fix-3703-3707-telegram-format
Spec: docs/specs/modules/fix_3703_3707_telegram_format.md
Datum: 2026-12-03 20:34

## Checkliste
- [x] **Input:** Telegram-Trip-Nachricht eines EN-Kontos mit Hinweiszuständen; Temperaturwerte zwischen -1 und 0; Windrichtung als Gradzahl.
- [x] **Output:** Hinweise im Katalogtext der Kontosprache; "0°C" statt "-0°C"; "131°" in allen Kanälen.
- [x] **Side effects:** Mail-Inhalt ändert sich minimal (Leerzeichen entfällt), daher müssen Mail-Validatoren und Renderer-Commit-Gate frisch grün laufen.
- [x] **AC-1:** Given ein Konto mit Sprache Englisch und ein Trip-Segment mit official_alerts_unavailable=True / When die Telegram-Trip-Nachricht gerendert wird / Then steht der Hinweis auf Englisch (Katalogtext "en") in der Nachricht und kein deutscher Text; bei einem deutschen Konto bleibt er deutsch
- [x] **AC-2:** Given ein Konto mit Sprache Englisch und der Ausblick-Zustand UNAVAILABLE im Telegram-Trip / When die Nachricht gerendert wird / Then ist der Ausblick-Hinweis (narrow.py:1097) auf Englisch
- [x] **AC-3:** Given ein Temperaturwert knapp unter 0 wie -0.3 oder -0.5 / When er über format_value ausgegeben wird / Then lautet die Ausgabe "0°C" und nie "-0°C"; -0.6 bleibt "-1°C"
- [x] **AC-4:** Given eine Windrichtung in Roh-Darstellung (131 Grad) / When Telegram-Orte, Mail-HTML und Mail-Klartext gerendert werden / Then lautet die Anzeige in allen drei Kanälen "131°" ohne Leerzeichen; die Einfach-Darstellung zeigt weiter die Himmelsrichtung
- [x] **AC-5:** Given Temperaturen wie -0.3 in den Nebenstellen (Befehlsantworten des trip_command_processor, Mail-Ausblick outlook.py, compare_html.py:192) / When die Texte erzeugt werden / Then erscheint dort kein "-0"
- [x] **AC-6:** Given der Mail-Validator email_spec_validator und das Renderer-Gate / When sie gegen eine Mail mit "131°" laufen / Then akzeptiert der Validator die Form und die Mail-Validatoren samt Renderer-Gate bleiben grün (Kern-Schicht: Validator-Regex deterministisch gegen gerenderte Mail; Live-Lauf gegen echt zugestellte Staging-Mail in `/e2e-verify`)

## Dialog

### Runde 1
**Adversary:** Alle neun benannten Testdateien (Diff-Tests + angepasste Alt-Tests) laufen gruen (adversary-pytest.txt, 1 Skip: test_feat_3228 Zeile 270 "Segment-IDs nur im Briefing-Soll", unveraendert). Validator-/Matrix-Suite ebenfalls gruen (adversary-pytest-validatoren.txt: test_briefing_modus_matrix_sprachen, test_3573/3574/3710 Telegram-Validatoren, test_3156, test_vergleichs_mail_validator_zweisprachig, compare_validator-Tests). Edge-Probe format_value("temperature"): -0.0, -0.49, -0.5, -0.051, -0.004 -> "0°C"; -0.51 -> "-1°C"; None -> "–"; wind_direction 0/360 -> "0°"/"360°"; NaN -> "nan°C" (kein neues Verhalten). Es gibt nur °C-Anzeige im Pfad (kein Fahrenheit). Telegram EN mit allen OutlookState-Werten + unavailable=True gerendert: kein deutscher Hinweistext (Probe ausserhalb der Tests).
Code reference: src/output/renderers/narrow.py:937 (Hinweis lang=lang), src/output/renderers/narrow.py:1097 (Ausblick lang=lang), src/output/metric_format.py:99 (round_text), src/output/metric_format.py:97 (_NO_SPACE_UNITS), src/output/renderers/comparison.py:77 (_PLAIN_FMT ueber format_value), src/output/renderers/email/compare_html.py:193 und :781-785, src/output/renderers/email/outlook.py:253-254, src/output/renderers/email/compact_compare.py:120-123, src/services/trip_command_processor.py:2128 / :2494 / :2648, .claude/hooks/email_spec_validator.py:719.
Mutationen (String-Ersetzung, Sicherung im Scratchpad, nach jeder Mutation zurueckkopiert; abschliessend Diff gegen Sicherung leer, git status nur die zwei vorher vorhandenen untracked Dateien, Diffstat 22 files/+529/-50 unveraendert):
M1 narrow.py:937 lang entfernt -> KILLED (test_ac1). M2 narrow.py:1097 lang entfernt -> KILLED (test_ac2). M3 round_text Negativnull-Strip aus -> KILLED (8). M4 "°" aus _NO_SPACE_UNITS -> KILLED (13, u.a. Telegram-Orte test_k8). M5 "°" aus compare_html _fmt_metric-Tupel -> KILLED (38). M7 _fmt_deg ohne round_text -> KILLED. M8a/b outlook n_str/d_str -> KILLED. M10a/b _fmt_day_agg -> KILLED. M11a/b _fmt_timeline -> KILLED. M12 Validator-Regex zurueck auf Leerzeichenform -> KILLED (30).
UEBERLEBT: M6 compare_html.py:781 round_text -> f-String; M9 trip_command_processor.py:2128 Abruf-Spalte round_text -> .0f; M13 compact_compare.py:123 .strip() entfernt (aequivalent).
**Implementierer:** Test-Luecken fuer M6 und M9 schliessen (siehe Findings).

### Runde 2
**Adversary:** Nachbohren auf M6/M9: _fmt_metric ist erreichbar (compare_html.py:879, katalog-gesteuerte Zeilen); Probe _fmt_metric(-0.3,0,"°C") liefert "0°C" (Verhalten korrekt), aber kein Test bindet es. M9 (Abruf-Spalte Temperatur der Befehlsantwort) korrekt, aber ungeschuetzt: test_ac5 deckt nur _fmt_day_agg und _fmt_timeline. Weitere "-0"-Stellen: src/output/adapters/trip_result.py:106-159 (.1f, "-0.0°C" moeglich) wird nur von cli.py/text_report genutzt, nicht von Telegram/Mail, ausserhalb AC-5 -> Hinweis (LOW). helpers.py:940 int(val) fuer Windrichtung roh schneidet ab, unveraendert, nicht Spec. Weitere deutsche Hartkodierung im Telegram-Trip-Pfad: keine gefunden. Alt-Tests im Diff nur auf das neue Format "131°" angepasst (kein Aufweichen).
**Implementierer:** offen.

### Runde 3 (nach Fix)
**Adversary:** Neue Tests aus Commit f1da68208 geprueft (Zweig zuvor auf origin/main umgesetzt, Produktivcode unveraendert): test_ac5_compare_html_fmt_metric_ohne_minus_null ruft die echte _fmt_metric; test_ac5_compare_html_uebersichtszeile_temperatur_kein_minus_null rendert ueber die echte _render_overview_row (Aufrufer von _fmt_metric, compare_html.py ~879) mit echtem LocationResult; test_ac5_stundenabruf_temperatur_kein_minus_null laeuft durch process() -> _handle_hours_drilldown im Telegram-Kanal mit echtem Snapshot (t2m_c=-0.3) und prueft "0°C" vorhanden und kein "-0". Kein Mock, kein patch, kein Dateiinhalt-Check. Mutationen erneut (String-Ersetzung, Sicherung im Scratchpad, danach diff leer): M6 KILLED (2 Tests rot), M9 KILLED, nach Rebase M1 KILLED, M3 KILLED (11 Tests rot), M12 KILLED (2 Tests rot).
**Implementierer:** F001 und F002 geschlossen; F003 bleibt LOW (aequivalente Mutation, .strip() schuetzt Einheiten mit Leerzeichen wie "4.0 h").

## Herkunft der Vorbedingungen

- Vorbedingung "Hinweiszustand im Telegram-Trip": selbst erzeugt per Segment official_alerts_unavailable=True bzw. outlook_state=UNAVAILABLE ueber tests/helpers/telegram_briefing_fixture (echter Renderer, kein Mock); eigene Testdaten.
- Vorbedingung "Temperatur -0.3": synthetischer Wert, direkt an die Formatierer gegeben (reine Rundung).
- Vorbedingung "Windrichtung 131": synthetisch, Roh-Darstellung; Live-Gegenprobe gegen zugestellte Staging-Mail bleibt /e2e-verify.

## Verdict
VERDICT: VERIFIED

Confirmations (alle CONFIRMED, Zeilen nach Rebase geprueft):
- AC-1: Code reference: src/output/renderers/narrow.py:937 - lang an render_official_alerts_unavailable_plain; Mutation M1 rot.
- AC-2: Code reference: src/output/renderers/narrow.py:1097 - lang an render_outlook_state_plain; M2 rot.
- AC-3: Code reference: src/output/metric_format.py:100 und :155 - round_text ohne Negativnull; M3 rot; -0.0/-0.49/-0.5 -> "0°C", -0.6 -> "-1°C".
- AC-4: Code reference: src/output/metric_format.py:97; Code reference: src/output/renderers/comparison.py:79; Code reference: src/output/renderers/email/compare_html.py:782; Code reference: src/output/renderers/email/compact_compare.py:127; M4/M5 rot; Einfach-Darstellung unveraendert.
- AC-5: Code reference: src/output/renderers/email/outlook.py:253; Code reference: src/output/renderers/email/compare_html.py:193; Code reference: src/services/trip_command_processor.py:2128 (sowie :2494, :2648); M6/M7/M8/M9/M10/M11 rot.
- AC-6: Code reference: .claude/hooks/email_spec_validator.py:719; M12 rot; Validator-/Matrix-Suiten gruen.

Belegstellen:
Code reference: .claude/hooks/email_spec_validator.py:719
Code reference: src/output/metric_format.py:100
Code reference: src/output/renderers/comparison.py:79
Code reference: src/output/renderers/email/compact_compare.py:127
Code reference: src/output/renderers/email/compare_html.py:782
Code reference: src/output/renderers/email/outlook.py:253
Code reference: src/output/renderers/narrow.py:937
Code reference: src/services/trip_command_processor.py:2128

Geschlossen aus Runde 1/2: F001 (compare_html.py:782, _fmt_metric ungeschuetzt) -> M6 jetzt rot; F002 (trip_command_processor.py:2128, Abruf-Temperatur ungeschuetzt) -> M9 jetzt rot.

Findings:
Finding F003:
  Severity: LOW
  Category: anti_pattern
  Code reference: src/output/renderers/email/compact_compare.py:127
  Description: .strip() am Zellformat ist bei "213°" wirkungslos; M13 ueberlebt (aequivalente Mutation).
  Remediation: akzeptiert; schuetzt Einheiten mit Leerzeichen wie "4.0 h".
Hinweis (kein Finding): src/output/adapters/trip_result.py:106-159 (.1f) kann "-0.0°C" erzeugen, nur CLI/text_report, ausserhalb der Spec.

Tests: 435 passed, 1 skipped (vorbestehend test_feat_3228:270), 0 failed (adversary-pytest-runde2.txt). Baum nach Mutationen sauber.

## Geprüfte Dateien

- sha256:a60259f74212dcab18cfa5935b44b9863a50dfdd6a5d1d037b894c16778dd5ea  src/output/renderers/email/compact_compare.py
- sha256:25669cd8aac30f4f7be1a0c5a043932376fae9fa771576538a3bad02fd8e80ae  src/output/renderers/narrow.py

## Prüfbasis

- base: e9e26b3b3affd0255e1ea86e8b9327a49219fc87
- blob:6d4a72343e656ac6e0f9120c807e1f41096847b2  src/output/renderers/email/compact_compare.py
- blob:c4a5f53fd9296f0db7743d7ecbd7b008c994e466  src/output/renderers/narrow.py
- fp:453307c3d19fa9eb52442198ad366a72ad23cfc60547fec010898d929338f586  src/output/renderers/email/compact_compare.py
- fp:ecb9129dc2fab9800c9ee1dd7a1fa527e55dd64f0fe9f88180682f890d857996  src/output/renderers/narrow.py

## Geprüfte Dateien

- sha256:dae27e0679e5b76b297419dfc39e86206c4b01ccfe39510316e44ac9c3091713  .claude/hooks/email_spec_validator.py
- sha256:1347373a05b120cd776693832462d1924695b080f909524b0460c5d346b8bb25  src/output/metric_format.py
- sha256:3167820f97fa6a9e8497fced93a5fcc511221acd71eeb54e6aba1cd73a170928  src/output/renderers/comparison.py
- sha256:a60259f74212dcab18cfa5935b44b9863a50dfdd6a5d1d037b894c16778dd5ea  src/output/renderers/email/compact_compare.py
- sha256:616d04d7ac481f9a27f15a76bb6a9837249984e0a3afdde120dcd814b8c89419  src/output/renderers/email/compare_html.py
- sha256:ba0b6e910c9f62a19ed7800a36140815ad0631713a50efd003c244832887a23c  src/output/renderers/email/outlook.py
- sha256:25669cd8aac30f4f7be1a0c5a043932376fae9fa771576538a3bad02fd8e80ae  src/output/renderers/narrow.py
- sha256:e59da5b6b2be32d5d8fe070e4dc716e6d55b0c67430f25a42f331eba2cab7160  src/services/trip_command_processor.py

## Prüfbasis

- base: e9e26b3b3affd0255e1ea86e8b9327a49219fc87
- blob:2c9e7169a56e7fdba2ed370c016b6a593b88d86d  .claude/hooks/email_spec_validator.py
- blob:c23484a7a767afe0a4ba8f4984ce97714b123e22  src/output/metric_format.py
- blob:2487568b24eb2c9c1f89d3df169bfc3f7887f786  src/output/renderers/comparison.py
- blob:6d4a72343e656ac6e0f9120c807e1f41096847b2  src/output/renderers/email/compact_compare.py
- blob:2517a064fe94f88e4dfd151424e903c1e82c5288  src/output/renderers/email/compare_html.py
- blob:47d9a3223475227b34934b1c1f8784886cceb918  src/output/renderers/email/outlook.py
- blob:c4a5f53fd9296f0db7743d7ecbd7b008c994e466  src/output/renderers/narrow.py
- blob:6c93c07ed222d825d586b8abb666bf44b9508fca  src/services/trip_command_processor.py
- fp:635378398ee6cedeb083a828a4149216580d2b9232c87a3369a4b6ac42e9fd22  .claude/hooks/email_spec_validator.py
- fp:048fee53c2cd596903c9ef5910fc6aa14acbb7af516f43a00e5c0d952c5ac113  src/output/metric_format.py
- fp:49efb3563fb9f67cec9af7b8de15bfc96fbf424da0b4b866abc5865ddd35e4ac  src/output/renderers/comparison.py
- fp:453307c3d19fa9eb52442198ad366a72ad23cfc60547fec010898d929338f586  src/output/renderers/email/compact_compare.py
- fp:c35241705f6f1ffeaa26c16481188ecbfd31f5aa217469f3eb9e0c6ee3e0745e  src/output/renderers/email/compare_html.py
- fp:755381f1096b3189cde752e8f8222f444576a30ff7febdf4b0ea79a213778bc3  src/output/renderers/email/outlook.py
- fp:ecb9129dc2fab9800c9ee1dd7a1fa527e55dd64f0fe9f88180682f890d857996  src/output/renderers/narrow.py
- fp:732322976582532bf19dd80557d724f112d3e09b83351bbf9f3e0f941315771f  src/services/trip_command_processor.py
