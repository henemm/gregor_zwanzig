"""DWD ICON-EU als Gewitter-Lueckenfueller fuer Rest-Europa (#1457 S2c).

Dritte und letzte Scheibe von #1457 (Konzept #1419, Schritt S2). ICON-EU
(~6,5 km Maschenweite) liefert das Blitzpotenzial `lpi_con_max` fuer alle
Gebiete, die weder Meteo-France (S2a, FR/Korsika) noch ICON-D2 (S2b,
DE/Alpen/Oesterreich) abdecken.

SPEC: docs/specs/modules/feat_1457_s2c_icon_eu_luekenfueller.md

WARUM EINE EIGENE DATEI statt Parametrisierung von `dwd.py` (Spec
"Implementation Details" 1): `dwd.py` ist komplett auf ICON-D2 verdrahtet
(BASE_URL, PARAMS, Cache; gemeinsam ist nur `dwd_icon_gitter.py`, #3878)
und wurde in S2b durch mehrere Adversary-Fix-Loops gehaertet. Derselbe
Schnitt wie zwischen `meteofrance.py` (`fr_direct`) und `dwd.py`
(`de_direct`) wird hier fuer den dritten Provider fortgesetzt.

DIESER PROVIDER LIEFERT NUR GEWITTERSIGNALE — keine Grundvorhersage. Fuer
Temperatur/Wind/Niederschlag bleibt die bestehende Quellenwahl
(`providers.region_routing`) zustaendig; die Gewitter-Zustaendigkeit ist
bewusst eine ZWEITE, groessenabhaengige Tabelle
(`providers.thunder_routing`, ADR-0041 Muster C).

EMPIRISCHE VERMESSUNG DES ECHTEN DIENSTES (2026-08-04, opendata.dwd.de) —
nichts davon ist aus ICON-D2 uebernommen, weil die Analogie bei S2a
(`echotop` -> -999.0) und S2b (vermutete -999.0, tatsaechlich 9999.0)
zweimal in Folge falsch war:

- ABRUFNAME: `LPI_CON_MAX`. Ein Hagel-Pendant zu ICON-D2s `grau_gsp` gibt es NICHT
  (Spec Known Limitation 3) — `hail_potential_grau_gsp` bleibt fuer
  Rest-Europa dauerhaft leer, das ist beabsichtigt.
- GITTER (neue Ablage, 2026-12-16): 768.608 Dreieckszellen, 000..048 stuendlich.
- FEHLWERT: es gibt KEINEN — `dataset.nodata` ist `None`, die Maske leer,
  kein Wert ausserhalb 0..269. ICON-D2s Sentinel 9999.0 wird deshalb
  ausdruecklich NICHT uebernommen; stattdessen wird generisch geprueft, ob
  die Antwort selbst eine Zelle als Fehlwert MARKIERT (Spec AC-2).
- `lpi_con_max` ist laut GRIB-Kopf ein MAXIMUM (statistischer Prozess 2) —
  KEIN kumulierter Wert. Bis +48 ueber die letzten 60 Minuten, danach ueber
  das Fenster seit dem vorigen Zeitschritt (3 h bis +78, 6 h bis +120). Die
  Differenzbildung, die `grau_gsp` in S2b braucht, darf hier nicht
  angewandt werden, sonst verschwaende jedes stehende Gewitter.
- #3908 (ADR-0142): hinter der Reichweite der Primaerquelle verlaengert
  `fetch_lpi_verlaengerung` das Blitzpotenzial aus den Hauptlaeufen bis +120.
"""
from __future__ import annotations

import logging
import math
import time
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING, Dict, List, Optional, Sequence

import httpx
from tenacity import (
    before_sleep_log,
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

from providers import dwd_icon_gitter as gitterweg
from providers.base import ThunderSignale, ThunderSourceUnavailableError
# #1531 Adversary F001: `CIN_ML_LOWER_SENTINEL` ist in `dwd.py` definiert und
# wird hier NUR importiert (keine eigene Kopie) -- derselbe Fehlwert-Marker,
# dieselbe Groesse (`cin_ml`), gemeinsame Quelle der Wahrheit statt zweier
# Konstanten, die auseinanderlaufen koennten.
from providers.dwd import CIN_ML_LOWER_SENTINEL
from providers.http import (
    capped_timeout_or_raise,
    make_deadline_before_hook,
    stop_at_deadline,
)
from utils.timezone import to_utc

if TYPE_CHECKING:
    from app.config import Location

logger = logging.getLogger("dwd_eu")

BASE_URL = "https://opendata.dwd.de/weather/nwp/v1/m/icon-eu/p/"
TIMEOUT = 30.0
MAX_ZELLABSTAND_KM = 9.0  # Ort -> Zellmitte; im Gebiet gemessen hoechstens 5,7 (#3878)

RETRY_ATTEMPTS = 5
RETRY_WAIT_MIN = 2   # seconds
RETRY_WAIT_MAX = 60  # seconds
RETRY_STATUS_CODES = {500, 502, 503, 504}

# Bounded, konstante Anzahl Zeitschritte (24h-Horizont, wie ICON-D2 und der
# FR-MVP) — ein Vorhersagefenster darueber hinaus fragt niemand ab.
FORECAST_HOURS: List[int] = list(range(1, 25))

# Abrufname beim echten Dienst verifiziert (s. Modul-Docstring). Steht
# bewusst als KONSTANTE hier, damit der Live-Test (Spec AC-6) ihn von hier
# liest, statt ihn zu wiederholen — genau diese Naht fehlte bei S2a, wo
# `LITOTA3` beim Dienst gar nicht existierte und trotzdem 24 aufgezeichnete
# Tests gruen blieben.
# #1531: drei Energiegroessen ergaenzt (Spec Implementation Details Punkt 2)
# -- `cape_con` wird abgerufen, aber bewusst KEINEM Modellfeld zugeordnet
# (kein Eintrag in `thunder_enrichment._SIGNAL_ZU_FELD`).
THUNDER_PARAMS = ("lpi_con_max", "cape_ml", "cape_con", "cin_ml")

# Abrufname beim Dienst -> INTERNER Signalname des gemeinsamen Protokolls.
# `lpi_con_max` ist der externe Parametername; nach aussen liefert dieser
# Provider unter demselben Signalschluessel `lpi` wie ICON-D2 -- NICHT weil
# es fachlich dieselbe Groesse waere (ist es nicht, s. `model_registry.py`
# Kommentar zu `LPI_THRESHOLDS_JKG`: `lpi_con_max` stammt aus dem
# Bechtold-Tiedtke-Konvektionsschema, `lpi` aus aufgeloester Stroemung),
# sondern weil die Unterscheidung ausschliesslich ueber das GEBIET laeuft
# (`thunder_routing._REGIONS`, first-match-wins) und `lpi_thresholds_jkg()`
# je Gebiet die eigene, dafuer geeichte Leiter auswaehlt (Issue #1678).
# Dadurch greift die bestehende Zeile in `thunder_enrichment._SIGNAL_ZU_FELD`
# unveraendert und der gemeinsame Anschluss musste fuer S2c NICHT angefasst
# werden (Spec AC-9).
# `cape_ml`/`cape_con`/`cin_ml` behalten ihren Abrufnamen 1:1 als Signalname
# -- keine Umbenennung noetig, weil es dieselben Groessen wie bei ICON-D2 sind.
_SIGNAL_KEYS: Dict[str, str] = {
    "lpi_con_max": "lpi",
    "cape_ml": "cape_ml",
    "cape_con": "cape_con",
    "cin_ml": "cin_ml",
}

# Eigenes Zeitbudget der Gewitter-Anreicherung (Spec AC-4). HERGELEITET,
# nicht von den Nachbarn uebernommen (ICON-D2 90 s, Meteo-France 45 s):
#   - Abrufzahl: EIN Signal (`lpi_con_max`), kein Hagel, kein
#     Kumulations-Anker => hoechstens 24 Abrufe. ICON-D2 kommt mit zwei
#     Signalen plus Anker auf bis zu 49, also gut die doppelte Zahl.
#   - Gemessene Latenz je Datei (2026-08-04, 6 kalte Abrufe): 0,043-0,069 s
#     Download (~100-180 KB) + 0,035 s bz2-Entpacken/rasterio = ~0,085 s.
#   - Regelfall damit 24 x 0,085 s ~ 2,0 s.
#   - Sicherheitsfaktor 10 fuer schlechte Netzlage/langsame Gegenstelle:
#     24 x 0,85 s ~ 20 s, plus 5 s Puffer fuer eine Retry-Runde.
# Fest, nicht rollend (Lehre #1448): EINMAL je Abruf gebildet, dann vor
# JEDEM Einzel-Call geprueft. Getrennt vom Budget der Grundvorhersage, die
# dieser Provider ohnehin nicht liefert — die Anreicherung ist best effort
# und darf fremde Budgets weder teilen noch anknabbern.
THUNDER_FETCH_DEADLINE_SECONDS = 25.0

# Sicherheitsabstand zum juengsten Lauf. GEMESSEN 2026-08-04 07:32 UTC: der
# 03Z-Lauf war veroeffentlicht (~4,5 h alt), der 06Z-Lauf noch nicht (~1,5 h);
# der 00Z-Lauf war um 03:37 UTC vollstaendig (~3,6 h). ICON-EU braucht damit
# 3,6-4,5 h — deutlich laenger als ICON-D2 (~1,4 h), dessen 3 h Abstand hier
# NICHT reichen. Weil Laeufe nur alle 3 h existieren, ist der naechste
# tragfaehige Rasterwert oberhalb von 4,5 h die 6. Der Rueckfall unten
# federt den Rest ab (Spec AC-7).
THUNDER_RUN_SAFETY_HOURS = 6

# Rueckfall auf hoechstens zwei weitere, je 3h aeltere Laeufe (Spec AC-7).
THUNDER_RUN_FALLBACK_STAGES = 2

# Groesster Zeitschritt, den ICON-EU stuendlich veroeffentlicht (gemessen:
# 000..048). Darueber liegen die Dateien der Hauptlaeufe (00/06/12/18) im
# 3-h-Raster bis +78 und im 6-h-Raster bis +120, die der Zwischenlaeufe enden
# bei +51. Der Primaerabruf bleibt stuendlich; die Raster jenseits davon nutzt
# nur die Verlaengerung (#3908, `_verlaengerungs_datei`).
THUNDER_MAX_TIMESTEP = 48

# #3908: Reichweite der Hauptlaeufe und eigenes Budget der Verlaengerung.
# Hergeleitet wie oben: hoechstens ~41 Dateien (stuendlich bis +48, je 3 h bis
# +78, je 6 h bis +120) x 0,85 s ~ 35 s, plus 5 s Puffer fuer eine Retry-Runde.
# Getrennt vom Primaerbudget, das davon unberuehrt bleibt.
VERLAENGERUNG_MAX_TIMESTEP = 120
VERLAENGERUNG_DEADLINE_SECONDS = 40.0
_VERLAENGERUNG_PARAM = "lpi_con_max"


def _is_retryable_error(exception: BaseException) -> bool:
    """Muster `dwd._is_retryable_error`: retryable bei 500/502/503/504 +
    Verbindungsfehlern. 4xx bleibt sichtbar (ADR-0018) — insbesondere 404,
    das den Lauf-Rueckfall ausloest und nie durch Retries verzoegert werden
    darf."""
    if isinstance(exception, httpx.HTTPStatusError):
        return exception.response.status_code in RETRY_STATUS_CODES
    if isinstance(exception, (httpx.ConnectError, httpx.ReadTimeout)):
        return True
    return False


def _latest_run(now: datetime, safety_hours: int = THUNDER_RUN_SAFETY_HOURS) -> datetime:
    """Juengster ICON-EU-Lauf (alle 3 h) mit Sicherheitsabstand, damit die
    Antwort tatsaechlich schon veroeffentlicht ist (s.
    `THUNDER_RUN_SAFETY_HOURS`)."""
    floored_hour = (now.hour // 3) * 3
    run = now.replace(hour=floored_hour, minute=0, second=0, microsecond=0)
    return run - timedelta(hours=safety_hours)


def _thunder_run_candidates(now: datetime) -> List[datetime]:
    """Kandidaten-Laeufe, juengster zuerst (Spec AC-7). Antwortet Index 0 mit
    404, wird auf bis zu `THUNDER_RUN_FALLBACK_STAGES` weitere, je 3 h
    aeltere Laeufe zurueckgefallen. Der Nullpunkt der Stunden-Offsets bleibt
    davon UNBERUEHRT — er haengt am gewuenschten Zeitfenster, nicht am Lauf
    (sonst stuende ein Gewitter beim Rueckfall Stunden zu frueh)."""
    primaer = _latest_run(now)
    return [
        primaer - timedelta(hours=3 * stufe)
        for stufe in range(THUNDER_RUN_FALLBACK_STAGES + 1)
    ]


def _verlaengerungs_datei(ttt: int) -> Optional[int]:
    """Zeitschritt der Datei, deren Fensterwert (Maximum bis zur Datei) fuer den
    Ziel-Zeitschritt `ttt` gilt (#3908): stuendlich bis +48, dann das naechste
    Vielfache von 3 bis +78, von 6 bis +120; darueber Reichweite (`None`)."""
    if ttt < 1 or ttt > VERLAENGERUNG_MAX_TIMESTEP:
        return None
    if ttt <= THUNDER_MAX_TIMESTEP:
        return ttt
    raster = 3 if ttt <= 78 else 6
    return -(-ttt // raster) * raster


def _hauptlauf_kandidaten(now: datetime) -> List[datetime]:
    """Juengster Hauptlauf (00/06/12/18 UTC) <= `now` - Sicherheitsabstand und
    der Hauptlauf davor (#3908). Zwischenlaeufe reichen nur bis +51."""
    grenze = _as_utc(now) - timedelta(hours=THUNDER_RUN_SAFETY_HOURS)
    lauf = grenze.replace(hour=(grenze.hour // 6) * 6, minute=0, second=0, microsecond=0)
    return [lauf, lauf - timedelta(hours=6)]


def _as_utc(ts: datetime) -> datetime:
    """Zeitstempel auf UTC-bewusst bringen; naive Werte gelten als UTC."""
    return to_utc(ts)


def _thunder_offsets(base: datetime, end: Optional[datetime]) -> List[int]:
    """Abzurufende Stunden-Offsets ab `base` (Muster `dwd._thunder_offsets`).

    Ohne `end` bleibt es beim vollen 24h-Horizont. Liegt `end` vor `base`,
    ist nichts abzurufen — fuer vergangene Stunden gibt es keine
    Vorhersage."""
    if end is None:
        return list(FORECAST_HOURS)
    spanne_h = (_as_utc(end) - base).total_seconds() / 3600.0
    if spanne_h <= 0:
        return []
    letzter = min(math.ceil(spanne_h), FORECAST_HOURS[-1])
    return list(range(1, letzter + 1))


def _build_url(run: datetime, offset: int, param: str) -> str:
    return gitterweg.baue_url(BASE_URL, run, offset, param)


def _read_point_value(
    roh: bytes, lat: float, lon: float, param: Optional[str],
    gitter_laden: gitterweg.GitterLaden,
) -> Optional[float]:
    """Wert der naechsten Zelle. `KoordinatenFehler` und eine unlesbare Datei
    gehen als Ausnahme an den Aufrufer, der sie als Fehlschlag zaehlt (#3879).

    Vier Faelle ergeben ausdruecklich `None` statt einer Zahl (Spec AC-2 —
    "keine Aussage" ist nicht "keine Gefahr"):

    1. Der Ort liegt AUSSERHALB des Gebiets. NICHT auf den Rand klemmen:
       die Gewitter-Zustaendigkeit von ICON-EU ist ein Catch-all fuer den
       ganzen Rest der Welt, und ein geklemmter Randwert waere fuer einen Ort
       ausserhalb Europas eine frei erfundene Messung.
    2. Die Zelle ist von der Antwort selbst als FEHLWERT markiert
       (`dataset.nodata`). Geprueft wird die Markierung, NICHT eine feste
       Zahl: ICON-EU traegt gemessen gar keinen Sentinel, und ICON-D2s
       9999.0 hierher zu uebernehmen waere der dritte Analogieschluss in
       Folge, der sich als falsch erweist.
    3. Der Wert ist NaN.
    4. #1531 Adversary F001: `cin_ml` traegt (wie bei ICON-D2) den zweiten
       Fehlwert-Marker -999,9 (Spec Known Limitations Punkt 4: "Fuer ICON-EU
       wird derselbe Schutz vorsorglich mitgefuehrt", live gemessen an
       `icon_eu_abruzzen_cin_ml_2026081100_000.grib2.bz2`: 38,6 % der
       Gitterpunkte). Die Pruefung ist JE PARAMETER gefuehrt, nicht global
       (Spec Implementation Details Punkt 3) -- ein anderer Parameter mit
       einem echten Wert um -999,9 waere sonst faelschlich verworfen.
    """
    datei = gitterweg.lies_datei(roh)
    gitter = gitter_laden(datei.kennung, len(datei.werte))
    zelle = gitterweg.naechste_zelle(gitter, lat, lon, MAX_ZELLABSTAND_KM)
    if zelle is None:
        return None
    wert = float(datei.werte[zelle])
    if math.isnan(wert) or wert == datei.fehlwert:
        return None
    if param == "cin_ml" and wert <= CIN_ML_LOWER_SENTINEL:
        return None
    return wert


def _thunder_budget_erschoepft(deadline_at: float) -> bool:
    """Zeitgrenze der Gewitter-Anreicherung (Spec AC-4), fest gebildet und vor
    JEDEM Einzel-Call geprueft."""
    if time.monotonic() <= deadline_at:
        return False
    logger.warning(
        "ICON-EU-Gewitterbudget (%.0fs) erschoepft — Anreicherung bricht ab, "
        "Grundvorhersage unberuehrt",
        THUNDER_FETCH_DEADLINE_SECONDS,
    )
    return True


class DwdEuDirectProvider:
    """`eu_direct`: ICON-EU-Blitzpotenzial fuer alle Gebiete ohne feinere
    Gewitterquelle. Registriert in `providers.base._load_providers`.

    Erfuellt bewusst NUR das Gewittersignal-Protokoll
    (`providers.base.ThunderSignalProvider`) — kein `fetch_forecast`. Wer
    diesen Provider als Grundvorhersage-Quelle einsetzen wollte, bekaeme
    einen AttributeError statt einer stillen Halb-Antwort.
    """

    def __init__(self, client: Optional[httpx.Client] = None) -> None:
        self._client = client or httpx.Client(timeout=TIMEOUT)

    @property
    def name(self) -> str:
        return "eu_direct"

    def _fetch_deadline_seconds(self) -> float:
        """Fristdauer je ``_request``-Aufruf, gelesen zur AUFRUFZEIT.

        #2302 Scheibe B: der geteilte ``before``-Hook (``providers/http.py``)
        loest ueber den NAMEN dieser Methode auf, nie ueber ihren Wert — so
        wirkt ein Laufzeit-Patch des Modul-Globals unveraendert. Dieser
        Provider hat nur EIN Budget (kein `fetch_forecast`), also genuegt ein
        einziger Accessor.
        """
        return THUNDER_FETCH_DEADLINE_SECONDS

    @retry(
        stop=stop_after_attempt(RETRY_ATTEMPTS) | stop_at_deadline,
        wait=wait_exponential(multiplier=1, min=RETRY_WAIT_MIN, max=RETRY_WAIT_MAX),
        retry=retry_if_exception(_is_retryable_error),
        before=make_deadline_before_hook("_fetch_deadline_seconds"),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True,
    )
    def _request(self, url: str, deadline_at: Optional[float] = None) -> bytes:
        """GET mit Retry (500/502/503/504 + Verbindungsfehler, 5 Versuche,
        2-60 s Backoff; 4xx bleibt sichtbar, ADR-0018).

        #2302 Scheibe B: zusaetzlich durch `THUNDER_FETCH_DEADLINE_SECONDS`
        begrenzt — sowohl der HTTP-Timeout jedes einzelnen Versuchs als auch
        die gesamte Wiederholkette dieses Aufrufs sind auf die Restzeit bis
        `deadline_at` gedeckelt.

        Args:
            deadline_at: Absolute monotone Frist. `fetch_thunder_signals_named`
                reicht ihre lokal gebildete Frist ueber `_thunder_point`
                durch; fehlt sie, bildet der geteilte `before`-Hook sie selbst
                aus `_fetch_deadline_seconds()`.
        """
        request_timeout = capped_timeout_or_raise(
            provider_name=self.name,
            base_timeout=TIMEOUT,
            deadline_at=deadline_at,
            budget_label="THUNDER_FETCH_DEADLINE_SECONDS",
            budget_seconds=THUNDER_FETCH_DEADLINE_SECONDS,
        )
        response = self._client.get(url, timeout=request_timeout)
        if response.status_code in RETRY_STATUS_CODES:
            response.raise_for_status()  # loest Retry via HTTPStatusError aus
        response.raise_for_status()      # nicht-retryable Fehler (4xx)
        return response.content

    def _thunder_point(
        self, param: str, lat: float, lon: float, ziel: datetime,
        kandidaten: List[datetime], zustand: Dict[str, object],
        deadline_at: Optional[float] = None,
    ) -> Optional[float]:
        """EIN Punktwert zum absoluten Zeitpunkt `ziel`.

        Rueckfall auf einen aelteren Lauf (Spec AC-7) NUR, solange noch kein
        Lauf durch eine erfolgreiche Antwort bestaetigt ist. Danach ist ein
        404 kein "Lauf fehlt", sondern eine einzelne fehlende Stunde — die
        bleibt `None` und darf nicht die ganze Reihe auf einen anderen Lauf
        verschieben (Spec AC-2).
        """
        while True:
            lauf = kandidaten[int(zustand["index"])]
            ttt = int((ziel - lauf).total_seconds() // 3600)
            if ttt < 0 or ttt > THUNDER_MAX_TIMESTEP:
                return None
            zustand["versucht"] = int(zustand["versucht"]) + 1
            try:
                raw = self._request(
                    _build_url(lauf, ttt, param), deadline_at=deadline_at
                )
                zustand["bestaetigt"] = True
                wert = _read_point_value(raw, lat, lon, param, gitterweg.gitter_lader(
                    BASE_URL, lauf, self._request, deadline_at))
                zustand["geliefert"] = True
                return wert
            except httpx.HTTPStatusError as e:
                weiterer_kandidat = (
                    e.response.status_code == 404
                    and not zustand["bestaetigt"]
                    and int(zustand["index"]) < len(kandidaten) - 1
                )
                if not weiterer_kandidat:
                    zustand["fehlgeschlagen"] = int(zustand["fehlgeschlagen"]) + 1
                    zustand["fehl"].add(ziel)  # type: ignore[attr-defined]  # #3909
                    logger.warning(
                        "ICON-EU-Signal '%s' +%dh nicht abrufbar: %s",
                        param, ttt, e,
                    )
                    return None
                zustand["index"] = int(zustand["index"]) + 1
                logger.warning(
                    "ICON-EU-Lauf %s nicht verfuegbar (404) — Rueckfall auf %s",
                    lauf.strftime("%Y%m%d%H"),
                    kandidaten[int(zustand["index"])].strftime("%Y%m%d%H"),
                )
                continue
            except Exception as e:  # auch KoordinatenFehler: kein Lauf-Rueckfall
                zustand["fehlgeschlagen"] = int(zustand["fehlgeschlagen"]) + 1
                zustand["fehl"].add(ziel)  # type: ignore[attr-defined]  # #3909
                logger.warning(
                    "ICON-EU-Signal '%s' +%dh nicht abrufbar: %s", param, ttt, e
                )
                return None

    def fetch_thunder_signals_named(
        self,
        location: "Location",
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
    ) -> Dict[str, Dict[int, Optional[float]]]:
        """Blitzpotenzial je Stunden-Offset unter dem Signalnamen `lpi`.

        Best effort, fail-soft — wirft NIE (Spec AC-3): ein Ausfall der
        Gewitterquelle darf die Grundvorhersage nicht kippen. Einzige Ausnahme:
        `ThunderSourceUnavailableError`, wenn mindestens ein Abruf endgueltig
        scheiterte und keiner etwas lieferte (#3879, ADR-0140); die faengt der
        gemeinsame Anschluss.

        Returns:
            `{"lpi": {Stunden-Offset ab `start`: Wert oder None}}`. Ohne
            `start` gilt der gewaehlte Lauf als Bezug. Fehlender Wert bleibt
            `None`, NIE 0 (Spec AC-2).

        Ein Request je Zeitschritt — ICON-EU kennt keinen serverseitigen
        Punkt-Query. Ein Sammelabruf ueber mehrere Orte braucht es nicht:
        jede Datei deckt ohnehin das ganze Modellgebiet ab.

        KEINE Differenzbildung: `lpi_con_max` ist ein Stunden-MAXIMUM, kein
        kumulierter Wert (s. Modul-Docstring).
        """
        ergebnis: Dict[str, Dict[int, Optional[float]]] = {
            _SIGNAL_KEYS[param]: {} for param in THUNDER_PARAMS
        }
        # Ausserhalb des try: auch nach einem fruehen Fehler auswertbar (#3879).
        zustand: Dict[str, object] = {
            "index": 0, "bestaetigt": False,
            "versucht": 0, "fehlgeschlagen": 0, "geliefert": False,
            "fehl": set(),  # #3909: Zeitpunkte mit Abruffehler
        }
        try:
            now = datetime.now(timezone.utc)
            # Nullpunkt der Offsets: das gewuenschte Zeitfenster, nie vor dem
            # Lauf (davor gibt es keine Vorhersage). Bleibt beim Rueckfall auf
            # einen aelteren Lauf unveraendert (Spec AC-7).
            run = _latest_run(now)
            base = run if start is None else max(_as_utc(start), run)
            offsets = _thunder_offsets(base, end)
            kandidaten = _thunder_run_candidates(now)
            lat, lon = location.latitude, location.longitude
            deadline_at = time.monotonic() + THUNDER_FETCH_DEADLINE_SECONDS
            for param in THUNDER_PARAMS:
                reihe: Dict[int, Optional[float]] = {}
                zustand["fehl"], abbruch_ab = set(), None
                for offset in offsets:
                    if _thunder_budget_erschoepft(deadline_at):
                        abbruch_ab = offset
                        break
                    reihe[offset] = self._thunder_point(
                        param, lat, lon, base + timedelta(hours=offset),
                        kandidaten, zustand,
                        deadline_at=deadline_at,
                    )
                # #3909: Abruffehler und Budget-Ende als Luecke, nie Reichweite/Maske.
                fehl = {o for o in offsets if base + timedelta(hours=o) in zustand["fehl"]}
                ergebnis[_SIGNAL_KEYS[param]] = ThunderSignale.aus_abruf(
                    reihe, offsets, fehl, abbruch_ab)
        except Exception:
            logger.warning("ICON-EU-Gewitterabruf fehlgeschlagen", exc_info=True)
        # Nach dem try/except, sonst verschluckte der generische Fang die Meldung.
        if int(zustand["fehlgeschlagen"]) > 0 and not zustand["geliefert"]:
            raise ThunderSourceUnavailableError(self.name, int(zustand["versucht"]))
        return ergebnis

    def fetch_thunder_signals(
        self,
        location: "Location",
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
    ) -> Dict[int, Optional[float]]:
        """Pflichtteil des Protokolls `base.ThunderSignalProvider`: EIN Signal
        je Stunden-Offset. Duenner Griff in das benannte Ergebnis — EIN
        Abrufweg, der nicht auseinanderdriften kann (Muster
        `dwd.fetch_thunder_signals`)."""
        return self.fetch_thunder_signals_named(location, start, end).get(
            _SIGNAL_KEYS[THUNDER_PARAMS[0]], {}
        )

    def fetch_lpi_verlaengerung(
        self,
        location: "Location",
        basis: datetime,
        offsets: Sequence[int],
        jetzt: Optional[datetime] = None,
    ) -> ThunderSignale:
        """Blitzpotenzial hinter der Reichweite der Primaerquelle (#3908, ADR-0142).

        Nur `lpi_con_max`, Zielzeit je Offset `basis + offset h`, Lauf aus
        `_hauptlauf_kandidaten`. Je Datei hoechstens ein Abruf; ihr Fensterwert
        gilt fuer jeden Offset, der auf sie faellt. `luecken` = Offsets ohne
        Wert wegen Abruffehler oder Budget-Ende; Reichweite und Maske nie.
        Wirft nie."""
        reihenfolge = sorted(set(offsets))
        werte: Dict[int, Optional[float]] = {}
        luecken: set = set()
        try:
            self._verlaengerung_fuellen(
                location, _as_utc(basis), reihenfolge,
                _as_utc(jetzt or datetime.now(timezone.utc)), werte, luecken)
        except Exception:
            logger.warning("ICON-EU-Verlaengerung fehlgeschlagen", exc_info=True)
            luecken.update(o for o in reihenfolge if o not in werte)
        return ThunderSignale({o: werte.get(o) for o in reihenfolge}, luecken)

    def _verlaengerung_fuellen(
        self, location: "Location", basis: datetime, offsets: List[int],
        jetzt: datetime, werte: Dict[int, Optional[float]], luecken: set,
    ) -> None:
        """Aufsteigend fuellen; Maske beim ersten gelesenen Wert beendet den Abruf."""
        zustand: Dict[str, object] = {
            "kandidaten": _hauptlauf_kandidaten(jetzt), "index": 0,
            "bestaetigt": False, "gelesen": False, "maske": False, "dateien": {},
            "deadline_at": time.monotonic() + VERLAENGERUNG_DEADLINE_SECONDS,
        }
        for offset in offsets:
            wert, luecke = self._fensterwert(location, basis + timedelta(hours=offset), zustand)
            if zustand["maske"]:
                werte.update(dict.fromkeys(offsets))
                luecken.clear()
                return
            werte[offset] = wert
            if luecke:
                luecken.add(offset)

    def _fensterwert(
        self, location: "Location", ziel: datetime, zustand: Dict[str, object],
    ) -> tuple:
        """`(Wert, Luecke)` der Datei, deren Fenster `ziel` enthaelt. 404 vor dem
        ersten Erfolg: Rueckfall auf den vorigen Hauptlauf."""
        kandidaten: List[datetime] = zustand["kandidaten"]  # type: ignore[assignment]
        dateien: Dict[tuple, tuple] = zustand["dateien"]  # type: ignore[assignment]
        deadline_at = float(zustand["deadline_at"])  # type: ignore[arg-type]
        while True:
            lauf = kandidaten[int(zustand["index"])]  # type: ignore[call-overload]
            datei = _verlaengerungs_datei(int((ziel - lauf).total_seconds() // 3600))
            if datei is None:
                return None, False  # Reichweite, keine Luecke (ADR-0141)
            if (lauf, datei) in dateien:
                return dateien[(lauf, datei)]
            if time.monotonic() > deadline_at:
                return None, True  # Budget-Ende: Luecke (ADR-0140)
            try:
                raw = self._request(_build_url(lauf, datei, _VERLAENGERUNG_PARAM),
                                    deadline_at=deadline_at)
                zustand["bestaetigt"] = True
                wert = _read_point_value(raw, location.latitude, location.longitude,
                                         _VERLAENGERUNG_PARAM, gitterweg.gitter_lader(
                                             BASE_URL, lauf, self._request, deadline_at))
            except httpx.HTTPStatusError as e:
                if (e.response.status_code == 404 and not zustand["bestaetigt"]
                        and int(zustand["index"]) < len(kandidaten) - 1):  # type: ignore[call-overload]
                    zustand["index"] = int(zustand["index"]) + 1  # type: ignore[call-overload]
                    continue
                logger.warning("ICON-EU-Verlaengerung +%dh nicht abrufbar: %s", datei, e)
                dateien[(lauf, datei)] = (None, True)
                return None, True
            except Exception as e:
                logger.warning("ICON-EU-Verlaengerung +%dh nicht abrufbar: %s", datei, e)
                dateien[(lauf, datei)] = (None, True)
                return None, True
            zustand["maske"] = wert is None and not zustand["gelesen"]
            zustand["gelesen"] = True
            dateien[(lauf, datei)] = (wert, False)
            return wert, False
