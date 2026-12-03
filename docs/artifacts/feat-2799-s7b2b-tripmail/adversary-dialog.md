# Adversary Dialog — feat-2799-s7b2b-tripmail
Spec: docs/specs/modules/feat_2799_s7b2b_tripmail.md
Datum: 2026-12-03 08:59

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
**Adversary:** Tests mit benannten Dateien: 181 passed (s7b2b, s7b2a, s7b1b, s7a2, s7a3a, validator_ampelfarbe_orte, Goldens, golden_freigabe, ampel_schwellen_katalog, i18n). Mutationen per String-Ersetzung mit externer Sicherung, danach per cmp identisch:
- M1 faerbt_an im Zweig freezing_level entfernt: ROT (AC-8). Gefangen.
- M2 über/unter vertauscht: ROT (AC-1/2/3/5/7). Gefangen.
- M3 Ton fest neutral: ROT (AC-1/2/3/5/7). Gefangen.
- M4 Bezug nicht runden: GRÜN. Ungefangen, F001.
- M5 Werte <=0 nicht filtern: ROT (AC-6). Gefangen.
- M6 Toleranz 5 m: ROT (AC-12). Gefangen.
- M7 Gegenprobe gegen bezug_etappen weglassen: GRÜN. Ungefangen, F002.
- M8 EN-Schlüssel entfernt: ROT (AC-3/AC-5). Gefangen.
- Zusatz: Pillen-Gegenprobe entfernt ROT; „gefärbt ohne Quelle" entfernt ROT; Offset entfernt ROT; erster statt schärfster Wert ROT; Schnee ohne faerbt_an ROT; Hinweis-Zweig ROT; relative Spalten ohne Bezug nicht streichen GRÜN, F003.

Finding:
  ID: F001
  Severity: HIGH
  Category: edge_case
  Code reference: src/output/renderers/email/helpers.py:1821
  Description: `fmt_bezug_wert(wert, round(ampel["bezug_m"]), "etappe", lang)`. Ohne round() blieb der AC-7-Test grün (ganzzahliger Wert 2400, Bezug 2400,4). Mit Wert 2400,6 ergibt ungerundet „+0 m … (2401 m)", gerundet „+1 m … (2401 m)".
  Spec requirement: AC-7 und Mutation 4
  Conflict: Mutation 4 wurde von keinem Test gefangen.
  Remediation: AC-7-Test mit Nachkomma-Wert.

Finding:
  ID: F002
  Severity: MEDIUM
  Category: edge_case
  Code reference: .claude/hooks/briefing_mail_validator.py:1317
  Description: Gegenprobe des Mail-Bezugs (Kachel/Klartext) gegen bezug_etappen kann entfallen, ohne dass ein Test rot wird; die Pillen-Prüfung (briefing_mail_validator.py:1262) meldet im Testfall dasselbe.
  Spec requirement: AC-11 / Mutation 7
  Conflict: Kachel-Prüfung nicht isoliert bewacht.
  Remediation: AC-11-Test ohne Bezugspillen mit falscher Kachel.

Finding:
  ID: F003
  Severity: LOW
  Category: edge_case
  Code reference: .claude/hooks/briefing_mail_validator.py:1316
  Description: Zweig „kein Bezug, relative Spalten aus den Soll-Grenzen streichen" ungeprüft.
  Spec requirement: Implementation Details Punkt 7
  Conflict: Wirkung der Zeile nicht belegt.
  Remediation: Test mit rohen Grenzen im Soll.

Weitere Prüfungen: Der geänderte AC-10-Test in tests/tdd/test_2799_s7b2a_vorbau.py ist scharf (Hinweis-Pille neutral und genau einmal, Original verschwunden, `mit_patch.replace(hinweis, original[0]) == ohne_patch`). `_bezug_etappen` stimmt mit `_compute_stage_stats` überein. Code reference: .claude/hooks/_soll_aus_konfiguration.py:734 (Aufruf in trip_soll Zeile 798).
Code reference: .claude/hooks/_soll_aus_konfiguration.py:734

**Implementierer:** Drei Tests ergänzt (test_ac7_relativwert_gegen_gerundeten_bezug, test_ac11_kachel_bezug_nicht_in_etappen_ohne_pillen_ist_befund, test_ac11_hinweis_ohne_bezug_keine_rohen_grenzen); jede Mutation macht genau ihren Test rot; Produktivcode unverändert. 401 passed.

### Runde 2
**Adversary:** Die drei neuen Tests geprüft, Mutationen erneut per String-Ersetzung:
- M4 (Code reference: src/output/renderers/email/helpers.py:1821): ROT durch test_ac7_relativwert_gegen_gerundeten_bezug („+0 m … (2401 m)" statt „+1 m"). Geschlossen.
- M7 (Code reference: .claude/hooks/briefing_mail_validator.py:1317): ROT durch test_ac11_kachel_bezug_nicht_in_etappen_ohne_pillen_ist_befund (Pillen entfernt, kein „Pille"-Befund, nur die Kachel-Gegenprobe greift). Geschlossen.
- M11/F003 (Code reference: .claude/hooks/briefing_mail_validator.py:1316): ROT durch test_ac11_hinweis_ohne_bezug_keine_rohen_grenzen („green statt red"). Geschlossen.
Validator und helpers.py per cmp identisch zur Sicherung. Voller Satz ohne -q: 266 passed, 0 failed. Keine Regression.
**Implementierer:** keine weiteren Punkte offen.

## Confirmations
- AC-1: Code reference: src/output/renderers/email/helpers.py:1803 — Pille, Zelle, Präfix orange; Mutation 3 fängt es. CONFIRMED
- AC-2: Code reference: src/output/renderers/email/helpers.py:1821 — DE-Text, schärfste Stunde; Mutation 2 fängt es. CONFIRMED
- AC-3: Code reference: src/output/renderers/email/helpers.py:1821 — EN-Text; Mutation 8 fängt es. CONFIRMED
- AC-4: Code reference: src/output/renderers/email/helpers.py:1815 — Hinweis neutral; Hinweis-Zweig-Mutation fängt es. CONFIRMED
- AC-5: Code reference: src/output/renderers/email/helpers.py:1915 — Schneefallgrenze-Pille; Mutationen 2, 8 fangen es. CONFIRMED
- AC-6: Code reference: src/output/renderers/email/helpers.py:1915 — Werte <=0 gefiltert; Mutation 5 fängt es. CONFIRMED
- AC-7: Code reference: src/output/renderers/email/helpers.py:1821 — Rundung; Mutation 4 jetzt gefangen. CONFIRMED
- AC-8: Code reference: src/output/renderers/email/helpers.py:1924 — Mutation 1 und Goldens fangen es. CONFIRMED
- AC-9: Code reference: .claude/hooks/briefing_mail_validator.py:1299 — drei Bezugsquellen ohne Befund. CONFIRMED
- AC-10: Code reference: .claude/hooks/briefing_mail_validator.py:1299 — falsch getönte Zelle gibt Befund. CONFIRMED
- AC-11: Code reference: .claude/hooks/briefing_mail_validator.py:1317 — Mutationen 7 und 11 jetzt gefangen. CONFIRMED
- AC-12: Code reference: .claude/hooks/_soll_aus_konfiguration.py:734 — bezug_etappen mit beiden Maxima; Mutation 6 fängt es. CONFIRMED

## Herkunft der Vorbedingungen

Wegpunkthöhen, stage_stats und das Ampel-Template alpen-trekking stammen aus Test-Fixtures und der Konfiguration. bezug_etappen kommt aus trip_soll (Code reference: .claude/hooks/_soll_aus_konfiguration.py:798), nicht aus der Mail, also nicht zirkulär.

## Verdict

VERDICT: VERIFIED

Alle 8 Pflicht-Mutationen der Spec und die Zusatzmutationen werden gefangen; F001 bis F003 durch Tests geschlossen. 266 passed, 0 failed, keine Regression. Checkliste 15/15.

## Geprüfte Dateien

- sha256:2cb5a057b944ca41a0dad6e6f9dcd403726942e25b7d8e977870404db70b8933  .claude/hooks/briefing_mail_validator.py
- sha256:275bdf3c016f637fc9592fec80eb50a0eb0b587a89805a8933fb725331f29979  src/output/renderers/email/helpers.py

## Prüfbasis

- base: 10c10d7a98effdfc63caffda4aefe7406a33d323
- blob:4741184067fdc891045ec326aa79898be88d9579  .claude/hooks/briefing_mail_validator.py
- blob:e683c76fa86d663aa6ae57e18a117dc0ccb00e02  src/output/renderers/email/helpers.py
- fp:d8390f677a673a84d821350b74d2928612cebb8c1c6e5fc008025179775b75fd  .claude/hooks/briefing_mail_validator.py
- fp:73890086613efe4ac5be5b8ab10f23b91e6ef8c2b35ca98b4f2e438f4f240faf  src/output/renderers/email/helpers.py

## Geprüfte Dateien

- sha256:8c805e6b846696b7e9a8773abc63caabe8dd887d2d40d0f59f2b656a0d30bedf  .claude/hooks/_soll_aus_konfiguration.py
- sha256:2cb5a057b944ca41a0dad6e6f9dcd403726942e25b7d8e977870404db70b8933  .claude/hooks/briefing_mail_validator.py
- sha256:275bdf3c016f637fc9592fec80eb50a0eb0b587a89805a8933fb725331f29979  src/output/renderers/email/helpers.py

## Prüfbasis

- base: 10c10d7a98effdfc63caffda4aefe7406a33d323
- blob:1333aa6fbcb8f0d4e9ca006f38930e3cc90fc3e0  .claude/hooks/_soll_aus_konfiguration.py
- blob:4741184067fdc891045ec326aa79898be88d9579  .claude/hooks/briefing_mail_validator.py
- blob:e683c76fa86d663aa6ae57e18a117dc0ccb00e02  src/output/renderers/email/helpers.py
- fp:8557abb7943376526e9c1fddfd4951c9808262f70232d7e2f25292d44d04946c  .claude/hooks/_soll_aus_konfiguration.py
- fp:d8390f677a673a84d821350b74d2928612cebb8c1c6e5fc008025179775b75fd  .claude/hooks/briefing_mail_validator.py
- fp:73890086613efe4ac5be5b8ab10f23b91e6ef8c2b35ca98b4f2e438f4f240faf  src/output/renderers/email/helpers.py

## Geprüfte Dateien

- sha256:8c805e6b846696b7e9a8773abc63caabe8dd887d2d40d0f59f2b656a0d30bedf  .claude/hooks/_soll_aus_konfiguration.py
- sha256:2cb5a057b944ca41a0dad6e6f9dcd403726942e25b7d8e977870404db70b8933  .claude/hooks/briefing_mail_validator.py
- sha256:275bdf3c016f637fc9592fec80eb50a0eb0b587a89805a8933fb725331f29979  src/output/renderers/email/helpers.py

## Prüfbasis

- base: 10c10d7a98effdfc63caffda4aefe7406a33d323
- blob:1333aa6fbcb8f0d4e9ca006f38930e3cc90fc3e0  .claude/hooks/_soll_aus_konfiguration.py
- blob:4741184067fdc891045ec326aa79898be88d9579  .claude/hooks/briefing_mail_validator.py
- blob:e683c76fa86d663aa6ae57e18a117dc0ccb00e02  src/output/renderers/email/helpers.py
- fp:8557abb7943376526e9c1fddfd4951c9808262f70232d7e2f25292d44d04946c  .claude/hooks/_soll_aus_konfiguration.py
- fp:d8390f677a673a84d821350b74d2928612cebb8c1c6e5fc008025179775b75fd  .claude/hooks/briefing_mail_validator.py
- fp:73890086613efe4ac5be5b8ab10f23b91e6ef8c2b35ca98b4f2e438f4f240faf  src/output/renderers/email/helpers.py
