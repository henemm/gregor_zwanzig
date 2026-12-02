# Adversary Dialog — fix-3691-deviation-pruefer-echtmail
Spec: docs/specs/modules/fix_3691_deviation_pruefer_schwellen_aufbau.md
Datum: 2026-12-02 05:56

## Checkliste
- [x] **Input:** zugestellte oder gespeicherte Abweichungs-Alarm-Mail mit Ampel- und/oder Schwellen-Ereignissen, Konfiguration des Nutzers (`--konfig`), `--kontext`, `--lang`.
- [x] **Output:** Exit 0 „E2E bestanden“ nur, wenn alle bisherigen Prüfgruppen und die Schwellen-Kernprüfungen grün sind; sonst Exit 1 mit benannter Stelle (Ereignis, Metrik, Zeile, Ist, Soll); Exit 2 bei ungültigem Aufruf oder nicht vertrauenswürdiger Mail (unverändert).
- [x] **Side effects:** nur das bestehende Log `*_deviation_alert_validation.yaml`; keine Datenänderung. Das Gate-Skript sendet nur im bestehenden `--only deviation`-Lauf, nie im Standardlauf.
- [x] **AC-1:** Given die echte Renderer-Ausgabe der Test-Alarm-Mail mit Schwellen-Ereignissen (Beispiel-Änderungen aus `AlertTestService.beispiel_aenderungen`) als Trip-Einzel-Karte de und en, Trip-Mehrfach mit Werten über UND unter der Schwelle (de), Orts-Vergleich mit Ortsname vorn de und en sowie als Mischmail aus Ampel- und Schwellen-Ereignis / When der Prüfer jede Mail gegen die passende Konfiguration prüft / Then endet jeder Lauf mit Exit 0, und die bisherigen S1-Fixtures (`deviation_alert_de/en/orte_de.eml`) bleiben unverändert Exit 0.
- [x] **AC-2:** Given eine gute Schwellen-Mail / When der Pfeil der Änderung vertauscht wird (↑ statt ↓ und umgekehrt) / Then endet der Prüfer mit Exit 1 und nennt Ereignis, Metrik und die erwartete Richtung aus alt und neu.
- [x] **AC-3:** Given eine gute Schwellen-Mail / When das Urteil über/unter bzw. das ✓/✗ in der Einzel-Karte vertauscht wird, oder das Urteil dem Vergleich Δ gegen Schwelle widerspricht / Then endet der Prüfer mit Exit 1 und nennt Δ, Schwelle, Ist-Urteil und Soll-Urteil.
- [x] **AC-4:** Given eine gute Schwellen-Mail / When der Änderungsbetrag nicht |neu − alt| entspricht, die Einheit nicht zur Metrik passt (z. B. km/h an einer Gewitter-Stufe) oder der Orts-Präfix kein Ort der Konfiguration ist / Then endet der Prüfer je Verletzung mit Exit 1 und benennt die Stelle.
- [x] **AC-5:** Given eine gute Schwellen-Mail / When in der Einzel-Karte eine Pflichtzeile fehlt (z. B. „Wo & wann“), eine Metrik nicht alarmfähig ist (Trip: nicht in den aktiven `alert_rules`, ohne aktive Regel ist nur Böen erlaubt; Vergleich: nicht in `metric_alert_levels` bzw. den Standard-Levels oder nicht aktiv) oder die Kopfzählung nicht zur Zahl der Ereignisse passt / Then endet der Prüfer je Verletzung mit Exit 1 und benennt Karte, Metrik bzw. Zählung.
- [x] **AC-6:** Given Nutzer A und Nutzer B mit unterschiedlicher Einstellung (z. B. unterschiedliche `alert_rules` und Orte) und je eigener Schwellen-Alarm-Mail / When jede Mail gegen ihre eigene Konfiguration geprüft wird / Then bestehen beide, und die Mail von B gegen die Konfiguration von A endet mit Exit 1.
- [x] **AC-7:** Given eine Alarm-Mail mit einer Kopfzeile, die weder das Ampel- noch das Schwellen-Muster trifft / When der Prüfer läuft / Then endet er mit Exit 1 und der Meldung „Kopfzeile ohne bekannte Metrik“; der Schwellen-Zweig ist kein stiller Rückfall.
- [x] **AC-8:** Given der Prüfer und die Produktseite (Renderer, Katalog, Alarm-Listen) / When das Produkt-Soll im Testlauf verfälscht wird / Then bleibt das Prüfergebnis unverändert, weil das Soll des Schwellen-Zweigs von Hand im Prüfer steht (T6, ADR-0127).
- [x] **AC-9:** Given der Staging-Server mit dem Test-Alarm eines Prüfkontos / When `python3 .claude/tools/staging_mail_pruefen.py --typ deviation` sowie derselbe Aufruf mit `--lang en` laufen / Then enden beide mit Exit 0 (Live-E2E, Trip und Vergleich, echt zugestellte Mail). [Belegt (Kern-Schicht): der Staging-Prüfweg ruft denselben Prüfer als Unterprozess auf; Schwellen-Weiche über M10/M25/M26/M36 bewacht, Gate-Schwellen-Mails de/en über AC-11 grün. Steht aus: Live-Lauf de und en gegen Staging – laut Spec ausschließlich in /e2e-verify, Nachweis in `.claude/e2e_verified/<sha>.json`.]
- [x] **AC-10:** Given die Doku `docs/reference/mail_validators.md` / When ein Leser den Abschnitt zum Abweichungs-Alarm liest / Then beschreibt er den Schwellen-Zweig (Formen, Kernprüfungen, Alarmfähigkeit, Mischmail) und die Schwellen-Variante der Gate-Testmails (#3692).
- [x] **AC-11:** Given `send_gate_test_mails.py --only deviation` / When die Gate-Mails erzeugt werden (Kern-Schicht ohne Netz, wie AC-9 in #3626) / Then entsteht neben den Ampel-Mails je eine Schwellen-Mail für Trip und Orts-Vergleich (de und en), und der erweiterte Prüfer besteht jede mit Exit 0; wird der Prüfer auf den alten Ampel-only-Stand zurückverfälscht (Schwellen-Weiche aus), wird dieser Kern-Test rot, damit er nicht grün bleibt, während Staging rot ist.

## Dialog

### Runde 1
**Adversary:**
Tests (benannte Dateien, Worktree): test_deviation_alert_validator_schwelle.py, test_3626_deviation_gate_testmails.py, test_deviation_alert_mail_validator.py -> alle gruen (adversary-pytest-baseline.txt im Artefakt-Ordner). 36 Mutationen per String-Ersetzung, externe Sicherungskopie im Scratchpad, nach jedem Lauf cmp identisch (am Ende erneut geprueft, alle drei Dateien identisch). Rohprotokoll: adversary-mutationen.txt.

Mutationstabelle (gefangen = Zielsuite rot, erster roter Test):
- M1 Urteil >= nach >: gefangen (test_ac3_grenzfall_delta_gleich_schwelle_ist_ueber, ..._einzel_karte_...)
- M2 Pfeil-Pruefung entfernt: gefangen (test_ac2_pfeil_gegen_richtung_alt_neu)
- M3 Betrag entfernt: gefangen (test_ac4_betrag_ist_nicht_neu_minus_alt)
- M4 Einheit entfernt: gefangen (test_ac4_einheit_passt_nicht_zur_metrik)
- M5 Orts-Pruefung entfernt: gefangen (test_ac4_orts_praefix_ist_kein_ort_des_vergleichs)
- M6 Alarmfaehigkeit entfernt (Trip und Vergleich): gefangen (test_ac5_*_nicht_alarmfaehig, 13 rot)
- M7a Rueckfall-Regel "nur Boeen" entfernt: UNBEMERKT
- M7b Rueckfall-Schwelle 50 entfernt: UNBEMERKT
- M7c beide Rueckfall-Zweige entfernt: gefangen (test_ac5_trip_ohne_aktive_regel_nur_boeen_erlaubt); die Haelften decken sich nur gegenseitig
- M8a Kopfzaehlung != nach > (Obergrenze): UNBEMERKT
- M8b Kopfzaehlung (zaehl_fehler) entfernt: UNBEMERKT
- M9a Pflichtzeile Wo / M9b Pflichtzeile Aenderung entfernt: gefangen (test_ac5_einzel_karte_ohne_pflichtzeile)
- M10 Schwellen-Weiche aus: gefangen (test_ac1_echte_schwellen_mail_besteht); M25 nur Text-Weiche aus, M26 nur HTML-Weiche aus: gefangen (ac1)
- M11a Schwellen-Zweig prueft nichts: gefangen (ac2); M11b unbekanntes Muster still verschluckt: gefangen (test_ac7_kopfzeile_ohne_bekanntes_muster)
- M12 Gate-Skript ohne Schwellen-Mails: gefangen (test_ac11_schwellen_mails_bestehen_den_erweiterten_pruefer)
- M13 Vergleich "off" ignoriert: gefangen; M15 Trip "enabled" ignoriert: gefangen; M17 Markierung entfernt: gefangen; M18 Urteilswort entfernt: gefangen; M19 Betrag-Toleranz x10: gefangen; M28 Ort im Vergleich nie geprueft: gefangen; M34 Produktimport im Modul: gefangen (test_ac8_ratsche_kein_produktimport...); M35 Urteil komplett aus: gefangen; M36 Schwellen-Ereignis im Ampel-Zweig: gefangen (ac1)
- M14 Vergleich active_metrics ignoriert: UNBEMERKT
- M16 Trip mit Orts-Praefix erlaubt: UNBEMERKT
- M20 Stundenzeilen-Struktur im Schwellen-Zweig entfernt: UNBEMERKT
- M21 Kern-Vergleich HTML gleich Text im Schwellen-Zweig entfernt: UNBEMERKT
- M22 Kernpruefung 8 in validate_message komplett entfernt: UNBEMERKT
- M23 Kopfzaehlung im Text-Teil nicht geprueft: UNBEMERKT; M24 im Betreff nicht geprueft: UNBEMERKT
- M27 orte(): Stand-Zeilen-Quelle entfernt: UNBEMERKT
- M33 Pfeil in der Form "unter Schwelle" nicht geprueft: UNBEMERKT

Probe auf dem Original (trip_mehr): "3 -> 1 ueber Schwelle" ergibt Exit 1 (richtig); "3 Werte ueber der Alarm-Schwelle" -> "1 Werte ..." ergibt Exit 0 (Untergrenze der Kopf-Variante "Werte" wird nicht geprueft, anders als Spec-AC-5 "Kopfzaehlung passt nicht zur Zahl der Ereignisse" und Doku-Satz "zaehlt genau").

Code reference: .claude/hooks/_deviation_schwelle.py:305 (zaehl_fehler, Kernpruefung 8, von keinem Test erzwungen)
Code reference: .claude/hooks/_deviation_schwelle.py:286 (Rueckfall nur Boeen / Schwelle 50, Haelften einzeln unbemerkt)
Code reference: .claude/hooks/_deviation_schwelle.py:262 (_vergleich_aktiv, active_metrics-Zweig ohne Test)
Code reference: .claude/hooks/_deviation_schwelle.py:256 (Trip mit Orts-Praefix, ohne Test)
Code reference: .claude/hooks/_deviation_schwelle.py:190 (Pfeil-Soll der Form "unter")
Code reference: .claude/hooks/deviation_alert_mail_validator.py:516 (Aufruf zaehl_fehler, Entfernen unbemerkt)
Code reference: .claude/hooks/deviation_alert_mail_validator.py:447 (_struktur_fehler im Schwellen-Zweig, Entfernen unbemerkt)
Code reference: .claude/hooks/deviation_alert_mail_validator.py:459 (Kern HTML=Text im Schwellen-Zweig, Entfernen unbemerkt)
Code reference: .claude/hooks/deviation_alert_mail_validator.py:183 (Weiche, gefangen)

Findings:
  F001 | HIGH | edge_case | .claude/hooks/_deviation_schwelle.py:305 | Kernpruefung 8 (zaehl_fehler) ist tot: M8a, M8b, M22, M23, M24 unbemerkt. Die Tests test_ac5_kopfzaehlung_* verfaelschen nur nach oben (3 nach 4); das faengt schon die bestehende S1-Pruefung (_ANZAHL_TEIL). | AC-5, Doku "zaehlt genau" | Untergrenze, Text-Teil, Betreff und Mischmail (Ampel zaehlt nicht) ungeprueft. | Fix: Tests mit Untergrenze (3 nach 1 "ueber Schwelle") je in HTML, Text und Betreff, Mischmail mit Ampel-Ereignis.
  F002 | MEDIUM | edge_case | .claude/hooks/_deviation_schwelle.py:286 | Rueckfall: "nur Boeen" (M7a) und "Schwelle 50" (M7b) je einzeln unbemerkt; der Test faengt nur, weil Niederschlag/Gewitter zufaellig eine Schwelle ungleich 50 haben. | AC-5 Gegenprobe | Fix: Test Boeen mit Schwelle 60 ohne Regel gibt Exit 1 (Schwellenmeldung); Nicht-Boeen mit Schwelle 50 ohne Regel gibt Exit 1 (nur-Boeen-Meldung).
  F003 | MEDIUM | edge_case | .claude/hooks/_deviation_schwelle.py:256 | Orts-Praefix in einem Trip-Alarm (M16) ungeprueft. | AC-4 | Fix: Test mit Orts-Praefix in Trip-Mehrfach-Mail, Exit 1 "in einem Trip-Alarm".
  F004 | MEDIUM | edge_case | .claude/hooks/deviation_alert_mail_validator.py:447 | Stundenzeilen-Struktur im Schwellen-Zweig (M20) und HTML-gleich-Text-Vergleich der Schwellen-Ereignisse (M21, Z. 459) von keinem Test bewacht. | AC-1 Output "alle bisherigen Pruefgruppen" | Fix: Test Stundenzeile im Text-Teil einer Schwellen-Mail verfaelschen bzw. nur den HTML-Teil verfaelschen, Exit 1 "HTML und Text weichen ab".
  F005 | MEDIUM | edge_case | .claude/hooks/_deviation_schwelle.py:262 | Vergleich: active_metrics-Zweig (M14) ungeprueft; Spec AC-5 nennt "nicht aktiv" ausdruecklich. | AC-5 | Fix: Test mit active_metrics ohne Boeen, Exit 1.
  F006 | MEDIUM | spec_violation | .claude/hooks/_deviation_schwelle.py:305 | "N Werte ueber der Alarm-Schwelle" wird nach unten nicht geprueft (Probe: Exit 0 bei 1 statt 3); Spec-AC-5 und Doku sagen "passt zur Zahl" bzw. "zaehlt genau". | AC-5 | Fix: Untergrenze auch fuer die Kopf-Variante pruefen oder Spec und Doku auf "hoechstens" praezisieren (S1 F016 bewusst) und den Widerspruch aufloesen.
  F007 | LOW | edge_case | .claude/hooks/_deviation_schwelle.py:190 | Pfeil der Form "unter Schwelle" (M33) und Ortsliste aus der Stand-Zeile (M27, Z. 311) ungeprueft. | AC-2 | Fix: Test Pfeil in UNTER-Fixture auf Aufwaerts, Exit 1; Test mit Ort nur in der Stand-Zeile.
  F008 | LOW | anti_pattern | .claude/hooks/_deviation_schwelle.py:1 | Neues Modul ist untracked; fehlt es im Commit, bricht der Pruefer und der Staging-Weg komplett (Import beim Start). | Rollout | Fix: beim Commit mit aufnehmen, Bau-Check vor dem PR.

Confirmations:
  AC-1 CONFIRMED: Code reference: .claude/hooks/deviation_alert_mail_validator.py:183 (Weiche faengt alle Fixtures; M10, M25, M26, M36 rot)
  AC-2 CONFIRMED (mit F007): Code reference: .claude/hooks/_deviation_schwelle.py:188 (M2 rot)
  AC-3 CONFIRMED: Code reference: .claude/hooks/_deviation_schwelle.py:219 (M1, M17, M18, M35 rot)
  AC-4 CONFIRMED (mit F003): Code reference: .claude/hooks/_deviation_schwelle.py:205 (M3, M4, M5, M19, M28 rot)
  AC-5 TEILWEISE: Pflichtzeilen und Alarmfaehigkeit bewacht (M6, M9, M13, M15); Kopfzaehlung, Rueckfall-Haelften, active_metrics nicht (F001, F002, F005, F006)
  AC-6 CONFIRMED: Code reference: .claude/hooks/_deviation_schwelle.py:272 (Kreuzpruefung Exit 1 getestet, M6 rot)
  AC-7 CONFIRMED: Code reference: .claude/hooks/deviation_alert_mail_validator.py:443 (M11b rot)
  AC-8 CONFIRMED: Code reference: .claude/hooks/_deviation_schwelle.py:15 (M34 rot, Quelltext-Waechter greift)
  AC-9: Live-Staging, in /e2e-verify, nicht Teil dieses Laufs
  AC-10 CONFIRMED: Doku beschreibt Schwellen-Zweig und Gate-Mails (doc-compliance-Test gruen); Aussage "zaehlt genau" siehe F006
  AC-11 CONFIRMED: Code reference: scripts/send_gate_test_mails.py:734 (M12 und M10 machen den Kern-Test rot)

**Implementierer:**
(Antwort auf F001 bis F008 steht aus)

### Runde 2
**Adversary:**
Gegenprobe auf die Runde-1-Annahmen: (1) Sind die unbemerkten Mutationen durch bestehende Pruefungen verdeckt? M8: Obergrenze ja (S1-Pruefung), Untergrenze am Original per Probe rot, F001 bleibt, weil kein Test sie erzwingt. M7a und M7b verdecken sich gegenseitig, M7c rot. (2) Wirkungsstelle: .claude/tools/staging_mail_pruefen.py ruft denselben Pruefer als Unterprozess auf (--typ deviation), kein eigener Pfad; die Weiche wirkt dort. (3) Alle Mutationen zurueckgenommen, cmp identisch. Keine neuen Befunde ausser Runde 1.
**Implementierer:**
(offen)

## Herkunft der Vorbedingungen

Fixtures tests/fixtures/mail/deviation_alert_schwelle_*.eml stammen aus echter Renderer-Ausgabe (Spec); Verfaelschungen im Test per String-Ersetzung mit Vorbedingungs-Assert.

## Verdict
BROKEN (Runde 1): alle Tests gruen, aber 11 unbemerkte Mutationen (F001 bis F008). Kein CRITICAL. AC-9 in /e2e-verify.

---
## Runde 2 (nach Fix-Loop 1) — 2026-12-02
Spec: docs/specs/modules/fix_3691_deviation_pruefer_schwellen_aufbau.md (Scheibe von Epic #3585 / Paket #3692; ACs gegen Spec geprueft)
Tests (benannte Dateien: schwelle, 3626-gate-testmails, deviation_alert_mail_validator, Ratsche): 394 passed, 0 failed (docs/artifacts/fix-3691-deviation-pruefer-echtmail/adversary-runde2-pytest.txt).
Mutationen: 65 + 15 = 80 Faelle, Einzel-String-Ersetzung, Sicherungskopie im Scratchpad, nach jedem Fall cmp identisch (Endstand per Dateivergleich identisch). Ergebnis: adversary-mutationen-runde2.txt.

**Adversary:**
Wiederholung der Runde-1-Luecken: M7a, M7b, M8a, M8b (=Zaehl != nach > bzw. Entfernen), M14, M16 (=M5), M20, M21, M22, M23, M24, M27 (Stand-Zeile), M33: ALLE jetzt GEFANGEN (je ein benannter f00x-Test). F006: Kernpruefung "N Werte ueber der Alarm-Schwelle" = Zahl aller HTML-Ereignisse, nach unten gefangen (M8d, M8i, N5, N8), nach oben deckt S1 ab (M8c2 aequivalent). Ampel-Obergrenze intakt: N1, N2, M22b (Kernpr. 8 auch auf reine Ampel-Mails) rot; Weiche "any Schwelle" N7 rot.
Wirkungsstelle: Kernpruefung 8 wird in validate_message (der Weg, den der Nutzer-/Staging-Aufruf erreicht) mutiert (M22, M22b-e, N5-N7), nicht nur im Modul.

Unbemerkte Mutationen (Rest, alle ohne Wirkung auf Nutzer-Entscheidungen der Scheibe):
| ID | Mutation | Bewertung |
|---|---|---|
| M21d | Stundenzeilen aus _ds.kern entfernt (HTML=Text im Schwellen-Zweig vergleicht Stunden nicht) | Finding F009 MEDIUM |
| M22d | n_alle zaehlt nur Schwellen-Ereignisse statt aller (Mischmail mit Ampel) | Finding F010 LOW (kein Fixture mit "N Werte ..." in Mischmail) |
| M8j | "over threshold" aus _UEBER_ZAHL (EN-Untergrenze) | Finding F011 LOW |
| M4b | Einheit am alten Wert nicht geprueft | Finding F012 LOW |
| M9c | Meldung "Urteilswort unbekannt" entfernt | Finding F013 LOW |
| M2b, M19b, M27b, M27c, M31, M32, M8f, M8h | Pfeil bei gleichen Werten, Stellenzahl nur Delta, Orte nur aus Betreff, TEST-Ausnahme, Reihenfolge Aenderung/Schwelle, Doppelzeile Einzel-Karte, ueber() mit urteil False, Lookbehind | Finding F014 LOW (Sammelposten) |
| M8c2, M22e, N4, N6 | aequivalent (S1-Obergrenze bzw. HTML=Text-Abgleich decken ab) | kein Finding |

Findings:
  F009 | MEDIUM | edge_case | .claude/hooks/_deviation_schwelle.py:168-170 | kern() enthaelt die Stundenzeilen, aber kein Test verfaelscht sie nur in einem Teil: Mutation M21d (Stundenzeilen aus dem Kern) bleibt gruen. | AC-1 Output "alle bisherigen Pruefgruppen" | HTML=Text-Abgleich der Stundenzeilen im Schwellen-Zweig ungeprueft. | Fix: Test wie test_f004_nur_html_verfaelscht mit Stundenzeile (z. B. "09:00 | ..." nur im HTML aendern).
  F010 | LOW | edge_case | .claude/hooks/deviation_alert_mail_validator.py:515-517 und .claude/hooks/_deviation_schwelle.py:315 | n_alle = len(HTML-Ereignisse) (Ampel zaehlt mit, passend zu render.py:1411 n=len(evs)); M22d unbemerkt, weil keine Mischmail eine "N Werte ..."-Zeile hat. | AC-5/F006 | Soll fuer Mischmail nicht belegt. | Fix: Test mit synthetischer Mischmail (zwei Ereignisse, "2 Werte ...") oder Soll in Doku festhalten.
  F011 | LOW | edge_case | .claude/hooks/_deviation_schwelle.py:58 | EN-Untergrenze "N over threshold" ungeprueft (M8j). | AC-5 | Fix: EN-Fixture (orte_en) "16 over threshold" -> 15, Exit 1.
  F012 | LOW | edge_case | .claude/hooks/_deviation_schwelle.py:244 | Einheit am alten Wert (Einzel-Karte: Einheit Pflicht, Mehrfach: keine) ungeprueft (M4b). | AC-4 | Fix: Test "40 km/h" -> "40 mm" in Einzel bzw. "40 km/h" im Mehrfach-alt.
  F013 | LOW | edge_case | .claude/hooks/_deviation_schwelle.py:184-186 | Unbekanntes Urteilswort der Einzel-Karte (neben/unter-Wort) ohne Test (M9c). | AC-3 | Fix: Test mit "neben Alarm-Schwelle 50 km/h ✗".
  F014 | LOW | anti_pattern | .claude/hooks/_deviation_schwelle.py:195,214,309-324 | Sammelposten M2b, M19b, M27b, M27c, M31, M32, M8f, M8h: Kleinstellen ohne Test. | Mutations-Pflicht | Optional nachziehen (Pfeil bei gleichen Werten "→", Ort nur im Betreff, Doppelzeile).

Confirmations:
  AC-1 CONFIRMED: .claude/hooks/deviation_alert_mail_validator.py:445 (Weiche; M10, M30, M11b, M27d rot; 394 gruen)
  AC-2 CONFIRMED: .claude/hooks/_deviation_schwelle.py:190-199 (M2, M33 rot; F014 nur Gleichstand)
  AC-3 CONFIRMED: .claude/hooks/_deviation_schwelle.py:221-234 (M1, M1b, M17, M35 rot; F013)
  AC-4 CONFIRMED: .claude/hooks/_deviation_schwelle.py:207-261 (M3, M4, M4c, M4d, M5, M19, M28, M38 rot; F012)
  AC-5 CONFIRMED: .claude/hooks/_deviation_schwelle.py:274-317 (M6, M7a-c, M9a/b, M13, M13b, M14, M14b, M8a-e, M23, M24, M22, M22b rot; F010, F011)
  AC-6 CONFIRMED: test_ac6_zwei_nutzer_kreuzpruefung (M6, M37 rot)
  AC-7 CONFIRMED: .claude/hooks/_deviation_schwelle.py:131-157 (M29, M11b rot)
  AC-8 CONFIRMED: Quelltext-Waechter (M34 aus Runde 1; unveraendert)
  AC-9: nicht Teil dieses Laufs (/e2e-verify, Live-Staging)
  AC-10 CONFIRMED: doc-compliance-Test gruen; "zaehlt genau" jetzt durch F006 gedeckt
  AC-11 CONFIRMED: Gate-Testmails-Test gruen (3626-Datei)
  Runde-1-Findings F001-F008: erledigt (je Mutation jetzt rot); F008 (Modul untracked) bleibt Commit-Pflicht: git status zeigt .claude/hooks/_deviation_schwelle.py noch "??".

**Implementierer:**
(offen; F009 empfohlen, Rest optional)

## Verdict (Runde 2)
VERDICT: VERIFIED

Alle Runde-1-Luecken geschlossen, keine CRITICAL/HIGH, F009 MEDIUM sowie F010-F014 LOW als Nacharbeit. AC-9 in /e2e-verify. Vor dem Commit _deviation_schwelle.py mit aufnehmen.

## Geprüfte Dateien

- sha256:600280b73badc9b21d9d4fbf28f83902a5ba7b46cf67f37c19c9eecea3cde470  .claude/hooks/_deviation_schwelle.py
- sha256:1d5673105377a4e2b44ce2cfa43d80f14e8911d95bf0e9a6d69bd895f98b094e  .claude/hooks/deviation_alert_mail_validator.py

## Prüfbasis

- base: 56fcb5d8d2c548af9807703ec0b06c791e511ebd
- blob:68601e8945a882e222f7b360b1987381979ee627  .claude/hooks/_deviation_schwelle.py
- blob:29b73df7101be761fb159cbdde2cb6f2628f574a  .claude/hooks/deviation_alert_mail_validator.py

## Geprüfte Dateien

- sha256:600280b73badc9b21d9d4fbf28f83902a5ba7b46cf67f37c19c9eecea3cde470  .claude/hooks/_deviation_schwelle.py
- sha256:1d5673105377a4e2b44ce2cfa43d80f14e8911d95bf0e9a6d69bd895f98b094e  .claude/hooks/deviation_alert_mail_validator.py

## Prüfbasis

- base: 56fcb5d8d2c548af9807703ec0b06c791e511ebd
- blob:68601e8945a882e222f7b360b1987381979ee627  .claude/hooks/_deviation_schwelle.py
- blob:29b73df7101be761fb159cbdde2cb6f2628f574a  .claude/hooks/deviation_alert_mail_validator.py

## Geprüfte Dateien

- sha256:600280b73badc9b21d9d4fbf28f83902a5ba7b46cf67f37c19c9eecea3cde470  .claude/hooks/_deviation_schwelle.py
- sha256:1d5673105377a4e2b44ce2cfa43d80f14e8911d95bf0e9a6d69bd895f98b094e  .claude/hooks/deviation_alert_mail_validator.py

## Prüfbasis

- base: 56fcb5d8d2c548af9807703ec0b06c791e511ebd
- blob:68601e8945a882e222f7b360b1987381979ee627  .claude/hooks/_deviation_schwelle.py
- blob:29b73df7101be761fb159cbdde2cb6f2628f574a  .claude/hooks/deviation_alert_mail_validator.py
