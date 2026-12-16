"""Live-Test — #1457 S2c AC-6: die Naht zum echten DWD-ICON-EU-Dienst.

Spec: docs/specs/modules/feat_1457_s2c_icon_eu_luekenfueller.md (AC-6, PFLICHT)

WARUM PFLICHT: Bei S2a hiess dieselbe Falle `LITOTA3` — der Abrufname kam beim
Dienst 0-mal vor, jeder Abruf lief lautlos in 404, und 24 aufgezeichnete Tests
blieben gruen, weil sie alle nur eine Testdatei lasen und die Naht zum Dienst
nie beruehrten. `decision_matrix.md` Z.36 fuehrt `lpi_con_max` bislang
ausdruecklich als UNVERIFIZIERTEN Kurznamen.

Dieser Test liest Abrufname, Lauf und URL-Bau AUS DEM PRODUKTIVCODE
(`providers.dwd_eu`), nie als zweite, hart hineingeschriebene Zeichenkette —
sonst prueft er sich selbst und verpasst die naechste Umbenennung.

Seit #3878 (Spec docs/specs/modules/fix_3878_dwd_neue_ablage.md, AC-10) gegen die
neue Ablage `weather/nwp/v1/m/icon-eu/p/<PARAM>/r/<Lauf>/s/<Schritt>.grib2`: jede
Groesse muss abrufbar UND lesbar sein, samt CLAT/CLON desselben Gitters. Der
Vergleich mit Open-Meteo laeuft ueber T_2M, das `eu_direct` selbst nicht ausliefert,
deshalb direkt ueber den gemeinsamen Gitter-Baustein.

Marker `live`: laeuft NICHT im Commit-Gate (`addopts` schliesst `live` aus),
nur explizit via `pytest -m live`.

RED-GRUND: `providers.dwd_eu` existiert nicht -> ModuleNotFoundError.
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

from tests.tdd._dwd_eu_fixtures import ABRUZZEN, dwd_eu  # noqa: E402
from _dwd_neue_ablage import dienst_gitter_lader, openmeteo_t2m  # noqa: E402


@pytest.mark.live
@pytest.mark.parametrize("param_index", range(len(dwd_eu().THUNDER_PARAMS)))
def test_ac6_hinterlegter_parameter_existiert_beim_echten_dienst(param_index):
    """AC-6: Given die im Produktivcode hinterlegten ICON-EU-Parameternamen
    (#1531: vier statt einem), When gegen `opendata.dwd.de` geprueft wird,
    Then existiert die erwartete Datei tatsaechlich (HTTP 200) — kein
    lautloser 404, fuer JEDEN Eintrag, nicht nur den ersten.

    #3878 AC-10: die Datei ist auch LESBAR, gehoert zum Gitter der CLAT/CLON-Dateien
    desselben Laufs und traegt fuer die Abruzzen einen Wert (`cin_ml` darf dort den
    Marker -999,9 "keine Aussage" tragen).
    """
    modul = dwd_eu()
    param = tuple(modul.THUNDER_PARAMS)[param_index]
    lauf = modul._thunder_run_candidates(datetime.now(timezone.utc))[0]
    url = modul._build_url(lauf, 1, param)
    assert url.startswith("https://opendata.dwd.de/"), (
        f"Der Test wuerde nicht den echten Dienst pruefen — URL: {url}"
    )

    with httpx.Client(timeout=60.0, follow_redirects=True) as client:
        antwort = client.get(url)
        status = antwort.status_code
        wert = modul._read_point_value(
            antwort.content, ABRUZZEN.latitude, ABRUZZEN.longitude, param,
            dienst_gitter_lader(client, modul, lauf),
        ) if status == 200 else None

    assert status == 200, (
        f"HTTP {status} fuer '{param}' unter {url}. Entweder heisst der "
        "Parameter beim DWD anders (Namensfalle wie `LITOTA3` bei S2a — dann "
        "laeuft im Betrieb JEDER Abruf lautlos in 404), oder die Adresse "
        "folgt nicht dem Schema der Ablage, oder der gewaehlte Lauf "
        "ist noch nicht veroeffentlicht"
    )
    if param == "cin_ml":
        from providers.dwd_icon_gitter import lies_datei

        assert len(lies_datei(antwort.content).werte) > 100_000
    else:
        assert wert is not None, f"'{param}' ist nicht lesbar oder ohne Wert: {url}"


@pytest.mark.live
@pytest.mark.parametrize("ort,lat,lon", [
    ("Calvi", 42.567, 8.757), ("Ajaccio", 41.927, 8.737),
])
def test_3878_ac10_temperatur_passt_zu_open_meteo(ort, lat, lon):
    """#3878 AC-10: Given der echte DWD-Dienst, When T_2M von ICON-EU fuer einen Ort
    auf Korsika ueber den Gitter-Baustein gelesen wird, Then liegt sie hoechstens
    3 Grad neben `icon_eu` bei Open-Meteo zum selben Gueltigkeitszeitpunkt."""
    from providers import dwd_icon_gitter

    modul = dwd_eu()
    lauf, schritt = modul._thunder_run_candidates(datetime.now(timezone.utc))[0], 9
    with httpx.Client(timeout=60.0, follow_redirects=True) as client:
        antwort = client.get(modul._build_url(lauf, schritt, "t_2m"))
        antwort.raise_for_status()
        datei = dwd_icon_gitter.lies_datei(antwort.content)
        gitter = dienst_gitter_lader(client, modul, lauf)(datei.kennung, len(datei.werte))
        zelle = dwd_icon_gitter.naechste_zelle(gitter, lat, lon, 9.0)
        soll = openmeteo_t2m(client, "icon_eu", lat, lon, lauf + timedelta(hours=schritt))
    assert zelle is not None
    ist = float(datei.werte[zelle])
    assert abs(ist - soll) <= 3.0, f"{ort}: DWD {ist}, Open-Meteo {soll}"


@pytest.mark.live
def test_ac6_der_gewaehlte_lauf_ist_beim_dienst_veroeffentlicht():
    """AC-6, zweite Haelfte: Given den vom Code fuer 'jetzt' gewaehlten
    ICON-EU-Lauf, When das Parameter-Verzeichnis beim echten Dienst abgefragt
    wird, Then enthaelt es genau diesen Lauf.

    Trennt die beiden moeglichen Ursachen eines 404 oben voneinander: falscher
    Name/falsches Schema oder zu knapper Sicherheitsabstand (gemessen braucht
    ICON-EU 3,6-4,5 h bis zur Veroeffentlichung).
    """
    modul = dwd_eu()
    param = tuple(modul.THUNDER_PARAMS)[0]
    lauf = modul._thunder_run_candidates(datetime.now(timezone.utc))[0]
    url = f"{modul.BASE_URL}{param.upper()}/r/"

    with httpx.Client(timeout=60.0, follow_redirects=True) as client:
        antwort = client.get(url)

    assert antwort.status_code == 200, (
        f"Das Verzeichnis {url} antwortet mit HTTP {antwort.status_code} "
        "— der Parameter-Ordner existiert dort nicht"
    )
    kennung = lauf.strftime("%Y-%m-%dT%H:00")
    assert kennung in antwort.text, (
        f"Der vom Code gewaehlte Lauf {kennung} liegt nicht im Verzeichnis "
        f"{url} — der Sicherheitsabstand reicht nicht (S2a-Lehre: dort waren "
        "3 h zu knapp)"
    )


# ---------------------------------------------------------------------------
# #1531 S1 AC-8: dieselbe Mutations-Gegenprobe wie beim ICON-D2-Waechter
# (test_dwd_thunder_parameter_names_live.py) -- der EU-Waechter ist heute
# sogar noch enger festgenagelt: `[0]` statt `[0, 1]`, also EIN einzelner
# fest gewaehlter Index. String-Ersetzung mit externer Sicherungskopie im
# Testkoerper, garantierte Rueckschreibung in `finally`, NIE per
# `git checkout/stash/reset` (CLAUDE.md "Mutations-Gegenprobe ist PFLICHT").
# ---------------------------------------------------------------------------

@pytest.mark.live
def test_ac8_mutations_gegenprobe_erfundener_parameter_an_letzter_position_wird_heute_nicht_gefangen():
    """AC-8: Given `THUNDER_PARAMS` des ICON-EU-Providers traegt einen
    erfundenen Namen an letzter Position, When der Live-Waechter darauf
    laeuft, Then MUSS er rot werden (AC-8-Zusage).

    HEUTIGER Befund (RED-Grund dieses Tests): der Waechter liest
    ausschliesslich `tuple(modul.THUNDER_PARAMS)[0]` -- bei einem zweiten,
    angehaengten (erfundenen) Eintrag bleibt er GRUEN, weil Index 0 weiterhin
    der gueltige `lpi_con_max`-Name ist. Dieser Test wird erst GREEN, wenn
    der Waechter dynamisch ALLE Eintraege prueft.
    """
    dwd_eu_pfad = _SRC / "providers" / "dwd_eu.py"
    original_quelltext = dwd_eu_pfad.read_text(encoding="utf-8")
    alte_zeile = 'THUNDER_PARAMS = ("lpi_con_max", "cape_ml", "cape_con", "cin_ml")'
    assert alte_zeile in original_quelltext, (
        "Die erwartete THUNDER_PARAMS-Zeile wurde in dwd_eu.py nicht gefunden "
        "-- die Mutation kann nicht angesetzt werden. KEINE Aenderung vorgenommen."
    )
    fake_param = "erfundener_gewitterparameter_1531_ac8"
    neue_zeile = (
        'THUNDER_PARAMS = ("lpi_con_max", "cape_ml", "cape_con", "cin_ml", '
        f'"{fake_param}")'
    )
    mutierter_quelltext = original_quelltext.replace(alte_zeile, neue_zeile, 1)
    assert mutierter_quelltext != original_quelltext, "Mutation griff nicht"

    guard_datei = Path(__file__).resolve()
    try:
        dwd_eu_pfad.write_text(mutierter_quelltext, encoding="utf-8")
        ergebnis = subprocess.run(
            [sys.executable, "-m", "pytest", "-m", "live", "-q",
             str(guard_datei), "-k", "test_ac6_hinterlegter_parameter_existiert_beim_echten_dienst"],
            cwd=str(_REPO_ROOT), capture_output=True, text=True, timeout=120,
        )
    finally:
        dwd_eu_pfad.write_text(original_quelltext, encoding="utf-8")
        zurueckgelesen = dwd_eu_pfad.read_text(encoding="utf-8")
        assert zurueckgelesen == original_quelltext, (
            "RUECKSCHREIBUNG FEHLGESCHLAGEN -- dwd_eu.py weicht vom Original ab!"
        )

    assert ergebnis.returncode != 0, (
        "AC-8: der Waechter MUSS rot werden, wenn THUNDER_PARAMS einen "
        "erfundenen Namen an letzter Position traegt. Er blieb GRUEN -- "
        "heute, weil er nur Index 0 prueft (ein Waechter, der nicht "
        f"scheitern kann, bewacht nichts). Ausgabe:\n"
        f"{ergebnis.stdout}\n{ergebnis.stderr}"
    )
