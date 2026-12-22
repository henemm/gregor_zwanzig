"""#2799 S7b2d1: Orte Klartext, Telegram und Kompakt zeigen Nullgrad- und
Schneefallgrenze relativ zur Ortshoehe (Umstellung: #3925); Orte-SMS und
-Premium-SMS zeigen sie seit #3924 absolut in Metern ueber Meer.

SPEC: docs/specs/modules/feat_2799_s7b2d1_orte.md (AC-1 bis AC-10), SMS:
docs/specs/fast/feat-3924-telegram-sms-absolut.md (AC-1, AC-7, Nebenwirkung).
Kontext: docs/context/feat-2799-s7b2d1-orte.md.

Bis zur Aktivierung (S7b2f) stehen beide Metriken nicht in ``AMPEL_LESER``;
die Wirkungstests simulieren sie zur Laufzeit (``monkeypatch.setattr`` auf
``app.ampel.AMPEL_LESER``, wie S7b2a bis S7b2c). Alle Ausgaben entstehen ueber
die echten Orte-Renderer (``render_compare_email`` Klartext-Teil,
``render_compare_telegram``, ``render_compare_compact``, ``render_compare_sms``
mit 160 bzw. 153 Zeichen fuer die Premium-SMS) mit echten ``LocationResult``-
Daten und dem echten Katalog.

Vorlage "allgemein" (Preset ohne Ampel): Nullgrad- und Schneefallgrenze unten
gelb +300 / orange 0 / rot -300 relativ zur Ortshoehe. Bei 1800 m also gelb
<2100, orange <1800, rot <1500; bei 2400 m gelb <2700, orange <2400, rot <2100.
Erwartete Texte stehen von Hand im Test.

Kein ``Mock()``/``patch()``/``MagicMock``. Import je Testfunktion bzw. Helfer.
"""
from __future__ import annotations

import html
import re
from datetime import date, datetime

import pytest
from freezegun import freeze_time

import app.ampel
from tests.helpers.vergleichs_mail_fixture import JETZT_UTC, _dp, _preset, render_mail

RELATIV = ("freezing_level", "snowfall_limit")
MINUS = "−"
METRIKEN = ["temp_max", "freezing_level", "snowfall_limit"]

#: Nullgradgrenze je Ortszeit-Stunde: Tagesmittel 2017 m (bei 1800 m gelb),
#: schaerfster Stundenwert 1750 m um 11 Uhr (orange, -50 m).
FZ_MILD_GELB_SCHARF_ORANGE = {8: 2050, 9: 2050, 10: 2050, 11: 1750, 12: 2050,
                              13: 2050, 14: 2050, 15: 2050, 16: 2050}
#: Nullgradgrenze: Tagesmittel 2361 m (bei 1800 m gruen), schaerfster 2050 m (gelb, +250 m).
FZ_MILD_GRUEN_SCHARF_GELB = {h: 2400 for h in range(8, 17)} | {11: 2050}
#: Nullgradgrenze, Tiefstwert 2650 m um 14 Uhr (fuer den Ort ohne Hoehe).
FZ_TIEF_2650_UM_14 = {h: 2900 for h in range(8, 17)} | {14: 2650}
#: Schneefallgrenze nur positiv, Tiefstwert 2280 m um 10 Uhr.
SL_POSITIV = {h: 2600 for h in range(8, 17)} | {10: 2280}
#: Schneefallgrenze mit 0 und negativem Wert (heisst "kein Wert", ADR-0127):
#: Tagesaggregat (MIN) ist -50; schaerfster positiver Stundenwert 2280 m.
SL_MIT_NULL = SL_POSITIV | {12: 0, 13: -50}

LABEL = {
    ("de", "freezing_level"): "Nullgradgrenze", ("de", "snowfall_limit"): "Schneefallgrenze",
    ("en", "freezing_level"): "Freezing level", ("en", "snowfall_limit"): "Snow line",
}


# ---------------------------------------------------------------------------
# Helfer
# ---------------------------------------------------------------------------

def _aktiviert(monkeypatch) -> None:
    monkeypatch.setattr(app.ampel, "AMPEL_LESER", app.ampel.AMPEL_LESER | frozenset(RELATIV))


def _ort(name: str, hoehe: float | None, *, fz=FZ_MILD_GELB_SCHARF_ORANGE, sl=SL_POSITIV,
         ort_id: str | None = None, zusatz: tuple = ()):
    """Ort mit Stundenwerten 08..16 Uhr Ortszeit (Europe/Vienna, CET);
    ``fz``/``sl`` = Wert je Stunde (``None`` = kein Stundenwert); ``zusatz`` =
    weitere Messpunkte als ``(stunde, minute, {feld: wert})``."""
    from app.user import LocationResult, SavedLocation

    punkte = [_dp(datetime(2026, 10, 29, h - 1, 0), 0, h,
                  freezing_level_m=None if fz is None else fz[h],
                  snowfall_limit_m=None if sl is None else sl[h])
              for h in range(8, 17)]
    for h, minute, felder in zusatz:
        punkte.append(_dp(datetime(2026, 10, 29, h - 1, minute), 0, h, **felder))
    punkte.sort(key=lambda p: p.ts)
    return LocationResult(
        location=SavedLocation(id=ort_id or f"s7b2d1-{name}", name=name, lat=47.27, lon=11.39,
                               elevation_m=hoehe, timezone="Europe/Vienna"),
        temp_max=11.0, temp_min=2.0, wind_max=26.0, gust_max=38.0, sunny_hours=4,
        cloud_avg=45, official_alerts=[], hourly_data=punkte, outlook_hourly_data=[],
    )


def _ergebnis(*orte):
    from app.user import ComparisonResult

    return ComparisonResult(locations=list(orte), time_window=(9, 16),
                            target_date=date(2026, 10, 29),
                            created_at=datetime(2026, 10, 29, 4, 0))


def _ampel_ort(hoehe: float | None, preset: dict | None = None) -> dict:
    return app.ampel.ampel_mit_bezug(app.ampel.resolve_ampel(preset or _preset()), hoehe)


def _klartext(result, lang: str = "de") -> str:
    return render_mail(lang, result=result)[1]


def _telegram(result, lang: str = "de", *, preset: dict | None | str = "standard",
              metric_formats=None) -> str:
    """Telegram-Orte-Briefing (ADR-0134): Kopf + je Ort eine HTML-Nachricht,
    mit Leerzeile verbunden wie in ``vergleichs_mail_fixture.render_kanaele``."""
    from output.renderers.comparison import render_compare_telegram

    with freeze_time(JETZT_UTC):
        return "\n\n".join(render_compare_telegram(
            result, enabled_metrics=METRIKEN, lang=lang, metric_formats=metric_formats,
            preset=_preset() if preset == "standard" else preset))


def _kompakt(result, lang: str = "de", *, enabled_metrics=METRIKEN) -> str:
    from output.renderers.email.compact_compare import render_compare_compact

    with freeze_time(JETZT_UTC):
        return render_compare_compact(result, preset=_preset(), lang=lang,
                                      enabled_metrics=enabled_metrics)


def _sms(result, *, premium: bool = False, preset: dict | None = None) -> str:
    from output.renderers.channel_layout import CHANNEL_LIMITS
    from output.renderers.comparison import ORTE_SMS_MAX_ZEICHEN, render_compare_sms

    grenze = CHANNEL_LIMITS["premium_sms"]["max_chars"] if premium else ORTE_SMS_MAX_ZEICHEN
    with freeze_time(JETZT_UTC):
        return render_compare_sms(result, enabled_metrics=METRIKEN, preset=preset or _preset(),
                                  max_chars=grenze)


def _block(text: str, ort: str) -> list[str]:
    """Zeilen des ersten Blocks ``ort`` (Kopfzeile = Ortsname) bis zur Leerzeile."""
    zeilen = text.splitlines()
    assert ort in zeilen, f"Vorbedingung: Ortsblock {ort!r} vorhanden: {text!r}"
    start = zeilen.index(ort) + 1
    ende = next((i for i in range(start, len(zeilen)) if not zeilen[i].strip()), len(zeilen))
    return zeilen[start:ende]


def _klartext_zelle(text: str, ort: str, lang: str, metric: str) -> str:
    praefix = f"   {LABEL[(lang, metric)]}: "
    treffer = [z[len(praefix):] for z in _block(text, ort) if z.startswith(praefix)]
    assert len(treffer) == 1, f"genau eine Uebersichtszeile {praefix!r} bei {ort}: {text!r}"
    return treffer[0]


def _telegram_nachricht(text: str, ort: str) -> list[str]:
    """Zeilen der Ort-Nachricht ``<b>📍 {ort}</b>`` (ADR-0134, #3710: Kopf +
    eine Nachricht je Ort, ``_telegram`` verbindet sie mit Leerzeile)."""
    nachrichten = [n for n in text.split("\n\n") if n.startswith(f"<b>📍 {ort}</b>")]
    assert len(nachrichten) == 1, f"genau eine Ort-Nachricht {ort!r}: {text!r}"
    return nachrichten[0].splitlines()[1:]


def _telegram_wertzeilen(text: str, ort: str) -> list[tuple[str | None, str]]:
    """Je Wertzeile (Ampelpunkt oder None, Klartext ab der Beschriftung).
    Form der Zeile (``telegram_blocks.wert_zeile``): ``[Punkt] Symbol Label Wert``,
    ab gelb ``<b>Label Wert</b>``."""
    from output.renderers.telegram_blocks import AMPEL_PUNKT

    out = []
    for zeile in _telegram_nachricht(text, ort):
        klar = html.unescape(re.sub(r"</?[a-zA-Z][^<>]*>", "", zeile)).strip()
        punkt = next((p for p in AMPEL_PUNKT.values() if klar.startswith(p)), None)
        start = next((i for i, c in enumerate(klar) if c.isalpha()), len(klar))
        out.append((punkt, klar[start:]))
    return out


def _telegram_zellen(text: str, ort: str) -> list[str]:
    """Wertzellen ``Label Wert`` der Ort-Nachricht (ohne Symbol und Punkt)."""
    return [zelle for _punkt, zelle in _telegram_wertzeilen(text, ort)]


def _telegram_punkt(text: str, ort: str, zelle: str) -> str | None:
    treffer = [p for p, z in _telegram_wertzeilen(text, ort) if z == zelle]
    assert len(treffer) == 1, f"genau eine Wertzeile {zelle!r} bei {ort}: {text!r}"
    return treffer[0]


def _kompakt_zeile(text: str, ort: str) -> str:
    treffer = [z for z in text.splitlines() if z.startswith(f"{ort}:")]
    assert len(treffer) == 1, f"genau eine Kompakt-Ortszeile {ort!r}: {text!r}"
    return treffer[0]


def _sms_ortsteil(sms: str, nummer: int) -> str:
    teile = re.split(r"(?<!\S)(?=O\d+ )", sms.strip())
    treffer = [t.strip() for t in teile if t.startswith(f"O{nummer} ")]
    assert len(treffer) == 1, f"genau ein Ortsteil O{nummer}: {sms!r}"
    return treffer[0]


def _token(zeile: str, kuerzel: str) -> str:
    treffer = re.findall(rf"(?<!\S){kuerzel}\S*", zeile)
    assert len(treffer) == 1, f"genau ein Token {kuerzel} erwartet: {zeile!r}"
    return treffer[0]


# ---------------------------------------------------------------------------
# Helfer _bezug_zelle (AC-1, AC-9, AC-10)
# ---------------------------------------------------------------------------

def test_helfer_schaerfster_stundenwert_text_und_stufe_gleicher_treffer(monkeypatch):
    """Text UND Stufe aus demselben (schaerfsten) Stundenwert, nicht aus dem
    Tagesmittel: Mittel 2017 m waere gelb, schaerfster 1750 m ist orange."""
    from app.ampel import ampel_stufe
    from output.renderers.comparison import _bezug_zelle

    _aktiviert(monkeypatch)
    ort = _ort("Alm", 1800)
    ampel = _ampel_ort(1800)
    assert ampel_stufe(ampel, "freezing_level", 2017) == "yellow", "Vorbedingung: Mittel gelb"

    text, stufe = _bezug_zelle(ort, "freezing_level", "de", ampel=ampel)
    assert text == f"{MINUS}50 m unter Ortshöhe (1750 m)", text
    assert stufe == ampel_stufe(ampel, "freezing_level", 1750) == "orange", stufe

    text_en, stufe_en = _bezug_zelle(ort, "freezing_level", "en", ampel=ampel)
    assert text_en == f"{MINUS}50 m below location elevation (1750 m)", text_en
    assert stufe_en == "orange"


def test_helfer_rueckfall_aggregat_ohne_stundenwerte(monkeypatch):
    """Ohne Stundenwerte der Grenze: relativ zum Tageswert (Aggregat), Stufe
    passt zu genau diesem Wert."""
    from app.ampel import ampel_stufe
    from output.renderers.comparison import _bezug_zelle

    _aktiviert(monkeypatch)
    ort = _ort("Alm", 1800, fz=None)
    ort.freezing_level_m = 2050  # Engine-Tageswert (Vorrang in ``_metric_value``)
    ampel = _ampel_ort(1800)

    text, stufe = _bezug_zelle(ort, "freezing_level", "de", ampel=ampel)
    assert text == "+250 m über Ortshöhe (2050 m)", text
    assert stufe == ampel_stufe(ampel, "freezing_level", 2050) == "yellow", stufe


# ---------------------------------------------------------------------------
# AC-1: Klartext-Uebersicht relativ, DE und EN, schaerfster Wert, U+2212
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lang, negativ, positiv", [
    ("de", f"{MINUS}50 m unter Ortshöhe (1750 m)", "+250 m über Ortshöhe (2050 m)"),
    ("en", f"{MINUS}50 m below location elevation (1750 m)",
     "+250 m above location elevation (2050 m)"),
])
def test_klartext_uebersicht_relativ_de_en_minus_u2212(monkeypatch, lang, negativ, positiv):
    _aktiviert(monkeypatch)
    result = _ergebnis(_ort("Alm", 1800),
                       _ort("Kamm", 1800, fz=FZ_MILD_GRUEN_SCHARF_GELB))
    text = _klartext(result, lang)

    alm = _klartext_zelle(text, "Alm", lang, "freezing_level")
    assert alm == negativ, f"schaerfster Stundenwert (1750 m), nicht Mittel 2017 m: {alm!r}"
    assert "-50" not in alm, f"Minus muss U+2212 sein: {alm!r}"
    kamm = _klartext_zelle(text, "Kamm", lang, "freezing_level")
    assert kamm == positiv, f"schaerfster Stundenwert (2050 m), nicht Mittel 2361 m: {kamm!r}"


def test_gebrochene_ortshoehe_wird_gerundet_klartext_und_sms(monkeypatch):
    """Bezug 1799.6 -> 1800: 2050.4 - 1800 = +250 (ungerundet waere +251);
    die SMS zeigt den absoluten Wert auf ganze Meter."""
    _aktiviert(monkeypatch)
    fz = {h: 2400 for h in range(8, 17)} | {11: 2050.4}
    result = _ergebnis(_ort("Alm", 1799.6, fz=fz))
    assert _klartext_zelle(_klartext(result), "Alm", "de", "freezing_level") == (
        "+250 m über Ortshöhe (2050 m)")
    assert _token(_sms_ortsteil(_sms(result), 1), "FZ") == "FZ2050@11"


# ---------------------------------------------------------------------------
# AC-2: Telegram-Zelle relativ; @h unveraendert ueber die bereinigte Ampel
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lang, soll", [
    ("de", f"Schneefallgrenze {MINUS}120 m unter Ortshöhe (2280 m)"),
    ("en", f"Snow line {MINUS}120 m below location elevation (2280 m)"),
])
@pytest.mark.parametrize("einfach", [False, True], ids=["roh", "einfach"])
def test_telegram_zelle_relativ_und_at_h_unveraendert(monkeypatch, lang, soll, einfach):
    from output.renderers.comparison import _ampel_stunde

    _aktiviert(monkeypatch)
    result = _ergebnis(_ort("Grat", 2400, sl=SL_MIT_NULL))
    formate = {m: True for m in METRIKEN} if einfach else None
    tg = _telegram(result, lang, metric_formats=formate)
    zellen = _telegram_zellen(tg, "Grat")
    assert soll in zellen, f"Zelle exakt {soll!r}: {zellen!r}"
    # Stufe der Wertzeile aus demselben Treffer: 2280 m bei 2400 m ist orange.
    assert _telegram_punkt(tg, "Grat", soll) == "🟠", tg

    # @h (Bestand): ueber ``_ampel_stunde`` mit der bereinigten Ampel, nur bei
    # gelb oder schlechter (1750 m bei 1800 m: orange -> Stunde 11; gruen -> "").
    ampel = _ampel_ort(1800)
    assert _ampel_stunde(_ort("Alm", 1800), "freezing_level", 1750, ampel=ampel) == "@11"
    gruen = _ort("Hoch", 1800, fz={h: 2400 for h in range(8, 17)})
    assert _ampel_stunde(gruen, "freezing_level", 2400, ampel=ampel) == ""


def test_telegram_ohne_preset_unveraendert(monkeypatch):
    """Ohne Preset keine Ampel -> nicht aktiv, Ausgabe byte-gleich zum Bestand."""
    result = _ergebnis(_ort("Grat", 2400, sl=SL_MIT_NULL), _ort("Ohne", None))
    vorher = _telegram(result, preset=None)
    _aktiviert(monkeypatch)
    nachher = _telegram(result, preset=None)
    assert nachher.encode("utf-8") == vorher.encode("utf-8")
    assert "Ortshöhe" not in nachher and "keine Höhe" not in nachher, nachher


# ---------------------------------------------------------------------------
# AC-3: Kompakt ASCII-gefaltet
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lang, soll", [
    ("de", "SL -120 m unter Ortshoehe (2280 m)"),
    ("en", "SL -120 m below location elevation (2280 m)"),
])
def test_kompakt_ascii_gefaltet_minus_und_ortshoehe(monkeypatch, lang, soll):
    _aktiviert(monkeypatch)
    text = _kompakt(_ergebnis(_ort("Grat", 2400, sl=SL_MIT_NULL)), lang)
    zeile = _kompakt_zeile(text, "Grat")
    assert soll in zeile, f"{soll!r} in {zeile!r}"
    assert zeile.isascii() and text.isascii(), f"nur ASCII (kein U+2212, kein Umlaut): {zeile!r}"


# ---------------------------------------------------------------------------
# AC-4: Byte-Budget der Kompakt-Mail bei Maximalbelegung
# ---------------------------------------------------------------------------

def test_kompakt_byte_budget_maximalbelegung(monkeypatch):
    from output.renderers.email.compact_compare import COMPACT_MAX_BYTES, _hinweis

    namen = [f"Sehr langer Ortsname Nummer {i:02d} im Hochgebirge" for i in range(15)]
    result = _ergebnis(*(_ort(n, 2400, sl=SL_MIT_NULL) for n in namen))
    inaktiv = _kompakt(result, enabled_metrics=None)
    _aktiviert(monkeypatch)
    text = _kompakt(result, enabled_metrics=None)

    assert len(text.encode("ascii")) < COMPACT_MAX_BYTES, len(text.encode("ascii"))
    gezeigt = [n for n in namen if any(z.startswith(f"{n}:") for z in text.splitlines())]
    assert gezeigt == namen[:len(gezeigt)] and gezeigt, "Kuerzung nur vom Listenende"
    assert _hinweis(len(namen) - len(gezeigt), "de") in text, "Hinweis nach Bestandsregel"
    for n in gezeigt:
        zeile = _kompakt_zeile(text, n)
        assert zeile.count("Ortshoehe") == 2, f"beide Grenzen relativ, ohne Ueberlauf: {zeile!r}"
        assert "FZ -650 m unter Ortshoehe (1750 m)" in zeile, zeile
        assert zeile.endswith("SL -120 m unter Ortshoehe (2280 m)"), zeile
    inaktiv_gezeigt = sum(1 for n in namen if f"\n{n}:" in f"\n{inaktiv}")
    assert len(gezeigt) <= inaktiv_gezeigt, "laengere Zellen zeigen nie mehr Orte"


# ---------------------------------------------------------------------------
# AC-5: SMS/Premium-SMS SL aus snowfall_limit_hourly
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("premium", [False, True], ids=["sms", "premium_sms"])
def test_sms_sl_aus_snowfall_limit_hourly_tiefstwert_nur_positiv(monkeypatch, premium):
    """Tagesaggregat (MIN) ist -50 und faellt als "kein Wert" weg; die
    Stundenreihe (nur positive Werte) liefert den kleinsten 2280 m."""
    _aktiviert(monkeypatch)
    sms = _sms(_ergebnis(_ort("Grat", 2400, sl=SL_MIT_NULL)), premium=premium)
    assert _token(_sms_ortsteil(sms, 1), "SL") == "SL2280", sms


def test_sms_sl_tiefstwert_bei_mehreren_messpunkten_je_stunde(monkeypatch):
    """Vorlage Skitouren (obere Grenze, schaerfster = hoechster Stundenwert):
    Tageswert 0 = "kein Wert"; Stunde 10 hat 2900 m und 2300 m -> die SMS zeigt
    den kleinsten positiven Wert 2300 m, nicht den schaerfsten."""
    _aktiviert(monkeypatch)
    sl = {h: 2450 for h in range(8, 17)} | {10: 2900, 11: 2600, 12: 0}
    ort = _ort("Grat", 2400, sl=sl, zusatz=((10, 30, {"snowfall_limit_m": 2300}),))
    preset = {**_preset(), "ampel": {"template": "skitouren"}}
    sms = _sms(_ergebnis(ort), preset=preset)
    assert _token(_sms_ortsteil(sms, 1), "SL") == "SL2300", sms


def test_sms_sl_ohne_positiven_wert_ohne_token(monkeypatch):
    _aktiviert(monkeypatch)
    sms = _sms(_ergebnis(_ort("Grat", 2400, sl={h: 0 for h in range(8, 17)} | {13: -50})))
    assert not re.search(r"(?<!\S)SL", _sms_ortsteil(sms, 1)), sms


def test_premium_sms_sl_gleich_sms(monkeypatch):
    _aktiviert(monkeypatch)
    result = _ergebnis(_ort("Grat", 2400, sl=SL_MIT_NULL))
    sms, premium = _sms(result), _sms(result, premium=True)
    assert _token(_sms_ortsteil(premium, 1), "SL") == _token(_sms_ortsteil(sms, 1), "SL") == (
        "SL2280"), (sms, premium)


# ---------------------------------------------------------------------------
# AC-6: Ort ohne Hoehe
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lang, hinweis, hinweis_ascii", [
    ("de", "keine Höhe bekannt, nicht bewertet", "keine Hoehe bekannt, nicht bewertet"),
    ("en", "no elevation known, not rated", "no elevation known, not rated"),
])
def test_ort_ohne_hoehe_hinweis_in_klartext_telegram_kompakt_de_en(
        monkeypatch, lang, hinweis, hinweis_ascii):
    _aktiviert(monkeypatch)
    result = _ergebnis(_ort("Ohne", None, fz=FZ_TIEF_2650_UM_14))

    text = _klartext(result, lang)
    tg_text = _telegram(result, lang)
    tg = _telegram_zellen(tg_text, "Ohne")
    kompakt = _kompakt_zeile(_kompakt(result, lang), "Ohne")
    for metric, kuerzel in (("freezing_level", "FZ"), ("snowfall_limit", "SL")):
        assert _klartext_zelle(text, "Ohne", lang, metric) == hinweis, text
        assert f"{LABEL[(lang, metric)]} {hinweis}" in tg, tg
        assert _telegram_punkt(tg_text, "Ohne", f"{LABEL[(lang, metric)]} {hinweis}") is None
        assert f"{kuerzel} {hinweis_ascii}" in kompakt, kompakt
    assert kompakt.isascii(), kompakt

    # Keine Stufenfarbe: der Helfer liefert zum Hinweis keine Stufe.
    from output.renderers.comparison import _bezug_zelle

    for metric in RELATIV:
        zelle, stufe = _bezug_zelle(result.locations[0], metric, lang, ampel=_ampel_ort(None))
        assert zelle == hinweis and stufe is None, (zelle, stufe)


@pytest.mark.parametrize("premium", [False, True], ids=["sms", "premium_sms"])
def test_ort_ohne_hoehe_sms_wortgleich_wie_mit_hoehe(monkeypatch, premium):
    """#3924: mit und ohne Ortshoehe dieselben absoluten Token, ohne Hinweisstern."""
    _aktiviert(monkeypatch)
    ohne, mit = (_sms(_ergebnis(_ort("Ort", hoehe, fz=FZ_TIEF_2650_UM_14)), premium=premium)
                 for hoehe in (None, 1800))
    teil = _sms_ortsteil(ohne, 1)
    assert _token(teil, "FZ") == "FZ2650@14", ohne
    assert _token(teil, "SL") == "SL2280", ohne
    assert ohne == mit and "*" not in ohne, (ohne, mit)


# ---------------------------------------------------------------------------
# AC-7: zwei Orte, zwei Nutzer -- keine Vermischung
# ---------------------------------------------------------------------------

def test_zwei_orte_zwei_nutzer_keine_vermischung(monkeypatch):
    _aktiviert(monkeypatch)
    # Ein Render mit Ort mit Hoehe (Alm) und Ort ohne Hoehe (Ohne).
    result = _ergebnis(_ort("Alm", 1800), _ort("Ohne", None))
    text, tg, kompakt, sms = _klartext(result), _telegram(result), _kompakt(result), _sms(result)
    assert _klartext_zelle(text, "Alm", "de", "freezing_level") == (
        f"{MINUS}50 m unter Ortshöhe (1750 m)")
    assert _klartext_zelle(text, "Ohne", "de", "freezing_level") == (
        "keine Höhe bekannt, nicht bewertet")
    assert f"Nullgradgrenze {MINUS}50 m unter Ortshöhe (1750 m)" in _telegram_zellen(tg, "Alm")
    assert "Nullgradgrenze keine Höhe bekannt, nicht bewertet" in _telegram_zellen(tg, "Ohne")
    assert "FZ -50 m unter Ortshoehe (1750 m)" in _kompakt_zeile(kompakt, "Alm")
    assert "FZ keine Hoehe bekannt, nicht bewertet" in _kompakt_zeile(kompakt, "Ohne")
    assert _token(_sms_ortsteil(sms, 1), "FZ") == "FZ1750@11", sms
    assert _token(_sms_ortsteil(sms, 2), "FZ") == "FZ1750@11", sms

    # Zwei Nutzer mit demselben Ort (gleiche Kennung), verschiedene Ortshoehe:
    # abwechselnd gerendert, keine Hoehe wandert in den Render des anderen.
    nutzer_a = _ergebnis(_ort("Hof", 1800, ort_id="gemeinsam"))
    nutzer_b = _ergebnis(_ort("Hof", 2400, ort_id="gemeinsam"))
    a1, b, a2 = _klartext(nutzer_a), _klartext(nutzer_b), _klartext(nutzer_a)
    assert a1 == a2, "Render von Nutzer B veraendert Nutzer A nicht"
    assert _klartext_zelle(a1, "Hof", "de", "freezing_level") == (
        f"{MINUS}50 m unter Ortshöhe (1750 m)")
    assert _klartext_zelle(b, "Hof", "de", "freezing_level") == (
        f"{MINUS}650 m unter Ortshöhe (1750 m)")


# ---------------------------------------------------------------------------
# AC-8: inaktiv byte-gleich
# ---------------------------------------------------------------------------

def test_inaktiv_alle_orte_ausgaben_byte_gleich():
    """Ohne Patch: Ortshoehe (Marker ``bezug_m``) und Schneefall-Stundenreihe
    aendern keinen Kanal; Bestandsformat absolut; Goldens unveraendert."""
    from output.renderers.channel_layout import CHANNEL_LIMITS
    from tests.golden.test_orte_kompakt_golden import _datei, render_kompakt
    from tests.helpers.vergleichs_mail_fixture import TRENNER, golden_pfad, render_kanaele

    mit = _ergebnis(_ort("Alm", 1800, sl=SL_MIT_NULL))
    ohne = _ergebnis(_ort("Alm", None, sl=SL_MIT_NULL))
    for kanal in (_klartext, _telegram, _kompakt, _sms,
                  lambda r: _sms(r, premium=True)):
        a, b = kanal(mit), kanal(ohne)
        assert a.encode("utf-8") == b.encode("utf-8"), f"Hoehe aendert inaktiv: {a!r} != {b!r}"
    assert _klartext_zelle(_klartext(mit), "Alm", "de", "freezing_level") == "2017 m"
    sms = _sms(mit)
    assert _token(sms, "FZ") == "FZ1750@11" and _token(sms, "SL") == "SL-50", sms
    assert "*" not in sms and "Ortshoehe" not in _kompakt(mit), sms
    assert CHANNEL_LIMITS["premium_sms"]["max_chars"] == 153

    for lang in ("de", "en"):
        soll = golden_pfad(_datei(lang)).read_text(encoding="utf-8")
        assert render_kompakt(lang).encode("utf-8") == soll.encode("utf-8")
        _html, text = render_mail(lang)
        assert text == golden_pfad(f"ortsvergleich_3orte.{lang}.txt").read_text(encoding="utf-8")
        assert TRENNER.join(render_kanaele(lang)) == golden_pfad(
            f"telegram_sms.{lang}.txt").read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# AC-9: Rueckfall Aggregat ohne Stundenwerte
# ---------------------------------------------------------------------------

def test_rueckfall_aggregat_uebersicht_relativ_sms_ohne_fz_wert(monkeypatch):
    _aktiviert(monkeypatch)
    ort = _ort("Alm", 1800, fz=None)
    ort.freezing_level_m = 2050  # nur Tageswert (Engine), keine Stundenreihe
    result = _ergebnis(ort)
    assert _klartext_zelle(_klartext(result), "Alm", "de", "freezing_level") == (
        "+250 m über Ortshöhe (2050 m)")
    assert "Nullgradgrenze +250 m über Ortshöhe (2050 m)" in _telegram_zellen(
        _telegram(result), "Alm")
    sms = _sms(result)
    assert not re.search(r"(?<!\S)FZ[+\-]?\d", sms), f"kein FZ-Wert ohne Stundenwert: {sms!r}"


def test_rueckfall_aggregat_kein_wert_bleibt_ohne_wert(monkeypatch):
    """Alle SL-Stundenwerte <= 0 (ADR-0127: "kein Wert"), Aggregat -50: der
    Rueckfall bildet daraus keinen relativen Text, sondern dieselbe Zelle wie
    bei fehlendem Wert, ohne Stufe und ohne Ampelpunkt."""
    from output.metric_format import NO_VALUE
    from output.renderers.comparison import _bezug_zelle

    _aktiviert(monkeypatch)
    ort = _ort("Grat", 2400, sl={h: 0 for h in range(8, 17)} | {13: -50})
    result = _ergebnis(ort)

    assert _bezug_zelle(ort, "snowfall_limit", "de", ampel=_ampel_ort(2400)) == (None, None)
    assert _klartext_zelle(_klartext(result), "Grat", "de", "snowfall_limit") == NO_VALUE
    tg = _telegram(result)
    sl = [(p, z) for p, z in _telegram_wertzeilen(tg, "Grat") if z.startswith("Schneefallgrenze")]
    assert not sl, f"keine Schneefallgrenze-Wertzeile ohne Wert: {sl!r}"
    assert "unter Ortshöhe (-" not in tg and f"({MINUS}50 m)" not in tg, tg
    zeile = _kompakt_zeile(_kompakt(result), "Grat")
    assert re.search(r"(?<!\S)SL -(?:\s|$)", zeile), f"SL wie ohne Wert ('-'): {zeile!r}"


# ---------------------------------------------------------------------------
# AC-10: Kanal-Paritaet -- gleiche Stufe trotz mildem Tagesmittel
# ---------------------------------------------------------------------------

def test_kanal_paritaet_gleiche_stufe_trotz_mildem_tagesmittel(monkeypatch):
    """Tagesmittel 2017 m (gelb), schaerfster Stundenwert 1750 m (orange) bei
    1800 m: alle Kanaele zeigen denselben Wert, also dieselbe Stufe orange."""
    from app.ampel import ampel_stufe
    from output.renderers.comparison import _ampel_stunde

    _aktiviert(monkeypatch)
    ort = _ort("Alm", 1800)
    result = _ergebnis(ort)
    ampel = _ampel_ort(1800)

    assert _klartext_zelle(_klartext(result), "Alm", "de", "freezing_level") == (
        f"{MINUS}50 m unter Ortshöhe (1750 m)")
    tg = _telegram(result)
    tg_zelle = f"Nullgradgrenze {MINUS}50 m unter Ortshöhe (1750 m)"
    assert tg_zelle in _telegram_zellen(tg, "Alm"), tg
    assert _telegram_punkt(tg, "Alm", tg_zelle) == "🟠", "Telegram-Stufe orange wie die SMS"
    assert "FZ -50 m unter Ortshoehe (1750 m)" in _kompakt_zeile(_kompakt(result), "Alm")
    for premium in (False, True):
        assert _token(_sms_ortsteil(_sms(result, premium=premium), 1), "FZ") == "FZ1750@11"

    from output.renderers.comparison import _bezug_zelle

    _text, stufe = _bezug_zelle(ort, "freezing_level", "de", ampel=ampel)
    sms_stufe = ampel_stufe(ampel, "freezing_level", 1750)
    assert stufe == sms_stufe == "orange", (stufe, sms_stufe)
    assert _ampel_stunde(ort, "freezing_level", 1750, ampel=ampel) == "@11"
