"""TDD -- Issue #4194: Stundenwerte des Vortags je Orte-Abo aufheben.

Additiv zum datierten Tagesaggregat (#3342): dieselbe Datei, dieselbe
Aufbewahrung. Kette wie in ``test_orte_vortag_vergleich_3342.py`` (echter
Versandpfad, Wetter offline, Versand nur an der Netz-Naht ersetzt).
"""
from __future__ import annotations

import dataclasses
import json

from tests.helpers.einstellung_gleich_mail_orte import (
    ORTE,
    ZIELTAG,
    _ergebnis_je_ort,
)
from tests.tdd.test_orte_vortag_vergleich_3342 import _dateien, _preset, _senden

ABO = "orte-stunden"


def _store(uid):
    from services.compare_weather_snapshot import CompareWeatherSnapshotService

    return CompareWeatherSnapshotService(user_id=uid)


def _werte(punkte):
    return [(p.ts, p.t2m_c, p.precip_1h_mm, p.gust_kmh, p.thunder_level) for p in punkte]


def test_nach_versand_sind_stundenwerte_je_ort_ladbar(monkeypatch):
    uid, *_ = _senden(monkeypatch, _preset(preset_id=ABO, schalter=False))

    for loc_id in ORTE:
        gesendet = _ergebnis_je_ort()[loc_id].hourly_data
        geladen = _store(uid).load_vortag_stunden(ABO, loc_id, ZIELTAG)
        assert geladen is not None, loc_id
        assert _werte(geladen) == _werte(gesendet)
        assert _store(uid).load_vortag(ABO, loc_id, ZIELTAG) is not None


def test_zwei_nutzer_sehen_nur_eigene_stunden(monkeypatch):
    uid_a, *_ = _senden(monkeypatch, _preset(preset_id=ABO))
    uid_b = f"{uid_a}-b"
    loc_id = list(ORTE)[0]

    assert _store(uid_b).load_vortag_stunden(ABO, loc_id, ZIELTAG) is None
    assert _dateien(uid_b, ABO) == []

    punkt_a = _store(uid_a).load_vortag_stunden(ABO, loc_id, ZIELTAG)[0]
    punkt_b = dataclasses.replace(punkt_a, t2m_c=-33.0)
    summary = _store(uid_a).load_vortag(ABO, loc_id, ZIELTAG)
    _store(uid_b).save_vortag(ABO, loc_id, ZIELTAG, summary, hourly=[punkt_b])

    assert [p.t2m_c for p in _store(uid_b).load_vortag_stunden(ABO, loc_id, ZIELTAG)] == [-33.0]
    assert _store(uid_a).load_vortag_stunden(ABO, loc_id, ZIELTAG)[0].t2m_c == punkt_a.t2m_c


def test_handversand_schreibt_keine_stunden(monkeypatch):
    uid, *_ = _senden(monkeypatch, _preset(preset_id=ABO), on_demand=True)

    for loc_id in ORTE:
        assert _store(uid).load_vortag_stunden(ABO, loc_id, ZIELTAG) is None


def test_altbestand_ohne_stunden_bleibt_lesbar(monkeypatch):
    uid, *_ = _senden(monkeypatch, _preset(preset_id=ABO))
    loc_id = list(ORTE)[0]
    pfad = _store(uid)._vortag_path(ABO, loc_id, ZIELTAG)
    roh = json.loads(pfad.read_text())
    del roh["hourly"]
    pfad.write_text(json.dumps(roh))

    assert _store(uid).load_vortag(ABO, loc_id, ZIELTAG) is not None
    assert _store(uid).load_vortag_stunden(ABO, loc_id, ZIELTAG) is None


def test_beschaedigte_stunden_stoeren_das_aggregat_nicht(monkeypatch):
    uid, *_ = _senden(monkeypatch, _preset(preset_id=ABO))
    loc_id = list(ORTE)[0]
    pfad = _store(uid)._vortag_path(ABO, loc_id, ZIELTAG)
    roh = json.loads(pfad.read_text())
    roh["hourly"] = [{"ts": "kaputt"}]
    pfad.write_text(json.dumps(roh))

    assert _store(uid).load_vortag_stunden(ABO, loc_id, ZIELTAG) is None
    assert _store(uid).load_vortag(ABO, loc_id, ZIELTAG) is not None
