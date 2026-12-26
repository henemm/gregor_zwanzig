"""Drift-Waechter: das von Hand gepflegte Metrik-Register der Mail-Pruefer
(``.claude/hooks/_soll_register.py``) gegen das Produkt, Issue #4015
(Teil von #3825, ADR-0127 Nr. 5, Grundsatz T6).

Die Pruefer ``_soll_aus_konfiguration.py`` und ``email_spec_validator.py``
duerfen ihr Soll nicht aus dem Produkt importieren (Fund-Art
VALIDATOR_IMPORT der Ratsche ``test_ein_katalog_eine_verarbeitung_ratsche``),
sonst zieht ein Katalogfehler das Soll mit. Damit die Handtabelle nicht
unbemerkt vom Produkt abweicht, vergleicht dieser Test beide -- echte
Objekte, ohne Mock. Rot heisst: entweder das Produkt ist (bewusst) geaendert
und das Handregister nachzuziehen, oder das Handregister ist falsch.

Struktur des Handregisters (Vertrag fuer ``_soll_register.py``; nur Felder,
die die Pruefer tatsaechlich lesen; keine Import-Anweisung auf ``app.*``,
``output.*``, ``services.*``):

``METRIKEN``: tuple[dict, ...]
    Je Groesse ein dict in Register-Folge (``app.metric_catalog._METRICS``)
    mit den Schluesseln ``id``, ``col_label``, ``selectable``,
    ``trip_default_rank`` (int | None), ``default_format_mode`` und
    ``format_modes`` (tuple[str, ...]).
``bezeichnung(metric_id, lang="de") -> str``
    Voller Anzeigename wie ``MetricDefinition.label(lang)``.
``auswertung_wort(aggregation, lang="de") -> str``
    Beschriftung einer Auswertung wie ``aggregation_label`` (``""`` wenn
    unbekannt).
``ZWEI_FORMEN_STELLEN``: dict[str, frozenset[str]]
    wie ``app.metric_catalog.STELLEN_ZWEI_FORMEN``.
``zwei_formen_stellen(metric_id) -> frozenset`` und
``standard_form(metric_id) -> str``
    verhalten sich wie die gleichnamigen Produktfunktionen.
``STUNDEN_NUR_VERSCHMELZEN``: frozenset[str]
    wie ``compare_hourly_metric_ids.HOURLY_MERGE_ONLY_METRIC_IDS``.
``STUNDEN_WAEHLBAR``: tuple[str, ...]
    wie ``hourly_selectable_metric_ids()`` (in dieser Folge).
``STUNDEN_VORGABE``: tuple[str, ...]
    wie ``compare_hourly_metric_ids.HOURLY_DEFAULT_METRIC_IDS`` (in dieser Folge, #4016).
``AUSBLICK_FEST``: tuple[str, ...]
    wie ``email.helpers.OUTLOOK_FIXED_METRIC_IDS`` (in dieser Folge, #4016).
``TRIP_EMAIL_AMPEL``: frozenset[str]
    wie ``app.metric_catalog.AMPEL_METRIC_IDS`` (#4016).
``PRIMAER_PLAETZE``: int
    wie ``channel_layout._PRIMARY_SLOTS``.
``METRIK_PRIORITAET``: dict[str, int]
    wie ``channel_layout.METRIC_PRIORITY``.
``VERGLEICH_KATALOG``: tuple[dict, ...]
    je Eintrag von ``compare_metric_catalog.COMPARE_METRIC_CATALOG`` ein dict
    mit ``key``, ``metric_id``, ``aggregation`` (Katalogfolge).
``PILLEN_FOLGE``: tuple[str, ...]
    wie ``email.helpers._PILL_CATALOG_ORDER``.
``AMPEL_VORLAGEN``: dict[str, dict]
    je Vorlage aus ``app.ampel_templates.AMPEL_TEMPLATES`` ein dict
    ``{"metrics": {metric_id: {"upper": {...}, "lower": {...}}}}``.
``STANDARD_VORLAGE``: str
    wie ``app.ampel_templates.DEFAULT_TEMPLATE``.
``VERGLEICH_ZEILEN``: tuple[tuple[str, str], ...]
    ``(metric_id, aggregation)`` der Zeilen von
    ``email.compare_html.CV2_ZEILEN`` mit ``metric_id`` (ohne Warnzeile), in
    Tabellenfolge.
``TOENUNG``: dict[str, tuple[str, str]]
    Stufe -> (Hintergrund, Schrift) wie ``email.design_tokens._TONE_CSS``.
``AMPEL_PUNKT``: dict[str, tuple[str, str]]
    Stufe -> (Fuellung, Ring) wie ``email.helpers._AMPEL_DOT_COLORS``.

Dass die Pruefer die Produktimporte nicht mehr haben, belegt die Ratsche
(VALIDATOR_IMPORT-Zahlen in ``tests/unit/ein_katalog_ausnahmen.json``), kein
doppelter Test hier.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
if str(REPO / "src") not in sys.path:
    sys.path.insert(0, str(REPO / "src"))

from app.ampel_templates import AMPEL_TEMPLATES, DEFAULT_TEMPLATE  # noqa: E402
from app.metric_catalog import (  # noqa: E402
    _AGGREGATION_ORDER, _METRICS, AMPEL_METRIC_IDS, STELLEN_ZWEI_FORMEN, aggregation_label,
    standard_form, zwei_formen_stellen,
)
from output.renderers.channel_layout import _PRIMARY_SLOTS, METRIC_PRIORITY  # noqa: E402
from output.renderers.compare_hourly_metric_ids import (  # noqa: E402
    HOURLY_DEFAULT_METRIC_IDS, HOURLY_MERGE_ONLY_METRIC_IDS, hourly_selectable_metric_ids,
)
from output.renderers.compare_metric_catalog import COMPARE_METRIC_CATALOG  # noqa: E402
from output.renderers.email.compare_html import CV2_ZEILEN  # noqa: E402
from output.renderers.email.design_tokens import _TONE_CSS  # noqa: E402
from output.renderers.email.helpers import (  # noqa: E402
    _AMPEL_DOT_COLORS, _PILL_CATALOG_ORDER, OUTLOOK_FIXED_METRIC_IDS,
)

REGISTER = REPO / ".claude" / "hooks" / "_soll_register.py"
_SPRACHEN = ("de", "en")
_METRIK_FELDER = ("id", "col_label", "selectable", "trip_default_rank",
                  "default_format_mode", "format_modes")


def _register():
    spec = importlib.util.spec_from_file_location("_soll_register_drift", REGISTER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _folge_abweichung(hand: list, produkt: list) -> str:
    """Erste abweichende Position zweier Folgen, lesbar."""
    for i, (h, p) in enumerate(zip(hand, produkt)):
        if h != p:
            return f"Position {i}: hand {h!r} != produkt {p!r}"
    return f"Laenge: hand {len(hand)} != produkt {len(produkt)}"


def _dict_abweichung(hand: dict, produkt: dict) -> list[str]:
    """Je abweichendem Schluessel eine Zeile (fehlt, zu viel, anderer Wert)."""
    zeilen = [f"fehlt im Handregister: {k!r}" for k in produkt if k not in hand]
    zeilen += [f"zu viel im Handregister: {k!r}" for k in hand if k not in produkt]
    zeilen += [f"{k!r}: hand {hand[k]!r} != produkt {produkt[k]!r}"
               for k in produkt if k in hand and hand[k] != produkt[k]]
    return zeilen


# --- Metriken ------------------------------------------------------------------


def test_metrik_folge_gleich_register_folge():
    """Register-Folge entscheidet Spaltenfolge und Standardauswahl im Soll."""
    hand = [m["id"] for m in _register().METRIKEN]
    produkt = [m.id for m in _METRICS]
    assert hand == produkt, f"Metrik-Folge weicht ab: {_folge_abweichung(hand, produkt)}"


@pytest.mark.parametrize("feld", _METRIK_FELDER[1:])
def test_metrik_feld_gleich_produkt_je_groesse(feld):
    """Je Groesse jedes gelesene Feld (Kuerzel, waehlbar, Trip-Standard-Rang,
    Standard-Modus, Modi) wie im Produkt; nennt die abweichende Groesse."""
    hand = {m["id"]: (tuple(m[feld]) if feld == "format_modes" else m[feld])
            for m in _register().METRIKEN}
    produkt = {m.id: (tuple(getattr(m, feld)) if feld == "format_modes" else getattr(m, feld))
               for m in _METRICS}
    abw = _dict_abweichung(hand, produkt)
    assert not abw, f"Metrik-Feld {feld!r} weicht ab:\n " + "\n ".join(abw)


def test_metrik_eintraege_tragen_genau_die_gelesenen_felder():
    """Nur Felder, die die Pruefer lesen (Spec #4015 Soll 1)."""
    falsch = {m.get("id"): sorted(set(m) ^ set(_METRIK_FELDER))
              for m in _register().METRIKEN if set(m) != set(_METRIK_FELDER)}
    assert not falsch, f"Metrik-Eintraege mit falschen Feldern: {falsch}"


@pytest.mark.parametrize("lang", _SPRACHEN)
def test_bezeichnung_gleich_produkt_je_groesse(lang):
    reg = _register()
    hand = {m.id: reg.bezeichnung(m.id, lang) for m in _METRICS}
    produkt = {m.id: m.label(lang) for m in _METRICS}
    abw = _dict_abweichung(hand, produkt)
    assert not abw, f"Bezeichnung ({lang}) weicht ab:\n " + "\n ".join(abw)


@pytest.mark.parametrize("lang", _SPRACHEN)
def test_auswertung_wort_gleich_produkt(lang):
    reg = _register()
    werte = list(_AGGREGATION_ORDER) + ["onset", "unbekannt", None]
    hand = {a: reg.auswertung_wort(a, lang) for a in werte}
    produkt = {a: aggregation_label(a, lang) for a in werte}
    abw = _dict_abweichung(hand, produkt)
    assert not abw, f"Auswertungs-Wort ({lang}) weicht ab:\n " + "\n ".join(abw)


def test_zwei_formen_stellen_gleich_produkt():
    hand = {k: frozenset(v) for k, v in _register().ZWEI_FORMEN_STELLEN.items()}
    abw = _dict_abweichung(hand, dict(STELLEN_ZWEI_FORMEN))
    assert not abw, "Stellen mit zwei Formen weichen ab:\n " + "\n ".join(abw)


def test_formfunktionen_verhalten_sich_wie_produkt():
    """``zwei_formen_stellen`` und ``standard_form`` je Groesse, auch fuer
    unbekannte und ungueltige Kennungen."""
    reg = _register()
    ids = [m.id for m in _METRICS] + ["unbekannt"]
    abw = [f"zwei_formen_stellen({mid!r}): hand {reg.zwei_formen_stellen(mid)!r} "
           f"!= produkt {zwei_formen_stellen(mid)!r}"
           for mid in ids + [None, 3] if reg.zwei_formen_stellen(mid) != zwei_formen_stellen(mid)]
    abw += [f"standard_form({mid!r}): hand {reg.standard_form(mid)!r} != produkt {standard_form(mid)!r}"
            for mid in ids if reg.standard_form(mid) != standard_form(mid)]
    assert not abw, "Formfunktionen weichen ab:\n " + "\n ".join(abw)


# --- Stundenverlauf ------------------------------------------------------------


def test_stunden_nur_verschmelzen_gleich_produkt():
    hand = frozenset(_register().STUNDEN_NUR_VERSCHMELZEN)
    assert hand == HOURLY_MERGE_ONLY_METRIC_IDS, (
        f"Merge-Signal-Menge weicht ab: zu viel {sorted(hand - HOURLY_MERGE_ONLY_METRIC_IDS)}, "
        f"fehlt {sorted(HOURLY_MERGE_ONLY_METRIC_IDS - hand)}")


def test_stunden_waehlbar_gleich_produkt_inklusive_folge():
    hand = list(_register().STUNDEN_WAEHLBAR)
    produkt = hourly_selectable_metric_ids()
    assert hand == produkt, f"Stunden-Auswahl weicht ab: {_folge_abweichung(hand, produkt)}"


def test_stunden_vorgabe_gleich_produkt_inklusive_folge():
    """#4016: Vorgabemenge des Orte-Stundenverlaufs ohne Einstellung."""
    hand = list(_register().STUNDEN_VORGABE)
    produkt = list(HOURLY_DEFAULT_METRIC_IDS)
    assert hand == produkt, f"Stunden-Vorgabe weicht ab: {_folge_abweichung(hand, produkt)}"


def test_ausblick_fest_gleich_produkt_inklusive_folge():
    """#4016: feste Ausblick-Spalten eines nie eingestellten Orte-Abos."""
    hand = list(_register().AUSBLICK_FEST)
    produkt = list(OUTLOOK_FIXED_METRIC_IDS)
    assert hand == produkt, f"Feste Ausblick-Spalten weichen ab: {_folge_abweichung(hand, produkt)}"


def test_trip_email_ampel_gleich_produkt():
    """#4016: Groessen, die die Trip-E-Mail ohne Einstellung Einfach zeigt."""
    hand = frozenset(_register().TRIP_EMAIL_AMPEL)
    assert hand == AMPEL_METRIC_IDS, (
        f"Trip-E-Mail-Ampelgroessen weichen ab: zu viel {sorted(hand - AMPEL_METRIC_IDS)}, "
        f"fehlt {sorted(AMPEL_METRIC_IDS - hand)}")


# --- Kanal-Layout (Kachel-Plaetze) ---------------------------------------------


def test_primaer_plaetze_gleich_produkt():
    hand = _register().PRIMAER_PLAETZE
    assert hand == _PRIMARY_SLOTS, f"PRIMAER_PLAETZE: hand {hand!r} != produkt {_PRIMARY_SLOTS!r}"


def test_metrik_prioritaet_gleich_produkt_je_groesse():
    """Prioritaet entscheidet die Platzfolge (absteigend); verglichen wird der
    Wert je Groesse (Schluesselfolge des dicts ist ohne Wirkung)."""
    abw = _dict_abweichung(dict(_register().METRIK_PRIORITAET), dict(METRIC_PRIORITY))
    assert not abw, "Metrik-Prioritaet weicht ab:\n " + "\n ".join(abw)


# --- Orte (Vergleich) ----------------------------------------------------------


def test_vergleich_katalog_gleich_produkt_inklusive_folge():
    """Katalogfolge bestimmt die Paarfolge im Orte-Soll."""
    hand = [(e["key"], e["metric_id"], e["aggregation"]) for e in _register().VERGLEICH_KATALOG]
    produkt = [(e["key"], e["metric_id"], e["aggregation"]) for e in COMPARE_METRIC_CATALOG]
    assert hand == produkt, f"Vergleichs-Katalog weicht ab: {_folge_abweichung(hand, produkt)}"


def test_vergleich_zeilen_gleich_produkt_inklusive_folge():
    """Standardzeilen der Orte-Uebersicht (ohne Warnzeile) in Tabellenfolge."""
    hand = [tuple(z) for z in _register().VERGLEICH_ZEILEN]
    produkt = [(z["metric_id"], z["aggregation"]) for z in CV2_ZEILEN if "metric_id" in z]
    assert hand == produkt, f"Vergleichszeilen weichen ab: {_folge_abweichung(hand, produkt)}"


# --- Trip-Ueberblick (Pillen) --------------------------------------------------


def test_pillen_folge_gleich_produkt_inklusive_folge():
    hand = list(_register().PILLEN_FOLGE)
    produkt = list(_PILL_CATALOG_ORDER)
    assert hand == produkt, f"Pillen-Folge weicht ab: {_folge_abweichung(hand, produkt)}"


# --- Ampel ---------------------------------------------------------------------


def test_standard_vorlage_gleich_produkt():
    hand = _register().STANDARD_VORLAGE
    assert hand == DEFAULT_TEMPLATE, f"STANDARD_VORLAGE: hand {hand!r} != produkt {DEFAULT_TEMPLATE!r}"


def test_ampel_vorlagen_gleich_produkt_je_vorlage_und_metrik():
    """Je Vorlage und Metrik die oberen und unteren Grenzen; nennt
    Vorlage, Metrik und Seite der Abweichung."""
    hand = {tid: {m: {"upper": dict(e["upper"]), "lower": dict(e["lower"])}
                  for m, e in v["metrics"].items()}
            for tid, v in _register().AMPEL_VORLAGEN.items()}
    produkt = {tid: {m: {"upper": dict(e["upper"]), "lower": dict(e["lower"])}
                     for m, e in v["metrics"].items()}
               for tid, v in AMPEL_TEMPLATES.items()}
    abw = [f"Vorlage fehlt im Handregister: {t!r}" for t in produkt if t not in hand]
    abw += [f"Vorlage zu viel im Handregister: {t!r}" for t in hand if t not in produkt]
    for tid in (t for t in produkt if t in hand):
        abw += [f"{tid}/{z}" for z in _dict_abweichung(hand[tid], produkt[tid])]
    assert not abw, "Ampel-Vorlagen weichen ab:\n " + "\n ".join(abw)


def test_toenung_gleich_produkt_je_stufe():
    hand = {k: tuple(v) for k, v in _register().TOENUNG.items()}
    abw = _dict_abweichung(hand, {k: tuple(v) for k, v in _TONE_CSS.items()})
    assert not abw, "Zell-Toenung (_TONE_CSS) weicht ab:\n " + "\n ".join(abw)


def test_ampel_punkt_gleich_produkt_je_stufe():
    hand = {k: tuple(v) for k, v in _register().AMPEL_PUNKT.items()}
    abw = _dict_abweichung(hand, {k: tuple(v) for k, v in _AMPEL_DOT_COLORS.items()})
    assert not abw, "Ampelpunkt-Farben (_AMPEL_DOT_COLORS) weichen ab:\n " + "\n ".join(abw)
