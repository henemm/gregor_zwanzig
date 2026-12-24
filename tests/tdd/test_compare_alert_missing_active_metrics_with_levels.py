"""Issue #1971 — Fehlt `active_metrics`, waehrend `metric_alert_levels`
gesetzt ist, bleiben neu eingefuehrte Metriken still.

SPEC:    docs/specs/modules/issue_1971_legacy_preset_alarm_fallback.md
KONTEXT: docs/context/fix-1971-legacy-preset-alarm.md (Messungen M1-M8)

WORUM ES GEHT (M3):
`CompareAlertService._build_eval_config()` behandelt `metric_alert_levels`
heute als reines Entweder-Oder — entweder komplett aus dem Preset oder
komplett aus `_STANDARD_METRIC_LEVELS`. Steht im Preset ein
`metric_alert_levels`, das eine spaeter eingefuehrte Groesse (die
Beginn-Alarme aus #1468) nicht auffuehrt, UND fehlt zugleich
`display_config.active_metrics`, dann greift weder der Level-Fallback noch
der #961-Backfill (der haengt hinter `display_config is not None`). Genau
diese Groesse bekommt nie eine Regel und meldet nie.

PRUEFORT = WIRKORT. Gefahren wird die echte Kette
`CompareAlertService._build_eval_config(preset, ...)` ->
`DeviationAlertEngine.evaluate()` (Alarm; Δ-Regeln nur noch fuer die
Beginn-Groessen, #3946) bzw. `expand_per_metric_levels` (Regelmenge des
Test-Alarms). Keine handgesetzte Regel-Liste, kein `Mock()`/`patch()`
(CLAUDE.md, Kern-Schicht).

RED (neues Verhalten, schlaegt HEUTE fehl):
  - test_onset_alarm_fires_without_active_metrics_key                (AC-1)
  - test_cape_rule_survives_missing_active_metrics_with_levels_set   (AC-6, zweite Haelfte)
  - test_explicit_off_survives_standard_levels_merge                 (AC-7, Regel-Ebene)
  - test_explicit_off_wind_gust_keeps_its_field_out_of_the_supplement (AC-7, Feld-Ebene)
  - test_explicit_off_collision_free_metric_stays_silent             (AC-7, Gegenbeleg)

Der `wind_gust`-Test der Feld-Ebene bleibt auch nach einem reinen
Level-Merge rot: die nachgefuellte `wind_change`-Regel deckt dasselbe
Summary-Feld `gust_max_kmh` ab. Das ist Absicht — er bewacht, dass das
Nachfuellen den bestehenden Feld-Schutz (`claimed_fields`, alert_preset.py)
in den `display_config is None`-Zweig mitnimmt, statt die Abwahl des Nutzers
zu unterwandern.

GUARD (bestehendes Verhalten, HEUTE schon gruen, darf nicht kippen):
  - test_partial_active_metrics_only_selected_metric_fires           (AC-3)
  - test_legacy_preset_without_levels_unchanged_rule_count           (AC-4)
  - test_cape_rule_survives_missing_active_metrics                   (AC-6, erste Haelfte)

AC-2 hat bewusst KEINEN Test in dieser Datei — er ist durch den bestehenden
`test_compare_alert_metric_gating.py::test_f001a_empty_active_metrics_wind_delta_does_not_fire`
abgedeckt (Regressionsschutz #1191 F001a) und wird nur im Lauf mitgeprueft.

Pfadregel #1409: der Prueling wird RELATIV ZU DIESER DATEI aufgeloest.
"""
from __future__ import annotations

import sys
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from app.config import Settings  # noqa: E402
from app.models import SegmentWeatherSummary  # noqa: E402
from services.alert_preset import expand_per_metric_levels  # noqa: E402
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


def _regeln(config):
    """Regelmenge GENAU so gebildet wie der Test-Alarm des Vergleichs
    (`alert_test_service._vergleich_regeln`) — seit #3946 der einzige
    Verbraucher der vollen Regelmenge.

    Alle drei Argumente stammen aus der echten `_build_eval_config`-Ausgabe —
    inklusive `supplement_missing_levels` (#1971).
    """
    return expand_per_metric_levels(
        config.metric_alert_levels or {},
        display_config=config.display_config,
        supplement_missing_levels=config.supplement_missing_levels,
    )


def _namen(regeln) -> list[str]:
    return sorted(str(r.metric) for r in regeln)


def _gemeldet(config, alt: dict, neu: dict) -> set[str]:
    """Gemeldete Felder am echten Alarmweg (`DeviationAlertEngine.evaluate`)."""
    def punkt(summary: dict) -> PointWeatherData:
        return PointWeatherData(
            id="ort", name="Ort", lat=47.0, lon=12.0, timeseries=None,
            aggregated=SegmentWeatherSummary(**summary),
            fetched_at=datetime.now(timezone.utc), provider="tdd-1971")

    return {c.metric for c in DeviationAlertEngine().evaluate(
        [punkt(alt)], [punkt(neu)], config, {}).changes}


def _bewachte_felder(config) -> dict[str, float]:
    """Felder mit Schwelle aus der ergaenzten Regelmenge (Test-Alarm)."""
    return WeatherChangeDetectionService.from_alert_rules(_regeln(config))._thresholds


# ══════════════════════════════ AC-1 (RED) ═══════════════════════════════════

def test_onset_alarm_fires_without_active_metrics_key():
    """AC-1 (RED) GIVEN ein Preset OHNE `display_config.active_metrics`
    (Schluessel fehlt) und mit gesetztem `metric_alert_levels`, das die
    Beginn-Groessen nicht auffuehrt.

    WHEN der Gewitterbeginn um 2 h vorgezogen wird (17:00 -> 15:00, ueber der
    Standard-Schwelle "ab 1 h frueher").

    THEN entsteht eine `thunder_onset`-Regel UND der Sprung wird gemeldet.

    RED heute: `metric_alert_levels` gilt als Gesamtbild, der
    `_STANDARD_METRIC_LEVELS`-Fallback greift nicht, `display_config` bleibt
    `None` -> der #961-Backfill laeuft nicht -> 3 Regeln, keine Beginn-Regel,
    kein Alarm.

    Positivkontrolle im selben Lauf: der zeitgleiche Boeen-Sprung
    (20 -> 60 km/h) wird HEUTE wie NACH dem Fix gemeldet — ein leeres Ergebnis
    beweist damit einen stillen Beginn-Alarm und nicht bloss eine tote Fixture.
    """
    config = _eval_config({"metric_alert_levels": dict(LEVELS_OHNE_ONSET)})
    namen = _namen(_regeln(config))

    assert "thunder_onset" in namen, (
        "Gesetztes `metric_alert_levels` ohne Beginn-Eintrag plus fehlendes "
        "`active_metrics`: der Gewitterbeginn bekommt keine Regel. Erzeugt "
        f"wurden {len(namen)} Regeln: {namen!r}"
    )

    gemeldet = _gemeldet(
        config,
        alt={"thunder_onset_utc": _utc(17), "gust_max_kmh": 20.0},
        neu={"thunder_onset_utc": _utc(15), "gust_max_kmh": 60.0},
    )
    assert "gust_max_kmh" in gemeldet, (
        "Positivkontrolle gescheitert: der Boeen-Sprung 20 -> 60 km/h muesste "
        f"schon heute melden. Gemeldet wurde: {sorted(gemeldet)!r}"
    )
    assert "thunder_onset_utc" in gemeldet, (
        "Der Gewitterbeginn verschiebt sich um 2 h nach vorn und es entsteht "
        f"kein Alarm. Gemeldet wurde: {sorted(gemeldet)!r}"
    )


# ══════════════════════════════ AC-3 (GUARD) ═════════════════════════════════

def test_partial_active_metrics_only_selected_metric_fires():
    """AC-3 (GUARD) GIVEN eine Teil-Auswahl `active_metrics=["gust_max_kmh"]`
    (Boeen gewaehlt, Niederschlag abgewaehlt) ohne `metric_alert_levels`.

    WHEN Boeen (20 -> 60 km/h, Δ=40 > 20) und Niederschlag (2 -> 20 mm,
    Δ=18 > 10) ZEITGLEICH springen.

    THEN meldet nur der Boeen-Alarm, der Niederschlag bleibt still.

    GUARD: funktioniert heute bereits (der `else`-Zweig mit vorhandenem
    `active_metrics` wird vom Fix nicht angefasst) und darf nicht kippen —
    sonst waere der Fix zur Bevormundung geworden.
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
    `metric_alert_levels={"wind_gust": "standard"}` — die Kombination, die im
    Editor entsteht, sobald der Nutzer sowohl Metriken abwaehlt als auch eine
    Empfindlichkeitsstufe setzt.

    WHEN die Regelmenge des Test-Alarms gebildet wird bzw. alle Groessen
    zeitgleich springen.

    THEN bewacht sie GENAU EIN Summary-Feld, und nur dieses alarmiert:
    `gust_max_kmh`.

    WARUM ES DEN BESTEHENDEN AC-3-TEST NICHT DOPPELT:
    `test_partial_active_metrics_only_selected_metric_fires` setzt
    `active_metrics` OHNE `metric_alert_levels`. Dadurch greift in
    `CompareAlertService._build_eval_config` (`compare_alert.py:530-533`) der
    volle `_STANDARD_METRIC_LEVELS`-Rueckfall — alle 14 Metriken stehen dann
    schon als Schluessel in `levels`, und der #1971-Ergaenzungszweig
    (`alert_preset.py:408`) findet strukturell nichts mehr zu ergaenzen. Der
    bestehende Test kann die Regression also gar nicht ausloesen, die er
    bewachen soll — nicht weil sie unmoeglich waere, sondern weil seine
    Testdaten sie zufaellig umgehen. Erst ein PARTIELLES
    `metric_alert_levels` laesst 13 der 14 Metriken offen und macht die
    Ergaenzung ueberhaupt erreichbar.

    ZU DEN ZAHLEN 1 UND 11 (gemessen, nicht geraten):
      Ist-Verhalten          1 Feld  ['gust_max_kmh']
      bei einem Leck        11 Felder ['cape_max_jkg', 'freezing_level_m',
                                       'gust_max_kmh', 'precip_heavy_onset_utc',
                                       'precip_sum_mm', 'snow_new_sum_cm',
                                       'temp_max_c', 'temp_min_c',
                                       'thunder_level_max', 'thunder_onset_utc',
                                       'wind_max_kmh']
    Das Leck entsteht, sobald die Ergaenzung die Metrik-Auswahl nicht mehr
    beachtet. Dann ergaenzt der Standard-Satz die 13 nicht genannten
    Metriken; nur die vom expliziten `wind_gust`-Eintrag belegten Felder
    bleiben verschont. Die Abwahl des Nutzers waere damit unterwandert —
    Bevormundung, die AC-3 ausdruecklich ausschliesst.
    """
    config = _eval_config({
        "active_metrics": ["gust_max_kmh"],
        "metric_alert_levels": {"wind_gust": "standard"},
    })
    bewacht = sorted(_bewachte_felder(config))

    assert bewacht == ["gust_max_kmh"], (
        "Teil-Auswahl `active_metrics=['gust_max_kmh']` mit partiellem "
        "`metric_alert_levels={'wind_gust': 'standard'}`: die Regelmenge "
        f"bewacht {len(bewacht)} Felder statt genau eines — {bewacht!r}. Die "
        "Ergaenzung hat die Abwahl des Nutzers unterwandert (AC-3: 'die "
        "Teil-Auswahl bleibt vom Fix unberuehrt')."
    )
    assert _gemeldet(
        config,
        alt={"gust_max_kmh": 20.0, "precip_sum_mm": 0.0,
             "thunder_onset_utc": _utc(17), "precip_heavy_onset_utc": _utc(17)},
        neu={"gust_max_kmh": 60.0, "precip_sum_mm": 80.0,
             "thunder_onset_utc": _utc(13), "precip_heavy_onset_utc": _utc(13)},
    ) == {"gust_max_kmh"}


# ══════════════════════════════ AC-4 (GUARD) ═════════════════════════════════

def test_legacy_preset_without_levels_unchanged_rule_count():
    """AC-4 (GUARD) GIVEN ein Preset OHNE `active_metrics` UND OHNE
    `metric_alert_levels` — der bereits vor dem Fix funktionierende Pfad (M2).

    THEN entstehen exakt 14 Regeln, darunter beide Beginn-Groessen UND `cape`.

    GUARD: der Level-Fallback ist heute schon richtig; der Fix darf ihn weder
    verkuerzen noch verlaengern. Die Zahl 14 ist gemessen (M2), nicht geraten.
    """
    config = _eval_config(None)
    namen = _namen(_regeln(config))

    assert len(namen) == 14, (
        f"Der Level-Fallback hat sich verschoben: erwartet 14 Regeln, "
        f"erhalten {len(namen)}: {namen!r}"
    )
    for metrik in ("thunder_onset", "precipitation_heavy_onset", "cape"):
        assert metrik in namen, (
            f"`{metrik}` fehlt im Legacy-Fallback (ohne active_metrics, ohne "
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
    namen = _namen(_regeln(config))

    assert config.display_config is None, (
        "Fehlendes `active_metrics` muss weiterhin `display_config=None` "
        "ergeben — sonst greift der #961-Filter und schaltet CAPE stumm "
        f"(verworfener Loesungsweg M6). Erhalten: {config.display_config!r}"
    )
    assert "cape" in namen, (
        f"Die CAPE-Regel ist verschwunden. Erzeugt wurden: {namen!r}"
    )


def test_cape_rule_survives_missing_active_metrics_with_levels_set():
    """AC-6 (RED, zweite Haelfte) GIVEN dasselbe fehlende `active_metrics`,
    diesmal MIT gesetztem `metric_alert_levels` (ohne CAPE-Eintrag).

    THEN enthaelt die Regelmenge trotzdem eine `cape`-Regel.

    RED heute: das gesetzte `metric_alert_levels` verdraengt den Standard-Satz
    vollstaendig -> nur die 3 dort genannten Groessen bekommen eine Regel,
    CAPE ist still. Die Spec verlangt CAPE ausdruecklich "sowohl mit als auch
    ohne gesetztes `metric_alert_levels`".
    """
    config = _eval_config({"metric_alert_levels": dict(LEVELS_OHNE_ONSET)})
    namen = _namen(_regeln(config))

    assert "cape" in namen, (
        "Bei gesetztem `metric_alert_levels` ohne `active_metrics` verschwindet "
        f"die CAPE-Regel. Erzeugt wurden {len(namen)} Regeln: {namen!r}"
    )


# ══════════════════════════════ AC-7 (RED) ═══════════════════════════════════

def test_explicit_off_survives_standard_levels_merge():
    """AC-7 (RED) GIVEN ein Preset ohne `active_metrics`, dessen
    `metric_alert_levels` `wind_gust` ausdruecklich auf `"off"` setzt und
    `precipitation_sum` auf `"standard"`.

    THEN entstehen 12 Regeln: der Standard-Satz ergaenzt die fehlenden
    Groessen (Beginn-Groessen, CAPE), `wind_gust` bleibt aber ABGEWAEHLT.

    RED heute: es entsteht genau 1 Regel (`precipitation_sum`) — die
    Ergaenzung gibt es noch nicht. Der Test sichert zugleich die Rangfolge ab:
    wuerde spaeter jemand den Standard-Satz die expliziten Eintraege
    ueberschreiben lassen, kaeme `wind_gust` zurueck und der Test wird rot.

    ZUR ZAHL 12 (Phase 5, Team-Lead-Vorgabe M9): Die Spec-Tabelle nannte 13 —
    gemessen am spaeter VERWORFENEN Dict-Merge in `_build_eval_config`, der
    ergaenzte und explizite Eintraege ununterscheidbar macht. Der umgesetzte
    Weg ergaenzt in `expand_per_metric_levels` und nimmt dabei den bestehenden
    Feld-Schutz (`claimed_fields`) mit: `precipitation_change` belegt allein
    `precip_sum_mm`, das der explizite `precipitation_sum`-Eintrag bereits
    beansprucht — die Regel entfaellt deshalb komplett (dieselbe Regel wie im
    `display_config`-Zweig, `alert_preset.py:379-380`). Ohne diesen Schutz
    ueberschriebe die ergaenzte `standard`-Schwelle (7 mm) eine bewusst
    gesetzte `entspannt`-Schwelle (20 mm) auf demselben Feld — genau das
    verbietet `test_issue_1170_compare_alert_config.py::
    test_ac5_stored_entspannt_level_makes_alert_less_sensitive`.
    """
    config = _eval_config({"metric_alert_levels": {
        "wind_gust": "off", "precipitation_sum": "standard",
    }})
    namen = _namen(_regeln(config))

    assert "wind_gust" not in namen, (
        "Die ausdrueckliche Abwahl `wind_gust: 'off'` wurde vom Standard-Satz "
        f"ueberschrieben — Bevormundung. Erzeugt wurden: {namen!r}"
    )
    for metrik in ("thunder_onset", "precipitation_heavy_onset", "cape"):
        assert metrik in namen, (
            f"`{metrik}` wurde nicht ergaenzt. Erzeugt wurden "
            f"{len(namen)} Regeln: {namen!r}"
        )
    assert "precipitation_change" not in namen, (
        "`precipitation_change` wurde ergaenzt, obwohl sein einziges Feld "
        "`precip_sum_mm` bereits vom expliziten `precipitation_sum`-Eintrag "
        "belegt ist — die ergaenzte Standard-Schwelle wuerde die bewusst "
        f"gesetzte ueberschreiben (#1170 AC-5). Erzeugt wurden: {namen!r}"
    )
    assert len(namen) == 12, (
        f"Erwartet 12 Regeln (14 Standard-Groessen minus das abgewaehlte "
        f"`wind_gust` minus das feld-belegte `precipitation_change`), "
        f"erhalten {len(namen)}: {namen!r}"
    )


def test_explicit_off_wind_gust_keeps_its_field_out_of_the_supplement():
    """AC-7 (Feld-Ebene) GIVEN ein Preset ohne `active_metrics` mit
    `metric_alert_levels = {wind_gust: "off", precipitation_sum: "standard"}`.

    THEN bewacht die ergaenzte Regelmenge die Nullgradgrenze (400 m), aber
    NICHT `gust_max_kmh`: die nachgefuellte `wind_change`-Regel deckt laut
    `_ALERT_DELTA_METRIC_TO_FIELDS` dasselbe Feld ab und stellte es ohne den
    Feld-Schutz (`claimed_fields`/`suppressed_fields`) mit 25.0 wieder scharf —
    die Abwahl waere unterwandert, obwohl die Regelmenge (Test darueber)
    richtig aussieht.

    Umgestellt mit #3946: der Alarm fuer Boeen und Nullgradgrenze folgt der
    Ampel, nicht mehr dieser Regelmenge; sie speist nur noch den Test-Alarm.
    """
    felder = _bewachte_felder(_eval_config({"metric_alert_levels": {
        "wind_gust": "off", "precipitation_sum": "standard",
    }}))
    assert felder.get("freezing_level_m") == 400.0, felder
    assert felder.get("wind_max_kmh") == 25.0, felder
    assert "gust_max_kmh" not in felder, felder


def test_explicit_off_collision_free_metric_stays_silent():
    """AC-7 (kollisionsfreier Gegenbeleg): `fresh_snow` haengt allein an
    `snow_new_sum_cm`. Ist nur der Test oben rot, liegt es ausschliesslich an
    der Feld-Kollision `wind_change` ⊃ `gust_max_kmh`."""
    felder = _bewachte_felder(_eval_config({"metric_alert_levels": {
        "fresh_snow": "off", "precipitation_sum": "standard",
    }}))
    assert felder.get("freezing_level_m") == 400.0, felder
    assert "snow_new_sum_cm" not in felder, felder
