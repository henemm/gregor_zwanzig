# Adversary Dialog — ensemble-kontingent-3834
Spec: docs/specs/modules/fix_3834_ensemble_kontingent.md
Datum: 2026-12-12 12:40

## Checkliste
- [x] **Input:** Aufruf von `_fetch_ensemble_spread` für Punkt, Höhe und Zeitfenster.
- [x] **Output:** Dict der Ensemble-Stundenwerte wie bisher; bei Pause oder Fehler `{}`.
- [x] **Side effects:** Zustandsdatei unter `diagnostics/`; ein Journaleintrag je Eintritt in die Pause; weniger Aufrufe in `openmeteo_calls.jsonl`.
- [x] **AC-1:** Given ein Ersatzserver, der Ensemble-Aufrufe zählt / When derselbe Punkt mit gleicher Höhe und gleichem Zeitfenster mehrfach nacheinander abgerufen wird / Then geht genau 1 Netzaufruf raus und alle Aufrufe liefern dieselben Werte.
- [x] **AC-2:** Given ein Ersatzserver mit künstlicher Antwortverzögerung / When mehrere Threads gleichzeitig denselben Schlüssel abrufen / Then geht genau 1 Netzaufruf raus (Single-Flight) und alle Threads erhalten das Ergebnis.
- [x] **AC-3:** Given ein bereits gecachter Abruf / When ein anderes Datumsfenster, ein anderer Punkt (3. Dezimale) oder eine andere gerundete Höhe angefragt wird / Then gibt es einen eigenen Netzaufruf und keine Werte aus dem falschen Zeitfenster (#1983).
- [x] **AC-4:** Given ein Ersatzserver, der mit 429 und Body „Daily API request limit exceeded" antwortet / When ein Abruf scheitert und danach beliebige weitere Abrufe (auch für andere Schlüssel) folgen / Then gehen bis 00:00 UTC keine weiteren Netzaufrufe raus und alle liefern `{}`.
- [x] **AC-5:** Given eine Tages-Pause ist aktiv / When Cache und Speicherzustand zurückgesetzt werden (Simulation Neustart) und erneut abgerufen wird / Then liest der Provider die Pause aus der Datei unter `diagnostics/` und sendet weiterhin keinen Netzaufruf; nach Ablauf (Zeitpunkt nach 00:00 UTC) geht wieder ein Aufruf raus.
- [x] **AC-6:** Given ein Ersatzserver, der mit 429 ohne „Daily" antwortet / When ein Abruf scheitert / Then gelten 15 Minuten Pause, danach (Zeit vorgestellt) wird wieder abgerufen.
- [x] **AC-7:** Given eine 429-Pause tritt ein und es folgen viele blockierte Abrufe / When das Enrichment-Journal gelesen wird / Then steht genau 1 Eintrag mit Pfad `ensemble`, Ausgang `self_throttled` und Detail `429_daily` bzw. `429_short`.
- [x] **AC-8:** Given der Kern-Testlauf (ohne Marker `live`/`staging`) / When ein Test den Provider mit Standard-Host `ensemble-api.open-meteo.com` abrufen lässt / Then wird der Zugriff vom Test-Riegel mit Hinweis auf #3834 gestoppt und erreicht den echten Host nicht; lokale Ersatzserver und `ensemble_base_host`-Umlenkungen funktionieren weiter.
- [x] **AC-9:** Given die Staging-Freigabe aus #3348 / When der bestehende Test `tests/tdd/test_egress_ensemble_host_freigabe.py` läuft / Then bleibt er grün, und der Egress-Wächter erlaubt den Ensemble-Host in Staging unverändert.
- [x] **AC-10:** Given Staging läuft mit Trips nach der Auslieferung / When die Ensemble-Aufrufe je UTC-Tag in `diagnostics/openmeteo_calls.jsonl` nach Status gezählt und mit der Ausgangstabelle verglichen werden (Staging 112-386 je Tag, davon 7-57 mit 429; Prod ~6) / Then liegt Staging bei etwa 60-110 Aufrufen je Tag mit höchstens einem 429 je Pause, und `enrichment_health` zeigt höchstens einen `self_throttled`-Eintrag je Instanz und Tag.

## Dialog

### Runde 1
**Adversary:** Tests 49 passed (docs/artifacts/ensemble-kontingent-3834/adversary-test-output.txt). Beweise (Code reference):
- Input/Output: src/providers/openmeteo.py:807-818 (Wrapper, Format unveraendert, `{}` bei Pause) PROVEN.
- Side effects: src/providers/ensemble_cache.py:99-111 (atomare Pausedatei), :114-133 (1 Journal je Eintritt); Realprobe mit echter Uhr und 5 parallelen Schluesseln: 1 Journaleintrag, Pause bis 00:00 UTC. PROVEN.
- AC-1 ensemble_cache.py:176-190, test_ac1_*; AC-2 :158-161/:181 test_ac2_* (Mutation no_doublecheck/lock_per_call rot); AC-3 :64-76 test_ac3_* (lat/lon/Hoehe rot, aber start/end einzeln NICHT, F-ADV1); AC-4 melde_429 + openmeteo.py:854-858; AC-5 :84-96 (read_file/no_write rot); AC-6 kurz5/kurz30 rot; AC-7 no_journal rot, Guard :129 ungeprueft (F-ADV3); AC-8 conftest.py:1359-1385 (riegel_host, riegel_not_installed rot); AC-9 test_egress_ensemble_host_freigabe gruen; AC-10 nachzuweisen in /e2e-verify nach Deploy (kein BROKEN).
- Mutationen: 36 getestet, 27 rot, 9 ueberlebt (siehe Befunde).
**Implementierer:** Belege bestaetigt; Zieltests 28 gruen, Regressionssatz 3949 gruen.

Code reference: src/providers/openmeteo.py:858 (melde_429 vor raise_for_status).

Code reference: src/providers/ensemble_cache.py:122 (melde_429, Pause und ein Journaleintrag).

Code reference: src/providers/enrichment_health.py:40 (PATH_ENSEMBLE).

Code reference: src/app/egress_guard.py:38 (Ensemble-Host bleibt TEST_ACCESS, nur Kommentar, AC-9).

### Runde 2
**Adversary:** Befunde: F-ADV1 (MEDIUM) Schluessel start/end einzeln nicht getestet; F-ADV2 (MEDIUM) Default-Uhr ohne tz nicht getestet (ensemble_cache.py:44); F-ADV3 (LOW) Journal-Guard bei parallelen 429 ungeprueft (:129); F-ADV4 (LOW) Dict-Kopie (Cross-User-Mutation) ungeprueft (:140,:148,:190); F-ADV5 (LOW) Schreibfehler-fail-open und naive Datei-Zeit ungeprueft (:77,:101); F-ADV6 (LOW) conftest-autouse-Reset ungeprueft (conftest.py:1392); F-ADV7 (LOW) _key_locks wachsen unbegrenzt (:158). Aequivalent: 'Pause-Ergebnis nicht cachen' (15 min Pause > 10 min Negativ-Cache).
**Implementierer:** Alle Befunde mit Tests geschlossen, jeder Test gegen die passende Verfaelschung rot geprueft: F-ADV1 test_f001_nur_start_oder_nur_end_anders_eigener_aufruf; F-ADV2 test_f002_echte_uhr_pause_utc_hoechstens_24h; F-ADV3 test_f003_zwei_threads_429_gleichzeitig_ein_journaleintrag; F-ADV4 test_f004_veraendertes_ergebnis_veraendert_den_cache_nicht; F-ADV5 test_f005_* (3 Tests); F-ADV7 Lock je Schluessel wird im finally freigegeben, test_f007_schluessel_locks_wachsen_nicht. F-ADV6 indirekt: Gewittertest setzt den Cache selbst zurueck, die autouse-Fixture ist Absicherung ohne eigene Zusicherung. Zieltests 37 gruen, Regressionssatz 3958 gruen, 0 Fehler.

Code reference: src/providers/ensemble_cache.py:194 (abrufen mit Single-Flight und Lock-Freigabe).

### Nachtrag Fix-Runde (Protokoll-Race)
**Befund (Volllauf):** test_f003 liess `call_log.DIAGNOSTICS_PATH` per unsynchronisiertem Umschalten in `_log_api_call` auf einem fremden Pfad stehen; test_diagnostics_path_resolution.py wurde timing-abhaengig rot (Ausgangsstand gruen).
**Implementierer:** `log_api_call` bekommt optionalen `path`, der Wrapper reicht den Override durch statt global umzuschalten. Neuer Test test_parallel_log_api_call_leaves_call_log_global_untouched (16 Threads x 20, Barriere) gegen alten Code 3/3 rot, danach 3/3 gruen; Paar Zieltests + Diagnose-Pfadtests 5/5 gruen; QA-Lauf 2702 passed.

Code reference: src/providers/call_log.py:113 (log_api_call mit optionalem path)

Code reference: src/providers/openmeteo.py:630 (_log_api_call reicht path durch, kein globales Umschalten)


## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict

VERDICT: VERIFIED

Keine Spec-Verletzung; die 7 Testluecken aus Runde 2 sind mit Tests geschlossen (Runde-2-Antwort). AC-10 wird in /e2e-verify nachgewiesen.

## Geprüfte Dateien

- sha256:7b6b355613b2567b18052809d262cc39e197ffd29d76513a0c9f5bbb51c5d9fb  src/app/egress_guard.py
- sha256:06bb907f3be0044a24a25148c42af5048543973bd5b7c442bd695ba646df3907  src/providers/call_log.py
- sha256:07fde030a3ed4ae746fb51a5f7c7c0450e97f8ed3762d4140cfc11bcbb33155c  src/providers/enrichment_health.py
- sha256:80393319200743fb397b426540e7e939a6b2d3dd0f70089f6ba67ad1f5d19d4d  src/providers/ensemble_cache.py
- sha256:ed267c9b3980991f6fc663bb06916de9713bde065394225e88db54fa84155a8a  src/providers/openmeteo.py

## Prüfbasis

- base: 7230b7ae2360072314615de66c492b2ac5b3b08d
- blob:96dc54f486c6c179f36d61f4d11c1d155da3cf01  src/app/egress_guard.py
- blob:d4de904269c21245f50959380ca32f90e4d2622a  src/providers/call_log.py
- blob:573a768a32687b23eb2b2ba47b632d45f0f6dbb0  src/providers/enrichment_health.py
- blob:23c5f22daf32cc78fc88a2d6600520a8a767dc91  src/providers/ensemble_cache.py
- blob:c27d282ec2e0e824db728f2c16983af002bdd78c  src/providers/openmeteo.py
- fp:8e8feda8ae12d06c3716e578c0c9c5b28b0fdcb8746385d8cc466582ff35dce4  src/app/egress_guard.py
- fp:2267b3407d9d8ef771bffe49da8fbbce43c720e80a76aaa36bd4f13761cc83d4  src/providers/call_log.py
- fp:029181d005ad2b5fc449313b1300da4ff64940bbd4b890df4a695bcd12d957c6  src/providers/enrichment_health.py
- fp:812ce0a25770a1b1ba4ea85479218a55139147cbd3583c3acaa97bfb7e69f026  src/providers/ensemble_cache.py
- fp:d5fd4f7c70b620977f55f2f36fe231c6a1ffb7f0c8d3979b48f47234868a977d  src/providers/openmeteo.py
