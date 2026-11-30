#!/usr/bin/env python3
"""Reine Textparser der Kurzkanaele (Issue #3571, S1 von Epic #3090).

Lesen NUR den tatsaechlich gesendeten Text einer SMS, Premium-SMS oder
Telegram-Kurzform. Das Kuerzel-Register (``SMS_KUERZEL_EINZELN`` /
``SMS_KUERZEL_MEHRFACH`` unten) ist von Hand gepflegt (Quelle
``docs/reference/sms_format.md``), NICHT aus ``app.metric_catalog``
importiert (ADR-0127 "Ein Katalog": kein Metrik-Wissen-Import in Hooks).
Es dient ausschliesslich zum PARSEN und als statisches Soll-Register
(``_soll_aus_konfiguration.sms_soll``). Dass es nicht still vom Produkt
abweicht, bewacht ``tests/test_kanal_parser_register_drift.py``.

Herkunft: ``parse_sms_artig`` und ``_sms_treffer`` lagen bis #3571 im
Test-Orakel (``tests/helpers/einstellung_auslieferung_orakel.py``); das
Orakel importiert sie seither von hier (eine Quelle), damit der
Kanal-Validator (``kanal_validator.py``) sie nutzen kann, ohne dass ein Hook
aus ``tests/`` importiert. Das Verhalten beider Funktionen ist unveraendert.

Neu fuer den Validator: ``sms_tokens`` ordnet JEDES Token einer Art zu
(Metrik, amtliche Warnung, ``X?``, Debug, Vigilance, Brand, Kopf, unbekannt)
-- ein Token, das keiner Art entspricht (z. B. ein uebersetztes Kuerzel),
bleibt als ``unbekannt`` sichtbar statt still zu verschwinden.
"""
from __future__ import annotations

import re
from typing import Optional

#: metric_id -> EIN SMS-Kuerzel (Grammatikform mit Doppelpunkt bzw. ``24+``,
#: sms_format.md). Von Hand, nicht aus dem Produkt importiert. Reihenfolge
#: ist Teil des Verhaltens (erster Treffer in ``_sms_treffer``).
SMS_KUERZEL_EINZELN: dict[str, str] = {
    "precipitation": "R",
    "rain_probability": "PR",
    "wind": "W",
    "gust": "G",
    "thunder": "TH:",
    "snow_depth": "SD",
    "snowfall_limit": "SL",
    "fresh_snow": "NS24+",
    "wind_chill": "TF",
    "humidity": "HU",
    "dewpoint": "DP",
    "wind_direction": "WD:",
    "cape": "CP",
    "precip_type": "PT:",
    "cloud_total": "CT",
    "cloud_low": "CL",
    "cloud_mid": "CM",
    "cloud_high": "CH",
    "visibility": "VS",
    "sunshine": "SU",
    "uv_index": "UV",
    "pressure": "HP",
    "freezing_level": "FZ",
}

#: metric_id -> MEHRERE SMS-Kuerzel derselben Groesse (Nacht/Tief/Hoch,
#: Gewitter berichtete Etappe/Folge-Etappe). Von Hand.
SMS_KUERZEL_MEHRFACH: dict[str, tuple[str, ...]] = {
    "temperature_night": ("N",),
    "temperature_day_low": ("L",),
    "temperature_day_high": ("D",),
    "wind_chill_night": ("FN",),
    "wind_chill_day_low": ("FL",),
    "wind_chill_day_high": ("FD",),
    "thunder": ("TH:", "TH+:"),
}

#: Groessen mit zwei SMS-Formen (Roh = Zahl, Einfach = Stufe). Von Hand.
SMS_EINFACHFORM_IDS: frozenset[str] = frozenset({
    "cloud_total", "cloud_low", "cloud_mid", "cloud_high",
})

#: Symbol -> metric_id (invers zu SMS_KUERZEL_EINZELN/SMS_KUERZEL_MEHRFACH).
_SMS_SYMBOL_TO_METRIC: dict[str, str] = {}
for _mid, _sym in SMS_KUERZEL_EINZELN.items():
    _SMS_SYMBOL_TO_METRIC[_sym] = _mid
for _mid, _syms in SMS_KUERZEL_MEHRFACH.items():
    for _sym in _syms:
        _SMS_SYMBOL_TO_METRIC[_sym] = _mid


def _ist_numerisch(wert: str) -> bool:
    return bool(re.fullmatch(r"-?\d+(\.\d+)?%?", wert))


#: Wert-Grammatik der SMS-/Kurzform-Tokens (Vorbild test_sms_user_metric_order.py).
_RANGE_HALF = r"-?\d+|-|\?"
#: #2422 S6: Einfach-Stufenwerte der SMS (Doppelpunkt gehoert ins Kuerzel, #1824 B:
#: ``CT:SCT@4``) und optionales Minus vor Zahlen (``TF-3@6``).
_STUFE = r"(?:CLR|FEW|SCT|BKN|OVC|[LMH]|-)"
_VALUE_GRAMMAR = (
    rf"(?:(?:{_RANGE_HALF})/(?:{_RANGE_HALF})"
    rf"|:{_STUFE}(?:@\d+(?:\({_STUFE}@\d+\))?)?"
    r"|(?:-?\d+(?:\.\d+)?%?|[LMH])(?:@\d+(?:\((?:-?\d+(?:\.\d+)?%?|[LMH])@\d+\))?)?|-|\?)"
)


def _sms_treffer(text: str) -> list[tuple[int, str, str]]:
    """(index, metric_id, roher Wert) je erkanntem Kuerzel-Token in
    Token-Reihenfolge -- gemeinsame Grundlage fuer ``parse_sms_artig``
    (Modus) und ``roh_wert_der_metrik`` (Rohwert, AC-13)."""
    # #3174: der Kopf (``E3``, ``GR221 km0-11``) traegt keinen Doppelpunkt
    # mehr. Das erste Wort ist immer das Praefix und wird nie zugeordnet (auch
    # ein kuerzelartiger Name wie ``W99`` nicht); weitere Kopf-Woerter
    # (``km0-11``) entsprechen nicht der Token-Grammatik.
    tokens = text.split(" ")[1:]
    treffer: list[tuple[int, str, str]] = []  # (index, metric_id, wert)
    for i, tok in enumerate(tokens):
        for symbol, mid in _SMS_SYMBOL_TO_METRIC.items():
            m = re.fullmatch(rf"{re.escape(symbol)}({_VALUE_GRAMMAR})", tok)
            if m:
                treffer.append((i, mid, m.group(1)))
                break
    treffer.sort(key=lambda t: t[0])
    return treffer


def parse_sms_artig(text: str) -> tuple[list[str], dict[str, Optional[str]]]:
    """(metric_ids in Token-Reihenfolge, {metric_id: Modus|None}) aus einem
    SMS-/Kurzform-/Premium-SMS-Text -- Kuerzel-Register NUR zum Parsen
    (AC-4), niemals zur Erwartungsbildung."""
    treffer = _sms_treffer(text)
    ids: list[str] = []
    modi: dict[str, Optional[str]] = {}
    for _, mid, wert in treffer:
        if mid in ids:
            continue  # Mehrfachsymbole (TH:/TH+:) -> erste Fundstelle zaehlt
        ids.append(mid)
        if wert in ("-", "?") or re.fullmatch(r":-(?:@\d+)?", wert):
            modi[mid] = None
        elif wert.startswith(":"):
            modi[mid] = "friendly"  # #2422 S6: Einfach-Stufe (CT:SCT@4)
        elif re.fullmatch(r"[LMH]", wert):
            modi[mid] = "friendly"
        else:
            modi[mid] = "raw" if _ist_numerisch(wert.split("@")[0].split("/")[0]) else "friendly"
    return ids, modi


# ---------------------------------------------------------------------------
# Token-Arten fuer den Kanal-Validator (#3571)
# ---------------------------------------------------------------------------

#: Laengste Kuerzel zuerst, damit ``TH+:`` vor ``TH:`` und ``FD`` vor ``D`` greift.
_SYMBOLE_NACH_LAENGE = sorted(_SMS_SYMBOL_TO_METRIC, key=len, reverse=True)

#: Zahl mit optionaler Stunde, Spitze und Bereich (``D3@6/27@14``).
_ZAHL = r"-?\d+(?:\.\d+)?%?"
_HALB = rf"(?:{_ZAHL}(?:@\d+)?|-|\?)"
_ZAHLWERT = (
    rf"(?:{_HALB}/{_HALB}"
    rf"|{_ZAHL}(?:@\d+)?(?:\({_ZAHL}@\d+\))?"
    r"|-|\?)"
)
#: Stufen-/Buchstabenwert (``:SCT@4``, ``M@4``, Sektor ``W``, Hagel ``+HL``).
_BUCHSTABEN = r"[A-Z]{1,3}"
_STUFENWERT = rf"(?:{_BUCHSTABEN}(?:@\d+)?(?:\({_BUCHSTABEN}@\d+\))?(?:\+HL)?|-|\?)"
#: Kopf-Woerter nach dem Praefix (``GR221 km0-11``).
_KOPF_WORT = re.compile(r"km\d+(?:-\d+)?")
#: Folge-Token im amtlichen Warn-Block (``WG:M``, ``AB``, ``AV4``).
_WARN_FOLGE = re.compile(r"[A-Z]{2,3}(?::[LMH](?:@\d+)?)?|AV\d")


def _wert_passt(symbol: str, wert: str) -> bool:
    if symbol.endswith(":"):
        return bool(re.fullmatch(_STUFENWERT, wert))
    if wert.startswith(":"):
        return bool(re.fullmatch(rf":{_STUFENWERT}", wert))
    if re.fullmatch(r"[LMH](?:@\d+)?", wert):
        return True
    return bool(re.fullmatch(_ZAHLWERT, wert))


def wert_modus(wert: str) -> Optional[str]:
    """``raw`` | ``friendly`` | ``None`` (Null-Form/Luecke, kein Modus ablesbar)."""
    if wert in ("-", "?") or re.fullmatch(r":?[-?](?:@\d+)?", wert):
        return None
    if wert.startswith(":") or re.match(r"[A-Z]", wert):
        return "friendly"
    return "raw"


def sms_tokens(text: str) -> list[dict]:
    """Jedes Token des Textes mit seiner Art, in Text-Reihenfolge.

    Felder: ``token``, ``art`` (``kopf`` | ``metrik`` | ``warnung`` |
    ``nicht_abrufbar`` | ``debug`` | ``vigilance`` | ``brand`` |
    ``unbekannt``), bei ``metrik`` zusaetzlich ``symbol``, ``metric_id``,
    ``wert``, ``modus``. Das erste Wort ist immer der Kopf (#3174)."""
    teile = [t for t in text.split(" ") if t != ""]
    ergebnis: list[dict] = []
    im_warnblock = False
    for i, tok in enumerate(teile):
        if i == 0 or (_KOPF_WORT.fullmatch(tok) and all(e["art"] == "kopf" for e in ergebnis)):
            ergebnis.append({"token": tok, "art": "kopf"})
            continue
        if tok.startswith("!"):
            im_warnblock = True
            ergebnis.append({"token": tok, "art": "warnung"})
            continue
        if im_warnblock and _WARN_FOLGE.fullmatch(tok):
            ergebnis.append({"token": tok, "art": "warnung"})
            continue
        im_warnblock = False
        if tok == "X?":
            ergebnis.append({"token": tok, "art": "nicht_abrufbar"})
        elif tok.startswith("DBG"):
            ergebnis.append({"token": tok, "art": "debug"})
        elif tok.startswith("VR:"):
            ergebnis.append({"token": tok, "art": "vigilance"})
        elif tok.startswith(("Z:", "M:")) or tok == "MAX":
            ergebnis.append({"token": tok, "art": "brand"})
        else:
            eintrag = {"token": tok, "art": "unbekannt"}
            for symbol in _SYMBOLE_NACH_LAENGE:
                if tok.startswith(symbol) and _wert_passt(symbol, tok[len(symbol):]):
                    wert = tok[len(symbol):]
                    eintrag = {"token": tok, "art": "metrik", "symbol": symbol,
                               "metric_id": _SMS_SYMBOL_TO_METRIC[symbol], "wert": wert,
                               "modus": wert_modus(wert)}
                    break
            ergebnis.append(eintrag)
    return ergebnis


# ---------------------------------------------------------------------------
# Orte-SMS (#3572, S2 von Epic #3090; sms_format.md §5b/§6)
# ---------------------------------------------------------------------------

#: Ortskennung ``O{n}`` (Stelle in ``location_ids``, aendert sich beim Kuerzen nie).
_ORTS_KOPF = re.compile(r"O(\d+)")
#: Orts-Ueberlauf `` +k Orte`` (fester Text ohne Uebersetzung) am Ende.
_WEITERE_ORTE = re.compile(r" \+(\d+) Orte$")


def orte_teile(text: str) -> dict:
    """Zerlegt eine Orte-SMS in Ortsteile ``O{n} ...``.

    ``{"teile": [{"nummer", "text", "na"}], "weitere": k|None, "x": bool}``.
    ``x``: der Text endet auf `` X?`` (genau eines wird abgetrennt);
    ``weitere``: ``k`` aus `` +k Orte`` direkt davor. Jeder Ortsteil beginnt
    mit seiner Kennung, ``sms_tokens`` darauf liefert sie als Kopf. Woerter vor
    der ersten Kennung bilden einen Teil mit ``nummer`` ``None``. Der Trip-Pfad
    (``sms_tokens``) bleibt davon unberuehrt."""
    rest = text.strip()
    x = rest == "X?" or rest.endswith(" X?")
    if x:
        rest = rest[:-2].rstrip()
    weitere = None
    treffer = _WEITERE_ORTE.search(rest)
    if treffer:
        weitere = int(treffer.group(1))
        rest = rest[:treffer.start()]
    gruppen: list[tuple[int | None, list[str]]] = []
    for wort in [w for w in rest.split(" ") if w != ""]:
        kopf = _ORTS_KOPF.fullmatch(wort)
        if kopf or not gruppen:
            gruppen.append((int(kopf.group(1)) if kopf else None, [wort]))
        else:
            gruppen[-1][1].append(wort)
    teile = [{"nummer": nummer, "text": " ".join(woerter),
              "na": nummer is not None and woerter[1:] == ["n/a"]}
             for nummer, woerter in gruppen]
    return {"teile": teile, "weitere": weitere, "x": x}
