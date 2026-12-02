---
entity_id: feat_2799_s7b2a_vorbau
type: feature
created: 2026-12-02
updated: 2026-12-02
status: draft
version: "1.0"
issue: 2799
epic: 2791
workflow: feat-2799-s7b2-aktivierung
adr: [ADR-0106, ADR-0095, ADR-0104]
tags: [ampel, vorbau, bezugshoehe, nullgradgrenze, schneefallgrenze, i18n, kanal-paritaet, epic-2791]
---

# Einstellungen neu S7, Teil-PR S7b2a: Vorbau Aktivierung Nullgrad-/Schneefallgrenze (#2799)

## Approval

- [ ] Approved

> Dieser Teil ist technisch, ohne sichtbare Änderung, und von der freigegebenen Gesamt-Spec `feat_2799_s7_ampel_weitere.md` gedeckt (Lieferplan-Zeile S7b2, AC-22 byte-gleich). Es ist keine neue PO-Freigabe nötig (PO-Auftrag 2026-12-01, wie bei S7a1 und S7b1a bis c). Das PO-Briefing erzeugt der Workflow trotzdem.

## Purpose

Erster Teil von Lieferplan-Zeile S7b2 (Aktivierung der Nullgrad- und Schneefallgrenze relativ zur Höhe in allen vier Kanälen). Die Zeile ist für ein Limit von höchstens 5 Produktivdateien je Teil in sechs Teile S7b2a bis S7b2f geteilt (Tabelle im Nachtrag „Teil S7b2" der Gesamt-Spec).

S7b2a legt die Grundlagen, ohne dass sich eine Ausgabe ändert:

1. **Wächter (Variante C):** Eine Ampel trägt den Marker `bezug_m`, sobald sie bezugsbereinigt wurde. `schwellen_aus_ampel` liefert für `freezing_level` und `snowfall_limit` nur dann Grenzen, wenn der Marker vorhanden ist. Rund 25 Aufrufe von `resolve_ampel` in 17 Dateien (Renderer-Rückfälle, Scheduler, Befehle, CLI, Alarm) lesen sonst relative Offsets als absolute Grenzen und färben nach der Aktivierung falsch (z. B. Skitour 2300 m rot). Mit dem Wächter bleiben sie neutral.
2. **Formatierer:** Ein gemeinsamer Formatierer erzeugt den Anzeigewert nach E2 („+250 m über höchster Stelle (2650 m)") und den Hinweis „keine Höhe bekannt, nicht bewertet", jeweils DE und EN aus dem i18n-Katalog.

Niemand ruft den Formatierer heute auf; die Verbraucher folgen in S7b2b bis e. `AMPEL_LESER` bleibt unverändert.

Grundlage: `docs/context/feat-2799-s7b2-aktivierung.md`, Gesamt-Spec (E2, AC-22), `feat_2799_s7b1a_bezug.md`, ADR-0106 P6, ADR-0095, ADR-0104.

## Source

- **File:** `src/app/ampel.py`
- **Identifier:** `ampel_mit_bezug`, `schwellen_aus_ampel`; neu der SMS-Helfer `bezug_rel_sms(wert_m, bezug_m)` für die vorzeichenbehaftete Ganzzahl
- **Weitere Datei:** `src/output/renderers/email/helpers.py` (neu `fmt_bezug_wert`, `fmt_bezug_hinweis`; liegt dort, weil Mail, Telegram und Orte die Hilfsfunktionen aus `helpers.py` bereits teilen)
- **Katalog:** `src/i18n/messages/de/geteilt.json`, `src/i18n/messages/en/geteilt.json`

> **Schicht-Hinweis:** Alles Python-Core. Kein Frontend, keine Go-API.
>
> **Trip/Ortsvergleich-Teilung (#1170):** Ein Formatierer für beide Kontexte (`kontext="etappe"` bzw. `"ort"`), kein Pendant.
>
> **Mandantentrennung:** Kein Endpunkt, keine Nutzerdaten, reine Funktionen.
>
> **Kanäle:** Keine sichtbare Änderung in E-Mail, Telegram, SMS und Premium-SMS (ADR-0095).
>
> **i18n:** Texte nur über den Katalog (ADR-0104), Schlüssel `geteilt.bezug.*`; Protokoll-Token (`FZ`, `SL`) nie übersetzt.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `feat_2799_s7_ampel_weitere.md` | Gesamt-Spec | Lieferplan, E2-Anzeigeformat, AC-22, Nachtrag S7b2 |
| `feat_2799_s7b1a_bezug.md`, `feat_2799_s7b1c_orte.md` | Teil-Spec | `ampel_mit_bezug`, `bezug_fuer` (live) |
| `src/app/ampel.py` (`AMPEL_RELATIV`, `AMPEL_LESER`, `schwellen_aus_ampel`, `resolve_ampel`) | Modul | Wächter und Marker |
| `src/i18n/__init__.py` (`t(key, lang, **params)`) | Modul | Katalogzugriff |
| `src/i18n/messages/{de,en}/geteilt.json` | Katalog | neue Schlüssel für Anzeigewert und Hinweis |
| `src/output/renderers/email/html.py` (Rückfall ~l.815, `resolve_ampel`) | Modul | Verhaltensnachweis: bleibt neutral |
| `tests/golden/*`, `tests/tdd/test_2799_s7b1a_bezug.py`, `test_2799_s7b1b_bezug.py`, `test_2799_s7b1c_orte.py`, `test_profil_ampel_kette.py` | Tests | Byte-Gleichheit und Bestand |

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/app/ampel.py` | MODIFY | `ampel_mit_bezug` schreibt `bezug_m`; `schwellen_aus_ampel` Wächter für `AMPEL_RELATIV`; SMS-Helfer für vorzeichenbehaftete Ganzzahl |
| `src/output/renderers/email/helpers.py` | MODIFY | `fmt_bezug_wert`, `fmt_bezug_hinweis` |
| `src/i18n/messages/de/geteilt.json` | MODIFY | fünf Schlüssel `geteilt.bezug.*` |
| `src/i18n/messages/en/geteilt.json` | MODIFY | dieselben fünf Schlüssel |
| `tests/tdd/test_2799_s7b2a_vorbau.py` | CREATE | RED-Tests, Verhaltensnachweis |

### Estimated Changes

- Files: 4 Produktivdateien (Limit 5 eingehalten), 1 neue Testdatei
- LoC: Produktivcode ca. +70, Tests ca. 200

**In Scope:** Marker, Wächter, Formatierer (Mail/Telegram-Text), Hinweis, SMS-Helfer, Katalogschlüssel.

**Out of Scope:**
- Aktivierung (`AMPEL_LESER`), jede Verbraucher-Änderung in Renderern (S7b2b bis f).
- Alarm-, Befehls-, CLI- und Vorschau-Pfade (S7c1); sie bleiben durch den Wächter neutral.
- Form des Hinweises in der SMS (S7b2c).

## Implementation Details

1. **Marker:** `ampel_mit_bezug(ampel, bezug_m)` schreibt bei `bezug_m is not None` den Schlüssel `bezug_m` (Zahl, auch 0) oben in die Kopie. Bei `None` entsteht kein Schlüssel; wie bisher werden beide relativen Metriken entfernt. Die Eingabe wird nicht verändert (Kopie).
2. **Wächter:** `schwellen_aus_ampel` liefert für Metriken aus `AMPEL_RELATIV` `{}`, solange `"bezug_m"` in der Ampel fehlt. Die Prüfung steht vor dem Lesen der Schwellen und gilt unabhängig von `AMPEL_LESER`. Eine nicht bezugsbereinigte Ampel färbt diese Metriken also auch nach der Aktivierung nicht.
3. **Formatierer** `fmt_bezug_wert(wert_m, bezug_m, kontext, lang)`: relativ = `round(wert_m - bezug_m)` (ganze Meter), Vorzeichen `+` bei 0 und positiv, U+2212 bei negativ; absolut = `round(wert_m)`. Katalogschlüssel `geteilt.bezug.ueber_hoechste`, `unter_hoechste` (Kontext `etappe`), `ueber_ortshoehe`, `unter_ortshoehe` (Kontext `ort`), Parameter `rel` (mit Vorzeichen) und `abs`. Beispiele DE: „+250 m über höchster Stelle (2650 m)", „−120 m unter Ortshöhe (2280 m)", „+0 m über höchster Stelle (…)"; EN: „+250 m above highest point (2650 m)", „−120 m below location elevation (…)".
4. **Hinweis** `fmt_bezug_hinweis(lang)`: Schlüssel `geteilt.bezug.keine_hoehe`, DE „keine Höhe bekannt, nicht bewertet", EN „no elevation known, not rated".
5. **SMS-Helfer** `bezug_rel_sms(wert_m, bezug_m)` in `ampel.py` (ganze Meter, `round(wert_m - bezug_m)`): vorzeichenbehaftete Ganzzahl relativ zum Bezug mit ASCII `-` und `+0` (Beispiel `+250`, `-120`, `+0`). Das Token-Kürzel setzt der Aufrufer (S7b2c).
6. **Byte-Gleichheit:** Beide Metriken stehen außerhalb `AMPEL_LESER`; `schwellen_aus_ampel` lieferte dort schon `{}`. Der Marker erscheint in keiner Ausgabe, der Formatierer wird nicht aufgerufen.
7. **Reihenfolge:** RED-Tests, `ampel.py`, Katalog, `helpers.py`, alle Goldens unverändert prüfen, Adversary.

## Expected Behavior

- **Input:** bezugsbereinigte oder rohe Ampel, Werte und Bezug in Metern.
- **Output:** keine Änderung einer Ausgabe; neue Funktionen liefern die E2-Texte.
- **Side effects:** keine, keine Datenmigration, keine neuen Alarme.

## Acceptance Criteria

Die Nummern AC-1 bis AC-11 gelten nur in dieser Teil-Spec. Bezug zur Gesamt-Spec: alle Teil-ACs sichern Gesamt-AC-22 (byte-gleich bis zur Aktivierung) und sind Vorbau für Gesamt-AC-1, AC-9, AC-10 und AC-11; diese werden erst in S7b2b bis S7b2f erfüllt.

- **AC-1:** Given eine aufgelöste Ampel und eine Bezugshöhe von 2400 m oder von 0 m / When `ampel_mit_bezug` aufgerufen wird / Then trägt die Kopie oben den Schlüssel `bezug_m` mit genau diesem Wert (auch 0), und die Eingabe-Ampel bleibt unverändert
  - Test: echte Ampel aus `resolve_ampel` (Alpen-Trekking); `bezug_m` der Kopie gleich 2400 bzw. 0; Eingabe vorher/nachher gleich, ohne Marker.

- **AC-2:** Given dieselbe Ampel ohne Bezugshöhe (`None`) / When `ampel_mit_bezug` aufgerufen wird / Then fehlt der Schlüssel `bezug_m` und beide relativen Metriken sind entfernt
  - Test: Kopie ohne `bezug_m`; `freezing_level` und `snowfall_limit` nicht in `metrics`.

- **AC-3:** Given eine Ampel direkt aus `resolve_ampel` (ohne Bezug) und `AMPEL_LESER` zur Laufzeit um Nullgrad- und Schneefallgrenze erweitert / When `schwellen_aus_ampel` für beide Metriken gefragt wird / Then ist das Ergebnis jeweils `{}`
  - Test: `AMPEL_LESER` per monkeypatch erweitert; beide Metriken liefern `{}`; eine andere Metrik (Temperatur) liefert weiter ihre Grenzen.

- **AC-4:** Given dieselbe Ampel nach `ampel_mit_bezug(…, 2400)` und erweitertem `AMPEL_LESER` / When `schwellen_aus_ampel` für `freezing_level` gefragt wird / Then liefert sie die absoluten Grenzen: Alpen-Trekking unten −300/0/300 wird 2100/2400/2700
  - Test: Rückgabe `yellow_lt`/`orange_lt`/`red_lt` gleich 2700/2400/2100 bei Bezug 2400.

- **AC-5:** Given der Anzeigewert 2650 m bei Bezug 2400 m im Kontext Etappe und im Kontext Ort / When der Formatierer DE aufgerufen wird / Then lauten die Texte „+250 m über höchster Stelle (2650 m)" und „+250 m über Ortshöhe (2650 m)"; bei 2280 m „−120 m unter höchster Stelle (2280 m)" und „−120 m unter Ortshöhe (2280 m)" mit dem Minuszeichen U+2212
  - Test: exakter Stringvergleich der vier Texte; Zeichencode des Minus ist U+2212.

- **AC-6:** Given dieselben Werte / When der Formatierer EN aufgerufen wird / Then lauten die Texte „+250 m above highest point (2650 m)", „+250 m above location elevation (2650 m)", „−120 m below highest point (2280 m)" und „−120 m below location elevation (2280 m)"
  - Test: exakter Stringvergleich der vier EN-Texte.

- **AC-7:** Given der Anzeigewert gleich der Bezugshöhe und ein Wert mit Nachkommastellen / When der Formatierer aufgerufen wird / Then steht „+0 m über …" bei Gleichstand und die Meter sind auf ganze Zahlen gerundet
  - Test: Wert 2400 bei Bezug 2400 liefert „+0 m über höchster Stelle (2400 m)"; Wert 2649,6 bei Bezug 2400 liefert „+250 m …(2650 m)".

- **AC-8:** Given Deutsch und Englisch / When der Hinweis ohne Höhe angefordert wird / Then lautet er „keine Höhe bekannt, nicht bewertet" bzw. „no elevation known, not rated"
  - Test: exakter Stringvergleich beider Sprachen über `fmt_bezug_hinweis`; die vier Wert-Varianten werden über `fmt_bezug_wert` in DE und EN geprüft (AC-4 bis AC-7), nicht über den Dateiinhalt des Katalogs.

- **AC-9:** Given der SMS-Helfer für die relative Ganzzahl / When er für +250, −120 und 0 aufgerufen wird / Then liefert er `+250`, `-120` (ASCII-Minus) und `+0`
  - Test: drei Aufrufe, exakte Strings; kein U+2212 im Ergebnis.

- **AC-10:** Given ein Trip-Briefing, dessen Mail über den Renderer-Rückfall mit unbereinigter Ampel (`resolve_ampel`, `html.py` ~l.815) entsteht, mit Nullgradgrenze 2300 m und zur Laufzeit erweitertem `AMPEL_LESER` / When die Mail erzeugt wird / Then bleibt die Nullgradgrenze ungefärbt
  - Test: Rendern über den echten Rückfallpfad; Zelle und Pille ohne Stufenfarbe; zum Vergleich ohne Patch gleiche Ausgabe.

- **AC-11:** Given alle bestehenden Golden-Dateien aller Kanäle ohne Aktivierung der neuen Metriken / When sie nach dem Teil laufen / Then sind alle Ausgaben byte-gleich zum Stand vor dem Teil (Gesamt-Spec AC-22), und kein Golden wird neu geschrieben
  - Test: bestehende Golden-Tests, `test_2799_s7b1a_bezug.py`, `test_2799_s7b1b_bezug.py`, `test_2799_s7b1c_orte.py` und `test_profil_ampel_kette.py` grün; Golden-Dateien im Diff unverändert.

## Test Plan

### Automated Tests (TDD RED)

Kein Mock-Theater: echte Ampeln, echter Katalog, echter Renderer; `uv run pytest` nur mit benannten Dateien.

- [ ] Neue Datei `tests/tdd/test_2799_s7b2a_vorbau.py`: AC-1 bis AC-10. RED zuerst: heute fehlt der Marker, der Wächter und der Formatierer.
- [ ] Byte-Gleichheit (AC-11): alle bestehenden Goldens und die oben genannten Bestandstests laufen unverändert grün.
- [ ] **Mutations-Gegenproben für den Adversary** (String-Ersetzung mit externer Sicherungskopie, nie `git checkout/stash/reset`): (1) Wächter in `schwellen_aus_ampel` entfernen, danach AC-3 und AC-10 rot; (2) Marker bei `bezug_m is None` trotzdem setzen, danach AC-2 rot; (3) Marker bei 0 weglassen (Prüfung auf Wahrheitswert statt `is not None`), danach AC-1 rot; (4) in `fmt_bezug_wert` über/unter vertauschen, danach AC-5 und AC-6 rot; (5) ASCII-Minus statt U+2212 im Formatierer, danach AC-5 rot; (6) einen EN-Schlüssel aus `en/geteilt.json` entfernen, danach AC-6 und AC-8 rot; (7) Eingabe-Ampel in `ampel_mit_bezug` mutieren (Kopie weglassen), danach AC-1 rot; (8) `+0` bei Gleichstand als `0` ausgeben, danach AC-7 und AC-9 rot.

### Live-E2E (nur `/e2e-verify` gegen Staging)

- [ ] Staging-Mails (Trip und Orte, DE und EN) unverändert gegenüber dem Stand vor dem Teil; Validatoren grün; Telegram und SMS unverändert.

## Definition of Done

- [ ] AC-1 bis AC-11 grün, Kern-Schicht 100 % grün, alle 6 CI-Checks grün.
- [ ] Adversary VERIFIED inklusive der acht Mutations-Gegenproben.
- [ ] Staging-Lauf und `/e2e-verify` grün, Prod-Deploy mit Selftest Exit 0; Issue #2799 bleibt offen (S7b2b bis f folgen).

## Known Limitations

- Verbraucher des Formatierers und des Markers folgen in S7b2b (Trip-Mail), S7b2c (Trip Telegram, SMS), S7b2d1/d2 (Orte), S7b2e (Ausblick); die Aktivierung kommt in S7b2f.
- Unbereinigte Alarm-, Befehls- und CLI-Pfade bleiben durch den Wächter neutral, bis S7c1 sie auf echten Bezug umstellt.
- Die Form des Hinweises „keine Höhe" in der SMS wird in S7b2c entschieden; hier gibt es nur den Mail- und Telegram-Text.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue (ADR-0106 P6, ADR-0095 und ADR-0104 werden umgesetzt, nicht geändert).
- **Rationale:** Variante C (Marker plus Wächter, 1 Datei, ausfallsicher: Standard ist neutral) statt A (jede Aufrufstelle umhüllen, 17 Dateien, vergessene Stelle färbt still falsch) und statt B (`resolve_ampel` ändern, größere Wirkfläche). Zusatznutzen: Renderer lesen `ampel["bezug_m"]` für den Anzeigewert, Telegram und SMS brauchen keinen neuen Parameter.

## Changelog

- 1.1 2026-12-02: Name des SMS-Helfers festgelegt; Test-Helfer `_absolute_ampel` in `test_2799_s7b1a_bezug.py` trägt den Marker `bezug_m` (sonst greift der Wächter)
- 1.0 2026-12-02: Teil-Spec S7b2a (Wächter, Marker, Formatierer, i18n) aus Analyse `docs/context/feat-2799-s7b2-aktivierung.md` abgeleitet
