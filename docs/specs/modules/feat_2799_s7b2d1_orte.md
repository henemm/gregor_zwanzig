---
entity_id: feat_2799_s7b2d1_orte
type: feature
superseded_by: [feat-3925-orte-absolut (relative Anzeige)]
created: 2026-12-03
updated: 2026-12-03
status: draft
version: "1.0"
issue: 2799
epic: 2791
workflow: feat-2799-s7b2d1-orte
parent_spec: feat_2799_s7_ampel_weitere
adr: [ADR-0106, ADR-0095, ADR-0104, ADR-0042]
tags: [ampel, orte, telegram, sms, premium-sms, kompakt, nullgradgrenze, schneefallgrenze, bezugshoehe, i18n, kanal-paritaet, epic-2791]
---

# Einstellungen neu S7, Teil-PR S7b2d1: Orte Klartext, Telegram, SMS/Premium-SMS und Kompakt, Nullgrad-/Schneefallgrenze relativ zur Ortshöhe (#2799)

> **Anzeige abgelöst 21.12.2026 (#3925)** durch `docs/specs/fast/feat-3925-orte-absolut.md`, SMS/Premium-SMS durch `docs/specs/fast/feat-3924-telegram-sms-absolut.md` (PO-Entscheid: Nullgrad-/Schneefallgrenze immer absolut in m über Meer; Ort ohne Höhe ohne Hinweis und ohne Stern). Die relativen Texte und Token unten gelten nicht mehr, die Färbung bleibt relativ zur Ortshöhe.

## Approval

- [ ] Approved

> Dieser Teil ist technisch, bis zur Aktivierung (S7b2f) byte-gleich, und von der freigegebenen Gesamt-Spec `feat_2799_s7_ampel_weitere.md` gedeckt (E2, Nachtrag Teil S7b2 mit Teiltabelle Zeile S7b2d1, Gesamt-AC-9, Orte-Teil von Gesamt-AC-10, Gesamt-AC-22). Keine neue PO-Freigabe nötig (PO-Auftrag 2026-12-01, wie bei S7b2a bis S7b2c). Das PO-Briefing erzeugt der Workflow trotzdem.

## Purpose

Vierter Teil von Lieferplan-Zeile S7b2. Die Orte-Kanäle außer HTML (Klartext-Übersicht, Telegram, Kompakt-Mail, SMS und Premium-SMS) werden Verbraucher von Marker `bezug_m`, `bezug_rel_sms`, `fmt_bezug_wert(…, "ort", …)` und `fmt_bezug_hinweis` aus S7b2a:

1. **Übersicht (Klartext, Telegram-Zelle, Kompakt):** Nullgrad- und Schneefallgrenze erscheinen aktiv relativ zur Ortshöhe, etwa „+250 m über Ortshöhe (2650 m)“ (EN „+250 m above location elevation (2650 m)“), mit U+2212 als Minus. Wertquelle ist der **schärfste Stundenwert** des Ortstages nach Ampel (wie Trip-Pille und Orte-SMS), damit alle Orte-Kanäle dieselbe Stufe zeigen (ADR-0095). Text und Stufe stammen aus demselben Treffer.
2. **SMS und Premium-SMS:** `FZ` wirkt über den Builder schon automatisch; `SL` bekommt seine Stundenreihe aus `snowfall_limit_hourly` (Tiefstwert je Stunde, nur positive Werte), sodass es den schärfsten Stundenwert nimmt.
3. **Ort ohne Höhe:** Hinweis „keine Höhe bekannt, nicht bewertet“ in Klartext, Telegram und Kompakt, `*` hinter dem absoluten Wert in SMS und Premium-SMS, keine Farbe (Gesamt-AC-9).

Bis S7b2f stehen beide Metriken nicht in `AMPEL_LESER`; alle Ausgaben bleiben byte-gleich. Alle Wirkungstests patchen `app.ampel.AMPEL_LESER` zur Laufzeit.

Grundlage: `docs/context/feat-2799-s7b2d1-orte.md` (Analysis, Technical Approach Punkte 1 bis 6 und Härtungen der Variante B sind verbindlich), Gesamt-Spec, `feat_2799_s7b2a_vorbau.md`, `feat_2799_s7b2b_tripmail.md`, `feat_2799_s7b2c_telegram_sms.md`, ADR-0106, ADR-0095, ADR-0104, ADR-0042.

## Source

- **File:** `src/output/renderers/comparison.py`
- **Identifier:** neuer Helfer `_bezug_zelle(loc_result, metric_id, ampel, lang)`, Übersichts-Schleife (Klartext), `_plain_metric_cell` (Telegram), `_fmt_overview_cell`
- **Weitere Dateien:** `src/output/renderers/orte_sms.py` (`orte_forecast`, `_stundenreihen`), `src/output/renderers/email/compact_compare.py` (`_ortszeile`)

> **Schicht-Hinweis:** Python-Core (`src/output/renderers/`). Kein Frontend, keine Go-API, kein Katalog (Texte `geteilt.bezug.{ueber,unter}_ortshoehe` und `keine_hoehe` liegen seit S7b2a in DE und EN vor).
>
> **Trip/Ortsvergleich-Teilung (#1170):** Es entsteht kein Pendant zu einer Trip-Komponente. Der Helfer ist ein Compare-eigener Kanalteil (Orte-Übersicht), nutzt aber dieselben Formatierer und dieselbe Stufenlogik (`schlimmster_index`) wie die Trip-Pille.
>
> **Mandantentrennung:** Kein Endpunkt, keine Nutzerdaten bewegt; der Bezug kommt aus der `elevation_m` des jeweiligen Ortes über die schon durchgereichte `ampel` (S7b1c).
>
> **Kanäle:** Klartext-Mail, Telegram, Kompakt-Mail, SMS, Premium-SMS (HTML gehört zu S7b2d2). Gleiche Stufe, gleiche Information, kanalgerechte Form (ADR-0095).
>
> **i18n:** Texte nur über den Katalog (ADR-0104); Token (`FZ`, `SL`), Marker `*` und Kürzel nie übersetzt (ADR-0042).

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `feat_2799_s7_ampel_weitere.md` | Gesamt-Spec | E2, Nachtrag S7b2, Gesamt-AC-9, AC-10 (Orte-Teil), AC-22 |
| `feat_2799_s7b2a_vorbau.md` | Teil-Spec | Marker `bezug_m`, `bezug_rel_sms`, `fmt_bezug_wert`, `fmt_bezug_hinweis`, Katalog (live) |
| `feat_2799_s7b2b_tripmail.md` | Teil-Spec | Muster schärfster Wert, gerundeter Bezug, Ton aus ungerundeten Grenzen (live) |
| `feat_2799_s7b2c_telegram_sms.md` | Teil-Spec | `DailyForecast.snowfall_limit_hourly`, `*`-Marker und `_sl_bezug` im Builder (live) |
| `src/app/ampel.py` (`AMPEL_LESER`, `faerbt_an`, `ampel_mit_bezug`, `bezug_fuer`, `schlimmster_index`, `ampel_schaerfe`) | Modul | Aktivierungsschalter, Bezug, Stufe |
| `src/output/renderers/email/helpers.py` (`fmt_bezug_wert`, `fmt_bezug_hinweis`, `messwerte`) | Modul | Formatierer, Stundenwerte (Nullwerte der Schneefallgrenze fallen weg) |
| `src/output/tokens/builder.py` (`_bezug_wert`, `_sl_bezug`) | Modul | liest `snowfall_limit_hourly` nur aktiv; unverändert |
| `src/output/renderers/compare_html.py` (`_metric_value`) | Modul | Aggregat für den Rückfall; wird nicht importiert (Zirkelbezug), Logik dort gelesen |
| `tests/golden/test_orte_kompakt_golden.py`, `vergleichs_mail/*`, Orte-SMS-Goldens, `tests/tdd/test_2799_s7b2c_telegram_sms.py` | Tests | Byte-Gleichheit, Muster `monkeypatch.setattr(app.ampel, "AMPEL_LESER", …)` |

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/output/renderers/comparison.py` | MODIFY | Helfer `_bezug_zelle` (Text und Stufe aus demselben `schlimmster_index`-Treffer, Rückfall auf Aggregat); `ampel_ort` für die Klartext-Übersicht vorgezogen; Telegram-Zelle (`_plain_metric_cell`) nutzt den Helfer |
| `src/output/renderers/orte_sms.py` | MODIFY | `orte_forecast` füllt `snowfall_limit_hourly` über eigene Zeile in `_stundenreihen` (`nur_positiv=True`, `tiefst=True`), nicht über `_PROBEN_TIEFST` |
| `src/output/renderers/email/compact_compare.py` | MODIFY | `_ortszeile` erhält `ampel_ort`, Zelle über den Helfer, ASCII-gefaltet über `_ascii` |
| `tests/tdd/test_2799_s7b2d1_orte.py` | CREATE | Wirkungstests (RED zuerst) |

Drei Produktivdateien, innerhalb des Limits von 5. Unverändert bleiben `app/ampel.py`, `email/helpers.py`, `tokens/builder.py`, `compare_html.py` und `email_spec_validator.py` (S7b2d2).

### Estimated Changes

- Files: 3 Produktivdateien, 1 neue Testdatei
- LoC: Produktivcode ca. +90 bis +120, Tests ca. 350

**In Scope:** Helfer, Klartext-Übersicht, Telegram-Zelle, Kompakt-Zeile, SMS-Stundenreihe der Schneefallgrenze, Hinweis ohne Höhe, Byte-Budget-Test Kompakt, Wirkungstest Premium-SMS.

**Out of Scope:**
- HTML-Übersicht und `email_spec_validator.py` (S7b2d2).
- Ausblick (S7b2e), Alarm-, Befehls- und CLI-Pfade (S7c1).
- Aktivierung `AMPEL_LESER`, Goldens, Referenzdokumente (`sms_format.md`, `premium_sms_format.md`, `telegram_format.md`, `renderer_email_spec.md`) (S7b2f).

## Implementation Details

1. **Aktiv** heißt: Ampel vorhanden UND `faerbt_an("orte_uebersicht", metric)` (Klartext, Telegram, Kompakt) bzw. `faerbt_an("sms", metric)` (SMS, im Builder schon so). Mit `"bezug_m" in ampel` relativ, sonst Hinweis (Mail, Telegram) bzw. `*` (SMS).
2. **Helfer `_bezug_zelle`** in `comparison.py`: nimmt aus `messwerte` die Stundenwerte des Ortstages, wählt den schärfsten per `schlimmster_index`/`ampel_schaerfe`, liefert Text (`fmt_bezug_wert(wert, round(bezug_m), "ort", lang)`) und Stufe aus demselben Treffer. Ohne Stundenwerte Rückfall auf das Aggregat (`freezing_level_m` AVG, `snowfall_limit_m` MIN). Kein Import von `compare_html`. Ein Helfer für Klartext, Telegram und Kompakt, kein Pendant je Kanal. S7b2d2 übernimmt ihn für HTML.
3. **Klartext:** `ampel_ort` (heute erst bei Stunden/Ausblick gebildet) wird für die Übersicht vorgezogen. Telegram-`@h` bleibt über `_ampel_stunde`, unverändert.
4. **Telegram:** `_plain_metric_cell` nutzt den Helfer aktiv; ohne Bezug `fmt_bezug_hinweis(lang)` in der Zelle. Ohne Preset ist `ampel is None`, also nicht aktiv, Bestand.
5. **Kompakt:** derselbe Text über `_ascii` gefaltet (U+2212 wird `-`, Umlaute `ue`/`oe`): `-120 m ueber Ortshoehe (2280 m)`. Hinweis ohne Höhe gleichfalls gefaltet.
6. **SMS/Premium-SMS:** `orte_forecast` füllt `snowfall_limit_hourly` aus `messwerte("snowfall_limit", hourly_data)` je Ortszeit-Stunde (Tiefstwert je Stunde wie Trip `_dedup_by_hour_min`, Werte `<= 0` gefiltert). Eigene Zeile in `_stundenreihen`, damit die `?`-Logik über `_STUNDENFELD` unberührt bleibt. Inaktiv liest der Builder das Feld nicht, also byte-gleich. Ort ohne Höhe ergibt über den Builder `FZ2650*@14`, `SL2280*`.
7. **Inaktiv** (Stand bis S7b2f): alle Ausgaben byte-gleich, Goldens unverändert.
8. **Reihenfolge:** Helfer mit Unit-Test, Klartext, Telegram, Kompakt, SMS, Golden-Lauf inaktiv, Adversary.

## Expected Behavior

- **Input:** Orts-Vergleich mit bezugsbereinigter Ampel je Ort (`bezug_m` aus Ortshöhe), Stundenwerte für Nullgrad- und Schneefallgrenze; zur Laufzeit gepatchtes `AMPEL_LESER`.
- **Output:** Übersicht in Klartext, Telegram und Kompakt mit relativem Text und absolutem Wert in Klammern; SMS und Premium-SMS mit `FZ+250@14`, `SL-120`; Ort ohne Höhe mit Hinweis bzw. `*`. Ohne Patch: alle Ausgaben byte-gleich.
- **Side effects:** keine, keine Datenmigration, keine neuen Alarme.

## Acceptance Criteria

Die Nummern AC-1 bis AC-10 gelten nur in dieser Teil-Spec. Bezug zur Gesamt-Spec: AC-1 bis AC-4 und AC-9 betreffen Gesamt-AC-1 und den Orte-Teil von Gesamt-AC-10, AC-5 bis AC-7 Gesamt-AC-9, AC-8 sichert Gesamt-AC-22, AC-10 die Kanal-Parität (Gesamt-AC-1, ADR-0095).

- **AC-1:** Given ein Ort mit 1800 m Höhe, Nullgradgrenze über den Tag mit mehreren Stundenwerten, und `AMPEL_LESER` zur Laufzeit um die beiden Metriken erweitert / When die Klartext-Übersicht der Orte-Mail in DE und EN erzeugt wird / Then zeigt die Zelle den schärfsten Stundenwert als „+250 m über Ortshöhe (2050 m)“ bzw. „+250 m above location elevation (2050 m)“ mit U+2212 bei negativen Werten, und Text und Stufe stammen aus demselben Stundenwert
  - Test: echter Render beider Sprachen mit mehreren Stundenwerten, bei denen Tagesmittel und schärfster Wert verschiedene Stufen ergeben; Text nennt den schärfsten Wert, die Stufe passt zu genau diesem Wert; Minuszeichen ist U+2212.

- **AC-2:** Given ein Ort mit Schneefallgrenze 2280 m bei Ortshöhe 2400 m, aktiv, im Telegram-Orte-Briefing mit Preset / When der Telegram-Text in DE und EN erzeugt wird / Then zeigt die Zelle „−120 m unter Ortshöhe (2280 m)“ bzw. „−120 m below location elevation (2280 m)“, und `@h` in der Stundentabelle bleibt nach relativer Stufe gelb oder schlechter über die bereinigte Ampel
  - Test: echter `render_compare_telegram` in beiden Sprachen; Zelltext exakt; `@h` nur an Hälften gelb oder schlechter.

- **AC-3:** Given die Kompakt-Mail der Orte, aktiv, Ort mit Schneefallgrenze 120 m unter Ortshöhe / When die Kompakt-Ortszeile erzeugt wird / Then steht dort ASCII-gefaltet `-120` und `ueber Ortshoehe` bzw. `unter Ortshoehe` (EN `above`/`below location elevation`), ohne U+2212 und ohne Umlaut
  - Test: echter Kompakt-Render; Zeile enthält `-120` und `Ortshoehe`, kein Zeichen außerhalb ASCII; DE und EN.

- **AC-4:** Given Kompakt-Mail mit der Maximalbelegung (viele Orte, beide Grenzen aktiv, lange Ortsnamen) / When das Byte-Budget der Kompakt-Mail geprüft wird / Then bleibt der Text innerhalb des Budgets, die Kürzung entfernt vorhandene Orte nur nach der bestehenden Regel, und die Zelle wächst von etwa 6 auf etwa 31 Zeichen ohne Überlauf
  - Test: Render mit Maximalbelegung, Länge in Bytes gemessen gegen das Budget; Kürzungsverhalten nach Bestandsregel.

- **AC-5:** Given Orts-SMS und Premium-SMS, Schneefallgrenze mit mehreren Stundenwerten (darunter 0 und ein negativer Wert) bei Ortshöhe 2400 m, aktiv / When die SMS erzeugt wird / Then lautet das Token `SL-120` ohne Stunde, der Wert ist der Tiefstwert je Stunde über die positiven Stunden, der schärfste davon bestimmt das Token, und Premium-SMS trägt dasselbe Token
  - Test: echter `orte_forecast` plus Token-Zeile und echter Premium-Pfad; Token exakt `SL-120`; Stunde mit Wert 0 ändert nichts; mehrere Messpunkte in einer Stunde ergeben den Tiefstwert dieser Stunde.

- **AC-6:** Given ein Ort ohne Höhe (`elevation_m` fehlt), aktiv / When Klartext, Telegram, Kompakt, SMS und Premium-SMS erzeugt werden / Then steht in Klartext, Telegram und Kompakt „keine Höhe bekannt, nicht bewertet“ (EN „no elevation known, not rated“, Kompakt ASCII-gefaltet) und in SMS und Premium-SMS der absolute Wert mit `*` direkt dahinter (`FZ2650*@14`, `SL2280*`), und keine Zelle trägt eine Stufenfarbe
  - Test: echter Render mit Ampel ohne `bezug_m`, DE und EN; Texte und Token exakt; kein Farbattribut in der Orte-Klartext-Übersicht; `*` höchstens einmal je Token.

- **AC-7:** Given ein Orts-Briefing mit zwei Orten, einer mit Höhe, einer ohne / When alle Orte-Kanäle erzeugt werden / Then bekommt jeder Ort seine eigene Aussage (relativ bzw. Hinweis), und der Ort ohne Höhe färbt oder verfälscht den Ort mit Höhe nicht
  - Test: zwei Orte in einem Render, Zelltexte je Ort exakt; Test mit zwei verschiedenen Nutzern ohne Datenübertritt der Ortshöhen.

- **AC-8:** Given `AMPEL_LESER` ohne Nullgradgrenze und Schneefallgrenze (Stand bis S7b2f) / When Orte-Klartext, Telegram, Kompakt, SMS und Premium-SMS erzeugt werden / Then sind alle Ausgaben byte-gleich zum Stand vor dem Teil, auch mit gesetztem `bezug_m` und mit `snowfall_limit_hourly`, und kein Golden wird neu geschrieben (Gesamt-AC-22)
  - Test: Render ohne Patch mit und ohne `bezug_m`; `test_orte_kompakt_golden.py`, `vergleichs_mail/*` und Orte-SMS-Goldens unverändert grün.

- **AC-9:** Given aktiv, aber keine Stundenwerte für die Grenze vorhanden (nur Tageswert) / When die Übersicht erzeugt wird / Then zeigt sie den relativen Wert aus dem Aggregat (Tageswert), und die Orte-SMS zeigt wie bisher kein `FZ`-Token ohne Stundenwert
  - Test: Render ohne Stundenreihe; Zelle relativ zum Aggregat, Stufe passt zum Aggregatwert; SMS-Zeile ohne `FZ`.

- **AC-10:** Given dieselben Messwerte eines Ortes, aktiv / When Klartext, Telegram, Kompakt, SMS und Premium-SMS erzeugt werden / Then zeigen alle Kanäle dieselbe Stufe für Nullgrad- und Schneefallgrenze (ADR-0095), auch wenn das Tagesmittel eine mildere Stufe ergäbe
  - Test: ein Datensatz mit Tagesmittel gelb und schärfstem Stundenwert orange; Stufe aus Übersicht und SMS gleich Orange; Telegram `@h` gleich.

## Test Plan

### Automated Tests (TDD RED)

Kein Mock-Theater: echte `comparison`-Renderer, `orte_forecast`, `build_token_line`, `compact_compare`, echter Katalog; Aktivierung per `monkeypatch.setattr(app.ampel, "AMPEL_LESER", app.ampel.AMPEL_LESER | frozenset(RELATIV))` wie in `tests/tdd/test_2799_s7b2c_telegram_sms.py`. `uv run pytest` nur mit benannten Dateien.

Neue Datei `tests/tdd/test_2799_s7b2d1_orte.py`. RED zuerst: heute formatieren Klartext, Telegram und Kompakt absolute Aggregate ohne Ampel, und `orte_forecast` füllt kein `snowfall_limit_hourly`.

- [ ] `test_helfer_schaerfster_stundenwert_text_und_stufe_gleicher_treffer` (AC-1, AC-10)
- [ ] `test_helfer_rueckfall_aggregat_ohne_stundenwerte` (AC-9)
- [ ] `test_klartext_uebersicht_relativ_de_en_minus_u2212` (AC-1)
- [ ] `test_telegram_zelle_relativ_und_at_h_unveraendert` (AC-2)
- [ ] `test_telegram_ohne_preset_unveraendert` (AC-2, Bestand)
- [ ] `test_kompakt_ascii_gefaltet_minus_und_ortshoehe` (AC-3)
- [ ] `test_kompakt_byte_budget_maximalbelegung` (AC-4)
- [ ] `test_sms_sl_aus_snowfall_limit_hourly_tiefstwert_nur_positiv` (AC-5)
- [ ] `test_premium_sms_sl_gleich_sms` (AC-5)
- [ ] `test_ort_ohne_hoehe_hinweis_in_klartext_telegram_kompakt_de_en` (AC-6)
- [ ] `test_ort_ohne_hoehe_stern_in_sms_und_premium_sms` (AC-6)
- [ ] `test_zwei_orte_zwei_nutzer_keine_vermischung` (AC-7)
- [ ] `test_inaktiv_alle_orte_ausgaben_byte_gleich` (AC-8)
- [ ] `test_kanal_paritaet_gleiche_stufe_trotz_mildem_tagesmittel` (AC-10)
- [ ] Byte-Gleichheit (AC-8): `test_orte_kompakt_golden.py`, `vergleichs_mail/*`, Orte-SMS-Goldens unverändert grün.
- [ ] **Mutations-Gegenproben für den Adversary** (String-Ersetzung mit externer Sicherungskopie, nie `git checkout/stash/reset`): (1) `faerbt_an`-Bedingung im Helfer entfernen, AC-8 rot; (2) Aggregat statt schärfstem Stundenwert nehmen, AC-1 und AC-10 rot; (3) Text aus anderem Treffer als die Stufe, AC-1 rot; (4) Bezug nicht runden, AC-1 und AC-5 rot; (5) `_ascii`-Faltung weglassen, AC-3 rot; (6) Werte `<= 0` in der SL-Reihe nicht filtern, AC-5 rot; (7) SL-Reihe über `_PROBEN_TIEFST` statt eigener Zeile, AC-5 und AC-8 rot; (8) Hinweis ohne Höhe weglassen, AC-6 rot; (9) `*` weglassen, AC-6 rot; (10) EN-Katalogschlüssel entfernen, AC-1 und AC-6 rot.

### Live-E2E (nur `/e2e-verify` gegen Staging)

- [ ] Staging-Orte-Briefing in Klartext, Telegram, Kompakt und SMS unverändert gegenüber dem Stand vor dem Teil (Aktivierung erst S7b2f). Der `email_spec_validator.py` gehört zu S7b2d2.

## Definition of Done

- [ ] AC-1 bis AC-10 grün, Kern-Schicht 100 % grün, alle 6 CI-Checks grün.
- [ ] Orte-Goldens unverändert grün.
- [ ] Adversary VERIFIED inklusive der zehn Mutations-Gegenproben.
- [ ] Staging-Lauf und `/e2e-verify` grün, Prod-Deploy mit Selftest Exit 0; Issue #2799 bleibt offen (S7b2d2 bis f folgen).

## Known Limitations

- **Rückfall-Inkonsistenz:** Fehlen Stundenwerte, zeigt die Übersicht relativ zum Aggregat, die Orte-SMS zeigt dann wie bisher kein `FZ`-Token. Klein und gewollt, weil `FZ` ohne Stundenreihe nie einen Wert trug.
- **Folge für S7b2d2 (HTML):** Die HTML-Übersicht färbt über `sev(v)` mit Aggregat (`compare_html.py`, Zeile Nullgradgrenze ohne `sev`). S7b2d2 braucht einen Sonderzweig, der Text und Ton aus demselben Helfer `_bezug_zelle` holt, nicht nur `sev` ergänzt. Bis dahin ist die HTML-Übersicht aktiv nicht konsistent; das ist unkritisch, weil erst S7b2f aktiviert.
- **Byte-Budget Kompakt:** Die Zelle wächst von etwa 6 auf etwa 31 Zeichen; die bestehende Kürzung wirft aktiv früher Orte weg. Sichtbar erst nach S7b2f.
- **Wertquelle Übersicht:** aktiv wechselt die Übersicht vom Aggregat (Mittel bzw. Minimum) auf den schärfsten Stundenwert; das Tagesmittel der Nullgradgrenze konnte gelb verdecken, was die SMS als orange meldet (Tech-Lead-Entscheid, Parität).
- Doku-Änderungen folgen in S7b2f.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue (ADR-0106, ADR-0095, ADR-0104 und ADR-0042 werden umgesetzt, nicht geändert).
- **Rationale:** Variante B (schärfster Stundenwert, ein Helfer) statt A (Aggregat bleibt, Stufe weicht von der SMS ab, verletzt ADR-0095) und C (eigenes Modul, ca. 150 LoC, ohne Mehrwert). Die SL-Stundenreihe läuft über eine eigene Zeile in `_stundenreihen`, weil `_PROBEN_TIEFST` Werte `<= 0` als Messwert zuließe und das `?`-Verhalten verändern würde.

## Changelog

- 1.0 2026-12-03: Teil-Spec S7b2d1 (Orte Klartext, Telegram, SMS/Premium-SMS, Kompakt) aus Analyse `docs/context/feat-2799-s7b2d1-orte.md` abgeleitet; Variante B gehärtet
