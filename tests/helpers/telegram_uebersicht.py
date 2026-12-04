"""Leser der Trip-Telegram-Uebersicht fuer Bestandstests (#3712, ADR-0136).

Bis #3712 stand die Kurzuebersicht als eigene Bubble ``Kurzübersicht`` mit
Kuerzelzeilen (``G 18-88@15``), danach Fusszeile, Ersatzquellen, Vortag und
Kappungshinweis. Seit #3712 steht sie als Block ``<b>Auf einen Blick</b>`` in
der ERSTEN Nachricht (je Wert ``[Ampelpunkt ]Symbol Label Wert``, Stunde
`` · 15 Uhr`` / `` · 15:00``), die Hinweise im aufklappbaren Block
``Hinweise zu den Daten``.

``kurzuebersicht_text`` liest genau diesen Block und schreibt ihn in die
fruehere Kuerzelform zurueck (Kuerzel = Katalog-``compact_label`` der Groesse,
deren ``Symbol Label`` die Zeile beginnt; Spanne ``lo – hi`` wieder ``lo-hi``,
Stunde wieder ``@hh``). Die Spanne traegt die Stunde nur EINMAL am Ende (am
massgeblichen Ende, Tech-Lead-Vorgabe #3712) -- die fruehere Form
``lo@h-hi@h`` ist daraus nicht mehr ablesbar. So pruefen
die Bestandstests ihre Werte-, Paritaets- und Inhaltsaussagen unveraendert,
nur der Fundort ist neu. Streng: eine Wertzeile ohne bekanntes ``Symbol Label``
bleibt unveraendert stehen (und faellt im Test auf), Werte werden nie
umgerechnet. Das neue Layout selbst pruefen ``tests/tdd/test_3712_*``.
"""
from __future__ import annotations

import html
import re

BLICK = {"de": "Auf einen Blick", "en": "At a glance"}
_TAG = re.compile(r"<[^>]+>")
_PUNKT = re.compile(r"^(?:🟡|🟠|🔴) ")
_STUNDE = re.compile(r" · (\d{1,2})(?: Uhr|:00)")
_BLOCK = re.compile(r"<blockquote expandable>(.*?)</blockquote>", re.S)
_EINHEIT_SCHON_VORHER = {"wind_direction", "sunshine"}


def _klartext(zeile: str) -> str:
    return html.unescape(_TAG.sub("", zeile))


def erste_nachricht(bubbles, lang: str | None = None) -> str:
    """Die Nachricht mit dem Block "Auf einen Blick" ("" wenn keine); mit
    ``lang`` nur die Ueberschrift dieser Sprache (Sprachpruefung bleibt)."""
    texte = [getattr(b, "text", b) for b in bubbles]
    koepfe = {f"<b>{k}</b>" for s, k in BLICK.items() if lang in (None, s)}
    return next((t for t in texte if koepfe & set(_BLOCK.sub("", t).split("\n"))), "")


def _kuerzelform(zeile: str, lang: str) -> str:
    from app.metric_catalog import get_all_metrics

    k = _PUNKT.sub("", _klartext(zeile).strip())
    for m in sorted(get_all_metrics(), key=lambda m: -len(m.label(lang))):
        kopf = f"{m.symbol} {m.label(lang)}"
        if k == kopf or k.startswith(kopf + " "):
            # Spanne "lo – hi" (#3712) -> "lo-hi"; die Stunde steht nur einmal
            # (am massgeblichen Ende) und wird wieder "@hh" angehaengt.
            wert = k[len(kopf):].strip().replace(" – ", "-")
            # Einheit hinter Zahl/Spanne (#3712, Orte-Form) entfaellt in der Kuerzelform.
            # Windrichtung (``250°``) und Sonnenstunden (``0.5 h``) trugen sie schon vorher.
            einheit = m.display_unit or m.unit
            if einheit and m.id not in _EINHEIT_SCHON_VORHER:
                # Eingeschmolzene Windrichtung steht HINTER der Einheit
                # ("20 km/h W", "10 km/h SW – 52 km/h W"); die Kuerzelform
                # behaelt die Richtung ("20 W", "10 SW-52 W").
                wert = re.sub(
                    rf"(?<=\d) ?{re.escape(einheit)}(?=(?: [NOSEW]{{1,3}})?(?: · |-|$))",
                    "", wert)
            wert = _STUNDE.sub(lambda t: f"@{int(t.group(1)):02d}", wert)
            return f"{m.compact_label} {wert}".rstrip()
    return k


def kurzuebersicht_zeilen(bubbles, lang: str | None = None) -> list[str]:
    """Wertzeilen unter "Auf einen Blick" in der frueheren Kuerzelform."""
    text = erste_nachricht(bubbles, lang)
    sicht = _BLOCK.sub("", text).split("\n")
    for lang, kopf in BLICK.items():
        if f"<b>{kopf}</b>" in sicht:
            out = []
            for z in sicht[sicht.index(f"<b>{kopf}</b>") + 1:]:
                if not z.strip():
                    break
                out.append(_kuerzelform(z, lang))
            return out
    return []


def datenhinweise(bubbles) -> list[str]:
    """Klartextzeilen des aufklappbaren Blocks der ersten Nachricht (ohne Kopf)."""
    bloecke = _BLOCK.findall(erste_nachricht(bubbles))
    return [_klartext(z) for z in bloecke[0].split("\n")[1:]] if bloecke else []


def kurzuebersicht_text(bubbles, kopf: str = "Kurzübersicht", lang: str | None = None) -> str:
    """Frueheres Kurzuebersicht-Bild: ``kopf``, Kuerzelzeilen, Leerzeile, Hinweise.

    "" wenn die Nachrichtenliste keinen Block "Auf einen Blick" (mit ``lang``:
    in genau dieser Sprache) traegt."""
    if not erste_nachricht(bubbles, lang):
        return ""
    hinweise = datenhinweise(bubbles)
    zeilen = kurzuebersicht_zeilen(bubbles, lang)
    return "\n".join([kopf, *zeilen] + (["", *hinweise] if hinweise else []))


def ohne_pre(text: str) -> str:
    """Text ohne ``<pre>``-Huelle (#3712: Ausblick als ``<pre>``-Tabelle)."""
    return text.replace("<pre>", "").replace("</pre>", "")


def alte_folge(bubbles) -> list[str]:
    """Nachrichtenliste mit der ersten Nachricht in der frueheren
    Kurzuebersicht-Form (ohne Achtung-Doppel), Rest unveraendert."""
    texte = [getattr(b, "text", b) for b in bubbles]
    erste = erste_nachricht(texte)
    if not erste:
        return texte
    return [kurzuebersicht_text(texte) if t is erste else t for t in texte]


def alte_sicht(text: str, sep: str = "\n=====\n") -> str:
    """Verbundene Nachrichten ``text`` (Trenner ``sep``) mit der ersten Nachricht
    in der frueheren Kurzuebersicht-Form (``alte_folge``)."""
    return sep.join(alte_folge(text.split(sep)))
