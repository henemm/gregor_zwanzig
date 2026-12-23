---
entity_id: feat_2799_s7b2d2_orte_html
type: feature
superseded_by: [feat-3925-orte-absolut (relative Anzeige)]
created: 2026-12-03
updated: 2026-12-03
status: draft
version: "1.0"
issue: 2799
epic: 2791
workflow: feat-2799-s7b2d2-orte-html
parent_spec: feat_2799_s7_ampel_weitere
adr: [ADR-0106, ADR-0095, ADR-0104, ADR-0042]
tags: [ampel, orte, html, validator, nullgradgrenze, schneefallgrenze, bezugshoehe, i18n, kanal-paritaet, epic-2791]
---

# Einstellungen neu S7, Teil-PR S7b2d2: Orts-Vergleich-Mail (HTML) und Validator, Nullgrad-/Schneefallgrenze relativ zur Ortshöhe (#2799)

> **Anzeige abgelöst 21.12.2026 (#3925)** durch `docs/specs/fast/feat-3925-orte-absolut.md` (PO-Entscheid: Nullgrad-/Schneefallgrenze immer absolut in m über Meer; Ort ohne Höhe ohne Hinweis). Die relativen Texte unten gelten nicht mehr, die Tönung bleibt relativ zur Ortshöhe. Der Validator prüft die relative Altform bis #3926. **Nachtrag 2026-12-22:** Mit #3926 ist die Altform auch im Validator entfallen; er prüft nur noch die absolute Form.

## Approval

- [ ] Approved

> Dieser Teil ist technisch, bis zur Aktivierung (S7b2f) byte-gleich, und von der freigegebenen Gesamt-Spec `feat_2799_s7_ampel_weitere.md` gedeckt (E2, Teiltabelle Zeile S7b2d2, Gesamt-AC-9, AC-10, AC-23). Keine neue PO-Freigabe nötig (PO-Auftrag 2026-12-01, wie bei S7b2a bis S7b2d1). Das PO-Briefing erzeugt der Workflow trotzdem.

## Purpose

Fünfter Teil von Lieferplan-Zeile S7b2. Die HTML-Übersicht der Orts-Vergleich-Mail zeigt aktiv Nullgrad- und Schneefallgrenze je Ort relativ zur Ortshöhe („+250 m über Ortshöhe (2050 m)“, EN „+250 m above location elevation (2050 m)“) und färbt die Zelle nach der Stufe desselben Treffers. Ein Ort ohne Höhe zeigt den Hinweis „keine Höhe bekannt, nicht bewertet“ ohne Tönung. Der Abnahme-Validator `email_spec_validator.py` lernt die relative Form und prüft Bezug und Farbe gegen die Ortshöhe aus der Konfiguration.

Bis S7b2f stehen beide Metriken nicht in `AMPEL_LESER`; die HTML-Mail bleibt byte-gleich, die Goldens bleiben unverändert. Wirkungstests aktivieren zur Laufzeit per `monkeypatch.setattr(app.ampel, "AMPEL_LESER", …)`.

Grundlage: `docs/context/feat-2799-s7b2d2-orte-html.md` (Analysis ist verbindlich), Gesamt-Spec, `feat_2799_s7b2d1_orte.md` (Helfer `_bezug_zelle`, Folge-Hinweis in Known Limitations), `feat_2799_s7b2b_tripmail.md` (Validator-Muster Trip).

## Source

- **File:** `src/output/renderers/email/compare_html.py`
- **Identifier:** `build_cv2_metrics` (Zeilenschlüssel `bezug_loc`), `_render_overview_row`, verlegte Helfer `_bezug_aktiv` und `_bezug_zelle`
- **Weitere Dateien:** `src/output/renderers/comparison.py` (importiert die Helfer), `.claude/hooks/email_spec_validator.py`, `.claude/hooks/_soll_aus_konfiguration.py`

> **Schicht-Hinweis:** Python-Core (`src/output/renderers/`) plus Prüfwerkzeuge unter `.claude/hooks/`. Kein Frontend, keine Go-API, kein Katalog (Texte `geteilt.bezug.{ueber,unter}_ortshoehe` und `keine_hoehe` liegen seit S7b2a in DE und EN vor).
>
> **Trip/Ortsvergleich-Teilung (#1170):** Es entsteht kein Pendant zu einer Trip-Komponente. Die Zelle nutzt denselben Helfer `_bezug_zelle` wie Klartext, Telegram und Kompakt der Orte (S7b2d1), also kein zweiter Berechnungsweg je Kanal. Der Validator folgt dem Trip-Vorbild (`briefing_mail_validator.py`: `_bezug_aus_pille`, `pruefe_bezug_pille`, `_soll_bezug`), ohne dessen Code zu kopieren, soweit ein Import möglich ist.
>
> **Mandantentrennung:** Kein Endpunkt, keine Nutzerdaten bewegt. Der Bezug kommt aus der `elevation_m` des jeweiligen Ortes über `bezug_fuer(loc.location)`. Der Validator liest Ortshöhen aus derselben Quelle wie die Ortsnamen (Orts-JSONs bzw. `/api/locations` des geprüften Nutzers), nie aus der Mail.
>
> **Kanäle:** Diese Teil-Spec betrifft die E-Mail (HTML) der Orte. Klartext, Telegram, Kompakt, SMS und Premium-SMS sind seit S7b2d1 live; gleiche Stufe, gleiche Information, kanalgerechte Form (ADR-0095).
>
> **i18n:** Texte nur über den Katalog (ADR-0104); U+2212 bleibt im HTML erhalten, Token und Kürzel nie übersetzt (ADR-0042).

## Estimated Scope

- **LoC:** Produktiv ca. +60, Validator ca. +60, Tests ca. 300
- **Files:** 4 Produktivdateien (zwei davon Prüfwerkzeuge), 1 neue Testdatei
- **Effort:** medium

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `feat_2799_s7_ampel_weitere.md` | Gesamt-Spec | E2, Teiltabelle Zeile S7b2d2, Gesamt-AC-9, AC-10, AC-23 |
| `feat_2799_s7b2d1_orte.md` | Teil-Spec | Helfer `_bezug_zelle`, Text und Stufe aus demselben Treffer (live) |
| `feat_2799_s7b2b_tripmail.md` | Teil-Spec | Validator-Muster Trip, Bezug rückrechnen (live) |
| `feat_2799_s7b2a_vorbau.md` | Teil-Spec | `fmt_bezug_wert`, `fmt_bezug_hinweis`, Katalog (live) |
| `src/app/ampel.py` (`AMPEL_LESER`, `faerbt_an`, `ampel_mit_bezug`, `bezug_fuer`, `schlimmster_index`) | Modul | Aktivierungsschalter, Orts-Ampel mit Bezug, Stufe |
| `src/output/renderers/comparison.py` | Modul | importiert `compare_html`; bekommt die Helfer künftig von dort (Zirkelimport vermeiden) |
| `.claude/hooks/briefing_mail_validator.py` | Prüfwerkzeug | Vorbild für Bezugs- und Farbprüfung |
| `tests/golden/vergleichs_mail/*`, `tests/tdd/test_2799_s7b2d1_orte.py` | Tests | Byte-Gleichheit inaktiv, Muster aktiv per monkeypatch, Helfer-Verhalten bleibt grün |

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/output/renderers/email/compare_html.py` | MODIFY | `_bezug_aktiv` und `_bezug_zelle` hierher verlegt; `build_cv2_metrics` setzt für aktive relative Zeilen `bezug_loc`; `_render_overview_row` nimmt Text (escaped) und Tönung aus demselben Treffer |
| `src/output/renderers/comparison.py` | MODIFY | importiert die Helfer aus `compare_html`, Definition entfällt, Aufrufer unverändert |
| `.claude/hooks/_soll_aus_konfiguration.py` | MODIFY | Ortshöhen je Name aus derselben Quelle wie die Ortsnamen; Grenzen der relativen Metriken je Ort = Offset + Höhe |
| `.claude/hooks/email_spec_validator.py` | MODIFY | Format-Prüfung akzeptiert relative Form und Hinweis; Bezugsprüfung; Farbprüfung je Spalte; ohne Höhe keine Tönung |
| `tests/tdd/test_2799_s7b2d2_orte_html.py` | CREATE | Wirkungstests (RED zuerst) |

Vier Produktivdateien, innerhalb des Limits von 5.

### Estimated Changes

- Files: 4 Produktivdateien, 1 neue Testdatei
- LoC: Produktiv ca. +60 (Renderer), Validator ca. +60, Tests ca. 300

**In Scope:** Verlegen der Helfer, HTML-Zweig `bezug_loc`, Hinweis ohne Höhe, Validator-Format, -Bezug und -Farbe für die beiden Zeilen, Tests DE und EN.

**Out of Scope:**
- Aktivierung `AMPEL_LESER`, Goldens und Referenzdokumente `renderer_email_spec.md` und `mail_validators.md` (S7b2f). Der Validator bekommt hier keine neuen Kommandozeilen-Optionen (er nutzt die vorhandene `--orte`), daher gehört der Doku-Nachtrag nach Projektregel in S7b2f, nicht hierher. Bekäme er im Verlauf eine neue Option, zieht der Nachtrag in `mail_validators.md` in diesen Teil.
- Ausblick (S7b2e), Alarm-, Befehls- und CLI-Pfade (S7c1).

## Implementation Details

1. **Verlegen ohne Verhaltensänderung:** `_bezug_aktiv` und `_bezug_zelle` ziehen von `comparison.py` nach `compare_html.py` (unterste Schicht). `comparison.py` importiert sie von dort, denn der Rückweg wäre ein Zirkelimport. Die S7b2d1-Tests bleiben unverändert grün.
2. **Aktiv** heißt: Ampel vorhanden UND `faerbt_an("orte_uebersicht", metric)` für `freezing_level` oder `snowfall_limit`.
3. **Zeilenschlüssel `bezug_loc`** (Muster `sev_loc`, #3228): `build_cv2_metrics` setzt ihn für aktive relative Zeilen statt `sev`. Je Ort bildet er `ampel_mit_bezug(ampel, bezug_fuer(loc.location))` und ruft `_bezug_zelle`. Text und Stufe stammen aus demselben Treffer.
4. **`_render_overview_row`:** Bei `bezug_loc` wird der Text HTML-escaped (U+2212 bleibt) ausgegeben, die Tönung über `_to_compare` und `tone_css` aus der Stufe desselben Treffers abgeleitet. Ohne Wert `NO_VALUE`. Ort ohne Höhe: Hinweis „keine Höhe bekannt, nicht bewertet“ (EN „no elevation known, not rated“), keine Tönung. Zwei Orte beeinflussen sich nicht, weil jeder Ort seine eigene Ampel mit Bezug erhält.
5. **Inaktiv:** `build_cv2_metrics` bleibt unverändert, HTML byte-gleich, Goldens unverändert.
6. **Validator Format:** Die Format-Tabelle (`^\d+ m$` für beide Zeilen) akzeptiert zusätzlich die relative Form nach den Katalogtexten `geteilt.bezug.{ueber,unter}_ortshoehe` (Vorzeichen `+`, ASCII `-` und U+2212) sowie den Hinweis `keine_hoehe`. Die absolute Altform bleibt gültig, damit bestehende Staging-Mails nicht rot werden.
7. **Validator Bezug:** Ortshöhen kommen aus derselben Quelle wie die Ortsnamen (Orts-JSONs bzw. `/api/locations`, Feld `elevation_m`). Bezug = absoluter Wert minus relativer Wert muss der Höhe des Ortes dieser Spalte entsprechen (±1 m). Die Höhe stammt aus der Konfiguration, nicht aus der Mail (nicht zirkulär).
8. **Validator Farbe:** je Spalte Grenzen = Offset + Ortshöhe. Bei einem Ort ohne Höhe ist jede Tönung ein Befund. Ohne bekannte Höhen (keine `--orte`) entfällt die Bezugs- und Farbprüfung der relativen Zeilen, wird aber klar als „nicht prüfbar“ gemeldet wie im Bestand, ohne Fehlalarm.
9. **Reihenfolge:** Verlegen, `bezug_loc` und Zeile, Hinweis ohne Höhe, Validator-Format, Bezug, Farbe, Golden-Lauf inaktiv, Adversary.

## Expected Behavior

- **Input:** Orts-Vergleich mit Orts-Ampel je Ort (`bezug_m` aus Ortshöhe), Stundenwerte für Nullgrad- und Schneefallgrenze, zur Laufzeit gepatchtes `AMPEL_LESER`.
- **Output:** HTML-Übersicht mit relativem Text und absolutem Wert in Klammern, Zelltönung nach der Stufe desselben Stundenwerts; Ort ohne Höhe mit Hinweis und ohne Tönung. Der Validator gibt für eine solche Mail Exit 0, für verfälschte Mails Befunde. Ohne Patch: HTML byte-gleich.
- **Side effects:** keine, keine Datenmigration, keine neuen Alarme.

## Acceptance Criteria

Die Nummern AC-1 bis AC-9 gelten nur in dieser Teil-Spec. Bezug zur Gesamt-Spec: AC-1, AC-2, AC-4 und AC-5 betreffen Gesamt-AC-10 (Orte-Teil), AC-3 und AC-6 Gesamt-AC-9, AC-7 und AC-8 sichern den Validator-Teil von Gesamt-AC-9 und AC-10, AC-9 sichert Byte-Gleichheit (Gesamt-AC-22) und Kanal-Parität (Gesamt-AC-23).

- **AC-1:** Given ein Ort mit 1800 m Höhe, Nullgradgrenze mit mehreren Stundenwerten, und `AMPEL_LESER` zur Laufzeit um die beiden Metriken erweitert / When die HTML-Übersicht der Orts-Vergleich-Mail in DE und EN erzeugt wird / Then zeigt die Zelle den schärfsten Stundenwert als „+250 m über Ortshöhe (2050 m)“ bzw. „+250 m above location elevation (2050 m)“, negative Werte mit U+2212, und die Zelle ist nach der Stufe genau dieses Stundenwerts getönt
  - Test: echter `render_compare_html` beider Sprachen mit Stundenwerten, bei denen Tagesmittel und schärfster Wert verschiedene Stufen ergeben; Zelltext exakt, Tönung passt zum schärfsten Wert, Minuszeichen ist U+2212.

- **AC-2:** Given ein Ort mit Schneefallgrenze 2280 m bei Ortshöhe 2400 m, aktiv / When die HTML-Übersicht erzeugt wird / Then steht dort „−120 m unter Ortshöhe (2280 m)“ bzw. „−120 m below location elevation (2280 m)“ mit der Tönung der zugehörigen Stufe
  - Test: echter Render DE und EN für die Zeile Schneefallgrenze; Text exakt, Tönung gleich der Stufe aus `_bezug_zelle` für diesen Ort.

- **AC-3:** Given ein Ort ohne Höhe (`elevation_m` fehlt), aktiv / When die HTML-Übersicht erzeugt wird / Then steht in der Zelle „keine Höhe bekannt, nicht bewertet“ (EN „no elevation known, not rated“) und die Zelle trägt keine Stufentönung
  - Test: echter Render DE und EN mit Ort ohne Höhe; Hinweistext exakt, kein Tönungsattribut an dieser Zelle.

- **AC-4:** Given ein Orts-Vergleich mit zwei Orten, einer mit Höhe, einer ohne / When die HTML-Übersicht erzeugt wird / Then zeigt jeder Ort seine eigene Aussage (relativ bzw. Hinweis), und der Ort ohne Höhe verfälscht oder färbt die Zelle des Ortes mit Höhe nicht
  - Test: ein Render mit beiden Orten; Zelltexte und Tönung je Spalte exakt; Gegenprobe mit vertauschter Reihenfolge ergibt dieselben Aussagen je Ort.

- **AC-5:** Given aktiv, Text enthält Sonderzeichen oder die Stufe unterscheidet sich zwischen Tagesmittel und schärfstem Stundenwert / When die HTML-Übersicht erzeugt wird / Then ist der Text HTML-escaped, U+2212 bleibt erhalten, und Text und Tönung stammen aus demselben Stundenwert (Text nie aus einem anderen Treffer als die Stufe)
  - Test: echter Render; kein ungeescapter Sonderzeichenrest; Mutation „Text aus anderem Stundenwert“ wird vom Test oder Validator gefangen.

- **AC-6:** Given der Validator bekommt eine gerenderte aktive Orts-Vergleich-Mail und die Konfiguration mit den Ortshöhen / When er die Zeilen Nullgrad- und Schneefallgrenze prüft / Then akzeptiert er die relative Form und den Hinweis, prüft Bezug = absolut − relativ gegen die Ortshöhe der Spalte (±1 m) und die Farbe gegen Grenzen = Offset + Ortshöhe, und meldet bei richtiger Mail Exit 0
  - Test: echter Validator gegen die echt gerenderte Mail, DE und EN; Exit 0; die absolute Altform einer inaktiven Mail bleibt ebenfalls gültig.

- **AC-7:** Given verfälschte Mails (falscher Bezug, Tönung bei Ort ohne Höhe, Text aus anderem Stundenwert als die Stufe) / When der Validator sie prüft / Then meldet er je Verfälschung einen Befund und endet mit Exit ungleich 0
  - Test: drei Mutationen der gerenderten Mail per String-Ersetzung im Testspeicher; jede ergibt einen Befund mit passender Meldung.

- **AC-8:** Given der Validator läuft ohne bekannte Ortshöhen (keine `--orte`) gegen eine aktive Mail / When er die relativen Zeilen prüft / Then entfallen Bezugs- und Farbprüfung dieser Zeilen, es wird als „nicht prüfbar“ gemeldet wie im Bestand, und es entsteht kein Fehlalarm
  - Test: Validatorlauf ohne Orte gegen die echte Mail; kein Befund, Meldung „nicht prüfbar“ vorhanden.

- **AC-9:** Given `AMPEL_LESER` ohne Nullgradgrenze und Schneefallgrenze (Stand bis S7b2f) / When die HTML-Orts-Vergleich-Mail erzeugt und vom Validator geprüft wird / Then ist das HTML byte-gleich zum Stand vor dem Teil, kein Golden wird neu geschrieben, der Validator gibt Exit 0, und Klartext, Telegram, Kompakt, SMS und Premium-SMS zeigen für denselben Ort dieselbe Stufe wie die HTML-Zelle (Parität, Gesamt-AC-23)
  - Test: Render ohne Patch gegen die Goldens `tests/golden/vergleichs_mail/*` unverändert grün; Paritätstest aktiv: Stufe der HTML-Zelle gleich der Stufe aus `_bezug_zelle` für Klartext und SMS.

## Test Plan

### Automated Tests (TDD RED)

Kein Mock-Theater: echter `render_compare_html`, echter Katalog, echter Validator gegen die gerenderte Mail. Aktivierung per `monkeypatch.setattr(app.ampel, "AMPEL_LESER", app.ampel.AMPEL_LESER | frozenset(RELATIV))` wie in `tests/tdd/test_2799_s7b2d1_orte.py`. `uv run pytest` nur mit benannten Dateien.

Neue Datei `tests/tdd/test_2799_s7b2d2_orte_html.py`. RED zuerst: heute zeigt die HTML-Übersicht absolute Werte ohne Ortsbezug und färbt die Zeilen nie, der Validator kennt nur `^\d+ m$`.

- [ ] `test_html_nullgrad_relativ_de_en_schaerfster_wert_und_toenung` (AC-1)
- [ ] `test_html_schneefallgrenze_relativ_unter_ortshoehe_u2212` (AC-2)
- [ ] `test_html_ort_ohne_hoehe_hinweis_ohne_toenung_de_en` (AC-3)
- [ ] `test_html_zwei_orte_beeinflussen_sich_nicht` (AC-4)
- [ ] `test_html_text_escaped_und_text_stufe_gleicher_treffer` (AC-5)
- [ ] `test_validator_akzeptiert_relative_form_exit_0_de_en` (AC-6)
- [ ] `test_validator_faengt_falschen_bezug_toenung_ohne_hoehe_falschen_stundenwert` (AC-7)
- [ ] `test_validator_ohne_orte_nicht_pruefbar_kein_fehlalarm` (AC-8)
- [ ] `test_inaktiv_html_byte_gleich_und_validator_exit_0` (AC-9)
- [ ] `test_kanal_paritaet_html_stufe_gleich_klartext` (AC-9)
- [ ] Byte-Gleichheit (AC-9): `tests/golden/vergleichs_mail/*` unverändert grün; `test_2799_s7b2d1_orte.py` unverändert grün.
- [ ] **Mutations-Gegenproben für den Adversary** (String-Ersetzung mit externer Sicherungskopie, nie `git checkout/stash/reset`): (1) `faerbt_an`-Bedingung in `_bezug_aktiv` entfernen, AC-9 rot; (2) Bezug aus Aggregat statt Ort (`bezug_fuer` falschem Ort zuordnen), AC-4 rot; (3) Tönung auch ohne Höhe, AC-3 und AC-7 rot; (4) Text aus anderem Stundenwert als die Stufe, AC-5 und AC-7 rot; (5) HTML-Escape weglassen, AC-5 rot; (6) Validator-Toleranz ±1 m auf ±100 m aufweiten, AC-7 rot; (7) Validator Bezug aus der Mail statt aus der Konfiguration lesen, AC-7 rot; (8) EN-Katalogschlüssel entfernen, AC-1 rot.

### Live-E2E (nur `/e2e-verify` gegen Staging)

- [ ] Orts-Vergleich-Mail echt zugestellt (Stalwart-Test-Postfach), `email_spec_validator.py` Exit 0 (inaktiv byte-gleich). Aktiv nur in den Kern-Tests; Aktivierung erst S7b2f.

## Definition of Done

- [ ] AC-1 bis AC-9 grün, Kern-Schicht 100 % grün, alle 6 CI-Checks grün.
- [ ] Goldens `vergleichs_mail/*` unverändert grün, Renderer-Commit-Gate (Modus-Matrix-Test und Validator frisch grün) erfüllt.
- [ ] Adversary VERIFIED inklusive der Mutations-Gegenproben.
- [ ] Staging-Lauf und `/e2e-verify` grün, Prod-Deploy mit Selftest Exit 0; Issue #2799 bleibt offen (S7b2e, S7b2f folgen).

## Known Limitations

- **Aktiv erst ab S7b2f:** bis dahin sieht kein Nutzer die relative Form im HTML; nur Kern-Tests und Validator-Tests beweisen sie.
- **Validator ohne Orte:** ohne `--orte` bleibt die relative Zeile ungeprüft (als „nicht prüfbar“ gemeldet). Das ist Bestandsverhalten für ortsabhängige Prüfungen.
- **Wertquelle Übersicht:** aktiv wechselt die HTML-Übersicht vom Aggregat auf den schärfsten Stundenwert (wie schon Klartext, Telegram und Kompakt in S7b2d1), damit alle Orte-Kanäle dieselbe Stufe zeigen (ADR-0095).
- **Hinweis zur Doku:** Referenzdokumente folgen in S7b2f (siehe Out of Scope).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue (ADR-0106, ADR-0095, ADR-0104 und ADR-0042 werden umgesetzt, nicht geändert).
- **Rationale:** Helfer nach `compare_html.py` zu verlegen ist der kleinste Weg gegen den Zirkelimport (lokaler Import in `comparison.py` wäre anfälliger gegen Importreihenfolge), und er hält einen Helfer für alle Orte-Kanäle (#1170). Der Sonderzweig `bezug_loc` ist nötig, weil `sev` nur einen Wert kennt und die Preset-Ampel für relative Metriken ohne Bezug `{}` liefert.

## Changelog

- 1.0 2026-12-03: Teil-Spec S7b2d2 (Orte HTML und Validator) aus Analyse `docs/context/feat-2799-s7b2d2-orte-html.md` abgeleitet
