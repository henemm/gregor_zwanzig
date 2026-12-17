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

#3573 (S3): ``parse_telegram_rich`` (Telegram-Tabellenkopf der ausfuehrlichen
Briefing-Bubbles) und seine Zellhelfer wohnen ebenfalls hier; das Orakel
importiert sie. Dazu das Handregister der Telegram-Kuerzel
(``TELEGRAM_KUERZEL``, ``compact_label`` je Groesse) und die Groessen mit zwei
Telegram-Formen -- Drift-Waechter wie fuer das SMS-Register.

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

#: #3816 (E2): Bewoelkung steht in jeder SMS als Zahl (``CT70@13``). Eine
#: Wolken-Stufe (``CT:SCT@13``) ist keine gueltige Wolkenform mehr; dieses
#: Muster dient nur der klaren Fehlermeldung im Kanal-Validator.
WOLKEN_STUFE = re.compile(r"(C[TLMH]):(CLR|FEW|SCT|BKN|OVC)\b")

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
#: Optionales Minus vor Zahlen (``TF-3@6``). Seit #3816 keine Wolken-Stufe
#: (``CT:SCT@4``) mehr.
_VALUE_GRAMMAR = (
    rf"(?:(?:{_RANGE_HALF})/(?:{_RANGE_HALF})"
    r"|(?:-?\d+(?:\.\d+)?%?|[LMH])(?:@\d+(?:\((?:-?\d+(?:\.\d+)?%?|[LMH])@\d+\))?)?|-|\?)"
)


#: #3888: Gewitterquelle ausgefallen, nur ``TH:``/``TH+:``. Gefundener Wert mit
#: ``?`` ganz am Ende oder ``?`` vor dem Hagel-Suffix; nie ``??`` oder ``-?``.
_GEWITTER_AUSFALL = re.compile(r"[LMH]@\d+(?:\([LMH]@\d+\))?(?:\+HL)?\?|\?\+HL")


def _ist_gewitterausfall(symbol: str, wert: str) -> bool:
    return (symbol in SMS_KUERZEL_MEHRFACH["thunder"]
            and bool(_GEWITTER_AUSFALL.fullmatch(wert)))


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
            if tok.startswith(symbol) and _ist_gewitterausfall(symbol, tok[len(symbol):]):
                treffer.append((i, mid, tok[len(symbol):]))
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
        if wert in ("-", "?", "?+HL"):
            modi[mid] = None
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
    if _ist_gewitterausfall(symbol, wert):
        return True
    if symbol.endswith(":"):
        return bool(re.fullmatch(_STUFENWERT, wert))
    if re.fullmatch(r"[LMH](?:@\d+)?", wert):
        return True
    return bool(re.fullmatch(_ZAHLWERT, wert))


def wert_modus(wert: str) -> Optional[str]:
    """``raw`` | ``friendly`` | ``None`` (Null-Form/Luecke, kein Modus ablesbar)."""
    if re.fullmatch(r"[-?](?:@\d+)?|\?\+HL", wert):
        return None
    if re.match(r"[A-Z]", wert):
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


# ---------------------------------------------------------------------------
# Telegram, ausfuehrlicher Stil (#3573, S3 von Epic #3090)
# ---------------------------------------------------------------------------

#: metric_id -> Kompaktkuerzel der Telegram-Kurzuebersicht und des Tabellenkopfs
#: (``compact_label``). Von Hand, nicht aus ``app.metric_catalog`` importiert
#: (ADR-0127); Drift-Waechter ``tests/test_kanal_parser_register_drift.py``.
TELEGRAM_KUERZEL: dict[str, str] = {
    "temperature": "T", "temperature_cold": "TN", "temperature_night": "N",
    "temperature_day_low": "L", "temperature_day_high": "D", "wind_chill": "TF",
    "wind_chill_night": "FN", "wind_chill_day_low": "FL", "wind_chill_day_high": "FD",
    "humidity": "HU", "dewpoint": "DP", "wind": "W", "gust": "G", "wind_direction": "WD",
    "precipitation": "R", "rain_probability": "PR", "confidence": "Conf", "thunder": "TH",
    "cape": "CP", "snowfall_limit": "SL", "precip_type": "PT", "cloud_total": "CT",
    "cloud_low": "CL", "cloud_mid": "CM", "cloud_high": "CH", "visibility": "VS",
    "sunshine": "SU", "uv_index": "UV", "pressure": "HP", "freezing_level": "FZ",
    "snow_depth": "SD", "fresh_snow": "NS24+",
}

#: metric_id -> Symbol vor jeder Telegram-Wertzeile der Orte ("Symbol Label Wert",
#: #3710). Von Hand, nicht aus ``app.metric_catalog`` importiert (ADR-0127);
#: Drift-Waechter ``tests/test_kanal_parser_register_drift.py``.
TELEGRAM_WERT_SYMBOLE: dict[str, str] = {
    "temperature": "🌡️", "temperature_cold": "🌡️", "temperature_night": "🌡️",
    "temperature_day_low": "🌡️", "temperature_day_high": "🌡️", "wind_chill": "🌡️",
    "wind_chill_night": "🌡️", "wind_chill_day_low": "🌡️", "wind_chill_day_high": "🌡️",
    "humidity": "💧", "dewpoint": "💧", "wind": "💨", "gust": "🌬️", "wind_direction": "🧭",
    "precipitation": "🌧️", "rain_probability": "☔", "precip_type": "🌦️", "confidence": "🎯",
    "thunder": "⚡", "cape": "⚡", "snowfall_limit": "🌨️", "freezing_level": "🏔️",
    "snow_depth": "❄️", "fresh_snow": "🌨️", "cloud_total": "☁️", "cloud_low": "☁️",
    "cloud_mid": "☁️", "cloud_high": "☁️", "visibility": "👁️", "sunshine": "☀️",
    "uv_index": "🕶️", "pressure": "📈",
}
_WERT_SYMBOLE_LAENGSTE_ZUERST = sorted(set(TELEGRAM_WERT_SYMBOLE.values()), key=lambda s: -len(s))

#: metric_id -> (Label DE, Label EN) der Trip-Wertzeilen „Symbol Label Wert" im Block
#: „Auf einen Blick" (#3712). Von Hand, nicht aus ``app.metric_catalog`` importiert
#: (ADR-0127); Drift-Waechter ``tests/test_kanal_parser_register_drift.py``.
TELEGRAM_WERT_LABELS: dict[str, tuple[str, str]] = {
    "temperature": ("Temperatur", "Temperature"),
    "temperature_cold": ("Tiefsttemperatur-Alarm", "Low temperature alert"),
    "temperature_night": ("Tiefsttemperatur Nacht", "Night low"),
    "temperature_day_low": ("Tages-Tiefsttemperatur", "Daytime low"),
    "temperature_day_high": ("Tages-Höchsttemperatur", "Daytime high"),
    "wind_chill": ("Gefühlte Temperatur", "Feels-like temperature"),
    "wind_chill_night": ("Gefühlte Tiefsttemperatur Nacht", "Feels-like night low"),
    "wind_chill_day_low": ("Gefühlte Tages-Tiefsttemperatur", "Feels-like daytime low"),
    "wind_chill_day_high": ("Gefühlte Tages-Höchsttemperatur", "Feels-like daytime high"),
    "humidity": ("Luftfeuchte", "Humidity"), "dewpoint": ("Taupunkt", "Dew point"),
    "wind": ("Wind", "Wind"), "gust": ("Böen", "Wind gusts"),
    "wind_direction": ("Windrichtung", "Wind direction"),
    "precipitation": ("Niederschlag", "Precipitation"),
    "rain_probability": ("Regenwahrscheinlichkeit", "Rain probability"),
    "confidence": ("Sicherheit", "Confidence"), "thunder": ("Gewitter", "Thunderstorm"),
    "cape": ("Gewitterenergie (CAPE)", "Thunderstorm energy (CAPE)"),
    "snowfall_limit": ("Schneefallgrenze", "Snow line"),
    "precip_type": ("Niederschlagsart", "Precipitation type"),
    "cloud_total": ("Bewölkung", "Cloud cover"), "cloud_low": ("Tiefe Wolken", "Low clouds"),
    "cloud_mid": ("Mittelhohe Wolken", "Mid-level clouds"),
    "cloud_high": ("Hohe Wolken", "High clouds"), "visibility": ("Sichtweite", "Visibility"),
    "sunshine": ("Sonnenstunden", "Sunshine hours"), "uv_index": ("UV-Index", "UV index"),
    "pressure": ("Luftdruck", "Air pressure"),
    "freezing_level": ("Nullgradgrenze", "Freezing level"),
    "snow_depth": ("Schneehöhe", "Snow depth"), "fresh_snow": ("Neuschnee", "Fresh snow"),
}

#: Groessen mit zwei Telegram-Formen (Roh = Zahl, Einfach = Wort/Symbol/Kompass).
#: Von Hand (``STELLEN_ZWEI_FORMEN``, Stelle ``telegram``).
TELEGRAM_ZWEI_FORMEN: frozenset[str] = frozenset({
    "wind", "gust", "precipitation", "rain_probability", "cloud_total", "cloud_low",
    "cloud_mid", "cloud_high", "sunshine", "wind_direction",
})

#: Davon die Groessen, deren Katalog-Standard Einfach ist (ohne gespeicherte Wahl).
TELEGRAM_STANDARD_EINFACH: frozenset[str] = frozenset({
    "cloud_total", "cloud_low", "cloud_mid", "cloud_high", "sunshine", "wind_direction",
})

#: Spalten der Telegram-Segment-Tabelle ohne die Zeitspalte (Gesamtlimit 8).
TELEGRAM_TABELLEN_SPALTEN = 7

_COMPACT_LABEL_ZU_ID: dict[str, str] = {lbl: mid for mid, lbl in TELEGRAM_KUERZEL.items()}

_PLATZHALTER = {"-", "–", "?", ""}
#: Himmelsrichtungs-Kuerzel (EN und DE) -- narrow.py haengt sie an den Windwert
#: an ("20 W"), wenn wind_direction im Skalenmodus gemeinsam mit wind aktiv ist.
_HIMMELSRICHTUNGEN = {"N", "NE", "E", "SE", "S", "SW", "W", "NW", "NO", "O", "SO"}


def _zell_modus(wert: str) -> Optional[str]:
    """"raw" | "friendly" | None (Platzhalter/Null-Form -- kein Modus ablesbar)."""
    if wert in _PLATZHALTER:
        return None
    return "raw" if _ist_numerisch(wert) else "friendly"


def _hat_richtungs_suffix(wert: str) -> bool:
    """Endet die Zelle auf ein Himmelsrichtungs-Kuerzel ("20 W")?"""
    teile = wert.split()
    return len(teile) == 2 and teile[1] in _HIMMELSRICHTUNGEN


def _tabellen_tokens_mit_richtungs_merge(zeile: str, spaltenzahl: int) -> list[str]:
    """``zeile.split()``, mit Ruecklauf fuer die Windrichtungs-Verschmelzung
    (narrow.py: Windwert + Himmelsrichtung landen als EINE Zelle mit
    innerem Leerzeichen, z.B. "20 W"). Nur wenn genau EIN Token zu viel da
    ist UND eines davon ein Himmelsrichtungs-Kuerzel ist, wird es an das
    VORANGEHENDE Token zurueckgehaengt."""
    tokens = zeile.split()
    if len(tokens) == spaltenzahl:
        return tokens
    if len(tokens) == spaltenzahl + 1:
        for i, tok in enumerate(tokens):
            if tok in _HIMMELSRICHTUNGEN and i > 0:
                merged = tokens[:i - 1] + [f"{tokens[i-1]} {tok}"] + tokens[i + 1:]
                if len(merged) == spaltenzahl:
                    return merged
    return tokens


def parse_telegram_rich(bodies: list[str]) -> tuple[list[str], dict[str, Optional[str]]]:
    """Sucht ueber ALLE Bubble-Texte den Tabellenkopf (Zeile beginnend mit
    "Zt ") des ERSTEN Segments -- ignoriert Kurzuebersicht/Fusszeile/Nacht/
    Ausblick.

    B5-Regel: eine Spalte, deren gesamte gesampelte Zelle ein Platzhalter ist
    (Geisterspalte), zaehlt NICHT als "erscheint" -- ihr Kuerzel wird aus der
    ID-Liste entfernt (sie bleibt dadurch automatisch ohne Reihenfolge-/
    Roh-Einfach-Zelle, s. Matrix-Regel "nur bei beidseitiger Praesenz").
    """
    for body in bodies:
        zeilen = body.splitlines()
        for i, zeile in enumerate(zeilen):
            if zeile.startswith("Zt "):
                kopf = zeile.split()
                daten = _tabellen_tokens_mit_richtungs_merge(zeilen[i + 1], len(kopf))
                assert len(kopf) == len(daten), (
                    f"Telegram-Tabellenkopf/-zeile passen nicht zusammen: "
                    f"{kopf!r} vs {daten!r}"
                )
                ids, modi = [], {}
                for label, wert in zip(kopf[1:], daten[1:]):
                    mid = _COMPACT_LABEL_ZU_ID.get(label)
                    if mid is None:
                        continue
                    modus = _zell_modus(wert)
                    if modus is None:
                        continue  # Geisterspalte: zaehlt nicht als "erscheint"
                    ids.append(mid)
                    modi[mid] = modus
                    # #2422 S6 (B5): ist die Windrichtung im Skalenmodus in die
                    # Windzelle verschmolzen ("20 W"), ERSCHEINT sie -- als
                    # Kompass-Sektor, also "friendly" -- direkt an der Windzelle.
                    if mid == "wind" and _hat_richtungs_suffix(wert):
                        ids.append("wind_direction")
                        modi["wind_direction"] = "friendly"
                return ids, modi
    raise AssertionError("Kein Telegram-Tabellenkopf ('Zt ...') in den Bubbles gefunden")


def telegram_tabelle(zeilen: list[str]) -> tuple[list[str], list[list[str]]]:
    """Kopf-Woerter (mit Zeitspalte) und Zellen je Datenzeile einer Telegram-
    Segment-Tabelle. Die Zellen werden an den Spaltenanfaengen der Kopfzeile
    geschnitten (der Renderer fuellt jede Zelle mit ``ljust`` auf die Spalten-
    breite): Zellen mit Leerzeichen ("20 W") bleiben ganz, kein Raten ueber
    Wortgrenzen."""
    treffer = list(re.finditer(r"\S+", zeilen[0]))
    labels = [m.group() for m in treffer]
    starts = [m.start() for m in treffer]
    zeilen_zellen = []
    for zeile in zeilen[1:]:
        zellen = [zeile[st:(starts[i + 1] if i + 1 < len(starts) else None)].strip()
                  for i, st in enumerate(starts)]
        zeilen_zellen.append(zellen)
    return labels, zeilen_zellen


# ---------------------------------------------------------------------------
# Telegram, Orte-Briefing (#3574; Format seit #3710 / ADR-0134)
# ---------------------------------------------------------------------------
# Das Orte-Briefing ist eine Nachrichtenliste ``[Kopf, Ort_1, ..., Ort_n]`` in
# Telegram-HTML: je Ort ``<b>📍 Name</b>``, amtliche Warnzeilen, die ersten
# ``COMPARE_TELEGRAM_ZELLEN_JE_ORT`` Werte sichtbar je EINE Zeile ``Symbol Label Wert``
# (Ampelpunkt + Fett ab gelb), der Rest in EINEM ``<blockquote expandable>``
# ("Weitere Werte", "ohne Wert: ...", 3-Tages-Ausblick als ``<pre>``, Quellen).
#: Sichtbare Werte je Ortsnachricht; ab Platz 8 stehen sie im aufklappbaren Block.
COMPARE_TELEGRAM_ZELLEN_JE_ORT = 7
_ZELLTRENNER = " · "
ORT_PIN = "📍 "
AMPELPUNKTE = ("🟡", "🟠", "🔴")
AUSBLICK_KOPF = ("3-Tages-Ausblick", "3-day outlook")
WEITERE_WERTE_KOPF = ("Weitere Werte", "More values")
_FORTSETZUNG = re.compile(r" \((?:Fortsetzung|continued)\)$")
_TAG = re.compile(r"<[^>]+>")
_PUNKT_VORN = re.compile(r"^(?:🟡|🟠|🔴|🟢) ")
AUFKLAPP_AUF = "<blockquote expandable>"
AUFKLAPP_ZU = "</blockquote>"


def compare_telegram_erwartung(erwartet: Optional[list[str]]) -> tuple[list[str], int]:
    """(Werte je Ort, Anzahl verdraengter Groessen). #3047 Runde 7 (AC-24): nichts
    faellt weg -- die ersten ``COMPARE_TELEGRAM_ZELLEN_JE_ORT`` stehen sichtbar, alle
    weiteren im aufklappbaren Block derselben Ortsnachricht (ADR-0134)."""
    if erwartet is None:
        return [], 0
    return list(erwartet), 0


def telegram_klartext(nachricht: str) -> str:
    """Telegram-HTML so, wie der Empfaenger es liest: Tags weg, Entities aufgeloest."""
    import html

    return html.unescape(_TAG.sub("", nachricht))


def ohne_ampelpunkt(zeile: str) -> str:
    """Ampelpunkt am Zeilenanfang entfernen (``🟡 Wind 35 km/h`` -> ``Wind 35 km/h``)."""
    return _PUNKT_VORN.sub("", zeile)


def wert_symbol(zeile: str) -> tuple[Optional[str], str]:
    """(Symbol, Rest) einer Wertzeile (Klartext, Ampelpunkt wird entfernt):
    ``🌡️ Temp max 11°C`` -> (``🌡️``, ``Temp max 11°C``); ohne bekanntes Symbol
    vorn ``(None, Zeile ohne Ampelpunkt)`` (#3710)."""
    zeile = ohne_ampelpunkt(zeile)
    for sym in _WERT_SYMBOLE_LAENGSTE_ZUERST:
        if zeile.startswith(sym + " "):
            return sym, zeile[len(sym) + 1:]
    return None, zeile


def trip_wertzeile(zeile_html: str, lang: str) -> Optional[tuple[str, str, Optional[str]]]:
    """(metric_id, Wert, Ampelpunkt oder ``None``) einer Trip-Wertzeile
    ``[Punkt ]Symbol Label Wert`` (#3712) oder ``None``. Symbol und Label muessen
    zur selben Groesse gehoeren; laengstes Label gewinnt (``Wind gusts`` vor ``Wind``)."""
    klar = telegram_klartext(zeile_html).strip()
    punkt = next((p for p in AMPELPUNKTE if klar.startswith(p + " ")), None)
    sym, rest = wert_symbol(klar)
    nr = 1 if lang == "en" else 0
    for mid, labels in sorted(TELEGRAM_WERT_LABELS.items(), key=lambda kv: -len(kv[1][nr])):
        lbl = labels[nr]
        if TELEGRAM_WERT_SYMBOLE.get(mid) == sym and (rest == lbl or rest.startswith(lbl + " ")):
            return mid, rest[len(lbl):].strip(), punkt
    return None


def ist_ortsnachricht(nachricht: str) -> bool:
    """Eine Ortsnachricht beginnt mit ``📍 Name`` (die Kopf-Nachricht nie)."""
    return telegram_klartext(nachricht).lstrip().startswith(ORT_PIN)


def telegram_ortsbloecke(nachrichten: "list[str] | str", orte: Optional[list[str]] = None
                         ) -> tuple[list[str], list[tuple[str, list[str]]]]:
    """(Kopfzeilen, [(Ortsname, Zeilen ohne Ampelpunkt)]) im Klartext. Eingabe: die
    Nachrichtenliste (HTML) oder EIN Text (Nachrichten mit Leerzeile verbunden, wie die
    Kanalvorschau). Ein Ort beginnt mit der Zeile ``📍 Name`` und reicht bis zum
    naechsten; ``orte`` (optional) beschraenkt auf diese Namen."""
    if isinstance(nachrichten, list):
        text = "\n\n".join(telegram_klartext(n) for n in nachrichten)
    else:
        text = telegram_klartext(nachrichten)
    kopf: list[str] = []
    bloecke: list[tuple[str, list[str]]] = []
    aktuell: Optional[list[str]] = None
    for zeile in text.split("\n"):
        if zeile.startswith(ORT_PIN):
            name = zeile[len(ORT_PIN):].strip()
            aktuell = [] if orte is None or name in orte else None
            if aktuell is not None:
                bloecke.append((name, aktuell))
        elif zeile.strip():
            if aktuell is not None:
                aktuell.append(ohne_ampelpunkt(zeile.strip()))
            elif not bloecke:
                kopf.append(zeile.strip())
    return kopf, bloecke


def telegram_wertzeile(zeile: str, labels: list[str]) -> Optional[tuple[str, str]]:
    """(Beschriftung, Wert) einer Wertzeile (Klartext) oder ``None``. Laengste
    Beschriftung gewinnt (``Wolken tief`` vor ``Wolken``); ein Wert beginnt nie mit dem
    Trenner (``Gewitter · Do 29.10.`` ist eine Warnzeile)."""
    zeile = wert_symbol(zeile.strip())[1]
    for lbl in sorted(set(labels), key=lambda s: -len(s)):
        if zeile.startswith(lbl + " "):
            wert = zeile[len(lbl) + 1:].strip()
            return (lbl, wert) if wert and not wert.startswith("·") else None
    return None


def orte_nachricht_zerlegen(nachricht: str) -> dict:
    """Ortsnachricht (HTML) -> ``name``, ``kopf_html`` (erste Zeile), ``sichtbar``
    (HTML-Zeilen vor dem aufklappbaren Block), ``aufklappbar`` (HTML-Zeilen im ersten
    Block oder ``None``), ``bloecke`` (Anzahl), ``danach`` (Text hinter dem Block)."""
    zeilen = nachricht.split("\n")
    name = telegram_klartext(zeilen[0]).strip()
    name = name[len(ORT_PIN):].strip() if name.startswith(ORT_PIN) else name
    vor, auf, rest = "\n".join(zeilen[1:]).partition(AUFKLAPP_AUF)
    innen, zu, danach = rest.partition(AUFKLAPP_ZU)
    return {
        "name": name, "kopf_html": zeilen[0],
        "sichtbar": [z for z in vor.split("\n") if z.strip()],
        "aufklappbar": [z for z in innen.split("\n") if z.strip()] if auf else None,
        "bloecke": nachricht.count(AUFKLAPP_AUF),
        "danach": danach.strip() if zu else rest.strip(),
    }


def telegram_zellen(zeile: str, labels: list[str]) -> Optional[list[tuple[str, str]]]:
    """(Beschriftung, Wert) je Zelle einer Zeile, oder ``None``, wenn sie mit keiner
    bekannten Beschriftung beginnt. Seit ADR-0134 steht je Zeile EIN Wert; ein
    Bruchstueck ohne Beschriftung hinter `` · `` (``Gewitter mittel · CAPE,
    Blitzdichte``, Stunde ``· 14 Uhr``) gehoert zur Zelle davor. Laengste
    Beschriftung gewinnt (``Wolken tief`` vor ``Wolken``)."""
    sortiert = sorted(set(labels), key=lambda s: -len(s))

    def beschriftung(teil: str) -> Optional[str]:
        return next((lbl for lbl in sortiert if teil.startswith(lbl + " ")), None)

    zellen: list[tuple[str, str]] = []
    for teil in ohne_ampelpunkt(zeile).split(_ZELLTRENNER):
        teil = wert_symbol(teil)[1]  # #3710: Symbol vor jeder Zelle ("Symbol Label Wert")
        lbl = beschriftung(teil)
        if lbl is not None:
            zellen.append((lbl, teil[len(lbl) + 1:]))
        elif zellen:
            zellen[-1] = (zellen[-1][0], f"{zellen[-1][1]}{_ZELLTRENNER}{teil}")
        else:
            return None
    return zellen


def parse_compare_telegram(text: "list[str] | str", orte: list[str],
                           labels: list[tuple[str, str]]) -> tuple[dict[str, list[str]], Optional[int]]:
    """Orte-Telegram (Nachrichtenliste oder ein Text) -> ({Ort: [Schluessel in
    Wertfolge, sichtbar und aufklappbar]}, Zahl eines ALTEN Ueberlauf-Hinweises
    ``… +N weitere Wettergroessen`` oder ``None``). Werte stehen vor dem sichtbaren
    3-Tages-Ausblick und, seit #3869, dahinter unter "Weitere Werte"; die Zeilen des
    Ausblicks selbst zaehlen nicht. Eine ``(Fortsetzung)`` gehoert zum Ort davor.
    ``labels`` = [(Beschriftung, Schluessel)]."""
    nach_label = dict(labels)
    ergebnis: dict[str, list[str]] = {}
    hinweis: Optional[int] = None
    ausblick = False
    for name, zeilen in telegram_ortsbloecke(text)[1]:
        ort = name if name in orte else _FORTSETZUNG.sub("", name)
        if ort not in orte:
            continue
        ausblick = ausblick and ort != name  # in der Fortsetzung laeuft der Abschnitt weiter
        keys = ergebnis.setdefault(ort, [])
        for zeile in zeilen:
            if zeile in AUSBLICK_KOPF:
                ausblick = True
            elif zeile in WEITERE_WERTE_KOPF:
                ausblick = False
            if ausblick:
                continue
            m = re.match(r"^… \+(\d+) weitere Wettergrößen", zeile)
            if m:
                hinweis = int(m.group(1))
                continue
            wz = telegram_wertzeile(zeile, list(nach_label))
            if wz is not None:
                keys.append(nach_label[wz[0]])
    return ergebnis, hinweis
