"""TDD RED -- Mengenerhalt ueber die GERENDERTE Ausgabe (#1405 Scheibe S3).

SPEC: docs/specs/modules/feat_1405_s3_mengenerhalt.md (AC-1 .. AC-28)

Leitfrage (CLAUDE.md "Mutations-Gegenprobe"): Ist die Zusicherung dort geprueft,
wo sie WIRKT -- im Text, den der Empfaenger bekommt -- und nicht nur dort, wo der
Code steht? Jeder Test liest deshalb den GERENDERTEN Text (Mail-HTML/-Klartext,
Telegram, SMS, Premium-SMS-Sink) bzw. fuer die Trip-Tabelle die Entscheidung, die
die Spalten der Mail bestimmt. Kein Mock-Theater; Fakes nur an den Aussengrenzen
(Senken ``mail_sink``/``sms_sink``/``telegram_sink``/``premium_sms_sink``).

Festgelegte (noch nicht existierende) Schnittstelle der Spec, gegen die RED
geschrieben wird:
- ``compare_metric_ids.resolve_enabled_metrics_report(active)`` ->
  ``(resolved | None, unresolved: tuple[str, ...])``
- ``CompareRenderOptions.unresolved_by_channel: dict[str, int]``
- ``channel_layout.selection_gap_notice(count, *, scope)``  (scope ``"ort"`` /
  ``"vergleich"``)
- Schluesselwortparameter ``unresolved_count: int = 0`` an
  ``render_compare_sms`` (Spec Punkt 3) -- aus Gruenden der Gleichfoermigkeit
  derselbe Name an ``render_compare_telegram``, ``render_comparison_text``,
  ``render_compare_email`` und ``render_compare_html``.

RED heute (Fund): AC-1, -2, -4, -6, -10, -12, -13, -14(Teil), -15, -18, -19, -24, -25.
Heute GRUEN (Bestandsschutz, Rueckdreh-Gegenprobe in der Mutation AC-27):
AC-3, -5, -7, -8(ohne Unmappbares), -9, -11, -16, -17, -20 .. -23.
"""
from __future__ import annotations
from tests.helpers.ampel_allgemein import AMPEL_ALLGEMEIN, PRESET_ALLGEMEIN

import re

from tests.tdd.test_compare_render_options_resolver import _make_comparison_result

# Pfadregel #1409: alle Pruefling-Importe laufen ueber den Paketpfad ``src`` des
# Worktrees (conftest/pyproject), nie ueber einen festen Hauptrepo-Pfad.

#: Eine Renderer-Kennung ohne Zeilendefinition (Katalog kennt sie nicht).
OHNE_ZEILE = "zzz_ohne_zeile"

# #2792 S1c-4b: Preset mit Vorlage ≠ „allgemein", damit der Prüfinhalt nach dem
# Umschalten nicht nur die Vorgabe-Ampel sieht.
SKITOUREN_PRESET = {"display_config": {"ampel": {"template": "skitouren"}}}
#: Gueltige Groesse, die in der Test-Fixture an KEINEM Ort einen Wert hat
#: (``_make_comparison_result`` fuellt snow_depth_cm nicht).
OHNE_WERT = "snow_depth_cm"

ORTE = ["Alpha", "Beta", "Gamma"]


def _result():
    return _make_comparison_result(ORTE)


# ---------------------------------------------------------------------------
# Auswertungs-Helfer (Nutzersicht: was steht im Text)
# ---------------------------------------------------------------------------

_HINWEIS_VERGLEICH = re.compile(r"\+(\d+) gewählte Wettergrößen ohne Wert in der Übersicht")
_HINWEIS_ORT = re.compile(r"\+(\d+) gewählte Wettergrößen ohne Wert an diesem Ort")


def _zahlen(muster: re.Pattern, text: str) -> list[int]:
    return [int(m) for m in muster.findall(text)]


def _sms_orte(sms: str) -> list[str]:
    """Ortsteile der SMS ``O1 ... O2 ... O3 ...`` (#3172, PO 2026-11-19: kein
    Kopf, keine Ortsnamen, Orte durch ein Leerzeichen getrennt)."""
    from tests.helpers.orte_sms import orte_teile

    return orte_teile(sms)


def _fragezaehler(teil: str) -> int | None:
    """Der fruehere Zaehler ``?N`` (#1405 S3) -- seit #3172 (ADR-0125) abgeloest:
    eine Groesse ohne Wert traegt ``?`` am eigenen Token, eine unmappbare
    Auswahl erzeugt kein Zeichen. Bleibt als Abwesenheits-Pruefung."""
    m = re.search(r"(?:^|\s)\?(\d+)(?=\s|$)", teil)
    return int(m.group(1)) if m else None


#: #3172: Renderer-Kennung -> Kuerzel der Token-Zeile (von Hand, sms_format.md).
_KUERZEL = {"temp_max": "D", "wind_max": "W", "cloud_avg": "CT", "sunny_hours": "SU",
            "precip_sum": "R", "pop_max": "PR", "uv_max": "UV", "temp_min": "L",
            "gust_max": "G", OHNE_WERT: "SD"}


def _token(teil: str) -> list[str]:
    """Token eines Ortsteils ``O1 D20 W-`` (ohne ``O{n}``)."""
    return teil.split(" ")[1:]


def _kuerzel_folge(teil: str) -> list[str]:
    return [re.match(r"[A-Z]+", t).group(0) for t in _token(teil)]


def _soll_folge(gewaehlt: list[str]) -> list[str]:
    """Erwartete Kuerzel-Folge; Tiefst- und Hoechstwert stehen als EIN Bereich
    unter ``D`` (``D10/20``, sms_format.md §3)."""
    folge = [_KUERZEL[m] for m in gewaehlt]
    if "D" in folge and "L" in folge:
        folge.remove("L")
    return folge


def _soll_sms(gewaehlt: list[str]) -> list[str]:
    """Erwartete Kuerzel-Folge der Orte-SMS: Wintersport ohne Wert (hier
    ``SD``, ``OHNE_WERT``) entfaellt wie im Trip (``builder._wintersport``,
    #3172 Koordinator 2026-11-19); jede andere Groesse ohne Wert stuende als ``?``."""
    return [k for k in _soll_folge(gewaehlt) if k != "SD"]


def _telegram_ortsbloecke(nachrichten: list[str]) -> dict[str, list[str]]:
    """{Ort: Zeilen seiner Nachricht} (ADR-0134, #3710: Kopf + je Ort eine
    HTML-Nachricht, als Klartext gelesen)."""
    from tests.helpers.orte_telegram_text import orte_telegram_text, ortsbloecke

    return ortsbloecke(orte_telegram_text(nachrichten))


def _ohne_wert_zahl(zeilen: list[str]) -> int:
    """Gewaehlte Groessen ohne Wert an einem Ort (ADR-0134): namentlich in
    "ohne Wert: a, b" plus unmappbare Auswahl im Zaehler "+N gewaehlte ..."."""
    benannt = sum(len(z.removeprefix("ohne Wert: ").split(", "))
                  for z in zeilen if z.startswith("ohne Wert: "))
    return benannt + sum(_zahlen(_HINWEIS_ORT, " ".join(zeilen)))


# ===========================================================================
# A. Ortsvergleich -- E-Mail (HTML und Klartext)
# ===========================================================================


def test_ac1_html_hinweis_fuer_groesse_ohne_zeilendefinition():
    from output.renderers.email.compare_html import render_compare_html

    html = render_compare_html(_result(), enabled_metrics=["temp_max", OHNE_ZEILE, "wind_max"], preset=PRESET_ALLGEMEIN)

    assert _zahlen(_HINWEIS_VERGLEICH, html) == [1], (
        "Unter der Uebersichtstabelle muss stehen, wie viele gewaehlte Groessen "
        f"nicht gezeigt werden konnten (+1). Gefunden: {_zahlen(_HINWEIS_VERGLEICH, html)}"
    )
    # Die uebrigen Groessen behalten ihre Zeile in der gewaehlten Reihenfolge.
    assert html.index("Temperatur") < html.index("Wind")


def test_ac2_html_unmappbarer_schluessel_zaehlt_in_der_hinweiszahl():
    from output.renderers.email.compare_html import render_compare_html

    html = render_compare_html(
        _result(), enabled_metrics=["temp_max", "wind_max"], unresolved_count=1, preset=PRESET_ALLGEMEIN,
    )
    assert _zahlen(_HINWEIS_VERGLEICH, html) == [1]

    html2 = render_compare_html(
        _result(), enabled_metrics=["temp_max", OHNE_ZEILE], unresolved_count=2, preset=PRESET_ALLGEMEIN,
    )
    assert _zahlen(_HINWEIS_VERGLEICH, html2) == [3], (
        "Zahl = nicht darstellbare Groessen INSGESAMT (ohne Zeile + unmappbar)"
    )


def test_ac3_html_ohne_luecke_kein_hinweis_und_zeilen_unveraendert():
    from output.renderers.email.compare_html import render_compare_html

    html = render_compare_html(_result(), enabled_metrics=["temp_max", "wind_max"], preset=PRESET_ALLGEMEIN)
    assert "ohne Wert in der Übersicht" not in html
    assert "ohne Wert" not in html.replace("ohne Wert an", "")
    assert html.index("Temperatur") < html.index("Wind")


def test_ac4_klartext_hat_denselben_hinweis_mit_derselben_zahl():
    from output.renderers.comparison import render_comparison_text

    text = render_comparison_text(
        _result(), enabled_metrics=["temp_max", OHNE_ZEILE], unresolved_count=1, preset=SKITOUREN_PRESET,
    )
    assert _zahlen(_HINWEIS_VERGLEICH, text) == [2]


def test_ac4_mail_beide_fassungen_tragen_dieselbe_zahl():
    from output.renderers.comparison import render_compare_email

    html, text = render_compare_email(
        _result(), enabled_metrics=["temp_max", OHNE_ZEILE], unresolved_count=1, preset=PRESET_ALLGEMEIN,
    )
    assert _zahlen(_HINWEIS_VERGLEICH, html) == _zahlen(_HINWEIS_VERGLEICH, text) == [2]


def test_ac5_klartext_ohne_luecke_kein_hinweis():
    from output.renderers.comparison import render_comparison_text

    text = render_comparison_text(_result(), enabled_metrics=["temp_max", "wind_max"], preset=SKITOUREN_PRESET)
    assert "ohne Wert" not in text


# ===========================================================================
# B. Ortsvergleich -- Telegram
# ===========================================================================


def test_ac6_telegram_zaehlt_wertlose_groesse_und_unmappbaren_schluessel():
    from output.renderers.comparison import render_compare_telegram

    text = render_compare_telegram(
        _result(), enabled_metrics=["temp_max", "wind_max", OHNE_WERT],
        preset_name="P", unresolved_count=1,
    )
    bloecke = _telegram_ortsbloecke(text)
    assert set(bloecke) == set(ORTE)
    for ort, zeilen in bloecke.items():
        # ADR-0134: die Groesse ohne Wert steht namentlich ("ohne Wert: ..."),
        # der unmappbare Schluessel im Zaehler -- zusammen 2.
        assert _ohne_wert_zahl(zeilen) == 2, (
            f"{ort}: die Groesse ohne Wert UND der unmappbare Schluessel muessen "
            f"gezaehlt sein (2), gefunden {_ohne_wert_zahl(zeilen)}: {zeilen}"
        )


def test_ac7_telegram_ohne_luecke_kein_ohne_wert_hinweis():
    from output.renderers.comparison import render_compare_telegram

    text = render_compare_telegram(
        _result(), enabled_metrics=["temp_max", "wind_max"], preset_name="P",
    )
    assert "ohne Wert" not in text


def test_ac8_telegram_mengenerhalt_je_ort():
    from output.renderers.comparison import render_compare_telegram

    gewaehlt = ["temp_max", "wind_max", "cloud_avg", OHNE_WERT]
    text = render_compare_telegram(
        _result(), enabled_metrics=gewaehlt, preset_name="P", unresolved_count=1,
    )
    from tests.helpers.orte_telegram_text import werte_gruppen

    for ort, zeilen in _telegram_ortsbloecke(text).items():
        # ADR-0134: je Zeile ein Wert (sichtbar + aufklappbar "Weitere Werte").
        zellen = [c for g in werte_gruppen(zeilen) for c in g]
        ohne_wert = _ohne_wert_zahl(zeilen)
        platz = sum(int(n) for n in re.findall(r"\+(\d+) weitere", " ".join(zeilen)))
        assert len(zellen) + platz + ohne_wert == len(gewaehlt) + 1, (
            f"{ort}: sichtbar {len(zellen)} + Platzmangel {platz} + ohne Wert "
            f"{ohne_wert} != gewaehlt {len(gewaehlt)} + unmappbar 1"
        )


def test_ac9_kurzform_telegram_traegt_den_sms_text_mit_zaehler(tmp_path, monkeypatch):
    """Kurzform = ``_telegram_text = _sms_text`` -- im Versand gemessen (siehe AC-13).
    #3172 (ADR-0125): die unmappbare Auswahl erzeugt in der SMS kein Zeichen."""
    text, kanaele = _versand_mit_unmappbarem(tmp_path, monkeypatch, stil="kurzform")
    # ADR-0134 (#3710): Kurzform = EINE Nachricht mit dem SMS-Text.
    # #3758: mehrzeilig (ein Token je Zeile), normalisiert Zeichen fuer Zeichen die SMS.
    from tests.helpers.kurzform_zeilen import kurzform_als_sms

    assert len(kanaele["telegram"]) == 1, kanaele["telegram"]
    tg = kurzform_als_sms(kanaele["telegram"][0])
    assert tg == kanaele["sms"], "Kurzform muss den SMS-Text senden"
    erster = _sms_orte(tg)[0]
    assert _fragezaehler(erster) is None and _token(erster), erster


# ===========================================================================
# C. Ortsvergleich -- SMS und Premium-SMS
# ===========================================================================


def test_ac10_sms_zaehler_nur_an_orten_mit_luecke():
    from output.renderers.comparison import render_compare_sms

    sms = render_compare_sms(_result(), enabled_metrics=["temp_max", "wind_max", OHNE_WERT])
    teile = _sms_orte(sms)
    assert len(teile) == 3
    for teil in teile:
        # #3172: Wintersport ohne Wert entfaellt wie im Trip (kein ``SD?``).
        assert _kuerzel_folge(teil) == ["D", "W"], f"SD ohne Wert im Ortsteil: {teil!r}"
        assert _fragezaehler(teil) is None, f"abgeloester Zaehler ?N: {teil!r}"


def test_ac11_sms_normalfall_ist_zeichen_fuer_zeichen_unveraendert():
    from output.renderers.comparison import render_compare_sms

    sms = render_compare_sms(_result(), enabled_metrics=["temp_max", "wind_max"])
    # #3172 (ADR-0125): Token-Zeile der Trip-SMS.
    assert sms == (
        "O1 D20 W- O2 D21 W- O3 D22 W-"
    ), "Normalfall darf sich nicht veraendern (kein ?, kein zusaetzliches Leerzeichen)"
    assert "?" not in sms


def test_ac12_sms_sichtbar_plus_verdraengt_plus_fehlend_ergibt_gewaehlt():
    from output.renderers.comparison import render_compare_sms

    gewaehlt = ["temp_max", "wind_max", "cloud_avg", "sunny_hours", OHNE_WERT]
    sms = render_compare_sms(_result(), enabled_metrics=gewaehlt)
    for teil in _sms_orte(sms):
        # #3172 (ADR-0125): jede gewaehlte Groesse steht als Token (mit Wert,
        # ``-`` oder ``?``) -- verdraengt wird nur vom Listenende, ohne Zaehler;
        # Wintersport ohne Wert entfaellt wie im Trip.
        ist = _kuerzel_folge(teil)
        assert ist == _soll_sms(gewaehlt)[:len(ist)], f"{teil!r}: Luecke in der Mitte"
        assert len(ist) == len(_soll_sms(gewaehlt)), f"{teil!r}: alles passt, nichts darf fehlen"
        assert "SD" not in ist, f"SD ohne Wert: {teil!r}"


def test_ac13_premium_sms_bekommt_denselben_text_wie_sms_inklusive_zaehler(tmp_path, monkeypatch):
    _text, kanaele = _versand_mit_unmappbarem(tmp_path, monkeypatch)
    assert kanaele["premium_sms"] == kanaele["sms"], "kein Kanal darf eine aeltere Fassung bekommen"
    for teil in _sms_orte(kanaele["premium_sms"]):
        # #3172 (ADR-0125): unmappbare Auswahl -> kein Zeichen in der SMS.
        assert _fragezaehler(teil) is None and _token(teil), f"Premium-SMS: {teil!r}"


def test_ac14_sms_laenge_gsm7_und_zaehler_wird_nie_verdraengt():
    from output.renderers.comparison import render_compare_sms

    viele = ["temp_max", "wind_max", "cloud_avg", "sunny_hours", "precip_sum",
             "pop_max", "uv_max", "temp_min", "gust_max", OHNE_WERT]
    sms = render_compare_sms(_result(), enabled_metrics=viele)
    from output.renderers.comparison import ORTE_SMS_MAX_ZEICHEN

    assert len(sms) <= ORTE_SMS_MAX_ZEICHEN == 160  # #3172: wie die Trip-SMS
    assert all(ord(c) < 128 for c in sms), f"nicht-GSM-7-sicher: {sms!r}"
    for teil in _sms_orte(sms):
        if teil.endswith("n/a") or re.search(r"\+\d+ Orte", teil):
            continue
        # #3172 (ADR-0125): gekuerzt wird nur vom Listenende, ohne Zaehler.
        ist = _kuerzel_folge(teil)
        assert ist and ist == _soll_sms(viele)[:len(ist)], f"nicht vom Ende gekuerzt: {teil!r}"
        assert _fragezaehler(teil) is None, teil


def test_ac14_zaehler_ist_fester_teil_des_budgets():
    """Adversary F001: jede Ortsnamen-Laenge bleibt im Budget, ohne den Ort an
    die Notkuerzung zu verlieren. Die Ortsnamen-Laenge wird durchgefahren,
    damit jede Restluecke im Budget einmal knapp ist (ein fester Name traefe
    die kritische Laenge nur zufaellig). #3172 (ADR-0125): kein Zaehler
    ``?N`` mehr -- Wintersport ohne Wert entfaellt wie im Trip, gekuerzt wird
    vom Listenende."""
    from output.renderers.comparison import render_compare_sms

    gewaehlt = ["temp_max", "wind_max", "cloud_avg", "sunny_hours", "precip_sum",
                "pop_max", "uv_max", OHNE_WERT]
    for laenge in range(20, 130):
        name = "N" * laenge
        sms = render_compare_sms(_make_comparison_result([name]), enabled_metrics=gewaehlt)
        assert len(sms) <= 160, sms  # #3172: wie die Trip-SMS
        teile = _sms_orte(sms)
        assert len(teile) == 1 and teile[0].startswith("O1 ") and name not in sms, (
            f"Ort fiel der Notkuerzung zum Opfer (Name {laenge}): {sms!r}"
        )
        teil = teile[0]
        assert _fragezaehler(teil) is None, f"abgeloester Zaehler (Name {laenge}): {teil!r}"
        ist = _kuerzel_folge(teil)
        assert ist and ist == _soll_sms(gewaehlt)[:len(ist)], teil


def test_ac12_reihenfolge_platzmangel_vor_fehlend_exakt():
    """Adversary F005: Wire-Vertrag sms_format.md §5b, Zeichen fuer Zeichen.
    #3172 (ADR-0125): die Zaehler ``+N``/``?N`` sind abgeloest; Wintersport
    ohne Wert (``SD``) entfaellt wie im Trip (kein ``SD?``)."""
    from output.renderers.comparison import render_compare_sms

    # #3122 B5: bei einem Ort steht der Name im Kopf und nur einmal in der SMS;
    # 101 statt 90 Zeichen lassen den Werten dasselbe Budget wie zuvor.
    name = "N" * 101
    gewaehlt = ["temp_max", "wind_max", "cloud_avg", "sunny_hours", "precip_sum",
                "pop_max", "uv_max", OHNE_WERT]
    sms = render_compare_sms(_make_comparison_result([name]), enabled_metrics=gewaehlt)
    # #2799 S7a2: Bewoelkung (30 %) und Sonnenstunden (5 h) liegen unter Gelb
    # der Ampel -> Null-Form ``CT-``/``SU-`` (vorher ``CT30@11``/``SU5``).
    assert sms == "O1 D20 W- CT- SU- R- PR- UV4@11", sms


def _sms_ueber_echten_eingang(display_config: dict):
    from output.renderers.comparison import render_compare_sms
    from services.report_config_resolver import resolve_compare_render_options

    opts = resolve_compare_render_options({"id": "p-kanal", "display_config": display_config})
    sms = render_compare_sms(
        _result(), enabled_metrics=opts.enabled_metrics_by_channel["sms"],
        unresolved_count=opts.unresolved_by_channel.get("sms", 0),
    )
    return opts, sms


def test_ac15_kanal_und_grundauswahl_mit_demselben_unmappbaren_zaehlen_einmal():
    """Adversary F004a: derselbe unmappbare Schluessel in Grundauswahl UND
    Kanal-Auswahl ist EINE Luecke, nicht zwei."""
    opts, sms = _sms_ueber_echten_eingang({
        "active_metrics": ["temp_max_c", "wind_max_kmh", "gibt_es_nicht_xyz"],
        "channel_active_metrics": {"sms": ["temp_max_c", "gibt_es_nicht_xyz"]},
    })
    assert opts.unresolved_by_channel == {"email": 1, "telegram": 1, "sms": 1}
    # #3172 (ADR-0125): die unmappbare Auswahl erzeugt in der SMS kein Zeichen.
    assert [_fragezaehler(t) for t in _sms_orte(sms)] == [None, None, None], sms


# #3237: ``test_ac15_nur_kanal_eigener_unmappbarer_zaehlt_nur_in_diesem_kanal``
# ist entfallen -- eine kanal-eigene Auswahl mit unbekanntem Schluessel gab es
# nur im Altfeld ``channel_active_metrics``. Die Tabelle "Was steht wo" traegt
# nur Katalog-Metriken (unbekannte Zeilen wirken nicht); der Zaehler kommt
# allein aus der Grundauswahl (``test_ac18``).


def test_ac15_unmappbarer_schluessel_erhoeht_den_zaehler_an_jedem_ort():
    from output.renderers.comparison import render_compare_sms

    sms = render_compare_sms(
        _result(), enabled_metrics=["temp_max", "wind_max"], unresolved_count=1,
    )
    # #3172 (ADR-0125): ``unresolved_count`` erzeugt in der SMS kein Zeichen.
    zaehler = [_fragezaehler(t) for t in _sms_orte(sms)]
    assert zaehler == [None, None, None], zaehler
    assert sms == "O1 D20 W- O2 D21 W- O3 D22 W-", sms


# ===========================================================================
# D. Abgrenzungen
# ===========================================================================


def test_ac16_nicht_waehlbare_groesse_taucht_in_keinem_kanal_auf(caplog):
    from output.renderers.compare_metric_ids import resolve_enabled_metrics_report

    resolved, unresolved = resolve_enabled_metrics_report(["temp_max_c", "confidence_pct"])
    assert resolved == ["temp_max"]
    assert unresolved == (), "confidence_pct (selectable=False) darf nie gezaehlt werden (#710)"


def test_ac16_report_trennt_unmappbar_von_nicht_waehlbar():
    from output.renderers.compare_metric_ids import resolve_enabled_metrics_report

    resolved, unresolved = resolve_enabled_metrics_report(
        ["temp_max_c", "confidence_pct", "gibt_es_nicht_xyz"],
    )
    assert resolved == ["temp_max"]
    assert unresolved == ("gibt_es_nicht_xyz",)


def test_ac16_namensform_einer_waehlbaren_groesse_bleibt_meldepflichtig():
    """``t2m_c`` traegt die nicht waehlbare ``temperature_cold`` UND die waehlbare
    ``temperature`` -- ohne Compare-Zuordnung ist es eine echte Luecke (Art a),
    keine still verschluckte nicht-waehlbare Groesse (Art b)."""
    from services.report_config_resolver import resolve_compare_render_options

    opts = resolve_compare_render_options(
        {"id": "p-t2m", "display_config": {"active_metrics": ["temp_max_c", "t2m_c"]}},
    )
    assert opts.unresolved_by_channel == {"email": 1, "telegram": 1, "sms": 1}


def test_ac17_kanal_abgewaehlte_groesse_ist_keine_luecke():
    from services.report_config_resolver import resolve_compare_render_options

    # #3237: die SMS-Abwahl steht in der Tabelle "Was steht wo" (frueher
    # ``channel_active_metrics``).
    preset = {"id": "p17", "display_config": {
        "active_metrics": ["temp_max_c", "wind_max_kmh"],
        "placements": {"version": 1, "rows": [
            {"metric_id": "temperature"},
            {"metric_id": "wind", "places": {"sms": False}},
        ]},
    }}
    opts = resolve_compare_render_options(preset)
    assert opts.enabled_metrics_by_channel["sms"] == ["temp_max"]
    assert opts.unresolved_by_channel.get("sms", 0) == 0
    assert opts.unresolved_by_channel.get("email", 0) == 0


def test_ac18_vorschau_und_versand_tragen_denselben_zaehler(tmp_path, monkeypatch):
    """Beide Aufrufseiten lesen ``opts.unresolved_by_channel`` -- die Zahl muss je
    Kanal aus der EINEN Aufloesung stammen (Versand wird gemessen, Vorschau ueber
    den Quelltext-freien Beleg: dieselbe Optionsinstanz liefert die Zahlen)."""
    from services.report_config_resolver import resolve_compare_render_options

    opts = resolve_compare_render_options(_preset_mit_unmappbarem())
    assert opts.unresolved_by_channel == {"email": 1, "telegram": 1, "sms": 1}
    _text, kanaele = _versand_mit_unmappbarem(tmp_path, monkeypatch)
    # #3172 (ADR-0125): die SMS traegt den Zaehler nicht mehr (kein Zeichen).
    assert _fragezaehler(_sms_orte(kanaele["sms"])[0]) is None, kanaele["sms"]


def test_ac3_warn_in_der_auswahl_ist_keine_luecke():
    """Adversary F003: die Warn-Zeile ist immer sichtbar -- ``warn`` in der
    Auswahl darf weder im HTML noch im Klartext als fehlend gezaehlt werden."""
    from output.renderers.comparison import render_compare_email

    html, text = render_compare_email(_result(), enabled_metrics=["warn", "temp_max"], preset=PRESET_ALLGEMEIN)
    assert "ohne Wert in der Übersicht" not in html
    assert "ohne Wert in der Übersicht" not in text


def _vorschau(uid: str, preset_id: str) -> tuple[dict, str]:
    from services.compare_preview_service import ComparePreviewService
    from tests.tdd._compare_kette_fixtures import TARGET_DATE

    svc = ComparePreviewService()
    kanaele = svc.render_all_channels(preset_id, user_id=uid, target_date=TARGET_DATE)
    ctx = svc._prepare(preset_id, user_id=uid, target_date=TARGET_DATE)
    _html, plain = svc._render_email(ctx)
    return kanaele, plain


def test_ac18_wirkort_mail_und_telegram_versand_gleich_vorschau(tmp_path, monkeypatch):
    """Adversary F002: unmappbarer Schluessel in ``active_metrics`` -> der
    ZUGESTELLTE Mail-Text (HTML + Klartext, am Transport-Aufzeichner) und das
    zugestellte Telegram (rich) tragen die Zahl; die Vorschau zeigt dieselbe."""
    from tests.helpers.transport_mitschrift import aufzeichner_installieren

    mit = aufzeichner_installieren(monkeypatch)
    uid, preset_id = _versand_mit_unmappbarem(tmp_path, monkeypatch, ohne_senken=True)
    mail = mit.sendungen("email")[0]
    # ADR-0134 (#3710): Kopf + je Ort eine Nachricht -- alle gelesen.
    telegram = "\n\n".join(x["body"] for x in mit.sendungen("telegram"))
    assert _zahlen(_HINWEIS_VERGLEICH, mail["body"]) == [1], "HTML-Versand ohne Hinweis"
    assert _zahlen(_HINWEIS_VERGLEICH, mail["plain_text_body"]) == [1], "Klartext-Versand ohne Hinweis"
    assert _zahlen(_HINWEIS_ORT, telegram) == [1, 1], f"Telegram-Versand: {telegram!r}"

    vorschau, plain = _vorschau(uid, preset_id)
    assert _zahlen(_HINWEIS_VERGLEICH, vorschau["email_html"]) == [1], "HTML-Vorschau luegt"
    assert _zahlen(_HINWEIS_VERGLEICH, plain) == [1], "Klartext-Vorschau luegt"
    assert _zahlen(_HINWEIS_ORT, vorschau["telegram"]) == [1, 1], "Telegram-Vorschau luegt"
    # #3172 (ADR-0125): die SMS traegt keinen Zaehler mehr -- Vorschau wie Versand.
    assert [_fragezaehler(t) for t in _sms_orte(vorschau["sms"])] == [None, None], vorschau["sms"]
    assert vorschau["sms"] == mit.sendungen("sms")[0]["body"], "SMS-Vorschau luegt"


def test_ac19_ein_baustein_ein_wortlaut():
    from output.renderers.channel_layout import selection_gap_notice

    assert selection_gap_notice(0, scope="ort") == ""
    assert selection_gap_notice(2, scope="ort") == "… +2 gewählte Wettergrößen ohne Wert an diesem Ort"
    assert selection_gap_notice(3, scope="vergleich") == (
        "… +3 gewählte Wettergrößen ohne Wert in der Übersicht"
    )


# ===========================================================================
# E. Trip -- Charakterisierung
# ===========================================================================


def _trip_segment_ohne(feld_punkt: str | None = None, feld_agg: str | None = None):
    from tests.helpers import trip_outlook_selection as h

    seg = h._segment_weather()
    if feld_punkt:
        for p in seg.timeseries.data:
            setattr(p, feld_punkt, None)
    if feld_agg:
        setattr(seg.aggregated, feld_agg, None)
    return seg


def test_ac20_trip_mail_behaelt_die_spalte_und_zeigt_strich_statt_zu_verschwinden():
    from output.renderers.trip_report import TripReportFormatter
    from tests.helpers import trip_outlook_selection as h

    seg = _trip_segment_ohne("wind10m_kmh")
    with h.utc_process_tz():
        report = TripReportFormatter().format_email(
            segments=[seg], trip_name="T", report_type="evening",
            display_config=h.display_config(), tz=h.TZ,
            multi_day_trend=h.outlook_rows(), stage_name="E3",
        )
    kopf = re.search(r"Zeit\s+Temp.*", report.email_plain).group(0)  # #3047 AC-17 (de)
    assert "Wind" in kopf, "Spalte Wind darf nicht verschwinden"
    zeile = [z for z in report.email_plain.splitlines() if re.match(r"\s+1[0-6]\s", z)][0]
    assert "–" in zeile, f"fehlender Wert muss als Strich erscheinen: {zeile!r}"
    assert "Wind" in report.email_html


def test_ac21_trip_telegram_zeigt_strich_fuer_groesse_ohne_wert():
    from output.renderers.trip_report import TripReportFormatter
    from tests.helpers import trip_outlook_selection as h

    seg = _trip_segment_ohne("wind10m_kmh", "wind_max_kmh")
    with h.utc_process_tz():
        report = TripReportFormatter().format_email(
            segments=[seg], trip_name="T", report_type="evening",
            display_config=h.display_config(), tz=h.TZ,
            multi_day_trend=h.outlook_rows(), stage_name="E3",
        )
    from tests.helpers.telegram_uebersicht import kurzuebersicht_text

    uebersicht = kurzuebersicht_text(report.telegram_bubbles)  # #3712: "Auf einen Blick"
    assert re.search(r"^W\s+–", uebersicht, re.M), (
        f"Zeile 'W' darf nicht verschwinden, sondern '–' tragen: {uebersicht!r}"
    )


def test_ac22_trip_sms_token_fehlt_nicht_sondern_traegt_null_oder_luecken_form():
    from output.renderers.sms_trip import SMSTripFormatter

    seg = _trip_segment_ohne("wind10m_kmh", "wind_max_kmh")
    sms = SMSTripFormatter().format_sms([seg], stage_name="E1", ampel=AMPEL_ALLGEMEIN)
    token = [t for t in sms.split() if t.startswith("W") and not t.startswith(("WD", "WC"))]
    assert token and token[0] in ("W-", "W?"), (
        f"Token W muss in Null- ('-') oder Lueckenform ('?') vorhanden sein: {sms!r}"
    )


def _dc_mit_horizonten(**horizonte):
    from tests.helpers import trip_outlook_selection as h

    dc = h.display_config(enabled_ids={"temperature", "wind"})
    for mc in dc.metrics:
        if mc.metric_id in horizonte:
            mc.horizons = horizonte[mc.metric_id]
    return dc


def test_ac23_abgewaehlter_horizont_ist_nutzerentscheidung_nicht_verlust():
    from app.metric_catalog import get_metric
    from output.renderers.email.html import _allowed_col_keys_for_horizon

    dc = _dc_mit_horizonten(
        wind={"today": True, "tomorrow": False, "day_after": True},
        temperature={"today": True, "tomorrow": True, "day_after": True},
    )
    wind = get_metric("wind").col_key
    temp = get_metric("temperature").col_key
    assert wind in _allowed_col_keys_for_horizon(dc, "today")
    morgen = _allowed_col_keys_for_horizon(dc, "tomorrow")
    assert wind not in morgen and temp in morgen


def test_ac24_alle_abgewaehlt_heisst_keine_wertespalten_nicht_alle():
    from output.renderers.email.html import _allowed_col_keys_for_horizon

    dc = _dc_mit_horizonten(
        wind={"today": False, "tomorrow": True, "day_after": True},
        temperature={"today": False, "tomorrow": True, "day_after": True},
    )
    erlaubt = _allowed_col_keys_for_horizon(dc, "today")
    assert erlaubt == set(), (
        "Alle aktivierten Groessen fuer 'today' abgewaehlt => KEINE Wertespalten "
        f"(leere Menge), nicht None='alle'. Ist: {erlaubt!r}"
    )


def test_ac24_trip_ohne_gespeicherte_metrik_konfiguration_zeigt_standardspalten():
    from output.renderers.email.html import _allowed_col_keys_for_horizon
    from tests.helpers import trip_outlook_selection as h

    dc = h.display_config(leere_grundauswahl=True)
    assert _allowed_col_keys_for_horizon(dc, "today") is None
    assert _allowed_col_keys_for_horizon(dc, None) is None


# ===========================================================================
# F. Mandantentrennung, Anti-Gaming, Doku
# ===========================================================================


def _preset_mit_unmappbarem() -> dict:
    return {"id": "p-luecke", "display_config": {
        "active_metrics": ["temp_max_c", "wind_max_kmh", "gibt_es_nicht_xyz"],
    }}


def test_ac25_zwei_aufloesungen_tragen_keinen_zustand_ueber():
    from services.report_config_resolver import resolve_compare_render_options

    erster = resolve_compare_render_options(_preset_mit_unmappbarem())
    zweiter = resolve_compare_render_options(
        {"id": "p-sauber", "display_config": {"active_metrics": ["temp_max_c"]}},
    )
    assert erster.unresolved_by_channel == {"email": 1, "telegram": 1, "sms": 1}
    assert zweiter.unresolved_by_channel.get("email", 0) == 0
    assert zweiter.unresolved_by_channel.get("sms", 0) == 0
    assert zweiter.unresolved_by_channel is not erster.unresolved_by_channel


def test_ac26_wire_vertrag_beschreibt_den_zaehler():  # doc-compliance-test
    from pathlib import Path

    doku = (Path(__file__).resolve().parents[1] / "docs/reference/sms_format.md").read_text()
    assert "| 2.37 |" in doku and "?N" in doku  # v2.36 ist durch #1737 belegt


# ---------------------------------------------------------------------------
# Versand-Messung (Wirkort): Preset mit unmappbarer Kennung durch die ECHTE
# Kette ``send_one_compare_preset`` -> NotificationService -> Senken.
# ---------------------------------------------------------------------------


def _premium_erreichbar_machen(uid: str) -> None:
    """Profil wie im Premium-SMS-Versandtest (#2275): bestaetigte Nummer und
    frisch gelernte Rueckadresse -- sonst sperrt der Kanal und Premium-SMS
    erreicht den Sink gar nicht."""
    import json
    from datetime import datetime, timezone

    from app.loader import get_data_dir

    pfad = get_data_dir(uid) / "user.json"
    profil = json.loads(pfad.read_text())
    nummer = profil.get("sms_to") or "+490000000000"
    profil.update({
        "sms_to": nummer, "sms_verified_number": nummer,
        "premium_sms_reply_to": "4915799912345",
        "premium_sms_reply_at": datetime.now(timezone.utc).isoformat(),
    })
    pfad.write_text(json.dumps(profil))


def _versand_mit_unmappbarem(tmp_path, monkeypatch, *, stil: str = "rich",
                             ohne_senken: bool = False):
    """``ohne_senken=True``: Versand laeuft bis zum (vorher installierten)
    Transport-Aufzeichner -- Rueckgabe ``(uid, preset_id)`` fuer die Vorschau."""
    from tests.tdd._compare_kette_fixtures import (
        TARGET_DATE, briefing_senden, engine_naht, fixture_dict, nutzer_anlegen,
        orte_anlegen, preset_ablegen, settings_fuer, transport_einrichten,
    )

    transport_einrichten(monkeypatch)
    engine_naht(monkeypatch)
    uid = nutzer_anlegen()
    _premium_erreichbar_machen(uid)
    roh = fixture_dict("basis")
    roh["id"] = "vgl-s3-luecke"
    roh["send_telegram"] = True
    roh["send_sms"] = True
    roh["send_premium_sms"] = True
    roh["alert_channels"] = ["email", "premium_sms"]  # sonst gilt das Flag als Alarm-Absicht
    roh["display_config"] = {
        **roh.get("display_config", {}),
        "active_metrics": [
            {"metric_id": "temperature", "aggregation": "max"},
            {"metric_id": "wind", "aggregation": "max"},
            {"metric_id": "gibt_es_nicht_xyz", "aggregation": "max"},
        ],
        "telegram_style": stil,
    }
    orte_anlegen(uid)
    preset_ablegen(uid, roh)

    if ohne_senken:
        briefing_senden(uid, roh["id"], settings_fuer(uid), target_date=TARGET_DATE)
        return uid, roh["id"]

    kanaele: dict[str, str] = {}
    briefing_senden(
        uid, roh["id"], settings_fuer(uid), target_date=TARGET_DATE,
        mail_sink=lambda **kw: kanaele.__setitem__("email", kw.get("body", "")),
        sms_sink=lambda t: kanaele.__setitem__("sms", t),
        telegram_sink=lambda t: kanaele.__setitem__("telegram", t),
        premium_sms_sink=lambda t: kanaele.__setitem__("premium_sms", t),
    )
    return kanaele.get("email", ""), kanaele
