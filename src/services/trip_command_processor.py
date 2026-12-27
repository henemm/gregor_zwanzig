"""
Channel-agnostic Trip Command Processor.

Processes remote trip commands via `### key: value` syntax from any inbound
channel (Email, SMS). Returns CommandResult with confirmation text for the
caller to send back on the same channel.

SPEC: docs/specs/modules/trip_command_processor.md v2.1
"""
from __future__ import annotations

import dataclasses
import json
import logging
import contextvars
import re
import time
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple, Optional

from app.ampel import resolve_ampel, thunder_color
from app.loader import (
    LoaderError,
    get_data_dir,
    get_snapshots_dir,
    load_all_trips,
    update_trip,
)
from services.file_lock import LockTimeout
from app.thunder_scale import thunder_label
from i18n import Lang, fmt_date, resolve_user_lang, t, tn
from app.metric_catalog import (
    get_all_metrics,
    get_metric,
    kurzform_kuerzel,
    metric_command_words,
    normalize_command_word,
)
from app.trip import Stage, Trip
from output.metric_format import (
    PRECIP_TYPE_LABEL_DE,
    THUNDER_LABEL_DE,
    drilldown_metrik,
    format_value,
    himmelsrichtung,
    round_text,
    thunder_label_value,
)
from output.tokens.metrics import LEVELS as _STUFENBUCHSTABEN
from services.trip_day import anchor_tz, display_tz, trip_local_now, trip_local_today
from services.trip_selection import _gsm7_sicher
from utils.ascii_fold import fold_ascii
from utils.timezone import UTC, local_dt, local_fmt, local_hour

if TYPE_CHECKING:  # nur fuer die Typangabe — zur Laufzeit bleibt der
    # Import von ``weather_extractor`` wie bisher call-time (Issue #1818).
    from services.weather_extractor import TimelineResult

logger = logging.getLogger(__name__)
# #2439 (AC-1): Laufzeit-Journal, eine Zeile je Befehl -- ohne Texte/Adressen/Nummern.
dauer_logger = logging.getLogger("befehl_dauer")


def _norm(s: str) -> str:
    """Normalisiert Trip-Namen: Leerzeichen↔Unterstrich, Mehrfach-WS, lowercase."""
    return re.sub(r"\s+", " ", s.replace("_", " ")).strip().lower()


def _norm_gefaltet(s: str) -> str:
    """F004 (#2282 Fix-Loop 2): dieselbe Faltung wie die Premium-SMS-
    Rueckfrage (``trip_selection._gsm7_sicher``, EINE Quelle), zusaetzlich
    per ``_norm`` normalisiert. Nur als FALLBACK nach einem gescheiterten
    exakten ``_norm``-Vergleich einzusetzen — sonst antwortet der Nutzer auf
    den in einer Rueckfrage angezeigten, gefalteten Namen ("Zuerich" statt
    "Zürich") und findet nichts (kostenpflichtige Rueckfrage-Endlosschleife)."""
    return _norm(_gsm7_sicher(s))


def _orte_des_nutzers(user_id: str) -> dict:
    """Orte DIESES Nutzers als ``{id: SavedLocation}`` (#3546) — Grundlage
    des Ortstags eines Vergleichs (``preset_ortstag``). Geteilt von Telegram-,
    SMS-Reader und Befehlsverarbeiter; ``user_id`` stammt aus dem Eingang."""
    from app.loader import load_all_locations

    return {o.id: o for o in load_all_locations(user_id=user_id)}


def _rest_ist_gueltiger_befehl(rest: str) -> bool:
    """Adversary F002 (#2282 Fix-Loop 1): Gueltigkeits-Pruefung fuer den Rest
    NACH einem moeglichen Namens-Praefix. Heisst ein Trip/Vergleich zufaellig
    wie ein Steuerbefehl (z. B. "Pause"), darf ``match_leading_name`` das
    Wort nicht als Name konsumieren, wenn gar kein eigener Befehl mehr
    uebrigbleibt ODER der Rest fuer sich allein nicht erkennbar ist ("pause
    2d" mit Trip "Pause": der Rest "2d" ist ohne den vorangestellten Namen
    KEIN eigener Befehl -- die ganze Nachricht ist dann der Befehl, nicht
    Name+Rest). Instanziert ``TripCommandProcessor`` nur zur Wiederverwendung
    von ``_parse_command`` (zustandslos, keine Nebenwirkungen) -- keine
    zweite Parse-Logik."""
    if not rest:
        return False
    key, _value = TripCommandProcessor()._parse_command(rest)
    if key is not None:
        return True
    return bool(_metric_id_for_word(_erstes_wort(rest)))


def match_leading_name(
    text: str, trips: list, presets: list[dict],
) -> tuple[str, str, str | None, object] | None:
    """Prueft, ob ``text`` mit dem (tolerant normalisierten) Namen eines
    Trips oder Ortsvergleichs beginnt (Issue #2282 Abschnitt 2/4) — laengster
    Treffer gewinnt, aber NUR wenn danach ein fuer sich gueltiger Befehl
    folgt (Adversary F002, sonst Rueckfall auf die aktive Auswahl). Liefert
    ``(Name-Praefix wie im Originaltext, Rest, kind, ziel)`` oder ``None``.

    ``kind``/``ziel`` (Adversary F001-Nachtrag, Fix-Loop 2): derselbe
    Namens-Treffer, der ohnehin fuer Praefix/Rest berechnet wird, traegt die
    Kind-Zugehoerigkeit UND das getroffene Objekt gleich mit — der Reader
    braucht das fuer die Lade-Nachrichten-Entscheidung UND kann
    ``resolved_kind``/``resolved_preset_id`` direkt setzen, ohne eine zweite
    Suchlogik zu bauen. ``kind`` ist ``"route"``/``"vergleich"`` bei
    eindeutigem Treffer, sonst ``None`` (Namensgleichheit Trip<->Vergleich —
    ``ziel`` ist dann ebenfalls ``None``, ``process()``/``_resolve_vergleich``
    loest die Rueckfrage identisch zum aktiven-Auswahl-Pfad auf).
    """
    raw_words = text.strip().split()
    if not raw_words:
        return None
    kandidaten: list[tuple[str, str, object]] = [
        ("route", t.name, t) for t in trips if getattr(t, "name", "")
    ] + [
        ("vergleich", p.get("name", ""), p) for p in presets if p.get("name")
    ]
    if not kandidaten:
        return None
    max_len = max(len(_norm(n).split()) for _, n, _obj in kandidaten)
    for wortzahl in range(min(max_len, len(raw_words)), 0, -1):
        prefix = " ".join(raw_words[:wortzahl])
        rest = " ".join(raw_words[wortzahl:])
        exakt = [(k, obj) for k, n, obj in kandidaten if _norm(n) == _norm(prefix)]
        if exakt:
            if not _rest_ist_gueltiger_befehl(rest):
                continue
            kinds = {k for k, _obj in exakt}
            kind, ziel = (kinds.pop(), exakt[0][1]) if len(kinds) == 1 else (None, None)
            return prefix, rest, kind, ziel
        # F004 (#2282 Fix-Loop 2): kein exakter Treffer -- gefaltete Form
        # probieren (Antwort auf eine Premium-SMS-Rueckfrage, F003). Mehrere
        # gefaltete Treffer sind mehrdeutig, NIE stillschweigend der erste.
        fold_p = _norm_gefaltet(prefix)
        gefaltet = [(k, obj) for k, n, obj in kandidaten if _norm_gefaltet(n) == fold_p]
        if gefaltet and _rest_ist_gueltiger_befehl(rest):
            kind, ziel = gefaltet[0] if len(gefaltet) == 1 else (None, None)
            return prefix, rest, kind, ziel
    return _praefix_treffer(raw_words, kandidaten, max_len)


_MIN_PRAEFIX = 4


def _ist_praefix(name: str, fold_p: str) -> bool:
    """Bug #2615 (AC-8): gefalteter Eingabename (>= 4 Zeichen) ist Praefix
    des gefalteten Kandidaten-Namens (gekuerzte Premium-SMS-Rueckfrage)."""
    return len(fold_p) >= _MIN_PRAEFIX and _norm_gefaltet(name).startswith(fold_p)


def _praefix_treffer(
    raw_words: list[str], kandidaten: list[tuple[str, str, object]], max_len: int,
) -> tuple[str, str, str | None, object] | None:
    """Bug #2615 (AC-8): LETZTER Fallback nach exakt/gefaltet ueber alle
    Wortzahlen -- eindeutiges Praefix mit gueltigem Befehls-Rest. Mehrere
    Treffer sind mehrdeutig (``kind``/``ziel`` ``None``), nie der erste."""
    for wortzahl in range(min(max_len, len(raw_words)), 0, -1):
        prefix = " ".join(raw_words[:wortzahl])
        rest = " ".join(raw_words[wortzahl:])
        fold_p = _norm_gefaltet(prefix)
        treffer = [(k, obj) for k, n, obj in kandidaten if _ist_praefix(n, fold_p)]
        if treffer and _rest_ist_gueltiger_befehl(rest):
            kind, ziel = treffer[0] if len(treffer) == 1 else (None, None)
            return prefix, rest, kind, ziel
    return None


# ---------------------------------------------------------------------------
# DTOs
# ---------------------------------------------------------------------------

@dataclass
class InboundMessage:
    """Channel-agnostic inbound command DTO."""
    trip_name: str
    body: str
    sender: str
    channel: str            # "email", "telegram", "sms" oder "premium_sms"
    received_at: datetime
    user_id: str
    # Issue #2282 Abschnitt 3: additive Felder, Default None = Trip-Verhalten
    # unveraendert. Ein Reader, der bereits eindeutig ueber
    # ``trip_selection.resolve_active_target`` auf einen Ortsvergleich
    # aufgeloest hat, setzt beide — ``process()`` sucht dann nicht erneut
    # ueber den Namen (Namensgleichheits-Fall AC-7).
    resolved_kind: str | None = None
    resolved_preset_id: str | None = None
    # #2417 AC-5: Telegram-Reader entscheidet die Antwortsprache (Stil des
    # Ziels bzw. gesendetes Wort); Premium-SMS ist immer englisch.
    englisch: bool = False


@dataclass
class StageShift:
    """Single stage date shift for confirmation display."""
    stage_name: str
    old_date: date
    new_date: date


@dataclass
class CommandResult:
    """Result of command processing with confirmation text."""
    success: bool
    command: str
    confirmation_subject: str
    confirmation_body: str
    trip_name: Optional[str] = None
    shifts: Optional[list[StageShift]] = None
    reply_markup: Optional[dict] = None
    # Issue #1007: True bei erfolgreichem heute/morgen-On-Demand-Briefing —
    # das Briefing selbst IST die Antwort, keine zusätzliche Bestätigung senden.
    suppress_email_reply: bool = False


# ---------------------------------------------------------------------------
# Command Parsing
# ---------------------------------------------------------------------------

_COMMAND_PATTERN = re.compile(r"^###\s+(\S+?)(?:[:\s]\s*(.+))?$")

_VALID_COMMANDS = {"ruhetag", "report", "startdatum", "abbruch", "status", "hilfe", "now", "weiter", "pause", "skip", "strecke", "kuerzel"}

# Bare-keyword mapping (case-insensitive): keyword → internal key
# Kanalübergreifender Grundbefehlssatz (Issue #731): HEUTE/MORGEN/JETZT/GEWITTER/RUHETAG/STATUS/STOP/WEITER/HILFE/PAUSE/SKIP
_BARE_KEYWORD_MAP = {
    "heute":    "heute",
    "morgen":   "morgen",
    "jetzt":    "now",
    "now":      "now",
    "gewitter": "heute_gewitter",
    "ruhetag":  "ruhetag",
    "status":   "status",
    "stop":     "abbruch",
    "weiter":   "weiter",
    "hilfe":    "hilfe",
    "help":     "hilfe",
    "glance":   "glance",
    "pause":    "pause",
    "skip":     "skip",
    "strecke":  "strecke",
    "kuerzel":  "kuerzel",
    "kürzel":   "kuerzel",  # i18n-log: Eingabe-Alias (Befehlswort), kein Ausgabetext
    "startdatum": "startdatum",
    "report":   "report",
}

# Issue #2134: EINE Quelle fuer den Steuerbefehlssatz — Hilfe, beide
# Fehlertexte des Prozessors, der Telegram-Fehlertext und beide E-Mail-
# Fussz. leiten ihren Text hieraus ab. Vorher waren das acht handgepflegte
# Listen, von denen keine zwei uebereinstimmten (der Nutzer bekam je nach
# Kanal und Fehlerweg eine andere Auskunft darueber, was er darf).
# Aufbau je Eintrag: (Wort, Argumentform, Beschreibung, kinds). Aliase stehen
# in der Beschreibung statt als eigener Eintrag — sie sind keine zweite
# Faehigkeit. Issue #2282 Abschnitt 7: ``kinds`` ist die EINZIGE Quelle
# sowohl fuer die Vergleichs-Hilfe als auch fuer die generische
# Ablehnungsantwort "gibt es beim Ortsvergleich nicht" — keine zweite,
# handgepflegte Liste.
_ROUTE_ONLY = frozenset({"route"})
_BEIDE_KINDS = frozenset({"route", "vergleich"})


class _Befehl(NamedTuple):
    """Ein Steuerbefehl (#2417 Kurzform englisch AC-1): Leser greifen per
    Feldname zu. ``wirkung_en`` sagt, was zurueckkommt (keine
    Wortuebersetzung); ``arg_en``/``wirkung_en_vergleich`` sind die
    Kurzform-Argumentform bzw. die abweichende Vergleichs-Wirkung."""
    wort: str
    wort_en: str
    arg: str
    beschreibung_de: str
    wirkung_en: str
    kinds: frozenset
    arg_en: str = ""
    wirkung_en_vergleich: str = ""
    #: #2282 S2: Beschreibung am Ortsvergleich (Hilfe, Mail-Befehlsblock);
    #: gesetzt ⇒ dort auch ohne Argumentform.
    beschreibung_de_vergleich: str = ""
    #: #2673: englische Beschreibungen (Langform-Hilfe, Mail-Befehlsblock).
    beschreibung_en: str = ""
    beschreibung_en_vergleich: str = ""


def _befehl(wort: str, wort_en: str, arg: str, wirkung_en: str, kinds: frozenset,
            arg_en: str = "", wirkung_en_vergleich: str = "", *,
            vergleich: bool = False) -> _Befehl:
    """#2673: Beschreibungen aus dem Katalog ``inbound.befehl.<wort>.*``;
    Woerter, Argumentformen und Kurzform-Wirkungen bleiben Protokoll-Literale."""
    def _text(element: str, lang: Lang) -> str:
        return t(f"inbound.befehl.{wort}.{element}", lang)

    vgl = "beschreibung_vergleich"
    return _Befehl(
        wort, wort_en, arg, _text("beschreibung", "de"), wirkung_en, kinds, arg_en,
        wirkung_en_vergleich, _text(vgl, "de") if vergleich else "",
        _text("beschreibung", "en"), _text(vgl, "en") if vergleich else "",
    )


_COMMAND_SPECS: tuple[_Befehl, ...] = (
    _befehl("heute", "today", "", "today's stage weather", _BEIDE_KINDS, "", "today",
            vergleich=True),
    _befehl("morgen", "tomorrow", "", "tomorrow's stage weather", _BEIDE_KINDS, "",
            "tomorrow", vergleich=True),
    _befehl("jetzt", "now", "", "rain/storm next 2h", _ROUTE_ONLY),
    _befehl("gewitter", "storms", "", "storm risk today", _ROUTE_ONLY),
    _befehl("strecke", "route", "[km]", "rain areas ahead", _ROUTE_ONLY, "km"),
    _befehl("ruhetag", "restday", "[N]", "shift stages n days", _ROUTE_ONLY, "n"),
    _befehl("status", "status", "", "today + next stages", _ROUTE_ONLY),
    _befehl("pause", "pause", "[2d / 12h]", "no briefings 2 days/12H", _BEIDE_KINDS,
            "2D", "no briefings until RESUME"),
    _befehl("skip", "skip", "", "skip next briefing", _ROUTE_ONLY),
    _befehl("stop", "stop", "", "end briefings", _ROUTE_ONLY),
    _befehl("weiter", "resume", "", "restart briefings", _BEIDE_KINDS),
    _befehl("hilfe", "help", "", "this list", _BEIDE_KINDS),
    _befehl("kuerzel", "codes", "", "code meanings", _BEIDE_KINDS),
    _befehl("startdatum", "startdate", "JJJJ-MM-TT", "move start", _ROUTE_ONLY, "date"),
    _befehl("report", "report", "[morning / evening]", "send now", _BEIDE_KINDS,
            "evening", "all", vergleich=True),
)

# #2417 AC-2: die englischen Woerter wirken wie ihr deutsches Pendant --
# abgeleitet aus DERSELBEN Quelle, keine dritte Wortliste.
_BARE_KEYWORD_MAP.update({
    s.wort_en: _BARE_KEYWORD_MAP.get(s.wort, s.wort) for s in _COMMAND_SPECS
})
# #2673 (Glossar, Tech-Lead-Entscheid F001): ABBRUCH/CANCEL -- Alias von STOP,
# keine eigene Zeile in _COMMAND_SPECS -- gelten NUR als ganze Befehlszeile
# ("Cancel", "/abbruch", "CANCEL!"), nie als erstes Wort eines Satzes
# ("Cancel my rest day please"). STOP bleibt unveraendert in _BARE_KEYWORD_MAP.
_NUR_ALS_GANZE_ZEILE = {"abbruch": "abbruch", "cancel": "abbruch"}


def ganzzeilen_befehl(zeile: str) -> Optional[str]:
    """Interner Schluessel, wenn ``zeile`` (ohne Zitat-/Slash-Praefix,
    unsichtbare Zeichen und Satzzeichen am Ende) GENAU ein Nur-ganze-Zeile-
    Wort ist, sonst ``None``."""
    teile = _ohne_praefix(zeile).split()
    if len(teile) != 1:
        return None
    return _NUR_ALS_GANZE_ZEILE.get(_bereinigtes_bare_keyword(teile[0]).lower())


def _argumentform(s: _Befehl, lang: Lang) -> str:
    """Argumentform der Langform; nur ``JJJJ-MM-TT`` ist sprachabhaengig."""
    return t("inbound.befehl.startdatum.arg", lang) if s.wort == "startdatum" else s.arg


def command_rows(kind: str = "route", *, lang: Lang = "de") -> list[tuple[str, str]]:
    """(Befehl inkl. Argumentform, Beschreibung) je Eintrag — z.B.
    ``("PAUSE [2d / 12h]", "Briefings für Dauer unterbrechen")``.

    Bewusst eine FUNKTION und keine vorberechnete Konstante: alle Texte lesen
    ``_COMMAND_SPECS`` zur Aufrufzeit, sonst waeren sie wieder
    danebengeschriebene Kopien (Mutations-Gegenprobe AC-10).
    """
    # Ortsvergleich pausiert unbefristet (AC-29 #2417): PAUSE ohne Dauer.
    # #2282 S2: REPORT/HEUTE/MORGEN mit eigenem Vergleichs-Wortlaut, ohne Argument.
    # #2673: ``lang="en"`` zeigt die englischen Woerter (``wort_en``) und
    # Beschreibungen; ``de`` ist byte-gleich zu vorher.
    vergleich, en = kind == "vergleich", lang == "en"
    zeilen = []
    for s in _COMMAND_SPECS:
        if kind not in s.kinds:
            continue
        vgl = (s.beschreibung_en_vergleich if en else s.beschreibung_de_vergleich) if vergleich else ""
        arg = "" if vergleich and (s.wort == "pause" or vgl) else _argumentform(s, lang)
        zeilen.append((f"{(s.wort_en if en else s.wort).upper()} {arg}".strip(),
                       vgl or (s.beschreibung_en if en else s.beschreibung_de)))
    return zeilen


def bare_keywords() -> frozenset[str]:
    """Alle als Alleinwort erkannten Steuerbefehle, kleingeschrieben — inkl.
    Aliase (NOW, HELP), die in ``_COMMAND_SPECS`` nur in der Beschreibung
    stehen.

    Gebraucht vom Premium-SMS-Reader (Issue #2154): dort muss ein
    vorangestellter Verknuepfungs-Code vom Befehlstext getrennt werden, und
    RUHETAG/STRECKE haben zufaellig genau die Code-Gestalt. Bewusst eine
    Funktion auf ``_BARE_KEYWORD_MAP`` statt einer zweiten Liste — eine Kopie
    drifteter beim naechsten neuen Befehl auseinander.
    """
    return frozenset(_BARE_KEYWORD_MAP)


def command_overview(en: bool = False) -> str:
    """Einzeilige Aufzaehlung des Befehlssatzes — fuer Fehlertexte."""
    return ", ".join((s.wort_en if en else s.wort).upper() for s in _COMMAND_SPECS)


def unknown_command_body(prefix: str, en: bool = False, *, lang: Lang = "de") -> str:
    """Fehlertext bei unbekanntem Kommando — aus derselben Quelle wie die
    Erkennung. Genutzt von beiden Fehlerwegen des Prozessors UND vom
    Telegram-Reader; der Verweis auf HILFE traegt die Wetter-Groessen nach,
    deren volle Katalogliste jede Fehlermeldung sprengen wuerde. ``en``
    (#2417 Abschnitt H): englische Fassung fuer Kurzform-Kanaele. ``lang``
    (#2673): Langform in der Kontosprache."""
    if en:
        return (
            f"{prefix}\nCommands: {command_overview(en=True)}\n"
            "Weather codes: send a code (CODES lists them)."
        )
    liste = command_overview(en=lang == "en")
    return (f"{prefix}\n{t('inbound.unbekannt.verfuegbar', lang, liste=liste)}\n"
            f"{t('inbound.unbekannt.wetter', lang)}")


def hilfe_langform(kind: str = "route", *, lang: Lang = "de") -> str:
    """Langform-Hilfe (#2673): Befehle aus ``command_rows``, beim Trip dazu die
    Wetter-Groessen aus ``get_all_metrics()`` (Name ``metric.label(lang)``,
    Kuerzel ``col_label``/``sms_code`` unveraendert). ``de`` byte-gleich."""
    zeilen = [t("inbound.hilfe.kopf", lang), ""]
    # AC-29 (#2417): Vergleichs-PAUSE ohne Dauer -- steckt in command_rows.
    for label, beschreibung in command_rows(kind, lang=lang):
        zeilen.append(f"  {label:<21} – {beschreibung}")
    if kind == "vergleich":
        return "\n".join(zeilen)
    zeilen += ["", t("inbound.hilfe.wetter_kopf", lang), ""]
    for metric in get_all_metrics():
        einheit = metric.display_unit or metric.unit
        # Zweitschreibweise nur zeigen, wenn sie eine ANDERE ist —
        # `UV / UV` waere eine Auswahl ohne Unterschied.
        zweit = (
            metric.sms_code
            if normalize_command_word(metric.sms_code)
            not in ("", normalize_command_word(metric.col_label))
            else ""
        )
        kuerzel = f"{metric.col_label} / {zweit}".rstrip(" /")
        zeilen.append(
            f"  {kuerzel:<16} – {metric.label(lang)}" + (f" ({einheit})" if einheit else ""))
    return "\n".join(zeilen)


def hilfe_kurzform(kind: str = "route") -> str:
    """HELP der Kurzform (#2417 AC-8): je Befehl ``wort_en`` + Wirkung, alles
    aus ``_COMMAND_SPECS``; beim Ortsvergleich nur dessen ``kinds`` und die
    unbefristete PAUSE (Vorgaenger-AC-29), ohne Kuerzel-Zeile."""
    vergleich = kind == "vergleich"
    zeilen = ["Commands (German works too):"]
    for s in _COMMAND_SPECS:
        if kind not in s.kinds or s.wort == "hilfe":
            continue
        arg = "" if vergleich else s.arg_en
        wirkung = (s.wirkung_en_vergleich if vergleich else "") or s.wirkung_en
        zeilen.append(f"{s.wort_en.upper()}{' ' + arg if arg else ''} - {wirkung}")
    if not vergleich:
        zeilen.append("Send a code (e.g. R) for its values.")
    return "\n".join(zeilen)


def premium_sms_kurzhilfe() -> str:
    """Kompatibilitaets-Name: die Premium-SMS-Hilfe IST die HELP-Kurzform."""
    return hilfe_kurzform("route")


#: CODES/KUERZEL (#2417 AC-9/AC-10/AC-23): NUR Reihenfolge und Gruppierung
#: der Kuerzel. Die Bedeutungen stehen ausschliesslich im Metrik-Katalog,
#: in ``tokens/builder.py`` und ``tokens/hazard_symbols.py`` und werden zur
#: Aufrufzeit gelesen. Ein Katalog-Kuerzel, das hier fehlt, wird hinten an
#: "Weather" angehaengt statt verschluckt.
_CODES_WETTER = (
    ("T",), ("D",), ("N",), ("L",), ("TF",), ("FD", "FL", "FN"), ("R",), ("PR",),
    ("TH",), ("TH+",), ("W",), ("G",), ("WD",), ("HU",), ("DP",), ("CP",), ("PT",),
    ("SL",), ("NS24+",), ("CT", "CL", "CM", "CH"), ("VS",), ("SU",), ("UV",),
    ("HP",), ("FZ",),
)
# Issue #1441: 'AV' steht als Warn-Kuerzel (Lagebericht) unter "Warnungen nach !".
# #3814: kein „C" (Verlaesslichkeit steht in keiner SMS, ADR-0093, #2233).
_CODES_WEITERE = (("SD",), ("Z:", "MAX", "M:"))


def _codes_gruppe(codes: tuple, bedeutung: dict) -> str:
    """``CT/CL/CM/CH clouds total/low/mid/high`` -- gemeinsame Wortanfaenge
    und -enden der Bedeutungen werden einmal genannt; ohne gemeinsamen Anfang,
    aber mit gemeinsamem Ende: ``FD/FL/FN = D/L/N feels like``."""
    kopf = ("" if all(c.endswith(":") for c in codes) else "/").join(codes)
    teile = [bedeutung[c].split() for c in codes]
    p = s = 0
    if len(teile) > 1:
        while all(len(t) > p + 1 for t in teile) and len({t[p] for t in teile}) == 1:
            p += 1
        while all(len(t) > p + s + 1 for t in teile) and len({t[-1 - s] for t in teile}) == 1:
            s += 1
    mitte = "/".join(" ".join(t[p:len(t) - s]) for t in teile)
    rand = (" ".join(teile[0][:p]), mitte, " ".join(teile[0][len(teile[0]) - s:]))
    return f"{kopf}{' = ' if s and not p else ' '}{' '.join(x for x in rand if x)}"


def codes_text(en: bool, vergleich: bool = False) -> str:
    """CODES (englisch) bzw. KUERZEL (deutsch) -- jedes Zeichen, das eine
    Kurzform-SMS tragen kann, mit Bedeutung aus der jeweils EINEN Quelle.

    Issue #2422 S6 (B1): "TF" (gefuehlte Temperatur, Stundenwert) steht in
    Trip UND Ortsvergleich -- der Trip versendet ``TF<Tiefstwert>@<Stunde>``
    jetzt ebenfalls und loest damit Bug #2454 AC-6/AC-7 ("TF entfaellt im
    Trip") ab. ``vergleich`` bleibt als Parameter erhalten (Aufrufer), ohne
    den Text noch zu veraendern."""
    from app.metric_catalog import _METRICS
    from output.tokens import builder
    from output.tokens import hazard_symbols as hz

    bed: dict[str, str] = {}
    for m in _METRICS:
        bed.update(m.kuerzel_bedeutung_en if en else m.kuerzel_bedeutung_de)
    wetter_codes = _CODES_WETTER
    geordnet = {c for g in wetter_codes + _CODES_WEITERE for c in g}
    wetter = wetter_codes + tuple((c,) for c in bed if c not in geordnet)
    bed.update(builder.BAUSTEIN_BEDEUTUNG_EN if en else builder.BAUSTEIN_BEDEUTUNG_DE)
    formate = builder.FORMAT_BEDEUTUNG_EN if en else builder.FORMAT_BEDEUTUNG_DE
    warn = hz.HAZARD_BEDEUTUNG_EN if en else hz.HAZARD_BEDEUTUNG_DE
    stufe = hz.STUFE_BEDEUTUNG_EN if en else hz.STUFE_BEDEUTUNG_DE
    alarme = ". ".join((
        ", ".join(f"{sym} {warn[h]}" for h, sym in hz.HAZARD_SMS_SYMBOLS.items()),
        _codes_gruppe(tuple(stufe), stufe),
        _codes_gruppe((builder.VIGI_HR, builder.VIGI_TH), bed),
        _codes_gruppe((builder.UNAVAILABLE_SYMBOL,), bed),
    ))
    lang: Lang = "en" if en else "de"
    k = tuple(t(f"inbound.kuerzel.{x}", lang) for x in ("wetter", "weitere", "warnungen"))
    return "\n".join(([] if en else [t("inbound.kuerzel.titel", lang)]) + [
        f"{k[0]}: {', '.join(_codes_gruppe(g, bed) for g in wetter)}.",
        f"{k[1]}: {', '.join(_codes_gruppe(g, bed) for g in _CODES_WEITERE)}.",
        f"Format: {', '.join(f'{z} {t}' for z, t in formate.items())}.",
        f"{k[2]}: {alarme}.",
    ])


def telegram_englisch(*, ziel=None, wort: Optional[str] = None) -> bool:
    """Antwortsprache auf Telegram (#2417 AC-5/Abschnitt H): mit Ziel dessen
    ``telegram_style`` (Trip ``report_config``, Vergleich ``display_config``),
    ohne Ziel das gesendete Wort (gleich lautende Woerter zaehlen englisch)."""
    if ziel is not None:
        if isinstance(ziel, dict):
            stil = (ziel.get("display_config") or {}).get("telegram_style")
        else:
            stil = getattr(getattr(ziel, "report_config", None), "telegram_style", None)
        return stil == "kurzform"
    return _bereinigtes_bare_keyword(wort or "").lower() in {s.wort_en for s in _COMMAND_SPECS}


_PAUSE_DURATION_RE = re.compile(r"^(\d+)\s*([dh]?)$")

_QUERY_KEYS = {"glance", "heute", "morgen", "heute_gewitter",
               "timeline_heute", "timeline_morgen"}

def _glance_buttons(lang: Lang = "de") -> dict:
    """Knoepfe der Glance-Antwort (#2673: Beschriftung in ``lang``,
    ``callback_data`` unveraendert)."""
    return {"inline_keyboard": [[
        {"text": t("inbound.knopf.timeline_heute", lang), "callback_data": "tl_today"},
        {"text": t("inbound.knopf.timeline_morgen", lang), "callback_data": "tl_tomorrow"},
    ]]}


def _tag_buttons(tag: str, lang: Lang = "de") -> dict:
    """Knoepfe der heute-/morgen-Antwort, ``tag`` = ``today``/``tomorrow``."""
    return {"inline_keyboard": [
        [
            {"text": t("inbound.knopf.stunden", lang), "callback_data": f"dd_hours_{tag}"},
            {"text": t("inbound.knopf.gewitter", lang), "callback_data": f"dd_thunder_{tag}"},
            {"text": "💨 Wind", "callback_data": f"dd_wind_{tag}"},
            {"text": t("inbound.knopf.regen", lang), "callback_data": f"dd_precip_{tag}"},
        ],
        [{"text": "🕐 Timeline", "callback_data": f"tl_{tag}"}],
    ]}

# Kreis-Emoji je Ampelfarbe der Stufe -- das Symbol stellt die Farbe der
# zentralen Abbildung `thunder_color` dar (Issue #2792 S1c-4b, AC-5), es ist
# keine zweite Stufen-Zuordnung.
_BAND_EMOJI = {"green": "🟢", "yellow": "🟡", "orange": "🟠", "red": "🔴"}


def _thunder_words(lang: Lang = "de") -> dict:
    """Stufenname -> Wort in ``lang``, bei JEDEM Aufruf frisch aus der
    kanonischen Tabelle (``thunder_label``) abgeleitet (Issue #2010: die
    fruehere Wert-Kopie war auf "mäßig"/"keins" abgedriftet)."""
    return {level.name: thunder_label(level, lang=lang) for level in THUNDER_LABEL_DE}


def _thunder_symbols(*, ampel: dict) -> dict:
    """Stufenname -> Kreis-Emoji, ueber ``thunder_color`` mit der aufgeloesten
    Trip-Ampel abgeleitet (Issue #2792 S1c-4b: Wassersport „mittel" = 🔴)."""
    return {
        level.name: _BAND_EMOJI[thunder_color(level, ampel)]
        for level in THUNDER_LABEL_DE
    }


# Issue #1818: der Hinweis, der die ehrliche Fehlanzeige begleitet — je Tag
# das Kommando, das FUER DIESEN TAG ein Briefing ausloest. `/heute`/`/morgen`
# versenden ein volles Briefing, schreiben aber KEINEN Anker
# (`trip_report_scheduler.py:1495-1501`, #1007). Der Text sagt deshalb
# ausschliesslich die ZUSTELLUNG des Briefings zu — ein Versprechen, dass sich
# die Timeline-Ansicht danach fuelle, waere falsch und erzeugte eine
# Frustschleife (Kontext-Risiko 5). #2673: Katalog ``inbound.abruf.hinweis_<tag>``.

# Issue #1818 (Adversary-Finding F005): die Groessen, aus denen die vier
# Formatierer ihre Tagesaussage bauen -- `_fmt_timeline` zeigt genau
# temp_min_c/temp_max_c/wind_max_kmh/precip_sum_mm/thunder_level_max,
# `_aggregate_day` aggregiert dieselben plus pop_max_pct (Buttons/Glance).
# Ein Wegpunkt, der KEINE davon traegt, kann in keiner Ausgabe etwas anderes
# als Fragezeichen erzeugen.
_TAGESWERTE = (
    "temp_min_c", "temp_max_c", "wind_max_kmh", "precip_sum_mm",
    "thunder_level_max", "pop_max_pct",
)


def _traegt_tageswerte(point) -> bool:
    """POSITIV-Kriterium (Issue #1818, F005): traegt dieser Wegpunkt
    mindestens EINEN auswertbaren Tageswert?

    Bewusst KEINE Negativliste bekannter Fehlerformen: `_fetch_weather`
    erzeugt bei einem teilweise gescheiterten Abruf ein Segment mit
    `SegmentWeatherSummary()` (alle Felder None) und `has_error=True`
    (`trip_report_scheduler.py:2033-2043`) -- aber `has_error` ueberlebt die
    Umrechnung in `TimelinePoint` gar nicht (dort steht nur `metrics`), und
    kuenftige Ausfallformen saehen wieder anders aus. Geprueft wird deshalb,
    was der Punkt LIEFERT, nicht woran er gescheitert ist.

    Nicht gelesen werden die Nicht-Messgroessen der `SegmentWeatherSummary`
    (`aggregation_config` traegt mit `{}` einen nicht-`None`-Default,
    `cape_model_id` ist Herkunft, `wind_dir_deg_avg` ein Test-Alias) -- eine
    generische "irgendein Feld ist gesetzt"-Pruefung wuerde den leeren
    Platzhalter faelschlich als brauchbar durchwinken.
    """
    return any(getattr(point.metrics, feld, None) is not None
               for feld in _TAGESWERTE)

# Issue #1001: Aktionen-Bubble-Keyboard (Multi-Bubble-Telegram-Redesign).
# Eigenes Praefix `act_` verhindert Kollision mit den `dd_*`/`tl_*`-Drilldown-
# Callbacks oben. Dispatch der einzelnen Buttons: siehe
# inbound_telegram_reader._CALLBACK_QUERY_MAP.
# Issue #2751: Beschriftung aus dem Katalog ``inbound.knopf.*``, ``callback_data``
# sprachneutral. ``ACTIONS_BUBBLE_BUTTONS`` bleibt die deutsche Fassung
# (byte-gleich), bis ``renderers/narrow.py`` die Nutzersprache durchreicht.
_AKTIONS_KNOEPFE = (
    (("uebersicht", "act_overview"), ("pause", "act_pause")),
    (("ueberspringen", "act_skip"), ("spalten", "act_columns")),
    (("hilfe", "act_help"),),
)


def actions_bubble_buttons(lang: Lang = "de") -> dict:
    """Aktionen-Bubble-Keyboard mit Beschriftung in ``lang``."""
    return {"inline_keyboard": [
        [{"text": t(f"inbound.knopf.{k}", lang), "callback_data": cb} for k, cb in reihe]
        for reihe in _AKTIONS_KNOEPFE
    ]}


ACTIONS_BUBBLE_BUTTONS = actions_bubble_buttons("de")

_DRILLDOWN_PATTERN = re.compile(r"^dd_(thunder|wind|precip)_(today|tomorrow)$")
_HOURS_PATTERN = re.compile(r"^dd_hours_(today|tomorrow)$")


def _thunder_fmt(value, *, with_emoji: bool = True, lang: Lang = "de", ampel: dict) -> str:
    """Formatiert ThunderLevel (Enum oder String nach Roundtrip) als deutsches Label.

    Issue #1222 AC-6: E-Mail/SMS bekommen KEIN Kreis-Emoji (nur das Wort),
    Telegram bleibt byte-identisch mit Emoji. ``ampel`` (Issue #2792 S1c-4b):
    aufgeloeste Trip-Ampel fuer die Emoji-Farbe.
    """
    _MAP_PLAIN = _thunder_words(lang)
    _symbole = _thunder_symbols(ampel=ampel)
    _MAP_EMOJI = {k: f"{_symbole[k]} {wort}" for k, wort in _MAP_PLAIN.items()}
    keine = t("inbound.antwort.keine_daten", lang)
    if value is None:
        return keine
    key = value.value if hasattr(value, "value") else str(value)
    _map = _MAP_EMOJI if with_emoji else _MAP_PLAIN
    return _map.get(key, keine)


def _local_midnight(day: date, tz) -> datetime:
    """Mitternacht des Ortstages ``day`` in der Zone ``tz``."""
    return datetime(day.year, day.month, day.day, 0, 0, tzinfo=tz)


def _hours_between(start: datetime, end: datetime) -> float:
    """Echte Stunden zwischen zwei Ortszeitpunkten — Differenz UEBER UTC.

    Issue #1470 Adversary-Fund F002: ein Ortstag hat NICHT immer 24 Stunden.
    Am Sommerzeit-Ende (Europe/Paris 2026-10-25) sind es 25, am Anfang
    (2026-03-29) nur 23. Ein festes ``hours=24`` liess deshalb die Stunde 23
    aus der Tabelle fallen bzw. eine Zeile des Folgetages hereinbluten.

    Die Umrechnung nach UTC ist PFLICHT und kein Zierrat: haben beide
    Zeitpunkte DASSELBE ``tzinfo``-Objekt, ignoriert Python die Zone und
    rechnet auf den naiven Werten — dann kommt an JEDEM Tag 24.0 heraus, auch
    an den Wechseltagen. Gemessen: naive Subtraktion 24.0/24.0/24.0, ueber UTC
    23.0/25.0/24.0 fuer den 29.03./25.10./21.08.2026.

    Rueckgabe bewusst ``float``: Zonen mit halbstuendigem Wechsel (z.B.
    Lord Howe Island, 30 Minuten) ergeben 23.5 — ein ``int`` wuerde das
    stillschweigend abschneiden.

    Die Umrechnung laeuft ueber ``local_dt`` (den EINEN Naiv-Guard aus
    ``utils.timezone``), nicht ueber ein rohes ``.astimezone`` — so wie es der
    Zeitzonen-Waechter fuer diese Datei verlangt.
    """
    return (
        local_dt(end, UTC) - local_dt(start, UTC)
    ).total_seconds() / 3600


# Issue #2134: die drei Callback-Token der Telegram-Buttons
# (`dd_thunder_today` ...) sind BESTANDS-Token und muessen weiter aufloesen —
# sie sind aber kein zweites Vokabular mehr: Feld, Einheit und Formatierer
# kommen ab hier aus dem Katalog. Nur das Emoji bleibt hier, es ist eine reine
# Darstellungszugabe der Button-Antwort ohne Entsprechung im Katalog.
# Issue #4095: Token -> Kennung ueber ``MetricDefinition.drilldown_token``
# (``metric_format.drilldown_metrik``).
_DRILLDOWN_TOKEN_EMOJI: dict[str, str] = {
    "thunder": "⛈️", "wind": "💨", "precip": "🌧",
}


def _metric_formatter(metric, lang: Lang = "de", *, ampel: dict):
    """Formatierer EINER Katalog-Groesse — die Wahl haengt an EIGENSCHAFTEN
    des Eintrags, nicht an seiner Kennung (Spec "Formatierer folgt aus dem
    Katalogeintrag").

    Die erste Pruefung geht bewusst auf ``is_level`` und nicht auf
    ``metric.id == "thunder"``: eine kuenftige zweite Stufengroesse wird damit
    ohne Codeaenderung an dieser Stelle mitgetragen. ``lang`` (#2673):
    Fehlanzeige, Stufenwort und Niederschlagsart in der Kontosprache.
    """
    keine = t("inbound.antwort.keine_daten", lang)
    if metric.is_level:
        return lambda value, *, with_emoji=True: _thunder_fmt(
            value, with_emoji=with_emoji, lang=lang, ampel=ampel)
    if metric.dp_field == "wind_direction_deg":
        def _compass(value, *, with_emoji: bool = True) -> str:
            if value is None:
                return keine
            return himmelsrichtung(value)
        return _compass
    if metric.aufzaehlung_i18n:
        # #4095: Aufzaehlungs-Text aus dem Katalog-Praefix (Niederschlagsart).
        def _precip_type(value, *, with_emoji: bool = True) -> str:
            if value is None:
                return keine
            name = value.value if hasattr(value, "value") else str(value)
            name = name.rsplit(".", 1)[-1]
            if name not in PRECIP_TYPE_LABEL_DE:
                return keine
            return t(f"{metric.aufzaehlung_i18n}.{name.lower()}", lang)
        return _precip_type
    if metric.dp_field == "dni_wm2":
        # Issue #2167: der Katalog fuehrt `sunshine` mit unit="h", das Rohfeld
        # traegt aber W/m². Ohne diesen Zweig laeuft die Direktstrahlung
        # unveraendert durch `format_value()` und wird als `781.5 h`
        # beschriftet. `dni_to_sunny_fraction()` ist die EINE Umrechnung im
        # Bestand — dieselbe, die das Briefing je Einzelstunde geht.
        from app.config import Settings
        from services.weather_metrics import WeatherMetricsService

        # Band EINMAL je Abruf holen, nicht je Stundenzeile (24 Aufrufe).
        _settings = Settings()
        dni_min = _settings.sunny_dni_min_wm2
        dni_max = _settings.sunny_dni_max_wm2

        def _sonnenstunden(value, *, with_emoji: bool = True) -> str:
            if value is None:
                return keine
            anteil = WeatherMetricsService.dni_to_sunny_fraction(
                value, dni_min, dni_max
            )
            return format_value(metric.id, anteil)
        return _sonnenstunden

    def _katalog(value, *, with_emoji: bool = True) -> str:
        if value is None:
            return keine
        return format_value(metric.id, value)
    return _katalog


def _metric_id_for_word(word: Optional[str]) -> Optional[str]:
    """Katalog-Groesse zu einem getippten Wort (``None``, wenn keine)."""
    if not word:
        return None
    return metric_command_words().get(normalize_command_word(word))


def _erste_zeile(body: str) -> str:
    """Erste nicht-leere Zeile, getrimmt."""
    return next((z.strip() for z in (body or "").splitlines() if z.strip()), "")


def _ohne_zitat(zeile: str) -> str:
    """Streift NUR das Zitat-Praefix ab (Issue #2137).

    Eigene Stufe, weil der Slash fuer den Telegram-Reader Bedeutung TRAEGT:
    ``/status`` ist dort der Glance-Alias, nacktes ``status`` die
    Etappenliste. Der Reader muss seine Slash-Kuerzel deshalb aufloesen,
    BEVOR der Slash faellt — mit einer einzigen Funktion, die beides in einem
    Zug erledigt, ginge diese Unterscheidung still verloren.
    """
    return re.sub(r"^[>\s]+", "", zeile)


#: AC-20 (#2417): unsichtbare Zeichen, die ein Befehlswort umschliessen
#: koennen, OHNE dass der Nutzer sie sieht -- BOM (Mail-Client haengt es
#: gerne der ersten Zeile voran), Zero-Width-Space, Wortverbinder. Normaler
#: Leerraum (inkl. NBSP) ist bereits durch ``str.split(None, ...)`` gedeckt
#: (Python zaehlt NBSP als Leerraum), braucht also keinen Eintrag hier.
_UNSICHTBARE_ZEICHEN = "﻿​⁠"
#: Satzzeichen, die UNMITTELBAR ans Befehlswort angehaengt sein duerfen
#: (z. B. "Heute.", "HILFE!", "hilfe?", "Hilfe,").
_SATZZEICHEN_ENDE = ".,!?"


def _bereinigtes_bare_keyword(token: str) -> str:
    """Toleriert BOM/ZWSP/Wortverbinder sowie anhaengende Satzzeichen
    UNMITTELBAR am Befehlswort (AC-20, #2417) -- ausschliesslich TILGEN,
    danach muss das Restwort EXAKT ein bekanntes Schluesselwort sein. Kein
    Praefix-Matching: "Hilfen"/"Heutegestern" bleiben deshalb unbekannt,
    weil nach dem Tilgen kein Satzzeichen/keine Zeichen mehr uebrig sind, die
    entfernt werden koennten."""
    return token.strip(_UNSICHTBARE_ZEICHEN).rstrip(_SATZZEICHEN_ENDE)


def _ohne_praefix(zeile: str) -> str:
    """Streift fuehrende Zitat- und Slash-Zeichen ab (Issues #2137, #2120).

    ``>`` entsteht, wenn der Nutzer aus seinem Mail-/Telegram-Client heraus auf
    das Briefing antwortet (Zitat-Praefix); ``/`` empfiehlt der Produktivtext
    ``_BRIEFING_HINWEIS`` woertlich (``/heute``, ``/morgen``) und Telegram
    setzt es bei getippten Menuebefehlen selbst davor.

    Bewusst KEIN pauschales ``lstrip(">/ ")``: das ``###``-Format bleibt
    unangetastet (``> ### ruhetag: 2`` verliert nur das Zitatzeichen), und
    hinter den Praefixen wird nichts durchgewunken — was danach kein Befehl
    ist, bleibt keiner (Positivkontrolle AC-7).
    """
    ohne_zitat = _ohne_zitat(zeile)
    if ohne_zitat.startswith("#"):
        return ohne_zitat
    return ohne_zitat.lstrip("/")


def _traegt_werte(res) -> bool:
    """Traegt ein ``DrilldownResult`` mindestens EINEN gemessenen Wert?

    ``available`` allein genuegt nicht (Issue #2134, AC-4/AC-17): ``drilldown``
    setzt es nur dann auf ``False``, wenn im Fenster gar kein Zeitpunkt liegt.
    Fehlt bloss das FELD, kommen Punkte mit lauter ``None`` zurueck — genau der
    Fall, der produktiv auftritt und bisher als stumme ``?``-Spalte
    ausgeliefert wurde.
    """
    return bool(res.available) and any(p.value is not None for p in res.points)


# ---------------------------------------------------------------------------
# Kurzform-Verlauf (Issue #2207, Epic #2133 / S5)
# ---------------------------------------------------------------------------

#: Kanaele, die den Verlauf in KURZFORM statt als Langform bekommen. ``sms``
#: hat seit Issue #3652 einen produktiven Eingang (normale SMS an die
#: Dienstnummer) und folgt Premium in Seiten und Unbekannt-Text; die Antwort
#: kuerzt der Versand auf 153 (``send_command_reply_sms``).
_KURZFORM_KANAELE = ("premium_sms", "sms")

#: Zeichenbudget einer Premium-SMS im GSM-7-Alphabet.
_KURZFORM_MAX_ZEICHEN = 160


def _ist_kurzform_kanal(channel: Optional[str]) -> bool:
    """Bekommt dieser Anfrageweg die Kurzform (statt der Langform)?"""
    return channel in _KURZFORM_KANAELE


def _gruppiere_wechselpunkte(points, schluessel):
    """Aufeinanderfolgende Stunden mit gleichem Anzeigetext verschmelzen.

    Issue #2185 (S2) hat diese Verdichtung eingefuehrt, Issue #2207 (S5) sie
    aus ``_format_drilldown`` herausgeloest: Lang- UND Kurzform rufen
    denselben Helfer, damit die Gruppengrenzen strukturell nie auseinander
    laufen koennen (AC-14). Fortsetzung nur bei einem Abstand von HOECHSTENS
    einer Stunde — eine fehlende Stunde bricht die Gruppe, damit ein Bereich
    nie Gueltigkeit fuer eine ungemessene Stunde behauptet (#2167).

    Rueckgabe: Liste von ``(schluessel, [DrilldownPoint, ...])``.
    """
    groups: list[tuple[object, list]] = []
    for pt in points:
        key = schluessel(pt)
        if groups and groups[-1][0] == key and (
            pt.ts - groups[-1][1][-1].ts <= timedelta(hours=1)
        ):
            groups[-1][1].append(pt)
        else:
            groups.append((key, [pt]))
    return groups


def _kurzform_kuerzel(metric, folgetag: bool = False) -> str:
    """Kuerzel einer Groesse fuer die Kurzform (AC-3/AC-6).

    ``sms_code`` ist die Quelle; ist er leer (im Katalog genau
    ``temperature_night`` und ``temperature_day_high``), tritt ``col_label``
    an seine Stelle — keine zweite, eigene Abkuerzungsliste. Ein Verlauf des
    Folgetags traegt ein ``+`` (Konvention wie ``TH+``), sonst waeren die
    Stundenzahlen zwischen heute und morgen mehrdeutig.
    """
    return (kurzform_kuerzel(metric.id) or metric.col_label) + ("+" if folgetag else "")


def _kurzform_wert(metric, value) -> str:
    """Ein Verlaufswert in Kurzform: ohne Einheit, gerundet nach Katalog.

    ``None`` heisst "Stunde liegt vor, traegt aber keinen Wert" und wird als
    ``?`` ausgewiesen (``sms_format.md`` §4) — die Kurzform darf sie nicht
    stillschweigend ueberspringen (AC-12).

    Nicht-numerische Groessen kennt ``format_value`` nicht. Zwei von ihnen
    fuehrt die Kurzform-Grammatik ausdruecklich (AC-5, ``sms_format.md``
    §5a) und beide tragen dort dasselbe Kuerzel wie im Briefing:

    * **Stufengroessen** (heute nur ``thunder``) den Stufenbuchstaben
      ``-``/``L``/``M``/``H``. Die Zuordnung wird NICHT neu aufgeschrieben,
      sondern kommt aus den beiden vorhandenen Quellen des Briefing-Pfads:
      ``thunder_label_value()`` (``app/thunder_scale.py``, Render-Skala) und
      ``tokens/metrics.LEVELS`` — dieselbe Kette, die das ``TH:``-Token baut.
      Die Fallunterscheidung geht wie in ``_metric_formatter`` ueber
      ``is_level``, nicht ueber ``metric.id``.
    * **Windrichtung** das Himmelsrichtungs-Kuerzel (``W``, ``NW`` …) aus
      ``himmelsrichtung()`` — genau der Helfer, den die Langform ueber
      ``_metric_formatter`` benutzt, damit es keine zweite Umrechnung gibt.

    Ohne diese beiden Zweige stuenden in der Kurzform ``270`` bzw. ``HIGH``:
    laenger als die Langform (``W``/``hoch``) und ausserhalb der Grammatik.
    Fuer alles weitere Nicht-Numerische (z.B. Niederschlagsart) bleibt es
    beim Namen der Auspraegung.
    """
    if value is None:
        return "?"
    if metric.is_level:
        return _STUFENBUCHSTABEN.get(thunder_label_value(value), "-")
    if metric.dp_field == "wind_direction_deg":
        return himmelsrichtung(value)
    try:
        return format_value(metric.id, value, style="bare")
    except (TypeError, ValueError):
        return str(getattr(value, "value", value)).rsplit(".", 1)[-1]


def _erstes_wort(body: str) -> Optional[str]:
    """Erstes getipptes Wort ohne Zitat-/Slash-Praefix (``None``, wenn leer)."""
    teile = _ohne_praefix(_erste_zeile(body)).split(None, 1)
    return teile[0] if teile else None


# ---------------------------------------------------------------------------
# Issue #1007 Adversary-Fix F002: reine Mapping-Funktion Outcome → Antworttext
# (mock-frei testbar, keine Seiteneffekte).
# ---------------------------------------------------------------------------

_ON_DEMAND_FAILURE_EN = {
    "no_weather": "{label} ({d}): weather data not available right now - please try again later.",
    "no_channels": "No channels active for this {o} - briefing not sent. "
                   "Turn channels on in the {o} editor.",
    "channels_unreachable": "Channel configured for this {o} but not reachable "
                            "- briefing not sent. Check the connection.",
    "already_in_progress": "{label} ({d}): already being sent - please wait a moment.",
    "no_stage": "{label} ({d}): no stage planned",
}
#: #3122 B5: Ergebnisse, deren Kurzform aus dem Katalog kommt (Bereichsname "Orte").
_ON_DEMAND_FAILURE_KATALOG = ("invalid_preset",)


def _on_demand_failure_body(outcome: str, label: str, target_date: date,
                            en: bool = False, objekt: str = "Trip", *,
                            lang: Lang = "de") -> str:
    """Formatiert den Antworttext für einen nicht-erfolgreichen On-Demand-Versand.

    outcome: "no_stage" | "no_weather" | "no_channels" | "channels_unreachable"
    | "already_in_progress" (alles außer "sent"). ``en``: #2417 Abschnitt H.
    ``objekt`` (#2282 S2): "Trip" oder ein Orte-Abo (#3122 B5: jeder andere
    Wert, intern "vergleich") — dieselbe Tabelle.
    ``lang`` (#2673): Langform-Text ``inbound.fehler.versand.<outcome>`` in der
    Kontosprache; die Kurzform (``en``) bleibt die Platzform-Tabelle oben.
    Eigene Texte fuer ``channels_unreachable`` (#1403 AC-4, nicht mit
    ``no_channels`` verwechselbar) und ``already_in_progress`` (#1756 AC-9);
    unbekannte Ergebnisse fallen auf ``no_stage``.
    """
    human_date = f"{target_date:%d.%m.%Y}"
    art = "trip" if objekt == "Trip" else "vergleich"
    if en:
        if outcome in _ON_DEMAND_FAILURE_KATALOG:
            return t(f"inbound.fehler.versand_kurz.{outcome}", "en", label=label, datum=human_date)
        vorlage = _ON_DEMAND_FAILURE_EN.get(outcome, _ON_DEMAND_FAILURE_EN["no_stage"])
        return vorlage.format(label=label, d=human_date, o=t(f"inbound.objekt.{art}", "en"))
    bekannt = (*_ON_DEMAND_FAILURE_EN, *_ON_DEMAND_FAILURE_KATALOG)
    schluessel = outcome if outcome in bekannt else "no_stage"
    datum = fmt_date(target_date, "en") if lang == "en" else human_date
    return t(f"inbound.fehler.versand.{schluessel}", lang, label=label, datum=datum,
             objekt=t(f"inbound.objekt.{art}", lang),
             dieses_objekt=t(f"inbound.objekt.{art}_dieses", lang))


# ---------------------------------------------------------------------------
# On-demand Fetch Helper (AC-5: cache-check before fetch)
# ---------------------------------------------------------------------------

def _fetch_and_save_snapshot(trip, user_id: str, today, tomorrow) -> None:
    """Fetcht Wetterdaten on-demand und speichert als Snapshot. Fail-soft.

    Cache-Check: existiert bereits ein Snapshot mit target_date == heute,
    wird kein neuer Fetch ausgelöst. Verhindert redundante API-Calls.
    """
    from app.loader import get_snapshots_dir
    from services.weather_snapshot import WeatherSnapshotService
    from services.trip_report_scheduler import TripReportSchedulerService

    # Cache-Check: rohe JSON-Datei prüfen (load() gibt keine target_date zurück)
    snap_path = get_snapshots_dir(user_id) / f"{trip.id}.json"
    if snap_path.exists():
        try:
            import json as _json
            raw = _json.loads(snap_path.read_text(encoding="utf-8"))
            if raw.get("target_date") == today.isoformat():
                return  # Frischer Snapshot vorhanden — kein Re-Fetch
        except Exception:
            pass  # Im Zweifel: Fetch trotzdem versuchen

    try:
        scheduler = TripReportSchedulerService(user_id=user_id)
        scheduler._last_converted_trip = None
        segments = scheduler._convert_trip_to_segments(trip, today)
        if scheduler._last_converted_trip is not None:
            trip = scheduler._last_converted_trip
        scheduler._last_converted_trip = None
        segments_tomorrow = scheduler._convert_trip_to_segments(trip, tomorrow)
        if scheduler._last_converted_trip is not None:
            trip = scheduler._last_converted_trip
        all_segments = segments + segments_tomorrow
        if not all_segments:
            return
        # #3917: wie der Trip-Ausblick (#3904) bis zur Ortsmitternacht der
        # Ankunft ergaenzen, sonst fehlen die Abendstunden hinter dem Modellende.
        from services.segment_weather import nimmt_ergaenzen_bis
        from services.trip_report_scheduler import _ortsmitternacht
        bis = ({"ergaenzen_bis": _ortsmitternacht(all_segments)}
               if nimmt_ergaenzen_bis(scheduler._fetch_weather) else {})
        segment_weather = scheduler._fetch_weather(all_segments, **bis)
        if segment_weather:
            # Issue #1699: Dieser Snapshot entsteht aus einer reinen ABFRAGE,
            # nicht aus einem Briefing — er dient der Anzeige (AC-6), taugt
            # aber nicht als Abweichungs-Vergleichsbasis (ADR-0009). Der
            # einzige Aufrufer mit `briefing_backed=False`.
            WeatherSnapshotService(user_id).save(
                trip.id, segment_weather, today, briefing_backed=False,
            )
    except Exception as exc:
        logger.warning("on-demand fetch fehlgeschlagen für trip %s: %s", trip.id, exc)  # i18n-log


# ---------------------------------------------------------------------------
# Processor
# ---------------------------------------------------------------------------

class _NothingToChange(Exception):
    """Mutation findet auf dem frischen Trip nichts zu aendern (kein Schreiben)."""


class _SpeicherFehler(Exception):
    """#1405 S4a: Speichern gescheitert -- traegt die Fehlerantwort an den Nutzer."""

    def __init__(self, result: "CommandResult"):
        super().__init__(result.command)
        self.result = result


class _Messung:
    """#2439: eine laufende Befehls-Messung (Eingang bis Uebergabe an den Versand)."""

    def __init__(self, kanal: str) -> None:
        self.kanal = kanal
        self.t0 = time.monotonic()
        self.name: Optional[str] = None
        self.trip_id: Optional[str] = None


_MESSUNG: contextvars.ContextVar[Optional[_Messung]] = contextvars.ContextVar(
    "befehl_messung", default=None)


def _befehlsname(key: Optional[str], value: Optional[str] = None) -> str:
    """Befehlsname fuer das Journal -- NUR aus festen Woertern, nie Nutzertext
    (F001): alles Unbekannte (Nummer, Adresse, Freitext) wird `UNKNOWN`."""
    if key == "query":
        key = (value or "").lower()
    if key in ("hilfe", "kuerzel"):
        return {"hilfe": "HELP", "kuerzel": "CODES"}[key]
    erlaubt = _VALID_COMMANDS | _QUERY_KEYS | set(_BARE_KEYWORD_MAP.values())
    if key in erlaubt:
        return key.upper()
    if key and (_HOURS_PATTERN.match(key) or _DRILLDOWN_PATTERN.match(key)):
        return "DRILLDOWN"
    return "UNKNOWN"


def befehl_markieren(key: Optional[str], value: Optional[str] = None) -> None:
    """Vermerkt den Befehl der laufenden Messung (fuer Zweige ohne `process()`,
    z. B. Rueckfragen); ohne laufende Messung wirkungslos."""
    m = _MESSUNG.get()
    if m is not None:
        m.name = _befehlsname(key, value)


@contextmanager
def befehl_messung(kanal: str):
    """#2439 (AC-1, F002): umspannt die Verarbeitung EINER Nachricht im Eingang
    (Reader) bis nach der Uebergabe der Antwort an den Versand-Provider. Beim
    Verlassen entsteht GENAU EINE Dauer-Zeile -- aber nur, wenn die Nachricht ein
    Befehl war (`process()` bzw. `befehl_markieren` hat ihn vermerkt)."""
    if _MESSUNG.get() is not None:
        yield
        return
    m = _Messung(kanal)
    token = _MESSUNG.set(m)
    try:
        yield
    finally:
        _MESSUNG.reset(token)
        if m.name is not None:
            _schreibe_dauer(m.name, m.kanal, m.trip_id, m.t0)


def _schreibe_dauer(name: str, kanal: str, trip_id: Optional[str], t0: float) -> None:
    dauer_logger.info(
        "befehl=%s kanal=%s trip=%s dauer_ms=%d",
        name, kanal, trip_id or "-", round((time.monotonic() - t0) * 1000),
    )


class TripCommandProcessor:
    """Processes trip commands from any inbound channel."""

    #: #2417: Kurzform-Kanal-Flag der laufenden Nachricht (Premium-SMS immer,
    #: Telegram laut Reader) -- Platzform, keine Sprache (ADR-0042).
    _en = False
    #: #2673: Kontosprache der laufenden Nachricht. Nur Platzhalter-Default;
    #: ``process()`` setzt sie je Aufruf aus ``msg.user_id`` (nie global).
    _lang: Lang = "de"

    @property
    def _sprache(self) -> Lang:
        """Sprache der Texte OHNE Kurzform-Pendant: auf Kurzform-Kanaelen
        unveraendert deutsch (PO-Vorgabe: Kurzform in jeder Sprache wie
        bisher), sonst die Kontosprache."""
        return "de" if self._en else self._lang

    def _m(self, key: str, **params: object) -> str:
        """Antworttext MIT Kurzform-Pendant: Kurzform-Kanal = englischer
        Katalogtext (wie bisher die en-Branche), sonst die Kontosprache."""
        return t(f"inbound.{key}", "en" if self._en else self._lang, **params)

    def _m_n(self, key: str, count: int, **params: object) -> str:
        return tn(f"inbound.{key}", count, "en" if self._en else self._lang, **params)

    def _ml(self, key: str, **params: object) -> str:
        """Antworttext OHNE Kurzform-Pendant (s. ``_sprache``)."""
        return t(f"inbound.{key}", self._sprache, **params)

    def _datum(self, d, muster: str) -> str:
        """Kurzform und ``de``: ``muster`` wie bisher; Langform ``en``:
        ``Thu 29 Oct`` (ADR-0104 Nr. 6)."""
        return fmt_date(d, "en") if self._sprache == "en" else format(d, muster)

    @property
    def _etappe_en(self) -> bool:
        return self._en or self._lang == "en"

    def _trip_nicht_gefunden(self, command: str, trip_name: str, **kw) -> CommandResult:
        return CommandResult(
            success=False, command=command,
            confirmation_subject=self._ml("antwort.trip_nicht_gefunden.betreff",
                                          trip_name=trip_name),
            confirmation_body=self._ml("antwort.trip_nicht_gefunden.text", trip_name=trip_name),
            trip_name=trip_name, **kw,
        )

    def process(self, msg: InboundMessage) -> CommandResult:
        """Parse, validate, and execute a trip command.

        #1405 S4a: ein Programmfehler im Handler darf den Nutzer nicht ohne
        Antwort lassen (Mail/SMS/Telegram verschicken jede Antwort) -- er
        bleibt mit Traceback im Protokoll, der Nutzer bekommt eine kurze
        Fehlerantwort. Bewusst KEIN "bitte erneut senden": skip/ruhetag/heute
        sind nicht wiederholungsfest.
        """
        t0 = time.monotonic()
        self._en = msg.englisch or msg.channel in _KURZFORM_KANAELE
        # #2673: Kontosprache je Nachricht aus DEREN Nutzer (kein "default").
        self._lang = resolve_user_lang(msg.user_id)
        try:
            # Issue #2961 (ADR-0117 Nachtrag): Antwort-Befehle aller Kanaele
            # buchen user_manual; passt die Obergrenze des Befehls nicht mehr ins
            # Tageskontingent, wird nichts abgerufen und nichts zugestellt.
            from services.forecast_budget import manueller_abruf
            with manueller_abruf(msg.user_id, self._manuelle_schaetzung(msg)) as kontingent:
                ergebnis = self._process(msg)
            if kontingent.abgelehnt:
                ergebnis = self._kontingent_antwort(ergebnis)
        except Exception:
            # #2961: nur das Befehlswort (gekuerzt), nie der ganze Text.
            logger.exception(
                "Kommando %r fuer Trip %r: unerwarteter Fehler",
                (_erstes_wort(msg.body) or "")[:20], msg.trip_name)
            ergebnis = CommandResult(
                success=False, command="error",
                confirmation_subject=self._m("antwort.fehler.betreff"),
                confirmation_body=self._m("antwort.fehler.text"),
                trip_name=msg.trip_name,
            )
        self._logge_dauer(msg, t0)
        return ergebnis

    def _manuelle_schaetzung(self, msg: InboundMessage) -> int:
        """Obergrenze der Abruf-Einheiten dieses Befehls (ADR-0117 Nachtrag):
        aus dem Trip bzw. dem Ortsvergleich, sonst die Radar-Mindestschaetzung."""
        from services.manuelles_kontingent import (
            MINDESTSCHAETZUNG, schaetzung_trip, schaetzung_vergleich,
        )
        try:
            if msg.resolved_kind == "vergleich" and msg.resolved_preset_id:
                from app.loader import load_compare_presets
                preset = next((p for p in load_compare_presets(user_id=msg.user_id)
                               if p.id == msg.resolved_preset_id), None)
                return schaetzung_vergleich(len(getattr(preset, "location_ids", None) or []))
            trip = self._find_trip(msg.trip_name, msg.user_id)
            return schaetzung_trip(trip) if trip else MINDESTSCHAETZUNG
        except Exception:  # noqa: BLE001 -- Schaetzung darf keinen Befehl kippen
            return MINDESTSCHAETZUNG

    def _kontingent_antwort(self, ergebnis: CommandResult) -> CommandResult:
        """Kurze Antwort, wenn das Tageskontingent fuer Abrufe erschoepft ist
        (Kurzform-Kanaele im Zeichenlimit, s. sms_format.md)."""
        return CommandResult(
            success=False, command=ergebnis.command,
            confirmation_subject=self._m("antwort.kontingent.betreff"),
            confirmation_body=self._m("antwort.kontingent.text"),
            trip_name=ergebnis.trip_name,
        )

    def _logge_dauer(self, msg: InboundMessage, t0: float) -> None:
        """#2439 (AC-1): Befehl und Trip fuer die Dauer-Zeile ermitteln. Laeuft eine
        Reader-Messung (`befehl_messung`), schreibt SIE die Zeile nach der Uebergabe
        an den Versand; sonst entsteht sie hier. Nie ein Nachrichtentext, keine
        Adresse/Nummer/Chat-ID."""
        try:
            key, value = self._parse_command(msg.body)
            if key is None and _metric_id_for_word(_erstes_wort(msg.body)):
                name = "METRIK"
            else:
                name = _befehlsname(key, value)
            trip_id = msg.resolved_preset_id
            if not trip_id:
                trip = self._find_trip(msg.trip_name, msg.user_id)
                trip_id = trip.id if trip else None
        except Exception:
            name, trip_id = "UNKNOWN", None
        m = _MESSUNG.get()
        if m is not None:
            m.name, m.trip_id = name, trip_id
            return
        _schreibe_dauer(name, msg.channel, trip_id, t0)

    def _process(self, msg: InboundMessage) -> CommandResult:
        """Eigentliche Verarbeitung von ``process`` (ohne Fehlerfang)."""
        # Issue #2282 Abschnitt 5: die Vergleichs-Dispatch-Weiche laeuft VOR
        # jedem Trip-Zweig (Drilldown/Query/Hilfe/Metrikwort/Dispatch) — der
        # unveraenderte Trip-Pfad darunter bleibt byte-gleich.
        vergleich = self._resolve_vergleich(msg)
        if vergleich is not None:
            return vergleich

        # 1. Parse command
        key, value = self._parse_command(msg.body)

        if key is None:
            # Issue #2134: Steuerbefehle haben Vorrang (AC-20) — erst wenn
            # KEINER greift, wird das Wort gegen das Metrik-Vokabular
            # aufgeloest. Ein Steuerbefehl kann so nie verdraengt werden.
            metrik = _metric_id_for_word(_erstes_wort(msg.body))
            if metrik:
                return self._metrik_antwort(metrik, msg)
            return CommandResult(
                success=False, command="unknown",
                confirmation_subject=self._m("unbekannt.betreff"),
                confirmation_body=self._unbekannt_text(msg, self._m("unbekannt.format")),
                trip_name=msg.trip_name,
            )

        # Hours-Drilldown: dd_hours_<day> — direkt ODER via key
        actual_hours_token = None
        if _HOURS_PATTERN.match(key):
            actual_hours_token = key
        elif key == "query" and value and _HOURS_PATTERN.match(value.lower()):
            actual_hours_token = value.lower()

        if actual_hours_token is not None:
            hm = _HOURS_PATTERN.match(actual_hours_token)
            day_token = hm.group(1)
            trip = self._find_trip(msg.trip_name, msg.user_id)
            if not trip:
                return self._trip_nicht_gefunden(actual_hours_token, msg.trip_name)
            return self._handle_hours_drilldown(
                trip, day_token, msg.received_at, msg.user_id, msg.channel
            )

        # Drilldown-Tokens: dd_<metric>_<day> — via "### query: dd_..." ODER direkt
        actual_drilldown_token = None
        if key == "query" and value and _DRILLDOWN_PATTERN.match(value.lower()):
            actual_drilldown_token = value.lower()
        elif _DRILLDOWN_PATTERN.match(key):
            actual_drilldown_token = key

        if actual_drilldown_token is not None:
            m = _DRILLDOWN_PATTERN.match(actual_drilldown_token)
            metric, day_token = m.group(1), m.group(2)
            trip = self._find_trip(msg.trip_name, msg.user_id)
            if not trip:
                return self._trip_nicht_gefunden(actual_drilldown_token, msg.trip_name)
            return self._handle_drilldown(
                trip, metric, day_token, msg.received_at, msg.user_id, msg.channel
            )

        # Query-Keys: key=="query" mit value als Query-Key ODER direkter Query-Key
        actual_query_key = None
        if key == "query" and value and value.lower() in _QUERY_KEYS:
            actual_query_key = value.lower()
        elif key in _QUERY_KEYS:
            actual_query_key = key

        if actual_query_key is not None:
            trip = self._find_trip(msg.trip_name, msg.user_id)
            if not trip:
                return self._trip_nicht_gefunden(
                    actual_query_key, msg.trip_name,
                    reply_markup=_glance_buttons(self._sprache))
            return self._handle_query(
                trip, actual_query_key, msg.received_at, msg.user_id,
                channel=msg.channel,
            )

        # hilfe braucht keinen Trip-Lookup
        if key == "hilfe":
            return self._show_help(seite=value, channel=msg.channel)
        if key == "kuerzel":
            return self._show_codes(seite=value, channel=msg.channel)

        # Issue #1001 Adversary-Finding F002: "columns" (Aktionen-Bubble-Button
        # "📊 Spalten") braucht ebenfalls keinen Trip-Lookup — Spalten-Konfiguration
        # ist ausschliesslich ein Frontend-Trip-Editor-Flow (siehe Spec Known
        # Limitations), aber statt eines stillen Nichts-Tuns bekommt der Nutzer
        # jetzt einen informativen Hinweis.
        if key == "columns":
            return self._show_columns_info()

        if key not in _VALID_COMMANDS:
            # Auch hier zuerst die Steuerbefehle (oben), dann der Katalog: der
            # Telegram-Reader kodiert ein getipptes Metrikwort als `### visib`.
            metrik = _metric_id_for_word(key)
            if metrik:
                return self._metrik_antwort(metrik, msg)
            return CommandResult(
                success=False, command=key,
                confirmation_subject=self._m("unbekannt.betreff_ziel", trip_name=msg.trip_name),
                confirmation_body=self._unbekannt_text(
                    msg, "Unknown command." if self._en
                    else self._m("unbekannt.kein_befehl", wort=key)),
                trip_name=msg.trip_name,
            )

        # 2. Lookup trip
        trip = self._find_trip(msg.trip_name, msg.user_id)
        if not trip:
            return self._trip_nicht_gefunden(key, msg.trip_name)

        # 3. Dispatch
        # Issue #1727 S5a (ADR-0044): "heute" ist der ORTStag DIESER Tour, nicht
        # der Weltzeit-Tag der Nachricht. Im Mismatch-Fenster (00:30 Ortszeit auf
        # Korsika = 22:30 UTC des Vortages) trug `command_date` sonst den Vortag
        # -- `### ruhetag` verschob dann die heutige Etappe mit.
        command_date = trip_local_today(trip, msg.received_at)
        if key == "ruhetag":
            return self._apply_ruhetag(trip, value, command_date, msg.user_id)
        elif key == "report":
            return self._trigger_report(trip, value, msg.user_id)
        elif key == "startdatum":
            return self._shift_start(trip, value, msg.user_id)
        elif key == "abbruch":
            return self._cancel_trip(trip, msg.user_id)
        elif key == "status":
            return self._show_status(trip, msg.received_at)
        elif key == "now":
            return self._show_now(trip, msg.received_at, msg.user_id)
        elif key == "weiter":
            return self._resume_trip(trip, msg.user_id)
        elif key == "pause":
            return self._apply_pause(trip, value, msg.user_id)
        elif key == "skip":
            return self._apply_skip(trip, msg.user_id)
        elif key == "strecke":
            return self._show_strecke(trip, value, msg.received_at, msg.user_id, msg.channel)

        # Should not reach here due to whitelist check above
        return CommandResult(
            success=False, command=key,
            confirmation_subject=self._ml("antwort.intern.betreff"),
            confirmation_body=self._ml("antwort.intern.text"),
        )

    def _parse_command(self, body: str) -> tuple[Optional[str], Optional[str]]:
        """Parse first non-blank line for ### key: value OR bare KEYWORD format."""
        first_line = _ohne_praefix(_erste_zeile(body))
        # ###-Pfad hat Vorrang
        match = _COMMAND_PATTERN.match(first_line)
        if match:
            return match.group(1).lower(), (match.group(2) or "").strip() or None
        # Bare-keyword: erstes Token (case-insensitiv), Rest = value
        parts = first_line.split(None, 1)
        if parts:
            keyword = _bereinigtes_bare_keyword(parts[0]).lower()
            internal = _BARE_KEYWORD_MAP.get(keyword)
            if internal is not None:
                rest = parts[1].strip() if len(parts) > 1 else None
                return internal, rest or None
        ganz = ganzzeilen_befehl(first_line)
        if ganz is not None:
            return ganz, None
        return None, None

    # -----------------------------------------------------------------------
    # Ortsvergleich — Issue #2282 Scheibe S1
    # -----------------------------------------------------------------------

    def _find_compare_preset(
        self, name: str, user_id: str, *, mit_praefix: bool = True,
    ) -> Optional[dict]:
        """Toleranter Namensvergleich ueber die Ortsvergleiche des Mandanten
        (Pendant zu ``_find_trip``, Abschnitt 4)."""
        from app.loader import compare_preset_to_dict, load_compare_presets

        presets = load_compare_presets(user_id)
        query = _norm(name)
        for preset in presets:
            if _norm(preset.name) == query:
                return compare_preset_to_dict(preset)
        # F004 (#2282 Fix-Loop 2): gefaltete Form (Premium-SMS-Rueckfrage).
        fold_q = _norm_gefaltet(name)
        treffer = [p for p in presets if _norm_gefaltet(p.name) == fold_q]
        if len(treffer) == 1:
            return compare_preset_to_dict(treffer[0])
        # Bug #2615 (AC-8): eindeutiges Praefix als LETZTER Fallback.
        if not mit_praefix:
            return None
        treffer = [p for p in presets if _ist_praefix(p.name, fold_q)]
        if len(treffer) == 1:
            return compare_preset_to_dict(treffer[0])
        return None

    def _resolve_vergleich(self, msg: InboundMessage) -> Optional[CommandResult]:
        """Loest auf, ob diese Nachricht einen Ortsvergleich meint (Abschnitt
        3-5). ``None`` heisst: unveraenderter Trip-Pfad soll weiterlaufen.
        """
        if msg.resolved_kind == "vergleich" and msg.resolved_preset_id:
            return self._dispatch_compare(msg, msg.resolved_preset_id, msg.trip_name)

        trip_treffer = self._find_trip(msg.trip_name, msg.user_id)
        # Bug #2615: exakter Trip-Treffer schlaegt ein Vergleichs-Praefix.
        preset_treffer = self._find_compare_preset(
            msg.trip_name, msg.user_id, mit_praefix=trip_treffer is None,
        )

        if trip_treffer and preset_treffer:
            # AC-7: Namensgleichheit -> Rueckfrage statt stiller Trip-Wahl.
            from services.trip_selection import resolve_active_target

            erg = resolve_active_target(
                [trip_treffer], [preset_treffer], msg.received_at, channel=msg.channel,
                all_locations=_orte_des_nutzers(msg.user_id),  # #3546: Ortstag
                englisch=self._en, lang=self._lang,
            )
            return CommandResult(
                success=False, command="mehrdeutig",
                confirmation_subject=self._m("antwort.mehrdeutig"),
                confirmation_body=erg.text,
                trip_name=msg.trip_name,
            )
        if preset_treffer and not trip_treffer:
            return self._dispatch_compare(
                msg, preset_treffer["id"], preset_treffer.get("name", msg.trip_name),
            )
        return None

    def _dispatch_compare(
        self, msg: InboundMessage, preset_id: str, name: str,
    ) -> CommandResult:
        """Vergleichs-Dispatch-Weiche (Abschnitt 5): pause/weiter/hilfe/
        kuerzel und seit #2282 S2 report/heute/morgen (Versand); alle anderen
        Befehle bekommen eine feste Ablehnungsantwort aus ``_COMMAND_SPECS``."""
        key, value = self._parse_command(msg.body)
        # Adversary F001 (#2282 Fix-Loop 1): Telegram kodiert JEDEN Query-Key
        # (heute/morgen/glance/heute_gewitter/timeline_heute/timeline_morgen)
        # unbedingt als "### query: <key>" (inbound_telegram_reader.py
        # _command_body), unabhaengig vom Ziel-kind -- dieselbe Entpackung
        # wie im Trip-Pfad (process():~742-747), sonst bleibt key=="query"
        # stehen und der generische Ablehnungszweig zeigt das falsche Wort
        # "query" statt des tatsaechlich gesendeten Befehls.
        if key == "query" and value and value.lower() in _QUERY_KEYS:
            key = value.lower()
        if key == "hilfe":
            return self._show_help_for_kind("vergleich", seite=value, channel=msg.channel)
        if key == "kuerzel":
            return self._show_codes(kind="vergleich", seite=value, channel=msg.channel)
        if key in ("report", "heute", "morgen"):
            return self._compare_versand(msg, key, preset_id, name)
        if key == "pause":
            return self._apply_compare_pause(preset_id, msg.user_id, name, bool(value))
        if key == "weiter":
            return self._resume_compare(preset_id, msg.user_id, name)
        wort = key if key is not None else (_erstes_wort(msg.body) or msg.body.strip())
        return self._compare_unavailable(wort, name)

    def _show_help_for_kind(self, kind: str, *, seite: Optional[str] = None,
                            channel: Optional[str] = None) -> CommandResult:
        """Hilfe, gefiltert auf die kind-Menge aus ``_COMMAND_SPECS`` (Abschnitt
        7, AC-12) — einzige Quelle, keine zweite handgepflegte Liste.
        #3133: auf ``premium_sms`` seitenweise (je Seite <= 153 Zeichen)."""
        if self._en:
            body = hilfe_kurzform(kind)
            if _ist_kurzform_kanal(channel):  # #3652: SMS seitenweise wie Premium
                body = self._premium_seite(body.split("\n"), seite, "hilfe")
            return CommandResult(
                success=True, command="hilfe", confirmation_subject="Help",
                confirmation_body=body,
            )
        return CommandResult(
            success=True, command="hilfe",
            confirmation_subject=self._m("hilfe.betreff"),
            confirmation_body=hilfe_langform(kind, lang=self._lang),
        )

    def _show_codes(self, kind: str = "route", *, seite: Optional[str] = None,
                    channel: Optional[str] = None) -> CommandResult:
        """CODES/KUERZEL (#2417 AC-3/AC-9/AC-10) -- ziellos, Sprache laut
        Kanal/Wort, Text vollstaendig aus ``codes_text``. Bug #2454 AC-6/AC-7:
        ``kind`` steuert, ob "TF" erscheint (nur im aufgeloesten
        Ortsvergleich, ``kind="vergleich"``). #3133: Premium seitenweise,
        geschnitten nur zwischen zwei Kuerzel-Eintraegen."""
        # #2673: Langform-en bekommt die englischen Bedeutungen (Kuerzel gleich).
        body = codes_text(self._etappe_en, vergleich=(kind == "vergleich"))
        if _ist_kurzform_kanal(channel):  # #3652: SMS seitenweise wie Premium
            eintraege = [e for z in body.split("\n") for e in re.split(r"(?<=[,.]) ", z)]
            body = self._premium_seite(eintraege, seite, "kuerzel")
        return CommandResult(
            success=True, command="kuerzel",
            confirmation_subject=self._m("hilfe.kuerzel_betreff"),
            confirmation_body=body,
        )

    def _premium_seite(self, zeilen: list[str], seite: Optional[str], wort: str) -> str:
        """#3133: Seite ``seite`` als eine Premium-SMS. Verweis und
        Bereichsantwort ueber ``_m`` -- auf Premium (Kurzform-Kanal) fuer alle
        Konten englisch (ADR-0104 Nr. 5); die de-Katalogtexte sind dort unbenutzt
        und stehen nur fuer die Katalog-Paritaet."""
        from services.premium_sms_pages import seiten, seitenzahl

        alle = seiten(zeilen, verweis_fn=lambda n: self._m(f"seite.mehr_{wort}", n=n))
        nr = seitenzahl(seite)
        if nr > len(alle):
            return self._m(f"seite.bereich_{wort}", n=len(alle))
        return alle[nr - 1]

    def _unbekannt_text(self, msg: InboundMessage, prefix: str) -> str:
        """Fehlertext unbekannter Befehl; Premium (#3133) eine kurze englische
        Fassung fuer alle Konten (ADR-0104 Nr. 5) mit Verweis auf HELP/CODES,
        sonst unveraendert ``unknown_command_body``."""
        if _ist_kurzform_kanal(msg.channel):  # #3652: SMS wie Premium
            return self._m("unbekannt.premium")
        return unknown_command_body(prefix, en=self._en, lang=self._lang)

    def _compare_ortstag(self, preset_id: str, msg: InboundMessage) -> date:
        """Ortstag des Presets zum Eingangszeitpunkt (dieselbe Rechnung wie
        der Cron, ``preset_ortstag``). Unbekanntes Preset ⇒ ``KeyError``."""
        from app.loader import compare_preset_to_dict, load_compare_presets
        from services.compare_slot_scheduler import preset_ortstag

        preset = next((p for p in load_compare_presets(msg.user_id) if p.id == preset_id), None)
        if preset is None:
            raise KeyError(preset_id)
        orte = _orte_des_nutzers(msg.user_id)
        return preset_ortstag(compare_preset_to_dict(preset), orte, msg.received_at)

    def _compare_versand(
        self, msg: InboundMessage, key: str, preset_id: str, name: str,
    ) -> CommandResult:
        """report/heute/morgen am Vergleich (#2282 S2): EIN Pfad ueber den
        Handversand ``send_compare_preset`` (Send-Lock "compare", on_demand).
        ``report`` mehrkanalig mit Zieltag heute; ``heute``/``morgen`` nur auf
        dem Anfragekanal, Zieltag = Ortstag des Presets + Versatz (ADR-0051).
        Antworttexte aus denselben Tabellen wie beim Trip, Label Ortsvergleich."""
        from services.scheduler_dispatch_service import send_compare_preset

        zieltag = msg.received_at.date()
        kw: dict = {}
        try:
            if key != "report":
                versatz = 0 if key == "heute" else 1
                zieltag = self._compare_ortstag(preset_id, msg) + timedelta(days=versatz)
                kw = dict(restrict_to_channel=msg.channel, target_date=zieltag,
                          tage_ab_ortstag=versatz)
            erg = send_compare_preset(msg.user_id, preset_id, **kw)
        except (KeyError, ValueError):
            erg = {"status": "invalid_preset"}
        outcome = "sent" if erg["status"] == "ok" else erg["status"]
        if key == "report":
            titel = self._m("antwort.report_betreff."
                            + ("gesendet" if outcome == "sent" else "nicht_gesendet"))
            body = self._report_reply_body(outcome, "morning")
        else:
            titel = self._m(f"antwort.tag.{key}")
            body = (self._m("antwort.briefing_gesendet", tag=titel)
                    if outcome == "sent" else _on_demand_failure_body(
                        outcome, titel, zieltag, en=self._en, objekt="vergleich",
                        lang=self._lang))
        fehlend = [*erg.get("fehlende_orte", []), *erg.get("orte_ohne_wetter", [])]
        if fehlend:
            body += "\n" + self._m("antwort.ohne_daten", liste=", ".join(fehlend))
        return CommandResult(
            success=outcome == "sent", command=key,
            confirmation_subject=self._m("vergleich.betreff", trip_name=name, titel=titel),
            confirmation_body=body, trip_name=name,
            suppress_email_reply=outcome == "sent" and key != "report",
        )

    def _compare_unavailable(self, befehl: str, name: str) -> CommandResult:
        """Generische Ablehnung fuer alle Trip-only-Befehle am Vergleich
        (AC-11) — Wortlaut aus derselben Quelle (``_COMMAND_SPECS``-Filter)."""
        wort = befehl
        if self._etappe_en:  # englische Antwort nennt das englische Wort
            intern = {_BARE_KEYWORD_MAP.get(s.wort, s.wort): s.wort_en for s in _COMMAND_SPECS}
            wort = intern.get(befehl, befehl)
        return CommandResult(
            success=False, command=befehl,
            confirmation_subject=self._m("vergleich.nicht_verfuegbar.betreff", trip_name=name),
            confirmation_body=self._m("vergleich.nicht_verfuegbar.text", wort=wort),
            trip_name=name,
        )

    def _apply_compare_pause(
        self, preset_id: str, user_id: str, name: str, hatte_dauer: bool = False,
    ) -> CommandResult:
        """Pausiert einen Ortsvergleich unbefristet (AC-8) — ruft das
        unveraenderte RMW-Vorbild ``save_compare_preset_pause`` auf, eine
        mitgegebene Dauer wird nicht ausgewertet. AC-29 (#2417): war eine
        Dauer (z. B. "pause 2d") angegeben, sagt die Antwort das ausdruecklich
        — sonst wuerde das Vergleichs-Angebot (PAUSE ohne Dauer, s.
        ``_show_help_for_kind``) dem tatsaechlichen Verhalten widersprechen."""
        from services.scheduler_dispatch_service import save_compare_preset_pause

        try:
            if save_compare_preset_pause(user_id, preset_id) is False:
                # #2158: Sperr-Fristablauf/Lesefehler -- nie "pausiert" behaupten.
                raise _SpeicherFehler(self._compare_erneut_senden(name, "pause"))
        except _SpeicherFehler as e:
            return e.result
        hinweis = self._m("vergleich.pause.hinweis") if hatte_dauer else ""
        return CommandResult(
            success=True, command="pause",
            confirmation_subject=self._m("vergleich.pause.betreff", trip_name=name),
            confirmation_body=self._m("vergleich.pause.text", trip_name=name, hinweis=hinweis),
            trip_name=name,
        )

    def _compare_erneut_senden(self, name: str, command: str) -> CommandResult:
        """#2158: Compare-Datei gerade gesperrt -- Fehler an den Nutzer."""
        return CommandResult(
            success=False, command=command,
            confirmation_subject=self._m("antwort.gesperrt.betreff", trip_name=name),
            confirmation_body=self._m("antwort.gesperrt.text_vergleich"),
            trip_name=name,
        )

    def _resume_compare(self, preset_id: str, user_id: str, name: str) -> CommandResult:
        """Setzt einen pausierten Ortsvergleich fort (AC-9/AC-10)."""
        from services.scheduler_dispatch_service import resume_compare_preset

        status = resume_compare_preset(user_id, preset_id)
        if status == "lock_timeout":
            return self._compare_erneut_senden(name, "weiter")
        fortgesetzt = status == "resumed"
        return CommandResult(
            success=fortgesetzt, command="weiter",
            confirmation_subject=self._m(
                "vergleich.weiter." + ("betreff" if fortgesetzt else "betreff_neutral"),
                trip_name=name),
            confirmation_body=self._m(
                "vergleich.weiter." + ("text" if fortgesetzt else "nicht_pausiert"),
                trip_name=name),
            trip_name=name,
        )

    def _find_trip(self, trip_name: str, user_id: str) -> Optional[Trip]:
        """Trip-Lookup: primär über GZ#-Shortcode, Fallback toleranter Namensvergleich."""
        trips = load_all_trips(user_id)
        first_token = trip_name.split()[0].upper() if trip_name.strip() else ""
        if first_token.startswith("GZ#"):
            for trip in trips:
                if trip.shortcode.upper() == first_token:
                    return trip
        query = _norm(trip_name)
        for trip in trips:
            if _norm(trip.name) == query:
                return trip
        # F004 (#2282 Fix-Loop 2): gefaltete Form (Premium-SMS-Rueckfrage).
        fold_q = _norm_gefaltet(trip_name)
        treffer = [t for t in trips if _norm_gefaltet(t.name) == fold_q]
        if len(treffer) == 1:
            return treffer[0]
        logger.warning(f"No trip found for name: {trip_name!r} (user: {user_id!r})")
        return None

    # -----------------------------------------------------------------------
    # Query (read-only) — no save_trip, no _append_command_log, no _delete_snapshot
    # -----------------------------------------------------------------------

    def _handle_query(
        self, trip: Trip, query_key: str, received_at: datetime, user_id: str,
        *, channel: str | None = None,
    ) -> CommandResult:
        """Dispatch read-only query. Never mutates trip state.

        Issue #2126: `channel` ist der Anfrageweg und steuert im
        heute/morgen-Zweig den Briefing-Versand. Issue #2184: er geht
        zusätzlich in die drei Formatierer, weil die Gewitter-Herkunft auf
        SMS/Premium-SMS entfällt (PO-Abwahl, AC-8). Das
        `report`-Kommando läuft über denselben Draht mit derselben
        Herkunftskennung und bleibt bewusst mehrkanalig — deshalb sitzt die
        Einschränkung hier und nicht am Nachrichteneingang in `process()`.

        Fix #1795 (ADR-0044): "heute"/"morgen" folgen dem ORTStag der Tour,
        nicht dem UTC-Tag von ``received_at`` — EINE Auflösung
        (``trip_local_now``), aus der Tag UND (via ``display_tz``, je Tag
        seine eigene Zone, AC-4) die Anzeige-Zonen hervorgehen. Alle
        Formatierer bekommen ``tz`` als Pflichtparameter durchgereicht
        (Docstring-Begründung: siehe ``_format_drilldown``) — ein Default
        würde die Ortszeit wieder still gegen die Prozess-Zeitzone tauschen.
        """
        local_now = trip_local_now(trip, received_at)
        today = local_now.date()
        tomorrow = today + timedelta(days=1)
        tz_heute = display_tz(trip, today)
        tz_morgen = display_tz(trip, tomorrow)

        # Issue #1007: heute/morgen lösen das volle Tages-Briefing aus (kein
        # Einzeiler-Aggregat mehr) — eigener Zweig VOR dem Timeline-Setup, da
        # der Scheduler die Wetterdaten selbst holt (keine WeatherExtractor-
        # Timeline nötig).
        if query_key in ("heute", "morgen"):
            return self._trigger_on_demand(
                trip, "morning" if query_key == "heute" else "evening",
                self._m(f"antwort.tag.{query_key}"), user_id, channel=channel,
            )

        from services.weather_extractor import WeatherExtractor
        extractor = WeatherExtractor(user_id=user_id)
        # Issue #2186: der Tageswert fuer "heute" gilt AB dem Anfragezeitpunkt.
        timeline = extractor.timeline(trip.id, from_time=received_at)

        if not timeline.available:
            _fetch_and_save_snapshot(trip=trip, user_id=user_id, today=today, tomorrow=tomorrow)
            timeline = extractor.timeline(trip.id, from_time=received_at)

        # Fix #1818: der undatierte Anker traegt strukturell nur EINEN Tag —
        # der jeweils fehlende wird, falls vorhanden, aus dem datierten
        # Snapshot rein lesend ergaenzt (kein Abruf, kein Schreibvorgang).
        timeline = self._mit_datiertem_rueckfall(
            timeline, trip.id, user_id,
            ((today, tz_heute), (tomorrow, tz_morgen)),
            from_time=received_at,
        )

        # Fallback (should not reach)
        if query_key not in ("glance", "heute_gewitter", "timeline_heute",
                             "timeline_morgen"):
            return CommandResult(
                success=False, command=query_key,
                confirmation_subject=self._ml("antwort.intern.betreff"),
                confirmation_body=self._ml("antwort.intern.query"),
                trip_name=trip.name,
            )

        # #1405 S4a: EIN Return -- `success` und Text haengen am selben Befund
        # ("Wetterdaten fuer den angefragten Tag fehlen", tagesgenau).
        luecke_heute = self._wetterdaten_fehlen(timeline, trip, today, tz_heute)
        luecke_morgen = self._wetterdaten_fehlen(timeline, trip, tomorrow, tz_morgen)
        buttons = None
        if query_key == "glance":
            body = self._fmt_glance(timeline, today, tomorrow, tz_heute, tz_morgen,
                                    trip=trip, channel=channel)
            subject = f"[{trip.name}] Glance"
            # Glance fragt zwei Tage: nur wenn KEIN Tag Daten traegt UND
            # mindestens einer eine Luecke ist, fehlen die Daten.
            agg_vorhanden = timeline.available and bool(
                self._aggregate_day(timeline, today, tz_heute)
                or self._aggregate_day(timeline, tomorrow, tz_morgen))
            fehlen = not timeline.available or (
                not agg_vorhanden and (luecke_heute or luecke_morgen))
            buttons = _glance_buttons(self._sprache)
        elif query_key == "heute_gewitter":
            body = self._fmt_gewitter(timeline, today, tz_heute, trip=trip,
                                      channel=channel)
            subject = self._m("abruf.gewitter_betreff", trip_name=trip.name)
            fehlen = luecke_heute
        elif query_key == "timeline_heute":
            body = self._fmt_timeline(timeline, today, self._m("antwort.tag.heute"), "today",
                                      tz_heute, trip=trip, channel=channel)
            subject = f"[{trip.name}] Timeline {self._m('antwort.tag_klein.heute')}"
            fehlen = luecke_heute
            buttons = self._timeline_buttons(timeline, today, "today", tz_heute)
        else:
            body = self._fmt_timeline(timeline, tomorrow, self._m("antwort.tag.morgen"),
                                      "tomorrow", tz_morgen, trip=trip, channel=channel)
            subject = f"[{trip.name}] Timeline {self._m('antwort.tag_klein.morgen')}"
            fehlen = luecke_morgen
            buttons = self._timeline_buttons(timeline, tomorrow, "tomorrow", tz_morgen)
        return CommandResult(
            success=not fehlen, command=query_key,
            confirmation_subject=subject,
            confirmation_body=body,
            trip_name=trip.name,
            reply_markup=buttons,
        )

    def _wetterdaten_fehlen(self, timeline, trip: Trip, target_date: date, tz) -> bool:
        """#1405 S4a: fehlen die Wetterdaten fuer ``target_date``?

        Genau der Befund, der in den Formatierern den Ohne-Daten-Text waehlt:
        gar kein Snapshot, oder fuer den Tag keine Punkte BEI geplanter Etappe
        (Datenluecke, ``_tagesaussage_ohne_daten``). Ein Tag ohne Etappe ist
        keine Datenluecke ("Keine Etappe geplant" stimmt).
        """
        if not timeline.available:
            return True
        if any(local_dt(p.arrival_time, tz).date() == target_date
               for p in timeline.points):
            return False
        from services.trip_segments import convert_trip_to_segments
        return bool(convert_trip_to_segments(trip, target_date))

    def _trigger_on_demand(
        self, trip: Trip, report_type: str, label: str, user_id: str,
        *, channel: str | None = None,
    ) -> CommandResult:
        """Issue #1007: heute/morgen lösen das volle Tages-Briefing aus statt
        des bisherigen Einzeiler-Aggregats. Wiederverwendung des On-Demand-
        Versandpfads (#768-Test-Pfad-Semantik, aber ohne Etappen-Fallback und
        ohne [TEST]-Präfix). Adversary-Fix F001/F002: `send_on_demand_report`
        liefert ein Outcome ("sent"/"no_stage"/"no_weather"/"no_channels")
        statt eines bloßen bool — nur "sent" unterdrückt die Bestätigung.

        Fix #1795 AC-7: der Fehlertext nennt den TATSAECHLICH von
        `send_on_demand_report` benutzten Zieltag (`OnDemandErgebnis.zieltag`)
        — kein eigener, im Aufrufer aus `received_at` geratener `target_date`
        mehr (Nebengewinn: der Parameter entfaellt hier ersatzlos).

        Issue #2126: `channel` (der Anfrageweg) wird als `restrict_to_channel`
        durchgereicht — die Antwort geht ueber GENAU den Draht hinaus, ueber
        den gefragt wurde, auch wenn er im Trip abgeschaltet ist.
        """
        from services.trip_report_scheduler import TripReportSchedulerService
        query_key = "heute" if report_type == "morning" else "morgen"
        buttons = _tag_buttons("today" if report_type == "morning" else "tomorrow",
                               self._sprache)
        service = TripReportSchedulerService(user_id=user_id)
        ergebnis = service.send_on_demand_report(
            trip, report_type, restrict_to_channel=channel,
        )
        if ergebnis.outcome != "sent":
            return CommandResult(
                success=ergebnis.outcome == "sent", command=query_key,
                confirmation_subject=f"[{trip.name}] {label}",
                confirmation_body=_on_demand_failure_body(
                    ergebnis.outcome, label, ergebnis.zieltag, en=self._en, lang=self._lang,
                ),
                trip_name=trip.name,
                reply_markup=buttons,
            )
        return CommandResult(
            success=ergebnis.outcome == "sent", command=query_key,
            confirmation_subject=f"[{trip.name}] {label}",
            confirmation_body=self._m("antwort.briefing_gesendet", tag=label),
            trip_name=trip.name,
            reply_markup=buttons,
            suppress_email_reply=True,
        )

    # -----------------------------------------------------------------------
    # Drilldown (read-only) — stündliche Einzelmetrik-Liste
    # -----------------------------------------------------------------------

    def _handle_drilldown(
        self,
        trip: Trip,
        metric: str,
        day_token: str,
        received_at: datetime,
        user_id: str,
        channel: str = "telegram",
    ) -> CommandResult:
        """Stündliche Drilldown-Liste für eine Metrik (thunder/wind/precip).

        Issue #1222 AC-6: `channel` steuert Emoji-Darstellung — Telegram
        behält Kreis-Emojis, E-Mail/SMS bekommen nur das Wort.
        """
        with_emoji = channel == "telegram"
        from services.weather_extractor import WeatherExtractor
        # Issue #2134: Feld/Formatierer/Beschriftung aus dem Katalog statt aus
        # einer dritten Kurzliste. Das Emoji bleibt Button-Zugabe.
        definition = get_metric(drilldown_metrik(metric))
        field = definition.dp_field
        header = f"{_DRILLDOWN_TOKEN_EMOJI[metric]} {definition.label(self._sprache)}"
        # Issue #2792 S1c-4b: Gewitter-Emoji nach der Ampel des Trips.
        fmt = _metric_formatter(definition, self._sprache, ampel=resolve_ampel(trip))

        from_time, hours, day_date, tz = self._day_window(trip, day_token, received_at)

        extractor = WeatherExtractor(user_id)
        res = extractor.drilldown(
            trip.id, field, from_time=from_time, hours=hours
        )
        # Issue #1475 Nachbesserung (Punkt 6/AC-9): fuer den Gewitter-Drilldown
        # wird DIESELBE, unveraenderte (bereits metrik-generische) Methode ein
        # zweites Mal gerufen — mit `hail_flag`. Der Merge geschieht ueber den
        # Zeitstempel, weil beide Abrufe denselben Trip und dasselbe Zeitfenster
        # betreffen. Die Gewitterstufe selbst wird davon nie veraendert (AC-10).
        hail_by_ts: dict = {}
        if definition.drilldown_zusatzfeld:  # #4095: Gewitter -> hail_flag (Katalog)
            hail_res = extractor.drilldown(
                trip.id, definition.drilldown_zusatzfeld, from_time=from_time, hours=hours,
            )
            if hail_res.available:
                hail_by_ts = {pt.ts: pt.value for pt in hail_res.points}
        # #1405 S4a: EIN Return -- `res.available` waehlt Text UND `success`.
        markup = None
        if not res.available:
            subject = self._m("abruf.keine_stunden.betreff", trip_name=trip.name)
            body = self._m("abruf.keine_stunden.text")
        else:
            subject = (f"[{trip.name}] {_kurzform_kuerzel(definition)}" if self._en
                       else self._ml("abruf.stuendlich_betreff", trip_name=trip.name,
                                     groesse=header))
            # #2417 AC-5: Telegram-Kurzform bekommt die sprachneutrale Kurzform.
            if _ist_kurzform_kanal(channel) or self._en:
                body = self._format_drilldown_kurzform(
                    res, definition, tz, folgetag=(day_token == "tomorrow"), channel=channel,
                )
            else:
                body = self._format_drilldown(
                    res, header, fmt, tz, with_emoji=with_emoji, hail_by_ts=hail_by_ts,
                )
            back = "tl_today" if day_token == "today" else "tl_tomorrow"
            markup = {"inline_keyboard": [[{"text": self._ml("knopf.zurueck"),
                                            "callback_data": back}]]}
        return CommandResult(
            success=res.available,
            command=f"dd_{metric}_{day_token}",
            confirmation_subject=subject,
            confirmation_body=body,
            reply_markup=markup,
            trip_name=trip.name,
        )

    def _metrik_antwort(self, metric_id: str, msg: InboundMessage) -> CommandResult:
        """Ad-hoc-Abruf EINER Katalog-Groesse (Issue #2134)."""
        trip = self._find_trip(msg.trip_name, msg.user_id)
        if not trip:
            return self._trip_nicht_gefunden(f"metrik_{metric_id}", msg.trip_name)
        return self._handle_metric_drilldown(
            trip, metric_id, "today", msg.received_at, msg.user_id, msg.channel,
        )

    def _handle_metric_drilldown(
        self, trip: Trip, metric_id: str, day_token: str,
        received_at: datetime, user_id: str, channel: str = "telegram",
    ) -> CommandResult:
        """Stuendlicher Verlauf einer beliebigen waehlbaren Katalog-Groesse.

        Gefuehrt heisst nicht gefuellt: liegt fuer die Groesse in diesem Gebiet
        kein Stundenfeld vor, wird die Luecke BENANNT (AC-17) statt eine Spalte
        aus Platzhaltern auszuliefern — der Nutzer koennte sonst nicht
        unterscheiden, ob nichts gemessen wurde oder nichts los ist.
        """
        from services.weather_extractor import WeatherExtractor

        metric = get_metric(metric_id)
        from_time, hours, day_date, tz = self._day_window(
            trip, day_token, received_at,
        )
        # #2417 AC-13: Groessen ohne Stundenverlauf im Katalog (D, N) liefern
        # den Tageswert ueber den ganzen Ortstag, keinen Verlauf.
        tageswert = not metric.sms_code and bool(metric.sms_multi_symbols)
        if tageswert:
            from_time = _local_midnight(day_date, tz)
            hours = _hours_between(
                from_time, _local_midnight(day_date + timedelta(days=1), tz))
        res = WeatherExtractor(user_id).drilldown(
            trip.id, metric.dp_field, from_time=from_time, hours=hours,
        )
        # #2417 Abschnitt H: Telegram-Kurzform bekommt dieselbe sprachneutrale
        # Kurzform (eigene Pruefung, _KURZFORM_KANAELE bleibt unveraendert, AC-7).
        kurzform = _ist_kurzform_kanal(channel) or self._en
        name = metric.label(self._sprache)
        betreff = f"[{trip.name}] " + (_kurzform_kuerzel(metric) if self._en else name)
        # #1405 S4a: `traegt` waehlt Ohne-Werte-Text UND `success` (ein Return).
        traegt = _traegt_werte(res)
        if traegt and tageswert:
            werte = [p.value for p in res.points if p.value is not None]
            wert = max(werte) if "max" in metric.default_aggregations else min(werte)
            return CommandResult(
                success=bool(werte), command=f"metrik_{metric_id}",
                confirmation_subject=betreff,
                confirmation_body=(
                    f"{_kurzform_kuerzel(metric)}{_kurzform_wert(metric, wert)}" if kurzform
                    else f"{name} ({self._datum(day_date, '%d.%m.')}): {format_value(metric.id, wert)}"
                ),
                trip_name=trip.name,
            )
        markup = None
        if not traegt:
            # Gefuehrt heisst nicht gefuellt — auch die Kurzform SAGT das
            # (Issue #2207, AC-13), auf englisch wie der uebrige Kurztext.
            subject = betreff
            body = (
                fold_ascii(f"{_kurzform_kuerzel(metric)} no data")
                if kurzform else self._ml("abruf.nicht_verfuegbar", groesse=name)
            )
        else:
            if kurzform:
                body = self._format_drilldown_kurzform(
                    res, metric, tz, folgetag=(day_token == "tomorrow"), channel=channel,
                )
            else:
                body = self._format_drilldown(
                    res, name,
                    # Issue #2792 S1c-4b: Gewitter-Emoji nach der Trip-Ampel.
                    _metric_formatter(metric, self._sprache, ampel=resolve_ampel(trip)), tz,
                    with_emoji=(channel == "telegram"),
                )
            back = "tl_today" if day_token == "today" else "tl_tomorrow"
            subject = betreff if self._en else self._ml(
                "abruf.stuendlich_betreff", trip_name=trip.name, groesse=name)
            markup = {"inline_keyboard": [
                [{"text": self._ml("knopf.zurueck"), "callback_data": back}]
            ]}
        return CommandResult(
            success=traegt, command=f"metrik_{metric_id}",
            confirmation_subject=subject,
            confirmation_body=body,
            reply_markup=markup,
            trip_name=trip.name,
        )

    def _handle_hours_drilldown(
        self,
        trip: Trip,
        day_token: str,
        received_at: datetime,
        user_id: str,
        channel: str = "telegram",
    ) -> CommandResult:
        """Stündliche Kompakttabelle: Zeit | Temp | Wind | Regen | Gewitter.

        Issue #1222 AC-6: `channel` steuert die Gewitter-Symbol-Spalte —
        Telegram behält Kreis-Emojis, E-Mail/SMS bekommen nur das Wort.
        """
        with_emoji = channel == "telegram"
        from services.weather_extractor import WeatherExtractor

        from_time, hours, today_date, tz = self._day_window(trip, day_token, received_at)
        if day_token == "today":
            back_cb, label = "heute", self._m("antwort.tag.heute")
        else:
            back_cb, label = "morgen", self._m("antwort.tag.morgen")
        back_btn = self._ml(f"knopf.zurueck_{back_cb}")  # callback_data bleibt

        # Issue #2010: dieselbe abgeleitete Quelle wie `_thunder_fmt` statt
        # einer eigenen Verzweigung mit eigenen Woertern. #2417: englisch die
        # Stufenbedeutung aus hazard_symbols.
        thunder_karte = (_thunder_symbols(ampel=resolve_ampel(trip)) if with_emoji
                         else _thunder_words(self._sprache))
        if self._en:
            thunder_karte = {k: self._stufe_en(k) for k in thunder_karte}

        def _t_sym(value) -> str:
            # `str(ThunderLevel.MED)` liefert je nach Python-Version "MED" oder
            # "ThunderLevel.MED" -- beide Schreibweisen enden auf dem Stufennamen.
            stufe = str(value).rsplit(".", 1)[-1]
            # NONE bleibt eigener Zweig: die Stundenzeile zeigt einen Strich
            # statt eines Wortes.
            return "—" if stufe == "NONE" else thunder_karte.get(stufe, "—")

        # (Name, Feld, Formatierer, Spaltenbreite, Fehlzeichen)
        spalten = (
            (self._m("abruf.spalte_temperatur"), "t2m_c", lambda v: f"{round_text(v)}°C", 7, "?°C"),
            ("Wind",        "wind10m_kmh",   lambda v: f"{v:.0f}km/h",  8, "?"),
            (self._m("abruf.spalte_regen"), "precip_1h_mm", lambda v: f"{v:.1f}mm", 6, "?"),
            (self._m("abruf.spalte_gewitter"), "thunder_level", _t_sym,    0, "?"),
        )

        ex = WeatherExtractor(user_id)
        ergebnis = {
            feld: ex.drilldown(trip.id, feld, from_time=from_time, hours=hours)
            for _n, feld, _f, _b, _l in spalten
        }

        # Issue #2134 (AC-4): Abbruch nur noch, wenn ALLE Groessen fehlen. Der
        # bisherige `if not r_temp.available: return` verdeckte Wind, Regen und
        # Gewitter mit, obwohl sie separat abgerufen und per Zeitstempel
        # gemappt werden — eine einzelne Luecke wird jetzt BENANNT.
        nutzbar = [s for s in spalten if _traegt_werte(ergebnis[s[1]])]
        fehlend = [s for s in spalten if s not in nutzbar]
        # #1405 S4a: EIN Return -- `nutzbar` waehlt Text UND `success`.
        markup = None
        if not nutzbar:
            subject = self._m("abruf.keine_stunden.betreff", trip_name=trip.name)
            body = self._m("abruf.keine_stunden.text")
        else:
            karte = {
                feld: {p.ts: p.value for p in res.points}
                for feld, res in ergebnis.items()
            }
            lines = [f"📅 {self._m('abruf.stunden')} · {label} "
                     f"({self._datum(today_date, '%d.%m')})", ""]
            for pt in ergebnis[nutzbar[0][1]].points:
                zellen = []
                for _name, feld, fmt, breite, leer in nutzbar:
                    wert = karte[feld].get(pt.ts)
                    zellen.append((leer if wert is None else fmt(wert)).ljust(breite))
                h = f"{local_hour(pt.ts, tz):02d}"
                lines.append(f"{h}  " + " ".join(zellen).rstrip())
            if fehlend:
                lines.append("")
                lines.append(self._m("abruf.stunden_fehlen",
                                     liste=", ".join(s[0] for s in fehlend)))
            subject = f"[{trip.name}] {self._m('abruf.stunden')} {label}"
            body = "\n".join(lines)
            markup = {"inline_keyboard": [[{"text": back_btn, "callback_data": back_cb}]]}
        return CommandResult(
            success=bool(nutzbar),
            command=f"dd_hours_{day_token}",
            confirmation_subject=subject,
            confirmation_body=body,
            reply_markup=markup,
            trip_name=trip.name,
        )

    def _day_window(self, trip: Trip, day_token: str, received_at: datetime):
        """Tagesfenster fuer "heute"/"morgen" — in der ORTSzeit der Tour.

        Issue #1470 (PO-Entscheidung "Ja, Ortszeit."): vorher hingen BEIDE
        Zweige an der Weltzeit. ``received_at`` traegt immer UTC (beide
        Inbound-Reader setzen ``datetime.now(tz=timezone.utc)``) — auf Korsika
        begann "morgen" dadurch um 02:00 Ortszeit, und zwischen Orts- und
        Weltzeit-Mitternacht trug "heute" das Datum von GESTERN.

        Das Morgen-Fenster reicht von Ortsmitternacht bis zur NAECHSTEN
        Ortsmitternacht — nicht feste 24 Stunden (Adversary-Fund F002, s.
        ``_hours_between``). "Heute" bleibt bewusst bei 12 Stunden: das ist
        eine DAUER ab jetzt ("die naechsten 12 Stunden") und keine
        Kalendertags-Grenze; eine Dauer ist sommerzeit-immun, wenn sie in UTC
        addiert wird. Sie an der Ortsmitternacht zu kappen wuerde die Vorschau
        kurz vor Mitternacht still auf Minuten zusammenschrumpfen — eine
        Produktaenderung, die niemand bestellt hat.

        Reihenfolge-Falle: ``display_tz(trip, day_date)`` braucht den Tag,
        aber welcher Tag "heute" ist, entscheidet erst die Zone. Aufgeloest in
        zwei Schritten (``services.trip_day``, #1697 — verschoben aus #1470,
        Verhalten bit-identisch) — die Zone des WELTZEIT-Tages (``anchor_tz``)
        bestimmt den Kalendertag, die etappengenaue Zone genau dieses Tages
        danach Fensterbeginn UND Beschriftung. ``tz`` wird ZURUECKGEGEBEN und
        vom Aufrufer durchgereicht, nicht dort ein zweites Mal geholt: so
        koennen Fenstergrenze und Uhrzeitspalte konstruktiv nicht
        auseinanderlaufen (AC-4).

        Rueckgabe: ``(from_time, hours, day_date, tz)``.
        """
        local_now = local_dt(received_at, anchor_tz(trip, received_at))
        if day_token == "today":
            day_date = local_now.date()
            return received_at, 12, day_date, display_tz(trip, day_date)
        day_date = (local_now + timedelta(days=1)).date()
        next_date = day_date + timedelta(days=1)
        tz = display_tz(trip, day_date)
        from_time = _local_midnight(day_date, tz)
        hours = _hours_between(from_time, _local_midnight(next_date, tz))
        return from_time, hours, day_date, tz

    def _format_drilldown(
        self, res, header: str, fmt, tz, with_emoji: bool = True,
        hail_by_ts: Optional[dict] = None,
    ) -> str:
        """Formatiert DrilldownResult als Verlauf mit WECHSELPUNKTEN.

        ``tz`` ist Pflicht (Issue #1402): ein Default wuerde die Ortszeit
        wieder still gegen die Prozess-Zeitzone tauschen.

        Issue #1475 Nachbesserung (Punkt 6): ``hail_by_ts`` ordnet je Zeitpunkt
        das Hagel-Kennzeichen zu. Nur bei bestaetigtem Hagel (``True``) haengt
        der deskriptive Zusatz an — Stunden mit ``None``/``False`` bleiben
        zeichengleich (kein unbedingtes Anhaengen, ADR-0007 kein Rat).

        Issue #2185 (Epic #2133, S2): aufeinanderfolgende Stunden mit
        identischem ANZEIGETEXT verschmelzen zu einem Zeitbereich
        ``HH:MM–HH:MM``. Gruppenschluessel ist der formatierte Text samt
        Hagelnotiz, nicht der Rohwert — die Rundung des Formatierers IST die
        Kategorie. Fortsetzung nur bei einem Abstand von HOECHSTENS einer
        Stunde: eine fehlende Stunde bricht die Gruppe, damit ein Bereich nie
        Gueltigkeit fuer eine ungemessene Stunde behauptet (#2167). Fehlende
        Werte brauchen keine Sonderlogik — ``fmt(None, ...)`` liefert einen
        eigenen Text und damit einen eigenen Schluessel. Eine Einzelstunde
        bleibt zeichengleich zur alten Form; die letzte Gruppe wird wie jede
        andere GESCHLOSSEN dargestellt, kein "ab HH:MM".
        """
        from output.metric_format import format_hail_note

        hail_by_ts = hail_by_ts or {}
        lines = [self._ml("abruf.verlauf", groesse=header)]
        groups = _gruppiere_wechselpunkte(
            res.points,
            lambda pt: (
                fmt(pt.value, with_emoji=with_emoji),
                format_hail_note(hail_by_ts.get(pt.ts), lang=self._sprache) or "",
            ),
        )

        for (text, note), pts in groups:
            time_str = local_fmt(pts[0].ts, tz)
            if len(pts) > 1:
                time_str = f"{time_str}–{local_fmt(pts[-1].ts, tz)}"
            line = f"{time_str}  {text}"
            if note:
                line = f"{line} · {note}"
            lines.append(line)
        return "\n".join(lines)

    def _format_drilldown_kurzform(
        self, res, metric, tz, *, folgetag: bool = False, channel: Optional[str] = None,
    ) -> str:
        """Derselbe Verlauf wie ``_format_drilldown``, kurzformtauglich.

        Issue #2207 (Epic #2133, S5): auf dem Satellitengeraet ist der
        ausgeschriebene Langform-Text teuer und teils gar nicht darstellbar.
        Diese Fassung sagt dasselbe mit Katalog-Kuerzel und
        ``{wert}@{h}``/``{wert}@{h1}-{h2}``; die Wechselpunkt-Gruppen kommen
        aus DEMSELBEN Helfer wie die Langform (AC-14). Grammatik und
        Kuerzungsregel: ``docs/reference/sms_format.md`` §5a.

        Der fertige Text laeuft durch ``fold_ascii()``, BEVOR gemessen wird
        ("zuerst falten, dann kuerzen"): bliebe ein einziges GSM-7-fremdes
        Zeichen stehen (Gedankenstrich, Gradzeichen, Umlaut aus einem
        ``col_label``), kodierte das Gateway die ganze Nachricht in UCS-2 und
        das Budget halbierte sich (AC-11). Passt die Zeile dann nicht in 160
        Zeichen, fallen HINTERE GANZE Gruppen weg (nie ein Teil einer Gruppe,
        nie eine aus der Mitte) und ein englischer Anhang benennt die Zahl
        der nicht gezeigten Stunden — die Luecke wird genannt, nicht
        verschwiegen (AC-8/AC-9).
        """
        kuerzel = _kurzform_kuerzel(metric, folgetag)
        if not any(pt.value is not None for pt in res.points):
            # "Gefuehrt heisst nicht gefuellt" (AC-13) gehoert HIERHER, nicht
            # in eine dritte Kopie an einem der beiden Aufruforte: sonst
            # antwortet derselbe Verlauf je nach Abrufweg verschieden. Der
            # getippte Weg faengt den Fall schon vorher ab
            # (``_traegt_werte``), der strukturierte Token ``dd_*`` lief
            # bisher in eine Zeile voller ``?`` (Adversary-Fund F003).
            return fold_ascii(f"{kuerzel} no data")
        gruppen = _gruppiere_wechselpunkte(
            res.points, lambda pt: _kurzform_wert(metric, pt.value),
        )
        tokens: list[str] = []
        for text, pts in gruppen:
            von = local_hour(pts[0].ts, tz)
            spanne = f"{von}" if len(pts) == 1 else f"{von}-{local_hour(pts[-1].ts, tz)}"
            tokens.append(f"{text}@{spanne}")
        stunden = [len(pts) for _text, pts in gruppen]
        # #3133 AC-13: Premium-SMS 153 (CHANNEL_LIMITS), sonst unveraendert 160.
        # Lokaler Import: ``output.renderers`` importiert dieses Modul (Zyklus).
        from output.renderers.channel_layout import CHANNEL_LIMITS
        grenze = (CHANNEL_LIMITS["premium_sms"]["max_chars"] if channel == "premium_sms"
                  else _KURZFORM_MAX_ZEICHEN)

        gezeigt = len(tokens)
        while True:
            entfallen = sum(stunden[gezeigt:])
            teile = [kuerzel, *tokens[:gezeigt]]
            if entfallen:
                teile.append(f"+{entfallen}h not shown")
            zeile = fold_ascii(" ".join(teile))
            if gezeigt == 0 or len(zeile) <= grenze:
                return zeile
            gezeigt -= 1

    def _mit_datiertem_rueckfall(self, timeline: "TimelineResult", trip_id: str,
                                 user_id: str, tage, *,
                                 from_time: Optional[datetime] = None,
                                 ) -> "TimelineResult":
        """Gestufte Quellenaufloesung JE angefragtem Tag (Issue #1818).

        Der undatierte Anker ``{trip_id}.json`` traegt strukturell nur EINEN
        Tag: ``_write_briefing_anchor`` (``trip_report_scheduler.py:1505-1512``)
        ueberschreibt ihn je Briefing-Lauf vollstaendig. Nach dem
        Morgen-Briefing fehlt darin morgen, nach dem Abend-Briefing heute.

        Reihenfolge (AC-4): der Anker hat Vorrang, sobald er fuer den Tag
        AUSWERTBARE Werte traegt (`_traegt_tageswerte`, F005) — die blosse
        Existenz eines Wegpunkts genuegt nicht, sonst gewaenne ein
        inhaltsleerer Fehler-Platzhalter gegen echte Werte. Seit Issue #2220
        (C5-38) faellt diese Entscheidung PRO PUNKT, nicht mehr pro Tag: nur
        die einzelnen nicht-tragenden Anker-Punkte eines Tages werden gegen
        den passenden Punkt des datierten Snapshots ersetzt (Zuordnung ueber
        `label`, die Segment-ID — nicht `arrival_time`/Index, siehe Spec
        Known Limitations #2); traegt weder Anker- noch Snapshot-Punkt,
        entfaellt der Punkt. Kennt der Anker den Tag ueberhaupt nicht (leere
        `tages_idx` — der undatierte Anker traegt strukturell nur EINEN Tag,
        siehe oben), wird der Tag wie bisher vollstaendig aus dem datierten
        Snapshot uebernommen. Der Snapshot ``{trip_id}_{YYYY-MM-DD}.json``
        wird dabei rein LESEND nachgezogen — kein Netzabruf, kein
        Schreibvorgang (AC-7). Der Tagesfilter ist derselbe wie in
        ``_aggregate_day``/``_fmt_timeline`` (Ortstag, #1795), damit ein
        Rueckfall-Wegpunkt nicht in einen fremden Tag rutscht.

        ``tage`` ist eine Folge von ``(target_date, tz)``-Paaren. ``from_time``
        geht unveraendert an ``timeline_dated()`` weiter (Issue #2186) — der
        Rueckfall beantwortet dieselbe Frage wie der Anker und muss deshalb
        dasselbe Fenster sehen.
        """
        if not timeline.available:
            return timeline
        from services.weather_extractor import WeatherExtractor
        extractor = WeatherExtractor(user_id=user_id)
        ergaenzt = []
        verworfen: set[int] = set()
        for target_date, tz in tage:
            tages_idx = [i for i, p in enumerate(timeline.points)
                         if local_dt(p.arrival_time, tz).date() == target_date]
            fehlend = [i for i in tages_idx if not _traegt_tageswerte(timeline.points[i])]
            # Fall (a): Anker traegt JEDEN Punkt des Tages — er gewinnt (AC-4),
            # kein Netzabruf.
            if tages_idx and not fehlend:
                continue
            datiert = extractor.timeline_dated(trip_id, target_date, from_time)
            tages_snapshot = [
                p for p in datiert.points
                if local_dt(p.arrival_time, tz).date() == target_date
            ]
            if not tages_idx:
                # Fall (b), der #1818-KERNFALL: der Anker kennt diesen Tag
                # ueberhaupt nicht (strukturell nur EIN Tag pro Anker, siehe
                # Docstring oben) — wie vor #2220 komplett aus dem Snapshot
                # uebernehmen. NICHT mit Fall (c) zusammenlegen: `fehlend`
                # waere hier immer leer und wuerde diesen Zweig faelschlich
                # ueberspringen, ohne den Snapshot je zu holen.
                ergaenzt.extend(p for p in tages_snapshot if _traegt_tageswerte(p))
                continue
            # Fall (c), der Mischfall (#2220 C5-38): nur die einzelnen
            # nicht-tragenden Anker-Punkte werden ersetzt (bei Treffer) bzw.
            # verworfen (sonst) — bleiben sie liegen, gewinnt „🌡 ?–? °C"
            # gegen echte Werte, und wenn auch der Snapshot nichts hergibt,
            # verdecken sie die ehrliche Datenluecken-Meldung.
            snapshot_by_label = {p.label: p for p in tages_snapshot}
            for i in fehlend:
                verworfen.add(i)
                ersatz = snapshot_by_label.get(timeline.points[i].label)
                if ersatz is not None and _traegt_tageswerte(ersatz):
                    ergaenzt.append(ersatz)
        if not ergaenzt and not verworfen:
            return timeline
        return dataclasses.replace(
            timeline,
            points=[p for i, p in enumerate(timeline.points)
                    if i not in verworfen] + ergaenzt,
        )

    def _tagesaussage_ohne_daten(self, trip: Optional[Trip], target_date: date,
                                 day_token: str, *, gewitter: bool = False) -> str:
        """Was ueber ``target_date`` zu sagen ist, wenn KEINE Wetterdaten
        vorliegen (Issue #1818).

        Bisher sagten alle vier Formatierer pauschal „Keine Etappe geplant" —
        eine Aussage ueber die TOURPLANUNG, obwohl das System nur etwas ueber
        den DATENBESTAND weiss. ``convert_trip_to_segments`` beantwortet die
        Planungsfrage netzfrei und rein tourplan-basiert (kein Wetter, kein
        Schreibvorgang): nichtleere Liste = es gibt an diesem Tag eine Etappe.

        ``trip=None`` (Direktaufruf eines Formatierers ohne Trip-Kontext)
        behaelt das bisherige Verhalten bei — ohne Tourplan ist die
        Unterscheidung nicht entscheidbar.
        """
        if trip is not None:
            from services.trip_segments import convert_trip_to_segments
            if convert_trip_to_segments(trip, target_date):
                if self._en:
                    return "no weather data yet - send TODAY/TOMORROW for a briefing."
                if day_token in ("today", "tomorrow"):
                    return self._ml("abruf.keine_daten_hinweis",
                                    hinweis=self._ml(f"abruf.hinweis_{day_token}"))
                return self._ml("abruf.keine_daten")
        if self._en:
            return "no stage planned."
        zusatz = self._ml("abruf.kein_gewitter_status") if gewitter else ""
        return self._ml("abruf.keine_etappe") + zusatz

    def _aggregate_day(self, timeline, target_date, tz) -> Optional[dict]:
        """Aggregiere Timeline-Punkte für target_date. None wenn keine Punkte.

        Fix #1795: der Filter vergleicht den ORTStag des Wegpunkts
        (``local_dt(p.arrival_time, tz).date()``), nicht mehr den rohen
        UTC-Tag von ``arrival_time`` — ``tz`` ist Pflichtparameter, s.
        ``_handle_query``.
        """
        from app.models import ThunderLevel as TL
        from output.metric_format import thunder_ordinal
        points = [p for p in timeline.points if local_dt(p.arrival_time, tz).date() == target_date]
        if not points:
            return None
        temp_max = max((p.metrics.temp_max_c for p in points if p.metrics.temp_max_c is not None), default=None)
        temp_min = min((p.metrics.temp_min_c for p in points if p.metrics.temp_min_c is not None), default=None)
        wind_max = max((p.metrics.wind_max_kmh for p in points if p.metrics.wind_max_kmh is not None), default=None)
        # Issue #1474 Adversary-Folgeaudit: die vormals lokale
        # {NONE,MED,HIGH}-Liste kannte LOW nicht -- .index() warf ValueError.
        # thunder_ordinal() ist die geteilte Sortier-Skala.
        thunder_vals = [p.metrics.thunder_level_max for p in points if p.metrics.thunder_level_max is not None]
        thunder = max(thunder_vals, key=thunder_ordinal) if thunder_vals else TL.NONE
        precip = sum(p.metrics.precip_sum_mm for p in points if p.metrics.precip_sum_mm is not None)
        pop = max((p.metrics.pop_max_pct for p in points if p.metrics.pop_max_pct is not None), default=None)
        # Issue #1475 S5a: Hagel-Kennzeichen ueber dieselbe Prioritaetsregel
        # (ja > unbekannt > nein) wie die Tages-/Etappen-Aggregation -- die
        # ROHEN Werte inkl. `None` ("unbekannt"), kein Vorfiltern.
        from output.metric_format import hail_priority
        hail_flag = hail_priority(
            [getattr(p.metrics, "hail_flag", None) for p in points]
        )
        # Issue #1680 S2: die Zutaten, die die oben gebildete Tagesstufe
        # tragen -- ueber DIESELBE, nach `target_date` gefilterte Wegpunkt-
        # liste (Stufe und Herkunft aus EINER Rechnung, Spec D6). Der geteilte
        # Helfer statt einer dritten Eigenimplementierung derselben Regel
        # (#1480). Issue #1680 S3: `_fmt_day_agg()`/GLANCE liest den Schluessel
        # jetzt EBENFALLS (Spec D3) -- der Scheibe-2-Entscheid "GLANCE bleibt
        # bewusst zeichengleich" (dortige D3, Known Limitation 4) ist mit
        # PO-Entscheid vom 2026-08-13 abgeloest. Verbraucher sind damit
        # `_fmt_gewitter()` UND `_fmt_day_agg()`.
        from output.metric_format import union_of_max_carriers
        thunder_signals = union_of_max_carriers(
            [(p.metrics.thunder_level_max,
              getattr(p.metrics, "thunder_level_max_signals", None))
             for p in points]
        )
        return {"temp_max": temp_max, "temp_min": temp_min, "wind_max": wind_max,
                "thunder": thunder, "precip": precip, "pop": pop,
                "hail_flag": hail_flag, "thunder_signals": thunder_signals}

    def _fmt_day_agg(self, agg: dict, label: str,
                     *, channel: str | None = None) -> str:
        """Formatiert Tages-Aggregat als kompakte Zeile.

        Issue #2184: `channel` ist der Anfrageweg — Muster wie `with_emoji`
        in `_handle_drilldown()`.
        """
        # Issue #3707: gerundete Null ohne Vorzeichen ("0" statt "-0").
        t_max = round_text(agg['temp_max']) if agg['temp_max'] is not None else "?"
        t_min = round_text(agg['temp_min']) if agg['temp_min'] is not None else "?"
        wind = f"{agg['wind_max']:.0f}" if agg['wind_max'] is not None else "?"
        if self._en:  # #2417 Abschnitt H: englisch, GSM-7, ohne Emoji
            precip = f"{agg['precip']:.1f}" if agg.get('precip') else "0.0"
            return (f"{label}: T {t_min}/{t_max}C, wind {wind} km/h, rain {precip}mm, "
                    f"storms {self._stufe_en(agg['thunder'], agg.get('hail_flag'))}")
        lang = self._sprache
        thunder_label = _thunder_words(lang).get(agg['thunder'].value if agg['thunder'] else "NONE", "?")
        # Issue #1680 S3 (Spec D3, abgeloeste Entscheidung): die tragende(n)
        # Zutat(en) der oben gezeigten Tagesstufe -- aus DEMSELBEN Aggregat,
        # das auch `agg['thunder']` traegt (`_aggregate_day()`, EINE Rechnung
        # ueber die nach `target_date` gefilterte Wegpunktliste, AC-11). Ohne
        # Traeger (kein Gewitter, Alt-Schnappschuss ohne das Feld) bleibt die
        # Zeile zeichengleich zu bisher (AC-16). Denselben Schluessel und
        # denselben Textbaustein nutzt `_fmt_gewitter()` -- keine zweite
        # Formulierung. KANAL (Issue #2184): auf SMS und Premium-SMS bleibt die
        # Herkunft weg -- PO-Abwahl (feat_1680_s5a AC-12, s5b AC-9). Seit S4
        # gibt es einen Premium-SMS-Kommandopfad (`inbound_sms_reader`), die
        # frueher rein strukturelle Sicherung ("InboundMessage hat nur zwei
        # Erzeuger") traegt nicht mehr -- deshalb dieser echte Guard.
        from output.metric_format import thunder_signal_label
        zeige_herkunft = channel not in ("sms", "premium_sms")
        _traeger = agg.get("thunder_signals") if zeige_herkunft else None
        _herkunft = ", ".join(thunder_signal_label(n, lang=lang) for n in _traeger or [])
        if _herkunft:
            thunder_label = f"{thunder_label} · {_herkunft}"
        # Issue #2205 (AC-13/14): Hagelaussage aus DEMSELBEN Aggregat, nach der
        # Herkunft -- wie `_fmt_gewitter()`, auf allen Kanaelen.
        from output.metric_format import format_hail_note
        _hagel = format_hail_note(agg.get("hail_flag"), lang=lang)
        if _hagel:
            thunder_label = f"{thunder_label} · {_hagel}"
        precip = f"{agg['precip']:.1f}" if agg.get('precip') else "0.0"
        return (
            f"{label}: 🌡 {t_min}–{t_max}°C  💨 {wind} km/h  "
            f"🌧 {precip}mm  ⛈ {self._ml('abruf.gewitter_wort')}: {thunder_label}"
        )

    def _stufe_en(self, thunder, hail_flag=None) -> str:
        """Gewitterstufe englisch (Stufenbedeutung aus ``hazard_symbols``)."""
        from output.tokens.hazard_symbols import STUFE_BEDEUTUNG_EN

        wort = STUFE_BEDEUTUNG_EN.get(_kurzform_wert(get_metric("thunder"), thunder), "none")
        return f"{wort}, hail" if hail_flag is True else wort

    def _kein_snapshot(self) -> str:
        return self._m("abruf.kein_snapshot")

    def _fmt_glance(self, timeline, today, tomorrow, tz_heute, tz_morgen,
                    *, trip: Optional[Trip] = None,
                    channel: str | None = None) -> str:
        """Fix #1795 AC-4: je Tag die Zone SEINER EIGENEN Etappe — ``tz_heute``
        für ``today``, ``tz_morgen`` für ``tomorrow`` (nicht eine gemeinsame
        Zone für beide Tage).

        Fix #1818: ``trip`` trennt „keine Wetterdaten" von „keine Etappe"
        (s. ``_tagesaussage_ohne_daten``) — je Zeile eigenstaendig, damit der
        vorhandene Tag unveraendert aggregiert bleibt (AC-5)."""
        if not timeline.available:
            return self._kein_snapshot()
        agg_heute = self._aggregate_day(timeline, today, tz_heute)
        agg_morgen = self._aggregate_day(timeline, tomorrow, tz_morgen)
        kopf = "Glance - today & tomorrow" if self._en else self._ml("abruf.glance_kopf")
        lines = [kopf, ""]
        l_heute = f"{self._m('antwort.tag_klein.heute')} ({self._datum(today, '%d.%m')})"
        l_morgen = f"{self._m('antwort.tag_klein.morgen')} ({self._datum(tomorrow, '%d.%m')})"
        if agg_heute:
            lines.append(self._fmt_day_agg(agg_heute, l_heute, channel=channel))
        else:
            lines.append(f"{l_heute}: " + self._tagesaussage_ohne_daten(
                trip, today, "today"))
        if agg_morgen:
            lines.append(self._fmt_day_agg(agg_morgen, l_morgen, channel=channel))
        else:
            lines.append(f"{l_morgen}: " + self._tagesaussage_ohne_daten(
                trip, tomorrow, "tomorrow"))
        return "\n".join(lines)

    def _fmt_gewitter(self, timeline, today, tz,
                      *, trip: Optional[Trip] = None,
                      channel: str | None = None) -> str:
        """Fix #1818: ``trip`` trennt „keine Wetterdaten" von „keine Etappe"
        (s. ``_tagesaussage_ohne_daten``); der Zusatz „— kein Gewitter-Status"
        bleibt dem tatsaechlich etappenlosen Tag vorbehalten (AC-6)."""
        if not timeline.available:
            return self._kein_snapshot()
        agg = self._aggregate_day(timeline, today, tz)
        if not agg:
            return (f"{self._m('antwort.tag.heute')} ({self._datum(today, '%d.%m')}): "
                    + self._tagesaussage_ohne_daten(trip, today, "today", gewitter=True))
        thunder = agg["thunder"]
        if self._en:  # #2417 Abschnitt H
            return f"Storm risk today ({today:%d.%m}): {self._stufe_en(thunder, agg.get('hail_flag'))}"
        lang = self._sprache
        label = _thunder_words(lang).get(thunder.value if thunder else "NONE", "?")
        # Issue #1475 S5a: derselbe geteilte Textbaustein wie in den Mail-
        # Renderern (#1481 DRY, call-time Import) -- rein deskriptiv NEBEN der
        # Gewitterstufe, ohne Handlungsempfehlung (ADR-0007, Spec AC-8). Bei
        # "unbekannt"/"nein" bleibt die Antwort zeichengleich zu bisher.
        from output.metric_format import format_hail_note, thunder_signal_label
        hail_note = format_hail_note(agg.get("hail_flag"), lang=lang)
        suffix = f" · {hail_note}" if hail_note else ""
        # Issue #1680 S2: die tragende(n) Zutat(en) der oben gezeigten Stufe --
        # additiv VOR dem Hagel-Suffix, rein deskriptiv ohne Bewertung
        # (ADR-0007). Ohne Traeger (kein Gewitter, Alt-Schnappschuss ohne das
        # Feld) bleibt die Zeile zeichengleich zu bisher.
        # KANAL (Issue #2184): auf SMS und Premium-SMS bleibt die Herkunft weg
        # -- PO-Abwahl (feat_1680_s5a AC-12, s5b AC-9). Bis Scheibe S4 war das
        # strukturell gesichert (`InboundMessage` hatte nur die zwei Erzeuger
        # inbound_email_reader.py/inbound_telegram_reader.py); mit dem
        # Premium-SMS-Kommandopfad aus `inbound_sms_reader.py` faellt diese
        # Sicherung weg und wird durch diesen Guard ersetzt.
        zeige_herkunft = channel not in ("sms", "premium_sms")
        traeger = agg.get("thunder_signals") if zeige_herkunft else None
        herkunft = ", ".join(thunder_signal_label(n, lang=lang) for n in traeger or [])
        if herkunft:
            suffix = f" · {herkunft}{suffix}"
        return self._ml("abruf.gewitter_zeile", datum=self._datum(today, "%d.%m"),
                        stufe=label) + suffix

    def _fmt_timeline(self, timeline, target_date, label: str, day_token: str, tz,
                      *, trip: Optional[Trip] = None,
                      channel: str | None = None) -> str:
        """Vertikale Timeline: pro Wegpunkt zwei Zeilen (Zeit/Höhe + Metriken).

        Fix #1818: ``trip`` trennt „keine Wetterdaten" von „keine Etappe"
        (s. ``_tagesaussage_ohne_daten``).

        Fix #1795: sowohl der Tagesfilter (``local_dt(...).date()``, AC-3) als
        auch die 🕐-Uhrzeit (``local_fmt``, AC-1/AC-5) laufen über die
        durchgereichte Ortszone — kein rohes ``arrival_time.date()``/
        ``:%H:%M`` auf dem UTC-Zeitstempel mehr.
        """
        if not timeline.available:
            return self._m("abruf.kein_snapshot_timeline")
        pts = sorted(
            [p for p in timeline.points if local_dt(p.arrival_time, tz).date() == target_date],
            key=lambda p: p.arrival_time,
        )
        tag = self._datum(target_date, "%d.%m")
        if not pts:
            return f"{label} ({tag}): " + self._tagesaussage_ohne_daten(
                trip, target_date, day_token)

        lang = self._sprache
        lines = [f"📋 Timeline · {label} ({tag})", ""]
        for p in pts:
            if p.elevation_m is not None:
                lines.append(f"🕐 {local_fmt(p.arrival_time, tz)} · {int(p.elevation_m)} m")
            else:
                lines.append(f"🕐 {local_fmt(p.arrival_time, tz)}")
            m = p.metrics
            # Issue #3707: gerundete Null ohne Vorzeichen ("0" statt "-0").
            t_min = round_text(m.temp_min_c) if m.temp_min_c is not None else "?"
            t_max = round_text(m.temp_max_c) if m.temp_max_c is not None else "?"
            wind = f"{m.wind_max_kmh:.0f}" if m.wind_max_kmh is not None else "?"
            precip = f"{m.precip_sum_mm:.1f}" if m.precip_sum_mm is not None else "0.0"
            thunder = m.thunder_level_max
            t_label = _thunder_words(lang).get(thunder.value if thunder else "NONE", "?")
            if self._en:  # #2417 AC-5: Stufe englisch, Herkunft/Hagel entfallen
                t_label = self._stufe_en(thunder.value if thunder else "NONE")
                lines.append(f"   🌡 {t_min}–{t_max} °C  💨 {wind} km/h  "
                             f"🌧 {precip} mm  ⛈ {t_label}")
                continue
            # Issue #1680 S3 (Spec D2): die tragende(n) Zutat(en) DIESES
            # Wegpunkts -- `thunder_level_max` UND `thunder_level_max_signals`
            # stammen aus DEMSELBEN `m` (`SegmentWeatherSummary`, von
            # `compute_basis_metrics()` fuer genau dieses eine Segment
            # gerechnet). Die Liste wird PRO Wegpunkt in der Schleife gelesen,
            # nie einmal ausserhalb -- sonst zeigte jede Zeile dieselbe,
            # globale Herkunft (AC-10). `getattr`, weil ein Alt-Schnappschuss
            # vor Scheibe 1/2 das Feld nicht kennt (AC-15): dann bleibt die
            # Zeile zeichengleich, ohne "unbekannt" und ohne leeren Trenner.
            # KANAL (Issue #2184): auf SMS und Premium-SMS bleibt die Herkunft
            # weg (PO-Abwahl, s. Hinweis in `_fmt_day_agg()`). Seit Scheibe S4
            # gibt es einen Premium-SMS-Kommandopfad, der die frueher rein
            # strukturelle Sicherung ersetzt.
            from output.metric_format import thunder_signal_label
            zeige_herkunft = channel not in ("sms", "premium_sms")
            _traeger = (getattr(m, "thunder_level_max_signals", None)
                        if zeige_herkunft else None)
            _herkunft = ", ".join(thunder_signal_label(n, lang=lang) for n in _traeger or [])
            if _herkunft:
                t_label = f"{t_label} · {_herkunft}"
            # Issue #2205 (AC-13/14): Hagel DIESES Wegpunkts, aus demselben `m`.
            from output.metric_format import format_hail_note
            _hagel = format_hail_note(getattr(m, "hail_flag", None), lang=lang)
            if _hagel:
                t_label = f"{t_label} · {_hagel}"
            lines.append(
                f"   🌡 {t_min}–{t_max} °C  💨 {wind} km/h  "
                f"🌧 {precip} mm  ⛈ {t_label}"
            )
        return "\n".join(lines)

    def _timeline_buttons(self, timeline, target_date, day_token: str, tz) -> dict:
        """Drilldown-Buttons je kritischer Metrik + immer Zurück."""
        from app.models import ThunderLevel
        from output.metric_format import aufklappen_lohnt, thunder_ordinal
        back = {"text": self._ml("knopf.zurueck"), "callback_data": "glance"}
        agg = self._aggregate_day(timeline, target_date, tz) if timeline.available else None
        if not agg:
            return {"inline_keyboard": [[back]]}

        drilldown: list[dict] = []
        # Issue #1474 Adversary-Folgeaudit: zweite lokale Kopie derselben
        # {NONE,MED,HIGH}-Liste wie _aggregate_day() -- kannte LOW ebenfalls
        # nicht. thunder_ordinal() statt eigener Liste.
        thunder = agg["thunder"]
        if thunder is not None and thunder_ordinal(thunder) >= thunder_ordinal(ThunderLevel.MED):
            drilldown.append({"text": self._ml("knopf.drill_gewitter"),
                              "callback_data": f"dd_thunder_{day_token}"})
        if aufklappen_lohnt("wind", agg["wind_max"]):
            drilldown.append({"text": "🔍 Wind", "callback_data": f"dd_wind_{day_token}"})
        if (aufklappen_lohnt("rain_probability", agg["pop"])
                or aufklappen_lohnt("precipitation", agg["precip"])):
            drilldown.append({"text": self._ml("knopf.drill_niederschlag"),
                              "callback_data": f"dd_precip_{day_token}"})

        rows = []
        if drilldown:
            rows.append(drilldown)
        rows.append([back])
        return {"inline_keyboard": rows}

    # -----------------------------------------------------------------------
    # Commands
    # -----------------------------------------------------------------------

    def _apply_ruhetag(
        self, trip: Trip, value: Optional[str], command_date: date,
        user_id: str,
    ) -> CommandResult:
        """Shift all stages after command_date by +N days (default: 1)."""
        shift_days = int(value) if value and value.isdigit() else 1

        # Idempotency check
        if self._is_already_applied(trip.id, "ruhetag", command_date, user_id):
            return CommandResult(
                success=False, command="ruhetag",
                confirmation_subject=self._m("antwort.ruhetag_bereits.betreff",
                                             trip_name=trip.name),
                confirmation_body=self._m("antwort.ruhetag_bereits.text"),
                trip_name=trip.name,
            )

        def _shift(current: Trip) -> tuple[list[StageShift], list[Stage]]:
            shifts: list[StageShift] = []
            new_stages: list[Stage] = []
            for stage in current.stages:
                if stage.date > command_date:
                    new_date = stage.date + timedelta(days=shift_days)
                    new_stages.append(dataclasses.replace(stage, date=new_date))
                    shifts.append(StageShift(current.numbered_stage_label(stage, en=self._etappe_en), stage.date, new_date))
                else:
                    new_stages.append(stage)
            return shifts, new_stages

        shifts, _ = _shift(trip)
        if not shifts:
            return CommandResult(
                success=False, command="ruhetag",
                confirmation_subject=self._m("antwort.keine_etappen.betreff",
                                             trip_name=trip.name),
                confirmation_body=self._m("antwort.keine_etappen.text"),
                trip_name=trip.name,
            )

        # #2158: Mutation auf dem FRISCH unter der Sperre gelesenen Trip.
        applied: dict = {}

        def _mutate(fresh: Trip) -> Trip:
            fresh_shifts, fresh_stages = _shift(fresh)
            if not fresh_shifts:
                raise _NothingToChange()
            applied["shifts"] = fresh_shifts
            return dataclasses.replace(fresh, stages=fresh_stages)

        try:
            self._speichere(trip, user_id, "ruhetag", _mutate)
        except _SpeicherFehler as e:
            return e.result
        except _NothingToChange:
            return CommandResult(
                success=False, command="ruhetag",
                confirmation_subject=self._m("antwort.keine_etappen.betreff",
                                             trip_name=trip.name),
                confirmation_body=self._m("antwort.keine_etappen.text"),
                trip_name=trip.name,
            )
        shifts = applied["shifts"]
        # AC-7: der Ruhetag IST gespeichert -- ein Fehler beim Nebenschaden
        # (Snapshot loeschen, Befehls-Log) darf die Antwort nicht kippen.
        try:
            self._delete_snapshot(trip.id, user_id)
            self._append_command_log(trip.id, "ruhetag", command_date, user_id)
        except Exception as exc:
            logger.warning(
                "Ruhetag gespeichert, Nebenschaden (Snapshot/Befehls-Log) "  # i18n-log
                "fehlgeschlagen fuer Trip %s: %s", trip.id, exc)  # i18n-log

        lines = [self._m_n("antwort.ruhetag_eingetragen", shift_days), ""]
        lines.append(self._m("antwort.ruhetag.verschoben"))
        for s in shifts:
            lines.append(f"  {s.stage_name}: {self._datum(s.old_date, '%d.%m.%Y')} -> "
                         f"{self._datum(s.new_date, '%d.%m.%Y')}")
        lines.append("")
        lines.append(self._m("antwort.ruhetag.naechster"))

        return CommandResult(
            success=True, command="ruhetag",
            confirmation_subject=self._m("antwort.ruhetag.betreff", trip_name=trip.name),
            confirmation_body="\n".join(lines),
            trip_name=trip.name, shifts=shifts,
        )

    def _trigger_report(
        self, trip: Trip, value: Optional[str], user_id: str,
    ) -> CommandResult:
        """Trigger an immediate morning/evening report."""
        report_type = (value or "morning").lower()
        if report_type not in ("morning", "evening"):
            return CommandResult(
                success=False, command="report",
                confirmation_subject=self._ml("antwort.report.typ_betreff", trip_name=trip.name),
                confirmation_body=self._ml("antwort.report.typ_text", typ=report_type),
                trip_name=trip.name,
            )

        from services.trip_report_scheduler import TripReportSchedulerService
        service = TripReportSchedulerService(user_id=user_id)
        # Issue #1405 S1 (B15): das echte Ergebnis entscheidet ueber Antwort
        # und Erfolg; eine Ausnahme wird zur Fehlermeldung statt zum Absturz.
        try:
            outcome = service.send_test_report_outcome(trip, report_type)
        except Exception as e:  # noqa: BLE001 — Antwort statt Absturz (AC-23)
            logger.error(f"report command failed for trip {trip.id}: {e}")
            outcome = "error"
        subject = self._m("antwort.report_betreff."
                          + ("gesendet" if outcome == "sent" else "nicht_gesendet"))
        return CommandResult(
            success=outcome == "sent", command="report",
            confirmation_subject=f"[{trip.name}] {subject}",
            confirmation_body=self._report_reply_body(outcome, report_type),
            trip_name=trip.name,
        )

    def _report_reply_body(self, outcome: str, report_type: str) -> str:
        """Issue #1405 S1 (AC-22): eigener Klartext je Ergebnis; nur `sent`
        meldet einen Versand."""
        # lokal wegen Zirkel-Import (#3658)
        from output.renderers.briefing_typ import briefing_typ
        bekannt = ("sent", "no_stage", "no_weather", "no_channels", "channels_unreachable",
                   "already_in_progress", "invalid_preset")
        schluessel = outcome if outcome in bekannt else "fehler"
        return self._m(f"antwort.report.{schluessel}",
                       typ=briefing_typ(report_type, "en" if self._en else self._lang))

    def _shift_start(
        self, trip: Trip, value: Optional[str], user_id: str,
    ) -> CommandResult:
        """Shift all stages relative to a new start date."""
        if not value:
            return CommandResult(
                success=False, command="startdatum",
                confirmation_subject=self._ml("antwort.startdatum.fehlt_betreff",
                                              trip_name=trip.name),
                confirmation_body=self._m("antwort.startdatum.fehlt_text"),
                trip_name=trip.name,
            )
        try:
            new_start = date.fromisoformat(value)
        except ValueError:
            return CommandResult(
                success=False, command="startdatum",
                confirmation_subject=self._ml("antwort.startdatum.ungueltig_betreff",
                                              trip_name=trip.name),
                confirmation_body=self._m("antwort.startdatum.ungueltig_text", wert=value),
                trip_name=trip.name,
            )

        applied: dict = {}

        def _mutate(fresh: Trip) -> Trip:
            old = fresh.stages[0].date
            delta = new_start - old
            shifts_: list[StageShift] = []
            new_stages = []
            for stage in fresh.stages:
                new_date = stage.date + delta
                new_stages.append(dataclasses.replace(stage, date=new_date))
                shifts_.append(StageShift(fresh.numbered_stage_label(stage, en=self._etappe_en), stage.date, new_date))
            applied["old_start"] = old
            applied["shifts"] = shifts_
            return dataclasses.replace(fresh, stages=new_stages)

        try:
            self._speichere(trip, user_id, "startdatum", _mutate)
        except _SpeicherFehler as e:
            return e.result
        old_start, shifts = applied["old_start"], applied["shifts"]
        self._delete_snapshot(trip.id, user_id)

        lines = [self._m("antwort.startdatum.verschoben",
                         alt=self._datum(old_start, "%d.%m.%Y"),
                         neu=self._datum(new_start, "%d.%m.%Y")), ""]
        lines.append(self._m("antwort.startdatum.neue_daten"))
        for s in shifts:
            lines.append(f"  {s.stage_name}: {self._datum(s.new_date, '%d.%m.%Y')}")

        return CommandResult(
            success=True, command="startdatum",
            confirmation_subject=f"[{trip.name}] " + self._m("antwort.startdatum.betreff"),
            confirmation_body="\n".join(lines),
            trip_name=trip.name, shifts=shifts,
        )

    def _show_status(self, trip: Trip, now_utc: datetime) -> CommandResult:
        """Listet heute und kommende Etappen (vergangene werden gefiltert).

        Issue #1727 S5a (ADR-0044): "heute" ist der ORTStag DIESER Tour. Vorher
        stand hier `date.today()` -- das Datum der Prozess-Zeitzone, auf dem
        Server `Etc/UTC`. In Neuseeland blieb die lokal abgeschlossene Etappe
        dadurch bis zu zwoelf Stunden am Tag stehen, an der US-Westkueste fiel
        die heutige bis zu sieben Stunden am Tag durch den Filter.

        Args:
            trip: die Tour, deren Etappen gelistet werden.
            now_utc: Zeitpunkt der Abfrage (`msg.received_at`). Pflichtparameter
                -- ein Default auf die Systemuhr wuerde genau die Umgebungsuhr
                wieder einfuehren, die ADR-0051 Regel 3 verbietet.
        """
        today = trip_local_today(trip, now_utc)
        lines = [f"Status: {trip.name}", ""]
        strich = "-" if self._en else "–"  # #2417 AC-30: GSM-7 auf Kurzform-Kanaelen
        for stage in trip.stages:
            if stage.date >= today:
                lines.append(f"  {self._datum(stage.date, '%d.%m.%Y')} {strich} "
                             f"{trip.numbered_stage_label(stage, en=self._etappe_en)}")
        return CommandResult(
            success=True, command="status",
            confirmation_subject=f"[{trip.name}] Status",
            confirmation_body="\n".join(lines),
            trip_name=trip.name,
        )

    def _show_help(self, *, seite: Optional[str] = None,
                   channel: Optional[str] = None) -> CommandResult:
        """Listet alle verfügbaren Befehle mit Syntax (Issue #731: abruf-zentriert).

        Issue #2134: beide Blöcke sind ABGELEITET — die Steuerbefehle aus
        ``_COMMAND_SPECS``, die Wetter-Größen aus ``get_all_metrics()``. Eine
        neue Katalog-Größe erscheint damit ohne Codeänderung hier; eine
        ``selectable=False``-Größe (``confidence``, #710) kann gar nicht
        erscheinen. Kanalunabhängig identisch — auch per E-Mail (PO-Vorgabe 2).
        #2417 AC-8: auf Kurzform-Kanaelen die englische HELP-Kurzform.
        """
        return self._show_help_for_kind("route", seite=seite, channel=channel)

    def _show_columns_info(self) -> CommandResult:
        """Antwort auf den Aktionen-Bubble-Button "📊 Spalten" (Issue #1001 F002).

        Spalten-Konfiguration hat keinen Inline-Telegram-Bearbeitungsflow
        (Spec Known Limitations) — ein informativer Hinweis statt eines
        stillen, unsichtbaren Nichts-Tuns.

        ``success=True`` ist hier konstant und bewusst nicht vom Ausgang der
        Host-Auflösung abhängig: liefert ``resolve_public_host`` ``None``
        (GZ_PUBLIC_HOST nicht konfiguriert, fail-closed, #2272), ändert das
        allein den Text, nie ob das Kommando verarbeitet wurde. Geführt als
        Ausnahme in ``INTENTIONAL_CONSTANT_SUCCESS``
        (``tests/test_success_status_guard.py``).
        """
        from app.config import Settings, resolve_public_host

        host = resolve_public_host(Settings())
        return CommandResult(
            success=True, command="columns",
            confirmation_subject=self._ml("antwort.spalten.betreff"),
            confirmation_body=(self._ml("antwort.spalten.text_host", host=host) if host
                               else self._ml("antwort.spalten.text")),
        )

    def _apply_pause(
        self, trip: Trip, value: Optional[str], user_id: str,
    ) -> CommandResult:
        """Pause reports until paused_until (via RMW)."""
        if not value:
            return CommandResult(
                success=False, command="pause",
                confirmation_subject=self._m("antwort.pause.fehlt_betreff", trip_name=trip.name),
                confirmation_body=self._m("antwort.pause.fehlt_text"),
                trip_name=trip.name,
            )
        if not trip.report_config:
            return self._kein_zeitplan(trip, "pause")
        m = _PAUSE_DURATION_RE.match(value.strip())
        if not m:
            return CommandResult(
                success=False, command="pause",
                confirmation_subject=self._ml("antwort.pause.ungueltig_betreff",
                                              trip_name=trip.name),
                confirmation_body=self._ml("antwort.pause.ungueltig_text", wert=value),
                trip_name=trip.name,
            )
        n = int(m.group(1))
        if n <= 0:
            return CommandResult(
                success=False, command="pause",
                confirmation_subject=self._ml("antwort.pause.null_betreff", trip_name=trip.name),
                confirmation_body=self._ml("antwort.pause.null_text"),
                trip_name=trip.name,
            )
        unit = m.group(2) or "d"
        if unit == "h":
            delta = timedelta(hours=n)
        else:
            delta = timedelta(days=n)
        paused_until = datetime.now(timezone.utc) + delta
        try:
            self._speichere(
                trip, user_id, "pause",
                lambda fresh: self._mit_report_config(fresh, paused_until=paused_until),
            )
        except _SpeicherFehler as e:
            return e.result
        return CommandResult(
            success=True, command="pause",
            confirmation_subject=self._m("antwort.pause.betreff", trip_name=trip.name),
            confirmation_body=self._m(
                "antwort.pause.text", trip_name=trip.name,
                bis=self._datum(paused_until, "%d.%m.%Y") + paused_until.strftime(" %H:%M")),
            trip_name=trip.name,
        )

    def _apply_skip(self, trip: Trip, user_id: str) -> CommandResult:
        """Skip the next scheduled send (one-shot, idempotent)."""
        if not trip.report_config:
            return self._kein_zeitplan(trip, "skip")
        try:
            self._speichere(
                trip, user_id, "skip",
                lambda fresh: self._mit_report_config(fresh, skip_next=True),
            )
        except _SpeicherFehler as e:
            return e.result
        return CommandResult(
            success=True, command="skip",
            confirmation_subject=self._m("antwort.skip.betreff", trip_name=trip.name),
            confirmation_body=self._m("antwort.skip.text", trip_name=trip.name),
            trip_name=trip.name,
        )

    def _kein_zeitplan(self, trip: Trip, command: str) -> CommandResult:
        return CommandResult(
            success=False, command=command,
            confirmation_subject=self._ml("antwort.kein_zeitplan.betreff", trip_name=trip.name),
            confirmation_body=self._ml("antwort.kein_zeitplan.text"),
            trip_name=trip.name,
        )

    def _show_config(self, trip: Trip) -> CommandResult:
        """Return a link to trip settings — read-only, no save_trip.

        ``success=True`` ist hier konstant und bewusst nicht vom Ausgang der
        Host-Auflösung abhängig: liefert ``resolve_public_url`` ``None``
        (GZ_PUBLIC_HOST nicht konfiguriert, fail-closed, #2272), entfällt nur
        die Link-Zeile, nie der Erfolg des Kommandos. Geführt als Ausnahme in
        ``INTENTIONAL_CONSTANT_SUCCESS``
        (``tests/test_success_status_guard.py``).
        """
        from app.config import Settings, resolve_public_url

        url = resolve_public_url(Settings(), f"/trips/{trip.id}")
        link_line = f"{url}\n" if url else ""
        return CommandResult(
            success=True, command="config",
            confirmation_subject=self._ml("antwort.config.betreff", trip_name=trip.name),
            confirmation_body=self._ml("antwort.config.text", trip_name=trip.name,
                                       link=link_line),
            trip_name=trip.name,
        )

    def _show_now(self, trip: Trip, now_utc: datetime, user_id: str) -> CommandResult:
        """Fetch radar nowcast for today's stage position.

        Issue #1727 S5a (ADR-0044): der Standort haengt am ORTStag der Tour.
        #1402 hatte hier nur die Uhrzeit des Onset-Textes ortsrichtig gemacht --
        die Etappen-, und damit die Standortwahl, blieb am Servertag haengen.

        Args:
            trip: die Tour, deren heutiger Wegpunkt den Nowcast bestimmt.
            now_utc: Zeitpunkt der Abfrage (`msg.received_at`). Pflichtparameter
                aus demselben Grund wie in :meth:`_show_status`.
            user_id: echte Nutzerkennung (`msg.user_id`, Issue #2387).
                Pflichtparameter ohne Default -- der Nowcast-Verbrauch des
                `/jetzt`-Kommandos gehoert in den Budget-Topf DIESES
                Nutzers (ADR-0003/ADR-0075), nicht in einen geratenen.
        """
        from services.radar_service import RadarNowcastService
        today = trip_local_today(trip, now_utc)
        stage = trip.get_stage_for_date(today)
        if not stage or not stage.waypoints:
            return CommandResult(
                success=False, command="now",
                confirmation_subject=self._m("antwort.kein_standort.betreff",
                                             trip_name=trip.name),
                confirmation_body=self._m("antwort.kein_standort.text"),
                trip_name=trip.name,
            )
        # Issue #2052: gemessen wird am AUFENTHALTSORT, nicht am Etappenstart.
        # Zielzeitpunkt ist bewusst `now_utc` selbst -- anders als Alarm-/
        # Briefing-Pfad (#2017), die zur Fenstermitte einer VORWARNUNG messen.
        # /jetzt ist eine Sofortabfrage nach dem Ort, an dem der Nutzer STEHT.
        from services.trip_segments import position_at_time, resolve_current_segment

        resolved = resolve_current_segment(trip, now_utc, today)
        if resolved is not None:
            active, segment_date = resolved
            try:
                pos = position_at_time(trip, active, segment_date, now_utc, user_id=user_id)
            except Exception as e:
                logger.error(
                    "Jetzt-Befehl: Positionsbestimmung fuer Trip %s "  # i18n-log
                    "fehlgeschlagen (%s) -- falle zurueck auf den ersten "
                    "Wegpunkt der Etappe.",
                    trip.id, e,
                )
                pos = stage.waypoints[0]
        else:
            # Vorrangkette liefert None: der Etappentag ist abgelaufen (typ.
            # nach 23:00 Ortszeit). Der Wanderer ist dann am Tagesziel, nicht
            # am Etappenstart -- letzterer waere die volle Etappenlaenge daneben.
            pos = stage.waypoints[-1]

        # #1991: `elevation_m` geht roh in den Cache-Schluessel -- 1000 vs.
        # 1000.0 sind sonst zwei Eintraege fuer denselben Punkt. Die
        # Normalisierung wohnt deshalb hier an der Aufrufstelle.
        elevation_m = (
            int(round(pos.elevation_m)) if pos.elevation_m is not None else None
        )
        svc = RadarNowcastService()
        # Issue #1329 C2: /jetzt ist eine Nutzeraktion -- explizit
        # user_briefing (Default, nie gedrosselt), zur Dokumentation der Absicht.
        try:
            result = svc.get_nowcast(
                pos.lat, pos.lon, elevation_m=elevation_m, priority="user_briefing",
                user_id=user_id,
            )
        except Exception as e:
            # #1405 S4a (AC-12): Ausfall der Quelle -> Antwort statt Schweigen.
            logger.warning(
                "Jetzt-Befehl: Nowcast fuer Trip %s fehlgeschlagen (%s)", trip.id, e)  # i18n-log
            return self._nowcast_ausfall(trip, "now")
        # Issue #1402: ohne tz faellt format_now_text() auf das argumentlose
        # .astimezone() zurueck -- deutet die Onset-Zeit in der PROZESS-
        # Zeitzone des Servers statt der Ortszeit des Wegpunkts.
        from utils.timezone import tz_for_coords

        body = svc.format_now_text(
            result, tz=tz_for_coords(pos.lat, pos.lon), englisch=self._etappe_en,
        )
        # #1405 S4a (AC-12 Ergaenzung): "Regen-Kurzfristpruefung aktuell nicht
        # moeglich" (data_unavailable) ist KEIN Erfolg -- derselbe Befund waehlt
        # in format_now_text den Text und hier den Status.
        return CommandResult(
            success=not getattr(result, "data_unavailable", False), command="now",
            confirmation_subject=f"[{trip.name}] Nowcast",
            confirmation_body=body,
            trip_name=trip.name,
            reply_markup={"inline_keyboard": [[{"text": self._ml("knopf.aktualisieren"),
                                                "callback_data": "now"}]]},
        )

    def _nowcast_text(self) -> str:
        """#1405 S4a: ehrliche Antwort, wenn der Nowcast nichts geliefert hat."""
        return self._m("antwort.nowcast.fehlt")

    def _nowcast_ausfall(self, trip: Trip, command: str) -> CommandResult:
        """#1405 S4a: Fehlerantwort fuer ``jetzt``/``strecke`` bei Quellenausfall."""
        return CommandResult(
            success=False, command=command,
            confirmation_subject=f"[{trip.name}] Nowcast",
            confirmation_body=self._nowcast_text(),
            trip_name=trip.name,
        )

    def _show_strecke(
        self, trip: Trip, value: Optional[str], now_utc: datetime,
        user_id: str, channel: str,
    ) -> CommandResult:
        """Regen-Ereignisflaechen entlang der Reststrecke (Issue #2051 S4).

        Drei ehrliche Sonderfaelle VOR jedem Nowcast-Aufruf (E6): keine
        aktive Etappe (wortgleich zu `_show_now`, AC-18), unvermessene
        Kilometrierung (AC-17), ungueltiges km-Argument (AC-15/16). Der
        erste Abfragepunkt faehrt `priority="user_briefing"` (nie
        gedrosselt), die Folgepunkte `priority="polling"` und fallen
        fail-soft aus (E1). Jede Antwort MIT Messung traegt zusaetzlich die
        tatsaechlich geprueften km-Grenzen (E7).
        """
        from services.radar_service import RadarNowcastService
        from services.rain_extent import derive_rain_zones
        from services.track_resolution import backfill_stage_distances
        from services.trip_alert import _zonen_messwert
        from services.trip_segments import (
            points_along_remaining_route, points_from_km, resolve_current_segment,
        )
        from utils.timezone import tz_for_coords

        today = trip_local_today(trip, now_utc)
        try:
            trip = backfill_stage_distances(trip, user_id, today, persist=True)
        except Exception as e:
            # #1405 S4a (AC-14): Streckenlaengen nachtragen scheitert -> Antwort.
            logger.warning(
                "Strecke-Kommando: Streckenlaengen fuer Trip %s nicht "  # i18n-log
                "nachtragbar (%s)", trip.id, e)
            return self._nowcast_ausfall(trip, "strecke")
        resolved = resolve_current_segment(trip, now_utc, today)
        if resolved is None:
            return CommandResult(  # AC-18: wortgleich zu _show_now
                success=False, command="strecke",
                confirmation_subject=self._m("antwort.kein_standort.betreff",
                                             trip_name=trip.name),
                confirmation_body=self._m("antwort.kein_standort.text"),
                trip_name=trip.name,
            )
        active, segment_date = resolved

        if not active.distance_measured:
            # AC-17: geprueft VOR jedem Nowcast-Aufruf -- kein Budget wird
            # fuer eine Antwort verbraucht, die ohnehin nicht kommen kann.
            body = self._m("strecke.km_fehlt" if value is None else "strecke.km_fehlt_wert")
            return CommandResult(
                success=False, command="strecke",
                confirmation_subject=self._m("strecke.km_fehlt_betreff", trip_name=trip.name),
                confirmation_body=body,
                trip_name=trip.name,
            )

        if value is not None:
            # E5: Bereich [start_point-km, end_point-km] des aktiven
            # Segments, oberer Rand eingeschlossen (AC-14). Ungueltige
            # Eingaben werden abgelehnt, nicht geklemmt (AC-15/16).
            seg_start_km = active.start_point.distance_from_start_km
            seg_end_km = active.end_point.distance_from_start_km
            try:
                start_km = float(value)
            except ValueError:
                start_km = None
            if start_km is None or not (seg_start_km <= start_km <= seg_end_km):
                return CommandResult(
                    success=False, command="strecke",
                    confirmation_subject=self._m("strecke.ungueltig_betreff",
                                                 trip_name=trip.name),
                    confirmation_body=self._m("strecke.ungueltig_text",
                                              von=int(round(seg_start_km)),
                                              bis=int(round(seg_end_km))),
                    trip_name=trip.name,
                )
            points = points_from_km(trip, active, segment_date, start_km)
        else:
            points = points_along_remaining_route(
                trip, active, segment_date, now_utc, user_id=user_id,
            )

        # E1: erster Punkt user_briefing (nie gedrosselt), Folgepunkte
        # polling + fail-soft (Muster trip_alert.py:1748-1770).
        svc = RadarNowcastService()
        ergebnisse: list = []
        for i, p in enumerate(points):
            prio = "user_briefing" if i == 0 else "polling"
            elevation_m = (
                int(round(p.elevation_m)) if p.elevation_m is not None else None
            )
            try:
                result = svc.get_nowcast(
                    p.lat, p.lon, elevation_m=elevation_m, priority=prio,
                    user_id=user_id,
                )
            except Exception as e:
                logger.warning(
                    "Strecke-Kommando: Nowcast fuer Punkt %d (km %.1f) des "  # i18n-log
                    "Trips %s fehlgeschlagen (%s) -- der Punkt faellt aus "
                    "der Ausdehnung heraus, das Kommando laeuft weiter.",
                    i, p.distance_from_start_km, trip.id, e,
                )
                ergebnisse.append(None)
                continue
            ergebnisse.append(_zonen_messwert(result))

        spanne = _geprueft_spanne(points, ergebnisse)
        geprueft_zeile = (
            self._m("strecke.geprueft", von=int(round(spanne[0])), bis=int(round(spanne[1])))
            if spanne is not None else ""
        )

        # E1: fallen ALLE Folgepunkte aus, obwohl mehr als einer geplant
        # war, gibt es keine km-Zonen-Angabe (AC-7) -- genau 1 geplanter
        # Punkt ist dagegen der volle Messumfang, kein Ausfall (AC-6).
        # #1405 S4a (AC-13): lieferte KEIN Punkt (auch der Startpunkt nicht)
        # einen Wert, ist "Kein Regen" eine erfundene Entwarnung -- Text UND
        # `success` haengen am selben Befund (`keine_daten`, ein Return).
        keine_daten = all(e is None for e in ergebnisse)
        folgepunkte = ergebnisse[1:]
        if keine_daten:
            body = self._nowcast_text()
        elif len(points) > 1 and folgepunkte and all(e is None for e in folgepunkte):
            body = self._m("strecke.nur_start")
            if geprueft_zeile:
                body = f"{body} {geprueft_zeile}"
        else:
            zonen = tuple(derive_rain_zones(points, ergebnisse))
            if not zonen:
                body = self._m("strecke.kein_regen")
            else:
                tz = tz_for_coords(points[0].lat, points[0].lon)
                body = (
                    _fmt_strecke_email(zonen, tz, now_utc, en=self._etappe_en)
                    if channel == "email"
                    else _fmt_strecke_telegram(zonen, tz, now_utc, en=self._etappe_en)
                )
            if geprueft_zeile:
                trenner = "\n" if zonen else " "
                body = f"{body}{trenner}{geprueft_zeile}"
        return CommandResult(
            success=not keine_daten, command="strecke",
            confirmation_subject=self._ml("strecke.betreff", trip_name=trip.name),
            confirmation_body=body,
            trip_name=trip.name,
        )

    def _cancel_trip(self, trip: Trip, user_id: str) -> CommandResult:
        """Disable report scheduling for the trip."""
        try:
            if trip.report_config:
                self._speichere(
                    trip, user_id, "abbruch",
                    lambda fresh: self._mit_report_config(fresh, enabled=False),
                )
        except _SpeicherFehler as e:
            return e.result

        return CommandResult(
            success=True, command="abbruch",
            confirmation_subject=self._m("antwort.trip_beendet.betreff", trip_name=trip.name),
            confirmation_body=self._m("antwort.trip_beendet.text", trip_name=trip.name),
            trip_name=trip.name,
        )

    def _resume_trip(self, trip: Trip, user_id: str) -> CommandResult:
        """Reaktiviert den Report-Versand für den Trip (enabled=True via RMW)."""
        try:
            if trip.report_config:
                self._speichere(
                    trip, user_id, "weiter",
                    lambda fresh: self._mit_report_config(fresh, enabled=True),
                )
        except _SpeicherFehler as e:
            return e.result

        return CommandResult(
            success=True, command="weiter",
            confirmation_subject=self._m("antwort.weiter.betreff", trip_name=trip.name),
            confirmation_body=self._m("antwort.weiter.text", trip_name=trip.name),
            trip_name=trip.name,
        )

    # -----------------------------------------------------------------------
    # Helpers
    # -----------------------------------------------------------------------

    @staticmethod
    def _mit_report_config(fresh: Trip, **felder) -> Trip:
        """Wendet nur die gewollten report_config-Felder auf den FRISCHEN Trip an."""
        if fresh.report_config is None:
            return fresh
        return dataclasses.replace(
            fresh, report_config=dataclasses.replace(fresh.report_config, **felder),
        )

    def _speichere(
        self, trip: Trip, user_id: str, command: str, mutate,
    ) -> None:
        """#2158: Mutation gesperrt auf frischem Stand (``update_trip``).

        Rueckkehr = gespeichert. Sonst ``_SpeicherFehler`` mit der Fehlerantwort
        (#1405 S4a): Sperr-Fristablauf -> "bitte erneut senden" (nie still
        verwerfen), beschaedigte/fehlende Datei -> definierter Fehler. Nie
        ungesperrter Rueckfall.
        """
        try:
            update_trip(user_id, trip.id, mutate)
        except LockTimeout:
            logger.warning("Kommando %s: Sperre fuer Trip %s nicht erhalten", command, trip.id)  # i18n-log
            raise _SpeicherFehler(CommandResult(
                success=False, command=command,
                confirmation_subject=self._m("antwort.gesperrt.betreff", trip_name=trip.name),
                confirmation_body=self._m("antwort.gesperrt.text"),
                trip_name=trip.name,
            ))
        except LoaderError as e:
            logger.error("Kommando %s: Trip %s nicht speicherbar: %s", command, trip.id, e)  # i18n-log
            raise _SpeicherFehler(CommandResult(
                success=False, command=command,
                confirmation_subject=self._m("antwort.nicht_gespeichert.betreff",
                                             trip_name=trip.name),
                confirmation_body=self._m("antwort.nicht_gespeichert.text"),
                trip_name=trip.name,
            ))

    def _delete_snapshot(self, trip_id: str, user_id: str) -> None:
        """Delete cached weather snapshot after date changes."""
        snapshot_path = get_snapshots_dir(user_id) / f"{trip_id}.json"
        try:
            if snapshot_path.exists():
                snapshot_path.unlink()
                logger.info(f"Snapshot deleted: {snapshot_path}")
        except OSError as e:
            logger.error(f"Failed to delete snapshot {snapshot_path}: {e}")

    def _get_command_log_path(self, user_id: str) -> Path:
        """Get path to command_log.json."""
        return get_data_dir(user_id) / "command_log.json"

    def _load_command_log(self, user_id: str) -> list[dict]:
        """Load command log entries."""
        path = self._get_command_log_path(user_id)
        if not path.exists():
            return []
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return []

    def _append_command_log(
        self, trip_id: str, command: str, command_date: date,
        user_id: str,
    ) -> None:
        """Append entry to command log for idempotency tracking."""
        entries = self._load_command_log(user_id)
        entries.append({
            "trip_id": trip_id,
            "command": command,
            "date": command_date.isoformat(),
            "applied_at": datetime.now(tz=timezone.utc).isoformat(),
        })
        path = self._get_command_log_path(user_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(entries, f, indent=2, ensure_ascii=False)

    def _is_already_applied(
        self, trip_id: str, command: str, command_date: date,
        user_id: str,
    ) -> bool:
        """Check if command was already applied today (idempotency)."""
        for entry in self._load_command_log(user_id):
            if (
                entry.get("trip_id") == trip_id
                and entry.get("command") == command
                and entry.get("date") == command_date.isoformat()
            ):
                return True
        return False


# ---------------------------------------------------------------------------
# /strecke: Streckenspanne + Renderer (Issue #2051 S4, E3/E7)
# ---------------------------------------------------------------------------

def _geprueft_spanne(
    punkte: list, ergebnisse: list,
) -> Optional[tuple[float, float]]:
    """km-Spanne der ERFOLGREICH abgefragten Punkte (nicht der geplanten,
    Issue #2051 S4, E7). None, wenn kein einziger Punkt ein Ergebnis lieferte
    (defensiv -- bei priority=user_briefing fuer den ersten Punkt in der
    Praxis nicht erreichbar, s. E1)."""
    kms = [
        p.distance_from_start_km
        for p, e in zip(punkte, ergebnisse) if e is not None
    ]
    if not kms:
        return None
    return (min(kms), max(kms))


def _strecke_zeitspanne(z, tz, now_utc: datetime) -> tuple[str, str]:
    """Beginn/Ende einer Zone als HH:MM (Issue #2063): exakter Frame-Zeitpunkt
    der Zone (`onset_at`/`event_end_at`), sonst `now_utc + Minuten`."""
    from services.radar_service import nowcast_moment

    beginn = local_fmt(
        nowcast_moment(getattr(z, "onset_at", None), now_utc, z.onset_minutes), tz,
    )
    ende = (
        local_fmt(nowcast_moment(
            getattr(z, "event_end_at", None), now_utc, z.event_end_minutes,
        ), tz)
        if z.event_end_minutes is not None else "?"
    )
    return beginn, ende


def _fmt_strecke_email(zonen: tuple, tz, now_utc: datetime, en: bool = False) -> str:
    """Tabellarische Zeile je Zone: km-Spanne, Zeitspanne, Intensitaet,
    Quelle (Issue #2051 S4, E3). `now_utc` ist der Abrufzeitpunkt, gegen den
    die relativen `onset_minutes`/`event_end_minutes` in absolute HH:MM
    umgerechnet werden -- IMMER derselbe Wert, den `_show_strecke` fuer die
    Nowcast-Abrufe verwendet hat, NIE `datetime.now()` (AC-23).

    Quelle wird als Klartext ausgegeben (`RadarNowcastService.source_label()`,
    Muster `trip_alert.py:2210/2316`) -- die rohe Quelle (`"radar"`, `"INCA"`)
    ist ein interner Schluessel, kein Nutzertext (team-lead-Entscheidung: die
    Klartext-Uebersetzung ist Teil von E2, keine Testanpassung darf sie
    umgehen)."""
    from services.radar_service import _INTENSITY_EN, RadarNowcastService

    svc = RadarNowcastService()
    zeilen = []
    for z in zonen:
        beginn, ende = _strecke_zeitspanne(z, tz, now_utc)  # Issue #2063
        zeilen.append(
            f"km {int(round(z.km_from))}-{int(round(z.km_to))}: "
            f"{beginn}-{ende}, "
            f"{_INTENSITY_EN.get(z.intensity_label, z.intensity_label) if en else z.intensity_label}, "
            f"{svc.source_label(z.source)}"
        )
    return "\n".join(zeilen)


def _fmt_strecke_telegram(zonen: tuple, tz, now_utc: datetime, en: bool = False) -> str:
    """Verdichtete Fassung: eine Zeile je Zone, km-Spanne, Zeitspanne,
    Intensitaet -- ohne Quelle-Spalte (Platzgrund, Issue #2051 S4). Derselbe
    Zeitanker-Vertrag wie `_fmt_strecke_email` (AC-23). ``en``: #2417,
    Intensitaet englisch (Kurzform-Kanaele)."""
    from services.radar_service import _INTENSITY_EN

    zeilen = []
    for z in zonen:
        beginn, ende = _strecke_zeitspanne(z, tz, now_utc)  # Issue #2063
        zeilen.append(
            f"km {int(round(z.km_from))}-{int(round(z.km_to))}: "
            f"{beginn}-{ende}, "
            f"{_INTENSITY_EN.get(z.intensity_label, z.intensity_label) if en else z.intensity_label}"
        )
    return "\n".join(zeilen)
