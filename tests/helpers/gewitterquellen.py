"""Gemeinsame Test-Naht fuer den Ausfall der Gewitter-Direktquellen (Issue #3879).

Spec: docs/specs/modules/fix_3879_dwd_totalausfall.md

Alle drei Quellen (`de_direct`, `eu_direct`, `fr_direct`) laufen als ECHTE Anbieter
gegen lokale HTTP-Server; ersetzt ist nur die Adresse. Das Journal wird echt
geschrieben (Datenwurzel isoliert `tests/conftest.py::_isolate_data_root`) und echt
gelesen. Die Berichte entstehen durch die echten Renderer.

Antworten je Datei: `bytes` = 200, `int` = HTTP-Status, `None` = 404,
`Haenger(s)` = keine Antwort, `Langsam404(teil_s)` = 404 in zwei verzoegerten Teilen.
"""
from __future__ import annotations

import dataclasses
import html as _html
import json
import threading
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from socketserver import TCPServer
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

import numpy as np
from rasterio.io import MemoryFile
from rasterio.transform import from_bounds

from _dwd_neue_ablage import Haenger, ablage_server, konstante_datei, kunst_gitter
from app.config import Location
from app.models import ForecastDataPoint, ForecastMeta, NormalizedTimeseries, Provider
from providers import dwd, dwd_eu, meteofrance

# Berlin liegt noerdlich des GeoSphere-Gitters: keine Zusatzquelle faehrt mit.
BERLIN = Location(latitude=52.52, longitude=13.40, name="Berlin")
KORSIKA = Location(latitude=42.0, longitude=9.0, name="Korsika")
ABRUZZEN = Location(latitude=41.8125, longitude=13.375, name="Abruzzen")
MASUREN = Location(latitude=54.0, longitude=20.0, name="Masuren")     # ausserhalb ICON-D2
NEW_YORK = Location(latitude=40.7, longitude=-74.0, name="New York")  # ausserhalb ICON-EU

FEHLT = {
    "de": "Gewitterdaten fehlen: Quelle nicht erreichbar, "
          "Einschätzung nur aus der Grundvorhersage",
    "en": "Thunderstorm data missing: source unreachable, "
          "assessment based on the general forecast only",
}
ERSATZ = {
    "de": "Gewitterdaten von Ersatzquelle: DWD Europa (gröbere Auflösung)",
    "en": "Thunderstorm data from backup source: DWD Europa (coarser resolution)",
}


def ascii_form(text: str) -> str:
    """Die Kompakt-Mail ist reines ASCII (Umlaute ausgeschrieben)."""
    for zeichen, ersatz in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss"), ("é", "e")):
        text = text.replace(zeichen, ersatz)
    return text


# ---------------------------------------------------------------------------
# Lokale Dienste
# ---------------------------------------------------------------------------

@dataclasses.dataclass(frozen=True)
class Langsam404:
    """404, dessen Statuszeile und Rest je `teil_s` auf sich warten lassen. Jede
    Teilwartezeit liegt unter der Lesefrist, die Summe ueber dem Zeitbudget."""

    teil_s: float


def fr_datei(wert: float, nord: float = 46.0) -> bytes:
    """Rasterantwort, die Korsika abdeckt (rasterio erkennt das Format am Inhalt);
    `nord=50` nimmt Straßburg dazu."""
    with MemoryFile() as mem:
        with mem.open(driver="GTiff", height=20, width=20, count=1, dtype="float64",
                      crs="EPSG:4326",
                      transform=from_bounds(6.0, 38.0, 12.0, nord, 20, 20)) as ds:
            ds.write(np.full((20, 20), wert), 1)
        return mem.read()


_FR_GEWITTER = {c.split("___")[0] for c in
                (meteofrance.LIGHTNING_COVERAGE, meteofrance.HAIL_COVERAGE)}


class _FrServer(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128

    def __init__(self, antwort):
        super().__init__(("127.0.0.1", 0), _FrHandler)
        self.antwort = antwort
        self.grund: bytes | None = None  # Antwort fuer die Grundvorhersage (#3892)
        self.freigabe = threading.Event()
        self.abrufe: list[tuple[str, str]] = []  # (Lauf, Zeitpunkt)

    def server_bind(self):  # ohne getfqdn, siehe _dwd_neue_ablage.AblageServer
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


class _FrHandler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        query = parse_qs(urlparse(self.path).query)
        groesse, lauf = query["coverageId"][0].split("___")[:2]
        if self.server.grund is not None and groesse not in _FR_GEWITTER:
            self.send_response(200)
            self.send_header("Content-Length", str(len(self.server.grund)))
            self.end_headers()
            self.wfile.write(self.server.grund)
            return
        zeit = next(s[5:-1] for s in query["subset"] if s.startswith("time("))
        self.server.abrufe.append((lauf, zeit))
        antwort = self.server.antwort(lauf, zeit)
        self.close_connection = True
        try:
            if isinstance(antwort, Haenger):
                self.server.freigabe.wait(antwort.sekunden)
            elif isinstance(antwort, Langsam404):
                for teil in (b"HTTP/1.0 404 Not Found\r\n", b"Content-Length: 0\r\n\r\n"):
                    self.server.freigabe.wait(antwort.teil_s)
                    self.wfile.write(teil)
                    self.wfile.flush()
            else:
                koerper = antwort if isinstance(antwort, bytes) else b""
                self.send_response(200 if koerper else antwort or 404)
                self.send_header("Content-Length", str(len(koerper)))
                self.end_headers()
                self.wfile.write(koerper)
        except (BrokenPipeError, ConnectionResetError):
            pass  # der Abrufer hat nach seiner Frist aufgelegt

    def log_message(self, *args):
        pass


@contextmanager
def fr_server(monkeypatch, antwort):
    """`fr_direct` gegen einen lokalen Dienst; `antwort(lauf, zeit)` je Abruf."""
    srv = _FrServer(antwort)
    faden = threading.Thread(target=srv.serve_forever, daemon=True)
    faden.start()
    monkeypatch.setattr(meteofrance, "BASE_URL", "http://%s:%d/" % srv.server_address[:2])
    try:
        yield srv
    finally:
        srv.freigabe.set()
        srv.shutdown()
        srv.server_close()
        faden.join(timeout=5)


@contextmanager
def gewitterdienste(monkeypatch, *, de=None, eu=None, fr=None, eu_gebiet=(BERLIN, KORSIKA, ABRUZZEN),
                    de_gebiet=(BERLIN,)):
    """Alle drei Dienste zugleich. Je Quelle: Zahl = ueberall dieser Wert, `None` =
    jede Datei 404, sonst `antwort(abruf)` (DWD) bzw. `antwort(lauf, zeit)` (fr).
    Liefert `.de`, `.eu` (je `datenabrufe`) und `.fr` (`abrufe`)."""
    def dwd_antwort(vorgabe, gitter):
        if callable(vorgabe):
            return vorgabe
        inhalt = None if vorgabe is None else konstante_datei(gitter, vorgabe)
        return lambda _abruf: inhalt

    def orte(*liste):
        return [(o.latitude, o.longitude) for o in liste]

    d2 = kunst_gitter("d2", orte(*de_gebiet), halbe_weite=0.1)
    eu_gitter = kunst_gitter("eu", orte(*eu_gebiet), halbe_weite=0.2)
    if not callable(fr):
        inhalt = None if fr is None else fr_datei(fr)

        def fr_antwort(_lauf, _zeit):
            return inhalt
    else:
        fr_antwort = fr
    with ablage_server(monkeypatch, dwd, daten=dwd_antwort(de, d2), gitter=d2) as s_de, \
            ablage_server(monkeypatch, dwd_eu, daten=dwd_antwort(eu, eu_gitter),
                          gitter=eu_gitter) as s_eu, \
            fr_server(monkeypatch, fr_antwort) as s_fr:
        yield SimpleNamespace(de=s_de, eu=s_eu, fr=s_fr)


# ---------------------------------------------------------------------------
# Vorhersagereihe und Journal
# ---------------------------------------------------------------------------

def vorhersage(ab_h: int = 3, stunden: int = 3) -> NormalizedTimeseries:
    """Reihe ohne Gewittersignal. Beginnt fruehestens 3 h nach jetzt: ausserhalb des
    Fensters, in dem die Radar-Beobachtung mitredet (90 min)."""
    start = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    return NormalizedTimeseries(
        meta=ForecastMeta(provider=Provider.OPENMETEO, model="icon_seamless", grid_res_km=2.2),
        data=[ForecastDataPoint(ts=start + timedelta(hours=ab_h + i), t2m_c=12.0, wind10m_kmh=9.0)
              for i in range(stunden)],
    )


def journal() -> list[dict]:
    from app.loader import get_data_root

    pfad = get_data_root() / "diagnostics" / "enrichment_calls.jsonl"
    return [json.loads(z) for z in pfad.read_text().splitlines()] if pfad.is_file() else []


def ausgaenge(pfad: str) -> list[str]:
    """Ausgaenge eines Journalpfads in Schreibreihenfolge."""
    return [z["outcome"] for z in journal() if z["path"] == pfad]


def quellenpfade() -> dict[str, list[str]]:
    """`{Pfad: Ausgaenge}` aller Pfade je Quelle (`thunder_<quelle>`)."""
    namen = ("thunder_de_direct", "thunder_eu_direct", "thunder_fr_direct")
    return {n: ausgaenge(n) for n in namen if ausgaenge(n)}


# ---------------------------------------------------------------------------
# Fertige Berichte aus der Meta-Angabe der Vorhersagereihe(n)
# ---------------------------------------------------------------------------

def trip_bericht(metas, lang: str = "de", email_format: str = "full"):
    """Echter `TripReport`, je Meta ein Segment. Die Wetterwerte sind fest (Fixture
    der Sprachtests), die Meta-Angaben kommen aus der echten Anreicherung."""
    from app.metric_catalog import build_default_display_config
    from output.renderers.trip_report import TripReportFormatter
    from services.report_config_resolver import resolve_report_render_options
    from tests.helpers.briefing_html_sprache_fixture import TZ, _segment

    segmente = []
    for nr, meta in enumerate(metas, start=1):
        seg = _segment()
        seg.segment = dataclasses.replace(seg.segment, segment_id=nr)
        seg.timeseries = NormalizedTimeseries(meta=meta, data=seg.timeseries.data)
        segmente.append(seg)
    dc = build_default_display_config()
    optionen = dataclasses.replace(
        resolve_report_render_options(None, dc, "evening"), email_format=email_format)
    return TripReportFormatter().format_email(
        segmente, "Testtrip", "evening", display_config=dc, stage_name="Etappe 1",
        tz=TZ, render_options=optionen, lang=lang)


def trip_ausgaben(metas, lang: str = "de") -> dict[str, str]:
    """Die vier Langformen des Trip-Berichts als lesbarer Text."""
    from tests.helpers.orte_telegram_text import klartext

    voll = trip_bericht(metas, lang)
    return {
        "mail_html": _html.unescape(voll.email_html),
        "mail_text": voll.email_plain,
        "mail_kompakt": trip_bericht(metas, lang, "compact").email_plain,
        "telegram": "\n".join(klartext(b) for b in voll.telegram_bubbles),
    }


def orte_ergebnis(meta):
    """Orte-Bericht mit zwei Orten; nur der zweite (Seefeld) traegt `meta`."""
    from app.user import ComparisonResult, LocationResult, SavedLocation

    def ort(nr, name, ort_meta):
        basis = datetime(2026, 11, 5, 9, tzinfo=timezone.utc)
        stunden = [ForecastDataPoint(ts=basis + timedelta(hours=h), t2m_c=4.0 + h,
                                     wind10m_kmh=10.0, gust_kmh=20.0, cloud_total_pct=40,
                                     precip_1h_mm=0.0) for h in range(8)]
        return LocationResult(
            location=SavedLocation(id=f"loc-{nr}", name=name, lat=47.0 + nr, lon=11.0,
                                   elevation_m=1000, timezone="Europe/Vienna"),
            score=0, temp_min=4.0, temp_max=11.0, wind_max=10.0, gust_max=20.0,
            cloud_avg=40, hourly_data=stunden, forecast_meta=ort_meta)

    return ComparisonResult(
        locations=[ort(1, "Innsbruck", None), ort(2, "Seefeld", meta)], time_window=(9, 16),
        target_date=date(2026, 11, 5), created_at=datetime(2026, 11, 4, 6, 0))


def orte_ausgaben(meta, lang: str = "de") -> dict[str, str]:
    """Orte-Bericht in Mail (HTML, Text) und Telegram als lesbarer Text."""
    from output.renderers.comparison import render_compare_telegram, render_comparison_text
    from output.renderers.email.compare_html import render_compare_html
    from tests.helpers.ampel_allgemein import PRESET_ALLGEMEIN
    from tests.helpers.orte_telegram_text import ort_nachricht

    ergebnis = orte_ergebnis(meta)
    kw = {"lang": lang, "show_fallback_notice": True}
    return {
        "orte_html": _html.unescape(
            render_compare_html(ergebnis, preset=PRESET_ALLGEMEIN, **kw)),
        "orte_text": render_comparison_text(ergebnis, preset=PRESET_ALLGEMEIN, **kw),
        "orte_telegram": ort_nachricht(render_compare_telegram(ergebnis, **kw), "Seefeld"),
    }


def alle_ausgaben(meta, lang: str = "de") -> dict[str, str]:
    return {**trip_ausgaben([meta], lang), **orte_ausgaben(meta, lang)}


def ohne_text(ausgaben: dict[str, str], text: str) -> list[str]:
    """Namen der Ausgaben, in denen `text` nicht genau einmal steht (Kompakt-Mail:
    ASCII-Form)."""
    return [name for name, inhalt in ausgaben.items()
            if inhalt.count(ascii_form(text) if name == "mail_kompakt" else text) != 1]


def mit_text(ausgaben: dict[str, str], text: str) -> list[str]:
    """Namen der Ausgaben, in denen `text` vorkommt."""
    return [name for name, inhalt in ausgaben.items()
            if text in inhalt or ascii_form(text) in inhalt]
