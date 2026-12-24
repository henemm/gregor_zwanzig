"""TDD-RED: Issue #221 — Validator-Sichtbarkeits-Endpoints.

Spec: docs/specs/modules/issue_221_validator_observability_endpoints.md

Endpoints für den External Validator:
- GET  /api/_validator/format-metric
- POST /api/trips/{id}/alert-preview

Keine Mocks — Tests laufen gegen echte Trip-Fixtures aus data/users/. Wo eine
spezifische Trip-Konfiguration im Repo nicht existiert, legen wir den
Test-Trip als echte JSON-Datei an und räumen anschließend auf.

Issue #1250 Scheibe 7a (Adversary F001): Fixtures liegen unter
data/users/<uid>/briefings/ (nicht trips/) -- api/routers/validator.py::
_load_trip_raw liest seit dem Cutover dort.

Issue #1308-Update: api/routers/validator.py importiert jetzt bare
(`from app.loader import ...`) -- damit greift die #1133-Isolation
(tests/conftest.py::_isolate_data_root) auch hier. Die Fixtures schreiben
weiterhin bewusst in den echten data/-Baum und raeumen ihn danach ab; das
gesamte Modul ist deshalb mit `real_data_root` markiert (Opt-out aus der
Isolation), statt sich auf einen zufaelligen Import-Stil zu verlassen.

In der RED-Phase scheitert bereits der Router-Import — das ist erwartet und
beweist, dass die Funktion noch nicht existiert.
"""

from __future__ import annotations

import json
import shutil
import uuid
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

pytestmark = pytest.mark.real_data_root


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def client():
    """FastAPI TestClient für den validator-Router (Modul existiert in RED nicht)."""
    from api.routers import validator  # RED: ImportError erwartet
    app = FastAPI()
    app.include_router(validator.router)
    return TestClient(app)


# ---------------------------------------------------------------------------
# Adversary F001 (bleibender Regressionstest, Issue #1250 Scheibe 7a):
# _load_trip_raw muss briefings/<id>.json lesen, NICHT das stillgelegte
# trips/<id>.json -- sonst liefert der External Validator nach dem Cutover
# einen 404 oder einen veralteten Trip-Stand.
# ---------------------------------------------------------------------------

def test_f001_validator_load_trip_raw_reads_briefings_not_stale_trips():
    """F001: briefings/<id>.json (aktuell) UND ein abweichendes, stale
    trips/<id>.json existieren fuer dieselbe ID -- _load_trip_raw muss den
    briefings/-Stand liefern, nicht 404 und nicht den Alt-Stand."""
    from api.routers.validator import _load_trip_raw

    user_id = f"test_f001_{uuid.uuid4().hex[:8]}"
    trip_id = "trip-f001"
    user_dir = Path("data/users") / user_id
    try:
        briefings_dir = user_dir / "briefings"
        briefings_dir.mkdir(parents=True, exist_ok=True)
        (briefings_dir / f"{trip_id}.json").write_text(json.dumps({
            "id": trip_id, "name": "Aktueller Stand (briefings)",
            "stages": [], "kind": "route",
        }))

        trips_dir = user_dir / "trips"
        trips_dir.mkdir(parents=True, exist_ok=True)
        (trips_dir / f"{trip_id}.json").write_text(json.dumps({
            "id": trip_id, "name": "Veralteter Stand (trips, stale)",
            "stages": [],
        }))

        data = _load_trip_raw(user_id, trip_id)
        assert data is not None, (
            "F001: _load_trip_raw liefert None -- liest noch trips/ statt briefings/"
        )
        assert data["name"] == "Aktueller Stand (briefings)", (
            f"F001: _load_trip_raw liefert nicht den briefings/-Stand: {data.get('name')!r}"
        )
    finally:
        shutil.rmtree(user_dir, ignore_errors=True)


def test_validator_raw_passes_vergleich_but_trip_builder_rejects_it():
    """AC-37 (Issue #1250 Scheibe 7b) invertiert den frueheren S7a-Vertrag:
    briefings/ traegt nach dem vergleich-Cutover BEIDE kinds. Der Rohpfad
    (`_load_trip_raw`) gibt einen kind='vergleich'-Eintrag jetzt ZURUECK (damit
    der External Validator ihn als ComparePreset lesen kann), waehrend der
    Trip-Bau-Pfad (`_load_trip_for_validator`) ihn ablehnt -- die
    'kein-Trip-aus-vergleich'-Invariante wanderte vom Roh- in den Trip-Bau-Pfad."""
    from api.routers.validator import _load_trip_for_validator, _load_trip_raw

    user_id = f"test_f001b_{uuid.uuid4().hex[:8]}"
    trip_id = "preset-f001"
    user_dir = Path("data/users") / user_id
    try:
        briefings_dir = user_dir / "briefings"
        briefings_dir.mkdir(parents=True, exist_ok=True)
        (briefings_dir / f"{trip_id}.json").write_text(json.dumps({
            "id": trip_id, "name": "Ein Vergleichs-Preset", "kind": "vergleich",
        }))

        raw = _load_trip_raw(user_id, trip_id)
        assert raw is not None and raw.get("kind") == "vergleich", (
            f"AC-37: der Rohpfad muss den vergleich-Eintrag durchreichen "
            f"(fuer den ComparePreset-Leser), bekam: {raw!r}"
        )

        trip = _load_trip_for_validator(user_id, trip_id)
        assert trip is None, (
            f"AC-37: ein vergleich-Briefing darf NICHT in einen Trip fehl-geparst "
            f"werden (Invariante im Trip-Bau-Pfad), bekam: {trip!r}"
        )
    finally:
        shutil.rmtree(user_dir, ignore_errors=True)


# ---------------------------------------------------------------------------
# Endpoint #1: /api/_validator/format-metric (AC-1, AC-2)
# ---------------------------------------------------------------------------

class TestFormatMetricEndpoint:
    """AC-1, AC-2: Pure-Function-Wrapper um format_metric_value."""

    def test_ac1_meter_value_de_thousand_separator(self, client):
        """AC-1: unit=m, value=12240 → '12.240 m' (DE-Tausender-Trenner)."""
        resp = client.get(
            "/api/_validator/format-metric",
            params={"unit": "m", "value": 12240},
        )
        assert resp.status_code == 200, f"Body: {resp.text[:200]}"
        assert resp.json() == {"formatted": "12.240 m"}

    def test_ac2_percent_signed_rounds_to_integer(self, client):
        """AC-2: unit=%, value=33.5, signed=true → '+34 %' (kaufmännisch gerundet)."""
        resp = client.get(
            "/api/_validator/format-metric",
            params={"unit": "%", "value": 33.5, "signed": "true"},
        )
        assert resp.status_code == 200, f"Body: {resp.text[:200]}"
        assert resp.json() == {"formatted": "+34 %"}


# ---------------------------------------------------------------------------
# Endpoint #2: POST /api/trips/{id}/alert-preview (AC-4, AC-5, AC-6)
# ---------------------------------------------------------------------------

ALERT_BODY_VISIBILITY = {
    "changes": [
        {
            "metric": "visibility_min_m",
            "old_value": 12240,
            "new_value": 38440,
            "delta": 26200,
            "threshold": 1000,
            "severity": "moderate",
            "direction": "increase",
            "segment_id": "2",
        }
    ],
    "segment_times": [
        {"segment_id": "2", "start": "14:00", "end": "16:00"}
    ],
}


class TestAlertPreviewEndpoint:
    """AC-4, AC-5, AC-6: Alert-Mail-Render-Preview ohne Versand."""

    def test_ac4_visibility_change_renders_segment_line(self, client):
        """AC-4: Body mit Sichtweite-Change → Plain enthält erwartete Zeile."""
        resp = client.post(
            "/api/trips/gr221-mallorca/alert-preview",
            params={"user_id": "default"},
            json=ALERT_BODY_VISIBILITY,
        )
        assert resp.status_code == 200, f"Body: {resp.text[:200]}"
        data = resp.json()
        assert "email_html" in data and "email_plain" in data
        assert isinstance(data["email_html"], str) and isinstance(data["email_plain"], str)
        # Kanonischer Renderer: Werte müssen in email_plain enthalten sein
        assert "12.240" in data["email_plain"], \
            f"email_plain fehlt '12.240': {data['email_plain'][:300]}"
        assert "38.440" in data["email_plain"], \
            f"email_plain fehlt '38.440': {data['email_plain'][:300]}"
        assert "1.000" in data["email_plain"], \
            f"email_plain fehlt Schwelle '1.000': {data['email_plain'][:300]}"
        assert "12.240" in data["email_html"] and "38.440" in data["email_html"], \
            "HTML muss die Sichtweite-Werte enthalten"

    def test_ac5_no_side_effects_no_smtp_no_throttle_write(self, client):
        """AC-5: Endpoint ändert weder Throttle-File noch Snapshot — seiteneffektfrei."""
        throttle_file = Path("data/users/default/alert_throttle.json")
        before_mtime = throttle_file.stat().st_mtime if throttle_file.exists() else None

        for _ in range(3):
            resp = client.post(
                "/api/trips/gr221-mallorca/alert-preview",
                params={"user_id": "default"},
                json=ALERT_BODY_VISIBILITY,
            )
            assert resp.status_code == 200, f"Body: {resp.text[:200]}"

        after_mtime = throttle_file.stat().st_mtime if throttle_file.exists() else None
        assert before_mtime == after_mtime, \
            f"Throttle-File darf NICHT verändert werden (before={before_mtime}, after={after_mtime})"

    def test_ac6_foreign_user_trip_returns_404(self, client):
        """AC-6: Trip gehört User B, Request mit user_id=A → 404 (kein Datenleak)."""
        resp = client.post(
            "/api/trips/gr221-mallorca/alert-preview",
            params={"user_id": "fremder-user-existiert-nicht-12345"},
            json=ALERT_BODY_VISIBILITY,
        )
        assert resp.status_code == 404, f"Erwarte 404, bekam {resp.status_code}: {resp.text[:200]}"


# ---------------------------------------------------------------------------
# Issue #3946 AC-7: /api/_validator/detector-thresholds ist abgebaut
# ---------------------------------------------------------------------------

def test_3946_ac7_detector_thresholds_antwortet_nicht_gefunden(client):
    """GIVEN ein vorhandener Trip, für den der Prüf-Endpunkt bis #3946 200 lieferte
    WHEN `detector-thresholds` aufgerufen wird
    THEN 404; die übrigen Prüf-Endpunkte desselben Routers antworten weiter."""
    resp = client.get(
        "/api/_validator/detector-thresholds",
        params={"trip": "gr221-mallorca", "user_id": "default"},
    )
    assert resp.status_code == 404, resp.text[:200]
    bleibt = client.get("/api/_validator/format-metric", params={"unit": "m", "value": 1})
    assert bleibt.status_code == 200, bleibt.text[:200]
