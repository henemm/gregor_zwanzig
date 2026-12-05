"""TDD RED -- #2422 S6, B2: "Roh"/"Einfach" je Metrik wirkt in SMS, Premium-SMS und
Telegram-Kurzform (PO-Entscheid: ASCII-Stufenform, Spec-Vorschlag mit den ACs
freizugeben).

SPEC: docs/specs/modules/fix_2422_s6_register_leeren.md (AC-5 bis AC-11)

Erwartete Form: Roh = Zahl (``CT70@4``), Einfach = GSM-7-Stufe mit Doppelpunkt im
Kuerzel (``CT:SCT@4``; Konvention #1824 B). Wolken: ``CLR FEW SCT BKN OVC``
(Baender von ``metric_format.cloud_emoji``); ``thunder``/``wind_direction``/``sunshine`` und die
Ampel-Groessen haben in der SMS EINE Form (Roh == Einfach, byte-gleich).

#2422 S6b (PO-Entscheid 2026-10-01, SPEC
docs/specs/modules/fix_2422_s6b_cape_aus_roh_einfach.md): ``cape`` ist im Katalog
``selectable=False`` (#1585) und faellt in der Kaskade aus JEDEM Kanal-Layout --
sein Roh/Einfach-Modus konnte nie wirken (Staging-Befund S6, Verdict BROKEN).
``cape`` ist deshalb aus ``SMS_FORMAT_MODE_METRIC_IDS`` gestrichen; AC-6, der
CAPE-Teil von AC-7 und der cape-Teil von AC-8 sind abgeloest. Die Zusicherung
steht jetzt an der Wirkstelle (Invariante "jede Id der Konstante ist waehlbar",
Endpoint-Gleichheit, ``STUFEN_FN``-Drift, Bestands-Trip mit ``cape``).
Zudem stehen ``cloud_mid``/``cloud_high`` in keinem Golden-SMS-Layout -- der
Vakuum-Schutz laeuft ueber in-Test-Varianten der Goldens (``_sms_einfach_fixtures``),
die Golden-Dateien bleiben unveraendert.

RED-Gruende (heute): ``format_mode`` erreicht den Builder nicht (B2); es gibt keine
GSM-7-Einfach-Stufe; ``SMS_FORMAT_MODE_METRIC_IDS`` und ``sms_format_capable``
existieren nicht.

GUARDS (heute gruen, muessen gruen bleiben): Roh/Einfach-Texte der Groessen
OHNE SMS-Form sind byte-gleich; Gewitter-Stufenform ``TH:`` = E-Mail-Band;
Orakel-Konstantenpfad; Fixture-CAPE >= 300.

Keine Mocks: Builder mit echten ``DailyForecast``-Werten, Produkt-Durchlaeufe ueber
echten Loader/Kaskade/Formatter mit dem Transport-Aufzeichner als einziger Naht.

#3237 (Altpfad entfernt, Spec #3122 Teil A Nr. 4): die SMS und die Premium-SMS
haben keine Roh/Einfach-Wahl mehr -- die Bewoelkung steht dort fest als Stufe
(die Form ohne Einstellung), ein gespeichertes SMS-Format bleibt ohne Wirkung.
Die Builder-Tests (``zeile``/``spec``) bleiben, der Builder kennt beide Formen.
Die Produktpfad-Tests pruefen jetzt "Roh-Wunsch == Einfach-Wunsch, Stufe";
entfallen sind ``test_ac5_modus_ist_je_metrik_nicht_kanalweit`` und
``test_ac8_groesse_in_der_konstante_roh_und_einfach_text_verschieden`` (beide
setzten eine wirksame SMS-Formwahl voraus). Auswahl und Folge kommen aus der
Tabelle (``variante`` drueckt die Kanal-Listen als ``placements`` aus).

#3816 (#3260 S5, PO-Entscheidung E2, SPEC docs/specs/modules/feat_3260_s5_wolken_als_zahl.md):
Die Bewoelkung steht in SMS, Premium-SMS und Telegram-Kurzform immer als Zahl
(``CT70@4``). Die Stufenform (``CLR``..``OVC``), ``SMS_FORMAT_MODE_METRIC_IDS``,
``STUFEN_FN``/``cloud_stufe`` und ``sms_format_capable`` sind entfernt; der Builder
kennt fuer Wolken nur noch die Zahl, auch bei einer Spec mit ``format_mode``
``symbol`` und Emoji-``friendly_label``. Die Tests unten pruefen jetzt die Zahl;
entfallen sind die Tests, die nur noch die entfernte Konstante bzw. die
Stufenabbildung selbst pruefen (S6b AC-1..AC-3, AC-8 Konstante/Endpoint) --
ihr Nicht-Mehr-Existieren bewacht ``test_3260_s5_wolken_als_zahl.py`` (AC-8).
"""
from __future__ import annotations
from tests.helpers.ampel_allgemein import AMPEL_ALLGEMEIN
from tests.helpers.kurzform_zeilen import kurzform_als_sms


import pytest

from tests.tdd._gsm7_charset import assert_gsm7_clean
from tests.tdd._einstellung_auslieferung_fixtures import (
    TZ,
    _voller_datenpunkt,
    night_weather,
    render_trip_dict,
    segment,
)
from tests.tdd._sms_einfach_fixtures import (
    AMPEL_REIHENFOLGE,
    AMPEL_ZU_STUFE,
    SPEC_OHNE_SMS_FORM,
    WOLKEN,
    WOLKEN_SYMBOL,
    sms_texte,
    spec,
    token,
    tokens_von,
    variante,
    zeile,
)

pytestmark = pytest.mark.filterwarnings("ignore")

#: Die elf Groessen, die ueber Layout/Kaskade einen Kanaltext erreichen
#: (``cape`` ist ``selectable=False`` und fehlt -- siehe Modul-Docstring).
PRODUKT_ERREICHBAR = WOLKEN + SPEC_OHNE_SMS_FORM
_TOKEN_JE_GROESSE = {
    "cloud_total": "CT", "cloud_low": "CL", "cloud_mid": "CM", "cloud_high": "CH",
    "thunder": "TH:", "wind_direction": "WD:", "sunshine": "SU", "wind": "W",
    "gust": "G", "rain_probability": "PR", "precipitation": "R",
}


def _hv(stunde: int, wert: float):
    from output.tokens.dto import HourlyValue

    return HourlyValue(stunde, float(wert))


# ═══════════════════════════ AC-5: Wolken ═══════════════════════════════════

_CLOUD_FELD = {
    "CT": "cloud_total_hourly", "CL": "cloud_low_hourly",
    "CM": "cloud_mid_hourly", "CH": "cloud_high_hourly",
}
_CLOUD_ID = {"CT": "cloud_total", "CL": "cloud_low", "CM": "cloud_mid", "CH": "cloud_high"}


def _ampel_wolken_ab_1() -> dict:
    """#2799 S7a2: CT/CL zeigen ihren Wert erst ab Gelb. Fuer die Bandpruefung
    ueber 1..100 % ist jede Bewoelkung ab 1 % gelb (Abo-Grenze je Metrik)."""
    import copy

    ampel = copy.deepcopy(AMPEL_ALLGEMEIN)
    for mid in ("cloud_total", "cloud_low"):
        ampel["metrics"][mid]["upper"] = {"yellow": 1, "orange": None, "red": None}
    return ampel


@pytest.mark.parametrize("symbol", ["CT", "CL", "CM", "CH"])
def test_ac5_wolken_jede_spec_form_ergibt_die_zahl(symbol):
    """AC-5, Stand #3816: Given eine Wolken-Metrik mit Spitzenwert ``v`` % um 4
    Uhr, When die Spec ``format_mode`` Roh ODER ``symbol`` mit Emoji-
    ``friendly_label`` traegt, Then lautet das Token in beiden Faellen
    ``<SYM><v>@4`` -- nie eine Stufe, nie ein Emoji. Geprueft wird JEDER
    ganzzahlige Wert 1..100.

    Mutationen: Stufen-Abbildung wieder einbauen -> rot; Wolken-Spec in den
    ``friendly_label``-Zweig fallen lassen (Emoji) -> rot."""
    feld = _CLOUD_FELD[symbol]
    falsch: list[str] = []
    ampel = _ampel_wolken_ab_1()
    for v in range(1, 101):
        soll = f"{symbol}{v}@4"
        for modus in ("raw", "symbol"):
            text = zeile({feld: (_hv(4, v),)}, [spec(symbol, modus, _CLOUD_ID[symbol])],
                         ampel=ampel)
            if soll not in tokens_von(text):
                falsch.append(f"v={v} {modus}: {soll!r} fehlt in {text!r}")
    assert not falsch, "AC-5: " + "; ".join(falsch[:6]) + (
        f" ... ({len(falsch)} Abweichungen)" if len(falsch) > 6 else ""
    )


def test_ac5_wolken_nullform_ohne_sample_bleibt_minus_in_beiden_modi():
    """AC-5: Ein 0-%-Wert erzeugt wie in der Roh-Form kein Sample und ergibt ``-``
    (Bestandsverhalten, ``> 0``-Filter) -- in BEIDEN Modi dasselbe Token."""
    roh = zeile({"cloud_total_hourly": ()}, [spec("CT", "raw", "cloud_total")])
    einfach = zeile({"cloud_total_hourly": ()}, [spec("CT", "symbol", "cloud_total")])
    assert "CT-" in tokens_von(roh), roh
    assert tokens_von(einfach) == tokens_von(roh), (
        f"AC-5: Nullform muss in beiden Modi gleich sein: roh={roh!r}, einfach={einfach!r}"
    )


def test_ac5_wolken_erst_und_spitzenwert_als_zahl():
    """AC-5, Stand #3816: Mit Ampel (allgemein gelb 60, orange 85) gilt
    ``Zahl@h(Zahl@h)``: 75 % um 4 Uhr, Spitze 95 % um 9 Uhr -> ``CT75@4(95@9)``
    in Roh UND Einfach (``symbol``). Zwei gelbe Werte 60/70 ergeben
    ``CT60@4(70@9)`` -- die Klammer folgt den Zahlen, nicht mehr einer Stufe."""
    # Issue #2792 S1c-4b (E1): die eingestellte Schwelle (`threshold=`) wirkt
    # nicht mehr. #2799 S7a2: Bewoelkung folgt der Ampel -- erste gelbe Stunde
    # und schlimmster Wert. #3816: immer als Zahl.
    serie = (_hv(4, 75), _hv(9, 95))
    roh = zeile({"cloud_total_hourly": serie}, [spec("CT", "raw", "cloud_total", threshold=50.0)])
    einfach = zeile({"cloud_total_hourly": serie}, [spec("CT", "symbol", "cloud_total", threshold=50.0)])
    assert "CT75@4(95@9)" in tokens_von(roh), roh
    assert tokens_von(einfach) == tokens_von(roh), (roh, einfach)
    gleich = (_hv(4, 60), _hv(9, 70))
    for thr in (50.0, 65.0):
        einfach2 = zeile({"cloud_total_hourly": gleich},
                         [spec("CT", "symbol", "cloud_total", threshold=thr)])
        assert "CT60@4(70@9)" in tokens_von(einfach2), (thr, einfach2)


def test_ac5_orakel_liest_zahl_als_raw_und_kennt_keine_stufe():
    """AC-5, Stand #3816: das Orakel (Hook-Parser) erkennt ``CT70@4`` als "raw";
    eine Wolken-Stufe (``CT:SCT@4``) ist keine gueltige Wolkenform mehr und wird
    keiner Metrik zugeordnet."""
    from tests.helpers.einstellung_auslieferung_orakel import parse_sms_artig

    _, roh = parse_sms_artig("E1 CT70@4 CL40@4")
    ids, _ = parse_sms_artig("E1 CT:SCT@4 CL:BKN@4(OVC@9)")
    assert roh["cloud_total"] == "raw" and roh["cloud_low"] == "raw"
    assert "cloud_total" not in ids and "cloud_low" not in ids, ids


# ═══════════════════════════ AC-5/AC-10: Produktpfad ═════════════════════════


def test_ac5_produktpfad_wolken_roh_und_einfach_in_allen_drei_kanaelen(monkeypatch):
    """AC-5 (Produktpfad, Stand #3816): gespeichertes Trip-JSON mit allen vier
    Wolken-Metriken an der Stelle SMS der Tabelle -> echter Loader/Resolver/
    Formatter -> SMS, Premium-SMS und Telegram-Kurzform. Werte der Fixture: CT 70,
    CL 40, CM 30, CH 20 %. Die SMS hat keine Wahl: die Bewoelkung steht immer als
    Zahl, ein gespeichertes Format bleibt ohne Wirkung -- beide Texte sind gleich."""
    werte = {"cloud_total": 70, "cloud_low": 40, "cloud_mid": 30, "cloud_high": 20}
    roh_texte = sms_texte(monkeypatch, standard="raw")
    einfach_texte = sms_texte(monkeypatch, standard="einfach")
    for kanal in ("sms", "premium_sms", "telegram_kurzform"):
        assert roh_texte[kanal] == einfach_texte[kanal], (
            f"AC-5 ({kanal}): ein SMS-Format darf nicht wirken: "
            f"roh={roh_texte[kanal]!r} einfach={einfach_texte[kanal]!r}"
        )
        for mid, pct in werte.items():
            sym = WOLKEN_SYMBOL[mid]
            if mid == "cloud_low":
                # #2799 S7a2: tiefe Wolken 40 % liegen unter Gelb (allgemein 50) -> Null-Form
                assert token(einfach_texte[kanal], sym) == "CL-", einfach_texte[kanal]
                continue
            assert token(einfach_texte[kanal], sym) == f"{sym}{pct}@4", (
                f"AC-5 ({kanal}, einfach): {sym} erwartet {sym}{pct}@4 in "
                f"{einfach_texte[kanal]!r}"
            )


def test_ac10_bestandsnutzer_katalog_default_einfach_raw_bleibt_zahl(monkeypatch):
    """AC-10, Stand #3816: Trip-JSON OHNE ``format_mode``/``use_friendly_format``
    (Katalog-Default ``symbol``) zeigt die Wolke als Zahl (``CT70@4``). Ein
    ausdrueckliches ``format_mode: "raw"`` im SMS-Layout aendert nichts: die SMS
    hat keine Wahl, der Text ist zeichengleich. Fuer ``thunder``/``wind_direction``/``sunshine``/
    Ampel-Groessen aendert sich nichts (siehe Guard ``test_ac8_groessen_ohne_sms_form_...``)."""
    from tests.tdd._sms_einfach_fixtures import variante as _v

    mit_d, _ = render_trip_dict(monkeypatch, _v("golden_b", {"cloud_total": "default"}),
                                name="s6-default")
    mit_r, _ = render_trip_dict(monkeypatch, _v("golden_b", {"cloud_total": "raw_explizit"}),
                                name="s6-raw")
    for kanal in ("sms", "premium_sms"):
        assert token(mit_d.sendungen(kanal)[0]["body"], "CT") == "CT70@4", (
            f"AC-10 ({kanal}): Katalog-Default muss als Zahl erscheinen: "
            f"{mit_d.sendungen(kanal)[0]['body']!r}"
        )
        assert mit_r.sendungen(kanal)[0]["body"] == mit_d.sendungen(kanal)[0]["body"], (
            f"AC-10 ({kanal}): ausdruecklich Roh bleibt ohne Wirkung (SMS ohne Wahl): "
            f"{mit_r.sendungen(kanal)[0]['body']!r}"
        )


# ═════════════ S6b: CAPE raus, Zusicherung an der Wirkstelle ═══════════════
# SPEC: docs/specs/modules/fix_2422_s6b_cape_aus_roh_einfach.md (AC-4).
# AC-1 bis AC-3 (Konstante waehlbar, Endpoint-Feld, ``STUFEN_FN``-Drift) sind
# durch #3816 ueberholt: Konstante, Feld und Stufenabbildung gibt es nicht mehr
# (bewacht in ``test_3260_s5_wolken_als_zahl.py``, AC-8).


def _mit_cape(golden: str, modus: str | None) -> dict:
    """Golden-Variante (alles Roh); bei ``modus`` zusaetzlich ein Bestands-Eintrag
    ``cape`` im SMS-Layout und im globalen Maximum, mit ``format_mode`` UND
    ``use_friendly_format`` (Altbestand aus S6)."""
    d = variante(golden)
    if modus is None:
        return d
    dc = d["display_config"]
    dc["channel_layouts"]["sms"].append({
        "metric_id": "cape", "enabled": True, "bucket": "primary", "order": 99,
        "format_mode": modus, "use_friendly_format": modus == "symbol",
    })
    dc["metrics"].append({"metric_id": "cape", "enabled": True, "order": 99})
    return d


def _drei_texte(monkeypatch, modus: str | None) -> dict:
    mit_b, _ = render_trip_dict(monkeypatch, _mit_cape("golden_b", modus), name="s6b-b")
    mit_a, _ = render_trip_dict(monkeypatch, _mit_cape("golden_a", modus), name="s6b-a")
    kurz = [s for s in mit_a.sendungen("telegram") if s["parse_mode"] is None]
    assert kurz, "Vorbedingung: golden_a muss die Telegram-Kurzform senden"
    return {
        "sms": mit_b.sendungen("sms")[0]["body"],
        "premium_sms": mit_b.sendungen("premium_sms")[0]["body"],
        "telegram_kurzform": kurzform_als_sms(kurz[0]["body"]),  # #3706
    }


@pytest.mark.parametrize("modus", ["raw", "symbol"])
def test_s6b_ac4_bestandstrip_mit_cape_format_mode_bleibt_byte_gleich(monkeypatch, modus):
    """S6b AC-4 (GUARD, Produktpfad): ein Bestands-Trip mit gespeichertem
    ``cape``-Eintrag inklusive ``format_mode`` im SMS-Layout laeuft ohne Fehler
    durch Loader/Kaskade/Formatter; SMS, Premium-SMS und Telegram-Kurzform tragen
    kein ``CP``-Token und sind BYTE-GLEICH zum selben Trip ohne ``cape``-Eintrag
    (``cape`` bleibt wie seit #1585 ausgefiltert). Vakuum-Schutz: die Fixture
    liefert CAPE >= 300 J/kg, ein durchgerutschtes ``CP`` waere also sichtbar."""
    dp = _voller_datenpunkt(20, 6)
    assert dp.cape_jkg is not None and dp.cape_jkg >= 300.0, "Testaufbau: CAPE fehlt"
    ohne = _drei_texte(monkeypatch, None)
    mit = _drei_texte(monkeypatch, modus)
    for kanal in ohne:
        assert token(mit[kanal], "CP") is None, f"S6b AC-4 ({kanal}): CP im Text {mit[kanal]!r}"
        assert mit[kanal] == ohne[kanal], (
            f"S6b AC-4 ({kanal}, cape={modus}): Bestandseintrag veraendert den Text.\n"
            f"ohne={ohne[kanal]!r}\nmit ={mit[kanal]!r}"
        )


def test_s6b_ac4_vorschau_kennt_keine_cape_einfachform():
    """S6b AC-4 (Vorschau, Builder-Naht ``build_sms_fidelity_specs``): die
    Vorschau erzeugt keine CAPE-Stufe ``CP:`` und keine Wolken-Stufe -- seit #3816
    nimmt sie gar keine Formwahl mehr entgegen.

    Hinweis: Steht ``cape`` in ``metric_ids``, zeigt die Editor-Vorschau ``CP<n>``
    als Zahl -- unveraendertes Vor-S6-Verhalten; der Editor bietet ``cape`` nicht
    an (``/api/metrics`` filtert ``selectable=False``)."""
    from output.renderers.sms_trip import _segments_to_normalized_forecast
    from output.tokens.builder import build_token_line
    from output.tokens.render import render_line
    from services.validator_render_service import build_sms_fidelity_specs

    forecast = _segments_to_normalized_forecast(
        [segment()], tz=TZ, night_weather=night_weather(),
    )

    specs = build_sms_fidelity_specs(["cloud_total", "cape"])
    text = render_line(
        build_token_line(forecast, specs, report_type="evening", stage_name="E1", ampel=AMPEL_ALLGEMEIN), 160,
    )
    assert "CP:" not in text, f"S6b AC-4: Vorschau zeigt eine CAPE-Stufe: {text!r}"
    assert "CT:" not in text and "CT70@4" in tokens_von(text), (
        f"#3816: Vorschau zeigt die Bewoelkung nicht als Zahl: {text!r}")


# ═══════════════════════════ AC-7: Kanalgleichheit ══════════════════════════


@pytest.mark.parametrize("stufe_name", ["LOW", "MED", "HIGH"])
def test_ac7_guard_gewitter_stufe_entspricht_thunder_ampel_band(stufe_name):
    """AC-7 (GUARD, heute gruen): ``TH:`` ist bereits die Stufenform der
    E-Mail-Klassifikation ``thunder_ampel_band`` -- ``L``/``M``/``H`` aus dem Band,
    nicht hart kopiert. Bewacht, dass die B2-Umstellung ``TH:`` nicht veraendert
    (Gewitter hat in der SMS EINE Form)."""
    from app.models import ThunderLevel
    from output.metric_format import thunder_ampel_band, thunder_label_value
    from output.tokens.dto import MetricSpec

    level = ThunderLevel[stufe_name]
    band = thunder_ampel_band(level)
    erwartet = f"TH:{AMPEL_ZU_STUFE[band]}@4"
    text = zeile(
        {"thunder_hourly": (_hv(4, thunder_label_value(level)),)},
        [MetricSpec(symbol="TH:", enabled=True)],
    )
    assert erwartet in tokens_von(text), f"AC-7: erwartet {erwartet!r} in {text!r}"
    assert band in AMPEL_REIHENFOLGE


def test_ac7_wolken_produktpfad_email_emoji_sms_zahl(monkeypatch):
    """AC-7 (Produktpfad), Stand #3816: dieselbe Stunde, dieselben Rohwerte (CT 70
    %, CL 40 %). Die E-Mail (Einfach) zeigt weiter das Emoji-Band von
    ``cloud_emoji`` (unveraendert); die SMS zeigt denselben Rohwert als Zahl."""
    from output.metric_format import cloud_emoji
    from tests.helpers.einstellung_auslieferung_orakel import roh_wert_der_metrik

    d = variante("golden_b", {"cloud_total": "einfach", "cloud_low": "einfach"})
    # #3237: Roh/Einfach der E-Mail steht in der Tabelle "Was steht wo".
    for z in d["display_config"]["placements"]["rows"]:
        if z["metric_id"] in ("cloud_total", "cloud_low"):
            z.setdefault("formats", {})["email"] = "simplified"
    mit, _ = render_trip_dict(monkeypatch, d, name="s6-ac7")
    for mid, pct in (("cloud_total", 70), ("cloud_low", 40)):
        zelle = roh_wert_der_metrik(mit, "email_plain", mid)
        assert zelle == cloud_emoji(float(pct)), (
            f"Testaufbau: E-Mail-Zelle {mid} = {zelle!r}, erwartet {cloud_emoji(float(pct))!r}"
        )
        sym = WOLKEN_SYMBOL[mid]
        # #2799 S7a2: tiefe Wolken 40 % unter Gelb (allgemein 50) -> SMS Null-Form
        soll = "CL-" if mid == "cloud_low" else f"{sym}{pct}@4"
        assert token(mit.sendungen("sms")[0]["body"], sym) == soll, (
            f"AC-7: SMS zeigt nicht die Zahl {soll!r}: {mit.sendungen('sms')[0]['body']!r}")


# ═══════════════════════════ AC-8: keine Formwahl in der SMS ═════════════════
# ``test_ac8_konstante_ist_die_spec_menge`` und
# ``test_ac8_endpoint_feld_sms_format_capable_liest_die_konstante`` sind mit #3816
# entfallen (Konstante und Feld gibt es nicht mehr; Gegenprobe in
# ``test_3260_s5_wolken_als_zahl.py``, AC-8).


def _text_fuer(monkeypatch, mid: str, modus: str) -> str:
    """SMS-Text (golden_b) mit NUR ``mid`` im Modus ``modus``, alle anderen Roh."""
    mit, _ = render_trip_dict(monkeypatch, variante("golden_b", {mid: modus}), name="s6-paar")
    return mit.sendungen("sms")[0]["body"]


def test_ac8_guard_groessen_ohne_sms_form_roh_und_einfach_byte_gleich(monkeypatch):
    """AC-8 (Produkttest, Haelfte 2, GUARD heute gruen): fuer ``thunder``,
    ``wind_direction``, ``sunshine``, ``wind``, ``gust``, ``rain_probability``,
    ``precipitation`` sind Roh- und Einfach-Text in SMS, Premium-SMS und
    Telegram-Kurzform BYTE-GLEICH -- sie haben in der SMS eine Form. Faengt eine
    stille Aufweichung (``format_mode`` fuer ALLE Metriken durchgereicht: Gewitter
    zeigte dann das Emoji-Label). Jede Groesse muss im Text vorkommen (kein
    Vakuum)."""
    modi_roh = {m: "raw" for m in SPEC_OHNE_SMS_FORM}
    modi_einfach = {m: "einfach" for m in SPEC_OHNE_SMS_FORM}
    roh = sms_texte(monkeypatch, modi_roh)
    einfach = sms_texte(monkeypatch, modi_einfach)
    for kanal in roh:
        assert roh[kanal] == einfach[kanal], (
            f"AC-8 ({kanal}): Groessen OHNE SMS-Form duerfen Roh/Einfach nicht "
            f"unterscheiden.\nroh={roh[kanal]!r}\neinfach={einfach[kanal]!r}"
        )
        for mid in SPEC_OHNE_SMS_FORM:
            assert token(roh[kanal], _TOKEN_JE_GROESSE[mid].rstrip(":")) is not None or (
                _TOKEN_JE_GROESSE[mid] in roh[kanal]
            ), f"AC-8 ({kanal}): {mid} fehlt im Text (Vakuum): {roh[kanal]!r}"


@pytest.mark.parametrize("mid", PRODUKT_ERREICHBAR)
def test_ac8_konstante_und_verhalten_stimmen_je_groesse_ueberein(monkeypatch, mid):
    """AC-8, Stand #3237/#3816 (Spec #3122 Teil A Nr. 4 und AC-6: "jedes Format fuer
    die SMS bleibt ohne Wirkung"): fuer jede der elf produkterreichbaren Groessen
    ist der SMS-Text mit Roh und mit Einfach zeichengleich -- auch fuer die
    Wolken-Groessen (dort gilt fest die Zahl)."""
    roh, einfach = _text_fuer(monkeypatch, mid, "raw"), _text_fuer(monkeypatch, mid, "einfach")
    assert roh == einfach, (
        f"AC-8: {mid}: ein SMS-Format wirkt.\nroh={roh!r}\neinfach={einfach!r}"
    )


def test_ac8_orakel_kennt_in_sms_kanaelen_keine_roh_einfach_dimension():
    """AC-8, Stand #3816: in ``sms``/``premium_sms``/``telegram_kurzform`` hat
    keine Groesse eine Roh/Einfach-Dimension (auch die Wolken nicht); E-Mail und
    Telegram rich bleiben bei ``has_friendly_format``."""
    from tests.helpers.einstellung_auslieferung_orakel import hat_roh_einfach_dimension

    for kanal in ("sms", "premium_sms", "telegram_kurzform"):
        for mid in WOLKEN + ("thunder", "sunshine", "wind_direction", "wind"):
            assert not hat_roh_einfach_dimension(mid, kanal), (kanal, mid)
    for kanal in ("email_html", "telegram_rich"):
        assert hat_roh_einfach_dimension("cloud_total", kanal) is True
        assert hat_roh_einfach_dimension("wind", kanal) is False
    assert hat_roh_einfach_dimension("cloud_total") is True  # Altaufruf ohne Kanal (AC-11 S1)


def test_ac8_vakuum_schutz_jede_produkterreichbare_groesse_hat_einen_geprueften_modus(monkeypatch):
    """AC-8 (Vakuum-Schutz), Stand #3816: fuer die vier Wolken-Groessen liest das
    Orakel in BEIDEN Varianten die feste Zahlform "raw" -- nie ``None``
    (ungeprueft), nie "friendly" (die SMS hat keine Wahl, keine Stufe).
    Varianten der Goldens, weil ``cloud_mid``/``cloud_high`` in keinem
    Golden-SMS-Layout stehen."""
    from tests.helpers.einstellung_auslieferung_orakel import parse_sms_artig

    roh = sms_texte(monkeypatch, standard="raw")
    einfach = sms_texte(monkeypatch, standard="einfach")
    for kanal in roh:
        _, modi_roh = parse_sms_artig(roh[kanal])
        _, modi_einfach = parse_sms_artig(einfach[kanal])
        for mid in WOLKEN:
            if mid == "cloud_low":
                # #2799 S7a2: tiefe Wolken 40 % unter Gelb -> Null-Form
                assert token(roh[kanal], "CL") == token(einfach[kanal], "CL") == "CL-", roh[kanal]
                continue
            assert modi_roh.get(mid) == "raw", (
                f"({kanal}) {mid} roh-Wunsch: {modi_roh.get(mid)!r} -- Text {roh[kanal]!r}"
            )
            assert modi_einfach.get(mid) == "raw", (
                f"({kanal}) {mid} einfach: {modi_einfach.get(mid)!r} -- Text {einfach[kanal]!r}"
            )


# ═══════════════════════════ AC-9: GSM-7 und Laenge ═════════════════════════

#: Golden-SMS nach S6 (AC-1 + AC-9): ``TF`` neu (+7), Wolken als Stufe (+2) --
#: 55 -> 64 Zeichen.
#: Issue #2792 S1c-4b (E1, AC-19 e): Wind 20 liegt unter Gelb der Ampel
#: „allgemein" (30) -> ``W-`` statt ``W20@4`` (61 Zeichen).
#: #3174: Kopf ohne Doppelpunkt (``E1 ``) -> 60 Zeichen.
#: #2799 S7a2: Sonnenstunden folgen der Ampel, 16 h liegen nicht unter Gelb
#: (allgemein gelb < 3 h) -> ``SU-`` statt ``SU16`` (59 Zeichen).
#: #3816: Bewoelkung als Zahl ``CT70@4`` statt Stufe ``CT:SCT@4`` (57 Zeichen).
GOLDEN_SMS_NACH_S6 = "E1 TF-3@6 W- R2.0@4 PR60%@4 G45@4 TH:M@4 TH+:- CT70@4 SU-"


def test_ac9_golden_sms_text_und_laenge_nach_s6(monkeypatch):
    """AC-9: die Golden-SMS ``E1: W20@4 R2.0@4 PR60%@4 G45@4 TH:M@4 TH+:- CT70@4
    SU16`` (55 Zeichen) wird durch Einfach-Stufe und ``TF`` zu
    ``E1: TF-3@6 W20@4 R2.0@4 PR60%@4 G45@4 TH:M@4 TH+:- CT:SCT@4 SU16`` --
    64 Zeichen, in SMS, Premium-SMS und Telegram-Kurzform. HANDGESCHRIEBENE
    Soll-Werte (nicht aus dem aktuellen Output eingefroren). Die unveraenderten
    Goldens tragen ``cloud_total`` mit ``use_friendly_format: true``."""
    assert len(GOLDEN_SMS_NACH_S6) == 57
    # #3237: die Kanal-Listen der Goldens wirken nur als Tabelle "Was steht wo".
    from tests.helpers.tabelle_aus_wunsch import trip_wunsch_als_tabelle
    from tests.tdd._einstellung_auslieferung_fixtures import golden_dict

    mit_b, _ = render_trip_dict(monkeypatch, trip_wunsch_als_tabelle(golden_dict("golden_b")),
                                name="golden_b")
    mit_a, _ = render_trip_dict(monkeypatch, trip_wunsch_als_tabelle(golden_dict("golden_a")),
                                name="golden_a")
    kurz = kurzform_als_sms(  # #3706: mehrzeilig, normalisiert == SMS
        [s for s in mit_a.sendungen("telegram") if s["parse_mode"] is None][0]["body"])
    for kanal, text in (
        ("sms", mit_b.sendungen("sms")[0]["body"]),
        ("premium_sms", mit_b.sendungen("premium_sms")[0]["body"]),
        ("telegram_kurzform", kurz),
    ):
        assert text == GOLDEN_SMS_NACH_S6, (
            f"AC-9 ({kanal}): erwartet {GOLDEN_SMS_NACH_S6!r} (57 Zeichen), "
            f"erhalten {text!r} ({len(text)} Zeichen)"
        )


@pytest.mark.parametrize("standard", ["raw", "einfach"])
def test_ac9_gsm7_und_laenge_jede_roh_einfach_kombination(monkeypatch, standard):
    """AC-9: jede Roh/Einfach-Kombination der Golden-Layouts besteht GSM-7 (kein
    Emoji, keine Umlaute im Token) und bleibt <= 160 Zeichen -- in allen drei
    SMS-artigen Kanaelen. Vakuum-Schutz: in der Einfach-Variante steht die
    Bewoelkung als Zahl ``CT70@4`` im Text (#3816, keine Stufe)."""
    for kanal, text in sms_texte(monkeypatch, standard=standard).items():
        assert_gsm7_clean(text, f"{kanal} ({standard})")
        assert len(text) <= 160, f"AC-9 ({kanal}, {standard}): {len(text)} Zeichen"
        if standard == "einfach":
            # #2799 S7a2: CL 40 % liegt unter Gelb (Null-Form), CT 70 % traegt die Zahl
            assert "CT70@4" in tokens_von(text) and "CL-" in text and "CT:" not in text, (
                f"AC-9 ({kanal}): die Einfach-Variante traegt die Wolke nicht als Zahl "
                f"(Vakuum): {text!r}"
            )


# ═══════════════════════════ AC-11: Vorschau ════════════════════════════════


def test_ac11_vorschau_und_versand_tragen_dieselben_wolken_token(monkeypatch):
    """AC-11, Stand #3816: Editor-Vorschau (``validator_render_service.
    build_sms_fidelity_specs``) und echter Versand rendern denselben Trip -- die
    Wolken-Token sind zeichengleich und stehen als Zahl. Gespeicherte Formate
    (CT/CM Einfach, CL/CH Roh) wirken im Versand nicht; die Vorschau kennt keine
    Formwahl. Dieselbe Prognose fuer beide Wege (Produzent
    ``_segments_to_normalized_forecast`` ueber die Fixture-Segmente)."""
    from output.renderers.sms_trip import _segments_to_normalized_forecast
    from output.tokens.builder import build_token_line
    from output.tokens.render import render_line
    from services.validator_render_service import build_sms_fidelity_specs

    modi = {"cloud_total": "einfach", "cloud_low": "raw", "cloud_mid": "einfach",
            "cloud_high": "raw"}
    real = sms_texte(monkeypatch, modi)["sms"]
    forecast = _segments_to_normalized_forecast(
        [segment()], tz=TZ, night_weather=night_weather(),
    )
    ids = list(variante("golden_b")["display_config"]["channel_layouts"]["sms"])
    aktive = [m["metric_id"] for m in ids if m.get("enabled")]
    specs = build_sms_fidelity_specs(aktive)
    vorschau = render_line(
        build_token_line(forecast, specs, report_type="evening", stage_name="E1", ampel=AMPEL_ALLGEMEIN), 160,
    )
    for sym in ("CT", "CL", "CM", "CH"):
        assert token(vorschau, sym) == token(real, sym) and token(real, sym) is not None, (
            f"AC-11: {sym} weicht ab -- Vorschau {token(vorschau, sym)!r} vs Versand "
            f"{token(real, sym)!r}.\nVorschau: {vorschau!r}\nVersand:  {real!r}"
        )
    for sym, pct in (("CT", 70), ("CM", 30), ("CH", 20)):
        assert token(real, sym) == f"{sym}{pct}@4", f"AC-11: {sym} -- Versand ohne Zahl: {real!r}"
    # #2799 S7a2: tiefe Wolken 40 % unter Gelb (allgemein 50) -> Null-Form in beiden Wegen
    assert token(real, "CL") == "CL-", real
