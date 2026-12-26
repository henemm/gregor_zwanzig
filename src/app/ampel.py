"""Profil-Ampel: Validierung, Aufloesung, Gewitterfarbe.

Issue #2792 S1a, ADR-0106, Spec ``docs/specs/modules/feat_2792_s1_profil_ampel.md``
§1-§3. EIN Code fuer Trip (Objekt mit ``display_config`` als
``UnifiedWeatherDisplayConfig``) und Ortsvergleich (Dict oder ``ComparePreset``
mit ``display_config``-Dict und ``profil``).

Rueckfallkette: Abo-Ampel je Metrik -> Vorlage ``ampel.template`` bzw. Trip
``display_config.preset_name`` bzw. Compare ``profil`` -> Vorlage
„allgemein". In S1a liest noch kein Renderer diese Funktionen (S1c).
"""

from __future__ import annotations

import copy
import json
import logging
from collections.abc import Callable, Mapping, Sequence
from numbers import Real
from typing import Any, Optional

from app.ampel_templates import AMPEL_TEMPLATES, DEFAULT_TEMPLATE
from app.models import ThunderLevel
from app.profile import PROFIL_ZU_VORLAGE, ActivityProfile
from services.windrichtung import MODI as _WIND_MODI, SEKTOREN as _WIND_SEKTOREN

logger = logging.getLogger(__name__)

_LOWER = ("red", "orange", "yellow")  # aufsteigend: rot < orange < gelb
_UPPER = ("yellow", "orange", "red")  # aufsteigend: gelb < orange < rot
ALARM_AB = frozenset({"never", "yellow", "orange", "red"})
# Issue #2793 S2a (ADR-0106 P2): Gewitter „leicht" ist fest gelb und alarmiert nie.
ALARM_AB_GEWITTER = frozenset({"never", "orange", "red"})
_RANG = {"yellow": 1, "orange": 2, "red": 3}
_THUNDER_HOCH = frozenset({"orange", "red"})
_PROFIL_ZU_VORLAGE = PROFIL_ZU_VORLAGE  # #3776: geteilt aus app.profile


def _feld(obj: Any, name: str) -> Any:
    if isinstance(obj, Mapping):
        return obj.get(name)
    return getattr(obj, name, None)


def _in(wert: Any, menge: Any) -> bool:
    """Mengenzugehoerigkeit, auch fuer nicht hashbare Werte (#2988; nie enthalten)."""
    return isinstance(wert, str) and wert in menge


def _seite(werte: Any, keys: tuple, wo: str, fehler: list[str]) -> list:
    """Gesetzte Werte einer Seite in Schluessel-Reihenfolge (muss aufsteigen)."""
    if werte is None:
        return []
    if not isinstance(werte, Mapping):
        fehler.append(f"{wo}: keine Grenzen-Tabelle")
        return []
    gesetzt = []
    for k in keys:
        v = werte.get(k)
        if v is None:
            continue
        if not isinstance(v, Real) or isinstance(v, bool):
            fehler.append(f"{wo}.{k}: keine Zahl")
            continue
        gesetzt.append(v)
    if any(a >= b for a, b in zip(gesetzt, gesetzt[1:])):
        fehler.append(f"{wo}: Reihenfolge verletzt")
    return gesetzt


def _windrichtung_grund(mid: str, e: Mapping, vergleich: bool) -> Optional[str]:
    """Issue #3222 (ADR-0126): ``modus``/``sektoren`` nur an ``wind_direction``.
    Grund-Code gleich Go ``ampelWindrichtungGrund`` (gleiche Pruefreihenfolge)."""
    modus, sektoren = e.get("modus"), e.get("sektoren")
    if modus is None and sektoren is None:
        return None
    if mid != "wind_direction":
        return "nur_windrichtung"
    if modus is not None and (not isinstance(modus, str) or modus not in _WIND_MODI):
        return "modus_unbekannt"
    if modus == "gegenwind" and vergleich:
        return "gegenwind_nur_trip"  # Orte haben keine Bewegungsrichtung
    if sektoren is None:
        return None
    if not isinstance(sektoren, list):
        return "sektoren_keine_liste"
    if any(not isinstance(k, str) or k not in _WIND_SEKTOREN for k in sektoren):
        return "sektor_unbekannt"
    if len(set(sektoren)) != len(sektoren):
        return "sektor_doppelt"
    if sektoren and modus != "sektoren":
        return "sektoren_ohne_sektormodus"
    return None


def _pruefe_metrik(mid: str, e: Any, fehler: list[str], vergleich: bool = False) -> None:
    if not isinstance(e, Mapping):
        fehler.append(f"{mid}: kein Objekt")
        return
    unten = _seite(e.get("lower"), _LOWER, f"{mid}.lower", fehler)
    oben = _seite(e.get("upper"), _UPPER, f"{mid}.upper", fehler)
    if unten and oben and unten[-1] > oben[0]:
        fehler.append(f"{mid}: untere Grenze ueber der oberen")
    if e.get("alarm_ab") is not None and not _in(e.get("alarm_ab"), ALARM_AB):
        fehler.append(f"{mid}.alarm_ab: unbekannt")
    elif mid == "thunder" and e.get("alarm_ab") not in (None, *ALARM_AB_GEWITTER):
        fehler.append("thunder.alarm_ab: nie gelb")
    if e.get("enabled") is not None and not isinstance(e.get("enabled"), bool):
        fehler.append(f"{mid}.enabled: kein Wahrheitswert")
    grund = _windrichtung_grund(mid, e, vergleich)
    if grund:
        fehler.append(f"{mid}.{grund}")


def _pruefe_gewitter(th: Any, fehler: list[str]) -> None:
    if not isinstance(th, Mapping):
        fehler.append("thunder: kein Objekt")
        return
    mittel, hoch = th.get("mittel"), th.get("hoch")
    if mittel is not None and not _in(mittel, _RANG):
        fehler.append("thunder.mittel: unbekannt")
    if hoch is not None and not _in(hoch, _THUNDER_HOCH):
        fehler.append("thunder.hoch: nie gelb")
    if _in(mittel, _RANG) and _in(hoch, _RANG) and _RANG[hoch] < _RANG[mittel]:
        fehler.append("thunder.hoch: schwaecher als mittel")


def validate_ampel(ampel: Any, kontext: str = "route") -> list[str]:
    """Fehlerliste (leer = gueltig). Gleiche Regeln wie Go ``validateAmpelIm``;
    ``kontext`` "route" (Trip) oder "vergleich" (Ortsvergleich: kein Gegenwind)."""
    if ampel is None:
        return []
    if not isinstance(ampel, Mapping):
        return ["Ampel: kein Objekt"]
    fehler: list[str] = []
    if ampel.get("template") is not None and not isinstance(ampel.get("template"), str):
        fehler.append("template: kein Text")
    metrics = ampel.get("metrics")
    if metrics is not None and not isinstance(metrics, Mapping):
        fehler.append("metrics: kein Objekt")
    elif metrics:
        for mid, e in metrics.items():
            _pruefe_metrik(mid, e, fehler, kontext == "vergleich")
    if ampel.get("thunder") is not None:
        _pruefe_gewitter(ampel["thunder"], fehler)
    return fehler


def _bekannte_vorlage(tid: str, quelle: str) -> str:
    if tid in AMPEL_TEMPLATES:
        return tid
    logger.warning("Profil-Ampel: unbekannte Vorlage %.500r aus %s, nutze allgemein", tid, quelle)  # i18n-log
    return DEFAULT_TEMPLATE


def template_for_profil(profil: Optional[str]) -> str:
    """Compare-``profil`` -> Vorlagen-ID (Spec §3, Gross-/Kleinschreibung egal)."""
    if not profil:
        return DEFAULT_TEMPLATE
    key = str(profil).strip().lower()
    tid = _PROFIL_ZU_VORLAGE.get(key, key)
    if tid in AMPEL_TEMPLATES:
        return tid
    logger.warning("Profil-Ampel: unbekanntes Profil %.500r, nutze allgemein", profil)  # i18n-log
    return DEFAULT_TEMPLATE


def _abo_ampel(dc: Any) -> Optional[Mapping]:
    ampel = _feld(dc, "ampel")
    if ampel is None:
        return None
    fehler = validate_ampel(ampel)
    if fehler:
        logger.warning("Profil-Ampel ungueltig, Vorlage greift: %.500r", "; ".join(fehler))  # i18n-log
        return None
    return ampel


def _aufloesen(subscription: Any) -> tuple[str, Optional[Mapping]]:
    dc = _feld(subscription, "display_config")
    dc = subscription if dc is None else dc
    abo = _abo_ampel(dc)
    if abo and abo.get("template"):
        return _bekannte_vorlage(abo["template"], "ampel.template"), abo
    preset_name = _feld(dc, "preset_name")
    if preset_name:
        return _bekannte_vorlage(preset_name, "preset_name"), abo
    return template_for_profil(_feld(subscription, "profil")), abo


def template_id_for(subscription: Any) -> str:
    """ID der Vorlage, auf die ein Abo (Trip oder Compare) zurueckfaellt."""
    return _aufloesen(subscription)[0]


# Issue #2796 S4a (ADR-0108 P3): Vorlage -> Bewertungsprofil des Orts-Vergleichs
# (``ComparisonEngine.run(profile=...)``). Allgemeine/sonstige/unbekannte Vorlagen geben
# KEINE Vorgabe (Nachtrag v1.1, F1): dann bewertet die Engine nach dem eigenen
# Aktivitaetsprofil des Orts (``profile or loc.activity_profile``), sonst Allgemein.
_VORLAGE_ZU_PROFIL = {
    "wintersport": ActivityProfile.WINTERSPORT, "skitouren": ActivityProfile.WINTERSPORT,
    "wandern": ActivityProfile.WANDERN, "alpen-trekking": ActivityProfile.SUMMER_TREKKING,
}


def profile_for_template(template_id: Optional[str]) -> Optional[ActivityProfile]:
    """Bewertungsvorgabe einer Vorlage (Spec #2796 §2), ``None`` = keine Vorgabe."""
    return _VORLAGE_ZU_PROFIL.get(template_id or "")


def _verschmelzen(tid: str, abo: Optional[Mapping]) -> dict:
    res = copy.deepcopy(AMPEL_TEMPLATES[tid])
    if not abo:
        return res
    for mid, e in (abo.get("metrics") or {}).items():
        ziel = res["metrics"].setdefault(
            mid, {"enabled": False, "lower": {}, "upper": {}, "alarm_ab": "never"})
        for k in ("lower", "upper"):
            if k in e:  # null = Seite bewusst offen
                ziel[k] = copy.deepcopy(e[k]) or {}
        for k in ("enabled", "alarm_ab", "modus", "sektoren"):  # #3222: Windrichtung
            if e.get(k) is not None:
                ziel[k] = copy.deepcopy(e[k])
    res["thunder"].update({k: v for k, v in (abo.get("thunder") or {}).items() if v is not None})
    return res


def resolve_ampel(subscription: Any) -> dict:
    """Vollstaendige Ampel eines Abos (Vorlage + Abo-Abweichungen)."""
    return _verschmelzen(*_aufloesen(subscription))


# Issue #2799 S7b1a: relativ gespeicherte Grenzen (Offset zur Bezugshoehe).
AMPEL_RELATIV = ("freezing_level", "snowfall_limit")
# Issue #3945: ein Wert ohne Tagesverlauf (Messwert bzw. Nacht) -- der Alarm nennt
# weder Stundenzeilen noch eine „staerkste Stunde".
AMPEL_OHNE_STUNDE = ("snow_depth", "temperature_night")


def ampel_mit_bezug(ampel: Mapping, bezug_m: Optional[float]) -> dict:
    """Tiefe Kopie der Ampel mit absoluten Grenzen der relativen Metriken.

    Gesetzte Grenzen werden ``bezug_m + Offset``, offene bleiben offen.
    ``bezug_m is None`` (ohne Hoehe) entfernt beide Metriken; 0 ist gueltig.
    S7b2a: mit Bezug traegt die Kopie den Marker ``bezug_m`` (auch 0).
    """
    res = copy.deepcopy(dict(ampel))
    if bezug_m is not None:
        res["bezug_m"] = bezug_m
    metrics = res.get("metrics") or {}
    for mid in AMPEL_RELATIV:
        if mid not in metrics:
            continue
        if bezug_m is None:
            del metrics[mid]
            continue
        for seite in ("lower", "upper"):
            grenzen = metrics[mid].get(seite)
            if grenzen:
                metrics[mid][seite] = {
                    k: (None if v is None else bezug_m + v) for k, v in grenzen.items()}
    return res


def _hoehe(wert: Any) -> Optional[float]:
    return wert if isinstance(wert, Real) and not isinstance(wert, bool) else None


def bezug_fuer(quelle: Any) -> Optional[float]:
    """Bezugshoehe: Etappen-Kennzahlen (``max_elevation_m``), Etappe
    (``highest_waypoint.elevation_m``) oder Ort (``elevation_m``); sonst None."""
    if isinstance(quelle, Mapping):
        return _hoehe(quelle.get("max_elevation_m"))
    if hasattr(quelle, "highest_waypoint"):
        return _hoehe(getattr(quelle.highest_waypoint, "elevation_m", None))
    return _hoehe(getattr(quelle, "elevation_m", None))


def _ausgebbar(wert: Any) -> bool:
    """Laesst sich ein gelesener JSON-Wert kopieren und wieder als JSON (UTF-8)
    ausgeben? Nein bei inf, einzelnen Surrogaten und zu tiefer Schachtelung."""
    try:
        json.dumps(copy.deepcopy(wert), allow_nan=False, ensure_ascii=False).encode("utf-8")
    except (ValueError, RecursionError):
        return False
    return True


def _altbestand_abo(metrics: list) -> dict:
    """Eigene Vorlage ohne Ampel (AC-39 der Reiter-Spec): nur die gelisteten und
    aktiven Metriken an; unlesbare Zeilen zaehlen nicht."""
    zeilen = {mid: {"enabled": False} for mid in AMPEL_TEMPLATES[DEFAULT_TEMPLATE]["metrics"]}
    for m in metrics:
        mid = m.get("metric_id") if isinstance(m, Mapping) and m.get("enabled") is True else None
        if isinstance(mid, str) and mid and _ausgebbar(mid):
            zeilen[mid] = {"enabled": True}
    return {"metrics": zeilen}


def resolve_entwurf(eintrag: Mapping) -> dict:
    """Vorlagen-ID und vollstaendige Ampel eines Entwurfs (Issue #2988 S2): Abo-
    Sicht wie ``resolve_ampel``; ohne ``ampel``, aber mit ``metrics``-Liste,
    Altbestand einer eigenen Vorlage. Gelesen werden nur diese vier Felder; eine
    nicht ausgebbare Ampel gilt als ungueltig, nie ein Fehler je Eintrag."""
    ampel, metrics = eintrag.get("ampel"), eintrag.get("metrics")
    if ampel is None and isinstance(metrics, list):
        tid, abo = DEFAULT_TEMPLATE, _altbestand_abo(metrics)
    else:
        if not _ausgebbar(ampel):
            logger.warning("Profil-Ampel nicht als JSON ausgebbar, Vorlage greift")  # i18n-log
            ampel = None
        tid, abo = _aufloesen({"ampel": ampel, "preset_name": eintrag.get("preset_name"),
                               "profil": eintrag.get("profil")})
    return {"vorlage_id": tid, "ampel": _verschmelzen(tid, abo)}


def _schwellen(e: Mapping) -> dict:
    out = {}
    for k in _UPPER:
        if (e.get("upper") or {}).get(k) is not None:
            out[k] = e["upper"][k]
    for k in _LOWER:
        if (e.get("lower") or {}).get(k) is not None:
            out[f"{k}_lt"] = e["lower"][k]
    return out


def ampel_for(subscription: Any) -> dict[str, dict]:
    """Je Metrik das Schwellen-Dict in der Form von ``severity_from_thresholds``
    (``yellow/orange/red`` + ``yellow_lt/orange_lt/red_lt``, offene weggelassen)."""
    return {mid: _schwellen(e) for mid, e in resolve_ampel(subscription)["metrics"].items()}


# Issue #2792 S1c-1: die Metriken, die HEUTE (vor dem Umschalten) eine Farbe
# tragen. Vorlagen-Zeilen ausserhalb dieser Menge (Taupunkt, Bewoelkung, ...)
# haben in S1 keinen Leser und liefern leere Schwellen (Spec §2, AC-19).
AMPEL_LESER = frozenset({
    "temperature", "wind_chill", "wind", "gust", "precipitation",
    "rain_probability", "visibility", "uv_index", "fresh_snow",
    # Issue #2799 S7a2: Aktivierung (Sonnenstunden nur als Tageswert, s. u.).
    "cloud_total", "cloud_low", "dewpoint", "sunshine",
    # Issue #2799 S7a3a: Schneehoehe, ohne Bestandsausnahme.
    "snow_depth",
    # Issue #2799 S7a3b: Nacht-Tiefsttemperatur (nur Tageswert-Pille im
    # Abendbriefing), ohne Bestandsausnahme.
    "temperature_night",
    # Issue #3926: Grenzen relativ zur Etappen- bzw. Ortshoehe (``AMPEL_RELATIV``);
    # ohne bekannte Hoehe ungefaerbt (``schwellen_aus_ampel``).
    "freezing_level", "snowfall_limit",
})


# Issue #3228 (S2 von #3222): abgeleitete Ampelgroessen -- ihre Schwellen gelten
# fuer einen abgeleiteten Wert (Windrichtung: ``wind_unerwuenscht_kmh``), nie
# fuer den Spaltenwert (Grad). Daher NICHT in ``hat_ampel`` (Kurzkanaele, S3).
AMPEL_ABGELEITET = frozenset({"wind_direction"})


def hat_ampel(metric_id: Optional[str]) -> bool:
    """Traegt diese Metrik ueberhaupt eine Farbe? (``AMPEL_LESER``; CAPE seit
    S1c-4b nicht mehr, P1/AC-6)."""
    return metric_id in AMPEL_LESER


# Issue #2799 S7a1 (Spec feat_2799_s7_ampel_weitere, Nachtrag S7a1): je Stelle
# die Metriken, die trotz ``AMPEL_LESER`` bewusst NICHT gefaerbt werden
# (Bestand vor S7). Gefaerbt ist je Stelle ``AMPEL_LESER`` minus Ausnahme.
AMPEL_BESTANDSAUSNAHMEN: dict[str, frozenset] = {
    # S7a2: ``sunshine`` traegt stuendlich ``dni_wm2`` -- nur der Tageswert
    # wird gefaerbt, nie eine Stundenzelle bzw. Telegram-Stundenzeile.
    # #3260 S3c: gefuehlte Temperatur, UV und Neuschnee faerben ueberall.
    "stundentabelle": frozenset({"sunshine"}),
    "orte_uebersicht": frozenset(),
    # #3260 S3c: Orte-Stundenverlauf (``compare_html._hour_zeilen``).
    "orte_stunden": frozenset(),
    "pille": frozenset(),
    "sms": frozenset(),
    "telegram_stunde": frozenset({"sunshine"}),
    # S7b2e: Mehrtages-Ausblick je Etappe, ohne Ausnahmemetrik.
    "ausblick": frozenset(),
}


def faerbt_an(stelle: str, metric_id: Optional[str]) -> bool:
    """Faerbt die Stelle diese Metrik? ``hat_ampel`` minus Bestandsausnahme;
    liest ``AMPEL_LESER`` beim Aufruf (Aktivierung nur ueber die Konstante).
    Unbekannte Stelle -> ``KeyError``."""
    return hat_ampel(metric_id) and metric_id not in AMPEL_BESTANDSAUSNAHMEN[stelle]


def _pruefe_aufgeloest(ampel: Any) -> None:
    """EINE Pruefung fuer alle Ampel-Leser (Schwellen UND Gewitterfarbe):
    ``None``, ``{}``, ``{"metrics": {}}`` oder ein unaufgeloestes Abo-Ampel-
    Fragment ohne ``metrics`` sind Programmierfehler -> ``ValueError``
    (AC-27, Fix-Loop 2 Nachtrag) statt still „allgemein"."""
    if not isinstance(ampel, Mapping) or not ampel.get("metrics"):
        raise ValueError("Profil-Ampel leer: aufgeloestes Ampel-Objekt erwartet")  # i18n-log


def schwellen_aus_ampel(ampel: Mapping, metric_id: Optional[str]) -> dict:
    """Schwellen-Dict (Form ``severity_from_thresholds``) einer Metrik aus dem
    AUFGELOESTEN Ampel-Objekt (``resolve_ampel(sub)``). ``ampel_for`` taugt
    dafuer nicht: das aufgeloeste Dict hat kein ``ampel``/``preset_name`` und
    fiele still auf „allgemein" zurueck.

    Eine leere Ampel (``{}`` bzw. ohne ``metrics``) ist ein Programmierfehler
    und scheitert laut, fuer jede Metrik (S1c-4b, AC-27)."""
    _pruefe_aufgeloest(ampel)
    if metric_id in AMPEL_RELATIV and "bezug_m" not in ampel:
        return {}  # S7b2a-Waechter: relative Offsets nie als absolute Grenzen
    if metric_id not in AMPEL_LESER | AMPEL_ABGELEITET:
        return {}
    return _schwellen(ampel["metrics"].get(metric_id) or {})


def _vorlage_der_ampel(ampel: Optional[Mapping]) -> str:
    tid = (ampel or {}).get("template")
    return _bekannte_vorlage(tid, "ampel.template") if tid else DEFAULT_TEMPLATE


def thunder_color(level: Any, ampel: Mapping) -> Optional[str]:
    """Gewitterstufe -> Ampelfarbe: keins gruen, leicht fest gelb (P2), mittel/
    hoch nach ``ampel.thunder`` (sonst Vorlage). ``None`` = keine Aussage.

    Fix-Loop 2 Nachtrag (AC-27): ``ampel`` ist die AUFGELOESTE Abo-Ampel;
    leer/fehlend scheitert laut, fuer jede Stufe (kein stilles „allgemein")."""
    _pruefe_aufgeloest(ampel)
    if level is None:
        return None
    from app.thunder_scale import thunder_ordinal
    from output.metric_format import thunder_ampel_band  # zentrale Abbildung (#1491)

    lvl = ThunderLevel(level)
    if thunder_ordinal(lvl) < thunder_ordinal(ThunderLevel.MED):
        return thunder_ampel_band(lvl)  # keins gruen, leicht fest gelb (P2)
    gewitter = _verschmelzen(_vorlage_der_ampel(ampel), ampel)["thunder"]
    return gewitter["mittel"] if lvl == ThunderLevel.MED else gewitter["hoch"]


# Issue #2792 S1c-4a: Vorbau fuer das Umschalten (noch ohne Leser).
_GELB_ODER_SCHLECHTER = frozenset({"yellow", "orange", "red"})


def ampel_stufe(ampel: Mapping, metric_id: Optional[str], wert: Optional[float]) -> Optional[str]:
    """Ampelstufe eines Werts aus dem AUFGELOESTEN Ampel-Objekt; derselbe
    Vergleichs-Kern wie ``severity_for`` (``severity_from_thresholds``).
    ``NULL_KEIN_WERT`` (Schneefallgrenze <= 0): kein Wert, keine Stufe (#3926)."""
    from app.metric_catalog import NULL_KEIN_WERT
    from output.metric_format import severity_from_thresholds
    if metric_id in NULL_KEIN_WERT and wert is not None and wert <= 0:
        return None
    return severity_from_thresholds(schwellen_aus_ampel(ampel, metric_id), wert)


def gelb_oder_schlechter(ampel: Mapping, metric_id: Optional[str], wert: Optional[float]) -> bool:
    """Beidseitiges Hervorhebungs-Praedikat: Stufe gelb, orange oder rot."""
    return ampel_stufe(ampel, metric_id, wert) in _GELB_ODER_SCHLECHTER


_STUFEN_RANG = {"yellow": 1, "orange": 2, "red": 3}


def _mildeste_grenze(schwellen: Mapping, seite: str) -> Optional[float]:
    """Mildeste gesetzte Grenze einer Seite (``oben``: yellow/orange/red,
    ``unten``: yellow_lt/orange_lt/red_lt) -- dort beginnt die Hervorhebung."""
    folge = ("yellow", "orange", "red") if seite == "oben" else ("yellow_lt", "orange_lt", "red_lt")
    return next((schwellen[k] for k in folge if schwellen.get(k) is not None), None)


def ampel_seite(ampel: Mapping, metric_id: Optional[str], wert: Optional[float]) -> Optional[str]:
    """Ausloesende Seite eines hervorgehobenen Werts: ``oben``/``unten``;
    ``None``, wenn der Wert gruen ist. Liegen beide Seiten an (nur bei
    sich kreuzenden Grenzen denkbar), gilt die weiter vom Gruen entfernte."""
    if not gelb_oder_schlechter(ampel, metric_id, wert):
        return None
    schwellen = schwellen_aus_ampel(ampel, metric_id)
    oben, unten = _mildeste_grenze(schwellen, "oben"), _mildeste_grenze(schwellen, "unten")
    ab_oben = wert - oben if oben is not None and wert >= oben else None
    ab_unten = unten - wert if unten is not None and wert < unten else None
    if ab_unten is None:
        return "oben"
    if ab_oben is None:
        return "unten"
    return "oben" if ab_oben >= ab_unten else "unten"


def ampel_schaerfe(ampel: Mapping, metric_id: Optional[str], wert: Optional[float]) -> tuple:
    """Wie schlimm ist ein Wert? ``(Stufenrang 0..3, Abstand vom gruenen
    Bereich)`` -- Abstand zur mildesten Grenze der ausloesenden Seite.
    Issue #2792 S1c-4b Fix-Loop 2 (F003): EINE Regel fuer die SMS-Klammer,
    den Ausblick und die Mail-Kachel (``schlimmster_index``)."""
    seite = ampel_seite(ampel, metric_id, wert)
    if seite is None:
        return (0, 0.0)
    grenze = _mildeste_grenze(schwellen_aus_ampel(ampel, metric_id), seite)
    abstand = wert - grenze if seite == "oben" else grenze - wert
    return (_STUFEN_RANG[ampel_stufe(ampel, metric_id, wert)], float(abstand))


def schlimmster_index(werte_zeitlich: Sequence[float], schaerfe: Callable[[float], tuple]) -> int:
    """Index des schlimmsten Werts einer zeitlich sortierten Reihe: hoechste
    Stufe, dann weiter vom gruenen Bereich, dann die frueheste Stunde."""
    return max(range(len(werte_zeitlich)), key=lambda i: (schaerfe(werte_zeitlich[i]), -i))


def gewitter_gelb_oder_schlechter(level: Any) -> bool:
    """Gewitter ab „leicht" (fest gelb, P2) ist gelb oder schlechter."""
    if level is None:
        return False
    from app.thunder_scale import thunder_ordinal
    return thunder_ordinal(ThunderLevel(level)) >= thunder_ordinal(ThunderLevel.LOW)


def vorlage_label_schluessel(template_id: str) -> str:
    """Katalogschluessel des Vorlagen-Labels (EINE Stelle). Der Katalog
    erlaubt keinen Bindestrich, daher ``-`` -> ``_``; die Vorlagen-ID bleibt
    Protokoll-Token. Unbekannte ID -> ``KeyError``."""
    if template_id not in AMPEL_TEMPLATES:
        raise KeyError(template_id)
    return "mail.vorlage." + template_id.replace("-", "_")
