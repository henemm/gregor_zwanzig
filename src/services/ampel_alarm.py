"""Abweichungs-Alarm nach Stufenwechsel der Profil-Ampel (Issue #2793 S2b).

Spec ``docs/specs/modules/feat_2793_s2_alarm_stufenwechsel.md`` §1-§3,
ADR-0106 P4 (D1-D4). EIN Kern fuer Trip und Orts-Vergleich (ADR-0021): die
``DeviationAlertEngine`` ruft ``ampel_changes`` mit den Punkten beider Seiten.

Je Metrik entscheidet die Farbe (Abo-Ampel, ``ampel_stufe``/``thunder_color``)
von Bezugs- und Neuwert gegen ``ampel.metrics.<id>.alarm_ab``:
Verschaerfung (Farbe steigt auf/ueber „Alarm ab"), Sprung (gleiche Farbe im
Alarmbereich, Aenderung zum Schlechteren >= Sprung-Schwelle = Spalte
„standard" der ``_PRESET_TABLE``, D1), Entwarnung (Farbe faellt unter
„Alarm ab", D2). Dringlichkeit aus der Farbe (D3).

Bezugswert ist der zuletzt gemeldete Wert dieses ``metric:segment``
(Melde-Gedaechtnis, wird beim Briefing-Versand geleert), sonst der Anker.
Damit meldet derselbe Stufenwechsel nie zweimal (§2 Dedup), und ein weiterer
Wechsel nennt die zuletzt gemeldete Farbe als „von" (AC-20).

Hysterese (Issue #3556, ADR-0106 Nachtrag D5): der Rang des Neuwerts gilt
relativ zum Bezugsrang mit festem Puffer je Feld (``AmpelFeld.puffer``,
geklammert auf 50 % des Nachbarschwellen-Abstands); gleich gerundete
Von-/Bis-Werte (``get_decimals``) ergeben keine Verschaerfung/Entwarnung.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from app.models import AlertMetric, ChangeSeverity, ThunderLevel, WeatherChange
from utils.timezone import local_dt

RANG = {"green": 0, "yellow": 1, "orange": 2, "red": 3}
_ALARM_AB_RANG = {"yellow": 1, "orange": 2, "red": 3}  # "never" -> kein Rang
_FARBE_ZU_SCHWERE = {
    "yellow": ChangeSeverity.MINOR,
    "orange": ChangeSeverity.MODERATE,
    "red": ChangeSeverity.MAJOR,
}
_SEITEN_SCHLUESSEL = {
    "oben": ("yellow", "orange", "red"),
    "unten": ("yellow_lt", "orange_lt", "red_lt"),
}


def _sprung(metric: AlertMetric) -> float:
    """Sprung-Schwelle = Spalte „standard" der ``_PRESET_TABLE`` (D1)."""
    from services.alert_preset import _COL, _PRESET_TABLE

    row = next(r for r in _PRESET_TABLE if r[0] == metric)
    return float(row[_COL["standard"]])


@dataclass(frozen=True)
class AmpelFeld:
    """Eine alarmfaehige Ampel-Groesse (§1-Tabelle)."""

    catalog_id: str
    field: str
    seite: str                      # "oben" | "unten" | "beide" | "stufe"
    aktivierung: Optional[AlertMetric]
    sprung: Optional[float]
    puffer: float = 0.0             # Issue #3556 D5: Hysterese an der Schwelle


AMPEL_FELDER: tuple[AmpelFeld, ...] = (
    AmpelFeld("temperature", "temp_max_c", "oben", AlertMetric.TEMPERATURE_MAX,
              _sprung(AlertMetric.TEMPERATURE_MAX), 1.0),
    AmpelFeld("temperature", "temp_min_c", "unten", AlertMetric.TEMPERATURE_MIN,
              _sprung(AlertMetric.TEMPERATURE_MIN), 1.0),
    AmpelFeld("wind", "wind_max_kmh", "oben", AlertMetric.WIND_CHANGE,
              _sprung(AlertMetric.WIND_CHANGE), 3.0),
    AmpelFeld("gust", "gust_max_kmh", "oben", AlertMetric.WIND_GUST,
              _sprung(AlertMetric.WIND_GUST), 3.0),
    AmpelFeld("precipitation", "precip_sum_mm", "oben", AlertMetric.PRECIPITATION_SUM,
              _sprung(AlertMetric.PRECIPITATION_SUM), 0.5),
    AmpelFeld("fresh_snow", "snow_new_sum_cm", "oben", AlertMetric.FRESH_SNOW,
              _sprung(AlertMetric.FRESH_SNOW), 1.0),
    AmpelFeld("visibility", "visibility_min_m", "unten", AlertMetric.VISIBILITY, None, 100.0),
    AmpelFeld("uv_index", "uv_index_max", "oben", None, None, 1.0),
    # Issue #3944: Grenzen relativ zur Bezugshoehe des Punkts (``bezug_m``),
    # je nach Vorlage oben (Skitouren) oder unten. Die Schneefallgrenze hat
    # keinen eigenen ``AlertMetric`` (ADR-0019) und teilt den Sprung.
    AmpelFeld("freezing_level", "freezing_level_m", "beide", AlertMetric.FREEZING_LEVEL,
              _sprung(AlertMetric.FREEZING_LEVEL), 50.0),
    AmpelFeld("snowfall_limit", "snowfall_limit_m", "beide", None,
              _sprung(AlertMetric.FREEZING_LEVEL), 50.0),
    # Issue #3945: Grenzen nur bei Skitouren/Wintersport; Sprung = Vorgabe im Katalog.
    AmpelFeld("snow_depth", "snow_depth_cm", "unten", None, 10.0, 2.0),
    AmpelFeld("temperature_night", "temp_night_min_c", "beide", None,
              _sprung(AlertMetric.TEMPERATURE_MIN), 1.0),
    AmpelFeld("thunder", "thunder_level_max", "stufe", AlertMetric.THUNDER_LEVEL, None),
)


def _aktiv(feld: AmpelFeld, display_config, ergaenzen: bool, abgewaehlt: set) -> bool:
    """Aktivierung wie heute (``is_alert_metric_active``). Ohne Wetter-Reiter
    (``display_config is None``) gilt die Vergleichs-Ergaenzung (#1971)."""
    from services.weather_change_detection import is_alert_metric_active

    if display_config is None:
        # Issue #3945: die Nacht gibt es nur am Trip, nie im Orts-Vergleich.
        return ergaenzen and feld.field not in (*abgewaehlt, "temp_night_min_c")
    if feld.field in abgewaehlt:
        return False
    if feld.aktivierung is None:
        return not display_config.metrics or display_config.is_metric_enabled(feld.catalog_id)
    return is_alert_metric_active(feld.aktivierung, display_config)


def alarm_ab_rang(ampel: dict, catalog_id: str) -> Optional[int]:
    """„Alarm ab" einer Groesse als Rang; ``None`` = kein Alarm („Nie" oder
    kein Eintrag). Gilt fuer Farbwechsel und Beginn-Alarme (Issue #3960)."""
    return _ALARM_AB_RANG.get((ampel["metrics"].get(catalog_id) or {}).get("alarm_ab"))


def alarmfaehige_felder(
    ampel: dict, display_config, ergaenzen: bool,
) -> list[tuple[AmpelFeld, int]]:
    """Die Ampel-Felder, die die Engine prueft, mit ihrem „Alarm ab"-Rang:
    ``alarm_ab`` != never in der aufgeloesten Ampel UND aktiv laut
    ``display_config``. EINE Quelle fuer ``ampel_changes`` und das
    Alarmquellen-Gate in ``trip_alert`` (Issue #2794 AC-29)."""
    from services.alert_preset import explicitly_disabled_fields

    abgewaehlt = explicitly_disabled_fields(display_config)
    felder = []
    for feld in AMPEL_FELDER:
        ab = alarm_ab_rang(ampel, feld.catalog_id)
        if ab is not None and _aktiv(feld, display_config, ergaenzen, abgewaehlt):
            felder.append((feld, ab))
    return felder


def schnee_abruf(felder: list[tuple[AmpelFeld, int]]) -> dict:
    """Zusatz-Argument des Alarmabrufs (Issue #3945): die Schneehoehe wird nur
    geholt, wenn ``alarmfaehige_felder`` sie fuer dieses Abo prueft. EINE
    Entscheidung fuer Anker und Pruefung, Trip und Orts-Vergleich."""
    return {"enrich_snow": True} if any(f.field == "snow_depth_cm" for f, _ab in felder) else {}


#: Groessen aus einem eigenen Zusatzabruf, der einzeln ausfallen kann (Issue #3945).
_ANKER_BEHAELT = ("snow_depth_cm", "temp_night_min_c")


def mit_bisherigem_wert(frisch, bisher):
    """Stand fuer den rollierenden Alarm-Anker (Trip-Abschnitt oder Ort): fehlt
    eine ``_ANKER_BEHAELT``-Groesse frisch, bleibt der Wert der bisherigen
    Vergleichsbasis -- sonst waere sie bis zum naechsten Briefing stumm.
    ``frisch`` bleibt unveraendert (geteilter Wetter-Cache)."""
    alt = getattr(bisher, "aggregated", None)
    fehlend = {f: getattr(alt, f, None) for f in _ANKER_BEHAELT
               if getattr(frisch.aggregated, f, None) is None and getattr(alt, f, None) is not None}
    if not fehlend:
        return frisch
    return replace(frisch, aggregated=replace(frisch.aggregated, **fehlend))


def _ordinal(wert) -> float:
    from app.thunder_scale import thunder_ordinal

    return float(thunder_ordinal(wert)) if isinstance(wert, Enum) else float(wert)


def _farbe(ampel: dict, feld: AmpelFeld, wert) -> Optional[str]:
    """Farbe eines Werts auf der Seite des Felds (beidseitige Metriken bekommen
    die Farbe ihrer Seite); ``None`` = keine Aussage."""
    from app.ampel import schwellen_aus_ampel, thunder_color
    from output.metric_format import (
        _THUNDER_JE_ORDINAL, ist_kein_wert, severity_from_thresholds,
    )

    if wert is None or ist_kein_wert(feld.catalog_id, wert):  # ADR-0127
        return None
    if feld.seite == "stufe":
        stufe = wert if isinstance(wert, Enum) else _THUNDER_JE_ORDINAL.get(int(round(wert)))
        return thunder_color(ThunderLevel(stufe), ampel) if stufe is not None else None
    schwellen = schwellen_aus_ampel(ampel, feld.catalog_id)
    seite = {k: v for k, v in schwellen.items() if k in _SEITEN_SCHLUESSEL[feld.seite]}
    return severity_from_thresholds(seite, float(wert))


_FARBE_JE_RANG = {r: f for f, r in RANG.items()}


def _puffer_je_rang(ampel: dict, feld: AmpelFeld) -> dict[int, tuple[float, float]]:
    """Rang -> (Schwelle, wirksamer Puffer) der Seite des Felds (Issue #3556 D5).
    Klammer: Puffer <= 50 % des kleinsten Abstands zu einer Nachbarschwelle,
    damit sich die Puffer benachbarter Stufen nie ueberlappen."""
    from app.ampel import schwellen_aus_ampel

    schwellen = schwellen_aus_ampel(ampel, feld.catalog_id)
    werte = {r: schwellen.get(k) for r, k in enumerate(_SEITEN_SCHLUESSEL[feld.seite], start=1)}
    werte = {r: float(v) for r, v in werte.items() if v is not None}
    out = {}
    for r, s in werte.items():
        abstaende = [abs(s - v) for q, v in werte.items() if q != r]
        grenze = min(abstaende) / 2 if abstaende else feld.puffer
        out[r] = (s, min(feld.puffer, grenze))
    return out


def _rang_hyst(ampel: dict, feld: AmpelFeld, wert: float, rang_ref: int, rang_roh: int) -> int:
    """Rang des Neuwerts relativ zum Bezugsrang (Hysterese, Issue #3556 D5):
    ein hoeherer Rang gilt erst jenseits ``Schwelle + Puffer``, ein bisheriger
    (und jede Zwischenstufe beim Rueckgang) bleibt bis jenseits
    ``Schwelle − Puffer``; „unten" (niedriger = schlimmer)
    gespiegelt. Gewitter (Stufen) und Puffer 0 bleiben beim Rohrang."""
    if feld.seite == "stufe" or feld.puffer <= 0 or rang_roh == rang_ref:
        return rang_roh
    oben = feld.seite == "oben"
    tabelle = _puffer_je_rang(ampel, feld)
    if rang_roh > rang_ref:
        for r in range(rang_roh, rang_ref, -1):
            s, p = tabelle.get(r, (None, 0.0))
            if s is not None and (wert >= s + p if oben else wert <= s - p):
                return r
        return rang_ref
    for r in range(rang_ref, rang_roh, -1):  # Rueckgang: Puffer je Zwischenstufe
        s, p = tabelle.get(r, (None, 0.0))
        if s is not None and (wert >= s - p if oben else wert <= s + p):
            return r
    return rang_roh


def _gleich_gerundet(feld: AmpelFeld, ref: float, neu: float) -> bool:
    """Rundungsnetz (Issue #3556 §4): Von-/Bis-Wert nach ``get_decimals`` gleich."""
    from app.metric_catalog import get_decimals

    d = get_decimals(feld.catalog_id)
    return round(ref, d) == round(neu, d)


def _art(feld: AmpelFeld, ab: int, ref: tuple, neu: tuple) -> Optional[str]:
    (wert_ref, rang_ref), (wert_neu, rang_neu) = ref, neu
    if rang_neu > rang_ref and rang_neu >= ab:
        return "verschaerfung"
    if rang_ref >= ab and rang_neu < ab:
        return "entwarnung"
    if rang_neu == rang_ref >= ab and feld.sprung is not None:
        # #2868: Stufen-Groessen (Seite "stufe") wie "oben": hoeher = schlechter.
        hoeher_schlechter = feld.seite in ("oben", "stufe")
        schlechter = wert_neu - wert_ref if hoeher_schlechter else wert_ref - wert_neu
        if schlechter >= feld.sprung:
            return "sprung"
    return None


def _merker_tag(eintrag: dict, zone) -> Optional[str]:
    """Etappentag (ISO) eines Merkers: ``stage_date``, sonst das Ortsdatum von
    ``reported_at`` (Altbestand, Issue #3952); ``None`` = nicht bestimmbar."""
    if eintrag.get("stage_date"):
        return str(eintrag["stage_date"])
    try:
        return local_dt(datetime.fromisoformat(eintrag["reported_at"]), zone or timezone.utc).date().isoformat()
    except (KeyError, TypeError, ValueError):
        return None


def _bezug(feld: AmpelFeld, alter_wert: dict, segment_id: str, alert_state: dict,
           tag: Optional[str] = None, zone=None):
    """Zuletzt gemeldeter Wert dieses Felds/Abschnitts, sonst der Anker. Mit ``tag``
    (Etappentag des Laufs, Issue #3952) zaehlt nur ein Merker desselben Tages."""
    eintrag = alert_state.get(f"{feld.field}:{segment_id}") or {}
    zuletzt = eintrag.get("last_reported_value")
    if zuletzt is not None and tag is not None and _merker_tag(eintrag, zone) not in (None, tag):
        zuletzt = None
    return alter_wert if zuletzt is None else {s: (zuletzt, None) for s in alter_wert}


def _bewertung(ampel: dict, feld: AmpelFeld, alt: dict, neu: dict) -> Optional[tuple]:
    """``(Bezug, Neu, Seite, Stunde)``, Bezug/Neu je ``(Wert, Rang)``; ``None`` =
    keine Aussage. Seite „beide" (Issue #3944): jede Seite mit eigenem Wert und
    eigener Hysterese; es gilt die schlechtere (Farbe, dann Bezugsfarbe, dann
    Verschlechterung). War der Bezug auf der anderen schaerfer, gilt er von dort."""
    seiten = []
    for s, (neuer_wert, stunde) in neu.items():
        f, alter_wert = replace(feld, seite=s), alt[s][0]
        farbe_ref, farbe_neu = _farbe(ampel, f, alter_wert), _farbe(ampel, f, neuer_wert)
        if farbe_ref is None or farbe_neu is None:
            continue
        ref, wert, rang_ref = _ordinal(alter_wert), _ordinal(neuer_wert), RANG[farbe_ref]
        rang = _rang_hyst(ampel, f, wert, rang_ref, RANG[farbe_neu])
        schlechter = ref - wert if s == "unten" else wert - ref
        seiten.append((rang, rang_ref, schlechter, (ref, rang_ref), (wert, rang), f, stunde))
    if not seiten:
        return None
    bis = max(seiten, key=lambda e: e[:3])
    von = max(seiten, key=lambda e: (e[1], e is bis))
    return von[3], *bis[4:]


def _ereignis(feld, ampel, ab, alter_wert, neuer_wert, segment_id) -> Optional[WeatherChange]:
    bewertung = _bewertung(ampel, feld, alter_wert, neuer_wert)
    if bewertung is None:
        return None
    (ref, rang_ref), (neu, rang_neu), seite, stunde = bewertung
    farbe_ref, farbe_neu = _FARBE_JE_RANG[rang_ref], _FARBE_JE_RANG[rang_neu]
    art = _art(seite, ab, (ref, rang_ref), (neu, rang_neu))
    if art is None:
        return None
    if art != "sprung" and feld.seite != "stufe" and _gleich_gerundet(feld, ref, neu):
        return None
    schwere_farbe = farbe_ref if art == "entwarnung" else farbe_neu
    return WeatherChange(
        metric=feld.field, old_value=ref, new_value=neu, delta=neu - ref,
        threshold=feld.sprung or 0.0, severity=_FARBE_ZU_SCHWERE[schwere_farbe],
        direction="increase" if neu >= ref else "decrease", segment_id=segment_id,
        stufe_von=farbe_ref, stufe_bis=farbe_neu, art=art, occurred_at=stunde,
    )


def ampel_changes(cached, fresh, config, alert_state: dict, ampel: dict) -> list[WeatherChange]:
    """Ampel-Ereignisse aller Punkte (Trip-Segmente bzw. Vergleichs-Orte).
    ``ampel`` ist roh; relative Grenzen gelten je Punkt ab dessen ``bezug_m``
    (Issue #3944), ohne Hoehe melden diese Metriken nichts."""
    from app.ampel import AMPEL_OHNE_STUNDE, ampel_mit_bezug
    from services.weather_change_detection import _peak_occurred_at

    felder = alarmfaehige_felder(ampel, config.display_config, config.supplement_missing_levels)
    fresh_by_id = {p.id: p for p in fresh}
    changes: list[WeatherChange] = []
    for alt in cached:
        neu = fresh_by_id.get(alt.id)
        if neu is None:
            continue
        sid = str(alt.id)
        punkt_ampel = ampel_mit_bezug(ampel, getattr(neu, "bezug_m", None))
        fenster = getattr(neu, "fenster", None)  # auch fuer den Bezug: der Orts-Anker traegt keins
        for feld, ab in felder:
            neuer_wert = _werte(neu, feld, fenster)
            alter_wert = _werte(alt, feld, fenster)
            if neuer_wert is None or alter_wert is None:
                continue
            ch = _ereignis(feld, punkt_ampel, ab, _bezug(feld, alter_wert, sid, alert_state, config.stage_date,
                                         config.zone), neuer_wert, sid)
            if ch is not None:
                if feld.seite != "beide" and feld.catalog_id not in AMPEL_OHNE_STUNDE:
                    ch.occurred_at = _peak_occurred_at(feld.field, _occurred_shim(neu))
                changes.append(ch)
    return changes


def _werte(punkt, feld: AmpelFeld, fenster) -> Optional[dict]:
    """``{Seite: (Wert, Stunde)}`` eines Punkts. Seite „beide" (Issue #3944): oben
    die hoechste, unten die niedrigste Stunde im ``fenster`` in ganzen m (bei
    Gleichstand die frueheste), auch im Gruenen, sonst griffe der Puffer nicht.
    Ohne Stundenreihe wie alle anderen Groessen das Aggregat, ohne Stunde; die
    Nacht (``AMPEL_OHNE_STUNDE``) nimmt fuer beide Seiten ihren einen Wert."""
    from app.ampel import AMPEL_OHNE_STUNDE
    from app.day_window import segment_window_points
    from output.metric_format import ist_kein_wert, messwerte
    from utils.timezone import _as_utc

    aggregat = getattr(punkt.aggregated, feld.field, None)
    if feld.seite != "beide":
        return None if aggregat is None else {feld.seite: (aggregat, None)}
    if feld.catalog_id in AMPEL_OHNE_STUNDE:
        return None if aggregat is None else dict.fromkeys(("oben", "unten"), (aggregat, None))
    reihe = getattr(punkt.timeseries, "data", None) or []
    punkte = segment_window_points(*fenster, reihe) if fenster else reihe
    stunden = [(round(w), _as_utc(ts)) for w, ts in messwerte(feld.catalog_id, punkte)
               if not ist_kein_wert(feld.catalog_id, w)]
    if not stunden and aggregat is not None:
        stunden = [(round(aggregat), None)]
    return {s: wahl(stunden, key=lambda e: e[0])
            for s, wahl in (("oben", max), ("unten", min))} if stunden else None


def _occurred_shim(point):
    from services.deviation_alert_engine import _PointShim

    return _PointShim(point)
