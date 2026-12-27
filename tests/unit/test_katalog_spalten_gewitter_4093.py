"""Spaltenschluessel und Gewitter-Sonderwege der Mails aus dem Katalog (#4093).

SPEC: docs/specs/modules/katalog_spalten_gewitter_4093.md -- AC-1, AC-5.
Teil von #4019 / #3825 (ADR-0127).

Die Soll-Tabellen unten sind VON HAND gefuehrt: abgetippt aus dem Stand VOR
dem Umbau (``email/helpers.py`` OUTLOOK_FIXED_METRIC_IDS, ``email/html.py``
_COL_KEY_TO_METRIC_ID und die beiden Sonderzweige ``thunder``/``wind``,
``email/compare_html.py`` _HOUR_FMT_OVERRIDES/_HOUR_SEV_OVERRIDES,
``compare_hourly_metric_ids.py`` FRONTEND_TO_HOURLY_METRIC_ID/
HOURLY_DEFAULT_METRIC_IDS). Sie werden nie aus dem Produkt gelesen.

Neue Produktnamen werden in der Testfunktion importiert, damit jeder Test fuer
sich rot oder gruen ist (kein Sammel-Importfehler).

Verhaltens-Gleichlauf AC-2..AC-4 decken die Bestandstests ab (siehe Report).
"""
from __future__ import annotations

import json
from pathlib import Path

# --------------------------------------------------------------- Handtabellen

#: 3-Tages-Ausblick ohne Auswahl: feste sechs Groessen, in dieser Folge.
AUSBLICK_GRUNDMENGE = (
    "temperature", "precipitation", "rain_probability", "wind", "gust", "thunder",
)

#: Stunden-Grundauswahl eines nie eingestellten Vergleichs: neun Groessen.
STUNDEN_GRUNDAUSWAHL = (
    "temperature", "wind_chill", "wind", "gust", "precipitation",
    "uv_index", "thunder", "rain_probability", "visibility",
)

#: Historischer Kurzschluessel der Orte-Stundenauswahl -> Katalog-ID.
ALT_SCHLUESSEL = {
    "temp_c": "temperature",
    "wind_chill_c": "wind_chill",
    "wind_kmh": "wind",
    "gust_kmh": "gust",
    "precip_mm": "precipitation",
    "uv_index": "uv_index",
    "thunder_level": "thunder",
    "pop_pct": "rain_probability",
    "visibility_m": "visibility",
    "wind_dir_deg": "wind_direction",
}

#: Spaltenschluessel der Trip-Mail -> Katalog-ID (bisher _COL_KEY_TO_METRIC_ID).
SPALTE_ZU_METRIK = {
    "wind": "wind",
    "gust": "gust",
    "precip": "precipitation",
    "pop": "rain_probability",
    "cape": "cape",
}

#: Zell-Sonderform je Metrik (bisher Sonderzweige ``key == "thunder"`` /
#: ``key == "wind"`` in html.py, ``catalog_id == "thunder"`` in compare_html.py,
#: ``metric_id == "thunder"`` in thunder_branch.py).
ZELL_SONDERFORM = {
    "thunder": "gewitter",
    "wind": "wind_mit_richtung",
}
#: Dieselbe Zuordnung ueber den Spaltenschluessel.
ZELL_SONDERFORM_JE_SPALTE = {
    "thunder": "gewitter",
    "wind": "wind_mit_richtung",
}

#: Zellform der Orte-Stundenspalte (bisher _HOUR_FMT_OVERRIDES: Funktion -> Form).
STUNDEN_FORM = {
    "temperature": "grad",            # _fmt_deg
    "wind_chill": "grad",             # _fmt_deg
    "wind": "kmh",                    # _fmt_kmh
    "gust": "kmh",                    # _fmt_kmh
    "precipitation": "regen",         # _fmt_rain
    "uv_index": "uv",                 # _fmt_uv
    "rain_probability": "prozent",    # _fmt_pop
    "visibility": "sicht",            # _fmt_visibility
    "thunder": "gewitter_enum",       # _fmt_thunder
    "precip_type": "niederschlagsart_enum",  # _fmt_precip_type
}
#: Ampel-Formel der Orte-Stundenspalte (bisher _HOUR_SEV_OVERRIDES).
STUNDEN_STUFEN_FORM = {
    "precipitation": "regen_sicher",  # _sev_rain_safe
    "thunder": "gewitter_enum",       # _sev_thunder
}
#: Funktionsname je Form (fuer den Gleichlauf der gebauten Tabellen).
FORM_FUNKTION = {
    "grad": "_fmt_deg", "kmh": "_fmt_kmh", "regen": "_fmt_rain", "uv": "_fmt_uv",
    "prozent": "_fmt_pop", "sicht": "_fmt_visibility",
    "gewitter_enum": "_fmt_thunder", "niederschlagsart_enum": "_fmt_precip_type",
}
STUFEN_FUNKTION = {"regen_sicher": "_sev_rain_safe", "gewitter_enum": "_sev_thunder"}

FUENF_DATEIEN = (
    "src/output/renderers/email/helpers.py",
    "src/output/renderers/email/html.py",
    "src/output/renderers/email/compare_html.py",
    "src/output/renderers/email/thunder_branch.py",
    "src/output/renderers/compare_hourly_metric_ids.py",
)


def _alle_ids() -> list[str]:
    from app.metric_catalog import get_all_metrics

    return [m.id for m in get_all_metrics()]


# ------------------------------------------------------------------- AC-1


def test_ac1_ausblick_rang_im_katalog_wie_bisherige_grundmenge():
    """GIVEN der Katalog mit dem Feld ``ausblick_rang``
    WHEN alle Metriken mit Rang nach Rang sortiert werden
    THEN ergibt das genau die bisherige feste Ausblick-Menge samt Folge,
    und alle anderen Metriken haben keinen Rang."""
    from app.metric_catalog import get_metric

    mit_rang = sorted(
        (get_metric(mid).ausblick_rang, mid) for mid in _alle_ids()
        if get_metric(mid).ausblick_rang is not None
    )
    assert tuple(mid for _, mid in mit_rang) == AUSBLICK_GRUNDMENGE
    for mid in _alle_ids():
        if mid not in AUSBLICK_GRUNDMENGE:
            assert get_metric(mid).ausblick_rang is None, mid


def test_ac1_ausblick_grundmenge_ableitung_und_alter_name():
    """GIVEN die Ableitung ``metric_format.ausblick_grundmenge()``
    WHEN sie und der Bestandsname ``OUTLOOK_FIXED_METRIC_IDS`` gelesen werden
    THEN liefern beide die bisherigen sechs Groessen in bisheriger Folge."""
    from output import metric_format as mf
    from output.renderers.email.helpers import OUTLOOK_FIXED_METRIC_IDS

    assert tuple(mf.ausblick_grundmenge()) == AUSBLICK_GRUNDMENGE
    assert tuple(OUTLOOK_FIXED_METRIC_IDS) == AUSBLICK_GRUNDMENGE


def test_ac1_stunden_grundrang_im_katalog_wie_bisherige_vorgabe():
    """GIVEN der Katalog mit dem Feld ``stunden_grundrang``
    WHEN alle Metriken mit Rang nach Rang sortiert werden
    THEN ergibt das genau die bisherigen neun Vorgabe-Spalten in ihrer Folge."""
    from app.metric_catalog import get_metric

    mit_rang = sorted(
        (get_metric(mid).stunden_grundrang, mid) for mid in _alle_ids()
        if get_metric(mid).stunden_grundrang is not None
    )
    assert tuple(mid for _, mid in mit_rang) == STUNDEN_GRUNDAUSWAHL
    for mid in _alle_ids():
        if mid not in STUNDEN_GRUNDAUSWAHL:
            assert get_metric(mid).stunden_grundrang is None, mid


def test_ac1_stunden_grundauswahl_ableitung_und_alter_name():
    """GIVEN die Ableitung ``metric_format.stunden_grundauswahl()``
    WHEN sie und ``HOURLY_DEFAULT_METRIC_IDS`` gelesen werden
    THEN liefern beide die bisherigen neun Groessen in bisheriger Folge
    (Bestandsname bleibt ein Tupel)."""
    from output import metric_format as mf
    from output.renderers.compare_hourly_metric_ids import HOURLY_DEFAULT_METRIC_IDS

    assert tuple(mf.stunden_grundauswahl()) == STUNDEN_GRUNDAUSWAHL
    assert isinstance(HOURLY_DEFAULT_METRIC_IDS, tuple)
    assert HOURLY_DEFAULT_METRIC_IDS == STUNDEN_GRUNDAUSWAHL


def test_ac1_stunden_alt_schluessel_im_katalog():
    """GIVEN der Katalog mit dem Feld ``stunden_alt_schluessel``
    WHEN je Metrik der Alt-Schluessel gelesen wird
    THEN tragen genau die zehn bisherigen Groessen ihren historischen
    Kurzschluessel, alle anderen keinen."""
    from app.metric_catalog import get_metric

    soll_je_metrik = {mid: alt for alt, mid in ALT_SCHLUESSEL.items()}
    for mid in _alle_ids():
        ist = get_metric(mid).stunden_alt_schluessel
        if mid in soll_je_metrik:
            assert ist == soll_je_metrik[mid], mid
        else:
            assert not ist, mid


def test_ac1_alt_schluessel_tabellen_bleiben_gleich():
    """GIVEN die Bestandsnamen ``FRONTEND_TO_HOURLY_METRIC_ID`` und
    ``HOURLY_LEGACY_KEYS_BY_METRIC_ID``
    WHEN sie nach dem Umbau gelesen werden
    THEN haben sie exakt die bisherigen Eintraege (Hin- und Umkehrrichtung)
    und die Katalog-Ableitung steht dahinter."""
    from app.metric_catalog import get_metric
    from output.renderers.compare_hourly_metric_ids import (
        FRONTEND_TO_HOURLY_METRIC_ID,
        HOURLY_LEGACY_KEYS_BY_METRIC_ID,
    )

    assert dict(FRONTEND_TO_HOURLY_METRIC_ID) == ALT_SCHLUESSEL
    assert HOURLY_LEGACY_KEYS_BY_METRIC_ID == {
        mid: [alt] for alt, mid in ALT_SCHLUESSEL.items()
    }
    # Ableitung statt Literal: der Katalog kennt dieselbe Zuordnung.
    for alt, mid in ALT_SCHLUESSEL.items():
        assert get_metric(mid).stunden_alt_schluessel == alt


def test_ac1_metrik_zu_spalte_wie_bisherige_zuordnung():
    """GIVEN die Ableitung ``metric_format.metrik_zu_spalte(col_key)``
    WHEN die fuenf bisherigen Spaltenschluessel abgefragt werden
    THEN liefert sie dieselbe Kennung wie die fruehere Tabelle (inkl. ``cape``);
    ein unbekannter Schluessel liefert ``None``."""
    from output import metric_format as mf

    for col_key, mid in SPALTE_ZU_METRIK.items():
        assert mf.metrik_zu_spalte(col_key) == mid, col_key
    assert mf.metrik_zu_spalte("gibt_es_nicht") is None


def test_ac1_zell_sonderform_je_metrik():
    """GIVEN der Katalog mit dem Feld ``zell_sonderform``
    WHEN Feld und Ableitung ``metric_format.zell_sonderform(metric_id)`` je
    Metrik gelesen werden
    THEN tragen nur Gewitter (``gewitter``) und Wind (``wind_mit_richtung``)
    eine Sonderform, alle anderen keine; unbekannte Kennung -> ``None``."""
    from app.metric_catalog import get_metric
    from output import metric_format as mf

    for mid in _alle_ids():
        soll = ZELL_SONDERFORM.get(mid)
        assert (get_metric(mid).zell_sonderform or None) == soll, mid
        assert mf.zell_sonderform(mid) == soll, mid
    assert mf.zell_sonderform("gibt_es_nicht") is None


def test_ac1_zell_sonderform_je_spalte():
    """GIVEN die Ableitung ``metric_format.zell_sonderform_je_spalte(col_key)``
    WHEN alle Spaltenschluessel des Katalogs abgefragt werden
    THEN liefern nur ``thunder`` und ``wind`` eine Sonderform, unbekannte
    Schluessel ``None``."""
    from app.metric_catalog import get_all_metrics
    from output import metric_format as mf

    for m in get_all_metrics():
        assert mf.zell_sonderform_je_spalte(m.col_key) == \
            ZELL_SONDERFORM_JE_SPALTE.get(m.col_key), m.col_key
    assert mf.zell_sonderform_je_spalte("gibt_es_nicht") is None


def test_ac1_stunden_form_und_stufen_form_im_katalog():
    """GIVEN der Katalog mit ``stunden_form`` und ``stunden_stufen_form``
    WHEN je Metrik gelesen
    THEN stimmen sie mit der Handtabelle der bisherigen Zellformatierer und
    Ampel-Formeln ueberein; alle anderen Metriken haben keine Form."""
    from app.metric_catalog import get_metric

    for mid in _alle_ids():
        m = get_metric(mid)
        assert (m.stunden_form or None) == STUNDEN_FORM.get(mid), mid
        assert (m.stunden_stufen_form or None) == STUNDEN_STUFEN_FORM.get(mid), mid


def test_ac1_stunden_tabellen_der_orte_mail_wie_bisher():
    """GIVEN die aus dem Katalog gebauten ``_HOUR_FMT_OVERRIDES`` und
    ``_HOUR_SEV_OVERRIDES`` der Orte-Mail
    WHEN sie gelesen werden
    THEN zeigt jede bisherige Stundenspalte auf denselben Formatierer bzw.
    dieselbe Ampel-Formel wie vorher (keine Spalte mehr, keine weniger)."""
    from app.metric_catalog import get_metric
    from output.renderers.email import compare_html as ch

    # Katalog-Form und gebaute Tabelle zeigen auf dieselbe Funktion.
    for mid, fn in ch._HOUR_FMT_OVERRIDES.items():
        assert FORM_FUNKTION[get_metric(mid).stunden_form] == fn.__name__, mid
    for mid, fn in ch._HOUR_SEV_OVERRIDES.items():
        assert STUFEN_FUNKTION[get_metric(mid).stunden_stufen_form] == fn.__name__, mid
    assert {k: v.__name__ for k, v in ch._HOUR_FMT_OVERRIDES.items()} == {
        mid: FORM_FUNKTION[form] for mid, form in STUNDEN_FORM.items()
    }
    assert {k: v.__name__ for k, v in ch._HOUR_SEV_OVERRIDES.items()} == {
        mid: STUFEN_FUNKTION[form] for mid, form in STUNDEN_STUFEN_FORM.items()
    }


def test_ac1_thunder_column_index_sucht_ueber_sonderform():
    """GIVEN eine Ausblick-Spaltenliste, deren Gewitterspalte ueber die
    Kennung ``thunder`` laeuft, und eine, in der eine Spalte ohne Sonderform
    vorne steht
    WHEN ``thunder_column_index`` sie durchsucht
    THEN findet es die Spalte mit Sonderform ``gewitter`` an ihrer Position,
    ohne Gewitterspalte ``None`` -- und die Ableitung ``zell_sonderform``
    gibt es."""
    from output import metric_format as mf
    from output.renderers.email.thunder_branch import thunder_column_index

    assert mf.zell_sonderform("thunder") == "gewitter"
    spalten = [{"metric_id": "temperature"}, {"metric_id": "cape"},
               {"metric_id": "thunder"}, {"metric_id": "wind"}]
    assert thunder_column_index(spalten) == 2
    assert thunder_column_index([{"metric_id": "wind"}, {"metric_id": "gust"}]) is None
    assert thunder_column_index([{}, {"metric_id": "thunder"}]) == 1


# ------------------------------------------------------------------- AC-5


def test_ac5_fuenf_dateien_ohne_fund_im_katalog_scan():
    """GIVEN der Katalog-Scan ueber den Produktcode
    WHEN er nach dem Umbau laeuft
    THEN melden die fuenf Dateien keinen einzigen Fund (alle Arten)."""
    from tests.helpers.katalog_verarbeitung_scan import scanne_alles

    funde = [f for f in scanne_alles() if f.datei in FUENF_DATEIEN]
    assert funde == [], "\n".join(str(f) for f in funde)


def test_ac5_ausnahmeliste_ohne_eintrag_der_fuenf_dateien():
    """GIVEN die neu erzeugte Ausnahmeliste der Ratsche
    WHEN sie gelesen wird
    THEN enthaelt sie keinen Eintrag mehr fuer die fuenf Dateien."""
    from tests.helpers.katalog_verarbeitung_scan import AUSNAHMEN_PFAD

    with open(AUSNAHMEN_PFAD, encoding="utf-8") as f:
        d = json.load(f)
    uebrig = sorted(set(d["eintraege"]) & set(FUENF_DATEIEN))
    assert uebrig == []
