# Context: feat-2799-s7b2d2-orte-html

Issue #2799 (Epic #2791 „Einstellungen neu“), Teil **S7b2d2**: HTML-Übersicht der Orts-Vergleich-Mail
zeigt Nullgrad- und Schneefallgrenze relativ zur Ortshöhe; `email_spec_validator.py` prüft das.
Gesamt-Spec `docs/specs/modules/feat_2799_s7_ampel_weitere.md` (Zeile 174: „S7b2d2 Orte HTML |
`compare_html.py`, `email_spec_validator.py` | AC-9, AC-10, AC-23“).

## Request Summary

- Bis zur Aktivierung in S7b2f (`AMPEL_LESER` ohne `freezing_level`/`snowfall_limit`) bleibt die
  Ausgabe **byte-gleich** (Goldens unverändert). Aktiv (Test per `monkeypatch.setattr(app.ampel,
  "AMPEL_LESER", …)`) zeigt die HTML-Übersicht je Ort den Text aus `_bezug_zelle`
  („+250 m über Ortshöhe (2050 m)“ bzw. Hinweis „keine Höhe bekannt, nicht bewertet“) und färbt die
  Zelle nach der Stufe **desselben** Treffers über die Orts-Ampel mit Bezug.
- Validator: akzeptiert die relative Zellform (heute Format-Regex `^\d+ m$`), prüft Bezug =
  absolut − relativ gegen die Ortshöhe aus der Konfiguration und die Farbe gegen Grenzen + Bezug;
  ohne Höhe darf die Zelle nicht getönt sein.

## Related Files

| Datei | Relevanz |
|---|---|
| `src/output/renderers/email/compare_html.py` | `CV2_ZEILEN` (Z. ~377 `freezing_level` ohne `sev`, Z. ~394 `snowfall_limit`), `build_cv2_metrics` (Z. 472, Ampel = Preset, ohne Bezug), `_render_overview_row` (Z. 823: `sev`, `sev_loc`, `einfach_fn`, Text über `_fmt_metric`), `_render_overview_table` (Z. ~1027), `_per_location` (Z. 2045: `ampel_mit_bezug(ampel, bezug_fuer(loc.location))` nur für Stunden/Ausblick) |
| `src/output/renderers/comparison.py` | `_bezug_aktiv` (Z. ~710), `_bezug_zelle` (Z. 719, Text+Stufe aus `schlimmster_index`, Rückfall Aggregat), `_CV2_BY_KEY` (Z. 134). **Importiert `compare_html`** → `compare_html` darf `comparison` nicht auf Modulebene importieren (Zirkel) |
| `src/app/ampel.py` | `AMPEL_RELATIV` (Z. 234), `schwellen_aus`-Wächter (Z. 403: relativ ohne `bezug_m` → `{}`), `ampel_mit_bezug`, `bezug_fuer`, `faerbt_an` |
| `.claude/hooks/email_spec_validator.py` | Format-Tabelle (Z. 732 `snowfall_limit`, Z. 738 `freezing_level`: `^\d+ m$`), `_soll_ampel_orte` (Z. 1645, Farbe je Übersichtszelle gegen Preset-Grenzen) |
| `.claude/hooks/_soll_aus_konfiguration.py` | `ampel_zellbefund` (Z. 1516), `ampel_stufe`, `ampel_farbe`, `zellform` |
| `.claude/hooks/briefing_mail_validator.py` | Vorbild Trip: `_bezug_aus_pille`, `pruefe_bezug_pille`, `_soll_bezug` (Z. 1246–1330; Grenzen + Bezug, ohne Bezug keine Tönung) |
| `tests/tdd/test_2799_s7b2d1_orte.py`, `test_2799_s7b2b_tripmail.py` | Testmuster (aktiv per monkeypatch, echter Render) |
| `tests/golden/vergleichs_mail/*` | Byte-Gleichheit inaktiv |

## Existing Patterns

- Ein Helfer für alle Orte-Kanäle (`_bezug_zelle`), kein Pendant je Kanal (#1170); S7b2d1-Spec Z. 181:
  „S7b2d2 braucht einen Sonderzweig, der Text und Ton aus demselben Helfer `_bezug_zelle` holt, nicht nur
  `sev` ergänzt.“
- Zelltönung über `tone_css(_COMPARE_TO_LEVEL[...])`; Stufe aus `ampel_stufe` ist kanonisch (green/yellow/…)
  → Abbildung auf Compare-Vokabular über `_to_compare` prüfen.
- Validator-Vorbild Trip (S7b2b): Bezug aus Pillentext rückrechnen, gegen Konfigurationshöhen prüfen.

## Dependencies

- Upstream: S7b1c (Orts-Ampel mit Bezug), S7b2a (Formatierer, Katalog), S7b2d1 (`_bezug_zelle`) — alle live.
- Downstream: S7b2f (Aktivierung, Goldens, Referenzdoku `renderer_email_spec.md` ~Z. 495).

## Existing Specs

`feat_2799_s7_ampel_weitere.md` (Gesamt), `feat_2799_s7b2d1_orte.md` (Helfer, Folge-Hinweis Z. 181),
`feat_2799_s7b2b_tripmail.md` (Validator-Muster Trip).

## Risks

- **Zirkelimport:** `_bezug_zelle` liegt in `comparison.py`, das `compare_html` importiert. Lösung in der
  Analyse festlegen (Helfer nach `compare_html` verlegen und aus `comparison` re-importieren vs. lokaler Import).
- **Einfach-Zellen (`einfach_fn`)**: ob die Grenzen eine Einfach-Form/Ampelpunkt haben → relative Zelle muss
  Vorrang haben oder konsistent sein.
- **Byte-Gleichheit inaktiv** (Goldens), Validator darf bestehende Staging-Mails (absolut) nicht rot machen.
- Validator braucht Ortshöhen aus der Konfiguration (`--konfig`); Ort ohne Höhe → keine Tönung erlaubt.
- Bekannte Staging-Hürde: Registrierungs-Mengenbremse (HTTP 429) beim Anlegen frischer Prüfkonten.

## Analysis

**Type:** Feature (Teil-Scheibe, inaktiv bis S7b2f). Score 2 → Kontext und Analyse in einem Durchgang
(Intake-Regel Summe 1–3); Befunde direkt am Code erhoben.

### Befunde

- `freezing_level`/`snowfall_limit` haben im Katalog die Form `zahl` (Roh und Einfach) → kein `einfach_fn`-Konflikt;
  die Zelle läuft über `_fmt_metric` („2280 m“).
- `build_cv2_metrics` bindet die **Preset-Ampel** (ohne `bezug_m`); `schwellen_aus` liefert für relative Metriken
  ohne Bezug `{}` → die Übersicht kann sie heute nie färben, selbst aktiv. Der generische `_make_hour_sev`-Zweig
  würde aktiv ebenfalls nichts färben. Es braucht also eine Orts-Ampel je Spalte.
- Muster für „Wert je Ort“ existiert: `sev_loc` (#3228, Windrichtung) erhält das `LocationResult`.
- `_bezug_zelle`/`_bezug_aktiv` liegen in `comparison.py`, das `compare_html` importiert → Zirkel bei Rückimport.
- Validator kennt heute nur Ortsnamen (`lade_ortsnamen` liest dieselben Orts-JSONs bzw. `/api/locations`, die
  `elevation_m` tragen). Trip-Vorbild `briefing_mail_validator._bezug_aus_pille`/`pruefe_bezug_pille`/`_soll_bezug`.

### Affected Files

| Datei | Change | Inhalt |
|---|---|---|
| `src/output/renderers/email/compare_html.py` | MODIFY | `_bezug_aktiv` und `_bezug_zelle` hierher **verlegt** (unterste Schicht, kein Zirkel); `build_cv2_metrics` setzt für aktive relative Zeilen statt `sev` einen `bezug_loc` (gebunden an Preset-Ampel, bildet je Ort `ampel_mit_bezug(ampel, bezug_fuer(loc.location))`); `_render_overview_row` nimmt bei `bezug_loc` Text (escaped) und Stufe aus demselben Treffer |
| `src/output/renderers/comparison.py` | MODIFY | importiert `_bezug_aktiv`/`_bezug_zelle` aus `compare_html` (Definition entfällt, Aufrufer unverändert) |
| `.claude/hooks/_soll_aus_konfiguration.py` | MODIFY | Ortshöhen je Name aus derselben Quelle wie die Ortsnamen (`ortshoehen`), Grenzen der relativen Metriken je Ort = Offset + Höhe |
| `.claude/hooks/email_spec_validator.py` | MODIFY | Format-Tabelle akzeptiert relative Form und Hinweis; Bezugsprüfung (absolut − relativ = Ortshöhe der Spalte ±1 m); Farbprüfung je Spalte mit Ortsgrenzen; ohne Höhe darf die Zelle nicht getönt sein |
| `tests/tdd/test_2799_s7b2d2_orte_html.py` | CREATE | Wirkungstests (aktiv per monkeypatch, echter Render, echter Validator gegen gerenderte Mail) |

Vier Produktivdateien (zwei davon Prüfwerkzeuge), Limit 5. Produktiv ca. +60 LoC, Validator ca. +60 LoC.

### Technical Approach

1. Verlegen der Helfer ohne Verhaltensänderung (S7b2d1-Tests bleiben grün).
2. HTML-Zweig wie `sev_loc`: ein Zeilenschlüssel `bezug_loc(loc) -> (text, stufe)`; `stufe` über `_to_compare`
   auf `tone_css`. Text `None` → `NO_VALUE`. Ohne Höhe: Hinweistext, keine Tönung.
3. Inaktiv: `build_cv2_metrics` unverändert → byte-gleich (Goldens `vergleichs_mail/*`).
4. Validator: relative Zelle per Katalogtext `geteilt.bezug.{ueber,unter}_ortshoehe` zerlegen (wie `_bezug_aus_pille`),
   Ortshöhe aus der Konfiguration, nicht aus der Mail (nicht zirkulär); absolute Altform bleibt gültig (Bestand-Mails).

### Risks / Scope

Mittel: Mail-Renderer (Renderer-Gate, Modus-Matrix), Validator ist Abnahmewerkzeug. Byte-Gleichheit inaktiv,
bestehende Staging-Mails dürfen den Validator nicht rot machen.

### Open Questions

Keine Produktfrage: Form und Texte sind in Gesamt-Spec (E2, AC-9/AC-10) und S7b2d1 entschieden.

## RED-Befunde (Phase 5, für /50-implement)

- Testdatei `tests/tdd/test_2799_s7b2d2_orte_html.py` legt die Validator-Schnittstelle fest:
  `_soll_aus_konfiguration.lade_ortshoehen(pfad) -> {Ortsname: Höhe}` (gleiche Quelle wie
  `lade_ortsnamen`, Orte ohne `elevation_m` fehlen); Hülle `{"preset", "orte", "ortshoehen": {Name: Höhe}}`
  an `validate_message`; `main()` füllt `ortshoehen` aus `--orte`. Ohne Höhen: kein Befund, aber Eintrag
  „nicht prüfbar“ mit Zeilennamen in `warnungen`.
- Neben der HTML-Format-Tabelle meldet heute auch die **Darstellungsprüfung des Klartexts**
  (`_soll_darstellung_uebersicht` → `darstellung_meldungen`) die relative Zelle bzw. den Hinweis als
  „soll Zahl zeigen, zeigt Wortstufe“. Diese Prüfung muss die relative Form und den Hinweis für
  Nullgrad-/Schneefallgrenze ebenfalls als Zahl-Form akzeptieren (HTML und Klartext).
- Verfälschungen in AC-7 erwarten einen Befund, dessen Text die Zeilenbeschriftung („Nullgradgrenze“) enthält.
- Test-Konfiguration: `active_metrics` mit Katalogschlüsseln `temp_max_c`, `freezing_level_m`,
  `snowfall_limit_m`; verbleibende Soll-Befunde „Ausblick“/„Ortsabschnitte“ liegen am Testaufbau und werden gefiltert.
