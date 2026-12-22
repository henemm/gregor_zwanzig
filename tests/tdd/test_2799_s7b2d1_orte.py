"""#3925 (#2799 S7b2f2c): Orte Klartext, Telegram und Kompakt zeigen Nullgrad-
und Schneefallgrenze absolut in Metern ueber Meer („2280 m"); die Faerbung
bleibt intern relativ zur Ortshoehe. Orte-SMS und -Premium-SMS seit #3924.

SPEC: docs/specs/fast/feat-3925-orte-absolut.md (AC-1 bis AC-7; HTML und
Validator: ``test_2799_s7b2d2_orte_html.py``), SMS:
docs/specs/fast/feat-3924-telegram-sms-absolut.md (AC-1, AC-7, Nebenwirkung).

Gezeigte Zahl: der schaerfste Stundenwert, wenn er gelb oder schlechter ist,
sonst der Tiefstwert; seit #3934 gilt das in der SMS genauso. Die Stufe gehoert immer
zur gezeigten Zahl. Ort ohne Hoehe: Tagesgrenze ohne Stufe und ohne Hinweis.

Bis zur Aktivierung (#3926) stehen beide Metriken nicht in ``AMPEL_LESER``;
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
METRIKEN = ["temp_max", "freezing_level", "snowfall_limit"]
#: Texte der abgeloesten relativen Anzeige (Umlaut und ASCII-Faltung).
ABSTANDSTEXT = re.compile(
    r"Ortsh(?:ö|oe)he|location elevation|keine H(?:ö|oe)he bekannt|no elevation known")

#: Nullgradgrenze je Ortszeit-Stunde: Tagesmittel 2017 m (bei 1800 m gelb),
#: schaerfster Stundenwert 1750 m um 11 Uhr (orange).
FZ_MILD_GELB_SCHARF_ORANGE = {8: 2050, 9: 2050, 10: 2050, 11: 1750, 12: 2050,
                              13: 2050, 14: 2050, 15: 2050, 16: 2050}
#: Nullgradgrenze: Tagesmittel 2361 m (bei 1800 m gruen), schaerfster 2050 m (gelb).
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


def _kompakt(result, lang: str = "de", *, enabled_metrics=METRIKEN,
             preset: dict | None = None) -> str:
    from output.renderers.email.compact_compare import render_compare_compact

    with freeze_time(JETZT_UTC):
        return render_compare_compact(result, preset=preset or _preset(), lang=lang,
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


def _kompakt_zellen(zeile: str) -> tuple[str, str]:
    """(Nullgrad-, Schneefall-Zelle) einer Kompakt-Ortszeile; beide Grenzen
    stehen in der Auswahl der Tests am Zeilenende (``... FZ x SL y``)."""
    treffer = re.search(r"(?<!\S)FZ (.+?) SL (.+)$", zeile)
    assert treffer, f"Kompakt-Ortszeile endet auf FZ/SL: {zeile!r}"
    return treffer.group(1), treffer.group(2)


def _ohne_abstandstext(*ausgaben: str) -> None:
    for ausgabe in ausgaben:
        treffer = ABSTANDSTEXT.search(ausgabe)
        assert treffer is None, f"Abstandstext {treffer.group(0)!r} in {ausgabe!r}"


# ---------------------------------------------------------------------------
# Helfer _bezug_zelle (AC-3, AC-7)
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

    for lang in ("de", "en"):
        assert _bezug_zelle(ort, "freezing_level", lang, ampel=ampel) == ("1750 m", "orange"), lang


def test_helfer_stufe_gehoert_zur_gerundeten_zahl(monkeypatch):
    """1799,6 m bei Ortshoehe 1800 m: gezeigt wird „1800 m", und 1800 m ist
    gelb (orange erst <1800); der ungerundete Wert waere orange."""
    from output.renderers.comparison import _bezug_zelle

    _aktiviert(monkeypatch)
    ort = _ort("Alm", 1800, fz={h: 2400 for h in range(8, 17)} | {11: 1799.6})
    assert _bezug_zelle(ort, "freezing_level", "de", ampel=_ampel_ort(1800)) == (
        "1800 m", "yellow")


def test_helfer_rueckfall_aggregat_ohne_stundenwerte(monkeypatch):
    """Ohne Stundenwerte der Grenze: der Tageswert (Aggregat), Stufe passt zu
    genau diesem Wert."""
    from app.ampel import ampel_stufe
    from output.renderers.comparison import _bezug_zelle

    _aktiviert(monkeypatch)
    ort = _ort("Alm", 1800, fz=None)
    ort.freezing_level_m = 2050  # Engine-Tageswert (Vorrang in ``_metric_value``)
    ampel = _ampel_ort(1800)

    text, stufe = _bezug_zelle(ort, "freezing_level", "de", ampel=ampel)
    assert text == "2050 m", text
    assert stufe == ampel_stufe(ampel, "freezing_level", 2050) == "yellow", stufe


# ---------------------------------------------------------------------------
# AC-2/AC-3: Klartext-Uebersicht absolut, DE und EN, schaerfster Wert
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lang", ["de", "en"])
def test_klartext_uebersicht_absolut_de_en_schaerfster_wert(monkeypatch, lang):
    _aktiviert(monkeypatch)
    result = _ergebnis(_ort("Alm", 1800),
                       _ort("Kamm", 1800, fz=FZ_MILD_GRUEN_SCHARF_GELB),
                       _ort("Grat", 2400, sl=SL_POSITIV))
    text = _klartext(result, lang)

    alm = _klartext_zelle(text, "Alm", lang, "freezing_level")
    assert alm == "1750 m", f"schaerfster Stundenwert (1750 m), nicht Mittel 2017 m: {alm!r}"
    kamm = _klartext_zelle(text, "Kamm", lang, "freezing_level")
    assert kamm == "2050 m", f"schaerfster Stundenwert (2050 m), nicht Mittel 2361 m: {kamm!r}"
    assert _klartext_zelle(text, "Grat", lang, "snowfall_limit") == "2280 m"
    _ohne_abstandstext(text)


def test_gebrochene_werte_auf_ganze_meter_klartext_und_sms(monkeypatch):
    """Ortshoehe 1799.6 m, Stundenwert 2050.4 m: Klartext und SMS zeigen
    denselben absoluten Wert auf ganze Meter."""
    _aktiviert(monkeypatch)
    fz = {h: 2400 for h in range(8, 17)} | {11: 2050.4}
    result = _ergebnis(_ort("Alm", 1799.6, fz=fz))
    assert _klartext_zelle(_klartext(result), "Alm", "de", "freezing_level") == "2050 m"
    assert _token(_sms_ortsteil(_sms(result), 1), "FZ") == "FZ2050@11"


# ---------------------------------------------------------------------------
# AC-2: Telegram-Zelle absolut; @h unveraendert ueber die bereinigte Ampel
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lang, soll", [
    ("de", "Schneefallgrenze 2280 m"), ("en", "Snow line 2280 m"),
])
@pytest.mark.parametrize("einfach", [False, True], ids=["roh", "einfach"])
def test_telegram_zelle_absolut_und_at_h_unveraendert(monkeypatch, lang, soll, einfach):
    from output.renderers.comparison import _ampel_stunde

    _aktiviert(monkeypatch)
    result = _ergebnis(_ort("Grat", 2400, sl=SL_MIT_NULL))
    formate = {m: True for m in METRIKEN} if einfach else None
    tg = _telegram(result, lang, metric_formats=formate)
    zellen = _telegram_zellen(tg, "Grat")
    assert soll in zellen, f"Zelle exakt {soll!r}: {zellen!r}"
    # Stufe der Wertzeile aus demselben Treffer: 2280 m bei 2400 m ist orange.
    assert _telegram_punkt(tg, "Grat", soll) == "🟠", tg
    _ohne_abstandstext(tg)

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
# AC-2: Kompakt absolut, nur ASCII
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lang", ["de", "en"])
def test_kompakt_absolut_nur_ascii(monkeypatch, lang):
    _aktiviert(monkeypatch)
    text = _kompakt(_ergebnis(_ort("Grat", 2400, sl=SL_MIT_NULL)), lang)
    zeile = _kompakt_zeile(text, "Grat")
    assert _kompakt_zellen(zeile) == ("1750 m", "2280 m"), zeile
    assert text.isascii(), f"nur ASCII: {text!r}"
    _ohne_abstandstext(text)


# ---------------------------------------------------------------------------
# AC-2: Byte-Budget der Kompakt-Mail bei Maximalbelegung
# ---------------------------------------------------------------------------

def test_kompakt_byte_budget_maximalbelegung(monkeypatch):
    from output.renderers.email.compact_compare import COMPACT_MAX_BYTES, _hinweis

    namen = [f"Sehr langer Ortsname Nummer {i:02d} im Hochgebirge" for i in range(15)]
    result = _ergebnis(*(_ort(n, 2400, sl=SL_MIT_NULL) for n in namen))
    _aktiviert(monkeypatch)
    text = _kompakt(result, enabled_metrics=None)

    assert len(text.encode("ascii")) < COMPACT_MAX_BYTES, len(text.encode("ascii"))
    gezeigt = [n for n in namen if any(z.startswith(f"{n}:") for z in text.splitlines())]
    assert 0 < len(gezeigt) < len(namen), "Vorbedingung: Budget kuerzt wirklich"
    assert gezeigt == namen[:len(gezeigt)], "Kuerzung nur vom Listenende"
    assert _hinweis(len(namen) - len(gezeigt), "de") in text, "Hinweis nach Bestandsregel"
    for n in gezeigt:
        zeile = _kompakt_zeile(text, n)
        assert re.search(r"(?<!\S)FZ 1750 m(?!\S)", zeile), f"Zelle ganz, ohne Abstand: {zeile!r}"
        assert zeile.endswith(" SL 2280 m"), f"Zeile nicht angeschnitten: {zeile!r}"
    _ohne_abstandstext(text)


# ---------------------------------------------------------------------------
# SMS/Premium-SMS (#3924, Bestand): SL aus snowfall_limit_hourly
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("premium", [False, True], ids=["sms", "premium_sms"])
def test_sms_sl_aus_snowfall_limit_hourly_tiefstwert_nur_positiv(monkeypatch, premium):
    """Tagesaggregat (MIN) ist -50 und faellt als "kein Wert" weg; die
    Stundenreihe (nur positive Werte) liefert den kleinsten 2280 m."""
    _aktiviert(monkeypatch)
    sms = _sms(_ergebnis(_ort("Grat", 2400, sl=SL_MIT_NULL)), premium=premium)
    assert _token(_sms_ortsteil(sms, 1), "SL") == "SL2280", sms


def test_sms_sl_mehrere_messpunkte_je_stunde_skitouren_schaerfster(monkeypatch):
    """Vorlage Skitouren (obere Grenze, schaerfster = hoechster Stundenwert):
    Stunde 10 hat 2900 m und 2300 m, die SMS behaelt je Stunde den kleinsten
    (#3934, Known Limitations). Schaerfster der Stundenreihe ist dann 2600 m um
    11 Uhr (gelb ab 2400 m), nicht der Tiefstwert 2300 m."""
    _aktiviert(monkeypatch)
    sl = {h: 2450 for h in range(8, 17)} | {10: 2900, 11: 2600, 12: 0}
    ort = _ort("Grat", 2400, sl=sl, zusatz=((10, 30, {"snowfall_limit_m": 2300}),))
    preset = {**_preset(), "ampel": {"template": "skitouren"}}
    sms = _sms(_ergebnis(ort), preset=preset)
    assert _token(_sms_ortsteil(sms, 1), "SL") == "SL2600", sms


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
# AC-5: Ort ohne Hoehe
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lang", ["de", "en"])
def test_ort_ohne_hoehe_tagesgrenze_ohne_stufe_klartext_telegram_kompakt_de_en(monkeypatch, lang):
    """Tiefstwert des Tages (2650 m / 2280 m), dieselbe Zahl wie in der SMS,
    ohne Ampelpunkt, ohne Stufe und ohne Hinweistext."""
    from output.renderers.comparison import _bezug_zelle

    _aktiviert(monkeypatch)
    ort = _ort("Ohne", None, fz=FZ_TIEF_2650_UM_14)
    result = _ergebnis(ort)
    text, tg, kompakt = _klartext(result, lang), _telegram(result, lang), _kompakt(result, lang)
    teil = _sms_ortsteil(_sms(result), 1)

    for metric, soll, token in (("freezing_level", "2650 m", "FZ2650@14"),
                                ("snowfall_limit", "2280 m", "SL2280")):
        assert _klartext_zelle(text, "Ohne", lang, metric) == soll, text
        assert _telegram_punkt(tg, "Ohne", f"{LABEL[(lang, metric)]} {soll}") is None
        assert _bezug_zelle(ort, metric, lang, ampel=_ampel_ort(None)) == (soll, None)
        assert _token(teil, token[:2]) == token, teil
    assert _kompakt_zellen(_kompakt_zeile(kompakt, "Ohne")) == ("2650 m", "2280 m"), kompakt
    _ohne_abstandstext(text, tg, kompakt)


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
# AC-3: zwei Orte, zwei Nutzer -- keine Vermischung
# ---------------------------------------------------------------------------

def test_zwei_orte_zwei_nutzer_keine_vermischung(monkeypatch):
    _aktiviert(monkeypatch)
    # Derselbe Verlauf an drei Orten in beiden Reihenfolgen: ueberall 1750 m,
    # die Stufe je Ort aus seiner Hoehe (1800 m orange, 2400 m rot, ohne: keine).
    orte = [_ort("Alm", 1800), _ort("Grat", 2400), _ort("Ohne", None)]
    punkte = {"Alm": "🟠", "Grat": "🔴", "Ohne": None}
    zelle = "Nullgradgrenze 1750 m"
    for folge in (orte, orte[::-1]):
        result = _ergebnis(*folge)
        text, tg, kompakt, sms = (_klartext(result), _telegram(result), _kompakt(result),
                                  _sms(result))
        for nummer, ort in enumerate((o.location.name for o in folge), start=1):
            assert _klartext_zelle(text, ort, "de", "freezing_level") == "1750 m", ort
            assert _telegram_punkt(tg, ort, zelle) == punkte[ort], (ort, tg)
            assert _kompakt_zellen(_kompakt_zeile(kompakt, ort))[0] == "1750 m", kompakt
            assert _token(_sms_ortsteil(sms, nummer), "FZ") == "FZ1750@11", sms

    # Zwei Nutzer mit demselben Ort (gleiche Kennung), verschiedene Ortshoehe:
    # abwechselnd gerendert, keine Hoehe wandert in den Render des anderen
    # (sichtbar an der Stufe; HTML: ``test_html_zwei_nutzer_...``).
    nutzer_a = _ergebnis(_ort("Hof", 1800, ort_id="gemeinsam"))
    nutzer_b = _ergebnis(_ort("Hof", 2400, ort_id="gemeinsam"))
    a1, b, a2 = _telegram(nutzer_a), _telegram(nutzer_b), _telegram(nutzer_a)
    assert a1 == a2, "Render von Nutzer B veraendert Nutzer A nicht"
    assert _telegram_punkt(a1, "Hof", zelle) == "🟠", a1
    assert _telegram_punkt(b, "Hof", zelle) == "🔴", b


# ---------------------------------------------------------------------------
# AC-1: inaktiv byte-gleich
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
# AC-7: Rueckfall Aggregat ohne Stundenwerte
# ---------------------------------------------------------------------------

def test_rueckfall_aggregat_uebersicht_tageswert_mit_stufe_sms_ohne_fz_wert(monkeypatch):
    _aktiviert(monkeypatch)
    ort = _ort("Alm", 1800, fz=None)
    ort.freezing_level_m = 2050  # nur Tageswert (Engine), keine Stundenreihe
    result = _ergebnis(ort)
    assert _klartext_zelle(_klartext(result), "Alm", "de", "freezing_level") == "2050 m"
    tg = _telegram(result)
    assert _telegram_punkt(tg, "Alm", "Nullgradgrenze 2050 m") == "🟡", tg
    assert _kompakt_zellen(_kompakt_zeile(_kompakt(result), "Alm"))[0] == "2050 m"
    sms = _sms(result)
    assert not re.search(r"(?<!\S)FZ[+\-]?\d", sms), f"kein FZ-Wert ohne Stundenwert: {sms!r}"


@pytest.mark.parametrize("hoehe", [2400, None], ids=["mit_hoehe", "ohne_hoehe"])
def test_rueckfall_aggregat_kein_wert_bleibt_ohne_wert(monkeypatch, hoehe):
    """Alle SL-Stundenwerte <= 0 (ADR-0127: "kein Wert"), Aggregat -50:
    dieselbe Ausgabe wie bei fehlendem Wert, ohne Stufe und ohne Ampelpunkt,
    auch beim Ort ohne Hoehe."""
    from output.metric_format import NO_VALUE
    from output.renderers.comparison import _bezug_zelle

    _aktiviert(monkeypatch)
    ort = _ort("Grat", hoehe, sl={h: 0 for h in range(8, 17)} | {13: -50})
    result, fehlend = _ergebnis(ort), _ergebnis(_ort("Grat", hoehe, sl=None))

    assert _bezug_zelle(ort, "snowfall_limit", "de", ampel=_ampel_ort(hoehe)) == (None, None)
    for r in (result, fehlend):
        assert _klartext_zelle(_klartext(r), "Grat", "de", "snowfall_limit") == NO_VALUE
    tg = _telegram(result)
    sl = [(p, z) for p, z in _telegram_wertzeilen(tg, "Grat") if z.startswith("Schneefallgrenze")]
    assert not sl, f"keine Schneefallgrenze-Wertzeile ohne Wert: {sl!r}"
    assert tg == _telegram(fehlend)
    kompakt = _kompakt(result)
    assert _kompakt_zellen(_kompakt_zeile(kompakt, "Grat"))[1] == "-", kompakt
    assert kompakt == _kompakt(fehlend)


# ---------------------------------------------------------------------------
# AC-3: Kanal-Paritaet -- gleiche Zahl und Stufe trotz mildem Tagesmittel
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

    assert _klartext_zelle(_klartext(result), "Alm", "de", "freezing_level") == "1750 m"
    tg = _telegram(result)
    assert _telegram_punkt(tg, "Alm", "Nullgradgrenze 1750 m") == "🟠", tg
    assert _kompakt_zellen(_kompakt_zeile(_kompakt(result), "Alm"))[0] == "1750 m"
    for premium in (False, True):
        assert _token(_sms_ortsteil(_sms(result, premium=premium), 1), "FZ") == "FZ1750@11"

    from output.renderers.comparison import _bezug_zelle

    _text, stufe = _bezug_zelle(ort, "freezing_level", "de", ampel=ampel)
    sms_stufe = ampel_stufe(ampel, "freezing_level", 1750)
    assert stufe == sms_stufe == "orange", (stufe, sms_stufe)
    assert _ampel_stunde(ort, "freezing_level", 1750, ampel=ampel) == "@11"
