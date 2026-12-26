"""Gleichlauf-Waechter: Handregel des Pruefers gegen das Produkt fuer den
3-Tages-Ausblick je Briefing und die Grundauswahl-Tabelle, Issue #4016 (Teil von
#3825, ADR-0127 Nr. 5).

Seit #4016 fuehrt ``.claude/hooks/_soll_aus_konfiguration.py`` die Ausblick-
Regel (Spec #3122 Nr. 6/7), die Tabelle ohne ``rows`` (#3237) und die
eingeschalteten Briefings von Hand, ohne Produktimport. Dieser Test vergleicht
Handregel und Produkt (``services.placements``, ``channel_list_resolver``,
``report_config_resolver``, ``compare_slot_scheduler``) ueber eine feste
Fall-Matrix -- echte Objekte, ohne Mock. Die Fall-ID nennt den abweichenden
Fall. Rot heisst: Produkt bewusst geaendert -> Handregel nachziehen; sonst ist
eine der beiden Seiten falsch.
"""
from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
if str(REPO / "src") not in sys.path:
    sys.path.insert(0, str(REPO / "src"))

from app.loader import load_trip_from_dict  # noqa: E402
from services.channel_list_resolver import grundauswahl  # noqa: E402
from services.compare_slot_scheduler import resolve_preset_slots  # noqa: E402
from services.placements import (  # noqa: E402
    outlook_applies, placements_aus_grundauswahl, read_placements, resolve_outlook_reports,
    resolve_rows,
)
from services.report_config_resolver import trip_enabled_reports  # noqa: E402

HOOK_PFAD = REPO / ".claude" / "hooks" / "_soll_aus_konfiguration.py"
BRIEFINGS = ("morning", "evening")


def _hook():
    spec = importlib.util.spec_from_file_location("_soll_aus_konfiguration_gleichlauf", HOOK_PFAD)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


@pytest.fixture(scope="module")
def hook():
    return _hook()


# --- Fall-Matrix ---------------------------------------------------------------

#: Trip-Grundauswahl mit Roh/Einfach/Altmodus, Briefing-eigenen Schaltern und
#: einer Elterngroesse fuer abgeleitete Groessen (Temperatur).
_TRIP_METRIKEN = [
    {"metric_id": "temperature", "enabled": True, "bucket": "primary", "order": 0},
    {"metric_id": "wind", "enabled": True, "bucket": "primary", "order": 1,
     "format_mode": "raw", "use_friendly_format": False},
    {"metric_id": "gust", "enabled": True, "bucket": "primary", "order": 2},
    {"metric_id": "precipitation", "enabled": True, "bucket": "primary", "order": 3,
     "format_mode": "simplified"},
    {"metric_id": "cloud_total", "enabled": True, "bucket": "secondary", "order": 0,
     "format_mode": "symbol"},
    {"metric_id": "wind_direction", "enabled": True, "bucket": "secondary", "order": 1,
     "morning_enabled": False},
    {"metric_id": "uv_index", "enabled": False, "bucket": "secondary", "order": 2,
     "morning_enabled": True},
    {"metric_id": "sunshine", "enabled": True, "bucket": "secondary", "order": 3,
     "evening_enabled": False},
]
_ORTE_AUSWAHL = [
    {"metric_id": "temperature", "aggregation": "max"},
    {"metric_id": "wind", "aggregation": "max"},
    {"metric_id": "temperature", "aggregation": "min"},
    {"metric_id": "sunshine", "aggregation": "sum"},
]
#: Marke ``outlook_reports``: fehlt / gesetzt / leer.
_MARKEN = {"marke_fehlt": None, "marke_morgen": ["morning"], "marke_leer": [],
           "marke_unbekannt": ["foo", "morning"]}
#: Je Briefing eigene Form derselben Groesse (Abend raw, Morgen simplified).
_METRIKEN_FORM_JE_BRIEFING = [
    {"metric_id": "wind", "enabled": True, "bucket": "primary", "order": 0,
     "format_mode": "raw", "morning_enabled": False},
    {"metric_id": "wind", "enabled": True, "bucket": "primary", "order": 0,
     "format_mode": "simplified", "evening_enabled": False},
    {"metric_id": "temperature", "enabled": True, "bucket": "primary", "order": 1},
]


def _tabelle(ausblick_an: bool) -> list[dict]:
    return [{"metric_id": m, "places": {"email": True, "outlook": ausblick_an},
             "formats": {"email": "raw"}} for m in ("wind", "temperature", "gust")]


def _placements(mit_rows, marke, ausblick_an: bool = True) -> dict | None:
    p: dict = {}
    if mit_rows == "leer":
        p["rows"] = []
    elif mit_rows:
        p["rows"] = _tabelle(ausblick_an)
    if marke is not None:
        p["outlook_reports"] = list(marke)
    return p or None


def _trip(rc, mit_rows: bool, marke, ausblick_an: bool = True) -> dict:
    dc: dict = {"metrics": copy.deepcopy(_TRIP_METRIKEN)}
    p = _placements(mit_rows, marke, ausblick_an)
    if p:
        dc["placements"] = p
    trip = {"id": "t-4016", "name": "Gleichlauf",
            "stages": [{"id": "s1", "name": "Etappe", "date": "2026-07-01", "waypoints": []}],
            "display_config": dc}
    if rc is not None:
        trip["report_config"] = rc
    return trip


def _orte(slots: dict, mit_rows: bool, marke, eingestellt: bool = True,
          ausblick_an: bool = True) -> dict:
    dc: dict = {"active_metrics": copy.deepcopy(_ORTE_AUSWAHL)} if eingestellt else {}
    p = _placements(mit_rows, marke, ausblick_an)
    if p:
        dc["placements"] = p
    return {"id": "cp-4016", "kind": "vergleich", **slots, "display_config": dc}


_TRIP_BRIEFINGS = {
    "nur_morgen": {"enabled": True, "morning_enabled": True, "evening_enabled": False},
    "nur_abend": {"enabled": True, "morning_enabled": False, "evening_enabled": True},
    "beide": {"enabled": True},
    "keins": {"enabled": False},
    "ohne_report_config": None,
}
_ORTE_BRIEFINGS = {
    "nur_morgen": {"morning_time": "07:00:00", "morning_enabled": True, "evening_enabled": False},
    "nur_abend": {"morning_time": "07:00:00", "morning_enabled": False, "evening_enabled": True},
    "beide": {"morning_time": "07:00:00", "morning_enabled": True, "evening_enabled": True},
    "keins": {"morning_time": "07:00:00", "morning_enabled": False, "evening_enabled": False},
    "schalter_fehlen": {"morning_time": "07:00:00"},
    "alt_daily_evening": {"schedule": "daily_evening"},
    "alt_daily": {"schedule": "daily"},
}


def _faelle() -> dict[str, tuple[str, dict]]:
    faelle: dict[str, tuple[str, dict]] = {}
    for bn, rc in _TRIP_BRIEFINGS.items():
        for mit_rows in (False, True):
            for mn, marke in _MARKEN.items():
                name = f"trip-{bn}-{'mit_rows' if mit_rows else 'ohne_rows'}-{mn}"
                faelle[name] = ("trip", _trip(rc, mit_rows, marke))
    faelle["trip-beide-mit_rows-ausblick_haken_aus"] = (
        "trip", _trip(_TRIP_BRIEFINGS["beide"], True, ["morning", "evening"], ausblick_an=False))
    for mn, marke in _MARKEN.items():
        faelle[f"trip-beide-rows_leer-{mn}"] = ("trip", _trip(_TRIP_BRIEFINGS["beide"], "leer", marke))
        faelle[f"orte-beide-eingestellt-rows_leer-{mn}"] = (
            "orte", _orte(_ORTE_BRIEFINGS["beide"], "leer", marke))
    for bn in ("beide", "nur_morgen"):
        form = _trip(_TRIP_BRIEFINGS[bn], False, ["morning", "evening"])
        form["display_config"]["metrics"] = copy.deepcopy(_METRIKEN_FORM_JE_BRIEFING)
        faelle[f"trip-{bn}-form_je_briefing"] = ("trip", form)
    huelle = _trip(_TRIP_BRIEFINGS["nur_morgen"], False, None)
    del huelle["display_config"]
    faelle["trip-ohne_display_config"] = ("trip", huelle)
    faelle["trip-nur_display_config"] = ("trip", {"metrics": copy.deepcopy(_TRIP_METRIKEN)})
    for bn, slots in _ORTE_BRIEFINGS.items():
        for eingestellt in (True, False):
            for mit_rows in (False, True):
                for mn, marke in _MARKEN.items():
                    name = (f"orte-{bn}-{'eingestellt' if eingestellt else 'nie_eingestellt'}-"
                            f"{'mit_rows' if mit_rows else 'ohne_rows'}-{mn}")
                    faelle[name] = ("orte", _orte(slots, mit_rows, marke, eingestellt))
    faelle["orte-beide-eingestellt-mit_rows-ausblick_haken_aus"] = (
        "orte", _orte(_ORTE_BRIEFINGS["beide"], True, ["morning", "evening"], ausblick_an=False))
    return faelle


FAELLE = _faelle()


# --- Produkt-Seite (die Regel des Versands) ------------------------------------

def _roh_placements(dc: object) -> object:
    return dc.get("placements") if isinstance(dc, dict) else getattr(dc, "placements", None)


def _produkt_ausblick(dc: object, surface: str, eingeschaltet) -> dict[str, bool]:
    stored = read_placements(_roh_placements(dc)) or read_placements(
        placements_aus_grundauswahl(dc, surface, enabled_reports=eingeschaltet))
    reports = resolve_outlook_reports(stored.outlook_reports, eingeschaltet)
    an = {}
    for briefing in BRIEFINGS:
        grund = grundauswahl(dc, surface, briefing)
        rows = resolve_rows(stored.rows, grund.ids, surface, parents=grund.parents)
        an[briefing] = outlook_applies(rows, reports, briefing)
    return an


def _produkt_trip_briefings(trip: dict):
    if "display_config" not in trip:
        return None
    return trip_enabled_reports(load_trip_from_dict(copy.deepcopy(trip)).report_config)


def _produkt_orte_briefings(preset: dict) -> tuple[str, ...]:
    slots = resolve_preset_slots(preset)
    return tuple(r for r, an in (("morning", slots.morning_enabled),
                                 ("evening", slots.evening_enabled)) if an)


def _produkt(art: str, daten: dict) -> dict[str, bool]:
    daten = copy.deepcopy(daten)
    if art == "orte":
        return _produkt_ausblick(daten.get("display_config") or {}, "compare",
                                 _produkt_orte_briefings(daten))
    if "display_config" not in daten:
        return _produkt_ausblick(daten, "trip", None)
    geladen = load_trip_from_dict(daten)
    return _produkt_ausblick(geladen.display_config, "trip",
                             trip_enabled_reports(geladen.report_config))


def _tabellen_eingabe(hook, art: str, daten: dict) -> tuple[dict, str, object]:
    """(display_config, Flaeche, eingeschaltete Briefings) -- die Tabelle, die
    der Pruefer liest (Trip: ``_trip_display_config``)."""
    daten = copy.deepcopy(daten)
    if art == "orte":
        return daten.get("display_config") or {}, "compare", _produkt_orte_briefings(daten)
    return hook._trip_display_config(daten), "trip", _produkt_trip_briefings(daten)


def _tabellen_abweichung(hand: dict, produkt: dict) -> list[str]:
    zeilen = []
    if hand.get("outlook_reports") != produkt.get("outlook_reports"):
        zeilen.append(f"outlook_reports: hand {hand.get('outlook_reports')!r} "
                      f"!= produkt {produkt.get('outlook_reports')!r}")
    h_ids = [z["metric_id"] for z in hand.get("rows", [])]
    p_ids = [z["metric_id"] for z in produkt.get("rows", [])]
    if h_ids != p_ids:
        zeilen.append(f"Zeilenfolge: hand {h_ids!r} != produkt {p_ids!r}")
    p_zeilen = {z["metric_id"]: z for z in produkt.get("rows", [])}
    for z in hand.get("rows", []):
        p = p_zeilen.get(z["metric_id"], {})
        for feld in ("places", "formats"):
            h_wert, p_wert = z.get(feld, {}), p.get(feld, {})
            for stelle in sorted(set(h_wert) | set(p_wert)):
                if h_wert.get(stelle) != p_wert.get(stelle):
                    zeilen.append(f"{z['metric_id']}.{feld}.{stelle}: hand {h_wert.get(stelle)!r} "
                                  f"!= produkt {p_wert.get(stelle)!r}")
    if hand != produkt and not zeilen:
        zeilen.append(f"Tabelle weicht ab: hand {hand!r} != produkt {produkt!r}")
    return zeilen


# --- Gleichlauf ----------------------------------------------------------------

@pytest.mark.parametrize("fall", list(FAELLE))
def test_ausblick_je_briefing_gleich_produkt(hook, fall):
    art, daten = FAELLE[fall]
    if art == "orte":
        hand = hook.orte_ausblick_briefings(copy.deepcopy(daten))
    else:
        hand = hook.trip_ausblick_briefings(copy.deepcopy(daten))[0]
    produkt = _produkt(art, daten)
    assert hand == produkt, f"{fall}: Ausblick je Briefing hand {hand!r} != produkt {produkt!r}"


@pytest.mark.parametrize("fall", list(FAELLE))
def test_eingeschaltete_briefings_gleich_produkt(hook, fall):
    art, daten = FAELLE[fall]
    if art == "orte":
        hand, produkt = hook.orte_briefings_an(copy.deepcopy(daten)), _produkt_orte_briefings(daten)
    elif "display_config" not in daten:
        pytest.skip("nur eine display_config: ohne Angabe eingeschalteter Briefings")
    else:
        hand = hook.trip_briefings_an(copy.deepcopy(daten).get("report_config"))
        produkt = _produkt_trip_briefings(daten)
    assert tuple(hand) == tuple(produkt), (
        f"{fall}: eingeschaltete Briefings hand {hand!r} != produkt {produkt!r}")


@pytest.mark.parametrize("fall", list(FAELLE))
def test_grundauswahl_tabelle_gleich_produkt(hook, fall):
    """Vorgabe-Tabelle ohne ``rows``: Haken je Stelle und Form je Stelle."""
    art, daten = FAELLE[fall]
    dc, surface, an = _tabellen_eingabe(hook, art, daten)
    hand = hook.grundauswahl_tabelle(copy.deepcopy(dc), surface, enabled_reports=an)
    produkt = placements_aus_grundauswahl(copy.deepcopy(dc), surface, enabled_reports=an)
    abw = _tabellen_abweichung(hand, produkt)
    assert not abw, f"{fall}: Grundauswahl-Tabelle weicht ab:\n " + "\n ".join(abw)


def test_fall_matrix_traegt_jeden_ausgang():
    """Vorbedingung: die Matrix kennt Ausblick nur morgens, nur abends, in
    beiden und in keinem Briefing -- sonst bewiese Gleichlauf wenig."""
    ausgaenge = {tuple(r for r in BRIEFINGS if _produkt(art, daten)[r])
                 for art, daten in FAELLE.values()}
    assert {("morning",), ("evening",), ("morning", "evening"), ()} <= ausgaenge, ausgaenge


@pytest.mark.parametrize("fall", list(FAELLE))
def test_gespeicherte_tabelle_und_marke_gleich_produkt(hook, fall):
    """Die beiden Bausteine der Handregel einzeln: ``_hat_tabelle`` (auch
    ``rows: []`` ist eine Tabelle) und ``_ausblick_marke`` (nur bekannte
    Briefings in Folge) gegen ``read_placements``."""
    art, daten = FAELLE[fall]
    dc = daten.get("display_config") if isinstance(daten.get("display_config"), dict) else daten
    stored = read_placements(_roh_placements(copy.deepcopy(dc)))
    assert hook._hat_tabelle(copy.deepcopy(dc)) == (stored is not None), (
        f"{fall}: Tabelle vorhanden hand != produkt {stored is not None}")
    if stored is not None:
        hand = hook._ausblick_marke(copy.deepcopy(dc))
        assert hand == stored.outlook_reports, (
            f"{fall}: Marke hand {hand!r} != produkt {stored.outlook_reports!r}")
