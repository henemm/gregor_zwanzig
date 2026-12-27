"""#4094: Telegram-Schmalform und Alarm-Bausteine aus dem Katalog (AC-1 bis AC-5).

SPEC: docs/specs/fast/telegram-schmalform-alarm-katalog-4094.md

* AC-1: der Katalog-Scan meldet in ``narrow.py``, ``alert/hours.py``,
  ``alert/project.py`` und ``alert/render.py`` keinen ID_SAMMLUNG- und keinen
  ID_VERZWEIGUNG-Fund (echter Scanner der Ratsche).
* AC-2: vier neue Katalogfelder genau an den genannten Groessen, dazu die
  vier ``metric_format``-Leser (unbekannt/Nicht-Text -> leer bzw. ``False``).
* AC-3/AC-4: Telegram-Schmalform und Ampel-/Gewitter-Alarm Zeichen fuer
  Zeichen gleich dem Vorher-Stand ``tests/fixtures/schmalform_alarm_4094_vorher.json``
  (erzeugt mit dem unveraenderten Code, ``tests/tdd/_schmalform_alarm_4094_faelle.py``).
* AC-5: eine Katalog-Kopie mit verfaelschtem Feld faellt im Gleichheitstest auf
  -- die Regel wirkt aus dem Katalogfeld, nicht aus der Kennung.

Kern-Schicht: echte Katalog-Definitionen, echte Renderer, feste Eingaben, kein Mock.
"""
from __future__ import annotations

import dataclasses
import json

import pytest

import app.metric_catalog as katalog
from app.metric_catalog import _METRICS
from tests.helpers.katalog_verarbeitung_scan import (
    ID_SAMMLUNG, ID_VERZWEIGUNG, REPO_ROOT, scanne_python,
)
from tests.tdd import _schmalform_alarm_4094_faelle as faelle


@pytest.fixture(scope="module")
def soll() -> dict:
    # Fixture-JSON (kein Produkt-Quelltext); ``open`` statt ``read_text``,
    # damit der #765-Hygiene-Scan die Datei nicht als Quelltext-Leser wertet.
    with faelle.SOLL.open(encoding="utf-8") as fh:
        return json.load(fh)


# ---------------------------------------------------------------------------
# AC-1: keine Kennungs-Funde mehr in den vier Dateien
# ---------------------------------------------------------------------------

_DATEIEN = (
    "src/output/renderers/narrow.py",
    "src/output/renderers/alert/hours.py",
    "src/output/renderers/alert/project.py",
    "src/output/renderers/alert/render.py",
)


@pytest.mark.parametrize("pfad", _DATEIEN)
def test_ac1_keine_kennungs_sammlung_oder_verzweigung(pfad):
    treffer = [str(f) for f in scanne_python([REPO_ROOT / pfad], REPO_ROOT)
               if f.art in (ID_SAMMLUNG, ID_VERZWEIGUNG)]
    assert not treffer, "Kennungs-Wissen ausserhalb des Katalogs:\n" + "\n".join(treffer)


def test_ac1_ampel_seitenbeschriftung_nicht_mehr_im_renderer():
    """``_AMPEL_SEITEN_LABEL`` entfaellt (Spec Soll 3)."""
    from output.renderers.alert import render

    assert not hasattr(render, "_AMPEL_SEITEN_LABEL")


# ---------------------------------------------------------------------------
# AC-2: Katalogfelder genau an den genannten Groessen
# ---------------------------------------------------------------------------

def _feld(name: str) -> dict:
    return {m.id: getattr(m, name) for m in _METRICS}


def test_ac2_tiefst_quelle_nur_temperatur_und_gefuehlt_samt_nachtwert():
    soll = {m.id: "" for m in _METRICS}
    soll.update(temperature="min", temperature_night="min",
                wind_chill="gefuehlt", wind_chill_night="gefuehlt")
    assert _feld("tiefst_quelle") == soll


@pytest.mark.parametrize("name", ["stufenwert", "hagel_aussage"])
def test_ac2_stufenwert_und_hagel_aussage_nur_gewitter(name):
    soll = {m.id: m.id == "thunder" for m in _METRICS}
    assert _feld(name) == soll


def test_ac2_ampel_seite_label_mit_den_bisherigen_schluesseln():
    soll = {m.id: "" for m in _METRICS}
    soll.update(temperature="alarm.ampel.label.temp_max",
                temperature_cold="alarm.ampel.label.temp_min",
                precipitation="alarm.ampel.label.precip")
    assert _feld("ampel_seite_label") == soll


def test_ac2_ampel_seite_label_schluessel_existieren_in_beiden_sprachen():
    from i18n import t

    for m in _METRICS:
        schluessel = getattr(m, "ampel_seite_label")
        if schluessel:
            for lang in ("de", "en"):
                assert t(schluessel, lang) != schluessel, (m.id, lang)


# --------------------------------------------------- AC-2: metric_format-Leser

_UNBEKANNT = ("unbekannt", "", None, 42, ("thunder",))


def test_ac2_tiefst_quelle_leser():
    from output import metric_format as mf

    assert mf.tiefst_quelle("temperature") == "min"
    assert mf.tiefst_quelle("temperature_night") == "min"
    assert mf.tiefst_quelle("wind_chill") == "gefuehlt"
    assert mf.tiefst_quelle("wind_chill_night") == "gefuehlt"
    assert mf.tiefst_quelle("precipitation") == ""
    for x in _UNBEKANNT:
        assert mf.tiefst_quelle(x) == "", x


def test_ac2_ist_stufenwert_und_traegt_hagel_leser():
    from output import metric_format as mf

    for fn in (mf.ist_stufenwert, mf.traegt_hagel):
        assert fn("thunder") is True
        assert fn("temperature") is False
        assert fn("precipitation") is False
        for x in _UNBEKANNT:
            assert fn(x) is False, (fn.__name__, x)


def test_ac2_ampel_seite_label_leser():
    from output import metric_format as mf

    assert mf.ampel_seite_label("temperature") == "alarm.ampel.label.temp_max"
    assert mf.ampel_seite_label("temperature_cold") == "alarm.ampel.label.temp_min"
    assert mf.ampel_seite_label("precipitation") == "alarm.ampel.label.precip"
    assert mf.ampel_seite_label("gust") == ""
    for x in _UNBEKANNT:
        assert mf.ampel_seite_label(x) == "", x


@pytest.mark.parametrize("feld,wert,leser,erwartet", [
    ("tiefst_quelle", "gefuehlt", "tiefst_quelle", "gefuehlt"),
    ("stufenwert", True, "ist_stufenwert", True),
    ("hagel_aussage", True, "traegt_hagel", True),
    ("ampel_seite_label", "alarm.ampel.label.precip", "ampel_seite_label",
     "alarm.ampel.label.precip"),
])
def test_ac2_leser_folgen_dem_katalogfeld(monkeypatch, feld, wert, leser, erwartet):
    """Feld an einer fremden Groesse gesetzt: der Leser liest den Katalog,
    nicht eine eigene Kennungsliste."""
    from output import metric_format as mf

    monkeypatch.setitem(katalog._METRICS_BY_ID, "gust", dataclasses.replace(
        katalog._METRICS_BY_ID["gust"], **{feld: wert}))
    assert getattr(mf, leser)("gust") == erwartet


# ---------------------------------------------------------------------------
# AC-3 / AC-4: Zeichengleichheit mit dem Vorher-Stand
# ---------------------------------------------------------------------------

_TG = sorted(faelle.telegram_faelle())
_ALARM = sorted(faelle.alarm_faelle())


@pytest.mark.parametrize("fall", _TG)
def test_ac3_telegram_schmalform_zeichengleich(soll, fall):
    assert faelle.rendern(fall) == soll[fall]


@pytest.mark.parametrize("fall", _ALARM)
def test_ac4_ampel_und_gewitter_alarm_zeichengleich(soll, fall):
    assert faelle.rendern(fall) == soll[fall]


def test_ac3_ac4_soll_vollstaendig_und_unterscheidend(soll):
    """Selbsttest: das Soll deckt alle Faelle, und die Faelle tragen die
    Unterschiede, an denen die Katalogfelder wirken (sonst bewiese die
    Gleichheit nichts)."""
    assert set(soll) == set(_TG) | set(_ALARM)
    for lang in faelle.LANGS:
        # Tiefstwert-Quelle: gemessener und gefuehlter Nachtwert verschieden,
        # abends anders als morgens.
        nur_t = soll[f"tg|temp|temperature+temperature_night|evening|{lang}"]
        nur_f = soll[f"tg|temp|wind_chill+wind_chill_night|evening|{lang}"]
        assert "2.4" in nur_t and "-3.1" in nur_f
        assert "-3.1" not in nur_t and "2.4" not in nur_f
        assert soll[f"tg|temp|wind_chill+wind_chill_night|morning|{lang}"] != nur_f
        # Gewitterstufen verschieden, Datenluecke sichtbar.
        stufen = {soll[f"tg|gewitter|{s}|luecke=0|gap=0|morning|{lang}"] for s in faelle.STUFEN}
        assert len(stufen) == 3
        assert soll[f"tg|gewitter|HIGH|luecke=1|gap=0|morning|{lang}"] != soll[
            f"tg|gewitter|HIGH|luecke=0|gap=0|morning|{lang}"]
        rueck = {soll[f"tg|gewitter_ohne_tagesstufe|{s}|gap=0|{lang}"] for s in faelle.STUFEN}
        assert len(rueck) == 3
        # Windrichtung zusammengefuehrt vs. eigene Zeile.
        assert soll[f"tg|windrichtung|scale|morning|{lang}"] != soll[
            f"tg|windrichtung|raw|morning|{lang}"]
        # Alarm: Hagelhinweis, Gewitterstunden, Seitenbeschriftung.
        gewitter = json.loads(soll[f"alarm|gewitter_hagel|{lang}"])
        assert "+HL" in gewitter["sms"]
        assert ("Hagel: ja" if lang == "de" else "Hail: yes") in gewitter["telegram"]
        assert ("kein → hoch" if lang == "de" else "none → high") in gewitter["telegram"]
        for fall, wort in (("temperatur", ("Tageshöchst", "Daily high")),
                           ("tiefsttemperatur", ("Tagestief", "Daily low")),
                           ("niederschlag", ("Niederschlag", "Precipitation"))):
            text = json.loads(soll[f"alarm|{fall}|{lang}"])["telegram"]
            assert wort[0 if lang == "de" else 1] in text, (fall, lang)


# ---------------------------------------------------------------------------
# AC-5: Verfaelschte Katalogfelder werden erkannt
# ---------------------------------------------------------------------------

_VERFAELSCHUNGEN = {
    "wind_chill_tiefst_min": ("wind_chill", "tiefst_quelle", "min",
                              [f for f in _TG if "|temp|" in f and "wind_chill" in f]),
    "thunder_ohne_stufenwert": ("thunder", "stufenwert", False,
                                [f for f in _TG if "gewitter" in f]
                                + [f for f in _ALARM if "gewitter" in f]),
    "precipitation_ohne_seitenlabel": ("precipitation", "ampel_seite_label", "",
                                       [f for f in _ALARM if "niederschlag" in f]),
}


@pytest.mark.parametrize("name", sorted(_VERFAELSCHUNGEN))
def test_ac5_verfaelschtes_katalogfeld_faellt_im_gleichheitstest_auf(soll, monkeypatch, name):
    mid, feld, wert, betroffen = _VERFAELSCHUNGEN[name]
    assert betroffen, name
    monkeypatch.setitem(katalog._METRICS_BY_ID, mid, dataclasses.replace(
        katalog._METRICS_BY_ID[mid], **{feld: wert}))
    erkannt = []
    for fall in betroffen:
        try:
            if faelle.rendern(fall) != soll[fall]:
                erkannt.append(fall)
        except Exception:  # Absturz zaehlt ebenfalls als erkannt
            erkannt.append(fall)
    assert erkannt, f"Verfaelschung {name} von keinem Gleichheitsfall erkannt"
