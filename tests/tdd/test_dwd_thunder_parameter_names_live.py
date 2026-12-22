"""Live-Test — #1457 S2b AC-6: die Naht zum echten DWD-Open-Data-Dienst.

Spec: docs/specs/modules/feat_1457_s2b_gewitter_dwd_alpen.md (AC-6, PFLICHT)

WARUM DIESER TEST PFLICHT IST: Bei S2a hiess dieselbe Falle `LITOTA3` — der
Abrufname kam beim Meteo-France-Dienst 0-mal vor, jeder Abruf lief lautlos in
404, und 24 aufgezeichnete Tests blieben gruen, weil sie alle nur eine
Testdatei lasen und die Naht zum Dienst nie beruehrten. Genau diese Naht
prueft dieser Test.

Er liest Abrufnamen UND Lauf AUS DEM PRODUKTIVCODE (`providers.dwd`), nie als
zweite, hart hineingeschriebene Zeichenkette — sonst prueft er sich selbst und
verpasst die naechste Umbenennung.

Seit #3878 (Spec docs/specs/modules/fix_3878_dwd_neue_ablage.md, AC-10) gegen die
neue Ablage `weather/nwp/v1/m/icon-d2/p/<PARAM>/r/<Lauf>/s/<Schritt>.grib2`: jede
Groesse muss abrufbar UND lesbar sein, samt CLAT/CLON desselben Gitters, und die
Temperatur muss an drei Orten zu Open-Meteo (dasselbe Modell) passen. Vermessung
2026-12-16: ein Lauf ist nach 43-66 min bis +48 h vollstaendig; der Abstand von
`_latest_run` (3-6 h) reicht.

Marker `live`: laeuft NICHT im Commit-Gate (`addopts` schliesst `live` aus),
nur explizit via `pytest -m live`.
"""
from __future__ import annotations

import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

_SRC = Path(__file__).resolve().parents[2] / "src"
_REPO_ROOT = _SRC.parent
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from providers import dwd  # noqa: E402
from _dwd_neue_ablage import dienst_gitter_lader, openmeteo_t2m  # noqa: E402

# Ort im Modellgebiet, an dem jede Groesse gelesen wird.
_INNSBRUCK = (47.27, 11.39)


@pytest.mark.live
@pytest.mark.parametrize("param_index", range(len(dwd.THUNDER_PARAMS)))
def test_ac6_hinterlegte_gewitter_parameter_existieren_beim_echten_dienst(param_index):
    """AC-6: Given die im Produktivcode hinterlegten DWD-Parameternamen fuer
    Blitzpotenzial und Hagel, When gegen das echte Verzeichnis auf
    `opendata.dwd.de` geprueft wird, Then existiert die erwartete Datei
    tatsaechlich (HTTP 200) — kein lautloser 404.

    #3878 AC-10: die Datei ist auch LESBAR, gehoert zum Gitter der CLAT/CLON-Dateien
    desselben Laufs und traegt fuer Innsbruck einen Wert (`cin_ml` darf dort den
    Marker -999,9 "keine Aussage" tragen).
    """
    params = tuple(dwd.THUNDER_PARAMS)
    assert len(params) >= 2, (
        f"`dwd.THUNDER_PARAMS` traegt {params} — erwartet werden mindestens "
        "zwei Signale (Blitzpotenzial und Hagel)"
    )
    param = params[param_index]

    lauf = dwd._thunder_run_candidates(datetime.now(timezone.utc))[0]
    url = dwd._build_url(lauf, 1, param)
    assert url.startswith("https://opendata.dwd.de/"), (
        f"Der Test wuerde nicht den echten Dienst pruefen — URL: {url}"
    )

    with httpx.Client(timeout=60.0, follow_redirects=True) as client:
        response = client.get(url)
        status = response.status_code
        laden = dienst_gitter_lader(client, dwd, lauf)
        fenster = dwd._decode_window(response.content, *_INNSBRUCK, laden) if status == 200 else None

    assert status == 200, (
        f"HTTP {status} fuer '{param}' unter {url}. Entweder heisst der "
        "Parameter beim DWD anders (Namensfalle wie `LITOTA3` bei S2a — dann "
        "laeuft im Betrieb JEDER Abruf lautlos in 404), oder der vom Code "
        "gewaehlte Lauf ist noch nicht veroeffentlicht (dann reicht der "
        "Sicherheitsabstand nicht)"
    )
    assert fenster is not None, f"'{param}' ist nicht lesbar: {url}"
    assert fenster.contains(*_INNSBRUCK)
    if param != "cin_ml":
        assert fenster.value_at(*_INNSBRUCK, param) is not None, f"'{param}' ohne Wert in Innsbruck"


@pytest.mark.live
@pytest.mark.parametrize("ort,lat,lon", [
    ("Berlin", 52.52, 13.405), ("Brocken", 51.8, 10.617), ("Zugspitze", 47.421, 10.985),
])
def test_3878_ac10_temperatur_passt_zu_open_meteo(ort, lat, lon):
    """#3878 AC-10: Given der echte DWD-Dienst, When T_2M fuer einen Ort ueber den
    neuen Leseweg gelesen wird, Then liegt sie hoechstens 3 Grad neben dem Wert von
    `icon_d2` bei Open-Meteo zum selben Gueltigkeitszeitpunkt. Falsche Zellen fallen
    an Brocken und Zugspitze auf: die Umgebung liegt weit tiefer."""
    lauf, schritt = dwd._latest_run(datetime.now(timezone.utc)), 6
    with httpx.Client(timeout=60.0, follow_redirects=True) as client:
        antwort = client.get(dwd._build_url(lauf, schritt, "t_2m"))
        antwort.raise_for_status()
        ist = dwd._read_point_value(
            antwort.content, lat, lon, "t_2m", dienst_gitter_lader(client, dwd, lauf))
        soll = openmeteo_t2m(client, "icon_d2", lat, lon, lauf + timedelta(hours=schritt))
    assert ist is not None and abs(ist - soll) <= 3.0, f"{ort}: DWD {ist}, Open-Meteo {soll}"


@pytest.mark.live
def test_ac6_der_gewaehlte_lauf_ist_beim_dienst_veroeffentlicht():
    """AC-6, zweite Haelfte: Given den vom Code fuer 'jetzt' gewaehlten
    ICON-D2-Lauf, When das Verzeichnis des Blitzpotenzials beim echten Dienst
    abgefragt wird, Then enthaelt es genau diesen Lauf.

    Trennt die beiden moeglichen Ursachen eines 404 oben voneinander:
    falscher Name oder zu knapper Sicherheitsabstand.
    """
    lauf = dwd._thunder_run_candidates(datetime.now(timezone.utc))[0]
    param = tuple(dwd.THUNDER_PARAMS)[0]
    url = f"{dwd.BASE_URL}{param.upper()}/r/"

    with httpx.Client(timeout=60.0, follow_redirects=True) as client:
        response = client.get(url)

    assert response.status_code == 200, (
        f"Das Verzeichnis {url} antwortet mit HTTP "
        f"{response.status_code} — der Parameter-Ordner existiert dort nicht"
    )
    kennung = lauf.strftime("%Y-%m-%dT%H:00")
    assert kennung in response.text, (
        f"Der vom Code gewaehlte Lauf {kennung} liegt nicht im Verzeichnis "
        f"{url} — der Sicherheitsabstand von `_thunder_run_candidates` reicht "
        "nicht (S2a-Lehre: dort waren 3 h zu knapp)"
    )


# ---------------------------------------------------------------------------
# #1531 S1 AC-8: Mutations-Gegenprobe -- der HEUTIGE Waechter prueft nur
# param_index in [0, 1] (s. `@pytest.mark.parametrize` oben) und uebersieht
# damit JEDEN Namen, der spaeter an der Liste angehaengt wird. Die Mutation
# haengt einen ERFUNDENEN Parameternamen an LETZTER Position von
# `THUNDER_PARAMS` an (String-Ersetzung an `dwd.py`, EXTERNE Sicherungskopie
# im Testkoerper, garantierte Rueckschreibung in `finally` -- NIE per
# `git checkout/stash/reset`, CLAUDE.md "Mutations-Gegenprobe ist PFLICHT").
#
# Der Waechter selbst laeuft als SUBPROZESS (frischer Python-Interpreter,
# frischer Import von `providers.dwd`) gegen genau diese Datei -- ein
# `importlib.reload` im selben Prozess wuerde nicht reichen, weil
# `@pytest.mark.parametrize` seine Werte schon beim COLLECT liest, nicht erst
# beim Ausfuehren.
# ---------------------------------------------------------------------------

@pytest.mark.live
def test_ac8_mutations_gegenprobe_erfundener_parameter_an_letzter_position_wird_heute_nicht_gefangen():
    """AC-8: Given `THUNDER_PARAMS` traegt einen erfundenen Namen an letzter
    Position, When der Live-Waechter darauf laeuft, Then MUSS er rot werden
    (AC-8-Zusage).

    HEUTIGER Befund (RED-Grund dieses Tests): der Waechter ist auf
    `param_index in [0, 1]` festgenagelt und prueft die letzte Position nie
    -- er bleibt GRUEN, obwohl THUNDER_PARAMS einen ungueltigen Eintrag
    traegt. Ein Waechter, der nicht scheitern kann, bewacht nichts. Dieser
    Test wird erst GREEN, wenn der Waechter dynamisch ALLE Eintraege prueft.
    """
    dwd_pfad = _SRC / "providers" / "dwd.py"
    original_quelltext = dwd_pfad.read_text(encoding="utf-8")
    alte_zeile = (
        'THUNDER_PARAMS = (\n'
        '    "lpi", "grau_gsp", "cin_ml", "sdi_2", "cape_ml", "lpi_max",\n'
        '    "uh_max_med", "uh_max", "uh_max_low",\n'
        ')'
    )
    assert alte_zeile in original_quelltext, (
        "Die erwartete THUNDER_PARAMS-Zeile wurde in dwd.py nicht gefunden -- "
        "die Mutation kann nicht angesetzt werden. KEINE Aenderung vorgenommen."
    )
    fake_param = "erfundener_gewitterparameter_1531_ac8"
    neue_zeile = (
        'THUNDER_PARAMS = (\n'
        '    "lpi", "grau_gsp", "cin_ml", "sdi_2", "cape_ml", "lpi_max",\n'
        f'    "uh_max_med", "uh_max", "uh_max_low", "{fake_param}",\n'
        ')'
    )
    mutierter_quelltext = original_quelltext.replace(alte_zeile, neue_zeile, 1)
    assert mutierter_quelltext != original_quelltext, "Mutation griff nicht"

    guard_datei = Path(__file__).resolve()
    try:
        dwd_pfad.write_text(mutierter_quelltext, encoding="utf-8")
        ergebnis = subprocess.run(
            [sys.executable, "-m", "pytest", "-m", "live", "-q",
             str(guard_datei), "-k", "test_ac6_hinterlegte_gewitter_parameter_existieren_beim_echten_dienst"],
            cwd=str(_REPO_ROOT), capture_output=True, text=True, timeout=120,
        )
    finally:
        dwd_pfad.write_text(original_quelltext, encoding="utf-8")
        zurueckgelesen = dwd_pfad.read_text(encoding="utf-8")
        assert zurueckgelesen == original_quelltext, (
            "RUECKSCHREIBUNG FEHLGESCHLAGEN -- dwd.py weicht vom Original ab!"
        )

    assert ergebnis.returncode != 0, (
        "AC-8: der Waechter MUSS rot werden, wenn THUNDER_PARAMS einen "
        "erfundenen Namen an letzter Position traegt. Er blieb GRUEN -- "
        "heute, weil er nur param_index in [0, 1] prueft (ein Waechter, der "
        f"nicht scheitern kann, bewacht nichts). Ausgabe:\n"
        f"{ergebnis.stdout}\n{ergebnis.stderr}"
    )

