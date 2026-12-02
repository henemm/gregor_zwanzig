# Adversary Dialog — feat-2799-s7b1c-orte
Spec: docs/specs/modules/feat_2799_s7b1c_orte.md
Datum: 2026-12-02 15:31

## Checkliste
- [x] **Input:** Preset-Ampel des Ortsvergleichs, je Ort `elevation_m`.
- [x] **Output:** heute byte-gleiche Ausgabe; je Ort wird die bezugsbereinigte Ampel verwendet.
- [x] **Side effects:** keine sichtbare Änderung, keine Datenmigration, keine neuen Alarme.
- [x] **AC-1:** Given ein Ortsvergleich mit zur Laufzeit in `AMPEL_LESER` aufgenommener Nullgradgrenze, einer Vorlage mit relativer Grenze und zwei Orten mit gleichen Wetterdaten, aber verschiedener Höhe (`elevation_m`) / When die Orte-Mail als HTML, Klartext und Kompakt erzeugt wird / Then stuft die Stundentabelle bzw. der Ausblick je Ort nach der eigenen Ortshöhe, sodass sich die Stufe der beiden Orte unterscheidet
- [x] **AC-2:** Given derselbe Ortsvergleich mit zwei Orten verschiedener Höhe und gleichen Wetterdaten / When Telegram und SMS (inklusive Premium-SMS) erzeugt werden / Then unterscheiden sich Einfach-Zelle und Ausblick im Telegram sowie die `@h`-Marke in der SMS je Ort nach der Ortshöhe
- [x] **AC-3:** Given derselbe Ortsvergleich mit aktivierter Nullgradgrenze / When die Übersichtstabelle (Spalten = Orte) und der Kopf mit dem Vorlagen-Label erzeugt werden / Then bleiben beide unverändert bei der Preset-Ampel, gleich der Ausgabe ohne Bezug je Ort
- [x] **AC-4:** Given ein Telegram-Ortsvergleich ohne Preset (Ampel `None`) / When er erzeugt wird / Then entsteht die Nachricht fehlerfrei und ohne Ampelstufen, und `ampel_mit_bezug` wird nicht aufgerufen
- [x] **AC-5:** Given die Golden-Suiten für Orte (HTML und Klartext DE und EN, Telegram, SMS) und das neue Orte-Kompakt-Golden DE und EN ohne Aktivierung der neuen Metriken / When sie nach dem Teil laufen / Then sind alle Ausgaben byte-gleich zum Stand vor dem Teil (Gesamt-Spec AC-22), ohne dass ein Golden neu geschrieben wird
- [x] **AC-6:** Given ein Ortsvergleich mit einem Fehler-Ort (`error`) neben einem gültigen Ort / When die Mail und die Kanaltexte erzeugt werden / Then zeigt der Fehler-Ort weiter `n/a` und der gültige Ort wird unverändert gestuft

## Dialog

### Runde 1
**Adversary:**
Lauf (benannte Dateien, docs/artifacts/feat-2799-s7b1c-orte/adversary-run1.txt): 222 passed, 0 failed (s7b1c, Vergleichs-Mail-Goldens, Orte-Kompakt-Golden, 3172, orte_kompakt_mail, 3047_runde7, profil_ampel_kette, s7b1a, s7b1b).
`git diff f8dbb184f --stat -- tests/golden/vergleichs_mail` zeigt nur die zwei neuen Kompakt-Goldens (+58); Commit 0596d0fed (eigener Vorab-Commit, vor RED 93b110953) legt sie an; `git status` unter tests/ leer: kein Golden neu geschrieben.

Confirmation:
  AC: Input/Output/Side effects
  Code reference: src/output/renderers/email/compare_html.py:2028
  Evidence: je Ort ampel_mit_bezug(ampel, bezug_fuer(loc.location)); keine Datenmigration, kein neuer Alarmpfad, Ausgabe byte-gleich (Goldens gruen).
  Status: CONFIRMED

Confirmation:
  AC: AC-1
  Code reference: src/output/renderers/email/compare_html.py:2030 und :2042; src/output/renderers/comparison.py:351,358,399,412; src/output/renderers/email/compact_compare.py:238-240
  Code reference: src/output/renderers/email/compact_compare.py:238
  Evidence: test_ac1_* (HTML Stundentabelle+Ausblick inkl. sichtbarer Stufendifferenz, Klartext Zellen/Ausblickzeilen/Ausblicktabelle, Kompakt) gruen; Mutationen M1, M2a-c, M3 rot.
  Status: CONFIRMED

Confirmation:
  AC: AC-2
  Code reference: src/output/renderers/comparison.py:837-841 (Telegram) und :1207-1209 (SMS/Premium-SMS)
  Evidence: test_ac2_telegram und test_ac2_sms (160 und 153 Zeichen) gruen; M4, M5 rot.
  Status: CONFIRMED

Confirmation:
  AC: AC-3
  Code reference: src/output/renderers/email/compare_html.py:2001
  Evidence: Uebersichtstabelle ruft weiter mit Preset-Ampel (ausserhalb _per_location); Kopf nutzt vorlage_label aus ampel["template"] (:1974); test_ac3 gruen, M7 rot.
  Status: CONFIRMED

Confirmation:
  AC: AC-4
  Code reference: src/output/renderers/comparison.py:839-840
  Evidence: None-Zweig reicht None durch, ampel_mit_bezug entfaellt; test_ac4 gruen; M6 rot (zusaetzlich 4 Telegram-/SMS-Goldens rot).
  Status: CONFIRMED

Confirmation:
  AC: AC-5
  Code reference: src/output/renderers/comparison.py:1207
  Evidence: 222 gruen, Goldens unveraendert, Kompakt-Golden aus frueherem eigenem Commit 0596d0fed.
  Status: CONFIRMED

Confirmation:
  AC: AC-6
  Code reference: src/output/renderers/comparison.py:340-341 (Klartext: error-Zweig continue vor ampel_ort) und src/output/renderers/email/compact_compare.py:236 (Guard error is None)
  Evidence: test_ac6 gruen (SMS "O3 n/a", Telegram Fehlertext, gueltige Orte je Ort). Abweichung des Developers bewertet: Spec-Punkt 4 sagt "bekommt die Ampel ebenfalls je Ort (unschaedlich)"; Fehler-Orte lesen nie eine Ampel, ein ampel_ort waere unbeobachtbar. Wirkungslos, kein Verstoss.
  Status: CONFIRMED

Mutationen (Sicherungskopie im Scratchpad, nach jeder per diff identisch zurueck; Protokoll adversary-mutationen.txt):
 M1 compare_html ampel_ort->ampel (beide) -> test_ac1_html, test_ac6 ROT (einzeln Stundentabelle: ac1_html + ac6; nur Ausblick: ac1_html).
 M2a Klartext Stundenzellen -> test_ac1_klartext ROT; M2b Ausblickzeilen -> ROT; M2c render_outlook_plain -> ROT.
 M3 compact_compare ampel_ort->ampel -> test_ac1_kompakt ROT.
 M4 Telegram ohne Bezug -> test_ac2_telegram, test_ac6 ROT.
 M5 SMS Ampel global -> test_ac2_sms[sms], [premium_sms], test_ac6 ROT.
 M6 Telegram ohne None-Pruefung -> test_ac4 + 4 Golden-Tests ROT.
 M7 Uebersichtstabelle bezugsbereinigt -> test_ac3 ROT.
 Zusatz M9 Kompakt Fehler-Ort-Guard entfernt -> beide Kompakt-Goldens ROT.
 Zusatz M4c/M4d Telegram Ausblick ignoriert Ampel -> test_ac2_telegram ROT.
 Zusatz M4b Telegram Einfach-Zelle ignoriert outlook[3] (ampel=None in _plain_metric_cell) -> KEIN Test rot (Finding F001).
**Implementierer:** keine Rueckmeldung noetig.

### Runde 2
**Adversary:**
Gezielte Zweifel. (a) Wirkung am Nutzerpfad: Tests laufen ueber die echten Renderer (render_mail, render_compare_telegram/sms/compact), Mitschrift um echte Bausteine, keine Mocks; HTML prueft zusaetzlich die sichtbare Stufe. (b) Der Telegram-Test beobachtet nur das Ampel-Tupel am Ortsblock-Eingang (args[5][3]), nicht ob die Einfach-Zelle es verbraucht: M4b blieb gruen. Heute ohne sichtbare Folge (Nullgradgrenze hat dort keine Zelle bis S7b2), aber bei Aktivierung zaehlt genau diese Stelle. Spec raeumt Beobachtung am Eingang ein (Testdoc), daher LOW. (c) AC-6 verlangt "n/a in jedem Kanal"; getestet sind SMS und Telegram, nicht HTML/Klartext/Kompakt-Fehler-Ort (M9 wird aber vom Kompakt-Golden gefangen). LOW. (d) SMS ohne Preset und Orte ohne Hoehe: SMS ohne Preset laeuft fehlerfrei; elevation_m ist laut Spec Pflichtfeld, Fall None liegt in ampel_mit_bezug (S7b1a-Tests). (e) Fehler-Ort-Abweichung: wirkungslos (siehe AC-6).

Finding:
  ID: F001
  Severity: LOW
  Category: edge_case
  Code reference: src/output/renderers/comparison.py:893
  Description: Die Einfach-Zelle des Telegram-Ortsblocks liest die Ampel ueber ampel=outlook[3]; der Test beobachtet nur das Tupel am Eingang von _telegram_location_block.
  Spec requirement: AC-2 — Einfach-Zelle und Ausblick im Telegram je Ort nach Ortshoehe
  Conflict: Mutation ampel=outlook[3] -> ampel=None in _plain_metric_cell-Aufruf bleibt in allen Tests gruen.
  Remediation: Mit S7b2 (sichtbare Stufe) Einfach-Zelle am Ergebnis pruefen; kein Blocker, heute byte-gleich.

Finding:
  ID: F002
  Severity: LOW
  Category: edge_case
  Code reference: src/output/renderers/comparison.py:340
  Description: Fehler-Ort in HTML, Klartext und Kompakt wird im s7b1c-Test nicht auf n/a bzw. Fehlertext geprueft (nur SMS, Telegram); Klartext/Kompakt vergeben fuer Fehler-Orte kein ampel_ort.
  Spec requirement: AC-6 — Fehler-Ort zeigt n/a in jedem Kanal
  Conflict: Teilweise nur durch Goldens abgedeckt (M9 gefangen), Klartext-Fehler-Ort ungeprueft; kein Verhaltensfehler.
  Remediation: Optional Assertion fuer Fehler-Ort in Klartext/HTML nachziehen.
**Implementierer:** keine Rueckmeldung noetig (beide LOW, nicht blockierend).

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict

VERDICT: VERIFIED

Tests: 222 passed, 0 failed. Mutationen: 7/7 Spec-Mutationen gefangen (M1-M7), alle zurueckgenommen (git diff --stat unveraendert 3 Dateien +26/-13, Blob-Hashes gleich). Goldens unveraendert. Zwei LOW-Beobachtungen (F001, F002), nicht blockierend.

## Geprüfte Dateien

- sha256:54f6a0325c7409dd51fcfb879139679af5ad18926b40b9cbefe7d246ac23a269  src/output/renderers/comparison.py
- sha256:3b3fb942f51cc41e0fd74bfed822415f7fda75cbdfea2ee2a144ac3ed54fbf47  src/output/renderers/email/compact_compare.py
- sha256:b6f2268f5d7159be6a64c59add365bc0640bba12d554dfa04b6bd50b1879e65c  src/output/renderers/email/compare_html.py

## Prüfbasis

- base: f8dbb184f

## Geprüfte Dateien

- sha256:54f6a0325c7409dd51fcfb879139679af5ad18926b40b9cbefe7d246ac23a269  src/output/renderers/comparison.py
- sha256:b6f2268f5d7159be6a64c59add365bc0640bba12d554dfa04b6bd50b1879e65c  src/output/renderers/email/compare_html.py

## Prüfbasis

- base: f8dbb184f0a8505d6f63c8afd13da7fd68043572
- blob:51d353200e43c605643af66d51bba206c90a96f8  src/output/renderers/comparison.py
- blob:6a38fbda897116c4f1fccb2b047bdfed3f6c0c47  src/output/renderers/email/compare_html.py
- fp:e544223ac91cb2027c2d8ef49393fb7e27420f841a76f8087e4269856bb5aec7  src/output/renderers/comparison.py
- fp:a17c20d5e689e7517f53165bb56ff541a7b237258a53695e3988b7fa7b2eb24a  src/output/renderers/email/compare_html.py

## Geprüfte Dateien

- sha256:54f6a0325c7409dd51fcfb879139679af5ad18926b40b9cbefe7d246ac23a269  src/output/renderers/comparison.py
- sha256:3b3fb942f51cc41e0fd74bfed822415f7fda75cbdfea2ee2a144ac3ed54fbf47  src/output/renderers/email/compact_compare.py
- sha256:b6f2268f5d7159be6a64c59add365bc0640bba12d554dfa04b6bd50b1879e65c  src/output/renderers/email/compare_html.py

## Prüfbasis

- base: f8dbb184f0a8505d6f63c8afd13da7fd68043572
- blob:51d353200e43c605643af66d51bba206c90a96f8  src/output/renderers/comparison.py
- blob:3a03fe5a8e7fc1527a2c5c0e2c0c1a72377c5cf7  src/output/renderers/email/compact_compare.py
- blob:6a38fbda897116c4f1fccb2b047bdfed3f6c0c47  src/output/renderers/email/compare_html.py
- fp:e544223ac91cb2027c2d8ef49393fb7e27420f841a76f8087e4269856bb5aec7  src/output/renderers/comparison.py
- fp:82b2309d6b80cf90d1fd0d24a488d1e98c5477a5f1d48d66ac895a5237d8a059  src/output/renderers/email/compact_compare.py
- fp:a17c20d5e689e7517f53165bb56ff541a7b237258a53695e3988b7fa7b2eb24a  src/output/renderers/email/compare_html.py
