"""Stundenverlauf, 3-Tages-Ausblick, Legende und "ohne Wert" im Orte-Telegram (#3869).

Bausteine von ``_telegram_pruefung_orte``; Soll-Wortlaut aus dem Katalog in der
Kontosprache, Kuerzel und Namen aus den Handregistern in ``_kanal_parser`` (ADR-0127),
nichts aus Renderer oder Produkt-Resolver. Regeln: ``docs/reference/telegram_format.md``,
Absatz "Orte-Telegram lesbar".
"""
from __future__ import annotations

import re
import unicodedata
from datetime import date, timedelta

import _kanal_parser as kp
from i18n import t
from i18n.format import fmt_weekday

LANGS = ("de", "en")
#: Zeichen je ``<pre>``-Zeile und je Kuerzelzeile der Legende; Telegram-Grenze je Nachricht.
BREITE = 32
LEGENDE_BREITE = 44
MAX_ZEICHEN = 4096

_ID_JE_KUERZEL = {kuerzel: mid for mid, kuerzel in kp.TELEGRAM_KUERZEL.items()}
#: ``09–11, 14 Uhr ↳ Text`` (DE) / ``09:00–11:00, 14:00 ↳ Text`` (EN)
_STUNDEN_VERMERK = {
    "de": re.compile(r"^\d{2}(?:–\d{2})?(?:, \d{2}(?:–\d{2})?)* Uhr ↳ (.+)$"),
    "en": re.compile(r"^\d{2}:00(?:–\d{2}:00)?(?:, \d{2}:00(?:–\d{2}:00)?)* ↳ (.+)$"),
}
_VERMERK = re.compile(r"^[^↳]* ↳ (.+)$")
_RICHTUNG = re.compile(r"(?<=\S) [NOSWE]{1,3}(?= |$)")
#: Kurzname im Ausblick, den sich zwei Groessen teilen ("Regen"): die Einheit entscheidet.
_EINHEIT_BEI_GLEICHEM_NAMEN = {"rain_probability": "%", "precipitation": "mm"}
#: Im Ausblick nicht waehlbar, daher ohne Zeilennamen im Katalog (von Hand).
_NICHT_IM_AUSBLICK = frozenset({
    "temperature_cold", "temperature_night", "temperature_day_low", "temperature_day_high",
    "wind_chill_night", "wind_chill_day_low", "wind_chill_day_high", "cape", "confidence"})
#: Groessen mit Kurznamen bei Platzmangel (#3872).
_MIT_KURZNAMEN = frozenset({"temperature", "wind_chill"})
#: Einheit hinter dem Zeilennamen der Ausblick-Tabelle und Tageskuerzel ihres Kopfs (#3872).
_NAMENS_EINHEIT = re.compile(r" (?:km/h|km|hPa|mm|cm|[mh%°])(?= |$)")
_TAGE = {fmt_weekday(date(2024, 1, 1) + timedelta(days=i), sp) for sp in LANGS for i in range(7)}


# --------------------------------------------------------------------------- #
# Zeichen, Breite, Gliederung
# --------------------------------------------------------------------------- #
def zeichen(text: str) -> int:
    """Laenge, wie Telegram sie zaehlt (UTF-16-Einheiten)."""
    return len(text.encode("utf-16-le")) // 2


def breite(text: str) -> int:
    """Anzeigebreite in der Festbreitenschrift: Emoji und breite Zeichen zaehlen doppelt."""
    summe = letzte = 0
    for c in text:
        if c == "️":  # Emoji-Darstellung: macht das Zeichen davor breit
            summe, letzte = summe + (2 - letzte if letzte else 0), 2 if letzte else 0
            continue
        if c == "‍" or unicodedata.combining(c):
            continue
        letzte = 2 if unicodedata.east_asian_width(c) in "WF" or ord(c) >= 0x1F300 else 1
        summe += letzte
    return summe


def klar(zeile_html: str) -> str:
    return kp.telegram_klartext(zeile_html)


def verlauf_titel() -> dict[str, str]:
    return {sp: f"{t('vergleich.telegram.stundenverlauf', sp)} ({t('vergleich.telegram.ortszeit', sp)})"
            for sp in LANGS}


def ausblick_titel() -> dict[str, str]:
    return {sp: t("telegram.kopf.ausblick", sp) for sp in LANGS}


def ist_vortag(zeile: str) -> bool:
    return zeile.startswith(tuple(t("telegram.vortag.zeile", sp, liste="") for sp in LANGS))


def gliedern(zeilen: list[str]) -> dict:
    """Sichtbare HTML-Zeilen eines Ortes -> ``werte`` (Zeilen vor der ersten Tabelle bzw.
    Ueberschrift), ``stunden`` und ``ausblick`` (``(Titelzeile, Zeilen darunter)`` oder
    ``None``) und ``fehler`` (Ueberschrift doppelt, Ausblick vor dem Stundenverlauf)."""
    out: dict = {"werte": [], "stunden": None, "ausblick": None, "fehler": []}
    titel = {"stunden": set(verlauf_titel().values()), "ausblick": set(ausblick_titel().values())}
    ziel = out["werte"]
    for zeile in zeilen:
        text = klar(zeile).strip()
        teil = next((k for k, namen in titel.items() if text in namen), None)
        if teil is None:
            ziel.append(zeile)
            continue
        if out[teil] is not None:
            out["fehler"].append(f"Ueberschrift '{text}' steht doppelt")
        elif teil == "stunden" and out["ausblick"] is not None:
            out["fehler"].append(f"Reihenfolge: '{text}' steht hinter dem 3-Tages-Ausblick")
        ziel = []
        out[teil] = (zeile, ziel)
    return out


def tabellen_und_text(zeilen: list[str]) -> tuple[list[list[str]], list[str]]:
    """(``<pre>``-Tabellen als Klartextzeilen, uebrige Zeilen als Klartext)."""
    tabellen: list[list[str]] = []
    text: list[str] = []
    offen = False
    for zeile in zeilen:
        if not offen and "<pre>" in zeile:
            tabellen.append([])
            offen = True
        if offen:
            tabellen[-1].append(klar(zeile).rstrip())
            offen = "</pre>" not in zeile
        else:
            text.append(klar(zeile).strip())
    return tabellen, text


def ort_und_teile(nachrichten: list[str], lang: str) -> tuple[list[tuple[str, list[str]]], list[str]]:
    """Ortsnachrichten -> ([(Ortsname, Nachrichten des Ortes)], Verstoesse). Eine
    ``📍 Name (Fortsetzung)`` gehoert zum Ort der Nachricht direkt davor (AC-11)."""
    gruppen: list[tuple[str, list[str]]] = []
    fehler: list[str] = []
    for nachricht in nachrichten:
        name = kp.orte_nachricht_zerlegen(nachricht)["name"]
        if gruppen:
            davor = gruppen[-1][0]
            sp = next((s for s in LANGS if name == t("vergleich.telegram.fortsetzung", s, name=davor)), None)
            if sp is not None:
                gruppen[-1][1].append(nachricht)
                if sp != lang:
                    fehler.append(f"Sprache: Ort '{davor}', Fortsetzung '{name}' (Kontosprache {lang})")
                continue
        gruppen.append((name, [nachricht]))
    return gruppen, fehler


# --------------------------------------------------------------------------- #
# Stundenverlauf und Ausblick
# --------------------------------------------------------------------------- #
def _titel_fehler(wo: str, was: str, zeile_html: str, titel: dict[str, str], lang: str) -> list[str]:
    text = klar(zeile_html).strip()
    fehler = []
    if text != titel[lang]:
        fehler.append(f"Sprache: {wo}, {was} '{text}' statt '{titel[lang]}' (Kontosprache {lang})")
    if not zeile_html.strip().startswith("<b>"):
        fehler.append(f"{wo}: Ueberschrift '{text}' ist nicht fett")
    return fehler


def _zu_breit(wo: str, tabelle: list[str]) -> list[str]:
    return [f"{wo}: Tabellenzeile '{z}' ist {breite(z)} Zeichen breit (hoechstens {BREITE} Zeichen)"
            for z in tabelle if breite(z) > BREITE]


def _vermerk_doppelt(wo: str, texte: list[str]) -> list[str]:
    return [f"{wo}: Vermerk '↳ {v}' steht {texte.count(v)}-mal statt gebuendelt in einer Zeile"
            for v in dict.fromkeys(texte) if texte.count(v) > 1]


def _stundentabelle(wo: str, tabelle: list[str], lang: str) -> tuple[list[str], list[str], list[str]]:
    """(Verstoesse, Kuerzel der Spalten, Stunden) einer Stundentabelle."""
    kopf = tabelle[0].split() or [""]
    fehler = _zu_breit(wo, tabelle)
    if kopf[0] != t("telegram.tabelle.zeit", lang):
        fehler.append(f"{wo}: Stundentabelle beginnt mit '{kopf[0]}' statt der Zeitspalte "
                      f"'{t('telegram.tabelle.zeit', lang)}'")
    if len(kopf) < 2 or len(tabelle) < 2:
        fehler.append(f"{wo}: Stundentabelle ohne Werte")
    for kuerzel in kopf[1:]:
        if kuerzel not in _ID_JE_KUERZEL:
            fehler.append(f"{wo}: Stundentabelle, unbekanntes Kuerzel '{kuerzel}'")
    stunden = []
    for zeile in tabelle[1:]:
        # ``18 SW``: die Windrichtung steht ohne eigene Spalte in der Windzelle.
        zeile_ = zeile if "WD" in kopf else _RICHTUNG.sub("", zeile)
        zellen = zeile_.split()
        # Eine Wortzelle kann mehrere Woerter haben ("Mixed precipitation").
        mindestens = len(re.sub(r"(?<=[^\W\d]) (?=[^\W\d])", "", zeile_).split())
        stunden.append(zellen[0] if zellen else "")
        if not re.fullmatch(r"\d{2}", stunden[-1]):
            fehler.append(f"{wo}: Stundentabelle, Zeile '{zeile}' beginnt nicht mit einer Stunde")
        if not mindestens <= len(kopf) <= len(zellen):
            fehler.append(f"{wo}: Stundentabelle, Zeile '{zeile}' hat {len(zellen)} Zellen "
                          f"statt {len(kopf)}")
        if re.search(r"[°%]", zeile):
            fehler.append(f"{wo}: Stundentabelle, Zeile '{zeile}' traegt eine Einheit (die steht in "
                          "der Legende)")
    return fehler, kopf[1:], stunden


def pruefe_stunden(wo: str, block: "tuple[str, list[str]] | None", lang: str) -> tuple[list[str], list[str]]:
    """(Verstoesse, gezeigte Kuerzel) des sichtbaren Stundenverlaufs: Tabellen bis 32
    Zeichen mit eigener Zeitspalte und gleichen Stunden, jede Groesse in genau einer,
    darunter nur gebuendelte Vermerke und die Vortag-Zeile."""
    if block is None:
        return [], []
    fehler = _titel_fehler(wo, "Ueberschrift", block[0], verlauf_titel(), lang)
    tabellen, text = tabellen_und_text(block[1])
    if not tabellen:
        fehler.append(f"{wo}: Stundenverlauf ohne Tabelle")
    kuerzel: list[str] = []
    erste: "list[str] | None" = None
    for tabelle in tabellen:
        f, spalten, stunden = _stundentabelle(wo, tabelle, lang)
        fehler += f
        doppelt = [k for k in spalten if k in kuerzel or spalten.count(k) > 1]
        if doppelt:
            fehler.append(f"{wo}: Stundenverlauf, Spalte(n) {sorted(set(doppelt))} stehen doppelt")
        kuerzel += [k for k in spalten if k not in kuerzel]
        erste = stunden if erste is None else erste
        if stunden != erste:
            fehler.append(f"{wo}: Stundentabellen zeigen verschiedene Stunden ({erste} / {stunden})")
    vermerke: list[str] = []
    for zeile in text:
        if ist_vortag(zeile):
            if not zeile.startswith(t("telegram.vortag.zeile", lang, liste="")):
                fehler.append(f"Sprache: {wo}, '{zeile}' (Kontosprache {lang})")
            continue
        sp = next((s for s in LANGS if _STUNDEN_VERMERK[s].match(zeile)), None)
        if sp is None:
            fehler.append(f"{wo}: unerwartete sichtbare Zeile '{zeile}' unter dem Stundenverlauf")
            continue
        if sp != lang:
            fehler.append(f"Sprache: {wo}, Vermerk '{zeile}' (Kontosprache {lang})")
        vermerke.append(_STUNDEN_VERMERK[sp].match(zeile).group(1))
    return fehler + _vermerk_doppelt(wo, vermerke), kuerzel


def _ausblick_namen(mid: str, lang: str) -> set[str]:
    """Voller Name, Zeilenname und Kurzname bei Platzmangel (#3872) einer Groesse."""
    kurz = {t(f"telegram.ausblick_zeile_kurz.{mid}", lang)} if mid in _MIT_KURZNAMEN else set()
    return {_name(mid, lang), t(f"telegram.ausblick_zeile.{mid}", lang)} | kurz


def _namen_ende(zeile: str) -> int:
    """Zeichenstelle hinter Name und Einheit einer Ausblickzeile, 0 = ohne Namen."""
    ende = max((len(name) for mid in kp.TELEGRAM_WERT_LABELS if mid not in _NICHT_IM_AUSBLICK
                for sp in LANGS for name in _ausblick_namen(mid, sp) if f"{zeile} ".startswith(f"{name} ")), default=0)
    einheit = _NAMENS_EINHEIT.match(zeile, ende) if ende else None
    return einheit.end() if einheit else ende


def _worte(zeile: str, ab: int = 0) -> list[tuple[str, int, int]]:
    """(Wort, Anfang, Ende) ab Zeichenstelle ``ab``, Anfang und Ende in Anzeigebreite."""
    return [(m.group(), breite(zeile[:m.start()]), breite(zeile[:m.end()]))
            for m in re.finditer(r"\S+", zeile) if m.start() >= ab]


def _ausblick_zeilen(wo: str, tabelle: list[str]) -> list[str]:
    """Jede Zeile der gedrehten Ausblick-Tabelle traegt einen Namen und unter jedem Tag
    einen Wert, der mit dem Tageskopf endet (#3872); ``–`` ist ein Wert. Der feste
    Ausblick (Zeile je Tag, kein Kopf aus Tageskuerzeln) ist nicht gemeint."""
    tage = _worte(tabelle[0])
    if not tage or any(tag not in _TAGE for tag, _a, _e in tage):
        return []
    fehler: list[str] = []
    for zeile in tabelle[1:]:
        was = f"{wo}: 3-Tages-Ausblick, Zeile '{zeile}'"
        ab = _namen_ende(zeile)
        if not ab:
            fehler.append(f"{was} ohne Namen einer Groesse")
        # Spalte = erster Tag, dessen Kopf hinter dem Wortanfang endet; es zaehlt ihr letztes Wort.
        letztes: dict[int, tuple[str, int]] = {}
        for wort, anfang, ende in _worte(zeile, ab):
            spalte = next((i for i, (_t, _a, e) in enumerate(tage) if anfang < e), len(tage) - 1)
            letztes[spalte] = (wort, ende)
        leer = [tag for i, (tag, _a, _e) in enumerate(tage) if i not in letztes]
        if leer:
            fehler.append(f"{was} ohne Wert unter {', '.join(leer)}")
        fehler += [f"{was}: Wert '{wort}' steht nicht unter {tage[i][0]}"
                   for i, (wort, ende) in letztes.items() if ende != tage[i][2]]
    return fehler


def pruefe_ausblick(wo: str, block: "tuple[str, list[str]] | None", lang: str,
                    an: bool) -> tuple[list[str], list[str]]:
    """(Verstoesse, Klartextzeilen) des sichtbaren 3-Tages-Ausblicks: hoechstens eine
    Tabelle bis 32 Zeichen, je Groesse genau eine Zeile (``_ausblick_zeilen``)."""
    titel = ausblick_titel()
    if block is None:
        return ([f"{wo}: 3-Tages-Ausblick fehlt (Kopf '{titel[lang]}' sichtbar vor dem "
                 "aufklappbaren Block)"] if an else []), []
    if not an:
        return [f"{wo}: 3-Tages-Ausblick steht im Text, obwohl der Ausblick dieses Briefings aus ist"], []
    fehler = _titel_fehler(wo, "Kopf des Ausblicks", block[0], titel, lang)
    tabellen, text = tabellen_und_text(block[1])
    if not any(z.strip() for z in text) and not any(z.strip() for tab in tabellen for z in tab):
        fehler.append(f"{wo}: 3-Tages-Ausblick ohne Inhalt")
    if len(tabellen) > 1:
        fehler.append(f"{wo}: 3-Tages-Ausblick mit {len(tabellen)} Tabellen statt einer")
    for tabelle in tabellen:
        fehler += _zu_breit(wo, tabelle) + _ausblick_zeilen(wo, tabelle)
    vermerke = []
    for zeile in text:
        if kp.wert_symbol(zeile)[0] is not None:
            fehler.append(f"{wo}: unerwartete sichtbare Zeile '{zeile}' unter dem 3-Tages-Ausblick")
        m = _VERMERK.match(zeile)
        if m:
            vermerke.append(m.group(1))
    return fehler + _vermerk_doppelt(wo, vermerke), [z for tab in tabellen for z in tab] + text


# --------------------------------------------------------------------------- #
# "ohne Wert: ..."
# --------------------------------------------------------------------------- #
def _name(mid: str, lang: str) -> str:
    return kp.TELEGRAM_WERT_LABELS[mid][LANGS.index(lang)]


def _ausblick_groessen(zeilen: list[str], gewaehlt: list[str], lang: str) -> tuple[set[str], set[str]]:
    """(sicher, vielleicht) gezeigte der im Ausblick ``gewaehlt``en Groessen: Zeile der
    Tabelle (``Name Einheit ...``) oder darunter (``Name: Mo ...``). Der laengste Name
    gewinnt (``Snow line`` vor ``Snow``); teilen sich zwei gewaehlte Groessen einen Namen,
    entscheidet die Einheit. Ohne Einheit (Ampelpunkte) bleibt offen, welche es ist."""
    namen = {(mid, name) for mid in gewaehlt if mid in kp.TELEGRAM_WERT_LABELS
             for name in _ausblick_namen(mid, lang)}
    out: set[str] = set()
    vielleicht: set[str] = set()
    for zeile in zeilen:
        treffer = [(mid, name) for mid, name in namen if re.match(re.escape(name) + r"[ :]", zeile)]
        laengste = max((len(name) for _mid, name in treffer), default=0)
        mids = {mid for mid, name in treffer if len(name) == laengste}
        if len(mids) > 1:
            einheit = zeile[laengste:].split()[:1]
            passend = {mid for mid in mids if [_EINHEIT_BEI_GLEICHEM_NAMEN.get(mid)] == einheit}
            vielleicht |= set() if passend else mids
            mids = passend
        out |= mids
    return out, vielleicht - out


def pruefe_vollstaendig(wo: str, zeile: "str | None", soll: dict, lang: str, kuerzel: list[str],
                        ausblick: "list[str] | None") -> tuple[list[str], list[str]]:
    """(Verstoesse, Hinweise): zeigen Stundenverlauf und Ausblick genau die dort
    gewaehlten Groessen (``places.hourly``/``places.outlook``), in deren Folge?

    Eine fehlende Ausblickzeile muss in ``ohne Wert: ...`` stehen. Eine fehlende
    Stundenspalte nennt der Renderer nur, wenn auch der Tageswert fehlt; ohne Nennung ist
    sie ein Hinweis (Datenluecke oder Wegfall: gegen die Mail pruefen), der ganz
    fehlende Stundenverlauf dagegen ein Verstoss."""
    fehler: list[str] = []
    hinweise: list[str] = []
    praefix = t("vergleich.telegram.ohne_wert", lang, liste="")
    namen = [_zusatz(e, lang)[0] for e in (zeile or "").removeprefix(praefix).split(", ")]
    genannt = {m for m in kp.TELEGRAM_WERT_LABELS if _name(m, lang) in namen}
    spalten = [_ID_JE_KUERZEL[k] for k in kuerzel if k in _ID_JE_KUERZEL]
    fremd = [m for m in spalten if m not in soll["stunden"]]
    if fremd:
        fehler.append(f"{wo}: Stundenverlauf zeigt nicht gewaehlte Groessen: "
                      f"{', '.join(_name(m, lang) for m in fremd)}")
    folge = [m for m in soll["stunden"] if m in spalten]
    if folge != [m for m in spalten if m in folge]:
        fehler.append(f"{wo}: Reihenfolge der Stundenspalten {kuerzel} statt "
                      f"{[kp.TELEGRAM_KUERZEL[m] for m in folge]}")
    offen = [m for m in soll["stunden"] if m not in spalten and m not in genannt]
    if offen:
        text = f"{wo}: gewaehlt, aber nicht im Stundenverlauf: {', '.join(_name(m, lang) for m in offen)}"
        (hinweise if spalten else fehler).append(text)
    if ausblick is not None and any(klar(z)[:1] != "⚠" for z in ausblick):
        sicher, vielleicht = _ausblick_groessen(ausblick, soll["ausblick"], lang)
        offen = [m for m in soll["ausblick"] if m not in sicher | vielleicht | genannt]
        if offen:
            fehler.append(f"{wo}: im 3-Tages-Ausblick fehlen ohne Hinweis: "
                          f"{', '.join(_name(m, lang) for m in offen)}")
    return fehler, hinweise


def _zusatz(eintrag: str, lang: str) -> tuple[str, str]:
    """``Niederschlagsart (heute)`` -> (``Niederschlagsart``, ``heute``); ohne Zusatz ``""``."""
    for art in ("heute", "ausblick"):
        ende = t(f"vergleich.telegram.ohne_wert_{art}", lang, name="")
        if eintrag.endswith(ende):
            return eintrag[:-len(ende)], art
    return eintrag, ""


def _eintrag_fehler(eintrag: str, soll: dict, lang: str, heute_da: set[str],
                    ausblick: "list[str] | None") -> tuple[str, "str | None"]:
    """(metric_id oder ``""``, Grund der Abweichung oder ``None``) eines Eintrags."""
    name, art = _zusatz(eintrag, lang)
    mid = next((m for m in kp.TELEGRAM_WERT_LABELS if _name(m, lang) == name), None)
    if mid is None:
        return "", f"'{name}' ist kein Name einer Wettergroesse in Kontosprache {lang}"
    if mid not in soll["gewaehlt"]:
        return mid, f"'{name}' ist nicht gewaehlt"
    sicher, vielleicht = _ausblick_groessen(ausblick or [], soll["ausblick"], lang)
    if art != "ausblick" and mid in heute_da:
        return mid, f"'{name}' hat heute einen Wert"
    if art == "heute" and mid not in sicher | vielleicht:
        return mid, f"'{eintrag}': im Ausblick steht kein Wert"
    if art != "heute" and mid in sicher:
        return mid, f"'{eintrag}': der Ausblick zeigt einen Wert"
    if mid not in soll["ausblick"] and (art == "ausblick" or not soll["zaehlt_fehlende"]):
        return mid, f"'{eintrag}': fuer den Ausblick nicht gewaehlt"
    if art == "ausblick" and (ausblick is None or mid not in heute_da):
        return mid, f"'{eintrag}': " + ("kein Ausblick in dieser Nachricht" if ausblick is None else
                                        "heute steht auch kein Wert")
    if not soll["zaehlt_fehlende"] and (art == "heute" or ausblick is None):
        return mid, "die Auswahl ist nie eingestellt (fehlende Tageswerte entfallen ohne Hinweis)"
    return mid, None


def pruefe_ohne_wert(wo: str, zeile: "str | None", soll: dict, lang: str, *, fehlt: list[str],
                     kuerzel: list[str], ausblick: "list[str] | None") -> list[str]:
    """Die EINE Zeile ``ohne Wert: A, B (heute), C (Ausblick)``: volle Namen, jeder einmal,
    Zusatz passend zum Inhalt; jede fehlende Wertzeile ist genannt. ``fehlt``:
    Zeilen-Schluessel ohne Wertzeile; ``kuerzel``: Spalten des Stundenverlaufs;
    ``ausblick``: Klartextzeilen oder ``None`` (aus).

    Fehlt ein Tageswert, obwohl die Groesse anderswo in der Nachricht steht, nennt der
    Renderer sie nicht. Das ist von einem Wegfall nicht zu unterscheiden und bleibt
    deshalb ein Verstoss."""
    fehler: list[str] = []
    je_key = {z["key"]: z for z in soll["zeilen"]}
    heute_da = ({z["metric_id"] for z in soll["zeilen"] if z["key"] not in fehlt}
                | {_ID_JE_KUERZEL[k] for k in kuerzel if k in _ID_JE_KUERZEL})
    genannt: list[str] = []
    if zeile is not None:
        praefix = t("vergleich.telegram.ohne_wert", lang, liste="")
        if not zeile.startswith(praefix):
            fehler.append(f"Sprache: {wo}, Hinweis '{zeile}' (Kontosprache {lang})")
        else:
            for eintrag in zeile[len(praefix):].split(", "):
                mid, grund = _eintrag_fehler(eintrag, soll, lang, heute_da, ausblick)
                if mid and mid in genannt:
                    grund = f"'{eintrag}' steht doppelt"
                if grund:
                    fehler.append(f"{wo}: Hinweis '{zeile}' weicht ab: {grund}")
                genannt.append(mid)
    offen = [je_key[k] for k in fehlt if je_key[k]["metric_id"] not in genannt]
    if soll["zaehlt_fehlende"] and offen and not any(f.startswith("Sprache") for f in fehler):
        namen = ", ".join(z["label"] if _name(z["metric_id"], lang) == z["label"] else
                          f"{z['label']} [{_name(z['metric_id'], lang)}]" for z in offen)
        fehler.append(f"{wo}: {len(offen)} Zeile(n) fehlen ohne Hinweis ({namen}); erwartet in der "
                      f"Zeile '{t('vergleich.telegram.ohne_wert', lang, liste='...')}' im "
                      "aufklappbaren Block")
    return fehler


# --------------------------------------------------------------------------- #
# Legende in der Kopf-Nachricht
# --------------------------------------------------------------------------- #
def kopf_und_legende(kopf_html: str) -> tuple[str, list[str], str]:
    """(Kopf ohne aufklappbaren Block, Inhalte der Bloecke, Text hinter dem ersten Block)."""
    vor, auf, rest = kopf_html.partition(kp.AUFKLAPP_AUF)
    bloecke: list[str] = []
    danach = ""
    while auf:
        innen, _zu, rest = rest.partition(kp.AUFKLAPP_ZU)
        bloecke.append(innen)
        text, auf, rest = rest.partition(kp.AUFKLAPP_AUF)
        danach += text
    return vor.rstrip("\n"), bloecke, danach.strip()


def _legende_kuerzel(zeilen: list[str], lang: str) -> tuple[list[str], list[str]]:
    """(Verstoesse, erklaerte Kuerzel in Folge) der Kuerzelzeilen."""
    fehler: list[str] = []
    kuerzel: list[str] = []
    for zeile in zeilen:
        if breite(zeile) > LEGENDE_BREITE:
            fehler.append(f"Legende: Zeile '{zeile}' hat {breite(zeile)} Zeichen (hoechstens "
                          f"{LEGENDE_BREITE})")
        for eintrag in zeile.split(" · "):
            kurz, _leer, text = eintrag.partition(" ")
            mid = _ID_JE_KUERZEL.get(kurz)
            soll = t(f"vergleich.telegram.legende.{mid}", lang) if mid else None
            if soll is None:
                fehler.append(f"Legende: unbekanntes Kuerzel in '{eintrag}'")
            elif text != soll and not text.startswith(soll + " "):
                fehler.append(f"Legende: '{eintrag}' statt '{kurz} {soll}' (Kontosprache {lang})")
            kuerzel.append(kurz)
    return fehler, kuerzel


def pruefe_legende(bloecke: list[str], danach: str, spalten_je_ort: list[list[str]],
                   lang: str) -> list[str]:
    """Kuerzel-Legende (AC-6): genau eine, wenn ein Ort einen Stundenverlauf zeigt, sonst
    keine; erklaert genau die gezeigten Spalten in deren Folge, zuletzt die Ampelpunkte."""
    fehler = [f"Kopf: unerwartete Zeile '{z}' hinter der Legende" for z in danach.split("\n") if z]
    gezeigt = list(dict.fromkeys(k for spalten in spalten_je_ort for k in spalten))
    if not gezeigt:
        return fehler + (["Legende steht im Kopf, obwohl kein Ort einen Stundenverlauf zeigt"]
                         if bloecke else [])
    if len(bloecke) != 1:
        return fehler + [f"Legende der Kuerzel im Kopf: {len(bloecke)} aufklappbare Bloecke statt einem"]
    zeilen = [z.strip() for z in klar(bloecke[0]).split("\n") if z.strip()] or [""]
    for wert, key in ((zeilen[0], "legende_titel"), (zeilen[-1], "legende_ampel")):
        soll = {sp: t(f"vergleich.telegram.{key}", sp) for sp in LANGS}
        if wert != soll[lang]:
            fehler.append(("Sprache: " if wert in soll.values() else "") +
                          f"Legende: Zeile '{wert}' statt '{soll[lang]}'")
    f, erklaert = _legende_kuerzel(zeilen[1:-1], lang)
    fehler += f
    doppelt = sorted({k for k in erklaert if erklaert.count(k) > 1})
    if doppelt:
        fehler.append(f"Legende: Kuerzel {doppelt} stehen doppelt")
    if set(gezeigt) - set(erklaert):
        fehler.append(f"Legende: Kuerzel {sorted(set(gezeigt) - set(erklaert))} nicht erklaert")
    if set(erklaert) - set(gezeigt):
        fehler.append(f"Legende: Kuerzel {sorted(set(erklaert) - set(gezeigt))} stehen in keiner Tabelle")
    for spalten in spalten_je_ort:
        if [k for k in erklaert if k in spalten] != [k for k in spalten if k in erklaert] and not doppelt:
            fehler.append(f"Legende: Reihenfolge {erklaert} folgt nicht den Spalten {spalten}")
            break
    return fehler
