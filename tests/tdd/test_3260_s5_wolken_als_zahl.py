"""TDD RED -- #3816 (Epic #3260, Schritt 5, PO-Entscheidung E2): Wolken in jeder
SMS immer als Zahl.

SPEC: docs/specs/modules/feat_3260_s5_wolken_als_zahl.md (AC-1 bis AC-8)

Kern-Schicht, netzfrei, ohne Mock-Theater. Trip: echter Loader/Kaskade/Formatter
ueber ``NotificationService.send_trip_report`` (einzige Naht: der geteilte
Transport-Aufzeichner); die Wolkenwerte kommen aus einem echten Segment-Wetter
mit gesetzten Stundenwerten. Orte: echter Versandweg
``compare_kanaltexte_rendern``. Pruefwerkzeuge: ``kanal_validator.py`` als
Unterprozess und der Hook-Parser ``_kanal_parser``.

RED-Gruende (heute): Die Trip-SMS (und damit Premium-SMS und Telegram-Kurzform)
schreibt Bewoelkung als Stufe (``CT:SCT@4``); ``SMS_FORMAT_MODE_METRIC_IDS``,
``cloud_stufe``/``STUFEN_FN`` und ``sms_format_capable`` existieren noch; der
Kanal-Validator laesst im Trip-Pfad die Stufe zu.

Regression, heute schon gruen: Orte-SMS zeigt die Zahl, Orte-Validator meldet die
Stufe als Verstoss, Gruen-Bereich ohne Zahl, Laengengrenzen.
"""
from __future__ import annotations

import copy
import dataclasses
import importlib.util
import json
import re
import sys
from datetime import timezone
from pathlib import Path

import pytest

from tests.helpers.kurzform_zeilen import kurzform_als_sms

pytestmark = pytest.mark.filterwarnings("ignore")

REPO_ROOT = Path(__file__).resolve().parents[2]
HOOKS = REPO_ROOT / ".claude" / "hooks"

#: Spec AC-1: Stufenwoerter der Wolken im SMS-Token (verboten).
STUFE = re.compile(r"C[TLMH]:(CLR|FEW|SCT|BKN|OVC)")
#: Kein Emoji im SMS-Text (Wolken-Emojis der E-Mail-Einfachform).
EMOJI = re.compile("[☀-➿\U0001F300-\U0001FAFF]")


# ═══════════════════════════ Trip-Hilfen ═════════════════════════════════════


def _segment_mit_wolken(ct_je_stunde: dict[int, int], *, standard_ct: int = 0,
                        cl: int = 85, cm: int = 60, ch: int = 40):
    """Segment-Wetter der Golden-Fixture, aber mit gesetzten Wolkenwerten je
    Stunde der Zeitreihe (Schluessel = UTC-Stunde des Datenpunkts, das ist die
    Stunde, die die SMS im Token ausgibt; CT je Stunde aus ``ct_je_stunde``,
    sonst ``standard_ct``)."""
    from tests.tdd import _einstellung_auslieferung_fixtures as fx

    basis = fx.segment()
    daten = []
    for dp in basis.timeseries.data:
        stunde = dp.ts.astimezone(timezone.utc).hour
        daten.append(dataclasses.replace(
            dp, cloud_total_pct=ct_je_stunde.get(stunde, standard_ct),
            cloud_low_pct=cl, cloud_mid_pct=cm, cloud_high_pct=ch,
        ))
    zeitreihe = dataclasses.replace(basis.timeseries, data=daten)
    return dataclasses.replace(basis, timeseries=zeitreihe)


def _trip_dict(golden: str, gespeichert: str | None) -> dict:
    """Golden-Trip mit allen SMS-Metriken; ``gespeichert`` legt ein altes
    SMS-Format fuer die vier Wolken-Groessen als DATEN ab (Altfeld
    ``channel_layouts`` UND Tabellenzeile), das nie wirken darf."""
    from tests.tdd._sms_einfach_fixtures import variante

    d = variante(golden)
    if gespeichert is None:
        return d
    dc = d["display_config"]
    for zeile in dc["placements"]["rows"]:
        if zeile["metric_id"].startswith("cloud_"):
            zeile.setdefault("formats", {})["sms"] = gespeichert
    for eintrag in dc.get("channel_layouts", {}).get("sms", []):
        if eintrag["metric_id"].startswith("cloud_"):
            eintrag["format_mode"] = gespeichert
            eintrag["use_friendly_format"] = gespeichert != "raw"
    return d


def _drei_texte(monkeypatch, segment, *, gespeichert: str | None = None,
                trip_dicts: tuple[dict, dict] | None = None) -> dict:
    """{sms, premium_sms, telegram_kurzform} aus je einem echten Versandlauf
    (``golden_b`` fuer SMS/Premium, ``golden_a`` fuer die Telegram-Kurzform)."""
    from tests.tdd import _einstellung_auslieferung_fixtures as fx

    monkeypatch.setattr(fx, "segment", lambda day=fx.DAY: segment)
    b_dict, a_dict = trip_dicts or (_trip_dict("golden_b", gespeichert),
                                    _trip_dict("golden_a", gespeichert))
    mit_b, _ = fx.render_trip_dict(monkeypatch, b_dict, name="golden_b-3816")
    mit_a, _ = fx.render_trip_dict(monkeypatch, a_dict, name="golden_a-3816")
    kurz = [s for s in mit_a.sendungen("telegram") if s["parse_mode"] is None]
    assert kurz, f"Vorbedingung: golden_a muss die Telegram-Kurzform senden: {mit_a!r}"
    return {
        "sms": mit_b.sendungen("sms")[0]["body"],
        "premium_sms": mit_b.sendungen("premium_sms")[0]["body"],
        "telegram_kurzform": kurzform_als_sms(kurz[0]["body"]),
    }


def _wolken_tokens(text: str) -> dict[str, str]:
    """Wolken-Token je Kuerzel (``CT``/``CL``/``CM``/``CH``) aus einem SMS-Text."""
    erg: dict[str, str] = {}
    for tok in text.split(" ")[1:]:
        m = re.match(r"^(C[TLMH])(?=[:\d\-?])", tok)
        if m:
            erg[m.group(1)] = tok
    return erg


def _keine_stufe_kein_emoji(text: str, kanal: str) -> None:
    assert not STUFE.search(text), f"{kanal}: Wolken-Stufe statt Zahl: {text!r}"
    assert not EMOJI.search(text), f"{kanal}: Emoji im SMS-Text: {text!r}"


#: Gelb-Bereich (CT ab 60 %): 70 % um 9 Uhr, Spitze 95 % um 12 Uhr. Das
#: Tagesfenster der Golden-Trips endet in der Zeitreihe bei 13 Uhr; die
#: Beispielstunden 13/16 der Spec liegen deshalb im Builder-Test (AC-7).
_GELB = {9: 70, 12: 95}


# ═══════════ AC-1: Trip + Premium-SMS, 70 % um 13 Uhr -> CT70@13 ═════════════


def test_ac1_trip_sms_und_premium_sms_zeigen_wolke_als_zahl(monkeypatch):
    """AC-1 (Trip). GIVEN Trip mit 70 % Gesamtbewoelkung um 13 Uhr (sonst 0 %) und Standard-Format 'Einfach' WHEN Trip-SMS und Premium-SMS gerendert
    werden THEN steht dort ``CT70@13`` und nirgends ``CT:BKN`` o. ae. Stufe."""
    texte = _drei_texte(monkeypatch, _segment_mit_wolken({13: 70}))
    for kanal in ("sms", "premium_sms"):
        text = texte[kanal]
        assert "CT70@13" in text.split(" "), f"{kanal}: CT70@13 fehlt: {text!r}"
        _keine_stufe_kein_emoji(text, kanal)


def test_ac1_orte_sms_zeigt_wolke_als_zahl_und_premium_gleich():
    """AC-1 (Orte). Regression, heute schon gruen. GIVEN Orts-Vergleich mit 70 %
    um 13 Uhr WHEN Orte-SMS und Orte-Premium-SMS gerendert werden THEN ``CT70@13``,
    keine Stufe."""
    from services.compare_briefing_aufbau import compare_premium_sms_rendern
    from tests.tdd.test_3172_orte_sms_token_zeile import (
        _ergebnis, _kontext, _ort, _punkte, _sms, _vergleich,
    )

    basis = {"t2m_c": 15.0, "wind10m_kmh": 9.0, "gust_kmh": 15.0, "cloud_total_pct": 30}
    orte = [_ergebnis(_ort("Kiel"), _punkte(basis, {"cloud_total_pct": {13: 70}}), cloud_avg=40)]
    kontext = _kontext(_vergleich(orte), {"active_metrics": [
        "wind_max_kmh", "cloud_avg_pct", "temp_max_c", "gust_max_kmh"]})
    sms = _sms(kontext)
    premium = compare_premium_sms_rendern(kontext, sms)
    for kanal, text in (("orte_sms", sms), ("orte_premium", premium)):
        assert "CT70@13" in text.split(" "), f"{kanal}: {text!r}"
        _keine_stufe_kein_emoji(text, kanal)


# ═══════ AC-2: gespeichertes Format wirkt nicht, Daten byte-gleich ═══════════


@pytest.mark.parametrize("gespeichert", ["simplified", "symbol", "einfach"])
def test_ac2_gespeichertes_einfach_format_wirkt_nicht_und_datei_bleibt(
        monkeypatch, tmp_path, gespeichert):
    """AC-2. GIVEN eine Trip-Konfigurationsdatei mit gespeichertem SMS-Format
    'simplified'/'symbol'/'einfach' fuer die Wolken WHEN sie durch den echten
    Ladepfad geladen und als SMS/Premium-SMS/Telegram-Kurzform gerendert wird
    THEN steht ``CT70@13`` (nie Stufe, nie Emoji) UND die Datei ist vor und nach
    dem Lauf byte-gleich (Format bleibt als Datum stehen)."""
    dateien = {}
    for golden in ("golden_b", "golden_a"):
        pfad = tmp_path / f"{golden}.json"
        pfad.write_text(json.dumps(_trip_dict(golden, gespeichert), indent=2), encoding="utf-8")
        dateien[golden] = pfad
    vorher = {g: p.read_bytes() for g, p in dateien.items()}
    assert gespeichert.encode() in vorher["golden_b"], "Vorbedingung: Format steht in der Datei"

    geladen = tuple(json.loads(dateien[g].read_text(encoding="utf-8"))
                    for g in ("golden_b", "golden_a"))
    texte = _drei_texte(monkeypatch, _segment_mit_wolken({13: 70}), trip_dicts=geladen)

    for kanal, text in texte.items():
        assert "CT70@13" in text.split(" "), f"{kanal} ({gespeichert}): {text!r}"
        _keine_stufe_kein_emoji(text, kanal)
    nachher = {g: p.read_bytes() for g, p in dateien.items()}
    assert nachher == vorher, "AC-2: die Konfigurationsdatei hat sich veraendert"


# ═══════════════ AC-3: Laengengrenzen 160 / Premium 153 ══════════════════════


def _zeile_voll(max_length: int) -> str:
    """Echter Builder + Renderer: viele Tokens, alle vier Wolken mit Klammerform
    (Erstwert und spaeterer Spitzenwert)."""
    from output.tokens.builder import build_token_line
    from output.tokens.dto import DailyForecast, HourlyValue, MetricSpec, NormalizedForecast
    from output.tokens.render import render_line
    from tests.helpers.ampel_allgemein import AMPEL_ALLGEMEIN

    ampel = copy.deepcopy(AMPEL_ALLGEMEIN)
    for mid in ("cloud_total", "cloud_low"):
        ampel["metrics"][mid]["enabled"] = True
        ampel["metrics"][mid]["upper"] = {"yellow": 1, "orange": None, "red": None}

    def reihe(a: float, b: float):
        return (HourlyValue(13, a), HourlyValue(16, b))

    tag = DailyForecast(
        cloud_total_hourly=reihe(70, 95), cloud_low_hourly=reihe(75, 99),
        cloud_mid_hourly=reihe(60, 92), cloud_high_hourly=reihe(50, 91),
    )
    specs = [MetricSpec(symbol=s, enabled=True) for s in ("CT", "CL", "CM", "CH")]
    zeile = build_token_line(NormalizedForecast(days=(tag,)), specs, report_type="evening",
                             stage_name="E1", ampel=ampel)
    return render_line(zeile, max_length)


@pytest.mark.parametrize("grenze", [160, 153])
def test_ac3_klammerform_wolken_passen_in_sms_und_premium_budget(grenze):
    """AC-3. GIVEN alle vier Wolken-Groessen mit Erst- und Spitzenwert WHEN die
    Zeile mit der SMS-Grenze (160) bzw. Premium-Grenze (153) gerendert wird THEN
    ist sie hoechstens so lang, alle vier Token stehen als Zahl mit Klammer da und
    keine Stufe."""
    text = _zeile_voll(grenze)
    assert len(text) <= grenze, f"{len(text)} > {grenze}: {text!r}"
    tokens = _wolken_tokens(text)
    assert set(tokens) == {"CT", "CL", "CM", "CH"}, text
    assert tokens["CT"] == "CT70@13(95@16)", text
    assert tokens["CL"] == "CL75@13(99@16)", text
    _keine_stufe_kein_emoji(text, f"Budget {grenze}")


def test_ac3_produkt_sms_laengen_im_budget(monkeypatch):
    """AC-3 (Produktweg, Regression). GIVEN Trip mit allen SMS-Metriken WHEN
    gerendert THEN SMS/Telegram-Kurzform <= 160, Premium-SMS <= 153 Zeichen."""
    texte = _drei_texte(monkeypatch, _segment_mit_wolken(_GELB))
    assert len(texte["sms"]) <= 160 and len(texte["telegram_kurzform"]) <= 160, texte
    assert len(texte["premium_sms"]) <= 153, texte["premium_sms"]


# ═══════════════ AC-4: CL, CM, CH als Zahl, nie Stufe/Emoji ══════════════════


@pytest.mark.parametrize("gespeichert", [None, "symbol", "simplified"])
def test_ac4_cl_cm_ch_als_zahl(monkeypatch, gespeichert):
    """AC-4. GIVEN CL=85 %, CM=60 %, CH=40 % und gespeichertes Format
    'symbol'/'simplified'/keins WHEN die Trip-SMS gerendert wird THEN tragen CL, CM
    und CH eine Zahl (``CM60@h``, ``CH40@h``), nie Stufe, nie Emoji."""
    texte = _drei_texte(monkeypatch, _segment_mit_wolken({}, cl=85, cm=60, ch=40),
                        gespeichert=gespeichert)
    for kanal in ("sms", "premium_sms"):
        text = texte[kanal]
        _keine_stufe_kein_emoji(text, kanal)
        wolken = _wolken_tokens(text)
        assert re.fullmatch(r"CM60@\d+", wolken.get("CM", "")), f"{kanal}: CM: {text!r}"
        assert re.fullmatch(r"CH40@\d+", wolken.get("CH", "")), f"{kanal}: CH: {text!r}"
        assert re.fullmatch(r"CL(85@\d+|-)", wolken.get("CL", "")), f"{kanal}: CL: {text!r}"


# ═══════════ AC-5: Telegram-Kurzstil = derselbe Wolken-Token wie SMS ═════════


def test_ac5_telegram_kurzform_hat_dieselben_wolken_token_wie_sms(monkeypatch):
    """AC-5. GIVEN dasselbe Briefing (70 % um 13, Spitze 95 % um 16) WHEN als SMS
    und als Telegram-Kurzstil gerendert THEN sind die Wolken-Token identisch und
    Zahl (``CT70@13(95@16)``)."""
    texte = _drei_texte(monkeypatch, _segment_mit_wolken(_GELB, cl=85, cm=60, ch=40))
    sms, tg = _wolken_tokens(texte["sms"]), _wolken_tokens(texte["telegram_kurzform"])
    assert tg == sms, f"sms={texte['sms']!r} telegram={texte['telegram_kurzform']!r}"
    assert tg.get("CT") == "CT70@9(95@12)", texte["telegram_kurzform"]
    _keine_stufe_kein_emoji(texte["telegram_kurzform"], "telegram_kurzform")


# ═══════════ AC-6: Kanal-Parser und Kanal-Validator ══════════════════════════


def _hook_modul(datei: Path, name: str):
    if str(datei.parent) not in sys.path:
        sys.path.insert(0, str(datei.parent))
    spec = importlib.util.spec_from_file_location(name, datei)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize("stufe", ["CLR", "FEW", "SCT", "BKN", "OVC"])
def test_ac6_parser_kennt_stufe_nicht_mehr_als_wolkenform(stufe):
    """AC-6 (Parser). GIVEN ein SMS-Token ``CT:<Stufe>@13`` WHEN ``sms_tokens``
    zerlegt THEN ist es keine gueltige Metrik-Form (art != 'metrik'); die Zahl
    ``CT70@13`` ist eine Metrik im Modus raw."""
    parser = _hook_modul(HOOKS / "_kanal_parser.py", "_kanal_parser_3816")
    stufe_tok = [t for t in parser.sms_tokens(f"E3 CT:{stufe}@13") if t["token"].startswith("CT")][0]
    assert stufe_tok["art"] != "metrik", f"Stufe wird noch als Wolkenform akzeptiert: {stufe_tok}"
    zahl_tok = [t for t in parser.sms_tokens("E3 CT70@13") if t["token"].startswith("CT")][0]
    assert zahl_tok["art"] == "metrik" and zahl_tok["modus"] == "raw", zahl_tok


@pytest.mark.parametrize("stufe", ["CLR", "FEW", "SCT", "BKN", "OVC"])
def test_ac6_validator_trip_stufe_ist_verstoss_zahl_besteht(tmp_path, stufe):
    """AC-6 (Validator, Trip). GIVEN Trip-Konfiguration mit Wolken in der SMS
    WHEN der Kanal-Validator eine zugestellte Trip-SMS prueft THEN Exit 1 bei
    ``CT:<Stufe>@13``, Exit 0 bei ``CT70@13``."""
    from tests.tdd.test_3572_kanal_validator_orte import (
        TRIP, _bestanden, _pruefe, _verstoss,
    )

    _bestanden(_pruefe(tmp_path, "sms", TRIP, "E3 D17 CT70@13", kontext="trip"))
    _verstoss(_pruefe(tmp_path, "sms", TRIP, f"E3 D17 CT:{stufe}@13", kontext="trip"),
              nennt=(f"CT:{stufe}@13", "cloud_total"))


@pytest.mark.parametrize("stufe", ["CLR", "FEW", "SCT", "BKN", "OVC"])
def test_ac6_validator_orte_stufe_ist_verstoss_zahl_besteht(tmp_path, stufe):
    """AC-6 (Validator, Orte). Regression, heute schon gruen. Orte-SMS mit
    ``CT84@16`` Exit 0, mit ``CT:<Stufe>@13`` Exit 1."""
    from tests.tdd.test_3572_kanal_validator_orte import (
        P3, VOLL, _bestanden, _pruefe, _verstoss,
    )

    _bestanden(_pruefe(tmp_path, "sms", P3, VOLL))
    _verstoss(_pruefe(tmp_path, "sms", P3, VOLL.replace("CT84@16", f"CT:{stufe}@13")),
              nennt=(f"CT:{stufe}@13", "cloud_total"))


# ═══════════ AC-7: Ampel (gelb ab, Spitze in Klammern, gruen kein Token) ═════


def test_ac7_gelb_mit_spaeterem_spitzenwert_klammerform_im_produkt(monkeypatch):
    """AC-7 (Produktweg). GIVEN CT 70 % um 9 Uhr (gelb, Grenze 60) und 95 % um
    12 Uhr WHEN die Trip-SMS gerendert wird THEN ``CT70@9(95@12)`` in SMS,
    Premium-SMS und Telegram-Kurzform."""
    texte = _drei_texte(monkeypatch, _segment_mit_wolken(_GELB))
    for kanal, text in texte.items():
        assert "CT70@9(95@12)" in text.split(" "), f"{kanal}: {text!r}"


def _ct_zeile(werte: tuple[float, float]) -> str:
    """Echter Builder + Renderer mit der Ampel-Grundeinstellung (CT gelb ab 60 %):
    CT-Werte um 13 und 16 Uhr."""
    from output.tokens.builder import build_token_line
    from output.tokens.dto import DailyForecast, HourlyValue, MetricSpec, NormalizedForecast
    from output.tokens.render import render_line
    from tests.helpers.ampel_allgemein import AMPEL_ALLGEMEIN

    tag = DailyForecast(cloud_total_hourly=(HourlyValue(13, werte[0]), HourlyValue(16, werte[1])))
    zeile = build_token_line(NormalizedForecast(days=(tag,)),
                             [MetricSpec(symbol="CT", enabled=True)],
                             report_type="evening", stage_name="E1", ampel=AMPEL_ALLGEMEIN)
    return render_line(zeile, 160)


def test_ac7_builder_gelb_70_um_13_und_spitze_95_um_16():
    """AC-7 (Builder, wie in der Spec). GIVEN CT 70 % um 13 Uhr (gelb) und 95 %
    um 16 Uhr WHEN die Zeile gerendert wird THEN ``CT70@13(95@16)``."""
    assert _wolken_tokens(_ct_zeile((70, 95))) == {"CT": "CT70@13(95@16)"}


def test_ac7_builder_gruenbereich_kein_wolken_zahlwert():
    """AC-7 (Regression, heute schon gruen). GIVEN CT 30 % und 45 % (gruen, unter
    60) WHEN die Zeile gerendert wird THEN nur die Null-Form ``CT-``, kein Zahlwert."""
    assert _wolken_tokens(_ct_zeile((30, 45))) == {"CT": "CT-"}


# ═══════════ AC-8: Code/Katalog/Endpoint ohne Stufen-Mechanik ════════════════


def test_ac8_katalog_hat_keine_sms_formwahl_mehr():
    """AC-8. GIVEN der Katalog WHEN abgefragt THEN existiert
    ``SMS_FORMAT_MODE_METRIC_IDS`` nicht (ADR-0127: SMS ist keine Format-Stelle)."""
    import app.metric_catalog as katalog

    assert not hasattr(katalog, "SMS_FORMAT_MODE_METRIC_IDS")


def test_ac8_builder_hat_keine_wolken_stufen_mehr():
    """AC-8. GIVEN das Modul ``output.tokens.metrics`` WHEN importiert THEN gibt
    es weder ``cloud_stufe`` noch ``STUFEN_FN``."""
    import output.tokens.metrics as metrics

    assert not hasattr(metrics, "cloud_stufe")
    assert not hasattr(metrics, "STUFEN_FN")


def test_ac8_metrik_endpoint_ohne_sms_format_capable():
    """AC-8. GIVEN der Metrik-Endpoint ``GET /api/metrics`` WHEN abgefragt THEN
    traegt kein Eintrag ``sms_format_capable``."""
    from api.routers.config import get_metrics

    eintraege = [m for gruppe in get_metrics().values() for m in gruppe]
    assert eintraege, "Vorbedingung: Endpoint liefert Metriken"
    mit_feld = sorted(m["id"] for m in eintraege if "sms_format_capable" in m)
    assert not mit_feld, f"sms_format_capable noch vorhanden bei: {mit_feld[:5]}"


def test_ac8_trip_sms_mit_gespeichertem_einfach_ohne_stufe_fuer_alle_vier(monkeypatch):
    """AC-8. GIVEN ein Abo mit gespeichertem 'Einfach' fuer alle vier Wolkengroessen
    WHEN die Trip-SMS gerendert wird THEN passt nirgends ``C[TLMH]:(CLR|...|OVC)``."""
    texte = _drei_texte(monkeypatch, _segment_mit_wolken(_GELB, cl=85, cm=60, ch=40),
                        gespeichert="simplified")
    for kanal, text in texte.items():
        assert not STUFE.search(text), f"{kanal}: {text!r}"


# ═══════════════════════════ Doku (AC-8, AC-9) ═══════════════════════════════

_DOKU_FORMATE = ("sms_format.md", "premium_sms_format.md", "telegram_format.md")
_STUFE_IN_DOKU = re.compile(r"C[TLMH]:?(CLR|FEW|SCT|BKN|OVC)")


# doc-compliance-test
def test_ac8_doku_formate_ohne_wolken_stufen():
    """AC-8 (Doku). Die drei Format-Dokus fuehren kein Wolken-Stufen-Token mehr
    und verweisen auf #3816."""
    for name in _DOKU_FORMATE:
        text = (REPO_ROOT / "docs" / "reference" / name).read_text(encoding="utf-8")
        assert not _STUFE_IN_DOKU.search(text), f"{name}: Wolken-Stufen-Token"
        assert "#3816" in text, f"{name}: Verweis auf #3816 fehlt"


# doc-compliance-test
def test_ac9_adr_nachtraege_und_ueberholt_vermerke():
    """AC-9. ADR-0124/0125 tragen den Nachtrag vom 2026-12-05 (#3816); feat_3172
    und fix_2422_s6/s6b sind als ueberholt durch feat_3260_s5 markiert."""
    for name in ("0124-was-steht-wo-eine-tabelle.md",
                 "0125-orte-sms-token-zeile-der-trip-sms.md"):
        text = (REPO_ROOT / "docs" / "adr" / name).read_text(encoding="utf-8")
        assert "## Nachtrag 2026-12-05" in text, f"{name}: Nachtrag fehlt"
        assert "#3816" in text, f"{name}: #3816 fehlt"
    for name in ("feat_3172_orte_sms_token_zeile.md", "fix_2422_s6_register_leeren.md",
                 "fix_2422_s6b_cape_aus_roh_einfach.md"):
        text = (REPO_ROOT / "docs" / "specs" / "modules" / name).read_text(encoding="utf-8")
        assert "Überholt durch #3260 S5 (feat_3260_s5" in text, f"{name}: Vermerk fehlt"
