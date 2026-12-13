"""DwdCapSource -- amtliche Warnungen Deutschland direkt vom DWD (Issue #3842).

Bezieht das CAP-ZIP der Kreise (``DISTRICT``, Mehrsprachprodukt ``MUL``) von
DWD Open Data statt des MeteoAlarm-Feeds Deutschland (ADR-0137). Abruf ueber
``warn_egress.cached_fetch`` (Dienst ``dwd_cap:DE``), Punkt -> Warnzelle ueber
``dwd_zones.warncell_at`` (dieselbe Funktion fuer ``covers()`` und ``fetch()``),
Abbildung auf ``OfficialAlert`` ueber den geteilten MeteoAlarm-Mapper
(``_group_and_map_info_entries``, ``source="dwd"``) -- alle Filter (Stufe < 2,
Nebel, Kueste, AllClear) bleiben dort.

SPEC: docs/specs/modules/feat_3842_dwd_warnungen_direkt.md
"""
from __future__ import annotations

import io
import logging
import xml.etree.ElementTree as ET
import zipfile
from typing import Optional

import httpx

from services.official_alerts import dwd_zones, warn_egress
from services.official_alerts.meteoalarm import _group_and_map_info_entries
from services.official_alerts.models import OfficialAlert

logger = logging.getLogger("dwd_cap")

# Zur Aufrufzeit gelesen (Tests lenken auf einen lokalen Server um).
DWD_CAP_URL = (
    "https://opendata.dwd.de/weather/alerts/cap/DISTRICT_DWD_STAT/"
    "Z_CAP_C_EDZW_LATEST_PVW_STATUS_PREMIUMDWD_DISTRICT_MUL.zip"
)
_HOST = "opendata.dwd.de"
_SERVICE = "dwd_cap:DE"
# Paket ca. 4 MB, Antwort unter 1 s (Messung 13.12.2026) -- grosszuegige Frist.
TIMEOUT = 30.0
# Modul-Cache (Schluessel "DE"), Konvention analog meteoalarm_feed._cache.
_cache: dict = {}

_NS = "{urn:oasis:names:tc:emergency:cap:1.2}"
_COAST_PREFIX = "501"  # Kuesten-/Seezellen ohne Geometrie (feat_1681)
# Binnensee-Zellen (``2...``: Bodensee, Duemmer, Steinhuder Meer, Zwischenahner
# Meer ...) haben im Kreis-Layer kein Gegenstueck: die Seeflaeche liegt in einem
# Kreis, dessen Zelle dieselbe Warnung mitfuehrt; reine Seewarnungen (II 57/58)
# sind ohnehin ignoriert. Kein Drift (Fehlalarm 13.12.2026, #3848).
_LAKE_PREFIX = "2"
_NO_DRIFT_PREFIXES = (_COAST_PREFIX, _LAKE_PREFIX)

# Stufe = DWD-Severity + 1, Extreme auf 4 gedeckelt. Beleg: im zeitgleichen
# MeteoAlarm-Feed gilt ausnahmslos Minor -> 2, Moderate -> 3, Severe -> 4
# (tests/fixtures/dwd_cap/README.md, Abschnitt "Stufe").
_SEVERITY_LEVEL: dict[str, int] = {"Minor": 2, "Moderate": 3, "Severe": 4, "Extreme": 4}

# DWD-Ereigniscode ``II`` -> MeteoAlarm-``awareness_type`` (Regel, kein Modell).
# Quelle: DWD, "Warnungen (WW/WU) -- Stand 01.02.2024", Version 6,
# https://www.dwd.de/DE/leistungen/opendata/help/warnungen/warning_codes_pdf.pdf
# Die Typen decken sich mit dem zeitgleichen MeteoAlarm-Feed (Aufnahme
# 2026-12-13, tests/fixtures/dwd_cap/README.md "II-Code-Liste"). Codes ausserhalb
# dieser Liste und der Ignore-Menge -> Drift-Journal ``unknown_event_code``.
_II_GROUPS: dict[int, tuple[str, ...]] = {
    # Wind: Windboeen bis extreme Orkanboeen
    1: ("51", "52", "53", "54", "55", "56"),
    # Schnee/Glaette: Schneefall, Schneeverwehung, Glaette, Glatteis
    2: ("70", "71", "72", "73", "74", "75", "76", "84", "85", "86", "87"),
    # Gewitter: (starkes/schweres/extremes) Gewitter inkl. Hagel/Starkregen
    3: ("31", "33", "34", "36", "38", "40", "41", "42", "44", "45", "46", "48", "49",
        "90", "91", "92", "93", "95", "96"),
    # Nebel (vom Mapper verworfen)
    4: ("59",),
    # Hitze: starke / extreme Hitze
    5: ("247", "248"),
    # Frost: Frost, strenger Frost
    6: ("22", "82"),
    # Kuestenereignisse (vom Mapper verworfen)
    7: ("11", "12", "13", "14", "15", "16"),
    # Regen: Starkregen, Dauerregen; Tauwetter 88/89 ("Abflussmenge ... wie bei Dauerregen")
    10: ("61", "62", "63", "64", "65", "66", "88", "89"),
}
_II_AWARENESS_TYPE: dict[str, int] = {ii: t for t, codes in _II_GROUPS.items() for ii in codes}
# Bewusst nicht angezeigt, OHNE Drift-Eintrag:
_II_IGNORED: dict[str, str] = {
    "79": "Leiterseilschwingungen -- laut DWD nicht im Open-Data-CAP",
    "98": "Testwarnung", "99": "Testwarnung",
    "246": "UV-Index -- kein MeteoAlarm-Typ",
    "57": "Binnensee Starkwind -- Seewarnung, analog Kueste",
    "58": "Binnensee Sturm -- Seewarnung, analog Kueste",
}
# Vorabinformationen Unwetter tragen dieselben II-Codes wie Warnungen (40, 55,
# 65, 75, 85, 89) und laufen bewusst ueber dieselbe Tabelle, Stufe aus severity:
# MeteoAlarm-DE zeigt sie heute ebenso als Warnung (gleiches Verhalten, AC-1/AC-2).
# 99 (Test-Vorabinformation) bleibt ueber _II_IGNORED verworfen.


def _text(elem: ET.Element, name: str) -> Optional[str]:
    value = (elem.findtext(_NS + name) or "").strip()
    return value or None


def _codes(info: ET.Element) -> dict[str, Optional[str]]:
    return {_text(c, "valueName"): _text(c, "value") for c in info.findall(_NS + "eventCode")}


def _cells(info: ET.Element) -> dict[str, Optional[str]]:
    """WARNCELLID -> ``areaDesc`` des Gebiets (ein Eintrag nennt oft mehrere Kreise)."""
    out: dict[str, Optional[str]] = {}
    for area in info.findall(_NS + "area"):
        for geo in area.findall(_NS + "geocode"):
            if _text(geo, "valueName") == "WARNCELLID" and _text(geo, "value"):
                out.setdefault(_text(geo, "value"), _text(area, "areaDesc"))
    return out


def _info_entry(info: ET.Element, type_num: int) -> dict:
    """Normalform des geteilten Mappers (wie ``_collect_cap_info_entries``);
    ``area_desc`` setzt erst ``fetch()`` fuer die abgefragte Zelle."""
    level = _SEVERITY_LEVEL.get(_text(info, "severity") or "")
    return {
        "lang": _text(info, "language") or "",
        "event": _text(info, "event"),  # getrimmt: DWD-Texte tragen teils Leerzeichen
        "headline": _text(info, "headline"),
        "onset": _text(info, "onset"),
        "expires": _text(info, "expires"),
        "level_raw": str(level) if level is not None else None,
        "type_raw": str(type_num),
        "response_type": [r.text for r in info.findall(_NS + "responseType") if r.text],
    }


def _parse_warning(xml: bytes) -> Optional[dict]:
    """Eine CAP-Datei -> ``{"cells", "entries"}``; ``None`` = nicht anzeigen
    (kein ``Actual``, Rueckzug, ignorierter/unbekannter
    II-Code). Wirft bei kaputtem XML."""
    root = ET.fromstring(xml)
    if _text(root, "status") != "Actual" or _text(root, "msgType") == "Cancel":
        return None
    infos = root.findall(_NS + "info")
    if not infos:
        return None
    de = next((i for i in infos if (_text(i, "language") or "").startswith("de")), infos[0])
    ii = _codes(de).get("II") or ""
    if ii in _II_IGNORED:
        return None
    type_num = _II_AWARENESS_TYPE.get(ii)
    if type_num is None:
        warn_egress.log_zone_drift(_SERVICE, ii or None, True, "unknown_event_code")
        return None
    return {"cells": _cells(de), "entries": [_info_entry(i, type_num) for i in infos]}


def unknown_cells(warnings: list[dict]) -> list[str]:
    """Zellen ausserhalb der eingecheckten Kreisgeometrie (ausser Kuesten-
    ``501...`` und Binnensee-Zellen ``2...``), je Zelle einmal, in der
    Reihenfolge des ersten Auftretens. Rein, ohne Journal (#3852: geteilt von
    Drift-Waechter und Live-Probe ``.claude/tools/warnquellen_probe.py``)."""
    seen: dict[str, None] = {}
    for warning in warnings:
        for cell in warning["cells"]:
            if cell not in dwd_zones.KNOWN_WARNCELLIDS and not cell.startswith(_NO_DRIFT_PREFIXES):
                seen.setdefault(cell, None)
    return list(seen)


def _log_unknown_cells(warnings: list[dict]) -> None:
    """Drift-Waechter: je unbekannter Zelle (``unknown_cells``) ein
    Journal-Eintrag ``unknown_warncell``, einmal je Abruf."""
    for cell in unknown_cells(warnings):
        warn_egress.log_zone_drift(_SERVICE, cell, True, "unknown_warncell")


def _parse_zip(resp: httpx.Response) -> list[dict]:
    """ZIP -> Warnungsliste. Kaputtes Archiv wirft (``cached_fetch``: Fehlschlag);
    eine einzelne defekte XML wird uebersprungen und vermerkt (Muster F005)."""
    warnings: list[dict] = []
    with zipfile.ZipFile(io.BytesIO(resp.content)) as archive:
        for name in archive.namelist():
            try:
                parsed = _parse_warning(archive.read(name))
            except ET.ParseError:
                logger.warning("dwd_cap: defekte CAP-Datei %s uebersprungen", name)
                warn_egress.log_zone_drift(_SERVICE, name, True, "broken_warning_entry")
                continue
            if parsed is not None:
                warnings.append(parsed)
    _log_unknown_cells(warnings)
    return warnings


def _get_cached_warnings() -> Optional[list[dict]]:
    def _do_request() -> httpx.Response:
        return httpx.get(DWD_CAP_URL, timeout=TIMEOUT)  # beide zur Aufrufzeit lesen

    return warn_egress.cached_fetch(
        cache=_cache, cache_key="DE", service=_SERVICE, host=_HOST,
        request_fn=_do_request, parse_fn=_parse_zip, log=logger,
    )


class DwdCapSource:
    """Amtliche Warnungen Deutschland direkt vom DWD -- erfuellt
    ``OfficialAlertSource``; ``OfficialAlert.source == "dwd"`` (Anzeige "DWD")."""

    @property
    def name(self) -> str:
        return "dwd_cap"

    def covers(self, lat: float, lon: float) -> bool:
        return dwd_zones.warncell_at(lat, lon) is not None

    def fetch(self, lat: float, lon: float) -> list[OfficialAlert]:
        """Drei Zustaende (ADR-0039): keine Zelle -> nicht zustaendig; Abruf
        gescheitert -> ``cached_fetch`` meldet den Ausfall; gueltiges Paket
        ohne Treffer -> ``[]`` ohne Signal."""
        cell = dwd_zones.warncell_at(lat, lon)
        if cell is None:
            warn_egress.mark_not_covered()
            return []
        warnings = _get_cached_warnings()
        if warnings is None:
            return []
        alerts: list[OfficialAlert] = []
        for warning in warnings:
            if cell in warning["cells"]:
                area_desc = warning["cells"][cell]
                entries = [dict(e, area_desc=area_desc) for e in warning["entries"]]
                alerts.extend(_group_and_map_info_entries(entries, source="dwd"))
        return alerts
