# Adversary Dialog — alarm-vorschau-ampelfelder
Spec: docs/specs/fast/alarm-vorschau-ampelfelder.md
Datum: 2026-12-25 22:51

## Checkliste
- [x] **AC-1:** Given ein Trip des Nutzers und ein `changes`-Eintrag mit `art=verschaerfung`, `stufe_von=yellow`, `stufe_bis=orange` / When `POST /api/trips/{id}/alert-preview` aufgerufen wird / Then zeigen Betreff, Mail (HTML und Text), Telegram und SMS denselben Text, den der Renderer für denselben `WeatherChange` aus dem Versandweg erzeugt: Ampel-Satz „… von gelb auf orange verschärft …“ und SMS-Farbpaar `:Y>O` (Orakel: Projektion + Renderer mit dem Änderungsobjekt, wie `ampel_alarm` es baut). — Beleg: Mutationen (16, per String-Ersetzung)
- [x] **AC-2:** Given derselbe Körper über `POST /api/briefings/{id}/alert-preview?kind=route` und ein entsprechender `changes`-Eintrag (mit `location_id`) über `?kind=vergleich` für einen Orts-Vergleich / When die Vorschau gerendert wird / Then trägt die Antwort in beiden Fällen den Ampel-Satz und das Farbpaar, gleich dem Renderer-Orakel aus AC-1. — Beleg: Mutationen (16, per String-Ersetzung)
- [x] **AC-3:** Given Einträge mit `art=sprung` (orange → orange) und `art=entwarnung` (orange → yellow) / When die Vorschau gerendert wird / Then erscheinen der Sprung-Satz („weiter orange, großer Sprung“) bzw. der Entwarnungs-Satz („Entwarnung …“) mit den passenden SMS-Farbpaaren, auf Deutsch und auf Englisch je nach Kontosprache. — Beleg: Mutationen (16, per String-Ersetzung)
- [x] **AC-4:** Given ein `changes`-Eintrag ohne die drei Felder / When die Vorschau gerendert wird / Then ist die Antwort byte-gleich zur heutigen (Δ-Text ohne Farbpaar); die bestehenden Vorschau-Tests bleiben grün. — Beleg: Mutationen (16, per String-Ersetzung)
- [x] **AC-5:** Given ein Eintrag mit unbekannter `art`, unbekannter Stufe, `art` ohne beide Stufen oder Stufen ohne `art` / When eine der Vorschau-Routen (Trip, `kind=route`, `kind=vergleich`) aufgerufen wird / Then antwortet sie mit `422` und `code=ampel_feld_ungueltig`, Text in Kontosprache, nie mit `500` und nie mit stillem Δ-Rückfall. — Beleg: Mutationen (16, per String-Ersetzung)
- [x] **AC-6:** Given zwei verschiedene Nutzer mit je eigenem Trip / When Nutzer B die Vorschau mit Ampel-Feldern für den Trip von Nutzer A anfordert / Then bleibt es bei `404` wie heute; die neuen Felder öffnen keinen Weg zu fremden Daten. — Beleg: Mutationen (16, per String-Ersetzung)

## Dialog

### Runde 1
**Adversary:** Tests laufen: 6 Dateien, alle gruen (docs/artifacts/alarm-vorschau-ampelfelder/adversary-run.txt). Code reference: api/routers/validator.py:286 (Trip-Pruefung nach 404 und body_genau_einer), api/routers/validator.py:137 (ChangePayload art/stufe_von/stufe_bis), src/services/validator_render_service.py:250 (WeatherChange mit Feldern), src/services/validator_render_service.py:88 (validate_ampel_fields), src/services/compare_alert_preview_service.py:116 (Pruefung+Durchreichen im Vergleich-Zweig). Versandpfad unveraendert: git diff 5bded1dbd..HEAD zeigt keine Datei unter src/output oder ampel_alarm.py. Mutationen (16, per String-Ersetzung): Felder nicht durchreichen (trip/vergleich je Feld), Pruefung entfernen, 404/422-Reihenfolge tauschen, Fehler ungefangen -> alle von Tests gefangen ausser zwei. Ueberlebt: Stufe 'never' in stufe_von zulassen, und zusaetzliche Art 'x' zulassen. Zudem: Vergleich-Zweig mit nicht-String-Stufe (Liste/Objekt) wirft TypeError in validate_ampel_fields (src/services/validator_render_service.py:100) -> 422 mit code alarm_body_ungueltig statt ampel_feld_ungueltig.
**Implementierer:** (Tech Lead) Klarstellung: Trip-Vorschau rendert ohne Kontosprache (immer DE), kein lang-Nachzug; DE/EN nur ueber kind=vergleich und die 422-Texte.

### Runde 2
**Adversary:** Nachpruefung: AC-4 byte-gleich (test_trip_ohne_ampel_felder_bleibt_delta_text, test_vergleich_ohne_ampel_felder_bleibt_wie_versand gruen, Bestandstests gruen). AC-5: 422 mit ampel_feld_ungueltig auf trip, route, vergleich getestet (parametrisiert in tests/tdd/test_alarm_vorschau_ampelfelder_2875.py:317), nie 500; Text DE/EN. AC-6: 404 vor 422 (Mutation Pruefung-vor-404 rot). Luecke: Vergleich-Zweig Fremdnutzer+ungueltige Felder nicht getestet (Reihenfolge hier strukturell durch _load_preset vor _deviation gesichert, src/services/compare_alert_preview_service.py:52). Findings F001 (MEDIUM, Mutationen 'never'/'x' ueberleben: Stufen-Menge und Arten nicht eng getestet) und F002 (LOW, TypeError-Weg falscher Code) bleiben offen, blockieren aber keine AC.
**Implementierer:** offen

### Nachprüfung (Fix bdc69baf3)
**Adversary:** Code reference: src/services/validator_render_service.py:93-98 (isinstance(str) vor Mengenzugriff). Mutationen erneut (Sicherungskopie, Diff identisch): Stufe never in stufe_von zulassen -> rot (stufe_von_never), in stufe_bis -> rot, Art x -> rot (art_x), isinstance entfernen -> rot (test_nicht_text_ampel_felder_liefern_422_nie_500[stufe_von_liste-vergleich]). F001 und F002 behoben: kind=vergleich liefert fuer Nicht-Text 422 + ampel_feld_ungueltig (Test prueft Code, DE/EN-Text). Gezielter Lauf aller 6 Dateien gruen, AC-4-Tests gruen. git status sauber.
**Implementierer:** behoben.
**Tech Lead (Zitate):**
Code reference: api/routers/validator.py:286
Code reference: src/services/validator_render_service.py:93
Code reference: src/services/compare_alert_preview_service.py:117
Code reference: src/services/compare_alert_preview_service.py:122

Prüfung vor dem Bau des WeatherChange, Felder durchgereicht. Fremder Vergleich mit ungültigen Feldern → 404 ist per `test_fremder_nutzer_bekommt_404_auch_mit_ampel_feldern[vergleich-ungueltig]` bewacht (die vom Prüfer genannte Lücke besteht nicht).

### Nachprüfung 2 (Schlussprüfung 8d, Eingangsprotokoll)
**Adversary:** Schlussprüfung (Offline-Volllauf) fand F003 (MEDIUM): `_change_to_capture_dict` schrieb die neuen ChangePayload-Felder nicht ins Eingangsprotokoll (#1948, Vertrag verlustfrei) -> tests/unit/test_alert_input_capture_payload_schema.py::test_ac9 rot, Ampel-Alarme verloren ihre Stufen im Protokoll. Nach Fix: Code reference: src/services/trip_alert.py:162 (art/stufe_von/stufe_bis uebernommen), Aufruf trip_alert.py:976 ueber to_report, Ampel-Aenderungen aus ampel_alarm.py:307. Mutationen (7, per String-Ersetzung, Sicherungskopie, Diff identisch): je Feld weglassen, stufe_von/stufe_bis vertauschen, Konstanten -> alle rot. Delta-Eintraege mit None weiter akzeptiert. Gezielter Lauf gruen.
**Implementierer:** behoben (neuer Test test_2875_ampel_aenderung_wird_verlustfrei_protokolliert). Drei weitere Volllauf-Fehler in tests/tdd/test_3120_delta_alarm_ortszeitzone.py sind tageszeitabhaengig (Wanduhr-Anker), einzeln und parallel gruen, Nebenbefund in #1199.
**Tech Lead (Zitate):**
Code reference: src/services/trip_alert.py:162

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict
VERDICT: VERIFIED (F001 und F002 in Nachpruefung behoben, F003 in Nachpruefung 2 behoben und gegengeprueft)

## Klarstellungen
Die Trip-Vorschau (kind=route) rendert schon heute ohne Kontosprache (immer DE); die Spec aendert das nicht (kein lang-Nachzug). DE/EN in AC-3 ist ueber kind=vergleich, der Fehlertext in Kontosprache (AC-5) ueber die 422-Texte aller drei Wege geprueft.
Trip-Route/kind=route, Nicht-Text (Tech Lead): Das Eingabemodell (str | None) weist Nicht-Text-Werte vor der Fachpruefung mit der Standard-422 des Rahmens ab (detail-Liste, string_type); das ist das API-weite Muster fuer Typfehler und erfuellt 422/nie 500/nie stiller Delta-Rueckfall. code=ampel_feld_ungueltig gilt fuer typgerechte, aber fachlich unzulaessige Werte.

## Geprüfte Dateien

- sha256:40bcb55fd388d7c326ad93fb5caa6b675da0a61bad8473687ba1331699bb3794  api/routers/validator.py
- sha256:563b146b5d5809d8ecaaae7477cb96d279a62628fb569150d89a524aa8c72c4d  src/services/compare_alert_preview_service.py
- sha256:0d65924cf14ab05e818e4e790f4655f8b16988eb2c837e79360aaf1bd81e41b8  src/services/validator_render_service.py

## Prüfbasis

- base: 5bded1dbd8b35437a76440ae4a7b6e1e44e94e0e
- blob:3adb5789d333742c42c73f3709f8dc282b7e9ec6  api/routers/validator.py
- blob:b641666c2d45ea5a7fdc2bfca1f5a5e01ab01e0c  src/services/compare_alert_preview_service.py
- blob:5c8897d6c65e9b8ce58fe929e4b2af3781cd7c0e  src/services/validator_render_service.py
- fp:0eec64b2f10e61c1a56b3096bce4667547806c5a12c3e45bd767f0ee922fe002  api/routers/validator.py
- fp:c2c4328347c104069b63e22b0a98bccef198ffcb5d622b08659771c7bf4dc8fc  src/services/compare_alert_preview_service.py
- fp:d37ea12d5dd22343dfbda960cd7c04008b5dc6328c52a9b257a8a89e1b4cc583  src/services/validator_render_service.py

## Geprüfte Dateien

- sha256:40bcb55fd388d7c326ad93fb5caa6b675da0a61bad8473687ba1331699bb3794  api/routers/validator.py
- sha256:563b146b5d5809d8ecaaae7477cb96d279a62628fb569150d89a524aa8c72c4d  src/services/compare_alert_preview_service.py
- sha256:0d65924cf14ab05e818e4e790f4655f8b16988eb2c837e79360aaf1bd81e41b8  src/services/validator_render_service.py

## Prüfbasis

- base: 5bded1dbd8b35437a76440ae4a7b6e1e44e94e0e
- blob:3adb5789d333742c42c73f3709f8dc282b7e9ec6  api/routers/validator.py
- blob:b641666c2d45ea5a7fdc2bfca1f5a5e01ab01e0c  src/services/compare_alert_preview_service.py
- blob:5c8897d6c65e9b8ce58fe929e4b2af3781cd7c0e  src/services/validator_render_service.py
- fp:0eec64b2f10e61c1a56b3096bce4667547806c5a12c3e45bd767f0ee922fe002  api/routers/validator.py
- fp:c2c4328347c104069b63e22b0a98bccef198ffcb5d622b08659771c7bf4dc8fc  src/services/compare_alert_preview_service.py
- fp:d37ea12d5dd22343dfbda960cd7c04008b5dc6328c52a9b257a8a89e1b4cc583  src/services/validator_render_service.py

## Geprüfte Dateien

- sha256:40bcb55fd388d7c326ad93fb5caa6b675da0a61bad8473687ba1331699bb3794  api/routers/validator.py
- sha256:563b146b5d5809d8ecaaae7477cb96d279a62628fb569150d89a524aa8c72c4d  src/services/compare_alert_preview_service.py
- sha256:990063975d12bf1b60d0db81225468a4c2619996a22cfbc7564ef844f6221725  src/services/trip_alert.py
- sha256:0d65924cf14ab05e818e4e790f4655f8b16988eb2c837e79360aaf1bd81e41b8  src/services/validator_render_service.py

## Prüfbasis

- base: 5bded1dbd8b35437a76440ae4a7b6e1e44e94e0e
- blob:3adb5789d333742c42c73f3709f8dc282b7e9ec6  api/routers/validator.py
- blob:b641666c2d45ea5a7fdc2bfca1f5a5e01ab01e0c  src/services/compare_alert_preview_service.py
- blob:cadf21c76ad4c9e00dcf45d6f66d79a5ebeabcbd  src/services/trip_alert.py
- blob:5c8897d6c65e9b8ce58fe929e4b2af3781cd7c0e  src/services/validator_render_service.py
- fp:0eec64b2f10e61c1a56b3096bce4667547806c5a12c3e45bd767f0ee922fe002  api/routers/validator.py
- fp:c2c4328347c104069b63e22b0a98bccef198ffcb5d622b08659771c7bf4dc8fc  src/services/compare_alert_preview_service.py
- fp:e8b2d1017b7a1e1702218c5595c4cc52eb07d24ed266da1c7fedfc295ca4d96b  src/services/trip_alert.py
- fp:d37ea12d5dd22343dfbda960cd7c04008b5dc6328c52a9b257a8a89e1b4cc583  src/services/validator_render_service.py
