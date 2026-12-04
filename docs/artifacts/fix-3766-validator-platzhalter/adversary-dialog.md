# Adversary Dialog — fix-3766-validator-platzhalter
Spec: docs/specs/fast/fix-3766-validator-platzhalter.md
Datum: 2026-12-04

## Checkliste
- [x] AC-1 CONFIRMED — Code reference: .claude/hooks/_soll_aus_konfiguration.py:1216 (t(..., rel="{rel}", abs="{abs}")); Test test_bezug_aus_zelle_ohne_platzhalter_warnung DE/EN rot bei Mutation M1/M2/M4.
- [x] AC-2 CONFIRMED — Code reference: .claude/hooks/_soll_aus_konfiguration.py:1217-1222; Werte (250,2050), (-50,1750) (ASCII und U+2212), None; rot bei M2/M3/M5.
- [x] AC-3 CONFIRMED — Test heisst test_kanal_paritaet_html_stufe_gleich_klartext; kein Rest-Verweis auf *_klartext_sms ausser in der Spec selbst; 117 Tests der drei Dateien gruen.

## Dialog

### Runde 1
**Adversary:** Tests ausgefuehrt (3 Dateien, alle gruen). Mutationen M1 (Parameter weg), M2 (abs="X"), M3 (Regex nur +), M4 (rel weg), M5 (U+2212-Normalisierung weg): jede faengt mindestens ein Test. Datei danach byte-identisch zur Sicherung, git diff nur 3 erwartete Dateien.
**Implementierer:** n/a

### Runde 2
**Adversary:** Suche nach weiteren Warnquellen: Finding F001 (briefing_mail_validator.py:1254 holt geteilt.bezug.ueber_hoechste/unter_hoechste ohne Parameter; reproduziert: WARNING i18n placeholder {rel}/{abs}). Ausserhalb des Spec-Umfangs (Spec nennt nur bezug_aus_zelle). email_spec_validator nutzt nur keine_hoehe (ohne Platzhalter), unkritisch.
**Implementierer:** n/a

## Findings
Finding F001: Severity LOW, Category: edge_case, Code reference: .claude/hooks/briefing_mail_validator.py:1254. Beschreibung: _bezug_aus_pille holt Vorlage ohne rel/abs, gleiche Warnzeilen. Spec: AC-1 betrifft nur bezug_aus_zelle, daher kein Verstoss, aber gleiche Fehlerklasse. Remediation: t(..., rel="{rel}", abs="{abs}") analog.

## Code-Referenzen
Code reference: .claude/hooks/_soll_aus_konfiguration.py:1216
Code reference: .claude/hooks/_soll_aus_konfiguration.py:1217
Code reference: tests/tdd/test_3766_validator_platzhalter.py:1
Code reference: tests/tdd/test_2799_s7b2d2_orte_html.py:479

## Herkunft der Vorbedingungen
Keine Mocks; echter Aufruf des Hook-Moduls und des echten Katalogs.

## Verdict
VERDICT: VERIFIED (mit LOW-Finding F001 ausserhalb des Scopes)

## Geprüfte Dateien

- sha256:28373d5986af01d6d4db7ca0cc5bd707b61648dca0dd4cad850443fda2760dcf  .claude/hooks/_soll_aus_konfiguration.py
- sha256:0fb71d19d0f21f0da8f6b4cfd806c7143442bed49656b8d78dfe62843103e181  tests/tdd/test_2799_s7b2d2_orte_html.py
- sha256:88df0cbd64e36993c33e07c30502c302d4f3ec0d956098ef3a0df0f27aac4a86  tests/tdd/test_3766_validator_platzhalter.py

## Prüfbasis

- base: 0c94de18a0d4fdca2ca870eb3cda38409fb9ef50
- blob:98d95a439406a9aa0fb18ba018347cacd8798aa9  .claude/hooks/_soll_aus_konfiguration.py
- blob:4f2cab125f8460464b48b17c673fd31bfe3dab6b  tests/tdd/test_2799_s7b2d2_orte_html.py
- blob:67b4d2b43239c519d0238b63f0e13a421ef0a5ac  tests/tdd/test_3766_validator_platzhalter.py
- fp:7e88aac968e6aef59032d6c5c6df0045284b608a3e294ddab28656c7d871757d  .claude/hooks/_soll_aus_konfiguration.py
- fp:294e0ee00b837ccbc56129a76011471734e188abaeaf38c0da2c72c0a18ae313  tests/tdd/test_2799_s7b2d2_orte_html.py
- fp:72f431e558b2d4dc08638ac906b4bf3681022471b74406ef5c019364a2d452f2  tests/tdd/test_3766_validator_platzhalter.py
