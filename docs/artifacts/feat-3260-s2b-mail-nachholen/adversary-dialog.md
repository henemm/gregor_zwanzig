# Adversary Dialog — feat-3260-s2b-mail-nachholen
Spec: docs/specs/modules/feat_3260_s2b1_trip_mail_nachholen.md
Datum: 2026-11-30 12:49

## Checkliste
- [x] **Input:** Geplantes Trip-Briefing (nicht on_demand), Mail scheitert, mindestens ein anderer Kanal stellt zu.
- [x] **Output:** Briefing gilt als zugestellt; später genau eine Nachhol-Mail mit „Nachgeliefert"-Hinweis.
- [x] **Side effects:** Ein Vermerk in `data/users/<user_id>/pending_briefings.json` mit `channels: ["email"]`; Go `BriefingHealth` zählt ihn als offen (sachlich richtig, Go ignoriert das Feld). Im Mail-Nachholen keine Anker-, Alarm-, Warnungs-, Radar- oder first_briefing-Wirkung.
- [x] **AC-1:** Given ein geplantes Trip-Briefing (nicht on_demand), bei dem die Mail scheitert und Telegram oder SMS zustellen / When der Versandlauf endet / Then gilt das Briefing als zugestellt und ein Mail-only-Vermerk mit `channels: ["email"]` liegt vor, der trotz Erfolgs-Räumung im selben Lauf bestehen bleibt.
- [x] **AC-2:** Given ein Mail-only-Vermerk für einen Trip / When der Nachhollauf läuft / Then wird nur die Mail mit „Nachgeliefert"-Hinweis versendet, Telegram, SMS und Premium-SMS werden nicht erneut angesprochen, und der Vermerk ist danach weg.
- [x] **AC-3:** Given ein Mail-Nachholen läuft / When die Mail zugestellt ist / Then erfolgt kein Anker- oder Alarm-Gedächtnis-Reset, kein erneutes Erfassen oder Abschließen amtlicher Warnungen, kein first_briefing und kein Radar-Throttle-Eintrag, und die Versand-Historie erhält genau einen Eintrag nur mit Kanal email.
- [x] **AC-4:** Given die Mail scheitert beim Nachholen erneut / When der Lauf endet / Then bleibt der Mail-only-Vermerk mit erhaltenem `created_at` bestehen und verfällt wie bisher über den Zieltag, ohne Endlosschleife.
- [x] **AC-5:** Given ein Bestandsvermerk ohne Feld `channels` / When der Nachhollauf läuft / Then verhält er sich wie bisher und versendet an alle Kanäle, und das additive Feld wird per Read-Modify-Write ergänzt, ohne andere Einträge zu verändern.
- [x] **AC-6:** Given ein Mail-only-Vermerk liegt vor / When ein voller Fehlschlag, ein regulärer Vollerfolg oder eine fällige reguläre Stunde eintritt / Then ersetzt der volle Fehlschlag den Vermerk durch einen vollen Vermerk, der Vollerfolg räumt ihn, und bei fälliger Stunde wird wie bisher gewartet.
- [x] **AC-7:** Given ein Mail-only-Vermerk, die Mail ist für den Trip oder Nutzer inzwischen abgeschaltet / When der Nachhollauf läuft / Then wird der Vermerk neutral verworfen und nichts versendet.
- [x] **AC-8:** Given Mail scheitert und ein anderer Kanal stellt zu / When das Ergebnis des Trip-Versands ausgewertet wird / Then führt `failed_channels` den Kanal `email` mit Code `email_send_failed`, in Parität zum Orts-Briefing.
- [x] **AC-9:** Given zwei verschiedene Nutzer mit je einem Trip / When bei Nutzer A ein Mail-only-Vermerk entsteht und nachgeholt wird / Then bleiben Vermerke, Versand und Historie von Nutzer B unberührt.
- [x] **AC-10:** Given alle Kanäle scheitern oder die Mail ist der einzige Kanal und scheitert / When der Versandlauf endet / Then entsteht wie bisher ein voller Vermerk (ohne Kanal-Einschränkung) und kein Mail-only-Vermerk.

## Dialog

### Runde 1
**Adversary:** Tests 39 passed (docs/artifacts/feat-3260-s2b-mail-nachholen/adversary-test-output.txt). Code gelesen; alle AC-1..AC-10 am Code und per Test belegt.
- AC-1: Code reference: src/services/trip_report_scheduler.py:2138-2145 (Vermerk NACH `_clear_dispatch_error_marker`), notification_service.py:1072-1075 (failed_channels).
- AC-2/3: trip_report_scheduler.py:1129-1155 (`_mail_nachholen`, restrict_to_channel="email"), Guards `mail_only_catchup` an :2015, :2118-2122, :2138.
- AC-4: pending_briefings.py bump_attempts :158 erhaelt created_at; AC-5: pending_briefings.py:112 `is_mail_only` (fehlt channels => alle Kanaele); AC-7: trip_report_scheduler.py:1139-1142; AC-10: Exception-Pfad (alle scheitern) schreibt vollen Vermerk, Mail-only nur bei `sent`.
- Orchestrator-Hinweise: (1) Exception-Pfad und Mail-only schliessen sich aus (Exception nur wenn KEIN Kanal zustellt, dann kein Mail-only-Vermerk). Wetter-Ausfall-Pfad liegt vor dem Versand, schreibt also keinen Konflikt im Regellauf; im Nachholen per mail_only_catchup unterdrueckt (aber ungetestet, F001). Teilausfall-Marker (Schritt 9) ueberschreibt im REGULAeREN Lauf bei Teilausfall plus Mail-Fehler den Mail-only-Vermerk durch einen vollen (F004, LOW). (2) `_mail_nachholen` faengt Exception: Diagnose-Spur schrieb der Sendepfad, logger.error plus attempts+1, outcome zaehlt als failed => nicht still. (3) Praefix nur in Mail, restrict_to_channel greift (M2 rot).
**Implementierer:** (keine Rueckmeldung, Einweg-Pruefung)

### Runde 2
**Adversary:** Mutations-Gegenprobe, 21 Mutationen per String-Ersetzung, Sicherung im Scratchpad, danach diff identisch.
Rot (gefangen): channels weg, restrict weg, first_briefing-Guard, Anker-Guard, undelivered-Guard (Exception-Pfad), mail_an-Pruefung, bump->remove, remove immer, failed_channels, reason-Code, is_mail_only=False, Vermerk-Schreiben weg.
GRUEN trotz Mutation (kein Test faengt): 
- F001 Wetter-Ausfall-Guard im Nachholen (trip_report_scheduler.py:1869-1872) entfernt: send_no_data_hint plus voller Vermerk wuerde den Mail-only-Vermerk ersetzen.
- F002 Teilausfall-Marker-Guard (trip_report_scheduler.py:2151): Nachholen bei Teilausfall wuerde Mail-only-Vermerk durch vollen ersetzen => spaeter Doppelversand an Telegram/SMS.
- F003 Warnungs-Settle-Guard (:2168) und Radar-Throttle-Guard (:2075): AC-3 nennt beide explizit, Test AC-3 prueft sie nicht.
- Aequivalent/nicht erreichbar: Clear-Guard (:2138) und `not result.sent`-Pfad (:2204) im Mail-Modus.
**Implementierer:** (keine Rueckmeldung)

## Findings
- F001 MEDIUM, edge_case/test-gap, src/services/trip_report_scheduler.py:1869 — Mutation (Guard `and not mail_only_catchup` weg) bleibt 39/39 gruen. Remediation: Test Nachholen mit totalem Wetterausfall: Vermerk bleibt Mail-only, attempts+1, kein no_data_hint.
- F002 MEDIUM, edge_case/test-gap, src/services/trip_report_scheduler.py:2151 — gleiches fuer Teilausfall (errors) im Nachholen. Remediation: Test mit einem fehlerhaften Segment im Nachholen.
- F003 MEDIUM, spec_violation/test-gap (AC-3), src/services/trip_report_scheduler.py:2168 und :2075 — Warnungs-Erfassung/Settle und Radar-Throttle im Mail-Nachholen ungetestet. Remediation: AC-3-Test um amtliche Warnung und starkregen_nowcast erweitern.
- F004 LOW, edge_case, src/services/trip_report_scheduler.py:2151 — im regulaeren Lauf mit Teilausfall UND Mail-Fehler ersetzt der Teilausfall-Marker den Mail-only-Vermerk (voller Vermerk, spaeterer Update an alle Kanaele). Spec-Kollision nicht geregelt; Entscheidung dokumentieren oder Mail-only-Vermerk bevorzugen.

## Herkunft der Vorbedingungen
Alle Zustaende (Vermerke, Transporte, Nutzerverzeichnisse) entstehen in den Tests durch echte Laeufe des Schedulers bzw. echte Vermerk-Ablage (`_vermerk_anlegen` ruft pending_briefings), nicht per Mock der geprueften Logik. Bestandsvermerk ohne `channels` wird bewusst von Hand angelegt (AC-5, entspricht echtem Bestand).

## Code-Referenzen (Zeilenformat fuer Stempel, Fundstellen aus Runde 1/2)

Code reference: src/services/notification_service.py:1072
Code reference: src/services/pending_briefings.py:112
Code reference: src/services/trip_report_scheduler.py:1129
Code reference: src/services/trip_report_scheduler.py:1871
Code reference: src/services/trip_report_scheduler.py:2075
Code reference: src/services/trip_report_scheduler.py:2154
Code reference: src/services/trip_report_scheduler.py:2171

## Verdict

## Runde 2 (nach Fix-Loop 1)
Tests: 42 passed. Mutationen erneut per String-Ersetzung (Sicherung Scratchpad bak2, Diff danach identisch):
- F001 Guard Wetter-Ausfall (src/services/trip_report_scheduler.py:1871) entfernt: ROT (test_f001_...). Behoben.
- F003 Warnungs-Guard (src/services/trip_report_scheduler.py:2171) und Radar-Guard (:2075) entfernt: je ROT (test_ac3_...). Behoben. Tests nutzen echte Ausgangsklassen, AlertStateService und ThrottleStore, kein Mock-Theater.
- F002 Step-9-Guard (:2154) entfernt: weiter gruen. Begruendung des Developers geprueft und bestaetigt: Im Mail-Modus wirft eine gescheiterte Mail bei restrict_to_channel="email" immer (notification_service.py:1072, kein anderer Kanal), Step 9 wird nur nach zugestellter Mail erreicht, `_mail_nachholen` (trip_report_scheduler.py:1129-1155) entfernt danach per `_remove_pending_marker` jeden Trip-Vermerk. Wirkungsgleich (nur Absturzfenster zwischen Schritt 9 und Entfernen). Test f002 bleibt als Regressionsschutz.
- F004: Entscheidung Tech Lead (voller Teilausfall-Vermerk hat Vorrang, erreicht alle Kanaele inkl. Mail) ist stimmig; test_f004 prueft sie am echten Lauf. pending_briefings.py:112 `is_mail_only` unveraendert.
Alle vier Findings erledigt bzw. begruendet geschlossen.

VERDICT: VERIFIED

## Geprüfte Dateien

- sha256:1f80f1373cb4dd79512b82a93ac2508790e5ef88002f495ce0bf8aab428228e3  src/services/notification_service.py
- sha256:cd669f5f590c94b67d9208462cc5843754717e37d180734fa03ca09293a60488  src/services/pending_briefings.py
- sha256:7f8bd7c9cedd5ab134d8fb8860cf12563f2bf7304c5415697b6536b19c9e2772  src/services/trip_report_scheduler.py

## Prüfbasis

- base: cda7dc7c543278319c77d75436bd430e389fc1a2
- blob:78f6ef6af1580761b7cd03c8407efe8f33b24b27  src/services/notification_service.py
- blob:76e4fa39b2ac62319bf83c522a66f709bdb737de  src/services/pending_briefings.py
- blob:049e3857bc06b650e5b997f860ab9ab98fea0fe4  src/services/trip_report_scheduler.py
