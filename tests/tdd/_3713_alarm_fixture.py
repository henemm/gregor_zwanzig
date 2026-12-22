"""Gemeinsame Faelle und Leser der #3713-Tests (Alarm-Telegram: ein Ereignis je Zeile).

SPEC: docs/specs/modules/feat_3713_alarm_telegram_zeilen.md

Faelle: die sechs Golden-Faelle aus ``tests/helpers/alarm_fixture.py`` plus die
Zusatzfaelle der Spec (Ampel-Farbsatz, Beginn-Verschiebung allein, Niederschlag
mit Restmenge, Nacht-Gewitter, laufender Radar-Regen, Sonderzeichen, Orte-
Einzelort, Maximalfall, Buendel vieler Orte). Alle Nachrichten entstehen aus dem
echten Modell (``AlertMessage``) und gehen durch den echten Renderer; kein Mock.

Referenz (AC-9): ``tests/fixtures/alarm_3713_paritaet/referenz.json`` haelt den
Stand VOR dem Umbau fest -- E-Mail (HTML + Klartext), Betreff, SMS, Premium-SMS-
und Telegram-Kurzform-Text (beide = ``sms_body`` aus ``render_channel_texts``)
sowie die alte Telegram-Langform (nur als Inhalts-Orakel fuer AC-3, "nichts
faellt weg"). Erzeugt mit dem Code vor dem Umbau:

    uv run python -m tests.tdd._3713_alarm_fixture

#3794 haelt den Stand vor der Aufteilung des Radar-Buendels fest
(``tests/fixtures/alarm_3794_mehrteilig/vorher.json``):

    uv run python -m tests.tdd._3713_alarm_fixture 3794
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

from app.ampel import resolve_ampel
from app.metric_catalog import get_metric
from tests.helpers import alarm_fixture as af

REFERENZ = (Path(__file__).resolve().parents[1] / "fixtures" / "alarm_3713_paritaet"
            / "referenz.json")
SPRACHEN = ("de", "en")
TEST_PREFIX = "[TEST] "

#: Spec "Zeilenform je Ereignis": Einzug = vier geschuetzte Leerzeichen (U+00A0).
EINZUG = " " * 4
#: Telegram-Grenze und Reserve fuer Praefix/amtlichen Block (Spec "Laenge").
TELEGRAM_MAX = 4096
RESERVE = 200

SONDER = "Müller & Söhne <Hütte>"
SONDER_2 = "Alp <A&B>"


# ---------------------------------------------------------------------------
# Zusatzfaelle (deterministisch, gleiche Zeitbasis wie alarm_fixture)
# ---------------------------------------------------------------------------

def _msg(**kw):
    from output.renderers.alert.model import AlertMessage

    kw.setdefault("trip_short", "GR20 Golden")
    kw.setdefault("stand_at", "06:00")
    return AlertMessage(ampel=resolve_ampel(None), **kw)


def _ampel(lang):
    e = af._gust(value_from=40.0, value_to=55.0, art="verschaerfung", stufe_von="yellow",
                 stufe_bis="orange", hours=(), hours_range=None, hours_capped=False)
    return _msg(events=(e,))


def _verschiebung_allein(lang):
    return _msg(events=(), onset_shift_events=(af._verschiebung(),))


def _regen_rest(**extra):
    from output.renderers.alert.model import AlertEvent

    basis = dict(
        metric_id="precipitation", value_from=4.0, value_to=12.5, threshold=5.0,
        cmp="über", occurred_at="16:00", km_from=8.0, km_to=14.0, segment_id="3",
        occurred_day_offset=-1, occurred_is_past=True, occurred_weekday="Mi",
        remaining_mm=6.5, remaining_until_time="20:00", remaining_until_day_offset=1,
        remaining_until_weekday="Fr", stage_number=3,
    )
    basis.update(extra)
    return AlertEvent(**basis)


def _restmenge(lang):
    return _msg(events=(_regen_rest(),))


def _nacht(lang):
    from output.renderers.alert.model import AlertEvent

    e = AlertEvent(metric_id="thunder", value_from=1.0, value_to=3.0, threshold=1.0,
                   cmp="über", occurred_at="23:00", km_from=4.0, km_to=8.0,
                   segment_id="2", nacht=True, stage_number=2)
    return _msg(stand_at="18:00", events=(e,))


def _regen_laufend(lang):
    e = af._onset(already_running=True, onset_minutes=0, event_end_time="08:10",
                  event_ongoing_beyond_horizon=True)
    return _msg(events=(e,), source="Radar (DWD)",
                cooldown_display=af._cooldown_trip(120, None if lang == "de" else lang))


def _orte_einzel(lang):
    """Orte-Kontext (``context="vergleich"``): ein Ort, Ortsname statt Segment."""
    e = af._gust(location_label="Innsbruck", segment_id=None, stage_number=None)
    return _msg(trip_short="Innsbruck", location_label="Innsbruck", events=(e,),
                reference_at=af._referenz(None if lang == "de" else lang))


def _sonderzeichen(lang):
    e = af._gust(location_label=SONDER, segment_id=None, stage_number=None)
    return _msg(trip_short=SONDER, location_label=SONDER, events=(e,),
                reference_at=af._referenz(None if lang == "de" else lang))


def _sonderzeichen_radar(lang):
    from output.renderers.alert.project import COMPARE_RADAR_SOURCE

    a = af._onset(location_label=SONDER, segment_id=None, source_label="INCA",
                  intensity_label="Mäßiger Regen", event_end_time="07:40")
    b = af._onset(location_label=SONDER_2, segment_id=None, already_running=True,
                  intensity_label="Gewitter", is_convective=True, onset_minutes=0,
                  event_end_time="08:10", event_ongoing_beyond_horizon=True)
    return _msg(trip_short=f"{SONDER}, {SONDER_2}", events=(a, b),
                source=COMPARE_RADAR_SOURCE,
                cooldown_display=af._cooldown_vergleich(90, None if lang == "de" else lang))


#: Alle im Alarm waehlbaren Groessen (Aenderungs-Erkennung + Ampel-Groessen).
MAXIMAL_METRIKEN = (
    "temperature", "wind", "gust", "precipitation", "thunder", "snowfall_limit",
    "visibility", "uv_index", "freezing_level", "snow_depth", "fresh_snow",
    "rain_probability",
)
_WERTE = {  # (von, bis, schwelle) je Groesse, fachlich plausibel
    "temperature": (14.0, 4.0, 3.0), "wind": (20.0, 55.0, 20.0), "gust": (45.0, 95.0, 20.0),
    "precipitation": (2.0, 18.5, 5.0), "thunder": (1.0, 3.0, 1.0),
    "snowfall_limit": (2600.0, 1700.0, 200.0), "visibility": (9000.0, 400.0, 1000.0),
    "uv_index": (3.0, 9.0, 3.0), "freezing_level": (3200.0, 2100.0, 200.0),
    "snow_depth": (10.0, 45.0, 10.0), "fresh_snow": (0.0, 25.0, 5.0),
    "rain_probability": (20.0, 95.0, 20.0), "humidity": (40.0, 98.0, 20.0),
}


def stunden(metric_id: str, n: int, *, start: int = 6):
    """``n`` Stundenzeilen, deren Staerke (Abstand alt -> neu) mit der Uhrzeit
    streng waechst -- die "staerksten Stunden" sind damit eindeutig die spaeten."""
    from output.renderers.alert.model import AlertHourRow

    von, bis, _ = _WERTE[metric_id]
    if metric_id == "thunder":
        return tuple(AlertHourRow(f"{(start + h) % 24:02d}:00", 1.0, float(min(3, 1 + h)))
                     for h in range(n))
    schritt = (bis - von) / max(n, 1)
    return tuple(
        AlertHourRow(f"{(start + h) % 24:02d}:00", von, round(von + schritt * (h + 1), 1))
        for h in range(n)
    )


def maximal_events(n_stunden: int, metriken=MAXIMAL_METRIKEN):
    from output.renderers.alert.model import AlertEvent

    evs = []
    for i, mid in enumerate(metriken):
        von, bis, schwelle = _WERTE[mid]
        hrs = stunden(mid, n_stunden)
        evs.append(AlertEvent(
            metric_id=mid, value_from=von, value_to=bis, threshold=schwelle,
            cmp="unter" if bis < von else "über", occurred_at="15:00",
            km_from=float(i), km_to=float(i + 3), segment_id=str(i + 1),
            occurred_day_offset=1, occurred_weekday="Do", stage_number=i + 1,
            hours=hrs, hours_range=(hrs[0].time, hrs[-1].time), hours_capped=True,
        ))
    return tuple(evs)


def _maximal(lang):
    return _msg(trip_short="Haute Route Chamonix–Zermatt", events=maximal_events(6),
                onset_shift_events=(af._verschiebung(),))


def buendel_orte(n: int):
    return tuple(f"Ort {i:02d} Hütte am Bergsee" for i in range(1, n + 1))


def buendel_viele(lang, n: int = 20, **extra):
    """Radar-Buendel mit ``n`` Orten (#3794: fuer 60 und 200 Orte parametrisiert).
    Fuer ``n <= 50`` und ohne ``extra`` byte-gleich zum Bestandsfall (20 Orte);
    ``extra`` setzt weitere ``AlertMessage``-Felder (z. B. ``addendum_reference``)."""
    from output.renderers.alert.project import COMPARE_RADAR_SOURCE

    def _uhr(minuten: int) -> str:
        return f"{6 + minuten // 60:02d}:{minuten % 60:02d}"

    evs = tuple(
        af._onset(location_label=name, segment_id=None, source_label="INCA",
                  intensity_label="Starker Regen", event_end_time="08:40",
                  onset_minutes=10 + i, onset_time=_uhr(10 + i))
        for i, name in enumerate(buendel_orte(n))
    )
    return _msg(trip_short="Vergleich viele Orte", events=evs, source=COMPARE_RADAR_SOURCE,
                cooldown_display=af._cooldown_vergleich(90, None if lang == "de" else lang),
                **extra)


def _buendel_viele(lang):
    return buendel_viele(lang, 20)


ZUSATZ = {
    "ampel": _ampel, "verschiebung_allein": _verschiebung_allein, "restmenge": _restmenge,
    "nacht": _nacht, "regen_laufend": _regen_laufend, "orte_einzel": _orte_einzel,
    "sonderzeichen": _sonderzeichen, "sonderzeichen_radar": _sonderzeichen_radar,
    "maximal": _maximal, "buendel_viele": _buendel_viele,
}
ALLE_FAELLE = tuple(af.FAELLE) + tuple(ZUSATZ)


def nachricht(fall: str, lang: str):
    if fall in ZUSATZ:
        return ZUSATZ[fall](lang)
    return af.nachricht(fall, lang)


def telegram(fall: str, lang: str) -> str:
    """Telegram-Langform (``rich``) aus dem echten Renderer."""
    from output.renderers.alert.render import render_telegram

    return render_telegram(nachricht(fall, lang), lang=lang)


# ---------------------------------------------------------------------------
# Kanaele fuer die Paritaets-Referenz (AC-9)
# ---------------------------------------------------------------------------

def kanaele(fall: str, lang: str) -> dict[str, str]:
    """Alle Kanaele AUSSER der Telegram-Langform ueber die echten Versand-
    Bausteine: Renderer direkt und ``render_channel_texts``/``plan_telegram``
    (mit und ohne Test-Praefix). Premium-SMS sendet im Versand den ``sms_body``;
    die Telegram-Kurzform normalisiert genau diesen Text (#3759)."""
    return kanaele_msg(nachricht(fall, lang), lang)


def kanaele_msg(msg, lang: str) -> dict[str, str]:
    """Wie ``kanaele``, aber fuer eine fertige Nachricht (#3794: Buendel mit
    60/200 Orten, die nicht in ``ALLE_FAELLE`` stehen)."""
    from output.renderers.alert.render import (
        render_email, render_sms, render_subject,
    )
    from services.alert_channel_texts import plan_telegram, render_channel_texts
    from tests.helpers.kurzform_zeilen import normalisiere, pruefe_paritaet_mehrzeilig

    out = {"betreff": render_subject(msg, lang=lang), "sms": render_sms(msg)}
    html_, plain = render_email(msg, lang=lang)
    for name, prefix in (("versand", ""), ("versand_test", TEST_PREFIX)):
        texts = render_channel_texts(msg, lang=lang, prefix=prefix)
        plan = plan_telegram(msg, texts, style="kurzform", tz=af.TZ, lang=lang, prefix=prefix)
        assert len(plan.bubbles) == 1 and plan.bubbles[0].parse_mode is None
        # E-Mail traegt kein Praefix: HTML/Klartext je Fall nur einmal ablegen,
        # dafuer gegen den direkten Renderer UND den Versand-Baustein gepruefte Gleichheit.
        assert (texts.html, texts.plain) == (html_, plain)
        if not prefix:
            out["html"], out["klartext"] = texts.html, texts.plain
        out[f"{name}_betreff"] = texts.subject
        out[f"{name}_sms"] = texts.sms_body
        out[f"{name}_premium_sms"] = texts.sms_body
        # #3759: die Kurzform ist mehrzeilig; Referenz-Wert ist ihre normalisierte
        # Form, die Zeichen fuer Zeichen der SMS gleicht (Inhaltsaussage unveraendert).
        tg = plan.bubbles[0].render()
        pruefe_paritaet_mehrzeilig(tg, texts.sms_body)
        out[f"{name}_telegram_kurzform"] = normalisiere(tg)
    return out


def referenz_erzeugen() -> dict:
    daten = {"_hinweis": (
        "Stand VOR dem Umbau #3713 (Telegram-Langform des Alarms). 'kanaele' muss "
        "byte-gleich bleiben (AC-9); 'telegram_vorher' ist nur das Inhalts-Orakel "
        "fuer AC-3 und wird NICHT auf Gleichheit geprueft. Nie neu erzeugen, um "
        "einen roten Paritaetstest gruen zu machen."),
        "faelle": {}}
    for lang in SPRACHEN:
        for fall in ALLE_FAELLE:
            daten["faelle"][f"{fall}.{lang}"] = {
                "kanaele": kanaele(fall, lang), "telegram_vorher": telegram(fall, lang),
            }
    return daten


def referenz() -> dict:
    return json.loads(REFERENZ.read_text(encoding="utf-8"))["faelle"]


def vorher(fall: str, lang: str) -> str:
    return referenz()[f"{fall}.{lang}"]["telegram_vorher"]


# ---------------------------------------------------------------------------
# Leser des neuen Layouts (Spec "Zeilenform je Ereignis")
# ---------------------------------------------------------------------------

_BQ = re.compile(r"<blockquote expandable>(.*?)</blockquote>", re.S)
_TAG = re.compile(r"<[^>]+>")
_PRE = re.compile(r"<pre>(.*?)</pre>", re.S)


def bloecke(text: str) -> list[str]:
    return _BQ.findall(text)


def block(text: str) -> str:
    """Inhalt des EINEN aufklappbaren Blocks (Spec: genau einer je Nachricht)."""
    b = bloecke(text)
    assert len(b) == 1, (
        f"genau EIN <blockquote expandable> erwartet, gefunden {len(b)}:\n{text}")
    return b[0]


def sichtbar(text: str) -> str:
    return _BQ.sub("", text)


def klartext(text: str) -> str:
    return html.unescape(_TAG.sub("", text)).replace(" ", " ")


def pre_bloecke(text: str) -> list[str]:
    return _PRE.findall(text)


def sichtbare_zeilen(text: str) -> list[str]:
    return [z for z in sichtbar(text).split("\n") if z.strip()]


def ereignis_paare(text: str, *, vorspann: int = 0) -> list[tuple[str, str]]:
    """Ereignis-Zweizeiler der Nachricht: sichtbare Zeilen nach der Kopfzeile
    (plus ``vorspann`` weitere sichtbare Zeilen, z. B. Bezugszeile des Nachtrags),
    ohne kursive Stand-Zeile. Jede Zeile 1 hat KEINEN Einzug, jede Zeile 2
    beginnt mit dem Einzug."""
    zeilen = sichtbare_zeilen(text)[1 + vorspann:]
    zeilen = [z for z in zeilen if not z.startswith("<i>")]
    assert zeilen, f"keine Ereigniszeilen unter der Kopfzeile:\n{text}"
    assert len(zeilen) % 2 == 0, (
        "Ereignisse muessen als Zweizeiler stehen (Zeile 1 + eingerueckte Zeile 2); "
        f"ungerade Zeilenzahl {len(zeilen)}:\n" + "\n".join(zeilen))
    paare = list(zip(zeilen[0::2], zeilen[1::2]))
    for z1, z2 in paare:
        assert not z1.startswith(EINZUG) and z2.startswith(EINZUG), (
            "Zeile 1 ohne, Zeile 2 mit Einzug (vier U+00A0) erwartet:\n"
            f"  Zeile 1: {z1!r}\n  Zeile 2: {z2!r}")
    return paare


def zeile2(z2: str) -> str:
    """Klartext der eingerueckten Zeile ohne Einzug."""
    assert z2.startswith(EINZUG), f"Zeile 2 ohne Einzug: {z2!r}"
    return klartext(z2[len(EINZUG):])


def symbol(metric_id: str) -> str:
    """Orakel: Symbol aus dem Metrik-Katalog (eine Quelle, Spec Entscheidung 6)."""
    return get_metric(metric_id).symbol


def esc(text: str) -> str:
    return html.escape(text, quote=False)


_TRENNER = re.compile(r"[\s·→↑↓|:()]+")


def inhalts_tokens(text: str) -> set[str]:
    """Inhaltsangaben einer Nachricht als Wortmenge (Form-unabhaengig): Tags weg,
    Entities aufgeloest, getrennt an Leerraum und Layout-Zeichen."""
    roh = _TRENNER.split(klartext(text))
    return {t.rstrip(",") for t in roh if t.rstrip(",")}


# ---------------------------------------------------------------------------
# #3794: Vorher-Stand vor der Aufteilung des Radar-Buendels
# ---------------------------------------------------------------------------

REFERENZ_3794 = (Path(__file__).resolve().parents[1] / "fixtures" / "alarm_3794_mehrteilig"
                 / "vorher.json")
#: Telegram-Langform, die #3794 NICHT veraendern darf (einteiliges Buendel,
#: Einzel-Radar, Aenderungs-Alarm einschliesslich Kappungsfall).
FAELLE_3794_TELEGRAM = ("regen_buendel", "buendel_viele", "regen_einzel", "regen_spaet",
                        "nachtrag", "abweichung_wind", "abweichung_mehrfach", "maximal")
#: Ortszahlen, deren uebrige Kanaele (E-Mail, SMS, Premium-SMS, Kurzform) gleich bleiben.
ORTSZAHLEN_3794 = (60, 200)


def referenz_3794_erzeugen() -> dict:
    daten = {"_hinweis": (
        "Stand VOR #3794 (Telegram-Radar-Buendel mehrteilig). Muss byte-gleich "
        "bleiben (AC-1, AC-10). Nie neu erzeugen, um einen roten Test gruen zu machen."),
        "telegram": {}, "kanaele": {}}
    for lang in SPRACHEN:
        for fall in FAELLE_3794_TELEGRAM:
            daten["telegram"][f"{fall}.{lang}"] = telegram(fall, lang)
        for n in ORTSZAHLEN_3794:
            daten["kanaele"][f"buendel_{n}.{lang}"] = kanaele_msg(buendel_viele(lang, n), lang)
    return daten


def referenz_3794() -> dict:
    return json.loads(REFERENZ_3794.read_text(encoding="utf-8"))


if __name__ == "__main__":
    import sys

    ziel, daten = ((REFERENZ_3794, referenz_3794_erzeugen()) if sys.argv[1:] == ["3794"]
                   else (REFERENZ, referenz_erzeugen()))
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_text(json.dumps(daten, ensure_ascii=False, indent=1,
                               sort_keys=True) + "\n", encoding="utf-8")
    print(ziel)
