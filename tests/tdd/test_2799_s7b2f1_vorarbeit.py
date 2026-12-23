"""#3924 (S7b2f2b): Orte-SMS-Vorschau gleich Versand und Telegram-Fuss-Rueckfall
auf den Tageswert, beide mit absoluter Hoehe (Vorarbeit aus #2799 S7b2f1).

SPEC: docs/specs/fast/feat-3924-telegram-sms-absolut.md (AC-1, AC-4, AC-6, AC-7).

Orte: echter Versandweg ``compare_kanaltexte_rendern`` und die echte
Vorschau-Funktion ``_orte_sms_werte`` mit demselben Kontext (wie
``placements_view_service._orte_muster``). Trip-Telegram: echter Versandweg
ueber ``NotificationService`` (Harness aus S7b2c). Erwartete Texte von Hand.

Kein ``Mock()``/``patch()``/``MagicMock``. Import je Testfunktion bzw. Helfer.
"""
from __future__ import annotations

import dataclasses
import re

import pytest


#: Nullgradgrenze je Ortszeit-Stunde 08..16 Uhr: ueberall 2100 m.
FZ_2100 = {h: 2100 for h in range(8, 17)}


# ---------------------------------------------------------------------------
# Orte: Vorschau gegen Versand
# ---------------------------------------------------------------------------

def _orte_kontext(hoehe: float | None, *, fz=FZ_2100, vorlage: str | None = None) -> dict:
    """Kontext wie ``placements_view_service._orte_muster``: ein Ort mit
    Nullgradgrenze ``fz``, SMS-Spalte Hoechsttemperatur und Nullgradgrenze;
    ``vorlage`` = Ampel-Vorlage des Presets (ohne: allgemein)."""
    from app.ampel import profile_for_template, template_id_for
    from services.report_config_resolver import resolve_compare_render_options
    from tests.helpers.vergleichs_mail_fixture import _preset
    from tests.tdd.test_2799_s7b2d1_orte import _ergebnis, _ort

    result = _ergebnis(_ort("Pass", hoehe, fz=fz))
    preset = {**_preset(), **({} if vorlage is None else {"ampel": {"template": vorlage}})}
    opts = resolve_compare_render_options(preset)
    kanaele = dict(opts.enabled_metrics_by_channel)
    kanaele["sms"] = ["temp_max", "freezing_level"]
    return {"preset": preset, "result": result,
            "profile": profile_for_template(template_id_for(preset)),
            "opts": dataclasses.replace(opts, enabled_metrics_by_channel=kanaele),
            "name": "Test", "target_date": result.target_date}


def _vorschau_und_versand(hoehe: float | None, **kontext_kw) -> tuple[str | None, str]:
    """(Vorschau-Token der Nullgradgrenze, gesendete Orte-SMS)."""
    from app.ampel import resolve_ampel
    from services import compare_briefing_aufbau as aufbau
    from services.placements_view_service import _orte_sms_werte

    kontext = _orte_kontext(hoehe, **kontext_kw)
    sms, _telegram = aufbau.compare_kanaltexte_rendern(kontext, lang="de")
    werte = _orte_sms_werte(sms, kontext, ["freezing_level"], resolve_ampel(kontext["preset"]))
    assert "freezing_level" in werte, f"Vorbedingung: Nullgradgrenze hat SMS-Token: {werte!r}"
    return werte["freezing_level"], sms


def _fz_token(sms: str) -> str:
    treffer = re.findall(r"(?<!\S)FZ\S*", sms)
    assert len(treffer) == 1, f"genau ein FZ-Token erwartet: {sms!r}"
    return treffer[0]


@pytest.mark.parametrize("hoehe", [1800, None], ids=["mit-hoehe", "ohne-hoehe"])
def test_orte_sms_vorschau_gleich_versand_absolut(hoehe):
    """AC-7: Nullgrad 2100 m, gesendete Orte-SMS und Vorschau
    zeigen ``FZ2100@8``, mit und ohne Ortshoehe gleich, ohne Hinweisstern."""
    vorschau, sms = _vorschau_und_versand(hoehe)
    assert _fz_token(sms) == "FZ2100@8", f"Versand: {sms!r}"
    assert vorschau == "FZ2100@8", f"Vorschau {vorschau!r} != Versand ({sms!r})"
    assert "*" not in sms, sms


@pytest.mark.parametrize("hoehe, soll", [(2400, "FZ3300@9"), (None, "FZ2500@12")],
                         ids=["mit-hoehe", "ohne-hoehe"])
def test_orte_sms_vorschau_gleich_versand_vorlage_skitouren(hoehe, soll):
    """#3934: hohe Grenze ist schlecht -> Versand und Vorschau nennen ab gelb den
    schaerfsten Wert (3300 m um 9 Uhr), ohne Hoehe den Tiefstwert."""
    fz = {h: 2800 for h in range(8, 17)} | {9: 3300, 12: 2500}
    vorschau, sms = _vorschau_und_versand(hoehe, fz=fz, vorlage="skitouren")
    assert _fz_token(sms) == soll, f"Versand: {sms!r}"
    assert vorschau == soll, f"Vorschau {vorschau!r} != Versand ({sms!r})"


# ---------------------------------------------------------------------------
# Trip-Telegram: Tagesfuss-Rueckfall auf den Tageswert
# ---------------------------------------------------------------------------

def _tg(monkeypatch, *, lang: str = "de", fz_aggr: int | None = 2100,
        fz_stunde: int | None = None, teil: str = "telegram") -> str:
    """Telegram-Bubbles (Leerraum normalisiert) bzw. mit ``teil="fuss"`` nur der Tagesfuss eines Abend-Briefings, hoechste
    Stelle 1800 m, Nullgradgrenze im Tagesaggregat ``fz_aggr``, Stundenwerte
    ``fz_stunde`` (``None`` = keine), Schneefallgrenze ohne jede Datenbasis."""
    from tests.tdd.test_2799_s7b2c_telegram_sms import _lauf

    return _lauf(monkeypatch, hoehe=1800, lang=lang, fz_aggr=fz_aggr, sl_aggr=None,
                 freezing_level_m=fz_stunde, snowfall_limit_m=None)[teil]


@pytest.mark.parametrize("lang, soll", [
    ("de", "0°C-Grenze 2100 m"),
    ("en", "Freezing level 2100 m"),
])
def test_telegram_fuss_nullgrad_absolut_aus_tageswert_ohne_stundenwerte(monkeypatch, lang, soll):
    """AC-6: nur Tagesaggregat 2100 m, keine Stundenwerte ->
    Fuss zeigt den Tageswert absolut."""
    assert _tg(monkeypatch, lang=lang, teil="fuss") == soll


def test_telegram_fuss_stundenwerte_gehen_vor_tageswert(monkeypatch):
    """AC-6 Gegenprobe: liegen Stundenwerte vor (2400 m), zeigt der Fuss
    diese, nicht den tieferen Tageswert (2100 m)."""
    assert _tg(monkeypatch, fz_stunde=2400, teil="fuss") == "0°C-Grenze 2400 m"


def test_telegram_fuss_schneefallgrenze_und_ohne_datenbasis_ohne_teil(monkeypatch):
    """AC-4: Schneefallgrenze ohne Stundenwerte und ohne Aggregat -> kein Teil,
    auch wenn die Nullgradgrenze einen Tageswert hat; Nullgradgrenze ohne
    Aggregat und ohne Stundenwerte -> ebenfalls kein Teil, kein Fehler."""
    assert _tg(monkeypatch, teil="fuss") == "0°C-Grenze 2100 m"
    assert _tg(monkeypatch, fz_aggr=None, teil="fuss") == ""


# ---------------------------------------------------------------------------
# AC-1: ohne Schalter byte-gleich zum bisherigen Stand
# ---------------------------------------------------------------------------
