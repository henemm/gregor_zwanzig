# Adversary Dialog — feat-3903-gewitter-luecken-sichtbar
Spec: docs/specs/modules/feat_3903_gewitter_ausfall_sichtbar.md
Datum: 2026-12-17 17:32

## Checkliste
- [x] **Input:** Bericht (Trip oder Orte), bei dem für die berichtete Etappe, eine Folge-Etappe oder einen Ort die Gewitterquelle ganz ausgefallen ist.
- [x] **Output:** `?` am Gewitterwert in Werten, Stundenverlauf und Ausblick (gefundener Wert aus der Grundvorhersage bleibt mit `?` dahinter); direkt unter den Werten ein Satz, je Ausgabe genau einmal.
- [x] **Side effects:** keine Persistenz, keine Änderung an Alarmen und Kurzformen; Mailfuß und aufklappbarer Block verlieren die Gewitter-Ausfallzeile.
- [x] **AC-1:** Given ein Orte-Bericht, dessen Gewitterquelle ausgefallen ist / When die Telegram-Langform erzeugt wird / Then zeigen Werte, Stundenverlauf und Ausblick `?` am Gewitterwert, direkt unter den Werten steht `⚠️ Gewitterdaten fehlen: Quelle nicht erreichbar, Einschätzung nur aus der Grundvorhersage` (ohne Ortsnamen, jeder Ort hat dort seinen eigenen Kopf; sichtbar, nicht im aufklappbaren Block), und der Satz kommt genau einmal vor.
- [x] **AC-2:** Given ein Orte-Bericht mit ausgefallener Gewitterquelle / When die Orte-Mail (HTML, Plain und Kompakt) erzeugt wird / Then zeigen alle dort vorhandenen Gewitterwerte (Übersicht, Stundentabelle, Ausblick) `?` statt `–`, der Gewitterwert trägt keinen grünen Punkt mehr, und der Satz steht in HTML und Plain einmal mit vorangestelltem Ortsnamen unter der Übersicht, in der Kompakt-Form einmal als `!! `-Zeile unter der Wertezeile des Orts (ASCII, unter 2048 Byte).
- [x] **AC-3:** Given ein Trip, dessen berichtete Etappe keine Gewitterdaten hat / When die HTML-Mail erzeugt wird / Then zeigen Werte, Stundenverlauf und Ausblick `?` am Gewitterwert, der Satz steht direkt unter den Werten und nicht mehr im Fuß, genau einmal.
- [x] **AC-4:** Given derselbe Trip / When die Plain-Mail erzeugt wird / Then gilt dasselbe wie in AC-3 (`?`, Satz unter den Werten, nicht im Fuß, einmal).
- [x] **AC-5:** Given derselbe Trip / When die Kompakt-Mail erzeugt wird / Then steht der Satz mit `!! ` und ASCII-gefaltet („Einschaetzung") unter den Werten, nicht im Fuß, das Gewitter in Werten und Ausblick trägt `?`, und der Body bleibt unter 2048 Byte, auch bei Folge-Etappen-Satz.
- [x] **AC-6:** Given derselbe Trip / When die Telegram-Langform erzeugt wird / Then zeigen Werte, Stundenverlauf und Ausblick `?`, der Satz steht sichtbar direkt unter den Werten (nicht im Block „Hinweise zu den Daten") und genau einmal.
- [x] **AC-7:** Given ein Trip, bei dem nur eine Folge-Etappe (Sa) ausgefallene Gewitterdaten hat / When Mail (HTML, Plain, Kompakt) und Telegram erzeugt werden / Then trägt nur die Ausblickszelle von Sa `?`, die berichtete Etappe bleibt unverändert, und unter den Werten steht `⚠️ Gewitterdaten lückenhaft: Sa ohne Daten, Einschätzung dort nur aus der Grundvorhersage`; sind mehrere Tage betroffen, stehen die Kürzel mit Komma.
- [x] **AC-8:** Given der Ausfall liegt vor, die Grundvorhersage nennt aber ein Gewitter / When ein Bericht erzeugt wird / Then bleibt der Wert erhalten und `?` steht dahinter (`mittel @14?`), nie `-?` oder `??`.
- [x] **AC-9:** Given ein Orte-Bericht mit einem betroffenen Ort neben einem gesunden / When alle Langform-Ausgaben erzeugt werden / Then trägt nur der betroffene Ort `?` und den Satz; der gesunde Ort ist zeichengleich zum Normalbetrieb.
- [x] **AC-10:** Given ein Bericht ohne Ausfall, oder mit abgewähltem Gewitter, oder ein Ort außerhalb des Gitters, oder ein Tag hinter der Modellreichweite / When die Ausgaben erzeugt werden / Then sind sie zeichengleich zu vor dieser Änderung, ohne zusätzliches `?` und ohne Satz; einzige Ausnahme: bei abgewähltem Gewitter entfällt auch der bisherige Gewitter-Ausfallsatz.
- [x] **AC-11:** Given Météo-France ist Hauptanbieter und die Blitzdaten fallen aus / When Bericht und Journal erzeugt werden / Then ist der Ausfall markiert (`?`, Satz, Journalzeile `unavailable`); fällt nur die Hagelabfrage aus, entsteht keine Kennzeichnung.
- [x] **AC-12:** Given ein Bericht mit Ausfall / When SMS, Premium-SMS, Telegram-Kurzform erzeugt und Alarme ausgewertet werden / Then sind die Kurzformen wie in #3888 (`TH:?`, `TH:M@14(H@16)?`), und die Alarmentscheidungen sind dieselben wie ohne diese Änderung.
- [x] **AC-13:** Given die Kontosprache Englisch / When Trip- und Orte-Bericht mit Ausfall und mit Folge-Etappen-Lücke erzeugt werden / Then stehen die englischen Sätze aus `en/mail.json` (`Thunderstorm data missing: …`, `Thunderstorm data incomplete: Sat without data, …`), `?` und `⚠️` wie im Deutschen.
- [x] **AC-14:** Given ein Bericht mit Ausfall wird gespeichert und neu geladen / When der Schnappschuss geschrieben wird / Then enthält er kein `thunder_gap`, und ein älterer Stand lädt weiter.

## Dialog

### Runde 1
**Adversary:** Behauptung "alles umgesetzt" geprueft gegen die 3 Expected-Behavior-Punkte und AC-1 bis AC-14 an echten Ausgaben (`tests/helpers/gewitterquellen.py`: `trip_formate`/`trip_ausgaben`, `orte_formate`/`orte_ergebnis`, `alle_ausgaben`). Zielsuite (7 Dateien, 281 Tests) und Renderer-Bezug (ca. 1600 Tests: test_compare_html_email, test_issue_1106, test_issue_1107, Golden, Telegram, Kompakt, Briefing, Modus-Matrix) laufen gruen, keine roten Tests, also keine Regression gegen origin/main einzuordnen.
Beweise je Checklistenpunkt:
- Input/Output: Trip und Orte mit Totalausfall: `?` am Gewitterwert in Werten, Stunden, Ausblick; Satz je Ausgabe genau einmal (Probe `probe12`: DE+EN, 16 Ausgaben, je Satz 1, kein `-?`/`??`). Gefundener Wert bleibt (`hoch?`, `mittel @14?`).
- Side effects: Snapshot ohne `thunder_gap` (AC-14 Tests + Mutation D1-D3 rot), Router ohne Feld (E1 rot), Fuss/Block ohne Ausfallzeile (`build_fallback_lines(...) == []`).
- AC-1/AC-6 Telegram: Satz unter den Werten, ausserhalb des aufklappbaren Blocks (Mutation P6, R13, R14 rot).
- AC-2 Orte-Mail: Uebersichtszelle Seefeld `?` ohne Ampelpunkt, Innsbruck behaelt den gruenen Punkt (Probe `probe7`); HTML/Plain Satz mit Ortsname, Kompakt `!! ` ASCII (Mutation R7, R12, R17-R19 rot).
- AC-3/4/5 Trip HTML/Plain/Kompakt: Satz unter den Werten (P1, P3, P4, P5 rot); Kompakt 774 bis 785 Byte, ASCII.
- AC-7: nur Folgetag `?`, Satz "lueckenhaft: Sa ..." (S1, S10 rot); berichtete Etappe geht vor.
- AC-8..AC-14: siehe Mutationsliste (C1-C5, A1-A7, D1-D3, E1, F1-F2, O1-O9).
Randfaelle real belegt: nur Nacht am Ziel betroffen -> `?` und Satz in Plain/Kompakt/Telegram (probe2 P1); Gewitter nur im Stundenverlauf gewaehlt -> Satz in Orte HTML/Plain/Telegram genau einmal, Kompakt ohne (kein Stundenteil) (probe6); Gewitter abgewaehlt -> weder `?` noch Satz (Trip und Orte); Roh/Einfach/Symbol/Vereinfacht in Orte: `?` und Satz in allen Modi (probe9); Beruehrung mit `has_gap`: kein `??`.
**Implementierer:** (kein Dialogpartner; Entscheidungen aus Abschnitt "RED-Stand und Tech-Lead-Entscheidungen" gelesen: Nr. 5 Toenung neutral nur ohne Fund, Nr. 6 Risiko-Punkt als Nebenbefund)

### Runde 2
**Adversary:** Mutations-Gegenprobe ueber alle Schichten: 89 Verfaelschungen per String-Ersetzung (Sicherung `bak/`, nach jeder Mutation Hash-Vergleich, am Ende Gesamtbaum-Hash identisch). 76 gefangen, 13 NICHT gefangen:
- S9/P14 Nacht am Ziel aus `trip_gewitter_satz` bzw. Telegram-Fusszeile entfernt: kein Test rot. Verhalten heute korrekt (probe2 P1), aber nirgends bewacht.
- T6 Pillenton bei Ausfall gruen statt neutral: kein Test rot. Heute neutral (#dde8f3 statt gruen #dcf2e1), nicht bewacht; das ist die sichtbare Falsch-Entwarnung.
- R10/R20 `gewitter_gezeigt` ignoriert den Stundenverlauf (HTML, Telegram): kein Test rot; real korrekt (probe6), nicht bewacht.
- P13 Trip-Telegram-Fusszeile ohne `?` bei gefundenem Wert: kein Test rot (Werteblock traegt `?`).
- B2 Aggregationsregel `thunder_gap: max` entfernt: nur durch den Versions-/Fingerabdrucktest der Beispieldaten rot, kein Verhaltenstest.
- P2, R2, R3, R6, S4, S6: aequivalent bzw. unerreichbar im Normalbetrieb (siehe Bericht).
Fall 4 Risiko-Spalte: Es gibt sie nur in der Trip-HTML-Stundentabelle (`html.py:485`), in der Orte-Mail nur als Legende (`compare_html.py:1877`). Belegt (probe5, ruhige Werte): Trip-Stunde zeigt `Thdr ?`, Risiko-Punkt bleibt gruen (#15803d), `_row_risk` kennt `_thunder_gap` nicht. Keine Spec-Zeile deckt den Risiko-Punkt; Nebenbefund.
**Implementierer:** (nicht erreichbar; Findings an Orchestrator)

## Herkunft der Vorbedingungen

Alle Ausgaben stammen aus den echten Renderern mit Testhelfer-Fixtures (`briefing_html_sprache_fixture`, `vergleichs_mail_fixture`); Meldung des Ausfalls kommt in den Merkmal-Tests aus dem echten Abruf gegen lokale HTTP-Dienste. Kein Staging, keine Live-Versandtests.

## Code references (gelesen)
Code reference: api/routers/forecast.py:77
Code reference: src/app/models.py:250
Code reference: src/app/thunder_scale.py:47
Code reference: src/output/metric_format.py:974
Code reference: src/output/renderers/compare_outlook_metric_ids.py:511
Code reference: src/output/renderers/comparison.py:916
Code reference: src/output/renderers/email/compact.py:254
Code reference: src/output/renderers/email/compact_compare.py:247
Code reference: src/output/renderers/email/compare_html.py:738
Code reference: src/output/renderers/email/helpers.py:768
Code reference: src/output/renderers/email/html.py:1237
Code reference: src/output/renderers/email/outlook.py:776
Code reference: src/output/renderers/email/plain.py:284
Code reference: src/output/renderers/email/thunder_branch.py:206
Code reference: src/output/renderers/fallback_notice.py:270
Code reference: src/output/renderers/narrow.py:282
Code reference: src/output/renderers/narrow.py:766
Code reference: src/output/renderers/day_window.py:39
Code reference: src/output/renderers/trip_report.py:733
Code reference: src/output/tokens/builder.py:282
Code reference: src/providers/meteofrance.py:1053
Code reference: src/providers/thunder_enrichment.py:479
Code reference: src/services/placements_beispiel.py:23
Code reference: src/services/weather_metrics.py:441
Code reference: src/services/weather_snapshot.py:66

## Findings (Stand Runde 2)
F001 MEDIUM edge_case: Nacht-am-Ziel-Beitrag zum Satz (fallback_notice.py:289 `[night_weather]`, narrow.py:282) von keinem Test bewacht (Mutationen S9, P14).
F002 MEDIUM anti_pattern: Pillenton "neutral" statt gruen bei Ausfall (helpers.py:2132) ungetestet (T6): falsche Entwarnung moeglich, wenn jemand die Zeile aendert.
F003 MEDIUM edge_case: `gewitter_gezeigt` Stunden-Zweig (compare_html.py:~752) ungetestet (R10, R20): Gewitter nur im Stundenverlauf.
F004 LOW anti_pattern: Fusszeile Trip-Telegram bei gefundenem Wert (narrow.py:~403) und Aggregationsregel `thunder_gap: max` (weather_metrics.py:460) nur zufaellig bzw. gar nicht bewacht (P13, B2).
N001 Nebenbefund: Risiko-Punkt der Trip-HTML-Stunde bleibt gruen bei Ausfall.
N002 Nebenbefund: Orte-Kompakt: bei Ausfall mit vielen Orten verdraengt der Satz je Ort ganze Orte (12 Orte: normal 11 im Text, Ausfall 7).

### Runde 3 (zweiter Durchgang, nur Tests ergaenzt)
**Adversary:** App-Code per Pruefsumme identisch zur Sicherung (321 Dateien, `src`/`api`); geaendert sind nur `tests/unit/test_gewitter_ausfall_sichtbar_3903.py` und `tests/helpers/gewitterquellen.py` (Parameter `nacht`). Neue Tests gelesen: sie vergleichen echte Ausgaben (Satzliste `== [satz]`, Zelle je Stunde, Pillen-Stil gegen `pill_html`-Referenz, Aggregation ueber `aggregate_stage`), keine Zufallstreffer.
Neu verfaelscht: S9, P14, T6, R10, R20, P13, B2 jetzt alle GEFANGEN. Eigene Varianten: Pille gelb/rot (V1, V1b), Plain-Satz doppelt (V2), nur letztes/erstes Segment (V3, V3b), Aggregation min (V4), Fusszeilenluecke immer False (V5), S8c (Satz fuer Folgetage auch ohne Gewitterspalte; eindeutige Stelle `fallback_notice.py:303`): alle GEFANGEN.
Weiter NICHT gefangen: R16, R3 (user-erreichbar, siehe F005), S4, P2, S6, R2, R6 (aequivalent bzw. unerreichbar, siehe Bericht).
F005: Die Orte-Testdaten setzen `thunder_level` immer auf `NONE`, nie `None`. `comparison_engine.py:434-445` kennt aber den Zustand "kein Wert" (kein Eintrag `thunder_level`). Mit `None`-Punkten und Ausfall: R16 (`comparison.py:_stunden_spalten`, Zweig `thunder_gap`) laesst die Telegram-Stundenspalte `TH` verschwinden (2 -> 0), R3 (`compare_html.py:733`) nimmt dem Telegram- und Kompakt-Wert das `?` (Telegram 2 -> 1, Kompakt 4 -> 3). Beide Fehler sind mit echter Ausgabe belegt (probe15), im heutigen Code korrekt.
N002 korrigiert: der Hinweis `+5 Orte nicht gezeigt` (`compact_compare.py:186`) erscheint im 12-Orte-Fall (Normal: 11 Orte, `+1 Ort nicht gezeigt`; Ausfall: 7 Orte, `+5 Orte nicht gezeigt`). Kein stilles Auslassen, nur 4 Orte weniger sichtbar: LOW.
S4: Fehler-Orte werden in `comparison_engine.py:284` und `:519` ohne `forecast_meta` und ohne Stundendaten gebaut, `ort_gewitter_satz` ist dort wegen `_gewitter_luecke(None, [])` ohnehin leer: aequivalent. P2: `werte_gezeigt` ist `thunder in _pill_metric_ids` (`html.py:1222`); dann liefert `_pill_for_metric` immer eine Pille, `_pills` ist nie leer: unerreichbar.
**Implementierer:** (nicht erreichbar)

### Runde 4 (dritter Durchgang, freigegeben; Test-Stand 443 gruen)
**Adversary:** App- und Testcode per Pruefsumme identisch vor/nach allen Mutationen. Zielsuite (9 Dateien, benannt) 443 passed, 0 failed. Mutationen: `adversary-mutations-5.txt` (59 Verfaelschungen, 52 gefangen, 7 nicht gefangen).
1. `_overview_teile` frueher Rueckkehrzweig (`narrow.py:766`) und Zustand `thunder_level=None` an allen Punkten: Trip, 2 Sprachen x 6 Anzeigeformen (Standard, Roh, Symbol, Vereinfacht, Altbestand Einfach, Altbestand Roh) x 5 Zustaende (alle None, None/NONE gemischt, None neben Fund, ein einziger None-Punkt, alle NONE) x 4 Ausgaben = 240 Faelle echter Ausgabe: `?` am Wert (Fund bleibt: `mittel?`), `?` in jeder Ausblickzelle, Satz genau einmal, kein `-?`/`??`. Orte (Seefeld/Innsbruck, 2 Sprachen x Standard/Einfach/Roh x 6 Zustaende x 4 Ausgaben = 144 Faelle): `?` am Wert, Satz genau einmal, Ausblick `?`, kein `??`; gesunder Ort in den Vergleichen mit der Gesund-Variante zeichengleich (AC-9, 0 Abweichungen). Ohne Ausfall (None ohne Merkmal): weder `?` noch Satz (AC-10).
2. F005 GESCHLOSSEN: R16 und R3 jetzt GEFANGEN (3 bzw. 9 rote Tests, `test_orte_ausfall_ohne_gewitterwert`, `test_orte_ausfall_in_jeder_anzeigeform`); auch R2 (frueher offen) jetzt gefangen. Neuer Zweig narrow.py: N1 (kein `?`), N2 (`?` fuer alle Groessen), N3 (`?` auch ohne Luecke), N4 (letztes Element), N6 bis N12 (Weitergabe, Blickkontext, Wertzeile, Fusszeile, Nacht, any/all) alle GEFANGEN. Einzige offene: N5 (zweites Tupelelement `wert` der fruehen Rueckkehr ohne `?`): `_overview_teile` liefert es nur an `_overview_line` (narrow.py:667), die im Produktivcode keinen Aufrufer hat (nur Tests); das Telegram nutzt das fuenfte Element: wirkungsgleich.
3. Stichprobe fruehere Mutationen, 38 Stueck (A1 A4 A6 B1 B3 C1 C5 D1 E1 F1 F2 G1 S1 S2 S5 S10 T1 T2 T4 T5 O1 O3 O5 O8 O9 P1 P3 P4 P6 P8 P11 R1 R7 R9 R13 R15 R17 R18): alle 38 GEFANGEN, je Schicht (Anbieter, Aggregat, Skala, Snapshot, Router, Baukasten, Modell, Satz, Trip-Tabelle, Pille, Ausblick, HTML/Plain/Kompakt, Trip-Telegram, Orte HTML/Plain/Telegram/Kompakt). Die Testumbauten haben nichts verloren.
4. Eigene Angriffe: leere Nachtreihe (Etappe Ausfall: `?` und Satz; Etappe gesund: kein `?`, kein Satz), Ausblick leer/`None` (kein Absturz, Satz bleibt), Gewitter abgewaehlt plus Ausfall (kein Satz), Folge-Tage Sa / Sa,So / So (EN) mit Satz, Etappe nur mit Reihenmerkmal (Satz, Tageswert `kein Gewitter` ohne `?`; im Betrieb nicht herstellbar, weil `markiere_ausfall` Reihe und Punkte zusammen setzt und ein geladener Schnappschuss eine frische Meta baut), Nacht nur mit Reihenmerkmal (ebenso), abweichende Auswahl je Kanal bei Orten (nur Stunden / nur Ausblick / nur Werte) ohne Abweichung. Keine Fehlfunktion gefunden.
5. Begruendungen gegengeprueft: R6 wirkungsgleich: `katalog_form('thunder','email','html','raw') == 'ampelpunkt'`, also `einfach_fn` immer gesetzt, der Wortzweig fuer `thunder_max` ist im HTML tot. S4: Fehlerort traegt weder Meta noch Punkte (`comparison_engine.py:284, 519`), Schutz doppelt. S6 und P2: `markiere_ausfall` setzt Reihe und Punkte immer zusammen, `_pills` ist bei gewaehltem Gewitter nie leer: im Betrieb unerreichbar. R2: jetzt gefangen. Einstufungen bestaetigt.
6. Ankunft in der letzten Stunde des Tagesfensters (`day_window.py:39` `_merge_hour`), nur Nacht ausgefallen, nachgestellt (Etappe bis 19 Uhr Ortszeit, Nachtreihe ab 19 Uhr): Stunde 19 verschmilzt Etappenpunkt (gesund, echter Wert) und Nachtpunkt (Luecke), `thunder_gap` kommt vom Traeger der Stunde. Ergebnis: Tageswert `kein Gewitter` (kein `?`), Satz einmal, Nachttabelle `?`. Mit Fund in der Etappe bleibt der Fund ohne `?`. Fuer diese Stunde liegt ein echter Etappenwert vor, also keine falsche Entwarnung. Aber: M1 (Luecke beim Verschmelzen verworfen) und M2 (Luecke ODER ueber alle Punkte der Stunde, dann `?` am Tageswert) lassen JEDEN Test gruen. Das Verhalten ist erreichbar (Fenster endet an der Ankunftsstunde) und nirgends festgehalten.
**Implementierer:** (nicht erreichbar; Findings an Orchestrator)

### Runde 5 (vierter Durchgang, Abschluss, nur F006)
**Adversary:** 1. App-Code: `src` und `api` gegen die vollstaendige Sicherung des dritten Durchgangs (Scratchpad `r5/bak`) per `diff -rq` verglichen: KEIN Unterschied (282 Python-Dateien). Geaendert seit Runde 4 sind nur `tests/unit/test_gewitter_ausfall_sichtbar_3903.py` (drei neue Tests) und `tests/helpers/gewitterquellen.py` (`trip_reihe` oeffentlich mit `bis`, `trip_etappe`/`trip_formate` mit `ankunft_utc`; Standardwerte unveraendert, 16 Uhr UTC).
2. Neue Tests gelesen: `test_ankunft_am_fensterende_nur_nacht_ausgefallen` (4 Ausgaben x ruhig/Fund bei Ankunft) vergleicht den Tageswert mit dem Bestand ohne Ausfall (`stellen["wert"] == bestand["wert"]`, kein `?`), Satzliste `== [satz]`, Nachtstunden alle `?`, Tagesstunden keines (Anzahlen der Tabellen geprueft, kein leerer Treffer); `test_ankunft_am_fensterende_nur_etappe_ausgefallen` Gegenfall (`Gewitter ?`, ein Satz, Nacht ohne `?`); `test_verschmolzene_ankunftsstunde_traegt_das_merkmal_der_etappe` prueft am Punkt selbst (`build_day_window_points`, genau ein Punkt der Stunde 19, `thunder_gap is etappe.punkte`). Die Berichtstests allein fangen M1 nicht (uebrige Etappenstunden tragen die Luecke, der Docstring sagt das), dafuer der Punkt-Test: ehrlich geschnitten, keine Zufallstreffer. Hinweis: der Punkt-Test haengt wie der Berichtstest an der Reihenfolge Etappe vor Nacht bei Gleichstand (`max` waehlt den ersten); #3909 darf das neu festlegen, der Docstring nennt es.
3. Mutationen (`adversary-mutations-6.txt`, 15 Stueck, alle GEFANGEN): M1 (Luecke verworfen) rot durch `test_verschmolzene_ankunftsstunde...` (1 Test), M2 (Luecke ODER ueber alle Punkte) rot durch Nacht-Test und Punkt-Test (9 Tests). Dazu S9, P14, T6, R10, P13, B2, P1, R7, A1, R13, R16, N10, S10: alle rot, also hat die Helferaenderung nichts entschaerft. Pruefsummen src/api/Helfer/Test vor = nach (284 Dateien).
4. Einordnung nachgestellt (Probe `r6/probe_regen.py`, Regen an der Ankunftsstunde): Nacht ausgefallen und Nachtpunkt mit mehr Regen als die Etappe (5,0 vs 0,0 mm) traegt die Stunde: Punkt `thunder_gap=True`, Tageswert in allen vier Ausgaben `Gewitter ?`, Satz je Ausgabe einmal. Die Etappe hatte fuer diese Stunde einen echten Wert, das `?` ist ein ueberfluessiger, aber kein falscher Entwarnungs-Zustand. Mit Fund (MED bei Ankunft) traegt der Etappenpunkt die Stunde (hoehere Stufe): Fund ohne `?`. Umgekehrt (Etappe ausgefallen, gesunde Nacht mit mehr Regen): Punkt `gap=False`, aber die uebrigen Etappenstunden tragen die Luecke, Tageswert `?`, ein Satz. In keinem Fall entsteht `kein Gewitter` ohne Grundlage.
5. Zielsuite (9 Dateien, benannt): 465 Ergebnispunkte, 0 rot (`green-final6.txt`); die drei neuen Tests = 14 Faelle gruen.
**Implementierer:** (nicht erreichbar)

## Runde 6 — Nachprüfung nach Umbau
Gegenstand: Umbau nach Runde 5 (Feld `luecken_feld`, `hat_luecke`, Tabelle `LUECKEN_FELD`, `thunder_gap` am Modell, Verdichtung direkt in `aggregate_stage`). Gesamtdiff vor und nach den Mutationen identisch (`git diff | md5sum` 2eaf41c5..., 35 Dateien, 710+/113-). Zielsuite (6 Dateien, benannt, `-n 4`): 0 rot (`adversary-green-7.txt`, rc=0, 319 PASSED).

### Geprüfte Stellen
Code reference: src/app/metric_catalog.py:533 (`luecken_feld="thunder_gap"` nur an Gewitter), :1078 (Tabelle über id, col_key, dp_field).
Code reference: src/output/metric_format.py:462 (`hat_luecke` liest das Feld per Tabelle, unbekannte Größe False).
Code reference: src/output/renderers/email/helpers.py:768 (Zeilenmerkmal `_thunder_gap`, `?` auch ohne grünen Punkt), narrow.py:766/829 (ohne Stundenwerte `?`, Tagesstufe 0 mit Lücke `?`), comparison.py:961, compare_html.py:1308, compare_outlook_metric_ids.py:515.
Code reference: src/services/weather_metrics.py:441 (Basisstufe: any über Punkte, sonst None, kein Flag ohne Ausfall), :1395 (`aggregate_stage` verdichtet direkt, nicht über aggregation_config, daher Vortag-Snapshot unberührt).
Code reference: src/app/models.py:494 (Optional, Standard None), src/services/weather_snapshot.py:66 (ausgenommen, auch als Tagesmerkmal), api/routers/forecast.py:77 (aus Antwort entfernt).

### Mutationstabelle (Datei adversary-mutations-7.txt)
| Nr | Mutation | Test rot? | Datei |
|---|---|---|---|
| M1 | `hat_luecke` immer False | ja (24) | src/output/metric_format.py |
| M2 | `hat_luecke` immer True | ja (16) | src/output/metric_format.py |
| M3 | Gewitter ohne `luecken_feld` | ja (79) | src/app/metric_catalog.py |
| M4 | Basisstufe setzt nie `thunder_gap` | ja (45) | src/services/weather_metrics.py |
| M5 | `aggregate_stage` verwirft Flag | ja (2) | src/services/weather_metrics.py |
| M6 | `aggregate_stage` setzt Flag immer True (Flag ohne Ausfall) | ja (1) | src/services/weather_metrics.py |
| M7 | Basisstufe `all` statt `any` | ja (1) | src/services/weather_metrics.py |
| M8 | Snapshot persistiert `thunder_gap` | ja (3) | src/services/weather_snapshot.py |
| M9 | API-Antwort behält `thunder_gap` | ja (1) | api/routers/forecast.py |
| M10 | Kurzübersicht ohne Stundenwerte: kein `?` | ja (7) | src/output/renderers/narrow.py |
| M11 | Rückgabe ohne `?` (alle Teile) | ja (7) | src/output/renderers/narrow.py |
| M12 | Trip-Tabellenzelle ignoriert Lücke | ja (45) | src/output/renderers/email/helpers.py |
| M13 | Orte-HTML-Stunden ignorieren Lücke | ja (24) | src/output/renderers/email/compare_html.py |
| M14 | Ausblick-Gewitterspalte nie erkannt | ja (15) | src/output/renderers/compare_outlook_metric_ids.py |
| M15 | Spaltensichtbarkeit ohne Lücke | ja (3) | src/output/renderers/comparison.py |
| M16 | Tageswert Stufe 0 ohne Tageslücke | ja (5) | src/output/renderers/narrow.py |
| M17 | `LUECKEN_FELD` nur über id (nicht col_key/dp_field) | ja (24) | src/app/metric_catalog.py |

17 Mutationen, 17 gefangen, 0 offen. Alle Originale per `cmp` gegen Sicherung (Scratchpad `bak/`) identisch.

### Befunde
Keine. Totalausfall: Tagesflag gesetzt (M4, M5), ohne Ausfall kein Flag (M6, M7), Vortag-Snapshot gleich (M8), API ohne Feld (M9), Ausgaben mit Wirkung an den Nutzerstellen (M10 bis M16).
**Implementierer:** (nicht erreichbar)

## Verdict
VERDICT: VERIFIED. Runde 6: Umbau bricht kein Verhalten, 17 von 17 Mutationen gefangen, Zielsuite grün, Originale wiederhergestellt. F001-F006 geschlossen.

## Geprüfte Dateien

- sha256:c32e1b8e549c4aa7e65884a6fe0c57b8beb17dc437dd1d7f4267b3ecff17a3d4  api/routers/forecast.py
- sha256:9cc6a3c9c5b49f382bf1395530be18fe8a0b75b510b0a050ca49c20ff8d5f95a  src/app/models.py
- sha256:654a46b6260f450b2b3cb8c267495949bcbda138bdcb647f4d260d023d5728f2  src/app/thunder_scale.py
- sha256:f2d8593c22fa05ad40450b1ada7625b585e28acd2a941c67bee9f20e19988797  src/output/metric_format.py
- sha256:56cf7f8567c5f79892f444c75b9932ca36b7d2fbf6386b6feb9c3ba146de695d  src/output/renderers/compare_outlook_metric_ids.py
- sha256:06836452c331be04ce6de23f736b6e4d5ce5a1a4ce77528cf2e2b595f5b5c6f3  src/output/renderers/comparison.py
- sha256:fc736d76adc3554a52165e296d7319a8967cd254f957baaa4ced226f08eb28f6  src/output/renderers/day_window.py
- sha256:688af3fd496fa1621a83daedcf16f3ba6c0d21dadcd28152d0e2adc853bb7b6b  src/output/renderers/email/compact.py
- sha256:2335a59ca028ab53293825ec8701f75c9c87ac6d5daacdc75d805ce40e6282a6  src/output/renderers/email/compact_compare.py
- sha256:e7bf94d95a849cd1b93cfe2d004f9b16b8c4a94f01daad315428f84dbeb62d7a  src/output/renderers/email/compare_html.py
- sha256:485f25f38700fc817460a15dc55ee931d201dc942e7ae813f781464c5317efe9  src/output/renderers/email/helpers.py
- sha256:f3c6cba3a2b5060cc2a3d1f7fe960b1087099e62405920fb792dff2a40e02ec7  src/output/renderers/email/html.py
- sha256:a0c11dc7a5a1e4fd17764af68465dc83fb5240cccc4a25c0f2fadd95a4896363  src/output/renderers/email/outlook.py
- sha256:0dcb4b0dba496d8ee183dcc1a784610d139858af103af8f4d50876a1526e7ba1  src/output/renderers/email/plain.py
- sha256:88f6e24265a8149da155b760dad4c06605637f3de41e34a3a96d3ad711f0966d  src/output/renderers/email/thunder_branch.py
- sha256:60ca8af653a2188623bf5fe272bad86052e4326f9da869e03138778cf412c505  src/output/renderers/fallback_notice.py
- sha256:5d0de949aaf3d1fed0f9b14095dc82bb272577d5ff14b107610b29e0660e7518  src/output/renderers/narrow.py
- sha256:6ef3cdab1392a1546aeba16af137a2cdea609b12cec34d8c8663e6f1185df628  src/output/renderers/trip_report.py
- sha256:531406c29113c8cbbe3bc8a48d43700588d0fbd3d44a18e6d967d99c1a12a03d  src/output/tokens/builder.py
- sha256:71a319878c94e6b2d66d29ca938ddcd0d24f0c25e6346ab9aec7f4fcdb84b4ae  src/providers/meteofrance.py
- sha256:1776754e5df88f90a41cd4fadcc2a149524d18edccb9085faa1bed16c7d986aa  src/providers/thunder_enrichment.py
- sha256:2d63ef026569e129fe633921cec9b4413506e40da232c7f6a5ef08d72d98b470  src/services/placements_beispiel.py
- sha256:da4ca65d1df0942bc9855ef00ec5dd7be6f74e96ee4d4acbe92ebd0e2b8d073b  src/services/weather_metrics.py
- sha256:f7865fd7edf547d786249b86e98594fe7e89c28951edfe0757d8b527ea3a1c78  src/services/weather_snapshot.py

## Prüfbasis

- base: 6dc283c1bd249bbd58489c5877692fb9d0648907
- blob:dc4d0f8fd5df77cf95d63cb240bab37a9c6ec485  api/routers/forecast.py
- blob:3b98173bfa6e47dbf1932a3faaa7efe0ddf34c1e  src/app/models.py
- blob:e2d1d38a0d13ba5d51b35843a24ca5eb60fd3002  src/app/thunder_scale.py
- blob:c5081cf70498ed681c3622a62ce7c73b8f20e750  src/output/metric_format.py
- blob:fb2e1a415d2020823688edf5dcc145e2a92565c3  src/output/renderers/compare_outlook_metric_ids.py
- blob:6e9eb73503a94e53d672e521c2dcb35dab7e9b1f  src/output/renderers/comparison.py
- blob:83dcfd596749a15b3ec2f6bc9da4a9ca10d46ebe  src/output/renderers/day_window.py
- blob:bd661d140358d6ffa67c7b33fa15b4eae0a3bb37  src/output/renderers/email/compact.py
- blob:1f473901b346a9c40a474c0e0d49b2f948278c40  src/output/renderers/email/compact_compare.py
- blob:f2c8e0e95d8faaf7a9216da56f377f711ffd92f0  src/output/renderers/email/compare_html.py
- blob:08a99d12be2f9aa80118529aec3a8d0fb2e976e4  src/output/renderers/email/helpers.py
- blob:fd46615b13a7197d3160d29a7257fa68aa370f72  src/output/renderers/email/html.py
- blob:69216121b041036fc137b0db05351b900fd3d26b  src/output/renderers/email/outlook.py
- blob:8ab0e1fff9c55bfd02b54b813b1317b9f8c13490  src/output/renderers/email/plain.py
- blob:ee06d96031592f83c8eacd3e0cad6b6a6ee0daa9  src/output/renderers/email/thunder_branch.py
- blob:684348183292afcbaaf8b5bdc03b5cf2b1c5dfc4  src/output/renderers/fallback_notice.py
- blob:c534ee438ef1557f8fc22bfae7c09c0d47b619be  src/output/renderers/narrow.py
- blob:0e2a23480b4654b5686d1b000e09064d8d5c0420  src/output/renderers/trip_report.py
- blob:3e0c1520de7cf1db6d63e5a7378b3baa740512e7  src/output/tokens/builder.py
- blob:fbc0d148c4e799cb87a15e5ec1fc744c93c9e635  src/providers/meteofrance.py
- blob:33b8ad7a78f7bd194b2974ea19c5b0aabf637708  src/providers/thunder_enrichment.py
- blob:da752e2b92298c18472e4cf4ee0c5812bc6fbe31  src/services/placements_beispiel.py
- blob:c343422e7a98eff1e9a6b9f71bedc748c6928159  src/services/weather_metrics.py
- blob:529d827968421b057b60a8b551f98fde9b6cd949  src/services/weather_snapshot.py
- fp:a0174163b1a06fa7cc841b895502b36c720c96ea914496c275d1a0735b585add  api/routers/forecast.py
- fp:5316f51c6aa4b4252be07b51902134339644f9309b2eba25bd523abbaf35289a  src/app/models.py
- fp:8cca238517fbed467c7866ab50644851289d18ed4bc767cd3e95e421091f8c1f  src/app/thunder_scale.py
- fp:0757b24a56b28c61bddcc7ab72f1f94a52903157549cd2d1a01f13560b246ae5  src/output/metric_format.py
- fp:c10463c4861f68786bf9710fc0eb096878d10a4a95a06a60b190585a7c9011a0  src/output/renderers/compare_outlook_metric_ids.py
- fp:fe29901d3d49e737aee627eafc167651a7fe3024e304c3b80b225b40a7bd9c8c  src/output/renderers/comparison.py
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  src/output/renderers/day_window.py
- fp:71ad0f3ca4145283f6d07aed8b8980c236ab3ea218f5f72ebc57f3c1908c7c19  src/output/renderers/email/compact.py
- fp:4bb54b389e6ff3bb25d8379f91d6e64031b69a97e4bb2bdaac6754b5fae4c2c5  src/output/renderers/email/compact_compare.py
- fp:fd8138e3629354572c097b6ab43918a8a4d0cf1d8af08de3fc092c7aa995ac6e  src/output/renderers/email/compare_html.py
- fp:8b12efbb5da9b41476db4bcde20769607e7d1f2beb0527c67cc1d63225c354af  src/output/renderers/email/helpers.py
- fp:0a809ebb689f039d17a0d80d0a42e1cce00db5f7b6aaf1b162a363163c7ebc2b  src/output/renderers/email/html.py
- fp:3bd976362263ebe07a7ca593cf23e58fe3174b9cf5d6094d7592167276200fe3  src/output/renderers/email/outlook.py
- fp:7af0311cb11823f374c0db690c80c03bc694f0616ec2ce7c52c493f25664e71f  src/output/renderers/email/plain.py
- fp:787796dd04de47d8c74b8e28686ef56346152ff767e0e5d0eae0da9df02b9132  src/output/renderers/email/thunder_branch.py
- fp:a1d9e3530c1ffdf47e9bfcb5a23e1624e53d72067bebbb2b4c4d18f54aa8a485  src/output/renderers/fallback_notice.py
- fp:8a6bbba6684d9e689ab905ae2d900e24679ec33f95f3a9515ce9d2b3eb181b26  src/output/renderers/narrow.py
- fp:eb0cc930dfcb157d1a0230fb4b5855f3ac23ab495507c41a2537638c3e1b9efa  src/output/renderers/trip_report.py
- fp:7345337ab1dd15a9da93bb1454f4df862614fe25e9a7cda6f3a2b53acb6415ec  src/output/tokens/builder.py
- fp:7ea703953d75ec54c80ca02c3a311fc2a4e24dca833e4c56f01afd6fb7a32796  src/providers/meteofrance.py
- fp:bc9a2b1d2b4598a6481422ea0680fb925791c7ae1ca9d1e25e0a44140028f669  src/providers/thunder_enrichment.py
- fp:850d566a392aec9da3d0918f5a5ef00cfb50f3744e8a0683ecac4bfa46756092  src/services/placements_beispiel.py
- fp:793a4943d151015e9377d6f94c3a0778e7067f49a94e2b1931a836b2efe1936f  src/services/weather_metrics.py
- fp:0c50e1d924d53d74d6336af37614cb6b1b021a2e25ea8334fad5e8032320fac0  src/services/weather_snapshot.py

## Geprüfte Dateien

- sha256:c32e1b8e549c4aa7e65884a6fe0c57b8beb17dc437dd1d7f4267b3ecff17a3d4  api/routers/forecast.py
- sha256:9cc6a3c9c5b49f382bf1395530be18fe8a0b75b510b0a050ca49c20ff8d5f95a  src/app/models.py
- sha256:654a46b6260f450b2b3cb8c267495949bcbda138bdcb647f4d260d023d5728f2  src/app/thunder_scale.py
- sha256:f2d8593c22fa05ad40450b1ada7625b585e28acd2a941c67bee9f20e19988797  src/output/metric_format.py
- sha256:56cf7f8567c5f79892f444c75b9932ca36b7d2fbf6386b6feb9c3ba146de695d  src/output/renderers/compare_outlook_metric_ids.py
- sha256:06836452c331be04ce6de23f736b6e4d5ce5a1a4ce77528cf2e2b595f5b5c6f3  src/output/renderers/comparison.py
- sha256:fc736d76adc3554a52165e296d7319a8967cd254f957baaa4ced226f08eb28f6  src/output/renderers/day_window.py
- sha256:688af3fd496fa1621a83daedcf16f3ba6c0d21dadcd28152d0e2adc853bb7b6b  src/output/renderers/email/compact.py
- sha256:2335a59ca028ab53293825ec8701f75c9c87ac6d5daacdc75d805ce40e6282a6  src/output/renderers/email/compact_compare.py
- sha256:e7bf94d95a849cd1b93cfe2d004f9b16b8c4a94f01daad315428f84dbeb62d7a  src/output/renderers/email/compare_html.py
- sha256:485f25f38700fc817460a15dc55ee931d201dc942e7ae813f781464c5317efe9  src/output/renderers/email/helpers.py
- sha256:f3c6cba3a2b5060cc2a3d1f7fe960b1087099e62405920fb792dff2a40e02ec7  src/output/renderers/email/html.py
- sha256:a0c11dc7a5a1e4fd17764af68465dc83fb5240cccc4a25c0f2fadd95a4896363  src/output/renderers/email/outlook.py
- sha256:0dcb4b0dba496d8ee183dcc1a784610d139858af103af8f4d50876a1526e7ba1  src/output/renderers/email/plain.py
- sha256:88f6e24265a8149da155b760dad4c06605637f3de41e34a3a96d3ad711f0966d  src/output/renderers/email/thunder_branch.py
- sha256:60ca8af653a2188623bf5fe272bad86052e4326f9da869e03138778cf412c505  src/output/renderers/fallback_notice.py
- sha256:5d0de949aaf3d1fed0f9b14095dc82bb272577d5ff14b107610b29e0660e7518  src/output/renderers/narrow.py
- sha256:6ef3cdab1392a1546aeba16af137a2cdea609b12cec34d8c8663e6f1185df628  src/output/renderers/trip_report.py
- sha256:531406c29113c8cbbe3bc8a48d43700588d0fbd3d44a18e6d967d99c1a12a03d  src/output/tokens/builder.py
- sha256:71a319878c94e6b2d66d29ca938ddcd0d24f0c25e6346ab9aec7f4fcdb84b4ae  src/providers/meteofrance.py
- sha256:1776754e5df88f90a41cd4fadcc2a149524d18edccb9085faa1bed16c7d986aa  src/providers/thunder_enrichment.py
- sha256:2d63ef026569e129fe633921cec9b4413506e40da232c7f6a5ef08d72d98b470  src/services/placements_beispiel.py
- sha256:da4ca65d1df0942bc9855ef00ec5dd7be6f74e96ee4d4acbe92ebd0e2b8d073b  src/services/weather_metrics.py
- sha256:f7865fd7edf547d786249b86e98594fe7e89c28951edfe0757d8b527ea3a1c78  src/services/weather_snapshot.py

## Prüfbasis

- base: 6dc283c1bd249bbd58489c5877692fb9d0648907
- blob:dc4d0f8fd5df77cf95d63cb240bab37a9c6ec485  api/routers/forecast.py
- blob:3b98173bfa6e47dbf1932a3faaa7efe0ddf34c1e  src/app/models.py
- blob:e2d1d38a0d13ba5d51b35843a24ca5eb60fd3002  src/app/thunder_scale.py
- blob:c5081cf70498ed681c3622a62ce7c73b8f20e750  src/output/metric_format.py
- blob:fb2e1a415d2020823688edf5dcc145e2a92565c3  src/output/renderers/compare_outlook_metric_ids.py
- blob:6e9eb73503a94e53d672e521c2dcb35dab7e9b1f  src/output/renderers/comparison.py
- blob:83dcfd596749a15b3ec2f6bc9da4a9ca10d46ebe  src/output/renderers/day_window.py
- blob:bd661d140358d6ffa67c7b33fa15b4eae0a3bb37  src/output/renderers/email/compact.py
- blob:1f473901b346a9c40a474c0e0d49b2f948278c40  src/output/renderers/email/compact_compare.py
- blob:f2c8e0e95d8faaf7a9216da56f377f711ffd92f0  src/output/renderers/email/compare_html.py
- blob:08a99d12be2f9aa80118529aec3a8d0fb2e976e4  src/output/renderers/email/helpers.py
- blob:fd46615b13a7197d3160d29a7257fa68aa370f72  src/output/renderers/email/html.py
- blob:69216121b041036fc137b0db05351b900fd3d26b  src/output/renderers/email/outlook.py
- blob:8ab0e1fff9c55bfd02b54b813b1317b9f8c13490  src/output/renderers/email/plain.py
- blob:ee06d96031592f83c8eacd3e0cad6b6a6ee0daa9  src/output/renderers/email/thunder_branch.py
- blob:684348183292afcbaaf8b5bdc03b5cf2b1c5dfc4  src/output/renderers/fallback_notice.py
- blob:c534ee438ef1557f8fc22bfae7c09c0d47b619be  src/output/renderers/narrow.py
- blob:0e2a23480b4654b5686d1b000e09064d8d5c0420  src/output/renderers/trip_report.py
- blob:3e0c1520de7cf1db6d63e5a7378b3baa740512e7  src/output/tokens/builder.py
- blob:fbc0d148c4e799cb87a15e5ec1fc744c93c9e635  src/providers/meteofrance.py
- blob:33b8ad7a78f7bd194b2974ea19c5b0aabf637708  src/providers/thunder_enrichment.py
- blob:da752e2b92298c18472e4cf4ee0c5812bc6fbe31  src/services/placements_beispiel.py
- blob:c343422e7a98eff1e9a6b9f71bedc748c6928159  src/services/weather_metrics.py
- blob:529d827968421b057b60a8b551f98fde9b6cd949  src/services/weather_snapshot.py
- fp:a0174163b1a06fa7cc841b895502b36c720c96ea914496c275d1a0735b585add  api/routers/forecast.py
- fp:5316f51c6aa4b4252be07b51902134339644f9309b2eba25bd523abbaf35289a  src/app/models.py
- fp:8cca238517fbed467c7866ab50644851289d18ed4bc767cd3e95e421091f8c1f  src/app/thunder_scale.py
- fp:0757b24a56b28c61bddcc7ab72f1f94a52903157549cd2d1a01f13560b246ae5  src/output/metric_format.py
- fp:c10463c4861f68786bf9710fc0eb096878d10a4a95a06a60b190585a7c9011a0  src/output/renderers/compare_outlook_metric_ids.py
- fp:fe29901d3d49e737aee627eafc167651a7fe3024e304c3b80b225b40a7bd9c8c  src/output/renderers/comparison.py
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  src/output/renderers/day_window.py
- fp:71ad0f3ca4145283f6d07aed8b8980c236ab3ea218f5f72ebc57f3c1908c7c19  src/output/renderers/email/compact.py
- fp:4bb54b389e6ff3bb25d8379f91d6e64031b69a97e4bb2bdaac6754b5fae4c2c5  src/output/renderers/email/compact_compare.py
- fp:fd8138e3629354572c097b6ab43918a8a4d0cf1d8af08de3fc092c7aa995ac6e  src/output/renderers/email/compare_html.py
- fp:8b12efbb5da9b41476db4bcde20769607e7d1f2beb0527c67cc1d63225c354af  src/output/renderers/email/helpers.py
- fp:0a809ebb689f039d17a0d80d0a42e1cce00db5f7b6aaf1b162a363163c7ebc2b  src/output/renderers/email/html.py
- fp:3bd976362263ebe07a7ca593cf23e58fe3174b9cf5d6094d7592167276200fe3  src/output/renderers/email/outlook.py
- fp:7af0311cb11823f374c0db690c80c03bc694f0616ec2ce7c52c493f25664e71f  src/output/renderers/email/plain.py
- fp:787796dd04de47d8c74b8e28686ef56346152ff767e0e5d0eae0da9df02b9132  src/output/renderers/email/thunder_branch.py
- fp:a1d9e3530c1ffdf47e9bfcb5a23e1624e53d72067bebbb2b4c4d18f54aa8a485  src/output/renderers/fallback_notice.py
- fp:8a6bbba6684d9e689ab905ae2d900e24679ec33f95f3a9515ce9d2b3eb181b26  src/output/renderers/narrow.py
- fp:eb0cc930dfcb157d1a0230fb4b5855f3ac23ab495507c41a2537638c3e1b9efa  src/output/renderers/trip_report.py
- fp:7345337ab1dd15a9da93bb1454f4df862614fe25e9a7cda6f3a2b53acb6415ec  src/output/tokens/builder.py
- fp:7ea703953d75ec54c80ca02c3a311fc2a4e24dca833e4c56f01afd6fb7a32796  src/providers/meteofrance.py
- fp:bc9a2b1d2b4598a6481422ea0680fb925791c7ae1ca9d1e25e0a44140028f669  src/providers/thunder_enrichment.py
- fp:850d566a392aec9da3d0918f5a5ef00cfb50f3744e8a0683ecac4bfa46756092  src/services/placements_beispiel.py
- fp:793a4943d151015e9377d6f94c3a0778e7067f49a94e2b1931a836b2efe1936f  src/services/weather_metrics.py
- fp:0c50e1d924d53d74d6336af37614cb6b1b021a2e25ea8334fad5e8032320fac0  src/services/weather_snapshot.py

## Geprüfte Dateien

- sha256:c32e1b8e549c4aa7e65884a6fe0c57b8beb17dc437dd1d7f4267b3ecff17a3d4  api/routers/forecast.py
- sha256:5e3e3a6d43f64840b729cac307ae5bea64c1e6de0646958a3339d551c2eeb924  src/app/metric_catalog.py
- sha256:9cc6a3c9c5b49f382bf1395530be18fe8a0b75b510b0a050ca49c20ff8d5f95a  src/app/models.py
- sha256:654a46b6260f450b2b3cb8c267495949bcbda138bdcb647f4d260d023d5728f2  src/app/thunder_scale.py
- sha256:f2d8593c22fa05ad40450b1ada7625b585e28acd2a941c67bee9f20e19988797  src/output/metric_format.py
- sha256:56cf7f8567c5f79892f444c75b9932ca36b7d2fbf6386b6feb9c3ba146de695d  src/output/renderers/compare_outlook_metric_ids.py
- sha256:06836452c331be04ce6de23f736b6e4d5ce5a1a4ce77528cf2e2b595f5b5c6f3  src/output/renderers/comparison.py
- sha256:fc736d76adc3554a52165e296d7319a8967cd254f957baaa4ced226f08eb28f6  src/output/renderers/day_window.py
- sha256:688af3fd496fa1621a83daedcf16f3ba6c0d21dadcd28152d0e2adc853bb7b6b  src/output/renderers/email/compact.py
- sha256:2335a59ca028ab53293825ec8701f75c9c87ac6d5daacdc75d805ce40e6282a6  src/output/renderers/email/compact_compare.py
- sha256:e7bf94d95a849cd1b93cfe2d004f9b16b8c4a94f01daad315428f84dbeb62d7a  src/output/renderers/email/compare_html.py
- sha256:485f25f38700fc817460a15dc55ee931d201dc942e7ae813f781464c5317efe9  src/output/renderers/email/helpers.py
- sha256:f3c6cba3a2b5060cc2a3d1f7fe960b1087099e62405920fb792dff2a40e02ec7  src/output/renderers/email/html.py
- sha256:a0c11dc7a5a1e4fd17764af68465dc83fb5240cccc4a25c0f2fadd95a4896363  src/output/renderers/email/outlook.py
- sha256:0dcb4b0dba496d8ee183dcc1a784610d139858af103af8f4d50876a1526e7ba1  src/output/renderers/email/plain.py
- sha256:88f6e24265a8149da155b760dad4c06605637f3de41e34a3a96d3ad711f0966d  src/output/renderers/email/thunder_branch.py
- sha256:60ca8af653a2188623bf5fe272bad86052e4326f9da869e03138778cf412c505  src/output/renderers/fallback_notice.py
- sha256:5d0de949aaf3d1fed0f9b14095dc82bb272577d5ff14b107610b29e0660e7518  src/output/renderers/narrow.py
- sha256:6ef3cdab1392a1546aeba16af137a2cdea609b12cec34d8c8663e6f1185df628  src/output/renderers/trip_report.py
- sha256:531406c29113c8cbbe3bc8a48d43700588d0fbd3d44a18e6d967d99c1a12a03d  src/output/tokens/builder.py
- sha256:71a319878c94e6b2d66d29ca938ddcd0d24f0c25e6346ab9aec7f4fcdb84b4ae  src/providers/meteofrance.py
- sha256:1776754e5df88f90a41cd4fadcc2a149524d18edccb9085faa1bed16c7d986aa  src/providers/thunder_enrichment.py
- sha256:2d63ef026569e129fe633921cec9b4413506e40da232c7f6a5ef08d72d98b470  src/services/placements_beispiel.py
- sha256:da4ca65d1df0942bc9855ef00ec5dd7be6f74e96ee4d4acbe92ebd0e2b8d073b  src/services/weather_metrics.py
- sha256:f7865fd7edf547d786249b86e98594fe7e89c28951edfe0757d8b527ea3a1c78  src/services/weather_snapshot.py

## Prüfbasis

- base: 6dc283c1bd249bbd58489c5877692fb9d0648907
- blob:dc4d0f8fd5df77cf95d63cb240bab37a9c6ec485  api/routers/forecast.py
- blob:d800f354928d40cc83687755b3e2e00552017076  src/app/metric_catalog.py
- blob:3b98173bfa6e47dbf1932a3faaa7efe0ddf34c1e  src/app/models.py
- blob:e2d1d38a0d13ba5d51b35843a24ca5eb60fd3002  src/app/thunder_scale.py
- blob:c5081cf70498ed681c3622a62ce7c73b8f20e750  src/output/metric_format.py
- blob:fb2e1a415d2020823688edf5dcc145e2a92565c3  src/output/renderers/compare_outlook_metric_ids.py
- blob:6e9eb73503a94e53d672e521c2dcb35dab7e9b1f  src/output/renderers/comparison.py
- blob:83dcfd596749a15b3ec2f6bc9da4a9ca10d46ebe  src/output/renderers/day_window.py
- blob:bd661d140358d6ffa67c7b33fa15b4eae0a3bb37  src/output/renderers/email/compact.py
- blob:1f473901b346a9c40a474c0e0d49b2f948278c40  src/output/renderers/email/compact_compare.py
- blob:f2c8e0e95d8faaf7a9216da56f377f711ffd92f0  src/output/renderers/email/compare_html.py
- blob:08a99d12be2f9aa80118529aec3a8d0fb2e976e4  src/output/renderers/email/helpers.py
- blob:fd46615b13a7197d3160d29a7257fa68aa370f72  src/output/renderers/email/html.py
- blob:69216121b041036fc137b0db05351b900fd3d26b  src/output/renderers/email/outlook.py
- blob:8ab0e1fff9c55bfd02b54b813b1317b9f8c13490  src/output/renderers/email/plain.py
- blob:ee06d96031592f83c8eacd3e0cad6b6a6ee0daa9  src/output/renderers/email/thunder_branch.py
- blob:684348183292afcbaaf8b5bdc03b5cf2b1c5dfc4  src/output/renderers/fallback_notice.py
- blob:c534ee438ef1557f8fc22bfae7c09c0d47b619be  src/output/renderers/narrow.py
- blob:0e2a23480b4654b5686d1b000e09064d8d5c0420  src/output/renderers/trip_report.py
- blob:3e0c1520de7cf1db6d63e5a7378b3baa740512e7  src/output/tokens/builder.py
- blob:fbc0d148c4e799cb87a15e5ec1fc744c93c9e635  src/providers/meteofrance.py
- blob:33b8ad7a78f7bd194b2974ea19c5b0aabf637708  src/providers/thunder_enrichment.py
- blob:da752e2b92298c18472e4cf4ee0c5812bc6fbe31  src/services/placements_beispiel.py
- blob:c343422e7a98eff1e9a6b9f71bedc748c6928159  src/services/weather_metrics.py
- blob:529d827968421b057b60a8b551f98fde9b6cd949  src/services/weather_snapshot.py
- fp:a0174163b1a06fa7cc841b895502b36c720c96ea914496c275d1a0735b585add  api/routers/forecast.py
- fp:0a6e0005b269c0cfd2f0878af1f1e51ddc5c2752a75990497bd017898f3f8a63  src/app/metric_catalog.py
- fp:5316f51c6aa4b4252be07b51902134339644f9309b2eba25bd523abbaf35289a  src/app/models.py
- fp:8cca238517fbed467c7866ab50644851289d18ed4bc767cd3e95e421091f8c1f  src/app/thunder_scale.py
- fp:0757b24a56b28c61bddcc7ab72f1f94a52903157549cd2d1a01f13560b246ae5  src/output/metric_format.py
- fp:c10463c4861f68786bf9710fc0eb096878d10a4a95a06a60b190585a7c9011a0  src/output/renderers/compare_outlook_metric_ids.py
- fp:fe29901d3d49e737aee627eafc167651a7fe3024e304c3b80b225b40a7bd9c8c  src/output/renderers/comparison.py
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  src/output/renderers/day_window.py
- fp:71ad0f3ca4145283f6d07aed8b8980c236ab3ea218f5f72ebc57f3c1908c7c19  src/output/renderers/email/compact.py
- fp:4bb54b389e6ff3bb25d8379f91d6e64031b69a97e4bb2bdaac6754b5fae4c2c5  src/output/renderers/email/compact_compare.py
- fp:fd8138e3629354572c097b6ab43918a8a4d0cf1d8af08de3fc092c7aa995ac6e  src/output/renderers/email/compare_html.py
- fp:8b12efbb5da9b41476db4bcde20769607e7d1f2beb0527c67cc1d63225c354af  src/output/renderers/email/helpers.py
- fp:0a809ebb689f039d17a0d80d0a42e1cce00db5f7b6aaf1b162a363163c7ebc2b  src/output/renderers/email/html.py
- fp:3bd976362263ebe07a7ca593cf23e58fe3174b9cf5d6094d7592167276200fe3  src/output/renderers/email/outlook.py
- fp:7af0311cb11823f374c0db690c80c03bc694f0616ec2ce7c52c493f25664e71f  src/output/renderers/email/plain.py
- fp:787796dd04de47d8c74b8e28686ef56346152ff767e0e5d0eae0da9df02b9132  src/output/renderers/email/thunder_branch.py
- fp:a1d9e3530c1ffdf47e9bfcb5a23e1624e53d72067bebbb2b4c4d18f54aa8a485  src/output/renderers/fallback_notice.py
- fp:8a6bbba6684d9e689ab905ae2d900e24679ec33f95f3a9515ce9d2b3eb181b26  src/output/renderers/narrow.py
- fp:eb0cc930dfcb157d1a0230fb4b5855f3ac23ab495507c41a2537638c3e1b9efa  src/output/renderers/trip_report.py
- fp:7345337ab1dd15a9da93bb1454f4df862614fe25e9a7cda6f3a2b53acb6415ec  src/output/tokens/builder.py
- fp:7ea703953d75ec54c80ca02c3a311fc2a4e24dca833e4c56f01afd6fb7a32796  src/providers/meteofrance.py
- fp:bc9a2b1d2b4598a6481422ea0680fb925791c7ae1ca9d1e25e0a44140028f669  src/providers/thunder_enrichment.py
- fp:850d566a392aec9da3d0918f5a5ef00cfb50f3744e8a0683ecac4bfa46756092  src/services/placements_beispiel.py
- fp:793a4943d151015e9377d6f94c3a0778e7067f49a94e2b1931a836b2efe1936f  src/services/weather_metrics.py
- fp:0c50e1d924d53d74d6336af37614cb6b1b021a2e25ea8334fad5e8032320fac0  src/services/weather_snapshot.py
