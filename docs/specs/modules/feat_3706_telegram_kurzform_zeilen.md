---
entity_id: feat_3706_telegram_kurzform_zeilen
type: feature
created: 2026-12-03
updated: 2026-12-03
status: draft
workflow: feat-3706-kurzform-zeilen
version: "1.0"
tags: [telegram, kurzform, sms, darstellung, "#3706", "#3710"]
---

# Telegram-Kurzform: SMS-Text unverändert, aber ein Wertepaar je Zeile (#3706)

## Approval

- [ ] Approved

## Purpose

Die Telegram-Kurzform (`telegram_style == "kurzform"`) zeigt heute den SMS-Text als eine lange Zeile. Sie soll
inhaltlich identisch zur SMS bleiben (PO-Entscheidung 2026-12-02, #3710), aber lesbar werden: ein Wertepaar
(Token) je Zeile, je Ort bzw. Etappe ein Block mit Leerzeile davor. Die Kurzform bleibt Claudes kostenloser
SMS-Prüfweg; deshalb gilt die Paritäts-Zusicherung: Umbrüche und Leerzeilen, je Folge zu einem Leerzeichen
normalisiert, ergeben den SMS-Text Zeichen für Zeichen.

## Source

- **File:** `src/output/tokens/render.py`, `src/output/renderers/sms_trip.py`, `src/output/renderers/orte_sms.py`,
  `src/output/renderers/alert/render.py`, `src/output/renderers/alert/official_alerts.py`,
  `src/services/alert_channel_texts.py`, `src/services/compare_briefing_aufbau.py`,
  `src/services/notification_service.py`
- **Identifier:** SMS-Token-Renderer (`_draw`, `format_sms`, `render_sms`, `_fit_tokens_with_overflow`,
  `_sms_pack`, `plan_telegram`, `official_telegram_text`) mit neuem Trenner-Parameter

> **Schicht:** ausschließlich Python-Core (`src/output/`, `src/services/`). Kein Go, kein Frontend, keine
> Persistenz-Änderung. Die Prüfwerkzeug-Anpassung liegt in `.claude/tools/` (kein Hook).

> **Kanäle:** E-Mail unverändert · Premium-SMS unverändert (`report.premium_sms_text`) · SMS byte-gleich
> (Trenner-Default `" "`) · Telegram: nur die Kurzform-Darstellung ändert sich, die Langform (`rich`) bleibt
> unverändert. Alle vier Kanäle liefern weiter denselben Inhalt (ADR-0095).
> **Trip/Ortsvergleich:** beide Seiten werden in derselben Änderung angepasst, kein einseitiger Baustein.
> **Mandantentrennung:** keine Nutzerdaten bewegt; es ändert sich nur der gerenderte Text.

## Scope

- **LoC:** 350-450 (Produktivcode ca. 250-300, Tests/Goldens/Doku der Rest)
- **Files:** 9-11 Produktiv- und Werkzeugdateien, dazu rund 12 angepasste Tests und ca. 8 Goldens
- **Effort:** high (in fünf Scheiben A0, A1, A2, B, C, je ≤5 Produktivdateien und ≤250 LoC)
- **Lieferschnitt (2026-12-03):** #3706 liefert A0 + A1 (Trip-Briefing). A2 → #3758, B → #3759, C → #3760,
  je eigener PR mit dieser Spec als Grundlage (≤250 LoC je Lieferung). Die Kriterien der Folge-Scheiben stehen
  im Abschnitt „Folge-Scheiben (eigene Issues)“; deren RED-Tests stehen bis dahin als `xfail(strict=True)` mit
  Verweis auf das Folge-Issue.

## Definition of Done

- Scheiben A0 (Staging-Werkzeug) und A1 (Trip-Briefing) ausgeliefert; das Trip-Briefing erscheint in der Telegram-Kurzform mehrzeilig nach den Zeilenregeln.
- Paritäts-Test (AC-1) und SMS-Byte-Gleichheit (AC-6) grün; alle bestehenden SMS-Goldens unverändert.
- Telegram-Kurzform-Goldens des Trip-Briefings regeneriert und mit Golden-Freigabe `fachlich` (PO-Vorschau vorher/nachher) vermerkt.
- `docs/reference/telegram_format.md` (Zeilenumbruch-Regel + Historie) und `sms_format.md` §3.4e/§5b für das Trip-Briefing fortgeschrieben.
- Staging-Kanalprüfung der Telegram-Kurzform grün (AC-16), alle 6 CI-Checks grün.
- Folge-Scheiben A2, B, C (Orte-Briefing, Änderungs-/Radar-Alarm, amtliche Warnung/Entwarnung) werden per Issue #3758, #3759, #3760 verfolgt und sind nicht Teil dieser Lieferung.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `docs/reference/sms_format.md` §3.4e/§5b | Doku | Kurzform folgt der SMS-Auswahl; Hinweis auf Zeilenregel |
| `docs/reference/telegram_format.md` | Doku | Varianten-Tabelle, Zeilenumbruch-Regel, Änderungshistorie |
| `src/output/tokens/builder.py` (`_sanitize_stage_name`) | Modul | Etappenname mit Leerzeichen, `km0-11` bleibt Teil des Kopfs |
| ADR-0104 | ADR | Kurzform sprachunabhängig |
| ADR-0095, ADR-0134 | ADR | Kanal-Parität, Telegram-Orte je Ort |
| `.claude/tools/staging_kanal_pruefen.py` | Werkzeug | Staging-Prüfung (siehe Abschnitt Staging-Prüfung) |
| `tests/golden/FREIGABE.json` | Manifest | Golden-Freigabe `fachlich` |

## Implementation Details

**Ansatz V1 „Trenner-Parameter“ (Tech-Lead-Entscheidung 2026-12-03).** Die SMS-Renderer halten die Token ohnehin
als Liste und kürzen tokenweise, gemessen am gejointen String. Sie bekommen einen Trenner: `" "` für SMS
(Default, daher byte-gleich), `"\n"` für die Telegram-Kurzform. Beide Trenner haben die Länge 1; alle
Kürzungs- und Fallback-Entscheidungen sind damit in beiden Ausgaben identisch (Parität per Konstruktion).
Blockgrenzen (Ort/Etappe) werden mit einem eigenen Ein-Zeichen-Marker gebaut und erst am Ende zu `"\n\n"`
(Telegram) bzw. `" "` (SMS) aufgelöst. Das 160-Zeichen-Budget wird auf der SMS-Form gemessen; der Telegram-Text
ist um ein Zeichen je Blockgrenze länger, das ist bei parse_mode=None und Grenze 4096 unkritisch.

Verworfen: V2 (fertigen SMS-String nachträglich zerlegen) wegen doppelter Token-Grammatik und stiller
Fehlumbrüche bei Etappennamen mit Leerzeichen, Onset-Text und Warnorten; V3 (Rückgabe als Zeilenliste) wegen
str→list-Schnittstellenbruch. V2 lebt nur als Test-Helfer `normalisiere(tg) = re.sub(r"\s*\n+\s*", " ", tg)`.

**Zeilenregeln (Format-Detailfragen sind vom PO an Claude delegiert, hier festgelegt):**

1. Ein Token (Wertepaar) je Zeile.
2. Der Kopf bleibt eine Zeile, auch mit Leerzeichen: `S3 Seg 3:`, `S3-4 Seg 3-4, Ziel:`,
   `Alpe Nord, Joch Mitte:`, Etappenname inkl. `km0-11` (Trip-Briefing: Name ohne Doppelpunkt, wie in der SMS).
3. Token mit innerem Leerzeichen bleiben eine Zeile: `G45->72@Do15 13-18`, `R11:30 2,5 h früher`,
   amtliche Warnung = Token + Zeit + Orte (`CD:L Di17-Mi10 Zugspitze+Garmisch`, eine Zeile je Warnung).
4. Je Ort bzw. Etappe ein Block; zwischen Blöcken genau eine Leerzeile (`O1 … Leerzeile … O2`).
5. `[TEST]` (Präfix aus `alert_channel_texts.py`) steht ungeteilt in einer eigenen ersten Zeile; der Anhang
   `+ amtl. Warnung s. E-Mail/Telegram` ist eine einzige Zeile. Das `+`-Präfix der Entwarnung bleibt am ersten Token.
6. Einzeltoken wie `VR:-VT:-`, `X?`, `R now`, `+k Orte` und `DBG[...]` bleiben je eine Zeile.
7. Die Kurzform bleibt sprachunabhängig (ADR-0104); die Zeilenstruktur ist in DE und EN identisch.

**Zweites Textfeld statt Umbau von `sms_text`:** `report.sms_text` (auch gelesen von `preview_service.py:281`,
`placements_view_service.py:493-495`, Premium-SMS und SMS-Versand) bleibt unverändert. Für Telegram kommt
`telegram_kurzform_text` neben `sms_text` in `models.py`; nur `notification_service.py` (Trip-Briefing-Versand
der Kurzform) liest das neue Feld. Klärung der offenen Fragen aus der Analyse (Code geprüft):

- Trip-Briefing: `SMSTripFormatter.format_sms` bekommt genau einen `stage_name`; die SMS hat also genau einen
  Kopf (eine Etappe). Mehrere Blöcke entstehen nur im Orte-Briefing und in Alarmen mit mehreren Segmenten.
- Leser von `report.sms_text` außerhalb Telegram (`premium_sms.py`, `preview_service.py`,
  `placements_view_service.py`, `notification_service.py` SMS- und Premium-Zweig) bleiben auf dem SMS-Text;
  die SMS-Vorschau zeigt weiter die SMS.
- Ad-hoc-Befehlsantworten (`trip_command_processor.py`) folgen eigenem Format §5a und sind nicht betroffen.
- Test-Inventur per grep (`assert … Telegram … == … SMS`): 23 Testdateien mit 32 Fundstellen. Davon werden die
  mit Telegram-Kurzform-Bezug umgestellt auf `normalisiere(tg) == sms` plus Zeilenstruktur-Assert;
  Fundstellen ohne Kurzform-Bezug (z. B. SMS-gegen-Premium) bleiben. Die endgültige Liste je Scheibe ist
  der erste Schritt der Scheibe (grep wiederholen, Treffer in die Scheiben-PR-Beschreibung).

### Staging-Prüfung ohne Hook-Änderung (Ergebnis der Code-Prüfung)

`kanal_validator.py` normalisiert die Kurzform nicht: `_telegram_texte` (Z. 713-723) reicht den Text roh weiter,
`pruefe_kurzstil_orte` (`_telegram_pruefung_orte.py:672`) lehnt `"\n"` ab, `_kanal_parser.py` splittet an `" "`.
Der Validator liest aber in der Praxis nie die Mitschrift selbst, sondern eine Textdatei, die
`.claude/tools/staging_kanal_pruefen.py::_pruefe_telegram` (Z. 247-250, **kein Hook**) aus den Mitschrift-
Einträgen schreibt und per `--text-datei` übergibt. Dort wird bei `stil == "kurzform"` der Text vor dem Schreiben
mit `re.sub(r"\s*\n+\s*", " ", text)` normalisiert. Der Validator und die Gate-Config bleiben unverändert, es
braucht keinen PO-Override und keine Scheibe D. Zusatznutzen: die Normalisierung ist genau die Paritäts-
Operation; die Staging-Prüfung beweist damit nebenbei Telegram == SMS-Struktur. Die Zeilenstruktur selbst
prüfen die Python-Tests (AC-7 bis AC-9), nicht der Validator.

Geprüft (Tech Lead, 2026-12-03): Die Infrastruktur-Sperre des Edit-Gates umfasst nur `.claude/hooks/` und
`.claude/agents/`; das Projekt ergänzt keine Pfade. `.claude/tools/` ist frei. Fallback nur für den Fall,
dass sich das ändert: Die Normalisierung wird
in ein Nicht-Hook-Modul (`src/output/tokens/kurzform_zeilen.py`, ohnehin Heimat der Helper-Funktion) gelegt,
das das Werkzeug importiert. Eine Hook-Änderung ist ausgeschlossen.

### Umsetzungsscheiben (Reihenfolge A0 → A1 → A2 → B → C, je eigener PR, je TDD RED zuerst)

| Scheibe | Inhalt | Produktivdateien | Tests (RED zuerst) |
|---|---|---|---|
| A0 Staging-Werkzeug (vorab) | `staging_kanal_pruefen.py` (Kurzform vor der Prüfung zu einer Zeile normalisieren; bei heutigem einzeiligem Text wirkungslos) | 1 | `test_3573_staging_kanal_pruefen.py` (Mehrzeilen-Fall) |
| A1 Trip-Briefing | `tokens/render.py` (`_draw`-Trenner), `sms_trip.py`, `trip_report.py` + `models.py` (`telegram_kurzform_text`), `notification_service.py` (Versand) | 5 | `test_telegram_kurzstil_trip_briefing.py`, `test_trip_briefing_aufbau.py`, Goldens `trip_briefing_aufbau/versand_*_kurzform.telegram.txt` |
| A2 Orte-Briefing | `orte_sms.py`, `comparison.py` (`_sms_fit_locations`, Blockmarker je Ort), `compare_briefing_aufbau.py` (`compare_kanaltexte_rendern`) | 3 | `test_compare_briefing_aufbau.py`, `test_3172_orte_sms_token_zeile.py`, `test_3710_telegram_orte_steckbrief.py`/`_versand.py`, Goldens `vergleichs_mail/telegram_sms.{de,en}.txt`, `compare_briefing_aufbau/versand_kurzform.telegram.txt` |
| B Änderungs-/Radar-Alarm | `alert/render.py` (`_fit_tokens_with_overflow`, Onset-Zweige), `alert_channel_texts.py` (`plan_telegram`, `[TEST]`), `compare_alert_preview_service.py` | 3 | `test_telegram_kurzstil_trip_alert.py`, `test_alarm_kurzform_unabhaengig_von_kanal_auswahl.py`, `test_alert_etappen_praefix_kurzform.py`, `test_fix_1767_nowcast_mehrort_kurzform.py`, `test_onset_menge_kanalparitaet.py` |
| C Amtlich + Entwarnung | `alert/official_alerts.py` (`_sms_pack`, Fallback-Leiter, Entwarnblock), `alert_channel_texts.py` (`official_telegram_text`), `notification_service.py` (Trip- und Orte-Versand, Entwarn-Kanalwahl) | 3 | `test_telegram_kurzstil_compare_official_alert.py`, `test_slf_bulletin_kanaele.py`, `tests/golden/test_amtliche_warnungen_golden.py` |

Umfang je Scheibe ≤250 LoC (inkl. Tests), je ≤5 Produktivdateien. A0 geht vorab mit A1 in denselben
Auftrag, als erster eigener PR: Normalisieren eines einzeiligen Texts ist die Identität, deshalb ist A0 allein
wirkungslos und macht die Staging-Prüfung für alle folgenden Scheiben mehrzeilenfest. Doku
(`telegram_format.md`, `sms_format.md`) wird mit je einer Scheibe fortgeschrieben (A1 Regel + Historie,
A2/B/C Variantenzeilen). Aufwand am größten in B und C (Onset-Zweige und Fallback-Leiter bauen per f-String).
Nach jeder Scheibe: Golden-Regenerierung, Freigabe-Vermerk, CI-Lauf; jede Scheibe ist für sich ausspielbar,
die nicht umgestellten Textarten bleiben bis dahin einzeilig (zulässig, da Normalisierung dort Identität ist).

## Expected Behavior

- **Input:** Telegram-Kurzform-Versand eines Trip-Briefings an einen Nutzer mit `telegram_style == "kurzform"` (Orte-Briefing, Alarme, amtliche Warnung und Entwarnung: siehe Folge-Scheiben).
- **Output:** derselbe Inhalt wie die SMS, mit Zeilenumbrüchen nach den Zeilenregeln oben.
- **Side effects:** keine; SMS, Premium-SMS und E-Mail unverändert; keine neuen Settings-Schlüssel.

## Test Plan

### Automated Tests (TDD RED)

- [ ] Paritäts-Test je Textart (Trip-Briefing, Orte-Briefing, Alarm Trip/Orte, Warnung, Entwarnung) mit echtem
  Renderer-Lauf aus Fixture-Wetterdaten, vor Umsetzung rot (Telegram ist einzeilig, Zeilen-Assert schlägt fehl)
- [ ] Zeilenstruktur-Tests gegen die Beispiele aus der Bibliothek (`G45->72@Do15 13-18`, `R11:30 2,5 h früher`)
- [ ] Kürzungs-Test mit absichtlich überlangem Briefing (Budget 160) in beiden Trennern
- [ ] SMS-Goldens unverändert (bestehende Dateien, kein Vermerk-Update)
- [ ] Staging-Werkzeug-Test: Mehrzeiliger Kurzform-Text wird normalisiert an den Validator gereicht (Trip + Orte)
- [ ] Zwei-Sprachen-Test (DE/EN) gleiche Zeilenstruktur

## Acceptance Criteria

Gilt für die Lieferung #3706 (Scheiben A0 + A1, Trip-Briefing). Die Kriterien der Folge-Scheiben stehen im
nächsten Abschnitt.

- **AC-1:** Given ein Trip-Briefing im Kurzstil mit Etappe und mehreren Werten / When der Telegram-Kurzform-Text
  erzeugt wird / Then ergibt der Text mit je Umbruch-Folge zu einem Leerzeichen normalisiert
  (`re.sub(r"\s*\n+\s*", " ", tg)`) exakt den SMS-Text Zeichen für Zeichen.
  - Test: Echter Briefing-Lauf liefert beide Texte; Gleichheit nach Normalisierung, Telegram enthält mehrere Zeilen.

- **AC-6:** Given die bestehenden SMS-Goldens und SMS-Tests / When die SMS aller Textarten gerendert wird / Then
  ist jede SMS byte-gleich zum Stand vor der Änderung, ohne dass ein SMS-Golden neu freigegeben wird.
  - Test: bestehende SMS-Golden-Tests laufen unverändert grün; kein Eintrag für SMS-Dateien in `FREIGABE.json` geändert.

- **AC-7:** Given ein Trip-Briefing mit mehreren Werten / When die Telegram-Kurzform erzeugt wird / Then steht
  jedes Wertepaar (Token) in einer eigenen Zeile.
  - Test: Zeilen des Texts gegen die erwartete Token-Liste (`TH:L->H+HL@17`, `R4->12.5@Mi16`, `Rest6@Fr20`).

- **AC-8:** Given der Etappenkopf eines Trip-Briefings mit Etappenname inklusive Leerzeichen und `km0-11` / When
  die Telegram-Kurzform erzeugt wird / Then bleibt der Etappenkopf samt Etappenname eine einzige Zeile.
  - Test: Kopfzeile ist unverändert als ganze Zeile im Text enthalten, ohne Umbruch darin.

- **AC-9:** Given ein Trip-Briefing mit Token mit innerem Leerzeichen (z. B. `G45->72@Do15 13-18`) / When die
  Telegram-Kurzform erzeugt wird / Then bleibt jedes dieser Token genau eine Zeile.
  - Test: jede solche Zeile steht vollständig in einer Zeile, nie auf zwei verteilt.

- **AC-12:** Given ein Nutzer mit Sprache Deutsch und einer mit Englisch, beide im Kurzstil / When dasselbe
  Trip-Briefing gerendert wird / Then sind Token und Zeilenstruktur identisch (Kurzform bleibt sprachunabhängig,
  ADR-0104), nur Etappennamen können abweichen.
  - Test: DE/EN-Rendering gleicher Fixture; Zeilen-Muster (Token-Liste, Leerzeilenpositionen) gleich.

- **AC-13:** Given ein Trip-Briefing, das die 160-Zeichen-Grenze überschreitet / When SMS und Telegram-Kurzform
  erzeugt werden / Then entfallen in beiden dieselben Token (identische Kürzungsentscheidung).
  - Test: Überlast-Fixture; Token-Mengen von SMS und normalisiertem Telegram gleich, Länge SMS ≤160.

- **AC-14:** Given Nutzer mit Telegram-Langform (`rich`), E-Mail und Premium-SMS / When Briefing und Alarm
  versendet werden / Then bleiben deren Texte unverändert zum Stand vor der Änderung.
  - Test: bestehende Goldens und Versand-Tests für Langform, E-Mail und Premium-SMS laufen unverändert grün.

- **AC-15:** Given die SMS-Vorschau und Ad-hoc-Befehlsantworten im Kurzstil / When sie aufgerufen werden / Then
  zeigen sie weiterhin den SMS-Text einzeilig wie bisher.
  - Test: Vorschau-Endpoint liefert den SMS-Text unverändert; Befehlsantwort-Test unverändert grün.

- **AC-16:** Given ein mehrzeiliger Telegram-Kurzform-Text in der Staging-Mitschrift / When
  `staging_kanal_pruefen.py` die Telegram-Prüfung für Trip und Orte aufruft / Then liegt dem Validator ein
  normalisierter einzeiliger Text vor und die Prüfung besteht, ohne Änderung an `kanal_validator.py` und den
  Hook-Dateien.
  - Test: Werkzeug mit Test-Mitschrift (mehrzeiliger Kurzform-Eintrag), Validator-Runner-Aufruf bekommt den
    normalisierten Text; Exit 0; Hook-Dateien unverändert (git diff leer).

## Folge-Scheiben (eigene Issues)

Die folgenden Kriterien gehören zu den Folge-Scheiben A2, B und C und werden dort mit je eigenem PR
nachgewiesen (Umfangsgrenze ≤250 LoC je Lieferung). Sie sind bewusst keine Acceptance-Criteria-Bullets dieser
Lieferung. Ihre RED-Tests stehen bis dahin als `xfail(strict=True)` mit Verweis auf das jeweilige Issue.

| Scheibe | Issue | Kriterien (Wortlaut) |
|---|---|---|
| A2 Orte-Briefing | #3758 | AC-2: Given ein Orte-Briefing mit mindestens drei Orten im Kurzstil / When die Telegram-Kurzform erzeugt wird / Then ist der normalisierte Text gleich dem Orte-SMS-Text Zeichen für Zeichen, auch bei gekürzten Orten (`+k Orte`, `X?`). Test: Orte-Briefing mit Budget-Überlauf; Paritäts-Vergleich nach Normalisierung. |
| A2 Orte-Briefing | #3758 | AC-10 (Orte-Anteil): Given ein Orte-Briefing mit mehreren Orten / When die Telegram-Kurzform erzeugt wird / Then beginnt jeder Ort nach dem ersten einen neuen Block mit genau einer Leerzeile davor. Test: Text an Leerzeilen teilen ergibt genau einen Block je Ort, nie zwei Leerzeilen hintereinander. |
| A2 Orte-Briefing | #3758 | Orte-Anteile von AC-8, AC-9, AC-12, AC-13: Kopfzeilen `Alpe Nord, Joch Mitte:` bleiben eine Zeile (AC-8); Token mit innerem Leerzeichen bleiben je eine Zeile (AC-9); DE/EN-Orte-Briefing hat gleiche Token und Zeilenstruktur, nur Ortsnamen können abweichen (AC-12); bei Überschreitung der 160-Zeichen-Grenze entfallen in SMS und Telegram-Kurzform dieselben Token (AC-13). |
| B Änderungs-/Radar-Alarm | #3759 | AC-3: Given ein Änderungs- oder Radar-Alarm eines Trips mit mehreren Segmenten und Onset-Angaben / When die Telegram-Kurzform erzeugt wird / Then ist der normalisierte Text gleich dem Alarm-SMS-Text Zeichen für Zeichen. Test: Alarm-Lauf mit Änderung und Radar-Onset; Paritäts-Vergleich. |
| B Änderungs-/Radar-Alarm | #3759 | AC-4: Given ein Änderungs- oder Radar-Alarm eines Orts-Vergleichs (`1:R@14:05 3:R@14:40`, `1:+G55:Y>O`) / When die Telegram-Kurzform erzeugt wird / Then ist der normalisierte Text gleich dem Orte-Alarm-SMS-Text Zeichen für Zeichen. Test: Orte-Alarm-Lauf; Paritäts-Vergleich. |
| B Änderungs-/Radar-Alarm | #3759 | AC-10 (Alarm-Anteil): Given ein Alarm mit mehreren Orten bzw. Etappen / When die Telegram-Kurzform erzeugt wird / Then beginnt jeder Ort bzw. jede Etappe nach dem ersten einen neuen Block mit genau einer Leerzeile davor. |
| B Änderungs-/Radar-Alarm | #3759 | AC-11: Given ein Test-Alarm mit Präfix `[TEST]` und ein Alarm mit Hinweis `+ amtl. Warnung s. E-Mail/Telegram` / When die Telegram-Kurzform erzeugt wird / Then steht `[TEST]` ungeteilt in der ersten Zeile und der Hinweis als eine einzige Zeile. Test: erste Zeile ist genau `[TEST]`; der Hinweis erscheint als vollständige Zeile. |
| B Änderungs-/Radar-Alarm | #3759 | Alarm-Anteile von AC-8, AC-9, AC-12, AC-13: Kopfzeilen `S3 Seg 3:`, `S3-4 Seg 3-4, Ziel:` bleiben je eine Zeile (AC-8); Token wie `R11:30 2,5 h früher` bleiben je eine Zeile (AC-9); Zeilenstruktur der Alarme in DE und EN identisch (AC-12); identische Kürzungsentscheidung in SMS und Telegram-Kurzform bei Überlast (AC-13). |
| C Amtlich + Entwarnung | #3760 | AC-5: Given eine amtliche Warnung mit mehreren Warnungen und Orten sowie eine Entwarnung (Trip und Orte) / When die Telegram-Kurzform erzeugt wird / Then ist der normalisierte Text gleich dem SMS-Text Zeichen für Zeichen, und das `+`-Präfix der Entwarnung steht am ersten Token. Test: Warnung und Entwarnung je Trip und Orte; Paritäts-Vergleich. |
| C Amtlich + Entwarnung | #3760 | Warnungs-Anteile von AC-9, AC-12, AC-13: eine amtliche Warnung mit Zeit und Orten (`CD:L Di17-Mi10 Zugspitze+Garmisch`) bleibt eine Zeile je Warnung (AC-9); Zeilenstruktur von Warnung und Entwarnung in DE und EN identisch (AC-12); identische Kürzungsentscheidung der Fallback-Leiter in SMS und Telegram-Kurzform (AC-13). |

## Known Limitations

- **Golden-Freigabe `fachlich`:** Die Telegram-Kurzform-Goldens ändern sich für Nutzer sichtbar. Vor dem
  Vermerk legt Claude dem PO die Vorschauseite (vorher/nachher) vor (`gates_und_ratschen.md` §Golden-Freigabe);
  erst nach seinem Ja wird `FREIGABE.json` fortgeschrieben. Das ist ein bewusster Ablaufpunkt je Scheibe, die
  PO-Freigabe der Format-Optik ist durch seine Entscheidung vom 2026-12-02 grundsätzlich gegeben, die Golden-
  Vorschau bleibt Pflicht.
- Telegram-Text ist ein Zeichen je Blockgrenze länger als die SMS (`\n\n` statt `" "`); bei Grenze 4096 ohne Wirkung.
- Die Zeilenstruktur prüft die Staging-Prüfung nicht (sie normalisiert); sie ist durch Python-Tests gesichert.
- Alte Spezifikationen mit Byte-Gleichheit Telegram-Kurzform == SMS (`feat_1260_telegram_kurzstil.md`,
  `telegram_kurzform_sms_auswahl_2455.md` AC-5, `docs/specs/fast/fix-2455-nachpruefung.md` AC-1/2,
  `feat_3172_orte_sms_token_zeile.md` AC-7) gelten ab dieser Spec als „normalisiert gleich“. Die Inhaltsaussage
  bleibt in voller Stärke; ein Hinweis wird im Changelog der alten Specs ergänzt.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Der Inhalt der Kurzform bleibt identisch zur SMS (Entscheidung #2422 S5, ADR-0104 unberührt);
  geändert wird nur die Zeilenumbruch-Darstellung, dokumentiert in `docs/reference/telegram_format.md`
  (Zeilenumbruch-Regel + Änderungshistorie) und als Hinweis in `docs/reference/sms_format.md` §3.4e/§5b.

## Changelog

- 2026-12-03: Initial spec created (Issue #3706, Trenner-Parameter V1, Scheiben A1/A2/B/C, Staging-Prüfung
  über Werkzeug-Normalisierung statt Hook-Änderung)
- 2026-12-03: Pflicht-Abschnitte Scope und Definition of Done ergänzt; Werkzeug-Normalisierung als eigene
  Vorab-Scheibe A0, damit A1 bei 5 Produktivdateien bleibt und die Staging-Prüfung vor der ersten mehrzeiligen
  Ausgabe mehrzeilenfest ist.
- 2026-12-03: Lieferschnitt #3706 = A0 + A1 (Trip-Briefing). A2/B/C als eigene Specs-Grundlage in
  #3758/#3759/#3760; deren Kriterien stehen im Abschnitt „Folge-Scheiben (eigene Issues)“, die ACs dieser Spec
  sind auf AC-1, AC-6, AC-7, AC-8, AC-9, AC-12 bis AC-16 eingeengt (AC-7/8/9/12/13 auf das Trip-Briefing).
