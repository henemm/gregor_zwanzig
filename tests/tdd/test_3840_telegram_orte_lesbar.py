"""TDD RED -- #3840: Orte-Telegram lesbar (Stundenverlauf, gedrehter Ausblick,
beschriftete Warnquelle).

SPEC: docs/specs/modules/telegram_orte_lesbar_3840.md (AC-1 bis AC-13)

Kern-Schicht, deterministisch, ohne Netz, KEIN Mock()/patch()/MagicMock:

* Orte-Telegram ueber den ECHTEN Versand-/Vorschau-Einstieg
  ``compare_briefing_aufbau.compare_kanaltexte_rendern`` (Render-Optionen aus
  ``resolve_compare_render_options`` des rohen Presets, Wetter = echte DTOs der
  Golden-Fixture ``tests/helpers/vergleichs_mail_fixture.py``).
* Versand gegen Vorschau und zwei Nutzer (AC-1, AC-10) ueber
  ``send_one_compare_preset`` bzw. ``compare_briefing_bauen`` mit getrennten
  Datenverzeichnissen; einzige Naht ist der Wetterlauf (echte Subklasse von
  ``ComparisonEngine``, Live-Wetter ist in der Kern-Schicht verboten) und die
  Transport-Sinks -- Muster ``tests/tdd/test_compare_briefing_aufbau.py``.
* Trip-Telegram (AC-7, AC-8) ueber die Golden-Fixture
  ``tests/helpers/telegram_briefing_fixture.build_bubbles``.

Orakel kommen aus unabhaengigen Quellen: Zellkette der Orte-Mail
(``hour_cell_texts(..., html=False)``), Katalog-Kuerzel (``compact_label``),
Wochentage (``fmt_weekday``), Quellen-Namen (``official_alert_source_label``),
Zeilennamen woertlich aus der PO-Entscheidung (Issue #3840, Kommentar
7659562071) und die bestehenden Goldens.
"""
from __future__ import annotations

import copy
import dataclasses
import html
import json
import re
import threading
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from freezegun import freeze_time

from app.metric_catalog import get_metric
from i18n import t, tn
from tests.helpers.vergleichs_mail_fixture import JETZT_UTC
from tests.tdd import _3869_orte_telegram_helfer as H
from tests.tdd._3710_steckbrief_helfer import aufklappbar, klartext, sichtbar
from tests.tdd._telegram_orte_fixtures import ALLE_PAARE, preset, voll_result

REPO_ROOT = Path(__file__).resolve().parents[2]
MESSAGES = REPO_ROOT / "src" / "i18n" / "messages"

#: Ueberschrift des Stundenverlaufs (PO-Wortlaut, Telegram-HTML).
KOPF_STUNDEN_DE = "<b>Stundenverlauf</b> (Ortszeit)"

#: Zeilennamen des gedrehten Ausblicks, woertlich aus der PO-Entscheidung.
NAMEN_DE = {
    "wind_chill": "Gefühlt °", "wind": "Wind km/h", "wind_direction": "Richtung",
    "gust": "Böen km/h", "rain_probability": "Regen %", "precipitation": "Regen mm",
    "sunshine": "Sonne h", "thunder": "Gewitter", "cloud_total": "Wolken %",
    "uv_index": "UV", "cloud_low": "W. tief %", "cloud_mid": "W. mitt %",
    "cloud_high": "W. hoch %", "humidity": "Feuchte %", "precip_type": "Art",
    "dewpoint": "Taupkt °", "visibility": "Sicht km",
}
SIEBZEHN = list(NAMEN_DE)
#: Deutsche Woerter der Zeilennamen -- duerfen in EN nicht stehen.
DEUTSCHE_WOERTER = ("Gefühlt", "Richtung", "Böen", "Regen", "Sonne", "Gewitter",
                    "Wolken", "Feuchte", "Taupkt", "Sicht", "tief", "mitt", "hoch")

#: Stundenverlauf-Auswahl aus AC-2 (T, TF, W, G, R, UV, TH, R%).
AC2_AUSWAHL = ["temperature", "wind_chill", "wind", "gust", "precipitation", "uv_index",
               "thunder", "rain_probability"]
#: Ausblick-Groessen mit reinen Zahlenwerten (Ausrichtung pruefbar).
AUSBLICK_ZAHLEN = ["rain_probability", "gust", "precipitation", "wind", "humidity", "uv_index"]

#: Vorlauf der Ausblick-Tage in der Golden-Fixture (ab 30.10.2026).
AUSBLICK_TAGE = [date(2026, 10, 30) + timedelta(days=i) for i in range(3)]

_PRE = re.compile(r"<pre>(.*?)</pre>", re.S)
_KOPF_GENERISCH = re.compile(r"^<b>[^<]+</b> \([^()]+\)$")


# ---------------------------------------------------------------------------
# Rendern ueber den echten Einstieg
# ---------------------------------------------------------------------------


def _kontext(roh: dict, *, result=None, vortag: dict | None = None) -> dict:
    from services.report_config_resolver import resolve_compare_render_options

    preset_ = copy.deepcopy(roh)
    kontext = {"opts": resolve_compare_render_options(preset_), "result": result or voll_result(),
               "preset": preset_, "name": preset_["name"]}
    if vortag is not None:
        kontext["vortag"] = vortag
    return kontext


def _telegram(roh: dict, *, lang: str = "de", result=None, vortag: dict | None = None) -> list[str]:
    """Orte-Telegram (Langform) des echten Einstiegs: ``[Kopf, Ort_1, ...]``."""
    from services.compare_briefing_aufbau import compare_kanaltexte_rendern

    with freeze_time(JETZT_UTC):
        _sms, tg = compare_kanaltexte_rendern(_kontext(roh, result=result, vortag=vortag), lang=lang)
    assert isinstance(tg, list) and len(tg) >= 2, f"Vorbedingung: Kopf + Orte erwartet: {tg!r}"
    return tg


def _zeile(mid: str, **places) -> dict:
    """Tabellenzeile mit frei waehlbaren Orten (Standard: alles an)."""
    p = {"email": True, "sms": True, "telegram": True, "hourly": True, "outlook": True}
    p.update(places)
    return {"metric_id": mid, "places": p}


def _preset_mit(zeilen: list[dict], **extra) -> dict:
    """Roh-Preset ueber den Fixture-Baustein mit eigenen Zeilen (Grundauswahl = Zeilen)."""
    roh = preset([], extra_zeilen=zeilen)
    mids = list(dict.fromkeys(z["metric_id"] for z in zeilen))
    roh["display_config"]["active_metrics"] = [
        {"metric_id": m, "aggregation": next(a for mm, a in ALLE_PAARE if mm == m)} for m in mids]
    roh.update(extra)
    return roh


def _ort_ersetzen(result, index: int, **felder):
    orte = list(result.locations)
    orte[index] = dataclasses.replace(orte[index], **felder)
    return dataclasses.replace(result, locations=orte)


def _punkte_ohne(punkte, **felder):
    return [dataclasses.replace(p, **felder) for p in punkte]


def _warnungen():
    """Amtliche Gewitter-Warnung (GeoSphere) + Lawinen-Lagebericht (SLF, mit Link)."""
    from services.official_alerts.models import OfficialAlert

    gewitter = OfficialAlert(
        source="geosphere", hazard="thunderstorm", level=3, label="Gewitter",
        valid_from=datetime(2026, 10, 29, 11, 0, tzinfo=timezone.utc),
        valid_to=datetime(2026, 10, 29, 19, 0, tzinfo=timezone.utc), region_label="Osttirol")
    lawine = OfficialAlert(
        source="slf_bulletin:CH-1", hazard="avalanche_bulletin", level=3, label="Lawinenstufe 3",
        scale="eaws", native_level=3,
        valid_from=datetime(2026, 10, 29, 11, 0, tzinfo=timezone.utc),
        valid_to=datetime(2026, 10, 30, 15, 0, tzinfo=timezone.utc), region_label="Nordtirol",
        url="https://avalanche.report/bulletin?a=1&b=2")
    return [gewitter, lawine]


# ---------------------------------------------------------------------------
# Leser der Nachricht
# ---------------------------------------------------------------------------


def _pre_nach(zeilen: list[str], i: int) -> tuple[list[str], int]:
    """``<pre>``-Inhalt, der in Zeile ``i + 1`` beginnt -> (Klartext-Zeilen, Endzeile)."""
    rest = "\n".join(zeilen[i + 1:])
    assert rest.startswith("<pre>"), (
        f"direkt nach {zeilen[i]!r} muss eine <pre>-Tabelle stehen, war: {rest[:120]!r}")
    inhalt = rest[len("<pre>"):rest.index("</pre>")]
    tabelle = html.unescape(inhalt).split("\n")
    return tabelle, i + inhalt.count("\n") + 1


def _stundenverlauf(nachricht: str, kopf: str = KOPF_STUNDEN_DE
                    ) -> tuple[int, list[list[str]], int]:
    """(Zeile der Ueberschrift, Tabellen, Endzeile der letzten Tabelle); seit #3869
    stehen unter der Ueberschrift eine oder mehrere Tabellen direkt nacheinander."""
    zeilen = nachricht.split("\n")
    assert kopf in zeilen, (
        f"Ueberschrift {kopf!r} des Stundenverlaufs fehlt in der Ort-Nachricht:\n{nachricht}")
    i = ende = zeilen.index(kopf)
    tabellen = []
    while not tabellen or zeilen[ende + 1:] and zeilen[ende + 1].startswith("<pre>"):
        tabelle, ende = _pre_nach(zeilen, ende)
        tabellen.append(tabelle)
    return i, tabellen, ende


def _kuerzel(tabellen: list[list[str]]) -> list[str]:
    """Zeitspalte + Spaltenkuerzel aller Stundentabellen in Lesefolge; jede Tabelle
    beginnt mit derselben Zeitspalte (#3869)."""
    koepfe = [tab[0].split() for tab in tabellen]
    assert len({k[0] for k in koepfe}) == 1, f"Zeitspalte je Tabelle erwartet: {koepfe}"
    return koepfe[0][:1] + [k for kopf in koepfe for k in kopf[1:]]


def _ausblick(nachricht: str, lang: str = "de") -> tuple[list[str], list[str]]:
    """(Tabellenzeilen des Ausblicks, sichtbare Klartext-Zeilen nach der Tabelle): seit
    #3869 steht er sichtbar unter fetter Ueberschrift, nicht im aufklappbaren Block."""
    from output.renderers.telegram_blocks import esc

    zeilen = sichtbar(nachricht).split("\n")
    kopf = f"<b>{esc(t('telegram.kopf.ausblick', lang))}</b>"
    assert kopf in zeilen, f"Vorbedingung: sichtbare Ausblick-Ueberschrift fehlt:\n{nachricht}"
    tabelle, ende = _pre_nach(zeilen, zeilen.index(kopf))
    return tabelle, [klartext(z) for z in zeilen[ende + 1:] if z.strip()]


def _ohne_wert(nachricht: str, lang: str = "de") -> list[str]:
    """Namen der EINEN Zeile "ohne Wert" im aufklappbaren Block (#3869 B6)."""
    ohne = t("vergleich.telegram.ohne_wert", lang, liste="").strip()
    zeilen = [z for b in aufklappbar(nachricht) for z in klartext(b).split("\n")
              if z.startswith(ohne)]
    assert klartext(nachricht).count(ohne) == len(zeilen) <= 1, (
        f"hoechstens eine Zeile {ohne!r}, nur im Block:\n{nachricht}")
    return [n.strip() for z in zeilen for n in z[len(ohne):].split(",")]


def _ist_hinweis(zeile: str, lang: str) -> bool:
    ohne = t("vergleich.telegram.ohne_wert", lang, liste="").strip()
    return "↳" in zeile or zeile.strip().startswith(ohne)


def _tabellenzeilen(tabelle: list[str], lang: str) -> list[str]:
    """Kopf + Wertzeilen (ohne ``ohne Wert``- und ``↳``-Zeilen)."""
    return [z for z in tabelle if z.strip() and not _ist_hinweis(z, lang)]


def _tage(lang: str) -> list[str]:
    from i18n.format import fmt_weekday

    return [fmt_weekday(d, lang) for d in AUSBLICK_TAGE]


def _zeile_mit_namen(tabelle: list[str], name: str) -> str | None:
    treffer = [z for z in tabelle if z.startswith(name + " ")]
    assert len(treffer) <= 1, f"Zeilenname {name!r} mehrfach: {treffer}"
    return treffer[0] if treffer else None


def _namensspalte(zeilen: list[str]) -> list[str]:
    """Zeilennamen einer gedrehten Tabelle ohne Kenntnis der Namen: kleinste
    Spaltenposition, an der JEDE Zeile ein Leerzeichen hat (Ende der Namensspalte)."""
    breite = max(len(z) for z in zeilen)
    for k in range(1, breite):
        if all(len(z) > k and z[k] == " " for z in zeilen):
            return [z[:k].strip() for z in zeilen]
    return [z.strip() for z in zeilen]


def _limit_hinweise(lang: str) -> list[str]:
    return [tn(f"allgemein.telegram_limit.{form}", n, lang)
            for form in ("vergleich", "route") for n in range(1, 30)]


def _mail_zellen(loc, opts, roh: dict, lang: str = "de"):
    """Orakel: (sichtbare Mail-Spalten, Zellkette je Stunde) der Orte-Mail."""
    from app.ampel import ampel_mit_bezug, bezug_fuer, resolve_ampel
    from output.renderers.email.compare_html import (
        _should_merge_wind_dir, _visible_hour_metrics, build_hour_metrics, hour_cell_texts,
    )

    ampel = ampel_mit_bezug(resolve_ampel(roh), bezug_fuer(loc.location))
    sichtbar_ = _visible_hour_metrics(list(opts.hourly_metrics), build_hour_metrics(ampel=ampel))
    merge = _should_merge_wind_dir(list(opts.hourly_metrics))
    zellen = [hour_cell_texts(dp, sichtbar_, merge, lang=lang, ampel=ampel, html=False,
                              hourly_metric_formats=opts.hourly_metric_formats)
              for dp in loc.hourly_data]
    return sichtbar_, zellen


def _ortsstunde(loc, dp) -> str:
    from utils.timezone import local_hour, location_tz

    return f"{local_hour(dp.ts, location_tz(loc.location)):02d}"


def _spalten_enden(zeile: str, texte: list[str]) -> list[int]:
    pos, enden = 0, []
    for text in texte:
        i = zeile.index(text, pos)
        pos = i + len(text)
        enden.append(pos)
    return enden


# ═══════════════════════════ AC-1 ════════════════════════════════════════════


def test_ac1_stundenverlauf_sichtbar_unter_werten_vor_vortag_und_block():
    """AC-1: Given ein Orte-Abo mit eingeschaltetem Stundenverlauf, Stundendaten und
    Vortag-Stand / When die Telegram-Langform gebaut wird / Then steht in jeder
    Ort-Nachricht sichtbar (nicht im aufklappbaren Block) unter den Hauptwerten die
    Ueberschrift "Stundenverlauf (Ortszeit)" mit einer Tabelle, direkt danach die
    Vortag-Zeile, danach erst der aufklappbare Block."""
    from tests.helpers.telegram_briefing_fixture import _day_comparison

    result = voll_result()
    vortag = {lr.location.id: _day_comparison() for lr in result.locations}
    # #3869 B9: Sonne und Feuchte (gruen, Platz 9/10) halten den aufklappbaren Block.
    msgs = _telegram(preset(AC2_AUSWAHL + ["sunshine", "humidity"]), result=result, vortag=vortag)

    for msg in msgs[1:]:
        assert KOPF_STUNDEN_DE in sichtbar(msg), (
            f"AC-1: Ueberschrift {KOPF_STUNDEN_DE!r} muss SICHTBAR (ausserhalb des "
            f"aufklappbaren Blocks) stehen:\n{msg}")
        i, tabellen, ende = _stundenverlauf(msg)
        zeilen = msg.split("\n")
        assert i > 1, f"AC-1: Stundenverlauf muss unter den Hauptwerten stehen:\n{msg}"
        assert all(len(tab) >= 2 for tab in tabellen), f"AC-1: Tabelle ohne Wertzeilen: {tabellen}"
        # F003/#3869: gebuendelte Gewitter-Vermerke stehen direkt unter der Tabelle.
        while re.match(r"^[\d–, ]+ Uhr ↳ ", zeilen[ende + 1]):
            ende += 1
        assert zeilen[ende + 1].startswith("Ggü. Vortag:"), (
            f"AC-1: direkt nach der Stundentabelle muss die Vortag-Zeile folgen, war "
            f"{zeilen[ende + 1]!r}:\n{msg}")
        assert zeilen[ende + 2] == "<b>3-Tages-Ausblick</b>", (
            f"AC-1/#3869: nach der Vortag-Zeile folgt der sichtbare Ausblick:\n{msg}")
        bq = next(n for n, z in enumerate(zeilen) if z.startswith("<blockquote"))
        assert ende + 2 < bq, f"AC-1: Vortag-Zeile und Tabellen vor dem Block:\n{msg}"


# ═══════════════════════════ AC-2 ════════════════════════════════════════════


@pytest.mark.parametrize("ort_index", [0, 2], ids=["Innsbruck", "Kufstein"])
def test_ac2_zellen_gleich_der_mail_zellkette_reihenfolge_kuerzel_rechtsbuendig(ort_index):
    """AC-2: Given ein Ort mit Stundendaten und die Auswahl T, TF, W, G, R, UV, TH, R% /
    When der Stundenverlauf gebaut wird / Then entspricht jede Zelle exakt der Zellkette
    der Orte-Mail (``hour_cell_texts``, ``html=False``) fuer dieselbe Stunde ohne °/%
    (#3869 B5: Einheit in der Legende), die Spalten stehen in Mail-Reihenfolge (#3869 B1:
    ueber alle Tabellen), der Kopf traegt die Tabellen-Kuerzel und die Zahlen stehen
    rechtsbuendig; Zeitspalte je Tabelle = Ortszeit-Stunde."""
    from services.report_config_resolver import resolve_compare_render_options

    roh = preset(AC2_AUSWAHL)
    opts = resolve_compare_render_options(copy.deepcopy(roh))
    result = voll_result()
    loc = result.locations[ort_index]
    msg = _telegram(roh, result=result)[1 + ort_index]
    _i, tabellen, _e = _stundenverlauf(msg)

    sichtbar_, zellen = _mail_zellen(loc, opts, roh)
    assert [m["metric_id"] for m in sichtbar_] == AC2_AUSWAHL, (
        f"Vorbedingung Orakel: Mail-Spalten {[m['metric_id'] for m in sichtbar_]}")
    kopf = _kuerzel(tabellen)
    assert kopf == [t("telegram.tabelle.zeit", "de")] + [
        get_metric(m["metric_id"]).compact_label for m in sichtbar_], (
        f"AC-2: Kopf muss die Tabellen-Kuerzel in Mail-Reihenfolge tragen, war {kopf}")

    ab = 0
    for tabelle in tabellen:
        daten, anzahl = tabelle[1:], len(tabelle[0].split()) - 1
        assert len(daten) == len(loc.hourly_data), (
            f"AC-2: je Stunde genau eine Zeile erwartet ({len(loc.hourly_data)}), war {daten}")
        enden: list[list[int]] = []
        for zeile, dp, kette in zip(daten, loc.hourly_data, zellen):
            texte = [text.rstrip("°%") for _label, text in kette[ab:ab + anzahl]]
            soll = [_ortsstunde(loc, dp)] + [tok for text in texte for tok in text.split()]
            assert zeile.split() == soll, (
                f"AC-2: Zellen weichen von der Mail-Zellkette ab:\nist:  {zeile!r}\nsoll: {soll}")
            enden.append(_spalten_enden(zeile, [_ortsstunde(loc, dp)] + texte))
        for spalte, m in enumerate(sichtbar_[ab:ab + anzahl], start=1):
            ends = {e[spalte] for e in enden}
            assert len(ends) == 1, (
                f"AC-2: Spalte {m['metric_id']} nicht rechtsbuendig (Zellenden {sorted(ends)}):\n"
                + "\n".join(tabelle))
        ab += anzahl


# ═══════════════════════════ AC-3 ════════════════════════════════════════════


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac3_jede_pre_zeile_hoechstens_32_zeichen_ohne_kappung(lang):
    """AC-3: Given 17 Ausblick-Werte und viele Stundenspalten, auch EN / When die
    Telegram-Nachricht eines Ortes gebaut wird / Then ist keine Zeile einer Stunden- oder
    Ausblick-Tabelle laenger als 32 Zeichen; passen die Stundenspalten nicht, entstehen
    mehrere Tabellen (je Stunde genau eine Zeile, kein Umbruch) mit JEDER Spalte, die
    einen Wert hat, ohne Kappungshinweis (#3869 B1)."""
    roh = preset(SIEBZEHN + ["temperature"])
    msgs = _telegram(roh, lang=lang)

    for msg in msgs[1:]:
        for block in _PRE.findall(msg):
            for z in _tabellenzeilen(html.unescape(block).split("\n"), lang):
                assert len(z) <= 32, (
                    f"AC-3 ({lang}): <pre>-Zeile mit {len(z)} > 32 Zeichen: {z!r}\n{msg}")

    msg = msgs[1]
    from services.report_config_resolver import resolve_compare_render_options

    kopf = next((z for z in sichtbar(msg).split("\n") if _KOPF_GENERISCH.match(z)), None)
    assert kopf is not None, f"AC-3 ({lang}): Stundenverlauf-Ueberschrift fehlt:\n{msg}"
    _i, tabellen, _ende = _stundenverlauf(msg, kopf)
    loc = voll_result().locations[0]
    assert len(tabellen) > 1, f"Vorbedingung: Spalten passen nicht in eine Tabelle: {tabellen}"
    assert all(len(tab) == 1 + len(loc.hourly_data) for tab in tabellen), (
        f"AC-3 ({lang}): kein Umbruch -- je Stunde genau eine Zeile: {tabellen}")
    opts = resolve_compare_render_options(copy.deepcopy(roh))
    soll = [get_metric(m["metric_id"]).compact_label for m in _mail_zellen(loc, opts, roh)[0]
            if any(getattr(dp, m["key"], None) is not None for dp in loc.hourly_data)]
    assert _kuerzel(tabellen)[1:] == soll, f"AC-3 ({lang}): Spalten fehlen, soll {soll}: {tabellen}"
    text = klartext("\n".join(msgs))
    assert not any(h in text for h in _limit_hinweise(lang)), f"AC-3 ({lang}): Hinweis da:\n{text}"
    assert "Telegram-Limit" not in text and "Telegram limit" not in text, text


# ═══════════════════════════ AC-4 ════════════════════════════════════════════


def test_ac4_stundenspalte_ohne_wert_entfaellt_mit_hinweis():
    """AC-4: Given eine Stundenspalte (Sicht) ohne Wert in allen Stunden / When die
    Nachricht gebaut wird / Then fehlt die Spalte in der Tabelle und der Name steht im
    Hinweis "ohne Wert: ..." des aufklappbaren Blocks."""
    zeilen = [_zeile(m) for m in ["temperature", "wind", "gust"]] + [
        _zeile("visibility", telegram=False, outlook=False, sms=False)]
    roh = _preset_mit(zeilen)
    result = voll_result()
    loc = result.locations[0]
    result = _ort_ersetzen(result, 0, hourly_data=_punkte_ohne(loc.hourly_data, visibility_m=None))
    msg = _telegram(roh, result=result)[1]

    _i, tabellen, _e = _stundenverlauf(msg)
    kopf = _kuerzel(tabellen)
    assert get_metric("visibility").compact_label not in kopf, (
        f"AC-4: Spalte Sicht ohne Wert muss entfallen: {kopf}")
    assert get_metric("wind").compact_label in kopf, f"Vorbedingung: Wind-Spalte fehlt: {kopf}"
    assert "Sichtweite" in _ohne_wert(msg), (
        f"AC-4: Hinweis 'ohne Wert: ...' mit Sichtweite fehlt im Block:\n{msg}")


def test_ac4_ausblick_zeile_ohne_wert_entfaellt_gewitter_bleibt():
    """AC-4: Given eine Ausblick-Zeile (Sicht) ohne Wert an allen Tagen und kein
    Gewitter / When der Ausblick gebaut wird / Then entfaellt die Sicht-Zeile, im Block
    steht "ohne Wert: Sichtweite (Ausblick)" (#3869 B6: heute hat sie einen Wert), die
    Gewitter-Zeile bleibt mit lauter "–" stehen."""
    roh = preset(["wind", "thunder", "visibility"])
    result = voll_result()
    loc = result.locations[0]
    result = _ort_ersetzen(
        result, 0, outlook_hourly_data=_punkte_ohne(loc.outlook_hourly_data, visibility_m=None))
    msg = _telegram(roh, result=result)[1]
    tabelle, _danach = _ausblick(msg)
    zeilen = _tabellenzeilen(tabelle, "de")

    assert _zeile_mit_namen(zeilen, NAMEN_DE["wind"]) is not None, (
        f"AC-4/AC-6: Zeile {NAMEN_DE['wind']!r} fehlt im gedrehten Ausblick:\n" + "\n".join(tabelle))
    assert _zeile_mit_namen(zeilen, NAMEN_DE["visibility"]) is None, (
        "AC-4: Sicht-Zeile ohne Wert muss entfallen:\n" + "\n".join(tabelle))
    gewitter = _zeile_mit_namen(zeilen, NAMEN_DE["thunder"])
    assert gewitter is not None, "AC-4: Gewitter-Zeile muss bleiben:\n" + "\n".join(tabelle)
    assert "–" in gewitter, f"AC-4: Gewitter-Zeile ohne '–': {gewitter!r}"
    assert _ohne_wert(msg) == ["Sichtweite (Ausblick)"], (
        f"AC-4: Hinweis 'ohne Wert: Sichtweite (Ausblick)' fehlt im Block:\n{msg}")


# ═══════════════════════════ AC-5 ════════════════════════════════════════════


def test_ac5_ohne_stundenverlauf_kein_block():
    """AC-5: Given ein Abo mit ausgeschaltetem Stundenverlauf (``hourly_enabled=False``)
    oder leerer Stundenverlauf-Auswahl / When die Telegram-Langform gebaut wird / Then
    enthaelt keine Ort-Nachricht die Ueberschrift "Stundenverlauf" -- waehrend dasselbe
    Abo mit eingeschaltetem Stundenverlauf sie zeigt (Gegenprobe)."""
    an = _telegram(preset(AC2_AUSWAHL))
    assert all(KOPF_STUNDEN_DE in m for m in an[1:]), (
        "Gegenprobe AC-5: mit eingeschaltetem Stundenverlauf muss jede Ort-Nachricht "
        f"{KOPF_STUNDEN_DE!r} tragen:\n" + "\n\n".join(an))

    aus = preset(AC2_AUSWAHL)
    aus["hourly_enabled"] = False
    leer = _preset_mit([_zeile(m, hourly=False) for m in AC2_AUSWAHL])
    for name, roh in (("hourly_enabled=False", aus), ("leere Auswahl", leer)):
        for msg in _telegram(roh)[1:]:
            assert "Stundenverlauf" not in msg, f"AC-5 ({name}): Stundenverlauf trotzdem da:\n{msg}"


# ═══════════════════════════ AC-6 ════════════════════════════════════════════


def test_ac6_ausblick_gedreht_tage_als_spalten_namen_mit_einheit_rechtsbuendig():
    """AC-6: Given ein Orte-Abo mit Ausblick-Auswahl / When der 3-Tages-Ausblick
    erscheint / Then ist er eine Tabelle mit einer Zeile je Wert und einer Spalte je Tag
    (Kopf Fr Sa So), deutschen Zeilennamen mit Einheit (z. B. "Wind km/h", "Regen mm"),
    Werten ohne Einheit rechtsbuendig; "Name: Wert"-Zellen entfallen."""
    from output.renderers.compare_outlook_metric_ids import outlook_columns

    auswahl = AUSBLICK_ZAHLEN + ["thunder"]
    tabelle, _danach = _ausblick(_telegram(preset(auswahl))[1])
    zeilen = _tabellenzeilen(tabelle, "de")

    assert zeilen[0].split() == _tage("de"), (
        f"AC-6: Kopfzeile muss die Tag-Kuerzel {_tage('de')} tragen, war {zeilen[0]!r}")
    for mid in auswahl:
        assert _zeile_mit_namen(zeilen, NAMEN_DE[mid]) is not None, (
            f"AC-6: Zeile {NAMEN_DE[mid]!r} fehlt:\n" + "\n".join(tabelle))
    enden = []
    for mid in AUSBLICK_ZAHLEN:
        zeile = _zeile_mit_namen(zeilen, NAMEN_DE[mid])
        werte = zeile[len(NAMEN_DE[mid]):].split()
        assert len(werte) == 3, f"AC-6: je Tag ein Wert erwartet: {zeile!r}"
        for w in werte:
            assert not re.search(r"(%|mm|km/h|°)$", w), f"AC-6: Wert mit Einheit {w!r} in {zeile!r}"
        enden.append(_spalten_enden(zeile, [NAMEN_DE[mid]] + werte)[1:])
    for spalte in range(3):
        ends = {e[spalte] for e in enden}
        assert len(ends) == 1, (
            f"AC-6: Werte der Tagesspalte {spalte + 1} nicht rechtsbuendig: {sorted(ends)}\n"
            + "\n".join(tabelle))
    text = "\n".join(tabelle)
    for spalte in outlook_columns(auswahl):
        assert f"{spalte['label']}:" not in text, (
            f"AC-6: Fliesstext-Zelle {spalte['label']!r}: steht noch im Ausblick:\n{text}")


# ═══════════════════════════ AC-7 ════════════════════════════════════════════


def _ausblick_zeilen(lang: str = "de", *, auswahl=None, result=None, note: str | None = None):
    """Ausblick-Zeilen (Stage-Dicts) aus dem echten Zeilenbau der Orte."""
    from app.ampel import resolve_ampel
    from output.renderers.email.compare_html import _build_location_outlook_rows

    roh = preset(auswahl or AUSBLICK_ZAHLEN)
    ergebnis = result or voll_result()
    rows = _build_location_outlook_rows(ergebnis.locations[0], auswahl or AUSBLICK_ZAHLEN, None,
                                        lang, ampel=resolve_ampel(roh),
                                        time_window=ergebnis.time_window)
    assert len(rows) == 3, f"Vorbedingung: drei Ausblick-Tage erwartet: {rows}"
    if note:
        rows[1] = {**rows[1], "note": note}
    return rows


def _trip_ausblick(rows, auswahl, lang: str = "de") -> list[str]:
    from tests.helpers.telegram_briefing_fixture import build_bubbles

    texte = [b.text for b in build_bubbles(multi_day_trend=rows, outlook_metrics=auswahl, lang=lang)]
    kopf = t("telegram.kopf.ausblick", lang)
    treffer = [m for m in texte if klartext(m).split("\n")[0] == kopf]
    assert len(treffer) == 1, f"Vorbedingung: genau eine Ausblick-Nachricht im Trip: {texte}"
    return treffer[0].split("\n")


def test_ac7_trip_ausblick_mit_auswahl_hat_dieselbe_gedrehte_form():
    """AC-7: Given ein Trip mit Telegram-Briefing und Ausblick-Auswahl / When das
    Trip-Telegram gebaut wird / Then hat sein Ausblick dieselbe gedrehte Tabellenform
    wie bei den Orten (Kopf = Tag-Kuerzel, eine Zeile je Wert mit deutschem Namen)."""
    rows = _ausblick_zeilen()
    zeilen = _trip_ausblick(rows, AUSBLICK_ZAHLEN)
    tabelle, _ende = _pre_nach(zeilen, 0)
    tabelle = _tabellenzeilen(tabelle, "de")
    assert tabelle[0].split() == _tage("de"), (
        f"AC-7: Trip-Ausblick muss als Kopf die Tag-Kuerzel tragen, war {tabelle[0]!r}")
    namen_trip = [n for n in (NAMEN_DE[m] for m in AUSBLICK_ZAHLEN) if _zeile_mit_namen(tabelle, n)]
    assert namen_trip == [NAMEN_DE[m] for m in AUSBLICK_ZAHLEN], (
        f"AC-7: Trip-Ausblick ohne gedrehte Zeilen {namen_trip}:\n" + "\n".join(tabelle))
    orte, _d = _ausblick(_telegram(preset(AUSBLICK_ZAHLEN))[1])
    assert _namensspalte(_tabellenzeilen(orte, "de")[1:]) == _namensspalte(tabelle[1:]), (
        "AC-7: Trip- und Orte-Ausblick muessen dieselben Zeilennamen tragen")


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac7_fester_trip_ausblick_ohne_auswahl_byte_gleich(lang):
    """AC-7 (Waechter): Given ein Trip ohne Ausblick-Auswahl / When das Trip-Telegram
    gebaut wird / Then bleibt es Zeichen fuer Zeichen wie die Golden-Datei."""
    from tests.helpers.telegram_briefing_fixture import build_texts, golden_path, join_bubbles

    assert join_bubbles(build_texts(lang=lang)) == golden_path(lang).read_text(encoding="utf-8"), (
        f"AC-7: fester Trip-Ausblick ({lang}) hat sich veraendert")


# ═══════════════════════════ AC-8 ════════════════════════════════════════════


def test_ac8_vermerk_mit_tagkuerzel_unter_tabelle_nach_ohne_wert():
    """AC-8: Given ein Ausblick-Tag mit Vermerk und eine Zeile ohne Wert / When der
    gedrehte Ausblick gebaut wird / Then steht der Vermerk mit vorangestelltem
    Tag-Kuerzel und "↳" unter der Tabelle, nach dem Hinweis "ohne Wert", nie in der
    Tabelle."""
    vermerk = "Datenlücke 14–16 Uhr"
    result = voll_result()
    loc = result.locations[0]
    result = _ort_ersetzen(
        result, 0, outlook_hourly_data=_punkte_ohne(loc.outlook_hourly_data, visibility_m=None))
    auswahl = ["wind", "thunder", "visibility"]
    rows = _ausblick_zeilen(auswahl=auswahl, result=result, note=vermerk)
    zeilen = [klartext(z) for z in _trip_ausblick(rows, auswahl)]

    tage = _tage("de")
    kopf = next((n for n, z in enumerate(zeilen) if z.split() == tage), None)
    assert kopf is not None, f"AC-8: gedrehte Kopfzeile {tage} fehlt:\n" + "\n".join(zeilen)
    namen = [n for n, z in enumerate(zeilen)
             if any(z.startswith(NAMEN_DE[m] + " ") for m in ("wind", "thunder"))]
    assert len(namen) == 2, "AC-8: Wind- und Gewitter-Zeile erwartet:\n" + "\n".join(zeilen)
    ohne = next((n for n, z in enumerate(zeilen) if z.strip() == "ohne Wert: Sicht"), None)
    vm = [n for n, z in enumerate(zeilen) if "↳" in z]
    assert ohne is not None, "AC-8: 'ohne Wert: Sicht' fehlt:\n" + "\n".join(zeilen)
    assert len(vm) == 1, "AC-8: genau ein Vermerk erwartet:\n" + "\n".join(zeilen)
    assert max(namen) < ohne < vm[0], (
        "AC-8: Reihenfolge Tabelle < 'ohne Wert' < Vermerk verletzt:\n" + "\n".join(zeilen))
    assert not any("↳" in z for z in zeilen[kopf:max(namen) + 1]), "AC-8: Vermerk in der Tabelle"
    z = zeilen[vm[0]]
    assert vermerk in z and re.search(rf"\b{tage[1]}\b.*↳|↳.*\b{tage[1]}\b", z), (
        f"AC-8: Vermerk ohne Tag-Kuerzel {tage[1]!r}: {z!r}")
    assert z.index(tage[1]) < z.index(vermerk), f"AC-8: Tag-Kuerzel muss vor dem Vermerk stehen: {z!r}"


# ═══════════════════════════ AC-9 ════════════════════════════════════════════


@pytest.mark.parametrize("lang,praefix", [("de", "Warnquelle: "), ("en", "Warning source: ")])
def test_ac9_quellenzeile_beschriftet_folgezeilen_unveraendert(lang, praefix):
    """AC-9: Given ein Ort mit amtlicher Warnung / When die Ort-Nachricht gebaut wird /
    Then beginnt die Quellenzeile mit "Warnquelle: " (EN "Warning source: ") gefolgt von
    der Quelle; Lagebericht-Link und Behoerdenhinweise folgen unveraendert."""
    from output.renderers.alert.official_alerts import (
        official_alert_authority_notes, official_alert_source_label,
    )
    from output.renderers.telegram_blocks import esc

    warnungen = _warnungen()
    result = _ort_ersetzen(voll_result(), 0, official_alerts=warnungen)
    msg = _telegram(preset(AC2_AUSWAHL), lang=lang, result=result)[1]

    quelle = " · ".join(dict.fromkeys(official_alert_source_label(a.source, lang=lang)
                                      for a in warnungen))
    block = aufklappbar(msg)[0].split("\n")
    soll = esc(praefix + quelle)
    assert soll in block, (
        f"AC-9 ({lang}): Quellenzeile {soll!r} fehlt im Block:\n" + "\n".join(block))
    assert esc(quelle) not in block, f"AC-9 ({lang}): unbeschriftete Quellenzeile steht noch da"
    i = block.index(soll)
    folge = [esc(warnungen[1].url)] + [esc(n) for n in official_alert_authority_notes(
        [warnungen[1], warnungen[0]], lang=lang)]
    assert block[i + 1:i + 1 + len(folge)] == folge, (
        f"AC-9 ({lang}): Link und Behoerdenhinweise muessen unveraendert folgen:\n"
        f"ist:  {block[i + 1:i + 1 + len(folge)]}\nsoll: {folge}")


# ═══════════════════════════ AC-10 ═══════════════════════════════════════════

TARGET_DATE = date(2026, 7, 8)
NUTZER_A, NUTZER_B = "lesbar-3840-a", "lesbar-3840-b"
ORT_A = ("loc-a-sonnalpe", "Sonnalpe Nord", 47.27, 11.39)
ORT_B = ("loc-b-frostkar", "Frostkar Süd", 46.50, 11.35)
#: Werte je Ort: Temperatur, Wind, Feuchte, Taupunkt, tiefe Wolken (unverwechselbar).
WERTE = {ORT_A[0]: (31.0, 41.0, 23, 9.0, 4), ORT_B[0]: (-17.0, 73.0, 97, -21.0, 88)}
AUSWAHL_A = ["temperature", "wind", "thunder"]
AUSWAHL_B = ["humidity", "dewpoint", "cloud_low"]
QUELLE = {ORT_A[0]: "geosphere", ORT_B[0]: "meteoalarm"}


def _datenroot(tmp_path, monkeypatch) -> Path:
    from app import loader as app_loader

    root = tmp_path / "data"
    root.mkdir(parents=True, exist_ok=True)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(app_loader, "_DATA_ROOT", str(root))
    try:
        from src.app import loader as src_loader

        monkeypatch.setattr(src_loader, "_DATA_ROOT", str(root))
    except ImportError:  # pragma: no cover
        pass
    return root


def _nutzer_anlegen(root: Path, uid: str, orte) -> None:
    from tests.tdd.test_compare_briefing_aufbau import _orte_anlegen

    user_json = root / "users" / uid / "user.json"
    user_json.parent.mkdir(parents=True, exist_ok=True)
    user_json.write_text(json.dumps({"tier": "premium"}), encoding="utf-8")
    _orte_anlegen(uid, orte)


def _punkt(ts: datetime, loc_id: str):
    from app.models import ForecastDataPoint, ThunderLevel

    temp, wind, feuchte, taupunkt, tief = WERTE[loc_id]
    return ForecastDataPoint(
        ts=ts, t2m_c=temp, wind_chill_c=temp - 2, wind10m_kmh=wind, gust_kmh=wind + 10,
        precip_1h_mm=0.0, cloud_total_pct=50, cloud_low_pct=tief, humidity_pct=feuchte,
        dewpoint_c=taupunkt, uv_index=3.0, thunder_level=ThunderLevel.NONE, pop_pct=10,
        visibility_m=20000)


def _zwei_nutzer_engine(monkeypatch, gesehen: list) -> None:
    import services.comparison_engine as ce_mod
    import services.scheduler_dispatch_service as sds_mod
    from app.user import ComparisonResult, LocationResult
    from services.official_alerts.models import OfficialAlert

    original = ce_mod.ComparisonEngine
    lock = threading.Lock()

    class LesbarEngine(original):  # echte Subklasse, kein Mock
        @staticmethod
        def run(*args, **kwargs):
            locations = kwargs.get("locations") if kwargs.get("locations") is not None else args[0]
            with lock:
                gesehen.append(kwargs.get("user_id"))
            out = []
            for loc in list(locations or []):
                tag = TARGET_DATE
                stunden = [_punkt(datetime(tag.year, tag.month, tag.day, h), loc.id)
                           for h in (7, 9, 11, 13)]
                ausblick = [_punkt(datetime(tag.year, tag.month, tag.day, 6) + timedelta(days=d, hours=s),
                                   loc.id) for d in (1, 2, 3) for s in range(0, 12, 2)]
                warnung = OfficialAlert(
                    source=QUELLE[loc.id], hazard="thunderstorm", level=3, label="Gewitter",
                    valid_from=datetime(2026, 7, 8, 10, tzinfo=timezone.utc),
                    valid_to=datetime(2026, 7, 8, 18, tzinfo=timezone.utc), region_label="Region")
                temp, wind = WERTE[loc.id][:2]
                out.append(LocationResult(
                    location=loc, score=50, temp_max=temp, temp_min=temp, wind_max=wind,
                    gust_max=wind + 10, cloud_avg=50, sunny_hours=4, official_alerts=[warnung],
                    hourly_data=stunden, outlook_hourly_data=ausblick))
            return ComparisonResult(
                locations=out, time_window=kwargs.get("time_window", (7, 16)),
                target_date=kwargs.get("target_date", TARGET_DATE),
                created_at=datetime(2026, 7, 8, 4, 0))

    monkeypatch.setattr(ce_mod, "ComparisonEngine", LesbarEngine)
    monkeypatch.setattr(sds_mod, "_write_compare_alert_snapshots", lambda *a, **k: None)


@pytest.fixture
def zwei_nutzer(tmp_path, monkeypatch):
    """Zwei Premium-Nutzer mit getrennten Datenverzeichnissen, je ein Ort und ein
    Orte-Abo mit eigener Auswahl; Wetterlauf je Ort mit unverwechselbaren Werten."""
    from tests.tdd.test_compare_briefing_aufbau import _preset_ablegen

    root = _datenroot(tmp_path, monkeypatch)
    gesehen: list = []
    _zwei_nutzer_engine(monkeypatch, gesehen)
    presets = {}
    for uid, ort, auswahl in ((NUTZER_A, ORT_A, AUSWAHL_A), (NUTZER_B, ORT_B, AUSWAHL_B)):
        _nutzer_anlegen(root, uid, [ort])
        dc = preset(auswahl)["display_config"]
        presets[uid] = _preset_ablegen(uid, f"cp-lesbar-{uid}", [ort[0]], name=f"Abo {ort[1]}",
                                       extra={"display_config": dc})
    return {"presets": presets, "gesehen": gesehen}


def _vorschau_und_versand(uid: str, roh: dict) -> dict[str, list[str]]:
    from services.compare_briefing_aufbau import compare_briefing_bauen, order_locations_by_ids
    from tests.tdd.test_compare_briefing_aufbau import _orte, _versand

    orte = order_locations_by_ids(_orte(uid), roh["location_ids"])
    vorschau = compare_briefing_bauen(roh, orte, TARGET_DATE, uid, lang="de")["telegram"]
    versand = _versand(uid, roh)["telegram"].split("\n\n")
    return {"Vorschau": vorschau, "Versand": versand}


def _ausblick_zeile_da(ausblick: list[str], mid: str) -> bool:
    """Zeile der Groesse da -- mit Einheit (Zahlenwerte) oder, bei Symbol-/Emoji-
    Werten (Tech-Lead-Entscheid 2), mit dem Namen ohne Einheit."""
    name = NAMEN_DE[mid]
    return any(_zeile_mit_namen(ausblick, n) is not None
               for n in dict.fromkeys((name, name.rsplit(" ", 1)[0])))


def _zahl(text: str, wert: str) -> bool:
    return re.search(rf"(?<![\d.]){re.escape(wert)}(?![\d.])", text) is not None


def test_ac10_zwei_nutzer_stundenverlauf_ausblick_warnquelle_getrennt(zwei_nutzer):
    """AC-10: Given zwei Nutzer mit unterschiedlichen Orten, Auswahlen und Wetterdaten /
    When fuer jeden Vorschau und Versand gebaut werden / Then enthalten Stundenverlauf,
    Ausblick und Warnquelle ausschliesslich Ort, Auswahl und Werte des Nutzers selbst."""
    from output.renderers.alert.official_alerts import official_alert_source_label

    quelle = {uid: official_alert_source_label(QUELLE[o[0]]) for uid, o in
              ((NUTZER_A, ORT_A), (NUTZER_B, ORT_B))}
    assert quelle[NUTZER_A] != quelle[NUTZER_B], "Vorbedingung: unterschiedliche Warnquellen"
    eigen = {NUTZER_A: (ORT_A, AUSWAHL_A, "31"), NUTZER_B: (ORT_B, AUSWAHL_B, "97")}

    for uid, fremd in ((NUTZER_A, NUTZER_B), (NUTZER_B, NUTZER_A)):
        ort, auswahl, wert = eigen[uid]
        f_ort, f_auswahl, f_wert = eigen[fremd]
        for quelle_name, msgs in _vorschau_und_versand(uid, zwei_nutzer["presets"][uid]).items():
            ortmsg = msgs[1]
            _i, tabellen, _e = _stundenverlauf(ortmsg)
            ausblick, _d = _ausblick(ortmsg)
            kuerzel, stunden = _kuerzel(tabellen), [z for tab in tabellen for z in tab]
            for mid in auswahl:
                assert get_metric(mid).compact_label in kuerzel, (
                    f"AC-10 {uid}/{quelle_name}: eigene Spalte {mid} fehlt: {stunden[0]!r}")
                if mid in NAMEN_DE:
                    assert _ausblick_zeile_da(ausblick, mid), (
                        f"AC-10 {uid}/{quelle_name}: eigene Ausblick-Zeile {mid} fehlt")
            for mid in f_auswahl:
                assert get_metric(mid).compact_label not in kuerzel, (
                    f"AC-10 {uid}/{quelle_name}: fremde Spalte {mid} im Stundenverlauf")
                if mid in NAMEN_DE:
                    assert not _ausblick_zeile_da(ausblick, mid), (
                        f"AC-10 {uid}/{quelle_name}: fremde Ausblick-Zeile {mid}")
            tabellen = "\n".join(stunden + ausblick)
            assert _zahl(tabellen, wert), f"AC-10 {uid}/{quelle_name}: eigener Wert {wert} fehlt"
            assert not _zahl(tabellen, f_wert), f"AC-10 {uid}/{quelle_name}: fremder Wert {f_wert}"
            alles = klartext("\n\n".join(msgs))
            assert f"Warnquelle: {quelle[uid]}" in alles, (
                f"AC-10 {uid}/{quelle_name}: eigene Warnquelle fehlt")
            assert quelle[fremd] not in alles and f_ort[1] not in alles, (
                f"AC-10 {uid}/{quelle_name}: Daten von {fremd} in der Ausgabe")
    assert set(zwei_nutzer["gesehen"]) == {NUTZER_A, NUTZER_B}, (
        f"AC-10: Wetterlauf nur mit echten Nutzern, war {set(zwei_nutzer['gesehen'])}")


# ═══════════════════════════ AC-11 ═══════════════════════════════════════════


def test_ac11_englisch_ueberschrift_namen_hinweis_warnquelle():
    """AC-11: Given Sprache Englisch / When die Orte-Telegram-Nachricht gebaut wird /
    Then sind Ueberschrift, Ausblick-Zeilennamen (je hoechstens 10 Zeichen), "ohne
    Wert"-Hinweis und Warnquellen-Beschriftung englisch; Tabellen-Kuerzel bleiben."""
    result = voll_result()
    loc = result.locations[0]
    result = _ort_ersetzen(
        result, 0, official_alerts=_warnungen(),
        outlook_hourly_data=_punkte_ohne(loc.outlook_hourly_data, visibility_m=None))
    msg = _telegram(preset(SIEBZEHN), lang="en", result=result)[1]

    for wort in ("Stundenverlauf", "Ortszeit", "Warnquelle", "ohne Wert"):
        assert wort not in msg, f"AC-11: deutscher Text {wort!r} in EN-Nachricht:\n{msg}"
    kopf = next((z for z in sichtbar(msg).split("\n") if _KOPF_GENERISCH.match(z)), None)
    assert kopf is not None, f"AC-11: EN-Ueberschrift des Stundenverlaufs fehlt:\n{msg}"
    kuerzel = _kuerzel(_stundenverlauf(msg, kopf)[1])
    assert kuerzel[0] == t("telegram.tabelle.zeit", "en"), f"AC-11: Zeitspalte EN: {kuerzel}"
    assert set(kuerzel[1:]) <= {get_metric(m).compact_label for m in SIEBZEHN}, (
        f"AC-11: Tabellen-Kuerzel duerfen nicht uebersetzt werden: {kuerzel}")
    assert "Warning source: " in klartext(msg), f"AC-11: 'Warning source: ' fehlt:\n{msg}"

    tabelle, _danach = _ausblick(msg, "en")
    werte =_tabellenzeilen(tabelle, "en")
    assert werte[0].split() == _tage("en"), f"AC-11: EN-Tage im Kopf: {werte[0]!r}"
    namen = _namensspalte(werte[1:])
    assert len(namen) >= 10, f"AC-11: zu wenige Ausblick-Zeilen: {werte}"
    for name in namen:
        assert len(name) <= 10, f"AC-11: EN-Zeilenname {name!r} hat {len(name)} > 10 Zeichen"
        assert not any(w in name for w in DEUTSCHE_WOERTER), f"AC-11: deutscher Name {name!r}"
    assert "Visibility (outlook)" in _ohne_wert(msg, "en"), (
        f"AC-11: EN-Hinweis 'no value: ... Visibility (outlook)' fehlt im Block:\n{msg}")


def test_ac11_katalog_neue_texte_de_en_und_paritaet():
    """AC-11: Given die Python-Kataloge / Then fuehren DE und EN die Warnquellen-
    Beschriftung (``vergleich.telegram.warnquelle``) und die Paritaet DE/EN ist gruen.
    # doc-compliance-test: Katalog-Schluessel ueber die echten Katalogdateien."""
    from i18n.catalog import parity_errors

    de = json.loads((MESSAGES / "de" / "vergleich.json").read_text(encoding="utf-8"))
    en = json.loads((MESSAGES / "en" / "vergleich.json").read_text(encoding="utf-8"))
    key = "vergleich.telegram.warnquelle"
    assert key in de and de[key].startswith("Warnquelle:"), f"AC-11: {key} DE fehlt/falsch"
    assert key in en and en[key].startswith("Warning source:"), f"AC-11: {key} EN fehlt/falsch"
    assert parity_errors(MESSAGES) == [], "AC-11: Katalog-Paritaet DE/EN verletzt"


# ═══════════════════════════ AC-12 ═══════════════════════════════════════════


def test_ac12_voller_inhalt_je_ort_hoechstens_4096_zeichen():
    """AC-12: Given ein Ort mit vollem Inhalt (Warnung, 13 Stunden, 17 Ausblick-Zeilen,
    Ersatzmodell-Hinweis, alle weiteren Werte) / When die Nachricht gebaut wird / Then
    ist jede Ort-Nachricht hoechstens 4096 Zeichen lang und vollstaendig."""
    from output.renderers.fallback_notice import build_fallback_lines
    from output.renderers.telegram_blocks import esc
    from tests.helpers.vergleichs_mail_fixture import _dp
    from tests.tdd.test_compare_briefing_aufbau import _vertretungs_meta

    stunden = [_dp(datetime(2026, 10, 29, h - 1, 0), 0, h) for h in range(6, 19)]
    assert len(stunden) == 13
    meta = _vertretungs_meta()
    result = voll_result()
    result = dataclasses.replace(result, locations=[
        dataclasses.replace(o, forecast_meta=meta) for o in result.locations])
    result = _ort_ersetzen(result, 0, hourly_data=stunden, official_alerts=_warnungen())
    weitere = [m for m in dict.fromkeys(p[0] for p in ALLE_PAARE) if m not in NAMEN_DE]
    roh = _preset_mit([_zeile(m) for m in SIEBZEHN] + [_zeile(m, outlook=False) for m in weitere])
    msgs = _telegram(roh, result=result)

    for msg in msgs[1:]:
        assert len(msg) <= 4096, f"AC-12: Ort-Nachricht mit {len(msg)} > 4096 Zeichen"
    # #3869 AC-11: ein Ort darf mit "(Fortsetzung)" auf mehrere Nachrichten gehen.
    je_ort: list[list[str]] = []
    for msg in msgs[1:]:
        if klartext(msg).split("\n")[0].endswith("(Fortsetzung)"):
            je_ort[-1].append(msg)
        else:
            je_ort.append([msg])
    assert len(je_ort) == len(result.locations), [klartext(m).split("\n")[0] for m in msgs]
    for teile in je_ort:
        assert teile[-1].endswith("</blockquote>"), f"AC-12: abgeschnitten:\n{teile[-1][-200:]}"
    voll = "\n".join(je_ort[0])
    stunden_tab = H.stundentabellen(je_ort[0])
    assert stunden_tab and all(len(tab) == 1 + 13 for tab in stunden_tab), (
        f"AC-12: 13 Stunden erwartet: {stunden_tab}")
    ausblick, danach = _ausblick(next(m for m in je_ort[0] if "3-Tages-Ausblick" in m))
    ohne = " ".join(_ohne_wert(voll))
    for mid, name in NAMEN_DE.items():
        kurz = name.split(" ")[0] + ":"
        assert (_zeile_mit_namen(ausblick, name) is not None
                or _zeile_mit_namen(ausblick, name.rsplit(" ", 1)[0]) is not None
                or any(z.startswith(kurz) for z in danach) or get_metric(mid).label("de") in ohne), (
            f"AC-12: Ausblick-Groesse {name!r} weder Zeile noch 'ohne Wert'")
    assert "Warnquelle: " in klartext(voll), "AC-12: Warnquelle fehlt"
    for z in build_fallback_lines(meta, lang="de"):
        assert esc(z) in voll, f"AC-12: Ersatzmodell-Hinweis {z!r} fehlt"


# ═══════════════════════════ AC-13 ═══════════════════════════════════════════


@pytest.fixture
def golden_umgebung(tmp_path, monkeypatch):
    """Umgebung der Goldens ``tests/golden/compare_briefing_aufbau`` (Nutzer, Orte,
    Wetter-Naht wie ``test_compare_briefing_aufbau.env``)."""
    from tests.tdd import test_compare_briefing_aufbau as aufbau

    root = _datenroot(tmp_path, monkeypatch)
    for uid, orte in ((aufbau.NUTZER_A, aufbau.ORTE_A), (aufbau.NUTZER_B, aufbau.ORTE_B)):
        _nutzer_anlegen(root, uid, orte)
    aufbau._engine_naht(monkeypatch, aufbau._EngineCalls())
    return aufbau


@pytest.mark.parametrize("stil", ["langform", "kurzform"])
def test_ac13_orte_kurzform_mail_sms_byte_gleich_golden(golden_umgebung, stil):
    """AC-13 (Waechter): Given dasselbe Orte-Abo / When der Versand laeuft / Then sind
    Betreff, Mail (HTML, Text), SMS und die Telegram-Kurzform byte-gleich zu den Goldens;
    nur die Telegram-Langform darf sich aendern."""
    a = golden_umgebung
    roh = a._preset_ablegen(a.NUTZER_A, "cp-aufbau-golden", ["loc-ibk", "loc-bz"],
                            telegram_style="kurzform" if stil == "kurzform" else None)
    ist = a._versand(a.NUTZER_A, roh)
    kanaele = ("subject", "email_html", "email_text", "sms") + (
        ("telegram",) if stil == "kurzform" else ())
    for kanal in kanaele:
        soll = a._golden_pfad(stil, kanal).read_text(encoding="utf-8")
        assert a._ohne_uhr(ist[kanal]) == soll, f"AC-13: {kanal} ({stil}) weicht vom Golden ab"


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac13_orte_mail_und_sms_byte_gleich_vergleichs_golden(lang):
    """AC-13 (Waechter): Given die Golden-Fixture des Ortsvergleichs / Then sind
    HTML-Mail, Klartext-Mail und SMS byte-gleich zu den Golden-Dateien."""
    from tests.helpers.vergleichs_mail_fixture import (
        TRENNER, golden_pfad, render_kanaele, render_mail,
    )

    arg = None if lang == "de" else lang
    html_mail, text_mail = render_mail(arg)
    assert html_mail == golden_pfad(f"ortsvergleich_3orte.{lang}.html").read_text(encoding="utf-8")
    assert text_mail == golden_pfad(f"ortsvergleich_3orte.{lang}.txt").read_text(encoding="utf-8")
    sms_soll = golden_pfad(f"telegram_sms.{lang}.txt").read_text(encoding="utf-8").split(TRENNER)[-1]
    with freeze_time(JETZT_UTC):
        assert render_kanaele(arg)[-1] == sms_soll, f"AC-13: Orte-SMS ({lang}) veraendert"


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac13_trip_sms_premium_kurzform_mail_byte_gleich(lang):
    """AC-13 (Waechter): Given dasselbe Trip-Briefing / Then sind SMS, Premium-SMS,
    Telegram-Kurzform, Klartext- und HTML-Mail Zeichen fuer Zeichen wie die Referenz."""
    from tests.tdd._3712_trip_fixture import kanaele, referenz

    alt, neu = referenz()["kanaele"][lang], kanaele(lang)
    for kanal in ("sms", "premium_sms", "telegram_kurzform", "email_plain", "email_html"):
        assert neu[kanal] == alt[kanal], f"AC-13: {kanal} ({lang}) hat sich veraendert"


# ═══════════════════ Fix-Loop (Tech-Lead-Entscheid A/B) ══════════════════════


def _breite(text: str) -> int:
    """Unabhaengiges Orakel der Anzeigebreite: Wide/Fullwidth = 2, U+FE0F macht
    das Zeichen davor breit, ZWJ/kombinierend = 0."""
    import unicodedata

    breite, vorher = 0, 0
    for ch in text:
        if ch == "️":
            if vorher == 1:
                breite += 1
            vorher = 2
        elif ch == "‍" or unicodedata.combining(ch):
            continue
        else:
            vorher = 2 if unicodedata.east_asian_width(ch) in "WF" else 1
            breite += vorher
    return breite


@pytest.mark.parametrize("lang,name,wort", [("de", "Sonne", "wechselhaft"),
                                            ("en", "Sun", "changeable")])
def test_entscheid_a_wortwerte_unter_der_tabelle_statt_gekuerzt(lang, name, wort):
    """Entscheid A: Given eine Ausblick-Groesse mit Wortwerten (Sonne "Einfach") /
    When der gedrehte Ausblick gebaut wird / Then steht sie nicht in der Tabelle,
    sondern darunter als ``Name: Tag Wert · Tag Wert · ...`` (Name ohne Einheit), vor
    "ohne Wert" und den Vermerken; keine Zelle ist mit "…" gekuerzt, jede
    ``<pre>``-Zeile hat hoechstens 32 Zeichen."""
    result = voll_result()
    loc = result.locations[0]
    result = _ort_ersetzen(
        result, 0, outlook_hourly_data=_punkte_ohne(loc.outlook_hourly_data, visibility_m=None))
    msg = _telegram(preset(["sunshine", "wind", "thunder", "visibility"]), lang=lang,
                    result=result)[1]
    tabelle, danach = _ausblick(msg, lang)
    assert wort in klartext(msg), f"Vorbedingung: Wortwert {wort!r} fehlt:\n{msg}"
    for block in _PRE.findall(msg):
        for z in html.unescape(block).split("\n"):
            assert "…" not in z, f"Entscheid A ({lang}): gekuerzte Zelle {z!r}"
            assert len(z) <= 32, f"Entscheid A ({lang}): <pre>-Zeile zu lang: {z!r}"
    assert not any(z.startswith(name + " ") for z in tabelle), (
        f"Entscheid A ({lang}): Wortzeile steht noch in der Tabelle:\n" + "\n".join(tabelle))
    tage = _tage(lang)
    soll = f"{name}: {tage[0]} {wort} · {tage[1]} {wort} · {tage[2]} {wort}"
    assert soll in [z.strip() for z in danach], f"Entscheid A ({lang}): {soll!r} fehlt: {danach}"
    zusatz = {"de": "Ausblick", "en": "outlook"}[lang]
    assert _ohne_wert(msg, lang) == [f"{get_metric('visibility').label(lang)} ({zusatz})"], (
        f"Entscheid A ({lang}): 'ohne Wert' folgt im Block nach der Wortzeile:\n{msg}")


@pytest.mark.parametrize("lang", ["de", "en"])
def test_entscheid_b_ausrichtung_nach_anzeigebreite_mit_emoji(lang):
    """Entscheid B: Given Zellen mit Emoji (Wolken Einfach) / When Stundenverlauf und
    gedrehter Ausblick gebaut werden / Then enden alle Zeilen einer Tabelle an
    derselben Anzeigespalte (Emoji zaehlen doppelt, U+FE0F nicht)."""
    msg = _telegram(preset(["cloud_total", "cloud_low", "wind", "gust"]), lang=lang)[1]
    bloecke = [html.unescape(b).split("\n") for b in _PRE.findall(msg)]
    assert len(bloecke) == 2, f"Vorbedingung: Stundenverlauf + Ausblick erwartet:\n{msg}"
    assert any(_breite(z) != len(z) for b in bloecke for z in b), (
        f"Vorbedingung: keine Emoji-Zelle im Text:\n{msg}")
    for zeilen in bloecke:
        assert len({_breite(z) for z in zeilen}) == 1, (
            f"Entscheid B ({lang}): Spalten nicht nach Anzeigebreite ausgerichtet:\n"
            + "\n".join(f"{_breite(z):>3} {z}" for z in zeilen))


@pytest.mark.parametrize("lang", ["de", "en"])
def test_entscheid_zu_breiter_stundenverlauf_wird_geteilt_ohne_kappungshinweis(lang):
    """#3869 B1 (loest den Kappungshinweis ab): Given Lienz / When die Nachricht mit den
    acht AC-2-Groessen bzw. zwei weiteren gebaut wird / Then passen acht Spalten (ohne °/%)
    in eine Tabelle, zehn stehen vollstaendig in genau zwei. Kein Ort traegt einen Hinweis,
    der Katalogtext ist entfernt."""
    zehn = AC2_AUSWAHL + ["cloud_total", "humidity"]
    for auswahl, anzahl in ((AC2_AUSWAHL, 1), (zehn, 2)):
        msg = _telegram(preset(auswahl), lang=lang)[2]
        soll = [get_metric(m).compact_label for m in auswahl]
        tabellen = H.stundentabellen(msg, lang)
        assert len(tabellen) == anzahl, f"{anzahl} Tabellen erwartet ({lang}):\n{msg}"
        assert _kuerzel(tabellen)[1:] == soll, f"Spalten fehlen ({lang}): {tabellen}"
        assert not any(h in klartext(msg) for h in _limit_hinweise(lang)), msg
        assert "Telegram-Limit" not in msg and "Telegram limit" not in msg, msg
    katalog = json.loads((MESSAGES / lang / "allgemein.json").read_text(encoding="utf-8"))
    assert not [k for k in katalog if k.startswith("allgemein.telegram_limit.stundenverlauf")]


@pytest.mark.parametrize("lang,name", [("de", "Wolken"), ("en", "Cloud")])
def test_entscheid_symbolwerte_zeilenname_ohne_einheit(lang, name):
    """Entscheid 2: Given die Wolken-Zeile mit Symbolwerten (Einfach, Emoji) /
    When der gedrehte Ausblick gebaut wird / Then bleibt sie in der Tabelle, ihr
    Zeilenname traegt keine Einheit ("Wolken" statt "Wolken %"); Zahlenzeilen
    behalten die Einheit im Namen."""
    msg = _telegram(preset(["cloud_total", "wind", "gust"]), lang=lang)[1]
    tabelle, _danach = _ausblick(msg, lang)
    zeilen = _tabellenzeilen(tabelle, lang)
    wolken = _zeile_mit_namen(zeilen, name)
    assert wolken is not None, f"Wolken-Zeile ohne Einheit fehlt ({lang}):\n" + "\n".join(tabelle)
    werte = wolken[len(name):].split()
    assert len(werte) == 3 and not any(re.search(r"\d", w) for w in werte), (
        f"Vorbedingung: Symbolwerte erwartet: {wolken!r}")
    assert _zeile_mit_namen(zeilen, f"{name} %") is None, f"'{name} %' trotz Symbolwerten: {zeilen}"
    assert _zeile_mit_namen(zeilen, "Wind km/h") is not None, f"Zahlenzeile ohne Einheit: {zeilen}"


# ═══════════════════ Adversary-Fix-Loop (F003-F007) ══════════════════════════


def _gewitter_stunden(loc, spitze_h: int, hagel_h: int):
    """Stundenreihe: HOCH ohne Hagel um ``spitze_h``, MITTEL mit Hagel um ``hagel_h``
    (Ortszeit = UTC + 1 im Oktober), sonst kein Gewitter."""
    from app.models import ThunderLevel

    out = []
    for dp in loc.hourly_data:
        ortsstunde = int(_ortsstunde(loc, dp))
        felder = dict(thunder_level=ThunderLevel.NONE, hail_flag=None, thunder_level_signals=None)
        if ortsstunde == spitze_h:
            felder.update(thunder_level=ThunderLevel.HIGH, hail_flag=False)
        elif ortsstunde == hagel_h:
            felder.update(thunder_level=ThunderLevel.MED, hail_flag=True,
                          thunder_level_signals=["cape"])
        out.append(dataclasses.replace(dp, **felder))
    return out


@pytest.mark.parametrize("lang,hagel", [("de", "Hagel"), ("en", "Hail")])
def test_f003_hagel_in_nicht_spitzenstunde_steht_als_stundenvermerk(lang, hagel):
    """F003 (Sicherheit): Given HOCH ohne Hagel um 13 Uhr und MITTEL mit Hagel um 15 Uhr /
    When der Stundenverlauf gebaut wird / Then zeigt die Tabelle je Stunde die Stufe
    und direkt unter der Tabelle (sichtbar, ausserhalb ``<pre>``) steht genau eine
    Zeile ``15 Uhr ↳ ⚡ ...Hagel...`` mit der vollen Zelle der Mail-Zellkette; Stunden
    ohne Zusatz haben keinen Vermerk."""
    from services.report_config_resolver import resolve_compare_render_options

    result = voll_result()
    loc = result.locations[0]
    result = _ort_ersetzen(result, 0, hourly_data=_gewitter_stunden(loc, 13, 15))
    roh = preset(AC2_AUSWAHL)
    msg = _telegram(roh, lang=lang, result=result)[1]
    kopf = next(z for z in sichtbar(msg).split("\n") if _KOPF_GENERISCH.match(z))
    zeilen = msg.split("\n")
    _i, _tabellen, ende = _stundenverlauf(msg, kopf)
    uhr = {"de": " Uhr", "en": ":00"}[lang]
    vermerke = []
    while re.match(rf"^\d{{2}}{uhr} ↳ ", zeilen[ende + 1]):
        vermerke.append(html.unescape(zeilen[ende + 1]))
        ende += 1
    opts = resolve_compare_render_options(copy.deepcopy(roh))
    sichtbar_, ketten = _mail_zellen(result.locations[0], opts, roh, lang)
    th = [m["metric_id"] for m in sichtbar_].index("thunder")
    voll = {_ortsstunde(loc, dp): kette[th][1]
            for dp, kette in zip(result.locations[0].hourly_data, ketten)}
    assert hagel in voll["15"], f"Vorbedingung: Mail-Zelle 15 Uhr mit Hagel: {voll['15']!r}"
    soll = f"15{uhr} ↳ ⚡ {voll['15'].lstrip('⚡')}"
    assert soll in vermerke, f"F003 ({lang}): Vermerk {soll!r} fehlt unter der Tabelle: {vermerke}"
    assert all(v.startswith("15") or hagel not in v for v in vermerke), vermerke
    assert not any(v.startswith(("08", "09", "10")) for v in vermerke), (
        f"F003: Stunden ohne Gewitter-Zusatz duerfen keinen Vermerk haben: {vermerke}")
    assert KOPF_STUNDEN_DE not in vermerke and soll in sichtbar(msg).replace("&amp;", "&")


def test_f004_ort_ohne_stundendaten_kein_block_kein_ohne_wert_aus_stunden():
    """F004: Given ein Ort ohne Stundendaten bei eingeschaltetem Stundenverlauf / When die
    Nachricht gebaut wird / Then kein Stundenverlauf-Block, keine Ueberschrift, und der
    Hinweis "ohne Wert" ist derselbe wie bei ausgeschaltetem Stundenverlauf (die
    Stundenspalten zaehlen nicht als "ohne Wert")."""
    result = _ort_ersetzen(voll_result(), 0, hourly_data=[])
    an = preset(AC2_AUSWAHL)
    aus = preset(AC2_AUSWAHL)
    aus["hourly_enabled"] = False
    msg_an = _telegram(an, result=result)[1]
    msg_aus = _telegram(aus, result=result)[1]
    assert "Stundenverlauf" not in msg_an, f"F004: Block trotz fehlender Stundendaten:\n{msg_an}"
    ohne = t("vergleich.telegram.ohne_wert", "de", liste="").strip()
    hinweis = [[z for z in klartext(m).split("\n") if z.startswith(ohne)] for m in (msg_an, msg_aus)]
    assert hinweis[0] == hinweis[1], (
        f"F004: 'ohne Wert' nennt Stundenspalten eines Ortes ohne Stundendaten: {hinweis}")


def test_f005_breite_ausblickwerte_bleiben_an_ihrem_platz_in_der_tabelle():
    """F005, mit #3869 AC-4 umgekehrt: Given Temperaturspannen ``-15/-12`` / When der
    gedrehte Ausblick gebaut wird / Then bleibt die Temperatur ungekuerzt als erste Zeile
    ``Temp °`` (Kurzname bei Platzmangel, #3872) in der Tabelle, nichts davon steht darunter, und jede ``<pre>``-Zeile
    hat hoechstens 32 Zeichen. (Breitere Werte: Entscheid A.)"""
    result = voll_result()
    loc = result.locations[0]
    punkte = [dataclasses.replace(dp, t2m_c=-15.0 if k % 2 else -12.0)
              for k, dp in enumerate(loc.outlook_hourly_data)]
    result = _ort_ersetzen(result, 0, outlook_hourly_data=punkte)
    msg = _telegram(preset(["temperature", "wind", "gust", "humidity"]), result=result)[1]
    tabelle, danach = _ausblick(msg)
    gelesen = H.lies_ausblick(tabelle, ["Temp °", "Wind km/h", "Böen km/h", "Feuchte %"])
    assert [n for n, _w in gelesen] == ["Temp °", "Wind km/h", "Böen km/h", "Feuchte %"], (
        "F005: Zeilen oder Reihenfolge falsch:\n" + "\n".join(tabelle))
    assert gelesen[0][1] == ["-15/-12"] * 3, f"F005: Temperaturwerte falsch: {tabelle}"
    assert not [z for z in danach if "-15/-12" in z or "Temp" in z], danach
    assert all(len(z) <= 32 for z in tabelle), f"F005: <pre>-Zeile > 32: {tabelle}"


def _trip_gedreht(metriken, lang: str = "de", **stufe):
    from tests.helpers.ausblick_gedreht import ausblick_lesen
    from tests.helpers.telegram_briefing_fixture import _trend, build_texts

    trend = _trend(date(2026, 10, 30))
    trend[0].update(stufe)
    kopf = t("telegram.kopf.ausblick", lang)
    bubble = [b for b in build_texts(lang=lang, multi_day_trend=trend, outlook_metrics=metriken)
              if b.startswith(kopf)]
    assert len(bubble) == 1, bubble
    return ausblick_lesen(bubble[0], kopf)


def test_f006_gemischter_gewitter_token_zeigt_spitze_und_vermerk():
    """F006: Given ein Tages-Token ``leicht@11(hoch@15)`` / When der gedrehte Ausblick
    gebaut wird / Then zeigt die Gewitterzelle die Spitze ``hoch`` und der volle Token
    steht als ``↳``-Vermerk mit Tag-Kuerzel unter der Tabelle."""
    from output.tokens.dto import HourlyValue

    a = _trip_gedreht(["temperature", "thunder"], thunder="HIGH", cells=["5/15", "x"],
                      hourly_thunder=(HourlyValue(hour=11, value=1), HourlyValue(hour=15, value=3)))
    werte = a.werte(t("telegram.ausblick_zeile.thunder", "de"))
    assert werte and werte[0] == "hoch", f"F006: Spitze 'hoch' erwartet: {a.tabelle}"
    vm = [z for z in a.darunter if z.startswith(f"{a.tage[0]} ↳ ")]
    assert vm and "leicht" in vm[0] and "hoch" in vm[0] and "11 Uhr" in vm[0], (
        f"F006: Vermerk mit vollem Token fehlt: {a.darunter}")


def test_f007_wortwert_nie_unter_einheit_kurz_in_der_tabelle_lang_darunter():
    """F007, mit #3869 (Spec "Breite Werte im Ausblick"): Given ein Wortwert bei einer
    Groesse mit Einheit (Boeen) / When der gedrehte Ausblick gebaut wird / Then heisst die
    Zeile nie ``Böen km/h``; bis 7 Zeichen (``stark``) steht sie als ``Böen`` in der
    Tabelle, breiter (``sehr stark``) als ``Böen: Fr sehr stark`` darunter."""
    name = t("telegram.ausblick_zeile.gust", "de")
    kurz = _trip_gedreht(["temperature", "gust"], cells=["5/15", "stark"])
    lang_ = _trip_gedreht(["temperature", "gust"], cells=["5/15", "sehr stark"])
    for a in (kurz, lang_):
        assert a.werte(f"{name} km/h") is None, f"F007: Wort unter Einheit: {a.tabelle}"
    assert kurz.werte(name)[0] == "stark" and name not in kurz.klartext, kurz
    assert lang_.werte(name) is None, f"F007: zu breites Wort in der Tabelle: {lang_.tabelle}"
    assert lang_.klartext.get(name, [None])[0] == "sehr stark", (
        f"F007: 'Böen: Fr sehr stark' fehlt: {lang_.darunter}")


def test_f007_orte_validator_findet_ueberbreite_stundenzeile(tmp_path):
    """F007: Given eine echt gerenderte Orte-Nachricht, deren Stundenverlauf eine
    ``<pre>``-Zeile mit 33 Zeichen traegt / When der Orte-Validator (``.claude/hooks``)
    sie prueft / Then meldet er einen Verstoss; die unveraenderte Nachricht besteht."""
    from tests.tdd.test_3571_kanal_validator import _bestanden, _verstoss
    from tests.tdd.test_3574_telegram_orte_validator import _datei, _gueltig, _pruefe_orte

    roh, msgs = _gueltig(AC2_AUSWAHL)
    _bestanden(_pruefe_orte(tmp_path / "gut", roh, msgs), _datei(msgs))
    zeilen = msgs[1].split("\n")
    i = next(n for n, z in enumerate(zeilen) if z.startswith("<pre>Zt"))
    zeilen[i + 1] = zeilen[i + 1] + " " * (33 - len(zeilen[i + 1]) - 1) + "X"
    assert len(zeilen[i + 1]) == 33
    kaputt = [msgs[0], "\n".join(zeilen), *msgs[2:]]
    _verstoss(_pruefe_orte(tmp_path / "breit", roh, kaputt), nennt=("32", "breit", "Zeichen"))


# ═══════════════════ Adversary Runde 2 (R2-1 bis R2-3) ═══════════════════════


@pytest.mark.parametrize("zelle,einheit,soll", [
    ("9000 m", "m", "9.0"), ("12500 m", "m", "12.5"), ("800 m", "m", "0.8"),
    ("12.5 km", "m", "12.5 km"),  # Einheit nur als ganzes Token, nie "12.5 k"
    ("9000 x", "m", "9000 x"),    # andere Einheit -> unveraendert
])
def test_r2_1_ausblick_wert_sicht_umrechnung_und_ganzes_token(zelle, einheit, soll):
    """R2-1: ``ausblick_wert`` rechnet die Sicht von m in km (Anzeigeeinheit des
    Katalogs) und trennt die Einheit nur als ganzes Token ab."""
    from output.metric_format import ausblick_wert

    assert ausblick_wert("visibility", zelle, einheit) == soll


def _sicht_name(lang: str) -> str:
    return f"{t('telegram.ausblick_zeile.visibility', lang)} km"


@pytest.mark.parametrize("lang", ["de", "en"])
def test_r2_1_sicht_km_im_orte_ausblick(lang):
    """R2-1: Given Sicht 9000 m im Orte-Ausblick / Then Zeile "Sicht km" (EN "Visib km")
    mit Zelle 9.0 an jedem Tag."""
    tabelle, _d = _ausblick(_telegram(preset(["visibility", "wind"]), lang=lang)[1], lang)
    zeile = _zeile_mit_namen(_tabellenzeilen(tabelle, lang), _sicht_name(lang))
    assert zeile is not None, f"R2-1 ({lang}): Zeile {_sicht_name(lang)!r} fehlt:\n" + "\n".join(tabelle)
    assert zeile[len(_sicht_name(lang)):].split() == ["9.0"] * 3, zeile


@pytest.mark.parametrize("lang", ["de", "en"])
def test_r2_1_sicht_km_im_trip_ausblick(lang):
    """R2-1: dieselbe Sicht-Zeile im Trip-Telegram mit Ausblick-Auswahl."""
    a = _trip_gedreht(["visibility", "wind"], lang=lang, cells=["9000 m", "20 km/h"])
    werte = a.werte(_sicht_name(lang))
    assert werte and werte[0] == "9.0", f"R2-1 ({lang}): Trip-Sicht: {a.tabelle}"


def test_r2_2_einfach_stundenverlauf_ueber_versandeinstieg():
    """R2-2: Given Stundenverlauf mit Einfach-Darstellung (Wolken) / When die Telegram-
    Langform ueber ``compare_kanaltexte_rendern`` gebaut wird / Then entsprechen die
    Zellen der Mail-Zellkette MIT Einfach-Formaten (Symbole statt Rohzahlen)."""
    from services.report_config_resolver import resolve_compare_render_options

    zeilen = [_zeile("temperature"), _zeile("wind"),
              {**_zeile("cloud_total"), "formats": {"hourly": "simplified"}}]
    roh = _preset_mit(zeilen)
    opts = resolve_compare_render_options(copy.deepcopy(roh))
    assert opts.hourly_metric_formats, f"Vorbedingung: Einfach-Format gespeichert: {opts}"
    result = voll_result()
    loc = result.locations[0]
    _i, tabellen, _e = _stundenverlauf(_telegram(roh, result=result)[1])
    assert len(tabellen) == 1, f"Vorbedingung: drei Spalten passen in eine Tabelle: {tabellen}"
    tabelle = tabellen[0]
    assert len(tabelle) == 1 + len(loc.hourly_data), f"R2-2: Stunden fehlen: {tabelle}"
    _sicht, ketten = _mail_zellen(loc, opts, roh)
    ct = [text for kette in ketten for label, text in kette if label == ketten[0][-1][0]]
    assert ct and not any(re.search(r"\d", c) for c in ct), f"Vorbedingung: Symbolzellen: {ct}"
    for zeile, dp, kette in zip(tabelle[1:], loc.hourly_data, ketten):
        soll = [_ortsstunde(loc, dp)] + [
            tok for _l, text in kette for tok in text.rstrip("°%").split()]
        assert zeile.split() == soll, f"R2-2: ist {zeile!r}, soll {soll}"


@pytest.mark.parametrize("lang", ["de", "en"])
def test_r2_3_gleicher_kurzname_ausserhalb_der_tabelle_volles_label(lang):
    """R2-3: Given Regen % und Regen mm, beide ohne Wert / When der Ausblick gebaut wird /
    Then nennt "ohne Wert" beide mit vollem Katalog-Label (nicht zweimal "Regen"), bei
    Orten im Block mit Zusatz (#3869 B6), im Trip weiter unter der Tabelle."""
    result = voll_result()
    loc = result.locations[0]
    result = _ort_ersetzen(result, 0, outlook_hourly_data=_punkte_ohne(
        loc.outlook_hourly_data, pop_pct=None, precip_1h_mm=None))
    auswahl = ["rain_probability", "precipitation", "wind"]
    msg = _telegram(preset(auswahl), lang=lang, result=result)[1]
    soll = [get_metric("rain_probability").label(lang), get_metric("precipitation").label(lang)]
    zusatz = {"de": "Ausblick", "en": "outlook"}[lang]
    assert _ohne_wert(msg, lang) == [f"{n} ({zusatz})" for n in soll], (
        f"R2-3 ({lang}): volle Labels erwartet:\n{msg}")
    ohne = t("vergleich.telegram.ohne_wert", lang, liste="").strip()
    rows = _ausblick_zeilen(lang, auswahl=auswahl, result=result)
    trip = " ".join(klartext(z) for z in _trip_ausblick(rows, auswahl, lang))
    namen = [n.strip() for n in trip.split(ohne)[1].split(",")]
    assert namen == soll, f"R2-3 ({lang}): Trip mit vollen Labels erwartet: {trip!r}"


@pytest.mark.parametrize("lang", ["de", "en"])
def test_r3_2_wortzeile_unter_tabelle_traegt_volles_label_bei_gleichem_kurznamen(lang):
    """F-R3-2: Given Regen % mit langem Wortwert (wandert unter die Tabelle) und Regen mm als
    Zahl (bleibt in der Tabelle) / When der gedrehte Ausblick gebaut wird / Then heisst
    die Zeile unter der Tabelle mit vollem Katalog-Label ``Regenwahrscheinlichkeit: ...``
    (EN volles Label), in der Tabelle steht ``Regen mm``."""
    a = _trip_gedreht(["rain_probability", "precipitation"], lang=lang,
                      cells=["sehr hoch", "2.4 mm"])
    voll = get_metric("rain_probability").label(lang)
    kurz = t("telegram.ausblick_zeile.rain_probability", lang)
    assert a.klartext.get(voll, [None])[0] == "sehr hoch", (
        f"F-R3-2 ({lang}): Zeile {voll!r} unter der Tabelle fehlt: {a.darunter}")
    assert kurz not in a.klartext, f"F-R3-2 ({lang}): Kurzname {kurz!r} doppeldeutig: {a.darunter}"
    werte = a.werte(f"{t('telegram.ausblick_zeile.precipitation', lang)} mm")
    assert werte and werte[0] == "2.4", f"F-R3-2 ({lang}): Regen mm in der Tabelle: {a.tabelle}"
