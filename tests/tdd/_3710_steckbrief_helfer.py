"""Gemeinsame Helfer der #3710-Tests (Telegram-Orte als Kopf + Steckbrief je Ort).

SPEC: docs/specs/modules/telegram_orte_steckbrief.md

Kein Mock()/patch(): alle Texte kommen aus dem ECHTEN Versand-Einstieg
``compare_briefing_aufbau.compare_kanaltexte_rendern`` (ueber
``tests/tdd/_telegram_orte_fixtures.rendere``). Die erwarteten Werte je Ort kommen
aus der EINEN geteilten Zellen-Quelle der Orte-Renderer
(``comparison._plain_metric_cell``, #1362) -- dieselbe Quelle, aus der auch das
bisherige Einzelnachricht-Format seine Zellen baut ("Menge der Werte alt == neu").
"""
from __future__ import annotations

import copy
import dataclasses
import html
import re
from html.parser import HTMLParser

from freezegun import freeze_time

from tests.helpers.orte_telegram_text import AUSBLICK, STUNDENVERLAUF
from tests.helpers.vergleichs_mail_fixture import JETZT_UTC
from tests.tdd._telegram_orte_fixtures import rendere, voll_result

#: Telegram-HTML (Bot-API) -- nur diese Tags sind im Steckbrief erlaubt.
ERLAUBTE_TAGS = {"b", "strong", "i", "em", "u", "s", "code", "pre", "blockquote", "a", "tg-spoiler"}
AMPELPUNKTE = ("🟡", "🟠", "🔴")
ALLE_PUNKTE = ("🟢",) + AMPELPUNKTE

_BLOCKQUOTE = re.compile(r"<blockquote expandable>(.*?)</blockquote>", re.S)
_TAG = re.compile(r"<[^>]+>")
_STUNDE_NEU = re.compile(r" · \d{1,2}(?: Uhr|:00)")
_STUNDE_ALT = re.compile(r"@\d{1,2}\b")


def nachrichten(roh: dict, *, lang: str = "de", report_type: str | None = None,
                result=None) -> list[str]:
    """Telegram-Kanaltext des echten Versand-Einstiegs als Nachrichtenliste.

    Angenommene Schnittstelle (Spec "Dependencies"): ``compare_kanaltexte_rendern``
    liefert ``(sms: str, telegram: list[str])`` -- Normalstil ``[Kopf, Ort1, ...]``,
    Kurzform ``[sms]``."""
    _sms, tg = rendere(roh, lang=lang, report_type=report_type, result=result)
    assert isinstance(tg, list) and tg and all(isinstance(n, str) for n in tg), (
        "Telegram-Kanaltext muss list[str] sein (Kopf-Nachricht + je Ort eine Nachricht), "
        f"war {type(tg).__name__}: {str(tg)[:160]!r}"
    )
    return tg


def sichtbar(nachricht: str) -> str:
    """Teil der Nachricht ausserhalb des aufklappbaren Blocks."""
    return _BLOCKQUOTE.sub("", nachricht)


def aufklappbar(nachricht: str) -> list[str]:
    """Inhalte aller ``<blockquote expandable>``-Bloecke."""
    return _BLOCKQUOTE.findall(nachricht)


def klartext(text: str) -> str:
    """Tags weg, Entities aufgeloest (so wie der Nutzer es liest)."""
    return html.unescape(_TAG.sub("", text))


def ohne_stunde(text: str) -> str:
    """Stundenmarke beider Formen entfernen (alt ``@14``, neu ``· 14 Uhr``/``· 14:00``)."""
    return _STUNDE_ALT.sub("", _STUNDE_NEU.sub("", text))


def wort(label: str) -> re.Pattern:
    """Label als ganzes Wort ("Regen" trifft nicht "Regenwahrscheinlichkeit")."""
    return re.compile(rf"(?<![\wÄÖÜäöüß]){re.escape(label)}(?![\wÄÖÜäöüß])")


def werte_sichtbar(nachricht: str) -> str:
    """Sichtbarer Teil bis zur ersten Zwischenueberschrift: Ortskopf, Warnungen und
    Wertzeilen. Stundenverlauf (#3840) und der seit #3869 sichtbare Ausblick tragen
    dieselben Namen in ihren Tabellen und zaehlen nicht als Wertzeilen."""
    zeilen = sichtbar(nachricht).split("\n")
    ende = next((i for i, z in enumerate(zeilen) if klartext(z) in STUNDENVERLAUF + AUSBLICK),
                len(zeilen))
    return "\n".join(zeilen[:ende])


def zeile_mit(nachricht: str, label: str) -> str:
    """Die (einzige) sichtbare Wertzeile, deren Klartext ``label`` als Wort traegt."""
    treffer = [z for z in werte_sichtbar(nachricht).split("\n")
               if wort(label).search(klartext(z))]
    assert len(treffer) == 1, (
        f"genau eine sichtbare Zeile mit {label!r} erwartet (ein Wert je Zeile), "
        f"gefunden {len(treffer)}: {treffer!r}\nNachricht:\n{nachricht}"
    )
    return treffer[0]


class _TelegramHtmlPruefer(HTMLParser):
    """Prueft Telegram-HTML: nur erlaubte Tags, ausgeglichen verschachtelt,
    kein rohes ``<``/``&`` im Text (dann waere ein Nutzertext nicht escaped)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.stapel: list[str] = []
        self.fehler: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag not in ERLAUBTE_TAGS:
            self.fehler.append(f"unerlaubter Tag <{tag}>")
        self.stapel.append(tag)

    def handle_endtag(self, tag):
        if not self.stapel or self.stapel[-1] != tag:
            self.fehler.append(f"</{tag}> ohne passenden Start (Stapel {self.stapel})")
            return
        self.stapel.pop()


def html_fehler(nachricht: str) -> list[str]:
    """Liste der HTML-Fehler einer Telegram-Nachricht (leer = gueltig)."""
    pruefer = _TelegramHtmlPruefer()
    pruefer.feed(nachricht)
    pruefer.close()
    fehler = list(pruefer.fehler)
    if pruefer.stapel:
        fehler.append(f"nicht geschlossene Tags: {pruefer.stapel}")
    ohne_tags = _TAG.sub("", nachricht)
    if "<" in ohne_tags or ">" in ohne_tags:
        fehler.append("rohes '<'/'>' im Text (nicht escaped)")
    if re.search(r"&(?!(?:amp|lt|gt|quot|#\d+);)", ohne_tags):
        fehler.append("rohes '&' im Text (nicht escaped)")
    return fehler


def erwartete_zellen(loc_result, roh: dict, *, lang: str = "de") -> list[str]:
    """"Label Wert"-Zellen eines Ortes aus der geteilten Zellen-Quelle, genau so,
    wie der Versand-Einstieg sie bestueckt (Auswahl/Form aus dem Preset, Ampel aus
    dem Preset), ohne Stundenmarke."""
    from app.ampel import resolve_ampel
    from output.renderers import comparison as cmp
    from services.report_config_resolver import resolve_compare_render_options

    preset_ = copy.deepcopy(roh)
    opts = resolve_compare_render_options(preset_)
    enabled = opts.enabled_metrics_by_channel["telegram"]
    ids = list(dict.fromkeys(enabled if enabled is not None else cmp._NIE_EINGESTELLT_IDS))
    formen = opts.metric_formats("telegram") or {}
    ampel = resolve_ampel(preset_)
    with freeze_time(JETZT_UTC):
        summary = cmp._daily_summary(loc_result) if loc_result.hourly_data else None
        zellen = [
            cmp._plain_metric_cell(loc_result, mid, lang, friendly=bool(formen.get(mid)),
                                   ampel=ampel, summary=summary)
            for mid in ids
        ]
    return [ohne_stunde(z) for z in zellen if z is not None]


def result_mit_orten(namen: list[str], *, basis=None):
    """Golden-Wetter mit beliebig vielen Orten (Werte reihum von den drei
    Golden-Orten, Ausblick wie dort), Reihenfolge = ``namen``."""
    from app.user import SavedLocation

    basis = basis or voll_result()
    vorlagen = basis.locations
    orte = []
    for i, name in enumerate(namen):
        v = vorlagen[i % len(vorlagen)]
        ort = SavedLocation(id=f"ort-{i}", name=name, lat=v.location.lat, lon=v.location.lon,
                            elevation_m=v.location.elevation_m, timezone="Europe/Vienna")
        orte.append(dataclasses.replace(v, location=ort))
    return dataclasses.replace(basis, locations=orte)
