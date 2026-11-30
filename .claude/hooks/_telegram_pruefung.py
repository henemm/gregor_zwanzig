#!/usr/bin/env python3
"""Pruefung des Telegram-Briefings (ausfuehrlicher Stil) gegen ein Soll (#3573, S3).

Kontextneutral: ``pruefe_telegram`` bekommt ein Soll (``telegram_soll`` des
Trips; fuer den Orts-Vergleich liefert S4 #3574 ein Soll gleicher Gestalt) und
den Hinweis-Kontext, nichts Trip-Spezifisches ausser dem Katalog-Baustein
``allgemein.telegram_limit.<kontext>``.

Ist kommt allein aus dem tatsaechlich gesendeten Text der Bubbles
(``_kanal_parser``); das Soll nie aus einem Produkt-Resolver (Spiegel-Test-
Verbot). Nutzertexte (Ueberschrift, Zeitspalte, Hinweis) liest die Pruefung aus
dem Katalog in der Kontosprache: das ist die Wahrheit ueber den Wortlaut.

Geprueft (``docs/reference/telegram_format.md`` §2):

* Kurzuebersicht: genau die Zeilen der Telegram-Liste in gespeicherter Folge;
* Segment-Tabelle(n): genau die ersten 7 Zeilen als Spalten, in Folge;
* Hinweis „+N weitere ...“ mit N = Zeilen - 7, nur bei N > 0, im Katalogwortlaut
  der Kontosprache;
* Roh/Einfach je Zeile in Kurzuebersicht und Tabelle (nur Groessen mit zwei
  Telegram-Formen); Windrichtung (Einfach) in der Windzeile;
* Sprache: Ueberschrift der Kurzuebersicht und Kopf der Zeitspalte.
"""
from __future__ import annotations

import html
import re
import sys
from pathlib import Path

_HOOKS = Path(__file__).resolve().parent
_SRC = _HOOKS.parents[1] / "src"
for _p in (str(_HOOKS), str(_SRC)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import _kanal_parser  # noqa: E402
from i18n import t, tn  # noqa: E402

BUBBLE_TRENNER = "\n---\n"
_TAG = re.compile(r"<[^>]+>")
_PRE = re.compile(r"<pre>\n?(.*?)\n?</pre>", re.DOTALL)
#: Zahl, Bereich ``a-b``, Einheit, Stundenmarke ``@hh`` (Kurzuebersicht-Wert).
_ZAHL = r"-?\d+(?:\.\d+)?"
_EINHEIT = r"(?:\s?(?:h|%|°C|°|km/h|mm|m))?"
_NUMERISCH = re.compile(rf"{_ZAHL}{_EINHEIT}(?:-{_ZAHL}{_EINHEIT})?")
_KOMPASS = r"(?:NE|NW|SE|SW|NO|SO|N|E|S|W|O)"
_RICHTUNG_AM_ENDE = re.compile(rf"^(.*\S)\s+{_KOMPASS}$")
_FORM = {True: "Einfach", False: "Roh"}


def bubbles_aus_text(text: str) -> list[str]:
    """Trennt einen Text (``--text-datei``) an Zeilen ``---`` in Bubbles."""
    return [b for b in text.split(BUBBLE_TRENNER)]


def klartext(bubble: str) -> str:
    """Bubble wie der Empfaenger sie liest: ohne Tags, Entities zurueck."""
    return html.unescape(_TAG.sub("", bubble))


def _norm(text: str) -> str:
    return " ".join(text.split())


def kurz_modus(wert: str) -> str | None:
    """``raw`` | ``friendly`` | ``None`` (Platzhalter) fuer den Wert einer
    Kurzuebersicht-Zeile (``45@04``, ``10.5-14.5``, ``0.5 h``, ``wahrscheinlich@04``)."""
    wert = re.sub(r"@\d+", "", wert).strip()
    if wert in ("", "-", "–", "?"):
        return None
    return "raw" if _NUMERISCH.fullmatch(wert) else "friendly"


def _ohne_richtung(wert: str) -> tuple[str, bool]:
    """(Wert ohne angehaengte Himmelsrichtung, Richtung war da)."""
    treffer = _RICHTUNG_AM_ENDE.match(wert)
    if treffer and treffer.group(1).strip():
        return treffer.group(1), True
    return wert, False


# --------------------------------------------------------------------------- #
# Kurzuebersicht
# --------------------------------------------------------------------------- #
def _uebersicht(bubbles: list[str], lang: str) -> tuple[int | None, str | None, list[str]]:
    """(Index, gefundene Ueberschrift, Absaetze der Bubble) der Kurzuebersicht."""
    ueberschriften = {t("telegram.kopf.zusammenfassung", s) for s in ("de", "en")}
    for i, bubble in enumerate(bubbles):
        zeilen = klartext(bubble).split("\n")
        if zeilen and zeilen[0] in ueberschriften:
            return i, zeilen[0], zeilen
    return None, None, []


def _eintraege(zeilen: list[str], bekannt: set[str]) -> tuple[list[tuple[str, str]], list[str]]:
    """(Kuerzel, Wert) je Zeile der Kurzuebersicht und die Absaetze danach.
    Eine Zeile ohne bekanntes Kuerzel setzt die vorige fort (Umbruch bei 56)."""
    eintraege: list[tuple[str, str]] = []
    rest = 1
    for rest, zeile in enumerate(zeilen[1:], start=1):
        if zeile == "":
            break
        kuerzel, _, wert = zeile.partition(" ")
        if kuerzel in bekannt or not eintraege:
            eintraege.append((kuerzel, wert))
        else:
            eintraege[-1] = (eintraege[-1][0], f"{eintraege[-1][1]} {zeile}")
    else:
        rest = len(zeilen)
    absaetze = [_norm(p) for p in "\n".join(zeilen[rest:]).split("\n\n") if p.strip()]
    return eintraege, absaetze


def _pruefe_folge(ist: list[str], soll: list[dict], optional: list[str]) -> list[str]:
    fehler: list[str] = []
    ids = {z["label"]: z["metric_id"] for z in soll}
    erlaubt = set(optional)
    ist = [k for k in ist if k in ids or k not in erlaubt]
    gesehen: set[str] = set()
    for kuerzel in ist:
        if kuerzel not in ids:
            fehler.append(f"Zusaetzliche, nicht gewaehlte Zeile '{kuerzel}' in der Kurzuebersicht")
        elif kuerzel in gesehen:
            fehler.append(f"Zeile {ids[kuerzel]} ('{kuerzel}') steht doppelt in der Kurzuebersicht")
        gesehen.add(kuerzel)
    for z in soll:
        if z["label"] not in gesehen:
            fehler.append(f"Zeile {z['metric_id']} ('{z['label']}') fehlt in der Kurzuebersicht")
    vorhanden = [z for z in soll if z["label"] in gesehen]
    positionen = {k: n for n, k in reversed(list(enumerate(ist)))}
    for a, b in zip(vorhanden, vorhanden[1:]):
        if positionen[b["label"]] < positionen[a["label"]]:
            fehler.append(
                f"Reihenfolge: Zeile {b['metric_id']} ('{b['label']}') steht vor Zeile "
                f"{a['metric_id']} ('{a['label']}'), Soll ist umgekehrt")
            break
    return fehler


def _pruefe_formen(eintraege: list[tuple[str, str]], soll: dict) -> list[str]:
    fehler: list[str] = []
    werte = {k: w for k, w in eintraege}
    wind_wert = werte.get("W")
    ids = [z["metric_id"] for z in soll["zeilen"]]
    if wind_wert is not None and "wind" in ids:
        _rest, mit = _ohne_richtung(wind_wert)
        if soll["verschmolzen"] and not mit:
            fehler.append("Zeile wind ('W'): Windrichtung fehlt in der Windzeile "
                          "(wind_direction ist Einfach und steckt in der Windzeile)")
        if not soll["verschmolzen"] and "wind_direction" in ids and mit:
            fehler.append("Zeile wind ('W'): Windrichtung steckt in der Windzeile, obwohl "
                          "wind_direction (Roh) eine eigene Zeile hat")
    for z in soll["zeilen"]:
        if z["einfach"] is None or z["label"] not in werte:
            continue
        wert = werte[z["label"]]
        if z["metric_id"] == "wind":
            wert = _ohne_richtung(wert)[0]
        modus = kurz_modus(wert)
        if modus is not None and (modus == "friendly") != z["einfach"]:
            fehler.append(
                f"Zeile {z['metric_id']} ('{z['label']}'): {_FORM[modus == 'friendly']} statt "
                f"{_FORM[z['einfach']]} (Kurzuebersicht, Wert '{werte[z['label']]}')")
    return fehler


def _pruefe_hinweis(absaetze: list[str], soll: dict, lang: str, kontext: str) -> list[str]:
    fehler: list[str] = []
    n = soll["weitere"]
    ist = [a for a in absaetze if a.startswith("…")]
    if n > 0:
        erwartet = _norm(tn(f"allgemein.telegram_limit.{kontext}", n, lang))
        if not ist:
            fehler.append(f"Hinweis fehlt: {n} Zeile(n) ueber dem Tabellenlimit, erwartet "
                          f"'{erwartet}' (Katalog, Sprache {lang})")
        elif ist != [erwartet]:
            fehler.append(f"Hinweis weicht ab: '{' '.join(ist)}' statt '{erwartet}' "
                          f"(+{n} weitere, Kontosprache {lang})")
    elif ist:
        fehler.append(f"Hinweis '{' '.join(ist)}' steht im Text, obwohl alle Zeilen in der "
                      "Tabelle Platz haben (kein Hinweis erwartet)")
    return fehler


# --------------------------------------------------------------------------- #
# Segment-Tabellen
# --------------------------------------------------------------------------- #
def _pruefe_tabelle(zeilen: list[str], soll: dict, lang: str, nr: int) -> tuple[list[str], list[str]]:
    fehler: list[str] = []
    hinweise: list[str] = []
    labels, daten = _kanal_parser.telegram_tabelle(zeilen)
    wo = f"Tabelle {nr}"
    zeit = t("telegram.tabelle.zeit", lang)
    if labels[0] != zeit:
        fehler.append(f"Sprache: {wo}, Kopf der Zeitspalte '{labels[0]}' statt '{zeit}' "
                      f"(Kontosprache {lang})")
    ist, erwartet = labels[1:], soll["tabelle"]
    ids = {z["label"]: z["metric_id"] for z in soll["zeilen"]}
    if ist != erwartet:
        umbrochen = (ist == erwartet[:len(ist)] and len(zeilen) > 1
                     and zeilen[1].split() == erwartet[len(ist):])
        if umbrochen:
            hinweise.append(f"{wo}: Kopfzeile vom Renderer auf 32 Zeichen umbrochen, Spalten "
                            "nicht geprueft")
            return fehler, hinweise
        neu: list[str] = []
        for k in [k for k in ist if k not in erwartet]:
            neu.append(f"{wo}: Spalte '{k}' ({_kanal_parser._COMPACT_LABEL_ZU_ID.get(k, k)}) "
                       f"gehoert nicht in die Tabelle (nur die ersten "
                       f"{_kanal_parser.TELEGRAM_TABELLEN_SPALTEN} Zeilen der Liste)")
        for k in [k for k in erwartet if k not in ist]:
            neu.append(f"{wo}: Spalte '{k}' ({ids[k]}) fehlt in der Tabelle")
        if not neu:
            neu.append(f"{wo}: Spaltenfolge {ist} statt {erwartet}")
        return fehler + neu, hinweise
    for z in soll["zeilen"][:len(erwartet)]:
        if z["einfach"] is None:
            continue
        spalte = ist.index(z["label"]) + 1
        for zellen in daten:
            zelle = zellen[spalte]
            if z["metric_id"] == "wind":
                zelle = _ohne_richtung(zelle)[0]
            modus = _kanal_parser._zell_modus(zelle.rstrip("°"))  # Windrichtung Roh: 250°
            if modus is not None and (modus == "friendly") != z["einfach"]:
                fehler.append(f"Zeile {z['metric_id']} ('{z['label']}'): "
                              f"{_FORM[modus == 'friendly']} statt {_FORM[z['einfach']]} "
                              f"({wo}, Zelle '{zelle}')")
                break
    return fehler, hinweise


# --------------------------------------------------------------------------- #
# Gesamtpruefung
# --------------------------------------------------------------------------- #
def pruefe_telegram(bubbles: list[str], soll: dict, lang: str,
                    kontext: str = "route") -> tuple[list[str], list[str]]:
    """(Verstoesse, Hinweise) des ausfuehrlichen Telegram-Briefings."""
    fehler: list[str] = []
    hinweise: list[str] = []
    i, ueberschrift, zeilen = _uebersicht(bubbles, lang)
    if i is None:
        erwartet = " / ".join(t("telegram.kopf.zusammenfassung", s) for s in ("de", "en"))
        return [f"Keine Kurzuebersicht in den Bubbles (Ueberschrift {erwartet})"], hinweise
    richtig = t("telegram.kopf.zusammenfassung", lang)
    if ueberschrift != richtig:
        fehler.append(f"Sprache: Ueberschrift der Kurzuebersicht '{ueberschrift}' statt "
                      f"'{richtig}' (Kontosprache {lang})")
    bekannt = set(_kanal_parser.TELEGRAM_KUERZEL.values())
    eintraege, absaetze = _eintraege(zeilen, bekannt)
    fehler += _pruefe_folge([k for k, _w in eintraege], soll["zeilen"], soll["optional"])
    fehler += _pruefe_formen(eintraege, soll)
    fehler += _pruefe_hinweis(absaetze, soll, lang, kontext)
    tabellen = [_PRE.search(b) for b in bubbles]
    tabellen = [html.unescape(m.group(1)).split("\n") for m in tabellen if m]
    if not tabellen and soll["tabelle"]:
        fehler.append("Keine Segment-Tabelle in den Bubbles (Spalten erwartet: "
                      f"{', '.join(soll['tabelle'])})")
    for nr, tab in enumerate(tabellen, start=1):
        f, h = _pruefe_tabelle(tab, soll, lang, nr)
        fehler += f
        hinweise += h
    return fehler, hinweise
