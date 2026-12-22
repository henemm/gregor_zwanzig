# Adversary Dialog — feat-3925-orte-absolut
Spec: docs/specs/fast/feat-3925-orte-absolut.md
Datum: 2026-12-22 16:19

## Checkliste
- [x] **AC-1:** Given Schalter AUS (heutiger Stand), Orte mit und ohne Höhe / When Orte-Mail (HTML, Klartext, Kompakt), Orte-Telegram und Orte-SMS erzeugt werden / Then sind alle Ausgaben byte-gleich zum Stand vor der Änderung
- [x] **AC-2:** Given Schalter AN (simuliert), Ort auf 2400 m, Schneefallgrenze mit Tiefstwert 2280 m / When Orte-Mail in HTML, Klartext und Kompakt sowie Orte-Telegram in DE und EN erzeugt werden / Then steht überall genau „2280 m“ ohne Abstandstext, in HTML orange getönt und in Telegram mit 🟠
- [x] **AC-3:** Given Schalter AN, Ort auf 1800 m, Nullgradgrenze im Tagesmittel 2017 m, schärfster Stundenwert 1750 m / When alle Orte-Kanäle erzeugt werden / Then zeigen sie 1750 m in Stufe orange, und derselbe Verlauf ergibt bei einem Ort auf 2400 m dieselbe Zahl in Stufe rot
- [x] **AC-4:** Given Schalter AN und ein grüner Tag (Ort 1800 m, Schneefallgrenze meist 2600 m, um 10 Uhr 2280 m) / When Orte-Mail, Orte-Telegram, SMS und Premium-SMS erzeugt werden / Then nennen alle dieselbe Zahl 2280 m, ohne Tönung in der Mail
- [x] **AC-5:** Given Schalter AN und ein Ort ohne bekannte Höhe, Nullgradgrenze mit Tiefstwert 2650 m / When alle Orte-Kanäle in DE und EN erzeugt werden / Then steht dort „2650 m“ ohne Farbe, ohne Ampelpunkt und ohne „keine Höhe bekannt“/„no elevation known“
- [x] **AC-6:** Given Schalter AN, Vorlage Skitouren, Ort auf 2400 m, Nullgradgrenze 3300, 2800 und 2500 m / When Orte-Mail und Orte-Telegram erzeugt werden / Then zeigen sie 3300 m mit der Warnstufe orange dieses Werts
- [x] **AC-7:** Given Schalter AN und eine Grenze ohne Stundenwerte bzw. eine Schneefallgrenze nur mit Werten <= 0 / When die Orte-Kanäle erzeugt werden / Then steht im ersten Fall der Tageswert (2050 m) mit seiner Stufe und im zweiten Fall dieselbe Ausgabe wie bei fehlendem Wert
- [x] **AC-8:** Given eine Orte-Mail mit Schalter AN, je ein Ort mit und ohne Höhe / When der Mail-Validator sie mit und ohne Konfiguration prüft / Then meldet er keinen Befund an beiden Zeilen und endet mit Exit 0

## Dialog

### Runde 1
**Adversary:** Spec, Diff und echte Renderer geprueft. 28 benannte Testdateien: 1149 Punkte gruen, keine rot (`docs/artifacts/feat-3925-orte-absolut/adversary-tests.txt`). Eigene Aufrufe mit eigenen Zahlen, Schalter simuliert AN:

- AC-1 CONFIRMED: 20 Ausgaben (HTML, Klartext, Kompakt, Telegram, SMS; DE/EN; Vorlage allgemein und Skitouren; Orte 1234 m / ohne Hoehe / 0 m) gegen HEAD-Kopie und Arbeitsstand: Hashes identisch. Dazu `test_inaktiv_alle_orte_ausgaben_byte_gleich`, `test_inaktiv_html_byte_gleich_und_validator_exit_0` gruen, keine Golden-Datei im Diff.
- AC-2 CONFIRMED: 2100 m, Stundenwerte 1987 / 0 / -20: HTML/Klartext/Kompakt/Telegram DE+EN "1987 m", HTML #fbe3cc (orange), Telegram orange, SMS SL1987. `test_telegram_zelle_absolut_und_at_h_unveraendert`, `test_html_schneefallgrenze_absolut_unter_ortshoehe_orange` PASS.
- AC-3 CONFIRMED: 1300 m bei 1500 m orange, bei 2000 m rot, ueberall gleiche Zahl. `test_zwei_orte_zwei_nutzer_keine_vermischung`, `test_html_zwei_nutzer_gleiche_ortskennung_vermischen_sich_nicht` PASS.
- AC-4 CONFIRMED: 900 m, gruen: alle Kanaele 2222 m / 1777 m wie SMS, ohne Toenung. `test_gruener_tag_alle_kanaele_nennen_dieselbe_zahl`, `test_kanal_paritaet_sms_wert_und_stufe_gleich_bezug_zelle` PASS.
- AC-5 CONFIRMED: ohne Hoehe 888 m / 777 m in DE+EN, keine Farbe, kein Punkt, kein Hinweis. `test_ort_ohne_hoehe_tagesgrenze_ohne_stufe_...`, `test_html_ort_ohne_hoehe_tagesgrenze_ohne_toenung_de_en` PASS.
- AC-6 CONFIRMED: Skitouren bei 1000 m, Verlauf 1200/2750/1100 -> 2750 m rot in allen Orte-Kanaelen (SMS 1100: bekannte Einschraenkung). `test_vorlage_skitouren_zeigt_hoechstwert_mit_dessen_stufe` (beide Reihenfolgen) PASS.
- AC-7 CONFIRMED: ohne Stundenwerte Tageswert 1234.6 -> "1235 m" gelb bei 1000 m; ohne beides "–"/"-"/"ohne Wert". `test_html_tageswert_ohne_stundenwerte_und_kein_wert`, `test_rueckfall_aggregat_kein_wert_bleibt_ohne_wert` PASS.
- AC-8 CONFIRMED: eigene Mail (2100 m: 1987/1555; ohne Hoehe: 888/777), DE+EN, mit und ohne Konfiguration: ok, keine Fehler, keine Warnungen. `test_validator_cli_absolute_mail_exit_0` PASS. Hinweis: der Validator prueft absolute Zellen inhaltlich nicht (bekannte Einschraenkung bis #3926).

Code reference: src/output/renderers/email/compare_html.py:805
Code reference: src/output/renderers/comparison.py:305
Code reference: src/output/renderers/comparison.py:743
Code reference: src/output/renderers/email/compact_compare.py:119

**Implementierer:** Nicht befragt (Kontext-Isolation); Belege stammen aus Code und eigenen Aufrufen.

### Runde 2
**Adversary:** Nachgehakt mit Randfaellen und Mutations-Gegenprobe.

Randfaelle: Bezug 0 m (299 m / "0 m" gelb, Stunden <=0 ignoriert); Stufengrenze 1799.5 -> "1800 m" gelb, 2099.5 -> "2100 m" gruen; x.5-Werte in Zelle und SMS gleich gerundet; Luecken (None) sauber; Schalter AUS byte-gleich; NaN -> ValueError (F003).

Spiegelungen: `test_kanal_paritaet_html_stufe_gleich_klartext` leitet das Soll aus dem Helfer selbst ab (reine Gleichheitspruefung), ist aber durch exakte Soll-Werte in den uebrigen Tests gedeckt. Die SMS-Paritaet nutzt von Hand gesetzte Token. AC-8 besteht fuer absolute Zellen nur, weil der Validator sie durchlaesst (in der Spec benannt).

Mutationen (je String-Ersetzung, beide Zieldateien, Sicherung im Scratchpad, sha256 danach identisch): 25 eingebaut, 21 gefangen.

| Mutation | Ergebnis |
|---|---|
| M01 gelb zaehlt nicht als Warnstufe | UEBERLEBT (F001) |
| M02 immer schaerfster Wert / M03 immer Tagesgrenze | gefangen |
| M04 ohne Hoehe mit Stufe / M05 ohne Hoehe leer | gefangen |
| M06 Stufe vom Rohwert / M07 Wert int statt round | gefangen |
| M08 Tagesgrenze int statt round | UEBERLEBT (F002) |
| M09 Tagesgrenze = min Stunden | UEBERLEBT (gleichwertig) |
| M10 Tageswert nicht uebergeben | UEBERLEBT (gleichwertig) |
| M11-M14 Tageswert zuerst, kein Wert, Rueckfallfilter, erster Wert | gefangen |
| M15-M18 _bezug_aktiv aus, HTML ohne Hoehe/Stufe/Text | gefangen |
| M19-M23 comparison.py Klartext und Telegram | gefangen |
| M24-M25 compact_compare.py | gefangen |

M09/M10 gleichwertig: `LocationResult` hat kein Feld `snowfall_limit_m`; der Tageswert ist immer MIN der Stundenwerte (`services/weather_metrics.py:998`). Ist er > 0, sind alle Stunden > 0 und er gleicht dem kleinsten positiven; sonst greift ohnehin dieser Rueckfall. Fuer die Nullgradgrenze ignoriert `tagesgrenze_m` den Tageswert bei vorhandenen Stunden.

**Implementierer:** Nicht befragt (Kontext-Isolation).

## Findings

- id: F001
  severity: MEDIUM
  category: edge_case
  description: Testluecke. Die Wertwahl "gelb oder schlechter" ist fuer die Stufe gelb nicht bewacht; ohne "yellow" bleiben alle Tests gruen. Sichtbar nur bei oberen Grenzen (Skitouren): 2400 m, Nullgradgrenze 2500, um 12 Uhr 2800 muss "2800 m" gelb ergeben (Code tut das), die Mutation zeigte "2500 m".
  evidence: src/output/renderers/email/compare_html.py:810; Mutation M01 ueberlebt
  remediation: Skitouren-Fall mit gelber Spitze ergaenzen (Soll ("2800 m","yellow")).
- id: F002
  severity: MEDIUM
  category: edge_case
  description: Testluecke. Die Rundung der Tagesgrenze (gruener Tag, Ort ohne Hoehe) ist nicht bewacht; int() statt round() bleibt gruen, die Mail zeigte dann 2280 m neben SMS 2281 (AC-4).
  evidence: src/output/renderers/email/compare_html.py:806; Mutation M08 ueberlebt. Code heute korrekt (2280.6 -> Zelle und SMS 2281).
  remediation: Gruenen Tag mit Stundenwert 2280.6 pruefen (Zelle gegen SMS-Token).
- id: F003
  severity: LOW
  category: edge_case
  description: NaN als Stundenwert wirft ValueError. Die Orte-SMS wirft schon auf HEAD genauso; neu ist nur, dass auch die Mail eines Ortes ohne Hoehe (bisher Hinweistext) wirft, und nur bei Schalter AN. Die Datenquellen liefern fehlende Werte als None; kein Weg zu NaN bekannt.
  evidence: src/output/renderers/email/compare_html.py:806
  remediation: Kein Handlungsbedarf in dieser Scheibe; ggf. bei #3926 bedenken.

**Nachtrag Implementierer (F001, F002 behoben):** Zwei Tests in `tests/tdd/test_2799_s7b2d2_orte_html.py` ergaenzt: `test_vorlage_skitouren_gelb_zaehlt_als_warnstufe` (rot bei entferntem "yellow") und `test_gruener_tag_tagesgrenze_gerundet_in_allen_kanaelen` (rot bei `int(` statt `round(`). App-Code unveraendert (sha256 gleich), beide Dateien 64 bestanden, siehe green-targeted-2.txt. F003 bleibt offen (LOW, kein bekannter Entstehungsweg).

## Herkunft der Vorbedingungen

`precondition_origins.py` hat in diesem Projekt kein Sprachprofil; Tabelle von Hand.

| Feld | Test-Zuweisungen | Produktions-Schreibstellen | Bedingung davor | Test für diesen Weg |
|---|---|---|---|---|
| freezing_level_m (Ort, Tageswert) | test_2799_s7b2d1_orte / s7b2d2 (Rueckfall-Tests) | 1 — Live-Ableitung `_daily_summary` bzw. Attribut am LocationResult | nur wirksam ohne Stundenwerte; aus Stunden abgeleitet in Produktion selten erreichbar | test_html_tageswert_ohne_stundenwerte_und_kein_wert |
| AMPEL_LESER (Schalter) | monkeypatch in beiden Dateien | 1 — app/ampel.py:339 | Umlegen erst mit #3926 | test_inaktiv_alle_orte_ausgaben_byte_gleich (AUS) |

## Geprüfte Dateien

- sha256:e22bacce01ab614a20b3413b6c392cdb4776007d914b13421e9b82e230c69158 src/output/renderers/email/compare_html.py
- sha256:56bfd8af0f50de59fe43569991a951b78c10b89692baa71efadc7c4cbbfdb63e src/output/renderers/comparison.py
- sha256:b76e9f273b0f741268f62590af369c7526d070369ac3865612cf492b6a520d78 src/output/renderers/email/compact_compare.py

## Verdict

**VERIFIED**
AC-1 bis AC-8 durch Tests und eigene Aufrufe belegt, keine Regression, kein Verhaltensfehler gefunden. Offen sind zwei Testluecken (F001, F002, MEDIUM: Verhalten korrekt, aber nicht bewacht) und eine LOW-Randnotiz (F003).

## Geprüfte Dateien

- sha256:56bfd8af0f50de59fe43569991a951b78c10b89692baa71efadc7c4cbbfdb63e  src/output/renderers/comparison.py
- sha256:b76e9f273b0f741268f62590af369c7526d070369ac3865612cf492b6a520d78  src/output/renderers/email/compact_compare.py
- sha256:e22bacce01ab614a20b3413b6c392cdb4776007d914b13421e9b82e230c69158  src/output/renderers/email/compare_html.py

## Prüfbasis

- base: 05975d2f8b0f18aa0499c78901cd36d52b3f1293
- blob:1a0662a61739158725212564797704fad7387eab  src/output/renderers/comparison.py
- blob:2590c67a6f0030e31699d113b439b0006f42721b  src/output/renderers/email/compact_compare.py
- blob:0633204cfac11aa5ddf1ce78683ad52a702f3276  src/output/renderers/email/compare_html.py
- fp:c383f7011e3efa8d280194c9896c2266c3b4773472c646951110a2d05ab72226  src/output/renderers/comparison.py
- fp:8d44e5fcabeec356fe167ef930f63ffe59259d0317114ee3c0aa5e474f82f641  src/output/renderers/email/compact_compare.py
- fp:49371ad238bc1ceb67537300ef1c167f3bcfaebfbc77665a5ef10c47cfdadf54  src/output/renderers/email/compare_html.py
