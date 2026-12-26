"""TDD RED — Issue #3829 (Scheibe A von #3260 Schritt 6): `winner`/`score` entfernen.

Spec: docs/specs/modules/feat_3829_winner_score_entfernen.md (AC-1, AC-2, AC-3).

`GET /api/compare` liefert heute je Ort ein `score` und oben ein `winner`, die
seit #1110/#1359 nichts mehr steuern. Diese Tests pruefen das Verhalten:

- AC-1: Antwort von `GET /api/compare` fuer zwei verschiedene Nutzer ohne
  `winner` und ohne `score` an den Orten; jeder sieht nur seine eigenen Orte.
- AC-2: die Engine ordnet die Orte in der konfigurierten Reihenfolge, auch wenn
  ein frueherer Score die umgekehrte Reihenfolge ergeben haette. Die
  Zeichengleichheit der vier Kanaele belegt der unveraenderte Golden-Test
  ``tests/tdd/test_3237_golden_vier_kanaele.py``.
- AC-3: das Engine-Ergebnis (Objekt UND Roh-Dicts) traegt kein `score`, und
  `ComparisonResult` bietet kein `winner` mehr -- im Normal- und im Fehlerpfad.

Kein Mock-Theater: die einzige Naht ist die Netzgrenze
``services.comparison_engine._fetch_compare_series`` (per Attribut-Rebind durch
eine echte Funktion ersetzt, die eine Open-Meteo-artige Reihe liefert). Der
Router laeuft echt; nur ``load_all_locations`` ist durch einen Loader ersetzt,
der wie die Persistenz je Nutzer eine eigene Ortsliste liefert.

Kern-Schicht: ohne ``live``/``real_data_root``-Marker (Daten-Isolation aus
tests/conftest.py greift).
"""
from __future__ import annotations

import dataclasses
import sys
from pathlib import Path

import pytest
from freezegun import freeze_time

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from app.models import ForecastMeta, NormalizedTimeseries, Provider  # noqa: E402
from app.user import ComparisonResult, LocationResult, SavedLocation  # noqa: E402
from tests.tdd import _3869_orte_telegram_helfer as H  # noqa: E402

NUTZER_A = "nutzer-3829-a"
NUTZER_B = "nutzer-3829-b"


def _ort(ort_id: str, name: str, lat: float, lon: float) -> SavedLocation:
    return SavedLocation(id=ort_id, name=name, lat=lat, lon=lon,
                         elevation_m=1200, timezone="Europe/Vienna")


ORTE = {
    NUTZER_A: [_ort("a-huette", "Huette A", 47.2, 11.4),
               _ort("a-alm", "Alm A", 47.3, 11.5)],
    NUTZER_B: [_ort("b-pass", "Pass B", 46.6, 12.9)],
}


def _punkte(**fest):
    """Zieltag 0-23 Uhr + Ausblick (Open-Meteo-artig); ``fest`` ueberschreibt Felder."""
    return [dataclasses.replace(p, **fest) for p in H.stunden(0, 23) + H.ausblick()]


#: Je Ort eine eigene Reihe. "a-huette" bekommt Dauerregen und Sturm, "a-alm"
#: Sonne und Windstille: der fruehere Score haette "a-alm" vorn gesehen. Die
#: konfigurierte Reihenfolge bleibt trotzdem "a-huette", "a-alm" (AC-2).
REIHEN = {
    "a-huette": dict(precip_1h_mm=4.0, wind10m_kmh=70.0, gust_kmh=110.0, cloud_total_pct=100),
    "a-alm": dict(precip_1h_mm=0.0, wind10m_kmh=3.0, gust_kmh=5.0, cloud_total_pct=0),
    "b-pass": dict(),
}


@pytest.fixture
def netzgrenze(monkeypatch):
    """Ersetzt nur den Netzabruf: echte Funktion, Reihe je Ort aus ``REIHEN``.
    Ein Ort mit der Kennung ``kaputt`` liefert den Fehlerpfad."""
    import services.comparison_engine as ce

    def abruf(loc, hours, user_id):
        if loc.id == "kaputt":
            return None, "Abruf fehlgeschlagen", "abruf_fehler"
        meta = ForecastMeta(provider=Provider.OPENMETEO, model="icon_d2", grid_res_km=2.0)
        return NormalizedTimeseries(meta=meta, data=_punkte(**REIHEN.get(loc.id, {}))), None, None

    monkeypatch.setattr(ce, "_fetch_compare_series", abruf)
    return ce


@pytest.fixture
def zwei_nutzer(monkeypatch, netzgrenze):
    import app.loader as loader_mod

    monkeypatch.setattr(loader_mod, "load_all_locations",
                        lambda user_id=None, **kw: list(ORTE.get(user_id, [])))
    return ORTE


@pytest.fixture
def client():
    from fastapi.testclient import TestClient
    from api.main import app
    return TestClient(app)


def _engine_lauf(ce, orte):
    with freeze_time(H.JETZT):
        return ce.ComparisonEngine.run(
            locations=orte, time_window=(9, 16), target_date=H.ZIELTAG,
            official_alerts_enabled=False, user_id=NUTZER_A,
        )


# =============================================================================
# AC-1 — GET /api/compare: kein `winner`, kein `score`, je Nutzer nur eigene Orte
# =============================================================================

def test_ac1_compare_antwort_ohne_winner_und_score_je_nutzer(client, zwei_nutzer):
    antworten = {}
    with freeze_time(H.JETZT):
        for nutzer in (NUTZER_A, NUTZER_B):
            resp = client.get(
                f"/api/compare?location_ids=*&user_id={nutzer}"
                f"&target_date={H.ZIELTAG.isoformat()}&time_window_start=9&time_window_end=16"
            )
            assert resp.status_code == 200, f"{nutzer}: {resp.status_code} {resp.text[:300]}"
            antworten[nutzer] = resp.json()

    for nutzer, daten in antworten.items():
        assert "winner" not in daten, (
            f"Antwort fuer {nutzer} traegt noch `winner` = {daten.get('winner')!r} "
            "(wirkungsloses Feld, #3829)"
        )
        orte = daten.get("locations") or []
        assert orte, f"Antwort fuer {nutzer} ohne Orte: {daten}"
        mit_score = [o["id"] for o in orte if "score" in o]
        assert not mit_score, f"Orte von {nutzer} tragen noch `score`: {mit_score}"

    ids = {n: [o["id"] for o in d["locations"]] for n, d in antworten.items()}
    assert ids[NUTZER_A] == ["a-huette", "a-alm"], ids
    assert ids[NUTZER_B] == ["b-pass"], ids
    assert not set(ids[NUTZER_A]) & set(ids[NUTZER_B]), f"Cross-User-Leck: {ids}"


def test_ac1_compare_uebrige_felder_bleiben(client, zwei_nutzer):
    """Gegenprobe: nur `score`/`winner` fallen weg, die tragenden Felder bleiben."""
    with freeze_time(H.JETZT):
        resp = client.get(
            f"/api/compare?location_ids=*&user_id={NUTZER_B}"
            f"&target_date={H.ZIELTAG.isoformat()}&time_window_start=9&time_window_end=16"
        )
    daten = resp.json()
    for feld in ("target_date", "time_window", "created_at", "locations"):
        assert feld in daten, f"Feld {feld!r} fehlt: {sorted(daten)}"
    ort = daten["locations"][0]
    for feld in ("id", "name", "elevation_m", "error", "error_code", "temp_max", "wind_max"):
        assert feld in ort, f"Ortsfeld {feld!r} fehlt: {sorted(ort)}"


def test_ac1_compare_nimmt_activity_profile_weiter_an(client, zwei_nutzer):
    """#3829/F001: ersetzt ``test_compare_accepts_activity_profile`` aus dem
    geloeschten ``test_sport_aware_scoring.py``. Der Parameter
    ``activity_profile`` bleibt gueltig (200, kein 422), obwohl er nach dem
    Score-Rueckbau keine Bewertung mehr steuert; die Antwort traegt die Orte
    des eigenen Nutzers, ohne `winner`/`score`."""
    with freeze_time(H.JETZT):
        resp = client.get(
            f"/api/compare?location_ids=*&user_id={NUTZER_A}&activity_profile=wandern"
            f"&target_date={H.ZIELTAG.isoformat()}&time_window_start=9&time_window_end=16"
        )
    assert resp.status_code == 200, f"{resp.status_code} {resp.text[:300]}"
    daten = resp.json()
    assert [o["id"] for o in daten["locations"]] == ["a-huette", "a-alm"], daten["locations"]
    assert "winner" not in daten
    assert not [o["id"] for o in daten["locations"] if "score" in o]


# =============================================================================
# AC-2 — konfigurierte Ortsreihenfolge, nicht nach (frueherem) Score sortiert
# =============================================================================

def test_ac2_engine_haelt_konfigurierte_reihenfolge(netzgrenze):
    result = _engine_lauf(netzgrenze, ORTE[NUTZER_A])
    assert [lr.location.id for lr in result.locations] == ["a-huette", "a-alm"], (
        "Die Engine muss die konfigurierte Reihenfolge halten (#1359), "
        f"nicht nach Wetterguete sortieren: {[lr.location.id for lr in result.locations]}"
    )


# =============================================================================
# AC-3 — Engine-Ergebnis ohne `score`, ComparisonResult ohne `winner`
# =============================================================================

def test_ac3_location_result_hat_kein_score_feld():
    felder = {f.name for f in dataclasses.fields(LocationResult)}
    assert "score" not in felder, "LocationResult.score ist wirkungslos und muss entfallen (#3829)"


def test_ac3_comparison_result_bietet_kein_winner():
    assert not hasattr(ComparisonResult, "winner"), (
        "ComparisonResult.winner ist wirkungslos und muss entfallen (#3829)"
    )


def test_ac3_engine_normal_und_fehlerpfad_ohne_score(netzgrenze):
    orte = ORTE[NUTZER_A] + [_ort("kaputt", "Kaputt", 47.0, 11.0)]
    result = _engine_lauf(netzgrenze, orte)
    nach_id = {lr.location.id: lr for lr in result.locations}
    assert nach_id["a-huette"].error is None, nach_id["a-huette"].error
    assert nach_id["kaputt"].error, "Fehlerpfad nicht erreicht"
    for lr in result.locations:
        assert not hasattr(lr, "score"), f"{lr.location.id}: LocationResult traegt `score`"
    assert not hasattr(result, "winner"), "ComparisonResult traegt `winner`"


@pytest.mark.parametrize("ort_id", ["a-alm", "kaputt"])
def test_ac3_roh_dict_ohne_score(netzgrenze, ort_id):
    """Datenschicht ``fetch_forecast_for_location``: Normal- und Fehlerpfad."""
    roh = netzgrenze.fetch_forecast_for_location(
        _ort(ort_id, ort_id, 47.3, 11.5), user_id=NUTZER_A)
    if ort_id == "kaputt":
        assert roh.get("error"), roh
    else:
        assert roh.get("error") is None, roh.get("error")
    assert "score" not in roh, f"Roh-Dict fuer {ort_id} traegt `score` = {roh.get('score')!r}"
