# Adversary Dialog — dwd-warnungen-direkt
Spec: docs/specs/modules/feat_3842_dwd_warnungen_direkt.md
Datum: 2026-12-13 08:38

## Checkliste
- [x] **Input:** Koordinate eines beobachteten Orts in oder nahe Deutschland. — Beweis (Adversary): test_dwd_cap_source.py::test_t1, test_t5 (Garmisch, Innsbruck, Basel)
- [x] **Output:** `list[OfficialAlert]` ueber die Registry wie bisher, fuer Deutschland jetzt aus dem DWD-ZIP; `source == "dwd"`, `hazard`, `level`, `label`, `valid_from`, `valid_to`, `region_label`, `label_by_lang` wie beim heutigen Weg. — Beweis (Adversary): test_dwd_cap_source.py::test_t1 (source dwd, hazard, level, Zeitraum, region_label, label_by_lang wie MeteoAlarm-Weg)
- [x] **Side effects:** je Auffrischfenster (30 min) ein Abruf von ca. 4 MB gegen `opendata.dwd.de` statt ca. 12 MB gegen `feeds.meteoalarm.org`; Journal-Zeilen mit Dienstname `dwd_cap:DE` (Go-Aggregat `dwd_cap`); Drift-Journal-Zeilen bei unbekanntem `II`-Code oder unbekannter Zelle; kein Abruf von `feeds-germany` mehr. — Beweis (Adversary): test_t1 Journalzeile dwd_cap:DE/opendata.dwd.de; test_dwd_cap_umstieg.py::test_t10 feeds-germany nie abgerufen; test_t6 Drift
- [x] **AC-1:** Given ein Wanderpunkt liegt in einem deutschen Landkreis, fuer den das DWD-Warnpaket eine aktive Warnung enthaelt, When die amtlichen Warnungen fuer diesen Punkt abgerufen werden, Then erscheint die Warnung mit Warnstufe, Gefahrenart, Gueltigkeitszeitraum und Region wie beim bisherigen MeteoAlarm-Weg, mit Herkunft „DWD“. — Beweis (Adversary): test_t1, test_t8, Codelisten-Test; Mutationen Severity/II/source gefangen
- [x] **AC-2:** Given eine zeitgleiche Aufzeichnung des DWD-Pakets und des MeteoAlarm-Feeds Deutschland, When fuer jede Warnzelle die Warnungs-Identitaet beider Wege verglichen wird, Then ist sie je Warnzelle gleich, und jede Abweichung gehoert zu einer benannten erklaerten Klasse (Zeitversatz der beiden Momentaufnahmen, bei MeteoAlarm zusaetzlich abgelaufene und aufgehobene Eintraege). — Beweis (Adversary): test_dwd_cap_aequivalenz.py::test_t2; Mutationen area_desc/Zellfilter gefangen
- [x] **AC-3:** Given der Punkt liegt ausserhalb Deutschlands, der DWD-Abruf scheitert (HTTP-Fehler, Netz, Frist, kaputtes Archiv) oder das Warnpaket ist gueltig, aber leer fuer den Punkt, When die amtlichen Warnungen abgerufen werden, Then werden diese drei Zustaende getrennt gemeldet: „hier nicht zustaendig“ ohne Ausfallhinweis, „amtliche Warnungen aktuell nicht abrufbar“, und „keine Warnung“. — Beweis (Adversary): test_t3, test_t4, test_t5; Mutationen ZIP-Verschlucken, mark_not_covered, covers() gefangen
- [x] **AC-4:** Given das DWD-Paket enthaelt eine Warnung mit einem Ereigniscode, den die Tabelle nicht kennt, oder eine Testwarnung, When die Warnungen ermittelt werden, Then entsteht keine Ausnahme und bekannte Warnungen im selben Paket bleiben unberuehrt; der unbekannte Code steht im Warn-Journal, die Testwarnung erscheint nicht. — Beweis (Adversary): test_t6, test_t7, Codelisten-Test, Cancel/AllClear-Test; Mutationen gefangen
- [x] **AC-5:** Given eine deutsche Warnung kommt aus dem DWD-Paket, When Briefing oder Alarm fuer einen Trip oder Ortsvergleich ausgeliefert werden, Then ist die Herkunft in E-Mail und Telegram als „DWD“ genannt, in SMS und Premium-SMS ebenfalls dort, wo der Kanal die Herkunft ausgibt, und nirgends als „MeteoAlarm“. — Beweis (Adversary): test_dwd_cap_umstieg.py::test_t11 (vier Kanaele, Trip, Vergleich, Briefing)
- [x] **AC-6:** Given Warnungen fuer Deutschland und Warnungen fuer ein anderes Land (Bozen, Innsbruck), When die Quellen ueber die Registry abgefragt werden, Then bezieht Deutschland seine Warnungen nur noch vom DWD und der MeteoAlarm-Feed Deutschland wird nicht mehr abgerufen, waehrend alle anderen Laender unveraendert ueber MeteoAlarm laufen und deren Ergebnisse gleich bleiben; der Dienst erscheint im Journal als `dwd_cap:DE`. — Beweis (Adversary): test_t10, test_meteoalarm_feed_deutschland.py ac3/ac11; Registry-Mutationen gefangen
- [x] **AC-7:** Given fuer einen deutschen Punkt laeuft vor dem Umstieg eine gemeldete Warnung (Gedaechtnis mit altem Quellennamen), When nach dem Umstieg derselbe Alarm-Lauf mit der neuen Quelle stattfindet, Then wird kein zweiter Alarm fuer dieselbe, weiter laufende Warnung gesendet, es gibt keine Schein-Entwarnung, und der alte Gedaechtnis-Eintrag bleibt still bis zum Ablauf der Warnung. — Beweis (Adversary): test_dwd_cap_umstieg.py::test_t9 (echter Alarm-Pfad)
- [x] **AC-8:** Given alle bestehenden Tests zu `meteoalarm_feed`, zum CAP-Mapper und zu den MeteoAlarm-Aequivalenz-Snapshots, When sie nach der Mapper-Aenderung erneut laufen, Then liefern sie unveraendert dieselben Ergebnisse wie vorher. — Beweis (Adversary): meteoalarm_feed*-, cap_mapper-, Aequivalenz-Snapshot-Tests gruen (913 passed in test-run-output.txt)
- [x] **AC-9:** Given eine deutsche Warnung wurde im laufenden Betrieb aus dem DWD-Paket gemeldet, When der DWD sie vorzeitig zurueckzieht, ihre Stufe senkt oder der DWD-Abruf scheitert, Then bekommt der Nutzer wie bisher bei MeteoAlarm eine Entwarnung „vorzeitig beendet“ (nach Bestaetigung im zweiten Lauf) bzw. „gesenkt“, bei gescheitertem Abruf dagegen keine Entwarnung, und bei planmaessigem Ablauf ebenfalls keine. — Beweis (Adversary): test_dwd_cap_umstieg.py::test_t13 (4 Faelle)

## Dialog

### Runde 1
**Adversary:** 130 Tests der 5 Kerndateien gruen; 73 Nachbartests (Allclear, Isolation, Egress, IT/AT/DE-Timeout) gruen. 43 Mutationen, 40 gefangen; ueberlebt: cancel_filter_off (dwd_cap.py:_parse_warning msgType Cancel), response_type_off (AllClear-Zweig der DWD-Abbildung), de_lang_first (Sprachblockwahl). fail_returns_not_covered ist aequivalent (base.py:273 wertet not_covered nur ohne failed).
**Implementierer:**

### Runde 2
**Adversary:** Handprobe: Cancel-Nachricht -> nicht angezeigt (korrekt), AllClear -> gefiltert (korrekt). Verhalten richtig, nur ohne Test. Findings F001/F002 LOW.
**Implementierer:**

## Code-Referenzen (Orchestrator, Zeilen am geprueften Stand)

- Registrierung DE vom DWD nach AT, vor CH/DPC (AC-6).
  Code reference: src/services/official_alerts/__init__.py:53
- Geteilter Mapper mit Parameter source, Default meteoalarm (AC-5, AC-8).
  Code reference: src/services/official_alerts/meteoalarm.py:160
- OfficialAlert.source aus Parameter gesetzt.
  Code reference: src/services/official_alerts/meteoalarm.py:212
- II-Tabelle nach amtlicher DWD-Liste (AC-1, AC-4).
  Code reference: src/services/official_alerts/dwd_cap.py:55
- Statusfilter Actual und Cancel (AC-4, F001).
  Code reference: src/services/official_alerts/dwd_cap.py:129
- Unbekannter II-Code ins Drift-Journal (AC-4).
  Code reference: src/services/official_alerts/dwd_cap.py:140
- covers()/fetch() mit drei Zustaenden (AC-3).
  Code reference: src/services/official_alerts/dwd_cap.py:196
- Nicht zustaendig ohne Ausfall (AC-3).
  Code reference: src/services/official_alerts/dwd_cap.py:202
- Abbildung mit source="dwd" (AC-1, AC-5).
  Code reference: src/services/official_alerts/dwd_cap.py:212

**Implementierer zu F001/F002:** Testluecken werden mit zwei Tests (Cancel, AllClear auf DWD-Weg) samt Mutationsnachweis geschlossen.

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict
**VERIFIED**

2 LOW-Findings (Testluecken F001 Cancel, F002 AllClear), nach Runde 2 durch Tests mit Mutationsnachweis geschlossen.

## Geprüfte Dateien

- sha256:3e23f5ddf78b69896620ad4ef105a27a7813a23257dcc89af47e083c072877ac  src/services/official_alerts/__init__.py
- sha256:01dda5e7130ee651d39f834683ee7b6ee4d443f119212cc7410dd4d8be846407  src/services/official_alerts/dwd_cap.py
- sha256:0f29e01fc8ffb2a62f73d1126ad8756ebeac3fe2e76c2f06c72fa2db23e32051  src/services/official_alerts/meteoalarm.py

## Prüfbasis

- base: a1ed5bcd4a042304a753a1d2bd2eec8a97226c98
- blob:f0fcf085936eebfe361e79e62021a9565c7ceb44  src/services/official_alerts/__init__.py
- blob:96dca014495fddbeb1c495cc6693caa23f7bd66f  src/services/official_alerts/dwd_cap.py
- blob:cfa285263459254c53be7c42595f48f2f26fd259  src/services/official_alerts/meteoalarm.py
- fp:c8d4ed35ac2935f22a2c17e7e72bf5ad2f2cd88d22a3d5e1a8846c8427c67c38  src/services/official_alerts/__init__.py
- fp:b18a205952bf11de1f1d220817670c02939fd3af53fdad0d044230effe35f005  src/services/official_alerts/dwd_cap.py
- fp:11da002478c0dd6941041370b6b7b759b15e576652048cad998d1ad7954fe85c  src/services/official_alerts/meteoalarm.py

## Geprüfte Dateien

- sha256:3e23f5ddf78b69896620ad4ef105a27a7813a23257dcc89af47e083c072877ac  src/services/official_alerts/__init__.py
- sha256:69b7957d9359ca1dc6f97115ec46165fb862f7925cd2d3bf1bce3bf634360222  src/services/official_alerts/dwd_cap.py
- sha256:0f29e01fc8ffb2a62f73d1126ad8756ebeac3fe2e76c2f06c72fa2db23e32051  src/services/official_alerts/meteoalarm.py

## Prüfbasis

- base: a1ed5bcd4a042304a753a1d2bd2eec8a97226c98
- blob:f0fcf085936eebfe361e79e62021a9565c7ceb44  src/services/official_alerts/__init__.py
- blob:19784ef39bf27d6e3688bde12b91fde831cdee67  src/services/official_alerts/dwd_cap.py
- blob:cfa285263459254c53be7c42595f48f2f26fd259  src/services/official_alerts/meteoalarm.py
- fp:c8d4ed35ac2935f22a2c17e7e72bf5ad2f2cd88d22a3d5e1a8846c8427c67c38  src/services/official_alerts/__init__.py
- fp:7ab547fa828a9e35bc11c1d69ae85e9d16c22f3b95e4bd4f40f2bf8889fd9b2b  src/services/official_alerts/dwd_cap.py
- fp:11da002478c0dd6941041370b6b7b759b15e576652048cad998d1ad7954fe85c  src/services/official_alerts/meteoalarm.py

## Geprüfte Dateien

- sha256:3e23f5ddf78b69896620ad4ef105a27a7813a23257dcc89af47e083c072877ac  src/services/official_alerts/__init__.py
- sha256:69b7957d9359ca1dc6f97115ec46165fb862f7925cd2d3bf1bce3bf634360222  src/services/official_alerts/dwd_cap.py
- sha256:0f29e01fc8ffb2a62f73d1126ad8756ebeac3fe2e76c2f06c72fa2db23e32051  src/services/official_alerts/meteoalarm.py

## Prüfbasis

- base: a1ed5bcd4a042304a753a1d2bd2eec8a97226c98
- blob:f0fcf085936eebfe361e79e62021a9565c7ceb44  src/services/official_alerts/__init__.py
- blob:19784ef39bf27d6e3688bde12b91fde831cdee67  src/services/official_alerts/dwd_cap.py
- blob:cfa285263459254c53be7c42595f48f2f26fd259  src/services/official_alerts/meteoalarm.py
- fp:c8d4ed35ac2935f22a2c17e7e72bf5ad2f2cd88d22a3d5e1a8846c8427c67c38  src/services/official_alerts/__init__.py
- fp:7ab547fa828a9e35bc11c1d69ae85e9d16c22f3b95e4bd4f40f2bf8889fd9b2b  src/services/official_alerts/dwd_cap.py
- fp:11da002478c0dd6941041370b6b7b759b15e576652048cad998d1ad7954fe85c  src/services/official_alerts/meteoalarm.py
