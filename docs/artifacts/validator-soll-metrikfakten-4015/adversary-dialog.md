# Adversary Dialog — validator-soll-metrikfakten-4015
Spec: docs/specs/fast/validator-soll-metrikfakten-4015.md
Datum: 2026-12-26 07:50

## Checkliste
- [x] **AC-1:** Given die beiden Prüfer `_soll_aus_konfiguration.py` und `email_spec_validator.py`, When der Katalog-Scan (`scanne_validatoren`) über `.claude/hooks/` läuft, Then meldet er für `email_spec_validator.py` keinen und für `_soll_aus_konfiguration.py` höchstens die 11 `services.*`-Funde der Konfig-Auflösung, und die Ratsche ist mit Ausnahmeliste und Höchststand 344 grün. — Beleg: Ratsche gruen mit HOECHSTSTAND 344
- [x] **AC-2:** Given das neue Handregister, When der Drift-Wächter es mit dem Produkt vergleicht, Then ist er grün; When in einer Kopie des Handregisters ein Wert (z. B. ein Spaltenkürzel, eine Ampelgrenze, die Folge zweier Vergleichszeilen oder eine Ampel-Farbe) verfälscht wird, Then wird der Wächter rot und nennt den abweichenden Eintrag. — Beleg: acht Register-Verfaelschungen, Drift-Waechter jeweils rot mit Nennung
- [x] **AC-3:** Given eine Katalogänderung im Produkt (simuliert: Produktwert verfälscht, Handregister unverändert), When der Prüfer sein Soll bildet, Then bleibt das Soll beim Handwert und der Drift-Wächter schlägt an – das Soll wandert nicht mehr mit dem Produkt mit. — Beleg: Pruefertests 11 rot, weil das Soll beim Handwert bleibt
- [x] **AC-4:** Given die bestehenden Tests der beiden Prüfer (Soll aus Konfiguration, Übersichts-Prüfungen, Ampelfarbe, Orte-Standardzeilen), When sie nach dem Umbau laufen, Then sind sie unverändert grün – das Prüfverhalten ist gleich geblieben. — Beleg: 142 passed
- [ ] **AC-5 (nachgelagert):** Given eine echt zugestellte Staging-Mail (Orte-Mail und Trip-Briefing), When `email_spec_validator.py` bzw. `briefing_mail_validator.py` nach dem Umbau dagegen laufen, Then bestehen sie wie vorher (Exit 0). — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:**
AC1-Beweis: Ratsche gruen mit HOECHSTSTAND 344; Ausnahmeliste VALIDATOR_IMPORT 25 auf 11, Eintrag email_spec_validator entfaellt. Verbleibend nur services-Importe und app.loader._DERIVED_METRIC_RULES, kein app.metric_catalog oder output-Import mehr, auch nicht lokal. Mutation: Produktimport wieder eingebaut (Modulebene und lokal in Funktion) gibt Ratsche 6 rot.
AC2-Beweis: acht Register-Verfaelschungen, Drift-Waechter jeweils rot mit Nennung: col_label Temp zu Tmp, PRIMAER_PLAETZE 5 zu 6, Ampelgrenze alpen-trekking temperature, Vergleichszeilen Folge getauscht (Position 0), letzte Zeile min zu max (Position 24), Pillen-Folge (Position 6), Toenung green, Ampelpunkt red. Originale per cmp identisch.
AC3-Beweis: Produktwert col_label Temp zu Tmp in src/app/metric_catalog.py verfaelscht: Drift-Waechter rot, Pruefertests 11 rot, weil das Soll beim Handwert bleibt und die Produktmail abweicht. Original identisch.
**Implementierer:**

### Runde 2
**Adversary:**
AC4-Beweis: 142 passed (ampelfarbe_orte, 3273_trip_grundauswahl, compare_mail_validator_column_order); 197 passed mit validator_server, zweisprachig, overview_plausibility, empty_metric_selection, single_name_form, hygiene_gate_path_harvest, Drift, Ratsche, kanal_parser_register_drift.
Wirkort: Pruefer entkernt (stunden-waehlbar leer) gibt 9 rot; Register col_label verfaelscht gibt 19 Pruefertests rot, die Pruefer lesen das Register wirklich.
F001 LOW: Register-Werte TOENUNG, Folge VERGLEICH_ZEILEN, PRIMAER_PLAETZE verfaelscht lassen Pruefertests gruen, nur der Drift-Waechter faengt sie; tragfaehig, kein Blocker.
AC5 nachgelagert, nicht Teil dieser Pruefung.
**Implementierer:** keine Rueckmeldung noetig.

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict

Finding:
  ID: F001
  Severity: LOW
  Category: edge_case
  Code reference: .claude/hooks/_soll_aus_konfiguration.py:1459
  Description: ampel_farbe liest _sr.TOENUNG, orte_standardzeilen die Folge VERGLEICH_ZEILEN (Z. 1051), PRIMAER_PLAETZE Z. 100; Verfaelschung laesst Pruefertests gruen, nur der Drift-Waechter faengt sie.
  Spec requirement: AC-2 — Drift-Waechter wird rot und nennt den Eintrag
  Conflict: kein Widerspruch zur Spec; nur fehlende Wirkungstests im Pruefer
  Remediation: optional Pruefertest mit fester Folge

Confirmation:
  AC: AC-1
  Code reference: .claude/hooks/email_spec_validator.py:595
  Evidence: Metrik-Fakten nur ueber _soll_register; Ratsche 344 gruen, Importmutation rot.
  Status: CONFIRMED

Confirmation:
  AC: AC-2
  Code reference: .claude/hooks/_soll_register.py:368
  Evidence: acht Register-Verfaelschungen, Waechter jeweils rot mit Nennung.
  Status: CONFIRMED

Confirmation:
  AC: AC-3
  Code reference: .claude/hooks/_soll_aus_konfiguration.py:97
  Evidence: Produktwert verfaelscht, Soll bleibt beim Handwert, Waechter rot.
  Status: CONFIRMED

Confirmation:
  AC: AC-4
  Code reference: .claude/hooks/_soll_aus_konfiguration.py:1051
  Evidence: 142 und 197 Tests gruen.
  Status: CONFIRMED

VERDICT: VERIFIED

## Klarstellungen

- Tech-Lead (2026-12-26): Spec-Punkt „Texte weiter über den Sprachkatalog (`i18n.t`)“ — für Metrik-Bezeichnungen und Aggregations-Wörter gibt es im Sprachkatalog keine Schlüssel; das Produkt führt sie selbst als `label_de`/`label_en` bzw. `_AGGREGATION_LABELS_DE/EN`. Da `src/` außerhalb des Scopes ist, führt das Handregister sie als de/en-Paare mit Sprachauswahl und Rückfall wie im Produkt (kein einsprachig deutsches Literal); der Drift-Wächter sichert beide Sprachen gegen das Produkt ab.
- AC-5 ist nachgelagert (nach Deploy per `workflow.py nachweis`), nicht Teil dieser Prüfung.

## Geprüfte Dateien

- sha256:97f6eac6e15438eecff2aae9ef54b05aa44544a9c69a0901fe51fad1066ea93b  .claude/hooks/_soll_aus_konfiguration.py
- sha256:506119fba81c80c6b314cabfd29e7edfae3e0636459f69dbb21d37d62159527c  .claude/hooks/_soll_register.py
- sha256:ff5f583f7b97e1175c426f6ebaceb5e84dedef0aa2943126c848bd7acba0e9b8  .claude/hooks/email_spec_validator.py

## Prüfbasis

- base: 7b34131e97a1c3857889a4a82a3b2762eaeb5050
- blob:4543f88aab5d8f660c78e259b921893273ce29c3  .claude/hooks/_soll_aus_konfiguration.py
- blob:c538a268272cd55c5d6ac071b6b087a8d20e02dc  .claude/hooks/_soll_register.py
- blob:9de565f098fd53c17ecf840b3282f0183750ca13  .claude/hooks/email_spec_validator.py
- fp:927cedca59ad955c8cb5888a29b3bed1d182dc9e8d14ee9377a00290b8caf211  .claude/hooks/_soll_aus_konfiguration.py
- fp:be996e35570801410a9aa36a3f31ef4f6fc8b1525dee0f856f5723ba9b060c74  .claude/hooks/_soll_register.py
- fp:f35d3bb5c734a85efca18f56cf4408c4ac99bba768c9493a1feb43183bd6f827  .claude/hooks/email_spec_validator.py
