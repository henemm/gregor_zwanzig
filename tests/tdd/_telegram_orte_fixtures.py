"""Fixtures des Orte-Telegram-Validators (#3574, S4 von Epic #3090).

Ist-Texte kommen aus dem ECHTEN Renderer-Einstieg des Versands
(``compare_briefing_aufbau.compare_kanaltexte_rendern`` mit den Render-Optionen aus
``resolve_compare_render_options``), Konfiguration = das rohe Preset-JSON, das der
Renderer bekam (``display_config.placements.rows``). Wetter: die deterministische
Golden-Fixture des Ortsvergleichs (``tests/helpers/vergleichs_mail_fixture.py``),
erweitert um die Tageswerte, die sie nicht traegt, damit alle 25 Zeilen einen Wert haben.
Kein Mock()/patch().
"""
from __future__ import annotations

import copy
import dataclasses

from freezegun import freeze_time

from tests.helpers.vergleichs_mail_fixture import JETZT_UTC, ORTSNAMEN, build_result

PRESET_NAME = "Wochenende Tirol"
#: Orts-Kennung -> Name (wie ``GET /api/locations``), Folge = ``location_ids``.
ORTE = {f"golden-{i}": name for i, name in enumerate(ORTSNAMEN)}

#: Katalog-Kennungen der 25 Zeilen in der Standardfolge der Vergleichstabelle
#: (``CV2_ZEILEN``), je mit Auswertung; ``active_metrics`` im Neuformat.
ALLE_PAARE = [
    ("temperature", "max"), ("wind", "max"), ("precipitation", "sum"), ("rain_probability", "max"),
    ("thunder", "max"), ("sunshine", "sum"), ("cloud_total", "avg"), ("uv_index", "max"),
    ("visibility", "min"), ("snow_depth", "max"), ("fresh_snow", "sum"), ("temperature", "min"),
    ("gust", "max"), ("freezing_level", "min"), ("wind_direction", "avg"), ("wind_chill", "min"),
    ("wind_chill", "max"), ("cloud_low", "avg"), ("cloud_mid", "avg"), ("cloud_high", "avg"),
    ("humidity", "avg"), ("dewpoint", "avg"), ("pressure", "avg"), ("precip_type", "max"),
    ("snowfall_limit", "min"),
]
#: Zehn Zeilen in einer Folge, die nicht der Katalogfolge entspricht (Platz 8 = Zeile 2).
ZEHN = ["rain_probability", "gust", "precipitation", "temperature", "wind", "thunder",
        "cloud_total", "uv_index", "humidity", "sunshine"]
SIEBEN = ZEHN[:7]
ACHT = ZEHN[:8]
FUENF = ["cloud_total", "precipitation", "gust", "wind", "temperature"]


def zeile(mid: str, *, telegram: bool | None = True, form: str | None = None) -> dict:
    """Eine Zeile der Tabelle wie die Go-API sie speichert."""
    places = {"email": True, "sms": True, "hourly": True, "outlook": True}
    if telegram is not None:
        places["telegram"] = telegram
    z = {"metric_id": mid, "places": places}
    if form is not None:
        z["formats"] = {"telegram": form}
    return z


def preset(zeilen: list, *, aktiv: list | str | None = None, ausblick: list | None = ("morning", "evening"),
           stil: str | None = None, name: str = PRESET_NAME, extra_zeilen: list | None = None) -> dict:
    """Roh-Preset eines Orts-Vergleichs. ``zeilen``: ``mid`` oder ``(mid, form)`` oder
    ``(mid, form, telegram_an)``; ``aktiv``: Grundauswahl als Paare; ``None`` = genau die
    genannten Zeilen (je Kennung die erste Auswertung), ohne Zeilen alle 25 (nie eingestellt);
    ``"alle"`` = nie eingestellt trotz Zeilen; ``ausblick``: ``outlook_reports``."""
    rows = []
    for z in zeilen:
        mid, form, an = (z, None, True) if isinstance(z, str) else (tuple(z) + (True,))[:3]
        rows.append(zeile(mid, telegram=an, form=form))
    rows += extra_zeilen or []
    tabelle = {"version": 1, "rows": rows}
    if ausblick is not None:
        tabelle["outlook_reports"] = list(ausblick)
    dc: dict = {"placements": tabelle}
    if aktiv is None and rows:
        mids = list(dict.fromkeys(r["metric_id"] for r in rows))
        aktiv = [next(p for p in ALLE_PAARE if p[0] == m) for m in mids]
    if isinstance(aktiv, list):
        dc["active_metrics"] = [{"metric_id": m, "aggregation": a} for m, a in aktiv]
    if stil is not None:
        dc["telegram_style"] = stil
    return {"id": "gz-orte-1", "name": name, "schedule": "daily", "kind": "vergleich",
            "location_ids": list(ORTE), "display_config": dc}


def voll_result(*, mit_fehlerort: bool = False, ohne_werte: tuple[str, ...] = ()):
    """Golden-Wetter mit Werten fuer alle 25 Zeilen (``ohne_werte``: LocationResult-
    Felder, die an JEDEM Ort leer bleiben, z. B. ``("wind_direction_avg",)``)."""
    result = build_result(mit_fehlerort=mit_fehlerort)
    extra = {"wind_direction_avg": 210, "wind_chill_min": -2.0, "wind_chill_max": 3.0,
             "cloud_low_avg": 20, "cloud_mid_avg": 35, "cloud_high_avg": 10,
             "snow_depth_cm": 12.0, "snow_new_cm": 4.0}
    for feld in ohne_werte:
        extra.pop(feld, None)
    orte = [o if o.error else dataclasses.replace(o, **extra) for o in result.locations]
    return dataclasses.replace(result, locations=orte)


def rendere(roh: dict, *, lang: str = "de", report_type: str | None = None, result=None) -> tuple[str, str]:
    """(SMS-Text, Telegram-Text) des echten Versand-Einstiegs fuer dieses Preset."""
    from services.compare_briefing_aufbau import compare_kanaltexte_rendern
    from services.report_config_resolver import resolve_compare_render_options

    preset_ = copy.deepcopy(roh)
    kontext = {"opts": resolve_compare_render_options(preset_, report_type=report_type),
               "result": result or voll_result(), "preset": preset_, "name": preset_["name"]}
    with freeze_time(JETZT_UTC):
        return compare_kanaltexte_rendern(kontext, lang=lang)


def telegram(roh: dict, **kw) -> str:
    return rendere(roh, **kw)[1]
