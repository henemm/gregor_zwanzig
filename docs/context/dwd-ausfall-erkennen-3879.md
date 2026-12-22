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

## Analysis

**Art:** Bugfix. **Stand:** nachgestellt am 2026-12-16 (alle Dateien antworten 404, nur der HTTP-Transport ersetzt).

### Nachstellung
| Quelle | Abrufe | Ergebnis heute |
|---|---|---|
| `de_direct` | 57 × 404 | kein Ausfall gemeldet, 0 Werte |
| `eu_direct` | 26 × 404 | kein Ausfall gemeldet, 0 Werte |
| `fr_direct` | 8 × 404 | kein Ausfall gemeldet, 0 Werte |
| `enrich_thunder` (Alpen) | | Meta leer, Journal `thunder: ok` |

### Ursachen (belegt)
1. `dwd.py:_thunder_point` und `meteofrance.py:_fetch_coverage_signals_multi`: der 404-Rückfall erhöht nur `versucht`; `fehlgeschlagen == versucht` wird nach einem Rückfall nie wahr.
2. `dwd_eu.py` meldet nie einen Ausfall (ADR-0047 Entscheidung 1). Beide DWD-Quellen liegen beim selben Dienst, der Ausfall vom Dezember traf beide.
3. `meteofrance.py`, Budget-Ausstiege: `return ergebnis` ohne Ausfallprüfung. `_request_once` läuft mit der ganzen Restzeit, ein hängender Dienst verbraucht also mit EINEM Abruf das Budget und wird als leere Antwort gebucht.
4. `thunder_enrichment.py:_fetch_primaerquelle`: liefert die Vertretung keine Werte, wird `ok` gebucht; ohne jede Quelle erfährt der Bericht nichts.
5. Pfad `thunder` mischt alle Gebiete: ein Erfolg in Frankreich hält `last_success_at` frisch und verdeckt den DWD-Ausfall.

### Technischer Ansatz (Empfehlung)
1. **Ausfallregel, in allen drei Anbietern gleich:** mindestens ein endgültiger Fehlschlag und keine einzige gelieferte Antwort ⇒ `ThunderSourceUnavailableError`. Der Rückfall auf einen älteren Lauf ist kein endgültiger Fehlschlag.
   - `dwd.py`: neues Merkmal `geliefert` (lesbares Fenster oder Cache-Treffer); unlesbare Datei = Fehlschlag. `bestaetigt` bleibt unverändert (steuert die Parallelität).
   - `dwd_eu.py`: gleiche Zählung neu; unlesbare Datei und Koordinatenfehler = Fehlschlag, Ort außerhalb des Gitters = gültige Antwort.
   - `meteofrance.py`: Bedingung `fehlgeschlagen > 0 and downloads == 0`, auch an den zwei Budget-Ausstiegen. Cache-Treffer zählt dort weiterhin weder als Versuch noch als Lieferung (bestehender Test). Beim Budget-Ausstieg innerhalb des Lauf-Rückfalls (nur 404, kein endgültiger Fehlschlag) gilt der abgebrochene Versuch als Fehlschlag.
   - Budget zu Ende, bevor überhaupt abgefragt wurde: kein Ausfall.
2. **`thunder_enrichment.py`:** Primärquelle ausgefallen und Vertretung fehlt, fällt selbst aus oder liefert keinen Wert ⇒ Journal `unavailable` und `ForecastMeta.thunder_unavailable = True`. Primärquelle gültig, aber leer ⇒ weiterhin `ok`, kein Hinweis. Der äußere Fang setzt die Markierung ebenfalls.
3. **Journal je Quelle** (`thunder_<quelle>`), geschrieben im gemeinsamen Anschluss, nicht im Anbieter: mindestens ein Wert ungleich `None` ⇒ `ok`, Ausfall ⇒ `unavailable`, sonst keine Zeile (Fenster jenseits des Horizonts und Orte außerhalb des Gitters belegen nichts). So bleibt es bei EINER Beobachtungsstelle, und das Vorwärmen erzeugt keine Zeilen. Der Name wird aus der Quelle gebildet, der Anschluss bleibt quellenblind. Pfad `thunder` bleibt bestehen.
4. **Hinweis im Bericht** über `fallback_notice.py` (Katalog de/en), damit in Mail (HTML, Text, Kompakt), Telegram-Langform und Orte-Bericht. `select_fallback_meta` trägt `thunder_unavailable` eines späteren Segments mit. SMS und Telegram-Kurzform bleiben ohne Hinweis (S2b AC-7).
   - de: „Gewitterdaten fehlen: Quelle nicht erreichbar, Einschätzung nur aus der Grundvorhersage“
   - en: “Thunderstorm data missing: source unreachable, assessment based on the general forecast only”
5. **Betrieb:** Go-Feld `failing_since` je Pfad (ältester Fehlversuch nach dem letzten Erfolg). `check-gregor20.sh` meldet erst, wenn auch `failing_since` älter als 48 h ist; sonst löst ein einzelner Fehlversuch einer selten befragten Quelle Alarm aus. Kanal bleibt EXT. Eigenes Issue in `henemm-infra`, dort VOR dem Gregor-Deploy ausliefern (fehlt das Feld, gilt die heutige Regel).
6. **ADR-0140** ändert ADR-0047 Entscheidung 1 (`eu_direct` meldet Ausfälle; Ausfallregel „nichts geliefert“; Budget-Ausstieg).

### Alternative
Nur den Zähler beim Rückfall mit erhöhen. Kleiner, aber `eu_direct` bliebe stumm (der Dezemberfall bliebe unsichtbar), und der hängende Dienst bei Météo-France ebenso.

### Betroffene Dateien
| Datei | Art |
|---|---|
| `src/providers/dwd.py`, `dwd_eu.py`, `meteofrance.py` | MODIFY |
| `src/providers/thunder_enrichment.py`, `enrichment_health.py` | MODIFY |
| `src/app/models.py` | MODIFY (ein Feld) |
| `src/output/renderers/fallback_notice.py`, `src/i18n/messages/{de,en}/mail.json` | MODIFY |
| `internal/scheduler/enrichment_health.go` | MODIFY |
| `docs/adr/0140-*.md`, ADR-0047-Verweis, `docs/reference/api_contract.md` | CREATE/MODIFY |

Rund 150 Zeilen App-Code. Mehr Dateien als üblich, weil der Auftrag Erkennung, Hinweis und Betrieb umfasst.

### Risiken
- Bestehende Tests, die „wirft nie“ für `eu_direct` annehmen, müssen bewusst angepasst werden.
- Totalausfall kostet jetzt zusätzlich den Vertretungsabruf (bis 25 s, ADR-0047 Entscheidung 6 akzeptiert das).
- Renderer-Commit-Gate: Mail-Hinweis braucht Modus-Matrix-Test und Validator.
- Snapshot-Läufe tragen schon heute keine `fallback_*`-Angaben; unverändert.

### Offene Fragen
Keine.

### Gegenprüfung (unabhängig, 2026-12-16)
Ursachen 1 bis 5 bestätigt. Entscheidungen zu den Befunden:
- **Open-Meteo komplett tot, `de_direct`/`fr_direct` liefert die Grundvorhersage** (`bereits_befragt`): `de_direct` reichert dabei gar nicht an, `fr_direct` schluckt den Ausfall; Gewitterdaten fehlen still. Anderer Auslöser, Änderung läge in `openmeteo.py` (belegt durch #3877). Nicht in diesem Umfang, als Nebenbefund in #1199 erfasst; in der Spec als Known Limitation nennen.
- **Cache-Treffer bei `fr_direct`:** bleibt wie getestet (kein Beleg, dass der Dienst lebt). Wirft der Anbieter, liefert `eu_direct` das ganze Fenster. In ADR-0140 als Unterschied zu `de_direct` festhalten.
- **Unlesbare Datei bei `fr_direct`:** bleibt ausgenommen, Known Limitation.
- **`select_fallback_meta`** muss `thunder_unavailable` als eigene Auswahlbedingung kennen, auch wenn kein `fallback_*` gesetzt ist; `build_fallback_lines` bekommt einen eigenen Zweig, unabhängig von `fallback_model`.
- **Neuer Testfall:** Vertretung antwortet, liefert aber nur leere Werte ⇒ `unavailable` und Hinweis.
- Anzupassende Tests: `test_l2_kein_zweiter_abruf_wenn_eu_direct_keine_vertretung_hat`, AC-3 in den `test_dwd_eu_*`-Tests.
