# Adversary Dialog — feat-3144-sms-vorschau-paritaet
Spec: docs/specs/modules/feat_3144_sms_vorschau_paritaet.md
Datum: 2026-11-30

Hinweis: Workflow-State nachgeholt (Umsetzung und Adversary-Runde liefen vorher durch Agenten, ohne State). Dieses Protokoll gibt die tatsaechlich gefuehrten zwei Runden in Kurzform wieder; es wurden keine Befunde oder Zahlen ergaenzt.

## Checkliste
- [x] **AC-1:** Given eine amtliche Gewitterwarnung am Etappenort und ein Trip mit eingeschalteten amtlichen Warnungen / When Versand und SMS-Vorschau desselben Trips laufen / Then zeigt die Vorschau denselben Warnblock (`!TS:M@5`) wie die zugestellte SMS.
- [x] **AC-2:** Given die Warnquelle ist nicht abrufbar oder der Abruf wirft einen Fehler / When die SMS-Vorschau laeuft / Then steht dort derselbe Ausfall-Marker (`X?`) wie in der zugestellten SMS und nie eine Entwarnung.
- [x] **AC-3:** Given ein Teilausfall (Wetter fuer ein Segment fehlt) im Tagesfenster / When Versand und SMS-Vorschau laufen / Then tragen beide dieselben `?`-Token.
- [x] **AC-4:** Given ein Trip ohne Nacht-Anzeige / When die SMS-Vorschau laeuft / Then holt sie das Nachtwetter wie der Versand, fuer den Nutzer der Anfrage, und die SMS ist byte-gleich zur zugestellten.
- [x] **AC-5:** Given ein Trip, dessen einzige Etappe in der Vergangenheit liegt, und ein Test-Versand mit Etappen-Ersatz / When die SMS-Vorschau ohne ausdruecklichen Tag laeuft / Then zeigt sie dieselbe SMS wie der Test-Versand; ein ausdruecklicher Tag ohne Etappe wirft weiter `vorschau_etappe_fehlt`.
- [x] **AC-6:** Given zwei verschiedene Nutzer mit je eigenem Trip / When beide ihre SMS-Vorschau abrufen / Then entspricht jede ihrer eigenen zugestellten SMS, Nachtwetter je fuer den Nutzer der Anfrage.
- [x] **AC-7:** Given das Zielsegment faellt aus, das geholte Nachtwetter am Ziel ist aber vollstaendig / When Versand und SMS-Vorschau laufen / Then berechnen beide `has_gap` mit dem Nachtwetter, die SMS traegt keine `?`-Token und ist byte-gleich zur zugestellten.

## Dialog

### Runde 1
**Adversary:**
Verdict VERIFIED. Der Adversary verfaelschte die Implementierung gezielt (Mutations-Gegenprobe, nur per String-Ersetzung mit externer Sicherungskopie); 9 von 10 Verfaelschungen wurden von den Tests gefangen. Eine Verfaelschung blieb ungefangen (LOW, F001): `anr.night_weather` wurde im Aufruf von `trip_has_gap` durch `None` ersetzt, kein Test wurde rot.
**Implementierer:**
Test `test_ac7_nachtwetter_schliesst_luecke_im_zielsegment_in_vorschau_wie_versand` ergaenzt (AC-7, Zielsegment faellt aus, Nachtwetter vollstaendig).

### Runde 2
**Adversary (zweite Runde nach dem Einmischen von main, Stand bbc39946e):**
Verdict VERIFIED, keine Findings. Die Mutations-Gegenprobe wurde vollstaendig neu gefahren: 13 von 13 Verfaelschungen wurden von den Tests gefangen, darunter auch die Verfaelschung aus F001 (`anr.night_weather` -> `None`). 14 Testdateien liefen gruen (139 Pruefpunkte). Der Merge von main hat die Teilfunktionen dieses Tickets nicht beruehrt.
**Implementierer:**
Keine Aenderung noetig.

## Findings

Finding:
  ID: F001
  Severity: LOW
  Category: test_gap
  Code reference: src/services/trip_briefing_aufbau.py:417
  Description: Die Verfaelschung `anr.night_weather` -> `None` im Aufruf von `trip_has_gap` wurde von keinem Test gefangen.
  Spec requirement: AC-7 — `has_gap` wird in Versand und Vorschau mit dem Nachtwetter berechnet.
  Conflict: Die Zusicherung "Nachtwetter fliesst in `has_gap` ein" war dort, wo sie wirkt (SMS-Ausgabe der Vorschau), nicht geprueft.
  Remediation: AC-7 und Test ergaenzt; Mutation danach rot.
  Status: FIXED

## Confirmations

Confirmation:
  AC: AC-1 bis AC-6
  Code reference: src/services/trip_briefing_aufbau.py:112
  Evidence: `tests/tdd/test_3144_sms_vorschau_paritaet.py` gruen; gegen den Vor-Fix-Quellstand alle 8 Tests rot (test-red-output.txt); 9 von 10 Mutationen in Runde 1, 13 von 13 in Runde 2 gefangen.
  Status: CONFIRMED

Confirmation:
  AC: AC-7
  Code reference: src/services/trip_briefing_aufbau.py:417
  Evidence: `test_ac7_nachtwetter_schliesst_luecke_im_zielsegment_in_vorschau_wie_versand` gruen; Mutation `anr.night_weather` -> `None` rot (Runde 1 nach Fix, Runde 2 erneut).
  Status: CONFIRMED

## Herkunft der Vorbedingungen

kein Sprachprofil konfiguriert; die Tests nutzen Offline-Fixtures und einen netzfreien Ersatz fuer den Warnabruf mit echten `OfficialAlert`-Werten; Nutzerisolation ueber zwei verschiedene echte `user_id` (AC-6).

## Verdict
**VERIFIED**

Runde 1 VERIFIED (9 von 10 Mutationen gefangen); der LOW-Befund F001 wurde durch AC-7 plus Test behoben, die Mutation ist danach rot. Runde 2 nach Einmischen von main VERIFIED, keine Findings, 13 von 13 Mutationen gefangen.

## Geprüfte Dateien

- sha256:562fc31dca2e2bfb7e1db721a007b0124b813c37fc3aada948e0863524403b6d  src/services/trip_briefing_aufbau.py

## Prüfbasis

- base: f6b5152b0192c75794f2b5abed754f2d0e9fab59
- blob:186b722381eddeade06a98d79922c38df34d96c3  src/services/trip_briefing_aufbau.py
