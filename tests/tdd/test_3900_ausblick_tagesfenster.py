"""TDD RED -- Issue #3900: Orte-Ausblick rechnet nur im Tagesfenster.

SPEC: docs/specs/modules/orte_ausblick_tagesfenster_vollstaendig.md
(AC-1 bis AC-4, AC-11, AC-12). AC-13 (Trip unverändert) bewacht
``test_2799_s7b2e_ausblick.py`` gegen die eingefrorene Vorher-Ausgabe.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from tests.tdd._ausblick_tagesfenster_helfer import (
    ZIELTAG, Wetter, anbieter_einhaengen, ausblick_telegram, darstellungen, ort,
    vergleich, wetterlauf,
)

DARSTELLUNGEN = ("html", "klartext", "kompakt", "telegram")
DONNERSTAG = ZIELTAG + timedelta(days=2)
LA = ZoneInfo("America/Los_Angeles")


def _stufe(name: str):
    from app.models import ThunderLevel

    return ThunderLevel[name]


def _gewitter(tag: date, stunde: int):
    return lambda t: ({"thunder_level": _stufe("HIGH")}
                      if (t.date(), t.hour) == (tag, stunde) else None)


def _texte(monkeypatch, je, von=6, bis=23) -> dict[str, str]:
    anbieter_einhaengen(monkeypatch, Wetter(je))
    return darstellungen(wetterlauf(vergleich(von, bis)))


def _neu(text: str, basis: str) -> list[str]:
    vorhanden = set(basis.splitlines())
    return [z for z in text.splitlines() if z not in vorhanden]


@pytest.mark.parametrize("art", DARSTELLUNGEN)
def test_ac1_gewitter_um_21_uhr_steht_mit_uhrzeit_im_ausblick(monkeypatch, art):
    """GIVEN Fenster 6-23, hohes Gewitter Do 21 Uhr WHEN gebaut THEN „21“ im Ausblick,
    in derselben Form wie ein Gewitter um 15 Uhr (Tagesgewitter, kein Nachtzusatz)."""
    abend = _texte(monkeypatch, _gewitter(DONNERSTAG, 21))[art]
    mittag = _texte(monkeypatch, _gewitter(DONNERSTAG, 15))[art]
    ruhig = _texte(monkeypatch, None)[art]

    assert mittag != ruhig, "Vorbedingung: das Mittagsgewitter steht in der Darstellung"
    assert re.search(r"(?<!\d)21(?!\d)", "\n".join(_neu(abend, ruhig))), (
        f"{art}: kein 21-Uhr-Gewitter im Ausblick")
    angeglichen = [re.sub(r"(?<!\d)21(?!\d)", "15", z) for z in _neu(abend, ruhig)]
    erwartet = [re.sub(r"(?<!\d)21(?!\d)", "15", z) for z in _neu(mittag, ruhig)]
    assert angeglichen == erwartet, f"{art}: Abendgewitter hat eine andere Form"


@pytest.mark.parametrize("art", DARSTELLUNGEN)
def test_ac2_gewitter_um_4_uhr_nachts_fehlt_auch_als_nachtzusatz(monkeypatch, art):
    """GIVEN Gewitter nur Do 4 Uhr WHEN gebaut THEN dieselbe Ausgabe wie ganz ohne."""
    nacht = _texte(monkeypatch, _gewitter(DONNERSTAG, 4))[art]
    ruhig = _texte(monkeypatch, None)[art]
    assert _neu(nacht, ruhig) == [], f"{art}: das 4-Uhr-Gewitter verändert die Ausgabe"


def _harte_nacht(t):
    if t.date() > ZIELTAG and t.hour < 6:
        return {"t2m_c": -19.0, "precip_1h_mm": 9.0, "gust_kmh": 95.0, "wind10m_kmh": 80.0,
                "dni_wm2": 900.0}
    return None


@pytest.mark.parametrize("art", DARSTELLUNGEN)
def test_ac3_nachtwerte_beeinflussen_weder_werte_noch_ampel(monkeypatch, art):
    """GIVEN extreme Werte um 0-5 Uhr an allen Ausblickstagen WHEN gebaut THEN ist jede
    Darstellung samt Ampelfarben gleich der Ausgabe mit milder Nacht."""
    hart, mild = _texte(monkeypatch, _harte_nacht)[art], _texte(monkeypatch, None)[art]
    assert _neu(hart, mild) == [], f"{art}: Nachtwerte verändern die Ausgabe"


def test_ac3_summen_nur_aus_fensterstunden(monkeypatch):
    """18 Fensterstunden zu 0,5 mm = 9 mm (ganzer Tag: 63 mm)."""
    anbieter_einhaengen(monkeypatch, Wetter(_harte_nacht))
    tage, werte = ausblick_telegram(wetterlauf(vergleich(6, 23)))
    assert tage == ["Mi", "Do", "Fr"]
    regen = [float(re.sub(r"[^\d.,]", "", z).replace(",", ".")) for z in werte["Regen"]]
    assert regen == [9.0, 9.0, 9.0], werte["Regen"]
    assert "19" not in " ".join(werte["Temperatur"]), werte
    assert "95" not in " ".join(werte["Böen"]), werte


def test_ac4_fenster_ueber_mitternacht_abend_bis_folgemorgen(monkeypatch):
    """GIVEN 20-6 Uhr, Zieltag Di (Detail bis Mi) WHEN gebaut THEN genau Do, Fr, Sa;
    der Samstag enthält den Sonntagmorgen, der Donnerstagmittag zählt nirgends."""
    samstag, sonntag = date(2026, 12, 19), date(2026, 12, 20)
    besonders = {
        (sonntag, 4): {"t2m_c": -17.0, "thunder_level": _stufe("HIGH")},
        (sonntag, 9): {"t2m_c": -29.0},
        (DONNERSTAG, 12): {"t2m_c": 33.0},
        (DONNERSTAG, 3): {"t2m_c": -25.0},  # gehört zum Mittwochabend (Detail)
        (samstag, 21): {"t2m_c": 27.0},
    }
    anbieter_einhaengen(monkeypatch, Wetter(lambda t: besonders.get((t.date(), t.hour))))
    tage, werte = ausblick_telegram(wetterlauf(vergleich(20, 6)))
    assert tage == ["Do", "Fr", "Sa"]
    temperatur = " ".join(werte["Temperatur"])
    for fremd in ("33", "25", "29"):
        assert fremd not in temperatur, f"{fremd} liegt außerhalb jedes Fensters: {werte}"
    assert "17" in werte["Temperatur"][2] and "27" in werte["Temperatur"][2], werte
    assert werte["Gewitter"][2] != werte["Gewitter"][0], werte


def test_ac4_folgemorgen_ergibt_keine_vierte_oder_leere_zeile(monkeypatch):
    """Der Zeilenbau liefert genau drei Tage, der Sonntagmorgen ist kein eigener."""
    from output.renderers.email.compare_html import _build_location_outlook_rows

    anbieter_einhaengen(monkeypatch, Wetter())
    ergebnis = wetterlauf(vergleich(20, 6))["result"]
    rows = _build_location_outlook_rows(
        ergebnis.locations[0], None, None, "de", ampel={}, time_window=ergebnis.time_window)
    assert [r["weekday"] for r in rows] == ["Do", "Fr", "Sa"]


def test_ac4_letzte_fensterstunde_des_folgemorgens_zaehlt_mit(monkeypatch):
    """GIVEN Fenster 20-6 WHEN am Sonntag um 6 Uhr -17 Grad und um 7 Uhr -29 Grad sind
    THEN steht -17 in der Samstagszeile und -29 nirgends."""
    sonntag = date(2026, 12, 20)
    kalt = {(sonntag, 6): {"t2m_c": -17.0}, (sonntag, 7): {"t2m_c": -29.0}}
    anbieter_einhaengen(monkeypatch, Wetter(lambda t: kalt.get((t.date(), t.hour))))
    tage, werte = ausblick_telegram(wetterlauf(vergleich(20, 6)))
    assert tage == ["Do", "Fr", "Sa"]
    assert "17" in werte["Temperatur"][2], werte
    assert "29" not in " ".join(werte["Temperatur"]), werte


def test_start_gleich_ende_ist_ein_fenster_von_einer_stunde(monkeypatch):
    """Fenster 12-12 meint die Stunde 12 desselben Tags, kein Fenster über Mitternacht:
    Überblick nur Di 12 Uhr, Ausblick ab Mi, Abruf nicht länger als sonst. Nur der
    Sofortvergleich reicht so ein Fenster durch (ein Abo fällt auf 4-19 zurück),
    darum hier der Motor direkt."""
    from freezegun import freeze_time

    from services.comparison_engine import ComparisonEngine

    anbieter = anbieter_einhaengen(monkeypatch, Wetter())

    def lauf(fenster):
        with freeze_time("2026-12-15T05:00:00+00:00"):
            return ComparisonEngine.run([ort()], fenster, ZIELTAG,
                                        official_alerts_enabled=False).locations[0]

    punkte = lauf((12, 12))
    assert [dp.ts.isoformat() for dp in punkte.hourly_data] == ["2026-12-15T11:00:00"]
    lokal = {dp.ts.replace(tzinfo=timezone.utc).astimezone(ZoneInfo("Europe/Vienna")).date()
             for dp in punkte.outlook_hourly_data}
    assert lokal == {ZIELTAG + timedelta(days=n) for n in (1, 2, 3)}
    abrufende = anbieter.fenster[-1][1]
    anbieter = anbieter_einhaengen(monkeypatch, Wetter())
    lauf((9, 16))
    assert abrufende == anbieter.fenster[-1][1]


def test_fenster_ist_pflichtangabe_im_zeilenbau():
    """Kein stiller Rückfall auf 4-19 Uhr: ohne Fenster bricht der Zeilenbau ab."""
    from output.renderers.email.compare_html import _build_location_outlook_rows
    from tests.tdd._3869_orte_telegram_helfer import ort as ort_mit_wetter

    with pytest.raises(TypeError, match="time_window"):
        _build_location_outlook_rows(ort_mit_wetter(), None, None, "de", ampel={})


def test_ac12_zwei_nutzer_mit_verschiedenen_fenstern(monkeypatch):
    """GIVEN dieselben Punkte, Nutzer A 6-23, Nutzer B 9-16, Gewitter 18 Uhr, Wärme 8 Uhr
    THEN zeigt nur A beides; der Lauf des anderen ändert nichts."""
    besonders = {(DONNERSTAG, 18): {"thunder_level": _stufe("HIGH")},
                 (DONNERSTAG, 8): {"t2m_c": 31.0}}
    anbieter_einhaengen(monkeypatch, Wetter(lambda t: besonders.get((t.date(), t.hour))))
    a = wetterlauf(vergleich(6, 23), nutzer="fenster-nutzer-a")
    b = wetterlauf(vergleich(9, 16), nutzer="fenster-nutzer-b")
    (_, wa), (_, wb) = ausblick_telegram(a), ausblick_telegram(b)
    assert "31" in wa["Temperatur"][1] and "31" not in wb["Temperatur"][1], (wa, wb)
    assert wa["Gewitter"][1] != wa["Gewitter"][0], wa
    assert wb["Gewitter"][1] == wb["Gewitter"][0], wb
    assert ausblick_telegram(a)[1] == wa


# --- AC-11: Abruf bis zum Ende des dritten Ortstags ------------------------


def test_ac11_abruf_deckt_dritten_ortstag_in_utc_minus_8(monkeypatch):
    """GIVEN Ort UTC-8, Lauf 10 Uhr Ortszeit für morgen WHEN abgerufen THEN reicht der
    Abruf bis zum Ortsende des dritten Ausblickstags (Sa), das Gewitter dort um 21 Uhr
    steht in der Zeile, und das Fenster bleibt innerhalb der Stunde gleich."""
    samstag, morgen = date(2026, 12, 19), ZIELTAG + timedelta(days=1)
    anbieter = anbieter_einhaengen(monkeypatch, Wetter(_gewitter(samstag, 21), tz=LA))
    seattle = ort("ort-sea", "Seattle", 47.6, -122.3, "America/Los_Angeles")
    jetzt = "2026-12-15T18:01:00+00:00"
    kontext = wetterlauf(vergleich(6, 23), orte=[seattle], jetzt=jetzt, zieltag=morgen)
    wetterlauf(vergleich(6, 23), orte=[seattle], jetzt="2026-12-15T18:58:00+00:00",
               zieltag=morgen)

    ortsende = datetime(2026, 12, 20, tzinfo=LA).astimezone(timezone.utc)
    assert anbieter.fenster and anbieter.fenster[0][1] >= ortsende - timedelta(seconds=1)
    assert len(set(anbieter.fenster)) == 1, anbieter.fenster
    tage, werte = ausblick_telegram(kontext, jetzt=jetzt)
    assert tage == ["Do", "Fr", "Sa"]
    assert werte["Gewitter"][2] != werte["Gewitter"][0], werte


def test_ac11_fenster_ist_maximum_aus_bisherigem_ende_und_ortsende():
    from services.comparison_engine import COMPARE_FORECAST_HOURS, compare_fetch_window

    jetzt = datetime(2026, 12, 15, 18, 1, tzinfo=timezone.utc)
    ohne = compare_fetch_window(jetzt, COMPARE_FORECAST_HOURS)
    assert ohne[1] == datetime(2026, 12, 19, 23, 59, 59, tzinfo=timezone.utc)
    west = compare_fetch_window(jetzt, COMPARE_FORECAST_HOURS, tz=LA)
    assert west == (ohne[0], datetime(2026, 12, 20, 7, 59, 59, tzinfo=timezone.utc))
    assert west[1].tzinfo is timezone.utc
    spaeter = compare_fetch_window(jetzt + timedelta(minutes=57), COMPARE_FORECAST_HOURS, tz=LA)
    assert spaeter == west, "innerhalb einer Stunde muss der Abrufbereich gleich bleiben"
    # Östlich von UTC endet der Ortstag früher: das bisherige Ende bleibt.
    assert compare_fetch_window(jetzt, COMPARE_FORECAST_HOURS, tz=ZoneInfo("Europe/Vienna")) == ohne


@pytest.mark.parametrize("zone, jetzt, letzter_ortstag", [
    # Halbstundenzone: 03:40 UTC ist schon 00:10 Uhr am 15., der volle Stundenbeginn
    # 03:00 UTC aber noch 23:30 Uhr am 14.
    ("America/St_Johns", datetime(2026, 12, 15, 3, 40, tzinfo=timezone.utc), date(2026, 12, 19)),
    # Ortsdatum schon einen Tag weiter als UTC: 01 Uhr am 16.
    ("Pacific/Auckland", datetime(2026, 12, 15, 12, 5, tzinfo=timezone.utc), date(2026, 12, 20)),
    # Ortsdatum noch einen Tag zurück: 21 Uhr am 14.; kein Abruf über den 18. hinaus,
    # massgeblich ist das bisherige UTC-Ende am 19.
    ("America/Los_Angeles", datetime(2026, 12, 15, 5, 5, tzinfo=timezone.utc), date(2026, 12, 18)),
])
def test_ac11_abrufende_folgt_dem_ortsdatum(zone, jetzt, letzter_ortstag):
    from services.comparison_engine import compare_fetch_window

    ortsende = datetime(letzter_ortstag.year, letzter_ortstag.month, letzter_ortstag.day,
                        23, 59, 59, tzinfo=ZoneInfo(zone)).astimezone(timezone.utc)
    utc_ende = datetime(2026, 12, 19, 23, 59, 59, tzinfo=timezone.utc)
    ende = compare_fetch_window(jetzt, 96, tz=ZoneInfo(zone))[1]
    assert ende == max(utc_ende, ortsende)
