---
entity_id: feat_3903_gewitter_ausfall_sichtbar
type: module
created: 2026-12-17
updated: 2026-12-17
status: implemented
workflow: feat-3903-gewitter-luecken-sichtbar
supersedes: [feat_3888_gewitter_kurzform (nur Bezug auf Mail und Langform in Purpose/AC-6), fix_3879_dwd_totalausfall (Ort der Hinweiszeile), feat_1492_s2b_fallback_sichtbarkeit (Ort der Gewitter-Ausfallzeile)]
version: "1.0"
tags: [gewitter, ausfall, mail, telegram, orte, trip, adr-0095, adr-0140, adr-0141]
---

# Ausgefallene Gewitterdaten in Mail und Telegram-Langform sichtbar machen (#3903)

## Approval

- [ ] Approved

## Purpose

Fällt die Gewitterquelle ganz aus (`ForecastMeta.thunder_unavailable`, #3879), steht in Mail und Telegram-Langform heute nur ein Satz im Mailfuß bzw. im aufklappbaren Block, die Werte selbst zeigen `–` („kein Gewitter") oder in der Orte-Mail sogar einen grünen Punkt. Diese Spec setzt `?` am Gewitterwert in Werten, Stundenverlauf und Ausblick und stellt den Satz direkt unter die Werte, in beiden Berichtsarten (Trip, Orte) und allen Langform-Kanälen. PO-Entscheidung 17.12.2026 (Darstellung A, Issue-Kommentar #3903); sie baut auf der `?`-Regel der Kurzformen aus #3888 auf.

Dies ist Teil 1 von 3 des Schnitts: #3903 = Totalausfall (auch wenn nur Folge-Etappen betroffen sind), #3909 = Teilausfall einzelner Stunden, #3908 = Reichweite des Modells.

## Source

- **File:** `src/output/renderers/fallback_notice.py`, `src/providers/thunder_enrichment.py`, `src/providers/meteofrance.py`, `src/app/thunder_scale.py`, `src/app/models.py`, `src/output/tokens/builder.py`, Renderer unter `src/output/renderers/`
- **Identifier:** `build_fallback_lines`, `build_compare_fallback_lines`, `select_fallback_meta`, `_melde_ausfall`, `_mit_gewitterausfall`, neu `mit_luecke`, neu `ForecastDataPoint.thunder_gap`

> **Schicht-Hinweis:** Python-Core (`src/app/`, `src/providers/`, `src/services/`, `src/output/`). Kein Frontend, keine Go-API.

> **Querschnitts-Prüfpunkte:**
> - **Trip/Ortsvergleich-Teilung:** Eine Regel für beide: `mit_luecke` in `app/thunder_scale.py`, der Satz einmal in `fallback_notice.py`; Orte setzt nur den Ortsnamen davor (Muster `build_compare_fallback_lines`). Der Scheduler importiert nichts aus `output` (`test_scheduler_has_no_output_imports`).
> - **Mandantentrennung:** Keine Nutzerdaten werden bewegt, das Merkmal lebt nur im flüchtigen Bericht und wird nicht gespeichert. Zwei-Nutzer-Test entfällt.
> - **Kanäle:** E-Mail (HTML, Plain, Kompakt) und Telegram-Langform tragen `?` und Satz. SMS, Premium-SMS und Telegram-Kurzform bleiben wie in #3888 (Regressions-AC-12). ADR-0095, ADR-0104, ADR-0125 bleiben gültig.

## Estimated Scope

- **LoC:** ca. 160 bis 200 App-Code (zuzüglich Tests)
- **Files:** 17 App-Dateien plus 2 Katalog-Dateien (zusätzlich Tests und Doku)
- **Effort:** medium

Die Dateizahl liegt über der üblichen Grenze, weil Gewitter an so vielen Stellen gezeigt wird (Werte, Stundenverlauf, Ausblick, je Mail-Format und Telegram, Trip und Orte). Der Schnitt in drei Issues ist deshalb schon erfolgt; ein weiterer Schnitt nach Kanal würde dieselbe Regel zweimal anfassen.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `ForecastMeta.thunder_unavailable` | field | bleibt Totalausfall-Merkmal für Kurzformen, Journal und den Satz (#3879) |
| `output.renderers.fallback_notice.select_fallback_meta` | function | Auswahl der berichteten Etappe, unverändert |
| `app.thunder_scale` | module | neuer Ort der geteilten Regel `mit_luecke` |
| `output.tokens.builder._mit_gewitterausfall` | function | wird auf `mit_luecke` umgestellt (Ergebnis byte-gleich) |
| `row["thunder_unavailable"]`, `thunder_forecast["+1"]` | Trendzeile/Eintrag | Merkmal der Folge-Etappe seit #3888 (`trip_report_scheduler.py:3218`, `:3559`, `:3909`) |
| `tests/helpers/gewitterquellen.py` | test helper | `alle_ausgaben`, `trip_ausgaben`, `orte_ergebnis` über die echten Renderer |
| `.claude/hooks/briefing_mail_validator.py` | hook | Kompakt-Grenze 2048 Byte |
| ADR-0140, ADR-0141 | ADR | außerhalb des Gitters/hinter der Reichweite ist kein Ausfall |

## Scope

### Affected Files

| File | Change | Beschreibung |
|------|--------|--------------|
| `src/app/models.py` | MODIFY | `ForecastDataPoint.thunder_gap: bool = False`, `SegmentWeatherSummary.thunder_gap: bool = False` (Merkmal je Datenpunkt, von #3909 weiterverwendbar) |
| `src/app/thunder_scale.py` | MODIFY | neu `mit_luecke(wert, luecke, suffix="")`, geteilte Regel |
| `src/providers/thunder_enrichment.py` | MODIFY | `_melde_ausfall` (Zeile 479) setzt zusätzlich `thunder_gap` an allen Datenpunkten der Reihe |
| `src/providers/meteofrance.py` | MODIFY | Fang `except ThunderSourceUnavailableError` (Zeile 985–986) markiert Ausfall |
| `src/services/weather_metrics.py` | MODIFY | `SegmentWeatherSummary.thunder_gap` über dieselben Punkte wie `thunder_level_max` (Zeile 439, 665) |
| `src/services/weather_snapshot.py` | MODIFY | `thunder_gap` in `NICHT_PERSISTIERTE_FELDER` (Zeile 65) |
| `src/output/tokens/builder.py` | MODIFY | `_mit_gewitterausfall` (Zeile 245) ruft `mit_luecke` |
| `src/output/renderers/fallback_notice.py` | MODIFY | `gewitter_fehlt`-Zeile aus `build_fallback_lines` entfernen; neu `gewitter_luecken_satz(...)` für Trip und Orte |
| `src/output/renderers/email/helpers.py` | MODIFY | Stundenzeile: Seitenkanal `_thunder_gap` (neben `_hail_flag`, Zeile 135); Tageswert Gewitter (Zeile 188, 2027–2080) |
| `src/output/renderers/email/thunder_branch.py` | MODIFY | `_tagesteil` (Zeile 147–203) und die vier Zellfunktionen (Zeile 206–263) lesen `stage["thunder_unavailable"]` |
| `src/output/renderers/email/compare_html.py` | MODIFY | `_fmt_thunder` (Zeile 220), Übersicht (Zeile 931), Stundentabelle (Zeile 1288), Satz-Zeile (Zeile 1019–1035) ohne grünen Punkt bei Lücke |
| `src/output/renderers/compare_outlook_metric_ids.py` | MODIFY | Orte-Ausblickszelle (Zeile 451) reicht Lücke an `_fmt_thunder` |
| `src/output/renderers/email/html.py` | MODIFY | Satz unter den Werten, aus dem Fuß (Zeile 298–303) entfernt; Tönung Zeile 583–585 bei Lücke neutral |
| `src/output/renderers/email/plain.py` | MODIFY | Satz unter den Werten, aus dem Fuß (Zeile 447) entfernt; Ausblickszeile (Zeile 366–383) |
| `src/output/renderers/email/compact_compare.py` | MODIFY | Orte-Kompakt-Mail: `?` an Wert und Ausblick, Satz je betroffenem Ort mit `!! ` unter den Werten (trägt heute gar keinen Hinweis) |
| `src/output/renderers/email/compact.py` | MODIFY | Satz mit `!! ` unter den Werten, aus dem Fuß (Zeile 339) entfernt |
| `src/output/renderers/narrow.py` | MODIFY | Fußzeile/Werte (Zeile 380–393, 799–830), Ausblick (Zeile 895, 926, 1069), Satz in `_erste_nachricht` (Zeile 1555), aus `_datenhinweise` (Zeile 1545) entfernt |
| `src/output/renderers/comparison.py` | MODIFY | Orte-Telegram: Satz direkt unter den Werten, aus `rest` (Zeile 901–902) entfernt; Orte-Plain (Zeile 326–332) Satz mit `⚠️ ` |
| `src/i18n/messages/de/mail.json`, `src/i18n/messages/en/mail.json` | MODIFY | zwei neue Schlüssel (siehe unten) |
| `tests/unit/test_gewitter_ausfall_sichtbar_3903.py` | CREATE | Tests zu AC-1 bis AC-14 |
| `tests/unit/test_gewitterausfall_hinweis_im_bericht.py`, `tests/unit/test_fallback_notice.py` | MODIFY | Ort der Ausfallzeile auf neues Soll |

## Implementation Details

**Merkmal.** `thunder_gap` je Datenpunkt (`True` = für diese Stunde fehlt der Gewitterwert, obwohl die Quelle ihn liefern sollte). Bei Totalausfall setzt `_melde_ausfall` es an allen Punkten der Reihe, `meta.thunder_unavailable` bleibt daneben bestehen. Weder `None` außerhalb des Gitters noch `None` hinter der Reichweite des Modells setzt es (ADR-0140/0141); #3909 setzt dasselbe Merkmal später für einzelne Stunden, ohne dass die Renderer sich ändern. Das Tagesmerkmal in `SegmentWeatherSummary` ist „irgendein Punkt der Gewitter-Punktmenge hat `thunder_gap`".

**Geteilte Regel** `mit_luecke(wert, luecke, suffix="")` in `app/thunder_scale.py`, zeichengleich zu `_mit_gewitterausfall` aus #3888: ohne Lücke unverändert; leerer Wert (`-`, `–`, `?`) wird `?` (vor dem Suffix); gefundener Wert behält sich und bekommt `?` ganz am Ende; nie `-?` oder `??`. Der Baukasten (`builder.py`) und alle Renderer rufen diese eine Funktion.

**Satz.** `fallback_notice.gewitter_luecken_satz(...)` liefert den fertigen Text:
- Berichtete Etappe (bzw. Ort) betroffen: der bestehende Katalogtext `mail.fallback.gewitter_fehlt` (Wortlaut unverändert), Verpackung `⚠️ …`.
- Nur Folge-Etappe(n) betroffen: neuer Katalogtext `mail.fallback.gewitter_luecke_folgetage` mit den Wochentagskürzeln (`fmt_weekday` des Etappendatums), Komma-getrennt.
- Orte: in der Mail (alle Orte in einer Übersicht) je betroffenem Ort `⚠️ {ort}: {text}` über `mail.fallback.compare_zeile`; im Telegram steht der Satz im Abschnitt des Orts ohne Ortsnamen (freigegebenes Bild `ausfall-hell.png`). Ein Ort ohne Lücke bekommt nichts.
- Der Satz erscheint nur, wenn Gewitter im Bericht gezeigt wird.
- Der Satz entfällt aus `build_fallback_lines` und steht je Ausgabe genau einmal, sichtbar direkt unter den Werten, nicht aufklappbar und nicht im Fuß. Die übrigen Vertretungshinweise (Ersatzquelle, Ersatzmodell) bleiben, wo sie sind.

**Neue Katalogschlüssel** (`src/i18n/messages/{de,en}/mail.json`):
- `mail.fallback.gewitter_luecke_folgetage`
  - de: `Gewitterdaten lückenhaft: {tage} ohne Daten, Einschätzung dort nur aus der Grundvorhersage`
  - en: `Thunderstorm data incomplete: {tage} without data, assessment there based on the general forecast only`
- `mail.fallback.gewitter_warnzeile`
  - de: `⚠️ {text}`
  - en: `⚠️ {text}`

Bestehend und unverändert: `mail.fallback.gewitter_fehlt` (de: `Gewitterdaten fehlen: Quelle nicht erreichbar, Einschätzung nur aus der Grundvorhersage`, en: `Thunderstorm data missing: source unreachable, assessment based on the general forecast only`) und `mail.fallback.compare_zeile` (`{ort}: {text}`).

**Folge-Etappe (Trip).** Mail und Telegram lesen `stage["thunder_unavailable"]` aus der Trendzeile; nur die Gewitterzelle dieser Etappe im Ausblick bekommt `?`, über `thunder_cell_html/_plain/_compact/_telegram` (`thunder_branch.py`). Ist zugleich die berichtete Etappe betroffen, gilt der Satz der berichteten Etappe, die Ausblickszellen tragen ihr eigenes `?`. Die Wochentage kommen aus den Trendzeilen, Scheduler und `output`-Schicht bleiben getrennt.

**Orte-Mail.** Bei Lücke entfällt die Ampelfarbe (grüner Punkt) am Gewitterwert dieses Orts, der Wert zeigt `?`. Der Satz bleibt an der Stelle unter der Übersicht (`compare_html.py:1019`), jetzt mit `⚠️` und Ortsname, wie im freigegebenen Bild `docs/artifacts/feat-3903-gewitter-luecken-sichtbar/mail-vergleich.png`.

**Kompakt-Mail.** Gleiche Aussage, Präfix `!! ` statt `⚠️` (wie `compact.py:311`), der Text läuft durch `_ascii()` (Umlaute gefaltet, „Einschaetzung"). Er steht unter den Werten (nach den Pillen) und entfällt im Fuß; die Byteanzahl bleibt dadurch im Fall „berichtete Etappe" praktisch gleich, im Fall „Folge-Etappe" kommt ein Satz hinzu und der Body muss unter 2048 Byte bleiben (AC-5).

Die Orte-Kompakt-Mail folgt derselben Form: eingerückte Zeile `!! {text}` im Block des betroffenen Orts, zwischen Werte- und Ausblickzeile, ohne Ortsnamen. Sie gehört zum Ortsblock und wird von der bestehenden Kürzung (2048 Byte) nur zusammen mit dem Ort ausgelassen.

**Météo-France.** `meteofrance.py` fängt den Totalausfall der Blitzdaten als Hauptanbieter (`thunder = {}`, Zeile 985–986; Hagel Zeile 1007–1008) ohne Markierung. Beim Blitzdaten-Fang wird die Reihe wie in `_melde_ausfall` markiert (`meta.thunder_unavailable`, `thunder_gap` an den Punkten, Journalzeile); der Hagel-Fang allein kennzeichnet nichts.

**Persistenz.** `thunder_gap` kommt in `NICHT_PERSISTIERTE_FELDER`; ein zurückgerollter oder alter Stand lädt wie bisher.

**Alarme.** Lesen `thunder_level` bzw. `thunder_level_max`, beides bleibt unverändert; `?` ist reine Darstellung.

**`has_gap` (Zeitlücken, `narrow.py:383`, `:805`, `:823`)** bleibt unverändert und setzt weiter `?` für Datenlücken aller Größen; der Satz nennt nur die Gewitterlücke.

## Expected Behavior

- **Input:** Bericht (Trip oder Orte), bei dem für die berichtete Etappe, eine Folge-Etappe oder einen Ort die Gewitterquelle ganz ausgefallen ist.
- **Output:** `?` am Gewitterwert in Werten, Stundenverlauf und Ausblick (gefundener Wert aus der Grundvorhersage bleibt mit `?` dahinter); direkt unter den Werten ein Satz, je Ausgabe genau einmal.
- **Side effects:** keine Persistenz, keine Änderung an Alarmen und Kurzformen; Mailfuß und aufklappbarer Block verlieren die Gewitter-Ausfallzeile.

## Acceptance Criteria

- **AC-1:** Given ein Orte-Bericht, dessen Gewitterquelle ausgefallen ist / When die Telegram-Langform erzeugt wird / Then zeigen Werte, Stundenverlauf und Ausblick `?` am Gewitterwert, direkt unter den Werten steht `⚠️ Gewitterdaten fehlen: Quelle nicht erreichbar, Einschätzung nur aus der Grundvorhersage` (ohne Ortsnamen, jeder Ort hat dort seinen eigenen Kopf; sichtbar, nicht im aufklappbaren Block), und der Satz kommt genau einmal vor.
  - Test: `orte_ergebnis(meta)` mit gesetztem Ausfall durch den echten Telegram-Renderer; `?` an den Gewitterstellen, Satz vor dem aufklappbaren Teil, einmal im Text.

- **AC-2:** Given ein Orte-Bericht mit ausgefallener Gewitterquelle / When die Orte-Mail (HTML, Plain und Kompakt) erzeugt wird / Then zeigen alle dort vorhandenen Gewitterwerte (Übersicht, Stundentabelle, Ausblick) `?` statt `–`, der Gewitterwert trägt keinen grünen Punkt mehr, und der Satz steht in HTML und Plain einmal mit vorangestelltem Ortsnamen unter der Übersicht, in der Kompakt-Form einmal als `!! `-Zeile unter der Wertezeile des Orts (ASCII, unter 2048 Byte).
  - Test: `orte_ausgaben(meta)` HTML, Plain und Kompakt; kein grüner Punkt am Gewitterwert dieses Orts, Satz einmal je Ausgabe.

- **AC-3:** Given ein Trip, dessen berichtete Etappe keine Gewitterdaten hat / When die HTML-Mail erzeugt wird / Then zeigen Werte, Stundenverlauf und Ausblick `?` am Gewitterwert, der Satz steht direkt unter den Werten und nicht mehr im Fuß, genau einmal.
  - Test: `trip_ausgaben(metas)` HTML; Satzposition vor dem Fuß, einmal im Text.

- **AC-4:** Given derselbe Trip / When die Plain-Mail erzeugt wird / Then gilt dasselbe wie in AC-3 (`?`, Satz unter den Werten, nicht im Fuß, einmal).
  - Test: `trip_ausgaben(metas)` Plain.

- **AC-5:** Given derselbe Trip / When die Kompakt-Mail erzeugt wird / Then steht der Satz mit `!! ` und ASCII-gefaltet („Einschaetzung") unter den Werten, nicht im Fuß, das Gewitter in Werten und Ausblick trägt `?`, und der Body bleibt unter 2048 Byte, auch bei Folge-Etappen-Satz.
  - Test: `trip_ausgaben(metas)` Kompakt; nur ASCII, `len(body.encode()) < 2048`, Satz einmal; Validator `briefing_mail_validator.py` Exit 0.

- **AC-6:** Given derselbe Trip / When die Telegram-Langform erzeugt wird / Then zeigen Werte, Stundenverlauf und Ausblick `?`, der Satz steht sichtbar direkt unter den Werten (nicht im Block „Hinweise zu den Daten") und genau einmal.
  - Test: `trip_ausgaben(metas)` Telegram; Satz außerhalb des aufklappbaren Blocks.

- **AC-7:** Given ein Trip, bei dem nur eine Folge-Etappe (Sa) ausgefallene Gewitterdaten hat / When Mail (HTML, Plain, Kompakt) und Telegram erzeugt werden / Then trägt nur die Ausblickszelle von Sa `?`, die berichtete Etappe bleibt unverändert, und unter den Werten steht `⚠️ Gewitterdaten lückenhaft: Sa ohne Daten, Einschätzung dort nur aus der Grundvorhersage`; sind mehrere Tage betroffen, stehen die Kürzel mit Komma.
  - Test: `trip_ausgaben` mit Ausfall nur auf der Folge-Etappe, dann auf zwei Folge-Etappen; Satz und Zellen je Ausgabe.

- **AC-8:** Given der Ausfall liegt vor, die Grundvorhersage nennt aber ein Gewitter / When ein Bericht erzeugt wird / Then bleibt der Wert erhalten und `?` steht dahinter (`mittel @14?`), nie `-?` oder `??`.
  - Test: Bericht mit Ausfall und gefundenem Wert über die echten Renderer (Trip und Orte); Wert mit `?` am Ende, kein `-?`/`??` im Text.

- **AC-9:** Given ein Orte-Bericht mit einem betroffenen Ort neben einem gesunden / When alle Langform-Ausgaben erzeugt werden / Then trägt nur der betroffene Ort `?` und den Satz; der gesunde Ort ist zeichengleich zum Normalbetrieb.
  - Test: `orte_ergebnis` mit zwei Orten, einer mit Ausfall; Ausgabeteile des gesunden Orts gleich denen ohne Ausfall.

- **AC-10:** Given ein Bericht ohne Ausfall, oder mit abgewähltem Gewitter, oder ein Ort außerhalb des Gitters, oder ein Tag hinter der Modellreichweite / When die Ausgaben erzeugt werden / Then sind sie zeichengleich zu vor dieser Änderung, ohne zusätzliches `?` und ohne Satz; einzige Ausnahme: bei abgewähltem Gewitter entfällt auch der bisherige Gewitter-Ausfallsatz.
  - Test: gleiche Eingabe vor/nach (Referenzausgabe); Fälle „außerhalb des Gitters" und „hinter der Reichweite" über `gewitterdienste`.

- **AC-11:** Given Météo-France ist Hauptanbieter und die Blitzdaten fallen aus / When Bericht und Journal erzeugt werden / Then ist der Ausfall markiert (`?`, Satz, Journalzeile `unavailable`); fällt nur die Hagelabfrage aus, entsteht keine Kennzeichnung.
  - Test: `fr_server` mit Totalausfall der Blitzdaten, dann nur Hagel; echte Ausgaben und Journal.

- **AC-12:** Given ein Bericht mit Ausfall / When SMS, Premium-SMS, Telegram-Kurzform erzeugt und Alarme ausgewertet werden / Then sind die Kurzformen wie in #3888 (`TH:?`, `TH:M@14(H@16)?`), und die Alarmentscheidungen sind dieselben wie ohne diese Änderung.
  - Test: Kurzformen-Tests aus #3888 unverändert grün; Alarmprüfung (`weather_change_detection`) auf einer Reihe mit Ausfall liefert dasselbe Ergebnis wie vor der Änderung.

- **AC-13:** Given die Kontosprache Englisch / When Trip- und Orte-Bericht mit Ausfall und mit Folge-Etappen-Lücke erzeugt werden / Then stehen die englischen Sätze aus `en/mail.json` (`Thunderstorm data missing: …`, `Thunderstorm data incomplete: Sat without data, …`), `?` und `⚠️` wie im Deutschen.
  - Test: `alle_ausgaben(meta, lang="en")`; englische Wortlaute, keine deutschen Reste.

- **AC-14:** Given ein Bericht mit Ausfall wird gespeichert und neu geladen / When der Schnappschuss geschrieben wird / Then enthält er kein `thunder_gap`, und ein älterer Stand lädt weiter.
  - Test: Schnappschuss schreiben, JSON prüfen; alten Stand laden.

## Test Plan

### Automated Tests (TDD RED)

- [ ] AC-1 bis AC-14: Kern-Tests über die echten Renderer (`tests/helpers/gewitterquellen.py`), keine Mocks; zuerst rot (heute `–` bzw. Satz im Fuß/aufklappbar), dann grün.
- [ ] Bestandstests `test_gewitterausfall_hinweis_im_bericht.py`, `test_fallback_notice.py` auf das neue Soll; `test_scheduler_has_no_output_imports` und die Kurzform-Tests (#3888) bleiben grün.
- [ ] Renderer-Commit-Gate: Modus-Matrix-Test (Normalbetrieb zeichengleich), Kompakt-Validator frisch grün.
- [ ] Staging-Nachweis: erzwungener Gewitterausfall, echte Mail und Telegram, Bilder wie in der Vorschau `docs/artifacts/feat-3903-gewitter-luecken-sichtbar/`.

## Definition of Done

- [ ] AC-1 bis AC-14 durch Kern-Tests belegt (zuerst rot, dann grün), Adversary mit Mutations-Gegenprobe ohne offenen Befund.
- [ ] Staging-Nachweis mit Bild für Trip und Orte; Auslieferung mit Selbsttest Exit 0.
- [ ] Nachweise als Kommentar in #3903, Issue geschlossen.

## Known Limitations

- Nicht Teil: Teilausfall einzelner Stunden und Abbruch durch das Zeitbudget (#3909). Dort werden `dwd.py`, `dwd_eu.py`, `meteofrance.py` (Teilabbrüche) und die Buchung „ok" in `_fetch_primaerquelle` angefasst; das Merkmal `thunder_gap` je Datenpunkt ist dafür vorbereitet.
- Nicht Teil: Reichweite des Modells, also Ergänzung hinter +48 h bzw. +51 h aus ICON-EU (#3908). Bis dahin zeigt der Ausblick dort wie bisher `–` ohne Kennzeichnung (ADR-0141, kein Ausfall).
- Gewitter abgewählt: kein `?`, kein Satz (wie #3888).
- Die Hinweise auf Ersatzquellen fehlen in der Orte-Kompakt-Mail weiterhin; nur der Gewitterausfall kommt hinzu.
- `?` als Zeichen bedeutet weiter „keine Daten"; Vigilance-Token (`X?`, #1349) sind nicht betroffen.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Kanal-Parität (ADR-0095) wird erfüllt, ADR-0140/0141 (außerhalb Gitter bzw. Reichweite ist kein Ausfall) bleiben gültig; es kippt keine Entscheidung.

## Changelog

- 2026-12-17: Initial spec created (Entwurf, zur Freigabe)
