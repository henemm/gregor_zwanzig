"""#2799 S7b1c: Orte-Renderer uebernehmen je Ort die bezugsbereinigte Ampel.

SPEC: docs/specs/modules/feat_2799_s7b1c_orte.md (AC-1 bis AC-4, AC-6; AC-5
sind die unveraenderten Golden-Suiten inkl. ``tests/golden/test_orte_kompakt_golden.py``).

Zwei Orte mit GLEICHEN Wetterdaten, aber verschiedener Hoehe (Tal 600 m,
Gipfel 2600 m). Erwartet: jeder Ort wird mit
``ampel_mit_bezug(resolve_ampel(preset), bezug_fuer(ort))`` gerendert; die
Nullgradgrenze (relativ ``red -300 / orange 0 / yellow 300``) traegt dann je
Ort absolute Grenzen (Tal 300/600/900, Gipfel 2300/2600/2900).

Beobachtung (wie Nachtrag Test-Beobachtung S7b1b): Eine sichtbare Stufe der
Nullgradgrenze gibt es mit Aktivierung heute nur in der HTML-Mail; Klartext,
Kompakt, Telegram und SMS zeigen sie erst mit S7b2. Beobachtet wird daher an
der Stelle, an der die Ampel je Ort in den Zellen-/Ausblickbau EINGEHT: die
echten Bausteine (``_render_location_section``, ``_render_location_outlook``,
``hour_cell_texts``, ``_build_location_outlook_rows``, ``render_outlook_plain``,
``_ausblickzeile``, ``_telegram_ort_nachrichten`` (#3710), ``_sms_location_variants``)
laufen unveraendert und werden nur mitgeschrieben (Ampel-Argument + Ergebnis).
In der HTML-Mail wird zusaetzlich die sichtbare Wirkung geprueft.

Kein ``Mock()``/``patch()``/``MagicMock``; ``monkeypatch`` nur fuer die
Aktivierung (``AMPEL_LESER``) und die Mitschrift um die echten Bausteine.
"""
from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from freezegun import freeze_time

import app.ampel
import output.renderers.comparison as comparison
import output.renderers.email.compact_compare as compact_compare
import output.renderers.email.compare_html as compare_html
from tests.helpers.vergleichs_mail_fixture import (
    JETZT_UTC, KANAL_METRIKEN, _dp, _preset, render_mail,
)

RELATIV = ("freezing_level", "snowfall_limit")
HOEHEN = {"Tal": 600, "Gipfel": 2600}
AUSBLICK = ["temperature", "precipitation", "thunder", "wind", "gust", "freezing_level"]


def _aktiviert(monkeypatch) -> None:
    """Simulation S7b2: beide relativen Metriken in ``AMPEL_LESER``."""
    monkeypatch.setattr(app.ampel, "AMPEL_LESER", app.ampel.AMPEL_LESER | frozenset(RELATIV))


def _ergebnis(*, mit_fehlerort: bool = False):
    """Tal und Gipfel mit identischen Wetterdaten (Fixture-Ort 0), nur die Hoehe
    unterscheidet sich; optional ein Fehler-Ort dahinter."""
    from datetime import date

    from app.user import ComparisonResult, LocationResult, SavedLocation

    stunden = [_dp(datetime(2026, 10, 29, h - 1, 0), 0, h) for h in range(8, 17)]
    ausblick = [_dp(datetime(2026, 10, 30, 0, 0) + timedelta(days=d, hours=s), 0, 8 + s // 2)
                for d in range(3) for s in range(0, 24, 3)]
    orte = [
        LocationResult(
            location=SavedLocation(id=f"golden-{i}", name=name, lat=47.27, lon=11.39,
                                   elevation_m=hoehe, timezone="Europe/Vienna"),
            temp_max=11.0, temp_min=2.0, wind_max=26.0, gust_max=38.0, sunny_hours=4,
            cloud_avg=45, official_alerts=[], hourly_data=list(stunden),
            outlook_hourly_data=list(ausblick),
        )
        for i, (name, hoehe) in enumerate(HOEHEN.items())
    ]
    if mit_fehlerort:
        orte.append(LocationResult(
            location=SavedLocation(id="golden-2", name="Brenner", lat=47.0, lon=11.5,
                                   elevation_m=1370, timezone="Europe/Vienna"),
            error="Zeitueberschreitung beim Abruf",
        ))
    return ComparisonResult(locations=orte, time_window=(9, 16), target_date=date(2026, 10, 29),
                            created_at=datetime(2026, 10, 29, 4, 0))


def _fz(ampel) -> dict | None:
    """Kennung einer Ampel: Untergrenzen der Nullgradgrenze (None = keine Ampel)."""
    if ampel is None:
        return None
    return (ampel["metrics"].get("freezing_level") or {}).get("lower")


def _soll(hoehe: float | None) -> dict | None:
    preset = app.ampel.resolve_ampel(_preset())
    if hoehe is None:
        return _fz(preset)
    return _fz(app.ampel.ampel_mit_bezug(preset, hoehe))


SOLL_JE_ORT = {name: _soll(h) for name, h in HOEHEN.items()}


def _mitschrift(monkeypatch, modul, name: str, ampel_aus, ort_aus=None) -> list[dict]:
    """Schreibt jeden Aufruf des echten Bausteins ``modul.name`` mit (Ort,
    Ampel-Kennung, Argumente, Ergebnis); der Baustein selbst laeuft unveraendert."""
    echt = getattr(modul, name)
    aufrufe: list[dict] = []

    def mitschreiben(*args, **kwargs):
        res = echt(*args, **kwargs)
        ort = ort_aus(args).location.name if ort_aus else None
        aufrufe.append({"ort": ort, "fz": _fz(ampel_aus(args, kwargs)),
                        "args": args, "kwargs": kwargs, "res": res})
        return res

    monkeypatch.setattr(modul, name, mitschreiben)
    return aufrufe


def _kw_ampel(_args, kwargs):
    return kwargs["ampel"]


def _erstes(args):
    return args[0]


def _je_ort(aufrufe: list[dict]) -> dict:
    je: dict = {}
    for a in aufrufe:
        je.setdefault(a["ort"], []).append(a["fz"])
    return je


def _pruefe_je_ort(aufrufe: list[dict], wo: str, orte=HOEHEN) -> None:
    je = _je_ort(aufrufe)
    for name in orte:
        assert je.get(name), f"Vorbedingung {wo}: {name} wurde gerendert: {sorted(je)}"
        assert all(fz == SOLL_JE_ORT[name] for fz in je[name]), (
            f"{wo}: {name} ({HOEHEN[name]} m) muss mit der Ampel seiner eigenen Ortshoehe "
            f"gerendert werden, erwartet Nullgradgrenze {SOLL_JE_ORT[name]}, bekam {je[name]}")


def test_vorbedingung_relative_vorlage_und_verschiedene_stufen():
    assert _soll(None) == {"red": -300, "orange": 0, "yellow": 300}, _soll(None)
    assert SOLL_JE_ORT["Tal"] != SOLL_JE_ORT["Gipfel"], SOLL_JE_ORT


# ---------------------------------------------------------------------------
# AC-1: HTML (Stundentabelle, Ausblick), Klartext, Kompakt je Ort
# ---------------------------------------------------------------------------

def test_ac1_html_stundentabelle_und_ausblick_je_ort(monkeypatch):
    _aktiviert(monkeypatch)
    sektion = _mitschrift(monkeypatch, compare_html, "_render_location_section", _kw_ampel, _erstes)
    ausblick = _mitschrift(monkeypatch, compare_html, "_render_location_outlook", _kw_ampel, _erstes)

    render_mail(result=_ergebnis())

    _pruefe_je_ort(sektion, "HTML-Stundentabelle")
    _pruefe_je_ort(ausblick, "HTML-Ausblick")

    # Sichtbare Wirkung: die Stundentabelle des Gipfels stuft nach 2600 m.
    gipfel = next(a for a in sektion if a["ort"] == "Gipfel")
    preset = app.ampel.resolve_ampel(_preset())

    def neu(bezug):
        kw = {**gipfel["kwargs"], "ampel": app.ampel.ampel_mit_bezug(preset, bezug)}
        return _ECHT_SECTION(*gipfel["args"], **kw)

    with freeze_time(JETZT_UTC):
        hoch, tief = neu(2600), neu(600)
    assert hoch != tief, "Vorbedingung: Nullgradgrenze stuft in der HTML-Stundentabelle sichtbar"
    assert gipfel["res"] == hoch, (
        "HTML-Stundentabelle des Gipfels muss nach dessen Ortshoehe (2600 m) gestuft sein")


#: Echter Baustein vor jeder Mitschrift (Modul-Import-Zeitpunkt).
_ECHT_SECTION = compare_html._render_location_section


def test_ac1_klartext_stundenzellen_und_ausblick_je_ort(monkeypatch):
    _aktiviert(monkeypatch)
    zeilen = _mitschrift(monkeypatch, comparison, "_build_location_outlook_rows",
                         _kw_ampel, _erstes)
    zellen = _mitschrift(monkeypatch, comparison, "hour_cell_texts", _kw_ampel)
    tabelle = _mitschrift(monkeypatch, comparison, "render_outlook_plain", _kw_ampel)

    render_mail(result=_ergebnis())

    _pruefe_je_ort(zeilen, "Klartext-Ausblickzeilen")
    n = len(_ergebnis().locations[0].hourly_data)
    soll_zellen = [SOLL_JE_ORT["Tal"]] * n + [SOLL_JE_ORT["Gipfel"]] * n
    assert [a["fz"] for a in zellen] == soll_zellen, (
        "Klartext-Stundenzellen: je Ort die Ampel der eigenen Ortshoehe (Tal, dann Gipfel)")
    assert [a["fz"] for a in tabelle] == [SOLL_JE_ORT["Tal"], SOLL_JE_ORT["Gipfel"]], (
        "Klartext-Ausblick: je Ort die Ampel der eigenen Ortshoehe")


def test_ac1_kompakt_ausblick_je_ort(monkeypatch):
    from output.renderers.email.compact_compare import render_compare_compact

    _aktiviert(monkeypatch)
    zeile = _mitschrift(monkeypatch, compact_compare, "_ausblickzeile", _kw_ampel, _erstes)
    with freeze_time(JETZT_UTC):
        render_compare_compact(_ergebnis(), preset=_preset(), outlook_enabled=True,
                               outlook_metrics=AUSBLICK)
    _pruefe_je_ort(zeile, "Kompakt-Ausblickzeile")


# ---------------------------------------------------------------------------
# AC-2: Telegram, SMS und Premium-SMS je Ort
# ---------------------------------------------------------------------------

def _tg_ampel(args, _kwargs):
    return args[5][3]  # outlook = (enabled, metrics, formats, ampel)


def _telegram(result, **kw) -> str:
    """Ort-Nachrichten (ohne Kopf-Nachricht, #3710/ADR-0134) als ein Text."""
    with freeze_time(JETZT_UTC):
        return "\n".join(comparison.render_compare_telegram(result, **kw)[1:])


def test_ac2_telegram_einfach_und_ausblick_je_ort(monkeypatch):
    _aktiviert(monkeypatch)
    block = _mitschrift(monkeypatch, comparison, "_telegram_ort_nachrichten", _tg_ampel, _erstes)
    _telegram(_ergebnis(), enabled_metrics=KANAL_METRIKEN,
              metric_formats={m: True for m in KANAL_METRIKEN}, preset=_preset(),
              outlook_enabled=True, outlook_metrics=AUSBLICK)
    _pruefe_je_ort(block, "Telegram-Ortsblock (Einfach-Zellen und Ausblick)")


@pytest.mark.parametrize("max_chars", [160, 153], ids=["sms", "premium_sms"])
def test_ac2_sms_und_premium_sms_je_ort(monkeypatch, max_chars):
    _aktiviert(monkeypatch)
    varianten = _mitschrift(monkeypatch, comparison, "_sms_location_variants", _kw_ampel, _erstes)
    with freeze_time(JETZT_UTC):
        comparison.render_compare_sms(_ergebnis(), enabled_metrics=KANAL_METRIKEN,
                                      preset=_preset(), max_chars=max_chars)
    _pruefe_je_ort(varianten, f"SMS-Ortsteil ({max_chars} Zeichen, @h-Marke)")


# ---------------------------------------------------------------------------
# AC-3: Uebersichtstabelle und Kopf bleiben bei der Preset-Ampel
# ---------------------------------------------------------------------------

def test_ac3_uebersicht_und_kopf_bleiben_bei_der_preset_ampel(monkeypatch):
    _aktiviert(monkeypatch)
    uebersicht = _mitschrift(monkeypatch, compare_html, "_render_overview_table", _kw_ampel)
    html, _text = render_mail(result=_ergebnis())

    assert len(uebersicht) == 1, f"Vorbedingung: genau eine Uebersichtstabelle: {len(uebersicht)}"
    preset = app.ampel.resolve_ampel(_preset())
    assert uebersicht[0]["kwargs"]["ampel"] == preset, (
        "Uebersichtstabelle (Spalten = Orte) bleibt bis S7b2 bei der Preset-Ampel")
    from i18n import t

    assert t(app.ampel.vorlage_label_schluessel(preset["template"]), "de") in html


# ---------------------------------------------------------------------------
# AC-4: Telegram ohne Preset -> keine Ampel, kein Fehler
# ---------------------------------------------------------------------------

def test_ac4_telegram_ohne_preset_fehlerfrei_ohne_ampel(monkeypatch):
    _aktiviert(monkeypatch)
    block = _mitschrift(monkeypatch, comparison, "_telegram_ort_nachrichten", _tg_ampel, _erstes)
    text = _telegram(_ergebnis(), enabled_metrics=KANAL_METRIKEN,
                     metric_formats={m: True for m in KANAL_METRIKEN})
    assert "Gipfel" in text and "Tal" in text, text
    assert [a["fz"] for a in block] == [None, None], (
        "ohne Preset bleibt die Ampel None (ampel_mit_bezug wird nicht aufgerufen)")


# ---------------------------------------------------------------------------
# AC-6: Fehler-Ort zeigt weiter n/a, gueltige Orte stufen je Ort
# ---------------------------------------------------------------------------

def test_ac6_fehlerort_bleibt_na_gueltige_orte_je_ort(monkeypatch):
    _aktiviert(monkeypatch)
    result = _ergebnis(mit_fehlerort=True)
    sms_teile = _mitschrift(monkeypatch, comparison, "_sms_location_variants", _kw_ampel, _erstes)
    tg_bloecke = _mitschrift(monkeypatch, comparison, "_telegram_ort_nachrichten",
                             _tg_ampel, _erstes)
    sektion = _mitschrift(monkeypatch, compare_html, "_render_location_section",
                          _kw_ampel, _erstes)

    with freeze_time(JETZT_UTC):
        sms = comparison.render_compare_sms(result, enabled_metrics=KANAL_METRIKEN,
                                            preset=_preset())
    tg = _telegram(result, enabled_metrics=KANAL_METRIKEN, preset=_preset())
    render_mail(result=result)

    assert "O3 n/a" in sms, sms
    brenner = tg.split("Brenner", 1)[1].splitlines()[1]
    assert "Zeitueberschreitung" in brenner, tg
    for aufrufe, wo in ((sms_teile, "SMS"), (tg_bloecke, "Telegram"), (sektion, "HTML")):
        _pruefe_je_ort([a for a in aufrufe if a["ort"] != "Brenner"], f"{wo} mit Fehler-Ort")
