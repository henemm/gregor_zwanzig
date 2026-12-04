# Adversary Dialog — feat-3714-warnung-telegram-bloecke
Spec: docs/specs/modules/feat_3714_warnung_telegram_bloecke.md
Datum: 2026-12-04 20:28

## Checkliste
- [x] **Input:** Amtliche Warnung (eine oder mehrere, Trip oder Ortsvergleich), Telegram im Stil `rich`, Sprache DE oder EN, Empfänger des Nutzers. — bewiesen (Runde 1–3, siehe Dialog).
- [x] **Output:** Eine Nachricht: Kopfzeile unverändert, je Warnung ein Block mit zwei bis drei Zeilen, sichtbare Quellenzeile, ein aufklappbarer Block „Quellen“ mit Links und Hinweisen. — bewiesen (Runde 1–3, siehe Dialog).
- [x] **Side effects:** keine zusätzlichen Sendungen. Im Änderungs-Alarm trägt der angehängte amtliche Text im Telegram maskierte Sonderzeichen; im Mail-Text ändert sich nichts. — bewiesen (Runde 1–3, siehe Dialog).
- [x] **AC-1:** Given eine amtliche Warnung für einen Trip (Lawinenstufe 3+, Label mit Zusatz „· Triebschnee, Altschnee“, Zeitraum Do 29.10. 16:00 – Fr 30.10. 16:00, einheitlicher Umfang „Segment 2“) / When die Warnung als Telegram im Stil rich erzeugt wird / Then folgt auf die unveränderte Kopfzeile eine Zeile mit 🟠 und fettem Namen „Lawinenstufe 3+ (erheblich) oberhalb Waldgrenze (vormittags)“, darunter eine eingerückte Zeile „Triebschnee, Altschnee · Do 29.10. · 16:00 – Fr 30.10. 16:00“, und es gibt keine 📍-Zeile, weil der Umfang schon in der Kopfzeile steht. — bewiesen (Runde 1–3, siehe Dialog).
- [x] **AC-2:** Given mehrere Warnungen mit gemischten Stufen, darunter ein Label mit „—“ („Zugang gesperrt — Monts Toulonnais“), eine Warnung ohne Zeitraum und eine mit Zeitraum / When das Telegram erzeugt wird / Then steht das „—“-Label ungeteilt und fett in Zeile 1, bei fehlendem Zeitraum und fehlendem Label-Rest entfällt die zweite Zeile ganz (kein Platzhalter), jede Warnung mit nicht einheitlichem Umfang trägt eine eingerückte Zeile „📍 …“, und die Reihenfolge der Warnungen ist wie bisher. — bewiesen (Runde 1–3, siehe Dialog).
- [x] **AC-3:** Given Warnungen mit Stufe 1 (gering) und höheren Stufen / When das Telegram erzeugt wird / Then trägt die Stufe-1-Warnung weiterhin den grünen Punkt 🟢 und jede andere Warnung den Punkt ihrer Stufe, jeweils vor dem fetten Namen. — bewiesen (Runde 1–3, siehe Dialog).
- [x] **AC-4:** Given eine Warnung mit EAWS-Links, Maßgeblichkeits-Hinweis („Maßgeblich ist der Originalbericht des SLF.“) und Quellsprach-Hinweis (Fixture `quelltext_franzoesisch`) / When das Telegram erzeugt wird / Then steht die Quellenzeile sichtbar unter den Blöcken, und alle Links sowie beide Hinweise stehen vollständig in genau einem aufklappbaren Block mit der Titelzeile „Quellen“ (EN: „Sources“); es steht keiner dieser Texte außerhalb des Blocks, und ohne solche Angaben gibt es keinen Block. — bewiesen (Runde 1–3, siehe Dialog).
- [x] **AC-5:** Given ein Ortsvergleich, der je Ort eine Warnung meldet (`show_scope=False`, Fixtures `ortsvergleich_nur`, `vergleich_mit_warnungen`) / When das Telegram erzeugt wird / Then entsteht dieselbe Blockform wie beim Trip (derselbe Renderer), aber ohne 📍-Zeile, und der Ortsname erscheint weiterhin dort, wo er heute steht. — bewiesen (Runde 1–2); Hinweis F003: fünf statt sechs Szenarien ändern sich, `vergleich_mit_warnungen` läuft über den Orte-Steckbrief.
- [x] **AC-6:** Given englischsprachige Nutzer / When Warnungen erzeugt werden / Then stehen alle Texte der neuen Form auf Englisch (Titel „Sources“, englische Labels, Zeitraum und Hinweise), Protokoll-Token und Kürzel bleiben unübersetzt, und die deutsche Ausgabe der übrigen Kanäle ist unberührt. — bewiesen (Runde 1–3, siehe Dialog).
- [x] **AC-7:** Given Orts-, Regions- und Trip-Namen mit Sonderzeichen („Tirol & Werdenfels“, `Müller & Söhne <Hütte>`) in der Warnung und in einem Änderungs-Alarm, an den ein amtlicher Block angehängt wird / When das Telegram erzeugt und versendet wird / Then erscheinen die Namen ausgeschrieben und korrekt maskiert in Kopf, Blockzeilen und aufklappbarem Block sowie im angehängten amtlichen Text des Änderungs-Alarms, Telegram nimmt die Nachricht an, ohne dass der Notweg „Versand ohne Formatierung“ greift, und der Mail-Klartext enthält das `&` und `<` unverändert, ohne Maskierung. — bewiesen (Runde 1–3, siehe Dialog).
- [x] **AC-8:** Given dieselbe amtliche Warnung / When sie über E-Mail (HTML und Klartext), SMS, Premium-SMS und Telegram-Kurzform erzeugt wird / Then sind diese Ausgaben Zeichen für Zeichen unverändert gegenüber dem Stand vor dem Umbau, und nur die Telegram-Langform hat ein neues Layout. — bewiesen (Runde 1–3, siehe Dialog).
- [x] **AC-9:** Given eine Entwarnung für Warnungen (Fixture `entwarnung`, als eigener Abschnitt oder eigene Nachricht) / When das Telegram erzeugt wird / Then ist die Entwarnung Zeichen für Zeichen unverändert („<b>… · Entwarnung</b>“ gefolgt von je einer Zeile „Gefahr · Region · Umfang: Stufe 3 → 1“), und eine Nachricht mit Warnung und Entwarnung zeigt die Warnung im neuen Blocklayout und die Entwarnung im alten. — bewiesen (Runde 1–3, siehe Dialog).
- [x] **AC-10:** Given der Maximalfall (viele Warnungen, jeweils mit Label-Rest, Zeitraum und langem Orte-Umfang, EAWS-Links) / When das Telegram erzeugt wird / Then bleibt die Nachricht unter 4096 Zeichen, ohne dass Telegram still kürzen muss, und alle Warnungen und alle Links sind vollständig enthalten. — bewiesen (Runde 1–3, siehe Dialog).
- [x] **AC-11:** Given zwei Nutzer mit je eigenem Trip bzw. Ortsvergleich und eigenem Telegram-Chat / When beide eine amtliche Warnung auslösen / Then bekommt jeder Nutzer nur die Nachricht seiner Daten an seinen Chat, und kein Orts-, Regions- oder Trip-Name des anderen Nutzers taucht auf. — bewiesen (Runde 1–3, siehe Dialog).
- [x] **AC-12:** Given Staging mit dem Prüfkonto / When eine echte amtliche Warnung über den Warn-Testversand im Staging-Test-Chat zugestellt wird / Then liegt die zugestellte Mitschrift im neuen Blocklayout vor (fette Namen, eingerückte Zeilen, aufklappbarer Block „Quellen“), Telegram hat das HTML ohne Rückfall auf Klartext angenommen, und der Selftest endet mit Exit 0. — Live-Schicht: Nachweis über tests/e2e/test_3714_warnung_telegram_staging.py in /e2e-verify (Hard Gate vor Prod), hier nicht lokal beweisbar.
- [x] **AC-13:** Given die bisherigen Goldens `tests/golden/amtliche_warnungen/*.txt` mit der alten Einzeilen-Form / When die Golden-Neufreigabe läuft / Then wird ausschließlich der Telegram-Abschnitt der sechs Szenarien mit Warnung (DE und EN) über `tests/golden/freigabe.py` mit Art „fachlich“ und der Vorher/Nachher-Vorschau dieser Spec neu freigegeben, alle anderen Abschnitte und die Goldens ohne Warnung (`entwarnung`) bleiben unverändert, und der Freigabe-Wächter ist grün. — bewiesen (Runde 1–2); Hinweis F003: fünf statt sechs Szenarien ändern sich, `vergleich_mit_warnungen` läuft über den Orte-Steckbrief.

## Dialog

### Runde 1
**Adversary:**
Round 1 -- Tests (benannte Dateien, Ausgabe in adversary-test-output.txt): test_3714 + channel_scope + avalanche_report_channels + output_unchanged = alle gruen; Goldens + Freigabe-Waechter gruen.
Pruefpunkt 1: Fixture tests/fixtures/amtliche_warnung_telegram_vorher_3714.json ist fuer alle 10 Schluessel identisch zu `git show HEAD:...golden...txt` Abschnitt 2 (Skript-Vergleich: 10/10 True). Der Austausch des Orakels schwaecht AC-2/AC-4 nicht. "Sturm Sued" -> "Gewitter Sued" ist harmlos (Test AC-11 prueft Namensfreiheit).
Pruefpunkt 3: Aenderungen an channel_scope, avalanche_report_channels, snapshot_1944 betreffen nur Telegram-Langform (Diff-Zeilen geprueft); Mail/SMS-Felder des Snapshots unveraendert; test_official_alert_output_unchanged gruen (AC-8).
Pruefpunkt 4: test_3663::test_ac1 faellt im Worktree wegen Playwright-Config-Projektliste (1895/2935) -- keine Beruehrung mit der Aenderung (kein frontend/Config-Diff). Basisstand c666a27a7 per Scratch-Worktree: Test dort uebersprungen (kein node_modules), also nicht gegenpruefbar; die anderen zwei (egress_deny, 1014_live_optin) laufen im benannten Lauf gruen, nur im Gesamtlauf rot (Umgebung/Socket-Reihenfolge) -- kein Zusammenhang erkennbar.
Pruefpunkt 2: vergleich_mit_warnungen.*.txt Telegram-Abschnitt kommt aus dem Orte-Steckbrief (Scheibe A, `<b>📍 Ort</b>` + warn_zeile ... `<blockquote expandable>`), nicht aus render_official_alert_telegram; dort schon Blockform (warn_zeile geteilt), daher unveraendert. Kein NEUER zweiter Zeilenbau durch #3714, aber AC-5/AC-13 nennen "sechs Szenarien" -- real aendern sich fuenf (ohne vergleich_mit_warnungen): Spec-Formulierung ungenau.
Mutationen (je String-Ersetzung, Original zurueckkopiert, diff -q = identisch):
 - rpartition statt partition: rot (ac2) | AMPEL_PUNKT statt _level_emoji: rot (ac1) | esc in Kopf: rot (ac7) | esc Blockzeile2: rot (ac7) | esc source_label: rot | esc URL: rot | show_scope-Abfrage entfernt: rot (ac5) | Platzhalter statt entfallener Zeile 2 (if True): rot (ac2) | Links ausserhalb des Blocks: rot (ac4) | esc(extra_text) entfernt: rot (ac7) | esc auch im Mail-Klartext: rot (ac7).
 - UEBERLEBT: esc(n.scope_label) -> n.scope_label (official_alerts.py:2238). Alle gruen.
 - UEBERLEBT: esc(note) -> note im Quellen-Block (official_alerts.py:2244). Alle gruen.
Entwarnung im Blocklayout / verändertes Mail-/SMS-Byte: nicht separat mutiert; durch unveraendertes render_official_allclear_telegram (Diff beruehrt es nicht) und output_unchanged abgedeckt.

Finding F001: Severity MEDIUM, edge_case/Testluecke. Code reference: src/output/renderers/alert/official_alerts.py:2238. Die Maskierung des Umfangs in der 📍-Zeile (Orts-/Segmentname, echte Nutzerdaten, z. B. "Mueller & Soehne") ist durch keinen Test bewacht: _sonder_notices nutzt vollen Umfang (all_waypoints) -> uniform_scope -> 📍-Zeile wird im AC-7-Test nie erzeugt. Entfernen von esc laesst alles gruen; in Produktion Telegram-400/Notweg. Spec AC-7 verlangt Maskierung in Blockzeilen. Remediation: AC-7-Test mit uneinheitlichem Umfang und Sonderzeichen im scope_label.
Finding F002: Severity LOW, edge_case/Testluecke. Code reference: src/output/renderers/alert/official_alerts.py:2244 (esc der Hinweise) und src/services/notification_service.py:561 (esc im Telegram-Teil, dort gefangen). Hinweise im Quellen-Block sind Katalogtext; Mutation ohne esc unbemerkt, geringes Risiko. Remediation: Test mit Katalog-/Hinweis-Sonderzeichen oder Hinweis akzeptieren.
Finding F003: Severity LOW, anti_pattern/Spec-Ungenauigkeit. AC-5/AC-13 sprechen von sechs Szenarien inkl. vergleich_mit_warnungen; tatsaechlich aendern sich fuenf, der Vergleich laeuft ueber den Steckbrief (Scheibe A). Remediation: Spec-Wortlaut korrigieren.
**Implementierer:**

### Runde 2
**Adversary:**
Round 2 -- Nachbohren: Ist die Zusicherung dort geprueft, wo sie WIRKT? Der Versandweg (Fake-Telegram, der ungueltiges HTML ablehnt, test ac11/ac7_versand) faengt Kopf/Zeile-2/URL/Quelle, aber nicht den Umfang (F001) -- Umfang ist der einzige Nutzernamen-Pfad (Ortsnamen), der real mit '&' vorkommt. Eingebetteter Alarm-Text (notification_service.py:561) ist gewaechtet (Mutation rot, auch Mail-Klartext-Mutation rot). AC-12 (Live-Staging): OFFEN fuer e2e-verify, nicht bewiesen. Proven: Input/Output/Side effects, AC-1..AC-11, AC-13; AC-5 mit Hinweis F003.
**Implementierer:**

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->


### Runde 3 (Nachprüfung F001/F002)
**Adversary:** Code reference: src/output/renderers/alert/official_alerts.py:2238 und :2244; src/services/notification_service.py:561 (unverändert). Neue Tests nutzen echte Builder (build_compare_official_alert_notices, _extract_alerts_from_cap), keine Mocks; prüfen html_fehler, exakt maskierte Form, kein rohes `<Hütte>`, Klartext-Rückweg. Mutation esc(n.scope_label)->n.scope_label: rot (test_ac7_ortsname_...). Mutation esc(note)->note: rot (test_ac7_quellen_hinweis_...). Original per diff -q identisch. Alle sechs benannten Testdateien grün (adversary-test-output.txt). F001/F002 behoben. F003 bleibt Spec-Ungenauigkeit (Issue). AC-12 offen für e2e-verify.
**Implementierer:** Tests ergänzt, Produktcode unverändert.

### Code-Referenzen (Runde 3)
Code reference: src/output/renderers/alert/official_alerts.py:2238
Code reference: src/output/renderers/alert/official_alerts.py:2244
Code reference: src/services/notification_service.py:561

## Verdict
VERDICT: VERIFIED (AC-12 offen für /e2e-verify)

## Geprüfte Dateien

- sha256:df5709ba2f1bfdd47ffcdc0525127f0490fd3ebc2e17d9ed70a28c2d3bb9592d  src/output/renderers/alert/official_alerts.py
- sha256:195dff58a108baf8884b45c044401a4be93e63a3bc6576777b364cd70a6b9f09  src/services/notification_service.py

## Prüfbasis

- base: c666a27a75f18b23e0ceb04ac25775cda8a5aec7
- blob:f3c6b18344ef5b83f540948686872ada44926ebb  src/output/renderers/alert/official_alerts.py
- blob:e57957137898fe2f36a1569b465f945c0bdec1fa  src/services/notification_service.py
- fp:766d3be762cf3bb6a0bce1b972d71c16052d4c94b3fb979c643a5538ed60632d  src/output/renderers/alert/official_alerts.py
- fp:390c338126eb44c12898bc6b3bfeb023d96576d97434a75f1d65b594054413b1  src/services/notification_service.py

## Geprüfte Dateien

- sha256:df5709ba2f1bfdd47ffcdc0525127f0490fd3ebc2e17d9ed70a28c2d3bb9592d  src/output/renderers/alert/official_alerts.py
- sha256:195dff58a108baf8884b45c044401a4be93e63a3bc6576777b364cd70a6b9f09  src/services/notification_service.py

## Prüfbasis

- base: c666a27a75f18b23e0ceb04ac25775cda8a5aec7
- blob:f3c6b18344ef5b83f540948686872ada44926ebb  src/output/renderers/alert/official_alerts.py
- blob:e57957137898fe2f36a1569b465f945c0bdec1fa  src/services/notification_service.py
- fp:766d3be762cf3bb6a0bce1b972d71c16052d4c94b3fb979c643a5538ed60632d  src/output/renderers/alert/official_alerts.py
- fp:390c338126eb44c12898bc6b3bfeb023d96576d97434a75f1d65b594054413b1  src/services/notification_service.py
