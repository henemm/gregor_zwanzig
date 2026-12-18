# Adversary Dialog — gewitter-luecken-kennzeichnen-3909
Spec: docs/specs/modules/feat_3909_gewitter_teilausfall_kennzeichnen.md
Datum: 2026-12-18 12:29

## Checkliste
- [x] **Input:** Bericht (Trip oder Orte), bei dem für einzelne Stunden einer Etappe, eines Ortes oder einzelne Folgetage der Gewitterwert wegen Abruffehler oder leerem Zeitbudget fehlt, während andere Stunden Werte haben.
- [x] **Output:** `?` genau an den betroffenen Stunden und Tagen (Werte, Stundenverlauf, Ausblick) in allen vier Kanälen; in E-Mail und Telegram-Langform ein Satz mit den Zeitfenstern; SMS und Premium-SMS nur das `?`.
- [x] **Side effects:** Journalzeile mit Ausgang `partial`; keine Persistenz, keine Änderung an Alarmen, Kurzformen, Totalausfall-Sätzen.
- [x] **AC-1:** Given ein Trip, bei dem ICON-D2 nur für die Stunden 12 bis 16 Uhr heute keinen Gewitterwert liefert (Abruffehler), alle anderen Stunden aber schon / When die HTML-Mail erzeugt wird / Then zeigen genau die Stunden 12 bis 16 im Stundenverlauf `?` am Gewitterwert, alle anderen Stunden unverändert, und unter den Werten steht einmal `⚠️ Gewitterdaten lückenhaft: heute 12–16 Uhr ohne Daten, Einschätzung dort nur aus der Grundvorhersage`.
- [x] **AC-2:** Given derselbe Trip / When Plain, Kompakt-Mail und Telegram-Langform erzeugt werden / Then gilt dasselbe wie in AC-1 (`?` an denselben Stunden, derselbe Satz einmal direkt unter den Werten, Kompakt mit `!! ` und ASCII-gefaltet „Einschaetzung“, Body unter 2048 Byte, Telegram nicht im aufklappbaren Block).
- [x] **AC-3:** Given der Trip aus AC-1 / When SMS, Premium-SMS und Telegram-Kurzform erzeugt werden / Then tragen sie das `?` am Gewitterwert der betroffenen Stunden wie in #3903 und enthalten keinen Satz.
- [x] **AC-4:** Given ein Orte-Bericht, bei dem für einen Ort einzelne Stunden fehlen und ein zweiter Ort gesund ist / When Orte-Mail (HTML, Plain, Kompakt) und Telegram erzeugt werden / Then trägt nur der betroffene Ort `?` an den betroffenen Stunden und den Satz mit vorangestelltem Ortsnamen (in Telegram ohne Ortsnamen im Abschnitt des Orts), der gesunde Ort ist zeichengleich zum Normalbetrieb.
- [x] **AC-5:** Given Lücken an zusammenhängenden Stunden heute sowie an Folgetagen Sa und So / When der Satz gebildet wird / Then werden aufeinanderfolgende Stunden zu einem Fenster zusammengefasst (`12–16 Uhr`, eine Einzelstunde `14 Uhr`), nicht zusammenhängende Stunden ergeben getrennte Fenster, und die Folgetage stehen als Wochentagskürzel: `⚠️ Gewitterdaten lückenhaft: heute 12–16 Uhr und Sa, So ohne Daten, Einschätzung dort nur aus der Grundvorhersage`.
- [x] **AC-6:** Given die Kontosprache Englisch / When ein Bericht mit Teilausfall erzeugt wird / Then steht der englische Satz aus dem Katalog (`Thunderstorm data incomplete: today 12–16h and Sat, Sun without data, assessment there based on the general forecast only`) mit `?` wie im Deutschen, ohne deutsche Reste.
- [x] **AC-7:** Given ein Anbieter, dessen Wert nur fehlt, weil der Ort außerhalb des Gitters liegt (Maske/NaN) oder die Stunde hinter der Modellreichweite liegt, auch nach Rückfall auf einen älteren Lauf / When der Bericht erzeugt wird / Then entsteht weder `?` noch Satz, die Ausgaben sind zeichengleich zu vorher (ADR-0140/0141).
- [x] **AC-8:** Given Stunden, deren Leitsignal fehlt, die aber die Vertretung gefüllt hat, oder bei denen nur Hagel bzw. der Kumulations-Anker fehlt / When der Bericht erzeugt wird / Then trägt keine dieser Stunden `?` und es steht kein Satz.
- [x] **AC-9:** Given alle drei Quellen (ICON-D2, ICON-EU, Météo-France) liefern jeweils einen Teilausfall durch Abruffehler bzw. Budget-Ende / When die Anreicherung läuft / Then sind die betroffenen Stunden je Quelle markiert und die übrigen unverändert; ein Altaufrufer, der nur das dict liest, bekommt dieselben Werte wie vorher.
- [x] **AC-10:** Given ein Teilausfall der Quelle / When die Anreicherung läuft / Then bucht das Journal den eigenen Ausgang `partial` statt `ok`, genau eine Zeile je Störung und Quelle, und es wird kein zusätzlicher Alarm ausgelöst; ein Lauf ohne Lücke bucht weiter `ok`, ein Totalausfall weiter `unavailable`.
- [x] **AC-11:** Given die Ankunftsstunde, an der Segment- und Nachtfenster zu einer Stunde zusammengeführt werden / When die Stunde gebildet wird / Then gilt sie als Lücke genau dann, wenn alle beteiligten Punkte `thunder_gap` tragen; hat einer der Punkte einen echten Leitsignalwert, steht kein `?`, und ein gefundener Wert bleibt mit `?` dahinter nur, wenn die Stunde Lücke ist.
- [x] **AC-12:** Given ein Teilausfall und ein Totalausfall in einem Trip / When der Satz gebildet wird / Then bleiben die Totalausfall-Sätze aus #3903 im Wortlaut unverändert (`Gewitterdaten fehlen: Quelle nicht erreichbar, …`), und ein Bericht ohne Lücke, mit abgewähltem Gewitter oder ohne Teilausfall ist zeichengleich zu vor dieser Änderung.
- [x] **AC-13:** Given ein Trip, bei dem nur der Folgetag Sa Lücken hat / When Mail und Telegram erzeugt werden / Then trägt nur die Ausblickszelle von Sa `?`, die berichtete Etappe bleibt unverändert, und der Satz nennt `Sa ohne Daten` ohne Uhrzeit.
- [ ] **AC-14 (nachgelagert):** Staging-Nachweis nach Auslieferung (/e2e-verify): echte Trip-Briefing- und Orte-Mail mit erzwungenem Teilausfall, Validatoren Exit 0, `?` samt Satz — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:**
Testlauf (benannte Dateien: test_gewitter_teilausfall_3909, test_gewitter_ausfall_sichtbar_3903, test_thunder_budget_and_failsoft, test_thunder_additive_enrichment_health, test_thunder_enrichment_health_journal, test_gewitterausfall_journal_je_quelle, Go ./internal/scheduler/): alles gruen, Ausgabe in docs/artifacts/gewitter-luecken-kennzeichnen-3909/adversary-testlauf.txt. Mutationen: 31 (davon 2 Kontrollen ohne Aenderung), Skript im Scratchpad, Sicherung je Datei, danach cmp identisch, git status sauber.

Gefangen (RED): Totalausfall-Satz aus Luecke (M05), keine Fensterzusammenfassung (M06), Einzelstunde als Fenster (M07), _merge_hour all->any (M02), partial->ok (M03, M30), EN-Katalog (M09, M10), heute-Label (M26), _gewitter_ausgefallen nur meta (M11), SMS-Trip (M12), Ankunft ohne Luecke (M14), ICON-EU Fehl/Budget (M15, M16), Meteo-France Budget und _mit_luecken (M17, M18), Abbruch >= (M20), ICON-D2 Fehl/Budget (M24, M25), Journal-Zaehlung (M27), Go-Switch ohne partial (M23).

NICHT gefangen (GREEN): M28, M08, M13, M01, M19, M21, M22.
- F001 (MEDIUM): `_luecken_stunden` darf `all`-Regel zu `any` verfaelschen (fallback_notice.py:292-305, `stunden.get(schluessel, True) and bool(...)` -> `get(..., False) or bool(...)`), kein Test wird rot. Der Satz haelt damit AC-11 an der Ankunftsstunde nicht ab (Tabelle ohne `?`, Satz nennt die Stunde), die Zusicherung ist nur an `_merge_hour` und der Tabelle geprueft, nicht dort, wo der Satz entsteht. Real-Probe (Etappe mit Luecke 19 Uhr, Nacht belegt): aktuell weder `?` noch Satz, korrekt, aber ungeschuetzt.
- F002 (MEDIUM): Orte-Folgetage im Satz (fallback_notice.py:374-376) beliebig auf `[]` setzbar, kein Test rot (orte_ergebnis hat keine Ausblickspunkte). Eigene Probe mit Ausblickspunkten und Luecke Sa: Satz nennt `Sa ohne Daten`, die Ausblickszelle zeigte im HTML-Diff aber kein `?` (nur der Satz kam hinzu). `ort_gewitter_satz` prueft anders als `trip_gewitter_satz` nicht, ob der Ausblick Gewitter zeigt. AMBIGUOUS: Satz ohne sichtbares `?` moeglich, spec AC-4 fordert Test nicht ausdruecklich.
- F003 (MEDIUM): `?` in der Orte-SMS bei Punkt-Luecke (orte_sms.py:184-187) entfernbar ohne roten Test; Spec-Dateiliste nennt die Datei, AC-3 testet nur Trip.
- F004 (MEDIUM, AMBIGUOUS): Budget 0 (ICON-D2 und ICON-EU, eigene Probe) liefert JEDE Stunde als Luecke und bucht `partial` (thunder_enrichment.py:484-491, 621); Go zaehlt partial als Erfolg (enrichment_health.go:39, 187-191), ein dauerhaft leeres Budget bleibt fuer failing_since unsichtbar. Entspricht dem Wortlaut AC-10, widerspricht dem Zweck der Betriebssicht. Vorschlag: bei 100 % Luecken `unavailable`/`fallback` buchen oder Schwelle dokumentieren.
- F005 (LOW): Wachposten `all(... is None fuer _LEITFELDER)` (thunder_enrichment.py:543) ohne Test; GeoSphere schreibt cape/cin, kein Leitfeld, Vertretung laeuft nur nach Ausfall der Primaerquelle: Pfad praktisch unerreichbar (toter Schutz oder Test fehlt).
- F006 (LOW): Zusatzquellen buchen weiter `ok` auch mit Luecken und markieren bei leerem `ThunderSignale` nichts (thunder_enrichment.py:705-711); heute inert, da keine Zusatzquelle ein Leitfeld traegt.
- M19, M21, M22 sind in der Praxis aequivalente Mutanten (dict mit None-Schluesseln ist truthy; Go: lastSuccessAt filtert partial ohnehin) , keine Befunde.

**Implementierer:** (offen, siehe Runde 2)

### Runde 2
**Adversary:**
Nachpruefung der gemeldeten Abweichungen: (a) `trip_gewitter_satz` braucht `tz`: alle vier Aufrufer uebergeben es (compact.py:256, html.py:1239, plain.py:286, narrow.py:1344), kein weiterer Aufrufer ohne tz (grep), akzeptabel. (b) Ankunftsstunde ueber day_window.ankunft_ohne_luecke (day_window.py:94, trip_report.py:572-580): Tabelle folgt der Regel von `_merge_hour` (day_window.py:88-90), M14 gefangen; Duplikat der Regel in zwei Stellen (Tabelle/Satz) ist die Ursache von F001. (c) test_ac5_getrennte_fenster ASCII-Faltung nur Kompakt: Satzbildung unveraendert, akzeptabel. (d) zwei 3903-Tests auf AC-11: Regel-konform. (e) Budget-0 jetzt `partial`: siehe F004. (f) Totalausfall-Satz nur aus meta.thunder_unavailable (fallback_notice.py:346-347): M05 gefangen, AC-12 gruen.
Eigene Probe Ankunftsstunde (nur Etappe Luecke, Nacht belegt): kein `?`, kein Satz. Normalbetrieb ohne Luecke zeichengleich (AC-12 Tests gruen).
**Implementierer:** (offen)

### Runde 3 (zweite Adversary-Runde nach BROKEN, Nachbesserung uncommittet)
**Adversary:**
Testlauf (benannte Dateien: Teilausfall-3909, 3903, fallback_notice, Journal je Quelle, 3 tdd-Thunder-Dateien, 30 Orte-/Compare-/Formatter-Dateien, siehe adversary-testlauf-r2.txt): keine F/E-Zeichen, kein FAILED; Go `go test ./internal/scheduler/` ok. Mutationen N01-N20 (Skript scratchpad/mut2.py), je String-Ersetzung mit externer Sicherung, danach `cmp` identisch fuer alle 6 beruehrten Dateien (Vergleich gegen Sicherung vor Lauf), git status unveraendert.

F001 geschlossen: Code reference src/output/renderers/day_window.py:114 (`stunde_ist_luecke`, einzige Regel, genutzt in day_window.py:88 `_merge_hour`, :110 `ankunft_ohne_luecke`, :129 `luecken_stunden`). N01 (all->any), N02 (Satz-Pfad any), N03, N04, N05 alle RED (test_ac11_*, test_f001_ankunftsstunde_im_satz_*). Alte M28 existiert nicht mehr, Duplikat entfernt.
F002 geschlossen: Code reference src/output/renderers/fallback_notice.py:341-366 (`ort_gewitter_satz` mit `bereiche`), src/output/renderers/email/compare_html.py:746 (`gewitter_bereiche`), src/output/renderers/comparison.py:333-340, :850, :919, src/output/renderers/email/compact_compare.py:247. N06 (Folgetage leer), N07 (Ausblick immer), N10 (Ausblick nie), N11 (Tupel vertauscht), N12, N14, N16, N17 (bereiche fest (True,True) in HTML/Kompakt/Text/Telegram), N13, N15, N18 RED. Ausblickszelle `?` und Satz sind gekoppelt (test_f002_orte_folgetag_zelle_und_satz).
F003 geschlossen: Code reference src/output/renderers/orte_sms.py:184-187. N20 (Lueckenbedingung entfernt) RED durch test_f003_orte_sms_fragezeichen_bei_punkt_luecke (SMS 160, Premium, Telegram-Kurzform). Orte-SMS nutzt `any` pro Punkt statt stunde_ist_luecke: Orte haben genau einen Punkt je Stunde, aequivalent.
Regressionen: keine. Alle vier Aufrufer von `ort_gewitter_satz` (comparison.py:338, :919, compact_compare.py:249, compare_html.py:1062) uebergeben `bereiche`; `_luecken_stunden` und alle Altnutzer entfernt (grep leer); `gewitter_gezeigt` bleibt als duenner Wrapper. Orte ohne Luecke zeichengleich (AC-12-Tests und 3903-Tests gruen), Trip unveraendert (trip_gewitter_satz nicht beruehrt, nur Helferwechsel; Trip-Tests gruen), Totalausfall-Woertlaut unveraendert.

Neue Befunde:
- F007 (MEDIUM, edge_case/Mutationsluecke): Orte-Satz-Fenster fuer heute haengt am Flag `werte_gezeigt` (src/output/renderers/fallback_notice.py:360). N08 (`if werte_gezeigt` -> `if True`) bleibt GREEN: kein Test prueft den Fall „Orte-Bericht, Luecke in hourly_data heute, Uebersicht und Stundenverlauf ohne Gewitter, nur der Ausblick zeigt Gewitter“. Dann nennt der Satz ein heute-Fenster ohne sichtbares `?`, genau die Fehlerklasse, die F002 fuer Folgetage schloss. N09 (Flag auf False) ist RED, nur die Gegenrichtung ist geschuetzt. Fix: ein Test ohne_gewitter_in=("werte","stunden") mit Ausblick-Gewitter und Luecke heute, erwarteter Satz nur mit Folgetagen bzw. keiner.
- F008 (LOW, vorbestehend aus #3903): Telegram `gewitter = ... if show_fallback_notice else (False, False)` (src/output/renderers/comparison.py:850-852). N19 (`if True`, Schalter ignoriert) GREEN: kein Test fuer Telegram mit abgeschaltetem Vertretungshinweis. Text/HTML/Kompakt-Pendants sind durch test_ac10 geschuetzt.
Weitere Pflichtdateien zitiert: src/output/renderers/email/html.py:1239, plain.py:286, compact.py:256, narrow.py:1344, sms_trip.py:553, trip_report.py:572, src/providers/base.py:71, dwd.py:522, dwd_eu.py:447, meteofrance.py:715, thunder_enrichment.py:536, enrichment_health.py:59, internal/scheduler/enrichment_health.go:39, src/services/trip_report_scheduler.py:421 (unveraendert, Befunde Runde 1/2 weiter gueltig).
**Implementierer:** (offen)

## Verdict Runde 3
BROKEN: F001-F003 wirksam geschlossen, keine Regression; F007 (MEDIUM) neue Mutationsluecke am neuen `bereiche`-Flag, F008 LOW. Mit einem Zusatztest zu F007 VERIFIED erreichbar.

## Belege je Punkt (Confirmation)
- Input/Output/Side effects: CONFIRMED. Code reference: src/providers/base.py:71 (ThunderSignale mit luecken), src/providers/dwd.py:522 (_thunder_signale), src/providers/dwd_eu.py:447 (fehl + Budget), src/providers/meteofrance.py:715 (_mit_luecken), src/providers/thunder_enrichment.py:536 (_markiere_luecken), src/providers/enrichment_health.py:59 (OUTCOME_PARTIAL), internal/scheduler/enrichment_health.go:39 (partial = Erfolg), src/services/trip_report_scheduler.py:421 (Folge-Etappe).
- AC-1 CONFIRMED: Code reference src/output/renderers/email/html.py:1239 und src/output/renderers/fallback_notice.py:335 (Satz mit Fenster); Mutationen M05, M06 rot.
- AC-2 CONFIRMED: Code reference src/output/renderers/email/plain.py:286, src/output/renderers/email/compact.py:256 (ascii_safe, tz), src/output/renderers/narrow.py:1344.
- AC-3 CONFIRMED (Trip): Code reference src/output/renderers/sms_trip.py:553-555; M12 rot. Orte-SMS siehe F003.
- AC-4 CONFIRMED mit Einschraenkung: src/output/renderers/fallback_notice.py:358 (ort_gewitter_satz), src/output/renderers/orte_sms.py:184 (F003), Folgetage F002.
- AC-5 CONFIRMED: src/output/renderers/fallback_notice.py:310 (_stundenfenster), :324 (_luecken_fenster); M06, M07, M26 rot.
- AC-6 CONFIRMED: Katalogschluessel de/en mail.json; M09, M10 rot.
- AC-7 CONFIRMED: Maske/Reichweite nie in luecken, src/providers/base.py:83 (aus_abruf) und dwd.py:522; Tests ac7 gruen; M19 aequivalent.
- AC-8 CONFIRMED mit Vorbehalt F005: src/providers/thunder_enrichment.py:543.
- AC-9 CONFIRMED: dwd.py:522, dwd_eu.py:447, meteofrance.py:715; M15-M18, M20, M24, M25 rot.
- AC-10 CONFIRMED nach Wortlaut, F004: src/providers/thunder_enrichment.py:484; M03, M27, M30, M23 rot.
- AC-11 CONFIRMED an _merge_hour (src/output/renderers/day_window.py:88) und Tabelle (day_window.py:94, trip_report.py:572); Satz-Regel ungeschuetzt (F001).
- AC-12 CONFIRMED: Totalausfall nur aus meta, fallback_notice.py:346; Tests gruen.
- AC-13 CONFIRMED: src/services/trip_report_scheduler.py:421; M11 rot.
- AC-14: SPAETER (Staging-Nachweis in /e2e-verify), hier nicht bewertet.

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict
BROKEN (nur Mutations-Luecken F001-F003 MEDIUM, F004 AMBIGUOUS; kein funktionaler Fehler reproduziert)

### Runde 4 (dritte Adversary-Runde, PO-Override; nur Tests seit Runde 3 geaendert)
**Adversary:**
Testlauf (adversary-testlauf-r3.txt): 599 passed, 4 deselected (Live-Marker), 0 failed; Go `go test ./internal/scheduler/` ok. Mutationen je String-Ersetzung mit externer Sicherung (scratchpad/orig3), danach `cmp` identisch fuer alle beruehrten Dateien; orte_sms.py im git status unveraendert.
F007 geschlossen: Code reference src/output/renderers/fallback_notice.py:360 (`if werte_gezeigt`). N08 (-> `if True`) jetzt RED durch test_f007_orte_heute_fenster_nur_wenn_werte_oder_stunden_gewitter_zeigen[html]; Gegenrichtung N09 bereits RED; test_f007_orte_nur_folgetage_... prueft zusaetzlich den positiven Fall (nur Folgetage im Satz).
F008 geschlossen: Code reference src/output/renderers/comparison.py:850-852. N19 (-> `if True`) jetzt RED durch test_f008_orte_telegram_ohne_vertretungshinweis_kein_satz[hinweis_aus]; hinweis_an prueft den Satz mit Schalter.
Stichproben N01 (all->any), N06 (Folgetage leer), N07 (Ausblick immer), N20 (Orte-SMS-Luecke): alle RED (test_ac11_merge_hour_..., test_f002_orte_folgetag_zelle_und_satz[html], test_f002_..._kein_kuerzel[html], test_f003_orte_sms_fragezeichen_bei_punkt_luecke).
Regressionen: keine; App-Code gegenueber Runde 3 unveraendert. F004-F006 (Tech-Lead-Entscheidung) nicht erneut gemeldet.
**Implementierer:** keine offenen Punkte.

## Verdict Runde 4
VERDICT: VERIFIED

VERIFIED: F001-F003, F007, F008 wirksam geschlossen; AC-1 bis AC-13 bestaetigt (AC-14 Staging-Nachweis spaeter in /e2e-verify).

## Code-Referenzen (Pflichtdateien, Stand nach Runde 4)

Code reference: internal/scheduler/enrichment_health.go:35
Code reference: src/output/renderers/day_window.py:114
Code reference: src/output/renderers/email/compact.py:256
Code reference: src/output/renderers/email/html.py:1239
Code reference: src/output/renderers/email/plain.py:286
Code reference: src/output/renderers/fallback_notice.py:341
Code reference: src/output/renderers/narrow.py:1344
Code reference: src/output/renderers/orte_sms.py:186
Code reference: src/output/renderers/sms_trip.py:555
Code reference: src/output/renderers/trip_report.py:572
Code reference: src/providers/base.py:71
Code reference: src/providers/dwd.py:522
Code reference: src/providers/dwd_eu.py:436
Code reference: src/providers/enrichment_health.py:59
Code reference: src/providers/meteofrance.py:715
Code reference: src/providers/thunder_enrichment.py:536
Code reference: src/services/trip_report_scheduler.py:421
Code reference: src/output/renderers/comparison.py:852
Code reference: src/output/renderers/email/compare_html.py:746
Code reference: src/output/renderers/email/compact_compare.py:247

## Geprüfte Dateien

- sha256:5baee311169f93603e0396ab0d4b2095541b9839817ef06864698599b009e4b8  internal/scheduler/enrichment_health.go
- sha256:430af904fab176402bfcbb5fc685e0466e3fb676cdba80a1c76c521093332545  src/output/renderers/comparison.py
- sha256:04d3edb562a53a6f638dfe1f3388ec79c967bd7f9e4eb0b5419eb039951ed7ca  src/output/renderers/day_window.py
- sha256:4df4952e0726d9d59777eaf5ee2aa11a7499f524d901deae675e48aed8a8c660  src/output/renderers/email/compact.py
- sha256:0eac0937c180fc911a6683de7313509c5beb926027df3a2b9cbf0fcb01c98624  src/output/renderers/email/compact_compare.py
- sha256:ad4e750d12fb279efd173ee232bfc8c767f21ae9a6b064c08575ede0aaa5da25  src/output/renderers/email/compare_html.py
- sha256:4f64d5f346f09619a54f1d13da6671a1fd0b44d4efb13636882a1d021a9ec4a6  src/output/renderers/email/html.py
- sha256:8121bfa56b532d4292b31f8c0935cd647956340ea83ef0715ebf3535e2568c27  src/output/renderers/email/plain.py
- sha256:5c49d98ec090ebb80f5d48d57ac6d01b3ea2a83ca05c4e273855022629e02914  src/output/renderers/fallback_notice.py
- sha256:568bf2908af4337a96bc4bb877b72a09589ee1b3269c9fa234e58fefc717d1d1  src/output/renderers/narrow.py
- sha256:9e0ee9f1bf085ec1b171d0f52b8afcd13a3130f0a384930f001067d581b8dacb  src/output/renderers/orte_sms.py
- sha256:8f8ff54400987706ef24a14d0db87646ddeed1fcbacd89d3cb9644f909510520  src/output/renderers/sms_trip.py
- sha256:bec4c633cc29940e83fed23fd4ce9d6aa3d0e055c84c873b5eaaa6903cf416f5  src/output/renderers/trip_report.py
- sha256:33b543c8211adb17effea5327a4a37c0d6889a79981457deb3c7d121a27406bf  src/providers/base.py
- sha256:e95ac79ec53b93806dd5a9d5b483f78b78307079ee5a7a785667e69f41975aa4  src/providers/dwd.py
- sha256:b83ed84450a70eac76714f512cf5389a7f6af98781a138f792717614479224d2  src/providers/dwd_eu.py
- sha256:4de0b9d3bb47b92771ca28f4c76e60c026543a777252e4883242b794a2ab21b5  src/providers/enrichment_health.py
- sha256:c3c6a4ea9f155db9b50c07c3a5170e0b24f19e940e408d22e2abf7927cd97356  src/providers/meteofrance.py
- sha256:7ed3aa45ffa25bd42ecc3ecf010e0063e84ea0ac82db09c2f5b58c73b09d51c0  src/providers/thunder_enrichment.py
- sha256:6c93215f4a1657437f97b3e811de62577ac4ceca6750d0b49014df4e3de8f331  src/services/trip_report_scheduler.py

## Prüfbasis

- base: 2d58d7d490a3d53fe2b2847a2659b83808ff4ee2
- blob:af22758efedac5073a34f6a8360d583d0f141a90  internal/scheduler/enrichment_health.go
- blob:aeb9154a823b2e6e5e5dde339d4454a2bd842d65  src/output/renderers/comparison.py
- blob:883d6224dfbfcb8538479051ce9c688e6ecd4508  src/output/renderers/day_window.py
- blob:1928d033561a99c0d989fa311decac750e88ef7a  src/output/renderers/email/compact.py
- blob:7f26d4fcb8a96b8a96728672dd1bd16b0af404c3  src/output/renderers/email/compact_compare.py
- blob:da81481c9562f7ae7f5508c20c5238e080726451  src/output/renderers/email/compare_html.py
- blob:5b971c9ae7d3a6b9265f51de524e36fd7c3a6bc2  src/output/renderers/email/html.py
- blob:e5933dee320ad585676724caaace0f8b9e2ce6dc  src/output/renderers/email/plain.py
- blob:5bbea920869a46217c28414e8bcb9708dc5fba60  src/output/renderers/fallback_notice.py
- blob:b9d7bbd5a06170a8429f99c603e1f2d12f8cffe8  src/output/renderers/narrow.py
- blob:cf998c850a3d8fe2665cff0a44953db137375a79  src/output/renderers/orte_sms.py
- blob:df9b221b5b9f41128744aa30d37e3b02a9c52269  src/output/renderers/sms_trip.py
- blob:a9366af1407961f2b98bf25679e85fda729f6771  src/output/renderers/trip_report.py
- blob:266734a4c8af67005e4f6e3682e0386d13691b4b  src/providers/base.py
- blob:37402ef48fc6a4b60ea442cea7c06f6172075fd3  src/providers/dwd.py
- blob:4cd66bc08883f39f2fa5643bbe20a563798a7db6  src/providers/dwd_eu.py
- blob:b9b7fd7b42979f0f685fb4779a82033e04c7673f  src/providers/enrichment_health.py
- blob:fc1a62a05ad4fd1566129cd86b249f38752b6b92  src/providers/meteofrance.py
- blob:99c65a7f8b63f918db9e77ea6ba767f90c1b516c  src/providers/thunder_enrichment.py
- blob:a7e14e6eadcfba9950f163f4b978227b7fde2f59  src/services/trip_report_scheduler.py
- fp:d7f09d4bf61734f4a2030a268ce2970e0deddb2a2eb2b2bc8f57023f1901f9b7  internal/scheduler/enrichment_health.go
- fp:e48557e0995d060cfea358cf06e4c5808add9e181d1855ce8b343413614104d4  src/output/renderers/comparison.py
- fp:afe5d7ca032df65b05121d29f49cc55d9e2fb6d7956989a43a813a9816c9e96f  src/output/renderers/day_window.py
- fp:badffae0867084952b7f74e5985bc89dfefe4012748ef8dedb4e0a316ef5a9e3  src/output/renderers/email/compact.py
- fp:c02e184ece015e31c1a0a2d9817d301ba8e6e221cdd89d03095df538c29c85c2  src/output/renderers/email/compact_compare.py
- fp:ff0826eab18b524ce2eabf4b3c2a74849266752e1bf07f415c0baaa45dff85f2  src/output/renderers/email/compare_html.py
- fp:f9a30ab63511b2ced0cf611f9c9f20eae99bb54459a2eb41ac10b8b7543fb0b0  src/output/renderers/email/html.py
- fp:f9a30ab63511b2ced0cf611f9c9f20eae99bb54459a2eb41ac10b8b7543fb0b0  src/output/renderers/email/plain.py
- fp:2188e8850aa42569d531e363d6bed8a413247d1941838885baf8ca3e9be6b60d  src/output/renderers/fallback_notice.py
- fp:a93f3961c9cb0b194646c5d10ada495289b0413ee31e239d82e86ab91aff9a75  src/output/renderers/narrow.py
- fp:f35c3f37bf8689d8d48f3119a87e2713ea03a590e1e3cb0d9be80d504efe6262  src/output/renderers/orte_sms.py
- fp:10e98ef57e432ad72b801ab8a386789c0a6cd5b12c19ce37a0277009f87deece  src/output/renderers/sms_trip.py
- fp:5fab33b38043f1b2f7f1ef5dff8325fdfd471860eeef9435a91758a603b1ba9d  src/output/renderers/trip_report.py
- fp:791d41fd1bd88a7498cdc276ba0b142ff138da7cd3fc7e325690415719b9f0e1  src/providers/base.py
- fp:cb4b80786b8ad22d6c719002a83fb66cb5daeafeece8e1cbceb41ea08951f1b7  src/providers/dwd.py
- fp:a715d0389461492590a59f31e7ba67b180a7f45a1716d6c2da522015d03ddd73  src/providers/dwd_eu.py
- fp:c80eef8325b6e64e55a177e2eef3dbd70181c00e81ab815563e699f19c8d14f3  src/providers/enrichment_health.py
- fp:fddaf56643b136bf1df1a2a9ae4da876c5b11286520a4264945c01808c303c4b  src/providers/meteofrance.py
- fp:6e5e477bacd1d1dd9c8e924706abd13c3746ac2e741f69db0390903a267c1407  src/providers/thunder_enrichment.py
- fp:dc00c28c7eca072ba02676b4501b7b2cc9d0dfc78112ad52b66d5110641ebb25  src/services/trip_report_scheduler.py

## Geprüfte Dateien

- sha256:5baee311169f93603e0396ab0d4b2095541b9839817ef06864698599b009e4b8  internal/scheduler/enrichment_health.go
- sha256:430af904fab176402bfcbb5fc685e0466e3fb676cdba80a1c76c521093332545  src/output/renderers/comparison.py
- sha256:04d3edb562a53a6f638dfe1f3388ec79c967bd7f9e4eb0b5419eb039951ed7ca  src/output/renderers/day_window.py
- sha256:4df4952e0726d9d59777eaf5ee2aa11a7499f524d901deae675e48aed8a8c660  src/output/renderers/email/compact.py
- sha256:0eac0937c180fc911a6683de7313509c5beb926027df3a2b9cbf0fcb01c98624  src/output/renderers/email/compact_compare.py
- sha256:ad4e750d12fb279efd173ee232bfc8c767f21ae9a6b064c08575ede0aaa5da25  src/output/renderers/email/compare_html.py
- sha256:4f64d5f346f09619a54f1d13da6671a1fd0b44d4efb13636882a1d021a9ec4a6  src/output/renderers/email/html.py
- sha256:8121bfa56b532d4292b31f8c0935cd647956340ea83ef0715ebf3535e2568c27  src/output/renderers/email/plain.py
- sha256:5c49d98ec090ebb80f5d48d57ac6d01b3ea2a83ca05c4e273855022629e02914  src/output/renderers/fallback_notice.py
- sha256:568bf2908af4337a96bc4bb877b72a09589ee1b3269c9fa234e58fefc717d1d1  src/output/renderers/narrow.py
- sha256:9e0ee9f1bf085ec1b171d0f52b8afcd13a3130f0a384930f001067d581b8dacb  src/output/renderers/orte_sms.py
- sha256:8f8ff54400987706ef24a14d0db87646ddeed1fcbacd89d3cb9644f909510520  src/output/renderers/sms_trip.py
- sha256:bec4c633cc29940e83fed23fd4ce9d6aa3d0e055c84c873b5eaaa6903cf416f5  src/output/renderers/trip_report.py
- sha256:33b543c8211adb17effea5327a4a37c0d6889a79981457deb3c7d121a27406bf  src/providers/base.py
- sha256:e95ac79ec53b93806dd5a9d5b483f78b78307079ee5a7a785667e69f41975aa4  src/providers/dwd.py
- sha256:b83ed84450a70eac76714f512cf5389a7f6af98781a138f792717614479224d2  src/providers/dwd_eu.py
- sha256:4de0b9d3bb47b92771ca28f4c76e60c026543a777252e4883242b794a2ab21b5  src/providers/enrichment_health.py
- sha256:c3c6a4ea9f155db9b50c07c3a5170e0b24f19e940e408d22e2abf7927cd97356  src/providers/meteofrance.py
- sha256:7ed3aa45ffa25bd42ecc3ecf010e0063e84ea0ac82db09c2f5b58c73b09d51c0  src/providers/thunder_enrichment.py
- sha256:6c93215f4a1657437f97b3e811de62577ac4ceca6750d0b49014df4e3de8f331  src/services/trip_report_scheduler.py

## Prüfbasis

- base: 2d58d7d490a3d53fe2b2847a2659b83808ff4ee2
- blob:af22758efedac5073a34f6a8360d583d0f141a90  internal/scheduler/enrichment_health.go
- blob:aeb9154a823b2e6e5e5dde339d4454a2bd842d65  src/output/renderers/comparison.py
- blob:883d6224dfbfcb8538479051ce9c688e6ecd4508  src/output/renderers/day_window.py
- blob:1928d033561a99c0d989fa311decac750e88ef7a  src/output/renderers/email/compact.py
- blob:7f26d4fcb8a96b8a96728672dd1bd16b0af404c3  src/output/renderers/email/compact_compare.py
- blob:da81481c9562f7ae7f5508c20c5238e080726451  src/output/renderers/email/compare_html.py
- blob:5b971c9ae7d3a6b9265f51de524e36fd7c3a6bc2  src/output/renderers/email/html.py
- blob:e5933dee320ad585676724caaace0f8b9e2ce6dc  src/output/renderers/email/plain.py
- blob:5bbea920869a46217c28414e8bcb9708dc5fba60  src/output/renderers/fallback_notice.py
- blob:b9d7bbd5a06170a8429f99c603e1f2d12f8cffe8  src/output/renderers/narrow.py
- blob:cf998c850a3d8fe2665cff0a44953db137375a79  src/output/renderers/orte_sms.py
- blob:df9b221b5b9f41128744aa30d37e3b02a9c52269  src/output/renderers/sms_trip.py
- blob:a9366af1407961f2b98bf25679e85fda729f6771  src/output/renderers/trip_report.py
- blob:266734a4c8af67005e4f6e3682e0386d13691b4b  src/providers/base.py
- blob:37402ef48fc6a4b60ea442cea7c06f6172075fd3  src/providers/dwd.py
- blob:4cd66bc08883f39f2fa5643bbe20a563798a7db6  src/providers/dwd_eu.py
- blob:b9b7fd7b42979f0f685fb4779a82033e04c7673f  src/providers/enrichment_health.py
- blob:fc1a62a05ad4fd1566129cd86b249f38752b6b92  src/providers/meteofrance.py
- blob:99c65a7f8b63f918db9e77ea6ba767f90c1b516c  src/providers/thunder_enrichment.py
- blob:a7e14e6eadcfba9950f163f4b978227b7fde2f59  src/services/trip_report_scheduler.py
- fp:d7f09d4bf61734f4a2030a268ce2970e0deddb2a2eb2b2bc8f57023f1901f9b7  internal/scheduler/enrichment_health.go
- fp:e48557e0995d060cfea358cf06e4c5808add9e181d1855ce8b343413614104d4  src/output/renderers/comparison.py
- fp:afe5d7ca032df65b05121d29f49cc55d9e2fb6d7956989a43a813a9816c9e96f  src/output/renderers/day_window.py
- fp:badffae0867084952b7f74e5985bc89dfefe4012748ef8dedb4e0a316ef5a9e3  src/output/renderers/email/compact.py
- fp:c02e184ece015e31c1a0a2d9817d301ba8e6e221cdd89d03095df538c29c85c2  src/output/renderers/email/compact_compare.py
- fp:ff0826eab18b524ce2eabf4b3c2a74849266752e1bf07f415c0baaa45dff85f2  src/output/renderers/email/compare_html.py
- fp:f9a30ab63511b2ced0cf611f9c9f20eae99bb54459a2eb41ac10b8b7543fb0b0  src/output/renderers/email/html.py
- fp:f9a30ab63511b2ced0cf611f9c9f20eae99bb54459a2eb41ac10b8b7543fb0b0  src/output/renderers/email/plain.py
- fp:2188e8850aa42569d531e363d6bed8a413247d1941838885baf8ca3e9be6b60d  src/output/renderers/fallback_notice.py
- fp:a93f3961c9cb0b194646c5d10ada495289b0413ee31e239d82e86ab91aff9a75  src/output/renderers/narrow.py
- fp:f35c3f37bf8689d8d48f3119a87e2713ea03a590e1e3cb0d9be80d504efe6262  src/output/renderers/orte_sms.py
- fp:10e98ef57e432ad72b801ab8a386789c0a6cd5b12c19ce37a0277009f87deece  src/output/renderers/sms_trip.py
- fp:5fab33b38043f1b2f7f1ef5dff8325fdfd471860eeef9435a91758a603b1ba9d  src/output/renderers/trip_report.py
- fp:791d41fd1bd88a7498cdc276ba0b142ff138da7cd3fc7e325690415719b9f0e1  src/providers/base.py
- fp:cb4b80786b8ad22d6c719002a83fb66cb5daeafeece8e1cbceb41ea08951f1b7  src/providers/dwd.py
- fp:a715d0389461492590a59f31e7ba67b180a7f45a1716d6c2da522015d03ddd73  src/providers/dwd_eu.py
- fp:c80eef8325b6e64e55a177e2eef3dbd70181c00e81ab815563e699f19c8d14f3  src/providers/enrichment_health.py
- fp:fddaf56643b136bf1df1a2a9ae4da876c5b11286520a4264945c01808c303c4b  src/providers/meteofrance.py
- fp:6e5e477bacd1d1dd9c8e924706abd13c3746ac2e741f69db0390903a267c1407  src/providers/thunder_enrichment.py
- fp:dc00c28c7eca072ba02676b4501b7b2cc9d0dfc78112ad52b66d5110641ebb25  src/services/trip_report_scheduler.py

## Geprüfte Dateien

- sha256:5baee311169f93603e0396ab0d4b2095541b9839817ef06864698599b009e4b8  internal/scheduler/enrichment_health.go
- sha256:430af904fab176402bfcbb5fc685e0466e3fb676cdba80a1c76c521093332545  src/output/renderers/comparison.py
- sha256:04d3edb562a53a6f638dfe1f3388ec79c967bd7f9e4eb0b5419eb039951ed7ca  src/output/renderers/day_window.py
- sha256:4df4952e0726d9d59777eaf5ee2aa11a7499f524d901deae675e48aed8a8c660  src/output/renderers/email/compact.py
- sha256:0eac0937c180fc911a6683de7313509c5beb926027df3a2b9cbf0fcb01c98624  src/output/renderers/email/compact_compare.py
- sha256:ad4e750d12fb279efd173ee232bfc8c767f21ae9a6b064c08575ede0aaa5da25  src/output/renderers/email/compare_html.py
- sha256:4f64d5f346f09619a54f1d13da6671a1fd0b44d4efb13636882a1d021a9ec4a6  src/output/renderers/email/html.py
- sha256:8121bfa56b532d4292b31f8c0935cd647956340ea83ef0715ebf3535e2568c27  src/output/renderers/email/plain.py
- sha256:5c49d98ec090ebb80f5d48d57ac6d01b3ea2a83ca05c4e273855022629e02914  src/output/renderers/fallback_notice.py
- sha256:568bf2908af4337a96bc4bb877b72a09589ee1b3269c9fa234e58fefc717d1d1  src/output/renderers/narrow.py
- sha256:9e0ee9f1bf085ec1b171d0f52b8afcd13a3130f0a384930f001067d581b8dacb  src/output/renderers/orte_sms.py
- sha256:8f8ff54400987706ef24a14d0db87646ddeed1fcbacd89d3cb9644f909510520  src/output/renderers/sms_trip.py
- sha256:bec4c633cc29940e83fed23fd4ce9d6aa3d0e055c84c873b5eaaa6903cf416f5  src/output/renderers/trip_report.py
- sha256:33b543c8211adb17effea5327a4a37c0d6889a79981457deb3c7d121a27406bf  src/providers/base.py
- sha256:e95ac79ec53b93806dd5a9d5b483f78b78307079ee5a7a785667e69f41975aa4  src/providers/dwd.py
- sha256:b83ed84450a70eac76714f512cf5389a7f6af98781a138f792717614479224d2  src/providers/dwd_eu.py
- sha256:4de0b9d3bb47b92771ca28f4c76e60c026543a777252e4883242b794a2ab21b5  src/providers/enrichment_health.py
- sha256:c3c6a4ea9f155db9b50c07c3a5170e0b24f19e940e408d22e2abf7927cd97356  src/providers/meteofrance.py
- sha256:7ed3aa45ffa25bd42ecc3ecf010e0063e84ea0ac82db09c2f5b58c73b09d51c0  src/providers/thunder_enrichment.py
- sha256:6c93215f4a1657437f97b3e811de62577ac4ceca6750d0b49014df4e3de8f331  src/services/trip_report_scheduler.py

## Prüfbasis

- base: 2d58d7d490a3d53fe2b2847a2659b83808ff4ee2
- blob:af22758efedac5073a34f6a8360d583d0f141a90  internal/scheduler/enrichment_health.go
- blob:aeb9154a823b2e6e5e5dde339d4454a2bd842d65  src/output/renderers/comparison.py
- blob:883d6224dfbfcb8538479051ce9c688e6ecd4508  src/output/renderers/day_window.py
- blob:1928d033561a99c0d989fa311decac750e88ef7a  src/output/renderers/email/compact.py
- blob:7f26d4fcb8a96b8a96728672dd1bd16b0af404c3  src/output/renderers/email/compact_compare.py
- blob:da81481c9562f7ae7f5508c20c5238e080726451  src/output/renderers/email/compare_html.py
- blob:5b971c9ae7d3a6b9265f51de524e36fd7c3a6bc2  src/output/renderers/email/html.py
- blob:e5933dee320ad585676724caaace0f8b9e2ce6dc  src/output/renderers/email/plain.py
- blob:5bbea920869a46217c28414e8bcb9708dc5fba60  src/output/renderers/fallback_notice.py
- blob:b9d7bbd5a06170a8429f99c603e1f2d12f8cffe8  src/output/renderers/narrow.py
- blob:cf998c850a3d8fe2665cff0a44953db137375a79  src/output/renderers/orte_sms.py
- blob:df9b221b5b9f41128744aa30d37e3b02a9c52269  src/output/renderers/sms_trip.py
- blob:a9366af1407961f2b98bf25679e85fda729f6771  src/output/renderers/trip_report.py
- blob:266734a4c8af67005e4f6e3682e0386d13691b4b  src/providers/base.py
- blob:37402ef48fc6a4b60ea442cea7c06f6172075fd3  src/providers/dwd.py
- blob:4cd66bc08883f39f2fa5643bbe20a563798a7db6  src/providers/dwd_eu.py
- blob:b9b7fd7b42979f0f685fb4779a82033e04c7673f  src/providers/enrichment_health.py
- blob:fc1a62a05ad4fd1566129cd86b249f38752b6b92  src/providers/meteofrance.py
- blob:99c65a7f8b63f918db9e77ea6ba767f90c1b516c  src/providers/thunder_enrichment.py
- blob:a7e14e6eadcfba9950f163f4b978227b7fde2f59  src/services/trip_report_scheduler.py
- fp:d7f09d4bf61734f4a2030a268ce2970e0deddb2a2eb2b2bc8f57023f1901f9b7  internal/scheduler/enrichment_health.go
- fp:e48557e0995d060cfea358cf06e4c5808add9e181d1855ce8b343413614104d4  src/output/renderers/comparison.py
- fp:afe5d7ca032df65b05121d29f49cc55d9e2fb6d7956989a43a813a9816c9e96f  src/output/renderers/day_window.py
- fp:badffae0867084952b7f74e5985bc89dfefe4012748ef8dedb4e0a316ef5a9e3  src/output/renderers/email/compact.py
- fp:c02e184ece015e31c1a0a2d9817d301ba8e6e221cdd89d03095df538c29c85c2  src/output/renderers/email/compact_compare.py
- fp:ff0826eab18b524ce2eabf4b3c2a74849266752e1bf07f415c0baaa45dff85f2  src/output/renderers/email/compare_html.py
- fp:f9a30ab63511b2ced0cf611f9c9f20eae99bb54459a2eb41ac10b8b7543fb0b0  src/output/renderers/email/html.py
- fp:f9a30ab63511b2ced0cf611f9c9f20eae99bb54459a2eb41ac10b8b7543fb0b0  src/output/renderers/email/plain.py
- fp:2188e8850aa42569d531e363d6bed8a413247d1941838885baf8ca3e9be6b60d  src/output/renderers/fallback_notice.py
- fp:a93f3961c9cb0b194646c5d10ada495289b0413ee31e239d82e86ab91aff9a75  src/output/renderers/narrow.py
- fp:f35c3f37bf8689d8d48f3119a87e2713ea03a590e1e3cb0d9be80d504efe6262  src/output/renderers/orte_sms.py
- fp:10e98ef57e432ad72b801ab8a386789c0a6cd5b12c19ce37a0277009f87deece  src/output/renderers/sms_trip.py
- fp:5fab33b38043f1b2f7f1ef5dff8325fdfd471860eeef9435a91758a603b1ba9d  src/output/renderers/trip_report.py
- fp:791d41fd1bd88a7498cdc276ba0b142ff138da7cd3fc7e325690415719b9f0e1  src/providers/base.py
- fp:cb4b80786b8ad22d6c719002a83fb66cb5daeafeece8e1cbceb41ea08951f1b7  src/providers/dwd.py
- fp:a715d0389461492590a59f31e7ba67b180a7f45a1716d6c2da522015d03ddd73  src/providers/dwd_eu.py
- fp:c80eef8325b6e64e55a177e2eef3dbd70181c00e81ab815563e699f19c8d14f3  src/providers/enrichment_health.py
- fp:fddaf56643b136bf1df1a2a9ae4da876c5b11286520a4264945c01808c303c4b  src/providers/meteofrance.py
- fp:6e5e477bacd1d1dd9c8e924706abd13c3746ac2e741f69db0390903a267c1407  src/providers/thunder_enrichment.py
- fp:dc00c28c7eca072ba02676b4501b7b2cc9d0dfc78112ad52b66d5110641ebb25  src/services/trip_report_scheduler.py
