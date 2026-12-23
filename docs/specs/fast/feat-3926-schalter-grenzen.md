---
entity_id: feat_3926_schalter_grenzen
type: fast
created: 2026-12-22
updated: 2026-12-22
supersedes: [feat_2799_s7b2f2a_absolut_mail (Uhrzeit der Mail-Kachel)]
status: implemented
issue: 3926
epic: 2791
parent_issue: 2799
workflow: feat-3926-schalter-grenzen
adr: [ADR-0095, ADR-0106, ADR-0127]
---

# Mini-Spec: Nullgrad- und Schneefallgrenze bekommen ihre Ampelfarbe (#3926, S7b2f2d)

## Approval

- [ ] Approved

## Purpose

Nullgrad- und Schneefallgrenze stehen heute ungefärbt in den Nachrichten. Ab jetzt tragen sie die Ampelfarbe,
gemessen am Abstand zur höchsten Stelle der Etappe bzw. zur Ortshöhe. Angezeigt wird immer die Höhe in Metern
über dem Meer (PO 21.12.2026). Die Technik dafür liegt seit #3923, #3924, #3925 und #3934 hinter dem Schalter
`AMPEL_LESER` bereit; dieser Schritt legt ihn um und räumt die Reste der relativen Anzeige weg.

## Sichtbare Änderungen

Vorschau: `docs/artifacts/feat-3926-schalter-grenzen/vorschau.png` (Heute neben Entwurf).

1. **Trip-Mail:** Kachel „0°-Linie“ und die Stundenspalten beider Grenzen sind gefärbt; neue Kachel
   `Schneefallgrenze 1.850–2.300 m · 09:00` (EN aus demselben Katalogschlüssel). Beide Kacheln nennen dieselbe
   Uhrzeit wie Telegram, die kritische Stunde, statt `Max 04:00` (PO-Auflage 22.12.2026). Ist nichts kritisch
   oder die Höhe unbekannt, steht wie in Telegram keine Uhrzeit: `0°-Linie 2.800–2.900 m`.
2. **Trip-Telegram:** Ampelpunkt und Fettschrift in „Auf einen Blick“, ab gelb eine Zeile unter „Achtung“,
   genannte Stunde = kritische Stunde. Datenhinweis neu
   `0°C-Grenze 2350 m · Schneefallgrenze 1850 m`, mit dem Tiefstwert statt eines Mittelwerts.
3. **Orte-Mail und Orte-Telegram:** beide Zeilen gefärbt je Ort; die Nullgradgrenze nennt den Tiefstwert des
   Tages statt des Mittelwerts (Beispiel 2350 m statt 2650 m).
4. **SMS und Premium-SMS:** nur Vorlage Skitouren bei Warnstufe: Höchstwert statt Tiefstwert (`FZ3300@9` statt
   `FZ2500@12`). `SL` kann eine Stunde vor der Gehzeit meinen (Tagesfenster).
5. **Mehrtages-Ausblick:** Zellen beider Grenzen gefärbt gegen die Höhe der jeweiligen Etappe.

**Alternative B, verworfen:** ohne neue Kachel. Dann fehlte die Schneefallgrenze nur im Überblick der Mail
(Verstoß gegen ADR-0095, der dafür gekippt werden müsste).

## Scope

**App (2 Python-Dateien, 4 Textkataloge, ca. ±80 Zeilen):**

1. `src/app/ampel.py`: `AMPEL_LESER` + `freezing_level`, `snowfall_limit`; `bezug_rel_sms` entfernen;
   Kommentare zum Schalter nachziehen.
2. `src/output/renderers/email/helpers.py`: `_PILL_CATALOG_ORDER` + `snowfall_limit` nach `freezing_level`,
   Klasse 2 ergänzen; `_pille_bezug` nennt die früheste Stunde des schärfsten Werts, wenn dieser gelb oder
   schlechter ist, sonst keine (dieselbe Regel wie `_overview_line` in `narrow.py`); der dann unerreichbare
   Altzweig der 0°-Linie und die Höchstwert-Stunde in `_spanne_text` entfallen; `fmt_bezug_wert`, `fmt_bezug_hinweis`, `_BEZUG_KONTEXT` entfernen.
3. `src/i18n/messages/de/geteilt.json` und `en/geteilt.json`: `geteilt.bezug.*` entfernen, nach den Validatoren.
4. `src/i18n/messages/de/mail.json` und `en/mail.json`: beide Kacheltexte ohne „Max“, Uhrzeit nur bei Bedarf.

Der wirkungslose Parameter `lang` von `_bezug_zelle` und `ampel` von `_tg_day_footer` (seit #3934 wieder benutzt)
bleiben unberührt: drei weitere Dateien ohne Wirkung.

**Validatoren (`.claude/hooks/`):**

- `_AMPEL_SPALTEN` + beide Metriken; `_KACHEL_SCHLUESSEL` + `"snowfall_limit": ("schneefallgrenze",)`.
- Trip: der Soll-Bezug ist die Etappenhöhe aus der Konfiguration (`bezug_etappen`). Die Mail („Max Höhe“,
  „max. N m“) dient nur zur Zuordnung der Etappe; passt sie zu keiner (±1 m), ist das ein Befund. Kennt die
  Konfiguration keine Höhe, darf keine der Spalten gefärbt sein.
- Orte: die Farbe jeder absoluten Zelle wird gegen Offset + Ortshöhe (`ortshoehen`) geprüft; Ort ohne Höhe darf
  nicht gefärbt sein; ohne Angabe der Orte bleibt es beim Hinweis „nicht prüfbar“.
- Entfernen: `_bezug_aus_pille`, `pruefe_bezug_pille`, `bezug_aus_zelle`, Lesen von `geteilt.bezug.*`.
  Eine Mail in der alten relativen Form ist jetzt ein Befund.

**Goldens:** nur Dateien mit Nullgrad- oder Schneefallgrenze ändern sich, Vermerk `fachlich` mit Beleg `#3926`
nach PO-Freigabe der Vorschau. Jede geänderte Zeile muss einem der fünf Punkte oben zuzuordnen sein.

**Doku:** `renderer_email_spec.md`, `mail_validators.md`, `sms_format.md`, `telegram_format.md` (Schalter-Hinweise
raus, neuer Stand rein), Gesamt-Spec `feat_2799_s7_ampel_weitere.md` (Schritt erledigt).

**Nicht dabei:** Alarme für beide Grenzen, Schwellen der Vorlagen, Wertwahl (#3934). Keine Datenmigration, kein
Endpunkt, keine neue Abhängigkeit. Rückweg: beide Einträge aus `AMPEL_LESER` nehmen.

## Acceptance Criteria

- **AC-1:** Given ein Trip mit Vorlage Alpen-Trekking, höchste Stelle 2400 m, Nullgradgrenze 2350–2800 m und Schneefallgrenze 1850–2300 m / When die Trip-Mail (HTML, Klartext, Kompakt; DE und EN) erzeugt wird / Then ist die 0°-Linie orange, die neue Kachel Schneefallgrenze rot, beide nennen nur Höhen über dem Meer und die kritische Stunde `09:00`, dieselbe wie Telegram
  - Test: exakter Kacheltext und Ton über den echten Versandweg, ohne simulierten Schalter.
- **AC-2:** Given derselbe Trip / When Telegram erzeugt wird / Then tragen beide Grenzen in „Auf einen Blick“ ihren Ampelpunkt, stehen unter „Achtung“ und der Datenhinweis lautet `0°C-Grenze 2350 m · Schneefallgrenze 1850 m`
  - Test: exakte Zeilen, Stunde ist die kritische Stunde 9 Uhr.
- **AC-11:** Given Trips mit Vorlage Alpen-Trekking (tiefer Wert kritisch) und Skitouren (hoher Wert kritisch), dazu ein unkritischer Tag und eine Etappe ohne Höhe / When Trip-Mail und Telegram desselben Briefings erzeugt werden / Then nennen Kachel und „Auf einen Blick“ für beide Grenzen dieselbe Uhrzeit, an unkritischen Tagen und ohne Höhe beide keine
  - Test: Stunde aus Kachel und Telegram-Zeile desselben Laufs vergleichen, dazu von Hand 9 Uhr; Gleichstand nennt die früheste Stunde.
- **AC-3:** Given Orte auf 1200 m, 2100 m und 2600 m mit demselben Wetterverlauf / When Orte-Mail und Orte-Telegram erzeugt werden / Then zeigen alle dieselbe Zahl, ungefärbt am Talort, gelb bzw. orange an der Hütte und orange bzw. rot am Gipfel
  - Test: Zahl und Stufe je Zelle; zwei Nutzer mit gleicher Ortskennung und verschiedener Höhe vermischen sich nicht.
- **AC-4:** Given eine Etappe oder ein Ort ohne bekannte Höhe / When alle vier Kanäle erzeugt werden / Then steht die Höhe über dem Meer ungefärbt da, ohne Hinweistext, Stern oder Warnzeile
  - Test: Stufe neutral, Text ohne „über“, „unter“, „keine Höhe“ und `*`.
- **AC-5:** Given Trip und Ort mit derselben Höhe, Vorlage und demselben Verlauf (Alpen-Trekking und Skitouren) / When E-Mail, Telegram, SMS und Premium-SMS erzeugt werden / Then nennen alle Kanäle dieselbe Zahl und die färbenden Kanäle dieselbe Stufe, bei Skitouren `FZ3300@9`
  - Test: die Tests aus #3934 laufen ohne `monkeypatch` des Schalters grün.
- **AC-6:** Given ein Trip mit Etappen, deren höchste Stellen bei 1800 m und 2400 m liegen / When der Mehrtages-Ausblick erzeugt wird / Then wird jede Etappe gegen ihre eigene Höhe gefärbt, derselbe Wert kann verschiedene Farben tragen
  - Test: gleiche Zahl, zwei Stufen in einer Mail.
- **AC-7:** Given eine Trip- oder Orte-Mail, in der eine Zelle falsch gefärbt, trotz unbekannter Höhe gefärbt oder in der alten relativen Form geschrieben ist / When der zuständige Validator mit der Konfiguration läuft / Then meldet er einen Befund, und bei der korrekten Mail (DE und EN) keinen
  - Test: je Verfälschung ein eigener Fall gegen die echte Renderer-Ausgabe.
- **AC-8:** Given der umgelegte Stand / When nach Resten der relativen Anzeige gesucht wird / Then gibt es `bezug_rel_sms`, `fmt_bezug_wert`, `fmt_bezug_hinweis` und `geteilt.bezug.*` weder im Code noch im Katalog noch in den Validatoren
  - Test: Import- und Katalogprüfung, Katalog-Ratschen grün.
- **AC-9:** Given Trips und Orte, die keine der beiden Grenzen gewählt haben / When alle vier Kanäle erzeugt werden / Then bleiben ihre Nachrichten byte-gleich zum Stand davor
  - Test: Goldens ohne diese Metriken unverändert im Diff.
- **AC-10 (nachgelagert):** Given der auf Staging ausgelieferte Stand / When echte Trip- und Orte-Mails (DE und EN), Telegram, SMS und Premium-SMS verschickt werden / Then bestehen beide Mail-Validatoren mit Konfiguration, und die vier Kanäle nennen dieselbe Zahl
  - Test: `/e2e-verify` mit echt zugestellten Nachrichten, einmal Alpen-Trekking und einmal Skitouren.

## Test Plan

Erst rot, dann grün. Die Helfer `_aktiviert` der Tests aus S7b2a bis #3934 entfallen; Tests „ohne Schalter“
(`…inaktiv…`, `…ohne_aktivierung…`, `test_ac1_ohne_schalter_…`) werden auf den neuen Stand umgeschrieben oder
gestrichen, wenn ihr Gegenstand weg ist. Tests der entfernten Helfer: `test_2799_s7b2a_vorbau.py`,
`test_3766_validator_platzhalter.py`, `test_3786_bezug_platzhalter.py`. Kein Mock-Theater. Volllauf mit Node 22.

## Definition of Done

- [ ] AC-1 bis AC-11 belegt, alle 6 CI-Checks grün, Gegenprüfung mit Verfälschungen bestanden.
- [ ] Goldens nach PO-Freigabe vermerkt, Renderer-Commit-Gate erfüllt.
- [ ] Prod-Deploy mit Selftest Exit 0, danach #2799 geprüft.

## Known Limitations

- `FZ` steht ohne Stundenwerte weiter als `FZ-` bzw. `FZ?`.
- Ein NaN-Stundenwert wirft einen Fehler (F003 aus #3925), kein Entstehungsweg bekannt.
- Die Trip-Kachel bildet den Ton aus ungerundeten Werten (Abweichung höchstens an der letzten Meterstelle).
- Gleichstand bei einem Tagesfenster über Mitternacht: Reihenfolge der Stunden wie bisher (F005 aus #3934).

## Changelog

- 2026-12-22: PO-Auflage aufgenommen: Mail-Kachel nennt die kritische Stunde wie Telegram (AC-1, AC-11)
- 2026-12-22: Mini-Spec erstellt (#3926)
