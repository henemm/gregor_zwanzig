"""#2799 S7b1b: Trip-Mail Klartext und Kompakt uebernehmen die bezugsbereinigte Ampel.

SPEC: docs/specs/modules/feat_2799_s7b1b_bezug.md (AC-1 bis AC-5; AC-4 sind
die unveraenderten Golden-Suiten ``test_2799_s7a1_ampel_ableitung.py``,
``tests/golden/email/test_email_compact_golden.py``,
``test_3237_golden_vier_kanaele.py`` und die Ratsche
``test_profil_ampel_kette.py``).

Beobachtung (Nachtrag Test-Beobachtung der Spec): Die Nullgradgrenze traegt in
Klartext und Kompakt heute KEINE sichtbare Stufe -- ihre Pille ist fest
neutral (``helpers.build_metrics_summary_pills``, Zweig ``freezing_level``)
und die Klartext-Tabelle hat keine Stufenmarken. Ihre Stufung nach absoluten
Grenzen wird dort erst mit S7b2 sichtbar. Ob Klartext und Kompakt die vom
Trip-Briefing UEBERGEBENE Ampel verwenden (statt selbst aufzuloesen), wird
daher an einer Metrik mit sichtbarer Stufe beobachtet:

- AC-1/AC-2: echter Versandweg (``NotificationService`` ->
  ``TripReportFormatter.format_email``). Die EINE Stelle, an der das
  Trip-Briefing die Ampel bildet (``trip_report.ampel_mit_bezug``), wird mit
  der echten Funktion ausgefuehrt; ihr Ergebnis bekommt zusaetzlich eine
  scharfe Wind-Grenze (5/10/20 km/h) als Kennzeichen, sobald ein Bezug
  vorliegt. Klartext und Kompakt zeigen das Kennzeichen nur, wenn sie die
  uebergebene Ampel verwenden: Klartext-Pille ``Wind >5 km/h`` statt
  ``Wind >30 km/h``, Kompakt-Pille ``!!! Wind`` (rot) statt ``! Wind`` (gelb,
  Vorlagen-Grenze 30). Zugleich wird belegt, dass die uebergebene Ampel die
  Nullgradgrenze nach den absoluten Grenzen 2100/2400/2700 traegt.
- AC-3: Direktaufrufe der Einstiege; Wirkung des ``ampel``-Arguments an
  derselben Wind-Pille (``**_ignored`` schluckt Unbekanntes, daher wird die
  Wirkung beobachtet, nicht nur die Annahme des Arguments).
- AC-5: Signaturen per ``inspect.signature`` der echten Funktionen.

Kein ``Mock()``/``patch()``/``MagicMock``; ``monkeypatch`` nur fuer die
Aktivierung (``AMPEL_LESER``) und den Kennzeichen-Huelle um die echte
``ampel_mit_bezug``. Feste Uhr wie S7a1.
"""
from __future__ import annotations

import copy
import inspect

import pytest
from freezegun import freeze_time

import app.ampel
from tests.tdd.test_2799_s7a1_ampel_ableitung import (
    JETZT_UTC,
    TZ,
    _nacht,
    _segment,
    _trip_daten,
)

RELATIV = ("freezing_level", "snowfall_limit")
ABSOLUT_2400 = {"red": 2100, "orange": 2400, "yellow": 2700}
#: Kennzeichen: scharfe Wind-Grenze (Fixture-Wind 35 km/h -> rot statt gelb).
KENN_WIND = {"yellow": 5, "orange": 10, "red": 20}
RENDERER_PARAMS = ("html_renderer", "plain_renderer", "compact_renderer")

#: Parameter von ``render_email`` vor S7b1b (Name, Art, hat Default) -- AC-5.
RENDER_EMAIL_HEUTE = [
    ("token_line", "POSITIONAL_OR_KEYWORD", False),
    *[(n, "KEYWORD_ONLY", False) for n in ("segments", "seg_tables", "display_config")],
    *[(n, "KEYWORD_ONLY", True) for n in (
        "night_rows", "night_weather", "has_gap", "day_window_start_hour",
        "day_window_end_hour", "thunder_forecast", "multi_day_trend", "outlook_state",
        "outlook_horizon_days", "outlook_metrics", "email_rows", "changes", "stage_name",
        "stage_stats", "compact_summary")],
    ("tz", "KEYWORD_ONLY", False),
    ("exposed_sections", "KEYWORD_ONLY", True),
    ("friendly_keys", "KEYWORD_ONLY", False),
    *[(n, "KEYWORD_ONLY", True) for n in (
        "profile", "stability_result", "show_stage_stats", "show_stability", "sent_at",
        "email_format", "day_comparison", "stage_total", "trip_url", "corridors",
        "trip_metrics_altbestand", "undelivered", "starkregen_hint_text", "lang")],
    ("_ignored", "VAR_KEYWORD", False),
]


def _aktiviert(monkeypatch) -> None:
    """Simulation S7b2: beide relativen Metriken in ``AMPEL_LESER``."""
    monkeypatch.setattr(app.ampel, "AMPEL_LESER", app.ampel.AMPEL_LESER | frozenset(RELATIV))


def _kennzeichen_huelle(monkeypatch) -> list[dict]:
    """Echte ``ampel_mit_bezug`` an der Bildungsstelle des Trip-Briefings;
    mit Bezug erhaelt das Ergebnis die Kennzeichen-Windgrenze. Liefert die
    Liste der uebergebenen Ampeln (zur Pruefung der Nullgradgrenze)."""
    import output.renderers.trip_report as trip_report

    echt = app.ampel.ampel_mit_bezug
    gebildet: list[dict] = []

    def huelle(ampel, bezug):
        res = echt(ampel, bezug)
        if bezug is not None:
            res["metrics"]["wind"]["upper"] = dict(KENN_WIND)
        gebildet.append(copy.deepcopy(res))
        return res

    assert trip_report.ampel_mit_bezug is echt, "Vorbedingung: Bildungsstelle nutzt app.ampel"
    monkeypatch.setattr(trip_report, "ampel_mit_bezug", huelle)
    return gebildet


def _briefing(monkeypatch, stage_stats: dict, email_format: str) -> str:
    """Abend-Briefing Alpen-Trekking ueber ``NotificationService``; Klartext-
    Teil der Mail bzw. bei ``compact`` der Kompakt-Text."""
    from app.loader import load_trip
    from services.notification_service import NotificationService, TripReportRequest
    from tests.helpers.transport_mitschrift import aufzeichner_installieren
    from tests.tdd._einstellung_auslieferung_fixtures import TRANSPORT_ENV, frisches_profil

    for k, v in TRANSPORT_ENV.items():
        monkeypatch.setenv(k, v)
    mit = aufzeichner_installieren(monkeypatch)
    daten = copy.deepcopy(_trip_daten("alpen-trekking"))
    daten["report_config"]["email_format"] = email_format
    with freeze_time(JETZT_UTC):
        uid = frisches_profil()
        trip = load_trip(daten, user_id=uid)
        assert trip is not None, "Vorbedingung: Trip-JSON laedt"
        rc = trip.report_config
        assert rc.email_format == email_format, f"Vorbedingung Mailformat: {rc.email_format}"
        anfrage = TripReportRequest(
            trip=trip, report_type="evening", segment_weather=[_segment()],
            trip_tz=TZ, night_weather=_nacht(), stage_name="E1",
            stage_stats=stage_stats, report_config=rc, display_config=trip.display_config,
            send_email=True, send_sms=False, send_telegram=False, send_premium_sms=False,
        )
        ergebnis = NotificationService(user_id=uid).send_trip_report(anfrage)
    assert ergebnis.sent, f"Vorbedingung: Briefing versendet: {ergebnis}"
    mail = mit.sendungen("email")
    assert len(mail) == 1, f"Vorbedingung: genau eine Mail: {mit!r}"
    # Kompakt: reiner Text, liegt im Mail-Text (kein HTML-Teil, kein Klartext-Anhang).
    teil = "body" if email_format == "compact" else "plain_text_body"
    return mail[0][teil]


def _zeile(text: str, enthaelt: str) -> str:
    z = [l.strip() for l in text.splitlines() if enthaelt in l]
    assert len(z) == 1, f"Vorbedingung: genau eine Zeile mit {enthaelt!r}: {text!r}"
    return z[0]


def _stats_2400() -> dict:
    from tests.tdd.test_2799_s7b1a_bezug import _etappe, _stage_stats

    stats = _stage_stats(_etappe(1800, 2400))
    assert stats["max_elevation_m"] == 2400, f"Vorbedingung Kennzahlen: {stats}"
    return stats


def _uebergeben_absolut(gebildet: list[dict]) -> None:
    assert gebildet, "Vorbedingung: das Trip-Briefing bildet die Ampel mit Bezug"
    fz = gebildet[-1]["metrics"]["freezing_level"]["lower"]
    assert {k: v for k, v in fz.items() if v is not None} == ABSOLUT_2400, fz


# ---------------------------------------------------------------------------
# AC-1: Klartext uebernimmt die uebergebene Ampel
# ---------------------------------------------------------------------------

def test_ac1_klartext_verwendet_die_uebergebene_ampel(monkeypatch):
    _aktiviert(monkeypatch)
    gebildet = _kennzeichen_huelle(monkeypatch)

    plain = _briefing(monkeypatch, _stats_2400(), "full")
    _uebergeben_absolut(gebildet)
    assert _zeile(plain, "Wind >").startswith("Wind >5 km/h"), (
        "Klartext muss die vom Trip-Briefing uebergebene (bezugsbereinigte) Ampel "
        f"verwenden, nicht selbst aufloesen: {_zeile(plain, 'Wind >')!r}")

    # Gegenprobe: ohne Hoehenangabe entfaellt der Bezug (Nullgradgrenze ungestuft).
    ohne = _briefing(monkeypatch, {}, "full")
    assert "freezing_level" not in gebildet[-1]["metrics"], sorted(gebildet[-1]["metrics"])
    assert _zeile(ohne, "Wind >").startswith("Wind >30 km/h"), _zeile(ohne, "Wind >")


# ---------------------------------------------------------------------------
# AC-2: Kompakt uebernimmt die uebergebene Ampel
# ---------------------------------------------------------------------------

def test_ac2_kompakt_verwendet_die_uebergebene_ampel(monkeypatch):
    _aktiviert(monkeypatch)
    gebildet = _kennzeichen_huelle(monkeypatch)

    kompakt = _briefing(monkeypatch, _stats_2400(), "compact")
    _uebergeben_absolut(gebildet)
    assert _zeile(kompakt, "Wind >").startswith("!!! Wind >5 km/h"), (
        "Kompakt-Mail muss die vom Trip-Briefing uebergebene (bezugsbereinigte) Ampel "
        f"verwenden, nicht selbst aufloesen: {_zeile(kompakt, 'Wind >')!r}")

    ohne = _briefing(monkeypatch, {}, "compact")
    assert "freezing_level" not in gebildet[-1]["metrics"], sorted(gebildet[-1]["metrics"])
    assert _zeile(ohne, "Wind >").startswith("! Wind >30 km/h"), _zeile(ohne, "Wind >")


# ---------------------------------------------------------------------------
# AC-3: neue Einstiege mit Pflicht-ampel, bisherige Einstiege unveraendert
# ---------------------------------------------------------------------------

def _direkt_eingaben():
    from app.ampel import resolve_ampel
    from app.loader import load_trip
    from output.renderers.trip_report import TripReportFormatter
    from tests.tdd._einstellung_auslieferung_fixtures import frisches_profil

    trip = load_trip(copy.deepcopy(_trip_daten("alpen-trekking")), user_id=frisches_profil())
    dc = trip.display_config
    seg = _segment()
    tabellen = [TripReportFormatter()._extract_hourly_rows(seg, dc, ampel=resolve_ampel(dc))]
    return dc, [seg], tabellen


def _plain_kw(dc, segs, tabellen) -> dict:
    return dict(segments=segs, seg_tables=tabellen, trip_name="S7b1b", report_type="evening",
                dc=dc, night_rows=[], changes=None, stage_name="E1", stage_stats=None,
                multi_day_trend=None, compact_summary=None, tz=TZ, friendly_keys=set())


def _compact_kw(dc, segs, _tabellen) -> dict:
    return dict(segments=segs, dc=dc, multi_day_trend=None, stability_result=None, tz=TZ,
                report_type="evening", trip_name="S7b1b", stage_name="E1", stage_stats=None)


def _kenn_ampel(dc) -> dict:
    from app.ampel import resolve_ampel

    ampel = resolve_ampel(dc)
    ampel["metrics"]["wind"]["upper"] = dict(KENN_WIND)
    return ampel


_EINSTIEGE = {
    "plain": ("render_plain", "render_plain_mit_ampel", _plain_kw,
              "Wind >30 km/h", "Wind >5 km/h"),
    "compact": ("render_compact", "render_compact_mit_ampel", _compact_kw,
                "! Wind >30 km/h", "!!! Wind >5 km/h"),
}


def _modul(art: str):
    import importlib

    return importlib.import_module(f"output.renderers.email.{art}")


@pytest.mark.parametrize("art", sorted(_EINSTIEGE))
def test_ac3_neuer_einstieg_verlangt_ampel(art):
    _alt, neu, kw, _o, _m = _EINSTIEGE[art]
    einstieg = getattr(_modul(art), neu)
    dc, segs, tabellen = _direkt_eingaben()
    param = inspect.signature(einstieg).parameters["ampel"]
    assert param.kind is inspect.Parameter.KEYWORD_ONLY, param
    assert param.default is inspect.Parameter.empty, f"{neu}: ampel ohne Default: {param}"
    with pytest.raises(TypeError):
        einstieg(**kw(dc, segs, tabellen))


@pytest.mark.parametrize("art", sorted(_EINSTIEGE))
def test_ac3_bisheriger_einstieg_wie_neu_mit_eigener_ampel_und_ampel_wirkt(monkeypatch, art):
    from app.ampel import resolve_ampel

    alt, neu, kw, ohne_marke, mit_marke = _EINSTIEGE[art]
    modul = _modul(art)
    _aktiviert(monkeypatch)
    dc, segs, tabellen = _direkt_eingaben()
    with freeze_time(JETZT_UTC):
        bisher = getattr(modul, alt)(**kw(dc, segs, tabellen))
        gleich = getattr(modul, neu)(**kw(dc, segs, tabellen), ampel=resolve_ampel(dc))
        mit = getattr(modul, neu)(**kw(dc, segs, tabellen), ampel=_kenn_ampel(dc))
    assert _zeile(bisher, "Wind >").startswith(ohne_marke), _zeile(bisher, "Wind >")
    assert gleich == bisher, f"{neu}(ampel=resolve_ampel(dc)) muss byte-gleich zu {alt} sein"
    assert _zeile(mit, "Wind >").startswith(mit_marke), (
        f"{neu} muss das uebergebene ampel verwenden: {_zeile(mit, 'Wind >')!r}")


@pytest.mark.parametrize("art", sorted(_EINSTIEGE))
def test_ac3_bisheriger_einstieg_spiegelt_signatur_ohne_ampel(art):
    alt, neu, _kw, _o, _m = _EINSTIEGE[art]
    modul = _modul(art)
    ziel = inspect.signature(getattr(modul, neu))
    erwartet = [p for p in ziel.parameters.values() if p.name != "ampel"]
    assert list(inspect.signature(getattr(modul, alt)).parameters.values()) == erwartet


# ---------------------------------------------------------------------------
# AC-5: Signaturen der Mail-Einstiege
# ---------------------------------------------------------------------------

def _form(sig: inspect.Signature) -> list[tuple[str, str, bool]]:
    return [(p.name, p.kind.name, p.default is not inspect.Parameter.empty)
            for p in sig.parameters.values()]


def test_ac5_render_email_mit_ampel_zeigt_pflicht_ampel_ohne_renderer_parameter():
    from output.renderers.email import _render_email, render_email_mit_ampel

    sig = inspect.signature(render_email_mit_ampel)
    namen = set(sig.parameters)
    assert not namen & set(RENDERER_PARAMS), f"Renderer-Parameter sichtbar: {namen}"
    ampel = sig.parameters["ampel"]
    assert ampel.kind is inspect.Parameter.KEYWORD_ONLY and ampel.default is inspect.Parameter.empty
    # Die Renderer-Parameter existieren am Ziel (Weiche fuer alle drei Teile).
    assert set(RENDERER_PARAMS) <= set(inspect.signature(_render_email).parameters), (
        "_render_email muss html_renderer, plain_renderer und compact_renderer annehmen")


def test_ac5_render_email_signatur_unveraendert():
    from output.renderers.email import render_email

    assert _form(inspect.signature(render_email)) == RENDER_EMAIL_HEUTE
