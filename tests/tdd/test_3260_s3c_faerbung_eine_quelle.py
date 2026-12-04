"""#3260 S3c: Faerbung aus einer Quelle -- gefuehlte Temperatur, UV, Neuschnee.

SPEC: docs/specs/modules/feat_3260_s3c_faerbung_eine_quelle.md (AC-1 bis AC-11).
Kontext: docs/context/feat-3260-s3c-faerbung-eine-quelle.md.

Alle Faerbe-Nachweise laufen ueber die echten Renderer (Trip: echter Versandweg
``NotificationService`` mit Transport-Aufzeichner aus dem S7a1-Test; Orte:
``render_compare_email``/``render_compare_telegram``) und pruefen, was der
Nutzer sieht: den Hintergrund der HTML-Zelle bzw. den Ampelpunkt der
Telegram-Zeile. Soll-Farben sind Literale (``design_tokens._TONE_CSS``, von
Hand, wie im S7a1-Test). Kein ``Mock()``/``patch()``/``MagicMock``; einzige
Laufzeit-Naht ist ``monkeypatch`` auf die echten Konstanten in ``app.ampel``
(AC-9: die Faerbung folgt ``faerbt_an``).

Grenzen aus ``src/app/ampel_templates.py`` (nur gelesen):
  allgemein       wind_chill unten gelb <0, orange <-5, rot <-15
                  uv_index oben gelb 3, orange 6, rot 8
                  fresh_snow oben gelb 10, orange 20, rot 30
  alpen-trekking  wind_chill unten gelb <-2, orange <-8, rot <-15
                  uv_index oben gelb 6, orange 8, rot 10
                  fresh_snow oben gelb 5, orange 10, rot 20
"""
from __future__ import annotations

import importlib.util
import re
from datetime import date, datetime
from pathlib import Path

import pytest
from freezegun import freeze_time

import app.ampel
from tests.tdd.test_2799_s7a1_ampel_ableitung import (
    DAY,
    GOLDEN_DIR,
    JETZT_UTC,
    MONTH,
    YEAR,
    ZELLE_BG,
    _etappen_zellen,
    _orte_uebersicht,
    _punkt,
    _text,
    _trip_daten,
    _trip_senden,
)

HOOKS = Path(__file__).resolve().parents[2] / ".claude" / "hooks"
GELB, ORANGE = ZELLE_BG["yellow"], ZELLE_BG["orange"]

#: Spaltenkoepfe der Stundentabellen (``col_label`` des Katalogs).
FEELS, UV, NEWSN, SUN = "Feels", "UV", "NewSn", "Sun"


# ---------------------------------------------------------------------------
# Trip: Stunden- und Nachttabelle
# ---------------------------------------------------------------------------

_TD = re.compile(r'<td\b([^>]*)data-label="([^"]+)"[^>]*>(.*?)</td>', re.DOTALL)


def _tabelle_zellen(tabelle: str) -> list[dict[str, tuple[str, str | None]]]:
    zeilen = []
    for tr in re.findall(r"<tr\b[^>]*>(.*?)</tr>", tabelle, re.DOTALL):
        zellen = {}
        for attrs, label, inhalt in _TD.findall(tr):
            bg = re.search(r"background:(#[0-9a-fA-F]{6})", attrs)
            zellen[label] = (_text(inhalt), bg.group(1).lower() if bg else None)
        if "Time" in zellen:
            zeilen.append(zellen)
    return zeilen


def _nacht_zellen(html: str) -> list[dict[str, tuple[str, str | None]]]:
    """Nachttabelle der Trip-Mail (Desktop, erste Tabelle nach "Nacht am Ziel")."""
    m = re.search(r"Nacht am Ziel.*?(<table data-table=\"resp\".*?</table>)", html, re.DOTALL)
    assert m, "Vorbedingung: Nachttabelle im HTML-Teil"
    zeilen = _tabelle_zellen(m.group(1))
    assert zeilen, "Vorbedingung: Zeilen in der Nachttabelle"
    return zeilen


def _spalte(zeilen, label: str) -> list[tuple[str, str | None]]:
    werte = [z[label] for z in zeilen if label in z]
    assert werte, f"Vorbedingung: Spalte {label} in der Tabelle: {sorted(zeilen[0])}"
    return werte


def _trip(monkeypatch, vorlage="allgemein", daten=None, **wetter) -> dict[str, str]:
    return _trip_senden(monkeypatch, daten or _trip_daten(vorlage), **wetter)


#: Warnwetter Trip: gefuehlt -3 (allgemein gelb), UV 5 (gelb), Neuschnee 12 (gelb).
_TRIP_WARN = dict(wind_chill_c=-3.0, uv_index=5.0, snow_new_24h_cm=12)


def test_ac1_gefuehlte_temperatur_stundentabelle_gefaerbt(monkeypatch):
    """AC-1: gefuehlte Temperatur -3 °C liegt unter der gelben Grenze 0 der
    Vorlage allgemein -> die Zelle der Stundentabelle ist gelb.
    RED heute: Bestandsausnahme ``stundentabelle`` laesst sie ungefaerbt."""
    zeilen = _etappen_zellen(_trip(monkeypatch, **_TRIP_WARN)["html"])
    feels = _spalte(zeilen, FEELS)
    assert all(text == "-3.0" for text, _bg in feels), f"Vorbedingung Wert: {feels}"
    assert all(bg == GELB for _t, bg in feels), (
        f"Kanal E-Mail (Trip-Stundentabelle): gefühlte Temperatur -3 °C < 0 (allgemein gelb) "
        f"muss gelb {GELB} sein, ist {feels}")


def test_ac3_uv_und_neuschnee_stundentabelle_gefaerbt(monkeypatch):
    """AC-3: UV 5 (>= 3) und Neuschnee 12 cm (>= 10) -> beide Zellen gelb,
    gleichermassen wie die gefuehlte Temperatur."""
    zeilen = _etappen_zellen(_trip(monkeypatch, **_TRIP_WARN)["html"])
    fehler = []
    for label, wert in ((UV, "5.0"), (NEWSN, "12")):
        zellen = _spalte(zeilen, label)
        assert all(text == wert for text, _bg in zellen), f"Vorbedingung {label}: {zellen}"
        if not all(bg == GELB for _t, bg in zellen):
            fehler.append(f"{label} {wert}: erwartet gelb {GELB}, ist {zellen}")
    assert not fehler, "Kanal E-Mail (Trip-Stundentabelle):\n" + "\n".join(fehler)


def _neuschnee_stufe_allgemein(text: str) -> str | None:
    """Stufe eines Neuschnee-Werts nach allgemein (oben 10/20/30), von Hand."""
    wert = float(text)
    return (ZELLE_BG["red"] if wert >= 30 else ORANGE if wert >= 20
            else GELB if wert >= 10 else None)


def test_ac2_nachttabelle_faerbt_alle_drei(monkeypatch):
    """AC-2: auch die Nachttabelle (dieselbe Tabellenfunktion) faerbt
    gefuehlte Temperatur, UV und Neuschnee in der Ampelfarbe."""
    zeilen = _nacht_zellen(_trip(monkeypatch, **_TRIP_WARN)["html"])
    fehler = []
    for text, bg in _spalte(zeilen, FEELS):
        if bg != GELB:
            fehler.append(f"Feels {text}: erwartet gelb {GELB}, ist {bg}")
    for text, bg in _spalte(zeilen, UV):
        if bg != GELB:
            fehler.append(f"UV {text}: erwartet gelb {GELB}, ist {bg}")
    for text, bg in _spalte(zeilen, NEWSN):
        soll = _neuschnee_stufe_allgemein(text)
        assert soll is not None, f"Vorbedingung: Neuschnee {text} im Warnbereich"
        if bg != soll:
            fehler.append(f"NewSn {text}: erwartet {soll}, ist {bg}")
    assert not fehler, "Kanal E-Mail (Trip-Nachttabelle):\n" + "\n".join(fehler)


# ---------------------------------------------------------------------------
# AC-7: zwei Nutzer, gleiche Werte, eigene Ampel
# ---------------------------------------------------------------------------

#: gefuehlt -6, UV 5, Neuschnee 12 -- Stufe je Vorlage verschieden.
_TRIP_AC7 = dict(wind_chill_c=-6.0, uv_index=5.0, snow_new_24h_cm=12)
#: Abo-Override: Vorlage allgemein, UV schaerfer (gelb 2, orange 4) -> UV 5 orange.
_UV_OVERRIDE = {"template": "allgemein", "metrics": {
    "uv_index": {"upper": {"yellow": 2, "orange": 4, "red": 9}}}}


def _trip_mit_override() -> dict:
    daten = _trip_daten("allgemein")
    daten["display_config"]["ampel"] = _UV_OVERRIDE
    return daten


def test_ac7_trip_zwei_nutzer_eigene_stufen(monkeypatch):
    """AC-7 (Trip): drei Nutzer (je eigenes frisches Profil, nie "default")
    mit gleichem Wetter: allgemein, alpen-trekking und allgemein mit
    UV-Override zeigen jeweils die Stufe ihrer eigenen Ampel."""
    from app.ampel import validate_ampel

    assert not validate_ampel(_UV_OVERRIDE), "Vorbedingung: Abo-Override gültig"
    soll = {
        "allgemein": {FEELS: ORANGE, UV: GELB, NEWSN: GELB},
        "alpen-trekking": {FEELS: GELB, UV: None, NEWSN: ORANGE},
        "override": {FEELS: ORANGE, UV: ORANGE, NEWSN: GELB},
    }
    ist = {}
    for name in soll:
        daten = _trip_mit_override() if name == "override" else _trip_daten(name)
        zeile = _etappen_zellen(_trip(monkeypatch, daten=daten, **_TRIP_AC7)["html"])[0]
        ist[name] = {label: zeile[label][1] for label in (FEELS, UV, NEWSN)}
    assert ist == soll, (
        f"Kanal E-Mail (Trip-Stundentabelle): je Nutzer die Stufe der eigenen Ampel "
        f"erwartet {soll}, ist {ist}")


# ---------------------------------------------------------------------------
# AC-8: Sonnenstunden stuendlich ungefaerbt, Nur-Text unveraendert (Waechter)
# ---------------------------------------------------------------------------

def test_ac8_sonnenstunden_stuendlich_ungefaerbt(monkeypatch):
    """AC-8 (T7): Sonnenstunden stuendlich (DNI) bleiben ungefaerbt, auch wenn
    0.0 h nach Tageswert-Grenze (<1 orange) auffaellig waere."""
    zeilen = _etappen_zellen(_trip(monkeypatch, **_TRIP_WARN)["html"])
    sun = _spalte(zeilen, SUN)
    assert all(bg is None for _t, bg in sun), f"Sonnenstunden stündlich gefärbt: {sun}"
    nacht = _spalte(_nacht_zellen(_trip(monkeypatch, **_TRIP_WARN)["html"]), SUN)
    assert all(bg is None for _t, bg in nacht), f"Sonnenstunden Nacht gefärbt: {nacht}"


def test_ac8_nur_text_mail_unveraendert(monkeypatch):
    """AC-8: die Nur-Text-Mail derselben Wetterlage bleibt byte-gleich zum
    Stand vor S3c (Golden des S7a1-Tests, UV 7 und gefuehlt -3 enthalten)."""
    soll = (GOLDEN_DIR / "allgemein_trip_mail.txt").read_text(encoding="utf-8")
    assert _trip(monkeypatch)["plain"] == soll, "Nur-Text-Mail hat sich geändert"


# ---------------------------------------------------------------------------
# Orte: Uebersicht, Stundenverlauf, Telegram
# ---------------------------------------------------------------------------

_ORTE_ZEILEN = ["temp_max", "uv_max", "wind_chill_min", "wind_chill_max", "snow_new_cm"]
_STUNDEN_IDS = ("temperature", "wind_chill", "uv_index", "fresh_snow")


def _orte_ergebnis():
    """Zwei Orte im Warnbereich: gefuehlt min -6 / max -3, UV 5, Neuschnee 12."""
    from app.user import ComparisonResult, LocationResult, SavedLocation

    orte = []
    for i, name in enumerate(("Kronplatz", "Sulden")):
        ort = SavedLocation(id=f"s3c-{i}", name=name, lat=46.7 - 0.2 * i, lon=11.9 - 1.3 * i,
                            elevation_m=1500 + 300 * i, timezone="Europe/Vienna")
        stunden = [_punkt(DAY, h, wind_chill_c=-6.0, uv_index=5.0, snow_new_24h_cm=12)
                   for h in range(8, 17)]
        orte.append(LocationResult(
            location=ort, temp_max=15.0, temp_min=15.0, wind_max=35.0, gust_max=55.0,
            wind_chill_min=-6.0, wind_chill_max=-3.0, uv_index_max=5.0, snow_depth_cm=25,
            snow_new_cm=12, hourly_data=stunden, official_alerts=[]))
    return ComparisonResult(locations=orte, time_window=(9, 16),
                            target_date=date(YEAR, MONTH, DAY),
                            created_at=datetime(YEAR, MONTH, DAY, 4, 0))


def _preset(profil: str = "allgemein") -> dict:
    return {"id": f"s3c-{profil}", "name": "S3c", "weekday": None, "schedule": "daily",
            "location_ids": ["s3c-0", "s3c-1"], "profil": profil}


def _orte_html(profil: str = "allgemein") -> str:
    from app.metric_catalog import get_metric
    from output.renderers.comparison import render_compare_email

    with freeze_time(JETZT_UTC):
        html, _plain = render_compare_email(
            _orte_ergebnis(), enabled_metrics=_ORTE_ZEILEN,
            hourly_metrics=[get_metric(m).dp_field for m in _STUNDEN_IDS],
            hourly_enabled=True, preset_name="S3c", preset=_preset(profil))
    return html


def _orte_telegram(profil: str = "allgemein") -> list[str]:
    from output.renderers.comparison import render_compare_telegram

    with freeze_time(JETZT_UTC):
        return render_compare_telegram(_orte_ergebnis(), enabled_metrics=_ORTE_ZEILEN,
                                       preset_name="S3c", preset=_preset(profil))


_STUNDEN_TABELLE = re.compile(
    r'<table cellspacing="0" cellpadding="0" style="width:100%;\s*border-collapse:collapse;'
    r'margin-top:12px;.*?</table>', re.DOTALL)


def _orte_stunden(html: str) -> list[dict[str, str | None]]:
    """Je Ort die erste Stundenzeile des Stundenverlaufs: {Spaltenkopf: Hintergrund}."""
    out = []
    for tab in _STUNDEN_TABELLE.findall(html):
        koepfe = [_text(x) for x in re.findall(r"<th\b[^>]*>(.*?)</th>", tab, re.DOTALL)]
        tr = re.search(r"<tbody>.*?<tr\b[^>]*>(.*?)</tr>", tab, re.DOTALL).group(1)
        bgs = [re.search(r"background:([^;]+);", a).group(1).strip().lower()
               for a, _c in re.findall(r"<td\b([^>]*)>(.*?)</td>", tr, re.DOTALL)]
        out.append({k: (None if bg == "transparent" else bg) for k, bg in zip(koepfe, bgs)})
    assert len(out) == 2, f"Vorbedingung: Stundenverlauf je Ort (2), gefunden {len(out)}"
    assert all({FEELS, UV, NEWSN} <= set(z) for z in out), f"Vorbedingung Spalten: {out}"
    return out


def _uebersicht_zeile(uebersicht: dict, kopf: str) -> list[str | None]:
    assert kopf in uebersicht, f"Vorbedingung: Zeile {kopf}: {sorted(uebersicht)}"
    return uebersicht[kopf]


_GEF_MIN, _GEF_MAX = "Gefühlte Temperatur Minimum", "Gefühlte Temperatur Maximum"


def test_ac4_orte_uebersicht_faerbt_gefuehlt_und_neuschnee():
    """AC-4: Orte-Uebersicht (allgemein): gefuehlt min -6 orange, max -3 gelb,
    Neuschnee 12 gelb; UV-Maximum 5 weiterhin gelb.
    RED heute: Bestandsausnahme ``orte_uebersicht`` = {wind_chill, fresh_snow}."""
    uebersicht = _orte_uebersicht(_orte_html())
    soll = {_GEF_MIN: [ORANGE] * 2, _GEF_MAX: [GELB] * 2, "Neuschnee": [GELB] * 2,
            "UV-Index": [GELB] * 2}
    ist = {k: _uebersicht_zeile(uebersicht, k) for k in soll}
    assert ist == soll, f"Kanal E-Mail Orte-Übersicht: erwartet {soll}, ist {ist}"


def test_ac5_orte_stundenverlauf_faerbt_alle_drei():
    """AC-5: Orte-Stundenverlauf (allgemein): gefuehlt -6 orange (RED heute:
    ``_HOUR_SEV_OVERRIDES["wind_chill"] = None``), UV 5 und Neuschnee 12 gelb."""
    soll = {FEELS: ORANGE, UV: GELB, NEWSN: GELB}
    ist = [{k: z[k] for k in soll} for z in _orte_stunden(_orte_html())]
    assert ist == [soll, soll], f"Kanal E-Mail Orte-Stundenverlauf: erwartet {soll}, ist {ist}"


def _tg_zeilen(nachricht: str) -> dict[str, str]:
    """{Zeilentext ohne Ampelpunkt/Symbol/Fett: ganze Zeile} einer Ort-Nachricht."""
    out = {}
    for zeile in nachricht.splitlines():
        kern = re.sub(r"<[^>]+>", "", zeile)
        for anfang in ("Gefühlte Temp. min", "Gefühlte Temp. max", "Neuschnee", "UV max"):
            if anfang in kern:
                out[anfang] = zeile
    return out


def test_ac6_orte_telegram_markiert_gefuehlte_temperatur():
    """AC-6: Orte-Telegram traegt dieselbe Stufe wie die Orte-Uebersicht
    (``build_cv2_metrics``): Ampelpunkt + Fett ab gelb."""
    soll = {
        "Gefühlte Temp. min": "🟠 🌡️ <b>Gefühlte Temp. min -6°C</b>",
        "Gefühlte Temp. max": "🟡 🌡️ <b>Gefühlte Temp. max -3°C</b>",
        "Neuschnee": "🟡 🌨️ <b>Neuschnee 12 cm</b>",
        "UV max": "🟡 🕶️ <b>UV max 5</b>",
    }
    orte = _orte_telegram()[1:]
    assert len(orte) == 2, f"Vorbedingung: je Ort eine Nachricht: {orte}"
    for nachricht in orte:
        ist = _tg_zeilen(nachricht)
        assert ist == soll, f"Kanal Orte-Telegram: erwartet {soll}, ist {ist}"


def test_ac7_orte_zwei_abos_eigene_stufen():
    """AC-7 (Orte): gleiche Werte, zwei Abos mit verschiedener Vorlage ->
    Uebersicht und Stundenverlauf zeigen je die eigene Stufe.
    allgemein: gefuehlt -6 orange, Neuschnee 12 gelb, UV 5 gelb;
    alpen-trekking: gefuehlt -6 gelb, Neuschnee 12 orange, UV 5 gruen."""
    soll = {
        "allgemein": ({_GEF_MIN: ORANGE, "Neuschnee": GELB, "UV-Index": GELB},
                      {FEELS: ORANGE, NEWSN: GELB, UV: GELB}),
        "alpen-trekking": ({_GEF_MIN: GELB, "Neuschnee": ORANGE, "UV-Index": None},
                           {FEELS: GELB, NEWSN: ORANGE, UV: None}),
    }
    ist = {}
    for profil, (u_soll, s_soll) in soll.items():
        html = _orte_html(profil)
        uebersicht = _orte_uebersicht(html)
        ist[profil] = ({k: _uebersicht_zeile(uebersicht, k)[0] for k in u_soll},
                       {k: _orte_stunden(html)[0][k] for k in s_soll})
    assert ist == soll, f"Kanal E-Mail Orte: je Abo die eigene Stufe erwartet {soll}, ist {ist}"


# ---------------------------------------------------------------------------
# AC-9: eine Quelle -- faerbt_an je Stelle
# ---------------------------------------------------------------------------

SOLL_AUSNAHMEN_S3C = {
    "stundentabelle": frozenset({"sunshine"}),
    "orte_uebersicht": frozenset(),
    "orte_stunden": frozenset(),
    "pille": frozenset(),
    "sms": frozenset(),
    "telegram_stunde": frozenset({"sunshine"}),
    "ausblick": frozenset(),
}


def test_ac9_bestandsausnahmen_nur_sonnenstunden():
    from app.ampel import AMPEL_BESTANDSAUSNAHMEN

    assert dict(AMPEL_BESTANDSAUSNAHMEN) == SOLL_AUSNAHMEN_S3C, (
        f"AMPEL_BESTANDSAUSNAHMEN {dict(AMPEL_BESTANDSAUSNAHMEN)} statt {SOLL_AUSNAHMEN_S3C}")


def _faerbt(stelle: str, metrik: str):
    from app.ampel import faerbt_an

    try:
        return faerbt_an(stelle, metrik)
    except KeyError:
        return f"KeyError (Stelle {stelle} unbekannt)"


def test_ac9_faerbt_an_tabelle():
    soll = {
        ("orte_stunden", "wind_chill"): True,
        ("orte_stunden", "uv_index"): True,
        ("orte_stunden", "fresh_snow"): True,
        ("orte_uebersicht", "wind_chill"): True,
        ("orte_uebersicht", "fresh_snow"): True,
        ("stundentabelle", "wind_chill"): True,
        ("stundentabelle", "uv_index"): True,
        ("stundentabelle", "fresh_snow"): True,
        ("stundentabelle", "sunshine"): False,
    }
    ist = {k: _faerbt(*k) for k in soll}
    assert ist == soll, f"faerbt_an je Stelle: erwartet {soll}, ist {ist}"


@pytest.mark.parametrize("ausnahme, spalte", [("uv_index", UV), ("wind_chill", FEELS)])
def test_ac9_orte_stundenverlauf_folgt_faerbt_an(monkeypatch, ausnahme, spalte):
    """AC-9 an der Wirkstelle: wird eine Metrik zur Laufzeit als Ausnahme der
    Stelle ``orte_stunden`` benannt, bleibt ihre Spalte ungefaerbt, die
    uebrigen gefaerbt -- die Entscheidung faellt ueber ``faerbt_an``, nicht
    ueber eine zweite Liste in ``compare_html``."""
    monkeypatch.setitem(app.ampel.AMPEL_BESTANDSAUSNAHMEN, "orte_stunden",
                        frozenset({ausnahme}))
    zeile = _orte_stunden(_orte_html())[0]
    ist = {k: zeile[k] for k in (FEELS, UV, NEWSN)}
    soll = {FEELS: ORANGE, UV: GELB, NEWSN: GELB, spalte: None}
    assert ist == soll, (
        f"Orte-Stundenverlauf mit Ausnahme {ausnahme} an 'orte_stunden': erwartet {soll}, "
        f"ist {ist}")


def test_ac9_trip_stundentabelle_folgt_faerbt_an(monkeypatch):
    """Gegenprobe Trip: Ausnahme UV zur Laufzeit -> UV-Zelle ungefaerbt,
    gefuehlte Temperatur und Neuschnee bleiben gefaerbt."""
    monkeypatch.setitem(app.ampel.AMPEL_BESTANDSAUSNAHMEN, "stundentabelle",
                        frozenset({"sunshine", "uv_index"}))
    zeile = _etappen_zellen(_trip(monkeypatch, **_TRIP_WARN)["html"])[0]
    ist = {k: zeile[k][1] for k in (FEELS, UV, NEWSN)}
    assert ist == {FEELS: GELB, UV: None, NEWSN: GELB}, ist


# ---------------------------------------------------------------------------
# AC-10: Ratsche -- Ausnahmeliste kleiner
# ---------------------------------------------------------------------------

def test_ac10_scan_bestand_ohne_orte_uebersicht():
    """AC-10: der Metrik-Listen-Scan fuehrt ``AMPEL_BESTANDSAUSNAHMEN
    ['orte_uebersicht']`` nicht mehr (leer -> gestrichen); die Stundentabelle
    (sunshine) bleibt registriert, keine neue Registrierung."""
    from tests.helpers.metrik_listen_scan import _BESTAND

    namen = {name for datei, name, _s in _BESTAND if datei == "src/app/ampel.py"}
    assert "AMPEL_BESTANDSAUSNAHMEN['orte_uebersicht']" not in namen, sorted(namen)
    assert "AMPEL_BESTANDSAUSNAHMEN['orte_stunden']" not in namen, sorted(namen)
    assert "AMPEL_BESTANDSAUSNAHMEN['stundentabelle']" in namen, sorted(namen)


# ---------------------------------------------------------------------------
# AC-11: Validator-Soll nachgezogen (Kern-Anteil; Staging in /e2e-verify)
# ---------------------------------------------------------------------------

def _lade(datei: str, name: str):
    spec = importlib.util.spec_from_file_location(name, str(HOOKS / datei))
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def test_ac11_trip_validator_prueft_neue_spalten():
    """AC-11: ``_AMPEL_SPALTEN`` des Briefing-Validators = genau die von
    ``faerbt_an("stundentabelle", …)`` gefaerbten Stundenspalten, also auch
    gefuehlte Temperatur, UV und Neuschnee, ohne Sonnenstunden."""
    from app.metric_catalog import get_all_metrics
    from output.renderers.email.helpers import NO_HOURLY_COLUMN_METRIC_IDS

    mod = _lade("briefing_mail_validator.py", "bmv_s3c")
    spalten = set(mod._AMPEL_SPALTEN)
    assert {"wind_chill", "uv_index", "fresh_snow"} <= spalten, sorted(spalten)
    assert "sunshine" not in spalten, sorted(spalten)
    soll = {m.id for m in get_all_metrics() if _faerbt("stundentabelle", m.id) is True
            and m.id not in NO_HOURLY_COLUMN_METRIC_IDS}
    assert spalten == soll, (sorted(spalten), sorted(soll))


def test_ac11_orte_validator_prueft_neue_zeilen():
    """AC-11: ``_ORTE_AMPEL`` des Orte-Solls fuehrt gefuehlte Temperatur und
    Neuschnee (Uebersicht und Stundenverlauf), UV weiterhin."""
    mod = _lade("_soll_aus_konfiguration.py", "soll_s3c")
    assert {"wind_chill", "fresh_snow", "uv_index"} <= set(mod._ORTE_AMPEL), sorted(mod._ORTE_AMPEL)
