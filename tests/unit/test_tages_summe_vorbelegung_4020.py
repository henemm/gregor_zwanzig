"""Issue #4020 Scheibe B1, AC-4: Python setzt die Tages-Summe-Grundauswahl, wenn der Trip das Feld nicht trägt.

Das Frontend schreibt bei „Mit Standardwerten speichern“ ``daily_summary_metrics`` nicht mehr
(``DEFAULT_DAILY_SUMMARY_METRICS`` entfällt, ADR-0127 Nr. 3). Nachweis, dass ein so gespeicherter Trip
vom Speicherort (``data/users/<user_id>/briefings/<id>.json``) geladen dieselbe Grundauswahl
Regen/Wind/Sicht/Gewitter ergibt wie vorher, für zwei Nutzer getrennt. Spec:
``docs/specs/modules/ausnahmeliste_frontend_scheibe_b1.md``.
"""
from __future__ import annotations

import json

from app.loader import load_trip
from app.metric_catalog import TAGES_SUMME_GRUNDAUSWAHL

# report_config, wie „Mit Standardwerten speichern“ sie nach B1 schreibt: alle Standardwerte, ohne Tages-Summe.
_REPORT_CONFIG_OHNE_TAGES_SUMME = {
    "enabled": True,
    "morning_enabled": True,
    "evening_enabled": True,
    "morning_time": "07:00:00",
    "evening_time": "18:00:00",
    "send_email": True,
    "send_telegram": False,
    "send_sms": False,
    "send_premium_sms": False,
    "show_stage_stats": True,
    "show_quick_take_tags": True,
    "show_metrics_summary": False,
    "show_stability": True,
    "show_highlights": True,
    "show_yesterday_comparison": True,
}


def _speichere(tmp_path, user_id: str, trip_id: str, report_config: dict) -> None:
    ordner = tmp_path / "users" / user_id / "briefings"
    ordner.mkdir(parents=True, exist_ok=True)
    (ordner / f"{trip_id}.json").write_text(
        json.dumps({"id": trip_id, "name": "T", "stages": [], "report_config": report_config}),
        encoding="utf-8",
    )


def test_trip_ohne_tages_summe_ergibt_beim_laden_die_grundauswahl(tmp_path):
    _speichere(tmp_path, "nutzer-a", "t4020", dict(_REPORT_CONFIG_OHNE_TAGES_SUMME))
    trip = load_trip("t4020", data_dir=tmp_path, user_id="nutzer-a")
    assert trip is not None
    assert trip.report_config.daily_summary_metrics == ["precipitation", "wind", "visibility", "thunder"]
    assert trip.report_config.daily_summary_metrics == list(TAGES_SUMME_GRUNDAUSWAHL)


def test_gesetzte_tages_summe_bleibt_und_nutzer_sind_getrennt(tmp_path):
    _speichere(tmp_path, "nutzer-a", "t4020", dict(_REPORT_CONFIG_OHNE_TAGES_SUMME))
    _speichere(tmp_path, "nutzer-b", "t4020", {**_REPORT_CONFIG_OHNE_TAGES_SUMME, "daily_summary_metrics": ["wind"]})
    a = load_trip("t4020", data_dir=tmp_path, user_id="nutzer-a")
    b = load_trip("t4020", data_dir=tmp_path, user_id="nutzer-b")
    assert a.report_config.daily_summary_metrics == list(TAGES_SUMME_GRUNDAUSWAHL)
    assert b.report_config.daily_summary_metrics == ["wind"]


def test_grundauswahl_ist_je_trip_eine_eigene_liste(tmp_path):
    _speichere(tmp_path, "nutzer-a", "t1", dict(_REPORT_CONFIG_OHNE_TAGES_SUMME))
    _speichere(tmp_path, "nutzer-a", "t2", dict(_REPORT_CONFIG_OHNE_TAGES_SUMME))
    t1 = load_trip("t1", data_dir=tmp_path, user_id="nutzer-a")
    t2 = load_trip("t2", data_dir=tmp_path, user_id="nutzer-a")
    t1.report_config.daily_summary_metrics.append("cape")
    assert t2.report_config.daily_summary_metrics == list(TAGES_SUMME_GRUNDAUSWAHL)
