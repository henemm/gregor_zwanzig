# Context: ausblick-blitzpotenzial-icon-eu (#3908)

## Request Summary
Hinter der Reichweite der Primärquelle soll das Blitzpotenzial aus ICON-EU kommen, sodass alle drei Ausblickstage in Trip und Orte darauf beruhen. Kein Hinweis im Bericht (Muster ADR-0141). PO-Entscheidung 2026-12-17 (#3903).

## Messungen 18.12.2026 (diese Sitzung)

### 1. Heutige Reichweite ist kürzer als im Issue angenommen
Alle drei Gewitterquellen deckeln die Offsets auf 24 je Abruf (`FORECAST_HOURS = range(1, 25)` + `min(ceil(spanne), FORECAST_HOURS[-1])` in `_thunder_offsets`: `dwd.py:219-230`, `dwd_eu.py:194-206`, `meteofrance.py:416-434`). `THUNDER_MAX_TIMESTEP` (48/48/51) greift erst danach.
Probe (Live-DWD, 96-h-Fenster ab jetzt): `eu_direct` 24 von 96 Stunden gefüllt, `de_direct` 24 von 96.
- **Orte:** EINE Reihe je Ort über ~96–120 h (`comparison_engine.compare_fetch_window`, `COMPARE_FORECAST_HOURS = 96`), `enrich_thunder` einmal je Reihe → Blitzpotenzial nur die ersten 24 h ab jetzt. Ausblickstage 1–3 heute OHNE Blitzpotenzial.
- **Trip:** eine Reihe je Segment (`segment_weather.py:261`), Basis = Segmentbeginn → 24-Cap stört nicht, aber Lauf-Reichweite 48/48/51 h → Etappen ab ca. +44 h ohne Blitzpotenzial.
Probe ohne 24-Cap: `de_direct` bis +44 h ab jetzt (lpi, lpi_max, cin_ml), 5,2 s; `eu_direct` bis +41 h, 5,5 s.

### 2. ICON-EU `LPI_CON_MAX` jenseits +48 h (GRIB-Abschnitt 4, Template 4.8, Lauf 2026-12-18 06Z)
- Dateien: 000..078 stündlich, dann 081..120 dreistündlich (Hauptläufe 00/06/12/18). Läufe 03/09/15/21 nur bis 051 (Liste 09Z geprüft).
- Statistik ist immer Maximum (stat. Prozess 2), aber das Fenster wächst:
  - +1..+48: je 60 min (Fenster [H-1, H]).
  - +49..+72: laufendes Maximum seit der letzten Dreierstunde (49: 48–49, 50: 48–50, 51: 48–51, 52: 51–52 …).
  - +73..+78: laufendes Maximum seit 72 (77: 72–77, 78: 72–78).
  - +81..+120: Dateien nur alle 3 h, Fenster seit der letzten Sechserstunde (81: 78–81, 84: 78–84).
- Folge: ab +49 überschätzt der Stundenwert höchstens rückwärts (Gewitter früher im selben Fenster), nie unterschätzt. Ab +78 zusätzlich bis 2 h vorwärts, wenn man die nächste Datei ≥ H nimmt.
- Kommentar an `dwd_eu.THUNDER_MAX_TIMESTEP` („darüber nur noch dreistündig“) ist falsch; Kommentar im Modul-Docstring „MAXIMUM über die letzten 60 Minuten“ gilt nur bis +48.

### 3. Schwellenleiter
`_schwellen_fuer_reihe` (`thunder_enrichment.py:~300`) wählt EINE LPI-Leiter je Reihe nach liefernder Quelle (ADR-0065): `de_direct`→DE_ALPEN (1/30/50), `eu_direct`→EU_REST (7.14/23.81/86.16), `fr_direct`→None (AROME liefert Blitzdichte). ICON-EU-Werte in einer DE- oder FR-Reihe würden heute mit der falschen bzw. keiner Leiter bewertet. Muster für Leiter je Stunde: `_fusioniere_reihe` mit `meta.extension_cape_hours` (#3901, ADR-0141 Punkt 5).

### 4. CIN
Fehlende CIN deckelt die CAPE-Stufe auf „leicht“ (`metric_format._gedaempft_durch_cin`). Jenseits der Gewitterquelle fehlt CIN heute; das bleibt außerhalb dieses Issues (nur Blitzpotenzial gefordert).

## Related Files
| File | Relevance |
|------|-----------|
| `src/providers/dwd_eu.py` | ICON-EU-Abruf: Laufwahl, Timestep-Grenze 48, 24-Cap, Budget 25 s, kein Datei-Cache |
| `src/providers/thunder_enrichment.py` | gemeinsamer Anschluss: Primärquelle, Vertretung, Zusatzquellen, Fusion, Leiter je Reihe |
| `src/providers/dwd.py` | ICON-D2: 24-Cap, Max-Timestep 48, Punkt-Fenster-Cache, Budget 150 s |
| `src/providers/meteofrance.py` | AROME: 24-Cap, Max-Timestep 51, Budget 45 s |
| `src/providers/thunder_routing.py` | Gebiet → Quelle, Vertretung `_VERTRETUNG` |
| `src/app/model_registry.py` | `LPI_THRESHOLDS_JKG`, `lpi_schluessel_fuer_quelle` |
| `src/app/models.py` | `ForecastMeta.extension_cape_hours` (Vorbild für Herkunft je Stunde) |
| `src/services/comparison_engine.py` | Orte-Fenster 96 h, Ausblickstage aus derselben Reihe |
| `src/services/trip_report_scheduler.py` | Trip-Ausblick: je künftige Etappe eigene Segmentabrufe |
| `src/services/weather_metrics.py:666` | Tageswert = Maximum der Stundenstufen |

## Existing Patterns
- ADR-0141 / #3901: Modellende ist kein Ausfall, Ergänzung still, Herkunft in eigenen Meta-Feldern, Leiter folgt der Stunde.
- ADR-0065: LPI-Leiter folgt der liefernden Quelle.
- ADR-0047: Vertretung nur bei echtem Ausfall (fallback_* + Hinweis) — hier gerade NICHT verwenden.
- ADR-0140/#3909: Lücke nur bei Abruffehler/Budget-Ende, nie bei Reichweite.

## Dependencies
- Upstream: opendata.dwd.de ICON-EU-Ablage (neue Struktur seit #3878), `dwd_icon_gitter`.
- Downstream: Fusion `thunder_level_from_signals`, Tagesmaximum, Trip-/Orte-Ausblick in allen vier Kanälen, Gewitter-Alarme (lesen dieselben Stufen).

## Existing Specs
- `docs/specs/modules/feat_1457_s2c_icon_eu_luekenfueller.md`
- `docs/specs/modules/orte_ausblick_tagesfenster_vollstaendig.md` (#3901)

## Risks & Considerations
- Laufzeit: Abrufzahl je Ort steigt (heute 24 Stunden × Parameter). Budget ICON-EU 25 s; EU hat keinen Datei-Cache über Orte hinweg.
- Falsche Leiter, wenn Herkunft je Stunde nicht vermerkt wird (DE/FR-Reihen).
- Änderungsalarme: mehr belegte Stunden können Stufen auf Tag 2/3 ändern (gewollt), aber auch beim Wechsel Lauf→Hauptlauf springen.
- Cache (600 s, Fenster-Abdeckung) hält angereicherte Reihen: unkritisch.

## Analysis

### Type
Bug (Lücke im Blitzpotenzial der Ausblickstage), Umsetzung als kleine Erweiterung des gemeinsamen Gewitter-Anschlusses.

### Problem in zwei Sätzen
Das Blitzpotenzial endet heute je Abruf nach 24 Offsets (Orte: 24 h ab jetzt) bzw. an der Laufreichweite 48/48/51 h (Trip-Etappen ab ca. +44 h); dahinter beruht `Gewitter` nur auf Wettercode und CAPE. ICON-EU-Hauptläufe liefern `LPI_CON_MAX` bis +120 h, werden aber weder abgerufen noch mit der passenden Leiter bewertet.

### Bewertete Varianten (Plan-Agent, Zahlen hochgerechnet aus 0,085 s/Datei)
| Var. | Ansatz | Dateien je Ort (nur lpi) | Zeit | App-LoC / Dateien | Risiko |
|---|---|---|---|---|---|
| **A (=C')** | Verlängerung im gemeinsamen Anschluss: ICON-EU nur für den „Schwanz“ hinter der letzten von der Primärquelle belegten Stunde, Herkunft je Stunde, Leiter je Stunde | Orte 96 h: ~37 (+25..48 stündlich, 51..78 je 3 h, 84/90/96 je 6 h); Trip-Segment ≤ 24 | ~3–3,5 s | ~200 / 4 | mittel |
| B | `eu_direct` als additive Zusatzquelle im Routing | 96 (4 Param.), nur bis +24 | 8 s | ~100 | hoch: überschreibt Primärwerte, keine Herkunft je Stunde — verworfen |
| C | zusätzlich Primärquellen über 24 h öffnen (D2 bis 48, AROME bis 51) | D2 ~97 statt 49, AROME 51 statt 24, plus A | D2 verdoppelt im 150-s-Budget | A + ~80 / 7+ | hoch, Limit gesprengt |

### Empfehlung: Variante A
- **Schwanz aus gelieferten Daten**, nicht rechnerisch: alle Stunden hinter der letzten Stunde mit Leitfeld-Wert (`_LEITFELDER`) oder `thunder_gap`. 0,0 zählt als belegt; Maske/NaN mitten in der Reihe bleibt unberührt (ADR-0140/0141). Hat die Primärquelle nichts geliefert (Trip-Etappe ab +44 h), ist die ganze Reihe Schwanz.
- **Kein Vertretungsweg:** keine `fallback_*`-Meta, kein Hinweis (ADR-0047 bleibt für echte Ausfälle). Bei `thunder_unavailable` keine Verlängerung (Vertretung läuft schon). Journal über `PATH_THUNDER_ADDITIVE`.
- **Quellenname aus `thunder_routing`** (neue Funktion, z. B. `thunder_verlaengerung_for`), weil der Anschluss keinen Providernamen tragen darf (Wächter #1457 S2b AC-8). Für `eu_direct`-Reihen ist die Primärquelle selbst ICON-EU: dort wird stattdessen die eigene Reichweite geöffnet (gleicher Abrufweg).
- **Provider:** neuer Abruf nur `lpi_con_max` für gegebene Offsets; Lauf = jüngster Hauptlauf (00/06/12/18) ≤ jetzt − 6 h, Rückfall auf den vorigen Hauptlauf bei 404. Dateiwahl je Ziel-ttt: ≤ 48 Datei ttt; 49..78 nächstes Vielfaches von 3; 79..120 nächstes Vielfaches von 6; > 120 → Reichweite (`None`, keine Lücke). Fensterwert gilt für jede Stunde seines Fensters (Tagesmaximum korrekt, Stundenwert höchstens zu früh).
- **Herkunft je Stunde:** `ForecastMeta.extension_lpi_hours` (Muster `extension_cape_hours`); `_fusioniere_reihe` nutzt für diese Stunden die Leiter von `eu_direct` (EU_REST), auch in DE- und FR-Reihen.
- **Budget:** eigenes Budget der Verlängerung (~40 s, hergeleitet: ~41 Dateien × 0,85 s + Retry-Puffer), Primärbudgets unberührt. Offsets aufsteigend; Budget-Ende trifft nur die hintersten Stunden und wird `thunder_gap` (ADR-0140, sichtbar als `?`).
- **Kommentare korrigieren:** `dwd_eu.THUNDER_MAX_TIMESTEP` („darüber nur noch dreistündig“) und Modul-Docstring („Maximum über 60 Minuten“ gilt nur bis +48).

### Alternative und welche Entscheidung sie kippen würde
C (Primärquellen D2/AROME bis 48/51 h öffnen, ICON-EU erst dahinter) ist für Tag 1–2 fachlich feiner (höhere Auflösung). Kippt kein ADR, aber die hergeleiteten Zeitbudgets von `dwd.py` (150 s) und `meteofrance.py` (45 s) und den 24-Offset-Deckel. Als Folge-Issue nach A möglich; A bleibt dahinter als Anschluss, die Leiter je Stunde fängt die Naht ab.

### Scope
- Dateien: `src/providers/dwd_eu.py`, `src/providers/thunder_routing.py`, `src/app/models.py`, `src/providers/thunder_enrichment.py` (4 Dateien, ~200 LoC App-Code). Eine Änderung, kein Split: die Provider-Hälfte allein hätte keine Nutzerwirkung. Bei Überschreitung von 250 LoC wird geteilt.
- Tests, die den 24-h-Deckel/Budget von `dwd_eu` festnageln, prüfen: `tests/tdd/test_dwd_eu_thunder_time_budget.py`, `tests/tdd/test_thunder_budget_and_failsoft.py`; Vorlage für Herkunft je Stunde: `tests/tdd/test_3901_modellende_ergaenzung.py`.
- ADR: neues ADR „Blitzpotenzial hinter der Primärquelle still aus ICON-EU“ (ergänzt ADR-0141/0065, kippt nichts).

### Risiken
- Laufzeit: ~37–41 zusätzliche Dateien je Ort seriell; Live-Messung vor Spec-Zahlen. Optionaler Roh-Datei-Cache (URL→Bytes, 600 s) erst nach Messung.
- Änderungsalarme: einmaliger Stufensprung auf Tag 2/3 beim Ausrollen (gewollt). Laufwechsel-Flattern durch Hauptlauf-Takt (6 h) halbiert.
- UTC-3/6-h-Fenster an lokaler Tagesgrenze: 1–2 Randstunden können in den Vortag reichen (Max-Fenster) — gegen `orte_ausblick_tagesfenster_vollstaendig.md` prüfen.
- Snapshot-Pfad persistiert keine Meta; unkritisch, weil Fusion im selben Aufruf läuft (Wächter-Test).
- Orte außerhalb des ICON-EU-Gitters: erster Abruf liefert Masken-`None` → keine Folgeabrufe, unverändert.

### Testansatz
Reine Funktionen (Dateiwahl je ttt, Hauptlaufwahl, Schwanzbestimmung auf echten Reihen, Leiter je Stunde: 30 J/kg → DE_ALPEN „hoch“, EU_REST „mittel“), Wächter (keine `fallback_*`/`thunder_unavailable`, kein Providername im Anschluss), Live-Probe (Berlin/Paris/Garmisch 96 h ≥ 90 % belegt, Wert +84 = Punktwert Datei 84, Tokio unverändert, Trip-Segment ab +60 h belegt) und Staging-Nachweis Orte- und Trip-Mail.
