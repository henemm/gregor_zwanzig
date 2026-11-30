"""TDD RED -- Issue #3515: Gewitter in der HTML-Mail bei Roh als Ampelpunkt.

SPEC: docs/specs/modules/fix_3515_gewitter_roh_ampelpunkt.md (AC-1 bis AC-8)
Soll: feat_3122_was_steht_wo Teil A Nr. 4 / #3260 T1: Gewitter ist in jeder
HTML-Ausgabe der E-Mail-Stelle ein Ampelpunkt, in jedem Text das Stufenwort,
in Roh und Einfach gleich.

RED-Ursache (heute): ``metric_catalog.STELLEN_FORMEN["thunder"]["email"]["html"]``
ist ``FormPaar("wort", "ampelpunkt")`` und ``email.helpers.fmt_val`` /
``compare_html`` waehlen bei Roh das Wort ("hoch · CAPE") statt des Punkts.

Kein Mock-Theater: echte Fusion (``_fuse_thunder_levels``), echter
Trip-Formatierer (``TripReportFormatter.format_email``), echter Orts-Vergleich
(``render_compare_email``), echte Validatoren (``validate_message``).
Der Ampelpunkt wird an der Ausgabe von ``_ampel_dot_css`` erkannt:
``border-radius:50%;background:<Fuellfarbe>;box-shadow:0 0 0 3px <Ring>`` (bei
Hagel zusaetzlich der aeussere Ring ``, 0 0 0 6px <_HAIL_RING_COLOR>``).
"""
from __future__ import annotations

import copy
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from app.ampel import resolve_ampel  # noqa: E402
from app.metric_catalog import build_default_display_config, form  # noqa: E402
from app.user import ComparisonResult, LocationResult, SavedLocation  # noqa: E402
from output.metric_format import _AMPEL_DOT_COLORS, _HAIL_RING_COLOR  # noqa: E402
from output.renderers.comparison import render_compare_email  # noqa: E402
from output.renderers.email.helpers import _ampel_dot_css, _thunder_band  # noqa: E402
from output.renderers.trip_report import TripReportFormatter  # noqa: E402
from tests.helpers.ampel_allgemein import PRESET_ALLGEMEIN  # noqa: E402
from tests.tdd import test_thunder_origin_trip_hour_table as T  # noqa: E402
from tests.tdd import test_validator_genau_eine_form as V  # noqa: E402

PUNKT = "border-radius:50%;background:"
HAGEL_RING = f"0 0 0 6px {_HAIL_RING_COLOR}"
WORTE = ("kein", "leicht", "mittel", "hoch")
MODI = ("raw", "simplified")
HOOKS = Path(__file__).resolve().parents[2] / ".claude" / "hooks"


# --------------------------------------------------------------------------- #
# Bausteine
# --------------------------------------------------------------------------- #
def _dc(mode: str, ampel: dict | None = None):
    dc = build_default_display_config()
    for m in dc.metrics:
        if m.metric_id == "thunder":
            m.format_mode = mode
    if ampel is not None:
        dc.ampel = ampel
    return dc


def _tag_punkte(cape=3000.0, hagel_14=True):
    p14 = T._dp(14, cape=cape, cin=5.0)
    p15 = T._dp(15, cape=cape, cin=5.0)
    p14.hail_flag = True if hagel_14 else None
    return [p14, p15]


def _nacht_punkte(cape=3000.0):
    pts = [T._dp(h, cape=cape, cin=5.0) for h in (18, 20, 22)]
    pts += [T._dp(h, tag=date(2026, 8, 21), cape=cape, cin=5.0) for h in (0, 2, 4)]
    pts[0].hail_flag = True
    T._reihe(pts)
    return T.NormalizedTimeseries(
        meta=T.ForecastMeta(provider=T.Provider.OPENMETEO, model="test", grid_res_km=1.0), data=pts)


def _trip_html(mode: str, *, cape=3000.0, ampel: dict | None = None, hagel=True) -> str:
    seg = T._segment(_tag_punkte(cape, hagel), start_h=6, end_h=16)
    bericht = TripReportFormatter().format_email(
        [seg], "Test-Trip", "evening", display_config=_dc(mode, ampel),
        night_weather=_nacht_punkte(cape), tz=T._TZ, stage_name=T._ETAPPE)
    return bericht.email_html


def _trip_bericht(mode: str):
    seg = T._segment(_tag_punkte(), start_h=6, end_h=16)
    return TripReportFormatter().format_email(
        [seg], "Test-Trip", "evening", display_config=_dc(mode), tz=T._TZ,
        stage_name=T._ETAPPE)


def _thdr_zellen(html: str) -> list[str]:
    """Inhalte aller Thdr-Datenzellen (ohne Platzhalter) in Dokumentreihenfolge."""
    zellen: list[str] = []
    for tab in re.findall(r"<table\b.*?</table>", html, re.S):
        kopf = [re.sub(r"<[^>]+>", "", k).strip()
                for k in re.findall(r"<th\b[^>]*>(.*?)</th>", tab, re.S)]
        if "Thdr" not in kopf:
            continue
        i = kopf.index("Thdr")
        for tr in re.findall(r"<tr\b[^>]*>(.*?)</tr>", tab, re.S):
            tds = re.findall(r"<td\b[^>]*>(.*?)</td>", tr, re.S)
            if len(tds) > i and tds[i].strip() not in ("", "–", "-"):
                zellen.append(tds[i].strip())
    return zellen


def _teile(html: str) -> tuple[list[str], list[str]]:
    """(Etappen-Stundentabelle, Nachttabelle) -- Nacht = Tabelle(n) nach der Ueberschrift."""
    marker = html.index("🌙")
    return _thdr_zellen(html[:marker]), _thdr_zellen(html[marker:])


def _erwarteter_punkt(level, ampel: dict, *, hagel: bool) -> str:
    return _ampel_dot_css(_thunder_band(level, ampel=ampel), hail=hagel)


def _orte_ergebnis(cape=3000.0) -> ComparisonResult:
    def ort(oid: str, name: str, hagel: bool) -> LocationResult:
        pts = [T._dp(14, cape=cape, cin=5.0)]
        pts[0].hail_flag = True if hagel else None
        T._reihe(pts)
        return LocationResult(
            location=SavedLocation(id=oid, name=name, lat=T._LAT, lon=T._LON, elevation_m=1000),
            score=50, hourly_data=pts)

    return ComparisonResult(
        locations=[ort("a", "Alpenort", True), ort("b", "Talort", False)],
        time_window=(12, 20), target_date=date(2026, 8, 6),
        created_at=datetime(2026, 8, 5, 18, 0))


def _compare(einfach: bool, preset: dict | None = None, *, hourly=False, cape=3000.0):
    return render_compare_email(
        _orte_ergebnis(cape), enabled_metrics=["thunder_max"], hourly_enabled=hourly,
        preset=preset or PRESET_ALLGEMEIN, metric_formats={"thunder_max": einfach})


def _gewitter_zeile(html: str) -> list[str]:
    import html as h

    rest = html.split(">Gewitter</td>", 1)[1].split("</tr>", 1)[0]
    return [h.unescape(z) for z in re.findall(r"<td[^>]*>(.*?)</td>", rest, re.S)]


def _ohne_wort(zelle: str) -> bool:
    text = re.sub(r"<[^>]+>", "", zelle)
    return not any(w in text for w in WORTE)


# --------------------------------------------------------------------------- #
# AC-1: Trip Etappen-Stundentabelle, Roh -> Ampelpunkt (Hagel Doppelring)
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("mode", MODI)
def test_ac1_trip_stundentabelle_zeigt_ampelpunkt_statt_wort(mode):
    """AC-1: Given ein Trip mit Gewitter (Roh bzw. Einfach) und Hagel in einer
    Stunde / When die Trip-Mail als HTML gerendert wird / Then zeigt jede
    Gewitter-Zelle der Etappen-Stundentabelle den Ampelpunkt (Doppelring bei
    Hagel) und kein Stufenwort."""
    etappe, _ = _teile(_trip_html(mode))
    assert etappe, "Testaufbau: keine Gewitter-Zellen in der Etappen-Stundentabelle"
    ampel = resolve_ampel(_dc(mode))
    mit = _erwarteter_punkt(T.ThunderLevel.HIGH, ampel, hagel=True)
    ohne = _erwarteter_punkt(T.ThunderLevel.HIGH, ampel, hagel=False)
    for z in etappe:
        assert PUNKT in z and _ohne_wort(z), f"{mode}: Wort statt Ampelpunkt: {z!r}"
    assert mit in etappe, f"{mode}: Hagel-Stunde ohne Doppelring: {etappe!r}"
    assert ohne in etappe and HAGEL_RING in mit and HAGEL_RING not in ohne


# --------------------------------------------------------------------------- #
# AC-2: Nachttabelle Spalte Thdr
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("mode", MODI)
def test_ac2_nachttabelle_thdr_zeigt_ampelpunkt(mode):
    """AC-2: Given ein Trip mit Gewitter und Nachttabelle / When die HTML-Mail
    gerendert wird / Then zeigt die Spalte Thdr der Nachttabelle den Ampelpunkt
    statt des Stufenworts."""
    _, nacht = _teile(_trip_html(mode))
    assert nacht, "Testaufbau: keine Gewitter-Zellen in der Nachttabelle"
    for z in nacht:
        assert PUNKT in z and _ohne_wort(z), f"{mode}: Nacht-Zelle mit Wort: {z!r}"


# --------------------------------------------------------------------------- #
# AC-3: Orts-Vergleich, Zeile Gewitter
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("einfach", [False, True], ids=["roh", "einfach"])
def test_ac3_orte_vergleichstabelle_gewitterzeile_zeigt_punkt_je_ort(einfach):
    """AC-3: Given ein Orts-Vergleich mit Gewitter (Roh bzw. Einfach) / When
    die HTML-Mail gerendert wird / Then zeigt die Zeile "Gewitter" je Ort den
    Ampelpunkt, kein Wort."""
    html, _ = _compare(einfach)
    zellen = _gewitter_zeile(html)
    assert len(zellen) == 2, zellen
    for z in zellen:
        assert PUNKT in z and _ohne_wort(z), f"einfach={einfach}: Wort statt Punkt: {z!r}"


# --------------------------------------------------------------------------- #
# AC-4: Texte, Telegram, Stundenverlauf bleiben Stufenwort (Roh == Einfach)
# --------------------------------------------------------------------------- #
def test_ac4_texte_und_telegram_behalten_stufenwort_in_beiden_modi():
    """AC-4: Given Gewitter auf Roh oder Einfach / When Text-Mail, Telegram,
    Orts-Vergleich-Text erzeugt werden / Then zeigen sie weiter das Stufenwort
    inkl. Signal-Zusatz, in Roh und Einfach gleich."""
    roh, einf = _trip_bericht("raw"), _trip_bericht("simplified")
    zr, ze = T._zeile(roh.email_plain, "14"), T._zeile(einf.email_plain, "14")
    assert "hoch" in zr and "· CAPE" in zr and PUNKT not in zr, zr
    assert zr == ze, f"Text Roh/Einfach verschieden: {zr!r} vs {ze!r}"
    for b in (roh, einf):
        block = next(x for x in b.telegram_bubbles if "<pre>" in x)
        assert "hoch" in block and "CAPE" in block, block
    assert "hoch" in " ".join(roh.telegram_bubbles)
    _, plain_roh = _compare(False)
    _, plain_einf = _compare(True)
    zeile_roh = [z for z in plain_roh.split("\n") if "Gewitter:" in z]
    assert zeile_roh and all("hoch" in z for z in zeile_roh), plain_roh
    assert zeile_roh == [z for z in plain_einf.split("\n") if "Gewitter:" in z]


def test_ac4_orte_stundenverlauf_bleibt_wort():
    """AC-4: der Orte-Stundenverlauf (HTML) zeigt weiter das Stufenwort."""
    html, _ = _compare(False, hourly=True)
    assert "Stundenverlauf" in html or "hourly" in html.lower(), "Testaufbau: kein Stundenverlauf"
    hourly = html.split(">Gewitter</td>", 1)[1].split("</tr>", 1)[1]
    assert re.search(r">\s*hoch[^<]*<", hourly), "Stundenverlauf muss das Stufenwort zeigen"


# --------------------------------------------------------------------------- #
# AC-5: Roh- und Einfach-Zelle byte-gleich
# --------------------------------------------------------------------------- #
def test_ac5_html_gewitterzelle_roh_und_einfach_byte_gleich():
    """AC-5: Given dieselben Gewitterdaten / When die HTML-Mail mit Roh und mit
    Einfach gerendert wird / Then ist die Gewitterzelle byte-gleich (Trip
    Stundentabelle, Nachttabelle, Orts-Vergleich)."""
    roh, einf = _teile(_trip_html("raw")), _teile(_trip_html("simplified"))
    assert roh[0] and roh[1], "Testaufbau: Zellen fehlen"
    assert roh == einf, f"Trip Roh/Einfach verschieden: {roh!r} vs {einf!r}"
    assert _gewitter_zeile(_compare(False)[0]) == _gewitter_zeile(_compare(True)[0])


# --------------------------------------------------------------------------- #
# AC-6: Katalog ist die Formquelle
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("mode", MODI)
def test_ac6_katalog_gewitter_email_html_ist_in_beiden_modi_ampelpunkt(mode):
    """AC-6: Given der Metrik-Katalog / When die Form fuer Gewitter, E-Mail,
    HTML in Roh und Einfach abgefragt wird / Then ist sie Ampelpunkt; der Text
    bleibt Stufenwort."""
    assert form("thunder", "email", "html", mode) == "ampelpunkt"
    assert form("thunder", "email", "text", mode) == "wort"


# --------------------------------------------------------------------------- #
# AC-7: Validator
# --------------------------------------------------------------------------- #
def test_ac7_renderer_ausnahmen_sind_leer():
    """AC-7: Given die Mail-Validatoren / Then fuehren sie keine
    Renderer-Ausnahme mehr (RENDERER_AUSNAHMEN leer, Hoechststand 0)."""
    soll = V._lade(HOOKS / "_soll_aus_konfiguration.py", "_soll_3515")
    assert dict(soll.RENDERER_AUSNAHMEN) == {}, sorted(soll.RENDERER_AUSNAHMEN)
    assert V.HOECHSTSTAND_AUSNAHMEN == 0


def test_ac7_wort_in_roh_gewitterzelle_html_wird_gemeldet_trip(monkeypatch):
    """AC-7: Given eine echte Trip-Mail auf Roh / When in der HTML-Gewitterzelle
    das Stufenwort steht / Then meldet der Validator es als Fehler; die echte
    (unveraenderte) Mail besteht."""
    bmv = V._lade(HOOKS / "briefing_mail_validator.py", "bmv_3515")
    soll = V._lade(HOOKS / "_soll_aus_konfiguration.py", "_soll_3515_trip")
    mail = V.trip_mail(monkeypatch, "raw")
    assert V.pruefe_trip(bmv, soll, mail) == []
    fehler = V.pruefe_trip(bmv, soll, mail, html=V.tabelle_zelle(mail["html"], "Zeit", "Thdr", "leicht"))
    assert V._darstellung(fehler, "Etappen-Stundentabelle", "HTML", "Thdr"), fehler


def test_ac7_wort_in_roh_gewitterzelle_html_wird_gemeldet_orte():
    """AC-7 (Orts-Vergleich): Wort in der Roh-HTML-Gewitterzelle ist ein Fehler."""
    esv = V._lade(HOOKS / "email_spec_validator.py", "esv_3515")
    mail = V.orte_mail("raw")
    ok, fehler = V.pruefe_orte(esv, mail, html=V.uebersicht_zelle(mail["html"], "Gewitter", "leicht"))
    assert not ok and V._darstellung(fehler, "Vergleichstabelle", "HTML", "Gewitter"), fehler


# --------------------------------------------------------------------------- #
# AC-8: zwei Nutzer, zwei Ampel-Vorlagen
# --------------------------------------------------------------------------- #
ORANGE, ROT = _AMPEL_DOT_COLORS["orange"][0], _AMPEL_DOT_COLORS["red"][0]


def test_ac8_trip_zwei_nutzer_je_eigene_ampelfarbe():
    """AC-8 (Trip): Given Nutzer A (Roh, Vorlage allgemein: mittel = orange) und
    Nutzer B (Einfach, Vorlage wassersport: mittel = rot) / When beide
    HTML-Mails entstehen / Then zeigt jede den Punkt in der Farbe der eigenen
    Ampel, keiner sieht die Farbe des anderen."""
    a = _teile(_trip_html("raw", cape=1500.0, ampel={"template": "allgemein"}))
    b = _teile(_trip_html("simplified", cape=1500.0, ampel={"template": "wassersport"}))
    assert a[0] and a[1] and b[0] and b[1], "Testaufbau: Zellen fehlen"
    for z in (*a[0], *a[1]):
        assert f"background:{ORANGE}" in z and ROT not in z, f"Nutzer A: {z!r}"
    for z in (*b[0], *b[1]):
        assert f"background:{ROT}" in z and ORANGE not in z, f"Nutzer B: {z!r}"


def test_ac8_orte_zwei_nutzer_je_eigene_ampelfarbe():
    """AC-8 (Orts-Vergleich): zwei Nutzer, zwei Vorlagen, Roh gegen Einfach."""
    allg = {"schedule": "manual", "display_config": {"ampel": {"template": "allgemein"}}}
    wasser = {"schedule": "manual", "display_config": {"ampel": {"template": "wassersport"}}}
    a = _gewitter_zeile(_compare(False, copy.deepcopy(allg), cape=1500.0)[0])
    b = _gewitter_zeile(_compare(True, copy.deepcopy(wasser), cape=1500.0)[0])
    assert len(a) == len(b) == 2
    for z in a:
        assert f"background:{ORANGE}" in z and ROT not in z, f"Nutzer A (Roh): {z!r}"
    for z in b:
        assert f"background:{ROT}" in z and ORANGE not in z, f"Nutzer B (Einfach): {z!r}"


# --------------------------------------------------------------------------- #
# Abgrenzung Alarm-Mail (Adversary F001): Alarm-HTML bleibt bei Roh Wort,
# bei Einfach Ampelpunkt -- der Fix fuer die Briefing-Mail darf das nicht kippen.
# --------------------------------------------------------------------------- #
def _alarm_gewitter_zelle(mode: str) -> str:
    from output.renderers.alert.model import AlertEvent, AlertHourRow, AlertMessage
    from output.renderers.alert.render import render_email

    stunde = AlertHourRow("17:00", 1.0, 3.0)
    gewitter = AlertEvent(
        metric_id="thunder", threshold=1.0, cmp="über", occurred_at=stunde.time,
        km_from=8.0, km_to=14.0, segment_id="3", stage_number=3,
        value_from=stunde.value_from, value_to=stunde.value_to, hours=(stunde,),
        hours_range=(stunde.time, stunde.time), hours_capped=False,
    )
    fm = {"thunder": mode}
    msg = AlertMessage(trip_short="GR20", stand_at="06:00", events=(gewitter,),
                       ampel=resolve_ampel(None), format_modes={"email": fm, "telegram": fm})
    html, _plain = render_email(msg)
    zellen = re.findall(r"<tr><td[^>]*>17:00</td><td[^>]*>(.*?)</td></tr>", html)
    assert len(zellen) == 1, f"Testaufbau: Gewitter-Stundenzeile fehlt: {zellen!r}"
    return zellen[0]


def test_f001_alarm_html_gewitter_einfach_ampelpunkt_roh_wort():
    """F001: Given eine Alarm-Mail mit Gewitter-Stundenzeile (leicht -> hoch) /
    When sie mit Einfach bzw. Roh als HTML gerendert wird / Then zeigt Einfach
    je Wert den Ampelpunkt ohne Stufenwort und Roh das Stufenwort ohne Punkt
    (echter Alarm-Renderer ``render_email``)."""
    einfach = _alarm_gewitter_zelle("simplified")
    assert einfach.count(PUNKT) == 2 and _ohne_wort(einfach), einfach
    roh = _alarm_gewitter_zelle("raw")
    assert PUNKT not in roh and roh == "leicht → hoch", roh
