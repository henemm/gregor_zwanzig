---
entity_id: feat_2799_s7b2b_tripmail
type: feature
created: 2026-12-03
updated: 2026-12-03
superseded_by: [feat_2799_s7b2f2a_absolut_mail (Pillentext relativ)]
status: draft
version: "1.0"
issue: 2799
epic: 2791
workflow: feat-2799-s7b2b-tripmail
adr: [ADR-0106, ADR-0095, ADR-0104]
tags: [ampel, trip-mail, nullgradgrenze, schneefallgrenze, bezugshoehe, validator, i18n, kanal-paritaet, epic-2791]
---

# Einstellungen neu S7, Teil-PR S7b2b: Trip-Mail, Nullgrad-/Schneefallgrenze relativ zur höchsten Stelle (#2799)

> **Anzeige abgelöst 21.12.2026** durch `feat_2799_s7b2f2a_absolut_mail.md` (PO-Entscheid: Nullgrad-/Schneefallgrenze immer absolut in m über Meer, Färbung relativ; ohne Bezug ungefärbt ohne Hinweis). Die relative Textform unten gilt nicht mehr.

## Approval

- [ ] Approved

> Dieser Teil ist technisch, bis zur Aktivierung (S7b2f) byte-gleich, und von der freigegebenen Gesamt-Spec `feat_2799_s7_ampel_weitere.md` gedeckt (E2, Nachtrag Teil S7b2 Entscheide 1 bis 4, AC-1, AC-10, AC-22, AC-23). Es ist keine neue PO-Freigabe nötig (PO-Auftrag 2026-12-01, wie bei S7b2a). Das PO-Briefing erzeugt der Workflow trotzdem.

## Purpose

Zweiter Teil von Lieferplan-Zeile S7b2 (`docs/context/feat-2799-s7b2-aktivierung.md`). Die Trip-Mail (HTML, Klartext, Kompakt) wird Verbraucher von Marker `bezug_m` und Formatierer `fmt_bezug_wert`/`fmt_bezug_hinweis` aus S7b2a:

1. **Pille Nullgradgrenze:** zeigt bei aktiver Bewertung den relativen Hauptwert („+250 m über höchster Stelle (2650 m) · 14:00") mit Ton aus der Ampel statt fest neutral; ohne Bezug den Hinweis „keine Höhe bekannt, nicht bewertet" (neutral).
2. **Pille Schneefallgrenze:** neu, gleiches Muster (heute gibt es keine).
3. **Validator** `briefing_mail_validator.py` prüft relative Spalten und Pillen gegen den Bezug aus der Konfiguration (nicht zirkulär).

Bis S7b2f stehen beide Metriken nicht in `AMPEL_LESER`; alle Ausgaben bleiben byte-gleich. Alle Wirkungstests patchen `app.ampel.AMPEL_LESER` (und `_AMPEL_SPALTEN` des Validators) zur Laufzeit.

Grundlage: `docs/context/feat-2799-s7b2b-tripmail.md`, Gesamt-Spec, `feat_2799_s7b2a_vorbau.md`, ADR-0106, ADR-0095, ADR-0104.

## Source

- **File:** `src/output/renderers/email/helpers.py`
- **Identifier:** `_pill_for_metric` (Zweig `freezing_level` geändert, Zweig `snowfall_limit` neu)
- **Weitere Dateien:** `src/i18n/messages/de/mail.json`, `src/i18n/messages/en/mail.json`, `.claude/hooks/briefing_mail_validator.py` (`_soll_ampel`, Pillen-Prüfung), Soll-Modul `_soll_aus_konfiguration.py` (`trip_soll`, neuer Schlüssel `bezug_etappen`)

> **Schicht-Hinweis:** Python-Core (`src/output/renderers/`, `src/i18n/`) plus Hook-Validator (`.claude/hooks/`). Kein Frontend, keine Go-API.
>
> **Trip/Ortsvergleich-Teilung (#1170):** Es entsteht kein Pendant. Die Pillen-Funktion ist Trip-eigen (Orte folgen in S7b2d1/d2 über denselben Formatierer aus S7b2a).
>
> **Mandantentrennung:** Kein Endpunkt, keine Nutzerdaten bewegt; der Bezug kommt aus den Etappen des jeweiligen Trips.
>
> **Kanäle:** Betrifft E-Mail (HTML, Klartext, Kompakt). Telegram und SMS folgen in S7b2c; Premium-SMS bleibt bis dahin unverändert (ADR-0095, Parität stellt S7b2c her). Das Kompakt-Präfix trägt dieselbe Stufe wie die HTML-Pille.
>
> **i18n:** Texte nur über den Katalog (ADR-0104); Protokoll-Token nie übersetzt.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `feat_2799_s7_ampel_weitere.md` | Gesamt-Spec | E2, Nachtrag S7b2 Entscheide 1 bis 4, AC-1, AC-10, AC-22, AC-23 |
| `feat_2799_s7b2a_vorbau.md` | Teil-Spec | Marker `bezug_m`, Wächter, `fmt_bezug_wert`, `fmt_bezug_hinweis` (live) |
| `src/app/ampel.py` (`AMPEL_LESER`, `faerbt_an`, `schwellen_aus_ampel`, `ampel_mit_bezug`, `bezug_fuer`) | Modul | Aktivierungsschalter, Wächter, Bezug |
| `src/output/renderers/email/helpers.py` (`_pille_ampelton`, `build_metrics_summary_pills`, `fmt_val`) | Modul | Pillenbau, Ton |
| `src/output/renderers/email/compact.py` (`_severity_prefix`) | Modul | Präfix aus Ton, unverändert |
| `src/output/renderers/trip_report.py` (l.195), `src/services/trip_report_scheduler.py` (l.1401) | Module | liefern `ampel_mit_bezug` und `stage_stats` mit `max_elevation_m` |
| `src/i18n/messages/{de,en}/mail.json`, `geteilt.json` | Katalog | Pillen-Schlüssel, Hinweis |
| `tests/golden/email/*`, `tests/tdd/test_2799_s7b1b_bezug.py`, `test_2799_s7b2a_vorbau.py`, `test_2799_s7a2_ampel_aktivierung.py` (`_validator_drift`), `test_validator_ampelfarbe_orte.py`, `test_2799_s7a3a_schneehoehe.py` | Tests | Byte-Gleichheit, Ratschen |

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/output/renderers/email/helpers.py` | MODIFY | Zweig `freezing_level`: bei `faerbt_an("pille", mid)` relativer Text/Ton bzw. Hinweis; neuer Zweig `snowfall_limit` (Werte `<= 0` gefiltert, inaktiv `None`); `_PILL_CATALOG_ORDER` und `_KACHEL_SCHLUESSEL` unverändert |
| `src/i18n/messages/de/mail.json` | MODIFY | neue Pillen-Schlüssel (Nullgradlinie und Schneefallgrenze je mit Bezug und als Hinweis-Variante) |
| `src/i18n/messages/en/mail.json` | MODIFY | dieselben Schlüssel |
| `.claude/hooks/briefing_mail_validator.py` | MODIFY | `_soll_ampel` relative Spalten, Bezug aus der Mail, Pillen-Regex, Gegenprobe gegen `bezug_etappen` |
| `.claude/hooks/_soll_aus_konfiguration.py` (Soll-Modul des Validators) | MODIFY | `trip_soll` liefert `bezug_etappen` |
| `tests/tdd/test_2799_s7b2b_tripmail.py` | CREATE | Wirkungstests (RED zuerst) |

`html.py`, `plain.py`, `compact.py` bleiben unverändert: Pillen entstehen nur über `build_metrics_summary_pills`, Stundenzellen färben über `faerbt_an` automatisch (Entscheid 1), das Kompakt-Präfix folgt dem Ton. Telegram/SMS nutzen `_pill_for_metric` nicht.

### Estimated Changes

- Files: 5 Produktiv-/Hook-Dateien (Limit eingehalten), 1 neue Testdatei
- LoC: Produktivcode ca. +200, Tests ca. 300

**In Scope:** Pillen Nullgrad-/Schneefallgrenze der Trip-Mail, Katalogschlüssel, Validator-Erweiterung, `bezug_etappen` im Soll.

**Out of Scope:**
- Telegram und SMS (S7b2c), Orte (S7b2d1/d2), Ausblick (S7b2e).
- Aktivierung `AMPEL_LESER`, `_AMPEL_SPALTEN`, `_PILL_CATALOG_ORDER`/`_KACHEL_SCHLUESSEL` um `snowfall_limit`, Goldens mit `stage_stats` (S7b2f).
- Alarm-, Befehls- und CLI-Pfade (S7c1).

## Implementation Details

1. **Pille Nullgradgrenze, aktiv** (`faerbt_an("pille", "freezing_level")` wahr, `ampel["bezug_m"]` vorhanden): Der entscheidende Wert ist der schärfste Wert (`schlimmster_index` über `ampel_schaerfe`), die Zeit die Stunde dieses Werts. Bezug beim Verbraucher auf ganze Meter gerundet (`round(ampel["bezug_m"])`, Nebenbefund F001 aus S7b2a, damit „+0 m" nie neben einem abweichenden Absolutwert steht). Text: `0°-Linie {fmt_bezug_wert(worst, round(bezug_m), 'etappe', lang)} · {HH}:00`, Ton über `_pille_ampelton`. EN analog mit dem bestehenden Präfix `Freezing level` aus `mail.pille.nullgradlinie`.
2. **Ohne `bezug_m`, aber aktiv:** Text `0°-Linie {fmt_bezug_hinweis(lang)}` (EN `Freezing level …`), neutral. Das Präfix steht mit Leerzeichen und ohne Doppelpunkt, weil `kachel_metrik` die Pille über das Präfix zuordnet. Einmal je Mail (Entscheid 3).
3. **Inaktiv** (`faerbt_an` falsch, also bis S7b2f der Normalfall): Bestandsverhalten, Text und fester neutraler Ton unverändert.
4. **Pille Schneefallgrenze (neu):** Feld `dp.snowfall_limit_m`; Werte `<= 0` werden gefiltert (Entscheid 4), kein Wert übrig ergibt `None`, inaktiv ergibt `None`. Bezeichnung aus der bestehenden Katalog-Benennung der Schneefallgrenze (DE „Schneefallgrenze", EN „Snow line", Schlüssel `vergleich.zeile.snowfall_limit`), im Pillen-Schlüssel in `mail.json` gleich gehalten. Aufbau wie Nullgrad (Text mit Bezug, Hinweis, Ton), Beispiel „Schneefallgrenze −120 m unter höchster Stelle (2280 m) · 06:00".
5. **Rückfall-Renderpfade ohne Bezug** (Goldens, Vorschau) zeigen nach S7b2f den Hinweis; das ist dokumentiert und korrekt (Known Limitations).
6. **Ton gegen ungerundete Grenzen:** Der Ton entsteht aus den absoluten, ungerundeten Grenzen; nur die Anzeige rundet. Bewusster Randfall, per Test festgehalten.
7. **Validator `_soll_ampel`:** Für relative Spalten (`freeze_lvl`, `snow_limit`) wird der Bezug aus der Mail gelesen: Kennzahlen-Kachel „Max Höhe" (HTML), „max. N m" (Klartext), sonst aus der Pille (absolut minus relativ), Toleranz ±1 m. Der Bezug muss in `bezug_etappen` aus `trip_soll` liegen (nicht zirkulär). Steht der Hinweis „keine Höhe bekannt" in der Mail, sind relative Spalten ungefärbt. Fehlt Quelle und Hinweis, während eine relative Spalte gefärbt ist, entsteht ein Befund. Pillen-Prüfung: Regex akzeptiert `+`, ASCII `-` und U+2212; es muss gelten relativ gleich absolut minus Bezug (±1). `_AMPEL_SPALTEN` bleibt bis S7b2f unverändert (Drift-Ratsche `_validator_drift`); Tests patchen sie.
8. **Soll:** `trip_soll` liefert `bezug_etappen` als höchste Wegpunkthöhe je Etappe (gleiche Rechnung wie im Scheduler, `max_elevation_m`).
9. **Reihenfolge:** RED-Tests, Katalog, `helpers.py`, Soll-Modul, Validator, Goldens unverändert prüfen, Modus-Matrix, frischer Validator-Lauf, Adversary.

## Expected Behavior

- **Input:** Trip-Briefing mit bezugsbereinigter Ampel (`bezug_m`) und `stage_stats`; zur Laufzeit gepatchtes `AMPEL_LESER`.
- **Output:** Pillen mit relativem Wert, Zeit und Ampelton; Stundenzellen nach relativer Stufe gefärbt, Absolutwert bleibt; Kompakt-Präfix gleicher Stufe. Ohne Patch: Ausgaben byte-gleich.
- **Side effects:** keine, keine Datenmigration, keine neuen Alarme.

## Acceptance Criteria

Die Nummern AC-1 bis AC-12 gelten nur in dieser Teil-Spec. Bezug zur Gesamt-Spec: AC-1 bis AC-3, AC-5 und AC-6 betreffen den Mail-Teil von Gesamt-AC-1 und AC-10, AC-4 und AC-7 den Mail-Teil von Gesamt-AC-10 und AC-22, AC-8 bis AC-12 sichern Gesamt-AC-22 und AC-23 (Validator vor Aktivierung); die Teile Telegram/SMS, Orte und Ausblick folgen in S7b2c bis e.

- **AC-1:** Given Trip „Alpen-Trekking" mit höchster Stelle 2400 m und Nullgradgrenze 2300 m in einer Stunde, `AMPEL_LESER` zur Laufzeit um die Nullgradgrenze erweitert / When die Trip-Mail erzeugt wird / Then ist die Pille Nullgradgrenze orange, die Stundenzelle derselben Stunde orange (Absolutwert 2300 m bleibt) und die Kompakt-Pille trägt das Präfix „!!"
  - Test: echter Render in HTML, Klartext und Kompakt mit `stage_stats` (`max_elevation_m` 2400); Pille und Zelle orange, Kompakt-Pille beginnt mit „!!".

- **AC-2:** Given Nullgradgrenze 2650 m bei höchster Stelle 2400 m, aktiv / When die Mail DE erzeugt wird / Then lautet die Pille „0°-Linie +250 m über höchster Stelle (2650 m) · HH:00" mit der Stunde des schärfsten Werts
  - Test: exakter Pillentext aus dem Render, Stunde gleich Stunde des schlimmsten Werts bei mehreren Stunden.

- **AC-3:** Given dieselben Werte / When die Mail EN erzeugt wird / Then lautet die Pille „Freezing level +250 m above highest point (2650 m) · HH:00"
  - Test: exakter Pillentext EN; Minus bei negativem Wert ist U+2212.

- **AC-4:** Given aktiv, aber ohne bekannte Höhe (`bezug_m` fehlt) / When die Mail DE und EN erzeugt wird / Then lautet die Pille „0°-Linie keine Höhe bekannt, nicht bewertet" bzw. „Freezing level no elevation known, not rated" ohne Doppelpunkt, mit neutralem Ton und ohne Stufenfarbe in Stundenzellen
  - Test: Render mit Ampel ohne Marker; Text beider Sprachen exakt; Ton neutral; Pille wird von `kachel_metrik` per Präfix zugeordnet.

- **AC-5:** Given Schneefallgrenze 2280 m bei höchster Stelle 2400 m, aktiv / When die Mail DE und EN erzeugt wird / Then erscheint eine neue Pille „Schneefallgrenze −120 m unter höchster Stelle (2280 m) · HH:00" bzw. „Snow line −120 m below highest point (2280 m) · HH:00" mit Ton nach relativer Stufe
  - Test: Render beider Sprachen; Pillentext exakt; Ton gleich `_pille_ampelton`-Ergebnis; Kompakt-Präfix gleiche Stufe.

- **AC-6:** Given Schneefallgrenze 0 in allen Stunden (kein Wert) oder Metrik nicht aktiv / When die Mail erzeugt wird / Then entsteht keine Schneefallgrenze-Pille und die Stundenzelle zeigt „–"
  - Test: Werte 0 aktiv ergibt keine Pille und Zelle „–"; inaktiv (ohne Patch) ebenfalls keine Pille.

- **AC-7:** Given ein Bezug mit Nachkommastellen (2400,4 m) und Nullgradgrenze 2400 m / When die Pille erzeugt wird / Then stehen Relativwert und Absolutwert konsistent mit gerundetem Bezug („+0 m über höchster Stelle (2400 m)"), und der Ton richtet sich nach den ungerundeten Grenzen
  - Test: Bezug 2400,4; Pillentext exakt; Ton gleich dem Ton aus `schwellen_aus_ampel` mit ungerundetem Bezug (Randfall dokumentiert).

- **AC-8:** Given ohne Patch (`AMPEL_LESER` ohne die beiden Metriken) / When alle bestehenden Golden-Mails und die drei Formate (HTML, Klartext, Kompakt) erzeugt werden / Then sind alle Ausgaben byte-gleich zum Stand vor dem Teil (Gesamt-AC-22), und kein Golden wird neu geschrieben
  - Test: bestehende Golden-Tests, `test_2799_s7b1b_bezug.py`, `test_2799_s7b2a_vorbau.py` grün; Golden-Dateien im Diff unverändert; zusätzlich Vergleich der drei Formate mit und ohne `stage_stats` ohne Patch.

- **AC-9:** Given eine korrekte Mail mit aktiver Nullgradgrenze, Bezug 2400 m in der Kennzahlen-Kachel / When der Validator läuft / Then besteht sie ohne Befund
  - Test: echte Mail (Render) in den Validator; Ergebnis ohne Finding; Variante Klartext „max. 2400 m".

- **AC-10:** Given eine Mail, in der eine relative Spalte falsch getönt ist (Zelle grün statt orange) / When der Validator läuft / Then meldet er einen Befund
  - Test: gezielt verfälschte Zellenfarbe der Mail; Validator liefert Befund für die Spalte.

- **AC-11:** Given eine Mail, deren angezeigter Bezug nicht in der Menge der Etappen-Maximalhöhen (`bezug_etappen` aus `trip_soll`) liegt, oder in der eine relative Spalte gefärbt ist, obwohl weder Bezugsquelle noch Hinweis vorhanden sind / When der Validator läuft / Then meldet er jeweils einen Befund; steht der Hinweis „keine Höhe bekannt" in der Mail und sind die relativen Spalten ungefärbt, besteht sie
  - Test: drei Mails (falscher Bezug, gefärbt ohne Quelle, Hinweis mit ungefärbten Spalten); je erwartetes Ergebnis.

- **AC-12:** Given ein Trip mit zwei Etappen unterschiedlicher höchster Stelle (z. B. 2400 m und 2650 m) / When `trip_soll` und die Mail geprüft werden / Then enthält `bezug_etappen` beide Maxima, und der Pillen-Check (Regex akzeptiert `+`, ASCII `-` und U+2212; relativ gleich absolut minus Bezug, ±1 m) besteht für jede Etappe mit ihrem eigenen Bezug
  - Test: `trip_soll` liefert beide Wegpunkt-Maxima; Pillen-Check mit „+250", „-120" und „−120" besteht, Abweichung um 2 m wird als Befund gefunden.

## Test Plan

### Automated Tests (TDD RED)

Kein Mock-Theater: echte Ampeln, echter Katalog, echter Renderer, echter Validator; `uv run pytest` nur mit benannten Dateien.

- [ ] Neue Datei `tests/tdd/test_2799_s7b2b_tripmail.py`: AC-1 bis AC-12 mit gepatchtem `app.ampel.AMPEL_LESER` und `_AMPEL_SPALTEN`. RED zuerst: heute ist die Pille fest neutral ohne Bezug, es gibt keine Schneefallgrenze-Pille und keine relative Validator-Prüfung.
- [ ] Byte-Gleichheit (AC-8): alle Goldens und Bestandstests unverändert grün.
- [ ] Ratschen grün: `test_2799_s7a2_ampel_aktivierung.py` (`_validator_drift`), `test_validator_ampelfarbe_orte.py`, `test_2799_s7a3a_schneehoehe.py`.
- [ ] **Renderer-Commit-Gate:** Modus-Matrix-Test und frischer Validator-Lauf sind trotz Byte-Gleichheit Pflicht vor dem Commit.
- [ ] **Mutations-Gegenproben für den Adversary** (String-Ersetzung mit externer Sicherungskopie, nie `git checkout/stash/reset`): (1) `faerbt_an`-Bedingung im Zweig `freezing_level` entfernen, danach AC-8 rot; (2) über/unter im Pillentext vertauschen, danach AC-2, AC-3 und AC-5 rot; (3) Ton fest neutral lassen, danach AC-1 rot; (4) Bezug nicht runden, danach AC-7 rot; (5) Werte `<= 0` nicht filtern, danach AC-6 rot; (6) Toleranz im Validator auf 5 m erhöhen, danach AC-12 rot; (7) Gegenprobe gegen `bezug_etappen` weglassen, danach AC-11 rot; (8) EN-Schlüssel entfernen, danach AC-3 und AC-5 rot.

### Live-E2E (nur `/e2e-verify` gegen Staging)

- [ ] Staging-Trip-Mail (DE und EN) unverändert gegenüber dem Stand vor dem Teil; `briefing_mail_validator.py` Exit 0; trägt der Staging-Testtrip die Kennzahlen-Kachel, wird das im Lauf festgehalten.

## Definition of Done

- [ ] AC-1 bis AC-12 grün, Kern-Schicht 100 % grün, alle 6 CI-Checks grün.
- [ ] Modus-Matrix und frischer Validator-Lauf für das Renderer-Commit-Gate.
- [ ] Adversary VERIFIED inklusive der acht Mutations-Gegenproben.
- [ ] Staging-Lauf und `/e2e-verify` grün, Prod-Deploy mit Selftest Exit 0; Issue #2799 bleibt offen (S7b2c bis f folgen).

## Known Limitations

- Rückfall-Renderpfade ohne Bezug (Goldens, Vorschau) zeigen nach S7b2f den Hinweis „keine Höhe bekannt, nicht bewertet"; das ist gewollt.
- Der Ton nutzt ungerundete Grenzen, die Anzeige rundet auf ganze Meter; an der Stufengrenze kann der gerundete Wert also scheinbar zur anderen Stufe gehören.
- `_PILL_CATALOG_ORDER` und `_KACHEL_SCHLUESSEL` bekommen `snowfall_limit` erst in S7b2f (sonst Überblick-Fehlalarm im Soll); `_AMPEL_SPALTEN` bleibt bis dahin unverändert.
- Telegram, SMS und Premium-SMS zeigen die neue Darstellung erst ab S7b2c; Orte ab S7b2d1/d2, Ausblick ab S7b2e.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue (ADR-0106, ADR-0095 und ADR-0104 werden umgesetzt, nicht geändert).
- **Rationale:** Variante V3: Pille über `_pille_ampelton` und Formatierer aus S7b2a, Bezug aus dem Marker statt neuer Parameter; `html.py`, `plain.py` und `compact.py` bleiben unberührt, weil Pillen, Zellenfärbung und Präfix über gemeinsame Helfer laufen. Der Validator prüft den Bezug gegen die Etappenhöhen aus der Konfiguration, damit die Prüfung nicht zirkulär auf der Mail selbst beruht.

## Changelog

- 1.0 2026-12-03: Teil-Spec S7b2b (Trip-Mail, Validator) aus Analyse `docs/context/feat-2799-s7b2b-tripmail.md` abgeleitet
