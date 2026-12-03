# Adversary Dialog — feat-3184-sms-km-bereich
Spec: docs/specs/modules/feat_3184_sms_km_bereich.md
Datum: 2026-12-03 01:23

## Checkliste
- [x] **AC-1:** Given ein Etappenname „GR221 Mallorca km0-11“ / When die Trip-SMS über den echten Versandweg gebaut wird / Then beginnt sie mit `GR221 Mall km0-11 ` und der km-Bereich ist vollständig enthalten.
- [x] **AC-2:** Given ein Etappenname ohne km-Bereich („Ballone Langname“) bzw. „Etappe 3: Kamm“ / When die Trip-SMS gebaut wird / Then beginnt sie weiterhin mit `Ballone La ` (10 Zeichen) bzw. `E3 `.
- [x] **AC-3:** Given ein Etappenname, der „km“ nur als Wortteil enthält („Wanderung Okmulgee“, „Tagesetappe Parkmuseum Rundweg“) / When die Trip-SMS gebaut wird / Then gilt die normale 10-Zeichen-Kürzung („Wanderung “, „Tagesetapp “); als km-Bereich zählt nur das eigene Wort „km“ direkt vor einer Zahl (`km0-11`, `km 5-9`).

## Dialog

### Runde 1
**Adversary:** Vorrunde (adversary-dialog-mac.md): VERIFIED mit F-M1 (MEDIUM, unbegrenzte Regex, "Tour km0-"+300 Ziffern -> ValueError) und F-M2 (Test "Tour km Rundweg"). Beide in Runde 1 als zu beheben eingestuft.
**Implementierer:** Fix-Loop: KM_RANGE_RE = r"\bkm\s?\d[\d.,\-]{0,9}", _sms_stage_prefix nutzt im km-Zweig _sanitize_stage_name, Tests test_f_m1/test_f_m2 ergaenzt.

### Runde 2
**Adversary:** Testlauf 8 benannte Dateien: alle gruen (test-adversary-runde2-20261203.txt). Probe-Skript (Scratchpad): "Tour km0-"+300x"9" -> `Tour km0-99999999`, kein Fehler; 50 Leerzeichen zwischen km und Zahl -> kein km-Bereich, normale Kuerzung (kein Absturz); "km 12,5-20,3" -> vollstaendig; Gedankenstrich "km 0-11" (U+2013) -> nach fold_ascii "km 0-11"; Name nur "km0-11" -> "km0-11"; "Tour km 0-11:" -> Doppelpunkt entfernt; "Aaaaaaaaaaaaaaaaaaaa km0-11 km3-4" -> `Aaaaaaaaaa km0-11`; AC-2/AC-3 Namen unveraendert. F-M1 ist behoben.
Code reference: src/output/tokens/builder.py:45 (KM_RANGE_RE begrenzt), src/output/tokens/builder.py:48-56 (_sanitize_stage_name, Aufruf in build_token_line builder.py:686), src/output/renderers/sms_trip.py:50-58 (_sms_stage_prefix), src/services/placements_view_service.py:579 (zweiter Aufrufer, Test 3174 gruen).
Code reference: src/output/renderers/sms_trip.py:58
Mutations-Gegenprobe (String-Ersetzung, Sicherungskopie im Scratchpad, am Ende per diff identisch):
- M1 {0,9}->{0,} : rot (test_f_m1) OK
- M3 \b entfernt : rot (test_ac3_km_hinter_buchstabe) OK
- M5 \s? -> kein Leerzeichen : rot OK
- M7 Praefix [:10]->[:3] : rot OK
- M8 Normalname ungekuerzt : rot OK
- M10 km-Zweig in _sms_stage_prefix aus : rot OK
- M11 Etappe-N-Regel : rot OK; M12 fold_ascii weg : rot OK
- M2 Limit {0,9}->{0,5} : GRUEN (Finding F-A1)
- M6 Zeichenklasse ohne ,. : GRUEN (Finding F-A1)
- M4 \s? -> \s* : GRUEN (aequivalent fuer Spec-Faelle, kein Finding)
- M9 sms_trip: _sanitize_stage_name -> folded.rstrip(":") : GRUEN (Finding F-A2; auf dem Versandweg faengt build_token_line das ab)
**Implementierer:** offen (nur LOW-Findings).

## Findings
```
Finding:
  id: F-A1
  severity: LOW
  category: edge_case
  description: Laengenlimit {0,9} und Dezimalzeichen [.,] der Regex sind ungetestet; Verkuerzung des Limits auf {0,5} oder Entfernen von , . laesst alle Tests gruen. Ein "km 12,5-20,3" bzw. Obergrenze sind damit nicht abgesichert.
  evidence: src/output/tokens/builder.py:45
  remediation: Test mit Name "Tour km 12,5-20,3" (erwartet Kopf `Tour km 12,5-20,3 `) und Grenzfall 10 Zeichen ergaenzen.
Finding:
  id: F-A2
  severity: LOW
  category: anti_pattern
  description: Der _sanitize_stage_name-Aufruf im km-Zweig von _sms_stage_prefix ist auf dem Versandweg redundant (build_token_line sanitisiert erneut, builder.py:686); Entfernen bricht keinen Test. Er wirkt nur fuer placements_view_service (Aufrufer sanitisiert selbst ebenfalls). Kein Fehlverhalten.
  evidence: src/output/renderers/sms_trip.py:58
  remediation: Optional: Test direkt auf _sms_stage_prefix("Tour km0-"+"1"*300) oder Aufruf entfernen.
Finding:
  id: F-A3
  severity: LOW
  category: edge_case
  description: "KM"/"Km" gross geschrieben zaehlt nur zufaellig (Regex case-sensitiv): "Tour KM 5-9" -> `Tour KM 5-` (km-Bereich abgeschnitten). Spec nennt nur Wort "km"; Verhalten daher spezifikationskonform, aber nicht abgesichert.
  evidence: src/output/tokens/builder.py:45
  remediation: Entweder re.IGNORECASE oder bewusst als Nicht-Ziel in der Spec vermerken.
```

## Confirmations
```
Confirmation: AC: AC-1  Code reference: src/output/tokens/builder.py:48-56  Evidence: "GR221 Mallorca km0-11" -> Kopf `GR221 Mall km0-11 ` ueber echten format_sms-Weg (test_ac1 gruen, Mutation M7/M10 rot)  Status: CONFIRMED
Confirmation: AC: AC-2  Code reference: src/output/renderers/sms_trip.py:58  Evidence: `Ballone La `, `E3 ` (test_ac2 gruen, M8/M11 rot)  Status: CONFIRMED
Confirmation: AC: AC-3  Code reference: src/output/tokens/builder.py:45  Evidence: Okmulgee/Parkmuseum/Marathon10km5 kein km-Bereich, `km 5-9` ja (M3/M5 rot)  Status: CONFIRMED
```

### Nachtrag Orchestrator (nach Runde 2, PO-Entscheidung „Zeile zurücknehmen“)
F-A2 umgesetzt: die redundante Zeile in `_sms_stage_prefix` ist zurückgenommen, sms_trip.py steht wieder auf dem in der Mac-Runde geprüften Stand (`return folded.rstrip(":")`). Grund: sms_trip.py ist Mail-Inhalts-Datei (Renderer-Mail-Gate #811); ohne Zustell-Nachweis auf diesem Rechner soll sie unverändert bleiben. Dieser Stand ist exakt Mutation M9 aus Runde 2 (alle Tests grün). Beide Aufrufer sanitisieren danach selbst: sms_trip.py:745 übergibt an build_token_line (→ _sanitize_stage_name, builder.py:686), placements_view_service.py:579 ruft _sanitize_stage_name direkt. Erneuter Lauf: 197 passed (test-green-output-fix-loop-20261203.txt). Keine weitere Adversary-Runde (agent_spawn_gate #578 nach VERIFIED).
Code reference: src/output/renderers/sms_trip.py:58
Code reference: src/output/tokens/builder.py:45

## Herkunft der Vorbedingungen
- Testdaten: tests/tdd/_sms_token_format_fixtures.py (F.segment, F.night_weather), reale Renderer-Aufrufe, kein Mock.
- Beobachtete Regex/Praefix-Werte stammen aus dem Probe-Skript gegen die echten Funktionen (Runde 2), nicht aus Annahmen.
- Vorrunden-Befunde F-M1/F-M2 aus docs/artifacts/feat-3184-sms-km-bereich/adversary-dialog-mac.md.

## Verdict
Tests: alle 8 benannten Dateien gruen (docs/artifacts/feat-3184-sms-km-bereich/test-adversary-runde2-20261203.txt). Regressionen: keine (Premium/Telegram/placements_view ueber Tests 3174/811/3373/GSM7 gruen). F-M1 behoben; drei LOW-Findings.
VERDICT: VERIFIED

## Geprüfte Dateien

- sha256:6164facc9828a3b7d5e70e525ce3b4ef5840df1e870ee1ba9dd30769bdccb2cf  src/output/renderers/sms_trip.py
- sha256:740407c852813a8fe967a66484b186409d40c8218c8dc0da5d0c7734c8f8a128  src/output/tokens/builder.py

## Prüfbasis

- base: 10c10d7a98effdfc63caffda4aefe7406a33d323
- blob:3bc6bc3b6928a56769b913ccc09ec5072be5c2cb  src/output/renderers/sms_trip.py
- blob:9f52f031d584fa10f2aa8a6fce6a92cb871255cc  src/output/tokens/builder.py
- fp:c417fcb485b8a83d22f92d6810fa0fc43ec1eb347668e8617b26b27557e5a4da  src/output/renderers/sms_trip.py
- fp:3f09a3474059d0bfc8d6f4e194e53a7a4b1f45f64fda0314c6934bd343436e60  src/output/tokens/builder.py
