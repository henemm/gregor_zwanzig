---
entity_id: fix_3834_ensemble_kontingent
type: bugfix
created: 2026-12-12
updated: 2026-12-12
status: implemented
workflow: ensemble-kontingent-3834
supersedes: []
version: "1.0"
tags: [open-meteo, ensemble, kontingent, 429, cache, journal]
---

# Open-Meteo-Ensemble: Kontingentschutz (Cache, Single-Flight, 429-Pause, Test-Riegel)

## Approval

- [ ] Approved

## Purpose

Gregor holt Ensemble-Daten (Spread, Gewitteranteil) von `ensemble-api.open-meteo.com` ohne Cache und fragt nach einem 429 immer wieder neu an. Dadurch leeren Staging und Testläufe das Tageskontingent der gemeinsamen IP, und auch Prod bekommt dann 429. Die Änderung verhindert doppelte Abrufe, zieht sich bei 429 zurück und hält den Kern-Testlauf vom echten Host fern (Issue #3834).

## Source

- **File:** `src/providers/ensemble_cache.py` (neu), `src/providers/openmeteo.py`
- **Identifier:** `ensemble_cache.*` (neu), `OpenMeteoProvider._fetch_ensemble_spread` (wird dünner Wrapper)

Schicht: Python-Core (`src/providers/`, `src/app/`). Keine Frontend-, keine Go-Änderung. Kein Trip/Ortsvergleich-Pendant nötig: der einzige Netzweg wird für beide gemeinsam geschützt. Keine Nutzerdaten betroffen (Wetterdaten sind punktbezogen, nicht nutzerbezogen), daher kein Zwei-Nutzer-Test. Kanäle: Inhalt der Briefings bleibt gleich, bei Pause fehlen Spread/Gewitteranteil still wie heute (best-effort) in allen vier Kanälen.

## Estimated Scope

- **LoC:** ~170-210 App-Code, dazu Testcode
- **Files:** 4 App-Dateien (`ensemble_cache.py` neu, `openmeteo.py`, `enrichment_health.py`, `egress_guard.py`) + `tests/conftest.py` + neue Tests unter `tests/tdd/`
- **Effort:** medium

## Scope

- **In Scope:** Cache und Single-Flight für Ensemble-Abrufe am einzigen Netzweg `_fetch_ensemble_spread` (wirkt für Trip-Briefing, Alarme und Ortsvergleich), Pause bei 429 mit Zustandsdatei, Journaleintrag `ensemble`/`self_throttled`, Test-Riegel für den echten Ensemble-Host im Kern-Testlauf, Kommentar im Egress-Wächter.
- **Out of Scope:** Überwachungsprobe `check-gregor20.sh` (henemm-infra#648), Sperre des Hosts für Staging (#3348 bleibt), Reduktion der Modelle (#1983), bezahlter Schlüssel, Go- und Frontend-Änderungen, Cache für andere Open-Meteo-Endpunkte.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `services.forecast_budget.sekunden_bis_utc_mitternacht` | module | Dauer der Tages-Pause bis 00:00 UTC |
| `providers.enrichment_health` | module | Journal-Pfad `ensemble`, Ausgang `self_throttled` |
| `internal/scheduler/enrichment_health.go` | Go-Aggregator | gruppiert generisch nach `path`; keine Änderung nötig |
| `app.egress_guard` | module | Host-Freigabe für Staging aus #3348 bleibt; nur Kommentar |
| `tests/conftest.py::_install_mail_riegel` | Testmuster | Vorbild für den Host-Riegel (#3656) |
| #3348 | Spec `fix_3348_ensemble_egress.md` | Staging braucht den Ensemble-Host (Großwetterlage) |
| #1983 | Feature | Ensemble-Gewitteranteil; Cache darf keine falschen Zeitfenster liefern |

`services.file_lock` wird nicht benötigt: je Instanz läuft ein uvicorn-Prozess, Zustandsdatei wird atomar ersetzt.

## Implementation Details

Ursachen (belegt in `docs/context/ensemble-kontingent-3834.md`): (1) Mehrfachabruf desselben Punkts+Tags je Trip-Lauf (Briefing, Trend, Gewitter-/Wetterlage-Fallback, parallele Etappen) ohne Cache oder Single-Flight; (2) kein Rückzug bei 429; (3) Kern-Tests erreichen den echten Host (Egress-Wächter lässt ihn als `TEST_ACCESS` durch, Kommentar „kontingentfrei" ist falsch).

Gewählt ist Variante A. Verworfen: B (nur Pause, wirkt zu spät), C (ein Modell, kippt #1983), D (bezahlter Schlüssel, kippt „kostenfreie Quellen", Symptom statt Ursache; bleibt Rückfallebene, falls Staging nach A weiter über 50 % des Kontingents braucht). Ein neues ADR ist nicht nötig.

1. **`src/providers/ensemble_cache.py` (neu):** Modul-Cache im Provider-Pfad.
   - Schlüssel: (Host, lat/lon auf 3 Dezimalen, `int(round(elevation))` oder `None`, `start_date`, `end_date` als `%Y-%m-%d`). Exakte Gleichheit, keine „Covers"-Regel.
   - TTL 3 h bei Erfolg, 10 min Negativ-Cache für leere Antwort/Fehler, höchstens 256 Einträge (älteste fliegen raus). Ergebnis als flache Dict-Kopie (`EnsembleHourStats` ist ein unveränderliches `NamedTuple`).
   - Single-Flight: ein Lock je Schlüssel mit Double-Check; parallele Aufrufer warten auf das Ergebnis des ersten.
   - 429-Pause: Antwort 429 mit „Daily" im Body → Pause bis 00:00 UTC (`sekunden_bis_utc_mitternacht`), anderes 429 → 15 min. Zustand im Speicher und als JSON unter `<Datenwurzel>/diagnostics/` (atomar per temporärer Datei + Ersetzen, fail-open bei Lese-/Schreibfehlern). Während der Pause kein Netzaufruf, Rückgabe `{}`.
   - Journal: beim Eintritt in die Pause (nicht bei jedem blockierten Aufruf) genau ein `log_enrichment_call(PATH_ENSEMBLE, OUTCOME_SELF_THROTTLED, detail="429_daily"|"429_short")`.
   - Reset-Funktion für Tests (Cache, Locks, Pause).
2. **`src/providers/openmeteo.py`:** `_fetch_ensemble_spread` ruft den Cache mit dem bisherigen Netzabruf als Ladefunktion auf; Ergebnisformat unverändert.
3. **`src/providers/enrichment_health.py`:** neue Konstante `PATH_ENSEMBLE = "ensemble"`.
4. **`src/app/egress_guard.py`:** nur Kommentar bei Zeile 35 korrigieren (Tageskontingent je IP, #3834); Freigabe bleibt.
5. **`tests/conftest.py`:** Test-Riegel nach Muster `_install_mail_riegel`: Im Kern-Testlauf ist der Host `ensemble-api.open-meteo.com` gesperrt (Fehlermeldung nennt #3834). Ausgenommen: Tests mit Marker `live`/`staging`, lokale Ersatzserver und Tests, die `ENSEMBLE_BASE_HOST` bzw. `ensemble_base_host` umlenken. Dazu autouse-Reset von Cache, Locks und Pause je Test (Datenwurzel ist je Funktion bereits umgeleitet).

Überwachungsprobe ist nicht Teil dieser Spec (henemm-infra#648).

## Expected Behavior

- **Input:** Aufruf von `_fetch_ensemble_spread` für Punkt, Höhe und Zeitfenster.
- **Output:** Dict der Ensemble-Stundenwerte wie bisher; bei Pause oder Fehler `{}`.
- **Side effects:** Zustandsdatei unter `diagnostics/`; ein Journaleintrag je Eintritt in die Pause; weniger Aufrufe in `openmeteo_calls.jsonl`.

## Acceptance Criteria

Alle Tests laufen deterministisch gegen einen lokalen Ersatzserver (echter HTTP-Server auf localhost, der Aufrufe zählt und 429 liefern kann), ohne Mock-Theater.

- **AC-1:** Given ein Ersatzserver, der Ensemble-Aufrufe zählt / When derselbe Punkt mit gleicher Höhe und gleichem Zeitfenster mehrfach nacheinander abgerufen wird / Then geht genau 1 Netzaufruf raus und alle Aufrufe liefern dieselben Werte.
  - Test: Trip-Lauf mit mehreren Etappen am selben Punkt verbraucht 1 statt 4-6 Aufrufe.

- **AC-2:** Given ein Ersatzserver mit künstlicher Antwortverzögerung / When mehrere Threads gleichzeitig denselben Schlüssel abrufen / Then geht genau 1 Netzaufruf raus (Single-Flight) und alle Threads erhalten das Ergebnis.
  - Test: parallele Etappen-Abrufe (`_abrufe_fuer_etappen`) lösen nur einen Aufruf aus.

- **AC-3:** Given ein bereits gecachter Abruf / When ein anderes Datumsfenster, ein anderer Punkt (3. Dezimale) oder eine andere gerundete Höhe angefragt wird / Then gibt es einen eigenen Netzaufruf und keine Werte aus dem falschen Zeitfenster (#1983).
  - Test: Gewitteranteil für Tag B stammt nie aus der Antwort für Tag A.

- **AC-4:** Given ein Ersatzserver, der mit 429 und Body „Daily API request limit exceeded" antwortet / When ein Abruf scheitert und danach beliebige weitere Abrufe (auch für andere Schlüssel) folgen / Then gehen bis 00:00 UTC keine weiteren Netzaufrufe raus und alle liefern `{}`.
  - Test: Zähler des Ersatzservers bleibt nach dem 429 bei 1.

- **AC-5:** Given eine Tages-Pause ist aktiv / When Cache und Speicherzustand zurückgesetzt werden (Simulation Neustart) und erneut abgerufen wird / Then liest der Provider die Pause aus der Datei unter `diagnostics/` und sendet weiterhin keinen Netzaufruf; nach Ablauf (Zeitpunkt nach 00:00 UTC) geht wieder ein Aufruf raus.
  - Test: Pause übersteht Neustart; beschädigte oder fehlende Datei führt zu fail-open (normaler Abruf), nicht zu einem Absturz.

- **AC-6:** Given ein Ersatzserver, der mit 429 ohne „Daily" antwortet / When ein Abruf scheitert / Then gelten 15 Minuten Pause, danach (Zeit vorgestellt) wird wieder abgerufen.
  - Test: kein Netzaufruf in der Pause, genau ein Netzaufruf nach 15 Minuten.

- **AC-7:** Given eine 429-Pause tritt ein und es folgen viele blockierte Abrufe / When das Enrichment-Journal gelesen wird / Then steht genau 1 Eintrag mit Pfad `ensemble`, Ausgang `self_throttled` und Detail `429_daily` bzw. `429_short`.
  - Test: Eintrag erscheint beim Eintritt, nicht bei jedem blockierten Aufruf.

- **AC-8:** Given der Kern-Testlauf (ohne Marker `live`/`staging`) / When ein Test den Provider mit Standard-Host `ensemble-api.open-meteo.com` abrufen lässt / Then wird der Zugriff vom Test-Riegel mit Hinweis auf #3834 gestoppt und erreicht den echten Host nicht; lokale Ersatzserver und `ensemble_base_host`-Umlenkungen funktionieren weiter.
  - Test: Riegel sperrt echten Host, lässt `127.0.0.1` und umgelenkten Host durch.

- **AC-9:** Given die Staging-Freigabe aus #3348 / When der bestehende Test `tests/tdd/test_egress_ensemble_host_freigabe.py` läuft / Then bleibt er grün, und der Egress-Wächter erlaubt den Ensemble-Host in Staging unverändert.
  - Test: Großwetterlage in Staging-Mails bleibt möglich.

- **AC-10:** Given Staging läuft mit Trips nach der Auslieferung / When die Ensemble-Aufrufe je UTC-Tag in `diagnostics/openmeteo_calls.jsonl` nach Status gezählt und mit der Ausgangstabelle verglichen werden (Staging 112-386 je Tag, davon 7-57 mit 429; Prod ~6) / Then liegt Staging bei etwa 60-110 Aufrufen je Tag mit höchstens einem 429 je Pause, und `enrichment_health` zeigt höchstens einen `self_throttled`-Eintrag je Instanz und Tag.
  - Test: Staging-Nachweis in `/e2e-verify` (Staging hat seit 06.12. keinen Verkehr, daher braucht die Nachher-Messung einen Staging-Lauf mit Trips).

## Test Plan

- **Kern-Schicht (deterministisch, ohne Netz):** neue Tests unter `tests/tdd/test_ensemble_kontingent_3834.py` gegen einen echten lokalen HTTP-Ersatzserver (zählt Aufrufe, liefert wahlweise 200, 429 mit/ohne „Daily", Verzögerung) für AC-1 bis AC-8; Zeit wird über injizierbare Uhr vorgestellt, nicht per `patch()`.
- **Bestand:** `tests/tdd/test_egress_ensemble_host_freigabe.py` (AC-9) und `tests/tdd/test_thunder_modelllauf_mehrheit.py` bleiben grün; Cache-Reset je Test verhindert Übersprechen.
- **Mutations-Gegenprobe:** Cache-Schlüssel ohne Datum, fehlender Lock, Pause nicht persistiert, Journal bei jedem blockierten Aufruf, Riegel entfernt: jede Verfälschung muss einen Test rot machen.
- **Live-Schicht (`/e2e-verify`):** AC-10 auf Staging mit Trip-Lauf, Zählung in `diagnostics/openmeteo_calls.jsonl` und `enrichment_health`.

## Definition of Done

- Alle AC-1 bis AC-9 als Kern-Tests zuerst rot, dann grün; bestehende Ensemble-Tests grün.
- Alle 6 CI-Checks grün, Adversary-Verdict VERIFIED inkl. Mutations-Gegenprobe.
- AC-10 auf Staging gemessen und im Issue #3834 mit Vorher/Nachher-Zahlen dokumentiert.
- Prod-Deploy mit Selftest-Exit 0; Spec auf `implemented`, Doku (`docs/reference/decision_matrix.md` Provider-Abschnitt Ensemble) nachgezogen.

## Known Limitations

Annahmen und offene Punkte:

- **Body-Wortlaut:** Die Tageslimit-Erkennung nimmt an, dass der 429-Body „Daily" enthält („Daily API request limit exceeded" laut Issue). Der Wortlaut ist nicht live bestätigt. Ist „Daily" nicht enthalten, greift die kurze Pause von 15 Minuten; das ist sicher, aber weniger sparsam. Groß-/Kleinschreibung wird ignoriert.
- **Gewichtung:** ~35 Gewichtungseinheiten je Ensemble-Aufruf und 10.000 Einheiten Tageskontingent sind unbestätigt; alle Mengenangaben sind Größenordnungen. Die Zielwerte in AC-10 sind Richtwerte, kein harter Grenzwert.
- Bei Pause fehlen Spread und Gewitteranteil still (best-effort wie heute).
- Cache liegt im Speicher je Prozess; nach Neustart ist er leer (gewollt, nur die Pause wird persistiert).
- Testläufe in Worktrees und Überwachungsprobe (henemm-infra#648) bleiben außerhalb dieser Änderung; der Riegel deckt nur den Kern-Testlauf ab.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Cache und Rückzug am bestehenden Netzweg ändern keine Entscheidungsfläche. Die Freigabe des Hosts für Staging (#3348) bleibt unangetastet, der Schutz kommt über Cache, Pause und Test-Riegel statt über eine Sperre.

## Changelog

- 2026-12-12: Initial spec created
