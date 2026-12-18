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
    for zeichen, ersatz in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss"), ("é", "e"),
                            ("–", "-")):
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

_FR_HAGEL = meteofrance.HAIL_COVERAGE.split("___")[0]


class _FrServer(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128

    def __init__(self, antwort):
        super().__init__(("127.0.0.1", 0), _FrHandler)
        self.antwort = antwort
        self.grund: bytes | None = None  # Antwort fuer die Grundvorhersage (#3892)
        self.hagel: bytes | int | None = None  # eigene Antwort nur fuer Hagel (#3903)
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
        if self.server.hagel is not None and groesse == _FR_HAGEL:
            antwort = self.server.hagel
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


# ---------------------------------------------------------------------------
# Berichte mit Ausfallmerkmal an Reihe, Punkten und Ausblick (#3903)
# ---------------------------------------------------------------------------

@dataclasses.dataclass(frozen=True)
class Merkmal:
    """Ausfallmerkmal einer Reihe: an `meta` und an ALLEN Punkten. Teilausfall (#3909):
    `stunden` = UTC-Stunden, deren Punkte `thunder_gap` tragen, auf den Tag `tag`
    beschraenkt (ohne Angabe jeder Tag der Reihe)."""

    meta: bool = False
    punkte: bool = False
    stunden: frozenset = frozenset()
    tag: date | None = None


def teilausfall(*stunden: int, tag: date | None = None) -> Merkmal:
    """Teilausfall (#3909): nur die Punkte dieser UTC-Stunden tragen `thunder_gap`."""
    return Merkmal(stunden=frozenset(stunden), tag=tag)


KEIN_AUSFALL = Merkmal()
AUSFALL = Merkmal(meta=True, punkte=True)
#: Als `gewitter` eines Orts bzw. der Etappe: kein Wert (`None`) in jeder Stunde.
OHNE_WERT = dict.fromkeys(range(24))
#: Tage des Trip-Ausblicks nach dem 29.10.2026 (Donnerstag).
FOLGETAGE = {"Fr": date(2026, 10, 30), "Sa": date(2026, 10, 31), "So": date(2026, 11, 1)}


def merkmal_von(reihe: NormalizedTimeseries) -> Merkmal:
    """Was die echte Anreicherung an der Reihe hinterlassen hat. Nur ganz oder gar
    nicht: ein Teilausfall (#3909) kommt hier nicht vor."""
    punkte = {bool(getattr(dp, "thunder_gap", False)) for dp in reihe.data}
    assert len(punkte) == 1, f"uneinheitliches Merkmal an den Punkten: {punkte}"
    return Merkmal(meta=reihe.meta.thunder_unavailable, punkte=punkte.pop())


def _markiert(reihe: NormalizedTimeseries, merkmal: Merkmal) -> NormalizedTimeseries:
    """Setzt das Merkmal per Zuweisung; ohne Ausfall bleibt die Reihe unberuehrt."""
    if merkmal.meta:
        reihe.meta.thunder_unavailable = True
    if merkmal.punkte:
        for dp in reihe.data:
            dp.thunder_gap = True
    for dp in reihe.data:
        if dp.ts.hour in merkmal.stunden and merkmal.tag in (None, dp.ts.date()):
            dp.thunder_gap = True
    return reihe


def trip_reihe(gewitter: dict, merkmal: Merkmal, *, nacht: bool = False,
               bis: int = 16) -> NormalizedTimeseries:
    """29.10.2026, 6 bis `bis` Uhr UTC (Ortszeit +1) bzw. die Nacht am Ziel."""
    from app.models import ThunderLevel
    from tests.helpers.briefing_html_sprache_fixture import _dp

    stunden = ([(29, h) for h in range(17, 24)] + [(30, h) for h in range(0, 6)] if nacht
               else [(29, h) for h in range(6, bis + 1)])
    return _markiert(NormalizedTimeseries(
        meta=ForecastMeta(provider=Provider.OPENMETEO, model="icon_seamless", grid_res_km=2.2),
        data=[_dp(t, h, gewitter=gewitter.get(h, ThunderLevel.NONE))
              for t, h in stunden]), merkmal)


def trip_etappe(merkmal: Merkmal = KEIN_AUSFALL, gewitter: dict | None = None,
                ankunft_utc: int | None = None, reihe: NormalizedTimeseries | None = None):
    """Berichtete Etappe; `gewitter`: Stufe je UTC-Stunde (leer = ruhig, Werte `NONE`).
    `ankunft_utc`: spaetere Ankunft als 12 Uhr UTC, die Reihe reicht dann bis dorthin.
    `reihe`: fertige Reihe der Etappe (z. B. aus der echten Anreicherung, #3909) statt
    der gebauten. Das Tagesaggregat rechnet der echte Verdichter."""
    from services.weather_metrics import WeatherMetricsService
    from tests.helpers.briefing_html_sprache_fixture import TZ, _segment

    seg = _segment()
    if ankunft_utc is not None:
        seg.segment = dataclasses.replace(
            seg.segment, end_time=seg.segment.end_time.replace(hour=ankunft_utc))
    seg.timeseries = reihe or trip_reihe(gewitter or {}, merkmal, bis=ankunft_utc or 16)
    seg.aggregated = WeatherMetricsService().compute_basis_metrics(seg.timeseries, tz=TZ)
    return seg


def ausblick_zeilen(lang: str = "de", ausfall: tuple = (), gewitter: dict | None = None) -> list:
    """Trendzeilen wie aus dem Zeitplaner (#3888). `ausfall`: Tage mit
    `thunder_unavailable`; `gewitter`: `{Tag: ((Stunde, Skalenwert), ...)}`."""
    from i18n.format import fmt_weekday
    from output.tokens.dto import HourlyValue

    stufen = {0.0: "NONE", 1.0: "LOW", 2.0: "MED", 3.0: "HIGH"}
    zeilen = []
    for tag, datum in FOLGETAGE.items():
        funde = dict((gewitter or {}).get(tag, ()))
        zeilen.append({
            "weekday": fmt_weekday(datum, lang), "date": datum, "temp_lo": 7, "temp_hi": 14,
            "precip_mm": 2.0, "wind_kmh": 22, "confidence_pct": 80,
            "thunder": stufen[max(funde.values(), default=0.0)],
            "hourly_thunder": tuple(
                HourlyValue(h, funde.get(h, 0.0)) for h in range(8, 18)),
            "thunder_unavailable": tag in ausfall,
        })
    return zeilen


def trip_formate(merkmal: Merkmal = KEIN_AUSFALL, *, folge: tuple = (),
                 gewitter: dict | None = None, folge_gewitter: dict | None = None,
                 abgewaehlt: bool = False, lang: str = "de",
                 nacht: Merkmal | None = None, ohne_wert: bool = False,
                 form: dict | None = None, ankunft_utc: int | None = None,
                 reihe: NormalizedTimeseries | None = None) -> dict:
    """Trip-Abendbericht mit Nacht am Ziel und 3-Tages-Ausblick, roh wie versendet:
    `html`, `text`, `kompakt`, `telegram` (Nachrichtenliste), dazu die Kurzformen.
    `nacht`: eigenes Merkmal der Nachtreihe, ohne Angabe dasselbe wie die Etappe.
    `ohne_wert`: `thunder_level=None` an Etappe und Nacht, keine Gewitterstunden im
    Ausblick (sonst `NONE`, also „kein Gewitter“).
    `form`: Anzeigeform von Gewitter als Felder der `MetricConfig` (Roh/Einfach).
    `ankunft_utc`, `reihe`: siehe `trip_etappe`."""
    from freezegun import freeze_time

    from app.metric_catalog import build_default_display_config
    from output.renderers.trip_report import TripReportFormatter
    from services.report_config_resolver import resolve_report_render_options
    from tests.helpers.briefing_html_sprache_fixture import FESTE_RENDER_UHR, TZ

    dc = build_default_display_config()
    if abgewaehlt:
        for mc in dc.metrics:
            mc.enabled = mc.enabled and mc.metric_id != "thunder"
    dc.metrics = [dataclasses.replace(mc, **(form or {})) if mc.metric_id == "thunder" else mc
                  for mc in dc.metrics]
    if ohne_wert:
        gewitter = OHNE_WERT

    def trend() -> list:
        zeilen = ausblick_zeilen(lang, folge, folge_gewitter)
        return [{**z, "hourly_thunder": ()} for z in zeilen] if ohne_wert else zeilen

    def bericht(email_format: str):
        optionen = dataclasses.replace(
            resolve_report_render_options(None, dc, "evening"), email_format=email_format)
        return TripReportFormatter().format_email(
            [trip_etappe(merkmal, gewitter, ankunft_utc, reihe)], "Testtrip", "evening", display_config=dc,
            stage_name="Etappe 1", tz=TZ, render_options=optionen, lang=lang,
            night_weather=trip_reihe(OHNE_WERT if ohne_wert else {}, nacht or merkmal,
                                     nacht=True),
            multi_day_trend=trend())

    with freeze_time(FESTE_RENDER_UHR):
        voll, kompakt = bericht("full"), bericht("compact")
    return {"html": voll.email_html, "text": voll.email_plain, "kompakt": kompakt.email_plain,
            "telegram": [str(b) for b in voll.telegram_bubbles], "sms": voll.sms_text,
            "premium_sms": voll.premium_sms_text, "telegram_kurz": voll.telegram_kurzform_text}


ORTE_WERTE = ("temp_max", "precip_sum", "gust_max", "thunder_max")
ORTE_STUNDEN = ("t2m_c", "precip_1h_mm", "gust_kmh", "thunder_level")
ORTE_AUSBLICK = ("temperature", "precipitation", "thunder")


def orte_formate(merkmale: dict, *, gewitter: dict | None = None, ohne_gewitter_in: tuple = (),
                 lang: str = "de", einfach: bool | None = None) -> dict:
    """Orte-Bericht mit Uebersicht, Stundenverlauf und Ausblick, roh wie versendet.

    `merkmale`: `{Ortsname: Merkmal}` in Abo-Reihenfolge, alle Orte mit denselben
    Wetterwerten und echtem `ThunderLevel.NONE` (kein `?` schon wegen einer Datenluecke).
    `gewitter`: `{Ortsname: {UTC-Stunde: Stufe}}`, gilt am Berichtstag und im Ausblick.
    `ohne_gewitter_in`: Bereiche (`werte`, `stunden`, `ausblick`) mit abgewaehltem Gewitter.
    `einfach`: Gewitter ueberall in Einfach (True) oder Roh (False); ohne Angabe ungesetzt."""
    import copy

    from freezegun import freeze_time

    from app.models import ThunderLevel
    from output.renderers.comparison import render_compare_telegram, render_comparison_text
    from output.renderers.email.compact_compare import render_compare_compact
    from output.renderers.email.compare_html import render_compare_html
    from tests.helpers.vergleichs_mail_fixture import JETZT_UTC, _preset, build_result

    basis = build_result(mit_fehlerort=False)
    orte = []
    for nr, (name, merkmal) in enumerate(merkmale.items()):
        ort = copy.deepcopy(basis.locations[0])
        ort.location = dataclasses.replace(ort.location, id=f"ort-{nr}", name=name)
        ort.official_alerts_unavailable = False
        stufen = (gewitter or {}).get(name, {})
        punkte = [*ort.hourly_data, *ort.outlook_hourly_data]
        for dp in punkte:
            dp.thunder_level = stufen.get(dp.ts.hour, ThunderLevel.NONE)
        ort.forecast_meta = _markiert(NormalizedTimeseries(
            meta=ForecastMeta(provider=Provider.OPENMETEO, model="icon_seamless",
                              grid_res_km=2.2), data=punkte), merkmal).meta
        orte.append(ort)
    ergebnis = dataclasses.replace(basis, locations=orte)

    def auswahl(bereich, alle, gewitter_id):
        return [m for m in alle if bereich not in ohne_gewitter_in or m != gewitter_id]

    kw = {"preset": _preset(), "lang": lang, "outlook_enabled": True,
          "enabled_metrics": auswahl("werte", ORTE_WERTE, "thunder_max"),
          "outlook_metrics": auswahl("ausblick", ORTE_AUSBLICK, "thunder")}
    lang_kw = {**kw, "show_fallback_notice": True, "hourly_enabled": True,
               "hourly_metrics": auswahl("stunden", ORTE_STUNDEN, "thunder_level")}
    if einfach is not None:
        formen = {"metric_formats": {"thunder_max": einfach},
                  "outlook_metric_formats": {"thunder": einfach}}
        kw.update(formen)
        lang_kw.update(formen, hourly_metric_formats={"thunder": einfach})
    with freeze_time(JETZT_UTC):
        return {"html": render_compare_html(ergebnis, **lang_kw),
                "text": render_comparison_text(ergebnis, **lang_kw),
                "kompakt": render_compare_compact(ergebnis, **kw),
                "telegram": render_compare_telegram(ergebnis, **lang_kw)}


def ohne_text(ausgaben: dict[str, str], text: str) -> list[str]:
    """Namen der Ausgaben, in denen `text` nicht genau einmal steht (Kompakt-Mail:
    ASCII-Form)."""
    return [name for name, inhalt in ausgaben.items()
            if inhalt.count(ascii_form(text) if name == "mail_kompakt" else text) != 1]


def mit_text(ausgaben: dict[str, str], text: str) -> list[str]:
    """Namen der Ausgaben, in denen `text` vorkommt."""
    return [name for name, inhalt in ausgaben.items()
            if text in inhalt or ascii_form(text) in inhalt]
