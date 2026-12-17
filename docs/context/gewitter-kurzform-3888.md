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
