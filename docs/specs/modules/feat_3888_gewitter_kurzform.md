---
entity_id: feat_3888_gewitter_kurzform
type: module
created: 2026-12-17
updated: 2026-12-17
status: implemented
workflow: gewitter-kurzform-3888
supersedes: [fix_3879_dwd_totalausfall (AC-8), feat_1492_s2b_fallback_sichtbarkeit (AC-7 für Gewitter)]
superseded_by: [feat_3903_gewitter_ausfall_sichtbar (nur Bezug auf Mail und Langform in Purpose/AC-6)]
version: "1.0"
tags: [gewitter, kurzform, sms, premium-sms, telegram, ausfall, adr-0095]
---

# Fehlende Gewitterdaten in den Kurzformen kennzeichnen (#3888)

## Approval

- [ ] Approved

## Purpose

Fehlen die Gewitterdaten (`ForecastMeta.thunder_unavailable`, #3879), steht der Hinweis heute nur in Mail und Telegram-Langform; SMS, Premium-SMS und Telegram-Kurzform zeigen ein trügerisches `TH:-` („kein Gewitter"). Diese Spec kennzeichnet den Ausfall am Gewitterwert selbst (`TH:?`, `TH:M@14(H@16)?`), damit jeder Kanal dieselbe Aussage trägt (ADR-0095). Sie löst AC-8 aus `fix_3879_dwd_totalausfall.md` ab. PO-Entscheidung 17.12.2026 (Kommentar in #3888); verworfen: eigenes Zeichen `TH?` am Zeilenende.

## Source

- **File:** `src/output/tokens/builder.py`, `src/output/tokens/dto.py`, `src/output/renderers/sms_trip.py`, `src/output/renderers/orte_sms.py`, `src/services/trip_report_scheduler.py`
- **Identifier:** `build_token_line` (`_mk_metric`, `_gap_or`), `DailyForecast`, `SMSTripFormatter.format_sms`, `orte_forecast`, `_build_stage_trend`, `_thunder_entry_from_trend_row`, `_build_thunder_forecast`, `select_fallback_meta`

> **Schicht-Hinweis:** Python-Core (`src/output/`, `src/services/`). Kein Frontend, keine Go-API.

> **Querschnitts-Prüfpunkte:**
> - **Trip/Ortsvergleich-Teilung:** Beide laufen über denselben Baukasten `build_token_line`; keine neue Komponente. Orte-Bericht hat nur den eigenen Datenweg `orte_forecast`.
> - **Mandantentrennung:** Keine Nutzerdaten werden bewegt, das Merkmal lebt nur im flüchtigen Bericht. Zwei-Nutzer-Test entfällt.
> - **Kanäle:** SMS, Premium-SMS und Telegram-Kurzform tragen die Kennzeichnung (ein gemeinsamer Formatter); Mail und Telegram-Langform bleiben unverändert (eigener Hinweistext aus #3879). ADR-0095, ADR-0104 (Token nie übersetzen) und ADR-0125 (Orte-SMS) bleiben gültig.

## Estimated Scope

- **LoC:** ca. 40 bis 60 App-Code (zuzüglich Tests)
- **Files:** 5 App-Dateien, dazu Tests und Doku
- **Effort:** low

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `ForecastMeta.thunder_unavailable` | field | Quelle des Merkmals (#3879) |
| `output.renderers.fallback_notice.select_fallback_meta` | function | gleiche Auswahlregel wie der Mail-Hinweis |
| `output.tokens.builder.build_token_line` | function | einziger Ort der Token-Werte |
| `.claude/hooks/kanal_validator.py` | hook | Wertlänge `_MAX_WERT = 14` (Zeile 102) |
| `docs/reference/sms_format.md` | doc | Format §3.2, §4, §5b |
| `fix_3879_dwd_totalausfall.md` (AC-8), `feat_1492_s2b_fallback_sichtbarkeit.md` (AC-7) | spec | werden für die Gewitter-Token abgelöst |

## Scope

### Affected Files

| File | Change | Beschreibung |
|------|--------|--------------|
| `src/output/tokens/dto.py` | MODIFY | `DailyForecast.thunder_unavailable: bool = False` |
| `src/output/tokens/builder.py` | MODIFY | Regel nur für forecast-`TH:` und `TH+:` (nicht das Vigilance-Token mit gleichem Symbol) |
| `src/output/renderers/sms_trip.py` | MODIFY | `today` über `select_fallback_meta(segments)`, `tomorrow` aus `thunder_forecast["+1"]["thunder_unavailable"]` |
| `src/output/renderers/orte_sms.py` | MODIFY | `orte_forecast`: Merkmal je Ort aus `loc.forecast_meta` |
| `src/services/trip_report_scheduler.py` | MODIFY | Merkmal in Trendzeile und beide Wege zum Eintrag |
| `tests/unit/test_gewitterausfall_hinweis_im_bericht.py` | MODIFY | `test_ac8_*` (Zeilen 147, 160) auf neues Soll |
| `docs/reference/sms_format.md`, `docs/specs/modules/fix_3879_dwd_totalausfall.md` | MODIFY | Format §3.2/§4/§5b; Verweis „abgelöst durch #3888" an AC-8 |

## Implementation Details

**Regel im Baukasten** (`_mk_metric`, Zeile 245; `_gap_or`, Zeile 232), nur wenn `thunder_unavailable` am Tag gesetzt ist:

- Kernwert `-` wird `?`; Hagel-Suffix bleibt dahinter (`?+HL`).
- Kernwert ist schon `?` (Datenlücke): bleibt ein einziges `?`.
- Gefundener Wert bleibt, `?` kommt ganz ans Ende, hinter den Hagel-Suffix: `M@14(H@16)?`, `H@14+HL?`.
- Nie `-?` oder `??`. Alle anderen Token unverändert; ohne Merkmal byte-gleich.

Eigenes Merkmal statt `has_data_gap`: Letzteres setzte auch `R`, `W` usw. auf `?` und kennzeichnete gefundene Gewitterwerte nicht.

**Datenweg:**

- `today` (`sms_trip.py`): `select_fallback_meta(segments)`, dieselbe Auswahl wie die Mail; ein Ausfall auf einem Teil der Etappe genügt.
- `tomorrow` (`sms_trip.py`, Zeile 654 ff.): aus `thunder_forecast["+1"]`, neuer Zusatzschlüssel `thunder_unavailable`.
- `_build_stage_trend` schreibt das Merkmal additiv in die Trendzeile, wenn ein Segment der Etappe `timeseries.meta.thunder_unavailable` trägt; `_thunder_entry_from_trend_row` reicht es in den Eintrag.
- Ersatzweg `_build_thunder_forecast` mischt +1 und +2: es zählen nur Segmente, die Punkte am jeweiligen Kalendertag beitragen.
- Der Scheduler importiert nichts aus `output` (`test_scheduler_has_no_output_imports`): Merkmal direkt aus `timeseries.meta` lesen.
- `orte_forecast` (Zeile 177): je Ort aus `loc.forecast_meta`; `orte_sms._fragezeichen` ändert nur `-`, also kein `??`.
- Mail-Renderer lesen den Eintrag mit `date`/`text`; der Zusatzschlüssel stört nicht, Mail bleibt byte-gleich.

Alternative (verworfen): `TH?` am Zeilenende. Würde den Wert nicht am Gewitter selbst kennzeichnen; keine ADR kippt.

## Expected Behavior

- **Input:** Bericht, bei dem für die berichtete Etappe, die nächste Etappe oder einen Ort die Gewitterquelle ausgefallen ist.
- **Output:** SMS, Premium-SMS, Telegram-Kurzform und Orte-Kurzformen tragen `TH:?`, `TH+:?` oder den gefundenen Wert mit angehängtem `?`.
- **Side effects:** Ein Zeichen mehr je Gewitterwert; Kürzung auf 160/153 läuft unverändert über die Listenzeilen. Der längste Wert hinter dem Kürzel, `M@14(H@16)+HL?`, hat genau 14 Zeichen und passt in `_MAX_WERT`.

## Acceptance Criteria

- **AC-1:** Given ein Trip, dessen berichtete Etappe keine Gewitterdaten hat und dessen Grundvorhersage kein Gewitter zeigt / When SMS, Premium-SMS und Telegram-Kurzform erzeugt werden / Then steht in allen drei `TH:?` statt `TH:-`, in Deutsch und Englisch gleich.
  - Test: Bericht mit gesetztem Ausfall durch die echten Formatter, je Kanal und Sprache; Gewitter-Token ist `TH:?`.

- **AC-2:** Given für die Etappe wurde ein Gewitterwert gefunden, auch mit Hagel / When die Kurzformen erzeugt werden / Then bleibt der Wert erhalten und `?` steht ganz am Ende (`TH:M@14(H@16)?`, `TH:H@14+HL?`), und es entsteht nie `-?` oder `??`, auch nicht bei gleichzeitiger Datenlücke.
  - Test: Token-Zeilen für Wert, Wert mit Hagel, Nullwert mit Hagel (`?+HL`) und Datenlücke; kein Token enthält `-?` oder `??`.

- **AC-3:** Given nur ein Segment der Etappe hat den Ausfall, auch wenn zugleich eine Ersatzquelle auf einem anderen Segment vermerkt ist / When die Kurzformen erzeugt werden / Then ist `TH:` gekennzeichnet, und zwar genau dann, wenn die Mail den Hinweis zeigt.
  - Test: Etappe mit zwei Segmenten (Ausfall nur auf einem, Ersatzquelle auf dem anderen); Kurzform und Mail-Hinweis stimmen überein, auch im Fall ohne Ausfall.

- **AC-4:** Given eine Folge-Etappe mit fehlenden Gewitterdaten / When die Kurzformen erzeugt werden / Then steht `TH+:?` bzw. der Wert mit `?`, sowohl wenn der Eintrag aus der Trendzeile kommt als auch aus dem Ersatzabruf; ein Ausfall nur bei +2 oder nur heute kennzeichnet `TH+:` nicht, und umgekehrt.
  - Test: Trendzeilen-Weg und Ersatzabruf-Weg je mit Ausfall nur heute, nur +1, nur +2; `TH+:` nur im Fall +1 gekennzeichnet, `TH:` nur im Fall heute.

- **AC-5:** Given ein Orte-Bericht, bei dem nur ein Ort ausgefallene Gewitterdaten hat / When SMS und Telegram-Kurzform erzeugt werden / Then trägt nur dieser Ort die Kennzeichnung, die anderen Orte bleiben unverändert.
  - Test: Orte-Bericht mit drei Orten, einer mit Ausfall; nur dessen Zeile zeigt `TH:?`.

- **AC-6:** Given ein Bericht ohne Ausfall / When die Kurzformen erzeugt werden / Then sind sie byte-gleich zu vorher; mit Ausfall ändern sich ausschließlich `TH:`/`TH+:`, und Mail und Telegram-Langform bleiben wie vor dieser Änderung (Hinweiszeile aus #3879).
  - Test: gleiche Eingabe mit und ohne Ausfall; Kurzformen ohne Ausfall gleich dem Bestand, mit Ausfall nur an den Gewitter-Token verschieden; Mail und Langform sind mit und ohne den Zusatzschlüssel im Eintrag `+1` byte-gleich.

- **AC-7:** Given ein Bericht mit Ausfall / When die SMS erzeugt wird / Then bleibt sie bei höchstens 160 Zeichen mit unveränderter Kürzung, und ist Gewitter abgewählt, steht kein Hinweis.
  - Test: SMS mit vollem Wertesatz und Ausfall ≤ 160 Zeichen; Kürzungsreihenfolge wie ohne Ausfall; Trip ohne Gewitter-Metrik enthält kein `TH`.

- **AC-8:** Given eine auf Staging erzeugte bzw. echt zugestellte Kurzform mit Ausfall / When der Kanal-Validator (`.claude/hooks/kanal_validator.py`) sie prüft / Then besteht sie; der längste Wert hinter dem Kürzel `TH:` (`M@14(H@16)+HL?`, 14 Zeichen) passt genau in die Wertlänge.
  - Test: Staging-Lauf mit erzwungenem Gewitterausfall, Validator Exit 0; Messung des längsten Werts gegen `_MAX_WERT`.

## Test Plan

### Automated Tests (TDD RED)

- [ ] AC-1 bis AC-7: Kern-Tests über die echten Formatter (`build_token_line`, `SMSTripFormatter`, `orte_forecast`), keine Mocks; zuerst rot (heute `TH:-`), dann grün.
- [ ] Bestandstests `test_ac8_*` auf neues Soll; `test_scheduler_has_no_output_imports` bleibt grün.
- [ ] Renderer-Commit-Gate: Modus-Matrix-Test (Mail unverändert) und Validator frisch grün.
- [ ] AC-8: Staging-Nachweis mit Kanal-Validator.

## Definition of Done

- [ ] AC-1 bis AC-7 durch Kern-Tests belegt (zuerst rot, dann grün), Adversary mit Mutations-Gegenprobe ohne offenen Befund.
- [ ] AC-8 auf Staging belegt, Auslieferung nach Produktion mit Selbsttest Exit 0.
- [ ] `sms_format.md` beschreibt die neue Form, AC-8 in `fix_3879_dwd_totalausfall.md` verweist auf diese Spec.
- [ ] Nachweise als Kommentar in #3888, Issue geschlossen.

## Known Limitations

- Die Markierung der Reihe „Nacht am Ziel" (`night_weather`) wird wie in der Mail nicht ausgewertet; Kurz- und Langform bleiben gleich.
- Gewitter abgewählt: kein Hinweis (PO bewusst in Kauf genommen).
- Nebenbefund: Die Mail kennzeichnet fehlende Gewitterdaten der Folge-Etappe nicht, die Kurzform künftig schon.
- Die Legende `?` = „keine Daten" bleibt unverändert; Vigilance-Token mit gleichem Symbol (`X?`, #1349) sind nicht betroffen.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** ADR-0095 (Kanal-Parität) wird erfüllt, ADR-0104 (Token nie übersetzen) und ADR-0125 (Orte-SMS) bleiben gültig; es kippt keine Entscheidung.

## Changelog

- 2026-12-17: Initial spec created (Entwurf, zur Freigabe)
