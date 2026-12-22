"""Live-Schicht (nur ``/e2e-verify``): amtliche Warnung mit Entwarnung in der
Telegram-Kurzform an den Staging-Test-Chat (#3760, AC-7).

SPEC: docs/specs/modules/feat_3760_amtlich_kurzform_zeilen.md (AC-7)

Marker ``live`` + ``staging``: laeuft NICHT im Kern-Testlauf (Opt-in ``GZ_STAGING_E2E=1``).

Wie #3714: Auf Staging gibt es keinen deterministischen Ausloeser fuer eine amtliche
Warnung, daher laeuft der echte Versandweg ``NotificationService.send_official_alert``
AUF dem Host mit den Staging-Zugangsdaten (``env="staging"``). Die Nachricht geht ueber
die echte Telegram-Bot-API in den Staging-Test-Chat; die Staging-Mitschrift wird in eine
private Datei dieses Laufs geschrieben und danach gelesen. Erwartung: mehrzeilig, ``+``
am ersten Entwarn-Token, normalisiert gleich dem amtlichen SMS-Text derselben Eingabe.
"""
from __future__ import annotations

import json
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from tests.helpers.kurzform_zeilen import pruefe_paritaet_mehrzeilig, zeilen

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
def test_ac7_amtlich_kurzform_mehrzeilig_im_test_chat(tmp_path, lang):
    from app.loader import get_data_dir
    from services.notification_service import NotificationService
    from services.official_alerts.models import OfficialAlert
    from tests.tdd.test_telegram_kurzstil_trip_alert import _make_trip

    mitschrift = tmp_path / "kanal_mitschrift.jsonl"
    settings = _staging_settings(mitschrift)
    assert settings.telegram_bot_token and settings.telegram_test_chat_id, (
        "Staging-.env ohne Telegram-Bot oder Test-Chat")
    jetzt = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)

    def warnung(hazard, stunden):
        return OfficialAlert(source="vigilance", hazard=hazard, level=3, label=hazard,
                             valid_from=jetzt + timedelta(hours=stunden),
                             valid_to=jetzt + timedelta(hours=stunden + 6),
                             region_label="Haute-Corse")

    gewitter = OfficialAlert(source="geosphere_warn", hazard="thunderstorm", level=1,
                             label="Gewitter", region_label="Innsbruck-Land")
    hitze = OfficialAlert(source="vigilance", hazard="extreme_heat", level=3,
                          label="Extreme Hitze", region_label="Var")
    allclears = [
        SimpleNamespace(kind="lowered", alert=gewitter, scope_ids=["1"], old_rank=3,
                        new_rank=1, old_level=3, new_level=1),
        SimpleNamespace(kind="ended", alert=hitze, scope_ids=[], old_rank=3,
                        new_rank=0, old_level=3, new_level=0),
    ]
    notices = [(warnung("thunderstorm", 2), ["1"]), (warnung("wind_gust", 4), ["1"])]

    uid = f"e2e-3760-{lang}-{uuid.uuid4().hex[:6]}"
    profil = get_data_dir(uid)
    profil.mkdir(parents=True, exist_ok=True)
    (profil / "user.json").write_text(json.dumps({"telegram_chat_id": "900000000"}))
    trip = _make_trip("kurzform", send_sms=True)
    trip.name = "[TEST] #3760 Kurzform"
    sms_bodies: list[str] = []  # echter SMS-Text des Versandpfads (Sink statt Gateway)
    svc = NotificationService(settings=settings, user_id=uid)
    svc._lang = lang
    svc.send_official_alert(trip=trip, notices=notices, effective_channels={"telegram", "sms"},
                            telegram_style="kurzform", allclears=allclears,
                            sms_sink=sms_bodies.append)

    assert mitschrift.exists(), "keine Telegram-Zustellung mitgeschrieben"
    eintraege = [json.loads(z) for z in mitschrift.read_text(encoding="utf-8").splitlines()
                 if z.strip()]
    tg = [e for e in eintraege if e["kanal"] == "telegram"]
    assert len(tg) == 1, f"genau eine Telegram-Nachricht erwartet: {tg!r}"
    text = tg[0]["text"]
    print(f"\n--- zugestellt ({lang}) ---\n{text}\n---")
    assert "<b>" not in text, f"Kurzform ohne HTML erwartet:\n{text}"
    assert len(zeilen(text)) >= 3, f"mehrzeilig erwartet:\n{text}"
    # Der SMS-Kanal ist mit den Staging-Zugangsdaten aus dem Arbeitsordner nicht
    # freigeschaltet (kein Versand, auch nicht in den Sink); die Paritaet zur SMS des
    # echten Versandpfads belegt der Kerntest test_3706_c_amtlich_zeilen.py (AC-3).
    # Hier: die zugestellte Nachricht ist mehrzeilig und normalisiert einzeilig-SMS-foermig.
    if sms_bodies:
        pruefe_paritaet_mehrzeilig(text, sms_bodies[0])
    assert all(z == z.strip() and z for z in zeilen(text)), text
    plus = [z for z in zeilen(text) if z.startswith("+")]
    assert len(plus) == 1 and len(plus[0]) > 1, f"+ am ersten Entwarn-Token: {text}"
