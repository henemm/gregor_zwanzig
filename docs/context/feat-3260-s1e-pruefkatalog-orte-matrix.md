# Kontext: feat-3260-s1e-pruefkatalog-orte-matrix

Issue #3260, Schritt 1, Rest-Scheibe E. Vorgänger: A (#3262 Ratsche/ADR-0127), B (#3274 Katalog-Formen + Tabellentest),
C (#3500 Kurz-Zusammenfassung/Orte-Telegram), D1 (#3518 Validator genau eine Form), D2 (#3532 Validator Ampelfarbe Orte).

## Request Summary

Offene Wächter-Punkte aus Schritt 1 (Issue-Text „Umfang Wächter“):

1. **Prüfkatalog aus #3047:** Darstellungs-Fälle bekommen ein Feld „erwartete Form“ statt „Zahl oder nicht Zahl“.
2. **Modus-Matrix-Test führt auch den Orte-Renderer aus**, oder das Renderer-Gate verlangt für `compare_html.py`
   einen Test, der diesen Code wirklich ausführt.

Danach: #3255 schließen, Kästchen Schritt 1 in #3256 abhaken (Zeilen 77/78/80), Schritt-1-Meldung an PO.
Pflicht-Nachtrag P1–P3 gilt (Erwartungswerte handgeschrieben, nicht aus Produktlisten, T6).

## Related Files

### Prüfkatalog (#3047, „Einstellung = Mail“)
- `tests/fixtures/einstellung_gleich_mail/fallliste_{trip,orte,validatoren,telegram,sms,premium_sms,editor}.json`
  — 138 Fälle mit `pruefung: "darstellung"`; Felder `werte.darstellung` (roh/einfach/gemischt) bzw.
  `merkmale.darstellung`; **kein Feld für die erwartete Form**.
- `tests/tdd/test_einstellung_gleich_mail_fallliste.py` — Schema-Wächter (`PFLICHTFELDER`, `ERLAUBTE_STATUS`,
  `ERLAUBTE_FORMATE`, Abdeckungsmatrix, `KANAL_ABDECKUNG_ASPEKTE` inkl. `darstellung`).
- `tests/helpers/einstellung_gleich_mail_trip.py`
  - `zellform()` (:98) → nur `zahl` | `einfach` | `ampel` | None — **binär „Zahl oder nicht Zahl“**.
  - `soll_stundenformen()` (:322), `soll_ausblickformen()` (:382) → `zahl`/`einfach`.
  - Soll teils aus Produkt: `from app.metric_catalog import OUTLOOK_FRIENDLY_CAPABLE, _METRICS` (:32),
    `_HAT_EINFACH` aus `m.has_friendly_format` (:44) — widerspricht T6.
  - `AMPEL_GROESSEN`, `AUSBLICK_FAEHIG`, `AUSBLICK_OHNE_EINFACH` handgeschrieben (:55-71).
- `tests/helpers/einstellung_gleich_mail_orte.py` — `soll_vergleichsformen()` (:388) aus `m.format_modes`
  (Produkt-Katalog) → `zahl`/`einfach`.
- Verbraucher: `test_einstellung_gleich_mail_trip.py` (`_pruefe_formen` :160, `test_paarweise_*`),
  `test_einstellung_gleich_mail_orte.py` (:161-174 nutzt `zellform`), `test_einstellung_gleich_mail_validatoren.py`.

### Handgeschriebene Soll-Tabellen, die es schon gibt (Vorbild/Wiederverwendung)
- `tests/tdd/test_feat_3260_tabelle_form_je_stelle.py` — `SOLL[(flaeche, stelle, ausgabe)] = {metrik: (roh, einfach)}`
  mit Formen `zahl|wort|symbol|ampelpunkt|kompass`, `form_von()` (:83) erkennt alle fünf Formen + Farbe.
- `.claude/hooks/_soll_aus_konfiguration.py:263` `soll_form(mid, stelle, einfach)` — Validator-Soll (D1), Konstanten
  `ZAHL, WORT, SYMBOL, AMPEL, KOMPASS`.
- `tests/tdd/test_einstellung_gleich_mail_soll_placements.py:30` — eigene Formkonstanten.

### Modus-Matrix / Renderer-Gate (#811)
- `tests/tdd/test_issue_811_mode_matrix.py` — nur `render_email` (Trip), kein Orte-Renderer (0× „compare“).
  Schreibt bei grünem Lauf `renderer_mail_gate.py record-matrix` (Hash der gestagten Mail-Dateien).
- `.claude/hooks/renderer_mail_gate.py`
  - `_is_compare_file` (:75) `compare_html.py`; `_is_shared_helper_file` (:82).
  - `briefing_staged` schließt reine Compare-Dateien aus → **Matrix-Nachweis wird bei reiner
    `compare_html.py`-Änderung nicht verlangt** (:529-545).
  - `compare_ok` (:565) = Compare-Validator-Log ODER `compare_lokal` (#3503: rendert EINE Gate-Fixture
    `send_gate_test_mails.build_compare_mime("lokal", lang)` de+en und prüft mit `email_spec_validator`) —
    eine Konfiguration, keine Roh/Einfach-Matrix.
- Ein Matrix-Nachweis ist modulweit (nicht je Test) — Orte-Fälle gehören in dieselbe Datei oder es braucht
  einen eigenen Nachweis-Schlüssel.

## Existing Patterns
- Fallliste-Schema-Erweiterung mit Wächter (Runde 7: neue Formate; #3098–#3100: eigene Teildateien).
- Matrix-Recording per autouse-Fixture + `pytest_runtest_makereport`.
- Handgeschriebenes Soll statt Produktimport (D1/D2, B).

## Dependencies / Dependents
- Gate-Code `renderer_mail_gate.py` → hohes Adversary-Risiko (2 Runden); `.claude/hooks/` kann PO-override
  verlangen (D1-Erfahrung) — Planung so, dass ohne override auskommt, falls möglich (autarker Auftrag, #622).
- Ratsche `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py`: Validator-Importe gezählt; Test-Helfer
  vermutlich nicht im Scan — prüfen, darf nicht wachsen.

## Existing Specs
- `docs/specs/modules/feat_3122_was_steht_wo.md` (Tabelle Teil A Nr. 4), Spec(s) zu #3047 Prüfkatalog,
  Specs der Scheiben B/D1/D2 unter `docs/specs/modules/feat_3260_*`.

## Risks
- LoC: 138 JSON-Fälle + Helper + Matrix + Gate → ggf. > 250 LoC; Split in E1 (Prüfkatalog) / E2 (Matrix Orte) prüfen.
- Präzise Form deckt evtl. echte Renderer-Abweichungen auf (z. B. Gewitter roh #3515) → als benannte Ausnahme mit
  Verweis führen, nicht still tolerieren.
- Gate-Änderung darf bestehende Commits nicht unnötig blockieren (fail-closed nur bei echtem Compare-Code).

## Analysis

**Type:** Feature (Prüfwerkzeug/Wächter, kein Produktverhalten).

**Entscheidung Zuschnitt (Plan-Agent, Variante B):** Split.
- **Dieser Workflow = E1 Prüfkatalog „erwartete Form“.**
- **Folge-Workflow E2** = Orte-Fälle in `test_issue_811_mode_matrix.py` (echter `render_compare_html`, Roh/Einfach) +
  `renderer_mail_gate.py`: `record-matrix` schreibt `orte: true`; bei `compare_staged` Matrix-Nachweis mit `orte` und
  Hash verlangen (fail-closed, alte Nachweise ohne `orte` ungültig); Briefing-Pfad unverändert; Gate-Test. Rückfall
  (falls Override nötig): nur Matrix, Gate unverändert (Issue-Wortlaut „oder“ erlaubt das).

**Tech-Lead-Entscheidung „Feld erwartete Form“:** Die Form ist Funktion von Fläche × Stelle × Ausgabe × Modus × Metrik
und steht von Hand in `SOLL` (`tests/tdd/test_feat_3260_tabelle_form_je_stelle.py`). Ein Formfeld je Fall (138×) wäre
eine zweite Tabelle (Widerspruch zu P1/T6) und sprengt das LoC-Limit. Daher: Jeder Darstellungs-Fall löst über eine
handgeschriebene Zuordnung `(liste, format) → SOLL-Schlüssel` seine erwartete Form auf; der Fallisten-Wächter verlangt,
dass jeder Fall mit `pruefung: "darstellung"` auflösbar ist (sonst rot mit Fall-ID) bzw. ausdrücklich als nicht
tabellengebunden (SMS/Premium-SMS/Validator-Fälle, eigene Tests) markiert ist. Keine JSON-Massenänderung.

### Affected Files (E1)
| Datei | Change | Grund |
|---|---|---|
| `tests/helpers/einstellung_gleich_mail_trip.py` | MODIFY | `soll_stundenformen`/`soll_ausblickformen` aus handgeschriebener Tabelle; Produktimporte `OUTLOOK_FRIENDLY_CAPABLE`, `has_friendly_format` raus (`LABEL_ZU_ID`/`_SELECTABLE` bleiben, Parser-Register); Fünf-Formen-Prüfung neben binärem `zellform` |
| `tests/helpers/einstellung_gleich_mail_orte.py` | MODIFY | `soll_vergleichsformen` ohne `format_modes` |
| `tests/tdd/test_einstellung_gleich_mail_trip.py` | MODIFY | `_pruefe_formen` prüft zusätzlich Fünf-Formen gegen `SOLL` |
| `tests/tdd/test_einstellung_gleich_mail_orte.py` | MODIFY | dito Orte |
| `tests/tdd/test_einstellung_gleich_mail_fallliste.py` | MODIFY | Wächter: jeder Darstellungs-Fall auflösbar |

Gemeinsame Tabelle: Import `SOLL`, `form_von` aus `tests/tdd/test_feat_3260_tabelle_form_je_stelle.py` (Verschiebung in
`tests/helpers/` später, ~480 Diff-LoC). Bekannte Renderer-Abweichungen (Gewitter roh HTML #3515, F002-Reste) als
benannte Ausnahme mit Issue-Nummer im Prüfcode.

### Scope/Risk
~5 Dateien, ~200 LoC, Risiko niedrig (nur Tests). Ratsche scannt `tests/` nicht → bleibt ≤ Stand main.

### Open Questions
Keine Produktfrage (Prüfmechanik = Tech Lead).
