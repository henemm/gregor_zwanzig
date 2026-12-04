"""#2799 S7b2f1: Vorarbeit zur Aktivierung -- Orte-SMS-Vorschau mit Bezug,
Telegram-Fuss-Rueckfall auf den Tageswert.

SPEC: docs/specs/modules/feat_2799_s7b2f1_vorarbeit.md (AC-1 bis AC-6).
Kontext: docs/context/feat-2799-s7b2f-aktivierung.md.

Bis S7b2f2 stehen Nullgrad- und Schneefallgrenze nicht in ``AMPEL_LESER``;
die Wirkungstests simulieren die Aktivierung zur Laufzeit
(``monkeypatch.setattr`` auf ``app.ampel.AMPEL_LESER``, wie S7b2a bis S7b2e).

RED vor der Umsetzung, warum:
- AC-1: die Vorschau der Platzierungsansicht (``_orte_sms_werte`` ueber
  ``_orte_sms_reihen``) rechnet ohne Ortshoehe. Mit Schalter sendet die
  Orte-SMS ``FZ+300@8``, die Vorschau findet diesen Ortsteil nicht und meldet
  ``None`` ("passt nicht mehr").
- AC-3: der Telegram-Tagesfuss liest im relativen Zweig nur Stundenwerte;
  ohne Stundenwerte faellt die Nullgradgrenze ganz weg, obwohl das
  Tagesaggregat 2100 m traegt.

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

import app.ampel

RELATIV = ("freezing_level", "snowfall_limit")
#: Nullgradgrenze je Ortszeit-Stunde 08..16 Uhr: ueberall 2100 m.
FZ_2100 = {h: 2100 for h in range(8, 17)}


def _aktiviert(monkeypatch) -> None:
    monkeypatch.setattr(app.ampel, "AMPEL_LESER", app.ampel.AMPEL_LESER | frozenset(RELATIV))


# ---------------------------------------------------------------------------
# Orte: Vorschau gegen Versand
# ---------------------------------------------------------------------------

def _orte_kontext(hoehe: float | None) -> dict:
    """Kontext wie ``placements_view_service._orte_muster``: ein Ort mit
    Nullgradgrenze 2100 m, SMS-Spalte Hoechsttemperatur und Nullgradgrenze."""
    from app.ampel import profile_for_template, template_id_for
    from services.report_config_resolver import resolve_compare_render_options
    from tests.helpers.vergleichs_mail_fixture import _preset
    from tests.tdd.test_2799_s7b2d1_orte import _ergebnis, _ort

    result = _ergebnis(_ort("Pass", hoehe, fz=FZ_2100))
    preset = _preset()
    opts = resolve_compare_render_options(preset)
    kanaele = dict(opts.enabled_metrics_by_channel)
    kanaele["sms"] = ["temp_max", "freezing_level"]
    return {"preset": preset, "result": result,
            "profile": profile_for_template(template_id_for(preset)),
            "opts": dataclasses.replace(opts, enabled_metrics_by_channel=kanaele),
            "name": "Test", "target_date": result.target_date}


def _vorschau_und_versand(hoehe: float | None) -> tuple[str | None, str]:
    """(Vorschau-Token der Nullgradgrenze, gesendete Orte-SMS)."""
    from app.ampel import resolve_ampel
    from services import compare_briefing_aufbau as aufbau
    from services.placements_view_service import _orte_sms_werte

    kontext = _orte_kontext(hoehe)
    sms, _telegram = aufbau.compare_kanaltexte_rendern(kontext, lang="de")
    werte = _orte_sms_werte(sms, kontext, ["freezing_level"], resolve_ampel(kontext["preset"]))
    assert "freezing_level" in werte, f"Vorbedingung: Nullgradgrenze hat SMS-Token: {werte!r}"
    return werte["freezing_level"], sms


def _fz_token(sms: str) -> str:
    treffer = re.findall(r"(?<!\S)FZ\S*", sms)
    assert len(treffer) == 1, f"genau ein FZ-Token erwartet: {sms!r}"
    return treffer[0]


def test_orte_sms_vorschau_gleich_versendetes_token_mit_hoehe(monkeypatch):
    """AC-1: Ort 1800 m, Nullgrad 2100 m, Schalter aktiv -> Vorschau zeigt
    dasselbe ``FZ+300@…`` wie die gesendete Orte-SMS, nicht ``FZ2100*@…``."""
    _aktiviert(monkeypatch)
    vorschau, sms = _vorschau_und_versand(1800)
    gesendet = _fz_token(sms)
    assert gesendet == "FZ+300@8", f"Vorbedingung Versand: {sms!r}"
    assert vorschau == gesendet, f"Vorschau {vorschau!r} != Versand {gesendet!r} ({sms!r})"
    assert "*" not in (vorschau or ""), vorschau


def test_orte_sms_vorschau_ohne_hoehe_gleich_versand_kein_fehler(monkeypatch):
    """AC-2: Ort ohne Hoehe, Schalter aktiv -> Vorschau und Versand zeigen
    dasselbe neutrale Token (absolut mit Hinweisstern), ohne Fehler."""
    _aktiviert(monkeypatch)
    vorschau, sms = _vorschau_und_versand(None)
    gesendet = _fz_token(sms)
    assert gesendet == "FZ2100*@8", f"Vorbedingung Versand: {sms!r}"
    assert vorschau == gesendet, f"Vorschau {vorschau!r} != Versand {gesendet!r}"


# ---------------------------------------------------------------------------
# Trip-Telegram: Tagesfuss-Rueckfall auf den Tageswert
# ---------------------------------------------------------------------------

def _tg(monkeypatch, *, lang: str = "de", fz_aggr: int | None = 2100,
        fz_stunde: int | None = None) -> str:
    """Telegram-Bubbles (Leerraum normalisiert) eines Abend-Briefings, hoechste
    Stelle 1800 m, Nullgradgrenze im Tagesaggregat ``fz_aggr``, Stundenwerte
    ``fz_stunde`` (``None`` = keine), Schneefallgrenze ohne jede Datenbasis."""
    from tests.tdd.test_2799_s7b2c_telegram_sms import _lauf

    return _lauf(monkeypatch, hoehe=1800, lang=lang, fz_aggr=fz_aggr, sl_aggr=None,
                 freezing_level_m=fz_stunde, snowfall_limit_m=None)["telegram"]


@pytest.mark.parametrize("lang, soll", [
    ("de", "0°C-Grenze +300 m über höchster Stelle (2100 m)"),
    ("en", "Freezing level +300 m above highest point (2100 m)"),
])
def test_telegram_fuss_nullgrad_relativ_aus_tageswert_ohne_stundenwerte(monkeypatch, lang, soll):
    """AC-3: nur Tagesaggregat 2100 m, keine Stundenwerte, Schalter aktiv ->
    Fuss zeigt die Nullgradgrenze relativ aus dem Tageswert."""
    _aktiviert(monkeypatch)
    tg = _tg(monkeypatch, lang=lang)
    assert tg.count(soll) == 1, f"Nullgrad-Teil aus Tageswert fehlt: {tg!r}"


def test_telegram_fuss_stundenwerte_gehen_vor_tageswert(monkeypatch):
    """AC-3 Gegenprobe: liegen Stundenwerte vor (2400 m), bewertet der Fuss
    diese, nicht den Tageswert (2100 m)."""
    _aktiviert(monkeypatch)
    tg = _tg(monkeypatch, fz_stunde=2400)
    assert tg.count("0°C-Grenze +600 m über höchster Stelle (2400 m)") == 1, tg
    assert "(2100 m)" not in tg, f"Tageswert darf Stundenwerte nicht ueberschreiben: {tg!r}"


def test_telegram_fuss_schneefallgrenze_und_ohne_datenbasis_ohne_teil(monkeypatch):
    """AC-4: Schneefallgrenze ohne Stundenwerte und ohne Aggregat -> kein Teil,
    auch wenn die Nullgradgrenze einen Tageswert hat; Nullgradgrenze ohne
    Aggregat und ohne Stundenwerte -> ebenfalls kein Teil, kein Fehler."""
    _aktiviert(monkeypatch)
    mit_fz = _tg(monkeypatch)
    assert "Schneefallgrenze" not in mit_fz, f"kein Schneefallgrenze-Teil: {mit_fz!r}"
    assert mit_fz.count("0°C-Grenze +300 m über höchster Stelle (2100 m)") == 1, (
        f"Vorbedingung: Nullgrad-Teil aus Tageswert: {mit_fz!r}")

    ohne = _tg(monkeypatch, fz_aggr=None)
    assert "0°C-Grenze" not in ohne, f"ohne Datenbasis kein Nullgrad-Teil: {ohne!r}"
    assert "Schneefallgrenze" not in ohne, ohne


# ---------------------------------------------------------------------------
# AC-5: ohne Schalter byte-gleich zum Stand vor S7b2f1
# ---------------------------------------------------------------------------

def test_ohne_patch_vorschau_und_fuss_byte_gleich(monkeypatch):
    """AC-5: ``AMPEL_LESER`` unveraendert -> Vorschau, Orte-SMS und Telegram-Fuss
    wie vor S7b2f1 (von Hand: absolut, kein Bezug, kein Stern)."""
    assert not set(RELATIV) & app.ampel.AMPEL_LESER, "Vorbedingung: Schalter nicht umgelegt"
    for hoehe in (1800, None):
        vorschau, sms = _vorschau_und_versand(hoehe)
        assert sms == "O1 D11 FZ2100@8", sms
        assert vorschau == "FZ2100@8", vorschau

    for fz_stunde in (None, 2400):
        tg = _tg(monkeypatch, fz_stunde=fz_stunde)
        assert tg.count("0°C-Grenze 2100 m") == 1, tg
        assert "höchster Stelle" not in tg, tg
