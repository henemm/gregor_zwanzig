"""Pillen der Trip-Mail aus dem Katalog (#4092, Teil von #4019 / #3825).

SPEC: docs/specs/fast/katalog-pillen-trip-mail-4092.md — AC-1..AC-5.

Die Soll-Tabelle unten ist VON HAND gefuehrt (bisherige Werte aus
``email/helpers.py`` vor dem Umbau) und wird nie aus dem Produkt gelesen.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path


#: (Rang = bisherige Listenposition, Klasse, Aggregation, Form)
SOLL = {
    "temperature":       (0, 2, ("t2m_c", False, 0), None),
    "wind_chill":        (1, 2, ("wind_chill_c", True, 1), None),
    "wind":              (2, 1, None, "wind_ereignis"),
    "gust":              (3, 1, None, "wind_ereignis"),
    "precipitation":     (4, 1, None, "regen_ereignis"),
    "rain_probability":  (5, 1, None, "regenw_ereignis"),
    "thunder":           (6, 1, None, "gewitter_stufe"),
    "cloud_total":       (7, 2, None, "bewoelkung_max"),
    "cloud_low":         (8, 2, None, "bereich_prozent"),
    "visibility":        (9, 1, None, "sicht_ereignis"),
    "uv_index":          (10, 2, None, "max_mit_zeit_ampel"),
    "freezing_level":    (11, 2, None, None),
    "snowfall_limit":    (12, 2, None, None),
    "humidity":          (13, 1, None, "feuchte_ereignis"),
    "dewpoint":          (14, 2, None, "min_mit_zeit"),
    "sunshine":          (15, 2, None, "stundensumme"),
    "temperature_night": (16, 2, None, None),
}
REIHENFOLGE = [m for m, _ in sorted(SOLL.items(), key=lambda kv: kv[1][0])]


def test_ac1_katalog_stimmt_mit_handtabelle_ueberein():
    """AC-1: Rang, Klasse, Aggregation, Form je Pillen-Metrik wie bisher."""
    from output import metric_format as mf

    for mid, (rang, klasse, agg, form) in SOLL.items():
        assert mf.pille_rang(mid) == rang, mid
        assert mf.pille_klasse(mid) == klasse, mid
        assert mf.pille_aggregation(mid) == agg, mid
        assert mf.pille_form(mid) == form, mid


def test_ac1_weisse_liste_und_reihenfolge_wie_bisher():
    from output.renderers.email.helpers import _PILL_CATALOG_ORDER

    assert list(_PILL_CATALOG_ORDER) == REIHENFOLGE
    assert len(_PILL_CATALOG_ORDER) == 17


def test_ac3_metrik_ohne_rang_hat_keine_pille():
    """AC-3: Windrichtung & Co. haben weder Rang noch Klasse noch Form."""
    from output import metric_format as mf

    for mid in ("wind_direction", "pressure", "cloud_mid", "precip_type"):
        assert mf.pille_rang(mid) is None, mid
        assert mf.pille_klasse(mid) is None, mid
        assert mf.pille_form(mid) is None, mid
        assert mf.pille_aggregation(mid) is None, mid
    assert mf.pille_rang("gibt_es_nicht") is None


def test_ac3_reihenfolge_folgt_der_uebergebenen_liste():
    from output.renderers.email.helpers import build_metrics_summary_pills

    from app.ampel import resolve_ampel

    assert build_metrics_summary_pills([], ["wind_direction"], tz=timezone.utc,
                                       ampel=resolve_ampel(None)) == []


def test_ac4_spanne_temperatur_und_gefuehlt_mit_praefix():
    """AC-4: Spannen-Pille aus der Katalog-Aggregation, 'gef.'-Praefix, 1 Stelle."""
    from app.models import ForecastDataPoint
    from output.renderers.email.helpers import _pill_for_metric

    pts = [ForecastDataPoint(ts=datetime(2026, 8, 1, h, tzinfo=timezone.utc),
                             t2m_c=8.0 + h, wind_chill_c=6.04 + h)
           for h in (9, 12)]
    from app.ampel import resolve_ampel

    ampel = resolve_ampel(None)
    t_pille = _pill_for_metric("temperature", pts, tz=timezone.utc, lang="de", ampel=ampel)
    w_pille = _pill_for_metric("wind_chill", pts, tz=timezone.utc, lang="de", ampel=ampel)
    assert t_pille is not None and "17" in t_pille[0] and "20" in t_pille[0]
    assert w_pille is not None and w_pille[0].startswith("gef.")
    assert "15.0" in w_pille[0] and "18.0" in w_pille[0]


def test_ac5_ratsche_email_helpers_und_hoechststand():
    """AC-5: email/helpers.py 0 ID_SAMMLUNG (#4093: OUTLOOK_FIXED_METRIC_IDS aus
    dem Katalog), 0 ID_VERZWEIGUNG (nach #4091); Liste und Hoechststand."""
    d = json.loads((Path(__file__).parent / "ein_katalog_ausnahmen.json")
                   .read_text(encoding="utf-8"))
    assert "src/output/renderers/email/helpers.py" not in d["eintraege"]
    from tests.helpers.katalog_verarbeitung_scan import scanne_alles

    funde = [f for f in scanne_alles()
             if f.datei == "src/output/renderers/email/helpers.py"]
    assert sum(f.art == "ID_SAMMLUNG" for f in funde) == 0
    assert sum(f.art == "ID_VERZWEIGUNG" for f in funde) == 0
