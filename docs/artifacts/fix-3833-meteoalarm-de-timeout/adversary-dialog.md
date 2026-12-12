# Adversary Dialog — fix-3833-meteoalarm-de-timeout
Spec: docs/specs/modules/fix_3833_meteoalarm_de_timeout.md
Datum: 2026-12-12 12:21

## Checkliste
- [x] **Input:** Abruf des MeteoAlarm-Feeds fuer ein Land ueber `_get_cached_feed(country)`. [Belegt: Abruf ueber _get_cached_feed, meteoalarm_feed.py:319; alle Tests rufen diesen Wirkort.]
- [x] **Output:** DE: Feed wird geliefert, wenn die Antwortkoepfe innerhalb von 50 s eintreffen (Verbindungsaufbau max. 5 s); andere Laender: wie bisher 15 s. Bei Ueberschreitung bleibt es beim bisherigen Fehlerpfad (`None`, Fehlschlag 60 s gecacht, Journal-Zeile "DE-Abruf fehlgeschlagen"). [Belegt: DE_TIMEOUT connect 5/read 50 (meteoalarm_feed.py:101), andere Laender TIMEOUT 15.0; Fehlerpfad unveraendert ueber warn_egress.cached_fetch; Mutationen a/c/d rot.]
- [x] **Side effects:** Im Fehlerfall wartet ein DE-Abruf bis zu 55 s statt 15 s; Zeitbudget des Alarmlaufs bleibt innerhalb von Go-`alertWaitBudget`. Keine neuen Abhaengigkeiten, Berechtigungen oder Speicherschluessel. [Belegt: AC-4-Invariante 180+64+35=279<=300 aus scheduler.go:312; keine neuen Abhaengigkeiten, warn_egress.py:51 nur Kommentar.]
- [x] **AC-1:** Given der MeteoAlarm-Server fuer Deutschland antwortet erst nach einer Wartezeit, die laenger als die allgemeine 15-s-Frist, aber kuerzer als die Deutschland-Frist ist / When Gregor die deutschen Warnungen abruft / Then liefert der Abruf die Warnungen, statt in einen Timeout zu laufen. [Belegt: test_meteoalarm_feed_de_timeout AC-1 gruen gegen echten verzoegernden lokalen Server; Mutation c rot.]
- [x] **AC-2:** Given derselbe verzoegerte Server und dieselbe Wartezeit / When Gregor stattdessen den Feed eines anderen Landes (z. B. Oesterreich) abruft / Then bleibt es bei der allgemeinen Frist und der Abruf scheitert wie bisher. [Belegt: AC-2-Test gleicher Server, AT liefert None; Mutation a rot.]
- [x] **AC-3:** Given der Deutschland-Feed antwortet gar nicht / When Gregor ihn abruft / Then gibt der Abruf spaetestens nach der Deutschland-Frist plus kleiner Toleranz auf und blockiert den Lauf nicht laenger. [Belegt: AC-3-Test misst Dauer zwischen DE-read-0,5 und DE-read+2 s; Mutationen c/d rot.]
- [x] **AC-4:** Given die Fristen sind konfiguriert / When die Zeitbudgets geprueft werden / Then reicht die Deutschland-Frist plus 10 s in die Wartezeit der Mitflieger (90 s), und Alarmlauf-Grenze plus 64 s Ueberhang plus Fristzuwachs bleibt unter dem im Go-Scheduler gelesenen Budget (300 s). [Belegt: Invarianten-Test liest alertWaitBudget aus scheduler.go; Mutationen b, e, connect=30, read=200 rot.]
- [x] **AC-5:** Given der Fix ist auf Staging deployt / When ein echter Deutschland-Abruf gegen MeteoAlarm laeuft / Then gelingt er trotz echter Antwortzeit von bis zu 35 s und liefert deutsche Warnungen; nach Prod-Deploy zeigt das Prod-Journal 24 Stunden lang keine Zeile "meteoalarm_feed:DE-Abruf fehlgeschlagen" mit ReadTimeout, und der Heartbeat "Gregor20 Wetterquellen" bleibt gruen. [Belegt (Kern-Schicht): AC-1 bis AC-4. Steht aus: echter DE-Abruf auf Staging laut Spec ausschliesslich in /e2e-verify, 24-h-Journalpruefung nach Prod-Deploy als Termin.]

## Dialog

### Runde 1
**Adversary:**
Code reference: src/services/official_alerts/meteoalarm_feed.py:101 (DE_TIMEOUT connect 5/read 50) und :319 (Auswahl `country == "DE"`, zur Aufrufzeit gelesen).
Code reference: src/services/official_alerts/warn_egress.py:51 (nur Kommentar, Wert 90.0 unveraendert).
Baseline: 29 Tests gruen (de_timeout, deutschland, italien); Ausgabe docs/artifacts/fix-3833-meteoalarm-de-timeout/adversary-pytest-baseline.txt.
Mutationen (String-Ersetzung, Sicherung im Scratch, danach per diff identisch wiederhergestellt):
- (a) DE_TIMEOUT fuer alle Laender: rot (ac2).
- (b) read=15: rot (ac4).
- (c) Pruefung entfernt: rot (ac1, ac3); Ländercode "AT" statt "DE": rot (ac1, ac2, ac3).
- (d) Timeout beim Import eingefroren (Modul-Konstanten): rot (ac2, ac3). Default-Argument in der inneren Funktion ist aequivalent (wird je Aufruf ausgewertet), kein Fehler.
- (e) WARN_FLIGHT_WAIT_TIMEOUT_S=50: rot (ac4). Zusatz: connect=30 rot, read=200 rot (ac4).
**Implementierer:** keine Rueckfrage noetig.

### Runde 2
**Adversary:**
Zweite Pflichtfrage: Tests pruefen Verschiedenheit (AC-2 nutzt gleichen Server, DE vs AT), Wirkort ist `_get_cached_feed` ueber echten httpx + lokalen Server, kein Mock. AC-3 prueft Untergrenze und Obergrenze. AC-4 liest alertWaitBudget=300 aus scheduler.go (scheduler.go:312). Rest-Hinweis (LOW, kein Blocker): Skalierung im Test ersetzt DE_TIMEOUT/TIMEOUT per monkeypatch; die unskalierten Produktivwerte sind nur ueber AC-4 (Konstanten) gebunden, dort aber dicht. AC-5 (Staging/Prod live, 24-h-Journal) hier nicht pruefbar, offen fuer /e2e-verify.
git diff --stat: nur meteoalarm_feed.py (+7/-2) und warn_egress.py (+2), Inhalt identisch zum Ausgangsstand.
**Implementierer:** keine Einwaende.

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict
VERDICT: VERIFIED

AC-1 bis AC-4 bewiesen, AC-5 offen fuer /e2e-verify.

## Geprüfte Dateien

- sha256:8827cd8fae3231dce66686ff0c7837ca7697c0214dfa291ba6f5d372f5a17176  src/services/official_alerts/meteoalarm_feed.py
- sha256:2c552c8ccc544c910e789db8549173f3fa39a883ad1be3a0167c82f1c79b2861  src/services/official_alerts/warn_egress.py

## Prüfbasis

- base: 7230b7ae2360072314615de66c492b2ac5b3b08d
- blob:0c43f3b52d2283253cec0c443de7cb9e83302b3d  src/services/official_alerts/meteoalarm_feed.py
- blob:47f31a0e73b4d1ca64e87b4dd8e7237c69af8ba0  src/services/official_alerts/warn_egress.py
- fp:18963fac1d894f072cec48f7f6bd4da28d93da31a3e24afcaa1fde22aaf6f920  src/services/official_alerts/meteoalarm_feed.py
- fp:d7f2aa9781006b2166745f4bf4a9984869a213391f43f0870ee83fc94a4e0690  src/services/official_alerts/warn_egress.py

## Geprüfte Dateien

- sha256:8827cd8fae3231dce66686ff0c7837ca7697c0214dfa291ba6f5d372f5a17176  src/services/official_alerts/meteoalarm_feed.py
- sha256:2c552c8ccc544c910e789db8549173f3fa39a883ad1be3a0167c82f1c79b2861  src/services/official_alerts/warn_egress.py

## Prüfbasis

- base: 7230b7ae2360072314615de66c492b2ac5b3b08d
- blob:0c43f3b52d2283253cec0c443de7cb9e83302b3d  src/services/official_alerts/meteoalarm_feed.py
- blob:47f31a0e73b4d1ca64e87b4dd8e7237c69af8ba0  src/services/official_alerts/warn_egress.py
- fp:18963fac1d894f072cec48f7f6bd4da28d93da31a3e24afcaa1fde22aaf6f920  src/services/official_alerts/meteoalarm_feed.py
- fp:d7f2aa9781006b2166745f4bf4a9984869a213391f43f0870ee83fc94a4e0690  src/services/official_alerts/warn_egress.py

## Geprüfte Dateien

- sha256:8827cd8fae3231dce66686ff0c7837ca7697c0214dfa291ba6f5d372f5a17176  src/services/official_alerts/meteoalarm_feed.py
- sha256:2c552c8ccc544c910e789db8549173f3fa39a883ad1be3a0167c82f1c79b2861  src/services/official_alerts/warn_egress.py

## Prüfbasis

- base: 7230b7ae2360072314615de66c492b2ac5b3b08d
- blob:0c43f3b52d2283253cec0c443de7cb9e83302b3d  src/services/official_alerts/meteoalarm_feed.py
- blob:47f31a0e73b4d1ca64e87b4dd8e7237c69af8ba0  src/services/official_alerts/warn_egress.py
- fp:18963fac1d894f072cec48f7f6bd4da28d93da31a3e24afcaa1fde22aaf6f920  src/services/official_alerts/meteoalarm_feed.py
- fp:d7f2aa9781006b2166745f4bf4a9984869a213391f43f0870ee83fc94a4e0690  src/services/official_alerts/warn_egress.py
