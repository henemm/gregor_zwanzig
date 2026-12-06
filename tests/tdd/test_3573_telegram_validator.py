"""#3573 (S3 von Epic #3090): Kanal-Validator Telegram, Trip.

SPEC: docs/specs/modules/feat_3573_kanal_pruefung_s3_telegram_trip.md (AC-1 bis AC-8)

Pruefling: ``.claude/hooks/kanal_validator.py --kanal telegram`` als Unterprozess
(wie im Betrieb). Ist-Texte aus dem ECHTEN Renderer
(``TripReportFormatter.format_email(...).telegram_bubbles`` bzw. ``sms_text`` im
Kurzstil), Konfiguration = das rohe Trip-JSON, das der Renderer bekam. Das Soll
leitet der Validator selbst aus ``placements.rows`` und dem statischen Register
ab. Verstoesse entstehen durch gezielte Verfaelschung eines gueltigen Textes.
Kein Mock()/patch().

CLI-Vertrag, den diese Tests festschreiben
------------------------------------------
    kanal_validator.py --kanal telegram --konfig PFAD
                       (--text-datei PFAD | --mitschrift PFAD [--user-id U] [--seit ISO])
                       --lang de|en [--kontext route] [--log-dir DIR]

* ``--text-datei`` traegt die Bubbles getrennt durch eine Zeile ``---``; im
  Mitschrift-Modus sind es alle Telegram-Eintraege des Nutzers ab ``--seit``.
* Exit 0 bestanden, 1 Verstoss (Meldung nennt die Zeile), 2 Lade-/Argumentfehler
  (auch: ``--lang`` fehlt im ausfuehrlichen Stil, ``--kontext vergleich|orte`` mit
  Trip-Konfiguration (#3574), kein Telegram-Eintrag).
* Kurzstil (``report_config.telegram_style == "kurzform"``): die eine Nachricht
  ist der SMS-Text zur SMS-Liste und wird mit den SMS-Regeln geprueft.
"""
from __future__ import annotations

import copy
import html
import re
from pathlib import Path

import pytest

from output.renderers.trip_report import TripReportFormatter
from tests.tdd._einstellung_auslieferung_fixtures import (
    STAGE_NAME, TZ, night_weather, segment,
)
from tests.tdd.test_3099_sms_resolver import GRUNDAUSWAHL, _liste, _mc, _trip, _trip_dict
from tests.tdd.test_3571_kanal_validator import (
    _bestanden, _mitschrift, _pruefe, _texte, _verstoss,
)

BUBBLE_SEP = "\n---\n"

#: Telegram-Liste: andere Folge als die Grundauswahl, Teilmenge (5 Zeilen).
TG_FUENF = ["cloud_total", "precipitation", "gust", "wind", "temperature"]
#: 7 Zeilen (kein Hinweis) und 10 Zeilen (Hinweis +3), Folge ungleich Katalog.
TG_SIEBEN = ["precipitation", "gust", "wind", "temperature", "cloud_total", "rain_probability",
             "thunder"]
TG_ZEHN = ["rain_probability", "gust", "precipitation", "temperature", "wind", "thunder",
           "cloud_total", "uv_index", "humidity", "wind_direction"]

KUERZEL = {"gust": "G", "temperature": "T", "rain_probability": "PR", "wind": "W",
           "wind_direction": "WD", "thunder": "TH", "cloud_total": "CT",
           "precipitation": "R", "uv_index": "UV", "humidity": "HU"}


# ---------------------------------------------------------------------------
# Echter Renderer
# ---------------------------------------------------------------------------

def _telegram_daten(zeilen: list) -> dict:
    """Trip-JSON mit Telegram-Liste. ``zeilen``: ``mid`` oder ``(mid, fmt)`` mit
    ``fmt`` in ``None | "raw" | "simplified"``. Die Tabelle ``placements`` kommt wie
    bei einer gespeicherten Konfiguration zustande (#3237): Zeilenfolge = Folge der
    Telegram-Liste, Haken ``telegram`` nur dort, ``formats.telegram`` je Zeile."""
    from tests.helpers.tabelle_aus_wunsch import tabelle

    eintraege = []
    for i, z in enumerate(zeilen):
        mid, fmt = (z, None) if isinstance(z, str) else z
        eintraege.append(_mc(mid, i, fmt))
    grund = _liste(list(dict.fromkeys(GRUNDAUSWAHL + [e["metric_id"] for e in eintraege])))
    d = _trip_dict(None, grund=grund)
    # Die Golden-Datei steht auf Kurzstil; hier gilt der ausfuehrliche Stil.
    d["report_config"] = {**(d.get("report_config") or {}), "send_telegram": True,
                          "telegram_style": "rich"}
    dc = d["display_config"]
    dc["channel_layouts"] = {"telegram": eintraege}
    dc["placements"] = tabelle(dc, "trip", listen={"telegram": eintraege, "outlook": []},
                               folge=[e["metric_id"] for e in eintraege])
    return d


def _bubbles(data: dict, *, lang: str = "de", report_type: str = "evening") -> list[str]:
    data = {k: v for k, v in data.items() if k != "_lang"}
    trip = _trip(copy.deepcopy(data))
    return TripReportFormatter().format_email(
        [segment()], trip_name="Issue3573", report_type=report_type,
        night_weather=night_weather(), display_config=trip.display_config,
        stage_name=STAGE_NAME, tz=TZ, trip=trip, lang=lang,
    ).telegram_bubbles


def _text(bubbles: list[str]) -> str:
    return BUBBLE_SEP.join(bubbles)


def _pruefe_tg(tmp_path: Path, data: dict, bubbles: list[str], *, lang: str | None = "de",
               extra: list[str] | None = None):
    return _pruefe(tmp_path, "telegram", data, _text(bubbles), lang=lang, extra=extra)


def _gueltig(zeilen: list, *, lang: str = "de") -> tuple[dict, list[str]]:
    data = _telegram_daten(zeilen)
    return data, _bubbles(data, lang=lang)


#: Ueberschrift der Uebersicht in der ersten Nachricht (#3712, ADR-0136; vorher eigene
#: Bubble "Kurzübersicht" mit Kuerzelzeilen).
BLICK = {"de": "<b>Auf einen Blick</b>", "en": "<b>At a glance</b>"}
_TAGS = re.compile(r"<[^>]+>")
_PUNKTE = ("🟡 ", "🟠 ", "🔴 ")


def _uebersicht_index(bubbles: list[str]) -> int:
    for i, b in enumerate(bubbles):
        if any(k in b.split("\n") for k in BLICK.values()):
            return i
    raise AssertionError(f"keine Uebersicht 'Auf einen Blick': {bubbles}")


def _tabelle_index(bubbles: list[str]) -> int:
    """Erste Segment-Tabelle (die erste Nachricht und der Ausblick sind keine)."""
    return next(i for i, b in enumerate(bubbles) if "<pre>\n" in b)


def _ersetze_bubble(bubbles: list[str], i: int, neu: str) -> list[str]:
    return bubbles[:i] + [neu] + bubbles[i + 1:]


def _uebersicht_zeilen(bubbles: list[str]) -> tuple[int, list[str]]:
    i = _uebersicht_index(bubbles)
    return i, bubbles[i].split("\n")


def _blick_bereich(zeilen: list[str]) -> range:
    """Zeilen-Indizes der Wertzeilen unter "Auf einen Blick" (bis Leerzeile/Block)."""
    start = next(n for n, z in enumerate(zeilen) if z in BLICK.values()) + 1
    ende = next((n for n in range(start, len(zeilen))
                 if not zeilen[n].strip() or zeilen[n].startswith("<blockquote")), len(zeilen))
    return range(start, ende)


def _klar(zeile: str) -> str:
    k = html.unescape(_TAGS.sub("", zeile))
    return next((k[len(p):] for p in _PUNKTE if k.startswith(p)), k)


def _wertzeile_von(mid: str, lang: str = "de") -> str:
    """Anfang der Wertzeile einer Groesse im Klartext: "Symbol Label"."""
    from app.metric_catalog import get_metric

    return f"{get_metric(mid).symbol} {get_metric(mid).label(lang)}"


def _blick_index(zeilen: list[str], mid: str, lang: str = "de") -> int:
    kopf = _wertzeile_von(mid, lang)
    treffer = [n for n in _blick_bereich(zeilen)
               if _klar(zeilen[n]) == kopf or _klar(zeilen[n]).startswith(kopf + " ")]
    assert len(treffer) == 1, f"genau eine Wertzeile {kopf!r} erwartet: {zeilen}"
    return treffer[0]


def _blick_mids(bubbles: list[str], lang: str) -> list[str]:
    """Groessen der Wertzeilen unter "Auf einen Blick" in Textfolge."""
    from app.metric_catalog import get_all_metrics

    _i, zeilen = _uebersicht_zeilen(bubbles)
    mids = sorted((m.id for m in get_all_metrics()), key=lambda m: -len(_wertzeile_von(m, lang)))
    out = []
    for n in _blick_bereich(zeilen):
        k = _klar(zeilen[n])
        out.append(next(m for m in mids if k == _wertzeile_von(m, lang)
                        or k.startswith(_wertzeile_von(m, lang) + " ")))
    return out


def _block_neu(bubble: str, zeilen_neu) -> str:
    """Ersetzt die Zeilen im aufklappbaren Block (``zeilen_neu(alt) -> neu``)."""
    vor, _, rest = bubble.partition("<blockquote expandable>")
    innen, _, nach = rest.partition("</blockquote>")
    return f"{vor}<blockquote expandable>{chr(10).join(zeilen_neu(innen.split(chr(10))))}</blockquote>{nach}"


# ═══════════ AC-1: Kurzuebersicht = alle Zeilen der Telegram-Liste ═══════════


@pytest.mark.parametrize("zeilen", [
    TG_FUENF,
    TG_SIEBEN,
    TG_ZEHN,
    list(reversed(TG_FUENF)),
    [("cloud_total", "raw"), ("rain_probability", "simplified"), "wind", "gust"],
], ids=["fuenf", "sieben", "zehn", "fuenf_umgekehrt", "roh_einfach_gemischt"])
@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("report_type", ["morning", "evening"])
def test_ac1_richtiges_briefing_besteht(tmp_path, zeilen, lang, report_type):
    """AC-1: gespeicherte Telegram-Liste (Folge ungleich Katalog) und das dazu
    gerenderte Briefing -> Exit 0, in DE und EN, morgens und abends."""
    data = _telegram_daten(zeilen)
    bubbles = _bubbles(data, lang=lang, report_type=report_type)
    _bestanden(_pruefe_tg(tmp_path, data, bubbles, lang=lang), _text(bubbles))


def test_ac1_falsche_folge(tmp_path):
    data, bubbles = _gueltig(TG_FUENF)
    i, zeilen = _uebersicht_zeilen(bubbles)
    a, b = _blick_index(zeilen, "precipitation"), _blick_index(zeilen, "gust")
    zeilen[a], zeilen[b] = zeilen[b], zeilen[a]
    lauf = _pruefe_tg(tmp_path, data, _ersetze_bubble(bubbles, i, "\n".join(zeilen)))
    _verstoss(lauf, nennt=("Reihenfolge", "precipitation", "gust"))


def test_ac1_fehlende_zeile(tmp_path):
    data, bubbles = _gueltig(TG_FUENF)
    i, zeilen = _uebersicht_zeilen(bubbles)
    ohne = zeilen[:_blick_index(zeilen, "gust")] + zeilen[_blick_index(zeilen, "gust") + 1:]
    assert len(ohne) == len(zeilen) - 1, f"Vorbedingung: {zeilen}"
    lauf = _pruefe_tg(tmp_path, data, _ersetze_bubble(bubbles, i, "\n".join(ohne)))
    _verstoss(lauf, nennt=("gust", "'G'"))


def test_ac1_zusaetzliche_nicht_gewaehlte_zeile(tmp_path):
    data, bubbles = _gueltig(TG_FUENF)
    i, zeilen = _uebersicht_zeilen(bubbles)
    zeilen.insert(_blick_bereich(zeilen).start + 1, f"{_wertzeile_von('humidity')} 65")
    lauf = _pruefe_tg(tmp_path, data, _ersetze_bubble(bubbles, i, "\n".join(zeilen)))
    _verstoss(lauf, nennt=("humidity", "HU"))


def test_ac1_abgewaehlte_zeile_steht_nicht_im_text_und_ist_kein_verstoss(tmp_path):
    """AC-1: eine in der Tabelle abgewaehlte Zeile fehlt zu Recht."""
    daten = _telegram_daten(["gust", "wind"])
    bubbles = _bubbles(daten)
    assert "temperature" not in _blick_mids(bubbles, "de"), bubbles[0]
    assert _blick_mids(bubbles, "de") == ["gust", "wind"], bubbles[0]
    _bestanden(_pruefe_tg(tmp_path, daten, bubbles), _text(bubbles))


# ═══════════ AC-2: Segment-Tabelle = die ersten 7 Zeilen ═════════════════════


def _tabelle_zeilen(bubbles: list[str]) -> tuple[int, str, list[str]]:
    i = _tabelle_index(bubbles)
    kopf, rest = bubbles[i].split("<pre>\n")
    zeilen = rest.split("\n</pre>")[0].split("\n")
    return i, kopf, zeilen


def _tabelle_neu(kopf: str, zeilen: list[str]) -> str:
    return kopf + "<pre>\n" + "\n".join(zeilen) + "\n</pre>"


def test_ac2_tabelle_hat_die_ersten_sieben_spalten(tmp_path):
    """AC-2: zehn Zeilen (neun Zeilen im Text, die Windrichtung steckt in der Windzeile), Tabelle zeigt die ersten sieben (Vorbedingung am
    echten Renderer), Validator bestaetigt."""
    data, bubbles = _gueltig(TG_ZEHN)
    _i, _kopf, zeilen = _tabelle_zeilen(bubbles)
    assert zeilen[0].split()[1:] == ["PR", "G", "R", "T", "W", "TH", "CT"], zeilen[0]
    _bestanden(_pruefe_tg(tmp_path, data, bubbles), _text(bubbles))


def test_ac2_zeile_acht_in_der_tabelle_ist_verstoss(tmp_path):
    data, bubbles = _gueltig(TG_ZEHN)
    i, kopf, zeilen = _tabelle_zeilen(bubbles)
    neu = [zeilen[0] + " UV"] + [z + " 5.0" for z in zeilen[1:]]
    lauf = _pruefe_tg(tmp_path, data, _ersetze_bubble(bubbles, i, _tabelle_neu(kopf, neu)))
    _verstoss(lauf, nennt=("UV", "uv_index", "Tabelle"))


def test_ac2_fehlende_tabellenspalte_ist_verstoss(tmp_path):
    data, bubbles = _gueltig(TG_SIEBEN)
    i, kopf, zeilen = _tabelle_zeilen(bubbles)
    neu = [z.rsplit(" ", 1)[0] for z in zeilen]  # letzte Spalte (TH) weg
    lauf = _pruefe_tg(tmp_path, data, _ersetze_bubble(bubbles, i, _tabelle_neu(kopf, neu)))
    _verstoss(lauf, nennt=("TH", "thunder", "Tabelle"))


def test_ac2_vertauschte_tabellenspalten_sind_verstoss(tmp_path):
    data, bubbles = _gueltig(TG_FUENF)
    i, kopf, zeilen = _tabelle_zeilen(bubbles)
    assert zeilen[0].split()[1:3] == ["CT", "R"], zeilen[0]
    neu = ["Zt R   CT G  W  T"] + zeilen[1:]
    lauf = _pruefe_tg(tmp_path, data, _ersetze_bubble(bubbles, i, _tabelle_neu(kopf, neu)))
    assert lauf.code == 1, lauf.ausgabe


def test_ac2_windrichtung_einfach_steckt_in_der_windzeile(tmp_path):
    """AC-2: Windrichtung (Einfach) belegt keine eigene Zeile und keine Spalte."""
    data, bubbles = _gueltig(["wind", "wind_direction", "gust"])
    _i, _k, zeilen = _tabelle_zeilen(bubbles)
    assert zeilen[0].split()[1:] == ["W", "G"], zeilen[0]
    _bestanden(_pruefe_tg(tmp_path, data, bubbles), _text(bubbles))


def test_ac2_windrichtung_roh_hat_eigene_zeile_und_spalte(tmp_path):
    data, bubbles = _gueltig(["wind", ("wind_direction", "raw"), "gust"])
    _i, _k, zeilen = _tabelle_zeilen(bubbles)
    assert zeilen[0].split()[1:] == ["W", "WD", "G"], zeilen[0]
    _bestanden(_pruefe_tg(tmp_path, data, bubbles), _text(bubbles))


# ═══════════ AC-3: Kappungshinweis in Kontosprache ═══════════════════════════

HINWEIS = {
    "de": "weitere Wettergrößen nur als Tageswert",
    "en": "more weather values as daily value only",
}


def _ohne_hinweis(bubbles: list[str]) -> list[str]:
    i = _uebersicht_index(bubbles)
    neu = _block_neu(bubbles[i], lambda alt: [z for z in alt if not z.startswith("… +")])
    assert neu != bubbles[i], f"Vorbedingung: Hinweis im aufklappbaren Block: {bubbles[i]}"
    return _ersetze_bubble(bubbles, i, neu)


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac3_hinweis_zehn_zeilen_besteht(tmp_path, lang):
    data, bubbles = _gueltig(TG_ZEHN, lang=lang)
    block = bubbles[_uebersicht_index(bubbles)].split("<blockquote expandable>")[1]
    assert HINWEIS[lang].split()[0] in block, "Vorbedingung: Hinweis im aufklappbaren Block"
    assert "+2" in block
    _bestanden(_pruefe_tg(tmp_path, data, bubbles, lang=lang), _text(bubbles))


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac3_fehlender_hinweis_ist_verstoss(tmp_path, lang):
    data, bubbles = _gueltig(TG_ZEHN, lang=lang)
    lauf = _pruefe_tg(tmp_path, data, _ohne_hinweis(bubbles), lang=lang)
    _verstoss(lauf, nennt=("Hinweis", "Telegram-Limit"))


def test_ac3_falsche_zahl_im_hinweis_ist_verstoss(tmp_path):
    data, bubbles = _gueltig(TG_ZEHN)
    i = _uebersicht_index(bubbles)
    lauf = _pruefe_tg(tmp_path, data, _ersetze_bubble(
        bubbles, i, bubbles[i].replace("+2", "+1")))
    _verstoss(lauf, nennt=("Hinweis", "+2"))


def test_ac3_deutscher_hinweis_im_englischen_konto_ist_verstoss(tmp_path):
    """AC-3/AC-5: englisches Konto, der Hinweis steht deutsch."""
    data, bubbles = _gueltig(TG_ZEHN, lang="en")
    i = _uebersicht_index(bubbles)
    deutsch = "… +2 weitere Wettergrößen nur als Tageswert (Telegram-Limit)"
    gemischt = _block_neu(bubbles[i], lambda alt: [
        deutsch if z.startswith("… +") else z for z in alt])
    assert deutsch in gemischt, "Vorbedingung"
    lauf = _pruefe_tg(tmp_path, data, _ersetze_bubble(bubbles, i, gemischt), lang="en")
    _verstoss(lauf, nennt=("Hinweis", "Telegram-Limit"))


def test_ac3_hinweis_bei_sieben_zeilen_ist_zuviel(tmp_path):
    data, bubbles = _gueltig(TG_SIEBEN)
    i = _uebersicht_index(bubbles)
    mit = _block_neu(bubbles[i], lambda alt: alt + [
        "… +1 weitere Wettergrößen nur als Tageswert (Telegram-Limit)"])
    assert "+1 weitere" in mit, f"Vorbedingung: aufklappbarer Block vorhanden: {bubbles[i]}"
    lauf = _pruefe_tg(tmp_path, data, _ersetze_bubble(bubbles, i, mit))
    _verstoss(lauf, nennt=("Hinweis", "kein Hinweis"))


# ═══════════ AC-4: Roh/Einfach je Zeile ══════════════════════════════════════

ZWEI_FORMEN = [
    ("cloud_total", "CT"),
    ("rain_probability", "PR"),
]


@pytest.mark.parametrize("mid,kuerzel", ZWEI_FORMEN)
@pytest.mark.parametrize("fmt", ["raw", "simplified"])
def test_ac4_gespeicherte_form_besteht(tmp_path, mid, kuerzel, fmt):
    data, bubbles = _gueltig(["gust", (mid, fmt), "wind"])
    _bestanden(_pruefe_tg(tmp_path, data, bubbles), _text(bubbles))


@pytest.mark.parametrize("mid,kuerzel", ZWEI_FORMEN)
@pytest.mark.parametrize("soll,ist", [("raw", "simplified"), ("simplified", "raw")])
def test_ac4_andere_form_ist_verstoss(tmp_path, mid, kuerzel, soll, ist):
    """AC-4: gespeichert ist ``soll``, ausgegangen ist die Form ``ist`` -- in
    Kurzuebersicht UND Tabelle; die Meldung nennt die Zeile."""
    data = _telegram_daten(["gust", (mid, soll), "wind"])
    ausgegangen = _bubbles(_telegram_daten(["gust", (mid, ist), "wind"]))
    lauf = _pruefe_tg(tmp_path, data, ausgegangen)
    _verstoss(lauf, nennt=(mid, kuerzel))
    assert "Roh" in lauf.ausgabe and "Einfach" in lauf.ausgabe, lauf.ausgabe


def test_ac4_roh_statt_einfach_nur_in_der_tabelle_ist_verstoss(tmp_path):
    """AC-4: die Kurzuebersicht stimmt, die Tabellenzelle zeigt die andere Form."""
    data = _telegram_daten(["gust", ("rain_probability", "simplified"), "wind"])
    richtig = _bubbles(data)
    roh = _bubbles(_telegram_daten(["gust", ("rain_probability", "raw"), "wind"]))
    i = _tabelle_index(richtig)
    gemischt = _ersetze_bubble(richtig, i, roh[_tabelle_index(roh)])
    lauf = _pruefe_tg(tmp_path, data, gemischt)
    _verstoss(lauf, nennt=("rain_probability", "PR"))
    assert "Tabelle" in lauf.ausgabe, lauf.ausgabe


def test_ac4_ohne_gespeicherte_wahl_gilt_der_standard_des_registers(tmp_path):
    """AC-4: Bewoelkung ohne Wahl = Einfach (Symbol), Regenwahrscheinlichkeit = Roh;
    die jeweils andere Form ist ein Verstoss."""
    data, bubbles = _gueltig(["cloud_total", "rain_probability", "gust"])
    _bestanden(_pruefe_tg(tmp_path / "ok", data, bubbles), _text(bubbles))
    roh = _bubbles(_telegram_daten([("cloud_total", "raw"), "rain_probability", "gust"]))
    _verstoss(_pruefe_tg(tmp_path / "roh", data, roh), nennt=("cloud_total", "CT"))


def test_ac4_windrichtung_einfach_verlangt_die_richtung_in_der_windzeile(tmp_path):
    """AC-4/#3063: gespeichert Einfach -> Windzeile traegt die Richtung; ein
    Briefing mit eigener WD-Zeile (Roh) dazu ist ein Verstoss."""
    data = _telegram_daten(["wind", ("wind_direction", "simplified"), "gust"])
    roh = _bubbles(_telegram_daten(["wind", ("wind_direction", "raw"), "gust"]))
    lauf = _pruefe_tg(tmp_path, data, roh)
    _verstoss(lauf, nennt=("wind_direction", "WD"))


def test_ac4_windrichtung_roh_verlangt_eigene_zeile(tmp_path):
    data = _telegram_daten(["wind", ("wind_direction", "raw"), "gust"])
    einfach = _bubbles(_telegram_daten(["wind", ("wind_direction", "simplified"), "gust"]))
    lauf = _pruefe_tg(tmp_path, data, einfach)
    _verstoss(lauf, nennt=("wind_direction", "WD"))


# ═══════════ AC-5: Sprache ═══════════════════════════════════════════════════


def test_ac5_deutsches_briefing_im_englischen_konto_ist_verstoss(tmp_path):
    data, bubbles = _gueltig(TG_FUENF, lang="de")
    lauf = _pruefe_tg(tmp_path, data, bubbles, lang="en")
    _verstoss(lauf, nennt=("Sprache", "Kurzübersicht", "Zt"))


def test_ac5_englisches_briefing_im_deutschen_konto_ist_verstoss(tmp_path):
    data, bubbles = _gueltig(TG_FUENF, lang="en")
    lauf = _pruefe_tg(tmp_path, data, bubbles, lang="de")
    _verstoss(lauf, nennt=("Sprache", "Summary", "Hr"))


def test_ac5_kuerzel_sind_in_beiden_sprachen_gleich(tmp_path):
    """AC-5: gleiche Konfiguration, die Kuerzel-Folge der Kurzuebersicht ist in
    DE und EN gleich, beide bestehen."""
    data = _telegram_daten(TG_ZEHN)
    de, en = _bubbles(data, lang="de"), _bubbles(data, lang="en")
    # #3712: Zeilen tragen "Symbol Label" statt Kuerzel; die Groessen-Folge ist gleich.
    assert _blick_mids(de, "de") == _blick_mids(en, "en"), "Vorbedingung Produkt"
    assert set(_blick_mids(de, "de")) <= set(KUERZEL), _blick_mids(de, "de")
    _bestanden(_pruefe_tg(tmp_path / "de", data, de, lang="de"), _text(de))
    _bestanden(_pruefe_tg(tmp_path / "en", data, en, lang="en"), _text(en))


# ═══════════ AC-6: Kurzstil = SMS-Text ═══════════════════════════════════════


def _kurzstil_daten() -> dict:
    data = _trip_dict(_liste(TG_FUENF))
    data["report_config"] = {**(data.get("report_config") or {}), "send_telegram": True,
                             "telegram_style": "kurzform"}
    return data


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac6_kurzstil_ist_der_sms_text_in_jeder_sprache(tmp_path, lang):
    data = _kurzstil_daten()
    sms, _ = _texte(data, lang=lang)
    assert "G45@4" in sms, f"Vorbedingung: {sms!r}"
    _bestanden(_pruefe(tmp_path, "telegram", data, sms, lang=lang), sms)


def test_ac6_kurzstil_uebersetztes_kuerzel_ist_verstoss(tmp_path):
    data = _kurzstil_daten()
    en, _ = _texte(data, lang="en")
    lauf = _pruefe(tmp_path, "telegram", data, en.replace("G45@4", "GU45@4"), lang="en")
    _verstoss(lauf, nennt=("gust", "G", "GU"))


def test_ac6_kurzstil_fehlende_zeile_ist_verstoss(tmp_path):
    data = _kurzstil_daten()
    sms, _ = _texte(data)
    lauf = _pruefe(tmp_path, "telegram", data, sms.replace(" R2.0@4", ""), lang="de")
    _verstoss(lauf, nennt=("precipitation", "R"))


def test_ac6_kurzstil_ueber_160_zeichen_ist_verstoss(tmp_path):
    data = _kurzstil_daten()
    sms, _ = _texte(data)
    lauf = _pruefe(tmp_path, "telegram", data, sms + " " + "R2.0@4 " * 25, lang="de")
    assert lauf.code == 1 and "160" in lauf.ausgabe, lauf.ausgabe


def test_ac6_kurzstil_braucht_kein_lang(tmp_path):
    data = _kurzstil_daten()
    sms, _ = _texte(data)
    _bestanden(_pruefe(tmp_path, "telegram", data, sms), sms)


# ═══════════ AC-7: Exit 2 und Log ════════════════════════════════════════════


def test_ac7_ohne_lang_im_ausfuehrlichen_stil_ist_exit_2(tmp_path):
    data, bubbles = _gueltig(TG_FUENF)
    lauf = _pruefe_tg(tmp_path, data, bubbles, lang=None)
    assert lauf.code == 2 and "--lang" in lauf.ausgabe, lauf.ausgabe


@pytest.mark.parametrize("kontext", ["vergleich", "orte"])
def test_ac7_kontext_orte_mit_trip_konfiguration_exit_2(tmp_path, kontext):
    """#3574 (S4) hat Telegram fuer den Orte-Kontext freigeschaltet: ein Trip-JSON ist
    dort keine Orts-Vergleich-Konfiguration -> Exit 2 mit klarer Meldung (statt "folgt in S4")."""
    data, bubbles = _gueltig(TG_FUENF)
    lauf = _pruefe_tg(tmp_path, data, bubbles, extra=["--kontext", kontext])
    assert lauf.code == 2 and "kein Orts-Vergleich" in lauf.ausgabe, lauf.ausgabe
    assert "S4" not in lauf.ausgabe, lauf.ausgabe


def test_ac7_kontext_route_ist_der_standard_und_erlaubt(tmp_path):
    data, bubbles = _gueltig(TG_FUENF)
    _bestanden(_pruefe_tg(tmp_path, data, bubbles, extra=["--kontext", "route"]), _text(bubbles))


def test_ac7_kaputte_konfiguration_ist_exit_2(tmp_path):
    _data, bubbles = _gueltig(TG_FUENF)
    kaputt = tmp_path / "kaputt.json"
    kaputt.parent.mkdir(parents=True, exist_ok=True)
    kaputt.write_text("{ kein json", encoding="utf-8")
    assert _pruefe(tmp_path, "telegram", kaputt, _text(bubbles), lang="de").code == 2


def test_ac7_konfiguration_ohne_tabelle_ist_exit_2(tmp_path):
    data, bubbles = _gueltig(TG_FUENF)
    data["display_config"].pop("placements")
    assert _pruefe_tg(tmp_path, data, bubbles).code == 2


def test_ac7_text_ohne_kurzuebersicht_ist_verstoss(tmp_path):
    data, bubbles = _gueltig(TG_FUENF)
    i = _uebersicht_index(bubbles)
    lauf = _pruefe_tg(tmp_path, data, bubbles[:i] + bubbles[i + 1:])
    # #3712: die Uebersicht heisst "Auf einen Blick" / "At a glance" (erste Nachricht).
    _verstoss(lauf, nennt=("Auf einen Blick", "At a glance"))


@pytest.mark.parametrize("fall", ["bestanden", "verstoss", "ladefehler"])
def test_ac7_jeder_lauf_schreibt_das_log(tmp_path, fall):
    import yaml

    data, bubbles = _gueltig(TG_FUENF)
    if fall == "bestanden":
        lauf = _pruefe_tg(tmp_path, data, bubbles)
    elif fall == "verstoss":
        lauf = _pruefe_tg(tmp_path, data, bubbles, lang="en")
    else:
        lauf = _pruefe_tg(tmp_path, data, bubbles, lang=None)
    erwartet = {"bestanden": 0, "verstoss": 1, "ladefehler": 2}[fall]
    assert lauf.code == erwartet, lauf.ausgabe
    logs = list(lauf.log_dir.glob("*_kanal_validation.yaml"))
    assert len(logs) == 1, [p.name for p in lauf.log_dir.glob("*")]
    inhalt = yaml.safe_load(logs[0].read_text(encoding="utf-8"))
    assert inhalt["passed"] is (erwartet == 0) and inhalt["kanal"] == "telegram", inhalt


# ═══════════ AC-8: Mitschrift-Modus, zwei Nutzer ═════════════════════════════


def _eintraege(user: str, bubbles: list[str], sekunde: int) -> list[dict]:
    return [{"zeit": f"2026-11-30T10:00:{sekunde + n:02d}+00:00", "kanal": "telegram",
             "user_id": user, "empfaenger": "*********123", "text": b}
            for n, b in enumerate(bubbles)]


def test_ac8_mitschrift_nur_bubbles_des_gefragten_nutzers(tmp_path):
    """AC-8: Eintraege zweier Nutzer ineinander verschachtelt; der fremde ist
    fehlerhaft (fremde Sprache), geprueft wird nur der eigene."""
    data, gut = _gueltig(TG_ZEHN)
    _d, fremd = _gueltig(TG_FUENF, lang="en")
    eigene, fremde = _eintraege("u-eigen", gut, 1), _eintraege("u-fremd", fremd, 1)
    zeilen = [e for paar in zip(eigene, fremde) for e in paar] + eigene[len(fremde):]
    m = _mitschrift(tmp_path / "m.jsonl", zeilen)
    extra = ["--mitschrift", str(m), "--seit", "2026-11-30T10:00:00+00:00"]
    _bestanden(_pruefe(tmp_path / "a", "telegram", data, None, lang="de",
                       extra=extra + ["--user-id", "u-eigen"]), "mitschrift")
    fremd_lauf = _pruefe(tmp_path / "b", "telegram", data, None, lang="de",
                         extra=extra + ["--user-id", "u-fremd"])
    assert fremd_lauf.code == 1, fremd_lauf.ausgabe


def test_ac8_mitschrift_ohne_telegram_eintrag_ist_exit_2(tmp_path):
    data, _bubbles_ = _gueltig(TG_FUENF)
    m = _mitschrift(tmp_path / "m.jsonl", [
        {"zeit": "2026-11-30T10:00:01+00:00", "kanal": "sms", "user_id": "u1",
         "empfaenger": "*********123", "text": "E1 G45@4"}])
    lauf = _pruefe(tmp_path, "telegram", data, None, lang="de",
                   extra=["--mitschrift", str(m), "--user-id", "u1"])
    assert lauf.code == 2, lauf.ausgabe


def test_ac8_mitschrift_ignoriert_aeltere_eintraege_vor_seit(tmp_path):
    data, gut = _gueltig(TG_FUENF)
    _d, alt = _gueltig(TG_ZEHN)
    m = _mitschrift(tmp_path / "m.jsonl",
                    [{**e, "zeit": e["zeit"].replace("10:00", "09:00")} for e in _eintraege("u1", alt, 1)]
                    + _eintraege("u1", gut, 1))
    lauf = _pruefe(tmp_path, "telegram", data, None, lang="de",
                   extra=["--mitschrift", str(m), "--user-id", "u1",
                          "--seit", "2026-11-30T10:00:00+00:00"])
    _bestanden(lauf, "mitschrift")


def test_ac8_mitschrift_kurzstil_nimmt_den_juengsten_eintrag(tmp_path):
    data = _kurzstil_daten()
    sms, _ = _texte(data)
    m = _mitschrift(tmp_path / "m.jsonl", [
        {"zeit": "2026-11-30T09:00:00+00:00", "kanal": "telegram", "user_id": "u1",
         "empfaenger": "*********123", "text": "E1 HU- HU-"},
        {"zeit": "2026-11-30T10:00:01+00:00", "kanal": "telegram", "user_id": "u1",
         "empfaenger": "*********123", "text": sms}])
    lauf = _pruefe(tmp_path, "telegram", data, None, lang="de",
                   extra=["--mitschrift", str(m), "--user-id", "u1"])
    _bestanden(lauf, sms)


def test_ac1_html_maskierung_im_ortsnamen_stoert_nicht(tmp_path):
    """Die Mitschrift traegt den Text wie gesendet (``&amp;`` im Namen): der
    Pruefer liest ihn nach dem Entfernen der Tags zurueck."""
    data = _telegram_daten(TG_FUENF)
    bubbles = _bubbles(data)
    bubbles[0] = bubbles[0].replace("Issue3573", "Zell &amp; See")
    _bestanden(_pruefe_tg(tmp_path, data, bubbles), _text(bubbles))


def test_validator_importiert_kein_tests_verzeichnis():
    """AC-10: kein Hook importiert aus ``tests/``. # doc-compliance-test"""
    hooks = Path(__file__).resolve().parents[2] / ".claude" / "hooks"
    for name in ("kanal_validator.py", "_telegram_pruefung.py", "_kanal_parser.py",
                 "_soll_aus_konfiguration.py"):
        quelltext = (hooks / name).read_text(encoding="utf-8")
        assert not re.search(r"^\s*(from|import)\s+tests\b", quelltext, re.M), name


# ═══════════ Fix-Runde 1 (Adversary F001-F010): je eine Stelle verfaelscht ═══


def test_f001_roh_einfach_nur_in_der_kurzuebersicht_ist_verstoss(tmp_path):
    """F001: die Tabelle stimmt, nur die Kurzuebersicht zeigt die andere Form."""
    data = _telegram_daten(["gust", ("rain_probability", "simplified"), "wind"])
    richtig = _bubbles(data)
    roh = _bubbles(_telegram_daten(["gust", ("rain_probability", "raw"), "wind"]))
    gemischt = _ersetze_bubble(richtig, _uebersicht_index(richtig), roh[_uebersicht_index(roh)])
    lauf = _pruefe_tg(tmp_path, data, gemischt)
    _verstoss(lauf, nennt=("rain_probability", "PR"))
    assert "Kurzuebersicht" in lauf.ausgabe and "Tabelle" not in lauf.ausgabe, lauf.ausgabe


def test_f002_nur_die_ueberschrift_in_falscher_sprache(tmp_path):
    data, bubbles = _gueltig(TG_FUENF, lang="de")
    i = _uebersicht_index(bubbles)
    assert BLICK["de"] in bubbles[i], "Vorbedingung"
    lauf = _pruefe_tg(tmp_path, data, _ersetze_bubble(
        bubbles, i, bubbles[i].replace(BLICK["de"], BLICK["en"], 1)))
    _verstoss(lauf, nennt=("Sprache",))
    assert "Ueberschrift" in lauf.ausgabe, lauf.ausgabe


def test_f002_nur_der_zeitspaltenkopf_in_falscher_sprache(tmp_path):
    data, bubbles = _gueltig(TG_FUENF, lang="de")
    i = _tabelle_index(bubbles)
    lauf = _pruefe_tg(tmp_path, data, _ersetze_bubble(
        bubbles, i, bubbles[i].replace("Zt ", "Hr ", 1)))
    _verstoss(lauf, nennt=("Sprache",))
    assert "Zeitspalte" in lauf.ausgabe, lauf.ausgabe


def test_f003_fehlende_segment_tabelle_ist_verstoss(tmp_path):
    data, bubbles = _gueltig(TG_FUENF)
    i = _tabelle_index(bubbles)
    lauf = _pruefe_tg(tmp_path, data, bubbles[:i] + bubbles[i + 1:])
    _verstoss(lauf, nennt=("Segment-Tabelle",))


def test_f004_ohne_gespeicherte_form_gilt_der_standard_je_groesse(tmp_path):
    """F004: Regenwahrscheinlichkeit (Standard Roh) als Wortstufe und Windrichtung
    (Standard Einfach) als eigene Gradzeile sind Verstoesse, ohne ``formats.telegram``."""
    data = _telegram_daten(["wind", "wind_direction", "rain_probability"])
    for r in data["display_config"]["placements"]["rows"]:
        r.pop("formats", None)
    pr_wort = _bubbles(_telegram_daten(
        ["wind", "wind_direction", ("rain_probability", "simplified")]))
    _verstoss(_pruefe_tg(tmp_path / "pr", data, pr_wort), nennt=("rain_probability", "PR"))
    wd_roh = _bubbles(_telegram_daten(["wind", ("wind_direction", "raw"), "rain_probability"]))
    _verstoss(_pruefe_tg(tmp_path / "wd", data, wd_roh), nennt=("wind_direction", "WD"))
    ok = _bubbles(_telegram_daten(["wind", "wind_direction", "rain_probability"]))
    _bestanden(_pruefe_tg(tmp_path / "ok", data, ok), _text(ok))


@pytest.mark.parametrize("variante", ["haken_false", "schluessel_fehlt", "places_fehlt"])
def test_f005_zeile_ohne_telegram_haken_steht_nicht_im_soll(tmp_path, variante):
    """F005: das Briefing zeigt Boeen; die gespeicherte Konfiguration hat dafuer
    keinen Telegram-Haken -> die Zeile ist zusaetzlich."""
    data, bubbles = _gueltig(TG_FUENF)
    for r in data["display_config"]["placements"]["rows"]:
        if r["metric_id"] == "gust":
            if variante == "haken_false":
                r["places"]["telegram"] = False
            elif variante == "schluessel_fehlt":
                r["places"].pop("telegram")
            else:
                r.pop("places")
    _verstoss(_pruefe_tg(tmp_path, data, bubbles), nennt=("gust", "'G'"))


def test_f006_doppelte_zeile_je_metrik_erste_zaehlt(tmp_path):
    data, bubbles = _gueltig(TG_FUENF)
    rows = data["display_config"]["placements"]["rows"]
    assert any(r["metric_id"] == "humidity" and not r["places"].get("telegram") for r in rows)
    rows.append({"metric_id": "humidity", "places": {"telegram": True}})   # spaetere zaehlt nicht
    rows.append({"metric_id": "gust", "places": {"telegram": False}})      # spaetere zaehlt nicht
    _bestanden(_pruefe_tg(tmp_path, data, bubbles), _text(bubbles))


@pytest.mark.parametrize("report_type", ["morning", "evening"])
def test_f007_nachtgroesse_ist_hoechstens_optionale_zeile(tmp_path, report_type):
    """F007: abends steht ``N`` als eigene Zeile, morgens nicht -- beides ohne Verstoss."""
    data = _telegram_daten(["wind", "temperature_night"])
    bubbles = _bubbles(data, report_type=report_type)
    uebersicht = bubbles[_uebersicht_index(bubbles)]
    nacht = f"{_wertzeile_von('temperature_night')} 15.0"
    assert (nacht in uebersicht) is (report_type == "evening"), uebersicht
    _bestanden(_pruefe_tg(tmp_path, data, bubbles), _text(bubbles))


def test_f007_nachtzeile_ohne_gewaehlte_nachtgroesse_ist_zusaetzlich(tmp_path):
    data, bubbles = _gueltig(["wind", "gust"])
    i, zeilen = _uebersicht_zeilen(bubbles)
    zeilen.insert(_blick_bereich(zeilen).start, f"{_wertzeile_von('temperature_night')} 15.0")
    _verstoss(_pruefe_tg(tmp_path, data, _ersetze_bubble(bubbles, i, "\n".join(zeilen))),
              nennt=("'N'",))


def test_f008_zeile_steht_doppelt_in_der_kurzuebersicht(tmp_path):
    data, bubbles = _gueltig(TG_FUENF)
    i, zeilen = _uebersicht_zeilen(bubbles)
    zeilen.insert(_blick_bereich(zeilen).start + 2, zeilen[_blick_index(zeilen, "gust")])
    lauf = _pruefe_tg(tmp_path, data, _ersetze_bubble(bubbles, i, "\n".join(zeilen)))
    _verstoss(lauf, nennt=("doppelt",))


def test_f009_verschmolzen_aber_richtung_fehlt_in_der_windzeile(tmp_path):
    data, bubbles = _gueltig(["wind", "wind_direction", "gust"])
    i = _uebersicht_index(bubbles)
    # Seit #3712: Einheit vor der eingeschmolzenen Richtung („💨 Wind 20 km/h W“).
    mit = f"{_wertzeile_von('wind')} 20 km/h W\n"
    assert mit in bubbles[i], bubbles[i]
    lauf = _pruefe_tg(tmp_path, data, _ersetze_bubble(
        bubbles, i, bubbles[i].replace(mit, f"{_wertzeile_von('wind')} 20 km/h\n")))
    _verstoss(lauf, nennt=("Windrichtung fehlt",))


def test_f009_richtung_steckt_in_der_windzeile_obwohl_eigene_zeile(tmp_path):
    data, bubbles = _gueltig(["wind", ("wind_direction", "raw"), "gust"])
    i = _uebersicht_index(bubbles)
    # Seit #3712 traegt die Trip-Wertzeile die Einheit („💨 Wind 20 km/h“).
    ohne = f"{_wertzeile_von('wind')} 20 km/h\n"
    assert ohne in bubbles[i], bubbles[i]
    assert f"\n{_wertzeile_von('wind_direction')} " in bubbles[i], bubbles[i]
    lauf = _pruefe_tg(tmp_path, data, _ersetze_bubble(
        bubbles, i, bubbles[i].replace(ohne, f"{_wertzeile_von('wind')} 20 km/h W\n")))
    _verstoss(lauf, nennt=("Windrichtung steckt",))


def test_f010_umbrochener_tabellenkopf_ist_hinweis_kein_verstoss(tmp_path):
    """F010: der Renderer bricht die breite Tabelle bei 32 Zeichen um; der Pruefer
    meldet das als HINWEIS (Exit 0), prueft die Spalten dieser Tabelle nicht."""
    zeilen = [("rain_probability", "simplified"), "gust", "precipitation", "temperature",
              "wind", "thunder", ("cloud_total", "raw")]
    data, bubbles = _gueltig(zeilen)
    assert "\nTH     CT\n" in bubbles[_tabelle_index(bubbles)], "Vorbedingung: Kopf umbrochen"
    lauf = _pruefe_tg(tmp_path, data, bubbles)
    _bestanden(lauf, _text(bubbles))
    assert "HINWEIS" in lauf.ausgabe and "umbrochen" in lauf.ausgabe, lauf.ausgabe
