---
entity_id: feat_3909_gewitter_teilausfall_kennzeichnen
type: module
created: 2026-12-18
updated: 2026-12-18
status: draft
workflow: gewitter-luecken-kennzeichnen-3909
extends: feat_3903_gewitter_ausfall_sichtbar
supersedes: []
version: "1.0"
tags: [gewitter, teilausfall, luecke, mail, telegram, orte, trip, adr-0095, adr-0140, adr-0141]
---

# Lückenhafte Gewitterdaten (Teilausfall der Quelle) im Bericht kennzeichnen (#3909)

## Approval

- [ ] Approved

## Purpose

Fehlt der Gewitterwert nur für einzelne Stunden (Abruf einer Stunde gescheitert, Zeitbudget vorzeitig leer), steht heute `–` ohne Hinweis, und das Journal bucht „ok“. Diese Spec setzt das in #3903 vorbereitete Merkmal `thunder_gap` je Stunde, damit `?` genau an den betroffenen Stunden und Tagen steht, und ergänzt den Satz unter den Werten um die betroffenen Zeitfenster. PO-Entscheidung 2026-12-17 (Issue-Kommentar #3909), Umfang 2026-12-18: alle drei Quellen (ICON-D2, ICON-EU, Météo-France) in einem Zug, das Dateilimit wird bewusst überschritten.

Teil 2 von 3 des Schnitts: #3903 = Totalausfall (erledigt), #3909 = Teilausfall einzelner Stunden (diese Spec), #3908 = Reichweite des Modells (nicht Teil).

## Source

- **File:** `src/providers/thunder_enrichment.py`, `src/providers/dwd.py`, `src/providers/dwd_eu.py`, `src/providers/meteofrance.py`, `src/providers/base.py`, `src/providers/enrichment_health.py`, `src/output/renderers/fallback_notice.py`, `src/output/renderers/day_window.py`, `src/services/trip_report_scheduler.py`
- **Identifier:** neu `ThunderSignale` (dict-Unterklasse mit Attribut `luecken`), `_fetch_primaerquelle`, `_wende_eintraege_an`, `gewitter_luecken_satz`, `trip_gewitter_satz`, `ort_gewitter_satz`, `_merge_hour`, `_gewitter_ausgefallen`

> **Schicht-Hinweis:** Python-Core (`src/providers/`, `src/output/`, `src/services/`). Kein Frontend, keine Go-API.

> **Querschnitts-Prüfpunkte:**
> - **Trip/Ortsvergleich-Teilung:** Eine Regel für beide: das Merkmal `thunder_gap` und `mit_luecke()` (#3903) sind verdrahtet und ändern sich nicht; die Zeitfenster-Bildung und der Satz liegen einmal in `fallback_notice.py`, Orte setzt nur den Ortsnamen davor. Keine neue Komponente mit Pendant.
> - **Mandantentrennung:** Keine Nutzerdaten werden bewegt oder gespeichert; das Merkmal lebt nur im flüchtigen Bericht (`thunder_gap` steht seit #3903 in `NICHT_PERSISTIERTE_FELDER`). Das Journal ist anbieter-, nicht nutzerbezogen. Zwei-Nutzer-Test entfällt, weil kein datenbewegender Endpoint entsteht und keine `user_id` im Spiel ist.
> - **Kanäle:** E-Mail (HTML, Plain, Kompakt) und Telegram-Langform tragen `?` und Satz. SMS und Premium-SMS tragen nur das `?` (aus #3888/#3903, über `mit_luecke`), nie einen Satz; die Telegram-Kurzform bleibt wie sie ist. ADR-0095 (Kanalparität), ADR-0104 (nur Katalog, Zweisprachigkeit), ADR-0140/0141 (Gitter und Reichweite sind keine Lücke) bleiben gültig. Es entsteht kein neues ADR.

## Estimated Scope

- **LoC:** ca. 200 bis 230 App-Code (zuzüglich Tests)
- **Files:** 9 App-Dateien plus 2 Katalog-Dateien (zusätzlich Tests und Doku). Das Dateilimit (4–5) ist überschritten, PO-Ja liegt vor (2026-12-18, Kein Teilen).
- **Effort:** medium

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `ForecastDataPoint.thunder_gap`, `SegmentWeatherSummary.thunder_gap` | field | Merkmal aus #3903, wird hier je Stunde gesetzt |
| `app.thunder_scale.mit_luecke` | function | geteilte `?`-Regel, unverändert |
| `thunder_enrichment.markiere_ausfall`, `_melde_ausfall` | function | Totalausfall, unverändert; Teilausfall setzt `thunder_gap` je Punkt, nie `meta.thunder_unavailable` |
| `fallback_notice.gewitter_luecken_satz`, `trip_gewitter_satz`, `ort_gewitter_satz`, `_gewitter_luecke` | function | Satzbau aus #3903, hier um Zeitfenster erweitert |
| `i18n.format.fmt_weekday` | function | Wochentagskürzel sprachabhängig |
| `providers.enrichment_health` | module | Journal; neuer Ausgang für Teilausfall |
| `providers.thunder_routing.thunder_vertretung_for` | function | Stunde, die die Vertretung füllt, ist keine Lücke |
| `tests/helpers/gewitterquellen.py` | test helper | `alle_ausgaben`, `trip_ausgaben`, `orte_ergebnis` über die echten Renderer |
| `.claude/hooks/briefing_mail_validator.py`, `email_spec_validator.py` | hook | Live-E2E gegen echte Staging-Mail, Kompakt-Grenze 2048 Byte |
| ADR-0095, ADR-0104, ADR-0140, ADR-0141, `docs/reference/i18n_konventionen.md` | ADR/Doku | Kanalparität, Katalogpflicht, Gitter/Reichweite keine Lücke |
| #3908 (Reichweite, Rückfall auf älteren Lauf), #3910 (Risiko-Punkt) | Issues | nur Abgrenzung, nicht Teil |

## Scope

### Affected Files

| File | Change | Beschreibung |
|------|--------|--------------|
| `src/providers/base.py` | MODIFY | neuer kleiner Rückgabetyp `ThunderSignale(dict)` mit Attribut `luecken: frozenset[int]` (Fehl-Offsets); Vertrag in Docstring von `fetch_thunder_signals` |
| `src/providers/dwd.py` | MODIFY | ICON-D2: Offsets mit Abruffehler oder `_BUDGET_ENDE` (Zeile ~798–836) in `luecken`; Maske/NaN und Reichweite nie |
| `src/providers/dwd_eu.py` | MODIFY | ICON-EU: dieselbe Regel für Abruffehler und Budget (Zeile ~232–276, 373–401, 446) |
| `src/providers/meteofrance.py` | MODIFY | Météo-France: Abruffehler und Budget-Ende der Blitzdichte (Zeile ~753/819, 855, 970/992) in `luecken` |
| `src/providers/thunder_enrichment.py` | MODIFY | `_wende_eintraege_an` markiert `thunder_gap` je Stunde (Leitsignal fehlt, nicht von der Vertretung gefüllt, nicht Reichweite/Gitter); `_fetch_primaerquelle` bucht Teilausfall eigen |
| `src/providers/enrichment_health.py` | MODIFY | neuer Ausgang `OUTCOME_PARTIAL = "partial"` |
| `src/output/renderers/fallback_notice.py` | MODIFY | Zeitfenster-Bildung, `gewitter_luecken_satz` bekommt Fenster und Folgetage aus Punkten |
| `src/output/renderers/day_window.py` | MODIFY | `_merge_hour`: `thunder_gap` der zusammengeführten Stunde (Regel siehe unten) |
| `src/services/trip_report_scheduler.py` | MODIFY | `_gewitter_ausgefallen` (Zeile 421) liefert auch bei Punkt-Lücke `True`, damit die Ausblickszelle der Folge-Etappe `?` trägt und der Wochentag im Satz steht |
| `src/output/renderers/sms_trip.py`, `src/output/renderers/orte_sms.py` | MODIFY | `?` am Gewitterwert auch bei Punkt-Lücke (`thunder_gap`), nicht nur bei `meta.thunder_unavailable` (AC-3; Nachtrag Phase 5) |
| `internal/scheduler/enrichment_health.go` | MODIFY | Ausgang `partial` zählt wie `ok` als Erfolg für `failing_since`, nie in `failed_units` (AC-10 „kein Alarm“; Nachtrag Phase 5) |
| `src/i18n/messages/de/mail.json`, `src/i18n/messages/en/mail.json` | MODIFY | neue Schlüssel für Fenster, „heute“, „und“ |
| `tests/unit/test_gewitter_teilausfall_3909.py` | CREATE | Tests zu AC-1 bis AC-13 |
| `tests/unit/test_gewitter_ausfall_sichtbar_3903.py`, `test_thunder_budget_and_failsoft.py`, `test_thunder_additive_enrichment_health.py`, `tests/tdd/test_thunder_enrichment_health_journal.py` | MODIFY | Teilausfall-Ausgang im Journal, Altaufrufer unverändert |

## Implementation Details

**Rückgabetyp (Variante A).** `ThunderSignale` ist eine `dict`-Unterklasse `{Offset: Wert|None}` mit zusätzlichem Attribut `luecken` (Menge der Offsets, für die der Abruf scheiterte oder das Zeitbudget leer war). Jeder Aufrufer, der nur das dict liest, merkt keinen Unterschied. Nur die Anbieter wissen, warum ein Wert fehlt: in `luecken` gehören ausschließlich Abruffehler und Budget-Ende; Maske/NaN (Ort außerhalb des Gitters, ADR-0140) und Reichweitenende (ADR-0141) bleiben `None` ohne Eintrag in `luecken`. Alternativen verworfen: Lücken aus „`None` zwischen Werten“ ableiten (übersieht Budget-Abbruch am Ende, zeigt Maske mitten im Gitter falsch) und Reichweite als Konstante je Modell (Vorgriff auf #3908).

**Merkmal je Stunde.** Nach dem Füllen der Reihe (`_wende_eintraege_an`) bekommt jede Stunde `thunder_gap=True`, wenn ihr Offset in `luecken` liegt, ihr Leitsignal fehlt (ICON-D2 `lpi_max`, ICON-EU `lpi`, Météo-France Blitzdichte) und keine Vertretung es gefüllt hat. Ein fehlender Hagel- oder Kumulations-Anker ist nie eine Lücke. Wird die Reichweite einer Quelle durch Rückfall auf einen älteren Lauf kürzer (#3908), bleibt die Stunde dahinter keine Lücke. `meta.thunder_unavailable` (Totalausfall) wird bei Teilausfall nicht gesetzt. Fällt der Anbieter ganz aus, gilt weiter der Pfad aus #3903.

**Journal.** Gibt es Lücken, bucht `_hole_mit_journal` den Ausgang `partial` statt `ok`, genau eine Zeile je Störung (je Quelle und Lauf, wie heute `ok`), Detail: Anzahl fehlender Stunden. Es entsteht kein neuer Alarm: der Ausgang ist für die Betriebssicht sichtbar, `partial` löst die bestehenden Alarmregeln nicht aus.

**Zeitfenster und Satz.** `fallback_notice` bildet aus den Punkten mit `thunder_gap` Fenster: aufeinanderfolgende Stunden desselben Tages werden zu `von–bis` zusammengefasst (`12–16 Uhr`, Einzelstunde `14 Uhr`, EN `12–16h`, `14h`). Der Tag der berichteten Etappe bzw. des ersten Orts-Tages heißt „heute“, andere Tage der Reihe tragen Wochentagskürzel (`fmt_weekday`, sprachabhängig), Folgetage nur als Kürzel ohne Stunden. Abschnitte werden mit „und“ (EN „and“) verbunden, Kürzel mit Komma. Beispiel DE: `⚠️ Gewitterdaten lückenhaft: heute 12–16 Uhr und Sa, So ohne Daten, Einschätzung dort nur aus der Grundvorhersage`. Der Satz steht je Ausgabe genau einmal direkt unter den Werten (Ort der Zeile wie in #3903, Kompakt-Mail mit `!! ` und ASCII-Faltung, Orte mit Ortsnamen). Die Totalausfall-Sätze aus #3903 (`gewitter_fehlt`, `gewitter_luecke_folgetage`) bleiben im Wortlaut unverändert; bei Totalausfall der berichteten Etappe gilt wie bisher nur dieser Satz.

**Neue Katalogschlüssel** (`src/i18n/messages/{de,en}/mail.json`, nur über den Katalog):
- `mail.fallback.gewitter_luecke_fenster`: de `{von}–{bis} Uhr`, en `{von}–{bis}h`
- `mail.fallback.gewitter_luecke_stunde`: de `{stunde} Uhr`, en `{stunde}h`
- `mail.fallback.gewitter_luecke_heute`: de `heute`, en `today`
- `mail.fallback.gewitter_luecke_und`: de ` und `, en ` and `

Der Satzrahmen nutzt den bestehenden Schlüssel `mail.fallback.gewitter_luecke_folgetage` mit `{tage}`; Wochentagskürzel nie fest im Code.

**Randfall `_merge_hour` (Ankunftsstunde).** An der Ankunftsstunde überschneiden sich Segment- und Nachtfenster, `_merge_hour` fasst beide Punkte derselben Ortszeit-Stunde zu einem zusammen. Regel: die zusammengeführte Stunde ist Lücke genau dann, wenn alle beteiligten Punkte `thunder_gap` tragen. Begründung: beide Punkte beschreiben dieselbe reale Stunde; hat ein Punkt dafür einen echten Leitsignalwert, ist die Stunde belegt und `?` wäre ein Fehlalarm (Hauptrisiko laut Analyse). Das Merkmal darf also nicht blind dem „tragenden Punkt“ (Höchstwert, Tie-Break Niederschlag/Böen) folgen, weil dieser Punkt sachfremd gewählt ist und eine Grundvorhersage-Stufe mit Lücke einen echten Befund des anderen Punkts verdecken würde. Der `?`-Wert dahinter folgt weiter `mit_luecke` (gefundener Wert bleibt, `?` am Ende). Der Risiko-Punkt, der an dieser Stelle anders gewählt wird, ist Nebenbefund #3910 und nicht Teil.

**Folge-Etappen (Trip).** `_gewitter_ausgefallen` liefert auch bei einem Punkt mit `thunder_gap` `True`; die Trendzeile trägt `thunder_unavailable` unverändert als Schlüsselname (additiv, keine Umbenennung), die Ausblickszelle der Folge-Etappe zeigt `?` über die vorhandenen Zellfunktionen. Der Wochentag steht im Satz ohne Stunden.

**Persistenz und Alarme.** Wie #3903: `thunder_gap` bleibt nicht persistiert; Alarmentscheidungen lesen `thunder_level` bzw. `thunder_level_max` und bleiben unverändert.

## Expected Behavior

- **Input:** Bericht (Trip oder Orte), bei dem für einzelne Stunden einer Etappe, eines Ortes oder einzelne Folgetage der Gewitterwert wegen Abruffehler oder leerem Zeitbudget fehlt, während andere Stunden Werte haben.
- **Output:** `?` genau an den betroffenen Stunden und Tagen (Werte, Stundenverlauf, Ausblick) in allen vier Kanälen; in E-Mail und Telegram-Langform ein Satz mit den Zeitfenstern; SMS und Premium-SMS nur das `?`.
- **Side effects:** Journalzeile mit Ausgang `partial`; keine Persistenz, keine Änderung an Alarmen, Kurzformen, Totalausfall-Sätzen.

## Acceptance Criteria

- **AC-1:** Given ein Trip, bei dem ICON-D2 nur für die Stunden 12 bis 16 Uhr heute keinen Gewitterwert liefert (Abruffehler), alle anderen Stunden aber schon / When die HTML-Mail erzeugt wird / Then zeigen genau die Stunden 12 bis 16 im Stundenverlauf `?` am Gewitterwert, alle anderen Stunden unverändert, und unter den Werten steht einmal `⚠️ Gewitterdaten lückenhaft: heute 12–16 Uhr ohne Daten, Einschätzung dort nur aus der Grundvorhersage`.
  - Test: Fake-Anbieter mit echtem `ThunderSignale(luecken={12..16})` durch `enrich_thunder` und den echten HTML-Renderer; `?` nur an Stunde 12–16, Satz einmal.

- **AC-2:** Given derselbe Trip / When Plain, Kompakt-Mail und Telegram-Langform erzeugt werden / Then gilt dasselbe wie in AC-1 (`?` an denselben Stunden, derselbe Satz einmal direkt unter den Werten, Kompakt mit `!! ` und ASCII-gefaltet „Einschaetzung“, Body unter 2048 Byte, Telegram nicht im aufklappbaren Block).
  - Test: `trip_ausgaben` mit Teilausfall über Plain, Kompakt, Telegram; Satzposition und Byte-Grenze.

- **AC-3:** Given der Trip aus AC-1 / When SMS, Premium-SMS und Telegram-Kurzform erzeugt werden / Then tragen sie das `?` am Gewitterwert der betroffenen Stunden wie in #3903 und enthalten keinen Satz.
  - Test: `trip_ausgaben` SMS, Premium-SMS, Kurzform; `?` vorhanden, kein „lückenhaft“ im Text.

- **AC-4:** Given ein Orte-Bericht, bei dem für einen Ort einzelne Stunden fehlen und ein zweiter Ort gesund ist / When Orte-Mail (HTML, Plain, Kompakt) und Telegram erzeugt werden / Then trägt nur der betroffene Ort `?` an den betroffenen Stunden und den Satz mit vorangestelltem Ortsnamen (in Telegram ohne Ortsnamen im Abschnitt des Orts), der gesunde Ort ist zeichengleich zum Normalbetrieb.
  - Test: `orte_ergebnis` mit zwei Orten, einer mit Teilausfall; Ausgabeteile des gesunden Orts gleich denen ohne Ausfall.

- **AC-5:** Given Lücken an zusammenhängenden Stunden heute sowie an Folgetagen Sa und So / When der Satz gebildet wird / Then werden aufeinanderfolgende Stunden zu einem Fenster zusammengefasst (`12–16 Uhr`, eine Einzelstunde `14 Uhr`), nicht zusammenhängende Stunden ergeben getrennte Fenster, und die Folgetage stehen als Wochentagskürzel: `⚠️ Gewitterdaten lückenhaft: heute 12–16 Uhr und Sa, So ohne Daten, Einschätzung dort nur aus der Grundvorhersage`.
  - Test: Satzbildung über `trip_gewitter_satz` mit Lücken an 12–14, 16 heute und zwei Folge-Etappen; Wortlaut und Fenster.

- **AC-6:** Given die Kontosprache Englisch / When ein Bericht mit Teilausfall erzeugt wird / Then steht der englische Satz aus dem Katalog (`Thunderstorm data incomplete: today 12–16h and Sat, Sun without data, assessment there based on the general forecast only`) mit `?` wie im Deutschen, ohne deutsche Reste.
  - Test: `alle_ausgaben(meta, lang="en")`; englische Wortlaute, Prüfung, dass alle neuen Schlüssel in `de` und `en` vorhanden sind.

- **AC-7:** Given ein Anbieter, dessen Wert nur fehlt, weil der Ort außerhalb des Gitters liegt (Maske/NaN) oder die Stunde hinter der Modellreichweite liegt, auch nach Rückfall auf einen älteren Lauf / When der Bericht erzeugt wird / Then entsteht weder `?` noch Satz, die Ausgaben sind zeichengleich zu vorher (ADR-0140/0141).
  - Test: Fälle „außerhalb des Gitters“ und „hinter der Reichweite“ (inkl. kürzerer Reichweite) über `gewitterdienste`; Referenzausgabe gleich.

- **AC-8:** Given Stunden, deren Leitsignal fehlt, die aber die Vertretung gefüllt hat, oder bei denen nur Hagel bzw. der Kumulations-Anker fehlt / When der Bericht erzeugt wird / Then trägt keine dieser Stunden `?` und es steht kein Satz.
  - Test: Ausfall der Hauptquelle mit gefüllter Vertretung; Reihe mit fehlendem Hagelwert bei vorhandenem Leitsignal.

- **AC-9:** Given alle drei Quellen (ICON-D2, ICON-EU, Météo-France) liefern jeweils einen Teilausfall durch Abruffehler bzw. Budget-Ende / When die Anreicherung läuft / Then sind die betroffenen Stunden je Quelle markiert und die übrigen unverändert; ein Altaufrufer, der nur das dict liest, bekommt dieselben Werte wie vorher.
  - Test: je Anbieter ein Lauf mit echtem Abruf-/Budget-Ausfall einzelner Offsets (Budget am Ende des Fensters als eigener Fall); `luecken` enthält nur Fehl-Offsets; Bestandstests `test_dwd_thunder_*`, `test_dwd_eu_thunder_*`, `test_meteofrance_direct_fallback` unverändert grün.

- **AC-10:** Given ein Teilausfall der Quelle / When die Anreicherung läuft / Then bucht das Journal den eigenen Ausgang `partial` statt `ok`, genau eine Zeile je Störung und Quelle, und es wird kein zusätzlicher Alarm ausgelöst; ein Lauf ohne Lücke bucht weiter `ok`, ein Totalausfall weiter `unavailable`.
  - Test: Journal nach Lauf mit Teilausfall, ohne Lücke und mit Totalausfall; Zeilenzahl, Ausgang, keine neue Alarmmeldung.

- **AC-11:** Given die Ankunftsstunde, an der Segment- und Nachtfenster zu einer Stunde zusammengeführt werden / When die Stunde gebildet wird / Then gilt sie als Lücke genau dann, wenn alle beteiligten Punkte `thunder_gap` tragen; hat einer der Punkte einen echten Leitsignalwert, steht kein `?`, und ein gefundener Wert bleibt mit `?` dahinter nur, wenn die Stunde Lücke ist.
  - Test: `_merge_hour` und echter Bericht mit beiden Kombinationen (beide Lücke, einer Lücke, keiner Lücke); Nebenbefund #3910 bleibt unberührt.

- **AC-12:** Given ein Teilausfall und ein Totalausfall in einem Trip / When der Satz gebildet wird / Then bleiben die Totalausfall-Sätze aus #3903 im Wortlaut unverändert (`Gewitterdaten fehlen: Quelle nicht erreichbar, …`), und ein Bericht ohne Lücke, mit abgewähltem Gewitter oder ohne Teilausfall ist zeichengleich zu vor dieser Änderung.
  - Test: Referenzausgaben aus `test_gewitter_ausfall_sichtbar_3903.py` unverändert grün; Normalbetrieb und Gewitter-abgewählt gegen Referenz; Alarmprüfung (`weather_change_detection`) liefert dasselbe Ergebnis wie vorher.

- **AC-13:** Given ein Trip, bei dem nur der Folgetag Sa Lücken hat / When Mail und Telegram erzeugt werden / Then trägt nur die Ausblickszelle von Sa `?`, die berichtete Etappe bleibt unverändert, und der Satz nennt `Sa ohne Daten` ohne Uhrzeit.
  - Test: `trip_ausgaben` mit Punkt-Lücke nur an der Folge-Etappe; Zelle und Satz je Ausgabe.

- **AC-14 (nachgelagert):** Given Staging nach der Auslieferung und ein erzwungener Teilausfall einzelner Stunden / When Trip-Briefing und Orte-Mail wirklich zugestellt werden / Then bestätigen die Staging-Mail-Validatoren (`briefing_mail_validator.py`, `email_spec_validator.py`) Exit 0 und die echte Mail zeigt `?` an den betroffenen Stunden samt Satz.
  - Test: Live-E2E in `/e2e-verify` gegen die echte Staging-Mail im Stalwart-Testpostfach (Prüfdaten ohne echte Namen), mit Bild für Trip und Orte.

## Test Plan

### Automated Tests (TDD RED)

- [ ] AC-1 bis AC-13: Kern-Tests über die echten Anbieter-Schnittstellen und Renderer (`tests/helpers/gewitterquellen.py`), keine Mocks; zuerst rot (heute `–` ohne Hinweis, Journal `ok`), dann grün.
- [ ] Bestandstests `test_gewitter_ausfall_sichtbar_3903.py`, `test_fallback_notice.py`, `test_thunder_budget_and_failsoft.py`, `test_thunder_additive_enrichment_health.py`, `tests/tdd/test_thunder_enrichment_health_journal.py`, `test_dwd_thunder_*`, `test_dwd_eu_thunder_*`, `test_meteofrance_direct_fallback` bleiben grün bzw. werden nur dort angepasst, wo das Journal einen neuen Ausgang bekommt; `test_scheduler_has_no_output_imports` bleibt grün.
- [ ] Renderer-Commit-Gate: Modus-Matrix-Test (Normalbetrieb zeichengleich), Kompakt-Validator frisch grün.
- [ ] AC-14: Staging-Nachweis mit echter Mail und Telegram über die Validatoren in `/e2e-verify`.

## Definition of Done

- [ ] AC-1 bis AC-14 belegt (Kern-Tests zuerst rot, dann grün; AC-14 live auf Staging), Adversary mit Mutations-Gegenprobe (z. B. Maske als Lücke zählen, `_merge_hour` auf „einer Lücke“ verfälschen) ohne offenen Befund.
- [ ] Selbsttest Exit 0 nach Auslieferung, Nachweise als Kommentar in #3909, Issue geschlossen.

## Known Limitations

- Nicht Teil: Reichweite des Modells (#3908), auch nicht der Rückfall auf einen älteren Lauf; Stunden dahinter bleiben `–` ohne Kennzeichnung (ADR-0141).
- Nicht Teil: Risiko-Punkt der zusammengeführten Ankunftsstunde (#3910, Nebenbefund); hier nur das Merkmal `thunder_gap`.
- Folgetage zeigen nur das Wochentagskürzel, keine Stunden, weil der Ausblick pro Tag nur einen Wert führt.
- Gewitter abgewählt: kein `?`, kein Satz (wie #3888/#3903). `?` bedeutet weiter „keine Daten“; Vigilance-Token (`X?`, #1349) sind nicht betroffen.
- Eine Lücke ohne Hinweis aus dem Anbieter (kein Eintrag in `luecken`) wird bewusst nicht erkannt; der Anbieter-Vertrag ist die einzige Quelle für „fehlt unerwartet“.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Der neue Rückgabetyp ist eine interne Erweiterung des Anbietervertrags mit Rückwärtskompatibilität (dict-Unterklasse); ADR-0095, ADR-0104, ADR-0140 und ADR-0141 bleiben gültig, es kippt keine Entscheidung. Alternative Variante B (Lücken aus `None` ableiten) würde ADR-0140/0141 verletzen, weil Maske und Reichweite falsch als Lücke gezählt würden.

## Changelog

- 2026-12-18: Initial spec created (Entwurf, zur Freigabe)
- 2026-12-18: Phase 5 (Tech Lead): Umfang um SMS-Renderer (AC-3) und Go-Journalauswertung (AC-10, `partial` ist kein Ausfall) ergänzt; zwei 3903-Tests zur Ankunftsstunde folgen der AC-11-Regel. Verhalten der ACs unverändert.
