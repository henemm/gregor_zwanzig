"""#3594 -- Telegram-Ausblick (fester Zweig, ohne Spaltenauswahl): einheitliche
Regen-Schreibweise und Umbruch nur zwischen ganzen Zellen.

Befund: im festen 3-Tages-Ausblick steht Regen unter der Ampel-Schwelle als
Rohwert (``1.6mm``), darueber als Kuerzel (``R1.8 · 13 Uhr``), und der
Wort-Umbruch bei 56 Zeichen zerreisst den Gewitter-Zusatz (``CAPE,`` /
``Blitzdichte``).

Soll (Spec ``docs/specs/modules/fix_3594_ausblick_regen_umbruch.md``):
Regenzelle immer mit ``R`` (``R1.6`` / ``R1.8 · 13 Uhr`` / ``R–``), Umbruch
nur vor ganzen Zellen, Zeilen <= 56 Zeichen (ausser eine Einzelzelle ist laenger).

Echte Renderer, echte Stage-Dicts, kein Mock. AC-9 ueber den echten Versandweg
(Preset-JSON -> Loader -> ``send_one_compare_preset`` -> Transport-Mitschrift),
zwei Nutzer, DE und EN (Fixtures aus ``test_3047_runde7_orte_kanaele``).
"""
from __future__ import annotations

import re

import pytest

from app.ampel import resolve_ampel
from output.tokens.dto import HourlyValue

# ruff: noqa: F811  (mit = geteilte Fixture als Testparameter)
from tests.tdd.test_3047_runde7_orte_kanaele import (  # noqa: F401 (Fixture `mit`)
    mit, ortsbloecke, preset, text, zwei_nutzer,
)

BREITE = 56
#: nacktes ``<Zahl> mm`` bzw. ``<Zahl>mm`` (Rohwert-Schreibweise des Altstands)
NACKT_MM = re.compile(r"\d\s?mm")


def _ampel(vorlage: str) -> dict:
    return resolve_ampel({"display_config": {"preset_name": vorlage}})


def _stage(wd: str = "Mo", *, regen: float = 0.0, stunde: int = 13,
           thunder: str = "NONE", gewitter: bool = False, wind: float = 12.0) -> dict:
    """Ausblick-Tag (wie ``build_outlook_row`` ihn liefert), ohne ``cells``
    (= fester Zweig, ``outlook_metrics is None``)."""
    from app.models import ThunderLevel

    st = {
        "weekday": wd, "temp_lo": 2, "temp_hi": 9, "precip_mm": regen,
        "wind_kmh": int(wind), "thunder": thunder,
        "hourly_precip": (HourlyValue(9, 0.0), HourlyValue(stunde, regen)),
        "hourly_wind": (HourlyValue(9, 12.0), HourlyValue(stunde, wind)),
        "hourly_gust": (HourlyValue(9, 15.0), HourlyValue(stunde, 15.0)),
    }
    if gewitter:
        st["hourly_thunder"] = (HourlyValue(13, 2.0),)
        st["hourly_thunder_signals"] = ((13, ThunderLevel.MED, ["cape", "blitzdichte"]),)
    return st


def _orte_zeilen(stages: list[dict], lang: str, vorlage: str = "allgemein") -> list[str]:
    from output.renderers.comparison import _ausblick_tageszeilen

    return _ausblick_tageszeilen(stages, None, lang, ampel=_ampel(vorlage))


def _trip_zeilen(stages: list[dict], lang: str, vorlage: str = "allgemein") -> list[str]:
    from output.renderers.narrow import _outlook_lines

    return _outlook_lines(stages, None, lang=lang, ampel=_ampel(vorlage))[1:]


def _regenzelle(zeile: str) -> str:
    """Die Regenzelle einer Tageszeile (Zellen sind durch zwei Leerzeichen getrennt)."""
    teile = [t for t in zeile.split("  ") if t]
    # Tag, Temperatur, Regen, ...
    return teile[2] if len(teile) > 2 else ""


# ---------------------------------------------------------------------------
# AC-1: Regen unter der Ampel-Schwelle -> R1.6 (kein mm)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("zeilen", [_orte_zeilen, _trip_zeilen], ids=["orte", "trip"])
def test_ac1_regen_unter_schwelle_als_R_wert_ohne_mm(zeilen):
    """GIVEN 1,6 mm unter der Ampel-Schwelle (Skitouren: gelb ab 2 mm)
    WHEN  der feste Ausblick gebaut wird (DE)
    THEN  steht die Regenzelle als ``R1.6`` -- ohne ``mm``, ohne Stundenmarke."""
    out = zeilen([_stage(regen=1.6)], "de", "skitouren")
    assert len(out) == 1, out
    assert _regenzelle(out[0]) == "R1.6", out
    assert not NACKT_MM.search(out[0]), out


# ---------------------------------------------------------------------------
# AC-2: Regen ueber der Schwelle -> R1.8 · 13 Uhr / R1.8 · 13:00
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("lang,erwartet", [("de", "R1.8 · 13 Uhr"), ("en", "R1.8 · 13:00")])
def test_ac2_regen_ueber_schwelle_mit_stunde(lang, erwartet):
    """GIVEN 1,8 mm ueber der Allgemein-Schwelle, Spitzenstunde 13
    WHEN  die Orte-Zeile gebaut wird
    THEN  steht die Zelle als ``R1.8 · 13 Uhr`` (DE) bzw. ``R1.8 · 13:00`` (EN)."""
    out = _orte_zeilen([_stage(regen=1.8)], lang)
    assert len(out) == 1, out
    assert _regenzelle(out[0]) == erwartet, out
    assert not NACKT_MM.search(out[0]), out


# ---------------------------------------------------------------------------
# AC-3: ohne Regen -> R-; gemischte Tage nur mit R-Praefix
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("zeilen", [_orte_zeilen, _trip_zeilen], ids=["orte", "trip"])
@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac3_gemischte_tage_haben_nur_R_regenzellen(zeilen, lang):
    """GIVEN drei Tage: kein Regen, wenig Regen (unter Schwelle), viel Regen
    WHEN  der feste Ausblick gebaut wird
    THEN  hat jeder Tag genau eine Regenzelle mit ``R``-Praefix, nirgends ``mm``."""
    stages = [_stage("Mo", regen=0.0), _stage("Di", regen=0.8), _stage("Mi", regen=3.0)]
    out = zeilen(stages, lang, "allgemein")
    tage = [z for z in out if z[:2] in ("Mo", "Di", "Mi")]
    assert len(tage) == 3, out
    assert _regenzelle(tage[0]) == "R–", out
    assert _regenzelle(tage[1]) == "R0.8", out
    assert _regenzelle(tage[2]).startswith("R3.0"), out
    assert not any(NACKT_MM.search(z) for z in out), out


# ---------------------------------------------------------------------------
# AC-4: Trip und Orte schreiben Regen gleich
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac4_trip_und_orte_regenzellen_gleich(lang):
    """GIVEN dieselben Eingaben (kein / wenig / viel Regen)
    WHEN  Trip-Zeilenbau (``narrow._outlook_lines``) und Orte-Zeilenbau laufen
    THEN  sind die Regenzellen gleich geschrieben (Stundenform je Sprache aufgeloest)."""
    from output.renderers.telegram_blocks import stunde

    stages = [_stage("Mo", regen=0.0), _stage("Di", regen=0.8), _stage("Mi", regen=3.0)]
    trip = [stunde(_regenzelle(z), lang) for z in _trip_zeilen(stages, lang)]
    orte = [_regenzelle(z) for z in _orte_zeilen(stages, lang)]
    assert trip == orte == ["R–", "R0.8", {"de": "R3.0 · 13 Uhr", "en": "R3.0 · 13:00"}[lang]]


# ---------------------------------------------------------------------------
# AC-5: Gewitter-Zelle mit Ausloeser bleibt ganz
# ---------------------------------------------------------------------------

_GEW_DE = "⚡mittel · 13 Uhr · CAPE, Blitzdichte"
_GEW_EN = "⚡medium · 13:00 · CAPE, Lightning density"


@pytest.mark.parametrize("lang,zelle", [("de", _GEW_DE), ("en", _GEW_EN)])
def test_ac5_gewitter_zelle_mit_ausloeser_bleibt_ganz(lang, zelle):
    """GIVEN ein Tag mit Regen ueber Schwelle und Gewitter samt Ausloeser (Zeile > 56)
    WHEN  die Orte-Zeilen gebaut werden
    THEN  steht die komplette Gewitter-Zelle auf EINER Zeile (Umbruch nur davor)."""
    out = _orte_zeilen([_stage(regen=1.8, thunder="MED", gewitter=True)], lang)
    flach = " ".join(z.strip() for z in out)
    assert zelle in " ".join(flach.split()), f"Vorbedingung: Gewitter-Zelle fehlt:\n{out}"
    assert len("  ".join(z.strip() for z in out)) > BREITE, "Vorbedingung: Zeile muss > 56 sein"
    assert any(z.strip().endswith(zelle) for z in out), f"Gewitter-Zelle zerrissen:\n{out}"


# ---------------------------------------------------------------------------
# AC-6: keine Zeile > 56 (ausser Einzelzelle)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("zeilen", [_orte_zeilen, _trip_zeilen], ids=["orte", "trip"])
@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac6_keine_zeile_ueber_56_zeichen(zeilen, lang):
    stages = [
        _stage("Mo", regen=1.8, thunder="MED", gewitter=True, wind=45.0),
        _stage("Di", regen=0.0),
        _stage("Mi", regen=3.0, thunder="MED", gewitter=True),
    ]
    out = zeilen(stages, lang, "allgemein")
    # Trip-Bubble bleibt in der ``@13``-Form, Orte liefern die ausgeschriebene Form.
    for z in out:
        zelle_max = max((len(c) for c in z.split("  ")), default=0)
        assert len(z) <= BREITE or zelle_max > BREITE, f"Zeile zu lang: {z!r}"


# ---------------------------------------------------------------------------
# AC-7: Zeilen <= 56 ohne Regen unter Schwelle bleiben byte-gleich
# (Regressionsschutz -- darf schon vor der Aenderung gruen sein)
# ---------------------------------------------------------------------------


def test_ac7_kurze_zeilen_ohne_regen_unter_schwelle_byte_gleich():
    stages = [_stage("Mo", regen=0.0), _stage("Di", regen=1.8, stunde=13)]
    assert _orte_zeilen(stages, "de") == [
        "Mo  2/9°C  R–  W12  ⚡–",
        "Di  2/9°C  R1.8 · 13 Uhr  W12  ⚡–",
    ]
    assert _orte_zeilen(stages, "en") == [
        "Mo  2/9°C  R–  W12  ⚡–",
        "Di  2/9°C  R1.8 · 13:00  W12  ⚡–",
    ]


# ---------------------------------------------------------------------------
# AC-9: echter Versandweg, zwei Nutzer
# ---------------------------------------------------------------------------

_AUSBLICK_KOPF = {"de": "3-Tages-Ausblick", "en": "3-day outlook"}
#: #3869 B3: gleiche Vermerke aller drei Tage gebuendelt in EINER Zeile.
_GEWITTER = {"de": "Fr–So ↳ ⚡ mittel · 13 Uhr · CAPE, Blitzdichte",
             "en": "Fri–Sun ↳ ⚡ medium · 13:00 · CAPE, Lightning density"}


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac9_zwei_nutzer_versandweg_gewitterzelle_ganz_und_zeilen_kurz(mit, lang):
    """GIVEN Ortsvergleich, zwei Nutzer, Bozen mit Gewitter-Ausloeser (Zeile > 56)
    WHEN  das Briefing ueber ``send_one_compare_preset`` an Telegram geht
    THEN  steht in der Mitschrift JEDES Nutzers die Gewitter-Zelle unzerrissen
          auf einer Zeile, keine Zeile ist > 56 Zeichen, nur ``R``-Regenzellen
          in festen Zeilen, und Innsbruck traegt keinen Gewitter-Zusatz.

    Hinweis: ueber gespeicherte Presets liefert die Tabelle (#3237/#3277) heute
    immer eine Spaltenauswahl (beschriftete Zellen); der feste Zweig selbst ist
    in den AC-1..AC-7-Tests direkt belegt."""
    for uid, snap in zwei_nutzer(mit, preset(), lang=lang):
        tg = text(snap, "telegram")
        bloecke = ortsbloecke(tg)
        assert set(bloecke) == {"Innsbruck", "Bozen"}, f"{uid}: {tg}"
        kopf = _AUSBLICK_KOPF[lang]
        for name, block in bloecke.items():
            assert kopf in block, f"{uid}/{name}: Ausblick fehlt:\n{tg}"
            zeilen = block[block.index(kopf) + 1:]
            assert all(len(z) <= BREITE for z in zeilen), f"{uid}/{name}: Zeile > 56:\n{tg}"
            # feste Zeilen (ohne Label) duerfen kein nacktes ``mm`` tragen
            fest = [z for z in zeilen if "°C" in z]
            assert not any(NACKT_MM.search(z) for z in fest), f"{uid}/{name}: {fest}"
        bozen = bloecke["Bozen"][bloecke["Bozen"].index(kopf) + 1:]
        assert any(z.strip().endswith(_GEWITTER[lang]) or _GEWITTER[lang] in z for z in bozen), (
            f"{uid}: Gewitter-Zelle zerrissen/fehlt:\n{tg}")
        innsbruck = bloecke["Innsbruck"][bloecke["Innsbruck"].index(kopf) + 1:]
        assert not any("CAPE" in z for z in innsbruck), f"{uid}: Werte fremder Ort:\n{tg}"
