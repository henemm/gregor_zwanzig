# ADR-0137: Amtliche Warnungen Deutschland direkt vom DWD statt über den MeteoAlarm-Feed

- **Status:** Akzeptiert (PO-Entscheidung 2026-12-13, Issue #3841, Option „Beides“; umgesetzt in Issue #3842)
- **Datum:** 2026-12-13
- **Bezug:** Issue #3842, Spec `docs/specs/modules/feat_3842_dwd_warnungen_direkt.md`. **Löst ab (nur für Deutschland):** [ADR-0074](0074-auffrischraster-meteoalarm-feed-deutschland.md) (Raster des MeteoAlarm-Feeds Deutschland). **Erfüllt:** [ADR-0039](0039-amtliche-warnungen-aus-kontingentfreiem-feed.md) Folgepflicht 4 (Wechsel des Bezugswegs braucht ein neues ADR). **Hält ein:** ADR-0039 Folgepflicht 1 (drei Zustände), [ADR-0090](0090-entwarnung-amtlicher-warnungen.md) (Entwarnung, Pro-Quelle-Gesundheit), [ADR-0095](0095-kanal-paritaet-jeder-kanal-jede-frage.md) (gleicher Inhalt auf jedem Kanal).

## Kontext

Deutsche amtliche Warnungen kamen seit #1681 über `feeds.meteoalarm.org/api/v1/warnings/feeds-germany`. Dieser Feed ist rund 12 MB groß und unzuverlässig: am 12.12.2026 nach #3833 9 von 14 Abrufen HTTP 500, am 13.12. 3 von 8 HTTP 500, einer über 60 s, die übrigen 18 bis 45 s. Das löste vom 09. bis 12.12. wiederholt Wetterquellen-Alarme aus (#3841) und färbte die Gesundheit von IT/AT mit (#3835). Der Deutsche Wetterdienst bietet dieselben Warnungen kontingentfrei als Open Data an (CAP 1.2, Momentaufnahme als ZIP, rund 0,8 bis 4 MB, unter 1 s).

## Entscheidung

1. **Neue Quelle `DwdCapSource` (`src/services/official_alerts/dwd_cap.py`, Registry-Name `dwd_cap`)** ersetzt in der Registrierung `MeteoAlarmFeedSource("DE")` an derselben Stelle (nach AT, vor CH/DPC; Tie-Break „zuerst registriert gewinnt“ bleibt). MeteoAlarm bleibt für alle anderen Länder.
2. **Produkt:** `opendata.dwd.de/weather/alerts/cap/DISTRICT_DWD_STAT/Z_CAP_C_EDZW_LATEST_PVW_STATUS_PREMIUMDWD_DISTRICT_MUL.zip`. `DISTRICT` deckt sich mit der eingecheckten Kreis-Geometrie (`dwd_zones`, `WARNCELLID`), `MUL` trägt acht Sprachblöcke wie der bisherige Feed (`label_by_lang`, #2668). Abruf über `warn_egress.cached_fetch` (Cache-Schlüssel `DE`, Journal-Dienst `dwd_cap:DE`, Standard-Raster 1800 s / 60 s).
3. **Abbildung als Regel-Tabelle, kein Modell:** Stufe aus `severity` (Minor 2, Moderate 3, Severe 4, Extreme 4); Gefahrenart aus dem DWD-Ereigniscode `II` über eine feste Tabelle nach der amtlichen DWD-Liste „Warnungen (WW/WU)“, Stand 01.02.2024. Unbekannter Code oder unbekannte Warnzelle → Drift-Journal (`unknown_event_code`, `unknown_warncell`), keine Ausnahme, kein stilles Verwerfen. `status ≠ Actual` wird verworfen; Rückzug wirkt über das Verschwinden aus der Momentaufnahme. Der geteilte CAP-Mapper erhält einen Parameter `source` (Standard `meteoalarm`, Bestandsaufrufer unverändert); DWD-Warnungen tragen `source = "dwd"`, angezeigt als „DWD“.
4. **Egress:** `opendata.dwd.de` bleibt `TEST_ACCESS` in Python und Go. Der Zweck der Sperre aus #1348, ein knappes Anbieter-Kontingent zu schonen, entfällt, weil DWD Open Data kontingentfrei ist; das hostbasierte Inventar kann Pfade ohnehin nicht trennen. Kern-Tests laufen strikt gegen eingefrorene Fixtures, nie gegen das Netz.
5. **Umstieg ohne Migration:** Die Warnungs-Identität (`official_alert_state_key`) hängt nicht an Quelle oder Registry-Name, laufende Warnungen lösen daher keinen Neualarm aus. Gedächtnis-Einträge aus der Zeit vor dem Umstieg (Registry-Name `meteoalarm_feed`) bleiben für DE-Punkte still bis zu ihrem planmäßigen Ablauf; ein Alias wird bewusst nicht gebaut, weil er eine Entwarnung über eine fremde Quelle erlauben würde.

## Verworfene Alternativen

- **Pfad-Regel im Egress-Wächter (Python und Go)** — Eingriff in einen Sicherheitswächter ohne Kontingentgrund, sprengt die Änderungsgrenze.
- **DE-Zweig in `MeteoAlarmFeedSource` auf die DWD-Adresse umbiegen** — hält das Gedächtnis, aber die Anzeige „MeteoAlarm“ wäre unwahr, zwei Formate in einer Datei, Gesundheit weiter mit IT/AT vermischt. Würde gewählt, wenn „ein Feed für alle Länder“ (ADR-0039) über die Zuverlässigkeit gestellt würde.
- **MeteoAlarm-DE als Rückfallquelle behalten** — Doppelquelle, mehrdeutige Entwarnung (ADR-0090), widerspricht der PO-Entscheidung.
- **`www.dwd.de/…/warnapp/json/warnings.json`** — kein Open-Data-Produkt, anderes Schema.
- **`COMMUNEUNION_*`** — andere Zell-IDs als die eingecheckte Geometrie.

## Konsequenzen

- **Positiv:** DE-Warnungen kommen schnell und verlässlich (rund 0,8 bis 4 MB in unter 1 s statt 12 MB in bis zu 45 s mit HTTP 500); die Gesundheit von DE ist von IT/AT getrennt; die Herkunft wird wahrheitsgemäß als „DWD“ ausgewiesen; Staging zeigt DE-Warnungen wieder.
- **Negativ / Preis:** Eine eigene Code-Tabelle muss gepflegt werden; neue DWD-Codes erscheinen zuerst im Drift-Journal und brauchen einen Eintrag. Einträge im Entwarnungs-Gedächtnis vom alten Weg erhalten nach dem Umstieg keine Entwarnung mehr, sie laufen still aus.
- **Folgearbeit:** Rückbau des toten DE-Zweigs in `meteoalarm_feed.py` (#3843); Monitor-Check für den Dienst `dwd_cap` (henemm-infra#666); #3836 (Raster-Abwägung DE) ist gegenstandslos.
