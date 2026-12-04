"""Live-Schicht (nur ``/e2e-verify``): Alarm-Telegram im neuen Layout auf STAGING (#3713, AC-14).

SPEC: docs/specs/modules/feat_3713_alarm_telegram_zeilen.md (AC-14, mit AC-11)

Marker ``live`` + ``staging``: laeuft NICHT im Kern-Testlauf und NICHT lokal
(Opt-in ``GZ_STAGING_E2E=1``, Vorbild ``tests/e2e/test_push_eingang_befehle_staging.py``).

Ablauf Aenderungs-Alarm (echter Versandweg, kein Mock): Wegwerf-Nutzer auf Staging
registrieren, Konto wie der Pruefkonto-Seed einrichten (Tarif, Sprache, Telegram mit
erfundener Chat-ID -- Staging leitet auf den Test-Chat um), Trip mit Alarm-Kanal
Telegram anlegen, Test-Alarm ``POST /api/briefings/{id}/test-alert?kind=route``
(#3441) ausloesen, danach die Staging-Mitschrift (``staging_mitschrift.py``) lesen und
NUR die Telegram-Eintraege dieses Nutzers ab Ausloesezeit pruefen. Aufraeumen im
``finally`` (Trip, Nutzer). Werkzeuge: ``.claude/tools/staging_kanal_pruefen.py``
(Konto-Einrichtung, Mitschrift-Leser, Aufraeumen) -- dieselben Wege wie die
Kanalpruefung #3571/#3573.

Rueckfall auf Klartext erkennbar: der 400-Notweg des Senders schreibt den Text OHNE
Tags in die Mitschrift (``telegram._send_fallback_without_parse_mode``). Steht dort
``<blockquote expandable>`` und ``<b>``, hat Telegram das HTML angenommen.

Selftest-Exit 0 (zweiter Teil von AC-14) prueft der Deploy-Schritt selbst.
"""
from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from tests.tdd._3713_alarm_fixture import (
    EINZUG, block, ereignis_paare, klartext, sichtbare_zeilen,
)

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


def _werkzeug():
    if str(TOOLS) not in sys.path:
        sys.path.insert(0, str(TOOLS))
    import staging_kanal_pruefen as kp  # noqa: E402

    return kp


def _core_secret(pw, env: dict) -> str:
    """Staging-Secret bevorzugt aus der Staging-.env (conftest setzt ein Test-Secret in os.environ)."""
    try:
        for z in Path(pw.STAGING_ENV).read_text().splitlines():
            if "=" in z and not z.lstrip().startswith("#"):
                k, v = z.split("=", 1)
                if k.strip() == "GZ_CORE_SHARED_SECRET" and v.strip().strip("'\""):
                    return v.strip().strip("'\"")
    except OSError:
        pass
    return env["GZ_CORE_SHARED_SECRET"]


def _api_und_leser(kp):
    pw = kp._lade_modul("_gz_staging_befehl_pruefen", "staging_befehl_pruefen.py")
    env = pw._lade_env()
    fehlend = [k for k in kp.PFLICHT if not env.get(k)]
    if fehlend:
        pytest.fail(f"Staging-Zugangsdaten fehlen: {', '.join(fehlend)}")
    kp.pruefe_kein_live_versand(env)
    sitzung = kp._mail_werkzeug().SitzungsTransport()
    api = kp._kanal_api_klasse()(
        env.get("GZ_STAGING_BASE_URL", kp.STANDARD_BASIS), env.get("GZ_STAGING_CORE_URL", ""),
        _core_secret(pw, env), sitzung,
        helfer_transport=pw.http_transport(),
        helfer_zugang=(env["GZ_AUTH_USER"], env["GZ_AUTH_PASS"]),
        intern_url=env.get("GZ_STAGING_INTERN_URL", kp.STANDARD_INTERN))
    return api, kp.mitschrift_leser_aus_env(env), pw.baue_tag()


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac14_aenderungs_alarm_kommt_im_neuen_layout_an(lang):
    kp = _werkzeug()
    api, lies_mitschrift, tag = _api_und_leser(kp)
    angelegt: dict[str, list] = {"trips": [], "orte": [], "presets": []}
    try:
        uid = api.registriere(f"gregor-test+{tag}@henemm.com")
        kp.richte_konto_ein(api, [kp.TELEGRAM], tag=tag, lang=lang)
        heute = datetime.now(ZoneInfo("Europe/Vienna")).date()
        trip = kp.baue_trip(tag, heute, "rich")
        trip["alert_channels"] = {"email": False, "telegram": True, "sms": False,
                                  "premium_sms": False}
        api.lege_trip_an(trip)
        angelegt["trips"].append(trip["id"])

        seit = datetime.now(timezone.utc)
        antwort = api.sende_testalarm("route", trip["id"])
        assert "telegram" in (antwort.get("sent_channels") or []), (
            f"Test-Alarm hat Telegram nicht zugestellt: {antwort!r}")

        eintraege = kp.eigene_eintraege(lies_mitschrift(), "telegram", uid, seit)
        assert eintraege, "kein Telegram-Eintrag dieses Nutzers in der Staging-Mitschrift"
        text = eintraege[-1]["text"]

        # Telegram hat das HTML angenommen (kein Klartext-Notweg).
        assert text.startswith("[TEST] <b>") or text.startswith("<b>"), (
            f"Kopfzeile nicht fett -- Rückfall auf Klartext?\n{text}")
        b = block(text)
        assert b.strip(), "aufklappbarer Block leer"
        # Neues Layout: Ereignis-Zweizeiler mit Einzug, kursive Stand-Zeile am Ende.
        paare = ereignis_paare(text)
        assert paare and all(z2.startswith(EINZUG) for _, z2 in paare)
        assert sichtbare_zeilen(text)[-1].startswith("<i>"), f"Stand-Zeile nicht kursiv:\n{text}"
        assert trip["name"] in klartext(text)
    finally:
        assert kp._raeume_auf(api, angelegt, None) == 0, "Aufräumen auf Staging fehlgeschlagen"


def test_ac14_radar_alarm_kommt_im_neuen_layout_an():
    """Radar-Teil von AC-14 -- bewusst uebersprungen (Adversary-Befund F004).

    Gepruefte Wege auf Staging (Stand 04.12.2026), keiner stellt einen
    Radar-/Onset-Alarm deterministisch als Telegram an das Pruefkonto zu:

    * ``POST /api/briefings/{id}/test-alert?kind=route|vergleich`` (#3441,
      ``alert_test_service``): baut nur einen Aenderungs-Alarm.
    * ``POST /api/debug/trigger-radar-alert`` (``api/routers/debug.py``): baut
      eine Onset-Nachricht, sendet aber nur die Mail
      (``send_radar_alert_email`` an das Test-Postfach).
    * ``POST /api/scheduler/radar-alert-checks`` bzw.
      ``compare-radar-alert-checks``: echte Radar-Abfrage -- loest nur bei
      tatsaechlich einsetzendem Regen aus, also nicht reproduzierbar.
    * ``/api/trips/{id}/alert-preview`` und ``/api/briefings/{id}/alert-preview``:
      liefern den Telegram-Text, versenden ihn aber nicht (kein Nachweis, dass
      Telegram das HTML annimmt).

    Der Radar-Zweig ist in der Kern-Schicht vollstaendig abgedeckt
    (``tests/tdd/test_3713_alarm_telegram_radar.py``). Fuer den Live-Beleg fehlt
    ein Staging-Ausloeser mit Telegram; ein neuer Endpoint gehoert nicht in
    diese Scheibe (Folge-Issue, in der Spec vermerkt)."""
    pytest.skip("kein deterministischer Staging-Ausloeser fuer Radar-Telegram: "
                "Test-Alarm nur Aenderung, Debug-Route nur Mail, Scheduler nur bei "
                "echtem Regen, Vorschau ohne Versand -- siehe Docstring (F004)")
