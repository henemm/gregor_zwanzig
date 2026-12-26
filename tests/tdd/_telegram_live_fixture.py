"""
Test-Fixture-Helper für echte Telegram-Live-Tests (Issue #686).

Stellt idempotent Staging-Test-User + aktiven Trip + Wetter-Snapshot sicher.
KEINE Mocks — echte Pipeline, echte API.
"""
from __future__ import annotations

import json
import os
import time
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import httpx as _httpx
import pytest as _pytest

from tests.helpers.telegram_empfaenger import antwort_im_update

# ---------------------------------------------------------------------------
# Konstanten
# ---------------------------------------------------------------------------

TEST_USER_ID = "tg-live-e2e"
TEST_TRIP_NAME = "TG Live E2E Test"

# Fester Pfad bewusst (#1409, Klasse B): die Staging-Installation liegt ausserhalb
# dieses Repos und existiert je Host genau einmal.
_STAGING_ENV_PATH = Path("/home/hem/gregor_zwanzig_staging/.env")
_WANTED_KEYS = {"GZ_TELEGRAM_BOT_TOKEN", "GZ_TELEGRAM_CHAT_ID", "GZ_TELEGRAM_TEST_CHAT_ID"}

# ---------------------------------------------------------------------------
# Rate-Limit-Verträglichkeit für den Live-Sendepfad (Issue #686 Testpflege)
# ---------------------------------------------------------------------------
#
# `deliver_and_cleanup()` feuert für 7 Kommandos (teils mehrere Bubbles, s.
# notification_service._send_channels) + das jeweilige deleteMessage-Cleanup
# in schneller Folge an denselben Test-Chat. Telegram erlaubt grob ~20
# Nachrichten/Minute pro Chat und antwortet sonst mit HTTP 429
# (`retry_after` ~35-43s) — reproduzierbar, kein Zufall. Der Wrapper unten
# pacet JEDEN echten POST an api.telegram.org (sendMessage UND
# deleteMessage laufen beide über httpx.post in output.channels.telegram)
# und respektiert bei 429 den von Telegram gelieferten retry_after-Wert,
# begrenzt auf max. 2 Versuche. Nicht-Telegram-POSTs (z.B. Wetter-Provider
# in AC-3) sind unberührt — reines Testfixture, kein Produktivcode-Edit.

_PACING_SECONDS = 3.5
_MAX_ATTEMPTS_ON_429 = 2
_last_telegram_post_at = [0.0]
_patch_state = {"installed": False}
# Original httpx.post VOR dem Patchen sichern -- tg.httpx ist dasselbe
# Modul-Objekt wie _httpx (kein Kopie-Import), ein Patch auf tg.httpx.post
# ändert also auch _httpx.post selbst. Ohne diese gesicherte Referenz würde
# der Wrapper unten sich selbst aufrufen (unendliche Rekursion).
_real_httpx_post = _httpx.post


def _paced_telegram_post(url, *args, **kwargs):
    """Wrapper um httpx.post: Pacing + 429-Backoff, nur für die Telegram-API.

    Wartet vor jedem Telegram-POST mindestens _PACING_SECONDS seit dem
    letzten Telegram-POST (Bubbles/Cleanup zählen beide aufs Limit). Bei
    HTTP 429 wird der von Telegram gelieferte `retry_after` respektiert und
    bis zu _MAX_ATTEMPTS_ON_429 mal versucht, statt hart zu scheitern.
    """
    if "api.telegram.org" not in url:
        return _real_httpx_post(url, *args, **kwargs)

    elapsed = time.monotonic() - _last_telegram_post_at[0]
    if elapsed < _PACING_SECONDS:
        time.sleep(_PACING_SECONDS - elapsed)

    attempt = 1
    while True:
        response = _real_httpx_post(url, *args, **kwargs)
        _last_telegram_post_at[0] = time.monotonic()
        if response.status_code != 429 or attempt >= _MAX_ATTEMPTS_ON_429:
            return response
        retry_after = 5.0
        try:
            retry_after = float(response.json().get("parameters", {}).get("retry_after", retry_after))
        except (ValueError, AttributeError, TypeError):
            pass
        time.sleep(retry_after + 1.0)
        attempt += 1


def _ensure_paced_telegram_post() -> None:
    """Installiert den Pacing/Backoff-Wrapper einmalig auf dem echten
    Sendepfad (output.channels.telegram.httpx.post). Rein testseitig für
    den Live-Testlauf — Produktivcode bleibt unverändert."""
    if _patch_state["installed"]:
        return
    import output.channels.telegram as tg
    tg.httpx.post = _paced_telegram_post
    _patch_state["installed"] = True


# ---------------------------------------------------------------------------
# Zentrales Live-Opt-in-Gate (Issue #1014)
# ---------------------------------------------------------------------------


# Kein Dateizugriff (#1409, Klasse B): Beispiel-Kommandostring fuer die Staging-
# Installation, die je Host einmal ausserhalb dieses Repos liegt.
_STAGING_RUN_COMMAND = (
    "sudo -n -u claude-gregor bash -c 'cd /home/hem/gregor_zwanzig_staging && \\\n"
    "  PATH=/home/hem/.local/bin:$PATH GZ_TELEGRAM_LIVE=1 \\\n"
    "  uv run pytest <testdatei> -p no:cacheprovider -q'"
)


def _stale_override_guard_message(offending_key: Optional[str], test_chat_id: Optional[str]) -> str:
    """Baut die Abbruch-Meldung fuer einen vorgesetzten/unlesbaren Staging-Wert.

    Nennt NIE den Bot-Token -- nur die (unkritische) Chat-ID, falls bekannt.
    """
    if offending_key:
        problem = (
            f"Vorgesetzter Wert aktiv: {offending_key} steht bereits in os.environ "
            f"(z.B. aus der Worktree-.env, einer Kopie der Produktiv-Konfiguration) "
            f"und weicht vom Wert in {_STAGING_ENV_PATH} ab -- damit sendet der "
            "Produktiv-Bot an die Staging-Chat-ID."
        )
    else:
        problem = (
            f"{_STAGING_ENV_PATH} ist nicht lesbar (falscher Nutzer oder falsches "
            "Verzeichnis) -- die Staging-Creds koennen nicht gesourct werden."
        )
    lines = [
        problem,
        "",
        "Richtiger Weg -- KEINE Telegram-Zugangsdaten selbst setzen, nur "
        "GZ_TELEGRAM_LIVE=1 (den Rest sourct die Fixture selbst):",
        _STAGING_RUN_COMMAND,
        "",
        "Es gibt einen eigenen Staging-Bot (@GregorZwanzigStaging_bot) -- der "
        "Produktiv-Bot erreicht die Staging-Chat-ID nicht.",
    ]
    if test_chat_id:
        lines.append(f"Staging-Chat-ID (GZ_TELEGRAM_TEST_CHAT_ID): {test_chat_id}")
    return "\n".join(lines)


def load_staging_telegram_env() -> None:
    """Sourct Staging-Telegram-Creds nach os.environ (nur fehlende Keys, nicht kopieren).

    Bricht mit RuntimeError ab, wenn ein bereits gesetzter Wert vom Staging-Wert
    abweicht (vorgesetzte Produktiv-Creds) oder die Staging-.env nicht lesbar ist
    -- beides fuehrt sonst zu einem irrefuehrenden Telegram-400 gegen die falsche
    Chat-ID statt einer verstaendlichen Fehlermeldung.
    """
    try:
        lines = _STAGING_ENV_PATH.read_text(encoding="utf-8").splitlines()
    except OSError:
        raise RuntimeError(_stale_override_guard_message(offending_key=None, test_chat_id=None))

    file_values: dict[str, str] = {}
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        if key in _WANTED_KEYS:
            file_values[key] = value.strip()

    test_chat_id = file_values.get("GZ_TELEGRAM_TEST_CHAT_ID")
    for key, file_value in file_values.items():
        env_value = os.environ.get(key)
        if env_value is not None and env_value != file_value:
            raise RuntimeError(
                _stale_override_guard_message(offending_key=key, test_chat_id=test_chat_id)
            )

    for key, file_value in file_values.items():
        if key not in os.environ:
            os.environ[key] = file_value


def live_telegram_enabled() -> bool:
    """True nur bei explizitem Opt-in (GZ_TELEGRAM_LIVE=1) UND vorhandenen Creds."""
    if os.environ.get("GZ_TELEGRAM_LIVE") != "1":
        return False
    load_staging_telegram_env()
    return bool(
        os.environ.get("GZ_TELEGRAM_BOT_TOKEN")
        and os.environ.get("GZ_TELEGRAM_TEST_CHAT_ID")
    )


def staging_live_settings():
    """Baut Settings mit explizit gesourctem Staging-Bot-Token (kein CWD-.env-Fallback)."""
    from app.config import Settings

    return Settings(
        telegram_bot_token=os.environ["GZ_TELEGRAM_BOT_TOKEN"],
        telegram_chat_id=os.environ["GZ_TELEGRAM_TEST_CHAT_ID"],
    )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

#: Trip-Koordinate der Heute-Etappe (w1/w2, Korsika). Aus ihr stammen Ortszone,
#: Ortstag und Heute-Etappenzeiten (Issue #3939).
_TRIP_LAT = 42.15
_TRIP_LON = 9.13


def _ortstag(jetzt_utc: Optional[datetime] = None) -> date:
    """Kalendertag am Ort des Fixture-Trips (Issue #3939).

    Nicht ``date.today()``: der Testprozess läuft bewusst in
    ``America/St_Johns`` (#1402); zwischen 00:00 und 03:30 UTC läge dessen
    Tag einen Tag hinter dem Ortstag in Europe/Paris.
    """
    from utils.timezone import tz_for_coords

    if jetzt_utc is None:
        jetzt_utc = datetime.now(tz=timezone.utc)
    return jetzt_utc.astimezone(tz_for_coords(_TRIP_LAT, _TRIP_LON)).date()



def ensure_test_user_with_active_trip(
    chat_id: str,
    data_dir: str = "data",
    jetzt: Optional[datetime] = None,
) -> str:
    """Legt idempotent einen dedizierten Test-User mit aktivem Trip + Snapshot an.

    Regeln:
    - user_id ist immer TEST_USER_ID ("tg-live-e2e") — nicht "default"
    - user.json wird read-modify-write: vorhandene Felder bleiben erhalten,
      nur telegram_chat_id wird auf chat_id gesetzt
    - Ein gültiger Trip wird nur angelegt, wenn noch kein aktiver Trip existiert
    - Ein Wetter-Snapshot wird nur geholt, wenn noch keiner existiert (idempotent)

    Returns:
        user_id (immer TEST_USER_ID)

    Raises:
        RuntimeError: bei data_dir="data" außerhalb Staging (Issue #1013 — Root-Cause-Fix
            gegen Test-Artefakte in Produktionsdaten).
    """
    is_prod_data_dir = Path(data_dir).resolve() == (Path.cwd() / "data").resolve()
    if is_prod_data_dir:
        from app.config import Settings
        if (Settings().env or "").lower() != "staging":
            raise RuntimeError(
                "ensure_test_user_with_active_trip() darf nur in Staging (GZ_ENV=staging) "
                "gegen den echten data-Ordner laufen — sonst Test-Artefakte in Produktion "
                "(Issue #1013). Für Unit-Tests explizit data_dir=tmp_path übergeben."
            )

    user_id = TEST_USER_ID
    user_dir = Path(data_dir) / "users" / user_id
    user_dir.mkdir(parents=True, exist_ok=True)

    # user.json: read-modify-write
    user_file = user_dir / "user.json"
    if user_file.exists():
        profile = json.loads(user_file.read_text(encoding="utf-8"))
    else:
        profile = {
            "id": user_id,
            "password_hash": "$2a$10$placeholder000000000000000000000000000000000",
            "created_at": datetime.now(tz=timezone.utc).isoformat(),
            "mail_to": "",
        }
    profile["telegram_chat_id"] = str(chat_id)
    profile["is_test_user"] = True
    user_file.write_text(json.dumps(profile, ensure_ascii=False, indent=2), encoding="utf-8")

    # Trip immer neu anlegen damit heute + morgen immer eine Etappe haben
    if jetzt is None:
        jetzt = datetime.now(tz=timezone.utc)
    today = _ortstag(jetzt)
    tomorrow = today + timedelta(days=1)
    trip = active_trip_for(user_id=user_id, data_dir=data_dir, jetzt=jetzt)
    trip_stages = {getattr(s, "date", None) for s in trip.stages} if trip else set()
    # Issue #1007: heute/morgen lösen jetzt den On-Demand-Voll-Briefing-Versand
    # über den Scheduler aus (channel-gated) — ohne send_telegram=True in der
    # Trip-Konfiguration würde für diese beiden Befehle NICHTS an Telegram
    # zugestellt (stiller Kanal-Ausschluss). Bestandstrips ohne dieses Feld
    # müssen daher ebenfalls neu angelegt werden.
    has_telegram_config = bool(
        trip and trip.report_config and trip.report_config.send_telegram
    )
    needs_refresh = (
        not ({today, tomorrow} <= trip_stages)
        or not has_telegram_config
        # Issue #2296: Die Zeiten der Heute-Etappe sind laufzeitabhaengig
        # (s. _heute_etappe_zeiten). Ohne diese Pruefung erbte ein zweiter
        # Lauf am selben Kalendertag die Zeiten des ersten und stand ab deren
        # Ende wieder vor einer leeren Heute-Timeline.
        or not _heute_etappe_offen(trip, today, jetzt)
    )
    if needs_refresh:
        _delete_snapshot(user_id=user_id, trip_id="tg-live-e2e-trip", data_dir=data_dir)
        _create_active_trip(user_id=user_id, data_dir=data_dir, jetzt=jetzt)
        trip = active_trip_for(user_id=user_id, data_dir=data_dir, jetzt=jetzt)

    return user_id


def set_test_user_language(lang: Optional[str], data_dir: str = "data") -> Optional[str]:
    """Issue #2681: Read-Modify-Write NUR des Feldes ``language`` in der
    ``user.json`` von TEST_USER_ID; ``lang=None`` entfernt das Feld.
    Rückgabe: vorheriger Wert (None, wenn das Feld fehlte)."""
    user_file = Path(data_dir) / "users" / TEST_USER_ID / "user.json"
    profile = json.loads(user_file.read_text(encoding="utf-8"))
    vorher = profile.get("language")
    if lang is None:
        profile.pop("language", None)
    else:
        profile["language"] = lang
    user_file.write_text(json.dumps(profile, ensure_ascii=False, indent=2), encoding="utf-8")
    return vorher


@contextmanager
def test_user_language(lang: str, data_dir: str = "data"):
    """Sprache des Test-Nutzers zeitweise setzen; Rücksetzen auch bei Fehlern."""
    vorher = set_test_user_language(lang, data_dir=data_dir)
    try:
        yield
    finally:
        set_test_user_language(vorher, data_dir=data_dir)


test_user_language.__test__ = False  # Helfer, kein pytest-Test


@contextmanager
def tg_live_datenwurzel_zuruecksetzen(data_dir: str = "data"):
    """Issue #2813: ``<data_dir>/users/tg-live-e2e`` nach dem Test auf den
    Zustand davor zuruecksetzen -- auch bei Fehlern.

    War das Verzeichnis nicht vorhanden, wird es vollstaendig entfernt. War es
    vorhanden, wird der gesicherte Vorbestand samt Inhalt und Zeitstempeln
    (``copy2``) wiederhergestellt und Neues entfernt. Nur dieser eine
    Test-Nutzer, nie ein anderer (Mandantentrennung). So hinterlassen die
    ``real_data_root``-Live-Tests keine Spur, und der Session-Waechter #2226
    (``tests/conftest.py``, unveraendert) bleibt still.
    """
    import shutil
    import tempfile

    users = Path(data_dir) / "users"
    spur = users / TEST_USER_ID
    users_vorhanden = users.exists()
    sicherung = None
    if spur.exists():
        sicherung = Path(tempfile.mkdtemp(prefix="tg-live-e2e-sicherung-"))
        shutil.copytree(spur, sicherung / TEST_USER_ID, copy_function=shutil.copy2)
    try:
        yield
    finally:
        if spur.exists():
            shutil.rmtree(spur)
        if sicherung is not None:
            shutil.copytree(sicherung / TEST_USER_ID, spur, copy_function=shutil.copy2)
            shutil.rmtree(sicherung, ignore_errors=True)
        elif not users_vorhanden and users.exists() and not any(users.iterdir()):
            users.rmdir()


@_pytest.fixture(autouse=True)
def tg_live_datenwurzel_zuruecksetzen_autouse(request):
    """#2813: gemeinsame autouse-Fixture beider Telegram-Live-Testdateien (per
    Import eingebunden). Nur ``real_data_root``-Tests schreiben in den echten
    Baum (CWD-``data``); deren Spur wird nach dem Test zurueckgesetzt."""
    if not request.node.get_closest_marker("real_data_root"):
        yield
        return
    with tg_live_datenwurzel_zuruecksetzen("data"):
        yield


def active_trip_for(
    user_id: str, data_dir: str = "data", jetzt: Optional[datetime] = None
) -> Optional[object]:
    """Gibt den am Ortstag (``_ortstag(jetzt)``, #3939) aktiven Trip zurück, sonst None.

    Liest direkt aus {data_dir}/users/{user_id}/briefings/*.json via
    load_trip(path) (Issue #1250 Scheibe 7a Cutover, ADR-0023 -- die
    Anwendung liest trips seither aus briefings/, nicht mehr aus trips/,
    s. app.loader.load_all_trips/get_briefings_dir). Nicht load_all_trips
    (CWD-relativ, ignoriert data_dir). briefings/ enthaelt auch
    ComparePresets (kind="vergleich") -- die werden hier uebersprungen,
    damit ein Orts-Vergleich nie faelschlich als aktiver Trip durchgeht.
    """
    from app.loader import load_trip

    briefings_dir = Path(data_dir) / "users" / user_id / "briefings"
    if not briefings_dir.exists():
        return None

    today = _ortstag(jetzt)
    for briefing_file in briefings_dir.glob("*.json"):
        try:
            raw = json.loads(briefing_file.read_text(encoding="utf-8"))
            if raw.get("kind") == "vergleich":
                continue
            trip = load_trip(raw, user_id=user_id)
            if trip is None:
                continue
            if trip.start_date <= today <= trip.end_date:
                return trip
        except Exception:
            continue
    return None


# ---------------------------------------------------------------------------
# AC-24 (#2417): echter Ortsvergleich für den Live-Testnutzer -- lokal auf
# GENAU DEMSELBEN Weg angelegt wie der Trip (Befund 2, Fix-Loop 2).
# ---------------------------------------------------------------------------
#
# Der vorherige Weg legte den Vergleich über die Staging-HTTP-API an (anderer
# Prozess). `run_command_through_pipeline`/`deliver_and_cleanup` rufen aber
# `InboundTelegramReader._process_update()` DIREKT im Testprozess auf und
# lesen/schreiben CWD-relativ ("data", wie `ensure_test_user_with_active_trip`
# und `_create_active_trip` unten) -- ein über die Staging-API angelegter
# Vergleich landet im Datenverzeichnis des STAGING-DIENSTES, das fuer den
# Testprozess unsichtbar ist. Ausserdem existiert kein `GZ_TG_LIVE_E2E_PASS`-
# Secret (kein neues Secret erfinden). Muster fuer den lokalen Schreibweg:
# `tests/tdd/_befehl_e2e_fixtures.py::_preset` (kind="vergleich",
# get_briefings_dir-Aequivalent).

#: Wiedererkennbarer, stabiler Name -- macht die Anlage idempotent (kein
#: Duplikat bei wiederholten Testläufen), ohne die Preset-ID zu kennen.
_COMPARE_FIXTURE_NAME = "GZ2417 Live E2E Vergleich"


def ensure_test_user_has_active_compare(chat_id: str, data_dir: str = "data") -> str:
    """Legt idempotent einen echten, aktiven Ortsvergleich für `tg-live-e2e`
    lokal an -- exakt derselbe Schreibweg (`briefings/<id>.json`,
    CWD-relativ) wie `ensure_test_user_with_active_trip`/`_create_active_trip`
    unten, damit der im selben Testprozess laufende Reader
    (`InboundTelegramReader._process_update`) ihn auch tatsaechlich sieht --
    die PO-Lage aus #2417 (Trip UND Vergleich gleichzeitig aktiv), die B1
    reproduziert.

    Returns:
        Preset-ID des (neu angelegten oder bereits vorhandenen) Vergleichs.
    """
    user_id = TEST_USER_ID
    briefings_dir = Path(data_dir) / "users" / user_id / "briefings"
    briefings_dir.mkdir(parents=True, exist_ok=True)

    for datei in briefings_dir.glob("*.json"):
        try:
            raw = json.loads(datei.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        if raw.get("kind") == "vergleich" and raw.get("name") == _COMPARE_FIXTURE_NAME:
            return raw["id"]

    preset_id = f"gz2417-live-{user_id}"
    entry = {
        "id": preset_id,
        "name": _COMPARE_FIXTURE_NAME,
        "kind": "vergleich",
        "user_id": user_id,
        "location_ids": ["loc-a", "loc-b"],
        "schedule": "daily",
        "previous_schedule": "",
        "created_at": "2026-09-26T00:00:00Z",
    }
    (briefings_dir / f"{preset_id}.json").write_text(
        json.dumps(entry, ensure_ascii=False, indent=2), encoding="utf-8",
    )
    return preset_id


_ON_DEMAND_COMMANDS = ("heute", "morgen")


def _befehlstext(cmd: str) -> str:
    """Telegram-Text fuer ``cmd``. #2282 S2 (AC-10, PO-Variante B): bei Trip UND
    Ortsvergleich fragt ``heute``/``morgen`` ohne Namen zurueck -- der
    Live-Nutzer hat beides (AC-24), also nennen die Trip-Befehle den Trip."""
    if cmd in _ON_DEMAND_COMMANDS:
        return f"{TEST_TRIP_NAME} {cmd}"
    return f"/{cmd}"


def run_command_through_pipeline(
    command: str,
    chat_id: str,
    data_dir: str = "data",
) -> str:
    """Fährt den ECHTEN Webhook-Eintrittspunkt (`_process_update`) für einen
    Menü-Befehl und liefert den tatsächlich erzeugten Bestätigungstext.

    AC-24 (#2417): ersetzt die vorherige NACHGEBAUTE Pipeline (manuell
    zusammengesetztes ``InboundMessage`` + direkter
    ``TripCommandProcessor().process()``-Aufruf, der `_find_active_trip`
    benutzte statt der echten Reader-Zielauflösung/-Klassifizierung). Diese
    ältere Fassung lief NIE durch `resolve_active_target`/die
    Befehlsklassifizierung des Readers und konnte B1 (#2417: "hilfe"
    antwortet bei Trip+Vergleich nicht sofort) deshalb strukturell nicht
    reproduzieren — genau der Fehler, den die Spec ausdrücklich ausschließt.

    Sendet wie `deliver_and_cleanup()` ECHT an den Test-Chat (`_process_update`)
    und räumt die Zustellung(en) danach wieder auf. Der Bestätigungstext wird
    über einen AUFZEICHNENDEN Wrapper um `TripCommandProcessor.process`
    sichtbar gemacht -- er ruft das Original unverändert auf (kein Fake),
    Vorbild `tests/tdd/test_eingangsauswahl_trip_und_vergleich.py::_process_recorder`.

    `data_dir` bleibt Teil der Signatur (Rückwärtskompatibilität mit
    bestehenden Aufrufern), wirkt aber wie bei `deliver_and_cleanup()` nicht
    mehr: der echte `_process_update`-Pfad ist CWD-relativ (`app.loader.
    get_data_dir`), es gibt keinen produktiven Einhängepunkt für ein
    alternatives Datenverzeichnis mehr.

    Returns:
        CommandResult.confirmation_body des tatsächlich dispatchten Befehls,
        oder "" wenn der Reader nichts verarbeitet hat.
    """
    from datetime import datetime, timezone

    import services.trip_command_processor as tcp_mod
    from app.config import Settings
    from output.channels.telegram import TelegramOutput
    from services.inbound_telegram_reader import InboundTelegramReader

    _ensure_paced_telegram_post()
    settings = Settings()
    cmd = command.lstrip("/")
    cmd_text = _befehlstext(cmd)

    captured: list = []
    original_process = tcp_mod.TripCommandProcessor.process

    def _recording_process(self, msg):
        result = original_process(self, msg)
        captured.append(result)
        return result

    tcp_mod.TripCommandProcessor.process = _recording_process
    try:
        update = {
            "update_id": 1,
            "message": {
                "message_id": 1,
                "from": {"id": int(chat_id), "is_bot": False, "first_name": "Test"},
                "chat": {"id": int(chat_id), "type": "private"},
                "date": int(datetime.now(tz=timezone.utc).timestamp()),
                "text": cmd_text,
            },
        }
        is_on_demand = cmd in _ON_DEMAND_COMMANDS
        baseline_ids = list(TelegramOutput.recent_message_ids) if is_on_demand else None

        reader = InboundTelegramReader()
        try:
            reader._process_update(update, settings)
        except Exception:
            return ""

        # #1412 S4a: Aufraeumen als Antwort im gerade verarbeiteten Update.
        out = antwort_im_update(settings, str(chat_id))
        cleanup_ids = (
            [mid for mid in TelegramOutput.recent_message_ids if mid not in baseline_ids]
            if is_on_demand else list(reader.sent_message_ids)
        )
        for mid in cleanup_ids:
            try:
                out.delete_message(chat_id=chat_id, message_id=mid)
            except Exception:
                pass
    finally:
        tcp_mod.TripCommandProcessor.process = original_process

    return captured[-1].confirmation_body if captured else ""


def deliver_and_cleanup(
    command: str,
    chat_id: str,
    data_dir: str = "data",
) -> tuple:
    """Echter Live-Pfad durch _process_update: sendet via echten Webhook-Eintrittspunkt.

    Baut ein echtes Telegram-Update-dict und ruft den ECHTEN
    InboundTelegramReader._process_update auf. Dieser sendet an den Test-Chat
    (weil user.json telegram_chat_id=chat_id hat → with_user_profile → user_settings).

    Issue #1007: heute/morgen liefern beim Reader KEINE Bestätigungs-message_id
    mehr (suppress_email_reply — das volle Briefing kommt als Bubble-Serie
    direkt vom Scheduler). Nachweis für diese beiden Befehle über das
    TelegramOutput-Klassenregister `recent_message_ids`: Stand vor dem Aufruf
    merken, danach die neu hinzugekommenen IDs (= real zugestellte Briefing-
    Bubbles) einsammeln, aufräumen und mindestens 2 (Kopf- + Segment-Bubble)
    verlangen. Für alle anderen Befehle bleibt der bisherige Pfad über
    reader.sent_message_ids unverändert.

    Keine Mocks — echter Webhook-Eintrittspunkt, echte Telegram-API.

    Returns:
        (last_message_id: int | None, all_deleted_ok: bool)
    """
    from app.config import Settings
    from output.channels.telegram import TelegramOutput
    from services.inbound_telegram_reader import InboundTelegramReader

    _ensure_paced_telegram_post()
    settings = Settings()

    # Echtes Update-Dict wie Telegram es senden würde (message-Typ)
    cmd_text = _befehlstext(command.lstrip("/"))
    update = {
        "update_id": 1,
        "message": {
            "message_id": 1,
            "from": {"id": int(chat_id), "is_bot": False, "first_name": "Test"},
            "chat": {"id": int(chat_id), "type": "private"},
            "date": int(datetime.now(tz=timezone.utc).timestamp()),
            "text": cmd_text,
        },
    }

    is_on_demand = command.lstrip("/") in _ON_DEMAND_COMMANDS
    baseline_ids = list(TelegramOutput.recent_message_ids) if is_on_demand else None

    reader = InboundTelegramReader()
    try:
        reader._process_update(update, settings)
    except Exception:
        return (None, False)

    # #1412 S4a: Aufraeumen als Antwort im gerade verarbeiteten Update.
    out = antwort_im_update(settings, str(chat_id))

    if is_on_demand:
        new_ids = [
            mid for mid in TelegramOutput.recent_message_ids if mid not in baseline_ids
        ]
        if len(new_ids) < 2:
            return (None, False)
        all_deleted = True
        for mid in new_ids:
            try:
                ok = out.delete_message(chat_id=chat_id, message_id=mid)
                if not ok:
                    all_deleted = False
            except Exception:
                all_deleted = False
        return (new_ids[-1], all_deleted)

    if not reader.sent_message_ids:
        return (None, False)

    last_mid = reader.sent_message_ids[-1]
    all_deleted = True
    for mid in reader.sent_message_ids:
        try:
            ok = out.delete_message(chat_id=chat_id, message_id=mid)
            if not ok:
                all_deleted = False
        except Exception:
            all_deleted = False

    return (last_mid, all_deleted)


# ---------------------------------------------------------------------------
# Interne Helper
# ---------------------------------------------------------------------------


def _snapshot_zieltag(trip, jetzt: Optional[datetime] = None) -> Optional[date]:
    """Zieltag der Wetterablage, netzfrei (Issue #3939).

    Ortstag, falls der Trip dafür eine Etappe hat, sonst die erste Etappe im
    aktiven Fenster; ``None``, wenn es keine gibt.
    """
    today = _ortstag(jetzt)
    if trip.get_stage_for_date(today) is not None:
        return today
    active_stages = [s for s in trip.stages if trip.start_date <= s.date <= trip.end_date]
    if not active_stages:
        return None
    return active_stages[0].date


def _ensure_weather_snapshot(trip, user_id: str, jetzt: Optional[datetime] = None) -> None:
    """Holt einen echten Wetter-Snapshot falls noch keiner existiert.

    Nutzt TripReportSchedulerService._convert_trip_to_segments + _fetch_weather
    + WeatherSnapshotService.save — exakt wie der Scheduler nach dem Report-Versand.
    Idempotent: existiert schon ein Snapshot, wird nichts gemacht.
    """
    from services.weather_snapshot import WeatherSnapshotService

    svc = WeatherSnapshotService(user_id)
    # target_date = Ortstag falls Stage vorhanden, sonst erster Stage-Tag (#3939)
    target_date = _snapshot_zieltag(trip, jetzt)
    if target_date is None:
        return
    existing = svc.load(trip.id)
    if existing is not None:
        # Snapshot veraltet wenn target_date != Zieltag → neu holen
        snap_date = getattr(existing, "target_date", None)
        if snap_date == target_date:
            return

    from services.trip_report_scheduler import TripReportSchedulerService
    scheduler = TripReportSchedulerService(user_id=user_id)
    # Heute + morgen kombinieren damit /morgen Wetterdaten hat
    segments = scheduler._convert_trip_to_segments(trip, target_date)
    tomorrow = target_date + timedelta(days=1)
    segments_tomorrow = scheduler._convert_trip_to_segments(trip, tomorrow)
    all_segments = segments + segments_tomorrow
    if not all_segments:
        return

    try:
        segment_weather = scheduler._fetch_weather(all_segments)
        if segment_weather:
            svc.save(trip.id, segment_weather, target_date)
    except Exception:
        pass  # fail-soft: Snapshot-Fehler verhindert den Test nicht


def _heute_etappe_zeiten(jetzt_lokal: datetime) -> tuple[str, str]:
    """Start-/Ankunftszeit der Heute-Etappe in Ortszeit (Issue #2296).

    Das Ende liegt IMMER in der Zukunft und bleibt IMMER auf dem heutigen
    Ortstag. Beides ist Bedingung dafür, dass `heute_gewitter`/`timeline_heute`
    Inhalt liefern: `weather_extractor._restfenster_aggregat` wirft ein
    vollständig vergangenes Segment aus der Timeline (`jetzt >= end_time` →
    None), und `_aggregate_day` zählt einen Wegpunkt nur dann zu „heute", wenn
    sein Anzeige-Ende auf dem heutigen Ortstag liegt. Ein fest verdrahtetes
    Ende (früher 14:00 Ortszeit) verfiel deshalb am eigenen Erzeugungstag.
    """
    tages_ende = jetzt_lokal.replace(hour=23, minute=59, second=0, microsecond=0)
    tages_beginn = jetzt_lokal.replace(hour=0, minute=0, second=0, microsecond=0)
    start = max(jetzt_lokal - timedelta(hours=1), tages_beginn)
    ende = min(jetzt_lokal + timedelta(hours=2), tages_ende)
    return start.strftime("%H:%M"), ende.strftime("%H:%M")


def _heute_etappe_offen(trip, today: date, jetzt: Optional[datetime] = None) -> bool:
    """True, solange die Heute-Etappe des Fixture-Trips noch läuft (#2296).

    Gemessen an derselben Umrechnung, die auch der Produktivpfad benutzt. Das
    Ziel-Segment zählt nicht mit: es überlebt die Etappe um Stunden, trägt aber
    genau den Zustand, den `_heute_etappe_zeiten` vermeiden soll.
    """
    if trip is None:
        return False
    from services.trip_segments import convert_trip_to_segments

    if jetzt is None:
        jetzt = datetime.now(tz=timezone.utc)
    return any(
        str(seg.segment_id) != "Ziel" and seg.end_time > jetzt
        for seg in convert_trip_to_segments(trip, today)
    )


def _create_active_trip(user_id: str, data_dir: str, jetzt: Optional[datetime] = None) -> None:
    """Erstellt einen gültigen Trip mit start_date=heute-1, end_date=heute+2.

    Koordinaten: Korsika (GR20-Region) — echte Wetterdaten verfügbar.
    """
    from utils.timezone import tz_for_coords

    if jetzt is None:
        jetzt = datetime.now(tz=timezone.utc)
    today = _ortstag(jetzt)
    start = today - timedelta(days=1)
    tomorrow = today + timedelta(days=1)
    end = today + timedelta(days=2)
    # Ortszone der Heute-Etappe (Koordinaten von w2/w3), damit die Zeiten in
    # derselben Zone entstehen, in der convert_trip_to_segments sie liest.
    heute_start, heute_ankunft = _heute_etappe_zeiten(
        jetzt.astimezone(tz_for_coords(_TRIP_LAT, _TRIP_LON))
    )

    # Issue #1250 Scheibe 7a Cutover (ADR-0023): die Anwendung liest Trips
    # aus briefings/, nicht mehr aus trips/ (s. app.loader.load_all_trips,
    # get_briefings_dir). data_dir bleibt respektiert (Sicherheits-Guard
    # #1013 oben) -- nur der Unterordner wechselt.
    briefings_dir = Path(data_dir) / "users" / user_id / "briefings"
    briefings_dir.mkdir(parents=True, exist_ok=True)

    trip_id = "tg-live-e2e-trip"
    trip_data = {
        "id": trip_id,
        "name": TEST_TRIP_NAME,
        "stages": [
            {
                "id": "s1",
                "name": "Stage 1",
                "date": str(start),
                "waypoints": [
                    {
                        "id": "w0",
                        "name": "Vizzavona",
                        "lat": 42.12,
                        "lon": 9.12,
                        "elevation_m": 910,
                        "arrival_calculated": "08:00",
                    },
                    {
                        "id": "w1",
                        "name": "Bocca Palmente",
                        "lat": 42.15,
                        "lon": 9.13,
                        "elevation_m": 1640,
                        "arrival_calculated": "12:00",
                    },
                ],
                "start_time": "08:00",
            },
            {
                "id": "s2",
                "name": "Stage 2",
                "date": str(today),
                "waypoints": [
                    {
                        "id": "w2",
                        "name": "Bocca Palmente",
                        "lat": 42.15,
                        "lon": 9.13,
                        "elevation_m": 1640,
                        "arrival_calculated": heute_start,
                    },
                    {
                        "id": "w3",
                        "name": "Refuge de Pietra Piana",
                        "lat": 42.20,
                        "lon": 9.17,
                        "elevation_m": 1842,
                        "arrival_calculated": heute_ankunft,
                    },
                ],
                "start_time": heute_start,
            },
            {
                "id": "s3",
                "name": "Stage 3",
                "date": str(tomorrow),
                "waypoints": [
                    {
                        "id": "w4",
                        "name": "Refuge de Pietra Piana",
                        "lat": 42.20,
                        "lon": 9.17,
                        "elevation_m": 1842,
                        "arrival_calculated": "08:00",
                    },
                    {
                        "id": "w5",
                        "name": "Corte",
                        "lat": 42.30,
                        "lon": 9.15,
                        "elevation_m": 396,
                        "arrival_calculated": "13:00",
                    },
                ],
                "start_time": "08:00",
            },
            {
                "id": "s4",
                "name": "Stage 4",
                "date": str(end),
                "waypoints": [
                    {
                        "id": "w6",
                        "name": "Corte",
                        "lat": 42.30,
                        "lon": 9.15,
                        "elevation_m": 396,
                        "arrival_calculated": "08:00",
                    },
                    {
                        "id": "w7",
                        "name": "Calacuccia",
                        "lat": 42.35,
                        "lon": 9.01,
                        "elevation_m": 790,
                        "arrival_calculated": "13:00",
                    },
                ],
                "start_time": "08:00",
            },
        ],
        "alert_rules": [],
        "region": "Korsika",
        # Issue #1007: send_telegram=True, damit der On-Demand-Versand
        # (heute/morgen) den Fixture-Chat auch tatsächlich per Telegram beliefert.
        "report_config": {"trip_id": trip_id, "send_telegram": True},
    }

    trip_file = briefings_dir / f"{trip_id}.json"
    trip_file.write_text(json.dumps(trip_data, ensure_ascii=False, indent=2), encoding="utf-8")


def _delete_snapshot(user_id: str, trip_id: str, data_dir: str) -> None:
    snapshot_file = Path(data_dir) / "users" / user_id / "weather_snapshots" / f"{trip_id}.json"
    if snapshot_file.exists():
        snapshot_file.unlink()
