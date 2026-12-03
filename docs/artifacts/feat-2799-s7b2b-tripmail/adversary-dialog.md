# Adversary Dialog — feat-2799-s7b2b-tripmail
Spec: docs/specs/modules/feat_2799_s7b2b_tripmail.md
Datum: 2026-12-03 09:32

## Checkliste
- [x] **Input:** Trip-Briefing mit bezugsbereinigter Ampel (`bezug_m`) und `stage_stats`; zur Laufzeit gepatchtes `AMPEL_LESER`.
- [x] **Output:** Pillen mit relativem Wert, Zeit und Ampelton; Stundenzellen nach relativer Stufe gefärbt, Absolutwert bleibt; Kompakt-Präfix gleicher Stufe. Ohne Patch: Ausgaben byte-gleich.
- [x] **Side effects:** keine, keine Datenmigration, keine neuen Alarme.
- [x] **AC-1:** Given Trip „Alpen-Trekking" mit höchster Stelle 2400 m und Nullgradgrenze 2300 m in einer Stunde, `AMPEL_LESER` zur Laufzeit um die Nullgradgrenze erweitert / When die Trip-Mail erzeugt wird / Then ist die Pille Nullgradgrenze orange, die Stundenzelle derselben Stunde orange (Absolutwert 2300 m bleibt) und die Kompakt-Pille trägt das Präfix „!!"
- [x] **AC-2:** Given Nullgradgrenze 2650 m bei höchster Stelle 2400 m, aktiv / When die Mail DE erzeugt wird / Then lautet die Pille „0°-Linie +250 m über höchster Stelle (2650 m) · HH:00" mit der Stunde des schärfsten Werts
- [x] **AC-3:** Given dieselben Werte / When die Mail EN erzeugt wird / Then lautet die Pille „Freezing level +250 m above highest point (2650 m) · HH:00"
- [x] **AC-4:** Given aktiv, aber ohne bekannte Höhe (`bezug_m` fehlt) / When die Mail DE und EN erzeugt wird / Then lautet die Pille „0°-Linie keine Höhe bekannt, nicht bewertet" bzw. „Freezing level no elevation known, not rated" ohne Doppelpunkt, mit neutralem Ton und ohne Stufenfarbe in Stundenzellen
- [x] **AC-5:** Given Schneefallgrenze 2280 m bei höchster Stelle 2400 m, aktiv / When die Mail DE und EN erzeugt wird / Then erscheint eine neue Pille „Schneefallgrenze −120 m unter höchster Stelle (2280 m) · HH:00" bzw. „Snow line −120 m below highest point (2280 m) · HH:00" mit Ton nach relativer Stufe
- [x] **AC-6:** Given Schneefallgrenze 0 in allen Stunden (kein Wert) oder Metrik nicht aktiv / When die Mail erzeugt wird / Then entsteht keine Schneefallgrenze-Pille und die Stundenzelle zeigt „–"
- [x] **AC-7:** Given ein Bezug mit Nachkommastellen (2400,4 m) und Nullgradgrenze 2400 m / When die Pille erzeugt wird / Then stehen Relativwert und Absolutwert konsistent mit gerundetem Bezug („+0 m über höchster Stelle (2400 m)"), und der Ton richtet sich nach den ungerundeten Grenzen
- [x] **AC-8:** Given ohne Patch (`AMPEL_LESER` ohne die beiden Metriken) / When alle bestehenden Golden-Mails und die drei Formate (HTML, Klartext, Kompakt) erzeugt werden / Then sind alle Ausgaben byte-gleich zum Stand vor dem Teil (Gesamt-AC-22), und kein Golden wird neu geschrieben
- [x] **AC-9:** Given eine korrekte Mail mit aktiver Nullgradgrenze, Bezug 2400 m in der Kennzahlen-Kachel / When der Validator läuft / Then besteht sie ohne Befund
- [x] **AC-10:** Given eine Mail, in der eine relative Spalte falsch getönt ist (Zelle grün statt orange) / When der Validator läuft / Then meldet er einen Befund
- [x] **AC-11:** Given eine Mail, deren angezeigter Bezug nicht in der Menge der Etappen-Maximalhöhen (`bezug_etappen` aus `trip_soll`) liegt, oder in der eine relative Spalte gefärbt ist, obwohl weder Bezugsquelle noch Hinweis vorhanden sind / When der Validator läuft / Then meldet er jeweils einen Befund; steht der Hinweis „keine Höhe bekannt" in der Mail und sind die relativen Spalten ungefärbt, besteht sie
- [x] **AC-12:** Given ein Trip mit zwei Etappen unterschiedlicher höchster Stelle (z. B. 2400 m und 2650 m) / When `trip_soll` und die Mail geprüft werden / Then enthält `bezug_etappen` beide Maxima, und der Pillen-Check (Regex akzeptiert `+`, ASCII `-` und U+2212; relativ gleich absolut minus Bezug, ±1 m) besteht für jede Etappe mit ihrem eigenen Bezug

## Dialog

### Runde 1
**Adversary:** Runde 1 (Fix-Pruefung nach BROKEN aus der Validierung: Katalog-Ratsche ADR-0127, Verhaltensneutralitaet). Gelesen: `git diff` des Fixes.
Code reference: src/app/metric_catalog.py:830 (`NULL_KEIN_WERT = {"snowfall_limit"}`, nur Schneefallgrenze).
Code reference: src/output/metric_format.py:357 (`messwerte`: None faellt weg, `w <= 0` nur bei NULL_KEIN_WERT).
Code reference: src/output/renderers/email/helpers.py:1799 (`_pille_bezug`, Schluessel `mail.pille.<metric_id>`), Zweig `AMPEL_RELATIV and faerbt_an` in `_pill_for_metric` (ca. :1906).
Code reference: .claude/hooks/_soll_aus_konfiguration.py:734 (`_bezug_etappen`), :798 (`bezug_etappen` in trip_soll).
Code reference: .claude/hooks/briefing_mail_validator.py:1262 (`pruefe_bezug_pille`, Toleranz 1 m), :1299 (`_soll_bezug`).
Tests (benannte Dateien, Ausgabe unter docs/artifacts/feat-2799-s7b2b-tripmail/, pytest-runde2-a.txt und -b.txt): S7b2b-Datei, Katalog-Ratsche, test_golden_freigabe, alle test_i18n_* (tests/ und tests/unit/) sowie Golden-Mail-Tests (HTML, Klartext, Kompakt, Telegram), Trip-Renderer-Charakterisierung und weitere Trip-Briefing-Tests: alle gruen, 0 Fehlschlaege. Kein Golden im Arbeitsbaum geaendert. Alte i18n-Schluessel und `_BEZUG_PILLEN_KEY` sind nirgends mehr referenziert (grep leer). DE/EN-Paritaet gegeben. Randfaelle direkt an `messwerte` sondiert: Nullgrad 0 und -50 bleiben erhalten, None und fehlendes Attribut fallen weg, leere Liste gibt []; Schneefallgrenze 0/-5/None fallen weg, 1 bleibt. Fix ist verhaltensneutral.
**Implementierer:** Keine Gegenrede; Runde 1 ohne Befund zur Neutralitaet.

### Runde 2
**Adversary:** Mutations-Gegenprobe (Sicherungen im Scratchpad, je Mutation per String-Ersetzung, danach Wiederherstellung und `cmp` identisch). Zielsuite: S7b2b-Datei, Ratsche, S7b2a-Vorbau, S7a2-Aktivierung.
Gefangen: M1 `NULL_KEIN_WERT` leeren (rot: test_ac6_schneefallgrenze_null), M2 `w <= 0` zu `w < 0` (rot), M6 AMPEL_RELATIV-Zweig entfernt (rot: test_ac1), M7 `faerbt_an` entfernt (rot: test_ac6_inaktiv), M8 Filter umgangen (rot), M9 Hinweis-Pfad entfernt (rot: test_ac4), M10 nur erster Datenpunkt (rot: test_ac2). Validator: Toleranz 1 auf 50 m (rot: test_ac12_findet_abweichung), `bezug_etappen` geleert (rot: test_ac9 kachel).
Nicht gefangen: M4, M5, M3 (Findings unten). Kein Befund zu: aktive Nullgradgrenze ohne Werte (leere Liste, `_pille_bezug` gibt None), unbewertete Schneefallgrenze (M7 faengt es). Keine CRITICAL/HIGH-Befunde.

Finding:
  ID: F001
  Severity: MEDIUM
  Category: edge_case
  Code reference: src/app/metric_catalog.py:830
  Description: Mutation M4 (`freezing_level` in `NULL_KEIN_WERT`) blieb gruen; Nullgradgrenze 0/negativ ungeschuetzt.
  Spec requirement: AC-6 (nur Schneefallgrenze 0 ist kein Wert)
  Conflict: Mutation von keinem Test gefangen.
  Remediation: Mailtest mit Nullgradgrenze 0 und -50 sowie Direkttest auf `messwerte`. Status: resolved.

Finding:
  ID: F002
  Severity: MEDIUM
  Category: edge_case
  Code reference: src/output/metric_format.py:364
  Description: Mutation M5 (`w is not None` entfernt) blieb gruen; fehlender dp_field-Wert nie getestet.
  Spec requirement: AC-5/AC-6
  Conflict: Mutation von keinem Test gefangen.
  Remediation: Test mit Stunden ohne Wert neben Stunden mit Wert. Status: resolved.

Finding:
  ID: F003
  Severity: LOW
  Category: edge_case
  Code reference: src/output/metric_format.py:365
  Description: Mutation M3 (`w <= 0` zu `w <= 1`) blieb gruen; Grenzwert 1 m nie getestet.
  Spec requirement: AC-6
  Conflict: Mutation von keinem Test gefangen.
  Remediation: Grenzwerttest 0 / 1. Status: resolved.

**Implementierer:** Tests fuer F001 bis F003 ergaenzt (nur Testcode, Block „Adversary-Mutationsprobe" am Ende von tests/tdd/test_2799_s7b2b_tripmail.py); ohne Mutation beide Dateien gruen (76 passed).

**Adversary (Nachkontrolle):** Mutationen wiederholt gegen S7b2b-Testdatei und Katalog-Ratsche (Ausgabe pytest-runde2-c.txt; Wiederherstellung je per cmp identisch).
- M4: ROT durch test_nullgrad_null_und_negativ_bleibt_pille_in_mail[0-2400] und [-50-2450] sowie test_messwerte_direkt_null_kein_wert_nur_schneefallgrenze.
- M5: ROT durch test_schneefall_fehlende_stunden_fallen_weg_ohne_absturz und den Direkttest.
- M3: ROT durch test_schneefall_grenzwert_ein_meter_bleibt_null_faellt_weg[1-True] und den Direkttest.
- M1 und M2 erneut gefangen.
Die Tests sind scharf: Mail ueber den echten Versandweg (kein Mock), Zusicherung auf Pillentext, Ton und Werteliste. F001, F002, F003: resolved. Das uneinheitliche Minus im Klammerwert bei negativer Nullgradgrenze („(-50 m)") stammt aus dem Formatierer des Vorbaus S7b2a und verletzt kein AC von S7b2b.
**Implementierer:** Keine Gegenrede.

## Herkunft der Vorbedingungen

Keine Tabelle erzeugbar (`precondition_origins.default_lang` nicht gesetzt). Vorbedingungen stammen aus Test-Fixtures, dem Arbeitsbaum und eigenen Testlaeufen; `bezug_etappen` kommt aus trip_soll (Code reference: .claude/hooks/_soll_aus_konfiguration.py:798), nicht aus der Mail, also nicht zirkulaer.

## Verdict

VERDICT: VERIFIED

Runde 2 nach BROKEN (Katalog-Ratsche ADR-0127): Fix verhaltensneutral (Golden-, Freigabe-, i18n-Tests und Ratsche gruen, kein Golden veraendert). Alle Mutationen gefangen, F001 bis F003 durch Tests geschlossen. Checkliste 15/15.

## Geprüfte Dateien

- sha256:4fb8ab96e37d5d87bda82224ef57320e959668586f043645ae1c7500133c1f86  src/app/metric_catalog.py
- sha256:4738aba7bb417c37c8794d610ed80af914bb3344180fdac2e3d4072347e20ee5  src/output/metric_format.py

## Prüfbasis

- base: 10c10d7a98effdfc63caffda4aefe7406a33d323
- blob:69d3d7cabdd464f8c5a636b792d42cad4ae575be  src/app/metric_catalog.py
- blob:aabe5b76bf9b87b63d789217662ed50fb02dd680  src/output/metric_format.py
- fp:955cea6f433d5ad733f591e5a2e68ec7a83553f5fa4ca741eb0580ee8b048ba1  src/app/metric_catalog.py
- fp:3571574b9df6d8612dbeac546c6fb73ce021fb74d9cd0c80de675512c646be82  src/output/metric_format.py

## Geprüfte Dateien

- sha256:8c805e6b846696b7e9a8773abc63caabe8dd887d2d40d0f59f2b656a0d30bedf  .claude/hooks/_soll_aus_konfiguration.py
- sha256:2cb5a057b944ca41a0dad6e6f9dcd403726942e25b7d8e977870404db70b8933  .claude/hooks/briefing_mail_validator.py
- sha256:4fb8ab96e37d5d87bda82224ef57320e959668586f043645ae1c7500133c1f86  src/app/metric_catalog.py
- sha256:4738aba7bb417c37c8794d610ed80af914bb3344180fdac2e3d4072347e20ee5  src/output/metric_format.py
- sha256:93034d11b443f7d15c4f80fcbfe1c20c2731cbc66797c073fed97c7fb1902a2b  src/output/renderers/email/helpers.py

## Prüfbasis

- base: 3f84b2f3a6fe9d52bd65f9e9de9f57d585577bc9
- blob:1333aa6fbcb8f0d4e9ca006f38930e3cc90fc3e0  .claude/hooks/_soll_aus_konfiguration.py
- blob:4741184067fdc891045ec326aa79898be88d9579  .claude/hooks/briefing_mail_validator.py
- blob:69d3d7cabdd464f8c5a636b792d42cad4ae575be  src/app/metric_catalog.py
- blob:aabe5b76bf9b87b63d789217662ed50fb02dd680  src/output/metric_format.py
- blob:13089e1f3d626704b278655c36cb50804b5c02ac  src/output/renderers/email/helpers.py
- fp:8557abb7943376526e9c1fddfd4951c9808262f70232d7e2f25292d44d04946c  .claude/hooks/_soll_aus_konfiguration.py
- fp:d8390f677a673a84d821350b74d2928612cebb8c1c6e5fc008025179775b75fd  .claude/hooks/briefing_mail_validator.py
- fp:955cea6f433d5ad733f591e5a2e68ec7a83553f5fa4ca741eb0580ee8b048ba1  src/app/metric_catalog.py
- fp:3571574b9df6d8612dbeac546c6fb73ce021fb74d9cd0c80de675512c646be82  src/output/metric_format.py
- fp:9f4297a24cf7012e867f82e1672edfc0efb008ff23faa4e1163ad8c9d1e4a0c9  src/output/renderers/email/helpers.py
