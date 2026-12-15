"""Telegram-HTML-Bausteine (ADR-0134, Issue #3710 Scheibe A).

Kontextneutral (Orte heute, Trip/Alarm in den Folge-Scheiben #3712-#3714):
eine Wertzeile je Wert, aufklappbarer Rest, Ausblick als ``<pre>``-Tabelle.
Alle Nutzertexte laufen hier durch EIN Escaping (ADR-0012); der Aufrufer
uebergibt Klartext und bekommt Telegram-HTML (``parse_mode="HTML"``).

SPEC: docs/specs/modules/telegram_orte_steckbrief.md
"""
from __future__ import annotations

import html as _html
import re as _re
from typing import Iterable, Optional

from i18n import Lang, t

#: Ampelpunkt je Stufe; gruen traegt keinen Punkt (Hervorhebung nur ab gelb).
AMPEL_PUNKT = {"yellow": "🟡", "orange": "🟠", "red": "🔴"}

#: In Tabellen (#3869, Entwurf A) steht der Punkt fuer den Wert selbst: auch gruen.
_TABELLEN_PUNKT = {"green": "🟢", **AMPEL_PUNKT}

#: Einzug der zweiten Zeile eines Alarm-Ereignisses (#3713): vier geschuetzte
#: Leerzeichen (U+00A0), damit Telegram den Einzug nicht abschneidet.
EINZUG = "\u00a0" * 4

#: Alte Stundenmarke ``@14`` der Wertzellen und Ausblick-Token.
_AT_STUNDE = _re.compile(r"@(\d{1,2})\b")


def esc(text: str) -> str:
    """Telegram-HTML-Escaping fuer Nutzertexte (``&``, ``<``, ``>``)."""
    return _html.escape(text, quote=False)


def symbol(metric_id: Optional[str]) -> str:
    """Katalog-Symbol (#3710) einer Metrik-Kennung; unbekannt/leer -> "" statt
    Fehler (Nachsicht wie ``alert.render._is_level_metric``). Eine Quelle fuer
    Orte-Steckbrief (#3710) und Alarm-Ereigniszeile (#3713)."""
    if not metric_id:
        return ""
    from app.metric_catalog import get_metric

    try:
        return get_metric(metric_id).symbol or ""
    except KeyError:
        return ""


def stunde(text: str, lang: Lang = "de") -> str:
    """``@14`` -> `` · 14 Uhr`` (DE) bzw. `` · 14:00`` (EN), Klartext."""
    return _AT_STUNDE.sub(
        lambda m: " · " + t("vergleich.telegram.stunde", lang, stunde=int(m.group(1))), text)


def wert_zeile(zelle: str, stufe: Optional[str] = None, *, lang: Lang = "de",
               symbol: str = "") -> str:
    """Eine Wertzeile ``Symbol Label Wert`` (Klartext, ggf. mit ``@h``) als HTML.

    ``symbol`` kommt aus dem Metrik-Katalog (#3710, PO-Regel 2). Ab gelb
    (``stufe`` in ``AMPEL_PUNKT``) ``Ampelpunkt Symbol <b>Label Wert</b>``;
    gruen/ohne Ampel schlicht. Die Stunde steht hinter dem Wert
    (`` · 14 Uhr``), nie als ``@14``."""
    m = _AT_STUNDE.search(zelle)
    kern, rest = (zelle[:m.start()], zelle[m.start():]) if m else (zelle, "")
    rest = esc(stunde(rest, lang))
    vor = f"{symbol} " if symbol else ""
    punkt = AMPEL_PUNKT.get(stufe or "")
    if punkt is None:
        return f"{vor}{esc(kern)}{rest}"
    return f"{punkt} {vor}<b>{esc(kern)}</b>{rest}"


def tabellen_zelle(zelle) -> str:
    """Telegram-Fassung einer ``metric_format.Zelle`` der HTML-Ausgabeart (#3869
    B3): Ampelpunkt als Emoji in IHRER Stufe, sonst der Text. Ohne Stufe (alle
    Grenzen geleert) bleibt das Stufenwort, der Wert geht nicht verloren."""
    if zelle.form != "ampelpunkt":
        return zelle.text
    return _TABELLEN_PUNKT.get(zelle.stufe or "", zelle.text)


def mit_richtung(text: str, kompass: str) -> str:
    """Windrichtung hinter der Wind-Zelle: ``🟡SW``, sonst ``28 SW`` (#3869 B3)."""
    return f"{text}{'' if text in _TABELLEN_PUNKT.values() else ' '}{kompass}"


def warn_zeile(punkt: str, ereignis: str, *zusaetze: str) -> str:
    """Amtliche Warnung als Zeile ``{Ampelpunkt} <b>{Ereignis}</b> · {Zeitraum}``
    (Klartext rein, HTML raus; leere Zusaetze entfallen). Geteilt von Orte-
    Steckbrief und Trip-Achtung-Block (#3712)."""
    rest = "".join(f" · {esc(z)}" for z in zusaetze if z)
    return f"{punkt} <b>{esc(ereignis)}</b>{rest}"


def pre_tabelle(zeilen: Iterable[str], *, lang: Lang = "de") -> str:
    """Monospace-Tabelle (``<pre>``) aus Klartext-Zeilen, Stunden umgestellt."""
    inhalt = "\n".join(stunde(z, lang) for z in zeilen)
    return f"<pre>{esc(inhalt)}</pre>" if inhalt else ""


def aufklappbar(zeilen: Iterable[str]) -> str:
    """Rest als EIN ``<blockquote expandable>`` (HTML-Zeilen); leer -> ""."""
    inhalt = "\n".join(z for z in zeilen if z)
    return f"<blockquote expandable>{inhalt}</blockquote>" if inhalt else ""


__all__ = ["AMPEL_PUNKT", "EINZUG", "aufklappbar", "esc", "mit_richtung", "pre_tabelle", "stunde",
           "symbol", "tabellen_zelle", "warn_zeile", "wert_zeile"]
