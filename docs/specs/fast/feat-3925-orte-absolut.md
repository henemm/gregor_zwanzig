---
entity_id: feat_3925_orte_absolut
type: fast
created: 2026-12-22
updated: 2026-12-22
supersedes: [feat_2799_s7b2d1_orte (relative Anzeige), feat_2799_s7b2d2_orte_html (relative Anzeige)]
superseded_by: [feat-3934-eine-zahl-je-grenze (Wertwahl)]
status: implemented
issue: 3925
epic: 2791
parent_issue: 2799
workflow: feat-3925-orte-absolut
adr: [ADR-0095, ADR-0104, ADR-0106, ADR-0127]
---

# Mini-Spec: Orte-Mail und Orte-Telegram zeigen Nullgrad- und Schneefallgrenze absolut (#3925, S7b2f2c)

## Approval

- [ ] Approved

## Purpose

PO-Entscheid 21.12.2026 (#2799 issuecomment-7905083106): Nullgrad- und Schneefallgrenze stehen in allen
Kanälen immer in Metern über Meer. Die hinter dem Schalter `AMPEL_LESER` vorbereitete relative Anzeige der
Orte-Übersicht („−120 m unter Ortshöhe (2280 m)“) wird durch „2280 m“ ersetzt; die Färbung bleibt intern
relativ zur Ortshöhe. Der Schalter bleibt AUS (Umlegen: #3926), heutige Nachrichten bleiben byte-gleich.
Vorbild: `docs/specs/fast/feat-3924-telegram-sms-absolut.md`.

## Scope

**Wertwahl abgelöst durch #3934 (2026-12-22):** `docs/specs/fast/feat-3934-eine-zahl-je-grenze.md` (Punkte 2 und 3).

1. **`src/output/renderers/email/compare_html.py`, `_bezug_zelle`** (gemeinsame Quelle für Orte-Mail HTML,
   Klartext, Kompakt und Orte-Telegram): Der Text ist der absolute Wert in der heutigen Form `2280 m`.
   `fmt_bezug_wert` und `fmt_bezug_hinweis` werden dort nicht mehr verwendet.
2. **Wertwahl:** Ist der schärfste Stundenwert nach der Ampel gelb oder schlechter, wird er gezeigt (wie in
   S7b2d1 freigegeben). Sonst gilt `tagesgrenze_m`, dieselbe Zahl wie in SMS und Trip-Telegram. Die Stufe
   wird immer aus der angezeigten Zahl gebildet.
3. **Ort ohne Höhe:** `tagesgrenze_m`, keine Stufe, kein Hinweistext, kein Stern.
4. **Unverändert:** „kein Wert“ bleibt `(None, None)` (Schneefallgrenze <= 0 ist kein Wert, ADR-0127); ohne
   Stundenwerte gilt der Tageswert.
5. **Kommentare und Docstrings** „relativ zur Ortshoehe“ in `compare_html.py`, `comparison.py` und
   `compact_compare.py` an die absolute Anzeige anpassen.
6. **Doku:** Vermerk „Anzeige abgelöst 21.12.2026“ in `feat_2799_s7b2d1_orte.md` und
   `feat_2799_s7b2d2_orte_html.md`; `docs/reference/renderer_email_spec.md` um die Orte-Mail ergänzen.

**Tech-Lead-Entscheid zu Punkt 2, Alternativen verworfen:** immer der Tiefstwert (die Vorlage Skitouren
bewertet hohe Grenzen als schlecht und verlöre die Warnfarbe); immer der schärfste Wert (an grünen Tagen
eine andere Zahl als in der SMS, Beispiel 2600 m gegen 2280 m, ADR-0095).

**Umfang:** 3 App-Dateien, ca. ±60 Zeilen. Keine Datenmigration, kein Endpunkt, keine neue Abhängigkeit.

**Nicht dabei:** Umlegen des Schalters, Entfernen von `fmt_bezug_*`, `bezug_rel_sms`, `geteilt.bezug.*`,
Umbau der Validatoren (#3926).

## Acceptance Criteria

- **AC-1:** Given Schalter AUS (heutiger Stand), Orte mit und ohne Höhe / When Orte-Mail (HTML, Klartext, Kompakt), Orte-Telegram und Orte-SMS erzeugt werden / Then sind alle Ausgaben byte-gleich zum Stand vor der Änderung
  - Test: bestehende Tests „ohne Patch“ und Goldens unverändert grün, keine Golden-Datei im Diff.
- **AC-2:** Given Schalter AN (simuliert), Ort auf 2400 m, Schneefallgrenze mit Tiefstwert 2280 m / When Orte-Mail in HTML, Klartext und Kompakt sowie Orte-Telegram in DE und EN erzeugt werden / Then steht überall genau „2280 m“ ohne Abstandstext, in HTML orange getönt und in Telegram mit 🟠
  - Test: exakte Zelle je Kanal und Sprache über die echten Renderer; kein „Ortshöhe“/„location elevation“ in der Ausgabe.
- **AC-3:** Given Schalter AN, Ort auf 1800 m, Nullgradgrenze im Tagesmittel 2017 m, schärfster Stundenwert 1750 m / When alle Orte-Kanäle erzeugt werden / Then zeigen sie 1750 m in Stufe orange, und derselbe Verlauf ergibt bei einem Ort auf 2400 m dieselbe Zahl in Stufe rot
  - Test: Zahl und Stufe je Ort in beiden Reihenfolgen; zwei Nutzer mit gleicher Ortskennung und verschiedener Höhe vermischen sich nicht.
- **AC-4:** Given Schalter AN und ein grüner Tag (Ort 1800 m, Schneefallgrenze meist 2600 m, um 10 Uhr 2280 m) / When Orte-Mail, Orte-Telegram, SMS und Premium-SMS erzeugt werden / Then nennen alle dieselbe Zahl 2280 m, ohne Tönung in der Mail
  - Test: Zahlenvergleich SMS-Token gegen Zelle in `test_kanal_paritaet_sms_wert_und_stufe_gleich_bezug_zelle` wieder aufgenommen, für beide Grenzen.
- **AC-5:** Given Schalter AN und ein Ort ohne bekannte Höhe, Nullgradgrenze mit Tiefstwert 2650 m / When alle Orte-Kanäle in DE und EN erzeugt werden / Then steht dort „2650 m“ ohne Farbe, ohne Ampelpunkt und ohne „keine Höhe bekannt“/„no elevation known“
  - Test: exakte Zelle je Kanal, Stufe `None`, Zahl gleich SMS-Token.
- **AC-6:** Given Schalter AN, Vorlage Skitouren, Ort auf 2400 m, Nullgradgrenze 3300, 2800 und 2500 m / When Orte-Mail und Orte-Telegram erzeugt werden / Then zeigen sie 3300 m mit der Warnstufe orange dieses Werts
  - Test: Zelle und Stufe exakt; Text und Stufe stammen aus derselben Zahl.
- **AC-7:** Given Schalter AN und eine Grenze ohne Stundenwerte bzw. eine Schneefallgrenze nur mit Werten <= 0 / When die Orte-Kanäle erzeugt werden / Then steht im ersten Fall der Tageswert (2050 m) mit seiner Stufe und im zweiten Fall dieselbe Ausgabe wie bei fehlendem Wert
  - Test: beide Varianten in Klartext, Telegram und Kompakt.
- **AC-8:** Given eine Orte-Mail mit Schalter AN, je ein Ort mit und ohne Höhe / When der Mail-Validator sie mit und ohne Konfiguration prüft / Then meldet er keinen Befund an beiden Zeilen und endet mit Exit 0
  - Test: echter Kommandozeilenweg; die Prüfung der relativen Altform bleibt bis #3926 mit von Hand gesetzten Zellen getestet.

## Test Plan

Auf absolut umschreiben (Schalter per `monkeypatch` auf `app.ampel.AMPEL_LESER`, kein Mock-Theater):
`tests/tdd/test_2799_s7b2d1_orte.py`, `tests/tdd/test_2799_s7b2d2_orte_html.py`. Erst rot gegen den
heutigen Code, dann grün. Staging: Orte-Mail und Orte-Telegram bei Schalter AUS unverändert.

## Definition of Done

- [ ] AC-1 bis AC-8 grün, alle 6 CI-Checks grün.
- [ ] Renderer-Commit-Gate erfüllt, `/e2e-verify` auf Staging grün, Prod-Deploy mit Selftest Exit 0.

## Known Limitations

- Bis #3926 ist die neue Anzeige nur mit simuliertem Schalter sichtbar.
- Vorlage Skitouren (hohe Grenzen gelten als schlecht): Bei Warnstufe nennen Orte-Mail und Orte-Telegram
  den Höchstwert, die Orte-SMS den Tiefstwert. #3926 führt das beim Umlegen als sichtbare Änderung.
- Der Validator prüft die Farbe absoluter Zellen noch nicht gegen die Ortshöhe (#3926).

## Changelog

- 2026-12-22: Mini-Spec erstellt (#3925)
