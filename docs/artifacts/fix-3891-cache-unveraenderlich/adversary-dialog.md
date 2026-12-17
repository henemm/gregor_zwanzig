# Adversary Dialog — fix-3891-cache-unveraenderlich
Spec: docs/specs/modules/fix_3891_cache_unveraenderlich.md
Datum: 2026-12-16 19:28

## Checkliste
- [x] **Input:** Mehrere Versände oder Abrufe desselben Orts innerhalb der Cache-Frist.
- [x] **Output:** Jeder Abruf startet von denselben Rohwerten; die Anpassung durch `_apply_ensemble_spreads` wirkt genau einmal je Abruf.
- [x] **Side effects:** keine; zusätzliche Kopie je Abruf (ca. 2 ms).
- [x] **AC-1:** Given ein Trip mit Gewitterstufe mittel und Modellanteil unter der Dämpfungsschwelle / When derselbe Trip dreimal innerhalb der Cache-Frist verschickt wird / Then nennen alle drei Nachrichten dieselbe, einmal abgeschwächte Gewitterstufe.
- [x] **AC-2:** Given ein Trip, bei dem der Modellanteil die Anhebungsschwelle erreicht / When er mehrfach innerhalb der Cache-Frist verschickt wird / Then sind Gewitterstufe, Signal-Träger, Gewitterwahrscheinlichkeit, Streuung und Verlässlichkeit in allen Versänden gleich.
- [x] **AC-3:** Given zwei Segmente eines Trips, die dieselbe Reihe aus dem Cache bekommen / When der Versand läuft / Then wird jedes Segment genau einmal abgeschwächt, nicht doppelt.
- [x] **AC-4:** Given zwei gleichzeitige Abrufe desselben Orts, von denen einer im Single-Flight mitwartet / When der eine seine Anpassung vornimmt / Then bleiben die Werte des anderen unverändert.
- [x] **AC-5:** Given ein Trip-Versand hat den Punkt in den Cache geladen (auch für einen anderen Nutzer) / When danach ein Orte-Bericht oder Alarm denselben Punkt aus dem Cache liest / Then sieht er die unveränderten Rohwerte des Wetterdienstes.
- [x] **AC-6:** Given Gewittersignale fehlen beim Wetterdienst / When der Abruf aus dem Cache bedient wird / Then bleibt die Kennzeichnung `meta.thunder_unavailable` erhalten.
- [x] **AC-7:** Given mehrere Versände desselben Orts innerhalb der Cache-Frist / When sie ausgeführt werden / Then löst nur der erste einen Wetterabruf aus, Cache-Treffer und `fetched_at` verhalten sich wie bisher.

## Dialog

**Adversary:** Diff gelesen (1 Import, 1 Zeile `copy.deepcopy(timeseries)` am Anfang von `_aggregate_for_segment`; alle drei Wege Cache-Treffer :181, Flug-Leader/Wartende/Hit :305 laufen dort durch). Testlauf eigenerhoben: tests/tdd/test_3891_cache_unveraenderlich.py plus 8 Nachbarsuiten (single_flight, segment_weather_cache, unit/test_weather_cache, trip_segment_weather, segment_weather_metrics, provider_tz_normalization, trip_alert_parallel_fetch, briefing_parallel_mandanten): alle gruen (Ausgabe docs/artifacts/fix-3891-cache-unveraenderlich/adversary-testlauf.txt).
Beweise je Punkt: Input/Output/Side effects, AC-1, AC-2, AC-3, AC-5, AC-6, AC-7 PROVEN (Mutation M1 macht AC-1..5 + Meta-Test rot, Skript run.py; AC-6/AC-7 sichern Bestand und blieben unter allen Mutationen gruen, was erwartet ist). AC-4: Implementierung PROVEN, Absicherung durch den Test nur teilweise (F001).
Suche nach Wegen, Rohwerte doch zu aendern: Cache-Leser ausser SegmentWeatherService gibt es in src/api nicht (grep get_shared_weather_cache: nur segment_weather.py); alle Schreiber (_apply_ensemble_spreads, Radar-/Alarm-Anreicherung) arbeiten auf SegmentWeatherData.timeseries, das jetzt Kopie ist. Der Provider-eigene Cache (ensemble_cache, thunder_window_cache) ist getrennt. Die Zeitreihe wird im Leader erst nach `put` kopiert; Aenderung am Provider-Objekt nach put gibt es nicht.
Identitaet: grep nach id(...timeseries), `is`-Vergleichen von timeseries/data/meta in src und api: kein Treffer, niemand verlaesst sich auf Objektidentitaet. `filtered_ts` teilt meta mit der Kopie, nicht mit dem Cache (ok).
**Implementierer:** (nicht beteiligt, Kontext isoliert)

### Runde 2
**Adversary:** Mutations-Gegenprobe (Sicherung /tmp/claude-1000/s/168652869060/scratchpad/mut/segment_weather.py.orig, Skripte run.py/run2.py, nur Zielsuite test_3891). Zurueckkopiert, sha256 identisch (66f6ee1d...209da) nach jedem Lauf.

| Nr | Verfaelschung | rot? | Tests |
|----|---------------|------|-------|
| M1 | Kopie entfernt | ja | ac1, ac2, ac3, ac4, ac5, meta |
| M2 | copy.copy (flach) | ja | ac1..ac5, meta |
| M3 | Punkte flach, meta geteilt | ja | meta |
| M4 | Punkte+Signale tief, meta geteilt | ja | meta |
| M5 | Kopie nur bei Cache-Treffer | ja | ac1, ac2, ac5, meta |
| M6 | Kopie nur bei frischem Abruf (Wartende+Treffer ohne) | ja | ac1, ac2 (ac4/ac5 bleiben gruen!) |
| M7 | nur meta tief, Punkte geteilt | ja | ac1..ac5, meta |
| M8 | nur gefilterte Punkte kopiert, Rueckgabe Original | ja | ac1..ac5, meta |
| M9 | NUR Single-Flight-Wartender ohne Kopie | Runde 2: NEIN; Runde 3: ja | ac4_anpassung_des_mitwartenden |
| M10 | NUR Flug-Hit (leader_fn "hit") ohne Kopie | Runde 2: NEIN; Runde 3: ja | treffer_aus_vorgaenger_flug |
| M11 | NUR direkter Cache-Treffer ohne Kopie | ja | ac1, ac2 |
| M12 | NUR frischer Leader ohne Kopie | ja | ac1, ac2, ac5, meta |

M9: Der Wartende erhaelt die Cache-Reihe selbst; mutiert er sie (Ensemble-Anpassung), vergiftet er Cache und Leader. test_ac4 mutiert nur die Kopie des Leaders und prueft den Wartenden, mutiert nie den Wartenden und prueft Cache/Leader. Genau der Fall, den AC-4 verlangt ("der eine nimmt seine Anpassung vor, der andere bleibt unveraendert"), ist fuer die Rolle "Wartender passt an" ungeprueft. M10 (Flug-Hit) ist gar nicht abgedeckt.
Weitere Pruefung der Pflichtfrage: Zusicherung wirkt am Nutzerweg (Scheduler-Versand, AC-1/2 ueber echten Versand) und ist dort geprueft; M11/M12 beweisen das.
**Implementierer:** (nicht beteiligt)

### Runde 3
**Adversary:** Testdatei um `test_ac4_anpassung_des_mitwartenden_erreicht_weder_leader_noch_cache` und `test_treffer_aus_vorgaenger_flug_gehoert_nicht_dem_cache` erweitert; App-Code unveraendert (sha256 66f6ee1d...209da).
Kritische Lektuere: Beide Tests stellen die Lage her und sichern sie ab. Der Wartenden-Test passt den Wartenden an und prueft Leader und einen spaeteren Cache-Treffer (Abrufzahl 1 gesichert); die Leader/Wartender-Rolle wird per Leader-Zaehlung belegt. Der Flug-Hit-Test erzwingt per Patch auf `_FLIGHTS.run`, dass ein fremder Abruf den Cache zwischen Miss und eigenem Flug fuellt, und belegt per Assert `(is_leader, kind) == (True, "hit")`, dass wirklich der Hit-Zweig laeuft. Kein Mock-Theater: Cache und Anpassung echt.
Mutationen wiederholt (run3.py, Zielsuite, 10 Tests): M0 unverfaelscht gruen (10 passed). M1 rot (8 Tests). M9 rot (`ac4_anpassung_des_mitwartenden`). M10 rot (`treffer_aus_vorgaenger_flug`). M11 rot (ac1, ac2). Neu: M15 (Punkte ab Index 24 geteilt, Teilkopie) rot (7 Tests). M13 (Cache-Treffer: Signallisten geteilt) und M14 (Cache-Treffer: Meta geteilt) bleiben UNENTDECKT.
Bewertung M13/M14: In `src` (ausser providers) gibt es keine In-place-Aenderung von `meta.*` oder an `thunder_level_signals`; `_apply_ensemble_spreads` und `elevate_...` ersetzen die Liste, statt sie zu aendern. Heute daher kein Nutzerweg, der sie beobachtbar vergiften kann; nur eine kuenftige In-place-Aenderung am Treffer-Pfad wuerde ungeprueft durchrutschen.
Lauf der Zielsuite auf unverfaelschtem Stand nach Ruecksicherung: alle gruen. sha256 nach Ruecksicherung identisch mit der Sicherung (66f6ee1deb11...3209da).

| Nr | Verfaelschung (Runde 3) | rot? |
|----|---|---|
| M13 | Cache-Treffer: Signallisten geteilt | NEIN |
| M14 | Cache-Treffer: Meta geteilt | NEIN |
| M15 | Punkte ab Index 24 geteilt | ja (7 Tests) |

- id: F002
  status: OFFEN
  severity: LOW
  category: edge_case
  description: Teilverfaelschungen, die nur auf dem Treffer-Pfad Meta oder Signallisten teilen (M13, M14), bleiben unentdeckt; test_meta mutiert nur die Kopie eines frischen Abrufs.
  evidence: Code reference: src/services/segment_weather.py:338; tests/tdd/test_3891_cache_unveraenderlich.py::test_meta_eines_abrufers_gehoert_nicht_dem_cache. Kein produktiver In-place-Schreiber auf meta/Signallisten in src gefunden (grep).
  remediation: Optional: test_meta zusaetzlich am zweiten Abruf (Cache-Treffer) mutieren und dritten Abruf pruefen.

## Findings

- id: F001
  status: BEHOBEN in Runde 3 (M9 und M10 jetzt rot)
  severity: MEDIUM
  category: edge_case
  description: AC-4 ist nur halb bewacht. Entfernt man die Kopie ausschliesslich fuer den Single-Flight-Wartenden (M9) oder den Flug-Hit-Zweig (M10), bleibt die gesamte Zielsuite gruen, obwohl dann ein Wartender die Cache-Reihe in-place veraendern und Cache sowie Leader vergiften kann. Die Implementierung selbst ist korrekt (eine Kopie fuer alle Wege), es fehlt der Test.
  evidence: Code reference: src/services/segment_weather.py:338 (copy.deepcopy). Test tests/tdd/test_3891_cache_unveraenderlich.py::test_ac4 mutiert nur `eins` (Leader) und liest `zwei`; Mutation M9/M10 unbemerkt (run2.py).
  remediation: In test_ac4 zusaetzlich den Wartenden (`zwei`) per _enrich_ensemble_for_trip anpassen und danach pruefen, dass `eins` und ein weiterer Cache-Treffer weiter ROHWERTE tragen; fuer M10 einen Fall mit Vorgaenger-Flug, der den Cache zwischen Treffer-Pruefung und Flug fuellt, oder dokumentiert akzeptieren (Rennen schwer herzustellen).

### Nachtrag nach Runde 3 (Implementierer, nicht vom Prüfer erhoben)
**Implementierer:** F002 geschlossen. Der Test `test_meta_und_signallisten_eines_abrufers_gehoeren_nicht_dem_cache` verändert jetzt Meta und Signallisten am frischen Abruf und am Cache-Treffer. M13, M14, M3, M4 und „Signallisten überall geteilt“ sind damit je rot (Messung des Developer-Agenten). App-Code unverändert (sha256 66f6ee1d…209da).

## Herkunft der Vorbedingungen

Alle Vorbedingungen stammen aus dem Testaufbau selbst bzw. eigenem Lauf: Zeitreihe vom `RandProvider` (echter OpenMeteoProvider, feste Werte am Netzrand), Cache/Single-Flight/Ensemble-Anpassung/Mailaufbau echt; Mutationsergebnisse aus eigenen Laeufen von run.py/run2.py. Keine Annahmen aus Implementiererangaben.

Code reference: src/services/segment_weather.py:338

## Verdict
**VERIFIED**

Begruendung Runde 3: F001 behoben (M9, M10 rot), alle ACs bewiesen, Zielsuite 10 gruen. F002 (LOW) offen, ohne produktiven Wirkungsweg, nicht blockierend. Fruehere Begruendung (Runde 2, ueberholt): Implementierung bewiesen korrekt (alle ACs, 0 Fehlschlaege, keine Identitaetsabhaengigkeit, keine weiteren Schreibwege), aber zwei Teilverfaelschungen (M9, M10) bleiben unentdeckt, was nach Regel ein Finding ist; kein Produktfehler.

## Geprüfte Dateien

- sha256:66f6ee1deb11528ebb9bbbc2eec2a681ba64a63cce871496e11b457eea3209da  src/services/segment_weather.py

## Prüfbasis

- base: 10f05f7b13fa3fe7918176334537f9e5a2ca31e4
- blob:04611d8cdac857c9471585070ff2ccbff7e54a79  src/services/segment_weather.py
- fp:a9d02629c181c8576ca60596fa1b3005c0fc791bac33ac77670116c2c0cc05fe  src/services/segment_weather.py

## Geprüfte Dateien

- sha256:66f6ee1deb11528ebb9bbbc2eec2a681ba64a63cce871496e11b457eea3209da  src/services/segment_weather.py

## Prüfbasis

- base: 10f05f7b13fa3fe7918176334537f9e5a2ca31e4
- blob:04611d8cdac857c9471585070ff2ccbff7e54a79  src/services/segment_weather.py
- fp:a9d02629c181c8576ca60596fa1b3005c0fc791bac33ac77670116c2c0cc05fe  src/services/segment_weather.py
