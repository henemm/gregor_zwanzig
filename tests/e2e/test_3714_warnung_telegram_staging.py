"""Live-Schicht (nur ``/e2e-verify``): amtliche Warnung im Telegram-Blocklayout an den
Staging-Test-Chat (#3714, AC-12).

SPEC: docs/specs/modules/feat_3714_warnung_telegram_bloecke.md (AC-12)

Marker ``live`` + ``staging``: laeuft NICHT im Kern-Testlauf (Opt-in ``GZ_STAGING_E2E=1``).

Es gibt auf Staging keinen deterministischen Ausloeser fuer eine amtliche Warnung per
Telegram (Test-Alarm #3441 baut nur Aenderungs-Alarme, der Warn-Scheduler haengt an
echten Warnlagen). Deshalb laeuft der echte Versandweg ``NotificationService.
send_official_alert`` hier AUF dem Host mit den Staging-Zugangsdaten (Bot-Token und
Test-Chat aus der Staging-.env, ``env="staging"``): die Nachricht geht ueber die echte
Telegram-Bot-API in den Staging-Test-Chat; die Staging-Mitschrift wird in eine private
Datei dieses Laufs geschrieben und danach gelesen.

Rueckfall auf Klartext erkennbar: der 400-Notweg des Senders schreibt den Text OHNE Tags
in die Mitschrift (``telegram._send_fallback_without_parse_mode``). Stehen dort ``<b>``
und ``<blockquote expandable>``, hat Telegram das HTML angenommen.

Selftest-Exit 0 (zweiter Teil von AC-12) prueft der Deploy-Schritt selbst.
"""
from __future__ import annotations

import json
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from tests.tdd.test_3714_warnung_telegram_bloecke import EINZUG, bloecke, html_fehler

REPO = Path(__file__).resolve().parents[2]
TOOLS = REPO / ".claude" / "tools"

pytestmark = [
    pytest.mark.live,
    pytest.mark.staging,
    pytest.mark.skipif(
        os.environ.get("GZ_STAGING_E2E") != "1",
        reason="Staging-Live-Test: nur /e2e-verify (GZ_STAGING_E2E=1)",
    ),
]


def _staging_settings(mitschrift: Path):
    if str(TOOLS) not in sys.path:
        sys.path.insert(0, str(TOOLS))
    import staging_kanal_pruefen as kp  # noqa: E402

    from app.config import Settings

    pw = kp._lade_modul("_gz_staging_befehl_pruefen", "staging_befehl_pruefen.py")
    return Settings(_env_file=pw.STAGING_ENV, env="staging",
                    staging_mitschrift_pfad=str(mitschrift))


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac12_warnung_kommt_im_blocklayout_im_test_chat_an(tmp_path, lang):
    from services.notification_service import NotificationService
    from services.official_alerts.models import OfficialAlert
    from tests.tdd.test_telegram_kurzstil_trip_alert import _make_trip

    mitschrift = tmp_path / "kanal_mitschrift.jsonl"
    settings = _staging_settings(mitschrift)
    assert settings.telegram_bot_token and settings.telegram_test_chat_id, (
        "Staging-.env ohne Telegram-Bot oder Test-Chat")
    jetzt = datetime.now(timezone.utc)
    lagebericht = OfficialAlert(
        source="slf_bulletin:CH-4241", hazard="avalanche_bulletin", level=3,
        label="Lawinenstufe 3", scale="eaws", native_level=3, level_modifier="+",
        elevation_value="Waldgrenze", elevation_direction="above",
        problems=("wind_slab", "persistent_weak_layers"), time_of_day="earlier",
        valid_from=jetzt, valid_to=jetzt + timedelta(hours=24), region_label="Saastal",
        url="https://www.slf.ch/de/lawinenbulletin")
    hitze = OfficialAlert(source="vigilance", hazard="extreme_heat", level=2,
                          label="Extreme Hitze", valid_from=jetzt,
                          valid_to=jetzt + timedelta(hours=12), region_label="Var & Alpes")
    uid = f"e2e-3714-{lang}-{uuid.uuid4().hex[:6]}"
    # Empfaenger kommt aus dem Profil (recipient.for_user); erfundene Chat-ID im
    # isolierten Datenbaum der Testsitzung -- die Herkunftssperre (#1476) leitet
    # den Versand aus dem Arbeitsordner auf den Staging-Test-Chat um.
    from app.loader import get_data_dir

    profil = get_data_dir(uid)
    profil.mkdir(parents=True, exist_ok=True)
    (profil / "user.json").write_text(json.dumps({"telegram_chat_id": "900000000"}))
    trip = _make_trip("rich", send_sms=False)
    trip.name = "[TEST] #3714 Tirol & Werdenfels"
    svc = NotificationService(settings=settings, user_id=uid)
    svc._lang = lang
    svc.send_official_alert(trip=trip, notices=[(lagebericht, ["1"]), (hitze, ["Ziel"])],
                            effective_channels={"telegram"}, telegram_style="rich")

    assert mitschrift.exists(), "keine Telegram-Zustellung mitgeschrieben"
    eintraege = [json.loads(z) for z in mitschrift.read_text(encoding="utf-8").splitlines()
                 if z.strip()]
    tg = [e for e in eintraege if e["kanal"] == "telegram"]
    assert len(tg) == 1, f"genau eine Telegram-Nachricht erwartet: {tg!r}"
    text = tg[0]["text"]
    assert text.startswith("<b>"), f"Kopfzeile nicht fett -- Rückfall auf Klartext?\n{text}"
    assert html_fehler(text) is None, html_fehler(text)
    b = bloecke(text)
    assert len(b) == 2 and all(z.startswith(EINZUG) for blk in b for z in blk[1:]), text
    titel = "Quellen" if lang == "de" else "Sources"
    assert f"<blockquote expandable>{titel}\n" in text, text
    assert "https://www.slf.ch/de/lawinenbulletin" in text
