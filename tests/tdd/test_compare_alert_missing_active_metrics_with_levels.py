"""Issue #1971 — Fehlt `active_metrics` im Orts-Vergleich, darf keine Groesse
still bleiben, auch nicht bei gespeichertem `metric_alert_levels`.

SPEC:    docs/specs/modules/issue_1971_legacy_preset_alarm_fallback.md
KONTEXT: docs/context/fix-1971-legacy-preset-alarm.md (Messungen M1-M8)

STAND SEIT #3960: `metric_alert_levels` (die alten Stufen) ist nur noch
gespeichert. Welche Groessen melden, folgt aus der Auswahl (`active_metrics`)
und „Alarm ab"; der Test-Alarm bildet seine Regelmenge immer aus dem
Standard-Satz. Die frueheren AC-7-Tests („`off` schaltet ab") sind deshalb in
ihr Gegenteil umgestellt; der Feld-Schutz (`claimed_fields`) selbst bleibt in
`test_bug_alert_metric_lifecycle_matrix.py` (F001/F004) bewacht.

PRUEFORT = WIRKORT. Gefahren wird die echte Kette
`CompareAlertService._build_eval_config(preset, ...)` ->
`DeviationAlertEngine.evaluate()` (Alarm) bzw.
`alert_test_service._vergleich_regeln` (Regelmenge des Test-Alarms). Keine
handgesetzte Regel-Liste, kein `Mock()`/`patch()` (CLAUDE.md, Kern-Schicht).

AC-2 hat bewusst KEINEN Test in dieser Datei — er ist durch den bestehenden
`test_compare_alert_metric_gating.py::test_f001a_empty_active_metrics_wind_delta_does_not_fire`
abgedeckt (Regressionsschutz #1191 F001a) und wird nur im Lauf mitgeprueft.

Pfadregel #1409: der Prueling wird RELATIV ZU DIESER DATEI aufgeloest.
"""
from __future__ import annotations

import sys
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from app.config import Settings  # noqa: E402
from app.models import SegmentWeatherSummary  # noqa: E402
from services.alert_test_service import _vergleich_regeln  # noqa: E402
from services.compare_alert import CompareAlertService  # noqa: E402
from services.deviation_alert_engine import DeviationAlertEngine  # noqa: E402
from services.point_weather import PointWeatherData  # noqa: E402
from services.weather_change_detection import WeatherChangeDetectionService  # noqa: E402

TAG = date(2026, 8, 20)

# Die drei Groessen, die ein Nutzer im Alarme-Reiter typischerweise angefasst
# hat, BEVOR es die Beginn-Groessen ueberhaupt gab (#1468).
LEVELS_OHNE_ONSET = {
    "wind_gust": "standard",
    "precipitation_sum": "standard",
    "thunder_level": "standard",
}


def _utc(stunde: int) -> datetime:
    return datetime(TAG.year, TAG.month, TAG.day, stunde, 0)


def _preset(display_config: dict | None) -> dict:
    """Ein Vergleichs-Preset, wie es unter `briefings/<id>.json` liegt.

    `location_ids` bleibt leer: `_build_eval_config` leitet daraus nur die
    Zeitzone ab (UTC-Rueckfall, protokolliert) — fuer die Metrik-Auswahl,
    um die es hier geht, ist sie ohne Belang.
    """
    preset: dict = {
        "id": "cp-1971", "name": "cp-1971", "user_id": "tdd-1971",
        "location_ids": [], "schedule": "daily", "hour_from": 9, "hour_to": 16,
        "empfaenger": ["gregor-test@henemm.com"],
    }
    if display_config is not None:
        preset["display_config"] = display_config
    return preset


def _eval_config(display_config: dict | None):
    """Echte `_build_eval_config`-Auswertung — die Naht, an der der Fix wirkt."""
    service = CompareAlertService(
        settings=Settings(smtp_host="dummy.invalid", smtp_user="dummy",
                          smtp_pass="dummy", mail_to="dummy@example.com"),
        user_id="tdd-1971",
    )
    return service._build_eval_config(_preset(display_config), 120, {})


def _regel_namen(display_config: dict | None) -> list[str]:
    return sorted(str(r.metric) for r in _vergleich_regeln(_preset(display_config)))


def _gemeldet(config, alt: dict, neu: dict) -> set[str]:
    """Gemeldete Felder am echten Alarmweg (`DeviationAlertEngine.evaluate`)."""
    def punkt(summary: dict) -> PointWeatherData:
        return PointWeatherData(
            id="ort", name="Ort", lat=47.0, lon=12.0, timeseries=None,
            aggregated=SegmentWeatherSummary(**summary),
            fetched_at=datetime.now(timezone.utc), provider="tdd-1971")

    return {c.metric for c in DeviationAlertEngine().evaluate(
        [punkt(alt)], [punkt(neu)], config, {}).changes}


def _bewachte_felder(display_config: dict | None) -> dict[str, float]:
    """Felder mit Schwelle aus der Regelmenge des Test-Alarms."""
    return WeatherChangeDetectionService.from_alert_rules(
        _vergleich_regeln(_preset(display_config)))._thresholds


# ══════════════════════════════ AC-1 ═════════════════════════════════════════

def test_onset_alarm_fires_without_active_metrics_key():
    """AC-1 GIVEN ein Preset OHNE `display_config.active_metrics` (Schluessel
    fehlt) und mit gesetztem `metric_alert_levels`, das die Beginn-Groessen
    nicht auffuehrt.

    WHEN der Gewitterbeginn um 2 h vorgezogen wird (17:00 -> 15:00, ueber der
    Standard-Schwelle "ab 1 h frueher").

    THEN entsteht eine `thunder_onset`-Regel UND der Sprung wird gemeldet.

    Positivkontrolle im selben Lauf: der zeitgleiche Boeen-Sprung
    (20 -> 60 km/h) wird gemeldet — ein leeres Ergebnis beweist damit einen
    stillen Beginn-Alarm und nicht bloss eine tote Fixture.
    """
    dc = {"metric_alert_levels": dict(LEVELS_OHNE_ONSET)}
    namen = _regel_namen(dc)

    assert "thunder_onset" in namen, (
        "Gesetztes `metric_alert_levels` ohne Beginn-Eintrag plus fehlendes "
        "`active_metrics`: der Gewitterbeginn bekommt keine Regel. Erzeugt "
        f"wurden {len(namen)} Regeln: {namen!r}"
    )

    gemeldet = _gemeldet(
        _eval_config(dc),
        alt={"thunder_onset_utc": _utc(17), "gust_max_kmh": 20.0},
        neu={"thunder_onset_utc": _utc(15), "gust_max_kmh": 60.0},
    )
    assert "gust_max_kmh" in gemeldet, (
        "Positivkontrolle gescheitert: der Boeen-Sprung 20 -> 60 km/h muesste "
        f"melden. Gemeldet wurde: {sorted(gemeldet)!r}"
    )
    assert "thunder_onset_utc" in gemeldet, (
        "Der Gewitterbeginn verschiebt sich um 2 h nach vorn und es entsteht "
        f"kein Alarm. Gemeldet wurde: {sorted(gemeldet)!r}"
    )


# ══════════════════════════════ AC-3 (GUARD) ═════════════════════════════════

def test_partial_active_metrics_only_selected_metric_fires():
    """AC-3 (GUARD) GIVEN eine Teil-Auswahl `active_metrics=["gust_max_kmh"]`
    (Boeen gewaehlt, Niederschlag abgewaehlt) ohne `metric_alert_levels`.

    WHEN Boeen (20 -> 60 km/h) und Niederschlag (2 -> 20 mm) ZEITGLEICH springen.

    THEN meldet nur der Boeen-Alarm, der Niederschlag bleibt still.
    """
    config = _eval_config({"active_metrics": ["gust_max_kmh"]})
    gemeldet = _gemeldet(
        config,
        alt={"gust_max_kmh": 20.0, "precip_sum_mm": 2.0},
        neu={"gust_max_kmh": 60.0, "precip_sum_mm": 20.0},
    )
    assert "gust_max_kmh" in gemeldet, (
        "Die im Editor GEWAEHLTE Boeen-Metrik meldet nicht — erwartet wurde "
        f"ein Alarm bei Δ=40. Gemeldet wurde: {sorted(gemeldet)!r}"
    )
    assert "precip_sum_mm" not in gemeldet, (
        "Die im Editor ABGEWAEHLTE Niederschlags-Metrik meldet trotzdem "
        f"(Δ=18). Gemeldet wurde: {sorted(gemeldet)!r}"
    )


def test_partial_active_metrics_with_partial_levels_keeps_single_watched_field():
    """AC-3 (GUARD, Feld-Ebene) GIVEN eine Teil-Auswahl
    `active_metrics=["gust_max_kmh"]` UND ZEITGLEICH ein partielles
    `metric_alert_levels={"wind_gust": "standard"}`.

    WHEN die Regelmenge des Test-Alarms gebildet wird bzw. alle Groessen
    zeitgleich springen.

    THEN bewacht sie GENAU EIN Summary-Feld, und nur dieses alarmiert:
    `gust_max_kmh`. Beachtete die Ergaenzung die Metrik-Auswahl nicht, waeren es
    elf Felder (gemessen) — die Abwahl des Nutzers waere unterwandert.
    """
    dc = {
        "active_metrics": ["gust_max_kmh"],
        "metric_alert_levels": {"wind_gust": "standard"},
    }
    bewacht = sorted(_bewachte_felder(dc))

    assert bewacht == ["gust_max_kmh"], (
        "Teil-Auswahl `active_metrics=['gust_max_kmh']` mit partiellem "
        "`metric_alert_levels={'wind_gust': 'standard'}`: die Regelmenge "
        f"bewacht {len(bewacht)} Felder statt genau eines — {bewacht!r}."
    )
    assert _gemeldet(
        _eval_config(dc),
        alt={"gust_max_kmh": 20.0, "precip_sum_mm": 0.0,
             "thunder_onset_utc": _utc(17), "precip_heavy_onset_utc": _utc(17)},
        neu={"gust_max_kmh": 60.0, "precip_sum_mm": 80.0,
             "thunder_onset_utc": _utc(13), "precip_heavy_onset_utc": _utc(13)},
    ) == {"gust_max_kmh"}


# ══════════════════════════════ AC-4 (GUARD) ═════════════════════════════════

def test_legacy_preset_without_levels_unchanged_rule_count():
    """AC-4 (GUARD) GIVEN ein Preset OHNE `active_metrics` UND OHNE
    `metric_alert_levels` (M2).

    THEN entstehen exakt 14 Regeln, darunter beide Beginn-Groessen UND `cape`.
    Die Zahl 14 ist gemessen (M2), nicht geraten.
    """
    namen = _regel_namen(None)

    assert len(namen) == 14, (
        f"Der Standard-Satz hat sich verschoben: erwartet 14 Regeln, "
        f"erhalten {len(namen)}: {namen!r}"
    )
    for metrik in ("thunder_onset", "precipitation_heavy_onset", "cape"):
        assert metrik in namen, (
            f"`{metrik}` fehlt im Standard-Satz (ohne active_metrics, ohne "
            f"metric_alert_levels). Erzeugt wurden: {namen!r}"
        )


# ══════════════════════════════ AC-6 ═════════════════════════════════════════

def test_cape_rule_survives_missing_active_metrics():
    """AC-6 (GUARD) GIVEN `active_metrics` ausdruecklich als `None` gesetzt
    (Schluessel vorhanden, Wert leer — die zweite von der Spec genannte Form)
    und kein `metric_alert_levels`.

    THEN bleibt eine `cape`-Regel bestehen.

    GUARD gegen den VERWORFENEN Loesungsweg: haette der Fix im `None`-Fall ein
    voll-aktiviertes `display_config` erzeugt, griffe der #961-Filter, und
    `is_alert_metric_active()` fuehrt CAPE seit #1585 (`selectable=False`) NIE
    als aktiv -> 14 Regeln wuerden zu 13, CAPE waere still (M6).
    """
    config = _eval_config({"active_metrics": None})
    namen = _regel_namen({"active_metrics": None})

    assert config.display_config is None, (
        "Fehlendes `active_metrics` muss weiterhin `display_config=None` "
        "ergeben — sonst greift der #961-Filter und schaltet CAPE stumm "
        f"(verworfener Loesungsweg M6). Erhalten: {config.display_config!r}"
    )
    assert "cape" in namen, (
        f"Die CAPE-Regel ist verschwunden. Erzeugt wurden: {namen!r}"
    )


def test_cape_rule_survives_missing_active_metrics_with_levels_set():
    """AC-6 (zweite Haelfte) GIVEN dasselbe fehlende `active_metrics`, diesmal
    MIT gesetztem `metric_alert_levels` (ohne CAPE-Eintrag).

    THEN enthaelt die Regelmenge trotzdem eine `cape`-Regel.
    """
    namen = _regel_namen({"metric_alert_levels": dict(LEVELS_OHNE_ONSET)})

    assert "cape" in namen, (
        "Bei gesetztem `metric_alert_levels` ohne `active_metrics` verschwindet "
        f"die CAPE-Regel. Erzeugt wurden {len(namen)} Regeln: {namen!r}"
    )


# ═══════════ AC-7, abgeloest durch #3960: alte Stufen wirken nicht ═══════════

@pytest.mark.parametrize("levels", [
    {"wind_gust": "off", "precipitation_sum": "standard"},
    {"fresh_snow": "off", "precipitation_sum": "entspannt"},
])
def test_alte_stufen_aendern_regelmenge_und_felder_nicht(levels):
    """GIVEN ein Preset ohne `active_metrics` mit alten Stufen (auch `off`)
    THEN entstehen dieselben 14 Regeln mit denselben Schwellen je Feld wie ohne
    Stufen. Abgewaehlt wird ueber die Auswahl bzw. „Alarm ab: Nie“."""
    dc = {"metric_alert_levels": levels}
    assert _regel_namen(dc) == _regel_namen(None)
    felder = _bewachte_felder(dc)
    assert felder == _bewachte_felder(None)
    assert {"gust_max_kmh", "snow_new_sum_cm", "wind_max_kmh"} <= set(felder), felder
    assert felder["freezing_level_m"] == 400.0, felder
