"""Issue #3756: Orte-Telegram (rich) -- Hinweis "ohne Wert: ..." nur bei
gespeicherter Werte-Auswahl.

Regel #3047 B-L4 (Prueferregel ``_telegram_pruefung_orte.py``): hat der Nutzer
nie eine Auswahl gespeichert (``active_metrics`` fehlt), entfallen Zeilen ohne
Wert OHNE Hinweis, wie in der Mail. Bei gespeicherter Auswahl nennt der Hinweis
genau die fehlenden Groessen (#3710 AC-5).

Echter Weg: gespeichertes Preset -> Loader -> Resolver -> Versand bis zur
Transport-Mitschrift, je Fall zwei Nutzer. Die Wetter-Naht ist eine echte
Engine-Subklasse mit festen Werten (``_ergebnis``), in der Niederschlagsart,
Schneefallgrenze und Nullgradgrenze keinen Wert haben.

Spec: docs/specs/modules/fix_3756_orte_telegram_ohne_wert.md
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

from tests.tdd.test_3047_runde7_orte_kanaele import (  # noqa: F401 -- Fixture ``mit``
    mit, ortsbloecke, preset, text, zwei_nutzer,
)

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / ".claude" / "hooks"))

HINWEIS = {"de": "ohne Wert:", "en": "no value:"}


def _nie_eingestellt() -> dict:
    p = preset()
    p["display_config"].pop("active_metrics", None)
    p["display_config"].pop("placements", None)
    return p


def _hinweise(tg: str, lang: str) -> dict[str, list[str]]:
    return {name: [z for z in block if z.strip().startswith(HINWEIS[lang])]
            for name, block in ortsbloecke(tg).items()}


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac1_nie_eingestellt_kein_ohne_wert_hinweis(mit, lang):  # noqa: F811
    """AC-1: nie eingestellt + Orte ohne Niederschlagsart/Schneefallgrenze ->
    kein Hinweis "ohne Wert" (bzw. "no value") in irgendeinem Ortsblock."""
    for uid, snap in zwei_nutzer(mit, _nie_eingestellt(), lang=lang):
        tg = text(snap, "telegram")
        bloecke = _hinweise(tg, lang)
        assert bloecke, f"Vorbedingung: Ortsbloecke erwartet:\n{tg}"
        for name, zeilen in bloecke.items():
            assert zeilen == [], f"{uid} {name}: Hinweis trotz nie eingestellter Auswahl: {zeilen}\n{tg}"


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac2_gespeichert_hinweis_nennt_genau_die_fehlenden(mit, lang):  # noqa: F811
    """AC-2: gespeicherte Auswahl mit Niederschlagsart (an keinem Ort ein Wert)
    -> Hinweis bleibt und nennt genau diese Groesse."""
    from i18n import t

    p = preset()
    p["display_config"]["active_metrics"].append({"metric_id": "precip_type", "aggregation": "max"})
    # #3869: voller Katalogname; der Ausblick zeigt die Art, also fehlt sie nur heute.
    erwartet = t("vergleich.telegram.ohne_wert", lang, liste={
        "de": "Niederschlagsart (heute)", "en": "Precipitation type (today)"}[lang])
    for uid, snap in zwei_nutzer(mit, p, lang=lang):
        tg = text(snap, "telegram")
        for name, zeilen in _hinweise(tg, lang).items():
            assert [z.strip() for z in zeilen] == [erwartet], f"{uid} {name}: {zeilen}\n{tg}"


@pytest.mark.parametrize("auswahl, gespeichert", [
    (None, False),
    ("kaputt", False),
    ([], True),
    (["unbekannt_xyz"], True),
    ([{"metric_id": "temperature", "aggregation": "max"}], True),
])
def test_ac3_randfaelle_wie_der_pruefer(auswahl, gespeichert):
    """AC-3: Render-Optionen tragen "Auswahl eingestellt" genau wie der Pruefer
    (``zaehlt_fehlende``) entscheidet."""
    import _telegram_pruefung_orte as pruefer
    from services.report_config_resolver import resolve_compare_render_options

    p = _nie_eingestellt()
    if auswahl is not None:
        p["display_config"]["active_metrics"] = copy.deepcopy(auswahl)
    opts = resolve_compare_render_options(p, report_type="evening")
    assert pruefer.telegram_orte_soll(p)["zaehlt_fehlende"] is gespeichert
    assert opts.auswahl_eingestellt is gespeichert


def _direkt_ergebnis():
    """Echtes Vergleichsergebnis (zwei Orte, ohne Niederschlagsart u. a.)."""
    from app.user import SavedLocation
    from tests.tdd._compare_kette_fixtures import ORTE
    from tests.tdd.test_3047_runde7_orte_kanaele import _ergebnis

    orte = [SavedLocation(id=k, name=n, lat=la, lon=lo, elevation_m=600)
            for k, (n, la, lo) in ORTE.items()]
    return _ergebnis(orte, {})


@pytest.mark.parametrize("lang", ["de", "en"])
def test_renderer_ohne_auswahl_leitet_kein_hinweis_ab(lang):
    """F001: ``render_compare_telegram`` ohne ``enabled_metrics`` und ohne
    ``zaehle_fehlende`` (None) -> kein Hinweis "ohne Wert"; mit
    ``enabled_metrics`` (zaehle_fehlende weiter None) -> Hinweis vorhanden.
    Bewacht die None-Ableitung in beide Richtungen."""
    from output.renderers.comparison import render_compare_telegram
    from tests.helpers.orte_telegram_text import orte_telegram_text

    ohne = orte_telegram_text(render_compare_telegram(_direkt_ergebnis(), lang=lang))
    bloecke = _hinweise(ohne, lang)
    assert bloecke, f"Vorbedingung: Ortsbloecke erwartet:\n{ohne}"
    assert all(z == [] for z in bloecke.values()), f"Hinweis ohne Auswahl:\n{ohne}"

    mit_auswahl = orte_telegram_text(render_compare_telegram(
        _direkt_ergebnis(), enabled_metrics=["temperature", "precip_type"], lang=lang))
    bloecke = _hinweise(mit_auswahl, lang)
    assert bloecke and all(z for z in bloecke.values()), \
        f"Hinweis fehlt trotz Auswahl:\n{mit_auswahl}"


def test_render_options_default_auswahl_eingestellt_ist_true():
    """F002: ``CompareRenderOptions`` ohne Angabe -> ``auswahl_eingestellt is True``
    (Bestandsaufrufer ohne Resolver nennen fehlende Werte weiter)."""
    from services.report_config_resolver import CompareRenderOptions

    opts = CompareRenderOptions(hourly_metrics=None, hourly_enabled=False)
    assert opts.auswahl_eingestellt is True
