# Context: fix-3656-tests-mailserver (Issue #3656)

## Request Summary
Tests melden sich mit Dummy-Zugang (`smtp_user="u"`, `smtp_pass="p"`) am echten
Stalwart-Mailserver `mail.henemm.com:587` an (Stalwart-Log `auth.failed`,
`accountName = "u@henemm.com"`). Soll: Testpfad(e) finden, im Kern-Testlauf jede
echte SMTP/IMAP-Verbindung zu `mail.henemm.com` unterbinden, Ausnahme nur für
gekennzeichnete E2E-Tests (`live`/`email`/`staging`).

## Reproduktion (1.12.2026, iMac, ohne GZ_TEST_SMTP_* im Environment)
Probe-Plugin (ersetzt `smtplib.SMTP.connect`, loggt Host+Testknoten, wirft OSError)
über 48 Kandidaten-Testdateien (`-m "not live and not email and not staging"`):

```
4 x mail.henemm.com:587
  tests/tdd/test_trip_report_test_send_past_stage_clamp.py::TestAC3GenuineNoWeatherHonestOutcome::test_router_returns_422_with_honest_no_weather_message
```

Die 12 Dateien mit `smtp_user="u"` + `smtp_host="test.invalid"` (z. B.
`test_alert_run_deadline.py`) bauen KEINE Verbindung auf: `test.invalid` ist nicht
im Egress-Inventar, der Kern-Wächter blockt.

## Root Cause (Kette mit Code-Stellen)
1. Test setzt `GZ_SMTP_HOST=test.invalid`, `GZ_SMTP_USER=u`, `GZ_SMTP_PASS=p`
   (`tests/tdd/test_trip_report_test_send_past_stage_clamp.py:284-286`) und legt ein
   Profil mit `is_test_user: true` an (`:69`).
2. `Settings.with_user_profile()` → `force_test=True` für Testnutzer →
   `self.for_testing()` (`src/app/config.py:428-429`).
3. `for_testing()` ohne `test_smtp_user/test_smtp_pass` lenkt nur den Host um
   (`smtp_host = test_smtp_host or "mail.henemm.com"`, Port 587), **behält aber
   `smtp_user="u"`/`smtp_pass="p"`** (`src/app/config.py:379-389`).
4. Kern-Egress-Wächter (`tests/conftest.py:1313` `_egress_guard` →
   `install_egress_guard`) lässt `mail.henemm.com` durch: Inventar
   `TEST_ACCESS` (`src/app/egress_guard.py:58`) + dynamisch `test_smtp_host`/`imap_host`
   (`:157-161`).
5. `_patch_email_transport` des Tests ersetzt nur
   `NotificationService._send_email`; der Router-Pfad erreicht trotzdem
   `smtplib.SMTP(...)` (`src/output/channels/email.py:542`) → echte TCP-Verbindung,
   EHLO, AUTH „u" → `auth.failed` im Stalwart-Log.

CI ist nicht betroffen (`--disable-socket`), ebenso der sanktionierte
Offline-Volllauf. Betroffen sind Läufe mit benannten Dateien (Standardweg der
Sitzungen) auf iMac/Server.

## Related Files
- `tests/conftest.py` (`_egress_guard`, `_egress_guard_settings`) — Wirkstelle des Fixes
- `src/app/egress_guard.py` — Inventar/Patch-Primitive (Staging braucht `mail.henemm.com` = TEST_ACCESS, darf nicht geändert werden)
- `tests/tdd/test_egress_guard.py` — verwaltet den Guard selbst (vom conftest-Wächter ausgenommen), prüft TEST_ACCESS von `mail.henemm.com`
- `docs/specs/modules/egress_guard.md` — Spec, Known Limitations

## Existing Patterns
- Marker-Ausnahme `live`/`email`/`staging` im conftest-Wächter (= „gekennzeichnete E2E-Tests").
- Fehlerklasse `EgressBlockedError` für blockierten Egress.

## Risks
- Kern-Tests, die heute (ohne Marker) bewusst Stalwart erreichen, würden rot. In CI
  und im Offline-Volllauf scheitern solche Verbindungen schon heute am Socket-Block →
  kein zusätzlicher Bruch in den maßgeblichen Läufen erwartet.
- `EgressBlockedError` erbt von `Exception`, nicht `OSError`: Pfade mit
  `except OSError` behandeln ihn anders als einen Netzfehler → Betroffenen Test
  nach dem Fix gezielt laufen lassen.

## Analysis

**Type:** Bugfix (Test-Hygiene, kein Produktcode)

**Affected Files**
| Datei | Change | Grund |
|---|---|---|
| `tests/conftest.py` | MODIFY | Kern-Wächter `_egress_guard`: nach `install_egress_guard` SMTP-`connect` und IMAP-`open` für Mail-Hosts (`mail.henemm.com`, `test_smtp_host`, `imap_host`, case-insensitiv) mit `EgressBlockedError` abweisen |
| `tests/tdd/test_core_mail_egress_deny.py` | CREATE | Verhaltens-Tests ohne Mock (Kern-Wächter aktiv, keine Marker) |
| `tests/tdd/test_trip_report_test_send_past_stage_clamp.py` | MODIFY (nur falls nötig) | falls der Router-Test durch die Sperre rot wird: Transport hermetisch machen |
| `docs/specs/modules/egress_guard.md` | MODIFY | Known Limitations / Kern-Regel dokumentieren |

**Scope/Risk:** ~100–130 LoC, 3–4 Dateien. Risiko niedrig: `src` bleibt unverändert, Staging-Semantik (`mail.henemm.com` = TEST_ACCESS) bleibt; `uninstall_egress_guard` stellt die wahren Originale nach jedem Test wieder her (kein Leck). CI (`--disable-socket`) blockt Sockets ohnehin.

**Technical Approach (Variante A, Plan-Agent bestätigt):** Wrapper sitzen ÜBER den Guard-Funktionen (Guard bleibt für alle anderen Hosts wirksam). Ausnahme bleibt wie bisher: Marker `live`/`email`/`staging` und das Modul `test_egress_guard` installieren den Kern-Wächter nicht. IMAP wird mitgesperrt (gleiches Dummy-Muster).

Verworfen: B (Parameter in `src/app/egress_guard.py`; berührt Produktionsmodul + Staging-Spec), C (nur den einen Test reparieren; nächster Testnutzer-Pfad leakt wieder).

**Dependencies:** `app.egress_guard.EgressBlockedError`, `install/uninstall_egress_guard`; Settings-Felder `test_smtp_host`, `imap_host`.

**Open Questions:** keine (PO-Entscheidung nicht nötig; reine Test-Infrastruktur). Abnahme-Punkt 3 des Issues (Stalwart-Log ohne `auth.failed u@henemm.com`) wird lokal über den Probe-Nachweis „0 Verbindungen zu mail.henemm.com" geführt; Server-Log-Blick im Abschluss.
