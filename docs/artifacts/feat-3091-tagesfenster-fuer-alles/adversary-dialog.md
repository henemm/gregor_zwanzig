# Adversary Dialog — feat-3091-tagesfenster-fuer-alles
Spec: docs/specs/modules/feat_3091_tagesfenster_fuer_alles.md
Datum: 2026-11-30 21:30

Hinweis: Workflow-State nachgeholt (Umsetzung und alle drei Adversary-Runden liefen vorher durch Agenten, ohne State). Dieses Protokoll gibt die tatsaechlich gefuehrten Runden in Kurzform wieder; es wurden keine Befunde oder Zahlen ergaenzt. Die Schweregrade der Befunde F001-F005 und F006/F007 sind nachtraeglich eingeordnet (die Runden-Berichte nennen sie nicht), nur F008 war im Bericht als LOW gefuehrt. Die Befund-IDs F006-F008 entsprechen F-R2-1 bis F-R2-3 der Runde 2. Nach der Pruefung wurde origin/main eingemischt (Quellueberschneidung in `metric_catalog.py`, `email/helpers.py`, `narrow.py` ohne Konflikt); danach liefen die 17 geaenderten Testdateien (2680 Tests), die Golden-Tests (168) und der Freigabe-Waechter gruen.

## Checkliste
- [x] **AC-1:** Given ein Trip mit Tagesfenster 10–19 und einer Etappe 08–12, deren kälteste Stunde um 08 Uhr liegt / When die Trip-SMS gebaut wird / Then beziehen `L`/`D`/`FL`/`FD` ihre Werte nur aus den Stunden 10–19 (nicht aus der Gehzeit 08–12), und die Premium-SMS trägt dieselben Werte.
- [x] **AC-2:** Given dieselbe Etappe / When die Mail gerendert wird / Then zeigen die Pillen für Temperatur, Wolken und Feuchte nur Werte und Uhrzeiten innerhalb 10–19 (keine Uhrzeit „08:00“), und die Kurzzusammenfassung nennt dieselbe Temperaturspanne.
- [x] **AC-3:** Given dieselbe Etappe / When die Telegram-Kurzübersicht gebaut wird / Then nennt sie für Temperatur und gefühlte Temperatur dieselbe Spanne wie SMS und Mail (Kanal-Parität, ADR-0095).
- [x] **AC-4:** Given dasselbe Fenster / When die Mail-Etappentabelle und die Telegram-Segment-Bubble gebaut werden / Then enthalten beide nur Stundenzeilen innerhalb 10–19 (hier 10, 11, 12), keine Zeilen 08/09.
- [x] **AC-5:** Given ein Abend-Briefing mit Nachtdaten / When es gebaut wird / Then bleibt `N`/`FN` der Nachtwert am Ziel und der Block „Nacht am Ziel“ unverändert (Nachtfenster, nicht Tagesfenster).
- [x] **AC-6:** Given der Trip-Ausblick mit Tagesfenster 10–19 / When die Ausblick-Zeile gebaut wird / Then folgen die Temperaturzellen dem Tagesfenster statt der Gehzeit.
- [x] **AC-7:** Given ein Trip ohne eigenes Fenster / When ein Briefing gebaut wird / Then gilt das Standardfenster 4–19 für alle genannten Werte und Tabellen gleichermaßen.
- [x] **AC-8:** Given Tagesfenster 14–19 und Etappe 08–12 (Fenster beginnt nach der Ankunft) / When Mail und SMS gebaut werden / Then bleibt die Segmenttabelle leer (kein Mitternachtsüberlauf, nie Stunden nach der Ankunft aus der Segment-Zeitreihe) und die Werte stammen nur vom Ziel.
- [x] **AC-9:** Given Tagesfenster 4–10 und Etappe 08–12 / When gebaut wird / Then zeigt die Tabelle 04–10 und Werte zählen nur bis 10.
- [x] **AC-10:** Given Fenster 4–7 vor der Etappe 08–12 / Then Zeilen 04–07, nie Stunden ab der Ankunft. Ein Überlauf über Mitternacht gilt nur bei einer echten Mitternachtsetappe (Segmentstart > Segmentende).
- [x] **AC-11:** Given Fenster 10–19 und 90 % Wolken um 08 Uhr / When die Kurzzusammenfassung gebaut wird / Then folgt der Wolkenmittelwert dem Fenster (50 %), nicht der Gehzeit (58 %).
- [x] **AC-6b:** Given Fenster 4–10 / When die Ausblick-Zeile gebaut wird / Then zählen nur Werte bis 10 (Fenstergrenzen werden bis `_resolve_hiking_extrema` durchgereicht, ohne Standardwerte).
- [x] **AC-12:** Given eine Mitternachtsetappe (22–02), ein Folgeteil (idx > 0) und ein Fenster über Mitternacht (20–10) / When `segment_window_points` die Stunden bestimmt / Then beginnt der erste Teil am Fensterstart (nicht am Segmentstart), ein Folgeteil an seinem eigenen Start, und ein Fenster 20–10 liefert bei einer Tagesetappe nur die Stunden bis zur Ankunft.

## Dialog

### Runde 1
**Adversary:**
Verdict BROKEN mit fuenf Befunden. F001: bei einem Fenster nach dem Etappenende (z. B. 14–19 bei Etappe 08–12) lieferte die Segmentregel Phantomstunden nach der Ankunft. F002: das Fensterende war ungetestet (Fenster endet vor dem Etappenende). F003: die Fenstergrenzen erreichten die Outlook-Ausblick-Zeile nicht, dort galten Standardwerte. F004: der Wolkenmittelwert im Kurzsatz folgte der Gehzeit statt dem Fenster. F005: Doku-Drift, Referenzdokumente beschrieben noch die Gehzeit-Aufteilung.
**Implementierer:**
Fix ecc7e4c09: Mitternachtsueberlauf nur bei echter Mitternachtsetappe (`seg_wraps`), Fenstergrenzen werden bis `_resolve_hiking_extrema` durchgereicht, Wolkenmittel ueber die Fensterstunden, Tests fuer Fensterende, Ausblick und Wolkenmittel ergaenzt, Doku nachgezogen.

### Runde 2
**Adversary:**
Verdict BROKEN. F006: vier Schnappschuss-Tests in `test_3237_golden_vier_kanaele` waren rot, weil die neuen Fensterwerte nicht in den Goldens standen. F007: die fachliche Freigabe der neu aufgenommenen Goldens war im Manifest nicht vermerkt. F008 (LOW): eine Verfaelschung der Startstunde `start_h` in der Segmentregel blieb von keinem Test gefangen.
**Implementierer:**
Fix dd51b4eab: Goldens und Schnappschuesse neu aufgenommen, Freigabe fachlich mit Beleg #3091 im Manifest vermerkt, Segmentregel-Tests fuer Mitternachtsetappe und Folgeteil ergaenzt.

### Runde 3
**Adversary:**
Verdict VERIFIED. Alle 153 geaenderten Testdateien samt Konsumenten gruen, bis auf 93 Playwright-Umgebungsfehler (kein Browser installiert), die auf origin/main identisch auftreten. Mutations-Gegenprobe: Verfaelschung von `start_h`, des Fenster-Clips und der Outlook-Durchreichung macht jeweils Tests rot.
**Implementierer:**
Keine weitere Aenderung noetig.

## Findings

Finding:
  ID: F001
  Severity: MEDIUM
  Category: edge_case
  Code reference: src/output/renderers/day_window.py:126
  Description: Bei einem Fenster, das nach dem Etappenende beginnt, ergab die Segmentregel Stunden nach der Ankunft (Phantomstunden).
  Spec requirement: AC-8 und AC-10 — nie Stunden nach der Ankunft aus der Segment-Zeitreihe; Ueberlauf nur bei echter Mitternachtsetappe.
  Conflict: Segmenttabelle und Werte zeigten Stunden, die nicht mehr zur Etappe gehoeren.
  Remediation: `seg_wraps` nur bei Segmentstart > Segmentende (umgesetzt, Fix ecc7e4c09).
  Status: FIXED

Finding:
  ID: F002
  Severity: LOW
  Category: edge_case
  Code reference: src/output/renderers/day_window.py:140
  Description: Das Fensterende (Fenster endet vor dem Etappenende) war durch keinen Test belegt.
  Spec requirement: AC-9.
  Conflict: eine Verfaelschung der oberen Fenstergrenze blieb unbemerkt.
  Remediation: Test `test_ac9_fenster_endet_vor_etappenende_kappt_zeilen_und_werte` (umgesetzt).
  Status: FIXED

Finding:
  ID: F003
  Severity: MEDIUM
  Category: spec_violation
  Code reference: src/output/renderers/email/outlook.py:503
  Description: Die Fenstergrenzen wurden nicht bis `_resolve_hiking_extrema` durchgereicht, die Ausblick-Zeile rechnete mit Standardwerten.
  Spec requirement: AC-6b — Fenstergrenzen werden ohne Standardwerte bis `_resolve_hiking_extrema` durchgereicht.
  Conflict: Bei Fenster 4–10 zaehlten im Ausblick Werte ueber 10 Uhr hinaus.
  Remediation: Durchreichung von Start- und Endstunde (umgesetzt, Fix ecc7e4c09).
  Status: FIXED

Finding:
  ID: F004
  Severity: MEDIUM
  Category: spec_violation
  Code reference: src/output/renderers/compact_summary.py:391
  Description: Der Wolkenmittelwert im Kurzsatz folgte der Gehzeit statt dem Tagesfenster.
  Spec requirement: AC-11 — Wolkenmittel 50 % im Fenster, nicht 58 % ueber die Gehzeit.
  Conflict: Kurzsatz und Pillen nannten unterschiedliche Wolkenwerte.
  Remediation: Mittel ueber die Fensterstunden und Test `test_ac11_kurzzusammenfassung_wolken_folgen_dem_fenster` (umgesetzt).
  Status: FIXED

Finding:
  ID: F005
  Severity: LOW
  Category: anti_pattern
  Code reference: docs/reference/sms_format.md:1
  Description: Doku-Drift: Referenzdokumente beschrieben noch die Gehzeit-Aufteilung aus #1317/#1417.
  Spec requirement: Spec-Abschnitt Doku (ADR-0035-Nachtrag, sms_format, api_contract, telegram_format, renderer_email_spec).
  Conflict: Doku und Verhalten widersprachen sich.
  Remediation: Referenzdokus und ADR-Nachtrag nachgezogen (umgesetzt, Fix ecc7e4c09).
  Status: FIXED

Finding:
  ID: F006
  Severity: MEDIUM
  Category: regression
  Code reference: tests/tdd/test_3237_golden_vier_kanaele.py:1
  Description: Vier Schnappschuss-Tests in `test_3237_golden_vier_kanaele` waren rot (Runde-2-Befund F-R2-1).
  Spec requirement: Test-Politik — die Kern-Schicht muss immer gruen sein.
  Conflict: Die Goldens bildeten die Gehzeit-Werte ab, nicht das Tagesfenster.
  Remediation: Goldens und Schnappschuesse neu aufgenommen (umgesetzt, Fix dd51b4eab).
  Status: FIXED

Finding:
  ID: F007
  Severity: MEDIUM
  Category: anti_pattern
  Code reference: tests/test_golden_freigabe.py:1
  Description: Die Freigabe der neu aufgenommenen Goldens war im Manifest nicht vermerkt (Runde-2-Befund F-R2-2).
  Spec requirement: docs/reference/gates_und_ratschen.md — Goldens nur mit vermerkter Freigabe aendern.
  Conflict: Der Freigabe-Waechter haette die Aenderung abgelehnt.
  Remediation: Fachliche Freigabe mit Beleg #3091 in `tests/golden/FREIGABE.json` vermerkt; `freigabe.py --pruefen` gruen (umgesetzt, Fix dd51b4eab).
  Status: FIXED

Finding:
  ID: F008
  Severity: LOW
  Category: edge_case
  Code reference: src/output/renderers/day_window.py:118
  Description: Eine Verfaelschung der Startstunde `start_h` blieb ungefangen (Runde-2-Befund F-R2-3).
  Spec requirement: AC-12 — Folgeteil beginnt an seinem eigenen Start, erster Teil am Fensterstart.
  Conflict: Fuer Mitternachtsetappe und Folgeteil gab es keinen Test, der `start_h` bindet.
  Remediation: Tests `test_ac12_*` ergaenzt; Mutation `start_h` ist rot (umgesetzt, Fix dd51b4eab).
  Status: FIXED

## Confirmations

Confirmation:
  AC: AC-1
  Code reference: src/output/renderers/sms_trip.py:275
  Evidence: `test_ac1_sms_und_premium_sms_folgen_dem_tagesfenster` gruen (Test: tests/tdd/test_3091_tagesfenster_fuer_alles.py:56); gegen den Vor-Fix-Quellstand rot (test-red-output.txt: 14 failed, 1 passed).
  Status: CONFIRMED

Confirmation:
  AC: AC-2
  Code reference: src/output/renderers/email/helpers.py:2126
  Evidence: `test_ac2_mail_pillen_und_kurzzusammenfassung_im_fenster` gruen (tests/tdd/test_3091_tagesfenster_fuer_alles.py:69); ohne Fix rot.
  Status: CONFIRMED

Confirmation:
  AC: AC-3
  Code reference: src/output/renderers/narrow.py:228
  Evidence: `test_ac3_telegram_uebersicht_gleich_sms_und_mail` gruen (tests/tdd/test_3091_tagesfenster_fuer_alles.py:77); ohne Fix rot.
  Status: CONFIRMED

Confirmation:
  AC: AC-4
  Code reference: src/output/renderers/trip_report.py:578
  Evidence: `test_ac4_etappentabellen_nur_stunden_im_fenster` gruen (tests/tdd/test_3091_tagesfenster_fuer_alles.py:94); ohne Fix rot.
  Status: CONFIRMED

Confirmation:
  AC: AC-5
  Code reference: src/output/renderers/sms_trip.py:275
  Evidence: `test_ac5_nachtfenster_bleibt_nachtfenster` gruen (tests/tdd/test_3091_tagesfenster_fuer_alles.py:105); passt auch vor dem Fix, da Nachtwerte unveraendert bleiben sollen (der eine gruene Test im RED-Lauf).
  Status: CONFIRMED

Confirmation:
  AC: AC-6
  Code reference: src/output/renderers/email/outlook.py:633
  Evidence: `test_ac6_ausblick_folgt_dem_tagesfenster` gruen (tests/tdd/test_3091_tagesfenster_fuer_alles.py:112); ohne Fix rot.
  Status: CONFIRMED

Confirmation:
  AC: AC-7
  Code reference: src/output/renderers/day_window.py:145
  Evidence: `test_ac7_standardfenster_ohne_eigene_angabe` gruen (tests/tdd/test_3091_tagesfenster_fuer_alles.py:130); ohne Fix rot.
  Status: CONFIRMED

Confirmation:
  AC: AC-8
  Code reference: src/output/renderers/day_window.py:126
  Evidence: `test_ac8_fenster_nach_etappenende_zeigt_keine_phantomstunden` gruen (tests/tdd/test_3091_tagesfenster_fuer_alles.py:142); ohne Fix rot; Runde 1 F001 behoben.
  Status: CONFIRMED

Confirmation:
  AC: AC-9
  Code reference: src/output/renderers/day_window.py:140
  Evidence: `test_ac9_fenster_endet_vor_etappenende_kappt_zeilen_und_werte` gruen (tests/tdd/test_3091_tagesfenster_fuer_alles.py:154); Mutation des Fenster-Clips rot.
  Status: CONFIRMED

Confirmation:
  AC: AC-10
  Code reference: src/output/renderers/day_window.py:126
  Evidence: `test_ac10_fenster_vor_etappenstart_zeigt_nie_stunden_nach_ankunft` gruen (tests/tdd/test_3091_tagesfenster_fuer_alles.py:164); ohne Fix rot.
  Status: CONFIRMED

Confirmation:
  AC: AC-11
  Code reference: src/output/renderers/compact_summary.py:391
  Evidence: `test_ac11_kurzzusammenfassung_wolken_folgen_dem_fenster` gruen (tests/tdd/test_3091_tagesfenster_fuer_alles.py:172); ohne Fix rot.
  Status: CONFIRMED

Confirmation:
  AC: AC-6b
  Code reference: src/output/renderers/email/outlook.py:503
  Evidence: `test_ac6b_ausblick_fenster_ende_wirkt_in_der_zeile` gruen (tests/tdd/test_3091_tagesfenster_fuer_alles.py:193); Mutation der Outlook-Durchreichung rot.
  Status: CONFIRMED

Confirmation:
  AC: AC-12
  Code reference: src/output/renderers/day_window.py:118
  Evidence: `test_ac12_mitternachtsetappe_erster_teil_beginnt_am_fensterstart`, `test_ac12_folgeteil_beginnt_am_eigenen_start_nicht_am_fensterstart` und `test_ac12_fenster_ueber_mitternacht_20_bis_10_bei_tagesetappe` gruen (tests/tdd/test_3091_tagesfenster_fuer_alles.py:235, :245, :255); Mutation `start_h` rot.
  Status: CONFIRMED

## Herkunft der Vorbedingungen

kein Sprachprofil konfiguriert; die Aenderung ist Fensterlogik ueber Stundenpunkte und Doku, es gibt keine sprachabhaengigen Vorbedingungen. Die Testdaten (Trip mit Etappe 08–12, Fenster 10–19) stammen aus dem Test selbst.

## Verdict
**VERIFIED**

Runde 3 VERIFIED nach Fix-Loops in Runde 1 (ecc7e4c09) und Runde 2 (dd51b4eab). Offener Rest: 93 Playwright-Umgebungsfehler (fehlender Browser), identisch auf origin/main.

## Geprüfte Dateien

- sha256:39ff9b281638b0e92b28eb18c59fa98e9c62a0c80d43e8171cec7352b2a4eddf  docs/reference/sms_format.md
- sha256:b4cde01a7f8a045866843e38913705cc1de5324b4cfd3c41e74e1f39da1e07a7  src/output/renderers/compact_summary.py
- sha256:fc736d76adc3554a52165e296d7319a8967cd254f957baaa4ced226f08eb28f6  src/output/renderers/day_window.py
- sha256:9b672e7b1461db99f2ae245a7592ef0f8aad3447173a825ce6c36cacf8e6da29  src/output/renderers/email/helpers.py
- sha256:34a7e6149ccbaae618cc64a6b22f19325aa461fdb57ea6fa043b602720ffa18b  src/output/renderers/email/outlook.py
- sha256:1e3ab1819141ad3871ff51e7271c799fcf6aa4e51994d6124d671862bc07d1a5  src/output/renderers/narrow.py
- sha256:4c4e8bccf2786f1e50fd02f0ae236e8115f46182ee985a75ef193abf7dd0f739  src/output/renderers/sms_trip.py
- sha256:c776185c28ea2d11dafb19bcfe38f8cb069c5f2cdc71f1087bfb9ad98a2a3526  src/output/renderers/trip_report.py
- sha256:833735676a26b187e2b3e09aef38b47a0a1f2fe0b48f5d91e6aa3aa0b8a172e9  tests/tdd/test_3237_golden_vier_kanaele.py
- sha256:600cfeb1789e936d6f752f4cdae4346ae93a7d2ff2fba330f32e618e8cf5364e  tests/test_golden_freigabe.py

## Prüfbasis

- base: f6b5152b0192c75794f2b5abed754f2d0e9fab59
- blob:c4f3a0d1be1ebca29307b1b54b26fc0f50272709  docs/reference/sms_format.md
- blob:5a5306abde8621da1e2bd979667e98687c15f336  src/output/renderers/compact_summary.py
- blob:83dcfd596749a15b3ec2f6bc9da4a9ca10d46ebe  src/output/renderers/day_window.py
- blob:b1b28189f92a25a18e51287c272e0dd848307d4c  src/output/renderers/email/helpers.py
- blob:6e4e9561dd0c790ba0770cc0efcb794e2bb5763a  src/output/renderers/email/outlook.py
- blob:744010fbcfdbff5327504b667284ebdb8254ee66  src/output/renderers/narrow.py
- blob:4bdcf8ac990c03d240eba3f1b301827f0303017c  src/output/renderers/sms_trip.py
- blob:3cd36faca7b1f8d3d1f6f0514696e6cc47d93b24  src/output/renderers/trip_report.py
- blob:81fdd994013a899aa191427892cbc21a52a1bb3e  tests/tdd/test_3237_golden_vier_kanaele.py
- blob:ad45f48cf2bca8abc618eeda55c473c7f1898eea  tests/test_golden_freigabe.py
