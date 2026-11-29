# Context: feat-3260-s1d2-validator-ampelfarbe

Epic #3260, Schritt 1, Scheibe D2 (Fortsetzung von D1, `docs/specs/modules/feat_3260_s1d_validator_eine_form.md`, Abschnitt „Nicht in dieser Scheibe").

## Request Summary

Epic-AC-1.4, Farb-Teil: Der Mail-Validator meldet einen Fehler, sobald eine Zelle eine andere **Ampelfarbe** zeigt als die Einstellung (Abo-Ampel, ADR-0106) verlangt. D1 hat nur die Form geprüft (Zahl/Wort/Symbol/Ampelpunkt/Kompass). D2 laut D1-Spec:

1. Ampelfarbe (Stufenfarbe des Punkts) prüfen, auch dort, wo der Punkt keine Zahl trägt.
2. `--ampel-werte` für `email_spec_validator.py` (Orte), analog zum Trip-Validator (#3237).
3. `mit_form_roh` für Orte in `.claude/tools/staging_mail_pruefen.py` (Staging-Nachweis mit prüfbaren Zahlen auch für Orts-Vergleiche).

Epic Schritt 1 nennt zusätzlich: „Ampelfarbe des Punkts bei Einfach prüfen (Orte-Übersicht, Ausblick, Nachttabelle)".

## Ist-Stand (belegt)

- **Trip, Etappen-Stundentabelle:** `briefing_mail_validator.py:1228-1278` `_soll_ampel` prüft die Farbe jeder Ampel-Spalte (`_AMPEL_SPALTEN`, :1143). Vergleichswert: Zahl der Zelle → Klartext-Zahl derselben Stunde → Rohwert aus `--ampel-werte` (`ampel_werte_parsen`, :1202). Ampelpunkt ohne Vergleichswert ist Befund („Farbe nicht pruefbar"), nie stilles Bestehen. Vorbild für D2.
- **Orte, Vergleichstabelle (Übersicht):** `email_spec_validator.py:1613-1629` `_soll_ampel_orte` prüft **nur Zahl-Zellen** (`zellform != ZAHL → continue`). Ein Ampelpunkt (Einfach) wird still übersprungen, auch mit falscher Farbe → Lücke.
- **Orte, Stundenverlauf (HTML):** seit D1 Form geprüft (`_soll_darstellung_stunden`), **Farbe gar nicht**.
- **Ausblick (Trip und Orte), Nachttabelle (Trip):** Form geprüft (D1), Farbe nicht.
- **CLI:** `email_spec_validator.py:2040ff` kennt `--windrichtung`, kein `--ampel-werte`.
- **Staging-Lauf:** `staging_mail_pruefen.py:275` `mit_form_roh` nur in `_bereite_trip` (:291-298); `_bereite_compare` (:301) setzt nichts → im Orte-Nachweis bleiben Ampelpunkte ohne Zahl.
- **Gemeinsame Helfer** (`_soll_aus_konfiguration.py`): `ampel_grenzen` (:902, Rückfallkette ADR-0106 aus `AMPEL_TEMPLATES`), `ampel_stufe` (:920), `ampel_erlaubt` (:933), `ampel_farbe` (:1177, liest Punkt-Füllfarbe bzw. Zell-Tönung), `ampel_abweichung` (:1238), `zellform` (:187).
- **Orte-Ampel-Zeilen:** `orte_soll()["ampel_zeilen"]` (:1058) über `_ORTE_AMPEL` (:1014, inkl. temperature, uv_index).

## Related Files

- `.claude/hooks/email_spec_validator.py` (Orte-Validator; Haupt-Änderung)
- `.claude/hooks/_soll_aus_konfiguration.py` (Soll-Helfer; ggf. gemeinsamer Farb-Prüfer statt Trip-Kopie)
- `.claude/hooks/briefing_mail_validator.py` (Trip; Vorbild, ggf. Ausblick/Nacht-Farbe)
- `.claude/tools/staging_mail_pruefen.py` (`mit_form_roh` auch für Orte)
- Tests: `tests/tdd/test_validator_genau_eine_form.py` (D1), `test_einstellung_gleich_mail_validatoren.py`, `test_3047_r8py_luecken.py`, `test_feat_3228_windrichtung_validatoren.py`, Tests zu `--ampel-werte` (#3237), Staging-Lauf-Tests zu `mit_form_roh`.

## Existing Patterns

- Rohwert-Übergabe per JSON-CLI mit früher Prüfung (Exit 2 statt Exit 1): `--windrichtung`, `--ampel-werte` (Trip).
- „Nie still überspringen": jede nicht prüfbare Farbe ist ein Befund (#3232 AC-7, #3237).
- Read-Modify-Write auf `display_config.placements` im Staging-Lauf.

## Dependencies / Dependents

- Produktimporte im Prüfcode werden von der Ratsche (`tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py`, Ausnahmeliste `ein_katalog_ausnahmen.json`) gezählt und dürfen nur sinken. `ampel_farbe` importiert `_AMPEL_DOT_COLORS`/`_TONE_CSS` (Produkt) – keine neuen Importe hinzufügen.
- `/e2e-verify` und `deploy`-Gate rufen die Validatoren; strengere Prüfung kann bisher grüne Staging-Läufe rot machen (gewollt, wenn das Produkt abweicht → benannte Ausnahme mit Issue, AC-10 aus D1).

## Risks

- `.claude/hooks/` ist Infra-Code: Edit braucht ggf. PO-`override` (D1 lief darauf auf).
- Ampelpunkt ohne Zahl in echter Staging-Mail: ohne Rohwert nicht prüfbar → deshalb `mit_form_roh` (Orte) bzw. `--ampel-werte`.
- Echte Renderer-Abweichung bei Farben (z. B. Trip-Gewitterpunkt, Known Limitation S1b F002) muss als benannte Ausnahme laufen, nicht das Soll aufweichen.
- LoC-Limit ±250; ggf. Ausblick/Nacht-Farbe als D2b abtrennen.

## Analysis

**Type:** Feature (Prüfwerkzeug-Schärfung, kein Produktverhalten)

**Schnitt (Entscheidung Tech Lead):** D2 = Orte-Vergleichstabelle + Orte-Stundenverlauf + `--ampel-werte` (Orte) + `mit_form_roh` für Orte im Staging-Lauf. **D2b** (eigene Scheibe) = Ampelfarbe im 3-Tages-Ausblick (Trip + Orte) und in der Trip-Nachttabelle: Tageswerte bzw. Nacht ohne Stunde brauchen ein eigenes Rohwert-Schema; zusammen würde das LoC-Limit (±250) gesprengt.

| Variante | Inhalt | LoC Produkt | Dateien |
|---|---|---|---|
| A (gewählt) | Übersicht-Punkt + Stundenverlauf + `--ampel-werte` Orte + `mit_form_roh` compare; Trip nur Parser-Wrapper | ~140 | 4 |
| B | A + Trip-`_soll_ampel` auf gemeinsamen Helfer | ~150 | 4 (Trip-Regressionsrisiko) |
| C | A + Ausblick + Nachttabelle | ~250–300 | 5 |

### Affected Files

| Datei | Change | Inhalt |
|---|---|---|
| `.claude/hooks/_soll_aus_konfiguration.py` | MODIFY ~+45 | `ampel_zellbefund(...)` (Reihenfolge: Zahl der Zelle → Rohwert → Befund „Farbe nicht pruefbar"; Symbol/„–" ausgenommen); Parser `ampel_werte_parsen` verallgemeinert (Größen + Zusatzschlüssel); `orte_soll()["stunden_ampel"] = {Spaltenlabel: mid}` |
| `.claude/hooks/email_spec_validator.py` | MODIFY ~+70 | `_soll_ampel_orte` ohne `zellform != ZAHL → continue`, Ampelpunkt mit Rohwert `roh[mid]["uebersicht"][Ort-1]`; neu `_soll_ampel_stunden` (Zellen mit `(attrs, inhalt)`, Wind über `_ohne_richtung`, Rohwert `roh[mid]["<Ort-Nr>"][Stunde]`, erste Abweichung je Ort×Spalte); CLI `--ampel-werte` (Exit 2 bei ungültig oder ohne `--konfig`); Durchreichen `run_validation → validate_message → pruefe_soll` |
| `.claude/hooks/briefing_mail_validator.py` | MODIFY ~±10 | `ampel_werte_parsen` als dünner Wrapper auf den gemeinsamen Parser (Signatur/Fehler gleich, `test_2799_s7a2_ampel_aktivierung.py:797ff`) |
| `.claude/tools/staging_mail_pruefen.py` | MODIFY ~+15 | `_bereite_compare(..., konfig)` RMW über `mit_form_roh(placements, stellen=("email","hourly"))`; `setze_placements` mit `kind` (`route`/`vergleich`, Endpunkt `PUT /api/briefings/<id>/placements?kind=…`, belegt `internal/handler/placements_test.go:148`) |
| `tests/tdd/test_validator_ampelfarbe_orte.py` | CREATE | echte Renderer (`sende_orte_mail`), Zellverfälschung wie `test_validator_genau_eine_form.py`, Rohwerte aus Fixture-Datenpunkten (Muster `_ampel_rohwerte`, `test_einstellung_gleich_mail_validatoren.py:252`) |
| Bestandstests | MODIFY | `test_validator_genau_eine_form.py` (`pruefe_orte` :208 Rohwerte mitgeben bzw. auf „SOLL: Darstellung" filtern), `test_einstellung_gleich_mail_validatoren.py` (Orte-Einfach), `test_staging_mail_pruefweg.py` (Signatur); prüfen: `test_3047_runde7_orte_*`, `test_3097_stundenverlauf_darstellung.py`, `test_feat_3228_windrichtung_validatoren.py`, `test_compare_mail_gate_nachweis.py` |

### Scope / Risk

- ~140 LoC Hook-/Tool-Code + ~200 LoC Tests; Risiko **hoch** (Hook-Code) → mind. 2 Adversary-Runden.
- **Wind × Windrichtung (belegt):** `compare_html.py:168-173` `_sev_mit_richtung` hebt die Wind-Zelle bei zusammengeführter Windrichtung auf die höhere Stufe. Regel im Soll: Zeigt die Wind-Zelle einen Kompass, gilt die Windstufe als **Untergrenze** (Farbe ≥ Windstufe, sonst Befund); die genaue Richtungsstufe prüft weiter `--windrichtung` (#3228). Nicht still ausgenommen.
- Orte-Einfach-Mails ohne Rohwert werden mit `--konfig` rot (gewollt, „nie still überspringen"); Staging-Nachweis deshalb mit `mit_form_roh` für Orte.
- Keine neuen Produktimporte (Ratsche darf nur sinken). `.claude/hooks/` kann PO-`override` verlangen (wie D1).

### Technical Approach / Order

1. RED: Einfach-Mail mit falscher Punktfarbe in Übersicht und Stundenverlauf besteht heute → Test erwartet Befund; dazu `--ampel-werte`-Exit-2, Ampelpunkt ohne Rohwert, Bereichsfehler.
2. Helfer + Parser in `_soll_aus_konfiguration.py`, Trip-Wrapper, `stunden_ampel`.
3. `email_spec_validator.py`.
4. Bestandstests anpassen.
5. `staging_mail_pruefen.py`.
6. Ratsche, D1-Tests, `/e2e-verify` mit `--konfig` (Orts-Vergleich mit Stundenverlauf, DE+EN).

### Open Questions

Keine Produktfrage: E1–E5/T1–T9 und die D1-Spec decken alles ab. Wind-Untergrenzen-Regel ist eine Prüfcode-Entscheidung des Tech Lead.
