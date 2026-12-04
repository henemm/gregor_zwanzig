# Adversary Dialog — feat-3713-alarm-telegram-zeilen
Spec: docs/specs/modules/feat_3713_alarm_telegram_zeilen.md
Datum: 2026-12-04 15:53

## Checkliste
- [x] **Input:** Änderungs- oder Radar-Alarm (Trip oder Orte), Telegram im Stil `rich`, Sprache DE oder EN, Empfänger des Nutzers.
- [x] **Output:** Eine Nachricht (bzw. je Ort eine bei Fan-out): fette Kopfzeile, je Ereignis zwei Zeilen, ein aufklappbarer Block, kursive Stand-Zeile (Änderung); Radar ohne Stand-Zeile wie bisher.
- [x] **Side effects:** keine zusätzlichen Sendungen; Staging-Mitschrift je Nachricht wie bisher.
- [x] **AC-1:** Given ein Änderungs-Alarm mit genau einem Ereignis im Trip (Böen 45 → 72 km/h) / When das Telegram im Stil rich erzeugt wird / Then folgt auf die fette Kopfzeile eine Zeile mit Symbol, fettem Namen, Vorher-Wert, Pfeil und fettem Nachher-Wert, darunter eine eingerückte Zeile mit Segment und Zeitbezug, und die frühere Punkt-Kette mit „Schwelle … Änderung über“ steht nicht mehr sichtbar im Text.
- [x] **AC-2:** Given ein Änderungs-Alarm mit mehreren Ereignissen (Böen, Gewitter mit Hagel, Niederschlag, Nullgradgrenze, Temperatur) / When das Telegram erzeugt wird / Then steht jedes Ereignis in genau zwei Zeilen untereinander in derselben Reihenfolge wie bisher, die lange Punkt-Kette entfällt, und die Hagel-Aussage bleibt an der Gewitter-Zeile.
- [x] **AC-3:** Given ein Alarm mit Stundenreihen, Schwellen, „Änderung über“ und Kappung auf die stärksten Stunden / When das Telegram erzeugt wird / Then stehen diese Angaben vollständig in genau einem aufklappbaren Block (Stundenzeilen als Tabelle mit „betroffen 13:00–18:00“), und keine dieser Angaben fehlt gegenüber der bisherigen Nachricht.
- [x] **AC-4:** Given ein Ampel-Ereignis (Böen von gelb auf orange verschärft, 40 → 55 km/h) / When das Telegram erzeugt wird / Then zeigt die sichtbare Zeile Vorher- und Nachher-Zahl sowie „gelb → orange“ mit fettem Farbwort, und der volle Farbsatz steht Zeichen für Zeichen wie in der E-Mail im aufklappbaren Block.
- [x] **AC-5:** Given eine Beginn-Verschiebung, allein oder zusammen mit anderen Änderungen / When das Telegram erzeugt wird / Then steht sie als eigene Ereigniszeile „Name-Beginn alt → neu“ mit der Verschiebungsgröße und dem Ort in der eingerückten Zeile darunter, und die Angaben sind wörtlich dieselben wie in der bisherigen Zeile.
- [x] **AC-6:** Given ein Niederschlags-Ereignis mit Restmenge (Einzel-Alarm) und ein Nacht-Gewitter / When das Telegram erzeugt wird / Then stehen „Bis jetzt“ und „Ab jetzt“ im aufklappbaren Block, das Nacht-Gewitter zeigt Name und Stufe ohne „alt →“ mit „nachts ab …“ in der Zeile darunter und ohne Vergleichshinweis in der Stand-Zeile.
- [x] **AC-7:** Given ein Radar-Alarm für einen Ort bzw. eine Etappe / When das Telegram erzeugt wird / Then nennt eine sichtbare Zeile Symbol, fettes Wetterwort und Wann („Regen in 25 Min“), die eingerückte Zeile darunter Ort, Beginn und Ende, und Reichweite, Unschärfe, Nass-Zonen, Ausdehnung, Intensität und Quelle stehen im aufklappbaren Block, ohne dass eine dieser Angaben fehlt.
- [x] **AC-8:** Given ein Radar-Bündel für mehrere Orte (Orte-Kontext) und ein Radar-Nachtrag zu einer amtlichen Warnung / When das Telegram erzeugt wird / Then steht je Ort ein Zweizeiler mit dem Ortsnamen in der zweiten Zeile, die Quelle genau einmal im aufklappbaren Block, und die Ergänzungszeile des Nachtrags bleibt als eigene sichtbare Zeile unter dem Kopf.
- [x] **AC-9:** Given dasselbe Alarm-Ereignis / When es über E-Mail, SMS, Premium-SMS und Telegram-Kurzform erzeugt wird / Then sind diese vier Ausgaben Zeichen für Zeichen unverändert gegenüber dem Stand vor dem Umbau, und nur die Telegram-Langform hat ein neues Layout.
- [x] **AC-10:** Given ein englischsprachiger Nutzer / When Änderungs- und Radar-Alarm erzeugt werden / Then stehen alle Texte der neuen Form auf Englisch (z. B. „Hours (before → now)“, „Threshold“, Quelle), Protokoll-Token und Kürzel bleiben unübersetzt, und der Katalog-Paritätstest DE/EN bleibt grün.
- [x] **AC-11:** Given Ortsnamen und Trip-Namen mit Sonderzeichen (`&`, `<`, `>`) / When das Telegram erzeugt wird / Then erscheinen sie ausgeschrieben und korrekt maskiert in Kopf, Ereigniszeilen und Block, und Telegram nimmt die Nachricht ohne den Notweg „Versand ohne Formatierung“ an.
- [x] **AC-12:** Given der Maximalfall (alle wählbaren Größen als Ereignisse, je sechs Stunden, Beginn-Verschiebung, Bündel mit vielen Orten) / When das Telegram erzeugt wird / Then bleibt jede Nachricht unter 4096 Zeichen ohne stilles Kürzen, bei Überlauf werden zuerst die Stundenzeilen des letzten Ereignisses mit sichtbarem Hinweis gekappt, und Kopf, Ereigniszeilen, Schwellen-/Farbsatz und Stand-Zeile fehlen nie.
- [x] **AC-13:** Given zwei Nutzer mit je eigenem Trip bzw. Ortsvergleich und eigenem Telegram-Chat / When beide einen Alarm auslösen (Trip-Änderung, Orte-Fan-out je Ort, Orte-Bündel) / Then bekommt jeder Nutzer nur die Nachrichten seiner Daten an seinen Chat, und kein Ortsname oder Wert des anderen Nutzers taucht auf.
- [x] **AC-14:** Given Staging mit dem Prüfkonto / When ein echter Änderungs-Alarm und ein echter Radar-Alarm über den Alarm-Testversand zugestellt werden / Then liegt die zugestellte Mitschrift im neuen Layout vor (Ereigniszeilen, aufklappbarer Block, kursive Stand-Zeile), Telegram hat das HTML ohne Rückfall auf Klartext angenommen, und der Selftest endet mit Exit 0.
- [x] **AC-15:** Given die bisherigen Goldens und Fixtures mit der alten Textform / When die Golden-Neufreigabe läuft / Then wird ausschließlich der Telegram-Abschnitt über `tests/golden/freigabe.py` mit Art „fachlich“ und der Vorher/Nachher-Vorschau dieser Spec neu freigegeben, und alle anderen Abschnitte der Goldens bleiben unverändert.

## Dialog

### Runde 1
**Adversary:**
Tests (benannte Dateien, Worktree): 3 neue 3713-Dateien + Golden + 18 nachgezogene Bestandsdateien = alle gruen; Regressionslauf ueber 130 weitere Alarm-/Telegram-Dateien gruen (8 bekannte xfail, 5 Live-Skips). Ausgabe: docs/artifacts/feat-3713-alarm-telegram-zeilen/adversary_pytest_round1.txt und adversary_pytest_regression.txt.

Mutations-Gegenprobe (String-Ersetzung, Sicherung im Scratchpad, danach per sha256 identisch zurueck, `git diff HEAD --stat` unveraendert 44 Dateien): 31 Mutationen, 26 rot gefangen, 5 NICHT gefangen:
- M8 Bezugszeile des Radar-Nachtrags ohne Escape: kein Test rot.
- M18 Ort in Zeile 2 des Aenderungs-Alarms fest auf `msg.location_label` statt `e.location_label or msg.location_label`: kein Test rot.
- M31 Beginn-Verschiebung Zeile 2 ohne Escape (enthaelt den Ortsnamen): kein Test rot.
- M26/M27/M28 Escape von Katalogtexten (Stunden-Kopf, Metrik-Label, Wetterwort/Wann-Kopf): kein Test rot; Katalogtexte enthalten kein `<>&`, praktisch aequivalent (nur Hinweis).
Gefangen u. a.: Ereigniszeile ohne Escape (M1, M13, M29, M30), Stundenblock ausserhalb des Blocks (M2), Kappung frisst Ereigniszeile (M3), Mail-Byte veraendert (M4, AC-9-Referenz), Stand-Zeile fehlt/nicht kursiv (M5, M10), Radar-Quelle doppelt (M6, M6b), Ortsname aus falschem Ort (M7), Budget aus (M9), Farbsatz/Schwelle/Hagel/Restmenge weg (M12, M21, M22, M24, M25), Einzug (M15), Symbol (M20). Wirkstelle (Versandweg): `render_channel_texts` Telegram-Body leer (R1) und Fan-out rendert alle Orte (R2) werden vom Zwei-Nutzer-Test gefangen.

Bewertung der fuenf Punkte des Developers:
1. `alarm.telegram.details` ungenutzt: Spec nennt ihn Block-Ueberschrift bei Radar, die freigegebenen Beispiele zeigen keine. Kein Inhaltsverlust, aber toter Katalogschluessel, den der Test nur auf Vorhandensein prueft. LOW (F006).
2. `_email_line` toter Code: Spec nennt ihn "unangetastet", kein Aufrufer mehr (grep src/tests/.claude). LOW (F006), entfernen oder in der Spec streichen.
3. Ort/Zeit-Zeile je Ereignis im Mehrfach-Alarm ohne Segment-IDs: kein Finding. Spec-Beispiel 2 zeigt Zeile 2 je Ereignis, ADR-0095 "nichts faellt weg" wird dadurch gestaerkt. Die alte Regel "alles oder nichts" (#1744 AC-7) galt der Mail-Teilliste und bleibt in der Mail unberuehrt. Aber der neue Zweig ist ungeprueft (M18, F003).
4. Nacht-Gewitter ohne Schwellen-Satz: Befund F005 (AMBIGUOUS). Spec-Beispiel 6 gibt es so frei, aber die Begruendung "wie bisher" ist falsch: das "Vorher" im selben Beispiel traegt "Schwelle 1 Stufe ... Aenderung ueber". Das widerspricht AC-3 ("keine dieser Angaben fehlt") und ADR-0095, die E-Mail traegt den Satz weiter (AC-9). Der Test `test_ac6_nacht...` ruft bewusst `_assert_nichts_faellt_weg` nicht auf. Entscheidung PO/Tech Lead: Satz in den Block, oder Spec/AC-3 explizit auf "bei Nacht-Gewitter entfaellt die Schwelle" praezisieren.
5. Nachtrag-Bezugszeile maskiert: richtig und noetig (`addendum_reference` ist Klartext, trip_alert.py:2940; Probe mit `Ergaenzung <b>&` ergibt korrektes HTML). Aber durch keinen Test bewacht (M8, F002).

Weitere Probe: AC-15 Golden-Diff: in allen 12 Alarm-Goldens aendert sich ausschliesslich der Abschnitt `----- telegram -----`, in onset_2982/golden.json nur telegram-Eintraege; FREIGABE.json Art "fachlich", Beleg #3713. AC-14: Live-Test existiert und prueft Aenderungs-Alarm richtig (Fett-Kopf, Block, Einzug, kursive Stand-Zeile, kein Klartext-Rueckfall, Aufraeumen), der Radar-Teil ist aber `pytest.skip` (F004).

**Implementierer:**
(offen, siehe Findings)

### Runde 2
**Adversary:**
Runde 2 (Gegenpruefung der eigenen Schlussfolgerungen): Verifiziert, dass die ueberlebenden Mutationen echte Luecken sind und keine Aequivalenzen: `_onset_shift_where` liefert den Ortsnamen (`oe.location_label or location_label`), eine Probe mit `Alp <A&B>` ergibt im Ist `Alp &lt;A&amp;B&gt;`; ohne Escape wuerde Telegram 400 melden und auf Klartext zurueckfallen (Spec AC-11). Test `test_ac11_*` nutzt Sonderzeichen nur fuer Ereignis-/Kopf-/Bündelzeilen, nie fuer die Verschiebung. `addendum_reference`: Klartext, Probe mit `<b>&` ergibt maskiert, ohne Escape ungueltiges HTML. Zusaetzlich geprueft: Radar-Buendel-Reihenfolge unveraendert gegen `_onset_multi_rows`; 4096-Mass (`len(text)`) entspricht der Messung in `telegram.py:524`; `_embed_official_notices` haengt den amtlichen Text nach der Stand-Zeile an (Reserve 200 ist eine Annahme, dokumentiert in Known Limitations). Der Zwei-Nutzer-Test kann die Chat-ID nicht trennen (Herkunftssperre lenkt alles auf den Test-Chat, im Test selbst dokumentiert); die Orte-Faelle pruefen nur den Renderer, nicht den Versandweg: akzeptabel, weil der Renderer keinen Nutzerbezug hat und R2 gefangen wird. Spec-Status steht noch auf `draft`, Approval-Kaestchen leer; FREIGABE.json verweist auf "Spec-Freigabe": Orchestrator soll vor dem Commit die Freigabe nachtragen (LOW, F008).

**Implementierer:**
(offen)

### Runde 3 (Gegenpruefung nach Fix-Runde)
**Adversary:**
Tests (benannte Dateien, Worktree, dieselben 25 Dateien wie test-run-output.txt): 482 Punkte, alle gruen, keine Fehlschlaege (adversary_pytest_round2.txt). Mutations-Gegenprobe wiederholt (String-Ersetzung, Sicherung render.orig im Scratchpad, danach sha256 identisch e922d454..., `git diff HEAD --stat` unveraendert 49 Dateien): M8 (Bezug ohne Escape) ROT (test_ac11_nachtrag_bezugszeile_maskiert), M31 (Verschiebung ohne Escape) ROT (test_ac11_beginn_verschiebung_ortsname_maskiert), M18 (Ort fest msg.location_label) ROT (test_ac2_mehrfach_ort_je_ereignis_eigenes_label...), Nacht-Schwellensatz aus dem Block entfernt ROT (test_ac6_nacht_gewitter...). Stichprobe der Pflicht-Mutationen alle ROT: Ereigniszeile ohne Escape, Stand-Zeile weg, Radar-Quelle doppelt, Mail-Byte (Farbsatz-Text veraendert, gleiche Funktion wie Mail), Stundenzeilen aus dem Block entfernt. Toter Code: grep `_email_line` und `alarm.telegram.details` in src/tests ohne Treffer (F006 behoben). Spec: status approved, Approval-Kaestchen gesetzt (F008 behoben); Beispiel 6 und Changelog tragen die Nacht-Entscheidung (F005); Block-Code render.py:1853-1855 haengt Vorher-Wert und Aenderungssatz bei Nacht an. F004: Folge-Issue #3792 existiert (OPEN), der Skip im Test ist mit allen vier geprueften Staging-Wegen begruendet, nur der Radar-Test uebersprungen, der Aenderungs-Test laeuft; Spec vermerkt den Live-Nachweis des Radar-Alarms als Folge-Issue, Live-Nachweis des Aenderungs-Alarms bleibt Pflicht in /e2e-verify. Skip nicht zu breit; AC-14 gilt damit nur zur Haelfte nachgewiesen, das ist offen dokumentiert.

**Implementierer:**
(keine offenen Punkte)

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->
Alle Fixtures stammen aus `tests/helpers/alarm_fixture.py` bzw. `tests/tdd/_3713_alarm_fixture.py` (echtes AlertMessage-Modell, echter Renderer, kein Mock). Die Referenz fuer AC-9 (`tests/fixtures/alarm_3713_paritaet/referenz.json`) wurde laut Test-Docstring vor dem Umbau erzeugt; Byte-Gleichheit bestaetigt durch die rote Mutation M4. Staging-Vorbedingungen (AC-14) nicht geprueft, gehoert zu /e2e-verify.

## Findings und Confirmations (Stand Runde 3)

Status der Findings aus Runde 1/2:
- F001 BEHOBEN. Code reference: src/output/renderers/alert/render.py:1800-1808. Test test_ac11_beginn_verschiebung_ortsname_maskiert (allein + Mehrfach); M31 ROT.
- F002 BEHOBEN. Code reference: src/output/renderers/alert/render.py:1019-1025. Test test_ac11_nachtrag_bezugszeile_maskiert; M8 ROT.
- F003 BEHOBEN. Code reference: src/output/renderers/alert/render.py:1884-1885. Test test_ac2_mehrfach_ort_je_ereignis_eigenes_label_vor_nachrichtenlabel; M18 ROT.
- F004 AKZEPTIERT (offen dokumentiert, LOW). Code reference: tests/e2e/test_3713_alarm_telegram_staging.py:115-135. Begruendeter Skip nur fuer Radar, Folge-Issue #3792 OPEN, Spec-Changelog vermerkt es; Live-Nachweis Aenderungs-Alarm in /e2e-verify Pflicht. Kein Produktfehler.
- F005 BEHOBEN. Code reference: src/output/renderers/alert/render.py:1846-1855. Nacht-Gewitter behaelt Schwellen-Satz im Block; Satz entfernt ⇒ test_ac6_nacht_gewitter... ROT.
- F006 BEHOBEN. Schluessel alarm.telegram.details und _email_line ohne Treffer in src/ und tests/.
- F008 BEHOBEN. Spec status approved, Approval abgehakt.

Weitere Code references (Stand jetzt): src/output/renderers/alert/render.py:1019 (_tg_bezug), :1800 (_telegram_shift_zeilen), :1841 (_tg_block_zeilen), :1884 (Ereigniszeilen/Ortspfad); src/output/renderers/comparison.py:945 (nur Import-Umstellung auf telegram_blocks); src/output/renderers/telegram_blocks.py:23-45 (esc/Symbol/Einzug-Bausteine).

Confirmation: AC-1..AC-13, AC-15 — CONFIRMED (482 gruene Tests, Mutationen rot, siehe Runde 3 und Runde 1).
Confirmation: AC-14 — Aenderungs-Alarm Live-Test vorhanden (tests/e2e/test_3713_alarm_telegram_staging.py), Radar-Haelfte dokumentiert offen (#3792). TEILWEISE, kein Blocker.

(Urspruengliche Findings-Texte F001-F008 siehe Runde 1/2 oben, Git-Historie des Protokolls.)

Betroffene Dateien (Code reference): src/output/renderers/alert/render.py:1800, src/output/renderers/comparison.py:945, src/output/renderers/telegram_blocks.py:23-45.

Code reference: src/output/renderers/alert/render.py:1019
Code reference: src/output/renderers/alert/render.py:1800
Code reference: src/output/renderers/alert/render.py:1846
Code reference: src/output/renderers/alert/render.py:1884
Code reference: src/output/renderers/comparison.py:945
Code reference: src/output/renderers/telegram_blocks.py:23
Code reference: tests/e2e/test_3713_alarm_telegram_staging.py:115

## Verdict
**VERIFIED** (alle Findings behoben bzw. F004 begruendet akzeptiert; 482 Tests gruen; zuvor ungefangene Mutationen M8, M18, M31 und Nacht-Schwellensatz jetzt rot; Stichprobe Pflicht-Mutationen rot). Restrisiko: Radar-Live-Nachweis (#3792) und Live-Nachweis Aenderungs-Alarm in /e2e-verify.

## Geprüfte Dateien

- sha256:e922d4547775f18ab190e289ddda8bef450ceff29d65e1ae0c09cb82fb13e1f2  src/output/renderers/alert/render.py
- sha256:db8ab667ca30f0cd5d75c98d33b28e6b27523a2d4adf0a81da7d3fad4d8ea177  src/output/renderers/comparison.py
- sha256:f91af3a1e20ca3627175e8237bf3b0d10a61aaa669059877829c85f98ce9ef91  src/output/renderers/telegram_blocks.py
- sha256:73b3dee0281ec6ab8f4dfca6da5009559a05e1568bc67c3285514bb132c12d3f  tests/e2e/test_3713_alarm_telegram_staging.py

## Prüfbasis

- base: a9f35c1b0b2464437de0179ffa91e8d76b72b8d8
- blob:7a2beee3379a06eb00abbdb6d8690ef836ff27c2  src/output/renderers/alert/render.py
- blob:3cab9d624d2cc73159098b15b6e25f2b736db8ef  src/output/renderers/comparison.py
- blob:0609240f7799291d2841ca9019e857ad89f70701  src/output/renderers/telegram_blocks.py
- blob:fc1b533be35ff628a8236dc21895e129ec14e196  tests/e2e/test_3713_alarm_telegram_staging.py
- fp:6c41cc67a8bdcce01c2a3c0e1af42900ca71ba81d872b4aa0eaba0f24b0a098c  src/output/renderers/alert/render.py
- fp:b7b35a0bafb8661a1d39dc0233f115fdce900a779cb0a9700da388902f550289  src/output/renderers/comparison.py
- fp:cecd4563b6951e9aca4d5fab42583aae519341d775f88bf0e44d1434e0fdcac0  src/output/renderers/telegram_blocks.py
- fp:cbf150f5192340478163741b51af172f258b7f3c02c95047f0a1b6f6a8e20494  tests/e2e/test_3713_alarm_telegram_staging.py

## Geprüfte Dateien

- sha256:e922d4547775f18ab190e289ddda8bef450ceff29d65e1ae0c09cb82fb13e1f2  src/output/renderers/alert/render.py
- sha256:db8ab667ca30f0cd5d75c98d33b28e6b27523a2d4adf0a81da7d3fad4d8ea177  src/output/renderers/comparison.py
- sha256:f91af3a1e20ca3627175e8237bf3b0d10a61aaa669059877829c85f98ce9ef91  src/output/renderers/telegram_blocks.py
- sha256:73b3dee0281ec6ab8f4dfca6da5009559a05e1568bc67c3285514bb132c12d3f  tests/e2e/test_3713_alarm_telegram_staging.py

## Prüfbasis

- base: a9f35c1b0b2464437de0179ffa91e8d76b72b8d8
- blob:7a2beee3379a06eb00abbdb6d8690ef836ff27c2  src/output/renderers/alert/render.py
- blob:3cab9d624d2cc73159098b15b6e25f2b736db8ef  src/output/renderers/comparison.py
- blob:0609240f7799291d2841ca9019e857ad89f70701  src/output/renderers/telegram_blocks.py
- blob:fc1b533be35ff628a8236dc21895e129ec14e196  tests/e2e/test_3713_alarm_telegram_staging.py
- fp:6c41cc67a8bdcce01c2a3c0e1af42900ca71ba81d872b4aa0eaba0f24b0a098c  src/output/renderers/alert/render.py
- fp:b7b35a0bafb8661a1d39dc0233f115fdce900a779cb0a9700da388902f550289  src/output/renderers/comparison.py
- fp:cecd4563b6951e9aca4d5fab42583aae519341d775f88bf0e44d1434e0fdcac0  src/output/renderers/telegram_blocks.py
- fp:cbf150f5192340478163741b51af172f258b7f3c02c95047f0a1b6f6a8e20494  tests/e2e/test_3713_alarm_telegram_staging.py
