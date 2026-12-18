"""#3908 Nachtrag aus der Adversary-Pruefung (Befunde F001-F007).

Spec: docs/specs/modules/ausblick_blitzpotenzial_icon_eu.md (AC-4, AC-5, AC-10, AC-11,
Implementation Details „Schwanz-Bestimmung“ und „Abruf“).

Jede Zusicherung wird dort geprueft, wo sie wirkt: am echten Anschluss `enrich_thunder`
bzw. am echten `DwdEuDirectProvider` gegen lokale HTTP-Dienste (`_3908_helfer.dienste`).
Kein Mock()/patch(); `monkeypatch` setzt nur Adressen, Konstanten und die Anbieter-
Registry (Muster `test_thunder_named_signals_enrichment.py`).
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import numpy as np
import pytest

from _dwd_neue_ablage import konstante_datei, werte_datei
from tests.helpers.gewitterquellen import ausgaenge
from tests.tdd._3908_helfer import (
    BERLIN, TOKIO, anreichern, dienste, herkunft, lpi_abrufe, nur_lpi, reihe_ab,
    reihe_ab_jetzt, stunden,
)

pytestmark = pytest.mark.timeout(90)

UTC = timezone.utc
JETZT = datetime(2026, 12, 18, 17, 30, tzinfo=UTC)
LAUF_06Z = datetime(2026, 12, 18, 6, tzinfo=UTC)
PRIMAER_H = 24
ZUSATZ = "thunder_additive"  # Journalpfad der Verlaengerung (PATH_THUNDER_ADDITIVE)


def _abrufen(ort, offsets):
    from providers import dwd_eu

    return dwd_eu.DwdEuDirectProvider().fetch_lpi_verlaengerung(
        ort, LAUF_06Z, list(offsets), jetzt=JETZT)


# ---------------------------------------------------------------------------
# F001: Totalausfall der Verlaengerung -> ganzer Schwanz `thunder_gap`
# ---------------------------------------------------------------------------

def test_f001_verlaengerung_http_500_ganzer_schwanz_ist_luecke(monkeypatch):
    """F001 (AC-10/ADR-0140): GIVEN ICON-D2 belegt die ersten 24 Stunden und ICON-EU
    antwortet fuer jede `lpi_con_max`-Datei mit HTTP 500 / WHEN eine 48-h-Reihe in Berlin
    angereichert wird / THEN traegt jede Schwanzstunde `thunder_gap` (`?`), keine
    Primaerstunde, `extension_lpi_hours` bleibt leer, und es ist kein Totalausfall der
    Reihe. Das Budget ist klein gesetzt, damit die Wiederholpausen den Test nicht dehnen."""
    from providers import dwd_eu

    monkeypatch.setattr(dwd_eu, "VERLAENGERUNG_DEADLINE_SECONDS", 1.0)

    def eu(abruf, gitter):
        return 500 if abruf.param == "lpi_con_max" else konstante_datei(gitter, 0.0)

    with dienste(monkeypatch, de=60.0, eu=eu, de_orte=[BERLIN], eu_orte=[BERLIN]) as d:
        reihe = anreichern(reihe_ab_jetzt(3, 2 * PRIMAER_H), BERLIN)
        assert lpi_abrufe(d.eu), "Vorbedingung: die Verlaengerung hat ICON-EU gefragt"

    primaer, schwanz = reihe.data[:PRIMAER_H], reihe.data[PRIMAER_H:]
    assert [dp.lightning_potential_max_lpi_jkg for dp in primaer] == [60.0] * PRIMAER_H
    assert not any(dp.thunder_gap for dp in primaer)
    assert [bool(dp.thunder_gap) for dp in schwanz] == [True] * PRIMAER_H, (
        "Totalausfall der Verlaengerung nicht als Luecke sichtbar")
    assert all(dp.lightning_potential_lpi_jkg is None for dp in schwanz)
    assert reihe.meta.extension_lpi_hours == []
    assert not reihe.meta.thunder_unavailable


# ---------------------------------------------------------------------------
# F002: Maske in einer SPAETEREN Datei bricht nicht ab
# ---------------------------------------------------------------------------

def test_f002_spaetere_maske_ist_kein_abbruch_und_keine_luecke(monkeypatch):
    """F002 (AC-11 nur fuer den ERSTEN Wert): GIVEN die Datei +25 liefert 30 J/kg, die
    Datei +27 markiert die Zelle als Fehlwert / WHEN +25..+30 abgerufen werden / THEN
    laufen die Abrufe weiter, nur +27 ist ohne Wert, und es gibt keine Luecke."""
    def eu(abruf, gitter):
        if abruf.param == "lpi_con_max" and abruf.stunde == 27:
            n = len(gitter.lat)
            return werte_datei(gitter, np.zeros(n), fehlt=np.ones(n, dtype=bool))
        return konstante_datei(gitter, 30.0)

    with dienste(monkeypatch, eu=eu, eu_orte=[BERLIN]) as d:
        werte = _abrufen(BERLIN, range(25, 31))
    assert sorted(a.stunde for a in lpi_abrufe(d.eu)) == list(range(25, 31))
    assert dict(werte) == {25: 30.0, 26: 30.0, 27: None, 28: 30.0, 29: 30.0, 30: 30.0}
    assert not werte.luecken


# ---------------------------------------------------------------------------
# F003: Verlaengerung wirft -> Anreicherung bleibt stehen
# ---------------------------------------------------------------------------

class _WerfendeVerlaengerung:
    """Quelle, deren Verlaengerung mit einer Ausnahme scheitert (Registry-Eintrag)."""

    @property
    def name(self) -> str:
        return "test_werfende_verlaengerung"

    def fetch_thunder_signals(self, location, start=None, end=None):
        return {}

    def fetch_lpi_verlaengerung(self, location, basis, offsets, jetzt=None):
        raise RuntimeError("Verlaengerung kaputt (Test)")


def test_f003_werfende_verlaengerung_kippt_die_anreicherung_nicht(monkeypatch):
    """F003 (fail-soft): GIVEN ICON-D2 belegt die ersten 24 Stunden und die
    Verlaengerungsquelle wirft / WHEN eine 48-h-Reihe in Berlin angereichert wird / THEN
    bleiben die Primaerwerte und -stufen, es gibt keinen Ausfall und keine Luecke, und
    der Schwanz bleibt ohne Blitzpotenzial."""
    from app.models import ThunderLevel
    from providers import base as registry

    with dienste(monkeypatch, de=60.0, eu=nur_lpi(lambda _a: 40.0),
                 de_orte=[BERLIN], eu_orte=[BERLIN]):
        monkeypatch.setitem(registry._PROVIDER_FACTORIES, "eu_direct", _WerfendeVerlaengerung)
        reihe = anreichern(reihe_ab_jetzt(3, 2 * PRIMAER_H), BERLIN)

    primaer, schwanz = reihe.data[:PRIMAER_H], reihe.data[PRIMAER_H:]
    assert [dp.lightning_potential_max_lpi_jkg for dp in primaer] == [60.0] * PRIMAER_H
    assert {dp.thunder_level for dp in primaer} == {ThunderLevel.HIGH}
    assert not reihe.meta.thunder_unavailable, "Werfende Verlaengerung als Totalausfall"
    assert not any(dp.thunder_gap for dp in reihe.data)
    assert all(dp.lightning_potential_lpi_jkg is None for dp in schwanz)
    assert reihe.meta.extension_lpi_hours == []


# ---------------------------------------------------------------------------
# F004: AC-5 an der Wirkstelle
# ---------------------------------------------------------------------------

def test_f004_ausfallmerkmal_ohne_luecken_dahinter_keine_verlaengerung(monkeypatch):
    """F004 (AC-5): GIVEN eine Reihe, deren Anbieter `thunder_unavailable` schon gesetzt
    hat, mit Primaerwerten in den ersten 24 Stunden und Stunden OHNE `thunder_gap`
    dahinter / WHEN der Anschluss laeuft / THEN gibt es keinen einzigen
    `lpi_con_max`-Abruf, `extension_lpi_hours` bleibt leer, der Schwanz ohne Wert."""
    reihe = reihe_ab_jetzt(3, 2 * PRIMAER_H)
    for dp in reihe.data[:PRIMAER_H]:
        dp.lightning_potential_max_lpi_jkg = 60.0
    reihe.meta.thunder_unavailable = True
    assert not any(dp.thunder_gap for dp in reihe.data[PRIMAER_H:]), "Vorbedingung"

    with dienste(monkeypatch, de=60.0, eu=nur_lpi(lambda _a: 40.0),
                 de_orte=[BERLIN], eu_orte=[BERLIN]) as d:
        anreichern(reihe, BERLIN)
        abrufe = lpi_abrufe(d.eu)

    assert abrufe == [], f"Verlaengerung trotz Ausfallmerkmal: {abrufe}"
    assert reihe.meta.extension_lpi_hours == []
    assert all(dp.lightning_potential_lpi_jkg is None for dp in reihe.data[PRIMAER_H:])


# ---------------------------------------------------------------------------
# F005: nach Budget-Ende kein Dateiabruf mehr
# ---------------------------------------------------------------------------

def test_f005_abgelaufenes_budget_kein_einziger_dateiabruf(monkeypatch):
    """F005 (AC-10): GIVEN ein Verlaengerungs-Budget, das schon beim Start abgelaufen ist
    / WHEN +25..+48 abgerufen werden / THEN wird keine einzige Datei angefragt, und jeder
    Offset ist Luecke."""
    from providers import dwd_eu

    monkeypatch.setattr(dwd_eu, "VERLAENGERUNG_DEADLINE_SECONDS", -1.0)
    offsets = list(range(25, 49))
    with dienste(monkeypatch, eu=nur_lpi(lambda _a: 30.0), eu_orte=[BERLIN]) as d:
        werte = _abrufen(BERLIN, offsets)
        abrufe = list(d.eu.datenabrufe)
    assert abrufe == [], f"Abrufe nach Budget-Ende: {abrufe}"
    assert set(werte.luecken) == set(offsets)
    assert all(w is None for w in werte.values())


# ---------------------------------------------------------------------------
# F006: Journalzeile der Verlaengerung
# ---------------------------------------------------------------------------

def _zusatz_ausgaenge_bei(monkeypatch, ort, **kwargs) -> tuple:
    vorher = len(ausgaenge(ZUSATZ))
    verzoegerung = kwargs.pop("verzoegerung", 0.0)
    with dienste(monkeypatch, de=60.0, eu=nur_lpi(lambda _a: 40.0), de_orte=[BERLIN],
                 eu_orte=[BERLIN], eu_verzoegerung_s=verzoegerung):
        reihe = anreichern(reihe_ab_jetzt(3, 2 * PRIMAER_H), ort)
    return ausgaenge(ZUSATZ)[vorher:], reihe


def test_f006_journal_ok_bei_vollem_erfolg(monkeypatch):
    """F006: GIVEN die Verlaengerung fuellt den ganzen Schwanz / THEN genau eine
    Journalzeile `thunder_additive` mit `ok`."""
    neu, reihe = _zusatz_ausgaenge_bei(monkeypatch, BERLIN)
    assert herkunft(reihe) == set(stunden(reihe)[PRIMAER_H:]), "Vorbedingung"
    assert neu == ["ok"]


def test_f006_journal_partial_bei_teilluecken(monkeypatch):
    """F006: GIVEN das Verlaengerungs-Budget endet mitten im Schwanz / THEN genau eine
    Journalzeile `thunder_additive` mit `partial`."""
    from providers import dwd_eu

    monkeypatch.setattr(dwd_eu, "VERLAENGERUNG_DEADLINE_SECONDS", 0.8)
    neu, reihe = _zusatz_ausgaenge_bei(monkeypatch, BERLIN, verzoegerung=0.15)
    assert herkunft(reihe) and any(dp.thunder_gap for dp in reihe.data), "Vorbedingung"
    assert neu == ["partial"]


def test_f006_journal_keine_zeile_bei_maske(monkeypatch):
    """F006 (AC-11): GIVEN Tokio ausserhalb des ICON-EU-Gitters / THEN keine
    Journalzeile der Verlaengerung."""
    neu, reihe = _zusatz_ausgaenge_bei(monkeypatch, TOKIO)
    assert reihe.meta.extension_lpi_hours == [], "Vorbedingung"
    assert neu == []


# ---------------------------------------------------------------------------
# F007: Offset 0 (und Vergangenes) wird nie abgerufen
# ---------------------------------------------------------------------------

def test_f007_schwanz_beginnt_bei_offset_1():
    """F007 (Offset-Konvention des Anschlusses, Nullpunkt = `_bezugszeitpunkt`): GIVEN
    eine Reihe ohne jedes Gewittersignal, die drei Stunden vor jetzt beginnt / WHEN der
    Schwanz bestimmt wird / THEN beginnt er bei Offset 1 (volle Stunde jetzt), nie bei 0
    oder in der Vergangenheit, und reicht lueckenlos bis zum Ende der Reihe."""
    from providers.thunder_enrichment import _bezugszeitpunkt, _schwanz_offsets

    jetzt = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    reihe = reihe_ab(jetzt - timedelta(hours=3), 8)
    offsets = _schwanz_offsets(reihe, _bezugszeitpunkt(reihe))
    assert offsets == [1, 2, 3, 4, 5], offsets


# ---------------------------------------------------------------------------
# F101: zweiter Lauf auf derselben Reihe -> Herkunft bleibt eindeutig
# ---------------------------------------------------------------------------

def test_f101_zweiter_lauf_herkunft_eindeutig(monkeypatch):
    """F101: GIVEN eine bereits verlaengerte 48-h-Reihe in Berlin / WHEN `enrich_thunder`
    ein zweites Mal laeuft, einmal unveraendert und einmal nachdem die Schwanzwerte
    geleert wurden (die Meta bleibt, der Schwanz wird neu verlaengert) / THEN enthaelt
    `extension_lpi_hours` jede Stunde genau einmal und genau die Schwanzstunden.
    Der unveraenderte zweite Lauf erreicht die Verlaengerung nicht (der Schwanz ist dann
    belegt); erst der geleerte Schwanz prueft die Eindeutigkeit dort, wo sie wirkt."""
    with dienste(monkeypatch, de=60.0, eu=nur_lpi(lambda _a: 40.0),
                 de_orte=[BERLIN], eu_orte=[BERLIN]):
        reihe = anreichern(reihe_ab_jetzt(3, 2 * PRIMAER_H), BERLIN)
        anreichern(reihe, BERLIN)
        assert len(reihe.meta.extension_lpi_hours) == PRIMAER_H
        for dp in reihe.data[PRIMAER_H:]:
            dp.lightning_potential_lpi_jkg = None
        anreichern(reihe, BERLIN)

    hours = reihe.meta.extension_lpi_hours
    assert len(hours) == len(set(hours)) == PRIMAER_H, f"Doppelte Herkunft: {len(hours)}"
    assert herkunft(reihe) == set(stunden(reihe)[PRIMAER_H:])
    assert [dp.lightning_potential_lpi_jkg for dp in reihe.data[PRIMAER_H:]] == [40.0] * PRIMAER_H


# ---------------------------------------------------------------------------
# F102: 404 nach bestaetigtem Lauf ist eine Luecke, kein Laufwechsel
# ---------------------------------------------------------------------------

def test_f102_404_mitten_in_der_reihe_nur_diese_luecke_kein_laufwechsel(monkeypatch):
    """F102 (AC-8/ADR-0140): GIVEN der Lauf 06Z liefert +25 und +26, die Datei +27 fehlt
    (404) / WHEN +25..+30 abgerufen werden / THEN ist nur +27 Luecke, alle anderen tragen
    Werte aus 06Z, und der Vorlauf 00Z wird nie angefragt."""
    with dienste(monkeypatch, eu=nur_lpi(lambda a: None if a.stunde == 27 else 30.0),
                 eu_orte=[BERLIN]) as d:
        werte = _abrufen(BERLIN, range(25, 31))
        laeufe = [a.lauf for a in lpi_abrufe(d.eu)]
    assert set(laeufe) == {"2026121806"}, f"Laufwechsel nach bestaetigtem Lauf: {laeufe}"
    assert dict(werte) == {25: 30.0, 26: 30.0, 27: None, 28: 30.0, 29: 30.0, 30: 30.0}
    assert set(werte.luecken) == {27}
