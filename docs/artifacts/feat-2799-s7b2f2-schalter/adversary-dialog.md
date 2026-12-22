# Adversary Dialog — feat-2799-s7b2f2-schalter
Spec: docs/specs/modules/feat_2799_s7b2f2a_absolut_mail.md
Datum: 2026-12-22 05:42

## Checkliste
- [x] **Input:** Trip-Briefing mit `ampel` (mit oder ohne Marker `bezug_m`) und Ausblick-Zeilen; Schalter zur Laufzeit simuliert.
- [x] **Output:** Pille und Ausblick-Zelle zeigen absolute Werte; Ton und Zellenfarbe stammen aus der relativen Stufe; ohne Bezug neutral. Ohne simulierten Schalter: alle Ausgaben byte-gleich zu heute.
- [x] **Side effects:** keine, keine Datenmigration, keine neuen Alarme, keine neue Abhängigkeit.
- [x] **AC-1:** Given eine Etappe mit höchster Stelle 2400 m, Nullgradgrenze 2310 bis 2550 m über den Tag und Schalter AN (simuliert) / When die Trip-Mail DE erzeugt wird / Then lautet die Pille „0°-Linie 2.310–2.550 m · Max 15:00“ (Stunde des Höchstwerts) und ihr Ampelton entspricht dem schärfsten Wert relativ zur höchsten Stelle, ohne Abstandstext
- [x] **AC-2:** Given dieselben Werte und Schalter AN / When die Trip-Mail EN erzeugt wird / Then lautet die Pille „Freezing level … m · Max HH:00“ mit derselben absoluten Spanne und demselben Ampelton wie in DE, und der Text enthält weder „above“ noch „below“
- [x] **AC-3:** Given Schalter AN, aber ohne Bezugshöhe (Marker `bezug_m` fehlt) / When die Trip-Mail DE und EN erzeugt wird / Then steht dieselbe absolute Spanne, die Pille ist neutral (kein Stufenton), und der Text enthält weder „keine Höhe bekannt“ noch „no elevation known“ noch einen Stern
- [x] **AC-4:** Given Schneefallgrenze 1.800 bis 2.100 m, höchste Stelle 2400 m und Schalter AN / When die Trip-Mail DE und EN erzeugt wird / Then erscheint die Pille „Schneefallgrenze 1.800–2.100 m · Max HH:00“ bzw. „Snow line …“ mit dem Ton des schärfsten Werts, ohne Bezug neutral; Werte kleiner oder gleich 0 ergeben keine Pille
- [x] **AC-5:** Given Schalter AN, Etappe mit höchster Stelle 2400 m und Nullgradgrenze 2300 m in der Ausblick-Zeile / When die Ausblick-Tabelle (HTML, Klartext) erzeugt wird / Then zeigt die Zelle „2300“ in der absoluten Form von `outlook_zellen` (nie „+… m über …“ oder „−… m unter …“), und die Zellenfarbe entspricht unverändert der relativen Stufe (orange bei −100 m relativ)
- [x] **AC-6:** Given Schalter AUS (Normalfall bis S7b2f2d) / When Trip-Mail (HTML, Klartext, Kompakt) und Ausblick erzeugt werden / Then sind alle Ausgaben byte-gleich zum Stand vor dem Teil, und kein Golden wird neu geschrieben
- [x] **AC-7:** Given die entfernten Katalogschlüssel `mail.pille.freezing_level_bezug`, `_hinweis`, `mail.pille.snowfall_limit_bezug`, `_hinweis` / When der Katalog DE und EN geladen und der Quellcode durchsucht wird / Then sind sie in beiden Sprachen weg, nichts im Code verweist mehr auf sie, und die Schlüsselmenge von DE und EN ist gleich (Parität, neuer Schlüssel `mail.pille.schneefallgrenze` in beiden)

## Dialog

### Runde 1
**Adversary:** Tests (benannte Dateien s7b2a, s7b2b, s7b2e, katalog_schwellen, chip_ampel_farben, i18n_api_katalog_paritaet): 161 passed, 3 skipped (Skips bewusst auf S7b2f2d/#3926 verwiesen). Goldens (characterization, golden_gate, pill_default_range, s7b1b_bezug) gruen, tests/golden unveraendert. Entfernte Katalogschluessel: nur noch in telegram.json (`telegram.fuss.*`, ausserhalb Scope, S7b2f2b), mail.json DE/EN paritaetisch. Code reference: src/output/renderers/email/helpers.py:1789 (_spanne_text), helpers.py:1799 (_pille_bezug), helpers.py:1901 (Aufruf, faerbt_an-Guard); src/output/renderers/email/outlook.py:883 (Override entfernt, Zelle absolut aus outlook_zellen).
**Implementierer:** -

### Runde 2 (Mutationen, String-Ersetzung, Sicherung im Scratchpad, danach diff-identisch)
1 Ton fest neutral: rot (ac1). 2 bezug_m-Pruefung entfernen: GRUEN (aequivalent: ampel_stufe ampel.py:408 liefert ohne bezug_m ohnehin None; Guard ist redundante Absicherung, LOW). 3 <=0 nicht filtern (am Verwendungsort): rot (ac4_null). 4 Override in outlook.py wieder einbauen: rot (Ausblick absolut). 5 faerbt_an-Bedingung entfernen: rot (ac4_inaktiv). 6 EN-Schluessel entfernen: rot (ac4 en). 7 min statt Hoechstwert-Stunde: rot. 8 Spanne auf Einzelwert: rot. 9 min=max: rot. 10 Zelle ohne Rohwert: rot (Ausblick Farbe).
**Implementierer:** -

### Runde 2
**Adversary:**
**Implementierer:**

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict
VERIFIED. Offen LOW: Mutation 2 ueberlebt (aequivalent, redundanter Guard).

## Code references (8c)
Code reference: src/output/renderers/email/helpers.py:1789
Code reference: src/output/renderers/email/helpers.py:1799
Code reference: src/output/renderers/email/helpers.py:1901
Code reference: src/output/renderers/email/outlook.py:883

## Geprüfte Dateien

- sha256:906df7658371b01c042a6cf0c06f7711e8a948ff31b1066baf159943335093ef  src/output/renderers/email/helpers.py
- sha256:3fbce69772a689bfd8d0935b8e65bbd17ad7a60e2f42a1fe33e29b012e992523  src/output/renderers/email/outlook.py

## Prüfbasis

- base: 5305c985e4f83ec0d078d826f09953ade72f4ef1
- blob:01f0468657b613cff4ecb04dac69767211d8b813  src/output/renderers/email/helpers.py
- blob:1897900da5213c69cce4188a2fe59ed6a00dae26  src/output/renderers/email/outlook.py
- fp:7b8403474bff6b9a957c565f21cfffed2bc53a1635191ad9873863e2c99d9284  src/output/renderers/email/helpers.py
- fp:470a15158a0719ae7c376f4e2702341f26b244a349049241024de18f230c68fd  src/output/renderers/email/outlook.py

### Runde 3 (Nachprüfung Fix-Loop 1)

Basislauf (Ratsche, Supersedes-Drift, s7b2a/b/e, Renderer-Charakterisierung, metric_catalog): 128 PASSED, 3 SKIPPED (S7b2f2d, begründet), 0 FAILED. Ratsche und Drift-Test grün.

Mutationen (String-Ersetzung, Sicherung im Scratchpad, danach zurückkopiert, diff identisch):
- M1 pille_key von freezing_level und snowfall_limit vertauscht: ROT (test_2799_s7b2b_tripmail u. a.).
- M2 pille_key bei snowfall_limit geleert: ROT (ac4_ton_gleich_pille, schneefallgrenze_null u. a.).
- M3 get_metric(metric_id).pille_key durch festen Schlüssel ersetzt: ROT (nullgrad_null_und_negativ, schneefall_grenzwert u. a.).

Code reference: src/output/renderers/email/helpers.py:1808
Code reference: src/app/metric_catalog.py:89
Code reference: src/app/metric_catalog.py:582
Code reference: src/app/metric_catalog.py:761

Nach den Mutationen: diff gegen Sicherung identisch, keine Mutation zurückgelassen.
Verdikt Runde 3: VERIFIED

## Geprüfte Dateien

- sha256:12372c9a558ed84f34facc4909368fd23b0ef17ebd3053471fb0b7faf9f05602  src/app/metric_catalog.py
- sha256:e9cde1fee38f848a026f5d851c686ef12921928519a1014c40fae9cf3b16d4ad  src/output/renderers/email/helpers.py
- sha256:3fbce69772a689bfd8d0935b8e65bbd17ad7a60e2f42a1fe33e29b012e992523  src/output/renderers/email/outlook.py

## Prüfbasis

- base: 5305c985e4f83ec0d078d826f09953ade72f4ef1
- blob:46c4328f6cfd69a20b2b9dc784bf5fbf794698b2  src/app/metric_catalog.py
- blob:f937933d5f7f2c1b74abf577014db9ca09f02c7b  src/output/renderers/email/helpers.py
- blob:1897900da5213c69cce4188a2fe59ed6a00dae26  src/output/renderers/email/outlook.py
- fp:a0fbf3bd124a7c90614671a749775abf38af4f2ac70bf3bfe74582c0a9d8e5cb  src/app/metric_catalog.py
- fp:075947827e1a5ff5b4f0811d2bd8c13848e07ac8666698bc82b6a37508b8c0b7  src/output/renderers/email/helpers.py
- fp:470a15158a0719ae7c376f4e2702341f26b244a349049241024de18f230c68fd  src/output/renderers/email/outlook.py
Runde 3 ergänzt: Nebenbefund #3927 (Testfixture probe_date, nur Testcode) behoben, kein Bezug zur Spec.

## Geprüfte Dateien

- sha256:12372c9a558ed84f34facc4909368fd23b0ef17ebd3053471fb0b7faf9f05602  src/app/metric_catalog.py
- sha256:e9cde1fee38f848a026f5d851c686ef12921928519a1014c40fae9cf3b16d4ad  src/output/renderers/email/helpers.py
- sha256:3fbce69772a689bfd8d0935b8e65bbd17ad7a60e2f42a1fe33e29b012e992523  src/output/renderers/email/outlook.py

## Prüfbasis

- base: 5305c985e4f83ec0d078d826f09953ade72f4ef1
- blob:46c4328f6cfd69a20b2b9dc784bf5fbf794698b2  src/app/metric_catalog.py
- blob:f937933d5f7f2c1b74abf577014db9ca09f02c7b  src/output/renderers/email/helpers.py
- blob:1897900da5213c69cce4188a2fe59ed6a00dae26  src/output/renderers/email/outlook.py
- fp:a0fbf3bd124a7c90614671a749775abf38af4f2ac70bf3bfe74582c0a9d8e5cb  src/app/metric_catalog.py
- fp:075947827e1a5ff5b4f0811d2bd8c13848e07ac8666698bc82b6a37508b8c0b7  src/output/renderers/email/helpers.py
- fp:470a15158a0719ae7c376f4e2702341f26b244a349049241024de18f230c68fd  src/output/renderers/email/outlook.py

## Verdict (nach Runde 3)
VERDICT: VERIFIED

## Geprüfte Dateien

- sha256:12372c9a558ed84f34facc4909368fd23b0ef17ebd3053471fb0b7faf9f05602  src/app/metric_catalog.py
- sha256:e9cde1fee38f848a026f5d851c686ef12921928519a1014c40fae9cf3b16d4ad  src/output/renderers/email/helpers.py
- sha256:3fbce69772a689bfd8d0935b8e65bbd17ad7a60e2f42a1fe33e29b012e992523  src/output/renderers/email/outlook.py

## Prüfbasis

- base: 5305c985e4f83ec0d078d826f09953ade72f4ef1
- blob:46c4328f6cfd69a20b2b9dc784bf5fbf794698b2  src/app/metric_catalog.py
- blob:f937933d5f7f2c1b74abf577014db9ca09f02c7b  src/output/renderers/email/helpers.py
- blob:1897900da5213c69cce4188a2fe59ed6a00dae26  src/output/renderers/email/outlook.py
- fp:a0fbf3bd124a7c90614671a749775abf38af4f2ac70bf3bfe74582c0a9d8e5cb  src/app/metric_catalog.py
- fp:075947827e1a5ff5b4f0811d2bd8c13848e07ac8666698bc82b6a37508b8c0b7  src/output/renderers/email/helpers.py
- fp:470a15158a0719ae7c376f4e2702341f26b244a349049241024de18f230c68fd  src/output/renderers/email/outlook.py
