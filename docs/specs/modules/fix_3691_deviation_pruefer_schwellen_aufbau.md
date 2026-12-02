---
entity_id: fix_3691_deviation_pruefer_schwellen_aufbau
type: bugfix
issue: 3691
epic: 3585
created: 2026-12-02
updated: 2026-12-02
status: draft
version: "1.1"
tags: [issue-3691, issue-3692, issue-3585, mail-validatoren, abweichungs-alarm, adr-0127, t6, schwellen-zweig]
workflow: fix-3691-deviation-pruefer-echtmail
---

# Abweichungs-Alarm-Prüfer kennt den Schwellen-Aufbau der echten Alarm-Mail

## Approval

- [ ] Approved

## Purpose

Der Prüfer `deviation_alert_mail_validator.py` (S1, #3625) kennt nur den Ampel-Aufbau der Alarm-Mail (Kopfzeile mit Farbwortpaar `grün → gelb`). Der Test-Alarm (#3441) erzeugt aber Schwellen-Ereignisse (Änderung gegen Alarm-Schwelle, ohne Ampel-Art); der Renderer stellt sie im langjährig spezifizierten Schwellen-Aufbau dar (Einzel-Karte, Mehrfach über/unter, Orts-Präfix). Deshalb lehnt der Prüfer die echt zugestellte Staging-Mail in allen vier Läufen (Trip/Vergleich, de/en) ab. Diese Spec erweitert den Prüfer um den Schwellen-Aufbau mit harten Kernprüfungen, damit der Staging-Prüfweg `--typ deviation` (#3626) mit Exit 0 endet, ohne dass der Prüfer lockerer wird. Der Renderer bleibt unverändert. Paket aus Issue #3691 und #3692: Prüfer-Erweiterung plus Gate-Testmails mit Schwellen-Variante in einem Durchlauf.

## Source

- **File:** `.claude/hooks/_deviation_schwelle.py` (neu), `.claude/hooks/deviation_alert_mail_validator.py` (Weiche), `scripts/send_gate_test_mails.py` (Schwellen-Variante)
- **Identifier:** neues Modul (Parser und Prüfungen für Schwellen-Ereignisse), `_html_ereignisse`, `_text_ereignisse`, `_pruefe`, `_kern` im Prüfer; Deviation-Block in `send_gate_test_mails.py` (Z. 576-700)
- Geprüfter Renderer (nur lesend, unverändert): `src/output/renderers/alert/render.py` (`_datablock_single` Z. 1439-1483, Mehrfach-Zweige Z. 1650-1686, `loc_prefix` Z. 1648), Beispiel-Änderungen aus `src/services/alert_test_service.py` (`AlertTestService.beispiel_aenderungen`, Schwellen-Regeln mit `|neu-alt| = 1,2 mal Schwelle`, #3462).
- Paket-Umfang: Issue #3691 und #3692 (Paket, PO-Regel: kleine verwandte Issues in einem Durchlauf). Gate-Testmails über den echten Versandpfad `NotificationService.send_deviation_alert` / `send_multi_location_deviation_alert`.
- Kontext und Analyse: `docs/context/fix-3691-deviation-pruefer-echtmail.md`. Vorgänger-Spec: `docs/specs/modules/feat_3585_s1_deviation_alert_validator.md`.

> Schicht: Werkzeug (`.claude/hooks/`, `scripts/`, `tests/`, `docs/`). Kein Produktcode in `api/`, `src/`, `internal/` oder `frontend/`. Der Renderer bleibt unverändert: sein Aufbau entspricht dem Soll (#1935/#1779 Einzel-Karten-Layout, #2793 D4 behält den Δ-Schwellen-Zweig), also ist der Prüfer zu eng, nicht der Renderer falsch. Das Renderer-Gate wird nicht ausgelöst.

> Querschnitt: Trip und Orts-Vergleich teilen den Mailtyp `deviation-alert` und den einen Prüfer (`--kontext trip|vergleich`); kein Pendant-Doppel. Mandantentrennung: der Prüfer liest nur die Konfiguration des einen übergebenen Nutzers; Zwei-Nutzer-Kreuzprüfung ist AC-6. Kanäle: nur die E-Mail wird geprüft; Telegram, SMS und Premium-SMS bleiben unverändert (Kanal-Parität des Inhalts bleibt Sache des Produkts, nicht dieses Prüfers).

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `.claude/hooks/_deviation_schwelle.py` | CREATE | Parser für Schwellen-Ereignisse (Einzel-Karte, Mehrfach über/unter, Orts-Präfix, Text `Kopf: Wert` am ersten `: `), Alarmfähigkeit, Urteils-, Pfeil-, Betrags- und Einheitenprüfung, Wortlaute DE/EN von Hand (kein Produktimport) |
| `.claude/hooks/deviation_alert_mail_validator.py` | MODIFY | kleine Weiche je Ereignis in `_html_ereignisse`, `_text_ereignisse`, `_pruefe`, `_kern`; `_regel_fehler`/`_ampel_fehler` nur für Ampel-Ereignisse |
| `tests/fixtures/mail/deviation_alert_schwelle_*.eml` und `.konfig.json` | CREATE | aus echter Renderer-Ausgabe der Test-Alarm-Änderungen, nur erfundene Seed-/Prüfkontonamen (öffentliches Repo): Trip-Einzel de/en, Trip-Mehrfach über und unter de, Vergleich mit Orts-Präfix de/en, Mischmail Ampel plus Schwelle |
| `tests/tdd/test_deviation_alert_validator_schwelle.py` | CREATE | Positivfälle, Mutationsproben, Ratsche, Zwei-Nutzer-Test |
| `docs/reference/mail_validators.md` | MODIFY | Abschnitt Abweichungs-Alarm um den Schwellen-Zweig ergänzen |
| `docs/specs/modules/feat_3585_s1_deviation_alert_validator.md` | MODIFY | Changelog und Known Limitations: Verweis auf diese Spec |
| `scripts/send_gate_test_mails.py` | MODIFY | Z. 576-700: zusätzlich Schwellen-Variante: Trip mit einem Schwellen-Ereignis aus `alert_rules`, Orts-Vergleich mit `metric_alert_levels`, über den echten Versandpfad `NotificationService.send_deviation_alert` / `send_multi_location_deviation_alert`; Ereignisse ohne Ampel-Art, Werte \|neu-alt\| = 1,2 mal Schwelle wie Test-Alarm #3441 (de und en) |
| `tests/fixtures/deviation_gate/{trip,vergleich}.json` bzw. `trip_schwelle.json`, `vergleich_schwelle.json` | MODIFY/CREATE | `alert_rules` bzw. `metric_alert_levels` ergänzen oder eigene Schwellen-Fixtures anlegen (Entscheidung im Bau, je nach Lesepfad des Skripts) |
| `tests/tdd/test_3626_deviation_gate_testmails.py` | MODIFY | bestehender Gate-Kern-Test (AC-9 aus #3626) um Schwellen-Mails und Gegenprobe erweitert |

### Out of Scope

- Jede Änderung am Renderer oder an `alert_test_service.py`.
- Telegram, SMS, Premium-SMS.

## Estimated Scope

- **Effort:** medium (Hook-/Gate-Code, Adversary mindestens zwei Runden)
- Files: 1 Modul neu, 1 Hook (Weiche), 2 Testdateien (1 neu, 1 erweitert), Gate-Skript, Fixtures (zählen nicht gegen die Grenze), 2 Doku-Dateien.
- LoC: Modul ca. +150, Weiche ca. +30, Tests ca. +250, Doku ca. +20; Gate-Skript ca. +80, Gate-Kern-Test ca. +60. Hook-Teil liegt unter der Grenze 250.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `.claude/hooks/deviation_alert_mail_validator.py` | module | Prüfer, bekommt die Weiche; Ampel-Zweig bleibt unverändert |
| `.claude/hooks/_mail_trust.py`, `_validator_log.py`, `_mail_lang.py` | module | unverändert weiterverwendet |
| `src/output/renderers/alert/render.py` | module | Quelle der Fixtures (nur lesend, unverändert) |
| `src/services/alert_test_service.py` | module | Quelle der Test-Alarm-Änderungen für die Fixtures (nur lesend) |
| `scripts/send_gate_test_mails.py`, `NotificationService` | script/module | Gate-Testmails über den echten Versandpfad (#3692) |
| `.claude/tools/staging_mail_pruefen.py` | tool | Staging-Prüfweg `--typ deviation` (#3626), Abschlussnachweis |
| `feat_3585_s1_deviation_alert_validator` | Spec | Muster, Kern, Ratsche AC-9 |
| `feat_3626_s2_deviation_staging_pruefweg` | Spec | Staging-Prüfweg; wartet auf dieses Issue (DoD) |
| `feat_1737_alarm_stundenzeilen`, ADR-0052, #1935/#1779, #2793 D4 | Spec/ADR/Issue | Mail-Soll des Schwellen-Aufbaus |
| ADR-0127 (T6) | ADR | Soll von Hand im Prüfer, kein Produktimport |
| #3691, #3692, #3626, #3585 | Issue | Befund, Paket-Partner, Wartender, Epic |

## Implementation Details

Entscheidung (Tech Lead): Variante V2, minimal parsen plus harte Kernprüfungen. Das neue Modul parst jedes Ereignis mit einem Muster je Aufbau; die Weiche im Prüfer entscheidet je Ereignis, ob das Ampel- oder das Schwellen-Muster trifft. Ein Ereignis, das keines der beiden trifft, bleibt Fehler „Kopfzeile ohne bekannte Metrik“; der Schwellen-Zweig ist nie ein Rückfall. Eine Mail darf Ampel- und Schwellen-Ereignisse mischen (`_h1`, Z. 1409).

**Aufbauformen (von Hand abgeschrieben, ADR-0127):**

- A) Einzel-Karte (Trip, ein Ereignis): `<Label> · <Einheit>` / `alt ↑|↓ neu`; `Änderung <Δ>` / `<Seite> Alarm-Schwelle <S> ✓|✗`; `Wo & wann` / `…`. Alle drei Zeilen sind Pflicht.
- B) Mehrfach über Schwelle: `[Ort · ]Label[ · wo] · Änderung Δ · Schwelle S` / `alt ↑|↓ neu [Einheit] <über>`.
- B') Mehrfach unter Schwelle: `[Ort · ]Label[ · wo] · unter Schwelle` / `alt → neu`.
- EN: `Change`, `Threshold`, `Where & when`, `below threshold`, `above`/`below`; die Seitenwörter werden aus `side_label` abgelesen und von Hand eingetragen.
- Text-Teil: `Kopf: Wert` je Zeile, getrennt am ersten `: ` (Uhrzeiten enthalten Doppelpunkte).

**Kernprüfungen (je Mutation Exit 1 mit benannter Stelle):**

1. Pfeil passt zur Richtung alt nach neu.
2. Änderungsbetrag Δ ist gleich |neu − alt|.
3. Urteil über/unter passt zu Δ gegen Schwelle (über genau dann, wenn Δ ≥ S); ✓/✗ in der Karte ist damit konsistent.
4. Einheit passt zur Metrik (Gewitter = Stufen, `%` am Schwellwert, km/h und mm nur im Wert, F4).
5. Orts-Präfix ist ein Ort der Konfiguration (nur Vergleich).
6. Die Einzel-Karte hat alle drei Zeilen.
7. Alarmfähigkeit: Trip: Metrik muss in den aktiven `alert_rules` stehen; ohne aktive Regel ist nur Böen erlaubt (Rückfall-Schwelle 50, `alert_test_service` Z. 189). Vergleich: Metrik in `metric_alert_levels` (sonst Standard-Levels) und aktiv laut `_orte_aktiv`.
8. Kopfzählung („N Werte über der Alarm-Schwelle“, `_ANZAHL_TEIL`/`_ANZAHL_ALLE`) stimmt mit den gefundenen Ereignissen überein.

**Soll von Hand (T6):** Das Modul importiert nichts aus `src/` oder Produktlisten; Wortlaute, Einheiten und Rückfall-Schwelle stehen als Handtabelle im Modul.

**Fixtures:** `.eml`-Dateien entstehen aus dem echten Renderer (Beispiel-Änderungen aus `AlertTestService.beispiel_aenderungen`, lokal erzeugt), nicht von Hand getippt; Verfälschungen im Test per String-Ersetzung auf der echten Mail. Namen: nur Seed-/Prüfkontonamen.

**Gate-Testmails (#3692, im Paket):** `send_gate_test_mails.py --only deviation` erzeugt zusätzlich zu den Ampel-Mails je eine Schwellen-Mail für Trip (ein Schwellen-Ereignis aus `alert_rules`) und Orts-Vergleich (`metric_alert_levels`), jeweils de und en, über den echten Versandpfad (`send_deviation_alert` bzw. `send_multi_location_deviation_alert`). Die Ereignisse tragen keine Ampel-Art; die Werte erfüllen |neu − alt| = 1,2 mal Schwelle wie der Test-Alarm (#3441). Der Kern-Test aus #3626 prüft sie mit dem erweiterten Prüfer; damit bleibt der Kern nicht grün, während die Staging-Mail den Schwellen-Zweig zeigt.

**Reihenfolge:** 1. Fixtures erzeugen, 2. RED-Tests (inkl. Gate-Kern-Test), 3. Modul plus Weiche plus Gate-Skript, 4. Adversary mit Mutations-Gegenprobe, 5. Staging-Lauf de und en (nur in `/e2e-verify`).

## Expected Behavior

- **Input:** zugestellte oder gespeicherte Abweichungs-Alarm-Mail mit Ampel- und/oder Schwellen-Ereignissen, Konfiguration des Nutzers (`--konfig`), `--kontext`, `--lang`.
- **Output:** Exit 0 „E2E bestanden“ nur, wenn alle bisherigen Prüfgruppen und die Schwellen-Kernprüfungen grün sind; sonst Exit 1 mit benannter Stelle (Ereignis, Metrik, Zeile, Ist, Soll); Exit 2 bei ungültigem Aufruf oder nicht vertrauenswürdiger Mail (unverändert).
- **Side effects:** nur das bestehende Log `*_deviation_alert_validation.yaml`; keine Datenänderung. Das Gate-Skript sendet nur im bestehenden `--only deviation`-Lauf, nie im Standardlauf.

## Acceptance Criteria

- **AC-1:** Given die echte Renderer-Ausgabe der Test-Alarm-Mail mit Schwellen-Ereignissen (Beispiel-Änderungen aus `AlertTestService.beispiel_aenderungen`) als Trip-Einzel-Karte de und en, Trip-Mehrfach mit Werten über UND unter der Schwelle (de), Orts-Vergleich mit Ortsname vorn de und en sowie als Mischmail aus Ampel- und Schwellen-Ereignis / When der Prüfer jede Mail gegen die passende Konfiguration prüft / Then endet jeder Lauf mit Exit 0, und die bisherigen S1-Fixtures (`deviation_alert_de/en/orte_de.eml`) bleiben unverändert Exit 0.
  - Test: alle Schwellen-Fixtures und die S1-Fixtures als Unterprozess prüfen, jeweils Exit 0; Log als YAML ladbar.

- **AC-2:** Given eine gute Schwellen-Mail / When der Pfeil der Änderung vertauscht wird (↑ statt ↓ und umgekehrt) / Then endet der Prüfer mit Exit 1 und nennt Ereignis, Metrik und die erwartete Richtung aus alt und neu.
  - Test: Pfeil in der echten Mail (Einzel-Karte und Mehrfach) per String-Ersetzung tauschen, Exit 1 mit Metrikname; unverändert Exit 0.

- **AC-3:** Given eine gute Schwellen-Mail / When das Urteil über/unter bzw. das ✓/✗ in der Einzel-Karte vertauscht wird, oder das Urteil dem Vergleich Δ gegen Schwelle widerspricht / Then endet der Prüfer mit Exit 1 und nennt Δ, Schwelle, Ist-Urteil und Soll-Urteil.
  - Test: Urteilswort in Mehrfach-Mail, ✓/✗ in der Karte und das Seitenwort („über“/„unter“) je einzeln verfälschen, Exit 1 mit Δ und Schwelle; Grenzfall Δ genau gleich Schwelle gilt als über.

- **AC-4:** Given eine gute Schwellen-Mail / When der Änderungsbetrag nicht |neu − alt| entspricht, die Einheit nicht zur Metrik passt (z. B. km/h an einer Gewitter-Stufe) oder der Orts-Präfix kein Ort der Konfiguration ist / Then endet der Prüfer je Verletzung mit Exit 1 und benennt die Stelle.
  - Test: drei verfälschte Mails aus echten Fixtures, je Exit 1 mit eigener Meldung (Betrag, Einheit, Ort).

- **AC-5:** Given eine gute Schwellen-Mail / When in der Einzel-Karte eine Pflichtzeile fehlt (z. B. „Wo & wann“), eine Metrik nicht alarmfähig ist (Trip: nicht in den aktiven `alert_rules`, ohne aktive Regel ist nur Böen erlaubt; Vergleich: nicht in `metric_alert_levels` bzw. den Standard-Levels oder nicht aktiv) oder die Kopfzählung nicht zur Zahl der Ereignisse passt / Then endet der Prüfer je Verletzung mit Exit 1 und benennt Karte, Metrik bzw. Zählung.
  - Test: fehlende Zeile per Ersetzung, Konfiguration der Fixture so ändern, dass die Metrik nicht alarmfähig ist (Trip und Vergleich je ein Fall), Kopfzahl ändern; je Exit 1; Gegenprobe Trip ohne aktive Regel mit Böen-Ereignis Exit 0.

- **AC-6:** Given Nutzer A und Nutzer B mit unterschiedlicher Einstellung (z. B. unterschiedliche `alert_rules` und Orte) und je eigener Schwellen-Alarm-Mail / When jede Mail gegen ihre eigene Konfiguration geprüft wird / Then bestehen beide, und die Mail von B gegen die Konfiguration von A endet mit Exit 1.
  - Test: zwei echte Mails zweier Konfigurationen, Eigenprüfung Exit 0, Kreuzprüfung Exit 1.

- **AC-7:** Given eine Alarm-Mail mit einer Kopfzeile, die weder das Ampel- noch das Schwellen-Muster trifft / When der Prüfer läuft / Then endet er mit Exit 1 und der Meldung „Kopfzeile ohne bekannte Metrik“; der Schwellen-Zweig ist kein stiller Rückfall.
  - Test: Kopfzeile einer echten Mail per Ersetzung auf ein unbekanntes Muster ändern, Exit 1 mit der Meldung; dieselbe Mail unverändert Exit 0.

- **AC-8:** Given der Prüfer und die Produktseite (Renderer, Katalog, Alarm-Listen) / When das Produkt-Soll im Testlauf verfälscht wird / Then bleibt das Prüfergebnis unverändert, weil das Soll des Schwellen-Zweigs von Hand im Prüfer steht (T6, ADR-0127).
  - Test: wie S1 AC-9: Produktwerte im Testprozess per Ersetzung ändern, Prüfer-Exit und Meldungen identisch; zusätzlich Ratsche `test_ein_katalog_eine_verarbeitung_ratsche.py` ohne Zuwachs der Ausnahmeliste und Quelltext-Test (`# doc-compliance-test` nur für diesen Import-Wächter), dass das neue Modul nichts aus `src/` importiert.

- **AC-9:** Given der Staging-Server mit dem Test-Alarm eines Prüfkontos / When `python3 .claude/tools/staging_mail_pruefen.py --typ deviation` sowie derselbe Aufruf mit `--lang en` laufen / Then enden beide mit Exit 0 (Live-E2E, Trip und Vergleich, echt zugestellte Mail).
  - Test: Live-Lauf nur in `/e2e-verify` gegen `https://staging.gregor20.henemm.com`, nie lokal gegen Produktion; Ergebnis im Nachweis `.claude/e2e_verified/<sha>.json`.

- **AC-10:** Given die Doku `docs/reference/mail_validators.md` / When ein Leser den Abschnitt zum Abweichungs-Alarm liest / Then beschreibt er den Schwellen-Zweig (Formen, Kernprüfungen, Alarmfähigkeit, Mischmail) und die Schwellen-Variante der Gate-Testmails (#3692).
  - Test: Doku-Aussage ist kein Verhaltensnachweis; Prüfung mit `# doc-compliance-test`, das Verhalten belegen AC-1 bis AC-7 und AC-11.

- **AC-11:** Given `send_gate_test_mails.py --only deviation` / When die Gate-Mails erzeugt werden (Kern-Schicht ohne Netz, wie AC-9 in #3626) / Then entsteht neben den Ampel-Mails je eine Schwellen-Mail für Trip und Orts-Vergleich (de und en), und der erweiterte Prüfer besteht jede mit Exit 0; wird der Prüfer auf den alten Ampel-only-Stand zurückverfälscht (Schwellen-Weiche aus), wird dieser Kern-Test rot, damit er nicht grün bleibt, während Staging rot ist.
  - Test: `tests/tdd/test_3626_deviation_gate_testmails.py` erweitert: Schwellen-Mails Trip/Vergleich de/en über den echten Versandpfad erzeugen, Prüfer als Unterprozess Exit 0; Gegenprobe per String-Ersetzung (Schwellen-Weiche im Prüfer aus) macht den Test rot.

## Test Plan

### Automated Tests (TDD RED)

Neue Datei `tests/tdd/test_deviation_alert_validator_schwelle.py`. Eingabe ist echte Renderer-Ausgabe (`.eml`-Fixtures); Verfälschungen per String-Ersetzung, Prüfer als Unterprozess. Kein Mock-Theater. Rot-Nachweis aus Nutzersicht: heute endet der Prüfer auf jeder Schwellen-Mail mit Exit 1 („kein Ereignis gefunden“ bzw. „Kopfzeile ohne bekannte Metrik“), obwohl die Mail dem Soll entspricht.

- [ ] Test 1: GIVEN Schwellen-Fixtures (Trip-Einzel de/en, Trip-Mehrfach über+unter de, Vergleich de/en, Mischmail) und S1-Fixtures WHEN Prüfer THEN Exit 0 (AC-1)
- [ ] Test 2: GIVEN Pfeil vertauscht WHEN Prüfer THEN Exit 1 mit Richtung (AC-2)
- [ ] Test 3: GIVEN Urteil/✓✗ vertauscht oder Urteil gegen Δ falsch WHEN Prüfer THEN Exit 1 (AC-3)
- [ ] Test 4: GIVEN Betrag ≠ |neu−alt|, falsche Einheit, fremder Ort WHEN Prüfer THEN je Exit 1 (AC-4)
- [ ] Test 5: GIVEN Karte ohne Zeile, nicht alarmfähige Metrik, falsche Kopfzählung WHEN Prüfer THEN je Exit 1 (AC-5)
- [ ] Test 6: GIVEN zwei Nutzer WHEN Kreuzprüfung THEN Exit 1, Eigenprüfung Exit 0 (AC-6)
- [ ] Test 7: GIVEN unbekannte Kopfzeile WHEN Prüfer THEN Exit 1 „Kopfzeile ohne bekannte Metrik“ (AC-7)
- [ ] Test 8: GIVEN verfälschtes Produkt-Soll WHEN Prüfer THEN Ergebnis unverändert; Ratsche grün; kein Import aus `src/` (AC-8)
- [ ] Test 9 (Live-E2E, nur `/e2e-verify`): GIVEN Staging WHEN `staging_mail_pruefen.py --typ deviation` und `--lang en` THEN Exit 0 (AC-9)
- [ ] Test 10: GIVEN `--only deviation` WHEN Gate-Mails erzeugt werden THEN je Schwellen-Mail Trip und Vergleich in de und en, Prüfer Exit 0; Gegenprobe mit ausgeschalteter Schwellen-Weiche rot (AC-11)

Bestehende Tests des S1-Prüfers (`tests/tdd/test_deviation_alert_mail_validator.py`) und die Briefing-Prüfer-Tests bleiben unverändert grün; die bestehenden Tests in `tests/tdd/test_3626_deviation_gate_testmails.py` bleiben grün.

## Definition of Done

- Neue Tests rot vor, grün nach der Änderung; alle Bestandstests der betroffenen Dateien grün.
- AC-1 bis AC-8, AC-10 und AC-11 je durch einen eigenen Test belegt, AC-9 durch den Staging-Lauf in `/e2e-verify` (de und en Exit 0).
- Adversary mit Mutations-Gegenprobe, mindestens zwei Runden (Hook-Code): Verfälschungen per String-Ersetzung mit externer Sicherungskopie, nie `git checkout/stash/reset`; jede unbemerkte Verfälschung (z. B. `>=` zu `>` beim Urteil, Pfeil-Prüfung entfernt, Orts-Prüfung entfernt, Alarmfähigkeit entfernt, Kopfzählung entfernt, Schwellen-Weiche aus) ist ein Finding und wird behoben oder mit Issue-Nummer geführt.
- Soll ausschließlich von Hand im Prüfer (T6), kein Produktimport; Doku nachgezogen.
- Kein Produktcode und kein Renderer geändert; #3692 (Gate-Testmails) im selben Durchlauf miterledigt; Folge: #3626 kann nach Erfolg seine DoD abschließen.

## Known Limitations

- Die Gate-Testmails decken den Schwellen-Aufbau mit diesem Paket (#3692) ab; der Staging-Lauf bleibt der Endnachweis gegen die echt zugestellte Mail.
- Stundenwerte und Orts-Kurznamen der Live-Mail werden nur auf Form, Richtung, Betrag, Urteil und Einheit geprüft, nicht auf die absoluten Werte der Wetterdaten (Test-Alarm-Werte sind deterministisch: Δ = 1,2 mal Schwelle).
- EN-Seitenwörter und Doppelpunkte in Uhrzeiten sind an den Fixtures belegt; neue Renderer-Wortlaute erfordern eine Nachpflege der Handtabelle (gewollt: T6).
- Der Prüfer prüft nur die E-Mail.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue; setzt ADR-0127 (Soll von Hand) um.
- **Rationale:** Der Prüfer wird um einen weiteren Aufbau erweitert, ohne Produktimport und ohne Lockerung (harte Kernprüfungen statt Voll-Parser); keine Entscheidungsfläche des Produkts ändert sich, der Renderer bleibt unverändert (#1935/#1779, #2793 D4).

## Changelog

- 2026-12-02: Erstfassung (Workflow fix-3691-deviation-pruefer-echtmail, Issue #3691, Epic #3585).
- 2026-12-02: Gate-Testmails (#3692) in den Durchlauf aufgenommen (Tech-Lead-Entscheidung, PO-Regel Paket): neue AC-11, `send_gate_test_mails.py`, `deviation_gate`-Fixtures und Gate-Kern-Test im Scope, Out-of-Scope-Verweis entfernt.
