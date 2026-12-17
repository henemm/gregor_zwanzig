"""Issue #3879: der Bericht nennt fehlende Gewitterdaten.

Spec: docs/specs/modules/fix_3879_dwd_totalausfall.md (AC-1 bis AC-3, AC-5, AC-7, AC-8)

Geprueft wird der fertige Text jeder Ausgabe aus den echten Renderern. Die
Meta-Angabe der Reihe stammt aus der echten Anreicherung gegen lokale HTTP-Server;
nur AC-7 setzt sie je Segment selbst (zwei Etappen mit verschiedenem Ausgang).
"""
from __future__ import annotations

import re

import pytest

from app.models import ForecastMeta, Provider
from output.renderers.fallback_notice import build_fallback_lines, select_fallback_meta
from providers.thunder_enrichment import enrich_thunder
from tests.helpers.gewitterquellen import (
    ABRUZZEN, BERLIN, ERSATZ, FEHLT, KORSIKA, alle_ausgaben, ausgaenge, gewitterdienste,
    mit_text, ohne_text, orte_ergebnis, trip_ausgaben, trip_bericht, vorhersage,
)

pytestmark = pytest.mark.timeout(60)
beide_sprachen = pytest.mark.parametrize("lang", ["de", "en"])


def _meta_nach_abruf(monkeypatch, ort, **dienste) -> ForecastMeta:
    reihe = vorhersage()
    with gewitterdienste(monkeypatch, **dienste):
        enrich_thunder(reihe, ort)
    return reihe.meta


@beide_sprachen
def test_ac1_vertretung_steht_im_bericht(monkeypatch, lang):
    """AC-1: de_direct tot, eu_direct liefert ⇒ jede Ausgabe nennt die Ersatzquelle in
    der Sprache des Nutzers, keine spricht von fehlenden Daten."""
    ausgaben = alle_ausgaben(_meta_nach_abruf(monkeypatch, BERLIN, eu=42.0), lang)
    assert ohne_text(ausgaben, ERSATZ[lang]) == []
    assert mit_text(ausgaben, FEHLT[lang]) == []


@pytest.mark.parametrize("ausgabe", [
    "mail_html", "mail_text", "mail_kompakt", "telegram",
    "orte_html", "orte_text", "orte_telegram"])
@beide_sprachen
def test_ac2_bericht_nennt_fehlende_gewitterdaten(monkeypatch, lang, ausgabe):
    """AC-2 (Dezemberfall): beide DWD-Quellen nur 404 ⇒ der Hinweis steht woertlich und
    genau einmal in jeder Ausgabe, in der Sprache des Nutzers. Die Kompakt-Mail ist
    reines ASCII und schreibt den Umlaut aus."""
    ausgaben = alle_ausgaben(_meta_nach_abruf(monkeypatch, BERLIN), lang)
    assert ausgaenge("thunder")[-1] == "unavailable", "als Erfolg gebucht"
    text = {ausgabe: ausgaben[ausgabe]}
    andere = "en" if lang == "de" else "de"
    assert mit_text(text, FEHLT[andere]) == []
    assert ohne_text(text, FEHLT[lang]) == []


def test_ac2_orte_bericht_ordnet_den_hinweis_dem_ort_zu(monkeypatch):
    """AC-2: im Orte-Bericht steht der betroffene Ort vor dem Hinweis, nur er."""
    ausgaben = alle_ausgaben(_meta_nach_abruf(monkeypatch, BERLIN))
    for name in ("orte_html", "orte_text"):
        assert f"⚠️ Seefeld: {FEHLT['de']}" in ausgaben[name], name
        assert f"Innsbruck: {FEHLT['de']}" not in ausgaben[name], name


def test_ac3_frankreich_vertretung_steht_im_bericht(monkeypatch):
    """AC-3: fr_direct tot, eu_direct liefert ⇒ Ersatzquellen-Hinweis."""
    ausgaben = alle_ausgaben(_meta_nach_abruf(monkeypatch, KORSIKA, eu=42.0))
    assert ohne_text(ausgaben, ERSATZ["de"]) == []


def test_ac5_leere_vertretung_steht_als_fehlend_im_bericht(monkeypatch):
    """AC-5: die Vertretung antwortet, hat aber keinen Wert ⇒ Daten fehlen; eine
    Ersatzquelle zu nennen waere falsch."""
    meta = _meta_nach_abruf(monkeypatch, BERLIN, eu=42.0, eu_gebiet=(ABRUZZEN,))
    ausgaben = alle_ausgaben(meta)
    assert ohne_text(ausgaben, FEHLT["de"]) == []
    assert mit_text(ausgaben, "Ersatzquelle") == []


def test_ac6_ruhige_wetterlage_ohne_hinweis(monkeypatch):
    """AC-6: gueltige Antwort ohne Gewitter ⇒ der Bericht bleibt ohne jeden Hinweis."""
    ausgaben = alle_ausgaben(_meta_nach_abruf(monkeypatch, BERLIN, de=0.0))
    assert mit_text(ausgaben, "Gewitterdaten") == []


# ---------------------------------------------------------------------------
# AC-7: mehrere Etappen
# ---------------------------------------------------------------------------

def _meta(*, fehlt: bool = False, **fallback) -> ForecastMeta:
    meta = ForecastMeta(provider=Provider.OPENMETEO, model="icon_seamless",
                        grid_res_km=2.2, **fallback)
    if fehlt:
        meta.thunder_unavailable = True
    return meta


def _vertreten() -> ForecastMeta:
    return _meta(fallback_model="eu_direct", fallback_reason="thunder_source_unavailable",
                 fallback_metrics=["lightning_potential_lpi_jkg"])


@pytest.mark.parametrize("folge", ["vertretung_zuerst", "ausfall_zuerst"])
def test_ac7_zwei_etappen_beide_aussagen(folge):
    """AC-7: eine Etappe mit Ersatzquelle, eine ganz ohne Gewitterdaten (ohne
    `fallback_model`) ⇒ der Bericht nennt beides, egal in welcher Folge. Seit #3903
    steht der Ausfall unter den Werten, die Ersatzquelle weiter im Fuss bzw. im
    aufklappbaren Block, also dahinter."""
    metas = [_vertreten(), _meta(fehlt=True)]
    if folge == "ausfall_zuerst":
        metas.reverse()
    ausgaben = trip_ausgaben(metas)
    assert ohne_text(ausgaben, ERSATZ["de"]) == []
    assert ohne_text(ausgaben, FEHLT["de"]) == []
    for name, inhalt in ausgaben.items():
        kopf = inhalt.split("Gewitterdaten von Ersatzquelle")[0]
        assert "Gewitterdaten fehlen" in kopf, name


def test_ac7_ausfall_neben_ersatzmodell_der_grundvorhersage():
    """AC-7: die fruehere Markierung stammt von der Grundvorhersage (Ersatzmodell)."""
    metas = [_meta(fallback_model="icon_eu", fallback_reason="model_5xx",
                   fallback_metrics=["visibility"]), _meta(fehlt=True)]
    ausgaben = trip_ausgaben(metas)
    assert ohne_text(ausgaben, "Einzelne Wetterwerte von Ersatzmodell: DWD Europa (Sicht)") == []
    assert ohne_text(ausgaben, FEHLT["de"]) == []


def test_ac7_nur_die_spaetere_etappe_ist_markiert():
    """AC-7: ohne jedes `fallback_*` ist die Markierung eine eigene Auswahlbedingung."""
    ausgaben = trip_ausgaben([_meta(), _meta(fehlt=True)])
    assert ohne_text(ausgaben, FEHLT["de"]) == []
    assert mit_text(ausgaben, "Ersatzquelle") == []


def test_ac7_auswahl_veraendert_die_etappen_nicht():
    """Die Auswahl fasst zwei Etappen zusammen, schreibt aber in keine zurueck: sonst
    truege die erste Etappe danach einen Ausfall, den sie nie hatte. Die Auswahl traegt
    beide Angaben; der Ausfall wird seit #3903 nicht mehr zur Fusszeile."""
    segmente = trip_bericht([_vertreten(), _meta(fehlt=True)]).segments
    auswahl = select_fallback_meta(segmente)
    assert auswahl.thunder_unavailable is True
    assert build_fallback_lines(auswahl) == [ERSATZ["de"]]
    erste, zweite = (s.timeseries.meta for s in segmente)
    assert (erste.thunder_unavailable, zweite.thunder_unavailable) == (False, True)
    assert build_fallback_lines(erste) == [ERSATZ["de"]]
    assert build_fallback_lines(zweite) == []


# ---------------------------------------------------------------------------
# AC-8: Kurzformen
# ---------------------------------------------------------------------------

def _mit_kennzeichen(text: str) -> str:
    """Soll seit #3888: nur der Wert von `TH:` aendert sich (`-` wird `?`, ein
    gefundener Wert bekommt `?` angehaengt)."""
    return re.sub(r"(?<!\S)TH:(\S+)",
                  lambda m: "TH:?" if m[1] == "-" else f"TH:{m[1]}?", text)


@beide_sprachen
def test_ac8_trip_kurzformen_kennzeichnen_nur_den_gewitterwert(lang):
    """AC-8, abgeloest durch #3888: SMS, Premium-SMS und Telegram-Kurzform tragen das
    Kennzeichen am Gewitterwert, sonst byte-gleich und ohne Hinweistext; die Mail
    desselben Berichts traegt den Hinweis (Gegenprobe)."""
    mit, ohne = trip_bericht([_meta(fehlt=True)], lang), trip_bericht([_meta()], lang)
    for form in ("sms_text", "premium_sms_text", "telegram_kurzform_text"):
        text, bestand = getattr(mit, form), getattr(ohne, form)
        assert "TH:" in bestand and text == _mit_kennzeichen(bestand) != bestand, form
        assert "Gewitterdaten" not in text and "Thunderstorm data" not in text, form
    assert len(mit.sms_text) <= 160 and len(mit.premium_sms_text) <= 153
    assert FEHLT[lang] in mit.email_plain


@pytest.mark.parametrize("telegram", [False, True], ids=["sms", "telegram_kurzform"])
def test_ac8_orte_kurzformen_kennzeichnen_nur_den_gewitterwert(telegram):
    """AC-8 fuer den Orte-Bericht (abgeloest durch #3888). Die Orte der Fixture haben
    keine Gewitterwerte: `TH:?` steht dort schon wegen der Datenluecke, es bleibt ein `?`."""
    from output.renderers.comparison import render_compare_sms

    mit = render_compare_sms(orte_ergebnis(_meta(fehlt=True)), telegram=telegram)
    assert mit and mit == render_compare_sms(orte_ergebnis(_meta()), telegram=telegram)
    assert "TH:?" in mit and "TH:??" not in mit
    assert "Gewitterdaten" not in mit and len(mit) <= 160
