"""Issue #3367: das erste Speichern der Tabelle "Was steht wo" aendert die Briefing-Groessen nicht.

Go legt bei einem Trip mit leerem display_config nach dem Speichern `{"metrics": [], "placements": {...}}` an
(SaveBriefingPlacements). Der Python-Lader muss daraus dieselben Groessen lesen wie aus `{}` davor.
"""
from app.loader import load_trip_from_dict

BASIS = {"id": "t3367", "name": "T", "stages": []}
TABELLE = {"email": {"rows": []}}


def _ids(display_config):
    trip = load_trip_from_dict({**BASIS, "display_config": display_config})
    return [(m.metric_id, m.enabled) for m in trip.display_config.metrics]


def test_leeres_objekt_vor_und_nach_dem_ersten_speichern_gleich():
    vorher = _ids({})
    nachher = _ids({"metrics": [], "placements": TABELLE})
    assert vorher and vorher == nachher


def test_ohne_metrics_nur_placements_bleibt_profil_vorgabe():
    # fehlendes display_config: Go schreibt weiter nur placements -> Profil-Vorgabe wie vor dem Speichern
    ohne = load_trip_from_dict(dict(BASIS))
    nur = load_trip_from_dict({**BASIS, "display_config": {"placements": TABELLE}})
    assert [(m.metric_id, m.enabled) for m in ohne.display_config.metrics] == [
        (m.metric_id, m.enabled) for m in nur.display_config.metrics
    ]
