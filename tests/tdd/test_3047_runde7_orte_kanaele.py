"""#3047 Runde 7, Paket p2 (Orte-Kanaele): Befunde B-K3, B-K5, B-K6, B-K7, B-K8.

SPEC: docs/specs/modules/feat_3047_einstellung_gleich_mail_pruefkatalog.md,
"Nachtrag Runde 7" (AC-22, AC-23, AC-24) und PO-Entscheidungen 2026-11-16.

Echter Weg: rohes Preset-JSON im Nutzerordner -> ``load_compare_presets`` ->
``send_one_compare_preset`` -> ``NotificationService`` -> Transport-Mitschrift
(``tests/helpers/transport_mitschrift.py``). Einzige Naehte: Wetter
(``ComparisonEngine.run``, echte Subklasse) und Transport. Jeder Fall mit zwei
frischen Nutzern. Erwartungen stehen von Hand im Test bzw. kommen aus dem rohen
JSON, nie aus ``resolve_*``.

B-K7 (3-Tages-Ausblick im Orte-Telegram): seit Paket p2b reicht der
Versandaufruf (``scheduler_dispatch_service.py``) die Ausblick-Einstellungen an
``render_compare_telegram``; der Kettentest laeuft ohne ``xfail``.
"""
from __future__ import annotations

import copy
import json
import re
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from app.loader import get_data_dir
from tests.helpers.orte_telegram_text import orte_telegram_text, werte_gruppen
from tests.helpers.orte_telegram_text import ortsbloecke as _ortsbloecke
from tests.helpers.transport_mitschrift import aufzeichner_installieren
from tests.tdd._compare_kette_fixtures import (
    TARGET_DATE, _WERTE, _dp, briefing_senden, fixture_dict, nutzer_anlegen,
    orte_anlegen, preset_ablegen, preset_laden, settings_fuer, transport_einrichten,
)

WIEN = ZoneInfo("Europe/Vienna")
#: Orts-Kennung -> amtliche Warnung an? (je Test gesetzt)
WARN: dict = {"orte": set()}


def _ausblick(i: int) -> list:
    """Drei Tage Ausblick-Stunden je Ort (geteilte Erzeugungsregel der Mail-Kette)."""
    from tests.helpers.einstellung_gleich_mail_orte import _ausblick_fuer

    return _ausblick_fuer(i)


def _warnung():
    from services.official_alerts.models import OfficialAlert

    return OfficialAlert(
        source="meteoalarm", hazard="thunderstorm", level=3, label="Gewitter",
        region_label="Tirol", valid_from=datetime(2026, 7, 8, 10, 0, tzinfo=WIEN),
        valid_to=datetime(2026, 7, 8, 20, 0, tzinfo=WIEN))


def _ergebnis(locations, kwargs):
    from app.models import ThunderLevel
    from app.user import ComparisonResult, LocationResult

    res = []
    for i, loc in enumerate(list(locations)):
        w = _WERTE[loc.id]
        res.append(LocationResult(
            location=loc, score=90 - 7 * i, temp_max=w["temp_max"], temp_min=w["temp_min"],
            wind_max=w["wind_max"], gust_max=w["gust_max"], cloud_avg=w["cloud_avg"],
            sunny_hours=w["sunny_hours"], snow_depth_cm=w["snow_depth_cm"],
            snow_new_cm=w["snow_new_cm"], wind_direction_avg=250 + 20 * i,
            precip_sum_mm=3.5 + i, pop_max_pct=40 + 10 * i, uv_index_max=6.0,
            thunder_level_max=ThunderLevel.MED, visibility_min_m=8000,
            official_alerts=[_warnung()] if loc.id in WARN["orte"] else [],
            hourly_data=[_dp(9, w), _dp(12, w), _dp(15, w)],
            outlook_hourly_data=_ausblick(0 if loc.id == "loc-ibk" else 1),
        ))
    return ComparisonResult(locations=res, time_window=kwargs.get("time_window", (9, 16)),
                            target_date=kwargs.get("target_date", TARGET_DATE),
                            created_at=datetime(2026, 7, 8, 4, 0))


@pytest.fixture
def mit(monkeypatch):
    import services.comparison_engine as ce_mod
    import services.scheduler_dispatch_service as sds_mod

    original = ce_mod.ComparisonEngine

    class Engine(original):  # echte Subklasse, kein Mock
        @staticmethod
        def run(*args, **kwargs):
            locations = kwargs.get("locations") or (args[0] if args else [])
            return _ergebnis(locations, kwargs)

    transport_einrichten(monkeypatch)
    monkeypatch.setattr(ce_mod, "ComparisonEngine", Engine)
    monkeypatch.setattr(sds_mod, "_write_compare_alert_snapshots", lambda *a, **k: None)
    WARN["orte"] = set()
    return aufzeichner_installieren(monkeypatch)


#: Grundauswahl, Folge bewusst != Katalogfolge (zehn Zeilen).
GRUND = [("gust", "max"), ("temperature", "max"), ("wind_direction", "avg"), ("wind", "max"),
         ("precipitation", "sum"), ("rain_probability", "max"), ("cloud_total", "avg"),
         ("sunshine", "sum"), ("thunder", "max"), ("uv_index", "max")]


def preset(layouts=None, **top) -> dict:
    p = fixture_dict("basis")
    p["display_config"]["active_metrics"] = [{"metric_id": m, "aggregation": a} for m, a in GRUND]
    if layouts is not None:
        p["display_config"]["channel_layouts"] = layouts
    p["send_telegram"] = p["send_sms"] = p["send_premium_sms"] = True
    p["alert_channels"] = {"email": True, "telegram": False, "sms": False, "premium_sms": False}
    p.update(top)
    if layouts is not None:
        # #3237: dieselbe Kanal-Einstellung in der Tabelle "Was steht wo" (das
        # Altfeld ``channel_layouts`` wirkt nicht mehr, es bleibt Beschreibung).
        from tests.helpers.tabelle_aus_wunsch import orte_wunsch_als_tabelle

        p = orte_wunsch_als_tabelle(p)
    return p


def _sprache(uid: str, lang: str) -> None:
    pf = get_data_dir(uid) / "user.json"
    u = json.loads(pf.read_text())
    u["language"] = lang
    pf.write_text(json.dumps(u))


def zwei_nutzer(mit, p, *, lang: str = "de") -> list:
    """Zwei frische Nutzer, je ein Briefing ueber den echten Weg; je Nutzer die
    Mitschrift. Vorbedingung: Telegram, SMS und Premium-SMS gingen an DIESEN Nutzer."""
    laeufe = []
    for _ in range(2):
        uid = nutzer_anlegen("premium")
        _sprache(uid, lang)
        orte_anlegen(uid)
        preset_ablegen(uid, copy.deepcopy(p))
        mit.leeren()
        briefing_senden(uid, p["id"], settings_fuer(uid))
        snap = copy.deepcopy(mit)
        mit.leeren()
        for k in ("telegram", "sms", "premium_sms"):
            assert snap.sendungen(k), f"Vorbedingung: keine {k}-Sendung fuer {uid}"
        # ADR-0134 (#3710): Kopf + je Ort eine Nachricht, alle an DIESEN Nutzer.
        assert set(snap.empfaenger("telegram")) == {f"chat-{uid}"}
        # Kurzform (parse_mode None) bleibt EINE Nachricht mit dem SMS-Text.
        tg_sendungen = snap.sendungen("telegram")
        normal = any(s["parse_mode"] == "HTML" for s in tg_sendungen)
        assert len(tg_sendungen) == (1 + len(p["location_ids"]) if normal else 1)
        laeufe.append((uid, snap))
    assert laeufe[0][0] != laeufe[1][0]
    return laeufe


def text(snap, kanal: str) -> str:
    """Gesendeter Text eines Kanals. Telegram im Normalstil (ADR-0134, #3710):
    alle HTML-Nachrichten (Kopf + je Ort) als Klartext, wie der Nutzer sie liest."""
    if kanal == "telegram":
        html = [s["body"] for s in snap.sendungen("telegram") if s["parse_mode"] == "HTML"]
        if html:
            return orte_telegram_text(html)
    return snap.sendungen(kanal)[-1]["body"]


def ortsbloecke(tg: str) -> dict[str, list[str]]:
    """Telegram-Klartext -> {Ortsname: Zeilen der Ort-Nachricht} (ADR-0134)."""
    return _ortsbloecke(tg)


def wertezeilen(block: list[str]) -> list[list[str]]:
    """Wertzellen eines Ortsblocks, nur der Telegram-Liste (ohne Ausblick, B-K7):
    ``[sichtbare Zellen, aufklappbare weitere Zellen]`` (ADR-0134: je Zeile ein
    Wert; vorher Zeile 1/Zeile 2 mit ' · ')."""
    return werte_gruppen(block)


# ---------------------------------------------------------------------------
# B-K3 / AC-23: amtliche Warnung eines weiteren Ortes faellt zuletzt weg
# ---------------------------------------------------------------------------

#: SMS-Kuerzel je Grundauswahl-Zeile (von Hand, sms_format.md).
KUERZEL = {"gust": "G", "temperature": "D", "wind_direction": "WD", "wind": "W",
           "precipitation": "R", "rain_probability": "PR", "cloud_total": "CT",
           "sunshine": "SU", "thunder": "TH", "uv_index": "UV"}


def _sms_ort(sms: str, name: str) -> str:
    """#3172 (PO 2026-11-19): die Orte-SMS nennt keine Namen -- der Ort steht
    als ``O{n}`` an seiner Stelle in ``location_ids`` (``ORTSNAMEN``-Folge)."""
    from tests.helpers.orte_sms import orte_teil
    from tests.tdd._compare_kette_fixtures import ORTSNAMEN

    return orte_teil(sms, ORTSNAMEN.index(name) + 1)


def _kuerzel_folge(ortsteil: str) -> list[str]:
    """#3172 (ADR-0125): Kuerzel der Token-Zeile (``TH:-`` -> ``TH``,
    ``WD:SW`` -> ``WD``) bis zum Warnblock ``!``."""
    from tests.helpers.orte_sms import orte_kuerzel

    return [k for k in orte_kuerzel(ortsteil) if k in KUERZEL.values()]


@pytest.mark.parametrize("folge", ["grund", "eigene_sms_liste"])
def test_ac23_warnung_zweiter_ort_faellt_zuletzt_weg(mit, folge):
    """Nur Bozen (zweiter Ort) hat eine Gewitterwarnung. SMS und Premium-SMS
    tragen sie (``!TS``), die Wetterzellen fallen vom Listenende weg."""
    WARN["orte"] = {"loc-bz"}
    liste = [m for m, _ in GRUND]
    layouts = None
    if folge == "eigene_sms_liste":
        liste = ["uv_index", "thunder", "precipitation", "gust", "temperature",
                 "sunshine", "cloud_total", "wind", "rain_probability", "wind_direction"]
        layouts = {"sms": [{"metric_id": m, "enabled": True} for m in liste]}
    soll = [KUERZEL[m] for m in liste]
    for uid, snap in zwei_nutzer(mit, preset(layouts)):
        for kanal in ("sms", "premium_sms"):
            sms = text(snap, kanal)
            assert len(sms) <= 160, sms
            bozen = _sms_ort(sms, "Bozen")
            assert "!TS" in bozen, f"{kanal} ({uid}): Warnung von Bozen fehlt: {sms}"
            for name in ("Innsbruck", "Bozen"):
                ist = _kuerzel_folge(_sms_ort(sms, name))
                assert len(ist) >= 3, f"{kanal}: {name} unnoetig leer gekuerzt: {sms}"
                assert ist == soll[:len(ist)], (
                    f"{kanal}: {name} kuerzt nicht vom Listenende: {ist} vs {soll}")
            # #3122 B5: der Kopf heisst "Orte TT.MM.:" -- gemeint ist der Ueberlauf " +k Orte".
            assert not re.search(r"\+\d+ Orte", sms), f"kein Ort darf ganz wegfallen: {sms}"


def test_ac23_ohne_warnung_bleibt_kuerzung_wie_bisher(mit):
    """Gegenprobe ohne Warnung. #3047 Runde 7 p8 (Tech-Lead-Entscheidung zu
    AC-23, ADR-0095 -- ein Vergleich braucht mehrere Orte) loest die fruehere
    Erwartung "erster Ort voll, weitere als ``+k Orte``" ab: auch ohne Warnung
    werden zuerst die Zellen aller Orte vom Listenende gekuerzt, beide Orte
    bleiben sichtbar."""
    soll = [KUERZEL[m] for m, _ in GRUND]
    for uid, snap in zwei_nutzer(mit, preset()):
        sms = text(snap, "sms")
        assert not re.search(r"\+\d+ Orte", sms), sms
        for name in ("Innsbruck", "Bozen"):
            ist = _kuerzel_folge(_sms_ort(sms, name))
            assert ist and ist == soll[:len(ist)], (name, ist, sms)
        assert text(snap, "premium_sms") == sms


# ---------------------------------------------------------------------------
# B-K5 / AC-24: Orte-Telegram, Zeilen ab Platz 8 in einer zweiten Zeile
# ---------------------------------------------------------------------------

#: Telegram-Zellbeschriftung je Zeile (von Hand, DE/EN).
TG_DE = {"gust": "Böen", "temperature": "Temp", "wind_direction": "Windrichtung", "wind": "Wind",
         "precipitation": "Regen", "rain_probability": "Regenwahrscheinlichkeit",
         "cloud_total": "Wolken", "sunshine": "Sonne", "thunder": "Gewitter", "uv_index": "UV"}
TG_EN = {"gust": "Gusts", "temperature": "Temp", "wind_direction": "Wind direction",
         "wind": "Wind", "precipitation": "Rain", "rain_probability": "Rain probability",
         "cloud_total": "Clouds", "sunshine": "Sun", "thunder": "Thunderstorm", "uv_index": "UV"}


def _beschriftung(zelle: str, namen: dict) -> str:
    treffer = [m for m, n in namen.items() if zelle.startswith(n + " ")]
    return max(treffer, key=lambda m: len(namen[m]))


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac24_telegram_zeilen_ab_8_in_zweiter_zeile(mit, lang):
    """Zehn Zeilen in eigener Folge: sichtbar die ersten sieben und (#3869) die
    auffaelligen der Plaetze 8 bis 10 (Regenwahrscheinlichkeit, Regen), der Rest
    (Wind) aufklappbar; kein Kappungshinweis, nichts faellt weg."""
    liste = ["thunder", "sunshine", "gust", "wind_direction", "uv_index", "cloud_total",
             "temperature", "rain_probability", "wind", "precipitation"]
    p = preset({"telegram": [{"metric_id": m, "enabled": True} for m in liste]})
    namen = TG_DE if lang == "de" else TG_EN
    for uid, snap in zwei_nutzer(mit, p, lang=lang):
        tg = text(snap, "telegram")
        assert "Telegram" not in tg, f"Kappungshinweis darf nicht mehr erscheinen:\n{tg}"
        bloecke = ortsbloecke(tg)
        assert set(bloecke) == {"Innsbruck", "Bozen"}, tg
        for name, block in bloecke.items():
            zeilen = wertezeilen(block)
            ist = [[_beschriftung(c, namen) for c in z] for z in zeilen]
            soll = [liste[:8] + ["precipitation"], ["wind"]]
            assert ist == soll, f"{name}: Folge {ist} != {soll}\n{tg}"


# ---------------------------------------------------------------------------
# B-K6: ausdruecklich leere Kanal-Liste bleibt leer
# ---------------------------------------------------------------------------


def test_k6_leere_kanal_liste_bleibt_leer(mit):
    """``channel_layouts.sms = []`` und ``.telegram = []`` (bewusst leer) ->
    keine Wetterzelle in SMS, Premium-SMS und Telegram (Trip-Semantik)."""
    p = preset({"sms": [], "telegram": []})
    for uid, snap in zwei_nutzer(mit, p):
        for kanal in ("sms", "premium_sms"):
            sms = text(snap, kanal)
            # #3172: kein Wert-Token der Token-Zeile, nur die Ortsnummern (``O1 O2``).
            from tests.helpers.orte_sms import orte_teile, orte_token

            assert orte_teile(sms) and all(orte_token(t) == [] for t in orte_teile(sms)), (
                f"{kanal}: leer bleibt leer: {sms}")
        tg = text(snap, "telegram")
        for block in ortsbloecke(tg).values():
            assert not wertezeilen(block), f"Telegram: leer bleibt leer:\n{tg}"
            # #3840: die Zeilen des gedrehten Ausblicks ("Wind km/h ...") sind keine
            # Wertzeilen der Telegram-Liste -- geprueft wird der Teil davor.
            vor = block[:block.index("3-Tages-Ausblick")] if "3-Tages-Ausblick" in block else block
            assert not any(re.match(r"(Böen|Temp|Wind|Regen|Wolken|Sonne) ", z) for z in vor), tg


def test_k6_gegenprobe_ohne_liste_volle_grundauswahl(mit):
    """Gegenprobe: ohne ``channel_layouts`` gilt die Grundauswahl (nie eingestellt)."""
    for uid, snap in zwei_nutzer(mit, preset()):
        # #3172: Token-Zeile -- Boeen 19 km/h liegen unter Gelb (``G-``).
        assert re.search(r"(?:: | )G-(?: |;|$)", text(snap, "sms")), text(snap, "sms")
        assert "Böen 19 km/h" in text(snap, "telegram")


# ---------------------------------------------------------------------------
# B-K8: Roh/Einfach der Orte-Telegram-Liste (Kettentest)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("einfach", [True, False])
def test_k8_telegram_roh_einfach_je_zeile(mit, einfach):
    """Bewoelkung und Windrichtung in ``channel_layouts.telegram`` auf Einfach
    bzw. Roh; Windstaerke bleibt in beiden Faellen Roh (Zahl)."""
    p = preset({"telegram": [
        {"metric_id": "cloud_total", "enabled": True, "use_friendly_format": einfach},
        {"metric_id": "wind_direction", "enabled": True, "use_friendly_format": einfach},
        {"metric_id": "wind", "enabled": True},
    ]})
    for uid, snap in zwei_nutzer(mit, p):
        tg = text(snap, "telegram")
        zellen = wertezeilen(ortsbloecke(tg)["Innsbruck"])[0]
        wolken, richtung, wind = zellen[:3]
        assert wind == "Wind 11 km/h", tg
        if einfach:
            assert not re.search(r"\d", wolken), f"Wolken Einfach zeigt Zahl: {wolken}"
            assert richtung == "Windrichtung W", f"Windrichtung Einfach: {richtung}"
        else:
            assert wolken == "Wolken 35%", f"Wolken Roh: {wolken}"
            assert richtung == "Windrichtung 250°", f"Windrichtung Roh: {richtung}"


# ---------------------------------------------------------------------------
# B-K7 / AC-24: 3-Tages-Ausblick im Orte-Telegram
# ---------------------------------------------------------------------------

AUSBLICK = ["gust", "temperature", "wind"]


def _ausblick_preset(*, leer: bool = False, **top) -> dict:
    """Ausblick Boeen (Einfach), Temperatur, Wind (Roh); ``leer``: bewusst
    leere Ausblick-Liste. #3237: die Einstellung steht in der Tabelle."""
    from tests.helpers.tabelle_aus_wunsch import orte_wunsch_als_tabelle

    p = preset(**top)
    p["display_config"]["outlook_metrics"] = [] if leer else list(AUSBLICK)
    p["display_config"]["outlook_metric_formats"] = {"gust": True, "temperature": False,
                                                     "wind": False}
    return orte_wunsch_als_tabelle(p)


def _ausblick_zeilen(block: list[str], lang: str) -> list[str]:
    kopf = {"de": "3-Tages-Ausblick", "en": "3-day outlook"}[lang]
    assert kopf in block, f"Ausblick-Kopf fehlt im Ortsblock: {block}"
    return block[block.index(kopf) + 1:]


def _pruefe_ausblick(nachrichten: list[str] | str, lang: str) -> None:
    """#3840/#3869 (gedrehter Ausblick): je Ort drei Tage; Boeen (Einfach) als
    Ampelpunkt ohne Einheit, Temperatur und Wind (Roh, Zahlen) mit Einheit am Namen,
    alle drei als Tabellenzeilen in gespeicherter Folge."""
    from i18n import t
    from tests.helpers.ausblick_gedreht import ausblick_lesen

    if isinstance(nachrichten, str):  # Vorschau: Nachrichten durch Leerzeile getrennt
        nachrichten = nachrichten.split("\n\n")
    orte = [n for n in nachrichten if n.startswith("<b>📍 ")]
    assert orte, f"Vorbedingung: Ort-Nachrichten fehlen: {nachrichten}"
    for n in orte:
        a = ausblick_lesen(n, t("telegram.kopf.ausblick", lang))
        assert len(a.tage) == 3, f"drei Ausblick-Tage erwartet:\n{n}"
        boe, temp, wind = {"de": ("Böen", "Temperatur °", "Wind km/h"),
                           "en": ("Gust", "Temp °", "Wind km/h")}[lang]
        boeen = a.werte(boe)
        assert boeen and len(boeen) == 3 and all(w in ("🟢", "🟡", "🟠", "🔴") for w in boeen), (
            f"Boeen Einfach als Ampelpunkt: {a.tabelle}\n{n}")
        assert boe not in a.klartext, f"Boeen doppelt unter der Tabelle: {a.darunter}"
        for name in (temp, wind):
            werte = a.werte(name)
            assert werte and all(re.search(r"\d", w) for w in werte), f"{name} Roh: {a.tabelle}"
        folge = [next(m for m in (boe, temp, wind) if z.startswith(m + " ")) for z in a.tabelle[1:]]
        assert folge == [{"gust": boe, "temperature": temp, "wind": wind}[m] for m in AUSBLICK], (
            f"Folge: {a.tabelle}")


@pytest.mark.parametrize("lang", ["de", "en"])
def test_k7_ausblick_im_orte_telegram_renderer(mit, lang):
    """Optionen aus dem gespeicherten JSON (echter Loader + Resolver) -> Orte-
    Telegram traegt je Ort den 3-Tages-Ausblick in Trip-Telegram-Form; Folge
    und Roh/Einfach wie gespeichert. Bewusst leere Liste bzw. Schalter aus ->
    kein Ausblick."""
    from output.renderers.comparison import render_compare_telegram
    from services.report_config_resolver import resolve_compare_render_options

    from app.loader import load_all_locations

    leer = _ausblick_preset(leer=True)
    faelle = ((_ausblick_preset(), True), (_ausblick_preset(outlook_enabled=False), False),
              (leer, False))
    for p, soll in faelle:
        for _ in range(2):
            uid = nutzer_anlegen("premium")
            orte_anlegen(uid)
            preset_ablegen(uid, copy.deepcopy(p))
            gespeichert = preset_laden(uid, p["id"])
            opts = resolve_compare_render_options(gespeichert)
            orte = [o for o in load_all_locations(user_id=uid) if o.id in gespeichert["location_ids"]]
            tg = render_compare_telegram(
                _ergebnis(orte, {}), enabled_metrics=opts.enabled_metrics_by_channel["telegram"],
                preset_name=gespeichert["name"], lang=lang,
                metric_formats=opts.metric_formats("telegram"),
                outlook_enabled=opts.outlook_enabled, outlook_metrics=opts.outlook_metrics,
                outlook_metric_formats=opts.outlook_metric_formats, preset=gespeichert,
            )
            if soll:
                _pruefe_ausblick(tg, lang)
            tg = orte_telegram_text(tg)  # ADR-0134: Nachrichtenliste als Klartext
            if not soll:
                assert not any("3-Tages-Ausblick" in z or "3-day outlook" in z for z in tg.splitlines()), tg


def _ausblick_faelle() -> tuple:
    leer = _ausblick_preset(leer=True)
    return ((_ausblick_preset(), True), (_ausblick_preset(outlook_enabled=False), False),
            (leer, False))


@pytest.mark.parametrize("lang", ["de", "en"])
def test_k7_ausblick_im_orte_telegram_kette(mit, lang):
    """B-K7 (AC-24) ueber den echten Versandweg bis zur Transport-Mitschrift:
    Ausblick an -> je Ort drei Tage in gespeicherter Folge und Roh/Einfach;
    Schalter aus bzw. bewusst leere Ausblick-Liste -> kein Ausblick. Zwei Nutzer."""
    for p, soll in _ausblick_faelle():
        for uid, snap in zwei_nutzer(mit, p, lang=lang):
            tg = text(snap, "telegram")
            if soll:
                _pruefe_ausblick([n for s in snap.sendungen("telegram")
                                  if s["parse_mode"] == "HTML" for n in s["body"].split("\n\n")],
                                 lang)
            else:
                assert not any(z.strip() in ("3-Tages-Ausblick", "3-day outlook") for z in tg.splitlines()), tg


@pytest.mark.parametrize("lang", ["de", "en"])
def test_k7_ausblick_in_orte_telegram_vorschau(mit, lang):
    """B-K7 (AC-24): die Telegram-Vorschau des Editors zeigt denselben Ausblick
    wie der Versand (an -> drei Tage je Ort; aus/leere Liste -> keiner). Echter
    Lade- und Renderweg ``ComparePreviewService``, zwei Nutzer."""
    from services.compare_preview_service import ComparePreviewService

    for p, soll in _ausblick_faelle():
        uids = []
        for _ in range(2):
            uid = nutzer_anlegen("premium")
            _sprache(uid, lang)
            orte_anlegen(uid)
            preset_ablegen(uid, copy.deepcopy(p))
            tg = ComparePreviewService().render_all_channels(
                p["id"], user_id=uid, target_date=TARGET_DATE)["telegram"]
            if soll:
                _pruefe_ausblick(tg, lang)
            else:
                assert not any(z.strip() in ("3-Tages-Ausblick", "3-day outlook") for z in tg.splitlines()), tg
            uids.append(uid)
        assert uids[0] != uids[1]


def test_om1_gegenprobe_ohne_ausfall_kein_hinweis(mit):
    """B-OM-1 Gegenprobe (Mail-Klartext derselben Kette): Warndienst erreichbar
    -> kein Hinweis "nicht abrufbar" im Klartext."""
    for uid, snap in zwei_nutzer(mit, preset()):
        plain = snap.sendungen("email")[-1]["plain_text_body"]
        assert "Kette Basis" in plain or "ORTE" in plain, "Vorbedingung: Klartext"
        assert "Amtliche Warnungen aktuell nicht abrufbar" not in plain, plain[:600]


# ---------------------------------------------------------------------------
# Nebenbefund p2b: Orte-Telegram mit Warnung -- keine Roh-Tags beim Nutzer
# ---------------------------------------------------------------------------

#: Ortsnamen mit HTML-Sonderzeichen (Nutzerdaten, muessen wortgetreu ankommen).
SONDERNAMEN = {"loc-ibk": "Inns<b>ruck & Hall", "loc-bz": "Bozen <Süd> & Co"}


def _wie_telegram_anzeigt(sendung: dict) -> str:
    """Was der Nutzer in Telegram sieht (Bot-API-Regeln): ohne ``parse_mode``
    der Text wortgetreu; mit ``HTML`` werden Tags zu Formatierung und Entities
    aufgeloest -- ein rohes ``<``/``&`` ausserhalb von Tag/Entity lehnt die API
    ab (HTTP 400), hier als Fehler."""
    import html as _html

    body = sendung["body"]
    if sendung["parse_mode"] is None:
        return body
    assert sendung["parse_mode"] == "HTML", sendung["parse_mode"]
    ohne_tags = re.sub(r"</?(b|i|u|s|code|pre|a|blockquote)(\s[^>]*)?>", "", body)
    assert "<" not in ohne_tags and not re.search(r"&(?!(amp|lt|gt|quot|#\d+);)", ohne_tags), (
        f"ungueltiges Telegram-HTML (API: 400):\n{body}")
    return _html.unescape(ohne_tags)


@pytest.mark.parametrize("lang", ["de", "en"])
def test_orte_telegram_warnung_ohne_rohe_tags(mit, lang):
    """Ein Ort mit amtlicher Warnung, Ortsnamen mit ``<`` und ``&``: der Nutzer
    sieht im Orte-Telegram die Warnung und beide Namen wortgetreu, aber nie
    ein rohes ``<b>``/``</b>`` oder ``&amp;``. Zwei Nutzer, echter Versandweg
    bis zur Transport-Mitschrift (Text + parse_mode)."""
    from app.loader import save_location
    from app.user import SavedLocation
    from tests.tdd._compare_kette_fixtures import ORTE

    WARN["orte"] = {"loc-bz"}
    p = preset()
    nutzer = []
    for _ in range(2):
        uid = nutzer_anlegen("premium")
        _sprache(uid, lang)
        for lid, (_, lat, lon) in ORTE.items():
            save_location(SavedLocation(id=lid, name=SONDERNAMEN[lid], lat=lat, lon=lon,
                                        elevation_m=1000), user_id=uid)
        preset_ablegen(uid, copy.deepcopy(p))
        mit.leeren()
        briefing_senden(uid, p["id"], settings_fuer(uid))
        # ADR-0134 (#3710): Kopf + je Ort eine HTML-Nachricht, alle an DIESEN Nutzer.
        assert set(mit.empfaenger("telegram")) == {f"chat-{uid}"}
        assert len(mit.sendungen("telegram")) == 1 + len(p["location_ids"])
        sicht = "\n\n".join(_wie_telegram_anzeigt(s) for s in mit.sendungen("telegram"))
        for name in SONDERNAMEN.values():
            assert f"📍 {name}" in sicht.splitlines(), f"Ortsname nicht wortgetreu:\n{sicht}"
        # Warnung steht in der Nachricht ihres Ortes (Ampelpunkt + Name + Zeitraum).
        bozen = sicht.split("📍 Bozen <Süd> & Co", 1)[1].split("📍 ", 1)[0]
        warnkopf = [z for z in bozen.splitlines() if z.startswith(("🟡 ", "🟠 ", "🔴 "))
                    and re.search(r"\d{1,2}[:.]\d{2}|\d{1,2} Uhr", z)]
        assert warnkopf, f"Warnzeile des Ortes fehlt:\n{sicht}"
        assert "<b>" not in sicht.replace("Inns<b>ruck", ""), f"rohe Tags beim Nutzer:\n{sicht}"
        assert "</b>" not in sicht, f"rohe Tags beim Nutzer:\n{sicht}"
        assert "&amp;" not in sicht and "&lt;" not in sicht, f"rohe Entities:\n{sicht}"
        nutzer.append(uid)
    assert nutzer[0] != nutzer[1]
