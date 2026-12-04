# Adversary Dialog — feat-3260-s3c-faerbung-eine-quelle
Spec: docs/specs/modules/feat_3260_s3c_faerbung_eine_quelle.md
Datum: 2026-12-04 10:56

## Checkliste
- [x] **Input:** Trip oder Orts-Vergleich eines Nutzers mit Abo-Ampel (Vorlage oder eigene Schwellen), Wetterwerte unterhalb bzw. oberhalb der gelben Grenze.
- [x] **Output:** HTML-Zellen für gefühlte Temperatur, UV und Neuschnee tragen die Ampelfarbe der Stufe in Trip-Stundentabelle, Nachttabelle, Orte-Übersicht und Orte-Stundenverlauf; Orte-Telegram markiert gleich. Sonnenstunden stündlich bleiben ungefärbt.
- [x] **Side effects:** Bestandsnutzer sehen plötzlich gefärbte Zellen (gewollt, E1/T4). Golden-Dateien ändern sich. Kein Schema-, Daten- oder Speicherformat betroffen.
- [x] **AC-1:** Given ein Trip, dessen gefühlte Temperatur unterhalb der gelben Grenze der Vorlage liegt / When die HTML-Mail erzeugt wird / Then ist die Zelle der gefühlten Temperatur in der Stundentabelle in der Ampelfarbe gefärbt.
- [x] **AC-2:** Given ein Trip mit Nachtwerten für gefühlte Temperatur, UV und Neuschnee jenseits der gelben Grenze / When die HTML-Mail erzeugt wird / Then sind diese Zellen auch in der Nachttabelle in der Ampelfarbe gefärbt.
- [x] **AC-3:** Given ein Trip mit UV 5 und Neuschnee über der gelben Grenze / When die HTML-Mail erzeugt wird / Then sind UV- und Neuschnee-Zelle der Stundentabelle in der Ampelfarbe gefärbt, gleichermaßen wie die gefühlte Temperatur.
- [x] **AC-4:** Given ein Orts-Vergleich mit gefühlter Temperatur (Minimum und Maximum) und Neuschnee im Warnbereich / When die Orte-Übersicht gerendert wird / Then sind die drei Zeilen in der Ampelfarbe gefärbt, UV-Maximum weiterhin.
- [x] **AC-5:** Given ein Orts-Vergleich mit gefühlter Temperatur, UV und Neuschnee im Warnbereich / When der Orte-Stundenverlauf gerendert wird / Then sind alle drei Größen in der Ampelfarbe gefärbt, auch die gefühlte Temperatur, die bisher ungefärbt blieb.
- [x] **AC-6:** Given ein Orts-Vergleich im Warnbereich für gefühlte Temperatur / When die Orte-Telegram-Nachricht erzeugt wird / Then trägt die Zeile dieselbe Markierung wie die Orte-Übersicht.
- [x] **AC-7:** Given zwei Nutzer mit verschiedenen Ampel-Vorlagen bzw. Abo-Override und identischen Wetterwerten / When für jeden die Trip-Mail und der Orts-Vergleich erzeugt werden / Then zeigt jeder die Stufe seiner eigenen Ampel und keine Stufe des anderen.
- [x] **AC-8:** Given Sonnenstunden in der stündlichen Stundentabelle / When die HTML-Mail erzeugt wird / Then bleibt die Zelle ungefärbt (T7), und die Nur-Text-Mail bleibt inhaltlich unverändert.
- [x] **AC-9:** Given die Färbe-Entscheidung der Stellen Trip-Stundentabelle, Nachttabelle, Orte-Übersicht und Orte-Stundenverlauf / When geprüft wird, welche Größen färben / Then fällt sie überall über `faerbt_an` mit Stelle (neu `orte_stunden`), und die einzige Ausnahme ist sunshine in der Stundentabelle.
- [x] **AC-10:** Given die Ratsche „Ein Katalog, eine Verarbeitung“ samt Metrik-Listen-Scan / When sie nach der Änderung läuft / Then ist die Ausnahmeliste kleiner (Eintrag orte_uebersicht gestrichen) und es entsteht kein neuer Fund.
- [x] **AC-11:** Given die Briefing-Validatoren / When sie gegen eine echt zugestellte Staging-Mail laufen / Then erwarten sie die gefärbten Zellen (`_AMPEL_SPALTEN`, `_ORTE_AMPEL` nachgezogen) und bestehen mit Exit 0.

## Dialog

### Runde 1
**Adversary:**
Tests (22 Dateien, siehe adversary-test-output.txt): alle gruen. Code reference: src/app/ampel.py:367 (AMPEL_BESTANDSAUSNAHMEN: stundentabelle nur sunshine, orte_uebersicht leer, orte_stunden leer); src/output/renderers/email/compare_html.py:509 (_hour_zeilen fragt faerbt_an("orte_stunden", ...)); src/output/renderers/email/compare_html.py:745 (Orte-Uebersicht ueber faerbt_an("orte_uebersicht", ...)); src/output/renderers/email/html.py:431 (_stundentabelle_metrik ueber faerbt_an("stundentabelle", ...)); .claude/hooks/briefing_mail_validator.py:1175 (_AMPEL_SPALTEN um wind_chill, uv_index, fresh_snow); .claude/hooks/_soll_aus_konfiguration.py:1034 (_ORTE_AMPEL um wind_chill, fresh_snow).
Mutationen (a)-(f) alle rot gefangen; ueberlebt nur "precipitation": None in _HOUR_SEV_OVERRIDES (F001, LOW) und wieder eingefuegtes "wind_chill": None (aequivalent: None-Eintrag faellt jetzt zu faerbt_an durch).
**Implementierer:** offen

Confirmation:
  AC: AC-1, AC-3, AC-8, AC-9
  Code reference: src/app/ampel.py:367
  Evidence: stundentabelle-Ausnahme nur sunshine; Mutation je wind_chill/uv_index/fresh_snow rot, sunshine entfernt rot.
Confirmation:
  AC: AC-5, AC-9, AC-10
  Code reference: src/output/renderers/email/compare_html.py:509
  Evidence: _hour_zeilen entscheidet ueber faerbt_an("orte_stunden"); feste Verdrahtung und zweite Liste rot.
Confirmation:
  AC: AC-4, AC-6
  Code reference: src/output/renderers/email/compare_html.py:745
  Evidence: Orte-Uebersicht ueber faerbt_an("orte_uebersicht"); Mutation rot.
Confirmation:
  AC: AC-2
  Code reference: src/output/renderers/email/html.py:431
  Evidence: gleiche Funktion fuer Stunden- und Nachttabelle; Nachttest gruen.
Confirmation:
  AC: AC-11
  Code reference: .claude/hooks/briefing_mail_validator.py:1175
  Evidence: _AMPEL_SPALTEN gleich faerbt_an-Menge; Entfernen/Zusatz je rot.
Confirmation:
  AC: AC-11
  Code reference: .claude/hooks/_soll_aus_konfiguration.py:1034
  Evidence: _ORTE_AMPEL um wind_chill, fresh_snow; Entfernen je rot.
Finding:
  ID: F001
  Severity: LOW
  Category: edge_case
  Code reference: src/output/renderers/email/compare_html.py:437
  Description: Ersetzen von _sev_rain_safe durch None bleibt unbemerkt (generische Ampel springt ein); vorbestehende Luecke.

### Runde 2
**Adversary:**
Goldens: nach Entfernen der Hintergrundfarben identisch zu HEAD (2 Trip-HTML-Fixtures, 4 golden_3237-JSON). orte_mail.html aendert nur die Zellen Gefuehlte Temperatur/Neuschnee (transparent zu gelb). Nur-Text/SMS: AC-8-Test gruen. Nutzer-Isolation: AC-7 mit eigenen Profilen, nie default. Arbeitsbaum per cmp gegen Sicherungskopie identisch.
**Implementierer:** offen

## Herkunft der Vorbedingungen

Vorbedingungen stammen aus Test-Literalen und echten Ampel-Vorlagen, nicht aus Mocks.

## Verdict
**VERIFIED**

F001 (LOW) offen, nicht blockierend.

## Geprüfte Dateien

- sha256:da55d8630523f82d1cd25613bc82c2a1c977391f45991cfacbaeebe43e286825  .claude/hooks/_soll_aus_konfiguration.py
- sha256:dc33b1c5cd419d50e3b7e48970c10a50d549707c888797a5a524806c52d27a93  .claude/hooks/briefing_mail_validator.py
- sha256:f38e7c76f235fe05f3f350f6c9ca6ff14fffd11ffc34ea494870573c11c071c4  src/app/ampel.py
- sha256:e15319303fa0ae9a4bd01561b23f9d2b4084c181a8646830b62c947f1d141f7e  src/output/renderers/email/compare_html.py
- sha256:d70cad0eaeae83dfc74ad463a96c1cb378b22760b00d357d8a462320a009aedb  src/output/renderers/email/html.py

## Prüfbasis

- base: ff804b06c18116641007bbe624c99650181d75f6
- blob:83691cebd9a188e01282324c42e68f1799c57617  .claude/hooks/_soll_aus_konfiguration.py
- blob:d9a7f0ab61f87b7ec8ee21c17455bbd98f450399  .claude/hooks/briefing_mail_validator.py
- blob:80a872d08527863949de27e4f5de9f9cda57adbe  src/app/ampel.py
- blob:536d2f55910a02624e76e8ac71e4cad448e16efa  src/output/renderers/email/compare_html.py
- blob:fa1dbd55b22bdc5118f1542e685dca9b34d1fa84  src/output/renderers/email/html.py
- fp:200d0e916d385e9aac6b9f42063436692d16a571a33c447db84d96aa9b21b5a2  .claude/hooks/_soll_aus_konfiguration.py
- fp:e2cefc063318be0f36130025fa92bfe6054b6b8678a2c6cbf376293a6afd5f1e  .claude/hooks/briefing_mail_validator.py
- fp:e6005ede57ebbfd1524f8dfa61fa548540b8c74375f693f2823de4465aaffd7f  src/app/ampel.py
- fp:2861f1e716ba9db601e036bf80fff1d72a487b535263633790ce30504e67a255  src/output/renderers/email/compare_html.py
- fp:93c53599ec241010ee265cf3581a1191e2f4b4790e4b903cbe8dfe0bab511f86  src/output/renderers/email/html.py

## Geprüfte Dateien

- sha256:da55d8630523f82d1cd25613bc82c2a1c977391f45991cfacbaeebe43e286825  .claude/hooks/_soll_aus_konfiguration.py
- sha256:dc33b1c5cd419d50e3b7e48970c10a50d549707c888797a5a524806c52d27a93  .claude/hooks/briefing_mail_validator.py
- sha256:f38e7c76f235fe05f3f350f6c9ca6ff14fffd11ffc34ea494870573c11c071c4  src/app/ampel.py
- sha256:e15319303fa0ae9a4bd01561b23f9d2b4084c181a8646830b62c947f1d141f7e  src/output/renderers/email/compare_html.py
- sha256:d70cad0eaeae83dfc74ad463a96c1cb378b22760b00d357d8a462320a009aedb  src/output/renderers/email/html.py

## Prüfbasis

- base: ff804b06c18116641007bbe624c99650181d75f6
- blob:83691cebd9a188e01282324c42e68f1799c57617  .claude/hooks/_soll_aus_konfiguration.py
- blob:d9a7f0ab61f87b7ec8ee21c17455bbd98f450399  .claude/hooks/briefing_mail_validator.py
- blob:80a872d08527863949de27e4f5de9f9cda57adbe  src/app/ampel.py
- blob:536d2f55910a02624e76e8ac71e4cad448e16efa  src/output/renderers/email/compare_html.py
- blob:fa1dbd55b22bdc5118f1542e685dca9b34d1fa84  src/output/renderers/email/html.py
- fp:200d0e916d385e9aac6b9f42063436692d16a571a33c447db84d96aa9b21b5a2  .claude/hooks/_soll_aus_konfiguration.py
- fp:e2cefc063318be0f36130025fa92bfe6054b6b8678a2c6cbf376293a6afd5f1e  .claude/hooks/briefing_mail_validator.py
- fp:e6005ede57ebbfd1524f8dfa61fa548540b8c74375f693f2823de4465aaffd7f  src/app/ampel.py
- fp:2861f1e716ba9db601e036bf80fff1d72a487b535263633790ce30504e67a255  src/output/renderers/email/compare_html.py
- fp:93c53599ec241010ee265cf3581a1191e2f4b4790e4b903cbe8dfe0bab511f86  src/output/renderers/email/html.py
