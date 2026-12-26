#!/usr/bin/env python3
"""Soll einer Mail aus der gespeicherten Konfiguration (Issue #3047, Spec §6).

Leitet aus dem ROHEN gespeicherten JSON (Trip wie die Go-API es liefert bzw.
Orte-Preset) ab, welche Spalten/Zeilen die zugestellte Mail in welcher Folge
tragen muss: Auswahl, Reihenfolge, Darstellung je Liste, Ein/Aus,
Ortsreihenfolge, Zusatzbloecke. Gelesen werden nur die rohe Datei und das
statische Register (``col_label``/``label`` aus ``app.metric_catalog``, die
Compare-Katalogtabelle, die festen Alias-/Ausschlussmengen) -- NIE ein
``resolve_*`` des Produkts (sonst prueft der Validator das Produkt gegen sich
selbst, Spiegel-Test-Verbot CLAUDE.md).

Die Regeln sind das dokumentierte Produktverhalten:

* Trip-Tabellen: E-Mail-Liste der Kaskade (``channel_layouts_per_report`` >
  ``channel_layouts`` > ``metrics``), Kanal-Ebenen gegen die Grundauswahl
  geschnitten (ADR-0050), sortiert nach ``bucket`` dann ``order`` (#1575).
  Altbestand ohne ``bucket``/``order``: Array-Folge (Annahme, nicht Gegenstand).
  Totalschnitt (nicht leere Kanal-Liste ganz ausserhalb der Grundauswahl) ->
  volle Grundauswahl (AC-10, wie ``_clip_to_global_maximum``); eine bewusst
  leere bzw. ganz ausgeschaltete Liste bleibt leer.
* Trip-Altbestand Fall A (#1394, #3068): ``metrics`` fehlt oder ist ``[]``
  -> Grundauswahl = Register-Standardsatz (``trip_default_rank``, Register-
  Folge, ohne Ableitungen), wie der Loader ihn liest. Bewusst leer (Eintraege
  vorhanden, alle ``enabled: false``): Stundentabellen ohne Metrikspalten,
  der Ausblick entfaellt (Konzept "alle Zeilen abgewaehlt").
  #3273 (Loader-Regel #3122 B2b): Trip-Huelle (``stages``/``id``), deren
  ``display_config`` fehlt oder nur ``placements`` traegt -> Grundauswahl aus
  ``weather_config`` (Altnamen, ``_ALTNAMEN``), sonst Profil-Vorlage
  (``_PROFIL_GRUNDAUSWAHL``, Rueckfall ``allgemein``), Register-Folge;
  ``placements`` bleibt. ``display_config: null`` bzw. weitere Schluessel:
  Register-Standard wie oben; nackte ``display_config`` unveraendert.
* Ausblick: Drei-Werte-Semantik (ADR-0037/0055): ``[]`` = Block aus, nie
  eingestellt = GANZE Grundauswahl in der eingestellten Reihenfolge (AC-4,
  nicht Katalogfolge), sonst Schnitt mit der Grundauswahl, leerer Schnitt =
  Rueckfall auf die volle Grundauswahl (#1848 A3). Orte ohne Grundauswahl
  (``active_metrics`` fehlt) zeigen die sieben festen Spalten, im HTML wie im
  Klartext (AC-21).
* Orte: Vergleichstabelle = ``channel_layouts.email`` (Folge, ``enabled``,
  #3039) vor ``channel_active_metrics.email``, je geschnitten mit
  ``active_metrics`` (#1703 S8), Stundenverlauf = ``hourly_metrics``
  geschnitten mit der Grundauswahl (``_orte_stunden``, Konzept §5.8),
  ``active_metrics: []`` = bewusst leer (keine Metrikzeilen, Stundenverlauf
  und Ausblick entfallen, #3047 N2), Einfach-Zeilen laut
  ``channel_layouts.email`` (``uebersicht_einfach``, N4),
  Ortsfolge = ``location_ids`` (#1359), Namen aus ``--orte``/Huelle, sonst
  ``orte_unpruefbar`` (nie still uebersprungen).
* Darstellung Roh/Einfach je Spalte (Trip, ``formen_*``, Spec §2 Punkt 3).
  #3218: mit Tabelle (``placements``) gilt allein ``rows[].formats`` (erste
  Zeile je Kennung, nur ``raw|simplified`` an einer Stelle mit zwei Formen,
  sonst Katalog-Standard; abgeleitete Groesse ohne Zeile: Eltern-Zeile laut
  ``_DERIVED_METRIC_RULES``) -- Stundentabelle, Vergleichstabelle, Ausblick.
* 3-Tages-Ausblick je Briefing (#3155, Spec B4 AC-12; #4016): OB der Ausblick
  im Morgen- bzw. Abend-Briefing steht, entscheidet eine Handregel nach Spec
  #3122 Nr. 6/7 und #3237 (``ausblick_briefings``): Ausblick-Briefings =
  gespeicherte Marke ``outlook_reports``, sonst Abend, ist nur das
  Morgen-Briefing eingeschaltet Morgen (``ausblick_vorbelegung``); das
  Briefing steht darin und mindestens eine Groesse seiner Grundauswahl gilt
  laut Tabelle am Ausblick (``_tabellen_folge``). Ohne ``rows`` gilt die
  Grundauswahl-Tabelle (``grundauswahl_tabelle``: was heute ohne Einstellung
  erscheint). Eingeschaltete Briefings roh aus dem Dict: Trip nach
  ``slot_aktiv`` (``trip_briefings_an``), Orte nach ``resolve_preset_slots``
  (``orte_briefings_an``). Kein Produktimport (ADR-0127 Nr. 5); die fruehere
  Ausnahme aus Spec #3155 B4 AC-12 (die Regel des Produkts im Pruefer) ist
  abgeloest, den Gleichlauf von Handregel und Produkt bewacht
  ``tests/test_soll_ausblick_gleichlauf.py``. Die Altfelder
  ``show_outlook``/``multi_day_trend_reports`` wirken nicht. Gegenstand der
  Pruefung bleibt die zugestellte Mail (Block da/nicht da, Blockname).

``None`` an einer Liste heisst "keine Aussage", der Validator prueft sie dann
nicht.
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from html import unescape
from pathlib import Path

_SRC = Path(__file__).resolve().parents[2] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))
_HOOKS = Path(__file__).resolve().parent
if str(_HOOKS) not in sys.path:
    sys.path.insert(0, str(_HOOKS))

from app.loader import _DERIVED_METRIC_RULES  # noqa: E402
# Metrik-Fakten von Hand im Pruefer (#4015, ADR-0127 Nr. 5, kein Produktimport;
# Drift-Waechter tests/test_soll_register_drift.py).
import _soll_register as _sr  # noqa: E402
from _soll_register import standard_form, zwei_formen_stellen  # noqa: E402
# SMS-Kuerzel-Register von Hand im Pruefer (ADR-0127, kein Produktimport;
# Drift-Waechter tests/test_kanal_parser_register_drift.py).
from _kanal_parser import (  # noqa: E402
    SMS_KUERZEL_EINZELN, SMS_KUERZEL_MEHRFACH,
    TELEGRAM_KUERZEL, TELEGRAM_STANDARD_EINFACH, TELEGRAM_TABELLEN_SPALTEN,
    TELEGRAM_ZWEI_FORMEN,
)
from i18n import t  # noqa: E402

_METRICS = tuple(_sr.METRIK_JE_ID.values())
aggregation_label = _sr.auswertung_wort
HOURLY_MERGE_ONLY_METRIC_IDS = _sr.STUNDEN_NUR_VERSCHMELZEN
_PRIMARY_SLOTS, METRIC_PRIORITY = _sr.PRIMAER_PLAETZE, _sr.METRIK_PRIORITAET
COMPARE_METRIC_CATALOG = _sr.VERGLEICH_KATALOG
_PILL_CATALOG_ORDER = _sr.PILLEN_FOLGE
AMPEL_TEMPLATES, DEFAULT_TEMPLATE = _sr.AMPEL_VORLAGEN, _sr.STANDARD_VORLAGE

#: Gesperrte Stellen von Hand im Pruefer (#3819, T6, ADR-0127 Nr. 5): kein
#: Produktimport, damit eine Katalogaenderung den Soll nicht mitzieht.
#: Fenstergroessen (Nacht, Tagestief/-hoch): keine Spalte in der Stundentabelle
#: der Trip-Mail.
FENSTER_GROESSEN = frozenset({
    "temperature_night", "wind_chill_night",
    "temperature_day_low", "temperature_day_high",
    "wind_chill_day_low", "wind_chill_day_high",
})
#: Ohne Stundenwert im Orte-Stundenverlauf: Fenstergroessen und Sonnenstunden.
OHNE_STUNDENWERT = FENSTER_GROESSEN | {"sunshine"}

_REG = {m.id: m for m in _METRICS}
_BUCKET_RANG = {"primary": 0, "secondary": 1}
_REPORTS = ("morning", "evening")
#: Die sieben festen Ausblick-Spalten (Orte-Altbestand), Temperatur als Spanne
#: (Handregister, #4016).
_FEST = _sr.AUSBLICK_FEST
#: Trip-Anlege-Standard des Registers (``trip_default_rank``) in Register-Folge
#: -- Grundauswahl eines Trip-Altbestands Fall A (#1394, #3068).
_TRIP_STANDARD = tuple(m.id for m in sorted(
    (m for m in _METRICS if m.trip_default_rank is not None), key=lambda m: m.trip_default_rank))
#: Zellformen der Darstellung (#3260 S1d): je Stelle genau eine (``soll_form``).
ZAHL, WORT, SYMBOL, AMPEL, KOMPASS = "zahl", "wort", "symbol", "ampel", "kompass"
#: Himmelsrichtungen (8 Punkte, EN und DE), von Hand.
KOMPASS_RICHTUNGEN = ("N", "NE", "NO", "E", "O", "SE", "SO", "S", "SW", "W", "NW")
#: Alle waehlbaren Spaltenkuerzel -- erkennt im Klartext auch eine Spalte zu viel.
#: Das Kompaktformat ist reines ASCII ohne Gradzeichen (``compact._ASCII_MAP``:
#: ``0°Line`` -> ``0Line``); diese Form ist dieselbe Spalte.
_ASCII_KUERZEL = {m.col_label.replace("°", ""): m.col_label for m in _METRICS
                  if m.selectable and "°" in m.col_label}
ALLE_KUERZEL = tuple(dict.fromkeys(
    [m.col_label for m in _METRICS if m.selectable and m.id not in FENSTER_GROESSEN]
    + list(_ASCII_KUERZEL)))


#: Breite des Etappennamen-Felds im Trip-Klartext-Ausblick (``f"{name:<26} "``).
_NAMENSFELD = 26


def _kuerzel_ab(zeile: str, ab: int) -> list[tuple[int, str]]:
    return sorted((m.start(), k) for k in ALLE_KUERZEL
                  for m in re.finditer(r"(?<!\S)" + re.escape(k) + r" (?=\S)", zeile)
                  if m.start() >= ab)


def _namensende(zeile: str, ab: int, namen: tuple | list) -> int:
    """Ende des Etappennamen-Felds ab ``ab`` (Zeilenanfang hinter dem Wochentag).

    Der Renderer kuerzt den Namen nicht (``f"{name:<26} "``, outlook.py): ein
    Name ueber 26 Zeichen schiebt die Werte nach rechts (#3047 F2). Bekannte
    Namen (``stages[].name`` der Konfiguration) werden exakt abgetrennt, der
    laengste passende zuerst. Sonst entscheidet die Zeilenstruktur: die Werte
    stehen als ``<Kuerzel> <Wert>`` mit ZWEI Leerzeichen dazwischen, der Name
    endet mit EINEM Leerzeichen -- die erste Spalte ist das letzte Kuerzel vor
    dem ersten Doppel-Leerzeichen hinter dem Feldende (ein Kuerzel im
    Namensrest liegt immer davor)."""
    feld = ab + _NAMENSFELD
    for name in sorted({n for n in namen if isinstance(n, str) and n}, key=len, reverse=True):
        if zeile.startswith(name + " ", ab):
            return max(feld, ab + len(name))
    doppel = zeile.find("  ", feld)
    erste = [p for p, _k in _kuerzel_ab(zeile[:len(zeile) if doppel < 0 else doppel], feld)]
    return erste[-1] if erste else feld


def ausblick_kuerzel(zeile: str, mit_name: bool = False, namen: tuple | list = ()) -> list[tuple[int, str]]:
    """(Position, Kuerzel) der Spalten einer Ausblick-Zeile in Textfolge.

    #3047 F001: vor den Werten stehen der Wochentag (``f"{weekday:<3} "``, EN
    "Sun" ist kein Spaltenkuerzel "Sun") und im Trip-Klartext das 26 Zeichen
    breite Etappennamen-Feld ("Wind Pass", "Sun Valley"). Beides wird vor der
    Suche abgetrennt, ein ueberlanger Name ueber ``_namensende`` (F2)."""
    tag = re.match(r"\S+ ", zeile)
    ab = tag.end() if tag else 0
    return _kuerzel_ab(zeile, _namensende(zeile, ab, namen) if mit_name else ab)


def ausblick_zellen(zeilen: list[str], mit_name: bool = False, namen: tuple | list = ()) -> list[list]:
    """Ausblick-Zeilen (Klartext/Kompakt) -> je Zeile [(Kuerzel, Wert), ...]."""
    ausblick = []
    for zeile in zeilen:
        treffer = ausblick_kuerzel(zeile, mit_name, namen)
        grenzen = [p for p, _k in treffer] + [len(zeile)]
        ausblick.append([(k, zeile[p + len(k):grenzen[j + 1]].strip().split("  ")[0])
                         for j, (p, k) in enumerate(treffer)])
    return ausblick


# --------------------------------------------------------------------------- #
# Darstellung Roh/Einfach je Zelle (Spec §2 Punkt 3) -- Trip und Orte (#3047 A3c)
# --------------------------------------------------------------------------- #
_TAG_RE = re.compile(r"<[^>]+>")
_AMPELPUNKT_RE = re.compile(r"<span[^>]*border-radius:\s*50%", re.IGNORECASE)
_FORM_NAME = {ZAHL: "Zahl", WORT: "Wortstufe", SYMBOL: "Symbol", AMPEL: "Ampelpunkt",
              KOMPASS: "Kompass"}
#: Leer bzw. ohne Wert ("·" = trocken im Roh-Stundenverlauf): keine Form.
_PLATZHALTER = ("–", "-", "—", "·")


def zelltext(zelle: str, html: bool) -> str:
    """Sichtbarer Text einer Zelle; HTML ohne Tags, Entitaeten aufgeloest (#3047 F1)."""
    return unescape(_TAG_RE.sub("", zelle)).strip() if html else zelle.strip()


def zellform(zelle: str, html: bool) -> str | None:
    """Form einer Zelle (#3260 S1d, von Hand): ``ampel`` (Punkt), ``zahl``
    (Ziffern), ``kompass`` (Himmelsrichtung), ``symbol`` (nur Bildzeichen wie
    ⛅ ☀️), sonst ``wort``; leer bzw. Platzhalter = None."""
    if html and _AMPELPUNKT_RE.search(zelle):
        return AMPEL
    text = zelltext(zelle, html)
    if not text or text in _PLATZHALTER:
        return None
    if re.search(r"\d", text):
        return ZAHL
    if text in KOMPASS_RICHTUNGEN:
        return KOMPASS
    if not any(c.isalpha() for c in text) and any(unicodedata.category(c) == "So" for c in text):
        return SYMBOL
    return WORT


def darstellung_meldungen(was: str, tabellen: list, formen: dict, teil: str, html: bool) -> list[str]:
    """``tabellen``: je Tabelle eine Liste Zeilen aus (Spalte, Zelle). Meldet je
    Tabelle und Spalte die erste Zelle in falscher Form, mit Spaltennamen und
    genau einer Soll-Form; eine benannte Renderer-Ausnahme (``toleriert`` der
    ``FormTabelle``, AC-10) laesst deren Ist-Form zusaetzlich durch."""
    toleriert = getattr(formen, "toleriert", {})
    meldungen = []
    for i, zeilen in enumerate(tabellen):
        gemeldet: set[str] = set()
        for spalte, zelle in (paar for zeile in zeilen for paar in zeile):
            soll = (formen.get(spalte) or {}).get(teil)
            form = zellform(zelle, html)
            if soll is None or form is None or form == soll or spalte in gemeldet \
                    or form == toleriert.get(spalte, {}).get(teil):
                continue
            gemeldet.add(spalte)
            meldungen.append(f"SOLL: Darstellung {was} ({teil}) {i + 1}: Spalte '{spalte}' soll "
                             f"{_FORM_NAME[soll]} zeigen, zeigt {_FORM_NAME[form]} "
                             f"('{zelltext(zelle, html)}')")
    return meldungen


# --------------------------------------------------------------------------- #
# Soll-Form je Metrik, Stelle, Teil und Modus (#3260 S1d) -- von Hand aus
# feat_3122 Teil A Nr. 4 (ADR-0127 Nr. 5: kein Produktimport)
# --------------------------------------------------------------------------- #
_AMPEL_GROESSEN = frozenset({"wind", "gust", "precipitation", "rain_probability"})
_WOLKEN = frozenset({"cloud_total", "cloud_low", "cloud_mid", "cloud_high"})
#: Gewitter: Ampelpunkt (HTML) bzw. Stufenwort (Text) nur an diesen Stellen.
_GEWITTER_STELLEN = ("trip_stunden", "orte_uebersicht")
#: Kompakt-Mail = ein reiner ASCII-Textteil (ADR-0124 Nachtrag 2026-11-24
#: Nr. 6/9, Spec #722 ``_ascii``): ein Bildzeichen gibt es dort nicht, die
#: Einfach-Form der Bewoelkung (feat_3122 Teil A Nr. 4 "Symbol") steht als
#: Wortstufe. Von Hand, keine Renderer-Ausnahme (keine Abweichung).
_KOMPAKT_STELLEN = ("trip_ausblick_kompakt",)

#: AC-10: nachgewiesene Abweichungen des Renderers vom Soll. Das Soll bleibt;
#: die Ausnahme laesst beim Pruefen der Zelle die Ist-Form zu. Nur schrumpfen
#: (``HOECHSTSTAND_AUSNAHMEN`` in tests/tdd/test_validator_genau_eine_form.py).
#: Leer seit #3515 (Gewitter Roh-HTML zeigt jetzt den Ampelpunkt).
RENDERER_AUSNAHMEN: dict[str, dict] = {}


class FormTabelle(dict):
    """Spalte -> {"HTML": Form, "Klartext": Form}; ``toleriert`` traegt die
    benannten Renderer-Ausnahmen je Spalte und Teil (AC-10)."""

    def __init__(self) -> None:
        super().__init__()
        self.toleriert: dict[str, dict[str, str]] = {}


def soll_form(mid: str, stelle: str, einfach: bool) -> dict | None:
    """Genau eine Form je Teil; ``None`` = an dieser Stelle ungeprueft
    (Niederschlagsart, Gewitter ausserhalb ``_GEWITTER_STELLEN``)."""
    if mid == "thunder":
        return {"HTML": AMPEL, "Klartext": WORT} if stelle in _GEWITTER_STELLEN else None
    if mid == "precip_type":
        return None
    if not einfach:
        return {"HTML": ZAHL, "Klartext": ZAHL}
    if mid in _AMPEL_GROESSEN:
        return {"HTML": AMPEL, "Klartext": WORT}
    if mid in _WOLKEN and stelle in _KOMPAKT_STELLEN:
        return {"HTML": WORT, "Klartext": WORT}
    if mid in _WOLKEN or (mid == "sunshine" and stelle == "trip_stunden"):
        return {"HTML": SYMBOL, "Klartext": SYMBOL}
    if mid == "sunshine":
        return {"HTML": WORT, "Klartext": WORT}
    if mid == "wind_direction":
        return {"HTML": KOMPASS, "Klartext": KOMPASS}
    return {"HTML": ZAHL, "Klartext": ZAHL}


def _form_eintragen(tabelle: FormTabelle, spalte: str, mid: str, stelle: str, einfach: bool) -> None:
    """Soll-Form der Spalte (erste gewinnt) samt passender Renderer-Ausnahmen."""
    form = soll_form(mid, stelle, einfach)
    if form is None or spalte in tabelle:
        return
    tabelle[spalte] = form
    modus = "einfach" if einfach else "roh"
    for a in RENDERER_AUSNAHMEN.values():
        if a["stelle"] == stelle and a["metrik"] == mid and a["modus"] in (None, modus):
            tabelle.toleriert.setdefault(spalte, {})[a["teil"]] = a["ist"]


def _waehlbar(mid: object) -> bool:
    return isinstance(mid, str) and mid in _REG and _REG[mid].selectable


def _ausblickfaehig(mid: object) -> bool:
    """Hat eine Tagesauswertung im Compare-Katalog (statische Tabelle)."""
    return _waehlbar(mid) and any(e["metric_id"] == mid for e in COMPARE_METRIC_CATALOG)


def _eintraege(liste: object) -> list[dict]:
    return [{"metric_id": e} if isinstance(e, str) else e
            for e in (liste if isinstance(liste, list) else []) if isinstance(e, (str, dict))]


def _an(eintrag: dict, report: str) -> bool:
    eigen = eintrag.get(f"{report}_enabled")
    return eigen if isinstance(eigen, bool) else bool(eintrag.get("enabled", True))


def _sortiert(eintraege: list[dict]) -> list[dict]:
    return sorted(eintraege, key=lambda e: (_BUCKET_RANG.get(e.get("bucket", "primary"), 2),
                                            e.get("order", 0) or 0))


def _modus(e: dict) -> str:
    modus = e.get("format_mode")
    if modus in (None, "scale", "symbol"):
        return _REG[e["metric_id"]].default_format_mode if e.get("use_friendly_format", True) else "raw"
    return modus


# --------------------------------------------------------------------------- #
# Tabelle ``placements`` (#3218): Form je Stelle aus ``rows[].formats``
# --------------------------------------------------------------------------- #
#: Abgeleitete Groesse -> Eltern-Groesse (statisch, ``_DERIVED_METRIC_RULES``).
_ELTERN = {kind: elter for kind, elter, _agg in _DERIVED_METRIC_RULES}


def _tabellen_zeile(dc: dict, mid: str) -> dict | None:
    """Erste Tabellenzeile mit ``metric_id`` (Duplikate ohne Wirkung)."""
    zeilen = (dc.get("placements") or {}).get("rows") or []
    return next((z for z in zeilen if isinstance(z, dict) and z.get("metric_id") == mid), None)


def _form(dc: dict, mid: str, stelle: str) -> str:
    """``raw|simplified`` laut Tabelle an ``stelle``; nur an Stellen mit zwei
    Formen und nur gueltige Werte, sonst Katalog-Standard. Abgeleitete Groesse
    ohne eigene Zeile: Form der Eltern-Zeile."""
    if stelle not in zwei_formen_stellen(mid):
        return standard_form(mid)
    zeile = _tabellen_zeile(dc, mid)
    if zeile is None and mid in _ELTERN:
        zeile = _tabellen_zeile(dc, _ELTERN[mid])
    formate = (zeile or {}).get("formats")
    wert = formate.get(stelle) if isinstance(formate, dict) else None
    return wert if isinstance(wert, str) and wert in ("raw", "simplified") else standard_form(mid)


def _felder_aus_form(mid: str, form: str) -> dict:
    """Altfelder einer Tabellenform; Einfach ohne Modus ``simplified`` (z. B.
    Windrichtung) -> Katalog-Modus, damit ``_wind_verschmolzen`` greift."""
    if form == "raw":
        return {"format_mode": "raw", "use_friendly_format": False}
    modus = "simplified" if "simplified" in _REG[mid].format_modes else _REG[mid].default_format_mode
    return {"format_mode": modus, "use_friendly_format": True}


def _mit_tabelle(liste: list[dict], dc: dict) -> list[dict]:
    """``formats.email`` der Tabelle (ohne Zeile: Katalog-Standard) ueberlagert
    die Altfelder der E-Mail-Liste (#3218, #3237)."""
    return [{**e, **_felder_aus_form(e["metric_id"], _form(dc, e["metric_id"], "email"))}
            for e in liste]


def _ausblick_formate(dc: dict, ids: list[str] | None) -> object:
    """Ausblick-Formen aus ``formats.outlook`` der Tabelle (#3218, #3237)."""
    if ids is None:
        return None
    return {m: _form(dc, m, "outlook") == "simplified" for m in ids}


# --------------------------------------------------------------------------- #
# Trip
# --------------------------------------------------------------------------- #
def _wind_verschmolzen(liste: list[dict]) -> bool:
    """Windrichtung Einfach neben Wind: keine eigene WDir-Spalte, die Richtung
    steht in der Wind-Zelle (#435, ``_should_merge_wind_dir``)."""
    return any(e["metric_id"] == "wind" for e in liste) and any(
        e["metric_id"] == "wind_direction" and _modus(e) == "scale" for e in liste)


def _trip_stundenspalten(liste: list[dict]) -> list[str]:
    ids = [e["metric_id"] for e in liste]
    merge = _wind_verschmolzen(liste)
    spalten: list[str] = []
    for mid in ids:
        if mid in FENSTER_GROESSEN or (mid == "wind_direction" and merge):
            continue
        if _REG[mid].col_label not in spalten:
            spalten.append(_REG[mid].col_label)
    return spalten


def _formen_stunden(liste: list[dict]) -> dict[str, dict]:
    """Spalte -> genau eine Zellform je Teil (Etappen- und Nachttabelle,
    #3260 S1d, ``soll_form``); Einfach = ``format_mode`` nicht roh. Die
    verschmolzene Windrichtung hat keine eigene Spalte (#435)."""
    formen = FormTabelle()
    for e in liste:
        mid = e["metric_id"]
        if mid in FENSTER_GROESSEN:
            continue
        _form_eintragen(formen, _REG[mid].col_label, mid, "trip_stunden", _modus(e) != "raw")
    return formen


def _formen_ausblick(ids: list[str], einfach: dict, stelle: str) -> dict[str, dict]:
    """Ausblick (``trip_ausblick``/``orte_ausblick``): genau eine Form je Teil;
    Gewitter und Niederschlagsart ungeprueft (``soll_form``)."""
    formen = FormTabelle()
    for m in ids:
        _form_eintragen(formen, _REG[m].col_label, m, stelle, bool(einfach.get(m)))
    return formen


def _ausblick_spalten(ids: list[str] | None, formate: object, stelle: str) -> dict:
    if ids is None:
        temp = _REG["temperature"].col_label
        html = [f"{temp} {aggregation_label(a, 'de')}" for a in ("min", "max")]
        return {"fest": True, "html": html + [_REG[m].col_label for m in _FEST[1:]],
                "klartext": [_REG[m].col_label for m in _FEST], "darstellung": {}, "formen": {}}
    labels = [_REG[m].col_label for m in ids]
    einfach = {m: bool(v) for m, v in (formate or {}).items()} if isinstance(formate, dict) else {}
    spalten = {"fest": False, "html": labels, "klartext": labels,
               "darstellung": {m: "einfach" if einfach.get(m) else "roh" for m in ids},
               "formen": _formen_ausblick(ids, einfach, stelle)}
    if stelle == "trip_ausblick":  # Trip-Kompakt-Mail (ASCII, ``_KOMPAKT_STELLEN``)
        spalten["formen_kompakt"] = _formen_ausblick(ids, einfach, "trip_ausblick_kompakt")
    return spalten


def _altformat_folge(metrics: list) -> list[dict]:
    """#3047 B-L6 (Tech-Lead-Entscheidung Runde 7): Eintraege ohne ``bucket``
    und ``order`` (Altformat: Zeichenkette bzw. Objekt ohne beides) erhalten
    die Register-Prioritaet wie im Loader (``auto_distribute``: die aktiven nach
    ``METRIC_PRIORITY`` absteigend, bei Gleichstand Array-Folge, die ersten
    fuenf ``primary`` 0..4, der Rest ``secondary``); inaktive ``secondary``/0."""
    eintraege = _eintraege(metrics)
    if all("bucket" in e or "order" in e for e in eintraege):
        return eintraege
    aktiv = [e["metric_id"] for e in eintraege if isinstance(e.get("metric_id"), str)
             and e.get("enabled", True)]
    rang = sorted(enumerate(aktiv), key=lambda p: (-METRIC_PRIORITY.get(p[1], 0), p[0]))
    platz = {}
    for i, (_pos, mid) in enumerate(rang):
        platz.setdefault(mid, ("primary", i) if i < _PRIMARY_SLOTS else ("secondary", i - _PRIMARY_SLOTS))
    return [e if ("bucket" in e or "order" in e) else
            {**e, "bucket": platz.get(e.get("metric_id"), ("secondary", 0))[0],
             "order": platz.get(e.get("metric_id"), ("secondary", 0))[1]} for e in eintraege]


#: Von Hand aus WEATHER_TEMPLATES / loader._OLD_METRIC_MAP, Stand #3776;
#: Gleichlauf bewacht test_ac8 (ADR-0127 Nr. 5: Soll von Hand, kein Produktimport).
#: Profil -> Grundauswahl in Register-Folge (summer_trekking -> Vorlage
#: alpen-trekking, #3776); fehlend/unbekannt -> ``allgemein``.
_PROFIL_GRUNDAUSWAHL = {
    "summer_trekking": ("temperature", "temperature_night", "wind_chill", "wind", "gust",
                        "precipitation", "rain_probability", "thunder", "snowfall_limit",
                        "cloud_total", "cloud_low", "visibility", "uv_index", "freezing_level"),
    "allgemein": ("temperature", "temperature_night", "wind", "gust", "precipitation",
                  "rain_probability", "cloud_total", "sunshine"),
    "wandern": ("temperature", "temperature_night", "humidity", "wind", "gust", "precipitation",
                "rain_probability", "cloud_total", "sunshine", "uv_index"),
    "wintersport": ("temperature", "temperature_night", "wind_chill", "wind", "gust",
                    "precipitation", "cloud_total", "visibility", "sunshine", "snow_depth",
                    "fresh_snow"),
}
#: Altname der ``weather_config`` -> Katalog-ID (Aggregation ohne Belang).
_ALTNAMEN = {
    "temp_min_c": "temperature", "temp_max_c": "temperature", "temp_avg_c": "temperature",
    "wind_max_kmh": "wind", "gust_max_kmh": "gust", "precip_sum_mm": "precipitation",
    "cloud_avg_pct": "cloud_total", "humidity_avg_pct": "humidity",
    "thunder_level_max": "thunder", "dewpoint_avg_c": "dewpoint",
    "pressure_avg_hpa": "pressure", "wind_chill_min_c": "wind_chill",
}


def _trip_grundauswahl(trip: dict) -> list[dict]:
    """#3273 (Loader-Regel #3122 B2b, nur Datentabellen): ``weather_config``
    -> eingeschaltete Altnamen ueber ``_ALTNAMEN`` (Register-Folge); sonst
    Vorlage des Profils (fehlend/``null``/unbekannt -> ``allgemein``)."""
    wc = trip.get("weather_config")
    if wc is not None:
        an = {_ALTNAMEN[n] for n in wc.get("enabled_metrics") or [] if n in _ALTNAMEN}
        ids = [m.id for m in _METRICS if m.id in an]
    else:
        profil = (trip.get("aggregation") or {}).get("profile")
        ids = _PROFIL_GRUNDAUSWAHL.get(profil, _PROFIL_GRUNDAUSWAHL["allgemein"])
    return [{"metric_id": m, "enabled": True, "bucket": "primary", "order": i}
            for i, m in enumerate(ids)]


def _trip_display_config(trip: dict) -> dict:
    """Rohe ``display_config``; Fall A (``metrics`` fehlt oder ``[]``) traegt
    den Register-Standardsatz mit ``order``/``bucket`` -- wie der Loader;
    Altformat ohne ``order`` die Register-Prioritaet (B-L6). #3273: Trip-Huelle
    ohne ``display_config`` bzw. nur mit ``placements`` -> ``_trip_grundauswahl``."""
    huelle = "stages" in trip or "id" in trip
    roh = trip.get("display_config")
    nur_tabelle = (isinstance(roh, dict) and set(roh) == {"placements"}
                   and isinstance(roh["placements"], dict))
    if huelle and ("display_config" not in trip or nur_tabelle):
        return {**(roh or {}), "metrics": _trip_grundauswahl(trip)}
    dc = (roh if "display_config" in trip else trip) or {}
    if dc.get("metrics"):
        return {**dc, "metrics": _altformat_folge(dc["metrics"])}
    return {**dc, "metrics": [{"metric_id": m, "enabled": True, "bucket": "primary", "order": i}
                              for i, m in enumerate(_TRIP_STANDARD)]}


# --------------------------------------------------------------------------- #
# 3-Tages-Ausblick je Briefing (#3155, Spec B4 Nr. 1/5/6, AC-12)
# --------------------------------------------------------------------------- #
#: Fruehere Namen des Blocks (vor B4), in keiner Ausgabe mehr erlaubt -- als
#: eigenstaendiger Blocktitel (Klartext-Zeile bzw. Element-Text), Gross/klein
#: egal. "Großwetterlage" und Fliesstext mit "Ausblick" bleiben erlaubt (AC-11).
ALTE_AUSBLICK_NAMEN = {
    "de": ("Nächste Etappen", "Naechste Etappen", "Ausblick", "Ausblick · nächste 3 Tage",
           "Mehrtages-Trend", "3-Tages-Vorschau"),
    "en": ("Next stages", "Outlook", "Outlook · next 3 days", "Multi-day trend", "3-day preview"),
}
_ELEMENT_TEXT = re.compile(r">([^<>]+)<")


def ausblick_name(lang: str, ascii_: bool = False) -> str:
    """Der eine Name des Blocks (``mail.ausblick.name``); Kompakt in ASCII."""
    name = t("mail.ausblick.name", lang)
    return _falten(name) if ascii_ else name


def _titel_kandidaten(text: str, html: bool):
    if html:
        return (unescape(m.group(1)).strip() for m in _ELEMENT_TEXT.finditer(text))
    return (z.strip().strip("━=").strip() for z in text.splitlines())


def alte_ausblick_namen(text: str, lang: str, html: bool) -> list[str]:
    """Fruehere Blocknamen, die ``text`` als eigenen Titel traegt: im Klartext
    eine ganze (ggf. mit ``━━``/``==`` umrahmte) Zeile, im HTML der ganze Text
    eines Elements."""
    alte = {n.casefold() for n in ALTE_AUSBLICK_NAMEN.get(lang, ALTE_AUSBLICK_NAMEN["de"])}
    return list(dict.fromkeys(k for k in _titel_kandidaten(text, html) if k and k.casefold() in alte))


def name_im_text(text: str, name: str, html: bool) -> bool:
    """Steht ``name`` als eigener Blocktitel in ``text`` (Zeile bzw. Element-Text)?"""
    return any(k.casefold() == name.casefold() for k in _titel_kandidaten(text, html))


# Handregeln Ausblick-Briefings und Grundauswahl-Tabelle (#4016, ADR-0127 Nr. 5,
# abgeschrieben aus Spec #3122 Nr. 4/6/7 und #3237; kein Produktimport).
# Gleichlauf mit dem Produkt bewacht tests/test_soll_ausblick_gleichlauf.py.
def _roh_placements(dc: object) -> object:
    return dc.get("placements") if isinstance(dc, dict) else getattr(dc, "placements", None)


def _hat_tabelle(dc: object) -> bool:
    """Spec #3122 Nr. 1 (von Hand): eine gespeicherte Tabelle liegt vor, sobald
    ``placements.rows`` eine Liste ist (auch ``[]``)."""
    roh = _roh_placements(dc)
    return isinstance(roh, dict) and isinstance(roh.get("rows"), list)


def _ausblick_marke(dc: object) -> tuple[str, ...] | None:
    """``placements.outlook_reports`` (Spec #3122 Nr. 1, von Hand): nur bekannte
    Briefings in Folge morning, evening; keine Liste = keine Marke (``None``)."""
    roh = _roh_placements(dc)
    if not isinstance(roh, dict) or not isinstance(roh.get("outlook_reports"), list):
        return None
    return tuple(r for r in _REPORTS if r in roh["outlook_reports"])


def ausblick_vorbelegung(marke: tuple | None, eingeschaltet=None) -> tuple[str, ...]:
    """Spec #3122 Nr. 6 (von Hand): die Ausblick-Briefings -- gespeichert, sonst
    Abend; ist nur das Morgen-Briefing eingeschaltet, Morgen."""
    if marke is not None:
        return tuple(r for r in _REPORTS if r in marke)
    if eingeschaltet is not None and tuple(r for r in _REPORTS if r in eingeschaltet) == ("morning",):
        return ("morning",)
    return ("evening",)


def _mit_ableitungen(eintraege: list[dict]) -> list[dict]:
    """Abgeleitete Groessen ohne eigenen Eintrag hinten angehaengt wie beim
    Laden (``_DERIVED_METRIC_RULES``): nur mit Eltern-Eintrag; an, wenn ein
    Eltern-Eintrag an ist; Platz (``bucket``/``order``) des ersten."""
    neu = list(eintraege)
    for kind, elter in _ELTERN.items():
        eltern = [e for e in eintraege if e.get("metric_id") == elter]
        if eltern and not any(e.get("metric_id") == kind for e in neu):
            neu.append({"metric_id": kind, "enabled": any(e.get("enabled", True) for e in eltern),
                        "bucket": eltern[0].get("bucket", "primary"), "order": eltern[0].get("order", 0)})
    return neu


def _trip_grund(dc: dict, report: str, ableiten: bool = False) -> list[dict]:
    """Grundauswahl-Eintraege eines Trip-Briefings (wie ``trip_soll``): waehlbar,
    fuer ``report`` an, nach ``bucket``/``order``; ``ableiten`` haengt die
    abgeleiteten Groessen an (Tabellen-Grundauswahl)."""
    eintraege = _eintraege(dc.get("metrics"))
    if ableiten:
        eintraege = _mit_ableitungen(eintraege)
    return _sortiert([e for e in eintraege if _waehlbar(e.get("metric_id")) and _an(e, report)])


def _grund_ids(dc: dict, surface: str, report: str) -> list[str]:
    """Katalog-IDs der Grundauswahl eines Briefings: Trip ``_trip_grund``, Orte
    die Paare der Uebersicht (nie eingestellt: Standardzeilen), ohne Doppel."""
    if surface == "trip":
        return list(dict.fromkeys(e["metric_id"] for e in _trip_grund(dc, report)))
    paare = _uebersicht_paare(dc.get("active_metrics"))
    return list(dict.fromkeys(m for m, _a in (orte_standardzeilen() if paare is None else paare)))


def _zeilen_format(e: dict) -> str | None:
    """Format eines Grundauswahl-Eintrags wie beim Laden: ``scale``/``symbol``
    = Altmodus ohne Angabe; sonst ``format_mode``, ohne ihn ``raw`` bei
    ``use_friendly_format: false``."""
    modus = e.get("format_mode")
    if modus in ("scale", "symbol"):
        return None
    if modus is not None:
        return modus
    return None if e.get("use_friendly_format", True) else "raw"


def _heutige_form(surface: str, stelle: str, mid: str, fmt: str | None) -> str:
    """Spec #3122 Nr. 4 (von Hand): Form ohne Tabelle -- Angabe des Eintrags,
    sonst Trip-E-Mail-Ampelgroessen Einfach, sonst Register-Standard; Orte,
    Ausblick und Stundenverlauf Roh."""
    if fmt == "raw":
        return "raw"
    if fmt is not None:
        return "simplified"
    if stelle in ("outlook", "hourly") or surface != "trip":
        return "raw"
    if stelle == "email" and mid in _sr.TRIP_EMAIL_AMPEL:
        return "simplified"
    return standard_form(mid)


def _orte_stunden_vorgabe(ids: list[str], nie_eingestellt: bool) -> set[str]:
    """Stundenverlauf ohne Einstellung (#3047 H1): Grundauswahl geschnitten mit
    den stuendlich waehlbaren Groessen; nie eingestellt bzw. ohne Groesse mit
    eigener Stundenspalte die Vorgabemenge (Handregister)."""
    if nie_eingestellt:
        return set(_sr.STUNDEN_VORGABE)
    if not ids:
        return set()
    waehlbar = [m for m in ids if m in _sr.STUNDEN_WAEHLBAR]
    if not [m for m in waehlbar if m not in HOURLY_MERGE_ONLY_METRIC_IDS]:
        return set(_sr.STUNDEN_VORGABE)
    return set(waehlbar)


def grundauswahl_tabelle(dc: dict, surface: str, *, enabled_reports=None) -> dict:
    """#3237, Spec #3122 Nr. 4/6 (von Hand): die Tabelle eines Abos ohne ``rows``
    -- was heute ohne Einstellung erscheint. Je Groesse der Tabellen-
    Grundauswahl eine Zeile, jede Stelle belegt. Trip (``dc`` wie
    ``_trip_display_config``): Grundauswahl Abend, dahinter nur-morgens; Haken
    ueberall, Ausblick nur fuer Groessen eines Ausblick-Briefings; Form laut
    ``_heutige_form``. Orte: Roh; nie eingestellt Ausblick nur die festen
    Spalten (``_sr.AUSBLICK_FEST``); Stundenverlauf ``_orte_stunden_vorgabe``."""
    reports = ausblick_vorbelegung(_ausblick_marke(dc), enabled_reports)
    formate: dict[str, str | None] = {}
    if surface == "trip":
        stellen = ("email", "telegram", "sms", "outlook")
        je = {r: _trip_grund(dc, r, ableiten=True) for r in ("evening", "morning")}
        ids = list(dict.fromkeys(e["metric_id"] for r in je for e in je[r]))
        haken = {"outlook": {e["metric_id"] for r in reports for e in je[r]}} if reports else {}
        for r in je:
            for e in je[r]:
                formate.setdefault(e["metric_id"], _zeilen_format(e))
    else:
        stellen = _TABELLEN_STELLEN
        ids = _grund_ids(dc, surface, "evening")
        nie = _uebersicht_paare(dc.get("active_metrics")) is None
        haken = {"hourly": _orte_stunden_vorgabe(ids, nie)}
        if nie:
            haken["outlook"] = set(_sr.AUSBLICK_FEST)
    zeilen = []
    for mid in ids:
        zeile = {"metric_id": mid, "places": {s: mid in haken.get(s, (mid,)) for s in stellen}}
        formen = {s: _heutige_form(surface, s, mid, formate.get(mid)) for s in stellen
                  if s in zwei_formen_stellen(mid)}
        if formen:
            zeile["formats"] = formen
        zeilen.append(zeile)
    return {"version": 1, "rows": zeilen, "outlook_reports": list(reports)}


def ausblick_briefings(dc: object, surface: str, *, report_config: object = None,
                       enabled_reports=None) -> dict[str, bool]:
    """Je Briefing (morning/evening): steht der 3-Tages-Ausblick darin?
    Handregel (Spec #3122 Nr. 6/7, #3237, #4016): das Briefing steht in den
    Ausblick-Briefings (``ausblick_vorbelegung``) und mindestens eine Groesse
    seiner Grundauswahl gilt laut Tabelle am Ausblick (``_tabellen_folge``);
    ohne ``rows`` auf der Grundauswahl-Tabelle (``grundauswahl_tabelle``).
    ``report_config`` wirkt nicht mehr; die Ausblick-Altfelder sind seit
    #3277 entfernt."""
    tabelle = dc if _hat_tabelle(dc) else {
        "placements": grundauswahl_tabelle(dc, surface, enabled_reports=enabled_reports)}
    reports = ausblick_vorbelegung(_ausblick_marke(tabelle), enabled_reports)
    return {r: r in reports and bool(_tabellen_folge(tabelle, _grund_ids(dc, surface, r), "outlook", surface))
            for r in _REPORTS}


def trip_briefings_an(report_config: object) -> tuple[str, ...]:
    """Spec #3122 Nr. 6/7 (``slot_aktiv`` von Hand): ohne report_config beide;
    ``enabled: false`` schaltet beide ab; sonst der Einzel-Schalter (nur ein
    echtes ``false`` ist aus), fehlend = an."""
    if not isinstance(report_config, dict):
        return _REPORTS
    if report_config.get("enabled", True) is False:
        return ()
    return tuple(r for r in _REPORTS if report_config.get(f"{r}_enabled") is not False)


def trip_ausblick_briefings(trip: dict) -> tuple[dict[str, bool], bool]:
    """(Ausblick je Briefing, hat Tabelle) eines Trips, roh aus dem Dict (ohne
    Loader): Grundauswahl ``_trip_display_config``, eingeschaltete Briefings
    ``trip_briefings_an``; nur eine display_config (kein Schluessel
    ``display_config``): ohne Angabe eingeschalteter Briefings."""
    dc = _trip_display_config(trip)
    an = None if "display_config" not in trip else trip_briefings_an(trip.get("report_config"))
    return ausblick_briefings(dc, "trip", enabled_reports=an), _hat_tabelle(dc)


def _mit_grundauswahl_tabelle(dc: dict, surface: str) -> dict:
    """#3237 (AC-8): ohne ``rows`` gilt die Grundauswahl-Tabelle
    (``grundauswahl_tabelle``, Haken und Form wie heute ohne Einstellung);
    Altfelder wirken nicht."""
    if _hat_tabelle(dc):
        return dc
    return {**dc, "placements": grundauswahl_tabelle(dc, surface)}


#: Spec #3122 Nr. 5, von Hand: Fenster-Groessen (Tag/Nacht-Zeitfenster) haben
#: keinen Stundenwert und beim Trip keine eigene E-Mail-Spalte.
_FENSTER = frozenset({"temperature_night", "wind_chill_night", "temperature_day_low",
                      "temperature_day_high", "wind_chill_day_low", "wind_chill_day_high"})
#: Ohne Tageswert (kein Ausblick): die Fenster-Groessen und die nicht waehlbaren.
_OHNE_TAGESWERT = _FENSTER | {"cape", "confidence", "temperature_cold"}
#: Nicht waehlbar: Zeilen dazu haben in der Tabelle keine Wirkung (Nr. 1).
_NICHT_WAEHLBAR = frozenset({"cape", "confidence", "temperature_cold"})
_TABELLEN_STELLEN = ("email", "telegram", "sms", "hourly", "outlook")


def _sperre(mid: str, stelle: str, surface: str) -> str | None:
    """Spec #3122 Nr. 5 (von Hand): Grund, wenn ``mid`` an ``stelle`` gesperrt ist."""
    if stelle == "hourly" and (mid in _FENSTER or mid == "sunshine"):
        return "kein_stundenwert"
    if stelle == "email" and surface == "trip" and mid in _FENSTER:
        return "keine_eigene_spalte"
    if stelle == "outlook" and mid in _OHNE_TAGESWERT:
        return "kein_tageswert"
    return None


def _gespeicherte_zeilen(dc: object) -> list[tuple[str, dict]]:
    """Spec #3122 Nr. 1 (von Hand): ``placements.rows`` als (metric_id, places)
    in Listenfolge; erste Zeile je Metrik zaehlt, nur boolesche Haken bekannter
    Stellen. Keine lesbare Zeilenliste = keine Tabelle (leer)."""
    roh = dc.get("placements") if isinstance(dc, dict) else getattr(dc, "placements", None)
    if not isinstance(roh, dict) or not isinstance(roh.get("rows"), list):
        return []
    zeilen: dict[str, dict] = {}
    for z in roh["rows"]:
        mid = z.get("metric_id") if isinstance(z, dict) else None
        if not isinstance(mid, str) or mid in _NICHT_WAEHLBAR or mid in zeilen:
            continue
        p = z.get("places")
        zeilen[mid] = ({s: v for s, v in p.items() if s in _TABELLEN_STELLEN and isinstance(v, bool)}
                       if isinstance(p, dict) else {})
    return list(zeilen.items())


def _tabellen_folge(dc: object, grund_ids: list[str], stelle: str, surface: str) -> list[str]:
    """#3242: Katalog-IDs, die laut Tabelle an ``stelle`` gelten, in Zeilenfolge.

    Statische Zweitregel (ADR-0124, Spec #3122 Nr. 2/3/5), bewusst ohne die
    Aufloesung des Produkts (Spiegel-Verbot): Zeilen der Grundauswahl in
    gespeicherter Folge; abgeleitete Groesse der Grundauswahl ohne eigene Zeile
    direkt hinter der Eltern-Zeile (hinter Geschwistern) mit deren Haken; Rest
    der Grundauswahl hinten, ueberall an. Sperre (``stellen_sperre``) entfernt,
    ausser ``keine_eigene_spalte``; Stundenverlauf/Ausblick nur bei E-Mail
    strikt an; ``places[stelle] is False`` = aus. Tabelle und Sperren von Hand
    nach Spec #3122 Teil A Nr. 1/5 (ADR-0127: kein Produkt-Import)."""
    grund = list(dict.fromkeys(grund_ids))
    zeilen = [(m, p) for m, p in _gespeicherte_zeilen(dc) if m in grund]
    for mid in grund:
        elter = _ELTERN.get(mid) if surface == "trip" else None
        ids = [m for m, _p in zeilen]
        if mid in ids or elter not in ids:
            continue
        idx = ids.index(elter)
        while idx + 1 < len(ids) and _ELTERN.get(ids[idx + 1]) == elter:
            idx += 1
        zeilen.insert(idx + 1, (mid, zeilen[ids.index(elter)][1]))
    zeilen += [(m, {}) for m in grund if m not in {z for z, _p in zeilen}]
    folge = []
    for mid, places in zeilen:
        email_sperre = _sperre(mid, "email", surface)
        email_an = email_sperre is None and places.get("email") is not False
        if stelle == "email":
            an = email_an or email_sperre == "keine_eigene_spalte"
        else:
            an = (email_an and _sperre(mid, stelle, surface) is None
                  and places.get(stelle) is not False)
        if an:
            folge.append(mid)
    return folge


def _orte_paare_aus_folge(folge: list[str], grund: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """#3242: Katalog-ID -> ihre Auswertungen der Grundauswahl (Katalogfolge)."""
    return [(k["metric_id"], k["aggregation"]) for mid in folge for k in COMPARE_METRIC_CATALOG
            if k["metric_id"] == mid and (k["metric_id"], k["aggregation"]) in grund]


def ausblick_im_briefing(soll: dict, briefing: str | None) -> bool:
    """Steht laut Soll ein Ausblick in der Mail des Briefings ``briefing``?
    ``None`` (Typ unbekannt): wie bisher ``ausblick_an`` (irgendein Briefing)."""
    if briefing is None or "ausblick_briefings" not in soll:
        return bool(soll.get("ausblick_an"))
    return bool(soll.get("ausblick_an")) and briefing in soll["ausblick_briefings"]


def orte_briefings_an(preset: dict) -> tuple[str, ...]:
    """Eingeschaltete Briefings eines Orte-Abos (``resolve_preset_slots`` von
    Hand): ohne ``morning_time`` (Alt-Preset) ``schedule == "daily_evening"``
    nur Abend, sonst nur Morgen; sonst ``morning_enabled`` (Vorgabe an) und
    ``evening_enabled`` (Vorgabe aus)."""
    if preset.get("morning_time") is None:
        return ("evening",) if preset.get("schedule") == "daily_evening" else ("morning",)
    return tuple(r for r, vorgabe in (("morning", True), ("evening", False))
                 if bool(preset.get(f"{r}_enabled", vorgabe)))


def orte_ausblick_briefings(preset: dict) -> dict[str, bool]:
    """Ausblick je Briefing eines Orte-Abos; eingeschaltete Briefings ueber
    ``orte_briefings_an`` (wie der Versand, ``resolve_preset_slots``)."""
    return ausblick_briefings(preset.get("display_config") or {}, "compare",
                              enabled_reports=orte_briefings_an(preset))


def _trip_aus_tabelle(dc: dict, grund: list[dict]) -> tuple[list[dict], list[str]]:
    """#3242: (E-Mail-Liste, Ausblick-IDs) allein aus der Tabelle; die Liste
    behaelt die Grundauswahl-Eintraege, die Form setzt ``_mit_tabelle``."""
    grund_ids = [e["metric_id"] for e in grund]
    eintrag: dict[str, dict] = {}
    for e in grund:
        eintrag.setdefault(e["metric_id"], e)
    liste = [eintrag[m] for m in _tabellen_folge(dc, grund_ids, "email", "trip")]
    return _mit_tabelle(liste, dc), _tabellen_folge(dc, grund_ids, "outlook", "trip")


def _bezug_etappen(trip: dict) -> list[float]:
    """#2799 S7b2b: hoechste Wegpunkthoehe je Etappe (Rechnung wie
    ``_compute_stage_stats``: Etappen mit weniger als zwei Wegpunkten ohne Wert)."""
    hoehen = []
    for st in trip.get("stages") or []:
        wps = [w for w in (st.get("waypoints") or []) if isinstance(w, dict)] if isinstance(st, dict) else []
        werte = [w["elevation_m"] for w in wps if isinstance(w.get("elevation_m"), (int, float))]
        if len(wps) >= 2 and werte:
            hoehen.append(max(werte))
    return hoehen


def trip_soll(trip: dict, report: str = "evening") -> dict:
    """Soll eines Trip-Briefings fuer ``report`` (morning/evening)."""
    dc = _mit_grundauswahl_tabelle(_trip_display_config(trip), "trip")
    grund = _sortiert([e for e in _eintraege(dc.get("metrics"))
                       if _waehlbar(e.get("metric_id")) and _an(e, report)])
    rc = trip.get("report_config") or {}
    # #3237: allein die Tabelle; ohne ``rows`` = Grundauswahl-Tabelle (keine
    # Zeile: alles an, Katalog-Standard) -- Altfelder wirken nicht.
    liste, ids = _trip_aus_tabelle(dc, grund)
    # #3155 (AC-12): Ausblick je Briefing aus der EINEN Regel.
    briefings, _tabelle = trip_ausblick_briefings(trip)
    ausblick_an = briefings[report]
    return {
        "kontext": "trip", "report": report,
        # #3047 F2: Etappennamen trennen den Klartext-Ausblick exakt ab.
        "etappen": [s["name"] for s in trip.get("stages") or []
                    if isinstance(s, dict) and isinstance(s.get("name"), str)],
        "stunden": _trip_stundenspalten(liste),
        "darstellung_stunden": {e["metric_id"]: _modus(e) for e in liste},
        "formen_stunden": _formen_stunden(liste),
        # #3047 F004: verschmolzene Windrichtung -> jede Wind-Zelle traegt die Richtung.
        "wind_richtung": _wind_verschmolzen(liste),
        "nacht": bool(dc.get("show_night_block", True)),
        "ausblick_an": ausblick_an,
        # #3155: Kompakt folgt derselben Regel (die Kompakt-Ausnahme von
        # ``show_outlook``, PO-Entscheidung #722, steckt in ihr).
        "ausblick_an_kompakt": ausblick_an,
        # #3155 (AC-12): in welchen Briefings der Ausblick laut Konfiguration steht.
        "ausblick_briefings": tuple(r for r in _REPORTS if briefings[r]),
        "ausblick": None if ids == [] else _ausblick_spalten(ids, _ausblick_formate(dc, ids),
                                                             "trip_ausblick"),
        # #3047 Runde 7 (B-V1): Etappendaten verankern die Zahl der Ausblick-
        # Zeilen (``ausblick_zeilen_trip``) am Datum der Mail.
        "etappen_daten": [s["date"] for s in trip.get("stages") or []
                          if isinstance(s, dict) and isinstance(s.get("date"), str)],
        "email_format": rc.get("email_format", "full"),
        # #3047 N5/F008b: Metriken-Ueberblick nur, wenn eine Groesse der
        # E-Mail-Liste dieses Berichts eine Kachel traegt. Der Renderer
        # kollabiert ``dc.metrics`` vor dem Ueberblick auf die E-Mail-Liste
        # (trip_report.py, ``get_metrics_for_channel``), ``build_metrics_summary_pills``
        # filtert auf die Weisse Liste ``_PILL_CATALOG_ORDER``; ohne Kachel
        # entfaellt die Ueberschrift (html.py/plain.py/compact.py: ``if pills``).
        # Datenabhaengig fehlende Kacheln (keine Werte) sind nicht ableitbar.
        "ueberblick": any(e["metric_id"] in _PILL_CATALOG_ORDER for e in liste),
        # #3047 Runde 7 (B-V2): nur ein ausdrueckliches ``false`` ist "aus";
        # "an" bleibt weich (Kennzahlen/Vortag sind datenabhaengig).
        "zusatz": {k: rc.get(k, True) is not False for k in ("show_stage_stats", "show_yesterday_comparison")},
        # #3047 B-L5: Schalter E4, Kachelfolge, Ampel-Grenzen, Stundenband.
        "warnungen": warnungen_an(trip),
        "ueberblick_folge": ueberblick_folge(liste),
        "ampel": ampel_grenzen(dc),
        # #2799 S7b2b: Bezug der relativen Spalten (nicht zirkulaer aus der Mail).
        "bezug_etappen": _bezug_etappen(trip),
        "stundenband": stundenband(trip),
        "tagesfenster": tagesfenster(rc.get("day_window_start_hour"), rc.get("day_window_end_hour")),
    }


# --------------------------------------------------------------------------- #
# Orte
# --------------------------------------------------------------------------- #
_KATALOG = {e["key"]: e for e in COMPARE_METRIC_CATALOG}


def _uebersicht_paare(auswahl: object) -> list[tuple[str, str]] | None:
    """Gespeicherte Auswahl -> (metric_id, aggregation), reihenfolgetreu, ohne Doppel."""
    if not isinstance(auswahl, list):
        return None
    paare: list[tuple[str, str]] = []
    for e in auswahl:
        eintrag = _KATALOG.get(e) if isinstance(e, str) else next(
            (k for k in COMPARE_METRIC_CATALOG if isinstance(e, dict)
             and k["metric_id"] == e.get("metric_id") and k["aggregation"] == e.get("aggregation")), None)
        if eintrag and _waehlbar(eintrag["metric_id"]):
            paar = (eintrag["metric_id"], eintrag["aggregation"])
            if paar not in paare:
                paare.append(paar)
    return paare


def _uebersicht_labels(paare: list[tuple[str, str]], lang: str) -> list[str]:
    basis = [_REG[m].label(lang) for m, _a in paare]
    return [f"{b} {aggregation_label(a, lang)}" if basis.count(b) > 1 else b
            for b, (_m, a) in zip(basis, paare)]


def _orte_einfach(dc: dict, paare: list[tuple[str, str]] | None, lang: str) -> list[str]:
    """#3047 N4: Zeilen der Vergleichstabelle, die laut ``channel_layouts.email``
    Einfach zeigen (Ampelpunkt/Wort statt Zahl) -- dort ist ein fehlendes
    Zahlformat kein FORMAT-Fehler."""
    if not paare:
        return []
    # #3218/#3237: ``formats.email`` der Tabelle (Altfelder ohne Wirkung).
    einfach = {m for m, _a in paare
               if _form(dc, m, "email") == "simplified" and len(_REG[m].format_modes) > 1}
    return [label for label, (m, _a) in zip(_uebersicht_labels(paare, lang), paare) if m in einfach]


def _stuendlich(mid: object) -> bool:
    return _waehlbar(mid) and mid not in OHNE_STUNDENWERT


def _orte_formen(dc: dict, paare: list[tuple[str, str]] | None, lang: str) -> dict[str, dict]:
    """#3047 Runde 7 (B-V3), #3260 S1d: genau eine Zellform je Zeile der
    Vergleichstabelle (``soll_form``, Stelle ``orte_uebersicht``); Einfach laut
    ``formats.email`` der Tabelle (``_orte_einfach``)."""
    formen = FormTabelle()
    if not paare:
        return formen
    einfach = set(_orte_einfach(dc, paare, lang))
    for label, (m, _a) in zip(_uebersicht_labels(paare, lang), paare):
        _form_eintragen(formen, label, m, "orte_uebersicht", label in einfach)
    return formen


def _orte_stunden_formen(dc: dict, stunden_ids: list[str]) -> dict[str, dict]:
    """#3260 S1d (AC-1/AC-2): genau eine Zellform je Spalte des Orte-
    Stundenverlaufs; Einfach laut ``formats.hourly`` der Tabelle."""
    formen = FormTabelle()
    for m in stunden_ids:
        _form_eintragen(formen, _REG[m].col_label, m, "orte_stunden",
                        _form(dc, m, "hourly") == "simplified")
    return formen


#: Vorgabe-Tagesfenster (``app.day_window.DAY_WINDOW_START_HOUR/END_HOUR``, ADR-0035).
_FENSTER_VORGABE = (4, 19)


def tagesfenster(start: object, ende: object) -> tuple[int, int]:
    """#3047 Runde 7 (B-V5): Tagesfenster nach der dokumentierten Regel
    (ADR-0035): beide Stunden ganzzahlig 0-23 und verschieden, sonst die
    Vorgabe 4-19; ``start > ende`` = Fenster ueber Mitternacht."""
    if type(start) is int and type(ende) is int and 0 <= start <= 23 and 0 <= ende <= 23 and start != ende:
        return start, ende
    return _FENSTER_VORGABE


def im_fenster(stunde: int, fenster: tuple[int, int]) -> bool:
    start, ende = fenster
    return start <= stunde <= ende if start <= ende else (stunde >= start or stunde <= ende)


def ausblick_zeilen_trip(etappen_daten: list[str], maildatum: str | None) -> int | None:
    """#3047 Runde 7 (B-V1): Zahl der Ausblick-Zeilen eines Trip-Briefings =
    folgende Etappen nach der berichteten, hoechstens drei
    (``get_future_stages``, ``future_stages[:3]``). Verankert nur, wenn das
    Mail-Datum (ISO) ein Etappendatum der Konfiguration ist, sonst ``None``."""
    if not maildatum or maildatum not in etappen_daten:
        return None
    return min(3, len({d for d in etappen_daten if d > maildatum}))


def warnungen_an(preset: dict) -> bool:
    """#3047 E4 (PO-Entscheidung Runde 7): Briefing-Schalter
    (``official_alerts_enabled``, nur ``false`` = aus) ODER Alarm-Schalter
    (``official_warnings.enabled``, sonst Altfeld
    ``official_alert_triggers_enabled``) an -> "beides an"; nur beide aus = aus."""
    briefing = preset.get("official_alerts_enabled") is not False
    alarm_neu = preset.get("official_warnings")
    if isinstance(alarm_neu, dict) and "enabled" in alarm_neu:
        alarm = bool(alarm_neu.get("enabled"))
    else:
        alarm = preset.get("official_alert_triggers_enabled") is not False
    return briefing or alarm


# --------------------------------------------------------------------------- #
# Lueckenschluss Runde 7 (#3047 B-L5): Ampel-Grenzen, Kacheln, Warnungen
# --------------------------------------------------------------------------- #
#: Profil -> Vorlage (``app.ampel._PROFIL_ZU_VORLAGE``, Gross-/Kleinschreibung egal).
_PROFIL_VORLAGE = {"summer_trekking": "alpen-trekking"}
_STUFEN = ("green", "yellow", "orange", "red")


def ampel_grenzen(dc: dict, profil: object = None) -> dict[str, dict]:
    """Grenzen je Metrik nach der Rueckfallkette ADR-0106 aus der STATISCHEN
    Vorlagentabelle: ``ampel.template`` > ``preset_name`` > Profil >
    "allgemein"; Abo-Grenzen je Metrik ersetzen die Seite (``null`` = offen)."""
    abo = dc.get("ampel") if isinstance(dc.get("ampel"), dict) else {}
    kandidaten = (abo.get("template"), dc.get("preset_name"),
                  _PROFIL_VORLAGE.get(str(profil or "").lower(), str(profil or "").lower()))
    tid = next((k for k in kandidaten if k in AMPEL_TEMPLATES), DEFAULT_TEMPLATE)
    grenzen = {m: {"upper": dict(e["upper"]), "lower": dict(e["lower"])}
               for m, e in AMPEL_TEMPLATES[tid]["metrics"].items()}
    for mid, e in (abo.get("metrics") or {}).items():
        ziel = grenzen.setdefault(mid, {"upper": {}, "lower": {}})
        for seite in ("upper", "lower"):
            if isinstance(e, dict) and seite in e:
                ziel[seite] = dict(e[seite] or {})
    return grenzen


def ampel_stufe(grenzen: dict, mid: str, wert: float) -> str | None:
    """Stufe wie ``severity_from_thresholds``: oben ``>=``, unten ``<``, die
    schaerfere Seite gewinnt; ohne jede Grenze ``None``."""
    e = grenzen.get(mid) or {}
    oben = {k: v for k, v in (e.get("upper") or {}).items() if v is not None}
    unten = {k: v for k, v in (e.get("lower") or {}).items() if v is not None}
    if not oben and not unten:
        return None
    rang = max([i for i, k in enumerate(_STUFEN) if k in oben and wert >= oben[k]]
               + [i for i, k in enumerate(_STUFEN) if k in unten and wert < unten[k]] + [0])
    return _STUFEN[rang]


def ampel_erlaubt(grenzen: dict, mid: str, text: str) -> set[str] | None:
    """Erlaubte Stufen einer gerundet angezeigten Zahl (halbe letzte Stelle)."""
    zahl = re.search(r"-?\d+(?:\.(\d+))?", text)
    if not zahl:
        return None
    wert, halb = float(zahl.group()), 0.5 * 10 ** -len(zahl.group(1) or "")
    stufen = {ampel_stufe(grenzen, mid, w) for w in (wert - halb, wert, wert + halb - 1e-9)}
    return None if None in stufen else stufen


#: Metriken mit Grenzen relativ zur Etappen- bzw. Ortshoehe (#2799 S7b2d2, #3926).
RELATIVE_METRIKEN = ("freezing_level", "snowfall_limit")

_FALT = str.maketrans({"·": "-", "—": "-", "–": "-", "°": ""})
#: Katalogtexte der Kacheln je Groesse (``helpers._pill_for_metric``).
_KACHEL_SCHLUESSEL = {
    "precipitation": ("regen_ab", "regen_unbekannt", "regen_gesamt", "kein_regen"),
    "rain_probability": ("regenw_ereignis", "regenw_unbekannt", "regenw_max"),
    "thunder": ("gewitter_stufe", "gewitter_unbekannt", "kein_gewitter"),
    "visibility": ("sicht_ereignis", "sicht_min"), "humidity": ("feuchte_ereignis", "feuchte_bereich"),
    "cloud_low": ("tiefe_wolken",), "freezing_level": ("nullgradlinie",),
    "snowfall_limit": ("schneefallgrenze",),
    "dewpoint": ("taupunkt",), "sunshine": ("sonne",),
}


def _falten(text: str) -> str:
    from utils.ascii_fold import fold_ascii

    return fold_ascii(unescape(text).translate(_FALT)).strip()


def kachel_metrik(text: str, lang: str) -> str | None:
    """Groesse einer Kachel am Katalogtext (laengster passender Anfang), in
    HTML, Klartext und ASCII-Kompakt gleich; unbekannte Form -> ``None``."""
    text = _falten(text).lstrip("! ")
    anfaenge = [(_falten(t(f"mail.pille.{k}", lang).split("{")[0]), m)
                for m, ks in _KACHEL_SCHLUESSEL.items() for k in ks]
    anfaenge += [(_falten(_REG[m].label(lang)) + " ", m) for m in ("wind", "gust")]
    anfaenge += [("UV max ", "uv_index"), (_falten(t("mail.pille.gefuehlt", lang)), "wind_chill")]
    treffer = sorted(((a, m) for a, m in anfaenge if a and text.startswith(a)), key=lambda p: -len(p[0]))
    if treffer:
        return treffer[0][1]
    if _falten(t("mail.pille.bewoelkt", lang).split("}")[1].split("{")[0]) in text:
        return "cloud_total"
    return "temperature" if re.search(r"C - Max \d\d:00$", text) else None


def kachel_formfehler(text: str, lang: str) -> str | None:
    """#3926: Form der Kacheln Nullgrad-/Schneefallgrenze: Höhe(n) über dem Meer
    in m, optional die kritische Stunde (``… 2.350–2.800 m · 09:00``). Jede andere
    Form (Abstand zur Etappe, „Max") ist ein Befund; andere Kachel -> ``None``."""
    mid = kachel_metrik(text, lang)
    if mid not in RELATIVE_METRIKEN:
        return None
    anfang = _falten(t(f"mail.pille.{_KACHEL_SCHLUESSEL[mid][0]}", lang).split("{")[0])
    hoehe = r"-?\d+(?:\.\d{3})*"
    if re.fullmatch(rf"{re.escape(anfang)} {hoehe}(?:-{hoehe})? m(?: - \d\d:00)?",
                    _falten(text).lstrip("! ")):
        return None
    return f"Kachel '{text.strip()}' nicht in der Form Höhe über dem Meer in m, optional Uhrzeit"


def ueberblick_folge(liste: list[dict]) -> list[str]:
    """Kachelfolge = Folge der E-Mail-Liste, nur Groessen mit Kachel (#1703 S7)."""
    return list(dict.fromkeys(e["metric_id"] for e in liste if e["metric_id"] in _PILL_CATALOG_ORDER))


def stundenband(trip: dict) -> tuple[int, int] | None:
    """Erlaubte Stunden der Etappentabellen (#3091, ADR-0035-Nachtrag): ab
    Fensterbeginn -- der erste Etappenteil beginnt am Fensterstart, nie an der
    Gehzeit-Startzeit, ein frueherer Etappenstart weitet das Band nicht --
    bis zum spaeteren aus Fensterende und 22; Fenster ueber Mitternacht ->
    keine Grenze."""
    rc = trip.get("report_config") or {}
    start, ende = tagesfenster(rc.get("day_window_start_hour"), rc.get("day_window_end_hour"))
    if start > ende:
        return None
    return start, max(ende, 22)


def orte_standardzeilen() -> list[tuple[str, str]]:
    """Grundauswahl nie eingestellt: alle Zeilen der Vergleichstabelle in
    Standardfolge (Struktur ``CV2_ZEILEN``, ohne Warnzeile; Handregister)."""
    return list(_sr.VERGLEICH_ZEILEN)


def zieltag_versatz(preset: dict) -> set[int]:
    """Zieltag ab Erstellungstag je eingeschaltetem Slot: Morgen 0, Abend +1
    (``compare_slot_scheduler``; Vorgabe Morgen an, Abend aus; Alt-Preset
    ohne ``morning_time``: ``schedule == "daily_evening"`` = Abend)."""
    if preset.get("morning_time") is None:
        return {1} if preset.get("schedule") == "daily_evening" else {0}
    return {v for slot, v, vorgabe in (("morning", 0, True), ("evening", 1, False))
            if bool(preset.get(f"{slot}_enabled", vorgabe))}


#: Zeilen der Vergleichstabelle mit Zell-Toenung, die der Validator prueft (Sicht ungeprueft).
_ORTE_AMPEL = frozenset({"temperature", "wind", "gust", "precipitation", "rain_probability", "uv_index",
                         "snow_depth",  # #2799 S7a3a
                         "wind_chill", "fresh_snow"})  # #3260 S3c


def _orte_aus_tabelle(dc: dict, grundpaare: list[tuple[str, str]] | None) -> tuple:
    """#3242: (Vergleichstabelle-Paare, Ausblick-IDs, Stundenspalten) aus der
    Tabelle; nie eingestellt (kein ``active_metrics``) = Standardzeilen."""
    grund = orte_standardzeilen() if grundpaare is None else grundpaare
    grund_ids = list(dict.fromkeys(m for m, _a in grund))
    paare = _orte_paare_aus_folge(_tabellen_folge(dc, grund_ids, "email", "compare"), grund)
    stunden = [m for m in _tabellen_folge(dc, grund_ids, "hourly", "compare")
               if _stuendlich(m) and m not in HOURLY_MERGE_ONLY_METRIC_IDS]
    return paare, _tabellen_folge(dc, grund_ids, "outlook", "compare"), stunden


def orte_soll(preset: dict, lang: str = "de", ortsnamen: dict | None = None) -> dict:
    """Soll eines Orts-Vergleichs; ``ortsnamen`` (Kennung -> Name) fuer die Ortsfolge."""
    dc = _mit_grundauswahl_tabelle(preset.get("display_config") or {}, "compare")
    grundpaare = _uebersicht_paare(dc.get("active_metrics"))
    # #3237: Tabelle zuerst; ohne ``rows`` die Grundauswahl-Tabelle (keine
    # Zeile: alles an) -- ``channel_layouts``/``channel_active_metrics``/
    # ``outlook_metrics``/``hourly_metrics`` wirken nicht.
    paare, ids, stunden_ids = _orte_aus_tabelle(dc, grundpaare)
    stunden = [_REG[m].col_label for m in stunden_ids]
    an = orte_ausblick_briefings(preset)
    briefings = tuple(r for r in _REPORTS if an[r])
    stunden_an = preset.get("hourly_enabled", True) is not False and stunden != []
    ids_orte = [i for i in preset.get("location_ids") or [] if isinstance(i, str)]
    # #3047 AC-28: Warnzeile nur bei eingeschalteten amtlichen Warnungen
    # (E4-Regel "beides an", ``warnungen_an``).
    warn = [t("vergleich.zeile.amtliche_warnungen", lang)] if warnungen_an(preset) else []
    fenster = tagesfenster(preset.get("day_window_start_hour"), preset.get("day_window_end_hour"))
    # #3047 B-L5: nie eingestellt (kein ``active_metrics``, keine Kanal-Liste)
    # -> alle Zeilen der Vergleichstabelle in Standardfolge, wie die Mail.
    paare = orte_standardzeilen() if paare is None else paare
    labels = _uebersicht_labels(paare, lang)
    return {
        "kontext": "orte",
        # #3122 B5 (F-V1): Nutzerdaten, die der Namens-Check ausblendet.
        "abo_name": preset.get("name") if isinstance(preset.get("name"), str) else "",
        "uebersicht": warn + labels,
        "warnungen": warnungen_an(preset),
        # Zieltag-Versatz je eingeschaltetem Slot (Morgen 0, Abend +1 Tag).
        "zieltag_versatz": zieltag_versatz(preset),
        "ampel": ampel_grenzen(dc, preset.get("profil")),
        "ampel_zeilen": {lab: m for lab, (m, _a) in zip(labels, paare) if m in _ORTE_AMPEL},
        "warnzeile": bool(warn),
        "uebersicht_einfach": _orte_einfach(dc, paare, lang),
        "uebersicht_formen": _orte_formen(dc, paare, lang),
        "tagesfenster": fenster,
        # B-V1: drei Folgetage (``comparison_engine``, 96-h-Abruf); ein Fenster
        # ueber Mitternacht verschiebt den Ausblick um einen Tag -> 2 oder 3.
        "ausblick_zeilen": (2, 3) if fenster[0] > fenster[1] else (3,),
        "stunden_an": stunden_an,
        "stunden": stunden if stunden_an else [],
        "stunden_formen": _orte_stunden_formen(dc, stunden_ids),
        # #3260 S1d2: Spalte des Stundenverlaufs -> Ampel-Groesse (Farbpruefung).
        "stunden_ampel": {_REG[m].col_label: m for m in stunden_ids if m in _ORTE_AMPEL} if stunden_an else {},
        # Wind-Zelle mit Kompass wird nur im Sektor-Modus angehoben (Orte haben
        # keine Fahrtrichtung, ``zeilen_wert_kmh``; Vorlagen kennen nur "gegenwind").
        "wind_hebt": _wind_modus(dc) == "sektoren",
        # #3155 (AC-12): Ausblick je Briefing aus der EINEN Regel;
        # ``ausblick_an`` = in irgendeinem Briefing, der Validator setzt es
        # je Briefing der Mail (``ausblick_im_briefing``).
        "ausblick_briefings": briefings,
        "ausblick_an": bool(briefings),
        "ausblick": None if ids == [] else _ausblick_spalten(ids, _ausblick_formate(dc, ids),
                                                             "orte_ausblick"),
        # #3059: E-Mail-Format der Orte steht in ``display_config`` (wie
        # ``telegram_style``); fehlend oder unbekannt = ausfuehrlich.
        "email_format": orte_email_format(preset),
        # #3342: Vergleich zum Vortag; nur ein ausdrueckliches ``true`` schaltet ein.
        "vortag_an": (preset.get("display_config") or {}).get("show_yesterday_comparison") is True
        if isinstance(preset.get("display_config"), dict) else False,
        **_ortsfolge(ids_orte, ortsnamen),
    }


def _wind_modus(dc: dict) -> object:
    """``display_config.ampel.metrics.wind_direction.modus`` des Abos (#3228)."""
    abo = dc.get("ampel") if isinstance(dc.get("ampel"), dict) else {}
    e = (abo.get("metrics") or {}).get("wind_direction") if isinstance(abo.get("metrics"), dict) else None
    return e.get("modus") if isinstance(e, dict) else None


def orte_email_format(preset: dict) -> str:
    """#3059: ``display_config.email_format`` eines Orte-Presets; nur
    ``"compact"`` schaltet um, alles andere (fehlend, oberste Ebene,
    ``report_config``) ist ``"full"``."""
    dc = preset.get("display_config")
    return "compact" if isinstance(dc, dict) and dc.get("email_format") == "compact" else "full"


def _ortsfolge(ids_orte: list[str], ortsnamen: dict | None) -> dict:
    """Ortsfolge = ``location_ids`` (#1359) als Namen. Ohne aufloesbare Namen
    wird sie NICHT still uebersprungen (Nachpruefung #3047 Punkt 4), sondern
    als ``orte_unpruefbar`` gemeldet. Eine Kennung ohne Ort fehlt auch in der
    Mail (geloeschter Ort, ``order_locations_by_ids``) und faellt heraus."""
    if not ids_orte:
        return {"orte": []}
    if not ortsnamen:
        return {"orte": None, "orte_unpruefbar": (
            "das Preset traegt nur Orts-Kennungen, keine Namen -- --orte <Orts-Verzeichnis "
            "data/users/<id>/locations bzw. JSON von /api/locations> oder Huelle "
            "{\"preset\": ..., \"orte\": {\"<id>\": \"<Name>\"}} angeben")}
    namen = [ortsnamen[i] for i in ids_orte if i in ortsnamen]
    if not namen:
        return {"orte": None, "orte_unpruefbar": (
            f"keine der Kennungen {ids_orte} steht in den Ortsnamen ({sorted(ortsnamen)})")}
    return {"orte": namen}


# --------------------------------------------------------------------------- #
# Einstieg
# --------------------------------------------------------------------------- #
def soll_aus_daten(daten: dict, lang: str = "de", ortsnamen: dict | None = None) -> dict:
    """Erkennt Trip bzw. Orte am Inhalt. Orte duerfen als Huelle
    ``{"preset": {...}, "orte": {"<id>": "<Name>"}}`` kommen (Ortsfolge) oder
    als rohes Preset mit ``ortsnamen`` (aus ``lade_ortsnamen``, ``--orte``)."""
    if not isinstance(daten, dict):  # #3246: Liste/Text/Zahl -> klare Meldung
        raise ValueError(
            "oberste Ebene muss ein Objekt sein, nicht "
            f"{type(daten).__name__} -- erwartet die Huelle "
            "{\"preset\": {...}, \"orte\": {\"<Kennung>\": \"<Name>\"}}, "
            "ein rohes Preset-Objekt oder ein Trip-Objekt")
    if isinstance(daten.get("preset"), dict):
        if daten.get("orte") is not None and not isinstance(daten["orte"], dict):
            raise ValueError(
                "Huelle: 'orte' muss ein Objekt {\"<Kennung>\": \"<Name>\"} sein, nicht "
                f"{type(daten['orte']).__name__} -- erwartet "
                "{\"preset\": {...}, \"orte\": {\"<Kennung>\": \"<Name>\"}}")
        if daten.get("ortshoehen") is not None and not isinstance(daten["ortshoehen"], dict):
            raise ValueError("Huelle: 'ortshoehen' muss ein Objekt {\"<Name>\": <Hoehe>} sein, nicht "
                             f"{type(daten['ortshoehen']).__name__}")
        soll = orte_soll(daten["preset"], lang, {**(daten.get("orte") or {}), **(ortsnamen or {})})
        # #2799 S7b2d2: Ortshoehen je Name (``None`` = unbekannt, Bezug nicht pruefbar)
        return {**soll, "ortshoehen": daten.get("ortshoehen")}
    if "location_ids" in daten or daten.get("kind") == "vergleich":
        return orte_soll(daten, lang, ortsnamen)
    return {"kontext": "trip", "je_report": {r: trip_soll(daten, r) for r in _REPORTS}}


def _orts_quelle(pfad: str | Path) -> list | dict:
    """Orts-Eintraege aus dem Orts-Verzeichnis (``<id>.json`` je Ort) bzw. der
    JSON-Datei (Liste von ``/api/locations`` oder Zuordnung ``{"<id>": "<Name>"}``)."""
    pfad = Path(pfad)
    if pfad.is_dir():
        return [json.loads(f.read_text(encoding="utf-8")) for f in sorted(pfad.glob("*.json"))]
    daten = json.loads(pfad.read_text(encoding="utf-8"))
    return daten if isinstance(daten, (list, dict)) else []


def lade_ortsnamen(pfad: str | Path) -> dict[str, str]:
    """Kennung -> Name aus dem Orts-Verzeichnis des Nutzers
    (``data/users/<id>/locations/<id>.json``), aus der Orts-Liste der API
    (``GET /api/locations``: Liste von Objekten mit ``id``/``name``) oder aus
    einer Zuordnung ``{"<id>": "<Name>"}``."""
    daten = _orts_quelle(pfad)
    if isinstance(daten, dict):
        return dict(daten) if all(isinstance(v, str) for v in daten.values()) else {}
    return {e["id"]: e["name"] for e in daten if isinstance(e, dict)
            and isinstance(e.get("id"), str) and isinstance(e.get("name"), str)}


def lade_ortshoehen(pfad: str | Path) -> dict[str, float]:
    """#2799 S7b2d2: Name -> ``elevation_m`` aus derselben Quelle wie
    ``lade_ortsnamen``; Orte ohne Hoehe (und eine reine Namens-Zuordnung) fehlen."""
    daten = _orts_quelle(pfad)
    return {e["name"]: e["elevation_m"] for e in (daten if isinstance(daten, list) else [])
            if isinstance(e, dict) and isinstance(e.get("name"), str)
            and isinstance(e.get("elevation_m"), (int, float)) and not isinstance(e["elevation_m"], bool)}


def grenzen_mit_hoehe(grenzen: dict, mid: str, hoehe: float) -> dict:
    """Grenzen der relativen Metrik ``mid``: Offset + Etappen- bzw. Ortshoehe (offen bleibt offen)."""
    return {mid: {seite: {k: (None if v is None else v + hoehe) for k, v in (e or {}).items()}
                  for seite, e in (grenzen.get(mid) or {}).items()}}


def lade_soll(pfad: str | Path, lang: str = "de") -> dict:
    return soll_aus_daten(json.loads(Path(pfad).read_text(encoding="utf-8")), lang)


def abweichung(ist: list[str], soll: list[str]) -> str | None:
    """Beschreibung der ersten Abweichung mit Spaltennamen (``None`` = gleich)."""
    ist = [_ASCII_KUERZEL.get(x, x) for x in ist]
    if ist == soll:
        return None
    fehlt = [s for s in soll if s not in ist]
    zuviel = [x for x in ist if x not in soll]
    teile = []
    if fehlt:
        teile.append("Spalte fehlt: " + ", ".join(f"'{s}'" for s in fehlt))
    if zuviel:
        teile.append("Spalte zu viel: " + ", ".join(f"'{x}'" for x in zuviel))
    if not teile:
        i = next(i for i, (a, b) in enumerate(zip(ist, soll)) if a != b)
        teile.append(f"Reihenfolge: an Position {i + 1} steht '{ist[i]}' statt '{soll[i]}'")
    return f"{'; '.join(teile)} (ist {ist}, soll {soll})"


# --------------------------------------------------------------------------- #
# Kurzkanaele SMS / Premium-SMS, Trip (#3571, S1 von Epic #3090)
# --------------------------------------------------------------------------- #
#: Nachtwerte erscheinen nur im Abendbriefing (sms_format.md §2, #1319 D) --
#: ihr Fehlen ist ohne Kenntnis des Berichtstyps kein Verstoss.
_SMS_NUR_ABENDS = frozenset({"N", "FN"})
#: Wintersport-Kuerzel stehen nur mit Wert bzw. ueber der Schwelle (§3.6).
_SMS_NUR_MIT_WERT = frozenset({"SD", "NS24+", "SL"})
#: ``TH+:`` fehlt an der letzten Etappe (kein Folgetag, §3.2).
_SMS_NUR_MIT_FOLGETAG = frozenset({"TH+:"})
#: Temperatur-Paare (Tiefst, Hoechst) -> EIN Bereichs-Token unter dem
#: Hoechstwert-Kuerzel, wenn beide Zeilen gewaehlt sind (§2, #1824). Von
#: Hand, nicht aus dem Renderer importiert.
_SMS_BEREICH = (("temperature_day_low", "temperature_day_high"),
                ("wind_chill_day_low", "wind_chill_day_high"))


def _sms_symbole(mid: str) -> tuple[str, ...]:
    multi = SMS_KUERZEL_MEHRFACH.get(mid)
    if multi:
        return tuple(multi)
    einzeln = SMS_KUERZEL_EINZELN.get(mid)
    return (einzeln,) if einzeln else ()


def sms_soll(trip: dict) -> list[dict]:
    """Soll der Trip-SMS (und damit der Premium-SMS, ADR-0124 Nr. 8) aus dem
    ROHEN ``display_config.placements.rows``: gewaehlte Zeilen (Spalte
    ``sms``) in Tabellenfolge, je Zeile die Kuerzel des statischen Registers.

    Je Eintrag: ``zeilen`` (metric_ids, beim Bereichs-Token zwei),
    ``symbole`` (Liste ``(kuerzel, optional)``), ``bereich`` (bool),
    ``einfach`` (``True``/``False`` fuer Groessen mit SMS-Einfachform, sonst
    ``None``). SMS hat keine Roh/Einfach-Wahl (#3237): Soll ist die
    Standardform des Registers. Zeilen ohne SMS-Kuerzel (z. B. der Stundenwert
    ``temperature``) tragen nichts bei. ``ValueError`` ohne Tabelle."""
    dc = trip.get("display_config") if isinstance(trip, dict) else None
    tabelle = dc.get("placements") if isinstance(dc, dict) else None
    rows = tabelle.get("rows") if isinstance(tabelle, dict) else None
    if not isinstance(rows, list):
        raise ValueError("Konfiguration ohne display_config.placements.rows")
    gewaehlt: list[str] = []
    for zeile in rows:
        if not isinstance(zeile, dict):
            continue
        mid = zeile.get("metric_id")
        places = zeile.get("places")
        if (isinstance(mid, str) and isinstance(places, dict) and places.get("sms")
                and mid not in gewaehlt and _sms_symbole(mid)):
            gewaehlt.append(mid)
    return _sms_einheiten(gewaehlt)


#: Orte-SMS (#3572, sms_format.md §5b): diese Kuerzel entfallen bei Orten immer.
_ORTE_SMS_NIE = frozenset({"N", "FN", "TH+:", "TF"})
#: Orte-Zeilen sind Katalog-Paare (Metrik, Auswertung); Temperatur und gefuehlte
#: Temperatur tragen je Auswertung ein eigenes Kuerzel (``D``/``L``, ``FD``/``FL``).
#: Von Hand (ADR-0127), Quelle sms_format.md §5b.
_ORTE_SMS_PAAR_ID = {("temperature", "max"): "temperature_day_high",
                     ("temperature", "min"): "temperature_day_low",
                     ("wind_chill", "max"): "wind_chill_day_high",
                     ("wind_chill", "min"): "wind_chill_day_low"}
#: Orts-Vergleich "nie eingestellt": Vergleichstabelle der Mail in Registerfolge
#: (sms_format.md §5b, #3047 Runde 7 B-L4), von Hand statt aus dem Renderer.
_ORTE_SMS_NIE_EINGESTELLT = (
    ("temperature", "max"), ("wind", "max"), ("precipitation", "sum"),
    ("rain_probability", "max"), ("thunder", "max"), ("sunshine", "sum"),
    ("cloud_total", "avg"), ("uv_index", "max"), ("visibility", "min"),
    ("snow_depth", "max"), ("fresh_snow", "sum"), ("temperature", "min"), ("gust", "max"),
    ("freezing_level", "min"), ("wind_direction", "avg"), ("wind_chill", "min"),
    ("wind_chill", "max"), ("cloud_low", "avg"), ("cloud_mid", "avg"), ("cloud_high", "avg"),
    ("humidity", "avg"), ("dewpoint", "avg"), ("pressure", "avg"), ("precip_type", "max"),
    ("snowfall_limit", "min"))


def _sms_einheiten(gewaehlt: list[str], orte: bool = False) -> list[dict]:
    """Soll-Einheiten der SMS aus gewaehlten Register-IDs in Folge (Trip und Orte).

    Tiefst- und Hoechstwert-Zeile bilden EIN Bereichs-Token an der Stelle der
    Hoechstwert-Zeile. Orte: ``N``/``FN``/``TH+:``/``TF`` entfallen. Wolken
    stehen in Trip und Orte immer als Zahl (E2 #3260, #3816): die SMS kennt
    keine zweite Form, ``einfach`` ist daher immer ``None``."""
    bereich_tief = {tief: hoch for tief, hoch in _SMS_BEREICH
                    if tief in gewaehlt and hoch in gewaehlt}
    bereich_hoch = {hoch: tief for tief, hoch in bereich_tief.items()}
    soll: list[dict] = []
    for mid in gewaehlt:
        if mid in bereich_tief:
            continue  # steht im Bereichs-Token der Hoechstwert-Zeile
        kuerzel = [s for s in _sms_symbole(mid) if not (orte and s in _ORTE_SMS_NIE)]
        if not kuerzel:
            continue
        symbole = [(s, s in _SMS_NUR_MIT_WERT or (not orte and (
                    s in _SMS_NUR_ABENDS or s in _SMS_NUR_MIT_FOLGETAG))) for s in kuerzel]
        zeilen = [bereich_hoch[mid], mid] if mid in bereich_hoch else [mid]
        soll.append({"zeilen": zeilen, "symbole": symbole,
                     "bereich": mid in bereich_hoch, "einfach": None})
    return soll


def _orte_sms_paare(dc: dict, grund: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """Katalog-Paare der Orte-SMS: Tabellenzeilen der Grundauswahl mit
    ``places.sms is not False`` in gespeicherter Folge, danach die Grundauswahl
    ohne eigene Zeile (ueberall an). Kein Koppeln an den E-Mail-Schalter."""
    grund_ids = list(dict.fromkeys(m for m, _a in grund))
    zeilen = [(m, p) for m, p in _gespeicherte_zeilen(dc) if m in grund_ids]
    folge = [m for m, p in zeilen if p.get("sms") is not False]
    mit_zeile = {m for m, _p in zeilen}
    folge += [m for m in grund_ids if m not in mit_zeile]
    return _orte_paare_aus_folge(folge, grund)


def orte_sms_soll(preset: dict) -> list[dict]:
    """Soll der Orte-SMS (und Orte-Premium-SMS) aus dem ROHEN Preset-JSON (#3572).

    Auswahl und Folge aus ``display_config.placements.rows`` (Spalte ``sms``)
    geschnitten mit der Grundauswahl ``active_metrics``; ohne ``rows`` die
    Grundauswahl; nie eingestellt (kein ``active_metrics``) die Vergleichs-
    tabelle der Mail in Registerfolge. Einheiten im Format von ``sms_soll``."""
    dc = preset.get("display_config") if isinstance(preset, dict) else None
    dc = dc if isinstance(dc, dict) else {}
    grund = _uebersicht_paare(dc.get("active_metrics"))
    if grund is None:
        grund = list(_ORTE_SMS_NIE_EINGESTELLT)
    ids = list(dict.fromkeys(_ORTE_SMS_PAAR_ID.get(p, p[0]) for p in _orte_sms_paare(dc, grund)))
    return _sms_einheiten(ids, orte=True)


# --------------------------------------------------------------------------- #
# Telegram, ausfuehrlicher Stil und Kurzstil, Trip (#3573, S3 von Epic #3090)
# --------------------------------------------------------------------------- #
def telegram_soll(trip: dict) -> dict:
    """Soll des Trip-Telegram-Briefings aus dem ROHEN
    ``display_config.placements.rows`` (Spalte ``telegram``, ``formats.telegram``)
    und dem statischen Register (``_kanal_parser.TELEGRAM_*``), nie ueber einen
    Produkt-Resolver.

    Ergebnis: ``stil`` (``rich`` | ``kurzform`` aus ``report_config``),
    ``zeilen`` (Kurzuebersicht in Tabellenfolge: ``metric_id``, ``label``,
    ``einfach`` -- ``True``/``False`` nur bei Groessen mit zwei Telegram-Formen,
    ohne gespeicherte Wahl der Katalog-Standard), ``tabelle`` (Kuerzel der ersten
    7 Zeilen), ``weitere`` (Zeilen ueber 7), ``verschmolzen`` (Windrichtung mit
    Einfach steckt in der Windzeile und hat weder Zeile noch Spalte),
    ``optional`` (Kuerzel gewaehlter Nachtgroessen, die abends als eigene Zeile
    stehen duerfen). Die Tagesfenster- und Nachtgroessen sind nie Spalte.
    ``ValueError`` ohne Tabelle."""
    dc = trip.get("display_config") if isinstance(trip, dict) else None
    tabelle = dc.get("placements") if isinstance(dc, dict) else None
    rows = tabelle.get("rows") if isinstance(tabelle, dict) else None
    if not isinstance(rows, list):
        raise ValueError("Konfiguration ohne display_config.placements.rows")
    gesehen: set[str] = set()
    zeilen: list[dict] = []
    optional: list[str] = []
    for zeile in rows:
        mid = zeile.get("metric_id") if isinstance(zeile, dict) else None
        if not isinstance(mid, str) or mid in gesehen:
            continue
        gesehen.add(mid)  # erste Zeile je Metrik zaehlt
        places = zeile.get("places")
        if (not isinstance(places, dict) or places.get("telegram") is not True
                or mid not in TELEGRAM_KUERZEL or mid in _NICHT_WAEHLBAR):
            continue
        if mid in _FENSTER:
            if mid in ("temperature_night", "wind_chill_night"):
                optional.append(TELEGRAM_KUERZEL[mid])
            continue
        einfach = None
        if mid in TELEGRAM_ZWEI_FORMEN:
            formate = zeile.get("formats")
            wahl = formate.get("telegram") if isinstance(formate, dict) else None
            einfach = (wahl != "raw") if wahl is not None else mid in TELEGRAM_STANDARD_EINFACH
        zeilen.append({"metric_id": mid, "label": TELEGRAM_KUERZEL[mid], "einfach": einfach})
    ids = [z["metric_id"] for z in zeilen]
    verschmolzen = ("wind" in ids and "wind_direction" in ids
                    and next(z for z in zeilen if z["metric_id"] == "wind_direction")["einfach"])
    if verschmolzen:
        zeilen = [z for z in zeilen if z["metric_id"] != "wind_direction"]
    rc = trip.get("report_config") if isinstance(trip, dict) else None
    stil = "kurzform" if isinstance(rc, dict) and rc.get("telegram_style") == "kurzform" else "rich"
    return {"stil": stil, "zeilen": zeilen, "optional": optional,
            "tabelle": [z["label"] for z in zeilen[:TELEGRAM_TABELLEN_SPALTEN]],
            "weitere": max(0, len(zeilen) - TELEGRAM_TABELLEN_SPALTEN),
            "verschmolzen": bool(verschmolzen)}


# --------------------------------------------------------------------------- #
# Ampelfarbe einer HTML-Zelle (#3047 B-L5) -- Trip und Orte
# --------------------------------------------------------------------------- #
def ampel_farbe(attrs: str, inhalt: str) -> str:
    """Ampelstufe einer HTML-Zelle: Ampelpunkt (Fuellfarbe) vor Zell-Toenung;
    ungetoent = gruen (``_ampel_cell_bg``: gruen bleibt ohne Hintergrund)."""
    _TONE_CSS, _AMPEL_DOT_COLORS = _sr.TOENUNG, _sr.AMPEL_PUNKT
    punkt = re.search(r"border-radius:\s*50%;\s*background:\s*(#[0-9a-fA-F]{6})", inhalt)
    if punkt:
        return next((k for k, (f, _r) in _AMPEL_DOT_COLORS.items() if f.lower() == punkt.group(1).lower()), "?")
    ton = re.search(r"background:\s*(#[0-9a-fA-F]{6})", attrs)
    farbe = ton.group(1).lower() if ton else ""
    return next((k for k, (bg, _fg) in _TONE_CSS.items() if k != "green" and bg.lower() == farbe), "green")


def windrichtung_soll_parsen(text: str, schluessel: str) -> dict:
    """#3232 AC-5: ``--windrichtung`` (JSON-Objekt) frueh pruefen; ``ValueError``
    mit Grund bei ungueltiger Eingabe. ``schluessel``: ``wind_zellen`` (Briefing,
    Segment-ID als Zahl-Text -> Liste der Stufen je Stunde) bzw. ``orte``
    (Vergleich, Ortsname -> [Stufe Windrichtungs-Zeile, Stufe Wind je Stunde])."""
    try:
        soll = json.loads(text)
    except ValueError as exc:
        raise ValueError(f"kein JSON ({exc})") from None
    if not isinstance(soll, dict):
        raise ValueError(f"kein JSON-Objekt, sondern {type(soll).__name__}")
    werte = soll.get(schluessel)
    if not isinstance(werte, dict) or not werte:
        raise ValueError(f"Schluessel '{schluessel}' fehlt oder ist kein nicht-leeres Objekt")
    for k, v in werte.items():
        if schluessel == "wind_zellen":
            if not re.fullmatch(r"[0-9]+", k):  # nicht isdigit: "²" waere Ziffer, int() scheitert
                raise ValueError(f"Segment-ID '{k}' ist nicht numerisch")
            if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
                raise ValueError(f"Segment {k}: Stufen je Stunde sind keine Liste von Texten")
        elif not (isinstance(v, list) and len(v) == 2 and isinstance(v[0], str)
                  and isinstance(v[1], (str, list))):
            raise ValueError(f"Ort '{k}': erwartet [Stufe Windrichtungs-Zeile, Stufe Wind je Stunde]")
    return soll


def zellstufe(zelle: tuple[str, str] | None, punkt_pflicht: bool = False) -> str:
    """#3228: Stufe einer Zelle ``(attrs, inhalt)`` aus Toenung UND Ampelpunkt;
    widersprechen sie sich, beide benannt; ``None`` = Zelle fehlt.
    ``punkt_pflicht`` (#3232, AC-8): Ampel-Modus mit Punkt-Anzeige (Trip-Briefing).
    Dort setzt der Renderer zu jeder Toenung einen Ampelpunkt derselben Stufe
    (``helpers.py``: ``_ampel_dot_css(level) if level else "–"``); fehlt er bei
    einer Toenung ungleich green, lautet die Stufe ``Toenung X/Punkt fehlt``.
    Ohne Pflicht (Vergleichs-Mail, reine Zelltoenung) zaehlt allein die Toenung;
    ein vorhandener Punkt muss ihr trotzdem entsprechen."""
    if zelle is None:
        return "fehlt"
    ton = ampel_farbe(zelle[0], "")
    if re.search(r"border-radius:\s*50%", zelle[1]):  # derselbe Regex wie ampel_farbe
        punkt = ampel_farbe("", zelle[1])
    elif punkt_pflicht and ton != "green":
        return f"Toenung {ton}/Punkt fehlt"
    else:
        punkt = ton
    return ton if ton == punkt else f"Toenung {ton}/Punkt {punkt}"


def ampel_abweichung(grenzen: dict, mid: str, text: str, ist: str) -> str | None:
    """``"<ist> statt <soll>"``, wenn die Farbe nicht zur angezeigten Zahl passt."""
    erlaubt = ampel_erlaubt(grenzen, mid, text)
    if not erlaubt or ist in erlaubt:
        return None
    wert = float(re.search(r"-?\d+(?:\.\d+)?", text).group())
    return f"{ist} statt {ampel_stufe(grenzen, mid, wert)}"


# --------------------------------------------------------------------------- #
# Ampelfarbe je Zelle mit Rohwert (#3260 S1d2) -- Orte-Uebersicht und -Stundenverlauf
# --------------------------------------------------------------------------- #
#: AC-11: benannte Farb-Abweichungen des Renderers (Name -> ``stelle``
#: ``orte_uebersicht|orte_stunden``, ``metrik``, ``issue`` "#N", optional ``ist``
#: = geduldete Ist-Stufe). Das Soll bleibt unveraendert; die Zahl darf nur sinken.
AMPEL_AUSNAHMEN: dict[str, dict] = {}
HOECHSTSTAND_AMPEL_AUSNAHMEN = 0
_NICHT_PRUEFBAR = ("kein Vergleichswert (Ampelpunkt ohne Zahl, kein Rohwert in --ampel-werte) "
                   "-- Farbe nicht pruefbar")


def ampel_werte_parsen(text: str, groessen, zusatz=(), name: str = "Segment",
                       bereich: range | None = None) -> dict:
    """``--ampel-werte`` frueh pruefen (Trip #3237, Orte #3260 S1d2): Groesse ->
    ``<name>``-ID (Zahl-Text, mit ``bereich`` darin; oder ein Schluessel aus
    ``zusatz``) -> Rohwerte (Zahl oder ``null``). ``ValueError`` mit Grund."""
    try:
        werte = json.loads(text)
    except ValueError as exc:
        raise ValueError(f"kein JSON ({exc})") from None
    if not isinstance(werte, dict) or not werte:
        raise ValueError("kein nicht-leeres JSON-Objekt")
    for mid, eintraege in werte.items():
        if mid not in groessen:
            raise ValueError(f"'{mid}' ist keine Ampel-Groesse {list(groessen)}")
        if not isinstance(eintraege, dict) or not eintraege:
            raise ValueError(f"{mid}: erwartet ein Objekt {name}-ID -> Rohwerte je Stunde")
        for sid, liste in eintraege.items():
            if sid not in zusatz and not re.fullmatch(r"[0-9]+", sid):
                raise ValueError(f"{mid}: {name}-ID '{sid}' ist nicht numerisch")
            if sid not in zusatz and bereich is not None and int(sid) not in bereich:
                raise ValueError(f"{mid}: {name}-ID '{sid}' ausserhalb {bereich.start}..{bereich.stop - 1}")
            if not isinstance(liste, list) or not all(
                    x is None or (isinstance(x, (int, float)) and not isinstance(x, bool)) for x in liste):
                raise ValueError(f"{mid} {name} {sid}: Rohwerte sind keine Liste von Zahlen")
    return werte


def _ampel_geduldet(stelle: str, mid: str, ist: str) -> bool:
    """AC-11: Ist-Stufe durch eine benannte Ausnahme (mit Issue) geduldet."""
    return any(a.get("stelle") == stelle and a.get("metrik") == mid and a.get("ist", ist) == ist
               for a in AMPEL_AUSNAHMEN.values())


def ampel_zellbefund(grenzen: dict, mid: str, attrs: str, inhalt: str, roh=None, *,
                     stelle: str, untergrenze: bool = False) -> str | None:
    """Farbbefund einer HTML-Zelle; Vergleichswert: Zahl der Zelle, sonst
    ``roh`` (``--ampel-werte``), sonst "Farbe nicht pruefbar" (nie still).
    Symbol und leer/"–" tragen keinen Messwert. ``untergrenze`` (Wind mit
    Kompass, ``_sev_mit_richtung``): eine hoehere Stufe als verlangt besteht."""
    form = zellform(inhalt, True)
    if form in (None, SYMBOL):
        return None
    ist = ampel_farbe(attrs, inhalt)
    if form == ZAHL:
        text = zelltext(inhalt, True)
        erlaubt, wert = ampel_erlaubt(grenzen, mid, text), float(re.search(r"-?\d+(?:\.\d+)?", text).group())
    elif roh is None:
        return _NICHT_PRUEFBAR
    else:
        wert = float(roh)
        erlaubt = None if ampel_stufe(grenzen, mid, wert) is None else {ampel_stufe(grenzen, mid, wert)}
    if not erlaubt or ist in erlaubt or _ampel_geduldet(stelle, mid, ist):
        return None
    if untergrenze and ist in _STUFEN and _STUFEN.index(ist) >= min(_STUFEN.index(s) for s in erlaubt):
        return None
    return f"{ist} statt {'mindestens ' if untergrenze else ''}{ampel_stufe(grenzen, mid, wert)}"
