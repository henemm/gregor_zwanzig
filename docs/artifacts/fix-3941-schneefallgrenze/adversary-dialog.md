# Adversary Dialog — fix-3941-schneefallgrenze
Spec: docs/specs/fast/fix-3941-schneefallgrenze.md
Datum: 2026-12-25 22:13

## Checkliste
- [x] **AC-1:** Given ein Ort in den Alpen im ICON-D2-Gebiet (z. B. 47.26/11.39) und eine Open-Meteo-Antwort mit `snowfall_height`-Werten / When die Vorhersage über `OpenMeteoProvider` geholt und geparst wird / Then trägt jeder Stundenpunkt `snowfall_limit_m` mit dem Wert aus `snowfall_height` (kein festes `None` mehr). — Beleg: M1 snowfall_limit_m=None (6 rot)
- [x] **AC-2:** Given ein Ort, dessen Hauptmodell `snowfall_height` nicht liefert (z. B. Korsika 42.2/9.1 mit Hauptmodell `meteofrance_arome`) und ein Verfügbarkeits-Cache, der `snowfall_height` für `icon_eu` als verfügbar führt / When die Vorhersage geholt wird / Then füllt der Metrik-Rückgriff `snowfall_limit_m` aus ICON nach und `meta.fallback_metrics` enthält `snowfall_height`; vorhandene Werte des Hauptmodells werden nie überschrieben. — Beleg: M3 aus _PARAM_TO_FIELD (3 rot)
- [x] **AC-3:** Given ein Verfügbarkeits-Cache von heute, in dem `snowfall_height` bei keinem Modell vorkommt (Stand vor diesem Fix) / When die Vorhersage geholt wird / Then gilt der Cache als veraltet, wird neu geprobt und der Rückgriff aus AC-2 greift im selben Abruf. — Beleg: M5 _cache_veraltet immer False (1 rot)
- [x] **AC-4:** Given ein Ort außerhalb der ICON-Abdeckung (nur ECMWF, `snowfall_height` überall `null`) / When die Vorhersage geholt und gerendert wird / Then bleibt `snowfall_limit_m` leer, die Nachricht zeigt wie bisher „–“ und es entsteht kein Fehler. — Beleg: AC-4 (nur ECMWF, null)
- [x] **AC-5:** Given der Metrik-Katalog / When `snowfall_limit` nachgeschlagen wird / Then meldet er `providers["openmeteo"] == True`, und ein Trip-Briefing aus Open-Meteo-Daten mit Schneefallgrenze zeigt die Zahl (gerundet, Einheit m) statt „–“. — Beleg: M10 Katalog zurueck auf False (1 rot)
- [ ] **AC-6 (nachgelagert):** Given Staging mit einem Trip und einem Orte-Vergleich in den Alpen, beide mit gewählter Schneefallgrenze / When echte Nachrichten über E-Mail, Telegram, SMS und Premium-SMS versendet werden / Then steht in allen vier Kanälen eine Höhe in m statt „–“, und die Ampelfarbe aus #3926 ist in der Mail sichtbar belegt. — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** Alle Tests laufen gruen (3941er Datei 9 Tests, 3901/Einheiten-Tests, 15 weitere Bestandsdateien zu Provider/Fallback/Katalog). Mutationen: M1 snowfall_limit_m=None (6 rot), M2 hourly ohne snowfall_height (3 rot), M3 aus _PARAM_TO_FIELD (3 rot), M4 aus PROBE_PARAMS (1 rot), M5 _cache_veraltet immer False (1 rot), M6 immer True (26 rot), M8 Fetch-Pfad ohne Veraltungspruefung (1 rot), M9 _auto_probe_single ohne Veraltungspruefung (1 rot), M10 Katalog zurueck auf False (1 rot). M7 `or cache` entfernt: KEIN Test rot. F001 (MEDIUM): schlaegt die Neuprobe fehl (Sperre/Netz), verliert der Abruf bei veraltetem Cache den bisherigen Rueckgriff fuer ALLE Groessen (Nullgradgrenze etc.), die der alte Cache noch trug; das ist der Zweck von `or cache`, aber ungeprueft.
**Implementierer:** Wirkung von `or cache` ist nur bei fehlgeschlagener Neuprobe sichtbar; Regressionstest fehlt (nicht nachgereicht).

### Runde 2
**Adversary:** Frage zu `bool(bekannt) and`: Eine echte Probe (probe_model_availability) fuehrt je erfolgreichem Modell alle PROBE_PARAMS in available oder unavailable, nie leere Listen; scheitern alle Modelle, entsteht `models={}` (wie vor #3941 bis zum Ablauf der Cache-Frist gespeichert). Ohne den Schutz wuerde ein solcher Cache bei jedem Abruf neu geprobt (Probe-Sturm bei Open-Meteo-Ausfall); mit Schutz bleibt Verhalten wie bisher. Kein Betriebsrisiko, bewusste Entscheidung vertretbar. Teilausfall (ein Modell scheitert) ist ebenfalls unkritisch: die uebrigen Modelle decken PROBE_PARAMS ab, keine Endlos-Neuprobe. AC-4 (nur ECMWF, null) und GeoSphere-Weg: Bestandstests (test_geosphere, 3936) gruen. AC-6 nachgelagert, offen.
**Implementierer:** Bestaetigt; keine weiteren Aenderungen.

### Runde 3 (Nachpruefung F001)
**Adversary:** Neuer Test test_ac3_scheitert_die_neue_probe_greift_der_rueckgriff_mit_dem_alten_cache: Original gruen (10 Tests), Mutation `or cache` entfernt -> rot (AssertionError Zeile 297, Rueckgriff leer). F001 geschlossen. Robustheit: .github/workflows ohne container/user, runs-on ubuntu-24.04 (Runner nicht root). Laeuft die Sitzung als root (chmod 0o500 wirkungslos), schlaegt der Test rot fehl (Vorbedingungs-Assertion), nie falsch gruen. F002 (LOW): kein skipif fuer root; Abhilfe `pytest.mark.skipif(os.geteuid()==0)`.
**Implementierer:** F001 behoben; F002 nicht noetig fuer CI.

## Herkunft der Vorbedingungen

Vorbedingungen der Tests (Cache-Inhalt, Open-Meteo-Antworten) stammen aus dem lokalen Transport `OpenMeteo` in tests/test_3941_schneefallgrenze.py mit gemessener Struktur (Spec: Messung 25.12.2026, ICON liefert snowfall_height, andere null); Cache-Eintraege werden aus `PROBE_PARAMS` und demselben Transport abgeleitet, nicht frei erfunden. Nicht offline belegt: Live-Antwort je Endpunkt (AC-6, Staging).

## Verdict

**VERIFIED** (AC-1 bis AC-5). F001 (MEDIUM) behoben und per Mutation belegt, F002 (LOW, kein root-skip) offen/optional. AC-6 nachgelagert (Staging), offen.

## Code-Referenzen

Code reference: src/providers/openmeteo.py:309 (`snowfall_height` in PROBE_PARAMS)
Code reference: src/providers/openmeteo.py:313 (`_cache_veraltet`)
Code reference: src/providers/openmeteo.py:430 (Veraltung im Double-Checked-Locking)
Code reference: src/providers/openmeteo.py:523 (`_PARAM_TO_FIELD` → `snowfall_limit_m`)
Code reference: src/providers/openmeteo.py:1153 (Parsen statt festem None)
Code reference: src/providers/openmeteo.py:1244 (Hauptabfrage `hourly`)
Code reference: src/providers/openmeteo.py:1415 (Neuprobe bei veraltetem Cache, `or cache`)
Code reference: src/app/metric_catalog.py:577 (`snowfall_limit` providers openmeteo True)

## Geprüfte Dateien

- sha256:82acfd85e67a4cd7b107f988702f4af6042c1f02a39b0c0e89e0c3684eda680b  src/app/metric_catalog.py
- sha256:8d3336c0b9030791e9ff782891323130e7dcc24fcf766ad1ac84b9c589f9226f  src/providers/openmeteo.py

## Prüfbasis

- base: 6529b7417f11489ad3b99a04dcd1eeaa3f77a600
- blob:8690bc5245282930245004048b3bc8810e274c92  src/app/metric_catalog.py
- blob:333d09dc011ebcaef7118075d2aebcc98a68fc51  src/providers/openmeteo.py
- fp:735a4a4ec597719dcde11d22e2aeeb384b1e8191a591eecd0d318529497a0201  src/app/metric_catalog.py
- fp:6c84dbb8c81b2871cc30cecb3f44a53d93308f845068b16723a0a97ec94a184e  src/providers/openmeteo.py
