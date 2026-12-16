"""Issue #3879: wann meldet eine Gewitter-Direktquelle ihren Ausfall?

Spec: docs/specs/modules/fix_3879_dwd_totalausfall.md (Implementation Details 1)

Regel fuer alle drei Quellen: mindestens ein endgueltiger Fehlschlag und keine einzige
gelieferte Antwort ⇒ `ThunderSourceUnavailableError`. Der Rueckfall auf einen aelteren
Lauf ist kein endgueltiger Fehlschlag. Echte Anbieter gegen lokale HTTP-Server.
"""
from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

import pytest
from freezegun import freeze_time

from _dwd_neue_ablage import Haenger, lauf_text
from providers import dwd, dwd_eu, meteofrance
from providers.base import ThunderSourceUnavailableError
from tests.helpers.gewitterquellen import (
    ABRUZZEN, BERLIN, KORSIKA, MASUREN, NEW_YORK, Langsam404, fr_datei, fr_server,
    gewitterdienste,
)

pytestmark = pytest.mark.timeout(60)

_DWD = {
    "de": (dwd, dwd.DwdDirectProvider, BERLIN, MASUREN),
    "eu": (dwd_eu, dwd_eu.DwdEuDirectProvider, ABRUZZEN, NEW_YORK),
}
beide_dwd = pytest.mark.parametrize("quelle", ["de", "eu"])


def _jetzt() -> datetime:
    return datetime.now(timezone.utc)


def _dwd_abruf(quelle: str, *, ort=None, ab_h: int = 0, stunden: int = 2) -> dict:
    """Fenster ab dem juengsten Lauf + `ab_h`; Offsets = Zeitschritte des Laufs."""
    modul, klasse, standort, _aussen = _DWD[quelle]
    start = modul._latest_run(_jetzt()) + timedelta(hours=ab_h)
    return klasse().fetch_thunder_signals_named(
        ort or standort, start, start + timedelta(hours=stunden))


def _werte(ergebnis: dict) -> set:
    return {w for reihe in ergebnis.values() for w in reihe.values()}


def _fr_abruf(*, ab_h: int = 3, stunden: int = 3, deadline_at=None) -> dict:
    start = _jetzt().replace(minute=0, second=0, microsecond=0) + timedelta(hours=ab_h)
    return meteofrance.MeteoFranceDirectProvider().fetch_thunder_signals_multi(
        [KORSIKA], start, start + timedelta(hours=stunden), deadline_at=deadline_at,
    )[KORSIKA.name]


# ---------------------------------------------------------------------------
# Totalausfall
# ---------------------------------------------------------------------------

@beide_dwd
def test_durchgehend_404_gilt_als_ausfall(monkeypatch, quelle):
    """AC-1/AC-2: jede Datei aller drei Laeufe fehlt (Dezemberfall) ⇒ Ausfall."""
    modul = _DWD[quelle][0]
    with gewitterdienste(monkeypatch) as dienste:
        ausfall = _fange_ausfall(lambda: _dwd_abruf(quelle))
        laeufe = {a.lauf for a in getattr(dienste, quelle).datenabrufe}
    assert laeufe == {lauf_text(k) for k in modul._thunder_run_candidates(_jetzt())}
    assert ausfall is not None, f"{quelle}_direct meldet trotz lauter 404 keinen Ausfall"
    assert ausfall.provider == f"{quelle}_direct" and ausfall.attempted > 0


def _fange_ausfall(abruf):
    """Die gemeldete Ausnahme oder None -- damit ein fehlender Ausfall als eigene
    Aussage scheitert und die Zusicherungen davor trotzdem geprueft sind."""
    try:
        abruf()
    except ThunderSourceUnavailableError as fehler:
        return fehler
    return None


def test_fr_durchgehend_404_gilt_als_ausfall(monkeypatch):
    """AC-3: Météo-France antwortet auf jede Datei mit 404 ⇒ Ausfall."""
    with gewitterdienste(monkeypatch) as dienste:
        ausfall = _fange_ausfall(_fr_abruf)
        assert len({lauf for lauf, _zeit in dienste.fr.abrufe}) == 3
    assert ausfall is not None, "fr_direct meldet trotz lauter 404 keinen Ausfall"
    assert ausfall.provider == "fr_direct"


@beide_dwd
def test_unlesbare_dateien_gelten_als_ausfall(monkeypatch, quelle):
    """Antwort 200, aber kein lesbares GRIB: nichts geliefert ⇒ Ausfall."""
    with gewitterdienste(monkeypatch, **{quelle: lambda _a: b"kein GRIB"}) as dienste:
        ausfall = _fange_ausfall(lambda: _dwd_abruf(quelle))
        assert getattr(dienste, quelle).datenabrufe
    assert ausfall is not None, "unlesbare Dateien gelten heute als gueltige Antwort"


def test_eu_einzelwert_weg_reicht_den_ausfall_durch(monkeypatch):
    """`fetch_thunder_signals` (Pflichtteil des Protokolls) verschluckt ihn nicht."""
    start = dwd_eu._latest_run(_jetzt())
    with gewitterdienste(monkeypatch):
        ausfall = _fange_ausfall(lambda: dwd_eu.DwdEuDirectProvider().fetch_thunder_signals(
            ABRUZZEN, start, start + timedelta(hours=2)))
    assert ausfall is not None


# ---------------------------------------------------------------------------
# Kein Ausfall
# ---------------------------------------------------------------------------

@beide_dwd
def test_rueckfall_auf_aelteren_lauf_ist_kein_ausfall(monkeypatch, quelle):
    """AC-6: der juengste Lauf fehlt noch, der davor liefert."""
    modul = _DWD[quelle][0]
    juengster = lauf_text(modul._latest_run(_jetzt()))
    with gewitterdienste(monkeypatch, **{quelle: 7.0}) as dienste:
        srv = getattr(dienste, quelle)
        liefert = srv.daten
        srv.daten = lambda a: None if a.lauf == juengster else liefert(a)
        ergebnis = _dwd_abruf(quelle)
        assert juengster in {a.lauf for a in srv.datenabrufe}
    assert ergebnis["lpi"] == {1: 7.0, 2: 7.0}


@beide_dwd
@pytest.mark.parametrize("luecke", [None, b"kein GRIB"], ids=["404", "unlesbar"])
def test_teilausfall_ist_kein_ausfall(monkeypatch, quelle, luecke):
    """Eine einzige gelieferte Datei genuegt, auch wenn alle uebrigen scheitern."""
    with gewitterdienste(monkeypatch, **{quelle: 7.0}) as dienste:
        srv = getattr(dienste, quelle)
        liefert = srv.daten
        srv.daten = lambda a: liefert(a) if len(srv.datenabrufe) == 1 else luecke
        ergebnis = _dwd_abruf(quelle)
        assert len(srv.datenabrufe) > 1
    assert sorted(_werte(ergebnis), key=str) == [7.0, None]


def test_de_zwischenspeicher_treffer_zaehlt_als_lieferung(monkeypatch):
    """Stunde 1 liegt im Zwischenspeicher, danach ist der Dienst tot: `de_direct` hat
    geliefert, also kein Ausfall (Unterschied zu `fr_direct`, Spec Punkt 6)."""
    with gewitterdienste(monkeypatch, de=7.0) as dienste:
        _dwd_abruf("de", stunden=1)
        dienste.de.leeren()
        dienste.de.daten = lambda _a: None
        ergebnis = _dwd_abruf("de", stunden=2)
        assert dienste.de.datenabrufe, "Stunde 2 wurde nie frisch angefragt"
    assert ergebnis["lpi"] == {1: 7.0, 2: None}


@beide_dwd
def test_ort_ausserhalb_des_gitters_ist_eine_gueltige_antwort(monkeypatch, quelle):
    """AC-6: die Dateien kommen an, der Ort liegt nur nicht im Modellgebiet."""
    with gewitterdienste(monkeypatch, **{quelle: 7.0}) as dienste:
        ergebnis = _dwd_abruf(quelle, ort=_DWD[quelle][3])
        assert getattr(dienste, quelle).datenabrufe
    assert _werte(ergebnis) == {None}


@beide_dwd
def test_fenster_jenseits_des_horizonts_ist_kein_ausfall(monkeypatch, quelle):
    """AC-6: der Lauf reicht 48 Stunden weit, gefragt ist danach: kein Abruf."""
    with gewitterdienste(monkeypatch) as dienste:
        ergebnis = _dwd_abruf(quelle, ab_h=60)
        assert getattr(dienste, quelle).datenabrufe == []
    assert _werte(ergebnis) == {None}


@beide_dwd
def test_fenster_am_horizont_mit_fehlendem_juengsten_lauf_ist_kein_ausfall(monkeypatch, quelle):
    """Stunde 47/48: der juengste Lauf fehlt noch (404), der aeltere reicht nicht so
    weit. Nur Lauf-Rueckfall, kein endgueltiger Fehlschlag (Spec, verworfene
    Alternative)."""
    with gewitterdienste(monkeypatch) as dienste:
        ergebnis = _dwd_abruf(quelle, ab_h=46)
        assert getattr(dienste, quelle).datenabrufe
    assert _werte(ergebnis) == {None}


@beide_dwd
def test_budget_vor_dem_ersten_abruf_erschoepft_ist_kein_ausfall(monkeypatch, quelle):
    """Ohne einen einzigen Abruf ist ueber den Dienst nichts bekannt."""
    monkeypatch.setattr(_DWD[quelle][0], "THUNDER_FETCH_DEADLINE_SECONDS", -1.0)
    with gewitterdienste(monkeypatch) as dienste:
        assert _werte(_dwd_abruf(quelle)) == set()
        assert getattr(dienste, quelle).datenabrufe == []


def test_fr_rueckfall_auf_aelteren_lauf_ist_kein_ausfall(monkeypatch):
    """AC-6 fuer Météo-France: der juengste Lauf fehlt noch, der davor liefert."""
    juengster = meteofrance._run_str(meteofrance._thunder_run_candidates(_jetzt())[0])
    inhalt = fr_datei(0.25)
    with fr_server(monkeypatch, lambda lauf, _z: 404 if lauf == juengster else inhalt) as srv:
        assert _fr_abruf() == {1: 0.25, 2: 0.25, 3: 0.25}
        assert juengster in {lauf for lauf, _zeit in srv.abrufe}


def test_fr_fenster_jenseits_des_horizonts_ist_kein_ausfall(monkeypatch):
    """AC-6 fuer Météo-France: fuer einen Zeitpunkt in vier Tagen hat AROME keine
    Daten, der Dienst antwortet dort mit 404. Das ist kein Ausfall -- sonst meldete
    jede spaetere Etappe in Frankreich fehlende Gewitterdaten."""
    with fr_server(monkeypatch, lambda _l, _z: 404):
        ergebnis = _fr_abruf(ab_h=96)
    assert set(ergebnis.values()) <= {None}


# Feste Uhr, damit Lauf-Raster (3 h) und Stundenwechsel nicht mitreden. Um 13:20 UTC
# ist 06 UTC der juengste gefragte Lauf, 03 UTC der davor.
_FR_UHR = "2026-12-16T13:20:00+00:00"
_FR_LAUF = "2026-12-16T06.00.00Z"


def _fr_fenster(start: datetime, stunden: int) -> dict:
    with freeze_time(_FR_UHR, tick=True):
        return meteofrance.MeteoFranceDirectProvider().fetch_thunder_signals_multi(
            [KORSIKA], start, start + timedelta(hours=stunden))[KORSIKA.name]


def test_fr_horizont_endet_nach_stunde_51(monkeypatch):
    """Gemessene Grenze: 18.12. 09 UTC ist +51 h nach dem Lauf und wird geholt, 10 UTC
    ist +52 h und wird nie gefragt (der Dienst haette auch dort geliefert)."""
    inhalt = fr_datei(0.25)
    with fr_server(monkeypatch, lambda _l, _z: inhalt) as srv:
        ergebnis = _fr_fenster(datetime(2026, 12, 18, 8, tzinfo=timezone.utc), 2)
        assert srv.abrufe == [(_FR_LAUF, "2026-12-18T09:00:00Z")]
    assert ergebnis == {1: 0.25, 2: None}


def test_fr_nur_jenseits_des_horizonts_wird_nicht_gefragt(monkeypatch):
    """+52 h allein: kein Abruf, kein Ausfall, obwohl der Dienst 404 antworten wuerde."""
    with fr_server(monkeypatch, lambda _l, _z: 404) as srv:
        ergebnis = _fr_fenster(datetime(2026, 12, 18, 9, tzinfo=timezone.utc), 1)
        assert srv.abrufe == []
    assert ergebnis == {1: None}


def test_fr_lauf_rueckfall_endet_am_horizont_des_aelteren_laufs(monkeypatch):
    """18.12. 07 UTC ist +49 h fuer den juengsten Lauf (fehlt noch, 404), aber +52 h
    fuer den davor: der wird nicht mehr gefragt, und das ist kein Ausfall."""
    with fr_server(monkeypatch, lambda _l, _z: 404) as srv:
        ergebnis = _fr_fenster(datetime(2026, 12, 18, 6, tzinfo=timezone.utc), 1)
        assert srv.abrufe == [(_FR_LAUF, "2026-12-18T07:00:00Z")]
    assert ergebnis == {1: None}


# ---------------------------------------------------------------------------
# Météo-France: Zeitbudget
# ---------------------------------------------------------------------------

def test_fr_haengender_dienst_gilt_als_ausfall(monkeypatch):
    """AC-4: EIN Abruf haengt, bis das Budget aufgebraucht ist ⇒ Ausfall."""
    monkeypatch.setattr(meteofrance, "THUNDER_FETCH_DEADLINE_SECONDS", 0.4)
    with fr_server(monkeypatch, lambda _l, _z: Haenger(20.0)) as srv:
        t0 = time.monotonic()
        ausfall = _fange_ausfall(_fr_abruf)
        dauer = time.monotonic() - t0
        assert len(srv.abrufe) == 1
    assert dauer < 5.0
    assert ausfall is not None, "der haengende Dienst wird als leere Antwort gebucht"


def test_fr_budget_endet_im_lauf_rueckfall_gilt_als_ausfall(monkeypatch):
    """AC-4: der erste Lauf antwortet mit 404, aber erst nach Ablauf des Budgets. Der
    aeltere Lauf wird nicht mehr gefragt; geliefert wurde nichts ⇒ Ausfall."""
    monkeypatch.setattr(meteofrance, "THUNDER_FETCH_DEADLINE_SECONDS", 1.2)
    with fr_server(monkeypatch, lambda _l, _z: Langsam404(0.8)) as srv:
        ausfall = _fange_ausfall(_fr_abruf)
        assert len(srv.abrufe) == 1, "Aufbau: nur der erste Lauf darf gefragt werden"
    assert ausfall is not None, "Budget-Ende im Lauf-Rueckfall wird als leere Antwort gebucht"


def test_fr_budget_endet_nach_einer_lieferung_ist_kein_ausfall(monkeypatch):
    """Die erste Stunde kam an, danach haengt der Dienst: Teilausfall."""
    monkeypatch.setattr(meteofrance, "THUNDER_FETCH_DEADLINE_SECONDS", 1.0)
    inhalt = fr_datei(0.25)
    with fr_server(monkeypatch, lambda _l, _z: None) as srv:
        srv.antwort = lambda _l, _z: inhalt if len(srv.abrufe) == 1 else Haenger(20.0)
        assert _fr_abruf()[1] == 0.25
        assert len(srv.abrufe) == 2


def test_fr_budget_vor_dem_ersten_abruf_erschoepft_ist_kein_ausfall(monkeypatch):
    """AC-4: abgelaufen, bevor ueberhaupt gefragt wurde ⇒ kein Ausfall."""
    with fr_server(monkeypatch, lambda _l, _z: 404) as srv:
        assert _fr_abruf(deadline_at=time.monotonic() - 1.0) == {}
        assert srv.abrufe == []
