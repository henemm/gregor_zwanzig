---
entity_id: feat_3585_s1_deviation_alert_validator
type: feature
issue: 3625
epic: 3585
created: 2026-11-30
updated: 2026-11-30
status: draft
version: "1.0"
tags: [issue-3585, issue-3625, mail-validatoren, abweichungs-alarm, adr-0127, t6, scheibe-1]
workflow: feat-3585-alarm-mail-soll
---

# Scheibe S1: Prüfer für den Abweichungs-Alarm (Mail), Soll von Hand gegen die Einstellung

## Approval

- [ ] Approved

## Purpose

Der Abweichungs-Alarm (`X-GZ-Mail-Type: deviation-alert`) wird heute an der zugestellten Mail von keinem Prüfer inhaltlich gegen die Einstellung geprüft: der Briefing-Prüfer überspringt ihn, der Orts-Vergleich-Prüfer nimmt nur `compare`, Radar- und Warn-Prüfer sind für andere Typen zuständig. Diese Scheibe liefert einen eigenen Prüfer `deviation_alert_mail_validator.py`, der Struktur, Darstellungsform je Metrik, Kopfzeilen-Ampelfarbe und Ereignis-Menge der Alarm-Mail gegen die Einstellung (`--konfig`) prüft. Das Soll steht von Hand in einer Tabelle im Prüfer (Pflicht-Nachtrag T6, ADR-0127), nie aus Produktlisten. Scheibe S1 des Epics #3585 (Issue #3625).

## Source

- **File:** `.claude/hooks/deviation_alert_mail_validator.py` (neu)
- **Identifier:** `validate_message`, `main` (Muster: `radar_alert_mail_validator.py`, `briefing_mail_validator.py`)
- Geprüfter Renderer (nur lesend, unverändert): `src/output/renderers/alert/render.py` (`render_email`, `_hour_lines`, `_hours_html`, `_ampel_satz`), `alert/hours.py` (`MAX_ROWS=6`, `format_cell`, `mode_for`), `alert/model.py`.
- Kontext und Analyse: `docs/context/feat-3585-alarm-mail-soll.md`.

> Schicht: Werkzeug (`.claude/hooks/`, `tests/`, `docs/`). Kein Produktcode in `api/`, `src/`, `internal/` oder `frontend/`, kein Renderer. Das Renderer-Gate wird nicht ausgelöst.

> Querschnitt: Trip und Orte teilen den Mailtyp `deviation-alert`; der Prüfer unterscheidet über `--kontext trip|vergleich` (Rückfall: Betreff). Es ist ein Prüfer für beide, kein Pendant-Doppel. Mandantentrennung: der Prüfer liest nur die übergebene Konfiguration des einen Nutzers; Zwei-Nutzer-Test ist AC-10. Kanäle: nur die E-Mail wird geprüft; Telegram, SMS und Premium-SMS bleiben bei #3090 bzw. späteren Scheiben, der Inhalt der vier Kanäle bleibt unverändert.

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `.claude/hooks/deviation_alert_mail_validator.py` | CREATE | Prüfer: IMAP oder `--eml`, `--konfig`, `--kontext trip\|vergleich`, `--lang`, `--to-contains`, `--subject-contains`, Mailvertrauen (Absender/Alter über `_mail_trust`), Exit 0/1/2, Log `deviation_alert_validation` über `_validator_log.place_exclusively` |
| `tests/tdd/test_deviation_alert_mail_validator.py` | CREATE | Verhaltenstests mit echter Renderer-Ausgabe, kein Mock-Theater |
| `tests/fixtures/mail/deviation_alert_de.eml` | CREATE | echte Renderer-Ausgabe (Trip, DE) |
| `tests/fixtures/mail/deviation_alert_en.eml` | CREATE | echte Renderer-Ausgabe (Trip, EN) |
| `tests/fixtures/mail/deviation_alert_orte_de.eml` | CREATE | echte Renderer-Ausgabe (Orte, Roh) für AC-6 |
| `tests/tdd/test_validator_log_unique_filenames.py` | MODIFY | Registrierung des neuen Prüfers (Log-Name) |
| `tests/tdd/test_validator_log_shared_repo_path.py` | MODIFY | Registrierung des neuen Prüfers |
| `tests/tdd/test_validatoren_lang_pflicht.py` | MODIFY | Registrierung (`--lang`-Pflicht) |
| `docs/reference/mail_validators.md` | MODIFY | neuer Abschnitt Abweichungs-Alarm; „vier“ zu „fünf“ Validatoren (Kopf-Tabelle, :45, :93, :113); falsche Aussage :816 korrigieren (compare-Mail am Briefing-Prüfer ist Exit 1, nicht Exit 0) |
| `.claude/hooks/briefing_mail_validator.py` | MODIFY (nur Meldungstext, ~±3) | Meldung bei `deviation-alert` (um :1371) verweist auf den neuen Prüfer; Verhalten (Exit 1) unverändert |

## Estimated Scope

- **Effort:** medium (Hook-/Gate-Code, Adversary mindestens zwei Runden)
- Files: 3 neue Prüf-/Fixture-Gruppen, 1 Hook neu, 1 Hook (Text), 3 Registrierungs-Tests, 1 Doku.
- LoC: Hook ca. +240 (Grenze 250; die Grenztabelle bleibt schlank, nur sechs ampelfähige Metriken, Rest als Datenzeilen), Tests ca. +260 (Fixtures und Doku zählen nicht gegen die Grenze), Doku ca. +40. Der Hook-Teil liegt unter der Grenze; sollte `workflow.py status` mehr als 250 zeigen, wird das nach Messung mit der Tabellengröße begründet (`loc_limit_override`), nie durch Weglassen von Prüfungen.
- Out of scope: S2 (#3626, Staging-Auslösung und `/e2e-verify`), S3 (#3627, Renderer-Gate und kein stilles Bestehen von Radar-/Warn-Prüfer bei fremdem Typ), S4 (#3628, Radar-/Warn-Mail gegen die Einstellung). Kein Renderer-Umbau, kein Produktcode, keine Änderung an Gate-Konfiguration.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `.claude/hooks/radar_alert_mail_validator.py` | module | Muster für IMAP, `--eml`, Log, Exit-Codes |
| `.claude/hooks/briefing_mail_validator.py` | module | Muster Mailvertrauen, `--konfig`; überspringt `deviation-alert` weiter (nur Textänderung) |
| `.claude/hooks/_mail_trust.py` | module | Absender/DKIM-SPF und Alter der Mail |
| `.claude/hooks/_validator_log.py` | module | kollisionsfreie Log-Ablage |
| `.claude/hooks/_mail_lang.py` | module | Mailsprache (`X-GZ-Lang`, `--lang`) |
| `feat_1737_alarm_stundenzeilen` | Spec | fachliches Soll der Stundenzeilen (AC-1..AC-14), Überschrift aus #3556 |
| `feat_3260_s1e_pruefkatalog_erwartete_form`, `feat_3260_s1d2_validator_ampelfarbe` | Spec | Muster Hand-Soll und Ampelfarbe |
| `tests/tdd/test_feat_3260_tabelle_form_je_stelle.py` | Test | handgeschriebene Form-Tabelle `SOLL` (Vorbild der Tabelle im Prüfer) |
| ADR-0106, ADR-0127 (Nr. 4/5) | ADR | Abo-Ampel-Rückfallkette; Soll von Hand, keine neuen Produktimporte |
| #3260 AC-2.3 | Issue | Orte-Alarm folgt künftig Roh/Einfach (noch nicht geliefert) |
| #3256, #3585 | Issue | Befund und Epic |

## Implementation Details

Der Prüfer arbeitet nur am Nachrichtentext, kein Import aus `src/`. Ablauf: Mail holen (IMAP-Test-Postfach oder `--eml`), Mailvertrauen prüfen, Mailtyp muss `deviation-alert` sein, Kontext bestimmen, dann vier Prüfgruppen.

1. **Struktur:** je Ereignis eine Kopfzeile; darunter Stundenzeilen `HH:MM | alt → neu` (ohne Anker nur `neu`), höchstens 6 Zeilen, zeitlich aufsteigend; bei Kappung eine Hinweiszeile „betroffen HH:MM–HH:MM“; die Überschrift „Stunden (vorher → jetzt)“ bzw. „Hours (before → now)“ steht genau dann, wenn mindestens eine Zeile einen Vorher-Wert trägt.
2. **Form je Metrik:** Das Soll je Metrik steht als Handtabelle im Prüfer (Standardform je Metrik von Hand abgeschrieben, Quelle `feat_3122` Teil A Nr. 4 und `SOLL` der T6-Tests). Trip: die Form gilt je Metrik, nicht je Briefing; maßgeblich ist die E-Mail-Zelle der Tabelle `placements` aus `--konfig` (Zeile fehlt oder anderer Wert = Roh), ohne Tabelle (Altbestand) `metrics[mid].format_mode`, sonst `use_friendly_format` (False = Roh, sonst Einfach). Zwei Formen haben nur Böen, Wind, Niederschlag und Regenwahrscheinlichkeit; alle übrigen Metriken und in `metrics` abgeschaltete Metriken sind immer Roh (gemessen am Versandpfad, Fix-Loop 1). HTML: Einfach = Ampelpunkt, Roh = Zahl (eine Zahl mit Punkt kommt in der Trip-Mail nicht vor); Klartext: Wort bzw. Zahl ohne Punkt. Gewitter: HTML-Stundenzelle zeigt Stufenwörter („kein → hoch“), wenn die E-Mail-Zelle Roh ist, sonst den Ampelpunkt; Klartext und Orte immer Wörter. Unbekannter `format_mode` fällt auf den Katalog-Standard (Einfach). Fehlt `metrics` oder ist leer, gilt der Lade-Standard des Produkts (Register- bzw. Profil-Standard). Zahlen mit Tausender-/Dezimaltrennern je Sprache (z. B. „5.000 m“ / „5,000 m“). Orte: heute immer Roh ohne Punkt (bis #3260 AC-2.3).
3. **Kopfzeilen-Ampel:** Zahl plus Farbwortpaar „gelb → orange“ (`_ampel_satz`). Die Stufe kommt aus einer handgeschriebenen Grenztabelle (Metrik mal Vorlage; Rückfallkette ADR-0106: `ampel.template` vor `preset_name` vor Profil (nur Orts-Vergleich, Feld `profil`; ein Trip hat keins, `aggregation.profile` zählt nicht) vor allgemein; Abo-Abweichungen `metrics[mid].lower/upper`), oben `>=`, unten `<`, schärfere Seite gewinnt. Weder `_soll_aus_konfiguration.ampel_grenzen` noch `AMPEL_TEMPLATES`, Katalog oder `resolve_ampel` werden importiert.
4. **Ereignis-Menge:** Ein Ereignis darf es nur für eine Metrik geben, deren „Alarm ab“ (Abo vor Vorlage) nicht „nie“ ist UND die in der Grundauswahl aktiv ist (Trip: `metrics[].enabled`, Tagestief auch `temperature_cold`; der Trip braucht zusätzlich eine offene Alarmquelle; Orte: `active_metrics`, fehlt = alle). `alert_rules` und `metric_alert_levels` schalten keine Ampel-Metrik an oder ab (gemessen am Produkt, Fix-Loop 2, `ampel_alarm.py:98-111`). Ein Ereignis zu einer nicht aktivierten Metrik ist ein Fehler.
5. **Kein stilles Bestehen:** fremder Mailtyp (`trip-briefing`, `compare`, `radar-alert`, `official-alert`, kein Header) oder keine Mail ⇒ Exit 1 (nicht 0). Ungültige Aufrufe (`--kontext` unbekannt, `--konfig` nicht lesbar) und unvertrauenswürdige Mail (Absender/Alter) ⇒ Exit 2 bzw. kein Bestehen, wie Briefing- und Radar-Prüfer.
6. **Log:** `_validator_log.place_exclusively(..., kind="deviation_alert_validation")`, gültiges YAML; Testläufe schreiben nicht ins Gate-Log (#3503).
7. **Fixtures:** `.eml`-Dateien entstehen aus dem echten Renderer (`render_email`/`build_mime_message`), nicht von Hand getippt; Verfälschungen im Test erfolgen per String-Ersetzung auf der echten Mail.

## Expected Behavior

- **Input:** zugestellte oder gespeicherte Abweichungs-Alarm-Mail, Konfiguration des Nutzers (`--konfig`), optional `--kontext`, `--lang`, Filter.
- **Output:** Exit 0 mit „E2E bestanden“ nur, wenn alle vier Prüfgruppen grün sind; sonst Exit 1 mit benannter Stelle (Ereignis, Metrik, Zeile, Ist, Soll); Exit 2 bei ungültigem Aufruf oder nicht vertrauenswürdiger Mail.
- **Side effects:** nur die Log-Datei `*_deviation_alert_validation.yaml`; keine Datenänderung.

## Acceptance Criteria

- **AC-1:** Given eine echte vom Renderer erzeugte Abweichungs-Alarm-Mail eines Trips (Fixtures DE und EN) und die zugehörige Konfiguration / When der Prüfer mit `--konfig` und passender `--lang` läuft / Then endet er mit Exit 0 und schreibt ein gültiges YAML-Log `deviation_alert_validation`.
  - Test: beide Fixtures als Unterprozess prüfen, Exit 0, Log laden und als YAML parsen, Mailsprache stimmt.
- **AC-2:** Given eine gute Trip-Alarm-Mail / When in einer Metrik die Form verfälscht wird (Roh-Zahl statt Einfach-Ampelpunkt und umgekehrt) / Then endet der Prüfer mit Exit 1 und nennt Ereignis, Metrik und die erwartete Form.
  - Test: echte Mail per String-Ersetzung in beide Richtungen verfälschen, Exit 1, Meldung nennt Metrik und Soll-Form; unverändert Exit 0.
- **AC-3:** Given eine gute Trip-Alarm-Mail / When die Ampelfarbe im Kopfzeilen-Farbwortpaar nicht zu der Stufe passt, die die handgeschriebene Grenztabelle für Wert und Vorlage verlangt / Then endet der Prüfer mit Exit 1 und nennt Wert, Ist-Farbe und Soll-Farbe; Grenzwerte (oben `>=`, unten `<`) sind je Grenze getestet.
  - Test: Farbwort der echten Mail ersetzen, Exit 1; Grenzfälle genau auf und knapp unter der Grenze gegen die Tabelle im Test.
- **AC-4:** Given eine Alarm-Mail mit einem Ereignis zu einer Metrik, die laut Konfiguration nicht alarmfähig ist („Alarm ab“ nie oder in der Grundauswahl nicht aktiv) / When der Prüfer läuft / Then endet er mit Exit 1 und benennt die Metrik; eine Mail eines Trips ohne `alert_rules`, dessen Alarm über die Ampel läuft, besteht.
  - Test: Konfiguration der echten Fixture so ändern, dass die Ereignis-Metrik nicht alarmfähig ist, Exit 1 mit Metrikname; Gegenprobe mit leeren `alert_rules` Exit 0; Drift-Wächter im Test gegen das Produktverhalten.
- **AC-5:** Given eine gute Trip-Alarm-Mail / When die Struktur verletzt wird (mehr als 6 Stundenzeilen, Zeiten nicht aufsteigend, Kappungs-Hinweiszeile fehlt bei Kappung, Überschrift „Stunden (vorher → jetzt)“ ohne Vorher-Wert) / Then endet der Prüfer je Verletzung mit Exit 1 und benennt die Stelle.
  - Test: vier verfälschte Mails aus der echten Fixture, je Exit 1 mit eigener Meldung; unverändert Exit 0.
- **AC-6:** Given eine Orte-Alarm-Mail (`--kontext vergleich`, oder Betreff-Rückfall ohne die Option) / When die Stundenzellen Roh ohne Punkt zeigen / Then besteht sie; Given dieselbe Mail mit einem Einfach-Punkt in einer Stundenzelle / Then endet der Prüfer mit Exit 1.
  - Test: Orte-Fixture mit `--kontext vergleich` und ohne Option (Betreff-Rückfall) Exit 0; Punkt eingefügt Exit 1.
- **AC-7:** Given ein fremder Mailtyp (z. B. `trip-briefing`, `radar-alert`, `compare`), ein fehlender Typ-Header oder gar keine Mail im Postfach / When der Prüfer läuft / Then endet er nie mit Exit 0, sondern mit Exit 1 und der Meldung, dass keine Abweichungs-Alarm-Mail geprüft wurde (No-Op ist nicht Bestanden).
  - Test: Mails dreier fremder Typen, ohne Header und leeres Postfach (`--eml` auf nicht vorhandene Datei bzw. leeres Test-Postfach): jeweils Exit ungleich 0.
- **AC-8:** Given eine Alarm-Mail mit unbekanntem Absender, zu altem Zeitstempel oder fehlender Vertrauensprüfung / When der Prüfer läuft / Then verhält er sich wie Briefing- und Radar-Prüfer: Exit 2 bzw. kein Bestehen, und die Mail wird nicht inhaltlich als bestanden gewertet.
  - Test: Fixture mit fremdem Absender und mit altem Datum, Exit 2 oder 1, nie 0; Aufruf mit unbekanntem `--kontext` Exit 2.
- **AC-9:** Given der Prüfer und die Produktlisten (`AMPEL_TEMPLATES`, Katalog, `resolve_ampel`) / When das Produkt-Soll im Testlauf verfälscht wird / Then bleibt das Prüfergebnis unverändert, weil das Soll nur aus der Handtabelle im Prüfer stammt (T6).
  - Test: Produktliste im Testprozess per Ersetzung verändern, Prüfer-Ergebnis (Exit und Meldungen) identisch; zusätzlich Ratsche `test_ein_katalog_eine_verarbeitung_ratsche.py` ohne Zuwachs der Ausnahmeliste.
- **AC-10:** Given Nutzer A und Nutzer B mit unterschiedlicher Einstellung (z. B. Einfach gegen Roh) und je eigener Alarm-Mail / When jede Mail gegen ihre eigene Konfiguration geprüft wird / Then bestehen beide, und die Mail von B gegen die Konfiguration von A endet mit Exit 1.
  - Test: zwei echte Mails zweier Konfigurationen, Kreuzprüfung Exit 1, Eigenprüfung Exit 0.
- **AC-11:** Given die Log-/Sprach-Pflicht-Tests und die Doku `mail_validators.md` / When der neue Prüfer registriert ist / Then kennen die Tests `deviation_alert_validation` und die `--lang`-Pflicht, die Doku beschreibt den Prüfer (fünf Validatoren) und die Aussage zum Dispatch der compare-Mail lautet korrekt Exit 1.
  - Test: die drei Registrierungs-Tests laufen grün mit dem neuen Prüfer; ein Test, der den Prüfer aus der Registrierung nimmt, schlägt fehl (Mutation durch Ersetzung); Doku-Aussage ist kein Verhaltensnachweis und trägt `# doc-compliance-test`.

## Test Plan

### Automated Tests (TDD RED)

Neue Datei `tests/tdd/test_deviation_alert_mail_validator.py`. Eingabe ist echte Renderer-Ausgabe (`.eml`-Fixtures); Verfälschungen per String-Ersetzung, Prüfer als Unterprozess. Kein Mock-Theater. Rot-Nachweis aus Nutzersicht: heute besteht eine Alarm-Mail mit falscher Form oder Farbe an jedem Prüfer (oder wird übersprungen); es gibt keinen Prüfer, der sie ablehnt.

- [ ] Test 1: GIVEN Trip-Fixture DE und EN WHEN Prüfer mit `--konfig` THEN Exit 0, YAML-Log gültig (AC-1)
- [ ] Test 2: GIVEN verfälschte Form je Metrik (beide Richtungen) WHEN Prüfer THEN Exit 1 mit Metrik und Soll-Form (AC-2)
- [ ] Test 3: GIVEN falsche Kopfzeilen-Ampelfarbe, Grenzfälle auf und unter der Grenze WHEN Prüfer THEN Exit 1 (AC-3)
- [ ] Test 4: GIVEN Ereignis zu nicht alarmfähiger Metrik WHEN Prüfer THEN Exit 1 (AC-4)
- [ ] Test 5: GIVEN vier Strukturverletzungen WHEN Prüfer THEN je Exit 1 mit benannter Stelle (AC-5)
- [ ] Test 6: GIVEN Orte-Mail, `--kontext vergleich` und Betreff-Rückfall WHEN Roh, dann Einfach-Punkt THEN Exit 0 bzw. Exit 1 (AC-6)
- [ ] Test 7: GIVEN fremder Typ, kein Header, keine Mail WHEN Prüfer THEN nie Exit 0 (AC-7)
- [ ] Test 8: GIVEN unbekannter Absender, altes Datum, ungültiger `--kontext` WHEN Prüfer THEN Exit 2 bzw. kein Bestehen (AC-8)
- [ ] Test 9: GIVEN verfälschte Produktliste WHEN Prüfer THEN Ergebnis unverändert; Ratsche grün (AC-9)
- [ ] Test 10: GIVEN zwei Nutzer mit verschiedener Einstellung WHEN Kreuzprüfung THEN Exit 1, Eigenprüfung Exit 0 (AC-10)
- [ ] Test 11: GIVEN Registrierungs-Tests WHEN Prüfer fehlt THEN rot, mit Prüfer grün (AC-11)

Bestehende Tests `test_issue_816` (:602-667) und `test_briefing_validator_noop_not_pass` (:81-97) bleiben unverändert grün, der Briefing-Prüfer lehnt `deviation-alert` weiter mit Exit 1 ab. Adversary und Mutations-Gegenprobe sind Pflicht (Hook-/Gate-Code, mindestens zwei Runden): z. B. Obergrenze 6 auf 7, `>=` auf `>`, E-Mail-Zelle statt Altbestand-Zweig, Kontext-Rückfall entfernt.

## Definition of Done

- Neue Tests rot vor, grün nach der Änderung (rot nachgewiesen: heute gibt es keinen Prüfer für den Abweichungs-Alarm); alle Bestandstests der betroffenen Dateien grün, insbesondere die Ablehnung von `deviation-alert` durch den Briefing-Prüfer.
- AC-1 bis AC-11 je durch einen eigenen Test belegt; Adversary mit Mutations-Gegenprobe (mindestens zwei Runden) bestanden, jede unbemerkte Verfälschung als Finding behoben oder mit Issue-Nummer geführt.
- Soll ausschließlich aus der Handtabelle im Prüfer (T6), keine Produktliste importiert; Doku `docs/reference/mail_validators.md` nachgezogen.
- Kein Produktcode, kein Renderer, keine Gate-Konfiguration geändert; keine Schritte mit menschlicher Sperre (override).

## Known Limitations

- **Grenze:** Die Stundenpunkt-Farbe bei Einfach ist nicht prüfbar (der Punkt trägt keinen Wert, `metric_format.py:318-334`); geprüft wird nur, dass ein Punkt dort steht. Stundenwerte stammen aus der Live-Reihe und werden nur auf Form und Struktur, nicht auf den Wert geprüft; die Kopfzeilenwerte des Test-Alarms (`[TEST]`, 1,2 mal Schwelle) sind deterministisch.
- **Befund (Hinweis):** Die Alarm-Form folgt der E-Mail-Zelle der Tabelle `placements` je Metrik (`_alert_format_modes`, `notification_service.py:672-701`), nicht einer Morgen- oder Abend-Stelle; die Erstfassung dieser Spec nahm „Morgen vor Abend“ an, die Messung im Fix-Loop hat das widerlegt. Der Prüfer bildet das heutige Produktverhalten nach.
- **Bekannte Abweichung:** Der Orte-Alarm zeigt heute immer Roh ohne Punkt; #3260 AC-2.3 verlangt künftig Roh oder Einfach. Der Prüfer prüft das heutige Verhalten (AC-6) und wird bei Lieferung von AC-2.3 umgestellt.
- Der Prüfer prüft nur die E-Mail; Telegram, SMS und Premium-SMS sind nicht Teil dieser Scheibe. Radar- und Warn-Mail gegen die Einstellung folgt in S4 (#3628).
- Kein Staging-Sendeweg in dieser Scheibe (S2, #3626); die Fixtures beweisen den Prüfer, den Nachweis an echt zugestellter Mail liefert S2.
- Das Renderer-Gate akzeptiert für Alarm-Renderer weiter einen Radar-Nachweis (S3, #3627).
- Dieser Prüfer kannte zunächst nur den Ampel-Aufbau; Schwellen-Ereignisse (Test-Alarm #3441, Regeln mit Schwelle) lehnte er ab. Behoben mit dem Schwellen-Zweig (#3691, Paket #3692): `docs/specs/modules/fix_3691_deviation_pruefer_schwellen_aufbau.md`.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue; setzt ADR-0127 (Nr. 4/5, Soll von Hand) und ADR-0106 (Ampel-Grenzen) um.
- **Rationale:** Der Prüfer vergleicht gegen eine handgeschriebene Soll-Tabelle ohne Produktimport; keine Entscheidungsfläche ändert sich.

## Changelog

- 2026-12-02: Schwellen-Aufbau ergänzt (Einzel-Karte, Mehrfach über/unter, Orts-Präfix, Mischmail) in `.claude/hooks/_deviation_schwelle.py`, Gate-Testmails mit Schwellen-Variante; Spec `docs/specs/modules/fix_3691_deviation_pruefer_schwellen_aufbau.md` (#3691, #3692).
- 2026-12-01: Fix-Loop 3 (Adversary BROKEN, F019 bis F021): Absender-/DKIM-Prüfung im echten Postfach-Weg nur bei fehlendem `vertrauen` aus der Konfiguration (wie Radar), am Hauptlauf getestet; Trip ohne `report_config` ist keine offene Alarmquelle (Vorfilter des Versandpfads). LoC nach Messung (F018, Begründung zu Estimated Scope): Hook 628 Zeilen, davon 83 leer, 19 Kommentar, 49 Docstrings, 477 Code; davon Handtabellen 85 (Grenzen 7 Vorlagen 30, Labels DE/EN mit Altkürzeln 12, Aktivierung Trip/Orte 14, Ladepfad-Standard 7, Muster und Formnamen 22). Der Rest kommt aus den Adversary-Runden: Form-Regel nach Versandpfad (F004/F013/F017), Ereignis-Menge nach Ampel-Alarmfähigkeit und Alarmquelle (F011/F020), Abgleich HTML/Text/Kopfzählung (F001/F016), Postfach-Weg mit Absender- und Alterprüfung (AC-8, F019). Keine Prüfung weggelassen.
- 2026-12-01: Fix-Loop 2 (Adversary BROKEN, F011): Ereignis-Menge folgt der Ampel-Alarmfähigkeit statt `alert_rules`; Gewitter-Form, Lade-Standard, unbekannter Modus und Zahlentrenner nach Messung ergänzt.
- 2026-12-01: Fix-Loop 1 (Adversary BROKEN): Form-Regel und Profil-Rückfall nach Messung am Versandpfad berichtigt; zusätzlich Abgleich HTML/Text und Kopfzählung (F001).
- 2026-11-30: Erstfassung (Workflow feat-3585-alarm-mail-soll, Issue #3625, Epic #3585).
