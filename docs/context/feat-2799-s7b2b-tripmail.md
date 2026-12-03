# Kontext: #2799 S7b2b — Trip-Mail: Nullgrad-/Schneefallgrenze relativ zur höchsten Stelle

Workflow `feat-2799-s7b2b-tripmail` · Epic #2791 · Gesamt-Spec `docs/specs/modules/feat_2799_s7_ampel_weitere.md` (freigegeben 2026-11-28, E2, Nachtrag S7b2 mit Darstellungs-Entscheiden 1–4) · Vorgänger S7b2a live (PR #3733, Prod 10c10d7). Lieferplan: `docs/context/feat-2799-s7b2-aktivierung.md` (Zeile S7b2b: `helpers.py`, `html.py`, `plain.py`, `compact.py` + `briefing_mail_validator.py`, ~150 LoC, Risiko hoch; ACs AC-1, AC-10, AC-23).

## Request Summary

Die Trip-Mail (HTML, Klartext, Kompakt) wird Verbraucher von Marker `bezug_m` und Formatierer aus S7b2a:
- **Pille Nullgradgrenze:** relativer Hauptwert nach E2 „+250 m über höchster Stelle (2650 m)“ (U+2212 bei negativ), Ton aus der Ampel statt fest neutral; ohne Bezug Text „keine Höhe bekannt, nicht bewertet“, neutral (einmal je Mail, Entscheid 3).
- **Pille Schneefallgrenze:** neu, gleiches Muster (heute gibt es keine).
- **Stundenzellen:** absoluter Wert bleibt, Färbung nach relativer Stufe kommt automatisch über `faerbt_an` (Entscheid 1); `snowfall_limit = 0` bleibt „–“ (Entscheid 4).
- **Validator** `briefing_mail_validator.py`: beide Metriken in `_AMPEL_SPALTEN` (Ratsche `test_2799_s7a2_ampel_aktivierung.py` ~831 verlangt Validator vor Aktivierung S7b2f), Pillen-Regex akzeptiert `+`, `-`, U+2212.
- **Byte-gleich bis S7b2f:** Solange beide Metriken nicht in `AMPEL_LESER` stehen, liefert `schwellen_aus_ampel` `{}` → Ton neutral. Sichtbar ändert sich aber der Pillentext (relativ/Hinweis) — zu klären in der Analyse, ob der Text schon in S7b2b oder erst mit S7b2f umschaltet (Goldens ohne `stage_stats` → Hinweis-Pfad würde Goldens kippen).

## Related Files (Stand origin/main 10c10d7)

- `src/app/ampel.py`: `AMPEL_RELATIV` 234, `ampel_mit_bezug` 237 (setzt `bezug_m`, rechnet Grenzen absolut; ohne Bezug Metriken entfernt), `bezug_rel_sms` 262, `bezug_fuer` 271 (`max_elevation_m` aus stage_stats), `AMPEL_LESER` 339 (ohne beide), `faerbt_an` 375, `schwellen_aus_ampel` 394 (Wächter: relativ ohne Marker → `{}`).
- `src/output/renderers/email/helpers.py`: `_PILL_NEUTRAL_TONE` 1454; `_pille_ampelton(mid, werte, *, ampel)` 1757 (Ton nur bei `faerbt_an("pille", mid)`); `_pill_for_metric` 1804, Zweig freezing_level 1883–1896 (min/max absolut, `mail.pille.nullgradlinie`, fest neutral); kein snowfall_limit-Zweig; `fmt_val` 758 (`snow_limit` 885 roh, „–“ bei 0; `freeze_lvl` 933); `build_metrics_summary_pills` 2163 (Aufrufer html 1321, plain 263, compact 235); `fmt_bezug_wert` 2260, `fmt_bezug_hinweis` 2269 (noch ohne Aufrufer).
- `src/output/renderers/email/html.py`: Rückfall `render_html` 811–815 (`resolve_ampel` unbereinigt → Wächter neutral); `render_html_mit_ampel` 818 mit `stage_stats` 833; Stundenzellen-Tönung 646–659 (automatisch); Spalten `freeze_lvl` („0°Line“), `snow_limit` („SnowL“) aus `metric_catalog.py` 738/561.
- `src/output/renderers/email/plain.py`: Rückfall 148–152; `render_plain_mit_ampel` 155; Tabelle ohne Markierung; Pillen 263.
- `src/output/renderers/email/compact.py`: Rückfall 127–131; `render_compact_mit_ampel` 134; Pillen 235 mit Präfix `_severity_prefix` (81, !/!!/!!!); keine Nullgrad-/Schneefall-Tokens.
- `src/output/renderers/trip_report.py:195`: `_ampel = ampel_mit_bezug(resolve_ampel(...), bezug_fuer(stage_stats))` → Mail 259–300 via `render_email_mit_ampel` (`email/__init__.py:43`).
- `src/services/trip_report_scheduler.py:1401–1405`: `stage_stats` mit `max_elevation_m`.
- `.claude/hooks/briefing_mail_validator.py`: `_AMPEL_SPALTEN` 1174 (von Hand), `_soll_ampel` 1242, `_pills` 389, `_check_layer_consistency` 394; kein Nullgrad-Regex.
- i18n: `src/i18n/messages/{de,en}/geteilt.json` (`geteilt.bezug.*`), `mail.json` (`mail.pille.nullgradlinie`).

## Existing Patterns

- Pillen-Ton per `_pille_ampelton` (wie Bewölkung/Taupunkt aus S7a2) — gleicher Weg für die zwei relativen Metriken.
- Bezug aus `ampel["bezug_m"]` lesen (Marker aus S7b2a) statt neuer Parameter; Renderer haben zusätzlich `stage_stats`.
- S7b2a-Nebenbefund F001: Bezug beim Verbraucher vorab auf ganze Meter runden, damit „+0 m (2650 m)“ nicht neben 2651 m steht.

## Dependencies / Dependents

- Abhängig von S7b2a (live). Folgeteile S7b2c (Telegram/SMS), d1/d2 (Orte), e (Ausblick), f (Aktivierung `AMPEL_LESER` + Goldens).
- Ratschen: `test_2799_s7a2_ampel_aktivierung.py` (`_validator_drift`, AC-9/AC-10), `test_validator_ampelfarbe_orte.py` 456/491 (nutzt `_AMPEL_SPALTEN`), `test_2799_s7a3a_schneehoehe.py` 450/586.
- Goldens `tests/golden/email/*` rufen `format_email` ohne `stage_stats` → Bezug None → beide Metriken aus der Ampel entfernt; Pille „0°“ erscheint heute in corsica/gr20-Goldens.

## Existing Specs

- Gesamt-Spec `feat_2799_s7_ampel_weitere.md` (E2, Nachtrag S7b2, AC-1, AC-10, AC-22, AC-23).
- Teil-Specs `feat_2799_s7b1a_bezug.md`, `feat_2799_s7b1b_bezug.md`, `feat_2799_s7b2a_vorbau.md`.
- Tests `tests/tdd/test_2799_s7b1b_bezug.py` (Pille fest neutral dokumentiert), `test_2799_s7b2a_vorbau.py`.

## Risks

- **Goldens / Renderer-Commit-Gate:** Pillentext-Umstellung ändert sichtbaren Inhalt → Goldens kippen, Gate verlangt Modus-Matrix + frischen Validator. Entscheidung in Analyse: Text-Umschaltung an Marker koppeln, Hinweis „keine Höhe“ nur, wenn Metrik bewertet würde (sonst Byte-Gleichheit bricht schon jetzt).
- **Validator-Ratsche:** `_AMPEL_SPALTEN` um beide Metriken erweitern, bevor `faerbt_an` sie liefert, könnte `_validator_drift` jetzt schon rot machen (Drift ist symmetrisch) → ggf. Ratsche/Ausnahmeliste anpassen.
- **Rückfall-Pfade** mit unbereinigter Ampel: durch Wächter neutral, aber Pillentext darf dort nicht „keine Höhe“ fälschlich zeigen, wenn der Pfad nie Bezug hat (Golden/Vorschau).
- Kanal-Parität: Kompakt-Präfix muss dieselbe Stufe wie HTML-Pille tragen.
- Zweisprachig: alle neuen Texte über Katalog (DE/EN), Glossar prüfen.

## Analysis

**Type:** Feature (Teil S7b2b der freigegebenen Gesamt-Spec, technische Teil-Spec, byte-gleich bis S7b2f).

### Affected Files (Change Type)

| Datei | Change | Inhalt |
|---|---|---|
| `src/output/renderers/email/helpers.py` | MODIFY | Zweig `freezing_level` in `_pill_for_metric`: bei `faerbt_an("pille", mid)` relativer Text/Ton bzw. Hinweis; neuer Zweig `snowfall_limit` (Werte `<= 0` gefiltert, inaktiv → `None`). `_PILL_CATALOG_ORDER` unverändert (Eintrag `snowfall_limit` erst S7b2f, sonst Überblick-Fehlalarm im Soll). |
| `src/i18n/messages/de/mail.json`, `en/mail.json` | MODIFY | neue Schlüssel: Pille Nullgradlinie mit Bezug („0°-Linie {bezug} · {zeit}“), Schneefallgrenze mit Bezug, Hinweis-Varianten „0°-Linie {hinweis}“ (Präfix mit Leerzeichen, KEIN Doppelpunkt, weil `kachel_metrik` über das Präfix zuordnet). |
| Validator Trip-Briefing (`briefing_mail_validator.py`) | MODIFY | `_soll_ampel`: relative Spalten gegen Vorlagen-Offset + Bezug; Bezug aus der Mail (Kachel „Max Höhe“/„max. N m“, sonst Pille abs − rel, Toleranz ±1 m), Gegenprobe gegen Etappen-Maximalhöhen aus dem Soll; Hinweis „keine Höhe“ ⇒ Spalten ungefärbt; ohne Quelle und ohne Hinweis ⇒ Befund. Pillen-Prüfung: Regex `+`/`-`/U+2212, rel == abs − bezug (±1). `_AMPEL_SPALTEN` unverändert bis S7b2f (Drift-Ratsche). |
| Soll-Modul (`_soll_aus_konfiguration.py`) | MODIFY | `trip_soll` liefert `bezug_etappen` = max. Wegpunkthöhe je Etappe (gleiche Rechnung wie Scheduler). |
| `tests/tdd/test_2799_s7b2b_tripmail.py` | CREATE | Wirkungstests mit gepatchtem `AMPEL_LESER` (+ `_AMPEL_SPALTEN`): AC-1 orange bei −100 m (HTML-Pille, Klartext, Kompakt-Präfix), AC-10 Text DE/EN, Hinweis ohne Bezug, Schneefallgrenze 0 → keine Pille, Byte-Gleichheit ohne Patch, Validator fängt falsche Tönung / falschen Bezug. |

`html.py`, `plain.py`, `compact.py` brauchen KEINE Änderung (Pillen nur über `build_metrics_summary_pills`; Stundenzellen färben über `faerbt_an` automatisch; Kompakt-Präfix aus dem Ton). Telegram/SMS nutzen `_pill_for_metric` nicht.

### Scope / Risk

5 Produktiv-/Hook-Dateien + 1 Testdatei, ~200 LoC (Schätzung). Risiko hoch (Mail-Gate, Validator); Renderer-Commit-Gate verlangt Modus-Matrix + frischen Validator-Lauf trotz Byte-Gleichheit.

### Technical Approach (Variante V3, Empfehlung der strategischen Bewertung)

1. Pille: entscheidender Wert = schärfster Wert (`schlimmster_index` über `ampel_schaerfe`), Zeit = Stunde dieses Werts; Bezug beim Verbraucher `round(ampel["bezug_m"])` (S7b2a F001); Text über `fmt_bezug_wert(wert, bezug, "etappe", lang)`, Ton `_pille_ampelton`. Ohne `bezug_m` → Hinweis, neutral. Inaktiv (`faerbt_an` False) → Bestandsverhalten.
2. Rückfall-Renderpfade ohne Bezug (Goldens, Vorschau) zeigen nach S7b2f den Hinweis — dokumentiert, korrekt.
3. Ton gegen ungerundete Grenzen (Bezug exakt) — bewusster Randfall, per Test festgehalten.
4. Validator-Bezug nicht zirkulär: Bezug aus der Mail muss in der Menge der Etappen-Maximalhöhen aus der Konfiguration liegen.

### Dependencies

S7b2a (live). Danach S7b2c (Telegram/SMS), d1/d2, e, f. S7b2f: `AMPEL_LESER`, `_AMPEL_SPALTEN`, `_PILL_CATALOG_ORDER`/`_KACHEL_SCHLUESSEL` um `snowfall_limit`, Goldens mit `stage_stats`.

### Open Questions

Keine für den PO (Formatdetails an Tech Lead delegiert, Gesamt-Spec freigegeben). Offen für Validierung: trägt der Staging-Testtrip die Kennzahlen-Kachel (zeigt der Staging-Lauf).

## TDD-RED (Phase 5, 2026-12-03)

Tests: `tests/tdd/test_2799_s7b2b_tripmail.py` (28 rot, 3 grün). Von den Tests festgelegte Schnittstellen:
- Wirkungstests patchen `app.ampel.AMPEL_LESER` und zusätzlich `helpers._PILL_CATALOG_ORDER` (+ `snowfall_limit`, Simulation S7b2f); produktiv bleibt die Liste unverändert.
- Präfix Schneefallgrenze-Pille DE „Schneefallgrenze“, EN „Snow line“; Zeit = Stunde des schärfsten Werts.
- Validator: neue Funktion `pruefe_bezug_pille(text, bezug_etappen, lang) -> str | None` (`+`, `-`, U+2212; abs − rel ±1 m in `bezug_etappen`); `_soll_ampel(html, plain, s, lang)` liest `s["bezug_etappen"]`; Befunde zu Bezugsproblemen enthalten „Bezug“, Pillen-Abweichung „Pille“ oder „Bezug“; Bezugsquelle Kachel „Max Höhe“ → Klartext „max. 2400m“ (ohne Leerzeichen) → Pille.
- `trip_soll(trip)["bezug_etappen"]` = max. Wegpunkthöhe je Etappe (Liste).
- Hinweis-Pille muss per `kachel_metrik` als `freezing_level` erkannt werden.

## Phase 6 Stand (2026-12-03, Übergabe an frische Sitzung)

- GREEN: 401 Tests grün (`docs/artifacts/feat-2799-s7b2b-tripmail/test-run-output.txt`), GREEN auto-freigegeben.
- Adversary: Runde 1 BROKEN (F001–F003, nur Testlücken), Runde 2 VERIFIED; Protokoll gestempelt, `qa_gate` meldet „Commit is now allowed".
- S7b2a-Test AC-10 angepasst (Byte-Gleichheit im gepatchten Rückfall abgelöst durch S7b2b Known Limitations; Rest byte-gleich).
- Alles gestaged (Protokoll per `git add -f`), Commit NOCH OFFEN wegen Renderer-Mail-Gate (#811). Matrix-Nachweis (70 passed) und `record-compare-lokal` (de+en) sind geschrieben; es fehlt nur der `briefing_mail_validator.py`-Nachweis (`*_briefing_validation.yaml`, passed, frisch). Weg auf dem iMac ohne Test-Postfach: Trip-Mail mit `scripts/send_gate_test_mails.py::build_briefing_mail` und `src/output/channels/email.py::build_mime_message(mail_type="trip-briefing")` als .eml ins Scratchpad, dann `uv run python3 .claude/hooks/briefing_mail_validator.py --mail-type trip-briefing --eml <pfad>`. Danach Commit (`feat(#2799): S7b2b Trip-Mail Nullgrad-/Schneefallgrenze relativ zur hoechsten Stelle`, Trailer), Phase `phase7_validate` setzen und `/60-validate #2799`.
