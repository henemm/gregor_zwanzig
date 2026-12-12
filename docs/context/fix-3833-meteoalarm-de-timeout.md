# Kontext: fix-3833-meteoalarm-de-timeout (Issue #3833)

## Anfrage
Der MeteoAlarm-Feed Deutschland läuft in Prod seit 07.12.2026 zunehmend in `httpcore.ReadTimeout`
(Fehlschläge/Tag 1 → 9 → 18 → 18 → 49). Deutsche amtliche Warnungen fehlen dann in Briefings/Alarmen,
und `check-gregor20.sh` meldet „Wetterquellen DOWN“ (henemm/henemm-infra#646).

## Messung (12.12.2026, Server)
| Lauf | Zeit bis erstes Byte | Gesamt | Größe |
|---|---|---|---|
| 1 | 9,3 s | 11,2 s | 12,8 MB |
| 2 | 21,3 s | 23,3 s | 12,8 MB |

Die Zeit steckt fast ganz **vor dem ersten Byte** (Server erzeugt den Feed), die Übertragung selbst
dauert ~2 s. httpx' Skalar-Timeout `15.0` gilt je Lese-Operation → die erste Leseoperation wartet
auf die Antwortköpfe und reißt bei > 15 s. Eine Lesezeit statt Gesamtzeit (Vorschlag im Issue) hilft
deshalb allein nicht: es ist bereits eine Lesezeit; das Warten auf das erste Byte ist das Problem.

## Betroffene Stellen
- `src/services/official_alerts/meteoalarm_feed.py:97` `TIMEOUT = 15.0` (Kommentar „1,4–2,4 MB“ veraltet),
  `:314-315` `_get_cached_feed._do_request` → `httpx.get(..., timeout=TIMEOUT)` für alle 13 Länder.
- `src/services/official_alerts/warn_egress.py` `cached_fetch`: Erfolg 30 min gecacht, Fehlschlag 60 s;
  Single-flight-Wartezeit der Mitflieger `WARN_FLIGHT_WAIT_TIMEOUT_S = 90.0` (muss > Abruffrist bleiben).
- Zeitbudget Alarmlauf: `src/services/trip_alert.py:76` `ALERT_RUN_DEADLINE_SECONDS = 180`, Invariante
  ADR-0038: Grenze + längster Einzel-Trip-Überhang (beobachtet 64 s) ≤ Go-`alertWaitBudget` 300 s.
  Jede Sekunde mehr Abruffrist erhöht den schlimmsten Überhang; 15 → 45 s: 180 + 64 + 30 = 274 ≤ 300.
- Tests: `tests/tdd/test_meteoalarm_feed_deutschland.py` (Kern, Cache-Weg), IT/AT-Tests mit lokalem
  HTTP-Server (`live`-Marker), `tests/tdd/test_meteoalarm_feed_pt_nl_pl_live.py:104,123` nutzt
  `meteoalarm_feed.TIMEOUT` als Dauer-Schranke (muss weiter gelten).
- Specs: `docs/specs/modules/feat_1681_meteoalarm_de.md`, `warn_service_consumption.md`.
- #2302 (geschlossen): Budgets greifen nur zwischen Abrufen → Abruffrist selbst ist die Schranke.

## Risiken
- Längere Frist für ALLE Länder würde bei einem Ausfall von feeds.meteoalarm.org jeden Abruf verlängern
  (13 Länder, je eigener Single-flight) → Frist nur für DE erhöhen.
- Verbindungsaufbau (connect) soll kurz bleiben: ein toter Host wird weiter schnell erkannt.
- Nicht-Ziel: Text „Anbieter nicht erreichbar“ in `check-gregor20.sh` (henemm-infra) — dort per Kommentar melden.

## Analysis

### Messreihe 12.12.2026 (Server, Zeit bis erstes Byte / gesamt)
DE: 34,7/36,6 · 17,6/19,5 · 15,5/17,4 · 11,3/13,7 · 10,2/12,7 · 8,4/10,7 s (dazu früher 9,3 und 21,3 s).
AT 1,6 s (0,43 MB), IT 1,3 s (0,50 MB). Kein ETag/Last-Modified (`cache-control: max-age=0, private`) →
bedingter Abruf unmöglich. Prod-Journal: DE scheitert fast in jedem 15-min-Takt (24× bis 12 UTC).

### Root Cause
`meteoalarm_feed.py:97` `TIMEOUT = 15.0` gilt für alle Länder; der DE-Server braucht 8–35 s bis zu
den Antwortköpfen → `httpcore.ReadTimeout`. Fehlschlag wird 60 s gecacht, also scheitert jeder Lauf neu.
Abruf läuft nur bei Bedarf im Nutzerlauf (Briefing, Alarmlauf), Quellen seriell, kein Vorwärmer.

### Varianten
| Variante | Wirkung | Budget Alarmlauf (≤ 300 s) | App-LoC | Bewertung |
|---|---|---|---|---|
| A: DE-Frist `httpx.Timeout(connect=5, read=50)`, andere Länder 15 s | alle Messwerte (max 35 s) gelingen, Reserve 15 s | 180 + 64 + 35 = 279 | ~10, 1 Datei | **gewählt** |
| A': read=60 | Reserve 25 s | 289 (nur 11 s Luft) | ~10 | Go-Budget zu knapp; ein Reißen trifft alle Alarme des Nutzers |
| B: A + letzter guter Stand bei Fehlschlag | Ausfall nutzerseitig ≈ 0 | unverändert | 60–90, 3 Dateien | nur mit Marker „Stand von“ und ehrlichem Journal (ADR-0018); erst wenn A nicht reicht |
| C: Hintergrund-Vorwärmer (Go-Takt) | Nutzerlauf wartet nie | entlastet | 150–250, 4–5 Dateien | größter Eingriff, nur falls TTFB weiter wächst |
| D: DE direkt über DWD | Problem weg | – | 200+ | kippt Entscheidung „MeteoAlarm gemeinsame Quelle“ (#1681); nicht verfolgt |

Entscheidung (Tech Lead): **A mit read=50 s.** Begründung: deckt die gemessene Spitze (35 s) mit Reserve,
hält die ADR-0038-Invariante mit 21 s Luft; connect bleibt 5 s (toter Host schnell erkannt); andere Länder
unverändert 15 s (`TIMEOUT` bleibt Skalar, Live-Test PT/NL/PL nutzt ihn als Schranke). Kippt, wenn die
TTFB über Tage > 45 s steigt → dann C (Vorwärmer) bzw. B.

### Umfang
- `src/services/official_alerts/meteoalarm_feed.py`: Konstante `DE_TIMEOUT` (connect 5, read 50, write 10, pool 5),
  `_do_request` wählt sie nur für `country == "DE"`; veralteten Kommentar „1,4–2,4 MB“ korrigieren.
- `warn_egress.py`: nur Kommentar an `WARN_FLIGHT_WAIT_TIMEOUT_S` (muss > connect + read + Übertragung bleiben).
- Tests (lokaler verzögernder HTTP-Server, kein Mock): DE-Abruf mit Verzögerung > 15 s gelingt (Fristen
  im Test skaliert), AT mit gleicher Verzögerung scheitert (Länderverengung), DE ohne Antwort scheitert
  innerhalb Frist + Toleranz; Invarianten-Test ohne Netz: connect + read + 10 ≤ 90 und
  180 + 64 + (read − 15) ≤ 300 (300 aus `internal/scheduler/scheduler.go` gelesen, damit Drift auffällt).

### Nebenbefund
Warn-Wächter aggregiert je Anbieter (`warn_service_health.go` `canonicalWarnServiceName`), ein Land kann
den Ausfall eines anderen verdecken → #3835 (Epic #2261). Meldetext „Anbieter nicht erreichbar“ in
`check-gregor20.sh` gehört dorthin.

### Nachweis nach Deploy
24 h ohne `meteoalarm_feed:DE-Abruf fehlgeschlagen` (ReadTimeout) im Prod-Journal, Heartbeat „Gregor20
Wetterquellen“ grün.
