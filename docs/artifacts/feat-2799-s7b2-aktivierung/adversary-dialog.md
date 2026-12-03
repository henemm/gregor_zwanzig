# Adversary Dialog — feat-2799-s7b2-aktivierung
Spec: docs/specs/modules/feat_2799_s7b2a_vorbau.md
Datum: 2026-12-02 23:02

## Checkliste
- [x] **Input:** bezugsbereinigte oder rohe Ampel, Werte und Bezug in Metern.
- [x] **Output:** keine Änderung einer Ausgabe; neue Funktionen liefern die E2-Texte.
- [x] **Side effects:** keine, keine Datenmigration, keine neuen Alarme.
- [x] **AC-1:** Given eine aufgelöste Ampel und eine Bezugshöhe von 2400 m oder von 0 m / When `ampel_mit_bezug` aufgerufen wird / Then trägt die Kopie oben den Schlüssel `bezug_m` mit genau diesem Wert (auch 0), und die Eingabe-Ampel bleibt unverändert
- [x] **AC-2:** Given dieselbe Ampel ohne Bezugshöhe (`None`) / When `ampel_mit_bezug` aufgerufen wird / Then fehlt der Schlüssel `bezug_m` und beide relativen Metriken sind entfernt
- [x] **AC-3:** Given eine Ampel direkt aus `resolve_ampel` (ohne Bezug) und `AMPEL_LESER` zur Laufzeit um Nullgrad- und Schneefallgrenze erweitert / When `schwellen_aus_ampel` für beide Metriken gefragt wird / Then ist das Ergebnis jeweils `{}`
- [x] **AC-4:** Given dieselbe Ampel nach `ampel_mit_bezug(…, 2400)` und erweitertem `AMPEL_LESER` / When `schwellen_aus_ampel` für `freezing_level` gefragt wird / Then liefert sie die absoluten Grenzen: Alpen-Trekking unten −300/0/300 wird 2100/2400/2700
- [x] **AC-5:** Given der Anzeigewert 2650 m bei Bezug 2400 m im Kontext Etappe und im Kontext Ort / When der Formatierer DE aufgerufen wird / Then lauten die Texte „+250 m über höchster Stelle (2650 m)" und „+250 m über Ortshöhe (2650 m)"; bei 2280 m „−120 m unter höchster Stelle (2280 m)" und „−120 m unter Ortshöhe (2280 m)" mit dem Minuszeichen U+2212
- [x] **AC-6:** Given dieselben Werte / When der Formatierer EN aufgerufen wird / Then lauten die Texte „+250 m above highest point (2650 m)", „+250 m above location elevation (2650 m)", „−120 m below highest point (2280 m)" und „−120 m below location elevation (2280 m)"
- [x] **AC-7:** Given der Anzeigewert gleich der Bezugshöhe und ein Wert mit Nachkommastellen / When der Formatierer aufgerufen wird / Then steht „+0 m über …" bei Gleichstand und die Meter sind auf ganze Zahlen gerundet
- [x] **AC-8:** Given Deutsch und Englisch / When der Hinweis ohne Höhe angefordert wird / Then lautet er „keine Höhe bekannt, nicht bewertet" bzw. „no elevation known, not rated"
- [x] **AC-9:** Given der SMS-Helfer für die relative Ganzzahl / When er für +250, −120 und 0 aufgerufen wird / Then liefert er `+250`, `-120` (ASCII-Minus) und `+0`
- [x] **AC-10:** Given ein Trip-Briefing, dessen Mail über den Renderer-Rückfall mit unbereinigter Ampel (`resolve_ampel`, `html.py` ~l.815) entsteht, mit Nullgradgrenze 2300 m und zur Laufzeit erweitertem `AMPEL_LESER` / When die Mail erzeugt wird / Then bleibt die Nullgradgrenze ungefärbt
- [x] **AC-11:** Given alle bestehenden Golden-Dateien aller Kanäle ohne Aktivierung der neuen Metriken / When sie nach dem Teil laufen / Then sind alle Ausgaben byte-gleich zum Stand vor dem Teil (Gesamt-Spec AC-22), und kein Golden wird neu geschrieben

## Dialog

### Runde 1
**Adversary:** Tests in benannten Dateien gelaufen (Artefakt `docs/artifacts/feat-2799-s7b2-aktivierung/adversary-tests.txt`: 147 passed, 0 failed; Golden-Suiten `adversary-golden.txt`: Exit 0; `git status` zeigt keine geaenderte Datei unter tests/fixtures oder tests/golden).

Confirmations:
- AC-1:
  Code reference: src/app/ampel.py:245
  Evidence: Marker bei `bezug_m is not None` (auch 0), Kopie via deepcopy (Zeile 243). CONFIRMED (Mutationen 3 und 7 rot).
- AC-2:
  Code reference: src/app/ampel.py:251
  Evidence: bei None kein Marker, Metriken geloescht. CONFIRMED (Mutation 2 rot).
- AC-3:
  Code reference: src/app/ampel.py:403
  Evidence: Waechter vor der AMPEL_LESER-Pruefung. CONFIRMED (Mutation 1 rot an AC-3 UND AC-10, einzeln geprueft; Mutation 9 rot).
- AC-4:
  Code reference: src/app/ampel.py:403-407
  Evidence: mit Marker laufen die absoluten Grenzen durch. CONFIRMED.
- AC-5/AC-6/AC-7:
  Code reference: src/output/renderers/email/helpers.py:2260-2268
  Evidence: Vorzeichen, U+2212, `+0`, Rundung, Kontext-Schluessel. CONFIRMED (Mutationen 4, 5, 6, 8a, 11, 12 rot).
- AC-8:
  Code reference: src/output/renderers/email/helpers.py:2269-2271
  Evidence: Katalogschluessel DE/EN. CONFIRMED (Mutationen 6, 10 rot).
- AC-9:
  Code reference: src/app/ampel.py:262-264
  Evidence: `f"{...:+d}"` ASCII. CONFIRMED (Mutation 8b rot).
- AC-10:
  Code reference: src/app/ampel.py:403
  Evidence: echter Rueckfallpfad render_html, Test vergleicht mit/ohne Patch byte-gleich. CONFIRMED.
- AC-11: Goldens und Bestandstests gruen, keine Golden-Datei im Diff. CONFIRMED.
- Input/Output/Side effects:
  Code reference: src/app/ampel.py:403
  Evidence: Formatierer und `bezug_rel_sms` haben keinen Aufrufer in src (grep), `AMPEL_LESER` unveraendert, keine Persistenz, kein Alarm. CONFIRMED.

Mutations-Gegenprobe (String-Ersetzung, Sicherungskopie im Scratchpad, nach jeder Mutation Original wiederhergestellt, `diff -q` ohne Abweichung): alle 8 Spec-Mutationen plus 5 Zusatzmutationen (Waechter ueber Marker-Pfad, Hinweis-Text, Kontext vertauscht, int statt round, Waechter-Rueckfall) wurden von mindestens einem Test gefangen. Keine ungefangene Mutation.

Aufrufer-Suche (`grep -rn "ampel_mit_bezug\|schwellen_aus_ampel" src`): ampel_mit_bezug nur in trip_report.py:195, comparison.py:351/840/1209, compact_compare.py:238, compare_html.py:2028; alle uebergeben die Kopie unveraendert weiter. Keine Stelle filtert `metrics` oder kopiert die Ampel mit Verlust des Markers; keine Handbau-Ampel mit absoluten Grenzen. Alle Leser (metric_format.py:159, helpers.py 1584/1750/1826/1950-2127, builder.py:373, ampel_alarm.py:131/145) gehen durch `schwellen_aus_ampel`, also durch den Waechter.

Finding F001: Severity LOW, Category edge_case.
  Code reference: src/output/renderers/email/helpers.py:2265-2267
  Description: `rel` und `abs` werden unabhaengig gerundet; bei nicht ganzzahligem Bezug (z. B. 2650.6) und Wert 2650.4 steht "+0 m ... (2650 m)" waehrend der Bezug als 2651 m erscheint. Spec AC-7 verlangt nur Rundung je Wert, daher kein Verstoss; Remediation: spaetestens in S7b2b Bezug vorab auf ganze Meter runden, falls `bezug_fuer` Nachkommastellen liefern kann.

Finding F002: Severity LOW, Category edge_case.
  Code reference: src/app/ampel.py:245-246
  Description: `ampel_mit_bezug(ampel_mit_marker, None)` laesst den alten Marker stehen, waehrend die Metriken geloescht sind; folgenlos (fehlende Metrik liefert `{}`), aber der Marker luegt dann. Doppelte Anwendung mit Bezug verschiebt Grenzen doppelt (Bestandsverhalten). Remediation: bei None den Schluessel `bezug_m` per pop entfernen.

**Implementierer:** (nicht beteiligt, Kontextisolation)

### Runde 2
**Adversary:** Zweite Runde, gezielte Gegenprobe der Wirkstelle: Mutation 1 (Waechter entfernt) wurde am echten Nutzerpfad (render_html Rueckfall) geprueft, nicht nur an `schwellen_aus_ampel`: test_ac10 wird rot, die Zusicherung wirkt also dort, wo der Nutzer sie erreicht. Test-Ehrlichkeit: AC-10 patcht `app.ampel.AMPEL_LESER`, die einzige Lesestelle (`from x import y` nicht im Einsatz fuer die Konstante, Leser nutzen sie im Modul selbst); Vorbedingung (Skitouren-Offsets 300/800/1500) wird im Test assertet. Rundungsgrenzen manuell: 2400.4 -> "+0 m (2400 m)", 2399.4 -> "-1 m (2399 m)", SMS-Helfer -0.4 -> "+0" (kein "-0"). Keine weiteren Findings.
**Implementierer:** (nicht beteiligt)

## Herkunft der Vorbedingungen

| Vorbedingung | Herkunft |
|---|---|
| Skitouren-Offsets 300/800/1500, Alpen -300/0/300 | echte resolve_ampel-Aufloesung, im Test assertet |

Vorbedingungen (Skitouren-Offsets, Alpen-Trekking -300/0/300) stammen aus echten `resolve_ampel`-Aufloesungen im Test, nicht aus Mocks; im Test assertet.

## Verdict

VERDICT: VERIFIED (Findings F001 und F002 nur LOW, nicht blockierend)

## Geprüfte Dateien

- sha256:da28cc0daf884d978aecf59068681a380ff77b06384c8ccff5c7fbbd6edbe2b0  src/app/ampel.py
- sha256:0882ce6964aa16588bf1f77c68d3d09c8932217cd8686b1770fa878a446323f8  src/output/renderers/email/helpers.py

## Prüfbasis

- base: c73833bee6e28368cacb3cdb6f65d39ddd686855
- blob:7b00690a854c37939c4fa8fd3570351966c7fb47  src/app/ampel.py
- blob:d438c062d7b1ea65aa53545fdb162a9feae2ea6f  src/output/renderers/email/helpers.py
- fp:c800c421a45c47fb87225b7e774a5b53d069ec0077acc720f64e53ddf164cd0a  src/app/ampel.py
- fp:a4b570db41e12e3eb01ee5f3a494fd08e6699d602eb024a9389fa58604c7d1e8  src/output/renderers/email/helpers.py

## Geprüfte Dateien

- sha256:da28cc0daf884d978aecf59068681a380ff77b06384c8ccff5c7fbbd6edbe2b0  src/app/ampel.py
- sha256:0882ce6964aa16588bf1f77c68d3d09c8932217cd8686b1770fa878a446323f8  src/output/renderers/email/helpers.py

## Prüfbasis

- base: c73833bee6e28368cacb3cdb6f65d39ddd686855
- blob:7b00690a854c37939c4fa8fd3570351966c7fb47  src/app/ampel.py
- blob:d438c062d7b1ea65aa53545fdb162a9feae2ea6f  src/output/renderers/email/helpers.py
- fp:c800c421a45c47fb87225b7e774a5b53d069ec0077acc720f64e53ddf164cd0a  src/app/ampel.py
- fp:a4b570db41e12e3eb01ee5f3a494fd08e6699d602eb024a9389fa58604c7d1e8  src/output/renderers/email/helpers.py

## Geprüfte Dateien

- sha256:da28cc0daf884d978aecf59068681a380ff77b06384c8ccff5c7fbbd6edbe2b0  src/app/ampel.py
- sha256:0882ce6964aa16588bf1f77c68d3d09c8932217cd8686b1770fa878a446323f8  src/output/renderers/email/helpers.py

## Prüfbasis

- base: c73833bee6e28368cacb3cdb6f65d39ddd686855
- blob:7b00690a854c37939c4fa8fd3570351966c7fb47  src/app/ampel.py
- blob:d438c062d7b1ea65aa53545fdb162a9feae2ea6f  src/output/renderers/email/helpers.py
- fp:c800c421a45c47fb87225b7e774a5b53d069ec0077acc720f64e53ddf164cd0a  src/app/ampel.py
- fp:a4b570db41e12e3eb01ee5f3a494fd08e6699d602eb024a9389fa58604c7d1e8  src/output/renderers/email/helpers.py
