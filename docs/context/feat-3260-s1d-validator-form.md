# Context: feat-3260-s1d-validator-form (#3260 Schritt 1, Scheibe D)

## Request Summary

Letzte Scheibe von Schritt 1 aus #3260 (PO-Freigabe 2026-11-21, E1–E5, T1–T9, Pflicht-Nachtrag P1–P3):
Mail-Validatoren prüfen Form **und** Ampelfarbe; jedes Soll mit zwei erlaubten Formen `(WORT, AMPEL)`
wird durch genau eine erwartete Form ersetzt; Prüfkatalog #3047 bekommt „erwartete Form“; die
Modus-Matrix bzw. das Renderer-Gate führt den Orte-Renderer wirklich aus; der Adversary erhält bei
Scheiben die Epic-Spec. Abnahme: AC-1.4 (Issue), Kästchen #3256 Z. 78/80.

Vorherige Scheiben: A (Ratsche, ADR-0127), B (Katalog `STELLEN_FORMEN`, `metric_format.darstellung`,
Tabellentest), C (Kurz-Zusammenfassung, Orte-Telegram) – alle live.

## Related Files (Landkarte, Zeilen Stand 28.11.)

Abk.: ESV = `.claude/hooks/email_spec_validator.py`, BMV = `.claude/hooks/briefing_mail_validator.py`,
SOLL = `.claude/hooks/_soll_aus_konfiguration.py`.

- **Klassifizierer** SOLL:184-191 `zellform`: AMPEL bei `border-radius:50%`, sonst `ZAHL if \d else WORT`
  (= „Zahl oder nicht Zahl“). Formen nur `zahl|wort|ampel`. Meldungen „A oder B“ SOLL:194-209.
- **Zwei Formen erlaubt:** `_formen_stunden` SOLL:315-338 (Z. 333 Gewitter roh `(ZAHL, WORT)`,
  Z. 336 übrige Einfach `((WORT, AMPEL),(WORT,))`); `_formen_ausblick` SOLL:341-352 (Z. 350
  HTML `(WORT, AMPEL)`); `_orte_formen` SOLL:758-775 (Z. 771); `_orte_einfach` SOLL:742-751.
- **Farbe:** `ampel_farbe` SOLL:1100-1111 (Punkt-Hex / Tönung, Tabellen lazy aus Produkt),
  `ampel_stufe` SOLL:846-856, `ampel_grenzen` SOLL:828-843 (Vorlage > Abo, aus `AMPEL_TEMPLATES`).
  Geprüft heute nur: Trip-Etappen-Stundentabelle (BMV `_soll_ampel` 1203-1247, `_AMPEL_SPALTEN` 1138),
  Orte-Übersicht nur Zahl-Zellen (ESV `_soll_ampel_orte` 1612-1628, Z. 1621 überspringt Punkte).
  **Nicht geprüft:** Orte-Stundenverlauf, Ausblick (Trip+Orte), Nachttabelle, Orte-Übersicht-Punkte.
- **Orte-Stundenverlauf:** ESV `validate_hourly_table` 1124-1167 (nur Stunden-Vollständigkeit),
  `_find_location_hour_table` 879-914, `_soll_stundenzeilen` 1695-1707 (nur Spaltenfolge),
  `_klartext_abschnitte` 1231-1250 (nur Kürzel), `pruefe_windrichtung_orte` 1631-1663 (einzige Zellprüfung).
  `orte_soll` SOLL:954-1003 kennt keine Formen im Stundenverlauf.
- **Konfiguration:** `--konfig` → `soll_aus_daten` SOLL:1036; Form je Stelle `_form` SOLL:256-267
  (`placements.rows[].formats[stelle]`, `zwei_formen_stellen`/`standard_form` aus Produkt).
- **Prüfkatalog #3047:** Spec `docs/specs/modules/feat_3047_einstellung_gleich_mail_pruefkatalog.md`
  (§2 Z.121, §4 Z.139 Felder); Falllisten `tests/fixtures/einstellung_gleich_mail/fallliste_*.json`
  (Darstellungs-Fälle: orte 26, trip 63, validatoren 14, telegram 17, sms 12, premium_sms 4), kein Feld
  „erwartete Form“; Form-Prüfung in `tests/helpers/einstellung_gleich_mail_orte.py:773 ist_zahl`,
  `..._trip.py:98 zellform` (`zahl|einfach|ampel`), Wächter `tests/tdd/test_einstellung_gleich_mail_fallliste.py`.
- **Modus-Matrix/Gate:** `tests/tdd/test_issue_811_mode_matrix.py` rendert nur Trip (`render_email`,
  Z.113-131), Record Z.627-646. `renderer_mail_gate.py`: `_COMPARE_PATTERNS` Z.74-76, Compare verlangt nur
  `compare_ok` (imap-Log oder `record-compare-lokal` Z.400-465 ohne `konfig`, also ohne Form/Ampel).
- **Adversary:** `.claude/agents/implementation-validator.md` (Epic-Spec-Zusatz fehlt).

## Existing Patterns

- Handgeschriebenes Soll mit genau einer Form je Modus: `tests/tdd/test_feat_3260_tabelle_form_je_stelle.py`
  (`SOLL` Z.135-151, `form_von` Z.83-101, Formen `zahl|wort|symbol|ampelpunkt|kompass`, `FARBE` Z.70,
  `GRENZEN` Z.401-404). Kein Hook importiert aus `tests/`; Schlüssel dort `metric_id`, Validatoren nutzen Labels.
- Stufe aus Wert+Grenzen rechnet der Validator schon selbst (`ampel_stufe`).

## Dependencies / Dependents

- Ratsche ADR-0127 Nr. 4/5: `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` (HOECHSTSTAND 408),
  Ausnahmen `tests/unit/ein_katalog_ausnahmen.json` (SOLL 29 Validator-Importe, ESV 4). Darf nicht wachsen,
  muss schrumpfen. Neue Validator-Logik darf keine Produktimporte hinzufügen.
- Tests, die zwei Formen festschreiben (umschreiben, nicht umgehen):
  `tests/tdd/test_einstellung_gleich_mail_soll_placements.py:33` (`EINFACH = {"HTML": (WORT, AMPEL), …}`),
  `tests/tdd/test_einstellung_gleich_mail_validatoren.py:583-617, 690-736, 1579-1600`.
  Weitere berührte: `test_3047_r8py_luecken.py`, `test_3097_stundenverlauf_darstellung.py`,
  `test_feat_3228_windrichtung_validatoren.py`, `test_validatoren_ausblick_3155.py`,
  `test_orte_kompakt_validator_3059.py`, `test_compare_mail_gate_nachweis.py`, `test_issue_811_renderer_gate.py`.
- Gate-Fixtures: `scripts/send_gate_test_mails.py` (`build_compare_mime`, `compare_windrichtung_soll`).

## Existing Specs

- `docs/specs/modules/feat_3122_was_steht_wo.md` Teil A Nr. 4 (Z.112-119) – Soll-Tabelle.
- `feat_3047_einstellung_gleich_mail_pruefkatalog.md`, ADR-0127, ADR-0106, ADR-0124.
- Scheiben-Kontext: `docs/context/3260/s1b_darstellungswege.md`, `inventar_go_frontend_hooks.md` §3.

## Risks

- **Umfang:** Alles zusammen sprengt ±250 LoC deutlich → in Teil-Scheiben schneiden (Vorschlag in Analyse):
  D1 Validatoren eine Form + Farbe (Orte-Stundenverlauf, Orte-Übersicht, Ausblick, Nacht);
  D2 Prüfkatalog-Feld „erwartete Form“; D3 Gate/Modus-Matrix für Orte + Adversary-Epic-Spec.
- Strengere Validatoren können echte Staging-Mails rot machen, wo die Renderer noch abweichen
  (Known Limitation B/F002: Trip-Sonnenstunden, Orte-Stundenverlauf Windrichtung, Trip-Gewitterpunkt-Farbe).
  Dann ist das ein echter Befund, keine Lockerung des Soll.
- Gate-/Hook-Code ⇒ Adversary-Risiko hoch (2 Runden).
- Produkt-Importe im Soll: neue Logik nur handgeschrieben, sonst wächst die Ratsche.

## Analysis

**Type:** Feature (Prüfwerkzeuge), Teil-Scheibe **D1** von Schritt 1 Rest (D1/D2/D3 je eigener Workflow+PR).

**Schnitt (Entscheidung Tech Lead, nach Plan-Bewertung):**
- **D1 (dieser Workflow):** „genau eine Form“ überall im Validator-Soll + Formprüfung Orte-Stundenverlauf
  (HTML und Klartext) + Formen SYMBOL und KOMPASS im Klassifizierer + Adversary erhält Epic-Spec.
- **D2:** Ampelfarbe über `--ampel-werte` für ESV (Größe → Ort → Stunde; Orte-Übersicht-Punkte,
  Stundenverlauf, Ausblick, Nacht) + `mit_form_roh` analog für Orte in `staging_mail_pruefen.py`
  (Variante A+B wie Trip; Variante C „Wert am Punkt“ verworfen: zirkulär, sichtbare Mail-Änderung).
- **D3:** Prüfkatalog-Feld „erwartete Form“ (Falllisten, Test-Helfer `ist_zahl`/`zellform`) +
  Renderer-Gate/Modus-Matrix für `compare_html.py`.

**Affected Files D1:**
| Datei | Change | Inhalt |
|---|---|---|
| SOLL `_soll_aus_konfiguration.py` | MODIFY | handgeschriebene Form-Tabelle (Metrik × Stelle × HTML/Text × Roh/Einfach → genau eine Form) statt `AMPEL_METRIC_IDS`/`OUTLOOK_FRIENDLY_CAPABLE`-Importen; `_formen_stunden`, `_formen_ausblick`, `_orte_formen` je Zelle genau eine Form; `zellform` erkennt SYMBOL, KOMPASS; Meldung ohne „oder“; Soll-Formen Orte-Stundenverlauf |
| ESV `email_spec_validator.py` | MODIFY | Orte-Stundenverlauf: Zellform HTML (`_find_location_hour_table` roh) und Klartext (Kürzel-Positionen → Wert bis nächstes Kürzel); Wind-Zelle ohne Kompass-Suffix; nur mit `--konfig` |
| BMV `briefing_mail_validator.py` | MODIFY (klein) | ggf. Aufruf-Anpassung |
| Agent-Datei `implementation-validator.md` | MODIFY | Scheiben: Epic-Spec zusätzlich lesen und dagegen prüfen |
| `tests/unit/ein_katalog_ausnahmen.json` (+ Ratsche HOECHSTSTAND) | MODIFY | Zähler −2 |
| Tests | MODIFY/CREATE | `test_einstellung_gleich_mail_soll_placements.py:33`, `test_einstellung_gleich_mail_validatoren.py` (583-617, 690-736, 1579-1600) auf eine Form; neuer Kern-Test: echte Compare-Renderer-Mail Roh/Einfach × HTML/Klartext, verfälschte Form → rot |

**Scope/Risk:** ca. 150–190 LoC Hook-Code, Risiko **hoch** (Gate-/Hook-Code, 2 Adversary-Runden).
`_formen_stunden` ist auch Trip-Soll → strengere Form trifft Trip-Staging-Mails.

**Technical Approach:**
- Formen im Validator: `zahl | wort | symbol | ampel | kompass` (wie Tabellentest
  `test_feat_3260_tabelle_form_je_stelle.py`), Erkennung handgeschrieben (Symbol = bekannte
  Wolken-/Sonnen-Emoji, Kompass = Himmelsrichtungen DE/EN, Wort = Wortstufe).
- Soll von Hand aus feat_3122 Teil A Nr. 4: Wind/Böen/Niederschlag/Regen-W. Einfach → HTML ampel, Text wort;
  Roh → zahl. Gewitter → HTML ampel, Text wort. Bewölkung Einfach → symbol. Windrichtung Einfach → kompass,
  Roh → zahl. Sonnenstunden: Trip symbol, Orte/Ausblick wort (T7). Übrige Roh → zahl.
- Klartext Orte-Stundenverlauf: Zeile `"   " + ts + "  " + "  ".join(cells)`, Zelle `<Kürzel> <Wert>`
  (`src/output/renderers/comparison.py` ~395-420); Zuordnung über Kürzel-Positionen, Kollision
  Wortstufe/Kürzel testen.
- **Vor dem Festschreiben am echten Renderer messen** (Gewitter roh, Trip-Sonnenstunden, Trip-Gewitter);
  weicht der Renderer ab: Renderer-Befund als Issue + gezählte Ausnahme mit Issue-Nr., die nur schrumpfen
  darf – Soll nie lockern.

**Dependencies:** Ratsche ADR-0127 (Nr. 4/5), `_REG` bleibt für Spaltenlabels (kein neuer Import).

**Open Questions:** keine Produktfrage (E1–E5/T1–T9 decken alles); Freigabe liegt vor (PO 2026-11-21).
