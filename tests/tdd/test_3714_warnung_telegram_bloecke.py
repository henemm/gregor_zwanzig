"""TDD RED -- #3714 (Scheibe E von #3710): amtliche Warnung im Telegram, eine Warnung je Block.

SPEC: docs/specs/modules/feat_3714_warnung_telegram_bloecke.md (AC-1 bis AC-11; AC-12 in
``tests/e2e/test_3714_warnung_telegram_staging.py``; AC-13 ueber
``tests/golden/test_amtliche_warnungen_golden.py`` + ``tests/test_golden_freigabe.py``).

Kern-Schicht: echte Renderer-Aufrufe ueber ``tests/helpers/amtliche_warnungen_fixture.py``,
Versand ueber ``NotificationService.send_official_alert`` gegen einen lokalen Fake-Telegram-
Server, der ungueltiges HTML wie Telegram mit HTTP 400 ablehnt. Kein Mock()/patch().

Orakel "Vorher-Stand": die Golden-Dateien ``tests/golden/amtliche_warnungen/*.txt`` (alte
Einzeilen-Form). Alle Abschnitte ausser der Telegram-Langform muessen byte-gleich bleiben
(AC-8); der Inhalt der alten Telegram-Langform (Links, Hinweise) muss vollstaendig im
neuen aufklappbaren Block stehen (AC-4).

RED: die Telegram-Langform ist heute eine Zeile je Warnung, Links/Hinweise stehen nackt
unter der Quellenzeile, ``_embed_official_notices`` haengt unmaskierten Klartext an.
"""
from __future__ import annotations

import html as _html
import http.server
import json
import re
import socket
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

import output.channels.telegram as tg_module
from i18n import t
from output.renderers.alert import official_alerts as oa
from tests.helpers import amtliche_warnungen_fixture as af

EINZUG = " " * 4
PUNKTE = ("🟢", "🟡", "🟠", "🔴")
WARN_FAELLE = ("einzelne_warnung", "gemischte_stufen", "ortsvergleich_nur",
               "lawinen_lagebericht", "quelltext_franzoesisch")
TITEL = {"de": "Quellen", "en": "Sources"}
SONDER = "Müller & Söhne <Hütte>"


# ═══════════════════════════ Helfer ═════════════════════════════════════════

def _tg(fall: str, lang: str, **kw) -> str:
    n = af.notices_fuer(fall, lang)
    return oa.render_official_alert_telegram(
        n, prefix=af.PREFIX, source_label=af._quelle(n, lang), tz=af.TZ, lang=lang, **kw)


def _golden_txt(fall: str, lang: str) -> list[str]:
    return af.golden_pfad(f"{fall}.{lang}.txt").read_text(encoding="utf-8").split(af.TRENNER)


_VORHER = Path(__file__).resolve().parents[1] / "fixtures" / \
    "amtliche_warnung_telegram_vorher_3714.json"


def _alt_tg(fall: str, lang: str) -> str:
    """Telegram-Langform VOR dem Umbau: Abschnitt 2 der Warn-Goldens im Stand vor
    der Neufreigabe (AC-13), eingefroren, weil die Goldens selbst die neue Form
    tragen (sonst verloere AC-4 sein Orakel)."""
    return json.loads(_VORHER.read_text(encoding="utf-8"))[f"{fall}.{lang}"]


def klartext(text: str) -> str:
    return _html.unescape(re.sub(r"<[^>]+>", "", text))


def bloecke(text: str) -> list[list[str]]:
    """Je Warnung die Zeilen: Zeile 1 beginnt mit Ampelpunkt, Folgezeilen mit EINZUG."""
    erg: list[list[str]] = []
    for z in text.split("\n")[1:]:
        if z.startswith(PUNKTE):
            erg.append([z])
        elif z.startswith(EINZUG) and erg:
            erg[-1].append(z)
        elif erg:
            break
    return erg


_TAG = re.compile(r"<(/?)(b|i|pre|code|blockquote)( expandable)?>")
_ENTITY = re.compile(r"&(amp|lt|gt|quot|#\d+|#x[0-9a-fA-F]+);")


def html_fehler(text: str) -> str | None:
    """Telegram-HTML-Pruefung wie die Bot-API: nur erlaubte Tags, sauber verschachtelt,
    kein nacktes ``<``, ``>`` oder ``&``. ``None`` = gueltig."""
    stapel: list[str] = []
    i = 0
    while i < len(text):
        c = text[i]
        if c == "<":
            m = _TAG.match(text, i)
            if not m:
                return f"unerlaubtes '<' an {i}: {text[i:i + 30]!r}"
            if m.group(1):
                if not stapel or stapel.pop() != m.group(2):
                    return f"falsch geschlossen an {i}: {text[i:i + 30]!r}"
            else:
                stapel.append(m.group(2))
            i = m.end()
        elif c == ">":
            return f"nacktes '>' an {i}: {text[max(0, i - 20):i + 5]!r}"
        elif c == "&":
            m = _ENTITY.match(text, i)
            if not m:
                return f"nacktes '&' an {i}: {text[i:i + 20]!r}"
            i = m.end()
        else:
            i += 1
    return f"offene Tags: {stapel}" if stapel else None


def _alert(**kw):
    return af._alert(**kw)


def _zeit(tag, stunde):
    return datetime(2026, 10, tag, stunde, tzinfo=timezone.utc)


# ═══════════════════════════ AC-1 ═══════════════════════════════════════════

def test_ac1_lagebericht_fetter_kopf_eingerueckter_rest_kein_pin():
    text = _tg("lawinen_lagebericht", "de")
    z = text.split("\n")
    assert z[0] == _alt_tg("lawinen_lagebericht", "de").split("\n")[0], "Kopfzeile unverändert"
    assert z[1] == "🟠 <b>Lawinenstufe 3+ (erheblich) oberhalb Waldgrenze (vormittags)</b>", text
    assert z[2] == EINZUG + "Triebschnee, Altschnee · Do 29.10. · 16:00 – Fr 30.10. 16:00", text
    assert z[3] == "WSL-Institut für Schnee- und Lawinenforschung SLF", "Quellenzeile sichtbar"
    assert "📍" not in text, "einheitlicher Umfang steht schon im Kopf"


# ═══════════════════════════ AC-2 ═══════════════════════════════════════════

def test_ac2_gemischte_stufen_bloecke_reihenfolge_und_entfallende_zeile():
    text = _tg("gemischte_stufen", "de")
    assert bloecke(text) == [
        ["🔴 <b>Zugang gesperrt — Monts Toulonnais</b>", EINZUG + "📍 nur Toulon"],
        ["🟠 <b>Waldbrand-Gefahr</b>", EINZUG + "📍 nur Bastia"],
        ["🟡 <b>Extreme Hitze</b>", EINZUG + "Do 29.10. · 01:00–23:59", EINZUG + "📍 alle Orte"],
    ], text
    assert "\n\n" not in text and "None" not in text and "unbekannt" not in text
    assert text.split("\n")[0] == _alt_tg("gemischte_stufen", "de").split("\n")[0]


def test_ac2_reihenfolge_wie_bisher():
    for fall in WARN_FAELLE:
        for lang in ("de", "en"):
            alt = [z.split(" ", 1)[0] for z in _alt_tg(fall, lang).split("\n")
                   if z.startswith(PUNKTE)]
            neu = [b[0].split(" ", 1)[0] for b in bloecke(_tg(fall, lang))]
            assert neu == alt, f"{fall}/{lang}: Reihenfolge der Ampelpunkte {neu} != {alt}"
            alt_namen = [klartext(z) for z in _alt_tg(fall, lang).split("\n")
                         if z.startswith(PUNKTE)]
            for b, alt_zeile in zip(bloecke(_tg(fall, lang)), alt_namen):
                kopf = re.fullmatch(r"\S+ <b>(.+)</b>", b[0])
                assert kopf, f"{fall}/{lang}: Zeile 1 ohne fetten Namen: {b[0]!r}"
                assert alt_zeile.startswith(f"{b[0].split(' ', 1)[0]} {klartext(kopf.group(1))}")


# ═══════════════════════════ AC-3 ═══════════════════════════════════════════

def test_ac3_ampelpunkt_je_stufe_gruen_fuer_stufe_1():
    voll = SimpleNamespace(all_waypoints=[0, 1, 2])
    alerts = [(_alert(source="geosphere_warn", hazard=h, level=lv, label=f"Warnung {lv}",
                      valid_from=_zeit(29, 6), valid_to=_zeit(29, 18), region_label="Tirol"),
               [str(lv % 2 + 1)])
              for lv, h in ((1, "rain"), (2, "wind_gust"), (3, "thunderstorm"), (4, "snow"))]
    n = oa.build_official_alert_notices(voll, alerts, lang="de")
    text = oa.render_official_alert_telegram(n, prefix="P", source_label="Q", tz=af.TZ,
                                             lang="de")
    erste = {b[0].split(" ", 1)[0]: b[0] for b in bloecke(text)}
    assert set(erste) == {"🟢", "🟡", "🟠", "🔴"}, text
    for punkt, zeile in erste.items():
        assert zeile.startswith(f"{punkt} <b>") and zeile.endswith("</b>"), zeile


# ═══════════════════════════ AC-4 / AC-6 ════════════════════════════════════

def _quelle_und_rest(text: str, fall: str, lang: str) -> tuple[list[str], list[str]]:
    n = af.notices_fuer(fall, lang)
    quelle = _html.escape(af._quelle(n, lang), quote=False)
    z = text.split("\n")
    assert quelle in z, f"Quellenzeile {quelle!r} fehlt sichtbar:\n{text}"
    i = z.index(quelle)
    return z[:i + 1], z[i + 1:]


@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("fall", ["lawinen_lagebericht", "quelltext_franzoesisch"])
def test_ac4_links_und_hinweise_in_genau_einem_aufklappbaren_block(fall, lang):
    _, alt_rest = _quelle_und_rest(_alt_tg(fall, lang), fall, lang)
    text = _tg(fall, lang)
    vorne, rest = _quelle_und_rest(text, fall, lang)
    if not alt_rest:
        assert rest == [] and "blockquote" not in text, f"ohne Angaben kein Block:\n{text}"
        return
    assert text.count("<blockquote expandable>") == 1, text
    block = "\n".join(rest)
    assert block.startswith(f"<blockquote expandable>{TITEL[lang]}\n"), block
    assert block.endswith("</blockquote>"), block
    innen = block[len(f"<blockquote expandable>{TITEL[lang]}\n"):-len("</blockquote>")]
    assert klartext(innen).split("\n") == [klartext(z) for z in alt_rest], (
        "Inhaltsgleichheit: alle Links und Hinweise vollständig im Block")
    for alt in alt_rest:
        assert klartext(alt) not in klartext("\n".join(vorne)), f"{alt!r} steht außerhalb"


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac4_ohne_links_und_hinweise_kein_block(lang):
    text = _tg("einzelne_warnung", lang)
    assert "blockquote" not in text, text
    assert bloecke(text), f"auch ohne Block die neue Blockform:\n{text}"
    assert text.split("\n")[-1] == "MeteoAlarm"


def test_ac4_ac6_katalog_titel_de_en_paritaet():
    assert t("warnung.telegram.quellen", "de") == "Quellen"
    assert t("warnung.telegram.quellen", "en") == "Sources"


def test_ac6_englisch_lagebericht_bloecke():
    text = _tg("lawinen_lagebericht", "en")
    assert bloecke(text) == [[
        "🟠 <b>Avalanche level 3+ (considerable) above treeline (in the morning)</b>",
        EINZUG + "wind slab, persistent weak layers · Thu 29 Oct · 16:00 – Fri 30 Oct 16:00",
    ]], text
    assert "<blockquote expandable>Sources\n" in text
    assert "Quellen" not in text and "Maßgeblich" not in text


@pytest.mark.parametrize("fall", WARN_FAELLE)
def test_ac6_englisch_alle_faelle_neue_form_ohne_deutsche_reste(fall):
    text = _tg(fall, "en")
    assert bloecke(text), text
    for wort in ("Quellen", "nur ", "alle Orte", "gesamte Route", "Lawinenstufe"):
        assert wort not in text, f"{fall}: deutscher Rest {wort!r}:\n{text}"


# ═══════════════════════════ AC-5 ═══════════════════════════════════════════

@pytest.mark.parametrize("fall", ["gemischte_stufen", "ortsvergleich_nur"])
@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac5_ortsvergleich_je_ort_ohne_pin_gleiche_blockform(fall, lang):
    mit = _tg(fall, lang)
    ohne = _tg(fall, lang, show_scope=False)
    assert "📍" not in ohne, ohne
    bm, bo = bloecke(mit), bloecke(ohne)
    assert bm and [b[0] for b in bo] == [b[0] for b in bm], "Zeile 1 wie beim Trip"
    assert [[z for z in b if "📍" not in z] for b in bm] == bo, "sonst gleiche Blockform"


# ═══════════════════════════ AC-7 ═══════════════════════════════════════════

def _sonder_notices(lang="de"):
    voll = SimpleNamespace(all_waypoints=[0, 1, 2])
    a = _alert(source="geosphere_warn", hazard="thunderstorm", level=3,
               label=f"Gewitter · {SONDER}", valid_from=_zeit(29, 10), valid_to=_zeit(29, 18),
               region_label="Tirol & Werdenfels <Nord>")
    b = _alert(source="slf_bulletin:CH-1", hazard="avalanche_bulletin", level=3,
               label="Lawinenstufe 3", scale="eaws", native_level=3,
               valid_from=_zeit(29, 15), valid_to=_zeit(30, 15), region_label="A & B",
               url="https://avalanche.report/bulletin?a=1&b=<2>")
    return oa.build_official_alert_notices(voll, [(a, ["1"]), (b, ["2"])], lang=lang)


def test_ac7_renderer_maskiert_kopf_blockzeilen_und_block():
    text = oa.render_official_alert_telegram(
        _sonder_notices(), prefix="Tirol & Werdenfels", source_label=f"Quelle {SONDER}",
        tz=af.TZ, lang="de")
    assert html_fehler(text) is None, f"{html_fehler(text)}\n{text}"
    kt = klartext(text)
    assert "Tirol & Werdenfels" in kt and SONDER in kt and "a=1&b=<2>" in kt
    assert bloecke(text) and "<blockquote expandable>Quellen\n" in text, text


def _embed_texte():
    from services.alert_channel_texts import render_channel_texts
    from tests.helpers import alarm_fixture as alf

    msg = alf._abweichung_wind("de")
    return msg, render_channel_texts(msg, lang="de")


def test_ac7_embed_maskiert_telegram_mail_klartext_unveraendert():
    from services.notification_service import _embed_official_notices

    msg, texte = _embed_texte()
    roh = [(_alert(source="geosphere_warn", hazard="thunderstorm", level=3,
                   label=f"Gewitter {SONDER}", valid_from=_zeit(29, 10),
                   valid_to=_zeit(29, 18), region_label="Tirol & Werdenfels <Nord>"), ["1"])]
    neu = _embed_official_notices(texte, msg, roh, alert_tz=af.TZ, lang="de")
    angehaengt = neu.telegram_body[len(texte.telegram_body):]
    assert html_fehler(neu.telegram_body) is None, (
        f"{html_fehler(neu.telegram_body)}\n{neu.telegram_body}")
    assert SONDER in klartext(angehaengt) and "Tirol & Werdenfels <Nord>" in klartext(angehaengt)
    mail_anhang = neu.plain[len(texte.plain):]
    assert SONDER in mail_anhang and "&amp;" not in mail_anhang and "&lt;" not in mail_anhang, (
        "Mail-Klartext bleibt unmaskiert")
    assert klartext(angehaengt) == mail_anhang, "Telegram = Mail-Klartext, nur maskiert"


def test_ac7_ortsname_mit_sonderzeichen_in_pin_zeile_maskiert():
    """Adversary F001: uneinheitlicher Umfang -> je Block eine 📍-Zeile mit dem
    Ortsnamen aus dem Ortsvergleich; Sonderzeichen darin muessen maskiert sein."""
    gewitter = _alert(source="geosphere_warn", hazard="thunderstorm", level=3,
                      label="Gewitter", valid_from=_zeit(29, 10), valid_to=_zeit(29, 18),
                      region_label="Nord")
    wind = _alert(source="geosphere_warn", hazard="wind_gust", level=2, label="Sturm",
                  valid_from=_zeit(29, 12), valid_to=_zeit(29, 20), region_label="Süd")
    notices = oa.build_compare_official_alert_notices(
        ["a", "b", "c"], {"a": SONDER, "b": "Bergdorf", "c": "Talort"},
        [(gewitter, ["a"]), (wind, ["b"])], lang="de")
    text = oa.render_official_alert_telegram(
        notices, prefix="Vergleich", source_label="GeoSphere Austria", tz=af.TZ,
        show_scope=True, lang="de")
    assert html_fehler(text) is None, f"{html_fehler(text)}\n{text}"
    pins = [z for z in text.split("\n") if "📍" in z]
    assert len(pins) == 2, f"uneinheitlicher Umfang -> 📍 je Block:\n{text}"
    assert any("Müller &amp; Söhne &lt;Hütte&gt;" in z for z in pins), text
    assert "<Hütte>" not in text, text
    assert SONDER in klartext(text)


def test_ac7_quellen_hinweis_mit_sonderzeichen_maskiert():
    """Adversary F002: Hinweise im aufklappbaren Quellen-Block werden maskiert.
    Echter Eingabeweg: die Sprachkennung eines MeteoAlarm-CAP-Blocks landet
    (unbekannt -> Grossbuchstaben) im Quelltext-Hinweis."""
    from services.official_alerts.meteoalarm import _extract_alerts_from_cap

    cap = (
        '<alert xmlns="urn:oasis:names:tc:emergency:cap:1.2"><info>'
        "<language>&lt;&amp;</language><event>Thunderstorm — Zone A</event>"
        "<onset>2026-10-29T10:00:00+00:00</onset><expires>2026-10-29T18:00:00+00:00</expires>"
        "<parameter><valueName>awareness_level</valueName><value>3; orange; Severe</value>"
        "</parameter><parameter><valueName>awareness_type</valueName>"
        "<value>3; thunderstorm</value></parameter>"
        "<area><areaDesc>Zone A</areaDesc></area></info></alert>")
    alerts = _extract_alerts_from_cap(cap)
    assert len(alerts) == 1 and alerts[0].label_lang == "<&", alerts
    notices = oa.build_official_alert_notices(
        SimpleNamespace(all_waypoints=[0, 1, 2]), [(alerts[0], ["1"])], lang="en")
    text = oa.render_official_alert_telegram(
        notices, prefix="Trip", source_label="MeteoAlarm", tz=af.TZ, lang="en")
    assert html_fehler(text) is None, f"{html_fehler(text)}\n{text}"
    block = text[text.index("<blockquote expandable>"):]
    assert "Source text in &lt;&amp;" in block, text
    assert "Source text in <&" in klartext(block), text


# ---- Fake-Telegram, der ungueltiges HTML wie die Bot-API ablehnt -------------

def _freier_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class _StrengerTelegram:
    def __init__(self) -> None:
        self.sent: list[dict] = []
        fake = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):  # noqa: N802
                body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                try:
                    payload = json.loads(body.decode())
                except ValueError:
                    payload = {}
                fake.sent.append(payload)
                fehler = (html_fehler(payload.get("text", ""))
                          if payload.get("parse_mode") == "HTML" else None)
                if fehler:
                    status, daten = 400, {"ok": False,
                                          "description": f"Bad Request: can't parse entities: {fehler}"}
                else:
                    status, daten = 200, {"ok": True, "result": {"message_id": len(fake.sent)}}
                roh = json.dumps(daten).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(roh)))
                self.end_headers()
                self.wfile.write(roh)

            def log_message(self, *args):  # noqa: D401
                pass

        self._server = http.server.ThreadingHTTPServer(("127.0.0.1", _freier_port()), Handler)
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self._server.server_address[1]}"

    def stop(self) -> None:
        self._server.shutdown()


@pytest.fixture
def telegram(monkeypatch):
    fake = _StrengerTelegram()
    monkeypatch.setattr(tg_module, "TELEGRAM_API_BASE", fake.base_url)
    yield fake
    fake.stop()


def _trip_senden(uid: str, trip_name: str, notices: list) -> None:
    from services.notification_service import NotificationService
    from tests.helpers.nutzer_tier import nutzer_mit_tier
    from tests.helpers.sms_empfaenger import mit_profil_kanaele
    from tests.tdd.test_telegram_kurzstil_trip_alert import _make_trip, _settings

    settings = _settings(sms_port=_freier_port())
    svc = NotificationService(settings=settings, user_id=mit_profil_kanaele(
        nutzer_mit_tier(uid), settings))
    trip = _make_trip("rich", send_sms=False)
    trip.name = trip_name
    svc.send_official_alert(trip=trip, notices=notices, effective_channels={"telegram"},
                            telegram_style="rich")


def _sonder_roh():
    return [(_alert(source="geosphere_warn", hazard="thunderstorm", level=3,
                    label=f"Gewitter · {SONDER}", valid_from=_zeit(29, 10),
                    valid_to=_zeit(29, 18), region_label="Tirol & Werdenfels <Nord>"), ["1"]),
            (_alert(source="slf_bulletin:CH-1", hazard="avalanche_bulletin", level=3,
                    label="Lawinenstufe 3", scale="eaws", native_level=3,
                    valid_from=_zeit(29, 15), valid_to=_zeit(30, 15), region_label="A & B",
                    url="https://avalanche.report/bulletin?a=1&b=<2>"), ["1"])]


def test_ac7_versand_mit_sonderzeichen_ohne_notweg(telegram):
    _trip_senden(f"tdd-3714-sonder-{uuid.uuid4().hex[:6]}", "Tirol & Werdenfels <Süd>",
                 _sonder_roh())
    assert len(telegram.sent) == 1, (
        f"genau ein Versuch erwartet (kein Notweg ohne Formatierung): "
        f"{[(p.get('parse_mode'), p.get('text', '')[:60]) for p in telegram.sent]}")
    p = telegram.sent[0]
    assert p.get("parse_mode") == "HTML" and html_fehler(p["text"]) is None, p
    kt = klartext(p["text"])
    assert "Tirol & Werdenfels <Süd>" in kt and SONDER in kt and "a=1&b=<2>" in kt
    assert bloecke(p["text"]), f"neue Blockform auf dem echten Versandweg:\n{p['text']}"
    assert "<blockquote expandable>Quellen\n" in p["text"], p["text"]


# ═══════════════════════════ AC-8 ═══════════════════════════════════════════

@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("fall", af.FAELLE)
def test_ac8_andere_kanaele_byte_gleich_zum_vorher_stand(fall, lang):
    html_neu, txt_neu = af.render_fall(fall, None if lang == "de" else lang)
    assert html_neu == af.golden_pfad(f"{fall}.{lang}.html").read_text(encoding="utf-8"), (
        f"{fall}/{lang}: E-Mail-HTML verändert")
    neu, alt = txt_neu.split(af.TRENNER), _golden_txt(fall, lang)
    assert len(neu) == len(alt)
    ausnahme = {2} if fall in WARN_FAELLE else set()
    for i, (a, b) in enumerate(zip(alt, neu)):
        if i not in ausnahme:
            assert a == b, f"{fall}/{lang}: Abschnitt {i} verändert (nur Telegram-Langform darf)"


# ═══════════════════════════ AC-9 ═══════════════════════════════════════════

@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac9_entwarnung_unveraendert_und_kombination_alt_neben_neu(lang):
    from services.notification_service import _official_telegram_rich

    ac = af.allclears(lang)
    alt = _golden_txt("entwarnung", lang)
    assert oa.render_official_allclear_telegram(ac, prefix=af.PREFIX, lang=lang) == alt[2]
    assert oa.render_official_allclear_telegram(ac, lang=lang) == alt[3]

    warn = af.notices_fuer("lawinen_lagebericht", lang)
    quelle = af._quelle(warn, lang)
    kombi = _official_telegram_rich(warn, ac, prefix=af.PREFIX, source_label=quelle, tz=af.TZ,
                                    lang=lang)
    warn_teil = _tg("lawinen_lagebericht", lang)
    assert kombi == f"{warn_teil}\n\n{alt[3]}", kombi
    assert bloecke(warn_teil) and "<blockquote expandable>" in warn_teil, warn_teil


# ═══════════════════════════ AC-10 ══════════════════════════════════════════

def test_ac10_maximalfall_unter_4096_alles_vollstaendig():
    orte = {f"o{i}": f"Sankt Leonhard im Pitztal Ortsteil {i}" for i in range(12)}
    alerts, urls = [], []
    for i in range(10):
        url = f"https://avalanche.report/bulletin/2026-10-29?region=AT-07-{i:02d}-01"
        urls.append(url)
        a = _alert(source=f"slf_bulletin:CH-{4200 + i}", hazard="avalanche_bulletin",
                   level=2 + i % 3, label=f"Lawinenstufe {2 + i % 3}", scale="eaws",
                   native_level=2 + i % 3, elevation_value=f"{2000 + 100 * i}",
                   elevation_direction="above",
                   problems=("wind_slab", "persistent_weak_layers", "new_snow"),
                   time_of_day="earlier", valid_from=_zeit(29, 15), valid_to=_zeit(30, 15),
                   region_label=f"Region {i}", url=url)
        alerts.append((a, list(orte)[i:i + 3 + i % 4]))
    n = oa.build_compare_official_alert_notices(list(orte), orte, alerts, lang="de")
    text = oa.render_official_alert_telegram(n, prefix="Maximalfall", source_label="SLF",
                                             tz=af.TZ, lang="de")
    assert len(text) < 4096, len(text)
    b = bloecke(text)
    assert len(b) == len(alerts), f"{len(b)} Blöcke für {len(alerts)} Warnungen:\n{text}"
    assert all(any("📍" in z for z in blk) for blk in b), "jede Warnung mit Umfang"
    for url in urls:
        assert url in text
    assert text.count("<blockquote expandable>") == 1


# ═══════════════════════════ AC-11 ══════════════════════════════════════════

def test_ac11_zwei_nutzer_strikt_getrennt(telegram):
    """Die Herkunftssperre lenkt im Testlauf jeden Versand auf den Test-Chat um; getrennt
    wird je Lauf (Muster #3713 AC-13): jeder Lauf liefert genau seine eigene Nachricht."""
    def roh(region, label):
        return [(_alert(source="geosphere_warn", hazard="thunderstorm", level=3, label=label,
                        valid_from=_zeit(29, 10), valid_to=_zeit(29, 18),
                        region_label=region), ["1"])]

    nutzer = [(f"tdd-3714-a-{uuid.uuid4().hex[:6]}", "Alpha-Trip Nordroute", "Ötztal",
               "Gewitter Nord"),
              (f"tdd-3714-b-{uuid.uuid4().hex[:6]}", "Beta-Trip Südroute", "Vinschgau",
               "Gewitter Süd")]
    alle = {w for _, name, region, label in nutzer for w in (name, region, label)}
    for uid, name, region, label in nutzer:
        telegram.sent.clear()
        _trip_senden(uid, name, roh(region, label))
        assert len(telegram.sent) == 1, telegram.sent
        text = telegram.sent[0]["text"]
        eigen = {name, label}
        kt = klartext(text)
        assert all(e in kt for e in eigen), kt
        for fremd in alle - {name, region, label}:
            assert fremd not in kt, f"{name}: fremder Inhalt {fremd!r}"
        assert bloecke(text) and bloecke(text)[0][0].endswith("</b>"), text


def test_ac11_ortsvergleich_zwei_nutzer_getrennt():
    """Ortsvergleich (gleicher Renderer, je Nutzer eigene Orte): kein fremder Ortsname."""
    def text_fuer(orte):
        alerts = [(_alert(source="geosphere_warn", hazard="rain", level=3, label="Starkregen",
                          valid_from=_zeit(29, 10), valid_to=_zeit(29, 18),
                          region_label="R"), list(orte)[:1])]
        n = oa.build_compare_official_alert_notices(list(orte), orte, alerts, lang="de")
        return oa.render_official_alert_telegram(n, prefix="Vergleich", source_label="Q",
                                                 tz=af.TZ, lang="de")

    a = text_fuer({"a1": "Innsbruck", "a2": "Hall in Tirol"})
    b = text_fuer({"b1": "Lienz", "b2": "Matrei"})
    assert "Innsbruck" in klartext(a) and "Lienz" not in klartext(a)
    assert "Lienz" in klartext(b) and "Innsbruck" not in klartext(b)
    assert bloecke(a) and bloecke(b)
