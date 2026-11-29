# Context: feat-3260-s1e2-orte-modus-matrix

## Request Summary

Epic #3260, Schritt 1, letzter offener Wächter-Punkt: „Modus-Matrix-Test führt auch den Orte-Renderer aus, oder das Renderer-Gate verlangt für `compare_html.py` einen Test, der diesen Code wirklich ausführt." Folge-Scheibe E2 aus `feat_3260_s1e_pruefkatalog_erwartete_form.md` (Abschnitt „Nicht in dieser Scheibe").

Autark-Auftrag: kein Schritt mit menschlicher Sperre (override) → **kein Eingriff in `.claude/hooks/`**.

## Befund am Code (Stand main 3b0be546d)

- `tests/tdd/test_issue_811_mode_matrix.py` (646 Z.) rendert nur die **Trip**-Mail (`render_email`), Formate full/compact × Einfach/Roh × briefing/alert. Bei grünem Modullauf schreibt das Fixture `_record_matrix_on_success` per `renderer_mail_gate.py record-matrix` den hashgebundenen Matrix-Nachweis.
- `.claude/hooks/renderer_mail_gate.py:523-575`: Für `compare_html.py` gilt **nicht** der Matrix-Nachweis, sondern `compare_ok` = echter IMAP-Validator-Log ODER (#3503, seit 2026-11-28) `compare_lokal`: `_render_compare_errors` rendert die Gate-Fixture `scripts/send_gate_test_mails.py:build_compare_mail` in de+en mit dem echten Code und prüft mit `email_spec_validator`.
  → Die Alternative „Gate verlangt einen Test, der den Code wirklich ausführt" ist damit **bereits erfüllt** (bei Issue-Abfassung am 2026-11-21 noch nicht).
- Lücke: Die Gate-Fixture ruft `render_compare_email` **ohne** `metric_formats`/`hourly_metric_formats`/Ausblick auf (`send_gate_test_mails.py:453-462`) → nur Roh-Festzustand der Übersicht und des Stundenverlaufs; **Einfach wird von keinem Gate-gebundenen Lauf ausgeführt**, der Ausblick gar nicht.
- `tests/tdd/test_feat_3260_tabelle_form_je_stelle.py` rendert Orte (Übersicht, Stundenverlauf, Ausblick, Telegram) in Roh/Einfach mit echtem Renderer und Soll-Tabelle; er ist aber an kein Gate gebunden.

## Ansatz (für Analyse)

Orte-Fälle in die Modus-Matrix: echter `render_compare_email` (HTML + Klartext), Roh × Einfach, Flächen Übersicht, Stundenverlauf, Ausblick. Matrix-Verträge analog Trip:
- Einfach-HTML: Wind/Böen/Niederschlag/Regen-W. zeigen Ampelpunkt (CSS-Dot) in Übersicht, Stundenverlauf, Ausblick.
- Roh-HTML: keine Ampelpunkte, nackte Zahl in diesen Zellen.
- Klartext beider Modi: kein Ampelpunkt-Markup / kein Emoji; Einfach = Wortstufe, Roh = Zahl.
- Gegenprobe: verfälschte Form macht die Matrix rot (Adversary).
Formerkennung über vorhandene Helfer (`form_von`, `orte_ausblick_html`, `_stunden` aus Tabellen-Test bzw. `tests/helpers/`), kein neuer Parser.

Nebeneffekt: Matrix-Modul wird bei Orte-Regression rot → kein Matrix-Nachweis für gleichzeitig gestagte Briefing-/geteilte Helfer-Dateien.

## Related Files

- `tests/tdd/test_issue_811_mode_matrix.py` — Ziel der Erweiterung
- `tests/tdd/test_feat_3260_tabelle_form_je_stelle.py` — Orte-Lese-Helfer, Fixture `mit`, `_stunden_preset`
- `src/output/renderers/email/compare_html.py:1847` — `render_compare_html`; `render_compare_email` (HTML+Plain)
- `scripts/send_gate_test_mails.py:400-465` — Gate-Fixture Orts-Vergleich
- `.claude/hooks/renderer_mail_gate.py` — nur lesen
- `src/output/metric_format.py` — `darstellung`, Ampelpunkt-Markup

## Existing Specs

- `docs/specs/modules/feat_3260_s1b_form_je_stelle.md`, `..._s1e_pruefkatalog_erwartete_form.md`
- Issue #811/#814 (Matrix-Vertrag), #3503 (Compare-Gate)

## Risks

- Gate-Lücke bleibt: reine `compare_html.py`-Commits verlangen den Matrix-Nachweis weiterhin nicht (nur `compare_lokal`, Roh). Schließen hieße Hook-Änderung (override) → als Folge-Issue anlegen, nicht in dieser Scheibe.
- Laufzeit Matrix-Modul steigt (Orte-Render pro Fall); Fixtures modulweit cachen.
- Ratsche: Testcode ist ausgenommen, keine Produktänderung.

## Analysis

**Type:** Feature (Prüfwerkzeug, kein Produktverhalten). Summe 2 → Context und Analyse kombiniert.

**Affected Files:**
- `tests/tdd/test_issue_811_mode_matrix.py`: MODIFY. Neuer Abschnitt „Orte-Matrix“ (ca. 120–170 LoC).
- `docs/specs/modules/feat_3260_s1e2_orte_modus_matrix.md`: CREATE.
- `docs/reference/gates_und_ratschen.md`: MODIFY, ein Satz zur Matrix-Abdeckung der Orte (falls Matrix dort beschrieben ist).

**Technical Approach:**
- Orts-Vergleich direkt über `render_compare_email` rendern (wie Gate-Fixture `scripts/send_gate_test_mails.py:400-462`: drei Orte mit Stundendaten, Vorlage allgemein mit `COMPARE_AMPEL`), zusätzlich `metric_formats` / `hourly_metric_formats` / `outlook_enabled` + `outlook_metric_formats` je Modus (Einfach = True, Roh = False). Werte oberhalb der Gelb-Schwelle, damit Ampelpunkte greifen. Modulweiter Cache je Modus × Sprache.
- Verträge (Matrix-Stil, nicht Tabellen-Duplikat): je Fläche (Übersicht, Stundenverlauf, Ausblick) × Metrik (wind, gust, precipitation, rain_probability):
  - Einfach-HTML: Zelle trägt Ampelpunkt (CSS-Dot `border-radius:50%;background:#…`) und keine Ziffer.
  - Roh-HTML: kein Ampelpunkt in der Fläche, Zelle numerisch.
  - Klartext beider Modi: kein Ampelpunkt-Markup, kein `:name:`-Emoji-Kurzname, keine Kreis-Emojis; Einfach = Nicht-Zahl (Wortstufe), Roh = Zahl.
  - Fläche muss vorhanden sein (leere Fläche = rot, kein stilles Bestehen).
- Zellen-Leser aus vorhandenen Test-Helfern (`tests/helpers/einstellung_gleich_mail_orte.html_vergleichszellen`, `test_3097_stundenverlauf_darstellung.html_stunden/klartext_stunden`, `orte_ausblick_html` / `klartext_ausblick`); kein neuer Parser.
- Bestehendes Recorder-Fixture bleibt unverändert: Orte-Fehler setzen `_module_failed`, damit kein Matrix-Nachweis.

**Scope/Risk:** 1 Testdatei + Spec, ≤ 200 LoC, kein Produkt-, Hook- oder Gate-Code. Risiko niedrig (`adversary_dialog.py risk` erwartet „niedrig“, nur Tests/Doku).

**Abgrenzung:** Die vollständige Form-je-Zelle-Prüfung bleibt beim Tabellentest (S1b); die Matrix sichert den Roh/Einfach-Vertrag gate-gebunden. Gate-Lücke (reine `compare_html.py`-Commits verlangen keinen Matrix-Nachweis) → Folge-Issue (Hook-Änderung braucht override).

**Open Questions:** keine (E1/E3/T1 decken die Formen; technische Fragen vom Tech Lead entschieden).

## TDD-RED-Notizen (Sitzung 2026-11-29, Phase 5)

- **Befund Recorder (AC-5):** `pytest_runtest_makereport` im Testmodul ist KEIN pytest-Hook (Hooks nur aus conftest/Plugins). `_module_failed` wird nie gesetzt → der Matrix-Nachweis wird auch bei rotem Modul geschrieben. Experiment bestätigt (Probe-Modul: Flag bleibt False bei rotem Test). Lösung (GREEN, nur Testdatei): zusätzliches modulweites autouse-Fixture, das `_record_matrix_on_success` anfordert (räumt also VOR ihm ab) und `request.session.testsfailed` vor/nach vergleicht → setzt `_module_failed = True`. Recorder-Fixture selbst bleibt unverändert.
  RED-Test AC-5: Subprozess `python -m pytest -p tests.tdd.test_issue_811_mode_matrix <tmp>/test_rot.py -c /dev/null`, tmp-Modul liest per `atexit` `M._module_failed` aus; Env ohne OPENSPEC_ACTIVE_WORKFLOW/GZ_ACTIVE_WORKFLOW (kein echter Record).
- **Verdrahtung Formate:** Darstellungs-Dicts über den echten Resolver `services.report_config_resolver.resolve_compare_render_options(preset, report_type="evening")` mit `display_config.placements.rows[].formats = {"email","hourly","outlook": "simplified"|"raw"}`, `outlook_reports=["evening"]`, `ampel={"template":"allgemein"}`; dann `render_compare_email(..., enabled_metrics=o.enabled_metrics_by_channel["email"], hourly_metrics=o.hourly_metrics, outlook_enabled=o.outlook_enabled, outlook_metrics=o.outlook_metrics, outlook_metric_formats=o.outlook_metric_formats, metric_formats=o.metric_formats("email"), hourly_metric_formats=o.hourly_metric_formats, preset=p)`. Prototyp: scratchpad `probe3.py`.
- Daten: wind 55, gust 85, precip_1h 8.0, pop 80 (über Gelb) → Einfach-Klartext DE/EN Wortstufen („sehr stark“/„very strong“), Roh Zahlen.
- **Leser:** `html_vergleichszellen` und `html_stunden` sind DE-only (Kopf „Metrik“/„Zeit“). Für EN: Tabellen per Kopfzelle `katalogtext("vergleich.uebersicht.spalte_metrik"|"vergleich.stunden.zeit"|"mail.ausblick.spalte_tag", lang)` wählen; Spalten-Tabellen (Stunden, Ausblick) über `_html_tabelle` (tests/helpers/einstellung_gleich_mail_trip.py, braucht <thead>; Spaltenköpfe col_label sind sprachneutral). Übersicht zeilenweise, Zeilenlabel via `_id_aus(label, "label_de"/"label_en")`. Klartext: `klartext_ausblick(plain, lang)`, `klartext_stundenverlauf`-Muster mit `_abschnitte(plain, lang)`/`_zelltoken`; Übersicht-Klartext `klartext_vergleichswerte` (Labels DE-only → für EN Zeilen `^   X: Y` direkt prüfen).
