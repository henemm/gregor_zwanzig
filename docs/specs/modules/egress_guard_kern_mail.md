---
entity_id: egress_guard_kern_mail
type: bugfix
created: 2026-12-01
updated: 2026-12-01
status: draft
version: "1.0"
tags: [egress, tests, mail, isolation]
workflow: fix-3656-tests-mailserver
---

<!-- Issue #3656 — Kern-Testlauf sperrt echten Mailserver -->

# Egress-Wächter Kern-Testlauf: Mailserver-Sperre

## Approval

- [ ] Approved

## Purpose

Im Kern-Testlauf (ohne Marker `live`/`email`/`staging`) bauen Tests mit Dummy-Zugang (`smtp_user="u"`) echte SMTP-Verbindungen zum Stalwart-Server `mail.henemm.com` auf, weil der Host im Egress-Inventar als `TEST_ACCESS` (Staging) freigegeben ist. Der Kern-Wächter in `tests/conftest.py` soll jede SMTP-/IMAP-Verbindung zu Mail-Hosts abweisen; Staging-Semantik und Produktionscode bleiben unverändert.

## Source

- **File:** `tests/conftest.py`
- **Identifier:** Fixture `_egress_guard` (erweitert um Mail-Riegel über `smtplib.SMTP.connect` und `imaplib.IMAP4.open`)

> Schicht: reine Test-Infrastruktur (Python-Core-Tests). Kein Frontend, keine Go-API, kein `src/`. Kein Trip/Compare-Pendant, keine Nutzerdaten, keine Kanal-Inhalte betroffen.

## Root Cause

1. Test setzt `GZ_SMTP_USER=u`, `GZ_SMTP_PASS=p` und ein Profil mit `is_test_user: true`.
2. `Settings.with_user_profile()` ruft für Testnutzer `for_testing()` auf (`src/app/config.py:428-429`).
3. `for_testing()` ohne `GZ_TEST_SMTP_*` lenkt nur den Host auf `mail.henemm.com:587` um, behält aber `u`/`p` (`src/app/config.py:379-389`).
4. Der Kern-Wächter lässt `mail.henemm.com` durch (`TEST_ACCESS` in `src/app/egress_guard.py` plus dynamisch `test_smtp_host`/`imap_host`).
5. Der Router-Pfad erreicht `smtplib.SMTP(...)` (`src/output/channels/email.py:542`): TCP, EHLO, AUTH "u" ergibt `auth.failed` im Stalwart-Log.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `app.egress_guard` (`EgressBlockedError`, `install_egress_guard`, `uninstall_egress_guard`) | module | Fehlerklasse und Guard-Primitive; Wrapper sitzen darüber, Modul bleibt unverändert |
| `app.config.Settings` (`test_smtp_host`, `imap_host`) | module | Dynamische Mail-Hosts für die Sperrmenge |
| `smtplib.SMTP.connect` | stdlib | Wirkstelle SMTP |
| `imaplib.IMAP4.open` | stdlib | Wirkstelle IMAP (`IMAP4_SSL` erbt `open` und wird dort gefangen) |
| `docs/specs/modules/egress_guard.md` | spec | Bestehende Guard-Spec, Known Limitations werden ergänzt |

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `tests/conftest.py` | MODIFY | `_egress_guard`: nach `install_egress_guard` `SMTP.connect` und `IMAP4.open` für Mail-Hosts mit `EgressBlockedError` abweisen, Originale nach dem Test wiederherstellen |
| `tests/tdd/test_core_mail_egress_deny.py` | CREATE | Verhaltenstests ohne `Mock()`/`patch()`-Theater |
| `tests/tdd/test_trip_report_test_send_past_stage_clamp.py` | MODIFY (nur falls nötig) | Transport hermetisch machen, falls der Test durch die Sperre rot wird |
| `docs/specs/modules/egress_guard.md` | MODIFY | Kurzer Eintrag in Known Limitations und Changelog |

### Estimated Changes

- Files: 1 neu, 3 geändert (max. 4, unter dem Limit von 5)
- LoC: ca. +110 bis +130 (Limit 250)
- `src/` bleibt unverändert; `INVENTORY` behält `mail.henemm.com = TEST_ACCESS`

## Implementation Details

Variante A (bestätigt): Die Wrapper sitzen über den Guard-Funktionen. Der Guard bleibt für alle anderen Hosts wirksam.

- Sperrmenge: `{"mail.henemm.com", settings.test_smtp_host, settings.imap_host}`, jeweils kleingeschrieben und ohne leere Werte; Vergleich mit dem kleingeschriebenen Zielhost.
- `smtplib.SMTP.connect(self, host, port, source_address)`: liegt der Host in der Sperrmenge, `EgressBlockedError` vor dem Öffnen eines Sockets, sonst Aufruf der Guard-Funktion.
- `imaplib.IMAP4.open(self, host, port, timeout)`: gleiche Regel (`IMAP4_SSL` nutzt dieselbe Methode).
- Nach dem Test werden die Originale (das, was der Guard installiert hatte, danach die echten Funktionen via `uninstall_egress_guard`) wiederhergestellt; kein Leck in andere Tests.
- Ausnahme wie bisher: Tests mit Marker `live`/`email`/`staging` und das Modul `test_egress_guard` installieren den Kern-Wächter nicht.
- Verworfen: B (Parameter in `src/app/egress_guard.py`, berührt Produktionsmodul und Staging-Spec), C (nur den einen Test reparieren; der nächste Testnutzer-Pfad leckt wieder).
- Hinweis: `EgressBlockedError` erbt von `Exception`, nicht von `OSError`. Pfade mit `except OSError` behandeln ihn anders als einen Netzfehler; der betroffene Test wird gezielt geprüft.

## Test Plan

### Automated Tests (TDD RED)

- [ ] Test 1: GIVEN Kern-Test ohne Marker / WHEN `smtplib.SMTP("mail.henemm.com", 587)` und `"MAIL.HENEMM.COM"` / THEN `EgressBlockedError`
- [ ] Test 2: GIVEN Kern-Test / WHEN `imaplib.IMAP4` und `IMAP4_SSL` an `mail.henemm.com` / THEN `EgressBlockedError`
- [ ] Test 3: GIVEN abweichende `test_smtp_host`/`imap_host` per Umgebung / WHEN Verbindung dorthin / THEN `EgressBlockedError`
- [ ] Test 4: GIVEN Testnutzer-Profil ohne `GZ_TEST_SMTP_*`, Dummy-Zugang `u` / WHEN `with_user_profile` und Versand / THEN `EgressBlockedError` statt Anmeldung
- [ ] Test 5: GIVEN `localhost` / WHEN SMTP-Verbindung / THEN nicht vom Mail-Riegel abgewiesen; Originale nach dem Test wiederhergestellt
- [ ] Test 6: Regression: `test_trip_report_test_send_past_stage_clamp.py::TestAC3GenuineNoWeatherHonestOutcome::test_router_returns_422_with_honest_no_weather_message` bleibt grün

## Expected Behavior

- **Input:** SMTP-/IMAP-Verbindungsversuch zu einem Mail-Host aus einem Kern-Test.
- **Output:** `EgressBlockedError`, bevor ein Socket geöffnet wird.
- **Side effects:** keine; im Stalwart-Log erscheint kein `auth.failed` mehr aus dem Kern-Testlauf.

## Acceptance Criteria

- **AC-1:** Given ein Kern-Test ohne Marker live/email/staging / When er eine SMTP-Verbindung zu mail.henemm.com (auch in Großschreibung) aufbaut / Then wird EgressBlockedError geworfen, bevor ein Socket geöffnet wird
  - Test: `test_core_mail_egress_deny.py` versucht `smtplib.SMTP("mail.henemm.com", 587)` und `"MAIL.HENEMM.COM"` und erwartet den Fehler

- **AC-2:** Given ein Kern-Test ohne Marker / When er per imaplib.IMAP4 oder IMAP4_SSL eine Verbindung zu mail.henemm.com aufbaut / Then wird EgressBlockedError geworfen
  - Test: `test_core_mail_egress_deny.py` versucht beide IMAP-Klassen und erwartet den Fehler

- **AC-3:** Given test_smtp_host und imap_host sind per Umgebung auf abweichende Hosts gesetzt / When ein Kern-Test eine Verbindung zu einem dieser Hosts aufbaut / Then werden sie ebenso mit EgressBlockedError gesperrt
  - Test: `test_core_mail_egress_deny.py` setzt abweichende Hosts per Umgebung und prüft SMTP und IMAP

- **AC-4:** Given ein Testnutzer-Profil (is_test_user) ohne GZ_TEST_SMTP-Zugangsdaten und mit Dummy-Zugang "u" / When der Versandpfad über with_user_profile und for_testing eine Verbindung aufbauen will / Then endet der Versuch in EgressBlockedError und es gibt keine Anmeldung am Mailserver
  - Test: `test_core_mail_egress_deny.py` geht den Weg Profil, Settings, E-Mail-Kanal und erwartet den Fehler

- **AC-5:** Given ein Test mit Marker live, email oder staging bzw. das Modul test_egress_guard / When der Test läuft / Then ist der Kern-Wächter samt Mail-Riegel nicht installiert und das bisherige Verhalten bleibt unverändert
  - Test: `test_egress_guard.py` bleibt grün; der Riegel ist dort nicht aktiv

- **AC-6:** Given ein Kern-Test mit aktivem Wächter / When er eine Verbindung zu einem anderen Host (z. B. localhost) aufbaut / Then wird sie vom Mail-Riegel nicht abgewiesen, die übrigen Inventar-Regeln gelten unverändert, und nach dem Test sind die Original-Transportfunktionen wiederhergestellt
  - Test: `test_core_mail_egress_deny.py` prüft localhost sowie die Identität von `SMTP.connect` und `IMAP4.open` vor und nach dem Test

- **AC-7:** Given der bisher leckende Test test_router_returns_422_with_honest_no_weather_message / When er im Kern-Testlauf läuft / Then bleibt er grün und baut keine Verbindung zu mail.henemm.com auf
  - Test: gezielter Lauf von `test_trip_report_test_send_past_stage_clamp.py::TestAC3GenuineNoWeatherHonestOutcome` mit Probe, die 0 Verbindungen zu mail.henemm.com meldet

## Definition of Done

- [ ] Spec freigegeben, Tests aus dem Test Plan erst rot, nach der Umsetzung grün
- [ ] AC-1 bis AC-7 durch die genannten Tests nachgewiesen, Mutationsprobe (Riegel entfernt) färbt die Kern-Tests rot
- [ ] Probe-Lauf der betroffenen Testdateien: 0 Verbindungsversuche zu `mail.henemm.com` ohne `EgressBlockedError`
- [ ] PR mit allen 6 CI-Checks grün, gemergt; Abschlusskommentar im Issue #3656

## Known Limitations

- Gilt nur für den Kern-Testlauf; gekennzeichnete E2E-Tests (`live`/`email`/`staging`) erreichen Stalwart weiterhin gewollt.
- `EgressBlockedError` ist kein `OSError`; Code mit `except OSError` behandelt die Sperre nicht als Netzfehler.
- CI ist nicht betroffen (`--disable-socket` blockt Sockets ohnehin); der Nutzen liegt in Läufen mit benannten Testdateien auf iMac/Server.
- Der Abnahme-Punkt "Stalwart-Log ohne `auth.failed u@henemm.com`" wird lokal über den Probe-Nachweis "0 Verbindungen zu mail.henemm.com" geführt; zusätzlich Server-Log-Blick zum Abschluss.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Reine Test-Infrastruktur im Rahmen der bestehenden Egress-Guard-Entscheidung (Interceptor auf Transport-Primitive); keine neue Entscheidungsfläche, Staging-Semantik unverändert.

## Changelog

- 2026-12-01: Initial spec erstellt — Issue #3656
