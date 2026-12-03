"""TDD RED -- Alarm-Vorschau des Ortsvergleichs nennt dieselbe Ruhezeit wie der Versand (#3720).

SPEC: docs/specs/modules/fix_3720_ruhezeit_mindestwert.md (Implementation Details 2,
AC-2/AC-3/AC-4 auf der Vorschau-Flaeche).

Echter ``render_compare_alert_preview`` gegen einen Vergleich auf Platte (isolierter
Daten-Root ueber die ``env``-Fixture, echte Nutzerkennung), kein Mock. Erwartungen
aus dem i18n-Katalog, DE und EN:

- Ruhezeit ``null`` => „hoechstens einmal in 2 Stunden“ (heute TypeError, rot)
- Ruhezeit ``0``    => kein Cooldown-Satz (heute „0 Stunden“, rot)
- Ruhezeit ``30``   => „30 Minuten“ ([Regressionsschutz], heute gruen)

Die Vorschau nutzt dieselbe Aufloesung ``effective_cooldown_minutes`` wie der Versand
(Schnittstelle festgelegt in ``tests/test_3720_ruhezeit_mail_satz.py``).
"""
from __future__ import annotations

import json

import pytest

from app.loader import get_data_dir, save_location
from app.user import SavedLocation
from i18n import t, tn
from tests.helpers.compare_briefings import write_compare_briefings
from tests.helpers.vorschau_umgebung import env  # noqa: F401  (Fixture)

PRESET_ID = "cp-3720-vorschau"
ORT = SavedLocation(id="loc-ibk", name="Innsbruck", lat=47.27, lon=11.39, elevation_m=574)
_FEHLT = object()


def _seed(user_id: str, lang: str, cooldown) -> None:
    save_location(ORT, user_id=user_id)
    preset = {
        "id": PRESET_ID, "name": "Vorschau 3720", "user_id": user_id,
        "location_ids": [ORT.id], "schedule": "daily", "profil": "ALLGEMEIN",
        "hour_from": 9, "hour_to": 16, "forecast_hours": 48,
        "empfaenger": ["a@example.invalid"], "created_at": "2026-07-01T00:00:00Z",
    }
    if cooldown is not _FEHLT:
        preset["alert_cooldown_minutes"] = cooldown
    ordner = get_data_dir(user_id)
    write_compare_briefings(ordner, [preset])
    profil = ordner / "user.json"
    daten = json.loads(profil.read_text()) if profil.exists() else {"id": user_id}
    daten["language"] = lang
    profil.write_text(json.dumps(daten))


def _vorschau(user_id: str, lang: str, cooldown) -> str:
    from services.compare_alert_preview_service import render_compare_alert_preview

    _seed(user_id, lang, cooldown)
    ergebnis = render_compare_alert_preview(PRESET_ID, user_id=user_id, body={"onsets": [{
        "location_id": ORT.id, "onset_minutes": 20, "intensity_label": "Leichter Regen",
        "source": "Radar (DWD)", "is_convective": False,
    }]})
    return ergebnis["email_plain"] + "\n" + ergebnis["email_html"]


def _satz(minuten: int, lang: str) -> str:
    dauer = (tn("alarm.dauer.stunden", minuten // 60, lang) if minuten % 60 == 0
             else tn("alarm.dauer.minuten", minuten, lang))
    return t("alarm.regen.cooldown", lang, praefix=t("alarm.radar.cooldown_praefix", lang),
             dauer=dauer)


@pytest.mark.parametrize("lang", ["de", "en"])
def test_vorschau_ruhezeit_null_nennt_zwei_stunden(env, lang):  # noqa: F811
    """Vorschau mit ``alert_cooldown_minutes: null`` => „2 Stunden“ statt TypeError."""
    text = _vorschau(env, lang, None)
    assert _satz(120, lang) in text, text[-600:]


@pytest.mark.parametrize("lang", ["de", "en"])
def test_vorschau_ruhezeit_0_ohne_cooldown_satz(env, lang):  # noqa: F811
    """Vorschau mit Altbestand 0 => kein Cooldown-Satz (weder „0“ noch „2 Stunden“)."""
    text = _vorschau(env, lang, 0)
    assert t("alarm.radar.cooldown_praefix", lang) not in text, text[-600:]
    assert _satz(120, lang) not in text


@pytest.mark.parametrize("lang", ["de", "en"])
def test_vorschau_ruhezeit_30_nennt_30_minuten(env, lang):  # noqa: F811
    """[Regressionsschutz] Vorschau mit 30 => „30 Minuten“."""
    text = _vorschau(env, lang, 30)
    assert _satz(30, lang) in text, text[-600:]


@pytest.mark.parametrize("lang", ["de", "en"])
def test_vorschau_ruhezeit_fehlt_nennt_zwei_stunden(env, lang):  # noqa: F811
    """[Regressionsschutz] Vorschau ohne Feld => „2 Stunden“."""
    text = _vorschau(env, lang, _FEHLT)
    assert _satz(120, lang) in text, text[-600:]
