# Mini-Spec: fix-3569-alarm-tests-email

Issue #3569 (Nebenbefund aus #3481, Sammelprojekt #1196). Reine Test-Korrektur der Live-Schicht
(`-m email`), kein Produktionscode.

## Befund (nachgestellt im frischen Worktree, 2026-12-01)

Rot mit `uv run pytest -m email tests/tdd/test_issue_684_alert_email_guard.py tests/tdd/test_issue_1169_compare_alert_consumer.py`:

1. `test_issue_1169_compare_alert_consumer.py` ac2/ac6 (ohne SMTP lauffähig) und ac1/ac3 (mit SMTP,
   „erhalten: 0“): Der Test schreibt Presets/Orte in den fest verdrahteten Pfad
   `DATA_ROOT = <repo>/data/users` (Zeile 78), `save_location` und `CompareAlertService` lesen
   aber über `app.loader.get_data_root()`, das `tests/conftest.py::_redirect_data_root_session`
   auf eine Wegwerf-Wurzel umleitet → Log `checked=0`, kein Alarm. Nebenwirkung: Schreibzugriffe
   in den echten Baum (Session-Wächter #2226).
2. `test_issue_684_alert_email_guard.py::test_ac4_telegram_only_unchanged`: Der Test setzt den
   Telegram-Chat nur in den Settings; seit #1412 S4a liest der Transport den Chat aus dem
   Nutzerprofil (`TelegramRecipient.for_user`) → `telegram_no_chat_id`, Ergebnis False.
3. `test_issue_1169_compare_alert_consumer.py::test_ac7_trip_alert_rendering_unchanged`: Das
   Telegram-Golden kennt die Wo-/Wann-Zeile nicht, die #2020 Scheibe 2 bewusst eingeführt hat
   (Kanal-Parität mit der Mail, `render.py` `render_telegram`, Zeile `where`).
4. `test_issue_684…::test_ac3` ist im frischen Worktree grün (deckt sich mit der Gegenprobe im
   Issue auf frischem `origin/main`); der Rotbefund im gelöschten Worktree
   `splendid-spinning-graham` ist nicht mehr nachstellbar und wird im Issue so vermerkt.

## Was ändert sich
- 1169: `DATA_ROOT` wird nicht mehr fest berechnet, sondern zur Laufzeit über
  `app.loader.get_data_root() / "users"` aufgelöst (dieselbe Wurzel, die der Prüfling liest).
  Alle Verwendungen (`_clean_user`, `_write_preset_file`, AC-8-Prüfung) nutzen sie.
- 684 AC-4: Nutzer bekommt den Chat per vorhandenem Helfer
  `tests.helpers.telegram_empfaenger.mit_profil_chat(TEST_USER, settings)` ins Profil.
- 1169 AC-7: Telegram-Erwartung um die Zeile `Segment 1` (Wo/Wann) ergänzt, weiterhin
  Byte-Gleichheit.

## Was darf sich nicht ändern
- Kein Produktionscode; keine Zusicherung wird gelockert (Byte-Gleichheit bleibt, Alarmzahlen
  bleiben exakt).
- Kein Schreibzugriff mehr in den echten `data/users`-Baum.
- Kern-Schicht unberührt (Tests bleiben per Marker `email` ausgeschlossen).

## Acceptance Criteria
**AC-1:** Given ein frischer Worktree ohne SMTP-Zugang, When `pytest -m email` die beiden Testdateien ausführt, Then sind alle nicht übersprungenen Tests grün (684 AC-1/3/4, 1169 AC-2/4/5/6/7/8 …).
**AC-2:** Given die 1169-Tests, When sie laufen, Then schreiben sie ausschließlich unter die umgeleitete Test-Datenwurzel und der echte `data/users`-Baum bleibt unverändert.
**AC-3:** Given die Mutation, die die Wo-Zeile aus `render_telegram` entfernt, When 1169 AC-7 läuft, Then wird er rot; Given die Mutation, die den Profil-Chat in `TelegramRecipient.for_user` ignoriert, When 684 AC-4 läuft, Then wird er rot (Mutations-Gegenprobe).

## Manuelle Test-Schritte
1. Beide Dateien mit `-m email` ausführen → grün bzw. SMTP-Skips.
2. Mutationen aus AC-3 per String-Ersetzung mit Sicherungskopie → jeweils rot; zurücksetzen.

## Inline-Test (wird während Implementierung geschrieben)
- [ ] Korrekturen in `tests/tdd/test_issue_1169_compare_alert_consumer.py`
- [ ] Korrektur in `tests/tdd/test_issue_684_alert_email_guard.py`
