# Context: dwd-warnungen-direkt (Issue #3842)

## Request Summary
Amtliche Warnungen für Deutschland künftig direkt vom DWD (Open Data, CAP) statt über den
MeteoAlarm-Feed `feeds-germany` beziehen. PO-Entscheidung 13.12.2026 in #3841 (Option „Beides“;
Alarmregel-Teil läuft separat in henemm-infra#666). Neues ADR Pflicht (ADR-0039 Folgepflicht 4),
ADR-0074 „Abgelöst für DE“. MeteoAlarm bleibt für alle anderen Länder.

## Anlass (Belege #3841)
- MeteoAlarm-DE: 12 MB, 18–45 s, am 12.12. nach #3833 9/14 Abrufe HTTP 500; Messung 13.12. 3/8 HTTP 500.
- Heute (13.12. 07:50 MEZ) gemessen vom iMac: MeteoAlarm-DE 12,06 MB in 32,2 s;
  DWD `DISTRICT_DWD_STAT/…_DISTRICT_DE.zip` 0,81 MB in 0,23 s, `…_MUL.zip` 4,0 MB in 0,8 s.

## Related Files
| Datei | Relevanz |
|---|---|
| `src/services/official_alerts/meteoalarm_feed.py` | heutiger DE-Weg (`MeteoAlarmFeedSource("DE")`, `_zone_for_point_de`, `DE_TIMEOUT`, Drift-Wächter `unknown_warncell`, Küstenpräfix 501) |
| `src/services/official_alerts/meteoalarm.py` | geteilter CAP-Mapper `_group_and_map_info_entries` (braucht `awareness_level`/`awareness_type`, filtert `AllClear`, Stufe < 2 verworfen, Typ 4 Nebel/7 Küste verworfen) |
| `src/services/official_alerts/dwd_zones.py` + `data/dwd_warngebiete_kreise.json` | Punkt → `WARNCELLID` (Kreise, ohne Küste 501…), bleibt unverändert nutzbar |
| `src/services/official_alerts/__init__.py` | Registrierung; DE nach AT, vor CH/DPC (Tie-Break „zuerst registriert gewinnt“) |
| `src/services/official_alerts/warn_egress.py` | `cached_fetch` (TTL 1800 s / 60 s, Journal `warn_service_calls.jsonl`, `mark_fetch_incomplete`/`mark_not_covered`) |
| `src/services/official_alerts/base.py` | Registry, `get_official_alerts_with_sources` (Pro-Quelle-Gesundheit, ADR-0090) |
| `src/output/renderers/alert/official_alerts.py` | Anzeigename je Quelle (`meteoalarm`/`meteoalarm_feed` → „MeteoAlarm“) |
| `src/app/egress_guard.py`, `internal/egress/inventory.go` | Host-Inventar: `opendata.dwd.de` = TEST_ACCESS (wegen Gewitter/Vorhersage), Warn-Hosts = BLOCKED (#1348) |
| `internal/scheduler/warn_service_health.go` | Journal-Aggregat je kanonischem Dienstnamen (Präfix vor `:`) → `check-gregor20.sh` Regel 2d |
| `docs/specs/modules/feat_1681_meteoalarm_de.md` | Spec des heutigen DE-Wegs |
| ADR-0016, 0039, 0041, 0074, 0090 | Warntyp, Feed-Weg, Zuständigkeitsmuster, DE-Raster, Entwarnung |

## DWD-Datenlage (Live-Messung 13.12.)
- Verzeichnis `opendata.dwd.de/weather/alerts/cap/`: `DISTRICT_DWD_STAT` (Kreise = dieselben
  WARNCELLIDs wie unsere Geometrie, 1xxxxxxxx/9xxxxxxxx), `COMMUNEUNION_*` (Gemeindeverbände,
  andere Zellen-IDs, passt NICHT zur eingecheckten Geometrie), je `_STAT` (Momentaufnahme) und `_DIFF`.
- `…LATEST…_DISTRICT_{DE,EN,ES,FR,MUL}.zip`: je Warnung eine CAP-1.2-XML; MUL = 8 Sprachblöcke wie MeteoAlarm.
- CAP-Inhalt: `event`, `severity` (Minor/Moderate/Severe/Extreme), `responseType`, `onset`/`expires`,
  `eventCode` `II` (DWD-Warn-ID) und `GROUP`, `area` mit `WARNCELLID` und `areaDesc`. **Keine**
  `awareness_level`/`awareness_type`-Parameter — die setzt MeteoAlarm selbst.
- Abbildung MeteoAlarm (aus dem DE-Feed abgeleitet): Stufe = DWD-Severity + 1
  (Minor→2 gelb, Moderate→3 orange, Severe→4 rot); Typ über das Ereignis: Wind → 1, Glätte/Schnee/
  Glatteis → 2, Gewitter → 3, Nebel → 4, Frost → 6, Böen/Starkwind (Küstenereignis II 11/12) → 7,
  Dauerregen → 10.
- Gleichzeitiger Vergleich gültiger Warnungen je (Warnzelle, Ereignis): MeteoAlarm 821, DWD 827,
  768 identisch; Rest = Zeitversatz der beiden Momentaufnahmen (Update mit neuem Beginn). MeteoAlarm
  führt zusätzlich abgelaufene Warnungen bis ~5,8 Tage und `AllClear`-Einträge.

## Existing Patterns
- Ein Abruf je Land in `warn_egress.cached_fetch`, Cache-Schlüssel = Land, Journal-Dienstname `meteoalarm_feed:DE`.
- Drei Zustände (ADR-0039 Folgepflicht 1): `mark_not_covered` / `mark_fetch_incomplete` / leere Liste.
- Drift-Wächter für unbekannte Zellen (außer Küste 501) ins Journal, kein Ausfall.
- CAP-XML-Sammelweg existiert schon (`meteoalarm._collect_cap_info_entries`).

## Dependencies
- Upstream: `dwd_zones`, `warn_egress`, CAP-Mapper, `zipfile` (Stdlib).
- Downstream: Briefing (Mail/Telegram/SMS/Premium-SMS), Alarm-Pfade Trip + Ortsvergleich, Entwarnung (ADR-0090),
  Go-Status `warn_service_health`, `check-gregor20.sh` Regel 2d (henemm-infra), Egress-Inventar Python + Go.

## Risks & Considerations
1. **Entwarnung/Gedächtnis (ADR-0090):** Gedächtnis-Einträge tragen den Registry-Namen der Quelle. Ein neuer
   Quellname für DE kann beim Umstieg Schein-Neumeldungen oder ausbleibende Entwarnungen erzeugen
   („Wechsel der besten Quelle ist nie eine Entwarnung“). Übergang muss geklärt werden.
2. **Staging-Abschottung:** Warn-Hosts sind auf Test/Staging BLOCKED (#1348). `opendata.dwd.de` ist dort aber
   TEST_ACCESS (Gewitter/Vorhersage). Ein hostbasiertes Inventar kann Pfade nicht trennen → Entscheidung nötig.
3. **Abbildung DWD → Stufe/Typ** muss deterministisch (Tabelle über `II`/`GROUP`/Severity) und gegen MeteoAlarm
   äquivalent sein; unbekannte II-Codes → Drift-Journal, nicht stilles Verwerfen. DWD-Sonderfälle: Vorabinformation
   (II 40–49/…?), Test-Warnungen, UV/Hitze (GROUP HEAT/UV), `status` ≠ Actual.
4. **ZIP-Parse-Fehler / leeres ZIP:** leeres ZIP ist „keine Warnung“, kaputtes ZIP „nicht abrufbar“.
5. **Journal/Monitor:** neuer Dienstname (z. B. `dwd_cap:DE`) → Go-Aggregat und `check-gregor20.sh` sehen ihn
   automatisch (kanonischer Präfix); Monitor-Check-Anpassung folgt in henemm-infra.
6. **Anzeige:** Renderer-Quellenname „MeteoAlarm“ → für DE künftig „DWD“ (Kundenwirkung, sichtbar).
7. **Äquivalenznachweis:** zeitgleiche Aufzeichnung beider Wege, als Kern-Test mit eingefrorenen Snapshots (Muster #2266).
8. #3836 (Raster-Abwägung DE) wird gegenstandslos → dort vermerken.

## Analysis

### Type
Feature (Bezugswechsel einer amtlichen Warnquelle, neues ADR).

### Befunde (gegen Code geprüft)
- Der MeteoAlarm-DE-Feed ist ein Durchreicher der DWD-CAP-MUL-Meldungen: gleiche `identifier`
  (`2.49.0.0.276.0.DWD.PVW…`), gleiches `areaDesc` („Kreis Garmisch-Partenkirchen“), gleiche
  DWD-Parameter (`eventCode II`/`GROUP`). MeteoAlarm ergänzt nur `awareness_level`/`awareness_type`.
- Warnungs-Identität `official_alert_state_key` (renderers/alert/official_alerts.py) = `dedup_id` >
  `region_label` > `label` + `hazard` + `valid_from` + `valid_to`; weder `OfficialAlert.source` noch
  Registry-Name. → Kein Schein-Neualarm beim Umstieg, **wenn** areaDesc, Gefahr und Zeitraum gleich
  abgebildet werden (Äquivalenztest Pflicht-AC).
- Anzeige-Label hängt an `OfficialAlert.source` (heute hart `"meteoalarm"` in
  `meteoalarm._group_and_map_info_entries`); `_SOURCE_LABELS["dwd"] = "DWD"` existiert schon.
- Entwarnungs-Gedächtnis (official_alert_allclear.py `_observe`) sucht `entry["source"]` (Registry-Name)
  in `q.sources`; fehlt er → `None` → still. Alt-Einträge `meteoalarm_feed` an DE-Punkten bekommen nach
  dem Umstieg bis zu ihrem planmäßigen Ablauf keine vorzeitige Entwarnung (still, nie falsch).
- Registry vereint heute IT/AT/DE unter `meteoalarm_feed` (ok = UND) → ein DE-Ausfall färbt die
  Gesundheit der anderen Länder (Bezug #3835); eigene Quelle `dwd_cap` trennt das.
- Egress: `opendata.dwd.de` ist bereits `TEST_ACCESS` (Python + Go, nur hostbasiert). #1348 blockte
  Warn-Hosts zur **Kontingent-Schonung**; DWD Open Data ist kontingentfrei (0,8 MB, 0,2 s).
- Journal: neuer Dienstname `dwd_cap:DE` → Go-Aggregat `dwd_cap` (Präfix vor `:`) automatisch;
  `meteoalarm_feed` bleibt durch die übrigen Länder aktiv (kein „stumm“-Effekt).

### Varianten
| Var | Ansatz | App-Dateien | App-LoC | Risiko |
|---|---|---|---|---|
| **V1** | neue Quelle `DwdCapSource` (eigene Datei, ZIP-Abruf, II/Severity-Tabelle, Drift), Mapper wiederverwendet mit `source`-Parameter, Registrierung statt `MeteoAlarmFeedSource("DE")` | 3 (neu `dwd_cap.py`, `meteoalarm.py`, `__init__.py`) | ~180–230 | mittel |
| V2 | V1 + Pfad-Regel im Egress-Wächter (Python+Go) | 5–6 | ~240–290 | Grenze überschritten, Eingriff in Sicherheitswächter ohne Kontingentgrund |
| V3 | DE-Zweig in `MeteoAlarmFeedSource` auf DWD-URL umbiegen, Name bleibt | 1 | ~150–200 | Gedächtnis bleibt, aber Anzeige „MeteoAlarm“ unwahr, zwei Formate in einer 735-Zeilen-Datei, Gesundheit weiter vermischt (#3835) |
| V4 | MeteoAlarm-DE als Fallback behalten | 4+ | ~280+ | Doppelquelle, ADR-0090-Mehrdeutigkeit, widerspricht PO-Entscheid |
| Alternative Quelle | `www.dwd.de/…/warnings.json` | – | – | kein Open-Data-Produkt, anderes Schema |

### Entscheidungen (Tech Lead)
- **V1.** Quelle `dwd_cap`, `OfficialAlert.source="dwd"` → Anzeige „DWD“ (wahrheitsgemäße Herkunft;
  Label existiert). Kippen würde das, wenn ADR-0039 („ein Feed für alle Länder“) als Architekturprinzip
  über die Zuverlässigkeit gestellt würde → dann V3.
- **Produkt `DISTRICT_DWD_STAT` … `LATEST_…_DISTRICT_MUL.zip`** (8 Sprachblöcke wie heute → `label_by_lang`
  äquivalent; Zellen = eingecheckte Kreis-Geometrie). COMMUNEUNION passt nicht zur Geometrie.
- **Abbildung als Regel-Tabelle** (kein Modell): Severity Minor→2, Moderate→3, Severe→4, Extreme→4;
  Typ über `eventCode II` (Tabelle aus echtem Live-Snapshot abgeleitet, nicht aus dem Kopf). Unbekannter
  II-Code → Drift-Journal, kein stilles Verwerfen. `status`≠Actual, `msgType` Cancel → verworfen bzw.
  Rückzug über Verschwinden (ADR-0090, zwei Läufe). Filter (Stufe<2, Typ 4/7, AllClear) bleiben im
  geteilten Mapper.
- **Drei Zustände:** Punkt außerhalb DE/ohne Zelle → `not_covered`; HTTP-/Netz-/ZIP-Fehler → `fetch_incomplete`
  („weiß nicht“); gültiges ZIP ohne Treffer → leere Liste.
- **Egress C2:** `opendata.dwd.de` bleibt TEST_ACCESS (Begründung im ADR: #1348-Zweck Kontingent entfällt);
  Kern-Tests strikt mit eingefrorenen Fixtures. Nebeneffekt: Staging zeigt DE-Warnungen wieder.
- **Gedächtnis-Übergang ohne Migration** (still bis Ablauf), per Test belegt; Migration/Alias würde
  Entwarnung über eine fremde Quelle erlauben.
- **Raster:** Standard `WARN_SUCCESS_TTL` 1800 s / 60 s, Standard-Frist; ADR-0074 „Abgelöst für DE“.
- **ADR-0137** (nächste freie Nummer) „DE-Warnungen direkt vom DWD“; Nachträge ADR-0039 (Folgepflicht 4),
  ADR-0074 Status, Spec feat_1681 Status.

### Schnitt
- **#3842 (dieser Workflow):** neue Quelle + Mapper-Parameter + Registrierung + ADR + Fixtures
  (eingefrorenes DWD-ZIP + zeitgleiche MeteoAlarm-DE-Aufnahme) + Äquivalenztest. 3 App-Dateien, ~200 LoC.
  Rücknahme = eine Registrierungszeile.
- **Folge-Issue #3843:** Rückbau des toten DE-Zweigs in `meteoalarm_feed.py` (DE_TIMEOUT, `_zone_for_point_de`,
  DE-Tests, DE-Fixture) nach einer Betriebswoche.
- Vermerke: #3836 (gegenstandslos mit #3842), #3835 (DE getrennt), henemm-infra#666 (neuer Dienst `dwd_cap`).

### Akzeptanz-Skizze (für die Spec)
1. Punkt in DE mit Warnung im DWD-ZIP → Warnung mit Stufe/Gefahr/Zeitraum/Region wie MeteoAlarm-DE heute.
2. Äquivalenz: für eingefrorene zeitgleiche Aufnahmen sind die Identitätsschlüssel je Warnzelle gleich (Abweichungen nur erklärte Klassen).
3. Drei Zustände getrennt (außerhalb DE / Abruf- oder ZIP-Fehler / leeres ZIP).
4. Unbekannter II-Code → Drift-Journal, keine Ausnahme.
5. Anzeige-Herkunft „DWD“ in allen vier Kanälen.
6. Umstieg erzeugt keinen Neualarm für laufende Warnungen und keine Schein-Entwarnung.
7. Journal-Dienstname `dwd_cap:DE`; MeteoAlarm-Feed Deutschland wird nicht mehr abgerufen.

### Risiko
Mittel: Kundenwirksamer Warnpfad; abgefangen durch Äquivalenztest auf echten zeitgleichen Daten und
Ein-Zeilen-Rücknahme.
