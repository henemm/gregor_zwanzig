# Adversary Dialog — fix-3917-stundenabfrage-abend
Spec: docs/specs/fast/fix-3917-stundenabfrage-abend.md
Datum: 2026-12-25 23:57

## Checkliste
- [x] **AC-1:** Given Wettermodell endet 20 Uhr Ortszeit, Ankunft 16 Uhr, das Ergänzungsmodell meldet für 22 Uhr ein Gewitter / When der Nutzer die Stundenabfrage „morgen“ per Befehl auslöst und der Snapshot neu geladen wird / Then die Zeile 22 Uhr zeigt das Gewitter und nicht „—“. — Beleg: M1 ergaenzen_bis weglassen -> AC-1 rot
- [x] **AC-2:** Given im Snapshot fehlt für eine Stunde der Gewitterwert, Temperatur ist vorhanden / When die Stundenabfrage diese Stunde ausgibt / Then die Gewitterspalte zeigt „?“, nicht „—“ (keine stille Entwarnung). — Beleg: M2 Fehlzeichen zurueck auf Strich -> AC-2 rot
- [x] **AC-3:** Given für eine Stunde ist ausdrücklich „kein Gewitter“ (Stufe NONE) gemessen / When die Stundenabfrage diese Stunde ausgibt / Then die Gewitterspalte zeigt weiterhin „—“. — Beleg: M3 NONE auf Fragezeichen -> AC-3 rot

## Dialog

### Runde 1
**Adversary:** Tests: 264 passed (9 benannte Dateien). Mutationen je einzeln, extern gesichert, per diff wiederhergestellt: M1 ergaenzen_bis weglassen -> AC-1 rot (trip_command_processor.py:1068-1071); M2 Fehlzeichen zurueck auf Strich -> AC-2 rot (Zeile 2138); M3 NONE auf Fragezeichen -> AC-3 rot (Zeile 2131); M4 Bedingung invertiert -> AC-1 rot; M6 Ortsmitternacht durch Segmentende ersetzt -> AC-1 rot. M5 Signatur-Guard entfernt (if True): KEIN Test rot, auch nicht in 8 Nachbardateien.
**Implementierer:** nicht beteiligt.

### Runde 2
**Adversary:** Randfall Zeitplaner ohne ergaenzen_bis: Code nutzt nimmt_ergaenzen_bis (segment_weather.py:50), also kein TypeError, aber ungetestet (F001). Einmaliger Flake beim Lauf ueber Mitternacht (Datumswechsel), danach 264 passed zweimal reproduzierbar. Briefing-Pfade unberuehrt: Aenderung nur in _fetch_and_save_snapshot und Spaltentupel. Hinweis LOW: _t_sym faellt bei unbekannter Stufe weiter auf Strich (Zeile 2131).
**Implementierer:** nicht beteiligt.

### Runde 3 (Nachpruefung F001)
**Adversary:** M5 erneut (Bedingung nimmt_ergaenzen_bis -> True, externe Sicherung, danach byte-gleich zurueck per cmp): test_f001_zeitplaner_ohne_parameter_schreibt_trotzdem_snapshot ROT, die uebrigen 3 gruen. Ohne Mutation 4 passed. F001 behoben.
**Implementierer:** Test ergaenzt, Produktionscode unveraendert.

## Herkunft der Vorbedingungen

Testdaten stammen aus echten Objekten (NormalizedTimeseries, echte Unterklasse von TripReportSchedulerService, nur der Netzabruf ersetzt); kein Mock der geprueften Logik. Vorbedingung Ortszeit/Modellende wird im Test selbst aufgebaut, nicht aus Produktionscode abgeleitet.

## Verdict

VERDICT: VERIFIED
Code reference: src/services/trip_command_processor.py:1068
Code reference: src/services/trip_command_processor.py:2138
Findings-Status: F001 (MEDIUM, Guard ungetestet) behoben und per Mutation M5 bewiesen; F002 (LOW, unbekannte Stufe faellt auf Strich) ausserhalb Scope.

## Geprüfte Dateien

- sha256:54b4a39189f4868310772847ab5ddbed9aca2f70d946356f91258cf04123252c  src/services/trip_command_processor.py

## Prüfbasis

- base: f13653abeacb0ba593c9acb101f89b09842081e3
- blob:51f0c121c864d4ab1a7822a66beb130a8c896d98  src/services/trip_command_processor.py
- fp:7e711bad1d61b4c2d296d3af098dc383821bacd24e39117aed6ca293e1c183ab  src/services/trip_command_processor.py

## Geprüfte Dateien

- sha256:54b4a39189f4868310772847ab5ddbed9aca2f70d946356f91258cf04123252c  src/services/trip_command_processor.py

## Prüfbasis

- base: f13653abeacb0ba593c9acb101f89b09842081e3
- blob:51f0c121c864d4ab1a7822a66beb130a8c896d98  src/services/trip_command_processor.py
- fp:7e711bad1d61b4c2d296d3af098dc383821bacd24e39117aed6ca293e1c183ab  src/services/trip_command_processor.py
