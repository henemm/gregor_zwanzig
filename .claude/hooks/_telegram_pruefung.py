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

* „Auf einen Blick“ in der ersten Nachricht (#3712, ADR-0136): genau die Zeilen
  der Telegram-Liste in gespeicherter Folge, je Zeile „Symbol Label Wert“;
* Achtung-Block: genau die Wertzeilen ab gelb, Zeichen fuer Zeichen wie unter
  „Auf einen Blick“ (sonst „✅ nichts Auffälliges“);
* Segment-Tabelle(n): genau die ersten 7 Zeilen als Spalten, in Folge (der
  Ausblick ist keine Segment-Tabelle);
* Hinweis „+N weitere ...“ mit N = Zeilen - 7, nur bei N > 0, im Katalogwortlaut
  der Kontosprache, im aufklappbaren Block „Hinweise zu den Daten“;
* Roh/Einfach je Zeile in der Uebersicht und Tabelle (nur Groessen mit zwei
  Telegram-Formen); Windrichtung (Einfach) in der Windzeile;
* Sprache: Ueberschriften der ersten Nachricht und Kopf der Zeitspalte.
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
#: Einheiten wie der Orte-Steckbrief (#3712: auch Trip-Wertzeilen tragen sie).
_EINHEIT = r"(?:\s?(?:h|%|°C|°|km/h|km|mm|cm|m|hPa|J/kg))?"
#: Spanne alt ``10-14`` (Kurzform) bzw. ``10 – 14`` ("Auf einen Blick", #3712).
_NUMERISCH = re.compile(rf"{_ZAHL}{_EINHEIT}(?:(?:-| – ){_ZAHL}{_EINHEIT})?")
_KOMPASS = r"(?:NE|NW|SE|SW|NO|SO|N|E|S|W|O)"
_RICHTUNG_AM_ENDE = re.compile(rf"^(.*\S)\s+{_KOMPASS}$")
_FORM = {True: "Einfach", False: "Roh"}
#: Aufklappbarer Block der ersten Nachricht (#3712).
_BLOCK = re.compile(r"<blockquote expandable>(.*?)</blockquote>", re.DOTALL)
#: Stunde der Wertzeile (`` · 14 Uhr`` / `` · 14:00``), statt der alten Marke ``@14``.
_STUNDE = re.compile(r" · \d{1,2}(?: Uhr|:00)")
#: Warnzeile im Achtung-Block: ``Ampelpunkt <b>Ereignis</b> ...``.
_WARNZEILE = re.compile(r"^(?:🟡|🟠|🔴) <b>")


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
# Erste Nachricht: „Auf einen Blick", Achtung, Datenhinweise (#3712, ADR-0136)
# --------------------------------------------------------------------------- #
def _fett(key: str, lang: str) -> str:
    return f"<b>{html.escape(t(key, lang), quote=False)}</b>"


def _erste(bubbles: list[str]) -> tuple[int | None, str | None, list[str], list[str]]:
    """(Index, Sprache der Ueberschrift, sichtbare HTML-Zeilen, Klartextzeilen des
    aufklappbaren Blocks) der Nachricht mit dem Block „Auf einen Blick"."""
    for i, bubble in enumerate(bubbles):
        sicht = _BLOCK.sub("", bubble).split("\n")
        for sprache in ("de", "en"):
            if _fett("telegram.kopf.blick", sprache) in sicht:
                bloecke = _BLOCK.findall(bubble)
                block = klartext(bloecke[0]).split("\n") if bloecke else []
                return i, sprache, sicht, block
    return None, None, [], []


def _eintraege(sicht: list[str], sprache: str) -> list[tuple[str, str, str, str | None]]:
    """(Kuerzel, Wert ohne Stunde, HTML-Zeile, Ampelpunkt) je Wertzeile unter
    „Auf einen Blick" (bis zur Leerzeile). Eine Zeile ohne passendes ``Symbol
    Label`` steht mit ihrem Klartext als Kuerzel da (-> „zusaetzliche Zeile")."""
    start = sicht.index(_fett("telegram.kopf.blick", sprache)) + 1
    eintraege = []
    for zeile in sicht[start:]:
        if not zeile.strip():
            break
        treffer = _kanal_parser.trip_wertzeile(zeile, sprache)
        if treffer is None:
            eintraege.append((klartext(zeile).strip(), "", zeile, None))
            continue
        mid, wert, punkt = treffer
        eintraege.append((_kanal_parser.TELEGRAM_KUERZEL[mid], _STUNDE.sub("", wert), zeile, punkt))
    return eintraege


def _achtung_block(sicht: list[str], lang: str) -> tuple[str | None, list[str]]:
    """(Ueberschrift oder ``None``, Zeilen) des Achtung-Blocks (bis zur Leerzeile)."""
    koepfe = {_fett("telegram.kopf.achtung", s) for s in ("de", "en")}
    i = next((n for n, z in enumerate(sicht) if z in koepfe), None)
    if i is None:
        return None, []
    zeilen = []
    for zeile in sicht[i + 1:]:
        if not zeile.strip():
            break
        zeilen.append(zeile)
    return sicht[i], zeilen


def _pruefe_achtung(sicht: list[str], eintraege: list, lang: str) -> list[str]:
    """Der Achtung-Block traegt GENAU die Wertzeilen ab gelb, Zeichen fuer Zeichen
    wie unter „Auf einen Blick" (dahinter nur `` · Segmente``); Warnzeilen
    (``Punkt <b>Ereignis</b>``) duerfen folgen. Ohne beides ``✅ nichts Auffälliges``."""
    kopf, zeilen = _achtung_block(sicht, lang)
    werte = [z for z in zeilen if not _WARNZEILE.match(z)]
    gelb = [e[2] for e in eintraege if e[3]]
    fehler = []
    if kopf is not None and kopf != _fett("telegram.kopf.achtung", lang):
        fehler.append(f"Sprache: Ueberschrift '{klartext(kopf)}' statt "
                      f"'{t('telegram.kopf.achtung', lang)}' (Kontosprache {lang})")
    if kopf is None and not any(z.strip() == html.escape(t("telegram.achtung.ruhig", lang),
                                                          quote=False) for z in sicht):
        fehler.append("Weder Achtung-Block noch die Zeile "
                      f"'{t('telegram.achtung.ruhig', lang)}' in der ersten Nachricht")
    for g in gelb:
        if not [z for z in werte if z == g or z.startswith(g + " · ")]:
            fehler.append(f"Achtung-Block: Zeile ab gelb '{klartext(g)}' fehlt oder weicht von "
                          "der Zeile unter 'Auf einen Blick' ab")
    for z in werte:
        if not [g for g in gelb if z == g or z.startswith(g + " · ")]:
            fehler.append(f"Achtung-Block: Zeile '{klartext(z)}' hat keine gleichlautende "
                          "Zeile ab gelb unter 'Auf einen Blick'")
    return fehler


def _pruefe_block(block: list[str], lang: str) -> list[str]:
    """Kopf des aufklappbaren Blocks „Hinweise zu den Daten" in der Kontosprache."""
    if not block:
        return []
    soll = t("telegram.kopf.datenhinweise", lang)
    if block[0] != soll:
        return [f"Sprache/Struktur: aufklappbarer Block beginnt mit '{block[0]}' statt "
                f"'{soll}' (Kontosprache {lang})"]
    return []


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
    i, sprache, sicht, block = _erste(bubbles)
    if i is None:
        erwartet = " / ".join(t("telegram.kopf.blick", s) for s in ("de", "en"))
        return [f"Keine Uebersicht in der ersten Nachricht (Ueberschrift {erwartet})"], hinweise
    if sprache != lang:
        fehler.append(f"Sprache: Ueberschrift '{t('telegram.kopf.blick', sprache)}' statt "
                      f"'{t('telegram.kopf.blick', lang)}' (Kontosprache {lang})")
    eintraege = _eintraege(sicht, sprache)
    fehler += _pruefe_folge([e[0] for e in eintraege], soll["zeilen"], soll["optional"])
    fehler += _pruefe_formen([(e[0], e[1]) for e in eintraege], soll)
    fehler += _pruefe_achtung(sicht, eintraege, lang)
    fehler += _pruefe_block(block, lang)
    fehler += _pruefe_hinweis([_norm(z) for z in block[1:] if z.strip()], soll, lang, kontext)
    # Segment-Tabellen: ohne die erste Nachricht und ohne den Ausblick (auch <pre>, #3712).
    tabellen = [_PRE.search(b) for n, b in enumerate(bubbles) if n != i
                and klartext(b).split("\n")[0] not in _kanal_parser.AUSBLICK_KOPF]
    tabellen = [html.unescape(m.group(1)).split("\n") for m in tabellen if m]
    if not tabellen and soll["tabelle"]:
        fehler.append("Keine Segment-Tabelle in den Bubbles (Spalten erwartet: "
                      f"{', '.join(soll['tabelle'])})")
    for nr, tab in enumerate(tabellen, start=1):
        f, h = _pruefe_tabelle(tab, soll, lang, nr)
        fehler += f
        hinweise += h
    return fehler, hinweise
