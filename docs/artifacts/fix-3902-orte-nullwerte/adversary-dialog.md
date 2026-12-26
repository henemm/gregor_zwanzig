# Adversary Dialog — fix-3902-orte-nullwerte
Spec: docs/specs/fast/orte_nullwerte.md
Datum: 2026-12-26 00:16

## Checkliste
- [x] **AC-1:** Given ein Ort, dessen Vorhersage für das ganze Zeitfenster weder Direktstrahlung noch Bewölkung enthält (Open-Meteo-Totalausfall), When der Orte-Bericht erstellt wird, Then steht bei Sonne „ohne Wert“ („–“ bzw. weggelassen) und nirgends „0.0 h“, in E-Mail, Telegram, SMS und Premium-SMS. — Beleg: M1 sunny None->0.0 rot (ac1)
- [x] **AC-2:** Given eine Vorhersage, in der mindestens eine Stunde Direktstrahlung oder Bewölkung trägt, When die Sonnenstunden berechnet werden, Then ist das Ergebnis dasselbe wie heute (auch 0.0 h bei echtem Dauernebel bleibt 0.0 h). — Beleg: 96 passed, 0 failed
- [x] **AC-3:** Given ein Ort mit Open-Meteo-Daten, die keinen Neuschneewert enthalten, auch bei 22,5 mm Schneefall, When der Orte-Bericht erstellt wird, Then steht bei Neuschnee „ohne Wert“ und nicht „0 cm“; liefert die Quelle einen echten Neuschneewert, erscheint dieser unverändert. — Beleg: M5 snow None->0 rot (ac3)
- [x] **AC-4:** Given Stundenwerte der Nullgradgrenze von 2100 m bis 2700 m (Mittel 2401 m), When Orte-Bericht und Trip-Bericht den Tageswert bilden, Then zeigen beide 2100 m (Tiefstwert laut Katalog). — Beleg: M7 aggregation_config min->avg rot (ac4 Etappe)
- [x] **AC-5:** Given ein Trip-Bericht mit Etappen, When eine Stunde ohne Sonnen-Grundlage im Fenster liegt, Then zählt sie nicht als Sonne, und hat keine Stunde eine Grundlage, steht „ohne Wert“ statt 0 (kein Absturz in Pille, Tabelle, SMS). — Beleg: M3 narrow any->rows rot (ac5)

## Dialog

### Runde 1
**Adversary:**
Lauf benannter Dateien (tests/test_3902_orte_nullwerte.py, test_2799_s7b2d1_orte, test_compare_extra_daily_metrics, test_issue_347_sunshine_hours, test_weather_metrics, test_weather_metrics_legacy): 96 passed, 0 failed (docs/artifacts/fix-3902-orte-nullwerte/adversary-run1.txt). Zusatzlauf 24 Dateien Sonne/Neuschnee/Schneefallgrenze/Orte-Kanaele/Golden: alle gruen.
Mutationen (String-Ersetzung, Sicherung im Scratchpad, danach Diff identisch): M1 sunny None->0.0 rot (ac1); M3 narrow any->rows rot (ac5); M5 snow None->0 rot (ac3); M6 Nullgrad min->avg rot (ac4); M7 aggregation_config min->avg rot (ac4 Etappe); M8 any->all rot; M9 rot. UEBERLEBT: M2 Pille `not total`->`total == 0` (F001), M4 `.get("snow_new_cm", 0)` (F002).
F001 MEDIUM: Pille Sonne in src/output/renderers/email/helpers.py:1938 ohne Test; mutiert zeigt die Trip-Mail "Sonne -h" statt Pille wegzulassen, kein Test rot.
F002 LOW: comparison_engine.py:429, Default-0-Mutation unbemerkt (fetch setzt den Schluessel immer, daher meist aequivalent).
Aufrufer-Suche: comparison_scoring (is not None / truthy), day_comparison._float_delta, aggregate_stage (Nones gefiltert), comparison._PLAIN_FMT nur nach None-Pruefung, sms_trip, narrow: keine Absturzstelle gefunden. Frontend nutzt nur Schluessel.
**Implementierer:** (Befund F001/F002 an Orchestrator uebergeben)

### Runde 2
**Adversary:**
Zweiter Durchgang: Bestandstests-Aenderungen geprueft (test_2799_s7b2d1_orte 2017->1750, test_compare_extra_daily_metrics 2840->2800, test_weather_metrics 2050->2000 und "avg"->"min", Sonne leer/None 0.0->None): jede aendert nur die alte Mittel-/Null-Annahme, keine Abschwaechung. Pille direkt aufgerufen: unmutiert None, mutiert ('Sonne -h','neutral') = Beleg fuer F001. Wirkungsstelle AC-1..AC-3 wird ueber echte ComparisonEngine.run und die Versand-Einstiege (SMS, Telegram, Premium, Mail) geprueft, AC-5 ueber TripReportFormatter.format_email: Zusicherung sitzt dort, wo sie wirkt. Restrisiko: Nullgradgrenze als Tiefstwert veraendert Alarm-Vergleiche (change_detection) gegenueber Mittel; vom Spec ausdruecklich gewollt.
**Implementierer:** offen (Test fuer Pille nachziehen empfohlen, kein Blocker)

## Herkunft der Vorbedingungen

Kein Feld mit Test-Zuweisung gefunden — nichts zu pruefen.

## Verdict

Nachpruefung Fix-Loop (Commit 0d79c4e66, nur Tests): M2 (Pille `total == 0`) rot durch test_f001_sonne_pille_fehlt_ohne_grundlage und test_f001_trip_mail_ohne_sonne_pille; M4 (`.get("snow_new_cm", 0)`) rot durch test_f002_engine_ohne_neuschnee_schluessel_ohne_wert. Tests nutzen echte Funktionen (build_metrics_summary_pills, TripReportFormatter, ComparisonEngine.run), kein Mock. Originale per Sicherung wiederhergestellt, git diff --stat leer. tests/test_3902_orte_nullwerte.py: 26 passed, 0 failed.
F001 und F002 behoben.

VERDICT: VERIFIED
Alle 5 ACs bewiesen, keine ueberlebende Mutation, keine Regression.

Confirmation AC-1/AC-2:
  Code reference: src/services/weather_metrics.py:290
Confirmation AC-3:
  Code reference: src/services/comparison_engine.py:630
Confirmation AC-4:
  Code reference: src/services/weather_metrics.py:1003
Confirmation AC-5:
  Code reference: src/output/renderers/narrow.py:616
Finding F001 (behoben):
  Code reference: src/output/renderers/email/helpers.py:1938
Finding F002 (behoben):
  Code reference: src/services/comparison_engine.py:429

## Geprüfte Dateien

- sha256:6024825dbb4a6b01d370786c0f37e4662c81ea160f69aa910c88d3ce469cf490  src/output/renderers/email/helpers.py
- sha256:b0827f67835a7321c1caee3970a1a1af7498cdcc3068214e7c7d1c87f20d0eb4  src/output/renderers/narrow.py
- sha256:4f6674e574475acfc60c2f15a2b3b1829edd0314818056aee9326c2e0cc1abce  src/services/comparison_engine.py
- sha256:cd0b136f74b0f2da1d6700361515ba3a7ddf26184ce4a3464c4657993b18d342  src/services/weather_metrics.py

## Prüfbasis

- base: f13653abeacb0ba593c9acb101f89b09842081e3
- blob:18554362ff520a8c0d08351ee7001587c5eeb609  src/output/renderers/email/helpers.py
- blob:84fae4add1bd8e2164af0760e557327ecdaaaaaf  src/output/renderers/narrow.py
- blob:c039a71033ebebdbf29e9fc1ef2055cd5257b8cd  src/services/comparison_engine.py
- blob:d7403d4a0729b7c285d0924f02a1312cb3b6f9f1  src/services/weather_metrics.py
- fp:10f4e73f2e6b5a138aded9207f305893f32e559fb7cea2cef23951fa781ca78e  src/output/renderers/email/helpers.py
- fp:443951ca79ab52a09bd6bdf608a3ea4ea3a6e171a84b5cf792737b59b2ee2c91  src/output/renderers/narrow.py
- fp:f29471476f8446b501ea7a2ea5e266886c10e602b10a819bcc6be50a4294e38d  src/services/comparison_engine.py
- fp:506433455a9251dd03950905378be5817208abc62a1fc7d83f722f3137b2c112  src/services/weather_metrics.py

## Geprüfte Dateien

- sha256:6024825dbb4a6b01d370786c0f37e4662c81ea160f69aa910c88d3ce469cf490  src/output/renderers/email/helpers.py
- sha256:b0827f67835a7321c1caee3970a1a1af7498cdcc3068214e7c7d1c87f20d0eb4  src/output/renderers/narrow.py
- sha256:4f6674e574475acfc60c2f15a2b3b1829edd0314818056aee9326c2e0cc1abce  src/services/comparison_engine.py
- sha256:cd0b136f74b0f2da1d6700361515ba3a7ddf26184ce4a3464c4657993b18d342  src/services/weather_metrics.py

## Prüfbasis

- base: f13653abeacb0ba593c9acb101f89b09842081e3
- blob:18554362ff520a8c0d08351ee7001587c5eeb609  src/output/renderers/email/helpers.py
- blob:84fae4add1bd8e2164af0760e557327ecdaaaaaf  src/output/renderers/narrow.py
- blob:c039a71033ebebdbf29e9fc1ef2055cd5257b8cd  src/services/comparison_engine.py
- blob:d7403d4a0729b7c285d0924f02a1312cb3b6f9f1  src/services/weather_metrics.py
- fp:10f4e73f2e6b5a138aded9207f305893f32e559fb7cea2cef23951fa781ca78e  src/output/renderers/email/helpers.py
- fp:443951ca79ab52a09bd6bdf608a3ea4ea3a6e171a84b5cf792737b59b2ee2c91  src/output/renderers/narrow.py
- fp:f29471476f8446b501ea7a2ea5e266886c10e602b10a819bcc6be50a4294e38d  src/services/comparison_engine.py
- fp:506433455a9251dd03950905378be5817208abc62a1fc7d83f722f3137b2c112  src/services/weather_metrics.py
