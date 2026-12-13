"""Lese-Helfer fuer das Orte-Telegram im Format ADR-0134 (#3710).

Das Orte-Briefing geht als Nachrichtenliste ``[Kopf, Ort_1, ..., Ort_n]`` in
Telegram-HTML hinaus (Steckbrief je Ort, ein Wert je Zeile, Rest im
``<blockquote expandable>``). Bestandstests, die INHALTE pruefen (welche Orte,
welche Werte, Sprache, Paritaet), lesen die Nachrichten so, wie der Nutzer sie
sieht: Tags weg, Entities aufgeloest, Ampelpunkt vor einer Wertzeile entfernt.

Kein Produktcode wird hier nachgebaut -- nur das Format wird gelesen.
"""
from __future__ import annotations

import html
import re

#: Ampelpunkte vor Wert-/Warnzeilen (``telegram_blocks.AMPEL_PUNKT``).
AMPELPUNKTE = ("🟡", "🟠", "🔴")

_TAG = re.compile(r"<[^>]+>")
_PUNKT_VORN = re.compile(r"^(?:🟡|🟠|🔴|🟢) ")


def klartext(nachricht: str) -> str:
    """Eine Telegram-HTML-Nachricht als Klartext (Tags weg, Entities aufgeloest)."""
    return html.unescape(_TAG.sub("", nachricht))


def orte_telegram_text(nachrichten: list[str] | str) -> str:
    """Nachrichtenliste als EIN Klartext, Nachrichten durch Leerzeile getrennt
    (wie die Kanalvorschau, AC-13). Ein ``str`` (Kurzform/Fehlertext) bleibt."""
    if isinstance(nachrichten, str):
        return nachrichten
    assert isinstance(nachrichten, list) and all(isinstance(n, str) for n in nachrichten), (
        f"Orte-Telegram muss list[str] sein, war {type(nachrichten).__name__}")
    return "\n\n".join(klartext(n) for n in nachrichten)


def _wert_symbole() -> list[str]:
    """Katalog-Symbole der Wertzeilen (``MetricDefinition.symbol``, #3710), laengste zuerst."""
    from app.metric_catalog import _METRICS

    return sorted({m.symbol for m in _METRICS if m.symbol}, key=len, reverse=True)


def ohne_ampelpunkt(zeile: str) -> str:
    """Ampelpunkt und Katalog-Symbol (#3710) am Zeilenanfang entfernen
    (``🟡 💨 Wind 35 km/h`` -> ``Wind 35 km/h``): uebrig bleibt ``Label Wert``."""
    zeile = _PUNKT_VORN.sub("", zeile)
    for symbol in _wert_symbole():
        if zeile.startswith(symbol + " "):
            return zeile[len(symbol) + 1:]
    return zeile


def ort_nachricht(nachrichten: list[str], name: str) -> str:
    """Die Nachricht des Ortes ``name`` (erste Zeile ``📍 name``) als Klartext."""
    treffer = [klartext(n) for n in nachrichten[1:]
               if klartext(n).split("\n", 1)[0].strip() == f"📍 {name}"]
    assert len(treffer) == 1, (
        f"genau eine Nachricht fuer Ort {name!r} erwartet, gefunden {len(treffer)}: "
        f"{[klartext(n).split(chr(10), 1)[0] for n in nachrichten]!r}")
    return treffer[0]


def wertzeilen(nachricht_klartext: str) -> list[str]:
    """Wertzeilen einer Ort-Nachricht (ohne Ortsname, ohne Ampelpunkt), sichtbare
    und aufklappbare in Folge; Leerzeilen entfallen."""
    return [ohne_ampelpunkt(z.strip()) for z in nachricht_klartext.split("\n")[1:] if z.strip()]


#: Kopf des aufklappbaren Wertrests (``vergleich.telegram.weitere_werte``).
WEITERE = ("Weitere Werte", "More values")
#: Kopf des 3-Tages-Ausblicks (``telegram.kopf.ausblick``).
AUSBLICK = ("3-Tages-Ausblick", "3-day outlook")
#: Kopf des sichtbaren Stundenverlaufs (#3840, ``vergleich.telegram.stundenverlauf``
#: + ``ortszeit``); darunter die ``<pre>``-Tabelle (Kopf ``Zt``/``Hr``, je Stunde eine Zeile).
STUNDENVERLAUF = ("Stundenverlauf (Ortszeit)", "Hourly view (local time)")
_STUNDENZEILE = re.compile(r"^(?:Zt|Hr)\b|^\d{2}(?: |$)")


def ohne_stundenverlauf(block: list[str]) -> list[str]:
    """Zeilen eines Ortsblocks ohne den Stundenverlauf (#3840): Ueberschrift und
    die direkt folgenden Tabellenzeilen entfallen, alles andere bleibt."""
    aus, in_tabelle = [], False
    for zeile in block:
        if zeile.strip() in STUNDENVERLAUF:
            in_tabelle = True
            continue
        if in_tabelle and _STUNDENZEILE.match(zeile.strip()):
            continue
        in_tabelle = False
        aus.append(zeile)
    return aus


#: Zeilen eines Ortes, die keine Wertzelle sind (Hinweise).
_HINWEIS = ("ohne Wert:", "no value:", "…", "keine Werte", "no values")


def ortsbloecke(text: str) -> dict[str, list[str]]:
    """Klartext (``orte_telegram_text``) -> {Ortsname: Zeilen der Ort-Nachricht},
    Zeilen ohne Ampelpunkt, ohne Leerzeilen. Ein Ort beginnt mit ``📍 Name``."""
    bloecke: dict[str, list[str]] = {}
    aktuell = None
    for zeile in text.splitlines():
        if zeile.startswith("📍 "):
            aktuell = bloecke.setdefault(zeile[2:].strip(), [])
        elif aktuell is not None and zeile.strip():
            aktuell.append(ohne_ampelpunkt(zeile.strip()))
    return bloecke


def werte_gruppen(block: list[str]) -> list[list[str]]:
    """Wertzellen eines Ortsblocks (ohne amtliche Warnung): ``[sichtbare
    Zellen]`` und -- falls vorhanden -- ``[aufklappbare "Weitere Werte"]``.
    Je Zeile genau eine Zelle; Hinweise, Stundenverlauf (#3840) und Ausblick
    gehoeren nicht dazu."""
    block = ohne_stundenverlauf(block)
    for kopf in AUSBLICK:
        if kopf in block:
            block = block[:block.index(kopf)]
    gruppen: list[list[str]] = [[]]
    for zeile in block:
        if zeile in WEITERE:
            gruppen.append([])
        elif not zeile.startswith(_HINWEIS):
            gruppen[-1].append(zeile)
    return [g for g in gruppen if g]


__all__ = ["AMPELPUNKTE", "AUSBLICK", "STUNDENVERLAUF", "WEITERE", "klartext",
           "ohne_ampelpunkt", "ohne_stundenverlauf",
           "ort_nachricht", "orte_telegram_text", "ortsbloecke", "werte_gruppen", "wertzeilen"]
