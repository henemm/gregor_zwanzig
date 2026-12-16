# Context: DWD-Totalausfall als Ausfall erkennen (#3879)

## Request Summary
Fällt die DWD-Gewitterquelle komplett aus, bucht Gregor „ok, kein Gewitter": keine Ersatzquelle, kein Hinweis, kein Betriebssignal. Danach gilt: Ausfall erkannt, Ersatzquelle springt ein, Bericht nennt es, andauernder Ausfall wird im Betrieb sichtbar.

## Related Files
| Datei | Rolle |
|---|---|
| `src/providers/dwd.py` (`_thunder_point`, `_thunder_lade`, `fetch_thunder_signals_named`) | `de_direct`; zählt `versucht` je Lauf-Kandidat, `fehlgeschlagen` beim 404-Rückfall nicht |
| `src/providers/dwd_eu.py` (`_thunder_point`, `fetch_thunder_signals_named`) | `eu_direct`; zählt gar nicht, meldet nie einen Ausfall (ADR-0047 Entscheidung 1) |
| `src/providers/meteofrance.py` (`_fetch_coverage_signals_multi`) | `fr_direct`; gleiches Zählmuster wie `dwd.py`, dazu Budget-Ausstieg ohne Prüfung |
| `src/providers/thunder_enrichment.py` (`_fetch_primaerquelle`, `enrich_thunder`) | EIN Anschluss: Vertretung, Journalzeile `thunder`, Meta-Markierung |
| `src/providers/enrichment_health.py` | Schreibweg `enrichment_calls.jsonl` |
| `src/app/models.py` `ForecastMeta` | `fallback_*`-Felder |
| `src/output/renderers/fallback_notice.py` | Hinweistexte für Mail (HTML/Plain/Kompakt), Telegram, Orte-Bericht |
| `internal/scheduler/enrichment_health.go` | Aggregat je Pfad für `/api/scheduler/status` |
| `henemm-infra/scripts/check-gregor20.sh` Abschnitt 2e-e | Betriebsalarm nach 48 h ohne `ok`, läuft generisch über alle Pfade |

## Existing Patterns
- `ThunderSourceUnavailableError` → `thunder_vertretung_for` (de/fr → eu, eu → keine).
- Hinweiszeile nur aus `fallback_notice.py`, Wortlaut im Katalog de/en. SMS und Telegram-Kurzform tragen keinen Herkunftshinweis (Spec #1492 S2b AC-7).
- Go-Aggregator und Betriebsprüfung gruppieren frei nach `path`.

## Existing Specs / ADR
ADR-0047 (Vertretung), ADR-0018 (nicht kaschieren), ADR-0138 (neue Ablage), `feat_1492_s2a_thunder_vertretung.md`, `feat_1492_s2b_fallback_sichtbarkeit.md`.

## Risks & Considerations
- `eu_direct` liegt beim selben Dienst wie `de_direct`: beim Ausfall vom Dezember waren beide tot. Ohne Ausfallmeldung von `eu_direct` ginge die Ersatzquelle still als „ok" durch.
- Pfad `thunder` mischt alle Gebiete: ein Erfolg in Frankreich verdeckt den DWD-Ausfall. Fenster jenseits des Modellhorizonts (kein einziger Abruf) buchen ebenfalls `ok`.
- Selten befragte Quellen: ein einzelner Fehlversuch ohne Erfolg in den letzten 48 h löst heute schon Alarm aus.
- Parallel: #3877 ändert `openmeteo.py`/`fixture.py`, keine Überschneidung.

## Vorarbeit für die Analyse (am Code gelesen, noch nicht nachgestellt)
**Ursache:** `dwd.py:_thunder_point` erhöht `versucht` je Lauf-Kandidat; beim 404-Rückfall steigt `fehlgeschlagen` nicht. Drei 404-Läufe ergeben die Differenz 2, `fehlgeschlagen == versucht` wird nie wahr. `meteofrance.py` hat dasselbe Muster. `dwd_eu.py` zählt nicht.

**Vorschlag**
1. `dwd.py`/`dwd_eu.py`: eigenes Merkmal `geliefert` (lesbares Fenster oder Cache-Treffer). Ausfall = mindestens ein endgültiger Fehlschlag und nichts geliefert. Unlesbare Datei (`_decode_window` = None) zählt als Fehlschlag, nicht als Lieferung. Ort außerhalb des Gitters (Füllwert) bleibt gültige Antwort. `bestaetigt` nicht umdeuten (steuert den parallelen Abruf).
2. `eu_direct` wirft künftig `ThunderSourceUnavailableError`. Das ändert ADR-0047 Entscheidung 1, also ADR-0140 (0139 gehört #3877).
3. `meteofrance.py`: gleiche Regel. Offen: Budget-Ausstieg ohne eine einzige Antwort (hängender Dienst) ebenfalls als Ausfall werten; weicht von Spec S2a Known Limitations 1 ab, gehört dann in ADR-0140. Cache-Treffer zählt dort laut Test nicht als Versuch (`test_meteofrance_zwischenspeicher_treffer_zaehlt_nicht_als_versuch`).
4. `thunder_enrichment.py`: Vertretung wirft oder füllt null Werte: `unavailable` statt `ok` und neue Markierung `ForecastMeta.thunder_unavailable` (bool). Primärquelle gültig, aber leer: bleibt `ok` ohne Hinweis.
5. Hinweistext (Katalog de/en, nur über `fallback_notice.py`): „Gewitterdaten fehlen: Quelle nicht erreichbar, Einschätzung nur aus der Grundvorhersage“ / „Thunderstorm data missing: source unreachable, assessment based on the general forecast only“. `select_fallback_meta` darf den Hinweis nicht verlieren, wenn ein früheres Segment eine andere Markierung trägt. SMS/Telegram-Kurzform bleiben ohne Hinweis (S2b AC-7).
6. Betrieb: je Quelle eigener Journalpfad (`thunder_de_direct`, `thunder_eu_direct`, `thunder_fr_direct`), geschrieben vom Anbieter: geliefert = `ok`, Ausfall = `unavailable`, kein Abruf = keine Zeile. `check-gregor20.sh` läuft generisch über alle Pfade, 48 h. Gegen Fehlalarm bei selten befragten Quellen: Go-Feld `failing_since` (ältester Fehlversuch nach dem letzten Erfolg), das Skript in `henemm-infra` wertet es aus (eigenes Issue dort, Test `tests/test_check_gregor20_enrichment_health.py`).

**Alternative:** nur den Zähler beim Rückfall mit erhöhen. Kleiner, aber `eu_direct` bliebe stumm (beide DWD-Quellen tot = Dezemberfall), und ein Fenster am Horizont mit fehlendem jüngsten Lauf gälte fälschlich als Ausfall.

**Umfang:** rund 8 kleine Code-Dateien, geschätzt 150 Zeilen App-Code; über der Grenze von 4 bis 5 Dateien, durch den Auftrag (Erkennung, Hinweis, Betrieb) vorgegeben.

**Auftrag der Leitung:** eigener Worktree, Server-Checkout nicht anfassen. Nach Abschluss Ergebnis an Leitung wAQ (Gregor Dirigent, Agent `gzleitung`) melden und den eigenen herdr-Bereich schließen.
