# Adversary Dialog — feat-3144-sms-vorschau-paritaet
Spec: docs/specs/modules/feat_3144_sms_vorschau_paritaet.md
Datum: 2026-12-03 09:56

## Checkliste
- [x] **AC-1:** Given eine amtliche Gewitterwarnung am Etappenort und ein Trip mit eingeschalteten amtlichen Warnungen / When Versand und SMS-Vorschau desselben Trips laufen / Then zeigt die Vorschau denselben Warnblock (`!TS:M@5`) wie die zugestellte SMS.
- [x] **AC-2:** Given die Warnquelle ist nicht abrufbar oder der Abruf wirft einen Fehler / When die SMS-Vorschau läuft / Then steht dort derselbe Ausfall-Marker (`X?`) wie in der zugestellten SMS und nie eine Entwarnung.
- [x] **AC-3:** Given ein Teilausfall (Wetter für ein Segment fehlt) im Tagesfenster / When Versand und SMS-Vorschau laufen / Then tragen beide dieselben `?`-Token, weil die Vorschau `has_gap` über denselben Berechnungspunkt bestimmt.
- [x] **AC-4:** Given ein Trip ohne Nacht-Anzeige (`night_weather_needed` False) / When die SMS-Vorschau läuft / Then holt sie das Nachtwetter wie der Versand, für den Nutzer der Anfrage, und die SMS ist byte-gleich zur zugestellten.
- [x] **AC-5:** Given ein Trip, dessen einzige Etappe in der Vergangenheit liegt, und ein Test-Versand mit Etappen-Ersatz / When die SMS-Vorschau ohne ausdrücklichen Tag läuft / Then zeigt sie dieselbe SMS wie der Test-Versand (Wetter-Abruf auf heute geklemmt), und ein ausdrücklicher Tag ohne Etappe wirft weiter `vorschau_etappe_fehlt`.
- [x] **AC-6:** Given zwei verschiedene Nutzer mit je eigenem Trip / When beide ihre SMS-Vorschau abrufen / Then entspricht jede ihrer eigenen zugestellten SMS, das Nachtwetter wird je für den Nutzer der Anfrage geholt (nie `default`, nie der andere), und der fremde Trip ist nicht abrufbar.
- [x] **AC-7:** Given das Zielsegment fällt aus (Zielort-Reihe hat Lücken), das geholte Nachtwetter am Ziel ist aber vollständig / When Versand und SMS-Vorschau laufen / Then berechnen beide `has_gap` mit dem Nachtwetter, die SMS trägt keine `?`-Token und ist byte-gleich zur zugestellten.

## Dialog

### Runde 1
**Adversary:** Mac-Pruefung auf Merge-Stand (3f84b2f3a + gestagter Squash aus #3604). Alle 5 Pflicht-Testdateien gruen (50 passed), dazu 18 Nachbardateien (Scheduler/Versand/Vorschau/#3091, Offline-Flags) gruen, 1 Skip (Trip in Vergangenheit, vorbestehend). #3091: `_ab_jetzt_beschneiden` (src/services/trip_report_scheduler.py:1827) greift nur bei `on_demand and morning` im Versand; die Vorschau laeuft nie als on_demand, kuerzt also nicht. Das ist keine neue Abweichung durch #3144 (Vorschau bildet den geplanten Versand ab, nicht den Ad-hoc-Abruf), bricht keinen Test, wird als F-ADV-3 (LOW, AMBIGUOUS-Hinweis) vermerkt. `has_gap` im Versand wird nach dem Beschneiden berechnet (notification_service.py:772), also unveraendert gueltig. Mutationsrunde (15 Verfaelschungen per String-Ersetzung): 13 gefangen, 2 echte Luecken: M5b und M9.
  Finding F-ADV-1 (MEDIUM, edge_case): M5b `allow_test_fallback=target_date is None` -> `True` (src/services/preview_service.py:279) laesst die gesamte Zielsuite gruen. Die Zusicherung "ausdruecklicher Tag ohne Etappe wirft weiter vorschau_etappe_fehlt" (AC-5 Halbsatz 2) ist nur ueber `_build_report` mit Default False geprueft (tests/tdd/test_trip_briefing_aufbau.py:442), nicht an der Stelle, die sie bewirkt (`render_sms_preview` mit `target_date`). Ohne die Verzweigung zeigte die Vorschau fuer einen leeren Tag stillschweigend eine andere Etappe.
  Finding F-ADV-2 (LOW, edge_case): M9 `start_hour=start, end_hour=ende` -> `None` in `trip_has_gap` (src/services/trip_briefing_aufbau.py:136) bleibt ungefangen, auch von test_daywindow_configurable, test_day_window_gap_detection, test_notification_service. Das konfigurierte Tagesfenster am gemeinsamen Berechnungspunkt (AC-3) ist nicht bewacht; compute_has_gap selbst ist getestet, die Fensteraufloesung in trip_has_gap nicht.
**Implementierer:** (Prueferrolle, kein Implementierer in dieser Mac-Runde; die Cloud-Umsetzung steht in adversary-dialog-cloud.md.)

### Runde 2
**Adversary:** Zweite Runde: Wirkungsort statt Codeort. AC-1/2/8: Mutationen M1 (Vorschau laedt keine Warnungen), M2b (Schalter -> nie laden), M8 (Versand laedt keine Warnungen) rot ueber render_sms_preview/_send_trip_report_outcome (je 5 Tests). AC-3: M3 (has_gap=False Vorschau) rot (2), M7c (trip_has_gap konstant False) rot (6, auch Versand-Goldens). AC-4: M4 (Nachtwetter nur bei Bedarf) rot (4). AC-5: M5 (Test-Ersatz aus), M5c (Klemme entfernt), M10 (Vorschau ignoriert Klemme) je rot. AC-6: M6 (user_id default) und M6b (None) rot (je 4, u. a. Zwei-Nutzer-Test). AC-7: M7 (Vorschau ohne Nachtwetter) und M7b (Versand ohne Nachtwetter) rot (je 1). M2 (try/except um den Aufruf) ist ein aequivalenter Mutant, weil das Fallback `official_alerts_unavailable` innerhalb von `_lade_amtliche_warnungen` greift; nicht als Finding gewertet. Alle Quelldateien nach jeder Mutation per Kopie zurueckgesetzt, Diff gegen Sicherung leer, `git diff --stat -- src/` leer.
**Implementierer:** (entfaellt, siehe oben)

## Herkunft der Vorbedingungen

Keine Sprachprofil-Konfiguration; Tests nutzen Offline-Fixtures und einen netzfreien Ersatz fuer den Warnabruf mit echten OfficialAlert-Werten, zwei verschiedene echte user_id (AC-6). Mac-Lauf mit `--disable-socket`-Offline-Flags.

## Findings

Finding:
  ID: F-ADV-1
  Severity: MEDIUM
  Category: edge_case
  Code reference: src/services/preview_service.py:279
  Description: `allow_test_fallback=target_date is None` trennt Test-Ersatz (ohne Tag) von ausdruecklichem Tag; Mutation auf `True` bleibt in der Zielsuite gruen.
  Spec requirement: AC-5 — ausdruecklicher Tag ohne Etappe wirft weiter `vorschau_etappe_fehlt`
  Conflict: Der Halbsatz ist nur gegen `_build_report` mit Default False getestet (tests/tdd/test_trip_briefing_aufbau.py:442), nicht ueber `render_sms_preview(target_date=...)`.
  Remediation: Test in test_3144_sms_vorschau_paritaet.py: Trip mit nur vergangener Etappe, `render_sms_preview(..., target_date=<Tag ohne Etappe>)` erwartet LookupError mit Code `vorschau_etappe_fehlt`.

Finding:
  ID: F-ADV-2
  Severity: LOW
  Category: edge_case
  Code reference: src/services/trip_briefing_aufbau.py:136
  Description: `trip_has_gap` loest das konfigurierte Tagesfenster aus `report_config` auf; Mutation auf `start_hour=None, end_hour=None` bleibt ungefangen.
  Spec requirement: AC-3 — has_gap ueber denselben Berechnungspunkt
  Conflict: Fensteraufloesung in `trip_has_gap` ist nirgends bewacht (nur `compute_has_gap` selbst).
  Remediation: Test mit gesetztem `day_window_end_hour`, bei dem eine Luecke nur im konfigurierten, nicht im Default-Fenster liegt, fuer Vorschau und Versand.

Finding:
  ID: F-ADV-3
  Severity: LOW
  Category: edge_case
  Code reference: src/services/trip_report_scheduler.py:1827
  Description: #3091 `_ab_jetzt_beschneiden` wirkt nur im Ad-hoc-Versand (`on_demand` + morning); die Vorschau kuerzt nicht. Fuer den geplanten Versand besteht Paritaet, fuer einen Ad-hoc-Abruf "heute" mitten am Tag koennen SMS-Werte (z. B. Max ueber den Rest des Tages) abweichen. Nicht durch #3144 eingefuehrt, nicht von der Spec abgedeckt.
  Spec requirement: Epic-Vorgabe #1743 — SMS-Vorschau = zugestellte SMS
  Conflict: Keine AC verlangt es; kein Test bricht.
  Remediation: Entscheidung dokumentieren (Vorschau = geplanter Versand) oder Folgeticket.

## Mutationstabelle

| Mutation | Ort | Ergebnis |
|---|---|---|
| M1 Warnungen in Vorschau nicht laden | trip_briefing_aufbau.py:392 | gefangen (5) |
| M2 try/except um Warn-Aufruf | trip_briefing_aufbau.py:392 | aequivalent, ungefangen (kein Finding) |
| M2b Schalter ignorieren, nie laden | trip_briefing_aufbau.py:112 | gefangen (5) |
| M3 Vorschau has_gap=False | trip_briefing_aufbau.py:417 | gefangen (2) |
| M4 Nachtwetter nur bei Bedarf | trip_briefing_aufbau.py:322 | gefangen (4) |
| M5 Test-Ersatz Vorschau aus | preview_service.py:279 | gefangen (1) |
| M5b Test-Ersatz auch mit ausdruecklichem Tag | preview_service.py:279 | UNGEFANGEN (F-ADV-1) |
| M5c Klemme entfernt | trip_briefing_aufbau.py:100 | gefangen (1) |
| M6 Nachtwetter user_id default | trip_briefing_aufbau.py:322 | gefangen (4) |
| M6b Nachtwetter user_id None | trip_briefing_aufbau.py:322 | gefangen (4) |
| M7 has_gap ohne Nachtwetter (Vorschau) | trip_briefing_aufbau.py:417 | gefangen (1) |
| M7b has_gap ohne Nachtwetter (Versand) | notification_service.py:772 | gefangen (1) |
| M7c trip_has_gap konstant False | trip_briefing_aufbau.py:124 | gefangen (6) |
| M8 Versand laedt keine Warnungen | trip_report_scheduler.py:1842 | gefangen (5) |
| M9 Tagesfenster ignorieren | trip_briefing_aufbau.py:136 | UNGEFANGEN (F-ADV-2) |
| M10 Vorschau ignoriert Klemme | trip_briefing_aufbau.py:~378 | gefangen (1) |

## Confirmations

Confirmation:
  AC: AC-1
  Code reference: src/services/trip_briefing_aufbau.py:112
  Evidence: gemeinsamer Lader; M1, M2b, M8 rot ueber echte Pfade.
  Status: CONFIRMED

Confirmation:
  AC: AC-2
  Code reference: src/services/trip_briefing_aufbau.py:392
  Evidence: Ausfall-Faelle (nicht abrufbar/wirft) im Test rot bei M1/M2b/M8, Marker `X?`, nie Entwarnung.
  Status: CONFIRMED

Confirmation:
  AC: AC-3
  Code reference: src/services/notification_service.py:772
  Evidence: Versand und Vorschau rufen `aufbau.trip_has_gap` (trip_briefing_aufbau.py:124); M3, M7c rot. Einschraenkung F-ADV-2 (LOW).
  Status: CONFIRMED

Confirmation:
  AC: AC-4
  Code reference: src/services/trip_briefing_aufbau.py:322
  Evidence: Nachtwetter immer, mit user_id der Anfrage; M4 rot.
  Status: CONFIRMED

Confirmation:
  AC: AC-5
  Code reference: src/services/preview_service.py:279
  Evidence: Halbsatz 1 (Test-Ersatz, Klemme) durch M5, M5c, M10 gefangen; Halbsatz 2 (ausdruecklicher Tag wirft) nur indirekt, M5b ungefangen (F-ADV-1, MEDIUM). Fehlercode bleibt im Baustein (trip_briefing_aufbau.py:350) intakt.
  Status: CONFIRMED (mit Finding)

Confirmation:
  AC: AC-6
  Code reference: src/services/trip_briefing_aufbau.py:322
  Evidence: M6/M6b rot, Zwei-Nutzer-Test grün; fremder Trip nicht abrufbar (tests/test_preview_service_user_isolation.py gruen).
  Status: CONFIRMED

Confirmation:
  AC: AC-7
  Code reference: src/services/trip_briefing_aufbau.py:417
  Evidence: has_gap mit `anr.night_weather`; M7 und M7b rot.
  Status: CONFIRMED

## Zwischenergebnis Runde 1
Runde 1: AMBIGUOUS (überholt durch Runde 2)

Alle 7 ACs funktional bewiesen, 50 + 18 Nachbardateien gruen, 13 von 15 Mutationen gefangen (M2 aequivalent). Zwei Test-Luecken (F-ADV-1 MEDIUM, F-ADV-2 LOW) und ein Hinweis auf #3091 (F-ADV-3 LOW). Kein Spec-Bruch, aber die MEDIUM-Luecke sollte vor Merge per Test geschlossen werden.

## Runde 2 (Nachprüfung nach Fix von F-ADV-1/F-ADV-2)

**Adversary:** Beide neuen Tests selbst gelesen (tests/tdd/test_3144_sms_vorschau_paritaet.py:232 und :247) und die 5 Zielsuiten neu gelaufen: 52 passed, 0 failed. Kein Mock-Theater: beide laufen über die echten Pfade `render_sms_preview` (explizit mit Tag) und `_send_trip_report_outcome`, nur der Netz-Abruf ist ersetzt; beide haben abgesicherte Vorbedingungen (ohne Tag zeigt die Vorschau die Ersatz-Etappe; im Default-Fenster erscheint `?`), sodass sie nicht nur grün sind, weil der Fehler existiert. Eigene Wiederholung per String-Ersetzung mit Scratchpad-Sicherung: M5b (`allow_test_fallback=True`, src/services/preview_service.py:279) jetzt rot (test_ac5_ausdruecklicher_tag_ohne_etappe...), M9 (`start_hour/end_hour=None`, src/services/trip_briefing_aufbau.py:136) jetzt rot (test_ac3_luecke_ausserhalb...). Gegenproben M5 und M7c weiter rot (M7c jetzt 7 Tests). Alle vier Quelldateien (src/services/notification_service.py:772, src/services/preview_service.py:279, src/services/trip_briefing_aufbau.py:112/124/322/392/417, src/services/trip_report_scheduler.py:1827/1842) nach den Läufen per diff identisch zur Sicherung; `git diff --stat -- src/` leer.
**Implementierer:** F-ADV-1 und F-ADV-2 per je einem Test geschlossen, src/ unverändert.

F-ADV-1: behoben. F-ADV-2: behoben. F-ADV-3 (LOW, #3091 greift nur im Ad-hoc-Versand): bleibt als dokumentierter Hinweis, keine AC betroffen.

Mutationen gesamt: 15 von 15 nicht-äquivalenten gefangen (M2 äquivalent).

## Verdict
**VERIFIED**

## Geprüfte Dateien

- sha256:2a61cfa725cfe838fb93afec793497e4f8ff909b02bae8f6340fa34f1119d03d  src/services/notification_service.py
- sha256:6bb2a434fd70671b9564f5fa427c445b12e962f7812b684ac734c1bd670ecba5  src/services/preview_service.py
- sha256:562fc31dca2e2bfb7e1db721a007b0124b813c37fc3aada948e0863524403b6d  src/services/trip_briefing_aufbau.py
- sha256:12dce9c3e159a576eb35b35bacf2dd38ce2db7d2aa54c5315404174b1fbee3d4  src/services/trip_report_scheduler.py

## Prüfbasis

- base: 3f84b2f3a6fe9d52bd65f9e9de9f57d585577bc9
- blob:f7ff1e22472512e3d8f5d590730cf0df7036e7a7  src/services/notification_service.py
- blob:fcd7a078915d6d6c1deadbb514839670d623ff7b  src/services/preview_service.py
- blob:186b722381eddeade06a98d79922c38df34d96c3  src/services/trip_briefing_aufbau.py
- blob:6f93c163a53b7866544bd554e4fcfb0ea6ddcea1  src/services/trip_report_scheduler.py
- fp:557f8290d8582c572b23762d5fe7cc806b0da845a42ce63b2178d6cdf0a1e34c  src/services/notification_service.py
- fp:870358f55c1c3e675318d4826db5758fcc63431bad7c07c2e11296c6781feb41  src/services/preview_service.py
- fp:494c1dbcb4d9bfef0b967ae49ef6564f6fddb5a8ce2009dc5fbeec46bd93cb97  src/services/trip_briefing_aufbau.py
- fp:b36bd32048378ce8cac1200c5ddaa5f5c9cbcf10eefdc5109b0a6fe57f0843eb  src/services/trip_report_scheduler.py

## Geprüfte Dateien

- sha256:2a61cfa725cfe838fb93afec793497e4f8ff909b02bae8f6340fa34f1119d03d  src/services/notification_service.py
- sha256:6bb2a434fd70671b9564f5fa427c445b12e962f7812b684ac734c1bd670ecba5  src/services/preview_service.py
- sha256:562fc31dca2e2bfb7e1db721a007b0124b813c37fc3aada948e0863524403b6d  src/services/trip_briefing_aufbau.py
- sha256:12dce9c3e159a576eb35b35bacf2dd38ce2db7d2aa54c5315404174b1fbee3d4  src/services/trip_report_scheduler.py

## Prüfbasis

- base: 3f84b2f3a6fe9d52bd65f9e9de9f57d585577bc9
- blob:f7ff1e22472512e3d8f5d590730cf0df7036e7a7  src/services/notification_service.py
- blob:fcd7a078915d6d6c1deadbb514839670d623ff7b  src/services/preview_service.py
- blob:186b722381eddeade06a98d79922c38df34d96c3  src/services/trip_briefing_aufbau.py
- blob:6f93c163a53b7866544bd554e4fcfb0ea6ddcea1  src/services/trip_report_scheduler.py
- fp:557f8290d8582c572b23762d5fe7cc806b0da845a42ce63b2178d6cdf0a1e34c  src/services/notification_service.py
- fp:870358f55c1c3e675318d4826db5758fcc63431bad7c07c2e11296c6781feb41  src/services/preview_service.py
- fp:494c1dbcb4d9bfef0b967ae49ef6564f6fddb5a8ce2009dc5fbeec46bd93cb97  src/services/trip_briefing_aufbau.py
- fp:b36bd32048378ce8cac1200c5ddaa5f5c9cbcf10eefdc5109b0a6fe57f0843eb  src/services/trip_report_scheduler.py

## Geprüfte Dateien

- sha256:2a61cfa725cfe838fb93afec793497e4f8ff909b02bae8f6340fa34f1119d03d  src/services/notification_service.py
- sha256:6bb2a434fd70671b9564f5fa427c445b12e962f7812b684ac734c1bd670ecba5  src/services/preview_service.py
- sha256:562fc31dca2e2bfb7e1db721a007b0124b813c37fc3aada948e0863524403b6d  src/services/trip_briefing_aufbau.py
- sha256:12dce9c3e159a576eb35b35bacf2dd38ce2db7d2aa54c5315404174b1fbee3d4  src/services/trip_report_scheduler.py

## Prüfbasis

- base: 3f84b2f3a6fe9d52bd65f9e9de9f57d585577bc9
- blob:f7ff1e22472512e3d8f5d590730cf0df7036e7a7  src/services/notification_service.py
- blob:fcd7a078915d6d6c1deadbb514839670d623ff7b  src/services/preview_service.py
- blob:186b722381eddeade06a98d79922c38df34d96c3  src/services/trip_briefing_aufbau.py
- blob:6f93c163a53b7866544bd554e4fcfb0ea6ddcea1  src/services/trip_report_scheduler.py
- fp:557f8290d8582c572b23762d5fe7cc806b0da845a42ce63b2178d6cdf0a1e34c  src/services/notification_service.py
- fp:870358f55c1c3e675318d4826db5758fcc63431bad7c07c2e11296c6781feb41  src/services/preview_service.py
- fp:494c1dbcb4d9bfef0b967ae49ef6564f6fddb5a8ce2009dc5fbeec46bd93cb97  src/services/trip_briefing_aufbau.py
- fp:b36bd32048378ce8cac1200c5ddaa5f5c9cbcf10eefdc5109b0a6fe57f0843eb  src/services/trip_report_scheduler.py
