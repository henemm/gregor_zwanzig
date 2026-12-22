---
entity_id: feat_3934_eine_zahl_je_grenze
type: fast
created: 2026-12-22
updated: 2026-12-22
supersedes: [feat-3924-telegram-sms-absolut (Wertwahl), feat-3925-orte-absolut (Wertwahl)]
status: implemented
issue: 3934
epic: 2791
parent_issue: 2799
workflow: feat-3934-eine-zahl-je-grenze
adr: [ADR-0095, ADR-0106, ADR-0127]
---

# Mini-Spec: Nullgrad- und Schneefallgrenze nennen in jedem Kanal dieselbe Zahl (#3934, S7b2f2c2)

## Approval

- [ ] Approved

## Purpose

Mail, Telegram, SMS und Premium-SMS nennen für einen Tag dieselbe Nullgrad- und dieselbe Schneefallgrenze,
bei Trips und bei Orten (ADR-0095). Heute weichen sie hinter dem Schalter `AMPEL_LESER` in zwei Fällen ab:

1. Vorlage Skitouren bewertet hohe Grenzen als schlecht. Orte-Mail und Orte-Telegram nehmen ab gelb den
   schärfsten Stundenwert (`_bezug_zelle`), SMS und Trip-Telegram-Fuß immer den Tiefstwert (`tagesgrenze_m`).
2. Bei der Schneefallgrenze nehmen Fuß und SMS den Tageswert der Gehzeit, „Auf einen Blick“ und Mail-Pille
   die Stunden des Tagesfensters (1200 m gegen 2280 m in derselben Telegram-Nachricht).

Der Schalter bleibt AUS (Umlegen: #3926), heutige Nachrichten bleiben byte-gleich.

## Scope

**Regel, gleich für beide Grenzen, nur mit Schalter AN:**

- Ist der schärfste Stundenwert des Tagesfensters (`schlimmster_index`/`ampel_schaerfe`) auf ganze Meter
  gerundet gelb oder schlechter, gilt er.
- Sonst gilt der kleinste Stundenwert, bei Gleichstand die früheste Stunde.
- Bei der Schneefallgrenze (`NULL_KEIN_WERT`) zählen in Stunden- und Tageswerten nur Werte > 0.
- Ohne Stundenwerte gilt der kleinste Tageswert, ohne beides gibt es keine Anzeige.
- Ohne Bezugshöhe (kein Marker `bezug_m`) gilt der kleinste Stundenwert, ohne Stufe.
- Stufe und Stunde gehören immer zur gezeigten, gerundeten Zahl.

**Dateien:**

1. `src/output/metric_format.py`: `tagesgrenze_m` bekommt das Pflicht-Keyword `ampel` und setzt die Regel um.
   Sie liefert Zahl und Position des gewählten Stundenwerts (keine Position beim Tageswert), damit `FZ` seine
   Stunde bilden kann.
2. `src/output/tokens/builder.py`: `SL` und `FZ` lesen die gemeinsame Funktion. `FZ` nur hinter
   `faerbt_an("sms", "freezing_level")`, sonst der heutige Weg. `SL` bleibt ohne Stunde. `_sl_bezug` wird in
   `_sl_tagesgrenze` umbenannt.
3. `src/output/renderers/narrow.py`: `_tg_grenze_m` bekommt `ampel` aus `_tg_day_footer`.
4. `src/output/renderers/email/compare_html.py`: `_bezug_zelle` verliert die eigene Wertwahl.
5. `src/output/tokens/dto.py`: nur der Kommentar „relatives SL“ wird berichtigt.

**Doku:** `docs/reference/renderer_email_spec.md` (Orte-Übersicht, Wertwahl), `docs/reference/sms_format.md`
(`FZ`, `SL` hinter dem Schalter), Vermerk „Wertwahl abgelöst durch #3934“ in `feat-3924-…` und `feat-3925-…`.

**Umfang:** 4 App-Dateien plus ein Kommentar, ca. ±90 Zeilen. Keine Datenmigration, kein Endpunkt, keine neue
Abhängigkeit.

**Tech-Lead-Entscheid, Alternativen verworfen:** immer der Tiefstwert (Skitouren verlöre die Warnfarbe und
widerspräche der Trip-Pille); immer der schärfste Wert (änderte an unkritischen Tagen die SMS ohne Anlass);
Zahlen je Kanal belassen (Verstoß gegen ADR-0095, der sonst gekippt werden müsste).

**Nicht dabei:** Schalter umlegen, Schneefallgrenze-Pille, `fmt_bezug_*`, `bezug_rel_sms`, Validatoren,
Goldens und der wirkungslose Parameter `lang` in `_bezug_zelle` (zwei weitere Dateien), alles #3926.

## Acceptance Criteria

- **AC-1:** Given Schalter AUS (heutiger Stand), Trips und Orte mit und ohne Höhe / When alle vier Kanäle erzeugt werden / Then sind alle Ausgaben byte-gleich zum Stand vor der Änderung
  - Test: bestehende Tests „ohne Patch“ und Goldens unverändert grün, keine Golden-Datei im Diff.
- **AC-2:** Given Schalter AN, Trip mit Vorlage Skitouren, höchste Stelle 2400 m, Nullgradgrenze 3300 m um 9 Uhr, 2500 m um 12 Uhr, sonst 2800 m / When SMS, Premium-SMS und Telegram erzeugt werden / Then nennen SMS und Premium-SMS `FZ3300@9` und der Telegram-Fuß 3300 m
  - Test: exakte Token und Fußzeile über den echten Versandweg.
- **AC-3:** Given Schalter AN, Ort auf 2400 m mit Vorlage Skitouren und demselben Verlauf / When Orte-Mail, Orte-Telegram, Orte-SMS und Orte-Premium-SMS erzeugt werden / Then nennen alle 3300 m, in Mail und Telegram in der Stufe orange dieses Werts
  - Test: Zahlenvergleich Zelle gegen SMS-Token, für beide Grenzen.
- **AC-4:** Given Schalter AN, Vorlage Alpen-Trekking, höchste Stelle 2400 m, Schneefallgrenze 1200 m um 5 Uhr vor der Gehzeit, Tageswert der Gehzeit 2280 m / When Telegram und SMS erzeugt werden / Then nennen Telegram-Fuß, SMS und Premium-SMS 1200 m, dieselbe Zahl wie das kritische Ende in „Auf einen Blick“
  - Test: alle Stellen derselben Nachricht gegen dieselbe Zahl; ein tieferer Wert außerhalb des Tagesfensters zählt nicht.
- **AC-5:** Given Schalter AN und ein grüner Tag, je einmal mit Vorlage Alpen-Trekking und Skitouren / When alle Kanäle für Trip und Ort erzeugt werden / Then nennen alle den kleinsten Stundenwert, `FZ` mit dessen frühester Stunde, ohne Farbe in der Orte-Mail
  - Test: exakte Zahl und Stunde, Gleichstand zweier Stunden eingeschlossen.
- **AC-6:** Given Schalter AN, Vorlage Skitouren, Etappe bzw. Ort ohne bekannte Höhe, Verlauf wie AC-2 / When alle Kanäle erzeugt werden / Then nennen alle 2500 m (`FZ2500@12`) ohne Farbe und ohne Hinweistext
  - Test: exakte Zahl je Kanal, Stufe `None`.
- **AC-7:** Given Schalter AN und keine Stundenwerte bzw. eine Schneefallgrenze nur mit Werten <= 0 / When Telegram-Fuß, `SL` und Orte-Zelle erzeugt werden / Then gilt im ersten Fall der kleinste Tageswert (Schneefallgrenze nur > 0) und im zweiten Fall entfällt die Angabe wie bei fehlendem Wert
  - Test: zwei Etappenabschnitte mit 0 und 2280 m ergeben ohne Stundenwerte 2280 m; nur Werte <= 0 ergeben kein `SL`, keinen Fußteil, leere Zelle.
- **AC-8:** Given Schalter AN und zwei Nutzer mit Orten gleicher Kennung, aber verschiedener Höhe / When ihre Orte-Nachrichten nacheinander in beiden Reihenfolgen erzeugt werden / Then folgen Zahl und Stufe jeweils nur der eigenen Höhe
  - Test: Vorlage Skitouren, 2400 m ergibt 3300 m orange, 3200 m ergibt 2500 m grün.

## Test Plan

Schalter per `monkeypatch` auf `app.ampel.AMPEL_LESER`, kein Mock-Theater, erst rot, dann grün.
Umzuschreiben, weil sie die alte Wertwahl festhalten: `tests/tdd/test_2799_s7b2c_telegram_sms.py`
(`test_ac3_sl_absolut_…`, `test_ac6_…`, `test_ac3_regel_…`), `tests/tdd/test_2799_s7b2d1_orte.py` und
`tests/tdd/test_2799_s7b2d2_orte_html.py` (Skitouren-Ausnahme beim Zahlenvergleich),
`tests/tdd/test_2799_s7b2f1_vorarbeit.py`. Staging: alle Kanäle bei Schalter AUS unverändert.

## Definition of Done

- [ ] AC-1 bis AC-8 grün, alle 6 CI-Checks grün.
- [ ] Renderer-Commit-Gate erfüllt, `/e2e-verify` auf Staging grün, Prod-Deploy mit Selftest Exit 0.

## Known Limitations

- Sichtbar erst mit #3926. Dort gehören in die PO-Vorschau: Skitouren-SMS nennt bei Warnstufe den Höchstwert,
  `SL` kann eine Stunde vor der Gehzeit meinen.
- `FZ` steht ohne Stundenwerte weiter als `FZ-` bzw. `FZ?`, auch wenn der Fuß den Tageswert nennt.
- Mail-Pille und „Auf einen Blick“ zeigen weiter die Spanne; die gemeinsame Zahl ist darin ein Ende.
- Mehrere Messpunkte derselben Stunde: die SMS behält je Stunde den kleinsten. Trips sind bereits je Stunde
  zusammengefasst, Orte liefern einen Punkt je Stunde.

## Changelog

- 2026-12-22: Mini-Spec erstellt (#3934)

## Klarstellungen

- 2026-12-22 (Tech Lead): AC-7 verlangt für `SL` den kleinsten Tageswert > 0 über alle Abschnitte.
  `src/output/renderers/sms_trip.py` gibt heute nur das Minimum (auch 0) weiter und filtert deshalb hinter
  `faerbt_an("sms", "snowfall_limit")` Werte <= 0 (fünfte App-Datei, Schalter AUS byte-gleich).
- 2026-12-22 (Tech Lead): Die Stundenwerte werden zuerst auf ganze Meter gerundet, dann nach Schärfe bzw.
  Tiefstwert gewählt. So hängt die Wahl nie an einer Stelle hinter dem Komma, die niemand sieht: 2699,6 m
  zählt als 2700 m (gelb), 2700,4 m ebenso als 2700 m.
- 2026-12-22 (Tech Lead): Die Position zählt in der übergebenen Stundenreihe. Der Kommentar in
  `orte_sms.py`, der `_sl_bezug` nennt, zieht mit der Umbenennung nach.
