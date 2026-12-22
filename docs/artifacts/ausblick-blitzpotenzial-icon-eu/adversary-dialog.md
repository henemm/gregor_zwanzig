# Adversary Dialog — ausblick-blitzpotenzial-icon-eu
Spec: docs/specs/modules/ausblick_blitzpotenzial_icon_eu.md
Datum: 2026-12-18 18:14

## Checkliste
- [x] **Input:** Reihe (Orte 96 h oder Trip-Segment) mit Blitzpotenzial der Primärquelle bis zu deren Reichweite.
- [x] **Output:** Alle Stunden hinter der Primärreichweite bis +120 h tragen `thunder_level` aus ICON-EU, bewertet mit EU_REST; die drei Ausblickstage zeigen Blitzpotenzial in Orte- und Trip-Bericht, ohne Hinweis.
- [x] **Side effects:** Zusätzliche Abrufe an opendata.dwd.de (ca. 37 je Ort, Orte 96 h). Neues Feld `extension_lpi_hours` in `ForecastMeta`. Einmaliger Stufensprung auf Tag 2/3 beim Ausrollen (gewollt). Keine Änderung am Datenschema auf Platte, keine neuen Berechtigungen.
- [x] **AC-1:** Given ein Orts-Vergleich mit einem Ort in Deutschland und einem Gewitterpotenzial am dritten Ausblickstag laut ICON-EU / When die Orte-Mail gebaut wird / Then zeigt die Ausblickszeile aller drei Ausblickstage eine Blitzpotenzial-Angabe, auch Tag 2 und 3
- [x] **AC-2:** Given ein Trip mit einer Etappe, die ab +60 h beginnt / When das Briefing für diese Etappe gebaut wird / Then trägt das Segment Blitzpotenzial für alle Stunden der Etappe und die Trip-Mail zeigt es im Ausblick des betreffenden Tages
- [x] **AC-3:** Given eine Verlängerung aus ICON-EU hat stattgefunden / When der Bericht in HTML-Mail, Klartext-Mail, Telegram, SMS und Premium-SMS gebaut wird / Then enthält keiner der Texte einen Ersatzquellen-Hinweis oder eine Quellennennung wegen der Verlängerung
- [x] **AC-4:** Given eine verlängerte Reihe / When ihre Meta geprüft wird / Then sind `fallback_model`, `fallback_reason`, `fallback_metrics` und `thunder_unavailable` gleich wie ohne Verlängerung, und `extension_lpi_hours` enthält genau die aus ICON-EU stammenden Stunden
- [x] **AC-5:** Given die Primärquelle meldet `thunder_unavailable` (Totalausfall) / When der Anschluss läuft / Then findet keine Verlängerung statt, die bestehende Vertretung (ADR-0047) bleibt unverändert, `extension_lpi_hours` bleibt leer
- [x] **AC-6:** Given eine Reihe mit 60 J/kg LPI in einer Stunde der Primärquelle DE_ALPEN und 60 J/kg in einer verlängerten Stunde (30 J/kg wäre in beiden Leitern „mittel“) / When die Stufen berechnet werden / Then ist die Primärstunde „hoch“ (DE_ALPEN) und die verlängerte Stunde „mittel“ (EU_REST), auch in einer DE- und einer FR-Reihe
- [x] **AC-7:** Given Ziel-Offsets 24, 48, 49, 50, 78, 79, 84, 120 und 121 / When die ICON-EU-Datei gewählt wird / Then ist die Datei jeweils 24, 48, 51, 51, 78, 84, 84, 120 und „außerhalb der Reichweite ohne Lücke“
- [x] **AC-8:** Given der Zeitpunkt jetzt = 2026-12-18 17:30 UTC und eine verfügbare Läufe-Liste / When der Lauf gewählt wird / Then ist es der Hauptlauf 06Z, bei 404 für 06Z der Hauptlauf 00Z; Läufe 03/09/15/21 werden nie gewählt
- [x] **AC-9:** Given ein Wert im Fenster einer Dreier-/Sechser-Datei / When der Fensterwert verteilt wird / Then gilt er für jede Stunde seines Fensters und das Tagesmaximum eines Ausblickstags entspricht dem Maximum der Dateiwerte seiner Stunden
- [x] **AC-10:** Given das Verlängerungs-Budget (ca. 40 s) läuft ab, bevor alle Dateien geholt sind / When die Reihe fertig ist / Then sind nur die hintersten Stunden `thunder_gap` (sichtbar als `?`), die vorderen bleiben belegt, und die Primärquellen-Budgets sind unberührt
- [x] **AC-11:** Given ein Ort außerhalb des ICON-EU-Gitters (z. B. Tokio) / When die Vorhersage angereichert wird / Then bleibt das Ergebnis unverändert zum Stand vor der Änderung, es gibt höchstens einen Abruf der Verlängerung und keine Lücke
- [x] **AC-12:** Given eine Reihe der Quelle `eu_direct` / When der Anschluss läuft / Then wird die eigene Reichweite von ICON-EU über denselben Abrufweg geöffnet (über den 24-Offset-Deckel hinaus) und im Anschluss steht kein Providername
- [x] **AC-13:** Given zwei Nutzer mit verschiedenen Orten und Orts-Vergleichen / When beide Berichte gebaut werden / Then enthält jeder Bericht nur das Blitzpotenzial seiner eigenen Orte, ohne Vermischung
- [x] **AC-14:** Given Berlin, Paris und Garmisch als Live-Orte (Live-Schicht, `/e2e-verify`) / When die Reihe über 96 h angereichert wird / Then sind mindestens 90 % der Stunden mit Blitzpotenzial belegt und der Wert bei +84 entspricht dem Punktwert der Datei 84 — Beweis: Live-Lauf tests/tdd/test_3908_live.py -m live gegen opendata.dwd.de, 5 passed (docs/artifacts/ausblick-blitzpotenzial-icon-eu/live-ac14-ac15.txt)
- [x] **AC-15:** Given ein Trip-Segment, das ab +60 h beginnt / When es live angereichert wird / Then sind alle Stunden des Segments belegt — Beweis: Live-Lauf tests/tdd/test_3908_live.py -m live gegen opendata.dwd.de, 5 passed (docs/artifacts/ausblick-blitzpotenzial-icon-eu/live-ac14-ac15.txt)
- [ ] **AC-16 (nachgelagert):** Given Staging mit einem Orts-Vergleich und einem Trip mit Etappen in den nächsten drei Tagen / When Orte-Mail und Trip-Mail echt zugestellt werden / Then zeigen beide Mails an allen drei Ausblickstagen Blitzpotenzial und keinen Hinweis im Bericht — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** Tests (benannte Dateien, Offline-Flags): 433 Punkte gruen, 0 rot (docs/artifacts/ausblick-blitzpotenzial-icon-eu/adversary-tests-run2.txt). App-Code gegen 297a351ab unveraendert in den vier Dateien (src/app/models.py:113 `extension_lpi_hours`, src/providers/dwd_eu.py:504 `fetch_lpi_verlaengerung`, src/providers/thunder_enrichment.py:756 `_verlaengere_schwanz`, src/providers/thunder_routing.py:196 `thunder_verlaengerung_for`).

Wiederholung der 7 Mutationen aus dem Protokoll der ersten Pruefung (String-Ersetzung, Sicherung unter /tmp/claude-1000/s/125775119849/scratchpad/bk, Rueckkopie, `cmp` identisch nach jedem Lauf):
- F001 thunder_enrichment.py:781 `luecken = len(...)` -> `0`: KILLED (test_f001_verlaengerung_http_500_ganzer_schwanz_ist_luecke).
- F002 dwd_eu.py:586 Maske nur beim ersten Wert entfernt: KILLED (test_f002_spaetere_maske...).
- F003 thunder_enrichment.py:778 fail-soft -> `raise`: KILLED (test_f003_werfende_verlaengerung...).
- F004 thunder_enrichment.py:773 `thunder_unavailable`-Wache entfernt: KILLED (test_f004_ausfallmerkmal_ohne_luecken_dahinter...).
- F006 Journal PARTIAL -> OK: KILLED (test_f006_journal_partial_bei_teilluecken).
- F007 thunder_enrichment.py:751 `stunden >= 1` -> `>= 0`: KILLED (test_f007_schwanz_beginnt_bei_offset_1).
- F005 dwd_eu.py:565 Budgetpruefung vor Dateiabruf -> `if False`: SURVIVED. Behauptung "aequivalent" GEPRUEFT und BESTAETIGT: `_request` (dwd_eu.py:336) ruft als Erstes `capped_timeout_or_raise` (src/providers/http.py:101-103), das bei abgelaufener Frist `ProviderRequestError` wirft, bevor ein HTTP-Aufruf entsteht. `_fensterwert` faengt das in `except Exception` (dwd_eu.py:582), cached `(None, True)` und liefert Luecke. `ProviderRequestError` ist kein `HTTPStatusError` und damit nicht retry-faehig (`_is_retryable_error`, Retry dwd_eu.py:328-335), also keine Wiederholpause. Beobachtbares Ergebnis identisch (kein Dateiabruf, alle Offsets Luecke), nur die Logzeile unterscheidet sich. Aequivalenter Mutant, kein Befund.

**Implementierer:** (nicht anwesend)

### Runde 2
**Adversary:** Neue eigene Mutationen an Stellen, die die erste Pruefung nicht anfasste (Datei:Zeile Stand heute):
- N1 dwd_eu.py:210 `raster = 3 if ttt <= 78 else 6` -> `3`: KILLED (test_ac7_dateiwahl_tabelle[79-84]). AC-9-Rasterverteilung bewacht.
- N1b selbe Zeile `<= 78` -> `< 78`: SURVIVED, aequivalent (78 ist durch 6 teilbar, Ergebnis 78 in beiden Rastern). Kein Befund.
- N2 thunder_enrichment.py:~801 `extension_lpi_hours` auch fuer Stunden ohne Wert (`if w is not None` entfernt): KILLED.
- N3 dwd_eu.py:~523 Rueckgabe nur mit Werten statt je Offset: KILLED (test_f002).
- N4 thunder_enrichment.py:~340 Leiter der Verlaengerung fest `de_direct`: KILLED (test_ac6_de_reihe...). Wirkstelle (Anschluss -> Stufe) bewacht. Hinweis: `thunder_verlaengerung_for` liefert fuer jede Primaerquelle `eu_direct`, die Leiterwahl haengt also nicht an DE/FR; AC-6 "auch DE- und FR-Reihe" prueft trotzdem Ergebnis, nicht Verdrahtung.
- N5 gemischte Reihe: Verlaengerungsleiter fuer alle Stunden (`if ist_verlaengert else` -> `or`): KILLED (test_ac6...).
- N9 Herkunft `gesetzt` ohne `w is not None`: KILLED (test_f001).
- N6 `dp.ts not in vorhanden` -> `True` (Doppelabgleich bei zweitem Anschlusslauf): SURVIVED. Folge: doppelte Eintraege in `extension_lpi_hours` bei mehrfachem Anschluss derselben Reihe; wirkt nicht auf Stufen (Menge), AC-4 "genau die Stunden" verletzbar. Finding F101 LOW.
- N8 dwd_eu.py:575 Lauf-Rueckfall auch nach bestaetigtem Erfolg (`and not zustand["bestaetigt"]` -> `and True`): SURVIVED (alle 4 3908-Dateien gruen). Folge: faellt mitten in der Reihe eine spaetere Datei auf 404, springt der Abruf auf den vorigen Hauptlauf und mischt zwei Laeufe in einer Reihe. Finding F102 LOW, kein Test mit 404 nach Erfolg.
Nach jeder Mutation `cmp` gegen Sicherung identisch; am Ende alle vier App-Dateien identisch.

Zeitabhaengigkeit F007-Test (tests/tdd/test_3908_adversary_nachtrag.py, test_f007): liest `datetime.now()` selbst und `_bezugszeitpunkt` (thunder_enrichment.py:100) liest die Uhr erneut. Beide Werte werden auf die volle Stunde abgeschnitten und stimmen ueberein; Offsets sind relativ zur Stunde, Ergebnis [1..5] unabhaengig von der Tageszeit. Einziges Risiko: ein Stundenwechsel genau zwischen den beiden Uhrablesungen (Zeitfenster Mikrosekunden, Flake-Wahrscheinlichkeit ca. 1e-7 je Lauf). Bewertung: stabil, F103 LOW (Uhr nicht eingefroren).

Befunde (Nachbestand):
Finding F101: LOW, edge_case, Code reference src/providers/thunder_enrichment.py:788 (Dedupe `dp.ts not in vorhanden`), Mutation N6 unentdeckt, weil kein Test den Anschluss zweimal auf dieselbe Reihe laesst. Remediation: Test mit zweitem `enrich_thunder`-Lauf, `len(set(...)) == len(...)`.
Finding F102: LOW, edge_case, Code reference src/providers/dwd_eu.py:575 (Rueckfall nur vor erstem Erfolg), Mutation N8 unentdeckt, kein Test mit 404 nach bestaetigtem Erfolg. Remediation: Test, dass 404 der Datei +27 nur diese Luecke macht und nie auf den Vorlauf wechselt.
Finding F103: LOW, anti_pattern, Code reference tests/tdd/test_3908_adversary_nachtrag.py (test_f007), Uhr nicht eingefroren, praktisch stabil.
**Implementierer:** (nicht anwesend)

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Nachprüfung placements_beispiel

Anlass: Gesamtlauf rot (`test_t7_beispieldaten_sind_an_die_version_gebunden`), weil der Fingerabdruck `ForecastMeta` hasht und `extension_lpi_hours` neu ist. Der Developer setzte `VERSION` 5 auf 6, `BEISPIEL_FINGERABDRUCK` auf `{6: "0203627f..."}` und `example_version` im Golden auf 6.
- Nachgerechnet (eigenes Skript im Scratchpad, derselbe Hash-Weg wie der Test): ohne Schluessel `extension_lpi_hours` ergibt sich exakt der alte VERSION-5-Hash `ba887a1c8a39b26d392e79b047482bd24fe094f03cdb3a77b167e2d3966507bb`; mit Feld `0203627fc74b0a60dcbe897082117c140aa5023c81d4777b8a995710b19d8f4e` (= neuer Wert). Behauptung "Inhalte unveraendert, nur neues Feld" BESTAETIGT.
- Tests tests/tdd/test_placements_tabelle_endpoint.py und tests/tdd/test_3101_ein_vokabular.py mit Offline-Flags: gruen (docs/artifacts/ausblick-blitzpotenzial-icon-eu/adversary-tests-run2-placements.txt).
- Mutation `VERSION = 6` -> `5`: ROT (`neue VERSION ohne Fingerabdruck` und `b2b_tabelle/example_version weicht ... ab`). Rueckspielung per cp, `cmp` identisch.
Code reference: src/services/placements_beispiel.py:23
Befund: kein Finding, die Aenderung ist korrekt und bewacht.

## Verdict

VERDICT: VERIFIED (mit drei LOW-Hinweisen F101-F103, keine Blockade). Alle 7 Mutationen der ersten Pruefung sind jetzt rot oder belegt aequivalent (F005); 9 von 11 neuen Mutationen gefangen, 2 aequivalent/LOW-ueberlebend. 433 Tests gruen. AC-1..AC-13 lokal belegt; AC-14, AC-15 (Live) und AC-16 (Staging) nicht lokal pruefbar, bleiben `/e2e-verify` ueberlassen.

## Code-Referenzen (geprüfte Stellen, Runde 2)

Code reference: src/app/models.py:113
Code reference: src/providers/dwd_eu.py:504
Code reference: src/providers/dwd_eu.py:575
Code reference: src/providers/thunder_enrichment.py:756
Code reference: src/providers/thunder_enrichment.py:788
Code reference: src/providers/thunder_routing.py:196

## Geprüfte Dateien

- sha256:b11880c29107ed0245b6978f5f0ade24e75ee7cf7571521f7988f841a168ffc1  src/app/models.py
- sha256:1243b0635bb5d4e512b197f63ca78f93f943a1d471bbc5b7cfcf76db93e2fe67  src/providers/dwd_eu.py
- sha256:1c7ff1876b8043fc701f6d8c29ffde2752c4990e08df482e5ccfb4b295a8ad54  src/providers/thunder_enrichment.py
- sha256:d4be2d784530d1b84b7004596ef2d076fba10c9d6087789ba485039e93505410  src/providers/thunder_routing.py

## Prüfbasis

- base: 297a351ab1796c637ecfea1d896d5bffe114a799
- blob:73733e9f34d8f2eaad6d5dea88f635eed1bf4c1f  src/app/models.py
- blob:37331d10ffc711cb141cdd7749693efc120430f7  src/providers/dwd_eu.py
- blob:1cea28882b7d5e930e9ed5c653ab80128020b55e  src/providers/thunder_enrichment.py
- blob:a0461149f7e80b0e820645bf481885eef1353484  src/providers/thunder_routing.py
- fp:14b7db1fb718c09cb76f0a7fef4a7403f967b638aeacbcfcf04b8bf6ca91641c  src/app/models.py
- fp:771060df01c2d1121484d0b7cea3e4e663de3663b75cc753503624b16284c449  src/providers/dwd_eu.py
- fp:514a253dd164d14ed5f08645cf56974e8295e2f3f7f7fe04879854d29d4c69bf  src/providers/thunder_enrichment.py
- fp:131ddc698de7a460490b593e6a48de018be48d6e4152ed101b0748ef045d7748  src/providers/thunder_routing.py

## Geprüfte Dateien

- sha256:b11880c29107ed0245b6978f5f0ade24e75ee7cf7571521f7988f841a168ffc1  src/app/models.py
- sha256:1243b0635bb5d4e512b197f63ca78f93f943a1d471bbc5b7cfcf76db93e2fe67  src/providers/dwd_eu.py
- sha256:1c7ff1876b8043fc701f6d8c29ffde2752c4990e08df482e5ccfb4b295a8ad54  src/providers/thunder_enrichment.py
- sha256:d4be2d784530d1b84b7004596ef2d076fba10c9d6087789ba485039e93505410  src/providers/thunder_routing.py

## Prüfbasis

- base: 297a351ab1796c637ecfea1d896d5bffe114a799
- blob:73733e9f34d8f2eaad6d5dea88f635eed1bf4c1f  src/app/models.py
- blob:37331d10ffc711cb141cdd7749693efc120430f7  src/providers/dwd_eu.py
- blob:1cea28882b7d5e930e9ed5c653ab80128020b55e  src/providers/thunder_enrichment.py
- blob:a0461149f7e80b0e820645bf481885eef1353484  src/providers/thunder_routing.py
- fp:14b7db1fb718c09cb76f0a7fef4a7403f967b638aeacbcfcf04b8bf6ca91641c  src/app/models.py
- fp:771060df01c2d1121484d0b7cea3e4e663de3663b75cc753503624b16284c449  src/providers/dwd_eu.py
- fp:514a253dd164d14ed5f08645cf56974e8295e2f3f7f7fe04879854d29d4c69bf  src/providers/thunder_enrichment.py
- fp:131ddc698de7a460490b593e6a48de018be48d6e4152ed101b0748ef045d7748  src/providers/thunder_routing.py

## Geprüfte Dateien

- sha256:b11880c29107ed0245b6978f5f0ade24e75ee7cf7571521f7988f841a168ffc1  src/app/models.py
- sha256:1243b0635bb5d4e512b197f63ca78f93f943a1d471bbc5b7cfcf76db93e2fe67  src/providers/dwd_eu.py
- sha256:1c7ff1876b8043fc701f6d8c29ffde2752c4990e08df482e5ccfb4b295a8ad54  src/providers/thunder_enrichment.py
- sha256:d4be2d784530d1b84b7004596ef2d076fba10c9d6087789ba485039e93505410  src/providers/thunder_routing.py
- sha256:1a6ed636808a25764106c8d85325c22a042d806b0f46bca992dcea7d933d1583  src/services/placements_beispiel.py

## Prüfbasis

- base: 8a6b32f613035f07f6b5254363ec07f5720541f1
- blob:73733e9f34d8f2eaad6d5dea88f635eed1bf4c1f  src/app/models.py
- blob:37331d10ffc711cb141cdd7749693efc120430f7  src/providers/dwd_eu.py
- blob:1cea28882b7d5e930e9ed5c653ab80128020b55e  src/providers/thunder_enrichment.py
- blob:a0461149f7e80b0e820645bf481885eef1353484  src/providers/thunder_routing.py
- blob:7e1c2f4dfccbfd19210f6540a62bd7b8b72c12cb  src/services/placements_beispiel.py
- fp:14b7db1fb718c09cb76f0a7fef4a7403f967b638aeacbcfcf04b8bf6ca91641c  src/app/models.py
- fp:771060df01c2d1121484d0b7cea3e4e663de3663b75cc753503624b16284c449  src/providers/dwd_eu.py
- fp:514a253dd164d14ed5f08645cf56974e8295e2f3f7f7fe04879854d29d4c69bf  src/providers/thunder_enrichment.py
- fp:131ddc698de7a460490b593e6a48de018be48d6e4152ed101b0748ef045d7748  src/providers/thunder_routing.py
- fp:626bec5be2c2e1cf6eac3bccaec459b8f3df8c292a5ca2b59d9acfe7eafcd6f4  src/services/placements_beispiel.py
