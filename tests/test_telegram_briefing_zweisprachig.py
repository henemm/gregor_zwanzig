"""Telegram-Briefing zweisprachig de/en (Issue #2669, i18n P7, Epic #2644).

SPEC: docs/specs/modules/i18n_p7_telegram_2669.md (AC-1, AC-3..AC-6, AC-8..AC-10,
AC-12). Echter Renderer ``render_telegram_bubbles`` auf der Golden-Fixture,
echter Katalog, echte ``user.json`` je Nutzer -- kein Mock.
"""
from __future__ import annotations
from tests.helpers.ampel_allgemein import AMPEL_ALLGEMEIN

import json
import re
from datetime import date
from pathlib import Path

import pytest

from app import loader
from app.models import ThunderLevel
from app.thunder_scale import THUNDER_LABEL_DE, THUNDER_LABEL_EN, thunder_label
from i18n import resolve_user_lang, t, tn
from output.renderers.narrow import _outlook_lines, render_telegram_incomplete_hint
from services.trip_command_processor import ACTIONS_BUBBLE_BUTTONS
from tests.helpers.deutsche_fragmente import deutsch_im_text, englische_texte
from tests.helpers.telegram_briefing_fixture import (
    BUBBLE_SEP, build_bubbles, build_texts, golden_path,
)
from tests.helpers.telegram_uebersicht import datenhinweise, kurzuebersicht_text, ohne_pre

MESSAGES = Path(__file__).resolve().parents[1] / "src" / "i18n" / "messages"


def _katalog(lang: str) -> dict[str, str]:
    return json.loads((MESSAGES / lang / "telegram.json").read_text(encoding="utf-8"))


def _golden_de() -> list[str]:
    return golden_path("de").read_text(encoding="utf-8")[:-1].split(BUBBLE_SEP)


def _bubble(texts: list[str], kopf: str) -> str:
    """#3712 (ADR-0136): "Kurzübersicht"/"Summary" ist der Block "Auf einen
    Blick" der ersten Nachricht (in Kuerzelform gelesen), der Ausblick steht
    als ``<pre>``-Tabelle."""
    if kopf in ("Kurzübersicht", "Summary"):
        text = kurzuebersicht_text(texts, kopf=kopf, lang="de" if kopf == "Kurzübersicht" else "en")
        assert text, (kopf, texts)
        return text
    treffer = [ohne_pre(b) for b in texts if b.split("\n", 1)[0] == kopf]
    assert len(treffer) == 1, (kopf, texts)
    return treffer[0]


_WARNZEILE = re.compile(r"^(?:🟡|🟠|🔴) <b>")


def _warnung(texts: list[str]) -> str:
    """#3712: die Warnzeile im Achtung-Block der ersten Nachricht (vorher eigene
    Warn-Bubble ``<b>Amtliche Warnung · …</b>``)."""
    zeilen = [z for z in texts[0].split("\n") if _WARNZEILE.match(z)]
    assert len(zeilen) == 1, texts[0]
    return zeilen[0]


# --- AC-1 ------------------------------------------------------------------

def test_ac1_englische_ueberschriften_fusszeile_vortag_und_praefix():
    texts = build_texts(lang="en")
    for key in ("telegram.kopf.zusammenfassung", "telegram.kopf.ausblick",
                "telegram.kopf.aktionen"):
        _bubble(texts, t(key, "en"))
    # Prosa-Zeilen werden bei 56 Zeichen am Wort umbrochen (_TG_PROSE_WIDTH)
    ueber = _bubble(texts, t("telegram.kopf.zusammenfassung", "en")).replace("\n", " ")
    fuss = " · ".join([
        # #2784: Gewitter-Stufenwort folgt der Sprache (vorher "leicht").
        t("telegram.fuss.luftmasse", "en",
          wort=thunder_label(ThunderLevel.LOW, lang="en")),
        t("telegram.fuss.sicht", "en", wort=t("telegram.fuss.sicht_gut", "en")),
        t("telegram.fuss.nullgradgrenze", "en", hoehe=2800),
    ])
    assert fuss == "Air mass light · Visibility good · Freezing level 2800 m"
    assert fuss in ueber
    vortag = t("telegram.vortag.zeile", "en", liste=", ".join([
        f"{t('telegram.vortag.label_boeen', 'en')} +12.0km/h",
        f"{t('telegram.vortag.label_regen', 'en')} +3.5mm",
        f"{t('telegram.vortag.label_gewitter', 'en')} +1.0",
    ]))
    assert vortag == "vs. yesterday: Gusts +12.0km/h, Rain +3.5mm, Thunderstorm +1.0"
    assert vortag in ueber
    assert _warnung(texts).startswith(f"🟠 <b>{t('warnung.gefahr.thunderstorm', 'en')}</b> · ")
    assert t("telegram.segment.ziel", "en") + " · 8.4–14.2 km" in "\n".join(texts)


def _deutsche_fragmente() -> set[str]:
    de, en = _katalog("de"), _katalog("en")
    frags: set[str] = set()
    for key, wert in de.items():
        for teil in re.split(r"\{[a-z_]+\}", wert):
            teil = teil.strip(" :—⚠️.")
            if len(teil) >= 3 and teil not in en[key]:
                frags.add(teil)
    return frags


def test_ac1_kein_deutsches_katalogwort_in_den_englischen_bubbles():
    texts = build_texts(lang="en")
    # Die Warnzeile ist P6-Rahmen (AC-5) -- #3712: sie steht in der ersten Nachricht.
    texts[0] = texts[0].replace(_warnung(texts), "")
    frags = _deutsche_fragmente()
    assert frags, "Katalog telegram.* ist leer"
    joined = "\n".join(texts)
    en = englische_texte(MESSAGES, "telegram")
    assert [f for f in sorted(frags) if deutsch_im_text(f, joined, en)] == []
    # Gegenprobe (#3869): dieselbe Regel findet in der deutschen Ausgabe Treffer.
    deutsch = "\n".join(build_texts(lang="de"))
    assert {"Temperatur", "Böen"} <= {f for f in frags if deutsch_im_text(f, deutsch, en)}


# --- AC-3 / AC-12 -----------------------------------------------------------

def test_ac3_kuerzel_zahlen_und_tabellen_identisch_zu_deutsch():
    de, en = build_texts(lang="de"), build_texts(lang="en")
    assert len(de) == len(en)
    ue_de = _bubble(de, "Kurzübersicht").split("\n")
    ue_en = _bubble(en, "Summary").split("\n")
    # Metrik-Zeilen {Kuerzel} {Min}-{Max}@{Stunde} bis zur Leerzeile
    ende = ue_de.index("")
    # #2784: Stufenwoerter folgen der Sprache; Kuerzel und Zahlen bleiben
    # Token fuer Token identisch (Stufenwort -> Platzhalter, Spaltenbreite egal).
    assert _ohne_stufe(ue_de[1:ende], "de") == _ohne_stufe(ue_en[1:ende], "en")
    assert any(re.fullmatch(r"\S+ [\d.]+-[\d.]+@\d\d", z) for z in ue_en[1:ende])
    assert "TH leicht" in ue_de[1:ende] and "TH light" in ue_en[1:ende]
    tabellen = 0
    for b_de, b_en in zip(de, en):
        if "<pre>\n" in b_de:  # #3712: Ausblick-<pre> ohne Umbruch
            tabellen += 1
            tab_de = b_de.split("<pre>", 1)[1].split("\n")
            tab_en = b_en.split("<pre>", 1)[1].split("\n")
            # #3014: der Zeitspalten-Kopf ist Nutzertext ("Zt"/"Hr"), kein Kuerzel.
            kopf_de, kopf_en = tab_de[1].split()[0], tab_en[1].split()[0]
            assert (kopf_de, kopf_en) == ("Zt", "Hr")
            tab_de[1] = tab_de[1].replace("Zt", "<Z>", 1)
            tab_en[1] = tab_en[1].replace("Hr", "<Z>", 1)
            assert _ohne_stufe(tab_de, "de") == _ohne_stufe(tab_en, "en")
            assert _stufen(tab_de, "de") and _stufen(tab_en, "en")
            assert not _stufen(tab_de, "en") and not _stufen(tab_en, "de")
    assert tabellen == 2


def _stufen(zeilen: list[str], lang: str) -> list[str]:
    """Alle Gewitter-Stufenwoerter der Sprache ``lang`` in ``zeilen``."""
    tabelle = THUNDER_LABEL_EN if lang == "en" else THUNDER_LABEL_DE
    woerter = set(tabelle.values())
    return [w for z in zeilen for w in z.split() if w in woerter]


def _ohne_stufe(zeilen: list[str], lang: str) -> list[list[str]]:
    """Zeilen als Token-Listen, Stufenwoerter von ``lang`` durch ``<S>`` ersetzt."""
    tabelle = THUNDER_LABEL_EN if lang == "en" else THUNDER_LABEL_DE
    woerter = set(tabelle.values())
    return [["<S>" if w in woerter else w for w in z.split()] for z in zeilen]


def test_ac3_ac12_aktionen_buttons_unveraendert():
    for lang in ("de", "en"):
        letzte = build_bubbles(lang=lang)[-1]
        assert letzte.text == t("telegram.kopf.aktionen", lang)
        assert letzte.reply_markup == ACTIONS_BUBBLE_BUTTONS


# --- AC-4 -------------------------------------------------------------------

@pytest.mark.parametrize("n, soll", [
    (1, "⚠️ Briefing incomplete — 1 part of the briefing did not arrive. "
        "Please request the briefing again shortly."),
    (3, "⚠️ Briefing incomplete — 3 parts of the briefing did not arrive. "
        "Please request the briefing again shortly."),
])
def test_ac4_hinweis_unvollstaendig_englisch_plural(n, soll):
    assert render_telegram_incomplete_hint(n, lang="en") == soll
    assert tn("telegram.hinweis.unvollstaendig", n, "en") == soll


@pytest.mark.parametrize("n, soll", [
    (1, "⚠️ Briefing unvollständig — 1 Teil des Briefings ist nicht angekommen. "
        "Bitte fordere das Briefing gleich noch einmal an."),
    (3, "⚠️ Briefing unvollständig — 3 Teile des Briefings sind nicht angekommen. "
        "Bitte fordere das Briefing gleich noch einmal an."),
])
def test_ac4_hinweis_unvollstaendig_deutsch_byte_gleich(n, soll):
    assert render_telegram_incomplete_hint(n) == soll
    assert render_telegram_incomplete_hint(n, lang="de") == soll


# --- AC-5 -------------------------------------------------------------------

def test_ac5_warnung_praefix_englisch_eigennamen_unveraendert():
    """#3712 (ADR-0136): Warnzeile ``Ampelpunkt <b>Ereignis</b> · Zeitraum ·
    Umfang`` im Achtung-Block; die Stufe ORANGE zeigt der Ampelpunkt 🟠, die
    Behoerde steht in den aufklappbaren Datenhinweisen."""
    texts = build_texts(lang="en")
    warn = _warnung(texts)
    assert warn.startswith("🟠 <b>")
    de_texte = _golden_de()
    de_warn = _warnung(de_texte)
    # Behoerde unveraendert; Rahmen (P6 #2668) und Segment-Bezug
    # (P5 #2667) in der Sprache des Briefings.
    from output.renderers.alert.segments import format_segment_reference

    assert warn.split(" · ")[-1] == format_segment_reference(["1", "Ziel"], lang="en")
    assert de_warn.split(" · ")[-1] == format_segment_reference(["1", "Ziel"])
    assert datenhinweise(texts)[-1] == datenhinweise(de_texte)[-1] == "MeteoAlarm"


def test_ac5_englischer_rahmen_aus_p6():
    texts = build_texts(lang="en")
    warn = _warnung(texts)
    assert warn.startswith(f"🟠 <b>{t('warnung.gefahr.thunderstorm', 'en')}</b> · Thu 29 Oct · ")


# --- AC-6 -------------------------------------------------------------------

def test_ac6_kein_zustand_zwischen_aufrufen():
    erst_en = build_texts(lang="en")
    dann_de = build_texts(lang="de")
    wieder_en = build_texts(lang="en")
    assert dann_de == _golden_de()
    assert wieder_en == erst_en
    assert erst_en != dann_de


# --- AC-8 -------------------------------------------------------------------

def _stage(d: date) -> dict:
    return {"weekday": "XX", "date": d, "temp_lo": 5.0, "temp_hi": 15.0,
            "precip_mm": 0.0, "wind_dir": "NW", "wind_kmh": 20.0, "thunder": "NONE"}


@pytest.mark.parametrize("lang, kopf, datum", [
    ("de", "3-Tages-Ausblick", "Do 30.10."), ("en", "3-day outlook", "Thu 30 Oct"),
])
def test_ac8_ausblick_datum_aus_i18n_kern(lang, kopf, datum):
    zeilen = _outlook_lines([_stage(date(2025, 10, 30))], lang=lang, ampel=AMPEL_ALLGEMEIN)
    assert zeilen[0] == kopf
    assert zeilen[1] == f"{datum}  5.0/15.0°C  R–  NW20.0  ⚡–"


def test_ac8_ausblick_in_der_englischen_briefing_bubble():
    texts = build_texts(lang="en")
    assert _bubble(texts, "3-day outlook").split("\n")[1].startswith("Fri 30 Oct  ")


# --- AC-9 -------------------------------------------------------------------

def test_ac9_schluesselparitaet_telegram_katalog():
    de, en = _katalog("de"), _katalog("en")
    assert {"telegram.hinweis.unvollstaendig.one",
            "telegram.hinweis.unvollstaendig.other"} <= set(de)
    assert [k for k in de if not de[k].strip() or not en[k].strip()] == []


# --- AC-10 ------------------------------------------------------------------

@pytest.fixture
def zwei_nutzer(tmp_path, monkeypatch):
    daten = tmp_path / "data"
    for uid, lang in (("nutzer-a", "en"), ("nutzer-b", "de"), ("default", "en")):
        ordner = daten / "users" / uid
        ordner.mkdir(parents=True)
        (ordner / "user.json").write_text(json.dumps({"language": lang}), encoding="utf-8")
    monkeypatch.setattr(loader, "_DATA_ROOT", str(daten))


def _briefing(uid: str) -> list[str]:
    return build_texts(trip_name=f"Trip {uid}", lang=resolve_user_lang(uid))


def test_ac10_zwei_nutzer_je_eigene_sprache_in_beiden_reihenfolgen(zwei_nutzer):
    for reihenfolge in (("nutzer-a", "nutzer-b"), ("nutzer-b", "nutzer-a")):
        out = {uid: _briefing(uid) for uid in reihenfolge}
        a, b = "\n".join(out["nutzer-a"]), "\n".join(out["nutzer-b"])
        # #3712: Ueberschrift "At a glance" / "Auf einen Blick" (erste Nachricht).
        assert "At a glance" in a and "Auf einen Blick" not in a
        assert "Auf einen Blick" in b and "At a glance" not in b
        assert "Trip nutzer-a" in a and "nutzer-b" not in a
        assert "Trip nutzer-b" in b and "nutzer-a" not in b
        assert out["nutzer-b"][1:] == _golden_de()[1:]


def test_ac10_ohne_user_id_kein_rueckfall_auf_default_nutzer(zwei_nutzer):
    # "default" hat en -- ein leerer/fehlender Kontext darf diese Daten nie lesen.
    for kaputt in ("", None):
        assert resolve_user_lang(kaputt) == "de"
    assert "Auf einen Blick" in "\n".join(build_texts(lang=resolve_user_lang("")))  # #3712


# --- Fix-Loop Adversary F001-F003 ------------------------------------------

@pytest.mark.parametrize("lang, soll", [("de", "Seg 2: keine Daten"), ("en", "Seg 2: no data")])
def test_f001_segment_ohne_daten_in_nutzersprache(lang, soll):
    texts = build_texts(lang=lang, error_segment=True)
    assert soll in texts
    assert t("telegram.segment.keine_daten", lang, id=2) == soll


def _stage_mit_stundenwerten() -> dict:
    from output.tokens.dto import HourlyValue
    return {"weekday": "Di", "temp_lo": 12, "temp_hi": 15, "precip_mm": 6.0,
            "wind_dir": "W", "wind_kmh": 45, "thunder": "NONE", "note": None,
            "hourly_precip": (HourlyValue(hour=10, value=0.6), HourlyValue(hour=15, value=6.0)),
            "hourly_wind": (HourlyValue(hour=9, value=35.0), HourlyValue(hour=14, value=45.0)),
            "hourly_gust": (), "hourly_thunder": ()}


def test_f002_legacy_ausblick_protokoll_kuerzel_r_w_sprachgleich():
    # Issue #2792 S1c-4b (AC-19 e): Hervorhebung nach der Ampel „allgemein"
    # -- Regen 0.6 unter Gelb (1 mm), Wind 35/45 beide gelb; frueher
    # R0.6@10(6.0@15) W35@9(45@14).
    # Fix-Loop 1 (F008): die Klammer zeigt wieder den Hoechstwert der
    # hervorgehobenen Stunden -> W35@9(45@14); Regen beginnt erst bei 6.0@15.
    zeile = "Di  12/15°C  R6.0@15  W35@9(45@14)  ⚡–"
    for lang, kopf in (("de", "3-Tages-Ausblick"), ("en", "3-day outlook")):
        assert _outlook_lines([_stage_mit_stundenwerten()], None, lang=lang, ampel=AMPEL_ALLGEMEIN) == [kopf, zeile]


@pytest.mark.parametrize("lang", ["de", "en"])
def test_f003_ausblick_zustand_ohne_trend_traegt_kopf_in_nutzersprache(lang):
    from app.models import OutlookState

    texts = build_texts(lang=lang, multi_day_trend=None,
                        outlook_state=OutlookState.UNAVAILABLE)
    ausblick = texts[-2]
    assert ausblick.split("\n", 1)[0] == t("telegram.kopf.ausblick", lang)
    assert ausblick.split("\n", 1)[0] == {"de": "3-Tages-Ausblick", "en": "3-day outlook"}[lang]


# --- #3590: Etappenziel heisst auf Englisch "Destination" -------------------

def test_3590_ziel_etappe_heisst_englisch_destination_wie_in_der_warnung():
    """SPEC: docs/specs/fast/fix-3590-ziel-wort-en.md AC-1..AC-3.

    Literal statt t(), damit die Zusicherung den Wortlaut festnagelt.
    """
    en = build_texts(lang="en")
    gesamt = "\n".join(en)
    # AC-1: Tabelle nennt das Ziel "Destination", "Finish" nirgends
    assert any(b.startswith("Destination · 8.4–14.2 km") for b in en), en
    assert "Finish" not in gesamt
    # AC-2: Warnung und Tabelle benutzen dasselbe Wort
    warnung = _warnung(en)  # #3712: Warnzeile im Achtung-Block
    assert "🏁 Destination" in warnung
    # AC-3: Deutsch unveraendert "Ziel"
    de = build_texts(lang="de")
    assert any(b.startswith("Ziel · 8.4–14.2 km") for b in de), de
