# Context: fix-3691-deviation-pruefer-echtmail (Issue #3691)

## Request Summary
Der Abweichungs-Alarm-Prüfer (`.claude/hooks/deviation_alert_mail_validator.py`, S1 #3625) lehnt die
echt zugestellte Staging-Mail des Test-Alarms (#3441, ausgelöst über `staging_mail_pruefen.py --typ deviation`,
#3626) in allen vier Läufen ab (Trip/Vergleich × de/en). Synthetische Gate-Mails
(`scripts/send_gate_test_mails.py --only deviation`) und die S1-Fixtures bestehen. Ziel: beide
Staging-Läufe (de, en) enden mit Exit 0; Gate-Fixtures decken den echten Aufbau ab.

## Erste Befundlage (Kontext-Phase, in /20-analyse zu belegen)
- Der Prüfer kennt nur EINEN Mailaufbau: Ampel-Ereignisse (`e.art is not None`) mit Kopfzeile
  `<Metrik> …` links und Farbwortpaar `grün → gelb` rechts (`_html_ereignisse`, `_text_ereignisse`:
  Text-Ereignis nur bei Zeilenende `: <farbe> → <farbe>`).
- Der Test-Alarm (`src/services/alert_test_service.py`) baut Beispiel-Änderungen aus `AlertRule`
  (Schwellen-Regeln, `|neu-alt| = 1.2·S`, #3462) → Ereignisse OHNE Ampel-Art. Der Renderer zeigt dafür
  den Schwellen-Zweig:
  - Trip, ein Ereignis: `_datablock_single` (`src/output/renderers/alert/render.py:1441ff`) —
    Zeilen `Böen · km/h` / `Änderung 60 km/h` / `Wo & wann` (Karten-Layout, #1935/#1779 E1, #2020).
  - Vergleich: Kopf `<Ort> · Gewitter · Änderung 2 Stufen · Schwelle 1 Stufe` (Ortsname vorn).
  - Text-Teil ohne Farbwortpaar → „kein Ereignis gefunden“, Kopfzählung „27 Werte über der Alarm-Schwelle“.
- Keine S1-Fixture (`tests/fixtures/mail/deviation_alert_*.eml`) enthält „Wo & wann“ → Einzel-Ereignis-
  und Schwellen-Zweig sind ungeprüft. Gate-Fixtures `tests/fixtures/deviation_gate/{trip,vergleich}.json`
  erzeugen Ampel-Ereignisse über `send_deviation_alert` / `send_multi_location_deviation_alert`.
- Vorläufige Einordnung: Prüfer zu eng (Renderer-Layouts sind langjährig spezifiziert). In /20-analyse
  gegen Mail-Soll (`feat_1737_alarm_stundenzeilen`, ADR-0052, #1935) prüfen, ob der Renderer irgendwo
  vom Soll abweicht; erst dann Prüfer erweitern.

## Related Files
| Datei | Rolle |
|---|---|
| `.claude/hooks/deviation_alert_mail_validator.py` (639 Z.) | Prüfer, Parser `_html_ereignisse`/`_text_ereignisse`/`_metrik`/`_abgleich` |
| `src/output/renderers/alert/render.py` | Renderer: `_datablock_single`, Mehr-Ereignis-/Vergleichszweig, `_where_when` |
| `src/services/alert_test_service.py` | Test-Alarm (#3441): Beispiel-Änderungen aus Regeln |
| `scripts/send_gate_test_mails.py` (Z. 576-700) | Gate-Mails deviation (#3626) |
| `tests/fixtures/deviation_gate/*.json` | Soll-Einstellung Gate |
| `tests/fixtures/mail/deviation_alert_*.eml` + `.konfig.json` | S1-Fixtures (nur Ampel-Mehr-Ereignis-Aufbau) |
| `.claude/tools/staging_mail_pruefen.py` | Staging-Prüfweg `--typ deviation` (#3626) |
| `docs/reference/mail_validators.md` | Doku Prüfer |

## Existing Specs
- `docs/specs/modules/feat_3585_s1_deviation_alert_validator.md` (S1, Soll von Hand, T6/ADR-0127)
- `docs/specs/modules/feat_3626_s2_deviation_staging_pruefweg.md` (S2, AC-9 Gate-Kern-Test)
- `feat_1737_alarm_stundenzeilen` (Stundenzeilen-Soll), ADR-0106 (Ampel), ADR-0127 (Hand-Soll)

## Dependencies / Dependents
- #3626 (offen) wartet auf dieses Issue (DoD). Epic #3585.
- Soll bleibt von Hand im Prüfer (T6): keine Produkt-Importe für den neuen Zweig.

## Risks
- Prüfer darf durch die Erweiterung nicht lockerer werden (Mutations-Gegenprobe: Schwellen-Urteil,
  Einheit, Ortsname, Kopfzählung müssen weiter Exit 1 auslösen).
- Echte Staging-Mails als neue Fixtures nötig (Trip-Einzelereignis + Vergleich, de/en); öffentliches
  Repo: nur Prüfkonto-/Seed-Namen.
- Gate-Fixtures müssen den Schwellen-Zweig mit auslösen, sonst bleibt der Kern-Test grün bei rotem Staging.

## Bug-Intake-Befund (2026-12-02)
- Root Cause belegt: Prüfer zu eng, Renderer entspricht Soll (#1935/#1779 Einzel-Karten-Layout; #2793 D4 behält Δ-Schwellen-Zweig).
- Renderer-Zweige (`render.py`): Ampel mehrere Ereignisse Z. 1650-1654 (einziger, den der Prüfer kennt);
  Schwelle ein Ereignis `_datablock_single` Z. 1439-1483 (Aufruf Z. 1618): `Böen · km/h`/`0 km/h ↑ 60 km/h`,
  `Änderung 60 km/h`/`über Alarm-Schwelle 50 km/h ✗`, `Wo & wann`/`Segment 1 · stärkste Stunde 14:00`;
  Schwelle mehrere über Z. 1655-1676: `Böen · Segment 1 · … · Änderung 60 · Schwelle 50`/`0 ↑ 60 km/h über`;
  unter Z. 1677-1686: `<Label> · unter Schwelle`/`a → b`; Vergleich Z. 1648 `loc_prefix` `Ort A · `.
  Text: `Kopf: Wert` je Zeile; Einzel: `Böen · km/h: 0 km/h ↑ 60 km/h` usw.
- Prüfer-Ursachen: `_metrik` Z. 196-202 (`startswith(Label+" ")`, kein Orts-Präfix); `_text_ereignisse` Z. 183-193
  (nur `_PAAR_ENDE` Farbpaar); `_html_ereignisse` Z. 157-173 (split nur ` → `, Einzel-Karte = 3 Pseudo-Ereignisse);
  Kopfzählung `_abgleich` Z. 455-457 = Folgefehler.
- Gate: `send_gate_test_mails.py` `_dev_changes` Z. 623-632 nur über `ampel_alarm._ereignis` (art gesetzt);
  `tests/fixtures/deviation_gate/*.json` ohne `alert_rules`; keine S1-Fixture mit Schwellen-Zweig.
- Lokaler Render-Generator: scratchpad `gen.py` (render_email mit Schwellen-Ereignissen).
- Offen: Alarmfähigkeit für Schwellen-Ereignisse; Mischung Ampel+Schwelle in einer Mail (`_h1` Z. 1409); EN-Wortlaute.

## Analysis

**Type:** Bugfix (Prüfer zu eng; Renderer korrekt, unverändert).

**Entscheidung (Tech Lead):** Variante V2 (minimal parsen + harte Kernprüfungen) in zwei Scheiben.
- Scheibe 1 = dieses Issue #3691: Prüfer kennt den Schwellen-Aufbau; Abschluss = Staging-Lauf
  `staging_mail_pruefen.py --typ deviation` de und en Exit 0.
- Scheibe 2 = #3692 (neu, Sub-Issue von #3585): Gate-Testmails + `deviation_gate/*.json` um Schwellen-Variante.

### Affected Files (Scheibe 1)
| Datei | Change | ca. LoC |
|---|---|---|
| `.claude/hooks/_deviation_schwelle.py` | CREATE: Parser Schwellen-Ereignis (Einzel-Karte, Mehrfach über/unter, Orts-Präfix, Text `Kopf: Wert` am ersten `: `), Alarmfähigkeit, Urteils-/Einheitenprüfung, Wortlaute DE/EN von Hand | 150 |
| `.claude/hooks/deviation_alert_mail_validator.py` | MODIFY: Weiche je Ereignis in `_html_ereignisse`/`_text_ereignisse`/`_pruefe`/`_kern` | 30 |
| `tests/fixtures/mail/deviation_alert_schwelle_*.eml` + `.konfig.json` | CREATE aus echter Renderer-Ausgabe (Test-Alarm-Änderungen, nur Seed-/Prüfkontonamen): Trip-Einzel de/en, Trip-Mehrfach über+unter de, Vergleich mit Orts-Präfix de/en, Mischfixture Ampel+Schwelle | Fixtures |
| `tests/tdd/test_deviation_alert_validator_schwelle.py` (o. ä.) | CREATE: Positiv + Mutationsproben | 250 |
| `docs/reference/mail_validators.md`, S1-Spec (Changelog/Known Limitations) | MODIFY | 20 |

### Soll für Schwellen-Ereignisse (von Hand, ADR-0127)
- Formen: A) Einzel-Karte `<Label> · <Einheit>`/`alt ↑|↓ neu`, `Änderung <Δ>`/`<Seite> Alarm-Schwelle <S> ✓|✗`,
  `Wo & wann`/`…` (alle drei Zeilen Pflicht). B) Mehrfach über: `[Ort · ]Label[ · wo] · Änderung Δ · Schwelle S`
  / `alt ↑|↓ neu [Einheit] <über>`. B') unter: `[Ort · ]Label[ · wo] · unter Schwelle` / `alt → neu`.
  EN: `Change`, `Threshold`, `Where & when`, `below threshold`, `above`/`below`; Seitenwörter aus `side_label` belegen.
- Kernprüfungen (je Mutation Exit 1): Pfeil passt zur Richtung alt→neu; Δ = |neu−alt|; Urteil über ⇔ Δ ≥ S
  (✗/✓ in der Karte konsistent); Einheit passt zur Metrik (Gewitter = Stufen, `%` am Schwellwert, km/h/mm nur im Wert, F4);
  Orts-Präfix nur Konfig-Orte; Alarmfähigkeit: Trip Metrik ∈ aktive `alert_rules` (ohne aktive Regel nur Böen,
  Rückfall `_RUECKFALL` Schwelle 50, alert_test_service Z. 189); Vergleich Metrik ∈ `metric_alert_levels`
  (sonst Standard-Levels) und aktiv lt. `_orte_aktiv`; Kopfzählung über `_ANZAHL_TEIL`/`_ANZAHL_ALLE` unverändert.
- Ein Ereignis, das weder Ampel- noch Schwellen-Muster trifft, bleibt Fehler „Kopfzeile ohne bekannte Metrik“
  (Schwellen-Zweig nie als Rückfall). Mischung Ampel+Schwelle in einer Mail ist zulässig (`_h1` Z. 1409).
- `_regel_fehler`/`_ampel_fehler` nur für Ampel-Ereignisse.

### Scope / Risk
Mittel. Nur Prüfwerkzeug, kein Produktcode. Risiko: Prüfer wird lockerer → Mutationsproben Pflicht.

### Reihenfolge
1. Fixtures aus `AlertTestService.beispiel_aenderungen` + Renderer lokal erzeugen (Generator-Helfer).
2. RED-Tests. 3. Modul + Weiche. 4. Adversary/Mutationen. 5. Staging-Lauf de/en Exit 0 (#3626-Prüfweg).

### Open Questions
Keine Produktfragen. Technische Restpunkte (EN-Seitenwörter aus `side_label`, Doppelpunkt in Uhrzeiten) klärt die Implementierung mit Fixtures.
