"""TDD RED — #3260 Schritt 4, Scheibe 1 (#3814): Kürzel-Hilfe ohne „C“,
jedes Kürzel der Hilfe ist in einer SMS erzeugbar.

Spec: ``docs/specs/modules/feat_3260_s4a_oberflaeche_checkliste_kuerzel.md``
(AC-6, AC-7, AC-9). Kontext: ``docs/context/feat-3260-s4-oberflaeche.md``.

Test-Politik: kein ``Mock()``/``patch()``/``MagicMock``. Die Kürzel-Hilfe kommt
aus dem echten ``codes_text`` bzw. durch die echten Eingänge (Recorder am
Netzrand aus ``tests/tdd/_befehl_e2e_fixtures.py``); die SMS-Texte entstehen
über die echten Builder (``build_token_line`` + ``render_line`` für die
Trip-SMS, ``alert.render.render_sms`` für die Alarm-SMS).

Was „Kürzel" hier heißt: jedes Kopf-Token eines Eintrags in den Abschnitten
Wetter, Weitere und Warnungen der Hilfe (``CT/CL/CM/CH …`` -> CT, CL, CM, CH;
``Z:/MAX/M: …`` -> Z:, MAX, M:; ``VR:VT: …`` -> VR:, VT:). Nicht dazu gehören
der Abschnitt Format (Formatzeichen, keine Kürzel) und die Stufen-Buchstaben
L/M/H (laut ``hazard_symbols`` Werte, keine Kürzel).

Ausführung:
  uv run pytest tests/tdd/test_3260_s4a_oberflaeche.py -v
"""
from __future__ import annotations

import re

import pytest

from tests.helpers.ampel_allgemein import AMPEL_ALLGEMEIN
from tests.tdd._befehl_e2e_fixtures import (
    basis_settings,
    install_transport_fakes,
    lege_po_lage_nutzer_an,
    premium_seiten,
    premium_volltext,
    sende_email,
    sende_telegram_text,
    user_ids,
)

__all__ = ["user_ids"]  # pytest muss die importierte Fixture im Modul finden


# ═══════════════════════════════════════════════════════════════════════════
# Kürzel aus dem Hilfetext lesen (gerechnet, nicht abgetippt)
# ═══════════════════════════════════════════════════════════════════════════

def _abschnitte(text: str, lang: str) -> dict[str, str]:
    """Abschnitt-Inhalt je Katalog-Überschrift (wetter/weitere/warnungen).
    Zeilen werden zuvor zu einem Fließtext verbunden (Premium-Seiten brechen um)."""
    from i18n import t

    flach = re.sub(r"\s+", " ", text)
    koepfe = {k: t(f"inbound.kuerzel.{k}", lang) for k in ("wetter", "weitere", "warnungen")}
    marken = [(k, flach.find(f"{v}: ")) for k, v in koepfe.items()]
    assert all(pos >= 0 for _k, pos in marken), (
        f"Messaufbau: Abschnitte {koepfe} nicht im Hilfetext gefunden:\n{text}")
    ende = flach.find("Format: ")
    out: dict[str, str] = {}
    for k, pos in marken:
        start = pos + len(koepfe[k]) + 2
        folgende = [p for _k2, p in marken if p > pos] + ([ende] if ende > pos else [])
        stop = min(folgende) if folgende else len(flach)
        out[k] = flach[start:stop].strip().rstrip(".")
    return out


def _kopf_kuerzel(kopf: str) -> list[str]:
    """``CT/CL/CM/CH`` -> CT, CL, CM, CH; ``VR:VT:`` -> VR:, VT:; ``X?`` -> X?."""
    return re.findall(r"[A-Z0-9]+(?:\+|:|\?)?", kopf)


def kuerzel_der_hilfe(text: str, lang: str) -> set[str]:
    """Alle Kürzel, die die Hilfe erklärt (Wetter, Weitere, Warnungen ohne
    Stufen-Buchstaben)."""
    from output.tokens import hazard_symbols as hz

    stufen = set(hz.STUFE_BEDEUTUNG_DE) | set(hz.STUFE_BEDEUTUNG_EN)
    out: set[str] = set()
    for inhalt in _abschnitte(text, lang).values():
        for satz in inhalt.split(". "):
            for eintrag in satz.split(", "):
                kopf = eintrag.strip().split(" ", 1)[0]
                codes = _kopf_kuerzel(kopf)
                if codes and set(codes) <= stufen:
                    continue
                out.update(codes)
    return out


def _codes_text(lang: str) -> str:
    from services.trip_command_processor import codes_text
    return codes_text(en=(lang == "en"))


# ═══════════════════════════════════════════════════════════════════════════
# SMS-Korpus aus den echten Buildern
# ═══════════════════════════════════════════════════════════════════════════

_SMS_GRENZE = 160


def _h(v: float):
    from output.tokens.dto import HourlyValue
    return (HourlyValue(10, v), HourlyValue(14, v))


def _wetterlage_alles_auffaellig():
    """Ein Tag, an dem jede Wettergröße deutlich über (bzw. unter) der
    Standard-Ampel liegt, dazu ein Folgetag mit Gewitter."""
    from output.tokens.dto import DailyForecast

    heute = DailyForecast(
        temp_min_c=-5.0, temp_max_c=36.0, temp_min_hour=5, temp_max_hour=15,
        rain_hourly=_h(12.0), pop_hourly=_h(90.0), wind_hourly=_h(70.0),
        gust_hourly=_h(100.0), thunder_hourly=_h(3.0),
        snow_depth_cm=120.0, snow_new_24h_cm=40.0, snowfall_limit_m=1200.0,
        snowfall_limit_hourly=_h(1200.0),
        wind_chill_min_c=-15.0, wind_chill_max_c=38.0, wind_chill_min_hour=6,
        wind_chill_max_hour=15, night_temp_min_c=-8.0, night_wind_chill_min_c=-14.0,
        humidity_hourly=_h(99.0), dewpoint_hourly=_h(25.0), cape_hourly=_h(3000.0),
        uv_hourly=_h(11.0), cloud_total_hourly=_h(100.0), cloud_low_hourly=_h(100.0),
        cloud_mid_hourly=_h(100.0), cloud_high_hourly=_h(100.0),
        visibility_hourly=_h(50.0), freezing_level_hourly=_h(500.0),
        wind_chill_hourly=_h(-15.0), wind_direction_sector="SW",
        precip_type_dominant="S", sunshine_hours=12.0, pressure_avg_hpa=950.0,
        confidence_pct_min=20,
    )
    morgen = DailyForecast(thunder_hourly=_h(3.0))
    return heute, morgen


def _waehlbare_symbole() -> list[str]:
    from output.tokens.builder import FORECAST_THP, POSITIONAL
    syms = [s for s, k in POSITIONAL if k in ("forecast", "wintersport")]
    return syms + [FORECAST_THP]


def _trip_sms_je_symbol() -> list[str]:
    """Je wählbarem Builder-Symbol eine Trip-SMS (<= 160 Zeichen), in der nur
    dieses Symbol eingeschaltet ist — morgens und abends (N/FN nur abends)."""
    from output.tokens.builder import build_token_line
    from output.tokens.dto import MetricSpec, NormalizedForecast
    from output.tokens.render import render_line

    heute, morgen = _wetterlage_alles_auffaellig()
    fc = NormalizedForecast(days=(heute, morgen))
    alle = _waehlbare_symbole()
    out: list[str] = []
    for sym in alle:
        specs = [MetricSpec(symbol=s, enabled=(s == sym)) for s in alle]
        for rt in ("morning", "evening"):
            line = build_token_line(fc, specs, report_type=rt, stage_name="E1",
                                    ampel=AMPEL_ALLGEMEIN)
            out.append(render_line(line, _SMS_GRENZE))
    return out


def _trip_sms_warnblock() -> list[str]:
    """Trip-SMS ohne Wettergrößen, nur mit Warnblock: jede amtliche Gefahr,
    Météo-France-Vigilance, Waldbrand (FR) und ausgefallener Warndienst."""
    from output.tokens.builder import build_token_line
    from output.tokens.dto import MetricSpec, NormalizedForecast
    from output.tokens.hazard_symbols import (
        HAZARD_SMS_SYMBOLS, LEVELLESS_HAZARDS, NUMERIC_LEVEL_HAZARDS,
    )
    from output.tokens.render import render_line

    heute, morgen = _wetterlage_alles_auffaellig()
    aus = [MetricSpec(symbol=s, enabled=False) for s in _waehlbare_symbole()]

    def stufe(h: str) -> str:
        return "" if h in LEVELLESS_HAZARDS else ("4" if h in NUMERIC_LEVEL_HAZARDS else "H")

    gefahren = list(HAZARD_SMS_SYMBOLS.items())
    out: list[str] = []
    # Warnblock in Portionen, damit jede SMS unter der Grenze bleibt.
    for i in range(0, len(gefahren), 4):
        alerts = tuple((sym, stufe(h), 14) for h, sym in gefahren[i:i + 4])
        fc = NormalizedForecast(
            days=(heute, morgen), provider="meteofrance", country="FR",
            vigilance_hr_level="4", vigilance_hr_hour=12,
            vigilance_th_level="3", vigilance_th_hour=15,
            official_alerts=alerts, official_alerts_unavailable=True,
            fire_zones_high=("1",), fire_zones_max=("2",), fire_massifs=("3",),
        )
        line = build_token_line(fc, aus, report_type="morning", stage_name="E1",
                                ampel=AMPEL_ALLGEMEIN)
        out.append(render_line(line, _SMS_GRENZE))
    return out


def _alarm_sms() -> list[str]:
    """Abweichungs-Alarm-SMS je Katalog-Metrik mit ``sms_code`` (z. B. ``T``)."""
    from app.ampel import resolve_ampel
    from app.metric_catalog import _METRICS
    from output.renderers.alert.model import AlertEvent, AlertMessage
    from output.renderers.alert.render import render_sms

    out: list[str] = []
    for m in _METRICS:
        if not m.sms_code:
            continue
        e = AlertEvent(metric_id=m.id, value_from=10.0, value_to=40.0, threshold=20.0,
                       cmp="über", occurred_at="14:00", km_from=0.0, km_to=5.0)
        msg = AlertMessage(trip_short="GR", stand_at="06:00", events=(e,),
                           ampel=resolve_ampel(None))
        out.append(render_sms(msg))
    return out


_KORPUS: list[str] | None = None


def sms_korpus() -> list[str]:
    global _KORPUS
    if _KORPUS is None:
        _KORPUS = _trip_sms_je_symbol() + _trip_sms_warnblock() + _alarm_sms()
    return _KORPUS


def kommt_in_sms_vor(code: str, korpus: list[str]) -> bool:
    """``code`` steht als Kürzel in einer SMS: nicht Teil eines längeren
    Großbuchstaben-Kürzels (``C`` zählt nicht in ``CT``, ``D`` nicht in ``FD``).
    Kürzel mit Grammatik-Zeichen (``Z:``, ``VT:``, ``X?``, ``NS24+``) dürfen
    direkt hinter einem Wert stehen (``VR:4@12VT:3@15``)."""
    hinten = "" if code[-1] in ":?+" else r"(?![A-Z+])"
    muster = re.compile(rf"(?<![A-Z]){re.escape(code)}{hinten}")
    return any(muster.search(sms) for sms in korpus)


# ═══════════════════════════════════════════════════════════════════════════
# Werkzeug-Selbsttests (keine AC-Nachweise)
# ═══════════════════════════════════════════════════════════════════════════

def test_werkzeug_parser_liest_kuerzel_aus_dem_hilfetext():
    """Selbsttest: der Parser findet die bekannten Mehrfach-Köpfe und lässt
    Format-Zeichen und Stufen-Buchstaben aus."""
    for lang in ("de", "en"):
        codes = kuerzel_der_hilfe(_codes_text(lang), lang)
        for erwartet in ("T", "TH+", "NS24+", "CT", "CH", "FD", "FN", "Z:", "MAX",
                         "M:", "SD", "TS", "AV", "VR:", "VT:", "X?"):
            assert erwartet in codes, f"{lang}: Parser verliert {erwartet!r}: {sorted(codes)}"
        for nicht in ("E4", "H", "L/M/H", "D13"):
            assert nicht not in codes, f"{lang}: Parser liest {nicht!r} fälschlich als Kürzel"


def test_werkzeug_korpus_traegt_bekannte_kuerzel():
    """Selbsttest: der SMS-Korpus enthält Stichproben aller Builder-Wege."""
    korpus = sms_korpus()
    assert all(len(s) <= _SMS_GRENZE for s in korpus), [s for s in korpus if len(s) > _SMS_GRENZE]
    for code in ("T", "L", "D", "N", "FL", "TH+", "WD", "NS24+", "Z:", "VT:", "AV", "AB", "X?"):
        assert kommt_in_sms_vor(code, korpus), f"Korpus erzeugt {code!r} nicht:\n" + "\n".join(korpus)


def test_gegenprobe_erfundenes_kuerzel_ist_nicht_erreichbar():
    """AC-7 Gegenprobe: ein erfundenes Kürzel kommt in keiner SMS vor — und
    ein Hilfetext mit einem erfundenen Kürzel fällt in der Erreichbarkeit durch."""
    korpus = sms_korpus()
    for erfunden in ("QQ", "ZZ9", "Q:"):
        assert not kommt_in_sms_vor(erfunden, korpus), erfunden
    gefaelscht = _codes_text("de").replace("SD ", "QQ Quatsch, SD ", 1)
    codes = kuerzel_der_hilfe(gefaelscht, "de")
    assert "QQ" in codes
    assert [c for c in sorted(codes) if not kommt_in_sms_vor(c, korpus)] != []


# ═══════════════════════════════════════════════════════════════════════════
# AC-6 / AC-7 — Hilfe ohne „C", jedes Kürzel erreichbar
# ═══════════════════════════════════════════════════════════════════════════

@pytest.mark.parametrize("lang", ["de", "en"])
def test_codes_text_nennt_kein_kuerzel_c(lang):
    """AC-6: Given ``codes_text`` in DE/EN / When die Antwort erzeugt wird /
    Then steht „C" (Vorhersage-Verlässlichkeit) nicht als Kürzel darin."""
    text = _codes_text(lang)
    codes = kuerzel_der_hilfe(text, lang)
    assert "C" not in codes, (
        f"AC-6 FAIL ({lang}): die Kürzel-Hilfe erklärt noch das Kürzel 'C', das in "
        f"keiner SMS vorkommt:\n{text}")


@pytest.mark.parametrize("lang", ["de", "en"])
def test_jedes_kuerzel_der_hilfe_kommt_in_einer_sms_vor(lang):
    """AC-7: Given die Kürzel-Hilfe / When jedes dort genannte Kürzel mit
    passendem Wetter über den echten SMS-Builder erzeugt wird / Then kommt es
    in mindestens einer SMS vor."""
    codes = kuerzel_der_hilfe(_codes_text(lang), lang)
    assert len(codes) > 30, f"Messaufbau: zu wenige Kürzel gelesen: {sorted(codes)}"
    korpus = sms_korpus()
    nie = sorted(c for c in codes if not kommt_in_sms_vor(c, korpus))
    assert not nie, (
        f"AC-7 FAIL ({lang}): Kürzel der Hilfe, die in keiner SMS vorkommen: {nie}")


# ═══════════════════════════════════════════════════════════════════════════
# AC-9 — Metrik confidence bleibt, nur ohne SMS-Kürzel
# ═══════════════════════════════════════════════════════════════════════════

def test_confidence_bleibt_im_katalog_ohne_kuerzel_bedeutung():
    """AC-9: die Metrik ``confidence`` bleibt im Katalog (intern, Mail-Hinweis),
    nicht wählbar, aber ohne ``kuerzel_bedeutung_de/en``."""
    from app.metric_catalog import _METRICS

    conf = next((m for m in _METRICS if m.id == "confidence"), None)
    assert conf is not None, "Metrik confidence darf nicht aus dem Katalog verschwinden"
    assert conf.selectable is False, "confidence muss weiter nicht wählbar sein (#710)"
    assert not conf.kuerzel_bedeutung_de, (
        f"AC-9 FAIL: confidence trägt noch kuerzel_bedeutung_de={conf.kuerzel_bedeutung_de!r}")
    assert not conf.kuerzel_bedeutung_en, (
        f"AC-9 FAIL: confidence trägt noch kuerzel_bedeutung_en={conf.kuerzel_bedeutung_en!r}")


# ═══════════════════════════════════════════════════════════════════════════
# AC-6 — Kanal-Parität über die echten Eingänge
# ═══════════════════════════════════════════════════════════════════════════

def _email_text(gesendet: dict) -> str:
    import email as email_lib
    from email.header import decode_header, make_header

    msg = email_lib.message_from_string(gesendet["raw"])
    teile = [str(make_header(decode_header(msg.get("Subject", ""))))]
    for teil in (msg.walk() if msg.is_multipart() else [msg]):
        if teil.get_content_maintype() != "text" or teil.get_content_subtype() != "plain":
            continue
        payload = teil.get_payload(decode=True)
        if payload:
            teile.append(payload.decode(teil.get_content_charset() or "utf-8", errors="replace"))
    return "\n".join(teile)


def _email_antwort(settings, recorder, nutzer, text: str) -> str:
    vorher = len(recorder.emails)
    sende_email(settings, nutzer, text)
    neu = [e for e in recorder.emails[vorher:] if nutzer.mail_to in e["to"]]
    assert neu, f"Auf die Mail {text!r} wurde keine Antwortmail versendet."
    return "\n".join(_email_text(e) for e in neu)


def _telegram_antwort(settings, recorder, nutzer, text: str) -> str:
    vorher = len(recorder.telegram_inhalte(nutzer.telegram_chat_id))
    sende_telegram_text(settings, nutzer, text)
    neu = recorder.telegram_inhalte(nutzer.telegram_chat_id)[vorher:]
    assert neu, f"Auf Telegram {text!r} wurde gar keine Antwort versendet."
    return "\n".join(e["payload"].get("text", "") for e in neu)


def _premium_antwort(settings, recorder, nutzer, text: str) -> str:
    return premium_volltext(premium_seiten(settings, recorder, nutzer, text))


@pytest.mark.parametrize(("lang", "kanaele"), [
    # Premium-SMS antwortet für alle Konten englisch (ADR-0104 Nr. 5), auch auf „kürzel".
    ("de", (("email", "kuerzel"), ("telegram", "kuerzel"))),
    ("en", (("telegram", "codes"), ("premium", "codes"), ("premium", "kürzel"))),
])
def test_kuerzel_antwort_kanalgleich_und_ohne_c(monkeypatch, user_ids, lang, kanaele):
    """AC-6: Given ein Nutzer fragt per E-Mail, Telegram oder Premium-SMS nach
    KUERZEL/CODES / When die Antwort erzeugt wird / Then nennt sie in jedem
    Kanal dieselben Kürzel wie ``codes_text`` und kein „C"."""
    recorder = install_transport_fakes(monkeypatch)
    nutzer = lege_po_lage_nutzer_an(user_ids)
    settings = basis_settings()
    senden = {"email": _email_antwort, "telegram": _telegram_antwort,
              "premium": _premium_antwort}
    soll = kuerzel_der_hilfe(_codes_text(lang), lang)
    ist = {f"{k} {w}": kuerzel_der_hilfe(senden[k](settings, recorder, nutzer, w), lang)
           for k, w in kanaele}
    for kanal, codes in ist.items():
        assert codes == soll, (
            f"AC-6 FAIL ({lang}/{kanal}): Kürzel weichen von codes_text ab: "
            f"fehlt {sorted(soll - codes)}, zusätzlich {sorted(codes - soll)}")
        assert "C" not in codes, (
            f"AC-6 FAIL ({lang}/{kanal}): die KUERZEL/CODES-Antwort nennt das Kürzel 'C'")
