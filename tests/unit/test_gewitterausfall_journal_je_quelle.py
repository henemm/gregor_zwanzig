"""Issue #3879: Vertretung, Markierung und Journal beim Ausfall einer Gewitterquelle.

Spec: docs/specs/modules/fix_3879_dwd_totalausfall.md (AC-1 bis AC-6, AC-9)

Der gemeinsame Anschluss (`enrich_thunder`) laeuft mit den echten Anbietern gegen lokale
HTTP-Server; geprueft wird die geschriebene Journaldatei und der Text, den der Bericht
aus der Reihe bildet.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from _dwd_neue_ablage import Haenger, lauf_text
from output.renderers.fallback_notice import build_fallback_lines, gewitter_luecken_satz
from providers import base, dwd, dwd_eu, meteofrance
from providers.thunder_enrichment import enrich_thunder
from tests.helpers.gewitterquellen import (
    ABRUZZEN, BERLIN, ERSATZ, FEHLT, KORSIKA, MASUREN, NEW_YORK, ausgaenge,
    gewitterdienste, journal, quellenpfade, vorhersage,
)

pytestmark = pytest.mark.timeout(60)


def _angereichert(ort, *, ab_h: int = 3, bereits_befragt=None):
    reihe = vorhersage(ab_h=ab_h)
    enrich_thunder(reihe, ort, bereits_befragt=bereits_befragt)
    return reihe


def _lpi(reihe) -> set:
    return {dp.lightning_potential_lpi_jkg for dp in reihe.data}


def _markiert(reihe) -> bool:
    return getattr(reihe.meta, "thunder_unavailable", False)


def _als_fehlend_gemeldet(reihe) -> None:
    """Issue #3903: der Satz entsteht seither im Bericht (unter den Werten) aus der
    Markierung der Reihe und jeder ihrer Stunden, nicht mehr in den Fusszeilen."""
    assert _markiert(reihe) is True
    assert reihe.data and all(dp.thunder_gap for dp in reihe.data)
    assert gewitter_luecken_satz(True, lang="de") == f"⚠️ {FEHLT['de']}"
    assert build_fallback_lines(reihe.meta) == [], "keine Vertretung behaupten"


def test_ac1_de_direct_tot_eu_direct_vertritt(monkeypatch):
    """AC-1: de_direct nur 404, eu_direct liefert ⇒ Werte aus der Vertretung, `thunder`
    bucht „fallback“ (nie „ok“), je Quelle eine eigene Zeile."""
    with gewitterdienste(monkeypatch, eu=42.0):
        reihe = _angereichert(BERLIN)
    assert ausgaenge("thunder") == ["fallback"]
    assert _lpi(reihe) == {42.0}
    assert not _markiert(reihe)
    assert build_fallback_lines(reihe.meta) == [ERSATZ["de"]]
    assert quellenpfade() == {"thunder_de_direct": ["unavailable"], "thunder_eu_direct": ["ok"]}


def test_ac2_beide_dwd_quellen_tot(monkeypatch):
    """AC-2 (Dezemberfall): beide DWD-Quellen nur 404 ⇒ „unavailable“ und Markierung."""
    with gewitterdienste(monkeypatch) as dienste:
        reihe = _angereichert(BERLIN)
        assert dienste.de.datenabrufe
    assert ausgaenge("thunder") == ["unavailable"]
    assert _markiert(reihe) is True
    _als_fehlend_gemeldet(reihe)
    assert quellenpfade() == {
        "thunder_de_direct": ["unavailable"], "thunder_eu_direct": ["unavailable"]}


def test_ac2_quelle_ohne_vertretung_tot(monkeypatch):
    """AC-2 in Rest-Europa: eu_direct ist dort selbst die Hauptquelle, es gibt keine
    Vertretung ⇒ dieselbe Aussage."""
    with gewitterdienste(monkeypatch):
        reihe = _angereichert(ABRUZZEN)
    assert ausgaenge("thunder") == ["unavailable"]
    _als_fehlend_gemeldet(reihe)
    assert quellenpfade() == {"thunder_eu_direct": ["unavailable"]}


def test_ausfall_mit_schon_befragter_vertretung_wird_markiert(monkeypatch):
    """Die Vertretung wurde fuer diese Reihe schon befragt und wird nicht erneut
    gerufen: auch dann fehlen die Gewitterdaten."""
    with gewitterdienste(monkeypatch, eu=42.0) as dienste:
        reihe = _angereichert(BERLIN, bereits_befragt="eu_direct")
        assert dienste.eu.datenabrufe == []
    assert ausgaenge("thunder") == ["unavailable"]
    _als_fehlend_gemeldet(reihe)


def test_unerwarteter_fehler_der_quelle_wird_markiert(monkeypatch):
    """Spec Punkt 2: auch der aeussere Fang (beliebige Ausnahme) setzt die Markierung."""
    class Kaputt:
        name = "de_direct"

        def fetch_thunder_signals(self, location, start=None, end=None):
            raise RuntimeError("Anbieter kaputt")

        fetch_thunder_signals_named = fetch_thunder_signals

    base.get_provider("de_direct")  # Registry gefuellt
    monkeypatch.setitem(base._PROVIDER_FACTORIES, "de_direct", Kaputt)
    reihe = _angereichert(BERLIN)
    assert ausgaenge("thunder") == ["unavailable"]
    _als_fehlend_gemeldet(reihe)


def test_ac3_fr_direct_tot_eu_direct_vertritt(monkeypatch):
    """AC-3: fr_direct nur 404 ⇒ eu_direct uebernimmt, mit Hinweis."""
    with gewitterdienste(monkeypatch, eu=42.0):
        reihe = _angereichert(KORSIKA)
    assert _lpi(reihe) == {42.0}
    assert build_fallback_lines(reihe.meta) == [ERSATZ["de"]]
    assert ausgaenge("thunder") == ["fallback"]
    assert quellenpfade() == {"thunder_fr_direct": ["unavailable"], "thunder_eu_direct": ["ok"]}


def test_ac4_haengender_dienst_loest_die_vertretung_aus(monkeypatch):
    """AC-4: Météo-France verbraucht mit einem Abruf das Budget ⇒ Vertretung."""
    monkeypatch.setattr(meteofrance, "THUNDER_FETCH_DEADLINE_SECONDS", 0.4)
    with gewitterdienste(monkeypatch, fr=lambda _l, _z: Haenger(20.0), eu=42.0) as dienste:
        reihe = _angereichert(KORSIKA)
        assert len(dienste.fr.abrufe) == 1
    assert _lpi(reihe) == {42.0}
    assert build_fallback_lines(reihe.meta) == [ERSATZ["de"]]
    assert ausgaenge("thunder") == ["fallback"]


def test_ac4_budget_schon_bei_start_null_ist_kein_ausfall(monkeypatch):
    """AC-4, Gegenprobe: nie gefragt ⇒ keine Vertretung, keine „unavailable“-Zeile.
    Seit #3909 sind die wegen leeren Budgets nicht abgerufenen Stunden Luecken: der
    Ausgang ist `partial` (Erfolg mit Luecken, kein Ausfall), nicht mehr `ok`."""
    monkeypatch.setattr(meteofrance, "THUNDER_FETCH_DEADLINE_SECONDS", 0.0)
    with gewitterdienste(monkeypatch, fr=0.25, eu=42.0) as dienste:
        reihe = _angereichert(KORSIKA)
        assert dienste.fr.abrufe == [] and dienste.eu.datenabrufe == []
    assert build_fallback_lines(reihe.meta) == []
    assert ausgaenge("thunder") == ["partial"]
    assert quellenpfade() == {}


def test_ac5_vertretung_antwortet_nur_leer(monkeypatch):
    """AC-5: eu_direct antwortet gueltig, hat fuer den Ort aber keinen einzigen Wert ⇒
    „unavailable“ und Hinweis. eu_direct selbst ist damit nicht ausgefallen: es belegt
    nichts und bekommt keine Zeile."""
    with gewitterdienste(monkeypatch, eu=42.0, eu_gebiet=(ABRUZZEN,)) as dienste:
        reihe = _angereichert(BERLIN)
        assert dienste.eu.datenabrufe, "die Vertretung wurde nie gefragt"
    assert _lpi(reihe) == {None}
    assert ausgaenge("thunder") == ["unavailable"]
    assert _markiert(reihe) is True
    _als_fehlend_gemeldet(reihe)
    assert quellenpfade() == {"thunder_de_direct": ["unavailable"]}


# ---------------------------------------------------------------------------
# AC-6: kein Fehlalarm
# ---------------------------------------------------------------------------

def _kein_ausfall(reihe) -> None:
    assert build_fallback_lines(reihe.meta) == []
    assert not _markiert(reihe)
    assert ausgaenge("thunder") == ["ok"]
    assert "unavailable" not in [z["outcome"] for z in journal()]


def test_ac6_aelterer_lauf_liefert(monkeypatch):
    """AC-6, Fall 1: der juengste Lauf fehlt noch (404), der davor liefert."""
    juengster = lauf_text(dwd._latest_run(datetime.now(timezone.utc)))
    with gewitterdienste(monkeypatch, de=7.0, eu=42.0) as dienste:
        liefert = dienste.de.daten
        dienste.de.daten = lambda a: None if a.lauf == juengster else liefert(a)
        reihe = _angereichert(BERLIN)
        assert len({a.lauf for a in dienste.de.datenabrufe}) == 2
        assert dienste.eu.datenabrufe == []
    assert _lpi(reihe) == {7.0}
    _kein_ausfall(reihe)
    assert quellenpfade() == {"thunder_de_direct": ["ok"]}


def test_ac6_gueltige_antwort_ohne_gewitter(monkeypatch):
    """AC-6, Fall 2: der Dienst liefert ueberall 0 ⇒ „ok“, auch je Quelle: 0 ist ein
    Messwert, kein fehlender Wert."""
    with gewitterdienste(monkeypatch, de=0.0, eu=42.0) as dienste:
        reihe = _angereichert(BERLIN)
        assert dienste.eu.datenabrufe == []
    assert _lpi(reihe) == {0.0}
    _kein_ausfall(reihe)
    assert quellenpfade() == {"thunder_de_direct": ["ok"]}


@pytest.mark.parametrize("ort", [MASUREN, NEW_YORK], ids=["de_direct", "eu_direct"])
def test_ac6_ort_ausserhalb_des_gitters(monkeypatch, ort):
    """AC-6, Fall 3: gueltige Antwort ohne Wert fuer den Ort ⇒ keine Zeile je Quelle."""
    with gewitterdienste(monkeypatch, de=7.0, eu=7.0) as dienste:
        reihe = _angereichert(ort)
        gefragt = dienste.de if ort is MASUREN else dienste.eu
        assert gefragt.datenabrufe
    _kein_ausfall(reihe)
    assert quellenpfade() == {}


@pytest.mark.parametrize("ort", [BERLIN, ABRUZZEN, KORSIKA],
                         ids=["de_direct", "eu_direct", "fr_direct"])
def test_ac6_fenster_jenseits_des_horizonts(monkeypatch, ort):
    """AC-6, Fall 4: Etappe in vier Tagen, kein Modell reicht so weit ⇒ kein Hinweis,
    keine Vertretung, keine Zeile je Quelle."""
    with gewitterdienste(monkeypatch) as dienste:
        # #3908: Verlaengerung bis +120 h -- der Horizont liegt erst jenseits davon.
        reihe = _angereichert(ort, ab_h=130)
        assert dienste.eu.datenabrufe == []
    _kein_ausfall(reihe)
    assert quellenpfade() == {}


# ---------------------------------------------------------------------------
# AC-9: Journal je Quelle
# ---------------------------------------------------------------------------

def test_ac9_erfolg_in_frankreich_verdeckt_den_dwd_ausfall_nicht(monkeypatch):
    """AC-9: gemischter Lauf, Frankreich zuletzt. Im gemeinsamen Pfad steht der Erfolg
    vorn, je Quelle bleibt der DWD-Ausfall sichtbar."""
    with gewitterdienste(monkeypatch, fr=0.25):
        _angereichert(BERLIN)
        _angereichert(KORSIKA)
    assert ausgaenge("thunder")[-1] == "ok"
    assert quellenpfade() == {
        "thunder_de_direct": ["unavailable"], "thunder_eu_direct": ["unavailable"],
        "thunder_fr_direct": ["ok"],
    }


@pytest.mark.parametrize("wert", [7.0, None], ids=["dienst_liefert", "dienst_tot"])
def test_ac9_vorwaermen_schreibt_keine_zeile(monkeypatch, wert):
    """AC-9: das Vorwaermen ruft nur den Anbieter; geschrieben wird im gemeinsamen
    Anschluss. Sonst zaehlte jedes Fenster doppelt."""
    start = dwd._latest_run(datetime.now(timezone.utc))
    with gewitterdienste(monkeypatch, de=wert) as dienste:
        dwd.DwdDirectProvider().prewarm_windows(
            BERLIN, [(start, start + timedelta(hours=1)),
                     (start + timedelta(hours=1), start + timedelta(hours=2))])
        assert dienste.de.datenabrufe
    assert ausgaenge("thunder") == []
    assert quellenpfade() == {}


def test_ac9_direkter_anbieterabruf_schreibt_keine_zeile(monkeypatch):
    """Der Anbieter selbst fuehrt kein Journal je Quelle (Spec Punkt 3)."""
    start = dwd_eu._latest_run(datetime.now(timezone.utc))
    with gewitterdienste(monkeypatch, eu=7.0):
        dwd_eu.DwdEuDirectProvider().fetch_thunder_signals_named(
            ABRUZZEN, start, start + timedelta(hours=1))
    assert quellenpfade() == {}
