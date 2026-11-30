---
entity_id: feat_3572_kanal_pruefung_vergleich
type: feature
created: 2026-11-30
updated: 2026-11-30
status: draft
version: "1.0"
issue: 3572
epic: 3090
parent: 3047
workflow: feat-3572-kanal-pruefung-vergleich
tags: [validator, sms, premium-sms, orte, vergleich, staging, mitschrift]
---

# Kanal-Prüfung S2: SMS- und Premium-SMS-Prüfung für den Orts-Vergleich

## Approval

- [ ] Approved

## Purpose

S1 (#3571) prüft SMS und Premium-SMS des Trips gegen die gespeicherte Konfiguration. Für den Orts-Vergleich fehlt die Prüfung noch, obwohl dessen Kurznachricht eigene Regeln hat: Ortsnummern `O1 … O2 n/a …`, eigene Auswahl aus der SMS-Spalte, Kürzung erst gleichmäßig über alle Orte, dann ganze Orte (` +k Orte`), amtliche Warnungen zuletzt. Diese Scheibe (S2 von Epic #3090) erweitert Validator und Staging-Werkzeug auf den Orts-Vergleich. Produktcode ändert sich nicht. Wolken stehen in der Orte-SMS als Zahl (PO-Entscheidung E2 vom 2026-11-21, #3260; AC-4).

## Source

- **File:** `.claude/hooks/kanal_validator.py`, `.claude/hooks/_kanal_parser.py`, `.claude/hooks/_soll_aus_konfiguration.py`, `.claude/tools/staging_kanal_pruefen.py` (alle geändert)
- **Identifier:** `orte_teile(text)`, `orte_sms_soll(preset)`, `pruefe_orte(...)`, `main()` (Validator mit `--kontext`), `fuehre_lauf(...)` (Werkzeug mit `--kontext`)

> Schicht: Prüfwerkzeuge unter `.claude/` (Hooks und Tools). Kein Produkteingriff (kein `src/`, `api/`, `internal/`, `frontend/`).

> Querschnitt: **Trip/Orte-Pendant** ist hier die Prüfung selbst; Trip-Pfad und Orte-Pfad teilen `sms_tokens`, `pruefe_struktur` und die Einheiten-Ableitung (`_sms_einheiten`). **Mandantentrennung:** Mitschrift-Einträge werden nur für den Wegwerf-Nutzer gelesen (S1); Orte, Preset und Trip gehören diesem einen Nutzer. **Kanäle:** SMS und Premium-SMS werden geprüft; E-Mail besteht bereits, Telegram folgt in S3/S4.

## Estimated Scope

- **LoC:** ca. 490 Code und Doku, ca. 490 Tests
- **Files:** 9
- **Effort:** high

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| S1 `feat_3571_kanal_pruefung_s1` | spec | Mitschrift Staging, Validator-Gerüst, Werkzeug, Trip-Prüfung (bleibt unverändert grün) |
| `.claude/hooks/_soll_aus_konfiguration.py` | module | Soll nur aus rohem Preset-JSON und statischem Register |
| `.claude/hooks/_kanal_parser.py` | module | Zerlegung des Textes; Trip-Pfad bit-identisch |
| `.claude/hooks/_validator_log.py` | module | YAML-Log `*_kanal_validation.yaml` |
| `.claude/tools/staging_mail_pruefen.py` | tool | Vorbild und Helfer für Orte und Preset (`baue_orte`, `baue_preset`, anlegen, lesen, löschen) |
| `api/routers/briefings_send.py` | endpoint | `POST /api/briefings/{id}/send?kind=vergleich&channel=sms\|premium_sms` |
| `docs/reference/sms_format.md` §5b, §6 | doc | Soll-Regeln Orte-SMS und Orts-Überlauf |
| `docs/reference/premium_sms_format.md` §1 | doc | Premium: Grenze 153 |
| ADR-0125, ADR-0124 Nr. 8, ADR-0131 | ADR | Orte-SMS als Token-Zeile; Premium ohne eigene Auswahl; Grenze 153 |
| ADR-0127 | ADR | Spiegel-Test-Verbot: Soll nie aus Produkt-Resolver oder Renderer |

## Implementation Details

**Soll (`orte_sms_soll`).** Aus rohem `display_config.placements.rows` des Presets, Spalte `sms`: eine Zeile ist gewählt, wenn `places.sms is not False` und ihre Metrik in der Grundauswahl `active_metrics` steht. Orte-Zeilen sind Katalog-Paare (Metrik, Aggregation), z. B. `temperature` gibt `D`/`L`, `wind_chill` gibt `FD`/`FL`. Ohne `rows` gilt die Grundauswahl-Tabelle. Bei nie eingestelltem Preset gilt die Vergleichstabelle der Mail in Registerfolge `D W R PR TH SU CT UV VS SD NS L G …`, `L` im Bereich von `D`. Die SMS-Auswahl hängt nicht am E-Mail-Schalter (kein `email_an`-Koppeln; Produkt koppelt nur hourly und outlook). Für Orte entfallen immer `N`, `FN`, `TH+:`, `TF`; Wintersport ohne Wert entfällt. Wolken (`CT`, `CL`, `CM`, `CH`) stehen in der Orte-SMS **immer als Zahl** (`CT84@16`), unabhängig von jedem gespeicherten Format: PO-Entscheidung E2 vom 2026-11-21 (#3260, „Bewölkung in SMS und Premium-SMS: beide als Zahl, keine Wahl in der SMS“), am 2026-11-30 vom PO bestätigt. Eine Stufe (`CT:SCT@13`, CLR/FEW/SCT/BKN/OVC) in einer Orte-SMS ist ein Verstoß. Der Orte-Renderer erfüllt das heute schon. Die Trip-SMS zeigt heute noch Stufen; ihre Umstellung ist #3260 Schritt 5 und nicht Teil dieser Scheibe, der Trip-Pfad des Validators bleibt hier unverändert. Das Einheiten-Format entspricht dem von `sms_soll`; die gemeinsame Ableitung wird als `_sms_einheiten` aus `sms_soll` herausgezogen.

**Zerlegung (`orte_teile`).** Text wird in Ortsteile `O{n} …` zerlegt, mit `O{n} n/a` für Orte ohne Daten, optionalem ` +k Orte` und einem `X?` genau einmal am Ende. Je Ortsteil läuft `sms_tokens` mit Kopf `O{n}`. Der Trip-Pfad (Kopf `E3`, `GR221 km0-11`) bleibt bit-identisch.

**Prüfung (`pruefe_orte`).** Je Ortsteil `pruefe_struktur` ohne Platznot-Prüfung; global:
- Ortsnummern aufsteigend, höchstens so viele wie Orte im Preset, nie umnummeriert; ohne `+k` lückenlos.
- Kürzung Stufe 1: alle gezeigten Orte mit Daten tragen gleich viele Listenzeilen (Ausnahme nur optionale Wintersport-Zeilen), Zeilen fallen vom Listenende, nur bei Platznot. Ein Verstoß liegt vor, wenn eine Zeile mehr je Ort sicher noch gepasst hätte.
- Stufe 2: `+k Orte` mit k gleich Zahl der nicht gezeigten Orte; alle gezeigten Orte tragen genau eine Zeile; entfallene Nummern sind größer als jede gezeigte Nummer eines Orts ohne Warnung; Orte mit `!`-Block bleiben.
- Stufe 3: null Listenzeilen nur, wenn nur ein Ort oder nur gewarnte Orte gezeigt werden.
- `+k Orte` und jede Kurzform bleiben unübersetzt, auch im englischen Konto.
- `X?` genau einmal am Ende (hinter `+k Orte`), nie weggekürzt. Länge SMS höchstens 160, Premium höchstens 153. Ein Text, der auf `...` endet, ist ein Verstoß.

**Premium (Orte).** Keine Neukürzung aus dem SMS-Text (der Renderer rechnet bei 153 aus vollen Daten neu, Trip-`kuerze` gilt nicht). Die Orte-Regeln laufen mit Grenze 153; Premium-Ortsnummern sind Teilmenge der SMS-Ortsnummern. Hat die SMS höchstens 153 Zeichen, sind beide strukturgleich (Orte, Kürzel, Form); abweichende Werte sind nur ein Hinweis.

**Validator-CLI.** `--kontext auto|trip|orte`; `auto` erkennt Orte an `location_ids` oder `kind` in der Konfiguration. Exit 0 bestanden, 1 Verstoß, 2 Lade- oder Argumentfehler; YAML-Log wie S1.

**Werkzeug (`staging_kanal_pruefen.py`).** `--kontext trip|orte|beide` (Standard `beide`), EIN Wegwerf-Nutzer für Trip und Orte (Staging-Limit 5 Registrierungen). Orte-Läufe mit 3 Orten (Kürzung Stufe 1) und 8 Orten (Stufe 2, `+k Orte`), Testversand mit `kind=vergleich`. Aufräumen von Orten, Preset, Trip, Nutzer und privaten Dateien im `finally`, auch im Fehlerfall. Warn-Regeln, die live nicht vorkommen (selten amtliche Warnungen auf Staging), werden als „nicht vorgekommen" ausgewiesen, nie als bestanden; sie sind nur in der Kern-Schicht mit fixierten Texten belegt.

**Doku.** `sms_format.md` §5b wird präzisiert: Wolken in der Orte-SMS stehen immer als Zahl (`CT84@16`, E2 #3260), ein gespeichertes Format wirkt in der SMS nicht. `mail_validators.md` und `e2e-verify.md` nennen die Orte-Prüfung.

## Expected Behavior

- **Input:** gespeichertes Preset-JSON des Wegwerf-Nutzers, Mitschrift-Einträge der ausgelösten Orte-SMS und Orte-Premium-SMS.
- **Output:** Exit 0/1/2 mit lesbarer Meldung, die Ort und Zeile nennt, und YAML-Log.
- **Side effects:** Live-Lauf legt Wegwerf-Nutzer, Orte, Preset und Trip an und entfernt sie wieder.

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `.claude/hooks/_kanal_parser.py` | MODIFY | `orte_teile(text)`; `sms_tokens` unverändert (+45) |
| `.claude/hooks/_soll_aus_konfiguration.py` | MODIFY | `orte_sms_soll(preset)`, `_sms_einheiten` extrahiert (+90) |
| `.claude/hooks/kanal_validator.py` | MODIFY | `--kontext`, `pruefe_orte`, Premium-Orte (+200) |
| `.claude/tools/staging_kanal_pruefen.py` | MODIFY | Orte-Lauf, `--kontext`, Aufräumen (+120) |
| `docs/reference/mail_validators.md` | MODIFY | Orte-Prüfung dokumentieren |
| `.claude/commands/e2e-verify.md` | MODIFY | Orte-SMS als abgedeckt |
| `docs/reference/sms_format.md` | MODIFY | §5b Wolken in der Orte-SMS immer als Zahl (zusammen +35) |
| `tests/tdd/test_3572_kanal_validator_orte.py` | CREATE | Kern-Tests Validator (~330) |
| `tests/tdd/test_3572_staging_kanal_pruefen_orte.py` | CREATE | Kern-Tests Werkzeug (~160) |

### Estimated Changes

- Files: 9
- LoC: +490 Code und Doku, +490 Tests

## Out of Scope

- Telegram-Prüfung (S3 #3573, S4 #3574).
- Prüfung von Wetterwerten (Soll prüft Struktur, nicht Zahlen).
- Jede Änderung an Produktcode unter `src/`.
- Umstellung der Trip-SMS-Wolken auf Zahl (#3260 Schritt 5).

## Test Plan

### Automated Tests (TDD RED, Kern-Schicht, ohne Netz, ohne Mock-Theater)

Fixierte Beispieltexte und rohe Preset-JSONs; das Werkzeug läuft mit injizierten Rändern (`api`, `mitschrift_leser`, `validator_runner`) wie `tests/tdd/test_3571_staging_kanal_pruefen.py`.

- [ ] Soll: GIVEN Preset mit `rows` (Spalte `sms`, einzelne Zeilen `places.sms` falsch, Metrik nicht in `active_metrics`) WHEN `orte_sms_soll` THEN Auswahl und Folge wie gesetzt; ohne `rows` Grundauswahl; nie eingestellt Registerfolge mit `L` bei `D`.
- [ ] Soll: GIVEN E-Mail-Schalter aus, SMS an WHEN Soll THEN Zeile ist in der SMS-Auswahl.
- [ ] Soll: GIVEN Orte WHEN Soll THEN `N`, `FN`, `TH+:`, `TF` nie enthalten; Wolken immer als Zahl (E2).
- [ ] Renderer (Wächter): GIVEN Orte-Abo mit Wolken in der SMS-Liste, mit und ohne gespeichertes Format Einfach WHEN die Orte-SMS gerendert wird THEN steht die Wolke als Zahl (`CT70@13`), nie als Stufe.
- [ ] Parser: GIVEN `O1 … O2 n/a O3 … +2 Orte X?` WHEN `orte_teile` THEN Teile, `n/a`, k und `X?` erkannt; Trip-Texte (`E3 …`, `GR221 km0-11`) zerlegen wie vor S2.
- [ ] Validator: gültige Orte-SMS je Stufe (alle Orte, Stufe 1, Stufe 2, Stufe 3) Exit 0; je Verstoß (Auswahl, Folge, Wolken-Stufe statt Zahl, Ortsnummer umnummeriert oder absteigend, Lücke ohne `+k`, falsches k, ungleiche Zeilenzahl, mehr als eine Zeile mit `+k`, gewarnter Ort entfallen, ungewarnter Ort mit größerer Nummer vor gewarntem gestrichen, `X?` doppelt oder nicht am Ende, `+3 locations`, Länge 161, `...`-Ende, Kürzung trotz Platz) Exit 1 mit Meldung.
- [ ] Premium: Orte-Premium bei 153 bestanden, bei 154 Exit 1, Nummern nicht in SMS Exit 1, strukturgleich bei SMS höchstens 153, Wertabweichung nur Hinweis.
- [ ] Validator: `--kontext auto` erkennt Orte und Trip; kaputte Konfiguration und fehlende Argumente Exit 2; Log vorhanden.
- [ ] Regression: alle S1-Tests (`tests/tdd/test_3571_*`, Orakel-Tests) bleiben grün.
- [ ] Werkzeug: GIVEN injizierte Ränder WHEN `--kontext beide` THEN ein Nutzer, Trip- und Orte-Lauf (3 und 8 Orte), `kind=vergleich`, Aufräumen auch bei Fehler in jedem Schritt; nicht vorgekommene Warn-Regeln als „nicht vorgekommen".
- [ ] Mutationsgegenprobe: je Regel eine Verfälschung per String-Ersetzung, jede wird von mindestens einem Test gefangen.

### Live-E2E (nur in /e2e-verify)

- [ ] `staging_kanal_pruefen.py --kontext beide` gegen Staging für SMS und Premium-SMS, Exit 0, Aufräumen verifiziert.

## Acceptance Criteria

- **AC-1:** Given ein Orts-Vergleich-Preset mit gespeicherter SMS-Spalte (`placements.rows`) / When der Validator das Soll bildet / Then besteht es genau aus den Zeilen mit `places.sms` nicht falsch, die in der Grundauswahl `active_metrics` stehen, in der Folge der Tabelle, abgeleitet nur aus rohem JSON und statischem Register, nie aus Produkt-Resolver oder Renderer.
  - Test: Presets mit abgewählten, umsortierten und nicht aktiven Zeilen; Soll entspricht der Tabelle.

- **AC-2:** Given ein Preset ohne `rows` oder nie eingestellt / When das Soll gebildet wird / Then gilt ohne `rows` die Grundauswahl-Tabelle und bei nie eingestellt die Vergleichstabelle der Mail in Registerfolge `D W R PR TH SU CT UV VS SD NS L G …` mit `L` im Bereich von `D`.
  - Test: zwei rohe Preset-JSONs; Folge und Bereich `D`/`L` wie beschrieben.

- **AC-3:** Given Orte und beliebige Auswahl / When die Orte-SMS geprüft wird / Then entfallen `N`, `FN`, `TH+:` und `TF` in jedem Ortsteil, Wintersport ohne Wert entfällt (nie `SD?`), und ein solches Kürzel im Text ist ein Verstoß.
  - Test: Fassung mit `N12` oder `SD?` im Ortsteil, Exit 1 mit Zeilenname.

- **AC-4:** Given ein Orts-Vergleich mit Wolken in der SMS-Liste (mit oder ohne gespeichertes Format) / When die Orte-SMS gerendert und geprüft wird / Then steht die Wolke als Zahl (`CT84@16`, PO-Entscheidung E2 #3260, keine Wahl in der SMS), der Validator meldet eine Stufe (`CT:SCT@13`) als Verstoß, und `sms_format.md` §5b sagt das ausdrücklich.
  - Test: Orte-Text mit `CT84@16` Exit 0, mit `CT:SCT@13` Exit 1; Renderer-Wächter: Orte-SMS zeigt auch bei Format Einfach die Zahl; Trip-Text bleibt unverändert bestanden.

- **AC-5:** Given ein Preset mit E-Mail-Schalter aus für eine Zeile und SMS an / When die Orte-SMS geprüft wird / Then verlangt der Validator die Zeile in der SMS, die SMS-Auswahl hängt nicht am E-Mail-Schalter.
  - Test: SMS ohne die Zeile ergibt Exit 1; mit Zeile Exit 0.

- **AC-6:** Given ein Orte-Text wie `O1 … O2 n/a O3 … +k Orte` / When der Validator ihn zerlegt / Then erkennt er Ortsteile, `n/a`, `+k Orte` und `X?`, ohne Orte-Kopfwörter als unbekannt zu melden; Trip-Texte (Kopf `E3`, `GR221 km0-11`) und alle S1-Tests bleiben unverändert grün.
  - Test: Zerlegung der Beispiele aus `sms_format.md` §5b; S1-Testdateien laufen grün.

- **AC-7:** Given eine Orte-SMS / When geprüft wird / Then sind die Ortsnummern aufsteigend, nicht größer als die Zahl der Orte im Preset und nie umnummeriert; ohne `+k Orte` fehlt keine Nummer.
  - Test: Fassungen mit absteigender, zu hoher, umnummerierter Nummer und Lücke ohne `+k`; je Exit 1.

- **AC-8:** Given eine zu lange Orte-SMS mit mehreren Orten / When die Kürzung Stufe 1 geprüft wird / Then tragen alle gezeigten Orte mit Daten gleich viele Listenzeilen (Ausnahme nur optionale Wintersport-Zeilen), Zeilen fallen nur vom Listenende und nur bei Platznot; es ist ein Verstoß, wenn sicher noch Platz war.
  - Test: gültige Stufe-1-Fassung Exit 0; ungleiche Zeilenzahl, Kürzung von der Mitte und Kürzung trotz freiem Platz je Exit 1.

- **AC-9:** Given eine Orte-SMS mit `+k Orte` / When Stufe 2 und 3 geprüft werden / Then ist k die Zahl der nicht gezeigten Orte, jeder gezeigte Ort trägt genau eine Zeile, entfallene Nummern sind größer als jede gezeigte Nummer eines Orts ohne Warnung, Orte mit `!`-Block bleiben, und null Zeilen sind nur zulässig, wenn nur ein Ort oder nur gewarnte Orte gezeigt werden.
  - Test: gültige Fassungen Exit 0; falsches k, zwei Zeilen, gestrichener gewarnter Ort, null Zeilen ohne Stufe 3 je Exit 1.

- **AC-10:** Given ein deutsches und ein englisches Konto mit gleicher Konfiguration / When die Orte-SMS geprüft wird / Then bleiben ` +k Orte` und jede Kurzform unübersetzt und in beiden Konten gleich; eine Übersetzung (`+3 locations`) ist ein Verstoß.
  - Test: gleicher Text für DE und EN Exit 0; `+3 locations` Exit 1.

- **AC-11:** Given eine Orte-SMS mit Warndienst-Ausfall / When geprüft wird / Then steht `X?` genau einmal am Ende, hinter `+k Orte`, und fällt nie weg; die Länge ist höchstens 160 (Premium höchstens 153), und ein Text mit `...` am Ende ist ein Verstoß.
  - Test: `X?` doppelt, mitten im Text, fehlend, Länge 161 und `...`-Ende je Exit 1.

- **AC-12:** Given eine Orte-Premium-SMS zu einer Orte-SMS / When der Validator mit `--kanal premium_sms` läuft / Then wendet er die Orte-Regeln mit Grenze 153 an, rechnet nicht aus dem SMS-Text neu, verlangt Premium-Ortsnummern als Teilmenge der SMS-Ortsnummern und bei SMS höchstens 153 gleiche Struktur (Orte, Kürzel, Form); abweichende Werte sind nur ein Hinweis.
  - Test: Premium 153 Exit 0, 154 Exit 1, fremde Nummer Exit 1, Strukturabweichung Exit 1, reine Wertabweichung Exit 0 mit Hinweis.

- **AC-13:** Given Validator-Aufrufe in beiden Kontexten / When `--kontext auto|trip|orte` gesetzt ist / Then erkennt `auto` Orte an `location_ids` oder `kind` und sonst den Trip; unlesbare Konfiguration oder fehlende Argumente enden mit Exit 2, Verstoß mit Exit 1, Bestehen mit Exit 0, und jeder Lauf schreibt das YAML-Log wie in S1.
  - Test: Orte-Preset und Trip-Konfiguration je mit `auto`; kaputtes JSON Exit 2; Log vorhanden.

- **AC-14:** Given das Werkzeug `staging_kanal_pruefen.py` / When es mit `--kontext trip|orte|beide` (Standard `beide`) läuft / Then nutzt es einen einzigen Wegwerf-Nutzer, legt für Orte Preset mit 3 Orten (Kürzung Stufe 1) und mit 8 Orten (Stufe 2, `+k Orte`) an, löst den Testversand mit `kind=vergleich` aus, validiert SMS und Premium-SMS, und löscht Orte, Preset, Trip, Nutzer und private Dateien im finally auch bei Fehlern; im Live-Lauf nicht vorgekommene Warn-Regeln erscheinen als „nicht vorgekommen", nie als bestanden.
  - Test: Kern-Test mit injizierten Rändern (Aufräumen nach erzwungenem Fehler, nur ein Nutzer, Ausweis „nicht vorgekommen"); Live-Lauf in /e2e-verify Exit 0.

## Definition of Done

- Alle ACs durch Kern-Tests belegt (ohne Netz, ohne Mock-Theater), S1-Tests und Orakel-Tests grün.
- Adversary-Prüfung mit Mutationsgegenprobe ohne offenes Finding.
- Live-Lauf `--kontext beide` gegen Staging, Exit 0; Wegwerf-Nutzer danach entfernt.
- Doku in `sms_format.md` §5b, `mail_validators.md` und `e2e-verify.md` angeglichen.

## Known Limitations

- Amtliche Warnungen kommen auf Staging selten vor; ihre Regeln sind nur in der Kern-Schicht mit fixierten Texten belegt, der Live-Lauf weist sie als „nicht vorgekommen" aus.
- Wetterwerte werden nicht geprüft, nur Struktur.
- Abruf-Quote bei 8 Orten auf Staging und Kombinierbarkeit der Api-Klassen von Mail- und Kanal-Werkzeug werden in der Umsetzung gemessen.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Reines Prüfwerkzeug nach bestehenden Entscheidungen (ADR-0125 Orte-SMS, ADR-0124 Nr. 8, ADR-0131, ADR-0127); Wolken als Zahl folgt der PO-Entscheidung E2 (#3260, 2026-11-21); kein Produkteingriff.

## Changelog

- 2026-11-30: Initial spec created (S2 von Epic #3090)
- 2026-11-30: AC-4 korrigiert. Die erste Fassung wollte die Orte-Wolken auf Stufen (`CT:SCT`) umstellen und übersah die PO-Entscheidung E2 (#3260, 2026-11-21: Wolken in jeder SMS als Zahl). Der PO hat E2 am 2026-11-30 bestätigt („SCT habe ich abgeschafft“). Renderer-Eingriff entfällt; Orte-Validator verlangt die Zahl.
