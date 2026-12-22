---
entity_id: feat_3759_alarm_kurzform_zeilen
type: feature
created: 2026-12-05
updated: 2026-12-05
status: draft
supersedes: []
workflow: feat-3759-alarm-zeilen
version: "1.0"
tags: [telegram, kurzform, sms, alarm, radar, darstellung, "#3759", "#3706"]
---

# Telegram-Kurzform der Änderungs- und Radar-Alarme: ein Wertepaar je Zeile (#3759, Scheibe B aus #3706)

## Approval

- [ ] Approved

## Purpose

Folge-Scheibe B der freigegebenen Spec `feat_3706_telegram_kurzform_zeilen.md` (PO-Entscheidung 2026-12-02,
#3710). Änderungs- und Radar-Alarme (Trip und Orte) erscheinen bei Nutzern mit Telegram-Kurzform heute als eine
lange Zeile (der Alarm-SMS-Text). Danach: Kopf in einer eigenen Zeile, ein Wertepaar (Token) je Zeile, je Ort ein
Block, `[TEST]` und der Hinweis `+ amtl. Warnung s. E-Mail/Telegram` je eine eigene Zeile. Inhalt Zeichen für
Zeichen wie die Alarm-SMS. Trip-Briefing (A1) und Orte-Briefing (A2) sind schon so umgesetzt.

## Source

- **File:** `src/output/renderers/alert/render.py`, `src/services/alert_channel_texts.py`
- **Identifier:** `render_sms`, `_render_sms_body`, `_fit_tokens_with_overflow`, `_render_sms_onset`,
  `_render_sms_onset_multi`, `_render_sms_onset_shift_only`, `AlertChannelTexts`, `render_channel_texts`,
  `plan_telegram`

> **Schicht:** ausschließlich Python-Core. Kein Go, kein Frontend, keine Persistenz.
> **Kanäle:** E-Mail unverändert · SMS und Premium-SMS byte-gleich (Default-Trenner `" "`) · Telegram: nur die
> Kurzform ändert die Darstellung, Langform unverändert. Alle vier Kanäle behalten denselben Inhalt (ADR-0095).
> **Trip/Ortsvergleich:** derselbe geteilte Alarm-Baustein für Trip und Orte (Versand und Vorschau), kein neuer
> Baustein mit Pendant.
> **Mandantentrennung:** keine Nutzerdaten bewegt; nur gerenderter Text.

## Scope

- **LoC:** ~150-240 (Produktiv ~60-90, Rest Testumstellungen/Golden/Doku)
- **Files:** 2 Produktivdateien, dazu Tests, ggf. Goldens, 2 Doku-Dateien
- **Effort:** medium
- **Nicht im Scope:** amtliche Warnung/Entwarnung als eigener Alarm (#3760, Scheibe C).

## Definition of Done

- Änderungs- und Radar-Alarme (Trip + Orte) erscheinen in der Telegram-Kurzform mehrzeilig (AC-1 bis AC-6 grün).
- SMS, Premium-SMS, E-Mail und Telegram-Langform byte-gleich (AC-7), keine SMS-Golden-Freigabe geändert.
- Betroffene Kurzform-Goldens regeneriert, Freigabe-Vermerk `fachlich` mit Vorher/Nachher im Issue.
- `telegram_format.md` und `sms_format.md` fortgeschrieben.
- Staging-Kanalprüfung grün (AC-8), alle 6 CI-Checks grün, Prod-Deploy mit Selftest Exit 0.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `feat_3706_telegram_kurzform_zeilen.md` | Spec | Zeilenregeln 1-7, Ansatz V1, Kriterien Scheibe B |
| `tests/helpers/kurzform_zeilen.py` | Test-Helfer | `normalisiere`, `zeilen`, `bloecke` |
| `tests/helpers/alarm_fixture.py` | Test-Fixture | deterministische Alarm-Nachrichten |
| `src/services/notification_service.py`, `compare_alert_preview_service.py` | Verbraucher | Versand und Vorschau über `render_channel_texts` + `plan_telegram` (keine Änderung nötig) |
| ADR-0095, ADR-0104 | ADR | Kanal-Parität, Sprachunabhängigkeit der Kurzform |

## Implementation Details

Ansatz V1 der Mutter-Spec (Trenner-Parameter), Default = SMS (byte-gleich):

- `render_sms(..., telegram=False)` reicht einen Token-Trenner durch (`" "` SMS, `"\n"` Telegram, gleiche Länge).
  Blockgrenzen (Wechsel des `location_label` zwischen Ereignissen) werden mit einem Ein-Zeichen-Marker gebaut;
  er wird erst NACH Auswahl, `+k`-Zählung und hartem Endschnitt zu `"\n\n"` (Telegram) bzw. `" "` (SMS)
  aufgelöst. Damit trifft die Kürzung in SMS und Telegram dieselbe Entscheidung (Parität per Konstruktion).
- Köpfe: `X: ` wird in Telegram `X:` + Zeilenumbruch (Regel 2); Bündelkopf `Alpe Nord, Joch Mitte:` und
  Etappenkopf `S3-4 Seg 3-4, Ziel:` bleiben je eine Zeile. Verschärfungs-Token `UP a>b` und Nachtrags-Präfix
  `Erg` stehen je in einer eigenen Zeile.
- Blöcke: nur dort, wo Ereignisse einen Ort tragen (Orte-Änderungsalarm mit/ohne Ortsnummern, Orte-Radar-Bündel);
  Restmengen-Token bleibt im Block seines Ereignisses. Trip-Alarm = ein Block (genau ein Kopf).
- Überlauf ` +k`: eigene Zeile, im Blockfall eigener Schlussblock.
- Token mit innerem Leerzeichen (`G45->72@Do15 13-18`, `R11:30 2,5 h früher`, `TH now >@8:10 R2.5`,
  Zonen-Suffix ` km8-12`) bleiben eine Zeile (Regel 3).
- `AlertChannelTexts` bekommt `telegram_kurzform` (Default: `sms_body`, damit andere Konstruktionen gleich
  bleiben). `render_channel_texts` rendert sie mit demselben Limit; `[TEST] ` → `[TEST]` + Umbruch, Suffix
  ` + amtl. Warnung s. E-Mail/Telegram` → Umbruch + Hinweis. `plan_telegram(style="kurzform")` liefert dieses
  Feld (weiter genau eine Blase ohne parse_mode). `_embed_official_notices` (dataclasses.replace) erhält es.
- Bestehende Tests mit Byte-Gleichheit „Alarm-Telegram-Kurzform == SMS“ werden auf `normalisiere(tg) == sms`
  plus Mehrzeiligkeit umgestellt (Inhaltsaussage bleibt voll erhalten, wie in A1/A2).
- Doku: `telegram_format.md` (Variantenzeile Alarm-Kurzform), `sms_format.md` Hinweis.

## Expected Behavior

- **Input:** Änderungs- oder Radar-Alarm (Trip oder Orte, Versand oder Vorschau) an einen Nutzer mit
  Telegram-Kurzform, DE oder EN, optional Test-Alarm oder mit amtlichem Hinweis.
- **Output:** eine Telegram-Nachricht ohne parse_mode, mehrzeilig nach den Zeilenregeln; normalisiert == Alarm-SMS.
- **Side effects:** keine; SMS, Premium-SMS, E-Mail, Telegram-Langform unverändert.

## Test Plan

### Automated Tests (TDD RED)

- [ ] `tests/tdd/test_3706_b_alarm_zeilen.py` (liegt als `xfail(strict=True)` vor) – xfail-Marker entfällt mit GREEN
- [ ] Ergänzende RED-Tests: Trip-Radar-Einzelalarm (Kopf-Zeile, Token-Zeile, Parität), Überlauf `+k` als eigene
  Zeile mit gleicher Kürzung wie die SMS, Vorschau == Versand
- [ ] Bestehende SMS-/Premium-/Mail-/Langform-Tests und -Goldens unverändert grün (AC-7)

### Manuelle/Staging-Prüfung

- [ ] `/e2e-verify`: echte Zustellung eines Alarms in Telegram-Kurzform auf Staging, Prüfung Exit 0 (AC-8)

## Acceptance Criteria

- **AC-1:** Given ein Änderungsalarm eines Trips über mehrere Segmente (`S3-4 Seg 3-4, Ziel:`) mit mehreren
  Wertänderungen / When die Telegram-Kurzform erzeugt wird / Then steht der Kopf allein in der ersten Zeile, jedes
  Wertepaar in einer eigenen Zeile, und der Text ergibt normalisiert Zeichen für Zeichen die Alarm-SMS.
  - Test: Alarm-Fixture `abweichung_mehrfach`, exakte Zeilenliste und Paritäts-Vergleich.

- **AC-2:** Given ein Radar-Alarm eines Trips oder eines Orts-Vergleichs mit Beginn-Zeit / When die
  Telegram-Kurzform erzeugt wird / Then steht der Ort bzw. die Ortsnummer mit dem Radar-Token in einer Zeile je Ort,
  Token mit innerem Leerzeichen bleiben ungeteilt, und normalisiert ist der Text die Alarm-SMS.
  - Test: Fixture `regen_buendel` (Orte) und ein Trip-Radar-Einzelalarm; Parität und Zeilenstruktur.

- **AC-3:** Given ein Änderungs- oder Radar-Alarm eines Orts-Vergleichs mit mehreren Orten / When die
  Telegram-Kurzform erzeugt wird / Then beginnt jeder Ort nach dem ersten einen neuen Block mit genau einer
  Leerzeile davor; ein Bündelkopf wie `Alpe Nord, Joch Mitte:` bleibt eine Zeile.
  - Test: zwei Orte mit Ortsnummern ergeben genau zwei Blöcke `3:+R90@Do15 13-18` und `1:+G72@Do15 13-18`.

- **AC-4:** Given ein Test-Alarm mit Präfix `[TEST]` bzw. ein Alarm mit Hinweis
  `+ amtl. Warnung s. E-Mail/Telegram` / When die Telegram-Kurzform erzeugt wird / Then steht `[TEST]` allein in
  der ersten Zeile bzw. der Hinweis als eine einzige letzte Zeile.
  - Test: erste Zeile genau `[TEST]`; letzte Zeile genau der Hinweis; Parität bleibt.

- **AC-5:** Given ein Alarm, dessen Token die SMS-Grenze überschreiten / When SMS und Telegram-Kurzform erzeugt
  werden / Then entfallen in beiden dieselben Token, und der Überlauf `+k` steht im Telegram in einer eigenen Zeile.
  - Test: Alarm mit vielen Ereignissen; normalisierte Telegram-Form gleich der gekürzten SMS, letzte Zeile `+k`.

- **AC-6:** Given derselbe Alarm für einen Nutzer mit Sprache Deutsch und einen mit Englisch / When die
  Telegram-Kurzform erzeugt wird / Then sind Text und Zeilenstruktur identisch (ADR-0104).
  - Test: DE- und EN-Rendering von `regen_buendel` liefern denselben Telegram-Text.

- **AC-7:** Given bestehende Alarm-SMS, Premium-SMS, E-Mail und Telegram-Langform / When ein Alarm gerendert
  wird / Then sind diese Texte byte-gleich zum Stand vor der Änderung.
  - Test: bestehende Alarm-Goldens und SMS-/Langform-Tests laufen ohne neuen SMS-Freigabe-Vermerk grün.

- **AC-8:** Given ein Nutzer mit Telegram-Kurzform auf Staging / When ein Alarm echt zugestellt und mit
  `staging_kanal_pruefen --kanal telegram --stil kurzform` geprüft wird / Then besteht die Prüfung (Exit 0) ohne
  Änderung an Validator oder Hooks.
  - Test: Staging-Lauf in `/e2e-verify` mit Wegwerf-Nutzer.

## Known Limitations

- Telegram-Text ist je Blockgrenze ein Zeichen länger als die SMS; bei Telegram-Grenze 4096 ohne Wirkung.
- Die Zeilenstruktur prüft die Staging-Prüfung nicht (sie normalisiert); sie ist durch Python-Tests gesichert.
- Amtliche Warnung/Entwarnung als eigener Alarm bleibt bis Scheibe C (#3760) einzeilig.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** reine Darstellungsänderung der Kurzform innerhalb der freigegebenen Spec #3706; Inhalt bleibt
  SMS-gleich (ADR-0104 unberührt), dokumentiert in `telegram_format.md`.

## Changelog

- 2026-12-05: Initial spec (Scheibe B aus `feat_3706_telegram_kurzform_zeilen.md`, Issue #3759).
