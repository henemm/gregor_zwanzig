# Context: gewitter-kurzform-3888 (#3888)

## Request Summary
Fehlen Gewitterdaten (`ForecastMeta.thunder_unavailable`, #3879), zeigen SMS, Premium-SMS und Telegram-Kurzform das am Gewitter-Token. PO-Entscheidung 2026-12-17 (Kommentar in #3888): `TH:?` statt `TH:-`, gefundener Wert behält sich und bekommt `?` angehängt (`TH:M@14(H@16)?`). Verworfen: eigenes Zeichen `TH?` am Ende.

## Related Files
| File | Relevance |
|------|-----------|
| `src/output/tokens/builder.py` | `_mk_metric`, `_gap_or`: Wert/`-`/`?` je Token (`TH:`, `TH+:`) |
| `src/output/tokens/dto.py` | `DailyForecast`: neues Merkmal je Tag |
| `src/output/renderers/sms_trip.py` | Segmente → `today`; `thunder_forecast["+1"]` → `tomorrow`; ein Formatter für alle drei Trip-Kurzformen |
| `src/output/renderers/orte_sms.py` | `orte_forecast`: je Ort aus `loc.forecast_meta` |
| `src/services/trip_report_scheduler.py` | Trendzeile/Fallback-Abruf → `thunder_forecast["+1"]`, Merkmal der nächsten Etappe fehlt dort heute |
| `src/output/renderers/fallback_notice.py` | `select_fallback_meta`: einzige Auswahlregel des Hinweises |
| `tests/unit/test_gewitterausfall_hinweis_im_bericht.py` | AC-8 von #3879 schreibt „ohne Hinweis“ fest, wird abgelöst |

## Existing Patterns
- `?` = Datenlücke (#1328, #1482), gefundene Werte werden dort nie überschrieben.
- `X?` = amtliche Warnungen nicht abrufbar (#1349), eigener Marker am Ende.

## Existing Specs
- `docs/reference/sms_format.md` §3.2, §4; `fix_3879_dwd_totalausfall.md` AC-8; `feat_1492_s2b_fallback_sichtbarkeit.md` AC-7.
- ADR-0095 (Kanal-Parität), ADR-0104 (Token nie übersetzen), ADR-0125 (Orte-SMS).

## Risks & Considerations
- Normalfall muss byte-gleich bleiben; nur der Gewitterwert darf sich ändern, nicht `R`/`W`/…
- Ein Zeichen mehr je Wert: Kürzung auf 160/153 läuft unverändert über die Listenzeilen.
- Orte-SMS: nur der betroffene Ort wird gekennzeichnet.

## Vorarbeit für die Analyse
- `TH:` heute: Merkmal über dieselbe Auswahl wie die Mail (`select_fallback_meta(segments)`), damit Kurz- und Langform nie auseinanderlaufen. Die Reihe „Nacht am Ziel“ (`night_weather`) liefert ebenfalls Fensterpunkte, die Mail wertet ihre Markierung nicht aus: in der Analyse entscheiden oder als Grenze notieren.
- `TH+:`: Merkmal muss über `_build_stage_trend` (Zeile aus `seg_weather`) → `_thunder_entry_from_trend_row` und über den Ersatzweg `_build_thunder_forecast` in den Eintrag `"+1"`. Mail-Renderer lesen den Eintrag mit `date`/`text`, ein Zusatzschlüssel stört nicht.
- Anhängen nach dem Hagel-Suffix (`TH:H@14+HL?`); aus `-` wird `?`, nie `-?` oder `??`.
- Noch zu prüfen: eigene Token-Wege in `validator_render_service.py` (460, 647), Leser der Token-Werte (`placements_view_service.py`), Legende `?` = „keine Daten“ (`KUERZEL`/`CODES`).
- Messskript für die Muster: `build_token_line` mit Musterwerten, 118/128 Zeichen (heute/gewählt).

## Analysis

### Type
Feature (löst AC-8 aus `fix_3879_dwd_totalausfall.md` ab). Kennzeichnung ist PO-entschieden (17.12.2026), nicht erneut fragen.

### Affected Files
| File | Change | Inhalt |
|------|--------|--------|
| `src/output/tokens/dto.py` | MODIFY | `DailyForecast.thunder_unavailable: bool = False` |
| `src/output/tokens/builder.py` | MODIFY | nur bei `TH:`/`TH+:`: `-` → `?`; gefundener Wert + Hagel-Suffix + `?`; nie `-?`/`??` |
| `src/output/renderers/sms_trip.py` | MODIFY | `today` über `select_fallback_meta(segments)`, `tomorrow` aus `thunder_forecast["+1"]` |
| `src/output/renderers/orte_sms.py` | MODIFY | je Ort aus `loc.forecast_meta` |
| `src/services/trip_report_scheduler.py` | MODIFY | Merkmal in die Trendzeile (`_build_stage_trend`) und in beide Wege zum Eintrag `+1`/`+2` |
| `tests/unit/test_gewitterausfall_hinweis_im_bericht.py` | MODIFY | AC-8-Tests auf neues Soll |
| `docs/reference/sms_format.md`, `fix_3879…md` | MODIFY | Format §3.2/§4, Verweis „abgelöst“ |

5 App-Dateien, ca. 40 bis 60 Zeilen App-Code. Risiko niedrig.

### Technical Approach
- Alle drei Trip-Kurzformen laufen über `SMSTripFormatter.format_sms`, Orte-SMS und Orte-Telegram-Kurzform über `orte_forecast`, beide über `build_token_line`: eine Regel im Baukasten reicht.
- Eigenes Merkmal statt `has_data_gap`: das würde auch `R`, `W` usw. auf `?` setzen und gefundene Gewitterwerte nicht kennzeichnen.
- `TH:`: dieselbe Auswahl wie die Mail (`select_fallback_meta`). Ein Ausfall auf einem Teil der Etappe genügt.
- Ersatzweg `_build_thunder_forecast` mischt Segmente von +1 und +2: Merkmal nur von Segmenten, die Punkte am jeweiligen Tag beitragen.
- Der Scheduler darf nichts aus `output` importieren (`test_scheduler_has_no_output_imports`): Merkmal dort direkt aus `timeseries.meta` lesen.
- `orte_sms._fragezeichen` ändert nur `-`, also kein `??`.

### Alternative (verworfen)
`TH?` am Zeilenende (PO, 17.12.). ADR-0095 bleibt gültig und wird erfüllt, keine ADR kippt.

### Geprüft und unberührt
`validator_render_service.py` und `trip_result.py` (Musterwerte bzw. CLI ohne Meta), `placements_view_service.py` (Symbolpräfix), Legende `?` = „keine Daten“. In der Umsetzung prüfen: Obergrenze der Wertlänge in `.claude/hooks/kanal_validator.py:99` gegen `TH:M@14(H@16)+HL?`.

### Grenzen
- Die Markierung der Reihe „Nacht am Ziel“ wird wie in der Mail nicht ausgewertet (Kurz- und Langform bleiben gleich).
- Gewitter abgewählt: kein Hinweis (PO bewusst in Kauf genommen).
- Nebenbefund: Die Mail kennzeichnet fehlende Gewitterdaten der Folge-Etappe nicht, die Kurzform künftig schon.

### Open Questions
- keine

## Auflagen aus dem Auftrag der Leitung
- Im vorhandenen Worktree arbeiten, den Server-Checkout nicht anfassen.
- Keinen Volllauf starten, während ein anderer läuft (#3884, Sitzung wK1).
- Nach Abschluss das Ergebnis per `herdr agent prompt` an die Leitung (Agent `gzleitung`, wAQ) melden, danach den eigenen Bereich selbst schließen.
- Deploy-Alarme 124711 und 124739 sind laut Leitung erledigt, nichts nachholen.
- Wertlänge `TH:M@14(H@16)+HL?` = genau 14 Zeichen hinter dem Kürzel, passt in `_MAX_WERT` von `kanal_validator.py`.

## Nachtrag TDD RED (17.12.2026)
- Sechste Datei, von AC-8 verlangt, in der Spec nicht aufgeführt: `.claude/hooks/_kanal_parser.py`. Die Wertform `_STUFENWERT` kennt weder `M@14?` noch `?+HL` und meldet `TH:M@14(H@16)+HL?` als fremdes Kürzel; `_VALUE_GRAMMAR` (Leser `parse_sms_artig`) braucht dieselbe Erweiterung. `??`/`-?` bleiben ungültig.
- Rote Tests: `tests/unit/test_gewitterausfall_kurzform.py`, `test_ac8_*` in `test_gewitterausfall_hinweis_im_bericht.py` (40 rot).
