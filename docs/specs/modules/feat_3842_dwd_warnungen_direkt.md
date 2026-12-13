---
entity_id: feat_3842_dwd_warnungen_direkt
type: feature
created: 2026-12-13
updated: 2026-12-13
status: implemented
workflow: dwd-warnungen-direkt
supersedes: []
version: "1.0"
tags: [official-alerts, dwd, cap, germany, warn-egress, adr-0137, "#3842"]
---

<!-- Issue #3842. Anlass #3841 (PO-Entscheid 13.12.2026, Option "Beides"); Alarmregel-Teil laeuft separat in henemm-infra#666. Analyse-Grundlage: docs/context/dwd-warnungen-direkt.md. -->

# Amtliche Warnungen Deutschland direkt vom DWD (DwdCapSource)

## Approval

- [ ] Approved

## Purpose

Der MeteoAlarm-Feed Deutschland ist ein Durchreicher der DWD-Warnmeldungen, aber 12 MB gross, 18 bis 45 s langsam und lieferte zuletzt in 3 von 8 Abrufen HTTP 500; deutsche Warnungen fehlen dann in Briefings und Alarmen. Diese Spec bezieht die Warnungen fuer Deutschland direkt vom DWD Open Data (CAP-ZIP der Kreise, 4 MB, unter 1 s) ueber eine neue eigene Quelle `DwdCapSource` und nimmt `MeteoAlarmFeedSource("DE")` aus der Registrierung. Stufe, Gefahr, Zeitraum und Region bleiben aus Nutzersicht gleich; die Herkunftsangabe lautet jetzt wahrheitsgemaess „DWD“. Alle anderen Laender bleiben unveraendert bei MeteoAlarm.

## Source

- **File:** `src/services/official_alerts/dwd_cap.py` (CREATE)
- **Identifier:** `class DwdCapSource` (Registry-Name `dwd_cap`), Hilfsfunktionen fuer ZIP-Abruf/-Parsing, Stufen- und Typ-Tabelle

> **Schicht-Hinweis:** Ausschliesslich Python-Core (`src/services/official_alerts/`). Kein Go-, kein Frontend-Anteil. Go-Status (`internal/scheduler/warn_service_health.go`) liest den neuen Journal-Dienstnamen ohne Aenderung (kanonischer Praefix vor `:`).
>
> **Querschnitt:** Trip/Ortsvergleich-Teilung: nicht betroffen, beide nutzen dieselbe Registry (`get_official_alerts_with_sources`). Mandantentrennung: keine Nutzerdaten bewegt, der Abruf ist nutzeruebergreifend gecacht, kein `user_id`-Bezug. Kanaele: Alarm- und Briefing-Inhalt betroffen, alle vier Kanaele (E-Mail, Telegram, SMS, Premium-SMS) siehe AC-5 und AC-6.

## Scope

- **LoC:** ca. 200 App-Code (plus Tests und Fixtures)
- **Files:** 3 App-Dateien (`dwd_cap.py` neu, `meteoalarm.py`, `__init__.py`)
- **Effort:** medium (kundenwirksamer Warnpfad, abgesichert durch Aequivalenztest auf echten zeitgleichen Daten und Ein-Zeilen-Ruecknahme)

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/services/official_alerts/dwd_cap.py` | CREATE | `DwdCapSource` (`name == "dwd_cap"`, `covers()` ueber `dwd_zones.warncell_at`, `fetch()` mit drei Zustaenden), ZIP-Abruf ueber `warn_egress.cached_fetch`, CAP-XML-Parsing je ZIP-Eintrag, Severity- und Typ-Tabelle, Drift-Journal fuer unbekannte `II`-Codes und Zellen |
| `src/services/official_alerts/meteoalarm.py` | MODIFY | `_group_and_map_info_entries` bekommt Parameter `source` (Default `"meteoalarm"`, Verhalten fuer alle Bestandsaufrufer unveraendert) und setzt ihn in `OfficialAlert.source` |
| `src/services/official_alerts/__init__.py` | MODIFY | `register_official_alert_source(DwdCapSource())` ersetzt `MeteoAlarmFeedSource("DE")` an derselben Stelle (nach AT, vor CH/DPC), Kommentar zum Tie-Break aktualisiert, Export in `__all__` |
| `tests/tdd/test_dwd_cap_source.py` | CREATE | Verhaltenstests gegen eingefrorene DWD-ZIP-Fixture (Zustaende, Tabelle, Drift, Statusfilter) |
| `tests/tdd/test_dwd_cap_aequivalenz.py` | CREATE | Aequivalenztest DWD-ZIP gegen zeitgleiche MeteoAlarm-DE-Aufnahme (Muster `test_meteoalarm_feed_aequivalenz_snapshots.py`, #2266) |
| `tests/tdd/test_dwd_cap_umstieg.py` | CREATE | Umstieg: kein Neualarm, keine Schein-Entwarnung, Alt-Gedaechtnis still; Registrierung und Anzeige-Herkunft ueber alle vier Kanaele |
| `tests/fixtures/dwd_cap/` | CREATE | Eingefrorenes `Z_CAP_C_EDZW_LATEST_PVW_STATUS_PREMIUMDWD_DISTRICT_MUL.zip` (verkleinerte echte Stichprobe, mit Quellenvermerk in README) und zeitgleiche Stichprobe aus `feeds-germany` (gleicher Zeitpunkt, gleiche Warnzellen) |
| `docs/adr/0137-de-warnungen-direkt-vom-dwd.md` | CREATE (Doku) | Neues ADR, Eintrag in `docs/adr/README.md` |
| `docs/adr/0039-amtliche-warnungen-aus-kontingentfreiem-feed.md` | MODIFY (Doku) | Nachtrag zu Folgepflicht 4: Bezugsweg Deutschland auf DWD direkt gewechselt, Verweis ADR-0137 |
| `docs/adr/0074-auffrischraster-meteoalarm-feed-deutschland.md` | MODIFY (Doku) | Status „Abgeloest fuer Deutschland durch ADR-0137“ (Raster gilt nicht mehr fuer DE, Rest unveraendert) |
| `docs/specs/modules/feat_1681_meteoalarm_de.md` | MODIFY (Doku) | Status-Vermerk: DE-Bezugsweg abgeloest durch #3842, Zuordnung ueber `dwd_zones` bleibt gueltig |

Hinweis zum Schnitt: Die Doku- und Testdateien zaehlen nicht zur App-Code-Grenze. Der Rueckbau des toten DE-Zweigs in `meteoalarm_feed.py` (`DE_TIMEOUT`, `_zone_for_point_de`, DE-Tests, DE-Fixture) ist bewusst NICHT Teil von #3842, sondern Folge-Issue #3843 nach einer Betriebswoche.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `services.official_alerts.warn_egress.cached_fetch` | module | Einziger Abrufweg: TTL 1800 s Erfolg / 60 s Fehler, Single-Flight, Journal `warn_service_calls.jsonl` mit Dienstname `dwd_cap:DE` |
| `services.official_alerts.warn_egress.mark_fetch_incomplete` / `mark_not_covered` / `log_zone_drift` | module | Zustandssignale und Drift-Journal |
| `services.official_alerts.dwd_zones` (`warncell_at`, `KNOWN_WARNCELLIDS`) | module | Punkt -> `WARNCELLID` (Kreise), unveraendert |
| `services.official_alerts.meteoalarm._group_and_map_info_entries` | module | Geteilter Mapper mit allen Filtern (Stufe < 2, Typ 4 Nebel / 7 Kueste, `AllClear`), Sprachbloecke und `label_by_lang` |
| `services.official_alerts.meteoalarm._TYPE_HAZARD_MAP` | module | awareness_type -> App-Gefahr; die DWD-Tabelle erzeugt `awareness_type`/`awareness_level`, der Mapper bleibt die einzige Stelle der Gefahrenabbildung |
| `services.official_alerts.base` (`OfficialAlertSource`, Registry, `get_official_alerts_with_sources`) | module | Registry, Pro-Quelle-Gesundheit, Tie-Break „zuerst registriert gewinnt“ |
| `output.renderers.alert.official_alerts` (`official_alert_state_key`, `official_alert_source_label`, `_SOURCE_LABELS["dwd"]`) | module | Warnungs-Identitaet und Anzeigename „DWD“; das Label existiert bereits, `dwd_cap` loest ueber die Teilstring-Regel (`"dwd" in key`) ebenfalls zu „DWD“ auf |
| `services.official_alerts.official_alert_allclear` (Entwarnungs-Gedaechtnis, ADR-0090) | module | Gedaechtnis-Eintraege tragen den Registry-Namen; Verhalten beim Umstieg siehe AC-7 |
| `zipfile`, `xml.etree.ElementTree` | stdlib | ZIP- und CAP-XML-Lesen, keine neue Abhaengigkeit |
| `opendata.dwd.de` | extern | DWD Open Data, kontingentfrei, Egress-Inventar `TEST_ACCESS` (Python `app/egress_guard.py`, Go `internal/egress/inventory.go`), unveraendert |
| ADR-0016, 0039, 0041, 0074, 0090 | adr | Warntyp, Feed-Weg, Zustaendigkeitsmuster, DE-Raster, Entwarnung |

## Implementation Details

1. **Abruf (Variante V1).** `DwdCapSource` ruft `https://opendata.dwd.de/weather/alerts/cap/DISTRICT_DWD_STAT/Z_CAP_C_EDZW_LATEST_PVW_STATUS_PREMIUMDWD_DISTRICT_MUL.zip` ueber `warn_egress.cached_fetch` ab (Cache-Schluessel `DE`, Dienst `dwd_cap:DE`, Host `opendata.dwd.de`, Standard-TTL 1800 s / 60 s, Standard-Frist; Modul-Cache `_cache` analog `meteoalarm_feed`). Das MUL-Produkt traegt je Warnung eine CAP-1.2-XML mit acht Sprachbloecken wie der heutige Feed, damit `label_by_lang` (#2668) aequivalent bleibt. Produkt `DISTRICT` (Kreise) deckt sich mit der eingecheckten Geometrie; `COMMUNEUNION_*` hat andere Zell-IDs und ist nicht nutzbar.
2. **Parsing.** `parse_fn` oeffnet das ZIP (`zipfile.ZipFile`) und parst jede XML-Datei; Ergebnis ist eine Liste normalisierter Warnungen mit Zellen (`area/geocode` mit `valueName == "WARNCELLID"`). Ein kaputtes ZIP oder ein nicht lesbares Archiv wirft im `parse_fn` und wird von `cached_fetch` als Fehlschlag (60 s) gecacht. Ein gueltiges ZIP ohne Eintraege ist ein Erfolg mit leerer Liste. Einzelne defekte XML-Dateien werden uebersprungen und im Journal vermerkt, faerben aber nicht jede Abfrage als Ausfall (Muster F005 aus `meteoalarm_feed`).
3. **Abbildung als Regel-Tabelle, kein Modell.** Aus den DWD-Feldern werden die beiden Parameter erzeugt, die der geteilte Mapper erwartet:
   - **Stufe** aus `severity`: Minor -> 2, Moderate -> 3, Severe -> 4, Extreme -> 4 (Stufe = DWD-Severity + 1, Extreme gedeckelt auf 4).
   - **Typ** aus `eventCode II` (DWD-Warn-ID) ueber eine feste Tabelle `II -> awareness_type`. **Pflicht des Implementierers:** Die Tabelle wird aus einem echten, zeitnah aufgezeichneten Live-Snapshot abgeleitet (alle vorkommenden `II` mit `event` und dem `awareness_type`, den MeteoAlarm im gleichzeitigen Feed dafuer setzt), nicht aus dem Kopf. Bekannte Gruppen als Ausgangspunkt: Wind -> 1; Glaette/Schnee/Glatteis -> 2; Gewitter -> 3; Nebel -> 4; Frost -> 6; Kuestenereignisse (Boeen/Starkwind II 11/12) -> 7; Dauerregen -> 10. Weitere vorkommende Gruppen (z. B. Hitze/UV, Tauwetter, Vorabinformation) werden aus dem Snapshot entschieden und in der Tabelle mit Kommentar belegt.
   - **Unbekannter `II`-Code:** `warn_egress.log_zone_drift("dwd_cap:DE", <II-Code>, True, "unknown_event_code")`, keine Ausnahme, kein stilles Verwerfen; die Warnung wird fuer diesen Lauf nicht angezeigt, der Drift ist im Journal sichtbar. Unbekannte Zell-ID (nicht in `KNOWN_WARNCELLIDS`, ausser Kuestenpraefix `501` und Binnensee-Praefix `2`, Nachtrag #3848) analog mit `"unknown_warncell"`.
   - **Status/Typ:** Meldungen mit `status != Actual` (Test, Exercise, System, Draft) werden verworfen. Rueckzug laeuft ueber Verschwinden aus dem Momentaufnahme-ZIP (ADR-0090: Entwarnung nach Bestaetigung in zwei aufeinanderfolgenden Alarm-Laeufen bei gesunder Quelle); `msgType Cancel` ist nie selbst eine Warnung.
   - **Filter bleiben im geteilten Mapper:** Stufe < 2 verworfen, Typ 4 (Nebel) und 7 (Kueste) verworfen, `responseType AllClear` verworfen.
4. **Geteilter Mapper.** `_group_and_map_info_entries(entries, source="meteoalarm")` setzt `OfficialAlert.source=source`. `DwdCapSource` ruft ihn mit `source="dwd"`. Alle Bestandsaufrufer (`meteoalarm_feed`, XML-Weg) bleiben ohne Aenderung bytegleich im Ergebnis. `area_desc` ist das `areaDesc` des abgefragten Kreises (wie heute `_area_desc` fuer DE), damit `region_label` und damit `official_alert_state_key` zwischen beiden Wegen gleich ausfallen.
5. **Drei Zustaende (ADR-0039 Folgepflicht 1).** `covers()` und `fetch()` benutzen dieselbe Funktion `dwd_zones.warncell_at`:
   - Punkt ausserhalb Deutschlands oder ohne Zelle -> `fetch()` meldet `warn_egress.mark_not_covered()` und liefert `[]` (kein Ausfall; ueber die Registry ohnehin nur nach `covers() == True` erreichbar).
   - HTTP-Fehler, Netzfehler, Frist, kaputtes ZIP -> `cached_fetch` liefert `None`, `fetch()` liefert `[]` und der Ausfall ist ueber `observe_fetch_failure` als `failed` sichtbar (`mark_fetch_incomplete`).
   - gueltiges ZIP ohne Treffer fuer die Zelle -> `[]` ohne Ausfall-Signal.
6. **Registrierung.** In `__init__.py` ersetzt `DwdCapSource()` die Zeile `MeteoAlarmFeedSource("DE")`. Reihenfolge nach AT, vor CH/DPC bleibt (Gewitter-Tie-Break „zuerst registriert gewinnt“, #1427 S2). Damit wird der MeteoAlarm-Feed Deutschland nicht mehr abgerufen; IT, AT und alle uebrigen Laender laufen unveraendert ueber `MeteoAlarmFeedSource(...)`. Die Gesundheit von DE ist von nun an getrennt von IT/AT (Bezug #3835).
7. **Egress.** `opendata.dwd.de` bleibt `TEST_ACCESS` in Python und Go. Begruendung (im ADR): Der Zweck der Sperre aus #1348, Schonung eines knappen Anbieter-Kontingents, entfaellt, weil DWD Open Data kontingentfrei ist (0,8 bis 4 MB, unter 1 s). Das hostbasierte Inventar kann Pfade ohnehin nicht trennen. Folge: Staging zeigt DE-Warnungen wieder. Kern-Tests laufen strikt mit eingefrorenen Fixtures, nie gegen das Netz; Live-Abrufe nur in `/e2e-verify`.
8. **Umstieg ohne Migration.** Die Warnungs-Identitaet `official_alert_state_key` haengt an `dedup_id`/`region_label`/`label`, `hazard` und Zeitraum, nicht an `OfficialAlert.source` oder dem Registry-Namen; bei gleicher Abbildung entsteht daher kein Neualarm. Das Entwarnungs-Gedaechtnis sucht den Registry-Namen des Eintrags (`meteoalarm_feed`) in den Quellen der Abfrage; fuer DE-Punkte fehlt er nach dem Umstieg, der Eintrag bleibt still bis zu seinem planmaessigen Ablauf. Eine Migration oder ein Alias wuerde eine Entwarnung ueber eine fremde Quelle erlauben und wird bewusst nicht gebaut.
9. **Doku als Teil der Umsetzung (nicht jetzt):** ADR-0137 „DE-Warnungen direkt vom DWD“ (0137 ist frei, Stand 2026-12-13; vor dem Anlegen erneut pruefen, sonst naechste freie Nummer) mit Kontext, Entscheidung V1, verworfenen Alternativen V2 bis V4 und `warnings.json`, Egress-Begruendung, Gedaechtnis-Uebergang; Index-Eintrag in `docs/adr/README.md` (`tests/test_adr_index_drift.py`); Nachtraege ADR-0039 (Folgepflicht 4), ADR-0074 (Status „Abgeloest fuer DE“), Spec `feat_1681` (Status-Vermerk). Vermerke in den Issues #3836 (gegenstandslos), #3835 (DE getrennt), henemm-infra#666 (neuer Dienst `dwd_cap`), Folge-Issue #3843 (Rueckbau).

## Expected Behavior

- **Input:** Koordinate eines beobachteten Orts in oder nahe Deutschland.
- **Output:** `list[OfficialAlert]` ueber die Registry wie bisher, fuer Deutschland jetzt aus dem DWD-ZIP; `source == "dwd"`, `hazard`, `level`, `label`, `valid_from`, `valid_to`, `region_label`, `label_by_lang` wie beim heutigen Weg.
- **Side effects:** je Auffrischfenster (30 min) ein Abruf von ca. 4 MB gegen `opendata.dwd.de` statt ca. 12 MB gegen `feeds.meteoalarm.org`; Journal-Zeilen mit Dienstname `dwd_cap:DE` (Go-Aggregat `dwd_cap`); Drift-Journal-Zeilen bei unbekanntem `II`-Code oder unbekannter Zelle; kein Abruf von `feeds-germany` mehr.

## Test Plan

### Automated Tests (TDD RED)

Kern-Tests laufen deterministisch ohne Netz gegen die eingefrorenen Fixtures unter `tests/fixtures/dwd_cap/`; kein Mock der Fachlogik, der Abruf wird ueber einen lokalen HTTP-Server mit der Fixture-Datei bedient (Muster der #3833-Tests), nicht ueber `patch()`.

- [ ] Test 1: GIVEN ein Punkt liegt in einem Kreis mit aktiver Warnung im DWD-ZIP WHEN die Warnungen fuer den Punkt ermittelt werden THEN erscheint genau diese Warnung mit Stufe, Gefahr, Zeitraum, Region und `source == "dwd"`.
- [ ] Test 2: GIVEN die aufgezeichneten zeitgleichen Quellen (DWD-ZIP und MeteoAlarm-DE-Aufnahme) WHEN fuer jede Warnzelle beider Quellen die Identitaetsschluessel `official_alert_state_key` gebildet werden THEN sind die Schluessel je Warnzelle gleich; Abweichungen sind ausschliesslich die erklaerten Klassen (Zeitversatz der beiden Momentaufnahmen, bei MeteoAlarm zusaetzlich abgelaufene und `AllClear`-Eintraege) und werden im Test namentlich ausgewiesen.
- [ ] Test 3: GIVEN ein Punkt in Deutschland, dessen Zelle im gueltigen ZIP keine Warnung traegt WHEN die Warnungen ermittelt werden THEN leere Liste und kein Ausfall-Signal.
- [ ] Test 4: GIVEN der Server antwortet mit HTTP 500, mit einem abgeschnittenen/kaputten ZIP oder gar nicht innerhalb der Frist WHEN die Warnungen ermittelt werden THEN gilt der Abruf als nicht vollstaendig (`failed`), nicht als „keine Warnung".
- [ ] Test 5: GIVEN ein Punkt ausserhalb Deutschlands (Innsbruck, Basel) WHEN `covers()` und `fetch()` laufen THEN „nicht zustaendig" ohne Ausfall und ohne Netzabruf.
- [ ] Test 6: GIVEN ein ZIP mit einer Warnung, deren `II`-Code nicht in der Tabelle steht, neben einer bekannten Warnung WHEN die Warnungen ermittelt werden THEN keine Ausnahme, die bekannte Warnung erscheint, das Journal enthaelt `unknown_event_code` mit dem Code.
- [ ] Test 7: GIVEN ein ZIP mit Warnung `status = Test` und eine mit Severity Extreme WHEN ermittelt wird THEN die Testwarnung erscheint nicht, Extreme erscheint als Stufe 4.
- [ ] Test 8: GIVEN je ein DWD-Eintrag der Typ-Gruppen aus dem Snapshot (Wind, Glaette, Gewitter, Nebel, Frost, Kueste, Dauerregen) WHEN ermittelt wird THEN Wind/Glaette/Gewitter/Frost/Dauerregen erscheinen mit der gleichen Gefahr wie im MeteoAlarm-Gegenstueck, Nebel und Kueste erscheinen wie bei MeteoAlarm nicht.
- [ ] Test 9: GIVEN ein laufender Alarm-Zustand mit Eintraegen aus der Zeit vor dem Umstieg (Registry-Name `meteoalarm_feed`, Gedaechtnis ADR-0090) WHEN der naechste Alarm-Lauf mit `dwd_cap` fuer denselben DE-Punkt und dieselbe weiter laufende Warnung stattfindet THEN wird kein neuer Alarm gesendet und keine Entwarnung erzeugt; der Alt-Eintrag bleibt unveraendert still bis zum Ablauf seines Zeitraums.
- [ ] Test 10: GIVEN die echte Registrierungsreihenfolge WHEN die Quellen fuer einen Punkt in Garmisch-Partenkirchen und einen in Bozen abgefragt werden THEN antwortet fuer Garmisch die DWD-Quelle, fuer Bozen weiterhin der IT-Feed, und in keinem Fall wird `feeds-germany` abgerufen (der lokale Server zaehlt die Pfade).
- [ ] Test 11: GIVEN eine deutsche Warnung und das konfigurierte Trip- bzw. Ortsvergleich-Ziel mit allen vier Kanaelen WHEN Briefing und Alarm gerendert werden THEN nennen E-Mail, Telegram und, wo der Kanal die Herkunft ausgibt, SMS und Premium-SMS „DWD“ und nirgends „MeteoAlarm“ fuer diese Warnung.
- [ ] Test 13: GIVEN eine deutsche Warnung wurde ueber `dwd_cap` gemeldet (Gedaechtnis-Eintrag mit `source == "dwd_cap"`, erzeugt ueber den echten Alarm-Pfad) WHEN (a) die naechsten zwei Laeufe bei gesundem DWD-Abruf die Warnung nicht mehr enthalten (DWD hat sie vorzeitig zurueckgezogen), (b) ein Lauf dieselbe Warnung mit niedrigerer Stufe liefert, (c) ein Lauf mit gescheitertem DWD-Abruf stattfindet THEN entsteht bei (a) nach dem zweiten Lauf eine Entwarnung „vorzeitig beendet“, bei (b) eine Entwarnung „gesenkt“, bei (c) keine Entwarnung und kein Zustandswechsel; nach planmaessigem Ablauf entsteht keine Entwarnung.
- [ ] Test 12 (Regression): GIVEN die bestehenden Tests zu `meteoalarm_feed`, `meteoalarm_cap_mapper` und den Aequivalenz-Snapshots WHEN sie nach der Mapper-Aenderung laufen THEN bleiben sie unveraendert gruen (Default `source="meteoalarm"`).

## Acceptance Criteria

- **AC-1:** Given ein Wanderpunkt liegt in einem deutschen Landkreis, fuer den das DWD-Warnpaket eine aktive Warnung enthaelt, When die amtlichen Warnungen fuer diesen Punkt abgerufen werden, Then erscheint die Warnung mit Warnstufe, Gefahrenart, Gueltigkeitszeitraum und Region wie beim bisherigen MeteoAlarm-Weg, mit Herkunft „DWD“.
  - Test: Test 1 und Test 8 oben — eingefrorenes DWD-Paket, Punkt in Garmisch-Partenkirchen, erwartete Werte aus der zeitgleichen MeteoAlarm-Aufnahme.

- **AC-2:** Given eine zeitgleiche Aufzeichnung des DWD-Pakets und des MeteoAlarm-Feeds Deutschland, When fuer jede Warnzelle die Warnungs-Identitaet beider Wege verglichen wird, Then ist sie je Warnzelle gleich, und jede Abweichung gehoert zu einer benannten erklaerten Klasse (Zeitversatz der beiden Momentaufnahmen, bei MeteoAlarm zusaetzlich abgelaufene und aufgehobene Eintraege).
  - Test: Test 2 oben — Aequivalenztest ueber alle Zellen der eingefrorenen Aufnahmen, unerklaerte Abweichung laesst den Test scheitern.

- **AC-3:** Given der Punkt liegt ausserhalb Deutschlands, der DWD-Abruf scheitert (HTTP-Fehler, Netz, Frist, kaputtes Archiv) oder das Warnpaket ist gueltig, aber leer fuer den Punkt, When die amtlichen Warnungen abgerufen werden, Then werden diese drei Zustaende getrennt gemeldet: „hier nicht zustaendig“ ohne Ausfallhinweis, „amtliche Warnungen aktuell nicht abrufbar“, und „keine Warnung“.
  - Test: Test 3, 4 und 5 oben — lokaler Server liefert 500, ein abgeschnittenes Archiv, ein gueltiges Archiv ohne Treffer; Ergebnis und Ausfall-Signal werden je Fall geprueft.

- **AC-4:** Given das DWD-Paket enthaelt eine Warnung mit einem Ereigniscode, den die Tabelle nicht kennt, oder eine Testwarnung, When die Warnungen ermittelt werden, Then entsteht keine Ausnahme und bekannte Warnungen im selben Paket bleiben unberuehrt; der unbekannte Code steht im Warn-Journal, die Testwarnung erscheint nicht.
  - Test: Test 6 und Test 7 oben — Paket mit bekanntem, unbekanntem und Test-Eintrag; geprueft werden Ergebnisliste und Journal-Zeile.

- **AC-5:** Given eine deutsche Warnung kommt aus dem DWD-Paket, When Briefing oder Alarm fuer einen Trip oder Ortsvergleich ausgeliefert werden, Then ist die Herkunft in E-Mail und Telegram als „DWD“ genannt, in SMS und Premium-SMS ebenfalls dort, wo der Kanal die Herkunft ausgibt, und nirgends als „MeteoAlarm“.
  - Test: Test 11 oben — Rendering fuer alle vier Kanaele aus derselben DWD-Warnung; der Nutzer sieht in keinem Kanal eine falsche Herkunft.

- **AC-6:** Given Warnungen fuer Deutschland und Warnungen fuer ein anderes Land (Bozen, Innsbruck), When die Quellen ueber die Registry abgefragt werden, Then bezieht Deutschland seine Warnungen nur noch vom DWD und der MeteoAlarm-Feed Deutschland wird nicht mehr abgerufen, waehrend alle anderen Laender unveraendert ueber MeteoAlarm laufen und deren Ergebnisse gleich bleiben; der Dienst erscheint im Journal als `dwd_cap:DE`.
  - Test: Test 10 und Test 12 oben — lokaler Server zaehlt Abrufpfade, IT/AT-Bestandstests bleiben gruen, Journal-Zeile mit Dienstname geprueft.

- **AC-7:** Given fuer einen deutschen Punkt laeuft vor dem Umstieg eine gemeldete Warnung (Gedaechtnis mit altem Quellennamen), When nach dem Umstieg derselbe Alarm-Lauf mit der neuen Quelle stattfindet, Then wird kein zweiter Alarm fuer dieselbe, weiter laufende Warnung gesendet, es gibt keine Schein-Entwarnung, und der alte Gedaechtnis-Eintrag bleibt still bis zum Ablauf der Warnung.
  - Test: Test 9 oben — Zustand vor dem Umstieg wird mit dem echten Alarm-Pfad erzeugt (nicht von Hand gesetzt), danach Lauf mit der neuen Quelle; Versandliste bleibt leer.

- **AC-8:** Given alle bestehenden Tests zu `meteoalarm_feed`, zum CAP-Mapper und zu den MeteoAlarm-Aequivalenz-Snapshots, When sie nach der Mapper-Aenderung erneut laufen, Then liefern sie unveraendert dieselben Ergebnisse wie vorher.
  - Test: Test 12 oben — Regressionslauf der benannten Testdateien, kein Ergebnis darf sich aendern.

- **AC-9:** Given eine deutsche Warnung wurde im laufenden Betrieb aus dem DWD-Paket gemeldet, When der DWD sie vorzeitig zurueckzieht, ihre Stufe senkt oder der DWD-Abruf scheitert, Then bekommt der Nutzer wie bisher bei MeteoAlarm eine Entwarnung „vorzeitig beendet“ (nach Bestaetigung im zweiten Lauf) bzw. „gesenkt“, bei gescheitertem Abruf dagegen keine Entwarnung, und bei planmaessigem Ablauf ebenfalls keine.
  - Test: Test 13 oben — Gedaechtnis ueber den echten Alarm-Pfad mit der DWD-Quelle erzeugt, danach Laeufe mit eingefrorenen Paketen (Warnung fehlt, Stufe gesenkt) und mit HTTP 500; geprueft wird die Entwarnungs-Liste je Lauf.

## Definition of Done

- RED-Tests (Quelle, Aequivalenz, Umstieg/Kanaele) rot vor, gruen nach der Umsetzung; alle sechs CI-Checks gruen; bestehende MeteoAlarm-Tests unveraendert gruen (AC-8).
- II-Typ-Tabelle aus einem echten Live-Snapshot abgeleitet und mit Quellenvermerk in der Fixture-README belegt.
- Staging: Warn-Journal zeigt Dienst `dwd_cap:DE` mit erfolgreichem Abruf, kein Abruf von `feeds-germany` mehr; Briefing an einen DE-Punkt nennt die Herkunft „DWD“.
- Doku: ADR-0137 samt Index, Nachtraege ADR-0039/ADR-0074, Status-Vermerk feat_1681; Vermerke in #3836, #3835 und henemm-infra#666.
- Prod-Deploy mit Selftest-Exit 0, dann Issue-Close.

## Known Limitations

- **Altes Gedaechtnis bleibt still bis Ablauf.** Entwarnungs-Eintraege mit dem alten Quellennamen `meteoalarm_feed` an deutschen Punkten erzeugen nach dem Umstieg keine vorzeitige Entwarnung mehr (still, nie falsch); eine Migration ist bewusst nicht vorgesehen.
- **Zeitversatz der Momentaufnahmen.** DWD und MeteoAlarm aktualisieren zeitversetzt; bei Updates mit neuem Beginn weichen Identitaetsschluessel kurzzeitig ab (erklaerte Klasse im Aequivalenztest). MeteoAlarm fuehrt zudem abgelaufene Warnungen bis ca. 5,8 Tage, das DWD-Paket nicht.
- **COMMUNEUNION nicht genutzt.** Nur das Kreisprodukt (`DISTRICT`), passend zur eingecheckten Geometrie; Gemeindeverband-Warnungen haben andere Zell-IDs und sind kein Bestandteil.
- **Kuesten- und Seezellen** (`501...`) bleiben wie in `feat_1681` ohne Geometrie und damit ohne Zuordnung.
- **Binnensee-Zellen** (`2...`, z. B. Duemmer See, Steinhuder Meer, Zwischenahner Meer, Bodensee-West; Nachtrag #3848): kein Gegenstueck im Kreis-Layer, kein Drift. Die Seeflaeche liegt in einer Kreiszelle, die dieselbe Warnung traegt (geprueft 13.12.2026 per `warncell_at`); reine Seewarnungen (II 57/58) sind ignoriert. Bis #3848 loesten sie einen Fehlalarm des Integritaetswaechters aus.
- **Tabellenpflege.** Neue DWD-Ereigniscodes erscheinen zuerst nur im Drift-Journal; die Tabelle wird dann nachgezogen. Das ist gewollt (sichtbar statt still).
- **Staging.** `opendata.dwd.de` ist dort erreichbar (`TEST_ACCESS`); die Kern-Tests bleiben trotzdem netzfrei.
- Nicht im Scope: Rueckbau des toten DE-Zweigs in `meteoalarm_feed.py` (Folge-Issue #3843), Anpassung des Monitors `check-gregor20.sh` Regel 2d (henemm-infra#666), Raster-Abwaegung #3836 (gegenstandslos).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** ADR-0137 „DE-Warnungen direkt vom DWD“ (neu, Nummer am 2026-12-13 frei); Nachtraege in ADR-0039 (Folgepflicht 4) und ADR-0074 (Status „Abgeloest fuer DE“).
- **Rationale:** ADR-0039 verlangt fuer einen Wechsel des Bezugswegs ein neues ADR (Folgepflicht 4). Gewaehlt wird Variante V1 (eigene Quelle `dwd_cap`, `source="dwd"`): ehrliche Herkunft in der Anzeige, getrennte Gesundheit von DE gegenueber IT/AT (#3835), Ruecknahme per Ein-Zeilen-Registrierung. Verworfen: V2 (zusaetzlich Pfad-Regel im Egress-Waechter, Python und Go, 5 bis 6 Dateien, Eingriff in Sicherheitswaechter ohne Kontingentgrund), V3 (DE-Zweig auf DWD-URL umbiegen, Name bleibt: Anzeige „MeteoAlarm“ waere unwahr, zwei Formate in einer 735-Zeilen-Datei, Gesundheit weiter vermischt), V4 (MeteoAlarm-DE als Fallback: Doppelquelle, Mehrdeutigkeit bei ADR-0090, widerspricht dem PO-Entscheid), `www.dwd.de/.../warnings.json` (kein Open-Data-Produkt, anderes Schema). Kippen wuerde V1, wenn ADR-0039 („ein Feed fuer alle Laender“) als Architekturprinzip ueber die Zuverlaessigkeit gestellt wuerde; dann waere V3 die Alternative.

## Changelog

- 2026-12-13: Initial spec created (Issue #3842, Analyse-Grundlage `docs/context/dwd-warnungen-direkt.md`, Tech-Lead-Entscheidungen V1 unveraendert uebernommen).
