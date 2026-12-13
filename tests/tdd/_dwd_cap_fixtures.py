"""Gemeinsamer Aufbau fuer die Tests "DWD-Warnungen direkt" (Issue #3842).

SPEC: docs/specs/modules/feat_3842_dwd_warnungen_direkt.md
FIXTURES: tests/fixtures/dwd_cap/README.md (Quelle, Abrufzeit, Auswahlregel,
II-Code-Liste)

Kein Test-Modul (fuehrender Unterstrich). Geteilt von
``test_dwd_cap_source.py``, ``test_dwd_cap_aequivalenz.py`` und
``test_dwd_cap_umstieg.py``.

Grundsaetze (Projekt-Testpolitik, kein Mock-Theater):

* **Abruf echt ueber HTTP:** ein echter lokaler ``ThreadingHTTPServer`` liefert
  die eingefrorenen Dateien aus (Muster #3833,
  ``test_meteoalarm_feed_de_timeout.py``). Die Quelle wird ueber ihr
  Modul-Attribut fuer die URL auf diesen Server umgelenkt -- nicht per
  ``patch()``. Localhost ist in der Kern-Schicht erlaubt
  (``--allow-hosts=127.0.0.1``); der Egress-Waechter laesst Loopback durch.
* **Synthetische Varianten** (unbekannter II-Code, ``status=Test``,
  ``severity=Extreme``, andere Stufe, fehlende Typ-Gruppen) entstehen
  deterministisch aus ECHTEN Eintraegen der Fixture (``variante``), nie frei
  erfunden.
* Kein Import von ``services.official_alerts.dwd_cap`` auf Modulebene: vor der
  Umsetzung scheitert so jeder Test einzeln an ``ModuleNotFoundError`` (RED),
  statt die Sammlung abzubrechen.
"""
from __future__ import annotations

import gzip
import http.server
import io
import json
import threading
import time
import zipfile
import xml.etree.ElementTree as ET
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES = REPO_ROOT / "tests" / "fixtures" / "dwd_cap"
DWD_ZIP = FIXTURES / "Z_CAP_C_EDZW_LATEST_PVW_STATUS_PREMIUMDWD_DISTRICT_MUL.zip"
MA_DE = FIXTURES / "feed_germany_zeitgleich.json.gz"
MA_FIXTURES = REPO_ROOT / "tests" / "fixtures" / "meteoalarm_feed"

#: Pfad des Produkts auf opendata.dwd.de -- der lokale Server bedient denselben Pfad.
DWD_PATH = ("/weather/alerts/cap/DISTRICT_DWD_STAT/"
            "Z_CAP_C_EDZW_LATEST_PVW_STATUS_PREMIUMDWD_DISTRICT_MUL.zip")
DWD_PROD_URL = "https://opendata.dwd.de" + DWD_PATH
MA_DE_PATH = "/api/v1/warnings/feeds-germany"
MA_IT_PATH = "/api/v1/warnings/feeds-italy"

#: Abrufzeitpunkt der zeitgleichen Aufnahme (DWD, README).
T_SNAPSHOT = datetime(2026, 12, 13, 7, 4, 46, tzinfo=timezone.utc)
#: Neueste ``sent`` im MeteoAlarm-VOLLabruf (README) -- spaeter ausgegebene
#: DWD-Meldungen konnte MeteoAlarm zum Abrufzeitpunkt nicht kennen.
MA_NEWEST_SENT = datetime.fromisoformat("2026-12-13T07:44:00+01:00")

CAP_NS = "urn:oasis:names:tc:emergency:cap:1.2"
_N = "{" + CAP_NS + "}"
ET.register_namespace("", CAP_NS)

# Prueffpunkte (README; Garmisch/Innsbruck/Basel wie in den #1681-Tests).
GARMISCH = (47.4921, 11.0958)        # 109180000 Kreis Garmisch-Partenkirchen
DUESSELDORF = (51.2343, 6.8309)      # 105111000 Stadt Duesseldorf -- keine DWD-Warnung
FRIESLAND = (53.4207, 8.0344)        # 903455001 Kreis Friesland - Binnenland
INNSBRUCK = (47.2692, 11.4041)
BASEL = (47.5596, 7.5886)
BOZEN = (46.4983, 11.3548)
GARMISCH_REGION = "Kreis Garmisch-Partenkirchen"
GARMISCH_ZELLE = "109180000"

#: Je Zelle der Stichprobe ein verifizierter Punkt (README, Tabelle).
ZELLEN_PUNKTE: dict[str, tuple[float, float]] = {
    "109180000": GARMISCH,
    "109172000": (47.7383, 12.8704),
    "108336000": (47.7062, 7.793),
    "103157000": (52.3054, 10.248),
    "109577000": (49.0236, 10.8722),
    "106631000": (50.6066, 9.7715),
    "113003000": (54.1444, 12.1371),
    "109272000": (48.832, 13.4713),
    "115091000": (51.8062, 12.698),
    "105111000": DUESSELDORF,
    "903455001": FRIESLAND,
}

#: Echte Eintraege der Fixture (Kennungs-Endung des Dateinamens), Kreis Garmisch.
STURM_GAP = "88dbd22c-93a5-4dfd-b475-25eda9fd86da"    # II 52 STURMBOEEN, Moderate, 13.12. 03:00-14.12. 02:00 MEZ
SCHNEE_GAP = "13667c4d-9326-4be8-ba37-96c7893c0f65"   # II 71 SCHNEEFALL, Moderate, 13.12. 09:00-15.12. 09:00 MEZ
STURM_GAP_VON = datetime.fromisoformat("2026-12-13T03:00:00+01:00")
STURM_GAP_BIS = datetime.fromisoformat("2026-12-14T02:00:00+01:00")


def assert_pruefling_aus_diesem_baum(modul) -> None:
    """#1409: der Pruefling MUSS aus dem Baum DIESER Testdatei stammen."""
    pfad = Path(modul.__file__).resolve()
    assert REPO_ROOT in pfad.parents, f"Pruefling {pfad} stammt nicht aus {REPO_ROOT}"


# ───────────────────────────── DWD-ZIP ───────────────────────────────────────

def dwd_eintraege() -> dict[str, bytes]:
    """Alle Eintraege der eingefrorenen Stichprobe: Dateiname -> XML-Bytes."""
    with zipfile.ZipFile(DWD_ZIP) as z:
        return {n: z.read(n) for n in z.namelist()}


def dwd_zip_bytes() -> bytes:
    return DWD_ZIP.read_bytes()


def eintrag(kennung: str) -> tuple[str, bytes]:
    """Genau ein echter Eintrag ueber die Kennungs-Endung."""
    treffer = [(n, x) for n, x in dwd_eintraege().items() if kennung in n]
    assert len(treffer) == 1, f"Fixture-Eintrag *{kennung} nicht eindeutig: {len(treffer)}"
    return treffer[0]


def zip_aus(eintraege: dict[str, bytes]) -> bytes:
    """Gueltiges ZIP aus den gegebenen Eintraegen (auch leer)."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in eintraege.items():
            z.writestr(name, data)
    return buf.getvalue()


def variante(
    xml: bytes, *, kennung: str, ii: Optional[str] = None, group: Optional[str] = None,
    event_de: Optional[str] = None, severity: Optional[str] = None,
    status: Optional[str] = None, onset: Optional[str] = None,
    expires: Optional[str] = None,
) -> tuple[str, bytes]:
    """Synthetische Variante eines ECHTEN Eintrags: nur die genannten Felder
    werden ersetzt (in ALLEN Sprachbloecken, ``event`` nur im ``de-DE``-Block);
    ``identifier`` und Dateiname bekommen die Endung ``kennung``, damit die
    Variante neben dem Original eindeutig bleibt."""
    root = ET.fromstring(xml)
    ident = root.find(_N + "identifier")
    ident.text = f"{ident.text}.{kennung}"
    if status is not None:
        root.find(_N + "status").text = status
    for info in root.findall(_N + "info"):
        for code in info.findall(_N + "eventCode"):
            name = code.findtext(_N + "valueName")
            if name == "II" and ii is not None:
                code.find(_N + "value").text = ii
            if name == "GROUP" and group is not None:
                code.find(_N + "value").text = group
        if severity is not None:
            info.find(_N + "severity").text = severity
        if onset is not None:
            info.find(_N + "onset").text = onset
        if expires is not None:
            info.find(_N + "expires").text = expires
        if event_de is not None and info.findtext(_N + "language") == "de-DE":
            info.find(_N + "event").text = event_de
    daten = b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n' + ET.tostring(
        root, encoding="utf-8")
    return f"{ident.text}.xml", daten


def roh_dwd_je_zelle() -> dict[str, list[dict]]:
    """Testseitige Rohsicht (nur fuer die Klassifikation im Aequivalenztest):
    je Zelle die DWD-Eintraege mit Ereignis, Gruppe, Zeitraum und ``sent``."""
    out: dict[str, list[dict]] = {}
    for name, xml in dwd_eintraege().items():
        root = ET.fromstring(xml)
        de = next(i for i in root.findall(_N + "info") if i.findtext(_N + "language") == "de-DE")
        codes = {c.findtext(_N + "valueName"): c.findtext(_N + "value")
                 for c in de.findall(_N + "eventCode")}
        for area in de.findall(_N + "area"):
            for geo in area.findall(_N + "geocode"):
                if geo.findtext(_N + "valueName") == "WARNCELLID":
                    out.setdefault(geo.findtext(_N + "value"), []).append({
                        "name": name, "ii": codes.get("II"), "group": codes.get("GROUP"),
                        "event": de.findtext(_N + "event"),
                        "onset": datetime.fromisoformat(de.findtext(_N + "onset")),
                        "expires": (datetime.fromisoformat(de.findtext(_N + "expires"))
                                    if de.findtext(_N + "expires") else None),
                        "sent": datetime.fromisoformat(root.findtext(_N + "sent")),
                    })
    return out


# ───────────────────────────── MeteoAlarm-DE ─────────────────────────────────

def ma_feed_de() -> dict:
    """Zeitgleiche MeteoAlarm-Stichprobe (README), unveraenderte Eintraege."""
    return json.loads(gzip.decompress(MA_DE.read_bytes()).decode("utf-8"))


def ma_feed_it() -> dict:
    return json.loads((MA_FIXTURES / "feed_italy_sample.json").read_text(encoding="utf-8"))


def ma_zellen(alert: dict) -> set[str]:
    return {str(g["value"]) for i in alert.get("info") or [] for a in i.get("area") or []
            for g in a.get("geocode") or [] if g.get("valueName") == "WARNCELLID"}


def ma_de_info(alert: dict) -> dict:
    return next(i for i in alert["info"] if i.get("language") == "de-DE")


def ma_codes(alert: dict) -> dict:
    return {c["valueName"]: c["value"] for c in ma_de_info(alert).get("eventCode") or []}


def ma_feed_vorbelegen(land: str, daten: Optional[dict]) -> None:
    """Echter Cache-Eintrag in der Form, die ``warn_egress._store_entry()``
    ablegt (Muster ``test_meteoalarm_feed_deutschland.py``)."""
    from services.official_alerts import meteoalarm_feed, warn_egress

    meteoalarm_feed._cache[land] = {
        "data": daten, "fetched_at": time.monotonic(),
        "ttl": warn_egress.WARN_SUCCESS_TTL if daten is not None else warn_egress.WARN_FAILURE_TTL,
    }


def zamg_nicht_zustaendig(lat: float, lon: float) -> None:
    """ZAMG-404 so, wie ``cached_fetch(not_covered_statuses={404})`` ihn ablegt
    -- AT/GeoSphere antworten ohne Netz "nicht zustaendig"."""
    from services.official_alerts import geosphere_warn, warn_egress

    geosphere_warn._cache[geosphere_warn._round_coord(lat, lon)] = {
        "data": {}, "fetched_at": time.monotonic(), "ttl": warn_egress.WARN_NOT_COVERED_TTL,
    }


# ───────────────────────────── Lokaler Server ────────────────────────────────

class Antwort:
    """Eine Server-Antwort: Status, Inhalt, Verzoegerung vor den Koepfen."""

    def __init__(self, body: bytes = b"", status: int = 200, delay: float = 0.0,
                 content_type: str = "application/zip") -> None:
        self.body, self.status, self.delay, self.content_type = body, status, delay, content_type


class WarnServer:
    """Echter lokaler HTTP-Server mit veraenderlichen Antworten je Pfad und
    Zaehler je abgerufenem Pfad (Test 10: ``feeds-germany`` nie abgerufen).
    Unbekannte Pfade antworten mit einem leeren MeteoAlarm-Feed."""

    def __init__(self) -> None:
        self.antworten: dict[str, Antwort] = {}
        self.abrufe: Counter = Counter()
        server = self

        class _Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802
                pfad = self.path.split("?", 1)[0]
                server.abrufe[pfad] += 1
                a = server.antworten.get(pfad) or Antwort(
                    json.dumps({"warnings": []}).encode(), content_type="application/json")
                if a.delay:
                    time.sleep(a.delay)
                try:
                    self.send_response(a.status)
                    self.send_header("Content-Type", a.content_type)
                    self.send_header("Content-Length", str(len(a.body)))
                    self.end_headers()
                    self.wfile.write(a.body)
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def log_message(self, *args) -> None:
                pass

        self._server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self._server.daemon_threads = True
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    @property
    def base_url(self) -> str:
        host, port = self._server.server_address[:2]
        return f"http://{host}:{port}"

    @property
    def dwd_url(self) -> str:
        return self.base_url + DWD_PATH

    def dwd(self, body: bytes = b"", *, status: int = 200, delay: float = 0.0) -> None:
        self.antworten[DWD_PATH] = Antwort(body, status, delay)

    def json(self, pfad: str, daten: dict) -> None:
        self.antworten[pfad] = Antwort(json.dumps(daten).encode(), content_type="application/json")

    def start(self) -> "WarnServer":
        self._thread.start()
        return self

    def stop(self) -> None:
        self._server.shutdown()
        self._server.server_close()


@contextmanager
def warn_server():
    s = WarnServer().start()
    try:
        yield s
    finally:
        s.stop()


def dwd_auf_server(monkeypatch, server: WarnServer):
    """Erwartete Schnittstelle (Spec Impl. 1): ``dwd_cap.DWD_CAP_URL`` (volle
    Abruf-URL, zur Aufrufzeit gelesen) und Modul-Cache ``dwd_cap._cache``
    (Schluessel ``"DE"``). Lenkt die Quelle auf den lokalen Server und leert den
    Cache. Gibt das Modul zurueck."""
    from services.official_alerts import dwd_cap

    assert_pruefling_aus_diesem_baum(dwd_cap)
    assert dwd_cap.DWD_CAP_URL == DWD_PROD_URL, (
        f"Produktions-URL weicht ab: {dwd_cap.DWD_CAP_URL!r}")
    monkeypatch.setattr(dwd_cap, "DWD_CAP_URL", server.dwd_url)
    dwd_cap._cache.clear()
    return dwd_cap


def cache_leeren() -> None:
    """Zwischen zwei Alarmlaeufen: die 30-min-TTL ist abgelaufen (die
    Freezegun-Uhr bewegt ``time.monotonic`` des Abrufs nicht mit)."""
    from services.official_alerts import dwd_cap

    dwd_cap._cache.clear()


# ───────────────────────────── Journal ───────────────────────────────────────

def journal_umlenken(monkeypatch, tmp_path: Path) -> Path:
    from services.official_alerts import warn_egress

    pfad = tmp_path / "warn_service_calls.jsonl"
    monkeypatch.setattr(warn_egress, "WARN_CALLS_PATH_OVERRIDE", pfad)
    return pfad


def journal(pfad: Path) -> list[dict]:
    if not pfad.exists():
        return []
    return [json.loads(z) for z in pfad.read_text(encoding="utf-8").splitlines() if z.strip()]


# ───────────────────────────── Registry ──────────────────────────────────────

@contextmanager
def nur_quellen(*quellen):
    """Registry fuer die Testdauer auf genau diese Quellen setzen."""
    import services.official_alerts.base as oa_base

    backup = list(oa_base._REGISTERED_SOURCES)
    oa_base._REGISTERED_SOURCES.clear()
    oa_base._REGISTERED_SOURCES.extend(quellen)
    try:
        yield
    finally:
        oa_base._REGISTERED_SOURCES.clear()
        oa_base._REGISTERED_SOURCES.extend(backup)


def caches_leeren() -> None:
    from services.official_alerts import geosphere_warn, meteoalarm_feed

    geosphere_warn._cache.clear()
    meteoalarm_feed._cache.clear()
    try:
        from services.official_alerts import dwd_cap
    except ImportError:
        return
    dwd_cap._cache.clear()
