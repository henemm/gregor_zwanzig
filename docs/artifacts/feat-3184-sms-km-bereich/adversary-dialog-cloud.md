# Adversary Dialog — feat-3184-sms-km-bereich
Spec: docs/specs/modules/feat_3184_sms_km_bereich.md
Datum: 2026-11-30 09:50

Hinweis: Workflow-State nachgeholt (Umsetzung und beide Adversary-Runden liefen vorher durch Agenten, ohne State). Dieses Protokoll gibt die tatsaechlich gefuehrten Runden in Kurzform wieder; es wurden keine Befunde oder Zahlen ergaenzt.

## Checkliste
- [x] **AC-1:** Given ein Etappenname "GR221 Mallorca km0-11" / When die Trip-SMS ueber den echten Versandweg `SMSTripFormatter().format_sms` gebaut wird / Then beginnt sie mit `GR221 Mall km0-11 ` und der km-Bereich ist vollstaendig enthalten.
- [x] **AC-2:** Given ein Etappenname ohne km-Bereich ("Ballone Langname") bzw. "Etappe 3: Kamm" / When die Trip-SMS gebaut wird / Then beginnt sie weiterhin mit `Ballone La ` (10 Zeichen) bzw. `E3 `.
- [x] **AC-3:** Given ein Etappenname, der "km" nur als Wortteil enthaelt / When die Trip-SMS gebaut wird / Then gilt die normale 10-Zeichen-Kuerzung; als km-Bereich zaehlt nur das eigene Wort "km" direkt vor einer Zahl (`km0-11`, `km 5-9`).

## Dialog

### Runde 1
**Adversary:**
Verdict BROKEN. Finding F001 (edge_case): die km-Erkennung nahm "km" als beliebigen Teilstring; ein Name wie "Wanderung Okmulgee" bzw. "Parkmuseum" wurde als km-Bereich behandelt und der Kopf nicht normal auf 10 Zeichen gekuerzt (AC-3 verletzt).
**Implementierer:**
Fix: km-Bereich wird ueber eine geteilte Regex `KM_RANGE_RE` erkannt (eigenes Wort "km" direkt vor einer Zahl), in `_sms_stage_prefix` und `_sanitize_stage_name` gleich verwendet.

### Runde 2
**Adversary:**
Verdict VERIFIED mit einem LOW-Befund: die Wortgrenze `\b` in `KM_RANGE_RE` war durch keinen Test belegt (ein "km" hinter Buchstabe oder Ziffer, z. B. "Marathon10km5", haette durch eine Verfaelschung unbemerkt als km-Bereich gelten koennen). F001 ist behoben.
**Implementierer:**
Test `test_ac3_km_hinter_buchstabe_oder_ziffer_ist_kein_km_bereich` ergaenzt. Mutations-Gegenprobe: Entfernen von `\b` aus `KM_RANGE_RE` macht diesen Test rot (Verfaelschung gefangen).

## Findings

Finding:
  ID: F001
  Severity: MEDIUM
  Category: edge_case
  Code reference: src/output/tokens/builder.py:44
  Description: Die erste Fassung erkannte "km" als Teilstring (`name.find("km")`), nicht als eigenes Wort vor einer Zahl.
  Spec requirement: AC-3 — als km-Bereich zaehlt nur das eigene Wort "km" direkt vor einer Zahl.
  Conflict: "Wanderung Okmulgee" und "Tagesetappe Parkmuseum Rundweg" wurden wie ein km-Bereich behandelt statt normal gekuerzt.
  Remediation: gemeinsame Regex `KM_RANGE_RE` mit Wortgrenze (umgesetzt, Runde 1 Fix).
  Status: FIXED

Finding:
  ID: F002
  Severity: LOW
  Category: edge_case
  Code reference: src/output/tokens/builder.py:44
  Description: Die Wortgrenze `\b` in `KM_RANGE_RE` war ungetestet.
  Spec requirement: AC-3.
  Conflict: eine Verfaelschung ohne `\b` blieb unbemerkt.
  Remediation: Test fuer "km" hinter Buchstabe/Ziffer (umgesetzt); Mutation `\b` entfernt ist rot.
  Status: FIXED

## Confirmations

Confirmation:
  AC: AC-1
  Code reference: src/output/renderers/sms_trip.py:56
  Evidence: `test_ac1_km_bereich_bleibt_im_kopf` und `test_ac3_km_bereich_mit_leerzeichen` gruen; ohne Fix rot (test-red-output.txt: 3 failed, 2 passed).
  Status: CONFIRMED

Confirmation:
  AC: AC-2
  Code reference: src/output/renderers/sms_trip.py:50
  Evidence: `test_ac2_name_ohne_km_wird_weiter_gekuerzt` gruen (`Ballone La `, `E3 `).
  Status: CONFIRMED

Confirmation:
  AC: AC-3
  Code reference: src/output/tokens/builder.py:50
  Evidence: `test_ac3_teilstring_km_ist_kein_km_bereich` und `test_ac3_km_hinter_buchstabe_oder_ziffer_ist_kein_km_bereich` gruen (Test: tests/tdd/test_3184_sms_km_bereich.py:30 und :39); Mutation `\b` entfernt rot.
  Status: CONFIRMED

## Herkunft der Vorbedingungen

kein Sprachprofil konfiguriert; die Aenderung ist eine reine String-Funktion (Name rein, Kopf raus), es gibt keine zustandsabhaengigen Vorbedingungen.

## Verdict
**VERIFIED**

F001 in Fix-Loop 1 behoben, F002 durch Zusatztest und Mutations-Gegenprobe belegt.

## Geprüfte Dateien

- sha256:0bdd6a70fad3bc47b5a34f491b0d891d41ae2b31abd03b6831eeafaa103e92f1  src/output/renderers/sms_trip.py
- sha256:d589c9bedb8f6b3df1eb441c002b7fe353d5d8c3d855b35d3de0a4aebbd869a2  src/output/tokens/builder.py

## Prüfbasis

- base: 43431e244a243d4db37f70605f4da879eda04001
- blob:bc2409f6ccf632f6108d6c50168db2ed3126ef4e  src/output/renderers/sms_trip.py
- blob:c58e2d7f4080a451eb83536bfae0843e702ff22f  src/output/tokens/builder.py
