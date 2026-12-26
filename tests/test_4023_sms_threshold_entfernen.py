"""Issue #4023 (Epic #3260 Schritt 6, Scheibe B2): ``sms_threshold`` je Metrik entfernen.

SPEC: docs/specs/fast/fix-4023-sms-threshold.md, AC-1, AC-3, AC-4.
(AC-5 belegt ``tests/tdd/test_3819_tote_reste_sperrliste.py`` Test 2,
AC-6 der Feldnamen-Waechter ``tests/test_altfeld_namen_sperre.py``.)

Kern-Schicht ohne Mock: echte Dateien in ``tmp_path``, echte Speicherwege
(``load_trip``/``save_trip``, ``save_compare_preset_status``) und das echte
Datenlauf-Skript ``scripts/migrate_3277_altfelder.py`` als Subprozess.
Zwei verschiedene, erfundene Nutzerkennungen, nie ``"default"``.
"""
from __future__ import annotations

import copy
import json
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

import app.loader as loader
from app.loader import altfelder_entfernen, load_trip, save_trip
from services.scheduler_dispatch_service import save_compare_preset_status

WURZEL = Path(__file__).resolve().parents[1]
SCRIPT = WURZEL / "scripts" / "migrate_3277_altfelder.py"
FELD = "sms_threshold"
NUTZER = ("nutzer-a4023", "nutzer-b4023")

TABELLE = {"version": 1, "rows": [
    {"metric_id": "wind", "places": {"email": True, "telegram": True, "sms": True, "outlook": True}},
    {"metric_id": "precipitation", "places": {"email": True, "telegram": False, "sms": True,
                                              "outlook": False}},
], "outlook_reports": ["evening"]}


def _metriken(schwelle: float) -> list:
    return [
        {"metric_id": "wind", "enabled": True, "morning_enabled": True, "evening_enabled": False,
         "format_mode": "raw", FELD: schwelle, "kuenftiges_feld": {"tief": ["wind"]}},
        {"metric_id": "precipitation", "enabled": True, FELD: schwelle / 10},
        {"metric_id": "gust", "enabled": False, "order": 3},
    ]


def _ohne_feld(obj):
    """Erwartung, unabhaengig vom Code gebaut: ``FELD`` aus jedem Metrik-Eintrag."""
    neu = copy.deepcopy(obj)
    dc = neu.get("display_config")
    if isinstance(dc, dict) and isinstance(dc.get("metrics"), list):
        dc["metrics"] = [{k: v for k, v in e.items() if k != FELD} if isinstance(e, dict) else e
                         for e in dc["metrics"]]
    return neu


def _metrik_felder(obj: dict) -> list[str]:
    return [e.get("metric_id") for e in obj.get("display_config", {}).get("metrics", [])
            if isinstance(e, dict) and FELD in e]


def _schreibe(pfad: Path, obj) -> None:
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _lies(pfad: Path):
    return json.loads(pfad.read_text(encoding="utf-8"))


# --- AC-1: zentrale Liste und altfelder_entfernen ----------------------------

def test_ac1_zentrale_metrik_entfernungsliste_nennt_genau_das_feld():
    assert getattr(loader, "METRIK_ALTFELDER", None) == (FELD,), \
        "loader.METRIK_ALTFELDER fehlt oder nennt nicht genau das eine Feld"


def test_ac1_altfelder_entfernen_raeumt_metrik_eintraege_und_laesst_den_rest():
    daten = {
        "id": "trip-x", "name": "Testtour",
        "display_config": {"metrics": _metriken(25.0) + ["kein-dict-bleibt"],
                           "placements": copy.deepcopy(TABELLE),
                           "tief": {"metrics": [{FELD: 1}]}},
        "report_config": {"morning_time": "06:00"},
    }
    erwartet = _ohne_feld(daten)
    altfelder_entfernen(daten)
    assert daten == erwartet, "nur display_config.metrics[].sms_threshold faellt, alles andere bleibt"
    assert erwartet["display_config"]["metrics"][0]["kuenftiges_feld"] == {"tief": ["wind"]}


def test_ac1_altfelder_entfernen_ohne_metrikliste_ist_unschaedlich():
    for daten in ({"display_config": {"metrics": None}}, {"display_config": {}}, {}):
        vorher = copy.deepcopy(daten)
        assert altfelder_entfernen(daten) == vorher


# --- AC-1: Python-Speicherwege ------------------------------------------------

def _trip_datei(uid: str, mit_feld: bool) -> dict:
    from tests.tdd import test_3237_golden_vier_kanaele as golden

    daten = copy.deepcopy(golden._trip_daten(golden.TRIP_TABELLEN["trip_voll"], alt=False))
    # Feste Zeitstempel: ohne ``updated_at`` setzt das Laden "jetzt" ein, dann
    # unterschieden sich A und B nur in der Uhrzeit (Messaufbau, nicht Verhalten).
    for teil in ("display_config", "report_config"):
        daten[teil].setdefault("updated_at", "2026-12-01T06:00:00+00:00")
    if mit_feld:
        for i, eintrag in enumerate(daten["display_config"]["metrics"]):
            eintrag[FELD] = 5.0 + i
    return daten


def test_ac1_trip_speichern_verwirft_feld_bei_zwei_nutzern_rest_gleich(tmp_path):
    """GIVEN zwei Nutzer mit derselben Trip-Datei, A mit, B ohne ``sms_threshold`` /
    WHEN beide ueber ``load_trip``/``save_trip`` gespeichert werden / THEN fehlt das
    Feld bei A in jedem Metrik-Eintrag und A gleicht B Byte fuer Byte im Inhalt."""
    pfade = {}
    for uid, mit in zip(NUTZER, (True, False)):
        daten = _trip_datei(uid, mit)
        pfad = tmp_path / "users" / uid / "briefings" / f"{daten['id']}.json"
        _schreibe(pfad, daten)
        pfade[uid] = pfad
    assert _metrik_felder(_lies(pfade[NUTZER[0]])), "Messaufbau: Feld steht im Bestand von A"

    for uid, pfad in pfade.items():
        trip = load_trip(pfad.stem, data_dir=tmp_path, user_id=uid)
        assert trip is not None
        save_trip(trip, uid, data_dir=tmp_path)

    mit, ohne = (_lies(pfade[u]) for u in NUTZER)
    assert _metrik_felder(mit) == [], f"sms_threshold nach Speichern noch in: {_metrik_felder(mit)}"
    assert mit == ohne, "Speichern mit und ohne Altfeld muss denselben Stand ergeben"


def test_ac1_versandstatus_rmw_verwirft_feld_alles_andere_bleibt(tmp_path):
    """GIVEN zwei Orte-Abos verschiedener Nutzer mit ``sms_threshold`` in
    ``display_config.metrics`` / WHEN der Versandstatus geschrieben wird / THEN ist
    das Feld nur bei dem geschriebenen Nutzer weg, alle anderen Felder gleich."""
    pfade = {}
    for i, uid in enumerate(NUTZER):
        abo = {"id": "cmp-4023", "name": "Testorte", "kind": "vergleich", "user_id": uid,
               "location_ids": ["ort-a", "ort-b"], "empfaenger": [f"{uid}@example.invalid"],
               "display_config": {"metrics": _metriken(10.0 + i),
                                  "placements": copy.deepcopy(TABELLE)},
               "zukunft_top": {"bleibt": [1, 2]}}
        pfad = tmp_path / "users" / uid / "briefings" / "cmp-4023.json"
        _schreibe(pfad, abo)
        pfade[uid] = (pfad, abo)

    assert save_compare_preset_status(NUTZER[0], "cmp-4023", "ort-a", data_root=str(tmp_path)) is True

    pfad_a, vorher_a = pfade[NUTZER[0]]
    nachher = _lies(pfad_a)
    for k in ("letzter_versand", "top_ort_letzter_versand"):
        nachher.pop(k, None)
    assert _metrik_felder(nachher) == [], f"sms_threshold nach Status-Write noch in: {_metrik_felder(nachher)}"
    assert nachher == _ohne_feld(vorher_a)
    pfad_b, vorher_b = pfade[NUTZER[1]]
    assert _lies(pfad_b) == vorher_b, "fremder Nutzer wurde angefasst"


# --- AC-3 / AC-4: Datenlauf ----------------------------------------------------

def _abo(aid: str, uid: str, schwelle: float, *, placements: bool = True) -> dict:
    dc = {"metrics": _metriken(schwelle)}
    if placements:
        dc["placements"] = copy.deepcopy(TABELLE)
    return {"id": aid, "name": f"Abo {aid}", "kind": "vergleich", "user_id": uid,
            "location_ids": ["ort-a"], "display_config": dc, "zukunft_top": {"x": 1}}


def _lauf(root: Path, *args: str, code: int = 0) -> str:
    res = subprocess.run([sys.executable, str(SCRIPT), "--root", str(root), *args],
                         capture_output=True, text=True, timeout=60)
    assert res.returncode == code, f"Exit {res.returncode}\n{res.stdout}\n{res.stderr}"
    return res.stdout + res.stderr


@pytest.fixture
def root(tmp_path):
    r = tmp_path / "users"
    for i, uid in enumerate(NUTZER):
        _schreibe(r / uid / "briefings" / f"cmp-{i}.json", _abo(f"cmp-{i}", uid, 20.0 + i))
    return r


def _briefings(root: Path) -> list[Path]:
    return sorted(root.glob("*/briefings/*.json"))


def test_ac3_probelauf_meldet_feld_ebene_und_zwei_nutzer_schreibt_nichts(root):
    vorher = {p: p.read_bytes() for p in _briefings(root)}
    out = _lauf(root)
    assert {p: p.read_bytes() for p in _briefings(root)} == vorher, "Probelauf hat geschrieben"
    assert FELD in out, f"Bericht nennt {FELD} nicht:\n{out}"
    assert "display_config.metrics" in out, f"Fund-Ebene fehlt im Bericht:\n{out}"
    assert "2 Nutzer" in out, out


def test_ac3_nachzaehlen_vor_dem_lauf_meldet_offene_funde(root):
    _lauf(root, "--nachzaehlen", code=1)


def test_ac3_ausfuehren_entfernt_feld_bei_beiden_nutzern_mit_sicherung(root):
    vorher = {p: _lies(p) for p in _briefings(root)}
    original = {p: p.read_bytes() for p in _briefings(root)}
    _lauf(root, "--ausfuehren")

    for pfad, alt in vorher.items():
        neu = _lies(pfad)
        assert _metrik_felder(neu) == [], f"{pfad}: Feld noch in {_metrik_felder(neu)}"
        assert neu == _ohne_feld(alt), f"{pfad}: uebriger Inhalt veraendert"

    archive = sorted(root.parent.rglob("*.tar.gz"))
    gesichert = {}
    for archiv in archive:
        with tarfile.open(archiv) as tar:
            for name in tar.getnames():
                if tar.getmember(name).isfile():
                    gesichert[name] = tar.extractfile(name).read()
    for pfad, inhalt in original.items():
        rel = str(pfad.relative_to(root))
        assert gesichert.get(rel) == inhalt, f"Sicherung fehlt oder weicht ab: {rel}"
    assert {n.split("/")[0] for n in gesichert} == set(NUTZER)
    assert not (root / "default").exists()

    _lauf(root, "--nachzaehlen", code=0)


def test_ac4_nur_metrik_feld_ohne_placements_wird_bereinigt_nicht_blockiert(root):
    pfad = root / NUTZER[1] / "briefings" / "ohne-tabelle.json"
    alt = _abo("ohne-tabelle", NUTZER[1], 30.0, placements=False)
    _schreibe(pfad, alt)
    out = _lauf(root, "--ausfuehren")
    assert "BLOCKIERT" not in out, out
    assert _lies(pfad) == _ohne_feld(alt), "Abo nur mit sms_threshold muss bereinigt werden"
    _lauf(root, "--nachzaehlen", code=0)


def test_ac4_bisherige_altfelder_ohne_placements_blockieren_weiter(root):
    pfad = root / NUTZER[1] / "briefings" / "alt-ohne-tabelle.json"
    alt = _abo("alt-ohne-tabelle", NUTZER[1], 30.0, placements=False)
    alt["display_config"][loader.ALTFELDER[0]] = {"alt": 1}
    _schreibe(pfad, alt)
    vorher = {p: p.read_bytes() for p in _briefings(root)}
    out = _lauf(root, "--ausfuehren", code=2)
    assert "BLOCKIERT" in out and "alt-ohne-tabelle" in out, out
    assert {p: p.read_bytes() for p in _briefings(root)} == vorher, "fail-closed verletzt"
