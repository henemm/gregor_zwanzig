"""Leser des gedrehten Telegram-Ausblicks (#3840, Entwurf A) fuer Alt-Tests.

Form (``narrow._ausblick_gedreht``): ``<pre>``-Tabelle mit Kopf = Tag-Kuerzel,
je Groesse eine Zeile ``Name [Einheit]`` mit den Tageswerten rechtsbuendig
(Ausrichtung nach Anzeigebreite); darunter Klartext-Zeilen
``Name: Tag Wert · Tag Wert`` (Wortwerte/zu breite Werte), ``ohne Wert: ...``
und ``Tag ↳ Vermerk``. Unabhaengig vom Renderer-Code gebaut (eigene
Anzeigebreite), damit er als Orakel taugt. Kein Mock.
"""
from __future__ import annotations

import html
import re
import unicodedata
from dataclasses import dataclass

_PRE = re.compile(r"<pre>(.*?)</pre>(.*)", re.S)
_TAG = re.compile(r"<[^>]+>")


def _enden(text: str) -> list[int]:
    """Anzeigespalte nach jedem Zeichen (Wide/Fullwidth 2, U+FE0F macht das
    Zeichen davor breit und zaehlt selbst 0, ZWJ/kombinierend 0)."""
    pos, vorher, out = 0, 0, []
    for ch in text:
        if ch == "️":
            if vorher == 1:
                pos += 1
            vorher = 2
        elif ch != "‍" and not unicodedata.combining(ch):
            vorher = 2 if unicodedata.east_asian_width(ch) in "WF" else 1
            pos += vorher
        out.append(pos)
    return out


def _nach_spalten(zeile: str, enden: list[int]) -> list[str]:
    """Zellen einer Wertezeile nach den Anzeigespalten der Tageskoepfe."""
    pos = _enden(zeile)
    return ["".join(ch for ch, p in zip(zeile, pos) if von < p <= bis)
            for von, bis in zip([0] + enden, enden)]


def namen_einzeilig(tabelle: list[str], namen: frozenset[str] = frozenset()) -> list[str]:
    """Tabelle mit jedem Zeilennamen vor seinen Werten: steht er seit #3869 allein
    (er passte nicht vor breite Werte), folgen sie eingerueckt in der naechsten Zeile.
    ``namen``: bekannte Zeilennamen, falls der Aufrufer die Einrueckung schon entfernt hat."""
    out = tabelle[:1]
    for z in tabelle[1:]:
        if len(out) > 1 and (z.startswith(" ") or out[-1] in namen):
            out[-1] = f"{out[-1]} {z.strip()}"
        else:
            out.append(z)
    return out


@dataclass
class Ausblick:
    tage: list[str]
    tabelle: list[str]           # Klartext-Zeilen der <pre>-Tabelle (Kopf zuerst)
    darunter: list[str]          # nicht-leere Klartext-Zeilen nach der Tabelle
    klartext: dict[str, list[str]]  # {Name: Werte je Tag} der Zeilen "Name: Tag Wert · ..."

    def werte(self, name: str) -> list[str] | None:
        """Tageswerte der Tabellenzeile mit Zeilennamen ``name`` (inkl. Einheit)."""
        if not self.tabelle:
            return None
        kopf = self.tabelle[0]
        k_enden = _enden(kopf)
        tag_enden, start = [], 0
        for tag in self.tage:
            i = kopf.index(tag, start)
            start = i + len(tag)
            tag_enden.append(k_enden[start - 1])
        zeilen = namen_einzeilig(self.tabelle)[1:]
        treffer = [z for z in zeilen if z.startswith(name + " ")]
        if not treffer:
            return None
        assert len(treffer) == 1, f"Zeilenname {name!r} mehrfach: {treffer}"
        zeile = treffer[0]
        if zeile not in self.tabelle:  # Name in eigener Zeile: Werte in der naechsten (#3869)
            i = self.tabelle.index(name)
            return [w.strip() for w in _nach_spalten(self.tabelle[i + 1], tag_enden)]
        z_enden = _enden(zeile)
        grenzen = [z_enden[len(name) - 1]] + tag_enden
        return ["".join(ch for ch, p in zip(zeile, z_enden) if von < p <= bis).strip()
                for von, bis in zip(grenzen, tag_enden)]


def ausblick_lesen(nachricht: str, kopf: str, tage: list[str] | None = None) -> Ausblick:
    """Gedrehter Ausblick nach der Ueberschrift ``kopf`` (Klartext) in einer
    Telegram-HTML-Nachricht. ``tage``: erwartete Tag-Kuerzel -- nur dann ist ein
    Ausblick ohne Tabelle lesbar (#3869: alle Werte stehen darunter)."""
    rest = nachricht[nachricht.index(html.escape(kopf, quote=False)):]
    m = _PRE.search(rest)
    if m is None and tage:
        danach = [z for z in html.unescape(_TAG.sub("", rest)).split("\n")[1:] if z.strip()]
        return Ausblick(tage, [], danach, _klartext_zeilen(danach, tage))
    assert m, f"gedrehter Ausblick ohne <pre>-Tabelle: {rest[:200]!r}"
    tabelle = html.unescape(m.group(1)).split("\n")
    danach = html.unescape(_TAG.sub("", re.split(r"</?blockquote", m.group(2))[0])).split("\n")
    tage = tabelle[0].split()
    danach = [z for z in danach if z.strip()]
    return Ausblick(tage, tabelle, danach, _klartext_zeilen(danach, tage))


def _klartext_zeilen(danach: list[str], tage: list[str]) -> dict[str, list[str]]:
    """``Name: Tag Wert · Tag Wert`` (ggf. umbrochen) -> {Name: Werte je Tag}."""
    out: dict[str, list[str]] = {}
    aktuell = None
    for z in (z.strip() for z in danach):
        if "↳" in z:
            aktuell = None
            continue
        kopf = re.match(r"^([^:·]+): (\S+) ", z)
        if kopf and kopf.group(2) in tage:
            aktuell = kopf.group(1)
            out[aktuell] = []
            z = z[len(aktuell) + 2:]
        elif aktuell is None or z.split(" ")[0] not in tage:
            aktuell = None
            continue
        for teil in z.split(" · "):
            tag, _, wert = teil.partition(" ")
            if tag in tage:
                out[aktuell].append(wert)
    return out


def _namen_je_metrik(lang: str) -> list[tuple[str, str]]:
    """(Zeilenname, metric_id) aller moeglichen Zeilennamen, laengste zuerst:
    Katalogname mit/ohne Einheit (``telegram.ausblick_zeile.*``) und volles Label."""
    from app.metric_catalog import _METRICS
    from i18n import t

    namen = []
    for m in _METRICS:
        namen.append((m.label(lang), m.id))
        if m.ausblick_einheit is not None:
            kurz = t(f"telegram.ausblick_zeile.{m.id}", lang)
            namen.append((kurz, m.id))
            if m.ausblick_einheit:
                namen.append((f"{kurz} {m.ausblick_einheit}", m.id))
    return sorted(namen, key=lambda p: -len(p[0]))


def _werte_teilen(rest: str, n: int) -> list[str]:
    """Tageswerte einer Tabellenzeile ohne Spaltenpositionen: ``n`` Token, oder
    ``2n`` Token als Paare ``Zahl Einheit`` (``45 cm``)."""
    teile = rest.split()
    if len(teile) == 2 * n:
        return [f"{teile[2 * i]} {teile[2 * i + 1]}" for i in range(n)]
    return teile


def alte_paare(zeilen: list[str], lang: str = "de") -> list[tuple[str, str]]:
    """Gedrehter Ausblick (Klartext-Zeilen ab der Kopfzeile mit den Tagen) als
    Paare ``(col_label, Wert)`` je Tag und Groesse -- die Lesart der Alt-Tests aus
    ``Label: Wert`` (#3840). Tabellenzeilen und Zeilen ``Name: Tag Wert · ...``
    unter der Tabelle zaehlen; "ohne Wert" und ``↳``-Vermerke nicht."""
    from app.metric_catalog import get_metric

    namen = _namen_je_metrik(lang)
    zeilen = namen_einzeilig([z for z in zeilen if z.strip()], frozenset(n for n, _ in namen))
    tage = zeilen[0].split()
    je_metrik: dict[str, list[str]] = {}
    unter = False
    for z in (z.strip() for z in zeilen[1:]):
        if z in ("Weitere Werte", "More values"):
            break  # #3869: der aufklappbare Block folgt dem sichtbaren Ausblick
        if "↳" in z:
            continue
        name_mid = next(((n, m) for n, m in namen if z.startswith(n + ": ")), None)
        if name_mid:
            unter = True
            werte = _klartext_zeilen([z], tage).get(name_mid[0], [])
            je_metrik[name_mid[1]] = werte
            continue
        if unter or z.split(" ", 1)[0] in tage:
            continue  # "ohne Wert", Fortsetzungszeilen
        name_mid = next(((n, m) for n, m in namen if z.startswith(n + " ")), None)
        if name_mid:
            je_metrik[name_mid[1]] = _werte_teilen(z[len(name_mid[0]):], len(tage))
    return [(get_metric(mid).col_label, werte[i])
            for i in range(len(tage)) for mid, werte in je_metrik.items() if i < len(werte)]
