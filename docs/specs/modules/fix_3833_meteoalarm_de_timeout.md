---
entity_id: fix_3833_meteoalarm_de_timeout
type: bugfix
created: 2026-12-12
updated: 2026-12-12
status: implemented
workflow: fix-3833-meteoalarm-de-timeout
supersedes: []
version: "1.0"
tags: [meteoalarm, deutschland, timeout, warn-dienst, "#3833"]
---

# MeteoAlarm-DE-Abruffrist (Bugfix #3833)

## Approval

- [ ] Approved

## Purpose

Der MeteoAlarm-Feed fuer Deutschland (ca. 12 MB) braucht auf dem Server 8 bis 35 s bis zu den Antwortkoepfen, die allgemeine Abruffrist von 15 s reisst dann mit `httpcore.ReadTimeout`. Deutsche amtliche Warnungen fehlen in Briefings und Alarmen, und der Waechter meldet faelschlich "Wetterquellen DOWN". Die Frist wird nur fuer Deutschland auf eine Lesefrist von 50 s angehoben; alle anderen Laender behalten 15 s.

## Source

- **File:** `src/services/official_alerts/meteoalarm_feed.py`
- **Identifier:** Konstante `TIMEOUT` (Zeile 97), neue Konstante `DE_TIMEOUT`, innere Funktion `_do_request` in `_get_cached_feed`

> Schicht: Python-Core (`src/services/official_alerts/`). Kein Frontend, keine Go-API-Aenderung (Go-`alertWaitBudget` wird nur gelesen, siehe Invariante).
> Trip/Ortsvergleich-Teilung: nicht betroffen (Quellenabruf ist fuer beide dieselbe Funktion). Mandantentrennung: keine Nutzerdaten bewegt. Kanaele: kein Inhalt veraendert, nur Verfuegbarkeit der DE-Warnquelle; alle vier Kanaele (E-Mail, Telegram, SMS, Premium-SMS) profitieren gleich, weil sie dieselbe Quelle nutzen.

## Scope

- **Drin:** längere Abruffrist nur für den MeteoAlarm-Feed Deutschland (`DE_TIMEOUT`, connect 5 s, read 50 s), Kommentarkorrekturen in `meteoalarm_feed.py` und `warn_egress.py`, neue Kerntests mit lokalem verzögerndem HTTP-Server und Invarianten-Test.
- **Nicht drin:** Fristen der übrigen 12 Länder, letzter guter Stand (B), Hintergrund-Vorwärmer (C), DWD direkt (D), Meldetext in `check-gregor20.sh` (henemm-infra), Wächter-Aggregation je Anbieter (#3835).

## Estimated Scope

- **LoC:** ca. 10-20 App-Code (plus Tests)
- **Files:** 2 App-Dateien (`meteoalarm_feed.py`, `warn_egress.py` nur Kommentar), 1 neue Testdatei
- **Effort:** low

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `src/services/official_alerts/warn_egress.py` (`cached_fetch`, `WARN_FLIGHT_WAIT_TIMEOUT_S = 90.0`) | module | Single-flight-Wartezeit der Mitflieger muss groesser bleiben als connect + read + Uebertragung; Fehlschlag wird 60 s gecacht |
| `src/services/trip_alert.py` (`ALERT_RUN_DEADLINE_SECONDS = 180`) | module | Zeitbudget Alarmlauf, Invariante ADR-0038 |
| `internal/scheduler/scheduler.go` (`alertWaitBudget = 300 s`) | module (nur lesen) | Obergrenze, die der Invarianten-Test gegen Drift prueft |
| `httpx` | library | `httpx.Timeout(connect, read, write, pool)` |
| `docs/specs/modules/feat_1681_meteoalarm_de.md` | spec | DE-Feed ueber MeteoAlarm (gemeinsame Quelle), hier betroffen |
| `docs/specs/modules/warn_service_consumption.md` | spec | Konsum der Warnquellen durch Briefing/Alarm, hier betroffen |
| `tests/tdd/test_meteoalarm_feed_deutschland.py` | test | Kerntests bleiben gruen |
| `tests/tdd/test_meteoalarm_feed_pt_nl_pl_live.py` | test | nutzt `meteoalarm_feed.TIMEOUT` als Dauer-Schranke, `TIMEOUT` bleibt Skalar 15.0 |

## Implementation Details

Messung 12.12.2026 (Server, Zeit bis erstes Byte): DE 8,4 bis 34,7 s, Uebertragung selbst ca. 2 s; AT 1,6 s, IT 1,3 s. Kein ETag/Last-Modified, bedingter Abruf unmoeglich. Der Zeitverlust steckt vor dem ersten Byte (Server erzeugt den Feed), httpx' Skalar-Timeout gilt je Leseoperation, also reisst schon das Warten auf die Antwortkoepfe. Eine reine "Lesefrist statt Gesamtfrist" aendert daran nichts; die Lesefrist selbst muss steigen.

Aenderungen:

1. `meteoalarm_feed.py`: neue Konstante `DE_TIMEOUT = httpx.Timeout(connect=5.0, read=50.0, write=10.0, pool=5.0)`. `_do_request` in `_get_cached_feed` verwendet `DE_TIMEOUT` nur bei `country == "DE"`, sonst unveraendert `TIMEOUT` (15.0, Skalar).
2. Veralteten Kommentar "~1,4-2,4 MB, kein gzip" an `TIMEOUT` korrigieren: DE ca. 12 MB ungezippt, andere Laender 0,4 bis 2,4 MB; Hinweis auf `DE_TIMEOUT`.
3. `warn_egress.py`: nur Kommentar an `WARN_FLIGHT_WAIT_TIMEOUT_S`: 90 s muss groesser bleiben als `connect + read` der laengsten Abruffrist plus Uebertragung (aktuell DE 5 + 50 + ca. 10).

Invarianten (im Test ohne Netz geprueft):

- `DE_TIMEOUT.connect + DE_TIMEOUT.read + 10 <= WARN_FLIGHT_WAIT_TIMEOUT_S` (55 + 10 = 65 <= 90).
- ADR-0038: `ALERT_RUN_DEADLINE_SECONDS + 64 + (DE_TIMEOUT.read - TIMEOUT) <= alertWaitBudget`; Wert 300 wird per Regex aus `internal/scheduler/scheduler.go` gelesen, damit Drift auffaellt (180 + 64 + 35 = 279 <= 300, 21 s Luft). 64 s ist der beobachtete laengste Einzel-Trip-Ueberhang.

Testbarkeit ohne Mock-Theater: `FEED_BASE_URL` wird bereits in `test_meteoalarm_feed_italien.py` per `monkeypatch.setattr` auf einen lokalen echten HTTP-Server umgelenkt. Gleich dazu werden `meteoalarm_feed.TIMEOUT` und `meteoalarm_feed.DE_TIMEOUT` als Modul-Attribute im Test skaliert (z. B. allgemeine Frist 1 s, DE read 3 s, Server verzoegert 2 s), und `_cache` wird je Test geleert. Der Abruf selbst laeuft echt ueber `httpx` gegen einen echten lokalen Server.

Alternativen und Entscheidungsfolgen:

| Variante | Bewertung |
|---|---|
| A: DE-Frist read=50 s, andere 15 s (gewaehlt) | alle Messwerte gelingen, 15 s Reserve zur Spitze von 35 s, ca. 10 LoC |
| A': read=60 s | nur 11 s Luft zum Go-Budget (289 von 300); ein Reissen trifft alle Alarme des Nutzers |
| B: A plus letzter guter Stand bei Fehlschlag | 60-90 LoC, 3 Dateien; nur mit Marker "Stand von" und ehrlichem Journal (ADR-0018); erst wenn A nicht reicht |
| C: Hintergrund-Vorwaermer (Go-Takt) | 150-250 LoC, 4-5 Dateien; Nutzerlauf wartet nie; faellig, falls die Antwortzeit ueber Tage ueber 45 s steigt |
| D: DE direkt ueber DWD | wuerde die Entscheidung "MeteoAlarm als gemeinsame Quelle" (#1681, `feat_1681_meteoalarm_de.md`) kippen und braucht ein neues ADR; nicht verfolgt |

Kippt A: Antwortzeit steigt dauerhaft ueber 45 s, dann C (oder B).

## Expected Behavior

- **Input:** Abruf des MeteoAlarm-Feeds fuer ein Land ueber `_get_cached_feed(country)`.
- **Output:** DE: Feed wird geliefert, wenn die Antwortkoepfe innerhalb von 50 s eintreffen (Verbindungsaufbau max. 5 s); andere Laender: wie bisher 15 s. Bei Ueberschreitung bleibt es beim bisherigen Fehlerpfad (`None`, Fehlschlag 60 s gecacht, Journal-Zeile "DE-Abruf fehlgeschlagen").
- **Side effects:** Im Fehlerfall wartet ein DE-Abruf bis zu 55 s statt 15 s; Zeitbudget des Alarmlaufs bleibt innerhalb von Go-`alertWaitBudget`. Keine neuen Abhaengigkeiten, Berechtigungen oder Speicherschluessel.

## Test Plan

### Automated Tests (TDD RED)

Neue Datei `tests/tdd/test_meteoalarm_feed_de_timeout.py`, lokaler verzoegernder HTTP-Server, Fristen im Test skaliert, kein Mock.

- [ ] Test 1: GIVEN lokaler Server antwortet nach Verzoegerung > allgemeiner Frist, aber < DE-Lesefrist / WHEN `_get_cached_feed("DE")` / THEN Feed wird geliefert (rot vor dem Fix).
- [ ] Test 2: GIVEN gleicher Server mit gleicher Verzoegerung / WHEN `_get_cached_feed("AT")` / THEN `None` (Verengung auf DE).
- [ ] Test 3: GIVEN Server antwortet gar nicht / WHEN `_get_cached_feed("DE")` / THEN `None` innerhalb DE-Lesefrist + Toleranz.
- [ ] Test 4 (ohne Netz): Invarianten `connect + read + 10 <= 90` und `180 + 64 + (read - 15) <= alertWaitBudget` aus `scheduler.go`.
- [ ] Bestand: `tests/tdd/test_meteoalarm_feed_deutschland.py` und `tests/tdd/test_meteoalarm_feed_pt_nl_pl_live.py` (Schranke `TIMEOUT`) bleiben gruen.

## Acceptance Criteria

- **AC-1:** Given der MeteoAlarm-Server fuer Deutschland antwortet erst nach einer Wartezeit, die laenger als die allgemeine 15-s-Frist, aber kuerzer als die Deutschland-Frist ist / When Gregor die deutschen Warnungen abruft / Then liefert der Abruf die Warnungen, statt in einen Timeout zu laufen.
  - Test: lokaler verzoegernder HTTP-Server mit skalierten Fristen, Abruf fuer DE liefert den Feed.
- **AC-2:** Given derselbe verzoegerte Server und dieselbe Wartezeit / When Gregor stattdessen den Feed eines anderen Landes (z. B. Oesterreich) abruft / Then bleibt es bei der allgemeinen Frist und der Abruf scheitert wie bisher.
  - Test: gleicher Server, Abruf fuer AT liefert nichts; zeigt, dass nur Deutschland die laengere Frist hat.
- **AC-3:** Given der Deutschland-Feed antwortet gar nicht / When Gregor ihn abruft / Then gibt der Abruf spaetestens nach der Deutschland-Frist plus kleiner Toleranz auf und blockiert den Lauf nicht laenger.
  - Test: Server ohne Antwort, gemessene Dauer bis zum Fehlschlag liegt innerhalb Frist + Toleranz.
- **AC-4:** Given die Fristen sind konfiguriert / When die Zeitbudgets geprueft werden / Then reicht die Deutschland-Frist plus 10 s in die Wartezeit der Mitflieger (90 s), und Alarmlauf-Grenze plus 64 s Ueberhang plus Fristzuwachs bleibt unter dem im Go-Scheduler gelesenen Budget (300 s).
  - Test: Invarianten-Test ohne Netz liest `alertWaitBudget` aus `internal/scheduler/scheduler.go`; faellt rot, sobald eine Seite driftet.
- **AC-5:** Given der Fix ist auf Staging deployt / When ein echter Deutschland-Abruf gegen MeteoAlarm laeuft / Then gelingt er trotz echter Antwortzeit von bis zu 35 s und liefert deutsche Warnungen; nach Prod-Deploy zeigt das Prod-Journal 24 Stunden lang keine Zeile "meteoalarm_feed:DE-Abruf fehlgeschlagen" mit ReadTimeout, und der Heartbeat "Gregor20 Wetterquellen" bleibt gruen.
  - Test: in `/e2e-verify` ein echter DE-Abruf auf Staging mit gemessener Dauer; 24-h-Journalpruefung nach Prod-Deploy (`journalctl` auf `gregor-python`).

## Definition of Done

- AC-1 bis AC-4 durch Kerntests belegt, vorher rot, nachher grün; Bestandstests `test_meteoalarm_feed_deutschland.py` und `test_meteoalarm_feed_pt_nl_pl_live.py` grün.
- Adversary mit Mutations-Gegenprobe VERIFIED (z. B. `DE_TIMEOUT` für alle Länder, read zurück auf 15 s, Länderprüfung entfernt).
- Staging: echter DE-Abruf gelingt (AC-5, erster Teil); Prod-Deploy mit Selftest-Exit 0.
- 24-h-Nachweis im Prod-Journal (AC-5, zweiter Teil) als Termin vermerkt und geprüft, bevor das Issue geschlossen wird.

## Known Limitations

- Eine einzelne Antwort ueber 50 s scheitert weiterhin (Fehlschlag 60 s gecacht); dafuer greifen B/C, falls die Antwortzeit dauerhaft ueber 45 s liegt.
- Der DE-Abruf kann einen Alarmlauf um bis zu 35 s zusaetzlich verlaengern (innerhalb ADR-0038, 21 s Luft).
- Nicht-Ziele: Variante B (letzter guter Stand), C (Vorwaermer), D (DWD direkt); Meldetext "Anbieter nicht erreichbar" in `check-gregor20.sh` (henemm-infra); Nebenbefund #3835 (Waechter aggregiert je Anbieter, ein Land kann den Ausfall eines anderen verdecken, Epic #2261).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue; beachtet ADR-0038 (Zeitbudget Alarmlauf) und ADR-0018 (ehrliches Journal)
- **Rationale:** Parameteranpassung innerhalb bestehender Architektur. Ein neues ADR waere erst bei Variante D noetig (kippt die Entscheidung "MeteoAlarm als gemeinsame Quelle", #1681).

## Changelog

- 2026-12-12: Initial spec created (Issue #3833, Variante A, read=50 s)
