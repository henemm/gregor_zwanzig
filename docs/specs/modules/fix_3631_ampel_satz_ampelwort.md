---
entity_id: fix_3631_ampel_satz_ampelwort
type: bugfix
created: 2026-12-03
updated: 2026-12-03
status: draft
version: "1.0"
workflow: fix-3631-ampel-satz-richtung
tags: [alarm, ampel, i18n, katalog, kanaele]
---

# Ampel-Satz im Abweichungs-Alarm: Ampelwort statt Wertrichtung (#3631)

## Approval

- [ ] Approved

## Purpose

Der Satz des Abweichungs-Alarms (Ampel-Stufenwechsel) sagt „gestiegen“ bzw. „zurückgegangen“, beschreibt damit aber die Ampelstufe und nicht den Wert. Bei Metriken mit unterer Grenze (Tagestief, Sicht) widerspricht das Wort dem Zahlenpaar („Tagestief von grün auf orange gestiegen: 5,0 °C → −4,0 °C“). Nach PO-Entscheidung vom 03.12.2026 („Ampelwort für alle“) benennt der Satz künftig für alle Metriken die Ampelbewegung: „verschärft“ bzw. „entspannt“.

## Source

- **File:** `src/i18n/messages/de/alarm.json`, `src/i18n/messages/en/alarm.json` (Zeilen 86 und 88)
- **Identifier:** Katalogschlüssel `alarm.ampel.gestiegen` und `alarm.ampel.entwarnung`; Aufrufer `_ampel_satz` in `src/output/renderers/alert/render.py` (Zeile 247)

Schicht: Python-Core (Renderer und i18n-Katalog). Frontend und Go-API sind nicht betroffen.

Querschnitts-Prüfpunkte:

- **Trip/Ortsvergleich-Teilung:** Beide Kontexte nutzen denselben `_ampel_satz`; keine neue Komponente, keine Pendant-Sperre betroffen.
- **Mandantentrennung:** Es werden keine Nutzerdaten bewegt, nur Wortlaut geändert. Die Sprache kommt wie bisher aus dem Nutzer (`language`).
- **Kanäle:** E-Mail (Kopf, Urteil, Liste; HTML und Text) und Telegram (rich) tragen den Satz und ändern sich, jeweils DE und EN. SMS, Premium-SMS und Telegram-Kurzform nutzen das Token `:X>Y` ohne Wort und bleiben unverändert (Regressionsschutz).

## Estimated Scope

- **LoC:** Produktcode unter 30 (Katalogwerte 4 Zeilen, Docstring 1 Zeile), dazu Tests und Doku
- **Files:** rund 8 Produkt- und Doku-Dateien plus angepasste Tests
- **Effort:** low (Risiko niedrig)

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/i18n/messages/de/alarm.json` | MODIFY | Werte `alarm.ampel.gestiegen` („verschärft“) und `alarm.ampel.entwarnung` („entspannt“) |
| `src/i18n/messages/en/alarm.json` | MODIFY | Werte „worsened“ und „eased“ |
| `src/output/renderers/alert/render.py` | MODIFY | nur Docstring von `_ampel_satz` |
| `tests/tdd/test_3631_ampel_satz_ampelwort.py` | CREATE | AC-1 bis AC-3, AC-5, AC-6, AC-8, AC-9 über echten Kanal-Ausgang (KanalRig) |
| `tests/tdd/test_alarm_ampel_texte_alle_kanaele.py` | MODIFY | AC-18-Soll auf neuen Wortlaut (AC-4) |
| weitere Tests mit Ampel-Satz-Wortlaut (`test_alarm_ampel_quellen_gedaechtnis_und_grenzen.py`, `test_2868_ampel_testluecken.py`, `test_alarm_ampel_randpfade.py`, `test_deviation_alert_mail_validator.py`) | MODIFY | Soll-Strings nur dort, wo der Ampel-Satz gemeint ist (AC-7) |
| `docs/reference/renderer_email_spec.md`, `docs/reference/telegram_format.md`, `docs/reference/i18n_glossar.md`, `docs/specs/modules/feat_2793_s2_alarm_stufenwechsel.md` | MODIFY | Wortlaut-Nachzug, §4-Nachtrag „abgelöst durch #3631“ |

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `src/output/renderers/alert/render.py` `_ampel_satz` | module | baut den Satz für Mail-Kopf, Urteil, Liste und Telegram rich aus dem Katalog; Logik unverändert, nur Docstring |
| `src/i18n/messages/{de,en}/alarm.json` | katalog | Wortlaut, einzige inhaltliche Änderung |
| `src/services/ampel_alarm.py` | module | liefert `art` (verschaerfung/sprung/entwarnung); unverändert |
| `.claude/hooks/deviation_alert_mail_validator.py` | hook | erkennt Ereignisse am Farbpaar und Label, schneidet das Präfix „Entwarnung “/„All clear “ ab; bleibt unverändert, Präfix bleibt erhalten |
| `tests/tdd/test_alarm_ampel_texte_alle_kanaele.py` | test | Muster `KanalRig` (echter Kanal-Ausgang), enthält AC-18 Böen |
| `docs/specs/modules/feat_2793_s2_alarm_stufenwechsel.md` | spec | §4 Wortlaut, AC-3, AC-18, AC-20; erhält Nachtrag |
| `docs/specs/modules/fix_3556_alarm_schwellen_puffer.md` | spec | Hysterese, unberührt |
| ADR-0104 (Zweisprachigkeit) und ADR-0095 (Kanal-Parität) | adr | Nutzertexte nur über den Katalog; jeder Kanal beantwortet jede Frage |

## Implementation Details

Entscheidung Tech Lead: Der Schlüsselname `alarm.ampel.gestiegen` bleibt, um Drift in Tests, Doku und Aufrufern zu vermeiden; nur der Wert ändert sich. `alarm.ampel.sprung` bleibt unverändert. Es gibt keinen Code-Zweig nach Metrik-Seite: das Ampelwort gilt für alle Metriken gleich.

Neuer Wortlaut:

| Schlüssel | DE | EN |
|---|---|---|
| `alarm.ampel.gestiegen` | `{label} von {farbe_von} auf {farbe_bis} verschärft: {von} → {bis}` | `{label} worsened from {farbe_von} to {farbe_bis}: {von} → {bis}` |
| `alarm.ampel.entwarnung` | `Entwarnung {label}: von {farbe_von} auf {farbe_bis} entspannt ({von} → {bis})` | `All clear {label}: eased from {farbe_von} to {farbe_bis} ({von} → {bis})` |

Weitere Änderungen:

1. Docstring von `_ampel_satz` (`render.py`, Zeile 248): „gestiegen“ zu „verschärft“.
2. Bestehende Tests mit altem Wortlaut mitziehen (kein stilles Lockern, Soll-Strings werden präzise auf den neuen Wortlaut gesetzt): `test_alarm_ampel_texte_alle_kanaele.py`, `test_alarm_ampel_quellen_gedaechtnis_und_grenzen.py`, `test_2868_ampel_testluecken.py`, `test_alarm_ampel_randpfade.py`, `test_deviation_alert_mail_validator.py`, soweit sie den Ampel-Satz prüfen (Treffer in anderen Dateien mit „gestiegen“ prüfen, dort nur ändern, wenn es um den Ampel-Satz geht).
3. Neuer Test `tests/tdd/test_3631_ampel_satz_ampelwort.py` nach Muster `KanalRig`, ohne Mock-Theater, über den echten Kanal-Ausgang.
4. Doku-Nachzug: `docs/reference/renderer_email_spec.md`, `docs/reference/telegram_format.md`, `docs/reference/i18n_glossar.md` auf neuen Wortlaut; in `feat_2793_s2_alarm_stufenwechsel.md` §4 Nachtrag „Wortlaut abgelöst durch #3631“.
5. Renderer-Commit-Gate: frischer Modus-Matrix-Test und Validator; Staging-E2E über Abweichungs-Alarm-Testmail.

## Expected Behavior

- **Input:** Ampel-Stufenwechsel eines Trips oder Orts-Vergleichs, beliebige Metrik (obere oder untere Grenze), Nutzersprache DE oder EN.
- **Output:** Verschärfung und Entwarnung tragen das Ampelwort („verschärft“/„worsened“, „entspannt“/„eased“) in E-Mail (Kopf, Urteil, Liste) und Telegram rich. SMS-Familie zeigt weiter `:X>Y`.
- **Side effects:** keine. Hysterese, Fälligkeit und Empfänger bleiben unverändert.

## Acceptance Criteria

- **AC-1:** Given ein Trip-Nutzer mit Sprache Deutsch und einem Tagestief-Abfall von 5,0 °C (grün) auf −4,0 °C (orange) / When der Abweichungs-Alarm über den echten Mail- und Telegram-Ausgang gerendert wird / Then lautet der Satz „Tagestief von grün auf orange verschärft: 5,0 °C → −4,0 °C“ und das Wort „gestiegen“ kommt nirgends vor
  - Test: Mail (Kopf, Urteil, Liste, HTML und Text) und Telegram rich zeigen „verschärft“ für das Tagestief-Ereignis, kein „gestiegen“.

- **AC-2:** Given derselbe Tagestief-Fall mit Nutzersprache Englisch / When Mail und Telegram rich gerendert werden / Then beginnt der Satz mit „Daily low worsened from green to orange: “, gefolgt vom Wertepaar im englischen Zahlenformat des Renderers, und enthält weder „rose“ noch „gestiegen“
  - Test: Englische Mail und englisches Telegram zeigen „worsened“, kein „rose“.

- **AC-3:** Given ein Tagestief-Anstieg von −4,0 °C (orange) auf 5,0 °C (grün) / When die Entwarnung in Mail und Telegram DE und EN gerendert wird / Then lautet der Satz DE „Entwarnung Tagestief: von orange auf grün entspannt (−4,0 °C → 5,0 °C)“ und EN „All clear Daily low: eased from orange to green …“, ohne „zurückgegangen“ und ohne „back from“
  - Test: Entwarnung zeigt „entspannt“ bzw. „eased“ und behält das Präfix „Entwarnung“ bzw. „All clear“.

- **AC-4:** Given der Böen-Fall aus feat_2793_s2 AC-18 (obere Grenze, Ampel steigt und fällt wieder) / When Verschärfung und Entwarnung über alle Textkanäle gerendert werden / Then tragen sie „verschärft“ und „entspannt“ statt „gestiegen“ und „zurückgegangen“ (Test auf neuen Wortlaut umgestellt)
  - Test: `test_alarm_ampel_texte_alle_kanaele.py` AC-18 prüft den neuen Wortlaut über den echten Kanal-Ausgang.

- **AC-5:** Given ein Sicht-Ereignis (untere Grenze) mit Stufenwechsel grün auf gelb sowie zurück / When Mail und Telegram rich gerendert werden / Then lautet das Verb „verschärft“ bzw. „entspannt“ und widerspricht nicht dem Zahlenpaar der Sicht
  - Test: Sicht-Verschärfung und Sicht-Entwarnung über echten Kanal-Ausgang, DE.

- **AC-6:** Given dieselben Ereignisse (Tagestief, Böen, Sicht) / When SMS, Premium-SMS und Telegram-Kurzform gerendert werden / Then bleibt das Token `:X>Y` unverändert und enthält kein neues Wort
  - Test: Regressionsschutz: Token-Ausgabe der drei Kurzkanäle ist byte-gleich zum Stand vor der Änderung.

- **AC-7:** Given eine echt zugestellte Staging-Mail mit Tagestief-Ereignis im neuen Wortlaut / When `.claude/hooks/deviation_alert_mail_validator.py` sie prüft / Then erkennt der Prüfer das Ereignis weiter am Farbpaar und Label und endet mit Exit 0
  - Test: Mail-Prüfer auf echter Staging-Mail (Exit 0); zusätzlich Unit-Test `test_deviation_alert_mail_validator.py` mit neuem Satz.

- **AC-8:** Given alle Ampel-Katalogtexte in DE und EN / When der Katalog nach den Wörtern „gestiegen“, „rose“, „zurückgegangen“ und „back from“ in Ampel-Sätzen durchsucht wird / Then gibt es dort keinen Treffer mehr und `alarm.ampel.sprung` ist unverändert
  - Test: Der Test rendert alle drei Ampel-Sätze (Verschärfung, Sprung, Entwarnung) in beiden Sprachen über `t()` und prüft, dass keines der Wörter in der Ausgabe steht (Verhaltensprüfung der Ausgabe, kein Dateiinhalt-Check).

- **AC-9:** Given ein Orts-Vergleich-Nutzer mit Tagestief-Verschärfung / When der Alarm gerendert wird / Then trägt er denselben Satz mit „verschärft“ wie der Trip-Alarm
  - Test: Orts-Vergleich-Alarm über echten Kanal-Ausgang zeigt „verschärft“ (Kontext `vergleich`).

## Test Plan

### Automated Tests (TDD RED)

- [ ] AC-1/AC-2: GIVEN Trip mit Tagestief 5,0 → −4,0 °C (grün → orange) WHEN Alarm über echten Mail- und Telegram-Ausgang (DE, EN) THEN „verschärft“/„worsened“, kein „gestiegen“/„rose“.
- [ ] AC-3: GIVEN Tagestief −4,0 → 5,0 °C (orange → grün) WHEN Entwarnung DE/EN THEN „Entwarnung … entspannt“ / „All clear … eased“, kein „zurückgegangen“/„back from“.
- [ ] AC-4: bestehender AC-18-Test (Böen) auf neuen Wortlaut umgestellt, über alle vier Kanäle.
- [ ] AC-5: Sicht grün → gelb und zurück, DE, Mail + Telegram.
- [ ] AC-6: SMS, Premium-SMS, Telegram-Kurzform tragen weiter `:X>Y`-Token, unverändert.
- [ ] AC-7: Mail-Prüfer-Test mit Tagestief-Satz im neuen Wortlaut → Exit 0; Live: Prüfer gegen echt zugestellte Staging-Mail Exit 0.
- [ ] AC-8: gerenderte Ampel-Sätze (Verschärfung, Sprung, Entwarnung) DE/EN über `t()` ohne die alten Wörter, Sprung-Satz unverändert.
- [ ] AC-9: Orts-Vergleich-Alarm mit Tagestief zeigt „verschärft“.

## Definition of Done

- [ ] AC-1 bis AC-6, AC-8, AC-9 durch deterministische Kern-Tests ohne Mock-Theater belegt, vorher rot
- [ ] AC-7: `deviation_alert_mail_validator.py` gegen echt zugestellte Staging-Mail Exit 0
- [ ] Doku-Verträge nachgezogen (renderer_email_spec, telegram_format, i18n_glossar, Spec-Nachtrag feat_2793_s2 §4)
- [ ] Adversary-Verdict VERIFIED inkl. Mutations-Gegenprobe, alle 6 CI-Checks grün, Produktion ausgeliefert, Selftest grün

## Known Limitations

- Unterschiedliche Minuszeichen (U+2212 in der Kopfzeile, ASCII `-` in Stundenzeilen) bleiben bestehen; Vereinheitlichung ist Out of Scope und liegt in #3744 (Teil von #2261).
- Die Wertrichtung (Zahl steigt oder fällt) wird nicht im Wort ausgedrückt; sie steht im Zahlenpaar „von → bis“.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Reine Wortlautkorrektur innerhalb der bestehenden Entscheidungen ADR-0104 (Katalog) und ADR-0095 (Kanal-Parität); die Wahl „Ampelwort für alle“ ist als PO-Entscheidung vom 03.12.2026 im Issue #3631 dokumentiert.

## Changelog

- 2026-12-03: Initial spec created (PO-Entscheidung „Ampelwort für alle“, #3631)
