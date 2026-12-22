---
entity_id: feat_3924_telegram_sms_absolut
type: fast
created: 2026-12-22
updated: 2026-12-22
supersedes: [feat_2799_s7b2c_telegram_sms (relative Anzeige in Fuß und Token), feat_2799_s7b2f1_vorarbeit (erwartete Texte)]
superseded_by: [feat-3934-eine-zahl-je-grenze (Wertwahl)]
status: implemented
issue: 3924
epic: 2791
parent_issue: 2799
workflow: feat-3924-telegram-sms-absolut
adr: [ADR-0095, ADR-0104, ADR-0106, ADR-0127]
---

# Mini-Spec: Trip-Telegram und SMS zeigen Nullgrad- und Schneefallgrenze absolut (#3924, S7b2f2b)

## Approval

- [ ] Approved

## Purpose

PO-Entscheid 21.12.2026 (#2799 issuecomment-7905083106): Nullgrad- und Schneefallgrenze stehen in allen
Kanälen immer in Metern über Meer. Die hinter dem Schalter `AMPEL_LESER` vorbereitete relative Anzeige
in SMS, Premium-SMS und Telegram-Tagesfuß („FZ+900“, „+250 m über höchster Stelle“) wird deshalb durch
die absolute ersetzt. Der Schalter bleibt AUS (Umlegen: #3926), heutige Nachrichten bleiben byte-gleich.
Vorbild: `docs/specs/modules/feat_2799_s7b2f2a_absolut_mail.md` (#3923).

## Scope

**Wertwahl abgelöst durch #3934 (2026-12-22):** `docs/specs/fast/feat-3934-eine-zahl-je-grenze.md` (Punkte 1 bis 3, AC-3, AC-6).

1. **`src/output/tokens/builder.py`, FZ:** Der Schalter-Zweig in `_mk_inverse_min_metric` entfällt. Es gilt
   immer der heutige Pfad: Tiefstwert des Tages mit Stunde (`FZ2300@4`).
2. **`src/output/tokens/builder.py`, SL (nur mit Schalter):** `_sl_bezug` wird zum absoluten Tageswert ohne
   Stern: kleinster Tageswert, sofern > 0; sonst kleinster positiver Stundenwert; sonst kein Token
   (Werte <= 0 sind kein Wert, ADR-0127). `_bezug_wert`, `OHNE_BEZUG_MARKER` und dadurch ungenutzte Importe entfallen.
3. **`src/output/renderers/narrow.py`, Telegram-Tagesfuß (nur mit Schalter):** beide Grenzen absolut und mit
   derselben Zahl wie das SMS-Token: Nullgradgrenze = Tiefstwert des Tagesfensters, ohne Stundenwerte der
   Tageswert; Schneefallgrenze nach der Regel aus Punkt 2. `_tg_bezug_teil` und die `fmt_bezug_*`-Importe entfallen.
4. **`src/i18n/messages/{de,en}/telegram.json`:** `telegram.fuss.freezing_level_bezug` und
   `telegram.fuss.snowfall_limit_bezug` entfallen; neu `telegram.fuss.schneefallgrenze`:
   „Schneefallgrenze {hoehe} m“ / „Snow line {hoehe} m“. Die Nullgradgrenze nutzt `telegram.fuss.nullgradgrenze`.
5. **Doku:** Vermerk „Anzeige abgelöst 21.12.2026“ in den Teil-Specs s7b2c und s7b2f1;
   `docs/reference/renderer_email_spec.md` („Telegram und SMS folgen in S7b2c“) berichtigen.

**Tech-Lead-Entscheid zu Punkt 3 (weicht vom Intake-Entwurf am Issue ab):** Ohne Schalter zeigt der
Telegram-Fuß den Mittelwert des ersten Etappenabschnitts, die SMS den Tiefstwert. Mit Schalter nennen beide
den Tiefstwert (ADR-0095, derselbe Inhalt in jedem Kanal). Verworfen: der heutige Telegram-Mittelwert auch
mit Schalter (widersprüchliche Zahlen in zwei Kanälen); der schärfste Wert statt des Tiefstwerts (änderte
beim Umlegen die heutige SMS).

**Umfang:** 4 App-Dateien, ca. ±100 Zeilen. Keine Datenmigration, kein Endpunkt, keine neue Abhängigkeit.

**Nebenwirkung:** Die Orte-SMS nutzt denselben Token-Bau und wird hinter dem Schalter mit umgestellt.

**Nicht dabei:** Orte-Mail, Orte-Klartext, Orte-Telegram (#3925); Umlegen des Schalters, Entfernen von
`fmt_bezug_*`, `bezug_rel_sms`, `geteilt.bezug.*`, Validatoren (#3926).

## Acceptance Criteria

- **AC-1:** Given Schalter AUS (heutiger Stand), Trip mit und ohne bekannte höchste Stelle / When SMS, Premium-SMS und Telegram erzeugt werden / Then sind alle Ausgaben byte-gleich zum Stand vor der Änderung, ebenso Orte-SMS und Orte-Kompakt
  - Test: bestehende Tests „ohne Patch“ und Goldens unverändert grün, keine Golden-Datei im Diff.
- **AC-2:** Given Schalter AN (simuliert), höchste Stelle 2400 m, Nullgradgrenze 2800 m und um 14 Uhr 2650 m / When SMS und Premium-SMS in DE und EN erzeugt werden / Then lautet das Token `FZ2650@14`, ohne Vorzeichen und ohne Stern
  - Test: echter Versandweg über `NotificationService`, exakter Token je Kanal und Sprache.
- **AC-3:** Given Schalter AN und Schneefallgrenze mit Tageswert 2280 m / When SMS und Premium-SMS erzeugt werden / Then lautet das Token `SL2280`; bei Tageswert 0 und positiven Stundenwerten steht der kleinste positive Stundenwert, ohne positiven Wert entfällt das Token
  - Test: drei Varianten über den echten Versandweg.
- **AC-4:** Given Schalter AN, Nullgradgrenze 2650 m und Schneefallgrenze 2280 m / When Telegram in DE und EN erzeugt wird / Then enthält der Tagesfuß je genau einmal „0°C-Grenze 2650 m“ und danach „Schneefallgrenze 2280 m“ (EN „Freezing level 2650 m“, „Snow line 2280 m“), ohne Abstandstext; eine nicht gewählte oder wertlose Grenze erscheint nicht
  - Test: Fußtext exakt, kein „höchster Stelle“/„highest point“; Gegenprobe ohne Auswahl und mit Wert 0.
- **AC-5:** Given Schalter AN und eine Etappe ohne bekannte höchste Stelle / When SMS, Premium-SMS und Telegram erzeugt werden / Then stehen Token und Fußtexte wortgleich wie mit bekannter Höhe, ohne Stern und ohne „keine Höhe bekannt“/„no elevation known“
  - Test: Vergleich der Token und Fußteile mit und ohne Höhe, beide Sprachen.
- **AC-6:** Given Schalter AN und über den Tag wechselnde Werte (Vorlage Skitouren, Nullgradgrenze 3300, 2800 und 2500 m) / When SMS und Telegram erzeugt werden / Then nennen beide denselben Tiefstwert 2500 m, SMS mit dessen Stunde; ohne Stundenwerte zeigt Telegram den Tageswert
  - Test: Zahl aus SMS-Token gleich Zahl im Telegram-Fuß, für beide Grenzen; Rückfall-Variante.
- **AC-7:** Given Schalter AN und ein Ort mit bzw. ohne Höhe, Nullgradgrenze 2100 m / When Orte-SMS und ihre Vorschau in der Platzierungsansicht erzeugt werden / Then zeigen beide `FZ2100@8`
  - Test: echter Versandweg `compare_kanaltexte_rendern` gegen `_orte_sms_werte`.
- **AC-8:** Given der geänderte Textkatalog / When DE und EN geladen werden / Then haben beide dieselben Schlüssel, die zwei entfernten Schlüssel fehlen in beiden, und kein Render bricht an einem fehlenden Schlüssel ab
  - Test: vorhandener Katalog-Paritätstest plus Render aus AC-4 in beiden Sprachen.

## Test Plan

Auf absolut umschreiben (Schalter per `monkeypatch` auf `app.ampel.AMPEL_LESER`, kein Mock-Theater):
`tests/tdd/test_2799_s7b2c_telegram_sms.py`, `tests/tdd/test_2799_s7b2f1_vorarbeit.py`,
`tests/tdd/test_2799_s7b2d1_orte.py` (nur SMS-Erwartungen). Erst rot gegen den heutigen Code, dann grün.
Staging: Trip-SMS und Telegram bei Schalter AUS unverändert.

## Definition of Done

- [ ] AC-1 bis AC-8 grün, alle 6 CI-Checks grün.
- [ ] Renderer-Commit-Gate erfüllt, `/e2e-verify` auf Staging grün, Prod-Deploy mit Selftest Exit 0.

## Known Limitations

- Bis #3926 ist die neue Anzeige nur mit simuliertem Schalter sichtbar.
- Beim Umlegen wechselt der Telegram-Fuß vom Mittelwert zum Tiefstwert; #3926 führt das als sichtbare Änderung.

## Changelog

- 2026-12-22: Mini-Spec erstellt (#3924)
