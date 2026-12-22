"""TDD RED -- #3710 Scheibe A: Telegram-Orte-Briefing als Kopf-Nachricht + eine
HTML-Nachricht je Ort ("Steckbrief").

SPEC: docs/specs/modules/telegram_orte_steckbrief.md (AC-1 bis AC-5, AC-10 bis AC-12;
Versand AC-6..AC-9/AC-13 in ``test_3710_telegram_orte_versand.py``, Validator AC-14 in
``test_3710_telegram_orte_validator.py``).

Einstieg: der ECHTE Versand-Einstieg ``compare_kanaltexte_rendern`` (ueber die
bestehende Fixture ``tests/tdd/_telegram_orte_fixtures.py``), Wetter = deterministische
Golden-Fixture. Kein Mock()/patch().

Schnittstellen, die diese Tests festschreiben (Umsetzung durch den Developer)
-------------------------------------------------------------------------------
* ``services.compare_briefing_aufbau.compare_kanaltexte_rendern(kontext, *, lang)``
  -> ``(sms: str, telegram: list[str])``. Normalstil/Langform:
  ``[Kopf, Ort_1, ..., Ort_n]`` in Abo-Reihenfolge, jede Nachricht Telegram-HTML
  (``parse_mode="HTML"``). Kurzform: ``[sms]`` (Zeichen fuer Zeichen der SMS-Text).
* Kopf-Nachricht: erste Zeile ``<b>{Abo}</b> · {Briefing-Art} · {Datum}``
  (Datum = ``fmt_date_numeric(zieltag, lang)``), ggf. Hinweis "Warnungen nicht
  abrufbar" (``render_official_alerts_unavailable_plain``), Zeile
  ``"{n} Orte: a, b, c"`` (Katalog DE/EN). Kein "Vergleich"/"comparison".
* Ort-Nachricht: erste Zeile ``<b>📍 {Name}</b>`` (escaped); amtliche Warnung mit
  Ampelpunkt, fettem Namen, Zeitraum; die ersten (max. 7) Werte je eine sichtbare
  Zeile "Symbol Label Wert" (Ampelpunkt + ``<b>`` nur ab gelb, Stunde als
  "· 14 Uhr"/"· 14:00", nie "@14"); Rest in ``<blockquote expandable>``
  (weitere Werte, Zeile "ohne Wert: ...", Ausblick als ``<pre>``,
  Ersatzquellen-Hinweis). Jede Nachricht < 4096 Zeichen.
* ``scheduler_dispatch_service._apply_catchup_hint(settings, user_id, hint,
  html_body, text_body, telegram: list[str], *, lang)`` -> ``(html, text,
  list[str])``: Hinweis nur in der Kopf-Nachricht.
"""
from __future__ import annotations

import dataclasses
import re
from collections import Counter
from datetime import datetime, timezone

import pytest

from tests.tdd._3710_steckbrief_helfer import (
    ALLE_PUNKTE, AMPELPUNKTE, aufklappbar, erwartete_zellen, html_fehler, klartext,
    nachrichten, ohne_stunde, result_mit_orten, sichtbar, werte_sichtbar, wort, zeile_mit,
)
from tests.tdd._telegram_orte_fixtures import (
    PRESET_NAME, ZEHN, preset, rendere, voll_result,
)

ORTE_3 = ["Innsbruck", "Lienz", "Kufstein"]
#: Sichtbare Werte der Golden-Orte mit ZEHN (erste 7 Plaetze der Telegram-Liste).
LABELS_DE = ["Regenwahrscheinlichkeit", "Böen", "Regen", "Temp max", "Wind", "Gewitter", "Wolken"]
REST_DE = ["Luftfeuchte", "Sonne"]
#: Platz 8, aber auffaellig (gelb): seit #3869 sichtbar statt aufklappbar.
AUFFAELLIG_DE = "UV max"


def _datum(lang: str) -> str:
    from i18n.format import fmt_date_numeric

    return fmt_date_numeric(voll_result().target_date, lang)


def _mit_warnung(result, index: int = 1):
    """Ort ``index`` traegt eine amtliche Gewitter-Warnung (orange)."""
    from services.official_alerts.models import OfficialAlert

    warnung = OfficialAlert(
        source="geosphere", hazard="thunderstorm", level=3, label="Gewitter",
        valid_from=datetime(2026, 10, 29, 11, 0, tzinfo=timezone.utc),
        valid_to=datetime(2026, 10, 29, 19, 0, tzinfo=timezone.utc),
        region_label="Osttirol",
    )
    orte = list(result.locations)
    orte[index] = dataclasses.replace(orte[index], official_alerts=[warnung])
    return dataclasses.replace(result, locations=orte)


def _vertretung(result):
    """Alle Orte melden eine Modell-Vertretung (Ersatzquelle)."""
    from app.models import ForecastMeta, Provider

    meta = ForecastMeta(
        provider=Provider.OPENMETEO, model="icon_d2", grid_res_km=2.2,
        run=datetime(2026, 10, 29, 0, 0, tzinfo=timezone.utc),
        fallback_model="icon_eu", fallback_metrics=["temperature_2m"],
        fallback_reason="metric_gap",
    )
    return dataclasses.replace(
        result, locations=[dataclasses.replace(o, forecast_meta=meta) for o in result.locations])


# ═══════════════════════════ AC-1 ════════════════════════════════════════════


def test_ac1_drei_orte_kopf_plus_je_ort_eine_nachricht():
    """AC-1: Given drei Orte, Normalstil / When das Briefing erzeugt wird / Then
    Kopf (Abo-Name, Briefing-Art, Datum, "3 Orte: a, b, c") und danach genau
    eine Nachricht je Ort in Abo-Reihenfolge."""
    msgs = nachrichten(preset(ZEHN), report_type="morning")

    assert len(msgs) == 4, f"Kopf + 3 Orte erwartet, waren {len(msgs)} Nachrichten"
    kopf = msgs[0]
    erste = kopf.split("\n")[0]
    teile = erste.split(" · ")
    assert teile[0] == f"<b>{PRESET_NAME}</b>", f"Kopfzeile beginnt mit fettem Abo-Namen: {erste!r}"
    assert len(teile) >= 3 and "Morgen" in teile[1], f"Briefing-Art (Morgen) fehlt: {erste!r}"
    assert _datum("de") in teile[-1], f"Datum fehlt in der Kopfzeile: {erste!r}"
    assert "3 Orte: Innsbruck, Lienz, Kufstein" in kopf.split("\n"), (
        f"Zeile '3 Orte: Innsbruck, Lienz, Kufstein' fehlt im Kopf:\n{kopf}")
    for ort, msg in zip(ORTE_3, msgs[1:]):
        assert msg.split("\n")[0] == f"<b>📍 {ort}</b>", (
            f"Ortsnachricht fuer {ort} muss mit '<b>📍 {ort}</b>' beginnen:\n{msg[:200]}")
        for fremd in set(ORTE_3) - {ort}:
            assert fremd not in klartext(msg), f"Ortsnachricht {ort} enthaelt fremden Ort {fremd}"


# ═══════════════════════════ AC-2 ════════════════════════════════════════════


@pytest.mark.parametrize("lang,verboten", [("de", r"vergleich"), ("en", r"comparison")])
def test_ac2_ein_ort_zwei_nachrichten_ohne_vergleich(lang, verboten):
    """AC-2: Given genau ein Ort / When das Briefing erzeugt wird / Then Kopf + genau
    eine Ortsnachricht, kein "Ortsvergleich"/"Vergleich" (DE) bzw. "comparison" (EN)."""
    einer = result_mit_orten(["Innsbruck"])
    msgs = nachrichten(preset(ZEHN), lang=lang, result=einer)

    assert len(msgs) == 2, f"Kopf + 1 Ort erwartet, waren {len(msgs)}"
    assert msgs[1].split("\n")[0] == "<b>📍 Innsbruck</b>"
    for msg in msgs:
        assert not re.search(verboten, klartext(msg), re.I), (
            f"Wort {verboten!r} darf in keiner Orte-Nachricht stehen:\n{msg}")


# ═══════════════════════════ AC-3 ════════════════════════════════════════════


def test_ac3_ortsnachricht_warnung_und_werte_je_zeile():
    """AC-3: Given ein Ort mit amtlicher Warnung und mehreren Werten / When seine
    Nachricht erzeugt wird / Then fetter Ortsname mit Pin, Warnung mit Ampelpunkt,
    fettem Namen und Zeitraum, Werte je eine Zeile "Symbol Label Wert"."""
    msgs = nachrichten(preset(ZEHN), result=_mit_warnung(voll_result(), 1))
    lienz = msgs[2]
    zeilen = sichtbar(lienz).split("\n")

    assert zeilen[0] == "<b>📍 Lienz</b>", f"erste Zeile: {zeilen[0]!r}"
    warn = [i for i, z in enumerate(zeilen) if "<b>Gewitter</b>" in z]
    assert warn, f"Warnzeile mit fettem Namen '<b>Gewitter</b>' fehlt:\n{lienz}"
    wz = zeilen[warn[0]]
    assert any(p in wz for p in AMPELPUNKTE), f"Warnzeile ohne Ampelpunkt: {wz!r}"
    assert re.search(r"12\D.*20", klartext(wz)), f"Zeitraum 12-20 Uhr (Ortszeit) fehlt: {wz!r}"

    # Werte: je Label genau eine sichtbare Zeile, in Listenfolge, nach der Warnung.
    # Die Warnzeile selbst ("<b>Gewitter</b>") zaehlt nicht als Wertzeile: der
    # Warnname ist hier wortgleich mit dem Zeilennamen "Gewitter".
    werte = lienz.replace(wz + "\n", "", 1)
    positionen = []
    for label in LABELS_DE:
        zeile = zeile_mit(werte, label)
        andere = [l for l in LABELS_DE if l != label and wort(l).search(klartext(zeile))]
        assert not andere, f"Zeile {zeile!r} traegt mehrere Werte {[label] + andere}"
        positionen.append(zeilen.index(zeile))
    assert positionen == sorted(positionen), f"Werte nicht in Listenfolge: {positionen}"
    assert positionen[0] > warn[0], "Warnung steht vor den Werten"


# ═══════════════════════════ AC-4 ════════════════════════════════════════════


def test_ac4_fett_und_ampelpunkt_nur_ab_gelb():
    """AC-4: Given Werte mit gruener und mit gelber oder schlechterer Ampel / Then
    tragen nur Werte ab gelb Ampelpunkt und Fettdruck."""
    from app.ampel import gelb_oder_schlechter, resolve_ampel

    roh = preset([(m, "raw") for m in ZEHN])
    ampel = resolve_ampel(roh)
    # Vorbedingung aus der echten Ampel (Vorlage "allgemein"), Innsbruck-Werte.
    assert gelb_oder_schlechter(ampel, "gust", 38.0)
    assert gelb_oder_schlechter(ampel, "rain_probability", 70.0)
    assert not gelb_oder_schlechter(ampel, "temperature", 11.0)
    assert not gelb_oder_schlechter(ampel, "wind", 26.0)

    innsbruck = nachrichten(roh)[1]
    for label in ("Böen", "Regenwahrscheinlichkeit"):
        z = zeile_mit(innsbruck, label)
        assert any(p in z for p in AMPELPUNKTE) and "<b>" in z, (
            f"{label} (ab gelb) braucht Ampelpunkt und Fett: {z!r}")
    for label in ("Temp max", "Wind"):
        z = zeile_mit(innsbruck, label)
        assert not any(p in z for p in ALLE_PUNKTE), f"{label} (gruen) ohne Ampelpunkt: {z!r}"
        assert "<b>" not in z, f"{label} (gruen) nicht fett: {z!r}"


@pytest.mark.parametrize("lang,boeen,form", [("de", "Böen", "· 16 Uhr"), ("en", "Gusts", "· 16:00")])
def test_ac4_stunde_als_uhr_statt_at(lang, boeen, form):
    """AC-4: Given Einfach-Werte mit Stundenmarke / Then erscheint die Stunde als
    "· 16 Uhr" (DE) bzw. "· 16:00" (EN), nie als "@16"."""
    roh = preset([(m, "simplified") for m in ZEHN])
    msgs = nachrichten(roh, lang=lang)
    for msg in msgs:
        assert not re.search(r"@\d", klartext(msg)), f"'@Stunde' darf nicht vorkommen:\n{msg}"
    z = zeile_mit(msgs[1], boeen)
    assert form in klartext(z), f"Stunde der Boeen-Spitze als {form!r} erwartet: {z!r}"


# ═══════════════════════════ AC-5 ════════════════════════════════════════════


def test_ac5_rest_im_aufklappbaren_block():
    """AC-5: Given mehr Werte als Zeilen, fehlende Werte, Ausblick, Ersatzquelle /
    Then stehen Restwerte, "ohne Wert: ..." und Ersatzquellen-Hinweis im aufklappbaren
    Block, der Ausblick als <pre> seit #3869 sichtbar davor; Nachricht < 4096 Zeichen."""
    from output.renderers.fallback_notice import build_fallback_lines

    result = _vertretung(voll_result(ohne_werte=("wind_direction_avg", "snow_depth_cm")))
    roh = preset(ZEHN + ["wind_direction", "snow_depth"])
    innsbruck = nachrichten(roh, result=result)[1]

    bloecke = aufklappbar(innsbruck)
    assert len(bloecke) == 1, f"genau ein <blockquote expandable> erwartet:\n{innsbruck}"
    block = bloecke[0]
    for label in REST_DE:
        assert wort(label).search(klartext(block)), f"Restwert {label!r} fehlt im Block"
        assert not wort(label).search(klartext(werte_sichtbar(innsbruck))), (
            f"Restwert {label!r} steht sichtbar statt aufklappbar")
    assert any(z.strip().startswith("ohne Wert:") for z in klartext(block).split("\n")), (
        f"Zeile 'ohne Wert: ...' fehlt im Block:\n{block}")
    assert "<pre>" not in block, f"#3869: keine Tabelle im aufklappbaren Block:\n{block}"
    assert re.search(r"^<b>3-Tages-Ausblick</b>\n<pre>.+?</pre>", sichtbar(innsbruck),
                     re.S | re.M), f"sichtbarer Ausblick als <pre>-Tabelle fehlt:\n{innsbruck}"
    meta = result.locations[0].forecast_meta
    for hinweis in build_fallback_lines(meta, lang="de"):
        assert hinweis in klartext(block), f"Ersatzquellen-Hinweis {hinweis!r} fehlt im Block"
    for label in LABELS_DE:
        zeile_mit(innsbruck, label)  # erste 7 Werte sichtbar
    assert zeile_mit(innsbruck, AUFFAELLIG_DE).startswith(AMPELPUNKTE)
    assert not wort(AUFFAELLIG_DE).search(klartext(block)), f"{AUFFAELLIG_DE} doppelt:\n{block}"
    assert len(innsbruck) < 4096, f"Ortsnachricht zu lang: {len(innsbruck)}"
    assert html_fehler(innsbruck) == [], html_fehler(innsbruck)


# ═══════════════════════════ AC-6 (Renderer-Teil) ════════════════════════════

ACHT = ["Achenkirch", "Brixlegg", "Ellmau", "Fieberbrunn", "Galtür", "Hintertux", "Ischgl",
        "Jerzens"]


def test_ac6_acht_orte_neun_nachrichten_wertemenge_gleich():
    """AC-6: Given acht Orte mit allen Werten (heute schneidet die 4096-Grenze
    Orte ab) / Then neun Nachrichten, und die Werte je Ort sind dieselben wie die
    der geteilten Zellen-Quelle des bisherigen Formats."""
    result = result_mit_orten(ACHT)
    roh = preset([])  # nie eingestellt: alle Zeilen
    msgs = nachrichten(roh, result=result)

    assert len(msgs) == 9, f"Kopf + 8 Orte erwartet, waren {len(msgs)}"
    for ort, loc, msg in zip(ACHT, result.locations, msgs[1:]):
        assert msg.split("\n")[0] == f"<b>📍 {ort}</b>"
        assert len(msg) < 4096, f"{ort}: {len(msg)} Zeichen"
        ist = ohne_stunde(klartext(msg))
        fehlend = [z for z in erwartete_zellen(loc, roh) if z not in ist]
        assert not fehlend, f"{ort}: Werte fehlen gegenueber bisherigem Format: {fehlend}"
        # Gleichheit statt Teilmenge (Adversary F003): keine zusaetzlichen und
        # keine doppelten Wertzeilen gegenueber dem bisherigen Format.
        assert Counter(_wertzeilen(msg)) == Counter(erwartete_zellen(loc, roh)), (
            f"{ort}: Wertemenge weicht ab:\n{_wertzeilen(msg)}\n!=\n{erwartete_zellen(loc, roh)}")


def _wertzeilen(msg: str, lang: str = "de") -> list[str]:
    """Alle Wertzeilen einer Ortsnachricht (sichtbar + aufklappbar) als Klartext,
    ohne Ortskopf, ohne Zwischenueberschrift "Weitere Werte", ohne Ausblick,
    Ampelpunkt und Stundenmarke entfernt."""
    from i18n import t

    weitere = t("vergleich.telegram.weitere_werte", lang)
    zeilen = []
    from tests.helpers.orte_telegram_text import ohne_ausblick, ohne_stundenverlauf

    # #3840/#3869: sichtbarer Stundenverlauf und Ausblick sind keine Wertzeilen.
    for z in ohne_ausblick(ohne_stundenverlauf(klartext(msg).split("\n")[1:])):
        if z == weitere:
            continue
        if z.startswith("ohne Wert: "):  # #3869: nur Ausblick-Groessen, nie ein Tageswert
            assert all(n.endswith(" (Ausblick)") for n in z[len("ohne Wert: "):].split(", ")), z
            continue
        for punkt in ALLE_PUNKTE:
            if z.startswith(punkt + " "):
                z = z[len(punkt) + 1:]
        symbol, _, kern = z.partition(" ")
        if symbol in _katalog_symbole():
            z = kern
        zeilen.append(ohne_stunde(z))
    return zeilen


def _katalog_symbole() -> set[str]:
    from app.metric_catalog import _METRICS

    return {m.symbol for m in _METRICS if m.symbol}


# ═══════════════════════ Symbol je Wertzeile (PO-Regel 2) ════════════════════


def test_symbol_jede_katalog_metrik_hat_genau_ein_symbol():
    """AC-3 / PO-Konzept #3710 Regel (2): Given der Metrik-Katalog / Then traegt
    jede Metrik genau ein nicht-leeres Symbol ohne Leerzeichen (EINE Quelle,
    kein Literal im Renderer)."""
    from app.metric_catalog import _METRICS

    ohne = [m.id for m in _METRICS if not getattr(m, "symbol", "")]
    assert not ohne, f"Metriken ohne Symbol: {ohne}"
    mit_leerzeichen = [m.id for m in _METRICS if " " in m.symbol.strip() or m.symbol != m.symbol.strip()]
    assert not mit_leerzeichen, f"Symbol muss ein Zeichen-Token ohne Leerzeichen sein: {mit_leerzeichen}"


def _erwartete_symbolzeilen(loc_result, roh: dict, *, lang: str = "de") -> list[str]:
    """"Symbol Label Wert" je Zelle eines Ortes: Zelle aus der geteilten Quelle,
    Symbol aus dem Katalog (ueber die Katalog-Kennung der Zeile), ohne Stunde."""
    from app.ampel import resolve_ampel
    from app.metric_catalog import get_metric
    from output.renderers import comparison as cmp
    from services.report_config_resolver import resolve_compare_render_options
    from freezegun import freeze_time

    from tests.helpers.vergleichs_mail_fixture import JETZT_UTC

    import copy

    preset_ = copy.deepcopy(roh)
    opts = resolve_compare_render_options(preset_)
    enabled = opts.enabled_metrics_by_channel["telegram"]
    ids = list(dict.fromkeys(enabled if enabled is not None else cmp._NIE_EINGESTELLT_IDS))
    formen = opts.metric_formats("telegram") or {}
    ampel = resolve_ampel(preset_)
    zeilen = []
    with freeze_time(JETZT_UTC):
        summary = cmp._daily_summary(loc_result) if loc_result.hourly_data else None
        for key in ids:
            zelle = cmp._plain_metric_cell(loc_result, key, lang, friendly=bool(formen.get(key)),
                                           ampel=ampel, summary=summary)
            if zelle is not None:
                symbol = get_metric(cmp._CV2_BY_KEY[key]["metric_id"]).symbol
                zeilen.append(f"{symbol} {ohne_stunde(zelle)}")
    return zeilen


def _symbol_wertzeilen(msg: str, lang: str = "de") -> list[str]:
    """Wertzeilen (sichtbar + aufklappbar) als Klartext, nur Ampelpunkt und
    Stunde entfernt -- das Symbol bleibt stehen."""
    from i18n import t

    weitere = t("vergleich.telegram.weitere_werte", lang)
    ohne_wert = t("vergleich.telegram.ohne_wert", lang, liste="").strip()
    zeilen = []
    from tests.helpers.orte_telegram_text import ohne_ausblick, ohne_stundenverlauf

    # #3840/#3869: sichtbarer Stundenverlauf und Ausblick sind keine Wertzeilen.
    for z in ohne_ausblick(ohne_stundenverlauf(klartext(msg).split("\n")[1:])):
        if z == weitere or z.startswith(ohne_wert):
            continue
        for punkt in ALLE_PUNKTE:
            if z.startswith(punkt + " "):
                z = z[len(punkt) + 1:]
        zeilen.append(ohne_stunde(z))
    return zeilen


@pytest.mark.parametrize("lang", ["de", "en"])
def test_symbol_jede_wertzeile_beginnt_mit_katalog_symbol(lang):
    """AC-3: Given ein Ort mit allen Werten (7 sichtbar, Rest aufklappbar) / When
    seine Nachricht erzeugt wird / Then beginnt JEDE Wertzeile -- sichtbar und im
    aufklappbaren Block -- mit dem Katalog-Symbol ihrer Metrik ("Symbol Label Wert")."""
    result = result_mit_orten(["Innsbruck", "Lienz", "Kufstein"])
    roh = preset([])  # nie eingestellt: alle Zeilen
    msgs = nachrichten(roh, lang=lang, result=result)
    for loc, msg in zip(result.locations, msgs[1:]):
        erwartet = _erwartete_symbolzeilen(loc, roh, lang=lang)
        assert Counter(_symbol_wertzeilen(msg, lang)) == Counter(erwartet), (
            f"Wertzeilen ohne/mit falschem Symbol:\n{_symbol_wertzeilen(msg, lang)}\n!=\n{erwartet}")
        block = klartext(aufklappbar(msg)[0])
        assert any(z.split(" ", 1)[0] in _katalog_symbole() for z in block.split("\n")), (
            f"aufklappbarer Block ohne Symbol-Wertzeile:\n{block}")


def test_symbol_ab_gelb_ampelpunkt_vor_symbol_und_fett():
    """AC-3/AC-4: Given ein Wert ab gelb / Then lautet die Zeile
    ``{Ampelpunkt} {Symbol} <b>{Label Wert}</b>``; gruen ``{Symbol} {Label Wert}``."""
    from app.metric_catalog import get_metric

    innsbruck = nachrichten(preset([(m, "raw") for m in ZEHN]))[1]
    for label, mid in (("Böen", "gust"), ("Regenwahrscheinlichkeit", "rain_probability")):
        z = zeile_mit(innsbruck, label)
        sym = get_metric(mid).symbol
        assert re.match(rf"^({'|'.join(AMPELPUNKTE)}) {re.escape(sym)} <b>{re.escape(label)} ", z), (
            f"{label} (ab gelb): erwartet 'Punkt {sym} <b>{label} ...', war {z!r}")
    for label, mid in (("Temp max", "temperature"), ("Wind", "wind")):
        z = zeile_mit(innsbruck, label)
        sym = get_metric(mid).symbol
        assert z.startswith(f"{sym} {label} "), f"{label} (gruen): erwartet '{sym} {label} ...', war {z!r}"


# ═══════════════════════════ AC-7 (Renderer-Teil) ════════════════════════════


def test_ac7_sonderzeichen_escaped_html_gueltig():
    """AC-7: Given Ortsname mit "<" und "&" (und Abo-Name mit "&") / Then ist das
    HTML gueltig, die Zeichen sind escaped, der Name bleibt lesbar."""
    result = result_mit_orten(["Alm <Nord> & Süd", "Lienz"])
    roh = preset(ZEHN, name="Berge & Täler")
    msgs = nachrichten(roh, result=result)

    assert msgs[0].split("\n")[0].startswith("<b>Berge &amp; Täler</b>"), msgs[0]
    assert msgs[1].split("\n")[0] == "<b>📍 Alm &lt;Nord&gt; &amp; Süd</b>", msgs[1][:120]
    assert "Alm &lt;Nord&gt; &amp; Süd" in msgs[0], "Ortsliste im Kopf escaped"
    for msg in msgs:
        assert html_fehler(msg) == [], f"{html_fehler(msg)}\n{msg}"
    assert "Alm <Nord> & Süd" in klartext(msgs[1])


def test_ac7_fehlertext_eines_ortes_escaped_html_gueltig():
    """AC-7 (Adversary F001): Given ein Ort, dessen Abruf mit einem Fehlertext
    voller HTML-Sonderzeichen scheitert / When seine Nachricht erzeugt wird /
    Then ist das HTML gueltig, der Fehlertext steht escaped darin und bleibt
    fuer den Nutzer lesbar."""
    fehler = "<Response [500]> & timeout"
    result = result_mit_orten(["Innsbruck", "Lienz"])
    orte = list(result.locations)
    orte[0] = dataclasses.replace(orte[0], error=fehler)
    msgs = nachrichten(preset(ZEHN), result=dataclasses.replace(result, locations=orte))

    assert len(msgs) == 3, f"Kopf + 2 Orte erwartet, waren {len(msgs)}"
    ort = msgs[1]
    assert ort.split("\n")[0] == "<b>📍 Innsbruck</b>", ort
    assert "&lt;Response [500]&gt; &amp; timeout" in ort, f"Fehlertext nicht escaped:\n{ort}"
    assert html_fehler(ort) == [], f"{html_fehler(ort)}\n{ort}"
    assert fehler in klartext(ort), "Fehlertext fuer den Nutzer lesbar"


# ═══════════════════════════ AC-10 ═══════════════════════════════════════════


def test_ac10_kanalparitaet_orte_und_werte():
    """AC-10: Given dasselbe Orte-Briefing / Then tragen Mail, SMS und Telegram
    dieselben Orte, Telegram je Ort die Werte der geteilten Quelle."""
    import copy

    from freezegun import freeze_time

    from services.compare_briefing_aufbau import compare_email_rendern
    from services.report_config_resolver import resolve_compare_render_options
    from tests.helpers.vergleichs_mail_fixture import JETZT_UTC

    roh = preset(ZEHN)
    result = voll_result()
    p = copy.deepcopy(roh)
    from app.ampel import profile_for_template, template_id_for

    kontext = {"opts": resolve_compare_render_options(p), "result": result, "preset": p,
               "name": p["name"], "profile": profile_for_template(template_id_for(p)),
               "target_date": result.target_date}
    with freeze_time(JETZT_UTC):
        _html, mail_text = compare_email_rendern(kontext, lang="de")
    sms, _ = rendere(roh)
    msgs = nachrichten(roh)

    assert len(msgs) - 1 == len(set(re.findall(r"\bO(\d+)\b", sms))) == 3, (sms, len(msgs))
    for ort, loc in zip(ORTE_3, result.locations):
        assert ort in mail_text, f"Mail ohne {ort}"
        traeger = [m for m in msgs[1:] if ort in klartext(m)]
        assert len(traeger) == 1, f"{ort} muss in genau einer Telegram-Nachricht stehen"
        ist = ohne_stunde(klartext(traeger[0]))
        fehlend = [z for z in erwartete_zellen(loc, roh) if z not in ist]
        assert not fehlend, f"{ort}: Telegram ohne {fehlend}"


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac10_kurzform_bleibt_eine_nachricht_mit_sms_text(lang):
    """AC-10/AC-12: Given Telegram-Stil Kurzform / Then genau eine Nachricht, Zeichen
    fuer Zeichen der SMS-Text (Protokoll-Token unuebersetzt)."""
    roh = preset(ZEHN, stil="kurzform")
    sms, tg = rendere(roh, lang=lang)
    # #3758: eine Nachricht, mehrzeilig, normalisiert Zeichen fuer Zeichen die SMS.
    from tests.helpers.kurzform_zeilen import kurzform_als_sms

    assert len(tg) == 1 and kurzform_als_sms(tg[0]) == sms, f"Kurzform muss [sms] sein, war {tg!r}"
    sms_de, _ = rendere(roh, lang="de")
    assert sms == sms_de, "SMS/Kurzform ist sprachunabhaengig (Protokoll-Token)"


# ═══════════════════════════ AC-11 ═══════════════════════════════════════════


def test_ac11_warnungen_nicht_abrufbar_nur_im_kopf():
    """AC-11 (Warnquelle): Given eine nicht abrufbare amtliche Warnquelle / Then
    steht der Hinweis in der Kopf-Nachricht, in keiner Ortsnachricht."""
    from output.renderers.email.unavailable_hint import render_official_alerts_unavailable_plain

    assert voll_result().locations[0].official_alerts_unavailable, "Vorbedingung"
    hinweis = render_official_alerts_unavailable_plain(lang="de")
    msgs = nachrichten(preset(ZEHN))
    assert len(msgs) == 4
    assert hinweis in klartext(msgs[0]), f"Hinweis fehlt im Kopf:\n{msgs[0]}"
    for msg in msgs[1:]:
        assert hinweis not in klartext(msg), "Hinweis gehoert nur in die Kopf-Nachricht"


def test_ac11_nachhol_hinweis_nur_im_kopf():
    """AC-11 (Nachholung): Given ein Nachhol-Briefing / When der Nachhol-Hinweis
    gesetzt wird / Then steht er in Nachricht 1 (Kopf), die Ortsnachrichten
    bleiben unveraendert."""
    from app.config import Settings
    from services.scheduler_dispatch_service import _apply_catchup_hint

    msgs = nachrichten(preset(ZEHN))
    hint = "Nachgeliefert — geplant für 07:00"
    _h, _t, tg = _apply_catchup_hint(
        Settings(_env_file=None), "nachhol-3710", hint, "<html><body>x</body></html>", "x",
        list(msgs), lang="de",
    )
    assert isinstance(tg, list) and len(tg) == len(msgs), f"Nachrichtenliste erwartet: {tg!r}"[:300]
    assert hint in klartext(tg[0]) and tg[0].endswith(msgs[0]), tg[0][:200]
    assert tg[1:] == msgs[1:], "Ortsnachrichten duerfen den Nachhol-Hinweis nicht tragen"


# ═══════════════════════════ AC-12 ═══════════════════════════════════════════


def test_ac12_englisch_neue_texte_aus_dem_katalog():
    """AC-12: Given Sprache Englisch / Then neue Nutzertexte englisch ("3 places: ..."
    o. ae.), keine deutschen Reste, Stunden im EN-Format."""
    result = _vertretung(voll_result(ohne_werte=("wind_direction_avg",)))
    roh = preset([(m, "simplified") for m in ZEHN] + ["wind_direction"])
    msgs = nachrichten(roh, lang="en", report_type="evening", result=result)

    assert len(msgs) == 4
    kopf = klartext(msgs[0])
    assert re.search(r"^3 (places|locations): Innsbruck, Lienz, Kufstein$", kopf, re.M), kopf
    assert "Evening" in kopf.split("\n")[0], f"Briefing-Art englisch: {kopf.splitlines()[0]!r}"
    assert _datum("en") in kopf.split("\n")[0]
    alles = "\n".join(klartext(m) for m in msgs)
    for deutsch in ("Orte:", " Uhr", "ohne Wert", "Weitere Werte", "Ausblick", "Abend"):
        assert deutsch not in alles, f"deutscher Text {deutsch!r} im EN-Briefing"
    for m in msgs[1:]:
        assert len(aufklappbar(m)) == 1, f"aufklappbarer Block fehlt (EN):\n{m}"
        assert not re.search(r"@\d", klartext(m)), f"'@Stunde' im EN-Briefing:\n{m}"
