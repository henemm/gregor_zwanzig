"""Helfer der #3869-Tests (Orte-Telegram, Nachprüfung B1 bis B9).

SPEC: docs/specs/modules/telegram_orte_nachpruefung_3869.md

Drei Teile, alle ohne Kenntnis des Telegram-Codes:

* **Wetter** als echte DTOs: Zieltag Di 15.12.2026, Ausblick Mi bis Fr, Ortszeit
  Europe/Vienna (UTC+1), jede Größe je Stunde mit eigenem Wert (eine falsche
  Zuordnung von Stunde oder Spalte fällt auf).
* **Rendern** über den echten Einstieg: ``compare_kanaltexte_rendern`` (Telegram)
  und ``compare_email_rendern`` (HTML-Mail desselben Abos = Orakel).
* **Leser**: Telegram-Nachricht in Text, ``<pre>`` und aufklappbaren Block zerlegt,
  Tabellenzellen nach Anzeigeposition (Emoji zählt doppelt); Mail-Tabellen mit
  Ampelpunkten als 🟢🟡🟠🔴 nach der Kreisfarbe.

Kein Mock()/patch().
"""
from __future__ import annotations

import copy
import dataclasses
import html
import re
from datetime import date, datetime, timedelta
from html.parser import HTMLParser

from freezegun import freeze_time

from tests.helpers.ausblick_gedreht import _enden
from tests.tdd._telegram_orte_fixtures import ALLE_PAARE, preset

ZIELTAG = date(2026, 12, 15)  # Dienstag
JETZT = "2026-12-15T05:00:00+00:00"
TAGE = {"de": ["Mi", "Do", "Fr"], "en": ["Wed", "Thu", "Fri"]}
ZEIT = {"de": "Zt", "en": "Hr"}
BREITE = 32
PUNKTE = "🟢🟡🟠🔴"

#: Katalog-Kennung -> Tabellen-Kürzel (wörtlich, Spec B5); ohne Windrichtung,
#: die in der Wind-Spalte steht. Alle im Stundenverlauf wählbaren Größen.
KUERZEL = {
    "temperature": "T", "wind_chill": "TF", "wind": "W", "gust": "G", "rain_probability": "PR",
    "precipitation": "R", "thunder": "TH", "cloud_total": "CT", "uv_index": "UV",
    "cloud_low": "CL", "cloud_mid": "CM", "cloud_high": "CH", "humidity": "HU",
    "precip_type": "PT", "dewpoint": "DP", "visibility": "VS", "snowfall_limit": "SL",
    "freezing_level": "FZ", "pressure": "HP", "snow_depth": "SD", "fresh_snow": "NS24+",
}
#: Feld des Datenpunkts je Größe.
FELD = {
    "temperature": "t2m_c", "wind_chill": "wind_chill_c", "wind": "wind10m_kmh",
    "gust": "gust_kmh", "rain_probability": "pop_pct", "precipitation": "precip_1h_mm",
    "thunder": "thunder_level", "cloud_total": "cloud_total_pct", "uv_index": "uv_index",
    "cloud_low": "cloud_low_pct", "cloud_mid": "cloud_mid_pct", "cloud_high": "cloud_high_pct",
    "humidity": "humidity_pct", "precip_type": "precip_type", "dewpoint": "dewpoint_c",
    "visibility": "visibility_m", "snowfall_limit": "snowfall_limit_m",
    "freezing_level": "freezing_level_m", "pressure": "pressure_msl_hpa",
    "snow_depth": "snow_depth_cm", "fresh_snow": "snow_new_24h_cm",
}
#: 17 Größen mit Stundenwert (Windrichtung steckt in der Wind-Spalte).
SIEBZEHN_STUNDEN = [
    "wind_chill", "wind", "wind_direction", "gust", "rain_probability", "precipitation",
    "thunder", "cloud_total", "uv_index", "cloud_low", "cloud_mid", "cloud_high", "humidity",
    "precip_type", "dewpoint", "visibility", "temperature",
]
ALLE_STUNDEN = list(KUERZEL) + ["wind_direction"]
STELLEN = ("email", "telegram", "hourly", "outlook")
#: Größen mit eigener Einfach-Form im Stundenverlauf.
EINFACH_STUNDEN = ("wind", "gust", "precipitation", "rain_probability",
                   "cloud_total", "cloud_low", "cloud_mid", "cloud_high")


# ---------------------------------------------------------------------------
# Wetter (echte DTOs)
# ---------------------------------------------------------------------------


def punkt(tag: date, stunde: int, versatz: int = 0, **extra):
    """Datenpunkt zur ORTSZEIT-Stunde ``stunde`` (DTO-Zeit = naive UTC)."""
    from app.models import ForecastDataPoint, PrecipType, ThunderLevel

    h = stunde
    werte = dict(
        ts=datetime(tag.year, tag.month, tag.day) + timedelta(hours=stunde - 1),
        t2m_c=2.0 + versatz + h % 7, wind_chill_c=-4.0 + versatz + h % 5,
        wind10m_kmh=11.0 + h, wind_direction_deg=(200 + 10 * h) % 360, gust_kmh=23.0 + 2 * h,
        pop_pct=5 + 3 * h, precip_1h_mm=round(0.1 * (h % 6), 1), cloud_total_pct=20 + 3 * h,
        cloud_low_pct=10 + 2 * h, cloud_mid_pct=30 + h, cloud_high_pct=100 - h,
        humidity_pct=60 + h, dewpoint_c=-1.0 + h % 3, uv_index=float(h % 4),
        visibility_m=9000 + 100 * h, pressure_msl_hpa=1001.0 + h, freezing_level_m=2000 + 10 * h,
        snowfall_limit_m=1700 + 10 * h, snow_depth_cm=20.0 + h, snow_new_24h_cm=1.0 + h % 9,
        precip_type=PrecipType.RAIN, thunder_level=ThunderLevel.NONE,
    )
    werte.update(extra)
    return ForecastDataPoint(**werte)


def stunden(von: int = 6, bis: int = 23, versatz: int = 0, je=None, **fest) -> list:
    """Stundenreihe ``von``..``bis`` (Ortszeit, ``bis`` > 23 läuft in den Folgetag);
    ``je(h)`` liefert Felder je Stunde, ``fest`` gilt für alle."""
    return [punkt(ZIELTAG + timedelta(days=h // 24), h % 24, versatz,
                  **{**fest, **(je(h) if je else {})}) for h in range(von, bis + 1)]


def ausblick(versatz: int = 0, je=None, **fest) -> list:
    """Drei Ausblick-Tage (Mi, Do, Fr), je acht Stunden; ``je(tag_index, h)``."""
    return [punkt(ZIELTAG + timedelta(days=d + 1), h, versatz,
                  **{**fest, **(je(d, h) if je else {})})
            for d in range(3) for h in range(1, 24, 3)]


def ohne(punkte: list, *mids: str) -> list:
    """Dieselben Punkte ohne die Größen ``mids``."""
    return [dataclasses.replace(p, **{FELD[m]: None for m in mids}) for p in punkte]


def ort(name: str = "Nordheim", index: int = 0, *, hourly=None, outlook=None, **felder):
    """Ein Ort mit allen Tageswerten (``felder`` überschreiben)."""
    from app.user import LocationResult, SavedLocation

    werte = dict(
        temp_max=8.0, temp_min=2.0, wind_max=22.0, gust_max=28.0, sunny_hours=5, cloud_avg=40,
        wind_direction_avg=210, wind_chill_min=-1.0, wind_chill_max=6.0, cloud_low_avg=20,
        cloud_mid_avg=35, cloud_high_avg=10, snow_depth_cm=12.0, snow_new_cm=4.0,
        official_alerts=[],
    )
    werte.update(felder)
    return LocationResult(
        location=SavedLocation(id=f"ort-{index}", name=name, lat=47.2, lon=11.4 + index / 10,
                               elevation_m=600, timezone="Europe/Vienna"),
        hourly_data=stunden() if hourly is None else hourly,
        outlook_hourly_data=ausblick() if outlook is None else outlook, **werte)


def ergebnis(*orte):
    from app.user import ComparisonResult

    # #3900: Fenster ganzer Tag -- die Ausblickpunkte liegen auf 1, 4, ... 22 Uhr.
    return ComparisonResult(locations=list(orte) or [ort()], time_window=(0, 23),
                            target_date=ZIELTAG, created_at=datetime(2026, 12, 15, 5, 0))


# ---------------------------------------------------------------------------
# Abo
# ---------------------------------------------------------------------------


def zeile(mid: str, *, einfach: tuple[str, ...] = (), **orte_) -> dict:
    """Tabellenzeile in Roh, an den Stellen ``einfach`` in Einfach."""
    z = {"metric_id": mid,
         "places": {"email": True, "sms": True, "telegram": True, "hourly": True,
                    "outlook": True, **orte_}}
    # Ausdrücklich Roh: ohne Eintrag gälte für Wolken und Sonne die Einfach-Vorgabe.
    z["formats"] = {s: "simplified" if s in einfach else "raw" for s in STELLEN}
    return z


def abo(zeilen: list, *, ampel: dict | None = None, aktiv: list | None = None, **extra) -> dict:
    """Roh-Preset aus Tabellenzeilen (``dict`` oder Kennung); Grundauswahl = alle
    Auswertungen der Zeilen in Zeilenfolge, ``aktiv`` überschreibt sie."""
    zeilen = [zeile(z) if isinstance(z, str) else z for z in zeilen]
    roh = preset([], extra_zeilen=zeilen, name="Testregion")
    mids = list(dict.fromkeys(z["metric_id"] for z in zeilen))
    paare = aktiv if aktiv is not None else [p for m in mids for p in ALLE_PAARE if p[0] == m]
    roh["display_config"]["active_metrics"] = [
        {"metric_id": m, "aggregation": a} for m, a in paare]
    if ampel is not None:
        roh["display_config"]["ampel"] = ampel
    roh.update(extra)
    return roh


def grenzen(gelb: float, orange: float, rot: float) -> dict:
    """Ampel-Eintrag mit oberen Grenzen."""
    return {"enabled": True, "lower": {"red": None, "orange": None, "yellow": None},
            "upper": {"yellow": gelb, "orange": orange, "red": rot}}


# ---------------------------------------------------------------------------
# Rendern über den echten Einstieg
# ---------------------------------------------------------------------------


def _kontext(roh: dict, result, vortag: dict | None) -> dict:
    from app.ampel import profile_for_template, template_id_for
    from services.report_config_resolver import resolve_compare_render_options

    p = copy.deepcopy(roh)
    return {"opts": resolve_compare_render_options(p), "result": result or ergebnis(), "preset": p,
            "name": p["name"], "vortag": vortag or {}, "target_date": ZIELTAG,
            "profile": profile_for_template(template_id_for(p))}


def telegram(roh: dict, *, result=None, lang: str = "de", vortag: dict | None = None) -> list[str]:
    from services.compare_briefing_aufbau import compare_kanaltexte_rendern

    with freeze_time(JETZT):
        tg = compare_kanaltexte_rendern(_kontext(roh, result, vortag), lang=lang)[1]
    assert isinstance(tg, list) and len(tg) >= 2, f"Vorbedingung: Kopf + Orte erwartet: {tg!r}"
    return tg


def mail_html(roh: dict, *, result=None, lang: str = "de") -> str:
    from services.compare_briefing_aufbau import compare_email_rendern

    with freeze_time(JETZT):
        return compare_email_rendern(_kontext(roh, result, None), lang=lang)[0]


# ---------------------------------------------------------------------------
# Leser der Telegram-Nachricht
# ---------------------------------------------------------------------------


@dataclasses.dataclass
class Teil:
    art: str            # "text" | "pre"
    zeilen: list[str]   # text: HTML-Zeilen, pre: Klartext-Zeilen
    im_block: bool      # im aufklappbaren Block?


def klartext(text: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", text))


def breite(text: str) -> int:
    """Anzeigebreite, Emoji doppelt."""
    return _enden(text)[-1] if text else 0


def teile(nachricht: str) -> list[Teil]:
    """Nachricht in Lesefolge: Textstücke und Tabellen, je mit Lage im Block."""
    out = []
    for stueck in re.split(r"(<blockquote expandable>.*?</blockquote>)", nachricht, flags=re.S):
        block = stueck.startswith("<blockquote")
        inhalt = re.sub(r"</?blockquote[^>]*>", "", stueck)
        for s in re.split(r"(<pre>.*?</pre>)", inhalt, flags=re.S):
            if s.startswith("<pre>"):
                out.append(Teil("pre", html.unescape(s[5:-6]).strip("\n").split("\n"), block))
            elif s.strip("\n"):
                out.append(Teil("text", s.strip("\n").split("\n"), block))
    return out


def sichtbare_zeilen(nachricht: str) -> list[str]:
    """Klartext-Zeilen außerhalb von Tabellen und Block."""
    return [klartext(z) for t in teile(nachricht) if t.art == "text" and not t.im_block
            for z in t.zeilen]


def block_zeilen(nachricht: str) -> list[str]:
    return [klartext(z) for t in teile(nachricht) if t.art == "text" and t.im_block
            for z in t.zeilen]


def tabellen(nachrichten: list[str] | str) -> list[list[str]]:
    liste = [nachrichten] if isinstance(nachrichten, str) else nachrichten
    return [t.zeilen for n in liste for t in teile(n) if t.art == "pre"]


def stundentabellen(nachrichten: list[str] | str, lang: str = "de") -> list[list[str]]:
    return [t for t in tabellen(nachrichten) if t[0].split()[:1] == [ZEIT[lang]]]


def ausblicktabellen(nachrichten: list[str] | str, lang: str = "de") -> list[list[str]]:
    return [t for t in tabellen(nachrichten) if t[0].split() == TAGE[lang]]


def _zellen(zeile_: str, enden: list[int]) -> list[str]:
    pos = _enden(zeile_)
    grenzen_ = [0] + enden
    return ["".join(c for c, p in zip(zeile_, pos) if von < p <= bis).strip()
            for von, bis in zip(grenzen_, enden)]


def lies_stunden(tabelle: list[str]) -> tuple[list[str], dict[str, list[str]]]:
    """(Zeitspalte, {Kürzel: Zellen je Stunde}) nach Spaltenposition des Kopfes
    (rechtsbündig); jedes Zeichen einer Zeile gehört zu genau einer Spalte."""
    kopf = tabelle[0]
    namen, enden, start = kopf.split(), [], 0
    pos = _enden(kopf)
    for n in namen:
        start = kopf.index(n, start) + len(n)
        enden.append(pos[start - 1])
    assert len(set(namen)) == len(namen), f"Kürzel doppelt im Tabellenkopf: {kopf!r}"
    reihen = []
    for z in tabelle[1:]:
        assert breite(z) <= enden[-1], f"Zeile {z!r} ragt über die letzte Spalte von {kopf!r}"
        reihen.append(_zellen(z, enden))
    return [r[0] for r in reihen], {n: [r[i] for r in reihen] for i, n in enumerate(namen) if i}


def lies_ausblick(tabelle: list[str], namen: list[str]) -> list[tuple[str, list[str]]]:
    """[(Zeilenname, Werte Mi Do Fr)] in Lesefolge, je Zeile eine Größe (#3872).
    ``namen``: die erwarteten Zeilennamen; eine Zeile ohne solchen Namen erscheint
    mit ihrem ganzen Text und ohne Werte."""
    kopf = tabelle[0]
    pos, enden, start = _enden(kopf), [], 0
    for tag in kopf.split():
        start = kopf.index(tag, start) + len(tag)
        enden.append(pos[start - 1])
    out = []
    for z in tabelle[1:]:
        name = next((n for n in sorted(namen, key=len, reverse=True)
                     if z.startswith(n + " ")), None)
        if name is None:
            out.append((z.strip(), []))
            continue
        rest = " " * len(name) + z[len(name):]
        assert breite(rest) <= enden[-1], f"Werte ragen über die Tagesspalten: {rest!r}"
        out.append((name, _zellen(rest, enden)))
    return out


def legende(nachricht: str) -> list[str]:
    """Klartext-Zeilen aller aufklappbaren Blöcke der Nachricht."""
    return block_zeilen(nachricht)


# ---------------------------------------------------------------------------
# Leser der HTML-Mail (Orakel)
# ---------------------------------------------------------------------------


class _Tabellen(HTMLParser):
    """Alle Tabellen eines Dokuments als Zellentexte; ein Ampelpunkt (runder
    ``<span>``) wird nach seiner Füllfarbe zu 🟢🟡🟠🔴."""

    def __init__(self, farben: dict[str, str]) -> None:
        super().__init__()
        self.farben, self.stapel, self.fertig = farben, [], []

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.stapel.append([])
        elif tag == "tr" and self.stapel:
            self.stapel[-1].append([])
        elif tag in ("td", "th") and self.stapel and self.stapel[-1]:
            self.stapel[-1][-1].append("")
        elif tag == "span":
            stil = dict(attrs).get("style") or ""
            farbe = re.search(r"border-radius:50%;background:([^;]+);", stil)
            if farbe:
                self.handle_data(self.farben.get(farbe.group(1), "?"))

    def handle_endtag(self, tag):
        if tag == "table" and self.stapel:
            self.fertig.append(self.stapel.pop())

    def handle_data(self, data):
        if self.stapel and self.stapel[-1] and self.stapel[-1][-1]:
            self.stapel[-1][-1][-1] += data


def _mail_tabellen(dokument: str, kopfwort: str) -> list[list[list[str]]]:
    from output.metric_format import _AMPEL_DOT_COLORS

    farben = {_AMPEL_DOT_COLORS[s][0]: p
              for s, p in zip(("green", "yellow", "orange", "red"), PUNKTE)}
    p = _Tabellen(farben)
    p.feed(dokument)
    return [[[c.strip() for c in z] for z in t] for t in p.fertig
            if t and t[0] and t[0][0].strip() == kopfwort]


def mail_stunden(dokument: str, auswahl: list[str], lang: str = "de"
                 ) -> list[tuple[list[str], dict[str, list[str]]]]:
    """Je Ort (Stunden, {Kennung: Telegram-Soll je Stunde}) aus der HTML-Mail:
    ohne ° und %, Ampelpunkt ohne Leerzeichen vor der Windrichtung, Gewitter
    nur mit Stufenwort (Zusätze stehen im Vermerk)."""
    from i18n import t

    spalten = [m for m in auswahl if m != "wind_direction"]
    out = []
    for tab in _mail_tabellen(dokument, t("vergleich.stunden.zeit", lang)):
        assert len(tab[0]) == 1 + len(spalten), (
            f"Vorbedingung Orakel: Mail-Spalten {tab[0]} passen nicht zur Auswahl {spalten}")
        werte = {m: [_soll_zelle(m, z[i]) for z in tab[1:]] for i, m in enumerate(spalten, 1)}
        out.append(([z[0] for z in tab[1:]], werte))
    return out


def _soll_zelle(mid: str, zelle: str) -> str:
    if mid == "thunder":
        return zelle.split(" · ")[0].lstrip("⚡")
    return re.sub(rf"([{PUNKTE}]) ", r"\1", zelle.replace("°", "").replace("%", ""))


#: Zeilennamen des Ausblicks wörtlich: (Name, Einheit), Spec B7 und #3840.
AUSBLICK_NAME = {
    "de": {
        "temperature": ("Temperatur", "°"), "wind_chill": ("Gefühlt", "°"),
        "wind": ("Wind", "km/h"), "wind_direction": ("Richtung", ""), "gust": ("Böen", "km/h"),
        "rain_probability": ("Regen", "%"), "precipitation": ("Regen", "mm"),
        "sunshine": ("Sonne", "h"), "thunder": ("Gewitter", ""), "cloud_total": ("Wolken", "%"),
        "uv_index": ("UV", ""), "cloud_low": ("W. tief", "%"), "cloud_mid": ("W. mitt", "%"),
        "cloud_high": ("W. hoch", "%"), "humidity": ("Feuchte", "%"), "precip_type": ("Art", ""),
        "dewpoint": ("Taupkt", "°"), "visibility": ("Sicht", "km"), "snow_depth": ("Schnee", "cm"),
        "fresh_snow": ("Neuschnee", "cm"), "freezing_level": ("0°-Grenze", "m"),
        "snowfall_limit": ("SF-Grenze", "m"), "pressure": ("Druck", "hPa"),
    },
    "en": {
        "temperature": ("Temp", "°"), "wind_chill": ("Feels", "°"),
        "wind": ("Wind", "km/h"), "wind_direction": ("Direction", ""), "gust": ("Gust", "km/h"),
        "rain_probability": ("Rain", "%"), "precipitation": ("Rain", "mm"),
        "sunshine": ("Sun", "h"), "thunder": ("Thunder", ""), "cloud_total": ("Cloud", "%"),
        "uv_index": ("UV", ""), "cloud_low": ("Cl. low", "%"), "cloud_mid": ("Cl. mid", "%"),
        "cloud_high": ("Cl. high", "%"), "humidity": ("Humidity", "%"), "precip_type": ("Type", ""),
        "dewpoint": ("Dew", "°"), "visibility": ("Visib", "km"), "snow_depth": ("Snow", "cm"),
        "fresh_snow": ("New snow", "cm"), "freezing_level": ("0° level", "m"),
        "snowfall_limit": ("Snow line", "m"), "pressure": ("Press", "hPa"),
    },
}
#: Kurznamen bei Platzmangel (Spec #3872, wörtlich); EN hat keine eigenen.
AUSBLICK_KURZ = {"de": {"Temperatur °": "Temp °", "Gefühlt °": "Gef. °"}, "en": {}}
_EINHEIT_AM_ENDE = re.compile(r"(?<=\d)\s?(?:km/h|mm|hPa|cm|°C|°|%|h|m)$")


def soll_ausblick(mail: dict[str, list[str]], lang: str = "de") -> list[tuple[str, list[str]]]:
    """Soll der Telegram-Ausblickzeilen aus den Zellen der HTML-Mail: Einheit im
    Namen statt in der Zelle; ohne Zahl (Ampelpunkt, Symbol) auch im Namen keine."""
    out = []
    for mid, zellen in mail.items():
        if mid == "thunder":
            werte = [re.split(r" ?@| · ", z)[0].lstrip("⚡") for z in zellen]
        elif mid == "visibility":
            werte = [f"{int(z.removesuffix(' m')) / 1000:.1f}" for z in zellen]
        else:
            werte = [_EINHEIT_AM_ENDE.sub("", z) for z in zellen]
        name, einheit = AUSBLICK_NAME[lang][mid]
        zahl = any(re.search(r"\d", w) for w in werte)
        out.append((f"{name} {einheit}" if einheit and zahl else name, werte))
    return out


def ist_ausblick(nachrichten: list[str] | str, soll: list[tuple[str, list[str]]],
                 lang: str = "de") -> list[tuple[str, list[str]]]:
    """Zeilen der EINEN Ausblick-Tabelle, gelesen mit den Soll-Namen (Windrichtung
    in Rohform darf ihr Gradzeichen tragen, freigegebene Vorschau)."""
    tabs = ausblicktabellen(nachrichten, lang)
    assert len(tabs) == 1, f"genau eine Ausblick-Tabelle erwartet, gefunden {len(tabs)}: {tabs}"
    richtung = AUSBLICK_NAME[lang]["wind_direction"][0]
    return [(n, [w.removesuffix("°") for w in ws] if n == richtung else ws)
            for n, ws in lies_ausblick(tabs[0], [n for n, _w in soll])]


def mail_gewitter(dokument: str, auswahl: list[str], lang: str = "de") -> list[list[str]]:
    """Je Ort die vollen Gewitterzellen der Mail-Stundentabelle."""
    from i18n import t

    i = 1 + [m for m in auswahl if m != "wind_direction"].index("thunder")
    return [[z[i] for z in tab[1:]]
            for tab in _mail_tabellen(dokument, t("vergleich.stunden.zeit", lang))]


def mail_ausblick(dokument: str, auswahl: list[str], lang: str = "de") -> list[dict[str, list[str]]]:
    """Je Ort {Kennung: Zellen Mi Do Fr} der Ausblick-Tabelle der HTML-Mail."""
    from i18n import t

    out = []
    for tab in _mail_tabellen(dokument, t("mail.ausblick.spalte_tag", lang)):
        assert len(tab[0]) == 1 + len(auswahl), (
            f"Vorbedingung Orakel: Mail-Ausblick {tab[0]} passt nicht zur Auswahl {auswahl}")
        out.append({m: [z[i] for z in tab[1:]] for i, m in enumerate(auswahl, 1)})
    return out
