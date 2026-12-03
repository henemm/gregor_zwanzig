# Kontext: fix-3631-ampel-satz-richtung (Issue #3631)

## Request Summary

Abweichungs-Alarm (Ampel-Stufenwechsel, Spec `feat_2793_s2_alarm_stufenwechsel.md` §4) schreibt
bei Metriken mit **unterer** Grenze (Tagestief `temperature_cold`, Sicht) „Tagestief von grün auf
orange **gestiegen**: 5,0 °C → −4,0 °C“. Das Wort beschreibt die Ampelstufe, nicht den Wert, und
liest sich falsch. Spiegelbild: Entwarnung „Entwarnung Tagestief: von orange auf grün
**zurückgegangen** (−4,0 °C → 5,0 °C)“ — der Wert ist gestiegen. Nebenbefund im Issue: Kopfzeile
nutzt U+2212 als Minus, Stundenzeilen ASCII `-`.

## Related Files

| Datei | Rolle |
|---|---|
| `src/output/renderers/alert/render.py:247` `_ampel_satz` | baut den Satz aus Katalog-Schlüsseln `alarm.ampel.gestiegen` / `.entwarnung` / `.sprung` |
| `src/output/renderers/alert/render.py:1416,1434,1652,1769` | Aufrufer: Mail-Kopf, Urteil (Einzel), Mail-Liste, Telegram (rich) |
| `src/output/renderers/alert/render.py:1869` | SMS/Premium/Telegram-Kurzform: Token `:Y>O` — **ohne** Wort, nicht betroffen |
| `src/i18n/messages/de/alarm.json:86-88`, `en/alarm.json:86-88` | Wortlaut DE/EN |
| `src/services/ampel_alarm.py:187-226` | `_art` (verschaerfung/sprung/entwarnung), `direction` increase/decrease am Wert; Hysterese für Tagestief/Sicht gespiegelt |
| `src/output/renderers/alert/model.py:108` | `AlertEvent.stufe_von/stufe_bis/art` |
| `.claude/hooks/deviation_alert_mail_validator.py:199-222` | erkennt Ereignisse am Farbpaar + Label, wortneutral; „Entwarnung/All clear“-Präfix wird abgeschnitten → Präfix muss bleiben |

## Existing Patterns

- Alle Nutzertexte über Katalog `t()` (ADR-0104), Protokoll-Token nie übersetzt.
- Kanal-Parität (ADR-0095): Mail und Telegram (rich) teilen `_ampel_satz`; SMS-Familie nutzt Token.

## Dependencies / Dependents (Tests mit Wortlaut)

- `tests/tdd/test_alarm_ampel_texte_alle_kanaele.py` (AC-18, Böen „gestiegen“/„zurückgegangen“)
- `tests/tdd/test_alarm_ampel_quellen_gedaechtnis_und_grenzen.py`, `test_2868_ampel_testluecken.py`,
  `test_alarm_ampel_randpfade.py`, `test_deviation_alert_mail_validator.py`
- Doku-Verträge: `docs/reference/renderer_email_spec.md`, `docs/reference/telegram_format.md`,
  Spec §4 von feat_2793_s2 (Wortlaut-Tabelle) — Abweichung braucht Nachtrag.
- Keine Golden-Datei unter `tests/golden/` enthält den Wortlaut.

## Existing Specs

- `docs/specs/modules/feat_2793_s2_alarm_stufenwechsel.md` §4 (Wortlaut), AC-3, AC-18, AC-20
- `docs/specs/modules/fix_3556_alarm_schwellen_puffer.md` (Hysterese, „Tagestief und Sicht gespiegelt“)

## Risks

- Wortlaut ist Produktentscheidung (Issue: „Soll fachlich klären“) → PO-Frage in Analyse.
- Alle vier Kanäle gleich: Mail + Telegram rich über denselben Satz; SMS-Token unverändert.
- Prüfer schneidet „Entwarnung “ ab — Präfix beibehalten.
- Tests mit festem Wortlaut müssen mitgezogen werden (Ratsche: kein stilles Lockern).

## Analysis

**Type:** Bug (Wortlaut), Ursache belegt: `src/i18n/messages/{de,en}/alarm.json:86,88` Wörter „gestiegen“/„rose“ und
„zurückgegangen“/„back“ beschreiben eine Richtung; `_ampel_satz` (`render.py:247`) wählt den Schlüssel nur nach `art`,
nie nach Metrik-Seite. Bei unterer Grenze (Tagestief `temperature_cold`, Sicht) widerspricht das dem Zahlenpaar.

**PO-Entscheidung 03.12.2026 (AskUserQuestion, im Issue #3631 dokumentiert):** „Ampelwort für alle“ —
Alarm „verschärft“/„worsened“, Entwarnung „entspannt“/„eased“, für alle Metriken gleich. Verworfen: Richtung am Wert;
neutral ohne Verb.

### Affected Files

| Datei | Change |
|---|---|
| `src/i18n/messages/de/alarm.json` (86, 88) | MODIFY Wortlaut |
| `src/i18n/messages/en/alarm.json` (86, 88) | MODIFY Wortlaut |
| `src/output/renderers/alert/render.py:248` | MODIFY nur Docstring (gestiegen → verschärft) |
| Tests mit festem Wortlaut (Kontext-Liste) | MODIFY Soll-Strings |
| neuer Test: Tagestief-Verschärfung + Entwarnung (unterer Grenzwert) über echten Kanal-Ausgang, DE/EN | CREATE |
| `docs/reference/renderer_email_spec.md`, `docs/reference/telegram_format.md`, Glossar `docs/reference/i18n_glossar.md` | MODIFY Wortlaut |
| `docs/specs/modules/feat_2793_s2_alarm_stufenwechsel.md` §4 | Nachtrag (Wortlaut abgelöst durch #3631) |

**Scope/Risk:** ~2 Katalogzeilen ×2 Sprachen + Tests/Doku, < 30 LoC Produktcode. Risiko niedrig: Satz wird in Mail-Kopf,
Mail-Urteil, Mail-Liste und Telegram rich gemeinsam gebaut (Kanal-Parität automatisch); SMS-Familie nutzt Token
`:X>Y` ohne Wort (unverändert). Mail-Prüfer erkennt Ereignisse am Farbpaar und schneidet Präfix „Entwarnung “/„All clear “
ab → Präfix bleibt, Prüfer unberührt (per Test bestätigen).

**Technical Approach:** Katalog ändern; kein Code-Zweig nach Metrik-Seite nötig. Renderer-Commit-Gate verlangt frischen
Modus-Matrix-Test + Validator; Staging-E2E über Abweichungs-Alarm-Testmail.

**Dependencies:** Spec feat_2793_s2 §4/AC-3/AC-18/AC-20 (Wortlaut), fix_3556 (Hysterese, unberührt).

**Open Questions:** keine. Nebenbefund Minuszeichen ausgelagert nach #3744 (Teil von #2261).

## TDD RED (Phase 5) — Hinweise für die Implementierung

- Neuer Test `tests/tdd/test_3631_ampel_satz_ampelwort.py` (AC-1/2/3/5/6/8/9); AC-6 (SMS-Token) ist Regressionsschutz und schon grün.
- Mitgezogene Bestandstests auf neuen Wortlaut: `test_alarm_ampel_texte_alle_kanaele.py` (AC-4), `test_alarm_ampel_quellen_gedaechtnis_und_grenzen.py`, `test_2868_ampel_testluecken.py`, `test_alarm_ampel_randpfade.py`, `test_alarm_folgt_ampel_stufenwechsel.py`, `test_deviation_alert_mail_validator.py` (AC-7).
- **Pflicht in GREEN:** Die Mail-Fixtures `tests/fixtures/mail/deviation_alert*.eml` sind aus dem echten Produktpfad gerendert und tragen noch den alten Wortlaut. Nach der Katalog-Änderung mit `uv run python tests/helpers/gen_deviation_alert_fixtures.py` neu erzeugen; erst dann werden die 7 roten Fälle in `test_deviation_alert_mail_validator.py` grün (Ankertexte dort stehen schon auf „verschärft“).
- RED-Beleg: 50 rot, alle wegen alter Wörter (gestiegen/zurückgegangen/rose/back from) bzw. Fixture-Anker; 301 grün.

## Stand nach Phase 6 (Übergabe)

- Umsetzung committet, Adversary VERIFIED (2 Runden, 6 Mutationen gefangen), Protokoll versioniert.
- Renderer-Mail-Gate: Abweichungs-Alarm (Trip, Vergleich, beide Schwellen-Varianten) und Radar als echte Gate-Mails ans Test-Postfach gesendet, alle Prüfer Exit 0 (lokaler Code, noch nicht Staging).
- `qa_gate.py --run` geht im Projekt nicht (kein test_command); Datei-Modus mit `test-run-output.txt` (621 passed, -v) genutzt.
- Nächster Schritt: /60-validate, dann /70-deploy (AC-7 live: Prüfer gegen echt zugestellte Staging-Mail).
