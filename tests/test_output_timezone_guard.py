"""Wächter — kein Ausgabepfad formatiert Uhrzeiten je wieder ohne Zeitzone.

Issue #1402: Uhrzeiten erschienen beim Nutzer wiederholt in Weltzeit statt
Ortszeit (7 belegte Vorfälle in vier Wochen). Mechanisch zuverlässig
erkennbare Bugklassen tragen die meisten Fälle:

1. ``irgendwas.astimezone(...)`` DIREKT auf einem Zeitstempel, statt über den
   EINEN zentralen Naiv-Guard (``utils.timezone.local_dt``/``local_hour``/
   ``local_fmt``/``local_stamp``) zu gehen. Ein naiver Zeitstempel ist per
   Hausnorm (#1345) UTC — ``.astimezone()`` deutet ihn aber als Prozess-
   Lokalzeit. Auf dem UTC-Server zufällig richtig, überall sonst falsch
   (genau die Falle aus diesem Issue).
2. Ein Parameter/Klassenattribut namens ``tz``/``_tz``/``alert_tz``, dessen
   Default wortlos auf eine fest verdrahtete Zone zurückfällt
   (``= ZoneInfo("UTC")`` oder ``= None``) statt den Aufrufer zu zwingen,
   eine echte Zone zu liefern.
3. Dieselbe stille Rückfall-Semantik MITTEN im Funktionskörper statt am
   Parameter-Default — vier Ausdrucksformen: ``tz or ZoneInfo("UTC")``
   (``BoolOp``), ``getattr(self, "_tz", ZoneInfo("UTC"))`` (3-Arg-``getattr``),
   ``if tz is None: tz = ZoneInfo("UTC")`` (``If``-Wächter) und
   ``tz if tz is not None else ZoneInfo("UTC")`` (Ternary/``IfExp``). Erkennt
   auch einen hartkodierten Rückfall auf eine ANDERE feste Zone als UTC
   (z. B. ``ZoneInfo("Europe/Vienna")``) — dieselbe Bugklasse, nur mit
   geratener statt fehlender Zone.

Entscheidungs-Schicht (#1723, erweitert mit #2015) — drei weitere Muster:

- **Muster A — Umgebungsuhr** (``ambient_clock``): ``date.today()`` /
  ``datetime.now()`` ohne Zone, seit #2015 auch als REFERENZ
  ``default_factory=datetime.now`` (Aufruf erst beim Anlegen, C4-65).
- **Muster B — festes Nicht-UTC-Zonen-Literal** (``hardcoded_non_utc_zone``):
  ``ZoneInfo("Europe/Vienna")``, seit #2015 auch als String-Konstante im
  IANA-Muster (``ZONE = "Europe/Vienna"``, C4-34); Docstrings ausgenommen.
- **Muster 3 — Kalenderfeld eines UTC-Zeitstempels**
  (``utc_calendar_field``, #2015 Block A): ``.date()`` (ohne Argumente) bzw.
  ``.hour`` auf einem Ausdruck, der NACHWEISLICH UTC-gezont ist —
  ``datetime.now(<utc>)``, ``.utcnow()``, ``fromtimestamp(x, <utc>)``,
  ``.astimezone(<utc>)``, ``.replace(tzinfo=<utc>)``, ``to_utc(...)``,
  ± ``timedelta`` davon, Namen/Attribute mit Suffix ``_utc``/Praefix
  ``utc_`` und Namen, die im selben Funktionsraum vorher aus so einem
  Ausdruck zugewiesen wurden. Der UTC-Kalendertag ist ausserhalb UTC+0 an
  jedem Tagesrand ein anderer als der Ortstag — genau #1697
  (``start_time.date() > today_utc``) und #1470 (UTC-Empfangszeit als
  Kalendertag). ``local_dt(x, tz).date()`` und ``datetime.now(tz).date()``
  mit Ortszone sind KEIN Fund.

Scanflaeche ist seit #2015 ganz ``src/**`` + ``api/**``; einzige Ausnahme
ist der zentrale Aufloeser ``src/utils/timezone.py`` (``_SCAN_EXEMPT_FILES``).

Vorbild für Form + Ratsche: ``tests/test_egress_inventory_drift.py``
(Inventar-Drift Python↔Go), ``tests/unit/test_compare_catalog_derives_
from_central_catalog.py`` (``AGGREGATION_CHECK_EXEMPTIONS`` — Ausnahmeliste
darf nur schrumpfen).

KNOWN_VIOLATIONS unten ist die Restliste des Bestandsaufnahme-Katalogs aus
#1402. Die Verankerung dieser Bugklasse selbst kam mit Scheibe A (dieser
Test + `day_window.py`/`trip_report.py`/`trip_report_scheduler.py:1648` +
die zwei entdoppelten Auflöser). Scheibe C hat seither alle Signaturen mit
KLEINER, beherrschbarer Aufrufer-Fläche auf Pflichtparameter umgestellt
(inkl. `trip_report_scheduler.py`s Gewitter-Vorhersage-Kette; zwei dabei
gefundene Parameter erwiesen sich als vollständig ungenutzt und wurden
ersatzlos entfernt statt Pflicht), plus einen dritten und vierten doppelten
Auflöser entdoppelt (`send_multi_location_radar_alert`/`send_multi_location_
official_alert`/`compact_summary._location_tz` → `resolve_location_tz()`/
`location_tz()`). Scheibe D (restliche Einzel-Ausgabestellen ohne
Signatur-Bezug) ist vollständig abgearbeitet. Jeder NEUE, unlistete Fund
lässt den Test rot werden — jeder behobene Fund MUSS aus der Liste entfernt
werden (sonst meldet der Shrink-Test ihn als "veraltet"). Die Liste kann
dadurch nur kleiner werden, nie wachsen.

Vier Arten der verbleibenden Einträge (s. Kommentar-Blöcke in
KNOWN_VIOLATIONS). Seit #1727 S5g trägt JEDER Wert seine Art als
maschinell geprüftes Präfix — `_kategorie_verstoesse()` unten erzwingt eine
der Kategorien plus eine Mindestbegründung, damit "dauerhaft so
gewollt" und "noch nicht behoben" nicht länger gleich aussehen:
- **DAUERHAFT**: `tz=None` ist hier ein legitimer Domänen-Zustand (z. B.
  "Compare-Ort ohne Zeitzone"), kein vergessener Aufruf — bleibt bewusst
  Optional, keine Scheibe soll das je schließen.
- **BEWUSST-UTC(#1345)**: die Umrechnung geht absichtlich nach Weltzeit —
  Zählwerke (Kontingent-Tag) und Naiv-Guards, nie eine Nutzeranzeige. Der
  Scanner unterscheidet das strukturell nicht, deshalb gelistet.
- **AUFRUFSEITE(#1402) (PO-Entscheidung #1402)**: für Funktionen mit
  GROSSER Test-Aufrufer-Fläche (>3 Dateien, teils >40) wird NICHT die
  Signatur umgebaut (Regressionsrisiko in der Golden-/Formatter-Suite ohne
  Sicherheitsgewinn — beide echten Produktiv-Aufrufer übergaben `tz` immer
  schon). Stattdessen erzwingt `test_production_callsites_pass_tz_
  explicitly()` unten, dass jeder Aufruf dieser Funktionen AUS PRODUKTIV-
  CODE (`src/`, `api/` — nicht `tests/`) `tz` explizit übergibt. Zählen NICHT
  mehr als offene Schuld — der Wächter sitzt nur an einer anderen Stelle
  (Aufrufer statt Signatur). Der Bau dieses Wächters deckte sofort 3 echte
  Produktionsbugs auf (comparison.py, compare_html.py, trip_command_
  processor.py "/jetzt") — alle gefixt.
- **OFFEN(#NNNN)** (seit #2015): ein ECHTER, noch nicht behobener Fund,
  dessen Behebung das genannte Folge-Issue traegt. Kein Freibrief: der
  Eintrag verschwindet mit dem Fix (Schrumpf-Ratsche), und die Issue-Nummer
  macht die offene Schuld zitierbar.

Restliche bekannte Scanner-Lücke (Scope, keine Ausnahme): eine mehrstufige
Koordinaten-Herleitung mit hartkodiertem UTC-Letztfallback (z. B.
``tz_for_coords(...) if lat is not None else ZoneInfo("UTC")`` als
``IfExp`` mit einem ANDEREN Ausdruck als ``body``, nicht der ``tz``-Variable
selbst) ist mit dieser rein strukturellen Prüfung nicht von einer
legitimen, bewusst mehrstufigen Herleitung zu unterscheiden — wo das
tatsächlich der doppelte Auflöser war, wurde es von Hand gefunden und
entdoppelt (`resolve_location_tz`), nicht über den Scanner erzwungen.

Grenzen von Muster 3 (#2015, bewusst nicht erfasst): die Assign-Verfolgung
kennt nur ``x = …``/``x: T = …``/``self.x = …`` im SELBEN Funktionsraum in
Zeilenreihenfolge. Nicht verfolgt werden ``IfExp``-Werte
(``a if c else b``), Walrus (``:=``), Tupel-Ziele (``a, b = …``), Werte aus
umschliessenden Funktionen (Closure) und Modulkonstanten. ``.replace(...)``
ohne ``tzinfo=<utc>`` bricht die Kette (Ergebnis gilt nicht mehr als UTC).
Erkannt werden nur ``.date()`` und ``.hour`` — ``.strftime(...)``,
``.day``/``.weekday()`` u. ä. auf UTC-Zeitstempeln nicht.
"""
from __future__ import annotations

import functools as _functools

import ast
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC = REPO_ROOT / "src"

# Scanflaeche (Issue #2015, Block B / C4-66 / C5-11): GANZ ``src/**`` plus
# ``api/**``. Bis dahin waren es drei Teilbaeume (src/output/, src/services/,
# api/) plus eine Handliste ``_MESSAGING_SERVICE_FILES`` — Provider
# (``src/providers/``), Datenmodell (``src/app/``) und Analyse-Werkzeuge
# blieben dadurch unbewacht, obwohl dort dieselben Bugklassen sassen (C4-65:
# ``default_factory=datetime.now`` im Datenmodell). Eine Handliste veraltet
# still (#1465); eine ganze Baumflaeche mit EINER benannten Ausnahme nicht.
_API_DIR = REPO_ROOT / "api"

# Einzige Ausnahme der Scanflaeche: der zentrale Aufloeser/Naiv-Guard
# ``src/utils/timezone.py`` selbst. Er MUSS ``.astimezone()``, ``ZoneInfo(...)``
# und ``.replace(tzinfo=UTC)`` roh aufrufen — das ist seine Aufgabe, alle
# anderen Stellen sollen genau ihn benutzen. Ihn zu scannen hiesse, die
# Referenz-Implementierung als Verstoss zu melden.
# ``test_scan_exemption_is_exactly_the_central_resolver`` haelt die Menge auf
# genau diese eine Datei fest.
_SCAN_EXEMPT_FILES = frozenset({SRC / "utils" / "timezone.py"})

_ZONE_ABBR_RE = re.compile(r"\b(MESZ|MEZ|CEST|CET)\b")
_TZ_NAMES = {"tz", "_tz", "alert_tz"}

# Platzhalter für Funde außerhalb jeder Funktion (Modulebene, Klassenrumpf) —
# wörtlich derselbe wie in test_success_status_guard.py /
# test_resolution_loss_guard.py, damit ein Schlüssel aus allen drei Wächtern
# gleich zu lesen ist.
_MODULE_SCOPE = "<module>"

# Namen der beiden Fundarten der Entscheidungs-Schicht (Issue #1723, Epic
# #1722 S1). Sie stehen hier als VERTRAG: die roten Wirkungsnachweise unten
# prüfen den `kind`-Wert wörtlich gegen diese Konstanten, damit ein lautlos
# leerlaufender Detektor nicht in einer Summe über beide Muster verschwindet
# (AC-7).
#   Muster A — Umgebungsuhr: ``date.today()`` / ``datetime.now()`` ohne
#   ``tz``-Argument. ``.utcnow()`` gehoert NICHT dazu (E2).
#   Muster B — festes Nicht-UTC-Zonen-Literal: ``ZoneInfo("Europe/Vienna")``
#   und Verwandte. ``ZoneInfo("UTC")`` gehoert NICHT dazu (E1).
_KIND_AMBIENT_CLOCK = "ambient_clock"
_KIND_HARDCODED_NON_UTC_ZONE = "hardcoded_non_utc_zone"

# Attributnamen der Umgebungsuhr (Muster A). ``utcnow`` steht bewusst NICHT
# hier: es liefert AUSDRUECKLICH Weltzeit, waehrend ``now``/``today`` STILL
# Prozess-Lokalzeit liefern — andere Fehlerklasse (E1/E2 der Spec). Ein
# Ausschluss-Sonderfall waere nur eine zweite Stelle, die dasselbe sagt.
_AMBIENT_CLOCK_ATTRS = {"now", "today"}

# Muster A als REFERENZ statt Aufruf (Issue #2015, C4-65-Klasse):
# ``field(default_factory=datetime.now)`` ruft die Umgebungsuhr erst beim
# Anlegen auf — kein ``ast.Call`` an dieser Stelle, deshalb war es fuer den
# Aufruf-Detektor unsichtbar. Erkannt wird die Attribut-Referenz
# ``datetime.now``/``date.today`` als KEYWORD-Wert; der Basisname ist auf
# ``datetime``/``date`` beschraenkt, damit ``key=obj.now`` eines fremden
# Objekts kein Fund ist.
_CLOCK_BASE_NAMES = {"datetime", "date"}

# Muster B als String-Konstante (Issue #2015, C4-34): ein festes IANA-Zonen-
# Literal ist auch dann eine geratene Zone, wenn es nicht direkt in
# ``ZoneInfo(...)`` steht, sondern als Konstante/Parameterwert weiterwandert
# (``params["timezone"] = "Europe/Vienna"``). Docstrings und String-
# Anweisungen bleiben ausgenommen (Prosa, kein Wert).
_IANA_ZONE_RE = re.compile(
    r"^(Europe|America|Asia|Africa|Australia|Pacific|Atlantic|Indian|Antarctica)"
    r"/[A-Za-z0-9_+\-]+(/[A-Za-z0-9_+\-]+)?$"
)

# Muster 3 (Issue #2015, Block A): Kalenderfeld eines NACHWEISLICH UTC-
# gezonten Zeitstempels — ``.date()`` (ohne Argumente) bzw. ``.hour``. Der
# UTC-Kalendertag ist ausserhalb von UTC+0 an jedem Abend/Morgen ein anderer
# als der Ortstag (#1697: ``start_time.date() > today_utc``; #1470: UTC-
# Empfangszeit als Kalendertag).
_KIND_UTC_CALENDAR_FIELD = "utc_calendar_field"


def _scan_files() -> list[Path]:
    """Ganz ``src/**`` + ``api/**`` ohne ``_SCAN_EXEMPT_FILES`` (Issue #2015).

    Ueber eine MENGE gefuehrt, damit keine Datei doppelt gescannt wird."""
    files = {*SRC.rglob("*.py"), *_API_DIR.rglob("*.py")}
    return sorted(files - _SCAN_EXEMPT_FILES)


def _is_zoneinfo_utc_call(node: ast.AST) -> bool:
    """Erkennt ``ZoneInfo("UTC")`` als Default-Ausdruck."""
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "ZoneInfo"
        and len(node.args) == 1
        and isinstance(node.args[0], ast.Constant)
        and node.args[0].value == "UTC"
    )


def _is_hardcoded_zoneinfo_call(node: ast.AST) -> bool:
    """``ZoneInfo("<beliebige Zone>")`` -- nicht nur "UTC": ein Rückfall auf
    IRGENDEINE fest verdrahtete Zone (z. B. "Europe/Vienna") ist dieselbe
    Bugklasse — der Aufrufer wollte eine echte, aus Daten abgeleitete Zone
    liefern und bekommt stattdessen eine geraten-feste."""
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "ZoneInfo"
        and len(node.args) == 1
        and isinstance(node.args[0], ast.Constant)
        and isinstance(node.args[0].value, str)
    )


def _is_utc_zone(node: ast.AST) -> bool:
    """``timezone.utc`` / ``*.timezone.utc`` / ``UTC`` / ``ZoneInfo("UTC")``.

    ``.utc`` wird auf JEDER Basis akzeptiert: der Bestand importiert
    ``timezone`` auch unter Aliasnamen (``from datetime import timezone as
    _tz`` in ``weather_pattern.py``), und ein ``.utc``-Attribut, das keine
    UTC-Zone ist, gibt es im Code nicht."""
    if isinstance(node, ast.Name):
        return node.id == "UTC"
    if isinstance(node, ast.Attribute):
        return node.attr == "utc"
    return _is_zoneinfo_utc_call(node)


def _zone_arg(call: ast.Call, position: int, keyword: str) -> ast.AST | None:
    """Zonen-Argument eines Aufrufs — positional an ``position`` oder als
    Keyword ``keyword``."""
    if len(call.args) > position:
        return call.args[position]
    for kw in call.keywords:
        if kw.arg == keyword:
            return kw.value
    return None


def _is_utc_named(name: str) -> bool:
    return name.endswith("_utc") or name.startswith("utc_")


def _is_utc_call(node: ast.Call) -> bool:
    """Aufrufformen, die NACHWEISLICH einen UTC-gezonten Zeitstempel liefern."""
    func = node.func
    if isinstance(func, ast.Name):
        return func.id == "to_utc"
    if not isinstance(func, ast.Attribute):
        return False
    attr = func.attr
    if attr in ("utcnow", "to_utc"):
        return True
    if attr == "now":
        zone = _zone_arg(node, 0, "tz")
    elif attr == "fromtimestamp":
        zone = _zone_arg(node, 1, "tz")
    elif attr == "astimezone":
        zone = _zone_arg(node, 0, "tz")
    elif attr == "replace":
        zone = next((kw.value for kw in node.keywords if kw.arg == "tzinfo"), None)
    else:
        return False
    return zone is not None and _is_utc_zone(zone)


def _is_utc_expr(node: ast.AST, utc_names: set[str]) -> bool:
    """Ist ``node`` ein nachweislich UTC-gezonter Zeitstempel (Muster 3)?

    ``utc_names`` sind die Ziele (``ast.unparse``-Text, also ``jetzt`` oder
    ``self.jetzt``), die im selben Funktionsraum VOR der Fundzeile zuletzt
    aus einem solchen Ausdruck zugewiesen wurden."""
    if isinstance(node, ast.Call):
        return _is_utc_call(node)
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub)):
        return _is_utc_expr(node.left, utc_names)
    if isinstance(node, ast.Name):
        return _is_utc_named(node.id) or node.id in utc_names
    if isinstance(node, ast.Attribute):
        return _is_utc_named(node.attr) or ast.unparse(node) in utc_names
    return False


def _tracked_assignment(node: ast.AST) -> tuple[str, ast.AST] | None:
    """``(ziel, wert)`` einer verfolgbaren Zuweisung: ``Assign`` mit genau
    einem Ziel oder ``AnnAssign`` mit Wert; Ziel ein Name oder ein Attribut
    (``self.x``), als ``ast.unparse``-Text verglichen (#2015, F002)."""
    if isinstance(node, ast.Assign) and len(node.targets) == 1:
        target, value = node.targets[0], node.value
    elif isinstance(node, ast.AnnAssign) and node.value is not None:
        target, value = node.target, node.value
    else:
        return None
    if isinstance(target, (ast.Name, ast.Attribute)):
        return ast.unparse(target), value
    return None


def _scope_owners(tree: ast.AST) -> dict[int, ast.AST]:
    """``id(knoten)`` → umschliessender Funktionsknoten (bzw. Modul) — wie
    ``_scopes()``, aber mit dem KNOTEN statt des Namens, damit zwei
    gleichnamige Methoden verschiedener Klassen getrennte Raeume bleiben."""
    owners: dict[int, ast.AST] = {id(tree): tree}
    stack: list[tuple[ast.AST, ast.AST]] = [(tree, tree)]
    while stack:
        node, owner = stack.pop()
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                owners[id(child)] = child
                stack.append((child, child))
            else:
                owners[id(child)] = owner
                stack.append((child, owner))
    return owners


def _utc_calendar_field_findings(tree: ast.AST) -> list[ast.AST]:
    """Muster 3: ``.date()``/``.hour`` auf einem UTC-gezonten Ausdruck.

    Einfache Assign-Verfolgung je Funktionsraum in Zeilenreihenfolge: ein
    Ziel (Name oder Attribut wie ``self.x``, auch annotiert) gilt ab der
    Zeile NACH seiner Zuweisung aus einem UTC-Ausdruck als UTC, bis es aus
    einem anderen Ausdruck neu zugewiesen wird."""
    owners = _scope_owners(tree)
    assigns: dict[int, list[tuple[int, str, ast.AST]]] = {}
    for node in ast.walk(tree):
        tracked = _tracked_assignment(node)
        if tracked is not None:
            assigns.setdefault(id(owners[id(node)]), []).append(
                (node.lineno, tracked[0], tracked[1])
            )

    def utc_names_before(node: ast.AST, lineno: int) -> set[str]:
        current: dict[str, bool] = {}
        for line, name, value in sorted(assigns.get(id(owners[id(node)]), []), key=lambda a: a[0]):
            if line >= lineno:
                break
            current[name] = _is_utc_expr(value, {n for n, u in current.items() if u})
        return {n for n, u in current.items() if u}

    hits: list[ast.AST] = []
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "date"
            and not node.args
            and not node.keywords
        ):
            target = node.func.value
        elif isinstance(node, ast.Attribute) and node.attr == "hour" and isinstance(node.ctx, ast.Load):
            target = node.value
        else:
            continue
        if _is_utc_expr(target, utc_names_before(node, node.lineno)):
            hits.append(node)
    return hits


def _is_silent_default(node: ast.AST) -> bool:
    return _is_zoneinfo_utc_call(node) or (
        isinstance(node, ast.Constant) and node.value is None
    )


def _is_utc_ish(node: ast.AST) -> bool:
    """Rechte Seite eines stillen Rückfalls: ``ZoneInfo("...")`` oder die
    ``UTC``-Konstante aus ``utils.timezone`` als blanker Name."""
    return _is_hardcoded_zoneinfo_call(node) or (
        isinstance(node, ast.Name) and node.id == "UTC"
    )


def _is_tz_like(node: ast.AST) -> bool:
    """Linke Seite: eine Variable/ein Attribut namens tz/_tz/alert_tz."""
    if isinstance(node, ast.Name):
        return node.id in _TZ_NAMES
    if isinstance(node, ast.Attribute):
        return node.attr in _TZ_NAMES
    return False


def _bare_string_statement_ids(tree: ast.AST) -> set[int]:
    """Docstrings (Modul/Klasse/Funktion) UND als String geschriebene
    Zwischenkommentare -- ``ast.Expr(Constant(str))`` als eigene Anweisung.
    Diese sind kein Ausgabe-Text und duerfen Zonen-Kuerzel in der Prosa
    nennen (z. B. "CEST im Sommer, CET im Winter" in einer Docstring)."""
    ids: set[int] = set()
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Expr)
            and isinstance(node.value, ast.Constant)
            and isinstance(node.value.value, str)
        ):
            ids.add(id(node.value))
    return ids


def _scopes(tree: ast.AST) -> dict[int, str]:
    """``id(knoten)`` → Name des umschließenden Funktionsraums.

    Nachgerüstete Bereichsverfolgung (Issue #1466 AP2/AC-5). Semantik wörtlich
    wie die ``_scopes()``-Generatoren der beiden anderen Wächter: Modulraum
    (``_MODULE_SCOPE``) plus JEDER Funktionsraum, verschachtelte Funktionen als
    EIGENER Raum (ein Fund in ``inner`` gehört zu ``inner``, nicht zu
    ``outer``). Ein Klassenrumpf ist kein eigener Raum — er gehört zum
    Modulraum, genau wie dort.

    Bewusst eine Zuordnungstabelle statt eines Generators: die Fund-Logik
    unten läuft flach über ``ast.walk(tree)``, und daran wird NICHTS geändert
    (die sieben Fundarten bleiben Zeichen für Zeichen dieselben). Die Tabelle
    hängt den Funktionsnamen nachträglich an, statt die Suche umzubauen — so
    kann diese Umschlüsselung keine Fundstelle verlieren.

    Eine ``FunctionDef`` selbst trägt IHREN eigenen Namen, nicht den des
    umgebenden Raums: der Fund ``silent_tz_default`` hängt am
    Parameter-Default, und der gehört fachlich zu genau dieser Funktion
    (Bestandsbeleg: ``trip_report.py::format_email``).
    """
    scopes: dict[int, str] = {id(tree): _MODULE_SCOPE}
    stack: list[tuple[ast.AST, str]] = [(tree, _MODULE_SCOPE)]
    while stack:
        node, scope_name = stack.pop()
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                scopes[id(child)] = child.name
                stack.append((child, child.name))
            else:
                scopes[id(child)] = scope_name
                stack.append((child, scope_name))
    return scopes


def _number_findings(raw: dict[tuple[str, str], dict[int, str]]) -> dict[str, str]:
    """Rohfunde je Funktionsraum → Schlüssel ``"pfad::funktion::ordinal"``.

    Issue #1466 AP2: der frühere Schlüssel ``"pfad:zeile"`` wanderte bei JEDER
    eingefügten Zeile — dieselbe Stelle galt danach gleichzeitig als behoben
    (alter Schlüssel) und als neuer Verstoß (neuer Schlüssel). Das Ordinal ist
    die 0-basierte Position des Fundes INNERHALB seiner Funktion, nach
    Zeilennummer sortiert — dieselbe Zählweise wie in den beiden anderen
    Wächtern. Ohne es fielen die 22 Funde dieses Wächters auf 14 Einträge
    zusammen (AC-4).
    """
    numbered: dict[str, str] = {}
    for (rel, scope_name), by_line in raw.items():
        for ordinal, lineno in enumerate(sorted(by_line)):
            numbered[f"{rel}::{scope_name}::{ordinal}"] = by_line[lineno]
    return numbered


def _find_violations(path: Path) -> dict[str, str]:
    """Verstöße in EINER Datei, als ``{"pfad::funktion::ordinal": "art"}``.

    ``relative_to`` scheitert für Pfade außerhalb des Repos (Wirkungsnachweis-
    Tests scannen synthetische Dateien in ``tmp_path``) — dann bleibt der
    absolute Pfad im Schlüssel, das Format ist nur für Menschenlesbarkeit
    relevant.
    """
    try:
        rel = path.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        rel = str(path)
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    skip_ids = _bare_string_statement_ids(tree)
    scopes = _scopes(tree)
    raw: dict[tuple[str, str], dict[int, str]] = {}

    def record(node: ast.AST, lineno: int, kind: str) -> None:
        """Einen Fund unter seinem Funktionsraum ablegen.

        Zwei Funde auf DERSELBEN Zeile desselben Raums fallen weiterhin
        zusammen (letzter gewinnt) — genau wie beim alten ``"pfad:zeile"``-
        Schlüssel; die Umschlüsselung soll die Fundzahl nicht verändern.
        """
        raw.setdefault((rel, scopes.get(id(node), _MODULE_SCOPE)), {})[lineno] = kind

    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "astimezone"
        ):
            record(node, node.lineno, "raw_astimezone")
        elif (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and id(node) not in skip_ids
            and _ZONE_ABBR_RE.search(node.value)
        ):
            record(node, node.lineno, "hardcoded_zone_abbrev")
        elif (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and id(node) not in skip_ids
            and _IANA_ZONE_RE.match(node.value)
        ):
            # Muster B als String-Konstante (#2015, C4-34) — auch das
            # Argument von ``ZoneInfo("Europe/Vienna")`` selbst; derselbe
            # Fund faellt mit dem Aufruf-Fund auf derselben Zeile zusammen.
            record(node, node.lineno, _KIND_HARDCODED_NON_UTC_ZONE)
        elif (
            isinstance(node, ast.keyword)
            and isinstance(node.value, ast.Attribute)
            and node.value.attr in _AMBIENT_CLOCK_ATTRS
            and isinstance(node.value.value, ast.Name)
            and node.value.value.id in _CLOCK_BASE_NAMES
        ):
            # Muster A als Referenz (#2015, C4-65-Klasse):
            # ``default_factory=datetime.now`` — Aufruf erst beim Anlegen.
            record(node, node.value.lineno, _KIND_AMBIENT_CLOCK)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            a = node.args
            posargs = a.posonlyargs + a.args
            pad = [None] * (len(posargs) - len(a.defaults))
            for arg, default in zip(posargs, pad + list(a.defaults)):
                if arg.arg in _TZ_NAMES and default is not None and _is_silent_default(default):
                    record(node, arg.lineno, "silent_tz_default")
            for arg, default in zip(a.kwonlyargs, a.kw_defaults):
                if arg.arg in _TZ_NAMES and default is not None and _is_silent_default(default):
                    record(node, arg.lineno, "silent_tz_default")
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            if node.target.id in _TZ_NAMES and node.value is not None and _is_zoneinfo_utc_call(node.value):
                record(node, node.lineno, "silent_tz_default")
        elif (
            isinstance(node, ast.BoolOp)
            and isinstance(node.op, ast.Or)
            and len(node.values) == 2
            and _is_tz_like(node.values[0])
            and _is_utc_ish(node.values[1])
        ):
            # z.B. ``effective_tz = tz or ZoneInfo("UTC")``
            record(node, node.lineno, "silent_tz_or_fallback")
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "getattr"
            and len(node.args) == 3
            and isinstance(node.args[1], ast.Constant)
            and node.args[1].value in _TZ_NAMES
            and _is_utc_ish(node.args[2])
        ):
            # z.B. ``getattr(self, "_tz", ZoneInfo("UTC"))``
            record(node, node.lineno, "silent_tz_getattr_fallback")
        elif (
            isinstance(node, ast.If)
            and isinstance(node.test, ast.Compare)
            and _is_tz_like(node.test.left)
            and len(node.test.ops) == 1
            and isinstance(node.test.ops[0], ast.Is)
            and len(node.test.comparators) == 1
            and isinstance(node.test.comparators[0], ast.Constant)
            and node.test.comparators[0].value is None
        ):
            # z.B. ``if tz is None: tz = ZoneInfo("UTC")``
            for stmt in node.body:
                if (
                    isinstance(stmt, ast.Assign)
                    and len(stmt.targets) == 1
                    and _is_tz_like(stmt.targets[0])
                    and _is_utc_ish(stmt.value)
                ):
                    record(node, node.lineno, "silent_tz_none_guard")
        elif isinstance(node, ast.IfExp):
            # z.B. ``tz if tz is not None else ZoneInfo("UTC")`` (und die
            # gespiegelte Reihenfolge).
            if _is_tz_like(node.body) and _is_utc_ish(node.orelse):
                record(node, node.lineno, "silent_tz_ternary")
            elif _is_tz_like(node.orelse) and _is_utc_ish(node.body):
                record(node, node.lineno, "silent_tz_ternary")
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in _AMBIENT_CLOCK_ATTRS
        ):
            # Muster A (#1723) — Umgebungsuhr. ``date.today()`` kennt keine
            # Zone und ist deshalb IMMER ein Fund; ``datetime.now()`` nur
            # ohne Zonenargument (``now(zone)`` positional wie ``now(tz=zone)``
            # als Keyword sind die richtige Schreibweise).
            has_tz_arg = bool(node.args) or any(kw.arg == "tz" for kw in node.keywords)
            if node.func.attr == "today" or not has_tz_arg:
                record(node, node.lineno, _KIND_AMBIENT_CLOCK)
        elif _is_hardcoded_zoneinfo_call(node) and not _is_zoneinfo_utc_call(node):
            # Muster B (#1723) — festes Nicht-UTC-Zonen-Literal, in JEDER
            # Ausdrucksform (Modulebene-Zuweisung, Funktionsargument,
            # Rueckfallausdruck), nicht nur in den Mid-Body-Rueckfallformen
            # oberhalb. ``ZoneInfo("UTC")`` ist nach Hausnorm #1345 die
            # richtige Schreibweise und faellt hier bewusst heraus (E1).
            record(node, node.lineno, _KIND_HARDCODED_NON_UTC_ZONE)

    for node in _utc_calendar_field_findings(tree):
        # Eine Umgebungsuhr auf derselben Zeile bleibt sichtbar: ihre Fundart
        # entscheidet ueber die zulaessige Kategorie (#2015 F001,
        # _fundart_kategorie_konflikte).
        bucket = raw.get((rel, scopes.get(id(node), _MODULE_SCOPE)), {})
        if bucket.get(node.lineno) != _KIND_AMBIENT_CLOCK:
            record(node, node.lineno, _KIND_UTC_CALENDAR_FIELD)

    return _number_findings(raw)


def _all_violations() -> dict[str, str]:
    """Gecachter Mantel um ``_all_violations_berechnen()`` -- Kopie je Aufruf.

    CI-Rot 2026-10-22 (Familie B): der Scan der Produktionsflaeche ist pro
    Lauf deterministisch (dieselben Dateien, dasselbe Ergebnis), wurde aber von
    jedem Test dieser Datei neu gerechnet. Einmal rechnen, allen liefern;
    die synthetischen Wirkungsnachweise gehen weiter ueber ``_find_violations(path)``
    und sind davon unberuehrt."""
    return dict(_all_violations_berechnen())


@_functools.cache
def _all_violations_berechnen() -> dict[str, str]:
    violations: dict[str, str] = {}
    for path in _scan_files():
        violations.update(_find_violations(path))
    return violations


# ---------------------------------------------------------------------------
# Aufrufseiten-Wächter (PO-Entscheidung #1402): diese Funktionen behalten
# einen stillen `tz=None`/`ZoneInfo("UTC")`-Default (Signatur-Umbau würde
# 250+ Aufrufstellen über 65+ Testdateien anfassen, ohne ein echtes
# Produktionsrisiko zu schliessen -- beide echten Aufrufer lieferten `tz`
# immer schon). Stattdessen erzwingt der Scanner unten, dass jeder Aufruf
# aus PRODUKTIVCODE (src/, api/) `tz` explizit als Keyword uebergibt. Tests
# duerfen den Default weiterhin nutzen (legitime Bequemlichkeit).
#
# Enthaelt neben den 6 von der PO benannten Funktionen auch die daran
# gekettelten official_alerts.py-Helfer (`_typ_tag`/`_format_validity`/
# `render_official_alert_telegram`/`_tag_time`/`render_official_alert_sms`)
# -- dieselbe Fehlerklasse, gleiches Prinzip, aber jeweils EIGENE Aufrufer
# ausserhalb von render_official_alert_subject()/render_warn_block().
# ---------------------------------------------------------------------------
_CALLSITE_GUARDED_FUNCTIONS = {
    "format_email",
    "format_sms",
    "render_official_alert_subject",
    "render_warn_block",
    "format_now_text",
    "_build_stage_trend",
    "_typ_tag",
    "_format_validity",
    "render_official_alert_telegram",
    "_tag_time",
    "render_official_alert_sms",
}

# Datei, die jede der obigen Funktionen definiert -- Aufrufe INNERHALB dieser
# Datei sind eng gekoppelte interne Weiterreichung (haeufig positional statt
# `tz=`, z.B. `_typ_tag(n, tz)`) und bereits von Hand verifiziert; sie werden
# hier NICHT erneut verlangt, `tz=` als Keyword zu schreiben. Aufrufe von
# AUSSERHALB dieser Datei (das eigentliche Risiko: ein neuer Aufrufer, der
# `tz` vergisst) werden weiterhin verlangt.
_CALLSITE_GUARDED_DEFINING_FILE = {
    "format_email": "src/output/renderers/trip_report.py",
    "format_sms": "src/output/renderers/sms_trip.py",
    "render_official_alert_subject": "src/output/renderers/alert/official_alerts.py",
    "render_warn_block": "src/output/renderers/alert/official_alerts.py",
    "format_now_text": "src/services/radar_service.py",
    "_build_stage_trend": "src/services/trip_report_scheduler.py",
    "_typ_tag": "src/output/renderers/alert/official_alerts.py",
    "_format_validity": "src/output/renderers/alert/official_alerts.py",
    "render_official_alert_telegram": "src/output/renderers/alert/official_alerts.py",
    "_tag_time": "src/output/renderers/alert/official_alerts.py",
    "render_official_alert_sms": "src/output/renderers/alert/official_alerts.py",
}


def _production_files() -> list[Path]:
    """`src/` + `api/` (rekursiv) — bewusst NICHT `tests/`: dort ist ein
    weggelassenes `tz` legitime Bequemlichkeit, kein Produktionsrisiko."""
    files = sorted((SRC).rglob("*.py"))
    api_dir = REPO_ROOT / "api"
    if api_dir.exists():
        files += sorted(api_dir.rglob("*.py"))
    return files


def _find_missing_tz_callsites(path: Path) -> dict[str, str]:
    """Aufrufe der `_CALLSITE_GUARDED_FUNCTIONS` in EINER Datei ohne
    explizites `tz=`-Keyword. Trifft sowohl Methodenaufrufe (`self.format_
    email(...)`/`x.format_sms(...)`) als auch Modulfunktionen (`render_
    official_alert_subject(...)`)."""
    try:
        rel = path.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        rel = str(path)
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    found: dict[str, str] = {}

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = None
        if isinstance(node.func, ast.Attribute) and node.func.attr in _CALLSITE_GUARDED_FUNCTIONS:
            name = node.func.attr
        elif isinstance(node.func, ast.Name) and node.func.id in _CALLSITE_GUARDED_FUNCTIONS:
            name = node.func.id
        if name is None:
            continue
        if rel == _CALLSITE_GUARDED_DEFINING_FILE.get(name):
            continue  # interne Weiterreichung, s. Kommentar oben
        has_tz_kwarg = any(kw.arg == "tz" for kw in node.keywords)
        if not has_tz_kwarg:
            found[f"{rel}:{node.lineno}"] = f"callsite_missing_tz:{name}"

    return found


def _all_missing_tz_callsites() -> dict[str, str]:
    violations: dict[str, str] = {}
    for path in _production_files():
        violations.update(_find_missing_tz_callsites(path))
    return violations


# ---------------------------------------------------------------------------
# Restliste aus der #1402-Bestandsaufnahme (Scheiben B/C/D) — DARF NUR
# SCHRUMPFEN. Schlüssel = "pfad::funktion::ordinal" (wie vom Scanner geliefert,
# s. _number_findings), Wert = kurze Einordnung. Ein NEUER, hier nicht
# gelisteter Fund ist ein echter Rückfall (Test 1 schlägt fehl). Ein hier
# gelisteter Fund, den der Scanner nicht mehr findet, MUSS entfernt werden
# (Test 2 schlägt sonst fehl, "veraltet") -- das ist der Schrumpf-Nachweis.
#
# UMSCHLÜSSELUNG (#1466 AP2, 2026-08-02): früher "pfad:zeile". Dieser
# Schlüssel wanderte bei jeder eingefügten Zeile; zuletzt galten 16 der 22
# Einträge gleichzeitig als "behoben" und als "neuer Verstoß", ohne dass sich
# eine einzige Codestelle geändert hätte. Die Einträge selbst sind
# UNVERÄNDERT: dieselben Codestellen, dieselben Begründungen, nichts
# gestrichen. Die alte Zeilennummer steht jeweils in der Begründung.
# ---------------------------------------------------------------------------
KNOWN_VIOLATIONS: dict[str, str] = {
    # --- Bewusste, dauerhafte Ausnahmen (keine Scheibe schliesst diese) ---
    # `tz=None` ist hier ein legitimer DOMAENEN-Zustand ("dieser Compare-Ort
    # hat keine aufloesbare Zeitzone"), keine vergessene Aufloesung durch den
    # Aufrufer -- der Stunden-/Zeit-Anteil entfaellt dann bewusst ERSATZLOS
    # (dokumentiert im jeweiligen Docstring), statt eine falsche Ortszeit
    # vorzutaeuschen. Analog `resolve_location_tz()`s eigenem `Optional`-
    # Rueckgabetyp.
    "src/output/renderers/alert/official_alerts.py::official_alerts_to_sms_entries::0": (
        "DAUERHAFT (vormals :363) — official_alerts_to_sms_entries: tz=None "
        "heisst 'Compare-Ort ohne SavedLocation.timezone', Stunde entfaellt "
        "ersatzlos (dokumentiert im Docstring), kein Bug."
    ),
    "src/services/notification_service.py::send_multi_location_radar_alert::0": (
        "DAUERHAFT (vormals :546) — send_multi_location_radar_alert: tz bleibt "
        "bewusster Override-Parameter; die Herleitung selbst wurde entdoppelt "
        "(resolve_location_tz() statt eigener tz_for_coords()-Kopie, #1402 "
        "Auflage 2/Task 8)."
    ),
    "src/services/alert_channel_texts.py::build_onset_message::0": (
        "DAUERHAFT (#2986) — build_onset_message: derselbe bewusste tz-Override "
        "wie send_multi_location_radar_alert, der ihn hierher durchreicht; die "
        "Herleitung (resolve_location_tz(erster Ort), UTC nur als Notnagel) "
        "wanderte unveraendert in den geteilten Baustein (Vorschau = Versand)."
    ),
    "src/services/alert_channel_texts.py::build_deviation_message::0": (
        "DAUERHAFT (#3120) — build_deviation_message: bewusster tz-Override "
        "(Orts-Zeitzone via resolve_location_tz) nach Muster build_onset_message; "
        "None faellt auf tz_for_coords(erster Punkt) zurueck, nie still UTC."
    ),
    "src/services/notification_service.py::send_multi_location_deviation_alert::0": (
        "DAUERHAFT (#3120) — send_multi_location_deviation_alert: reicht den "
        "bewussten tz-Override an build_deviation_message durch (wie "
        "send_multi_location_radar_alert); None = Koordinaten-Zone."
    ),
    # --- Aufrufseite abgesichert (PO-Entscheidung #1402): Signatur bleibt
    # bewusst optional -- 250+ Aufrufstellen ueber 65+ Testdateien fuer diese
    # 6 Funktionen (+ der daran gekettelten official_alerts.py-Helfer)
    # umzubauen wuerde kein Produktionsrisiko schliessen (beide echten
    # Aufrufer lieferten tz immer schon), aber ein erhebliches
    # Regressionsrisiko in der Golden-/Formatter-Suite erzeugen. Stattdessen
    # erzwingt `test_production_callsites_pass_tz_explicitly()` unten, dass
    # JEDER Aufruf aus src/+api/ (nicht tests/) `tz=` explizit uebergibt --
    # zaehlen NICHT mehr als offene Schuld. Beim Bau dieses Wächters selbst
    # deckte er bereits 3 echte fehlende Aufrufe auf (comparison.py:501,
    # compare_html.py Warn-Banner, trip_command_processor.py "/jetzt") —
    # sofort gefixt, s. Commit-Historie.
    "src/output/renderers/sms_trip.py::format_sms::0": "AUFRUFSEITE(#1402) (vormals :258) — format_sms (Wächter: test_production_callsites_pass_tz_explicitly).",
    "src/output/renderers/trip_report.py::<module>::0": "AUFRUFSEITE(#1402) (vormals :55) — TripReportFormatter._tz Klassenattribut (Klassenrumpf = Modulraum), an format_email gekoppelt.",
    "src/output/renderers/trip_report.py::format_email::0": "AUFRUFSEITE(#1402) (vormals :70) — format_email (Wächter: test_production_callsites_pass_tz_explicitly).",
    "src/output/renderers/trip_report.py::format_email::1": "AUFRUFSEITE(#1402) (vormals :120) — Mid-Body-Rückfall zum Default von format_email, daran gekoppelt.",
    "src/output/renderers/alert/official_alerts.py::_format_validity::0": "AUFRUFSEITE(#1402) (vormals :636) — _format_validity (Wächter: test_production_callsites_pass_tz_explicitly).",
    "src/output/renderers/alert/official_alerts.py::_format_validity::1": "AUFRUFSEITE(#1402) (vormals :642) — '… if tz else roh'-Zweig zum Default von _format_validity.",
    "src/output/renderers/alert/official_alerts.py::_format_validity::2": "AUFRUFSEITE(#1402) (vormals :643) — '… if tz else roh'-Zweig zum Default von _format_validity.",
    "src/output/renderers/alert/official_alerts.py::_typ_tag::0": "AUFRUFSEITE(#1402) (vormals :666) — _typ_tag (Wächter: test_production_callsites_pass_tz_explicitly).",
    "src/output/renderers/alert/official_alerts.py::_typ_tag::1": "AUFRUFSEITE(#1402) (vormals :676) — '… if tz else roh'-Zweig zum Default von _typ_tag.",
    "src/output/renderers/alert/official_alerts.py::render_official_alert_subject::0": "AUFRUFSEITE(#1402) (vormals :713) — render_official_alert_subject (Wächter: test_production_callsites_pass_tz_explicitly).",
    "src/output/renderers/alert/official_alerts.py::render_official_alert_subject::1": "AUFRUFSEITE(#1402) (vormals :749) — if-None-Guard zum Default von render_official_alert_subject. Fällt jetzt ehrlich auf UTC zurück (war Europe/Vienna geraten, PO-Fund).",
    "src/output/renderers/alert/official_alerts.py::render_warn_block::0": "AUFRUFSEITE(#1402) (vormals :1473) — render_warn_block (Wächter: test_production_callsites_pass_tz_explicitly).",
    "src/output/renderers/alert/official_alerts.py::render_official_alert_telegram::0": "AUFRUFSEITE(#1402) (vormals :1505) — render_official_alert_telegram (Wächter: test_production_callsites_pass_tz_explicitly).",
    "src/output/renderers/alert/official_alerts.py::_tag_time::0": "AUFRUFSEITE(#1402) (vormals :1565) — _tag_time (Wächter: test_production_callsites_pass_tz_explicitly).",
    # Die zwei rohen .astimezone() standen bis #1466 als ':1580'/':1581' mit
    # dem Vermerk 'in render_warn_block' in der Liste — der Vermerk war durch
    # die Zeilendrift falsch geworden: beide stehen im Rumpf von _tag_time
    # (heute :1586/:1587). Der funktionsbezogene Schlüssel korrigiert die
    # Zuordnung; es sind unverändert dieselben zwei Codestellen.
    "src/output/renderers/alert/official_alerts.py::_tag_time::1": "AUFRUFSEITE(#1402) (vormals :1580) — roher .astimezone() im Rumpf von _tag_time, an dessen Default gekoppelt.",
    "src/output/renderers/alert/official_alerts.py::_tag_time::2": "AUFRUFSEITE(#1402) (vormals :1581) — roher .astimezone() im Rumpf von _tag_time, an dessen Default gekoppelt.",
    "src/output/renderers/alert/official_alerts.py::render_official_alert_sms::0": "AUFRUFSEITE(#1402) (vormals :1690) — render_official_alert_sms (Wächter: test_production_callsites_pass_tz_explicitly).",
    "src/services/radar_service.py::format_now_text::0": "AUFRUFSEITE(#1402) (vormals :219) — format_now_text (Wächter: test_production_callsites_pass_tz_explicitly).",
    "src/services/trip_report_scheduler.py::_build_stage_trend::0": "AUFRUFSEITE(#1402) (vormals :1365) — _build_stage_trend (Wächter: test_production_callsites_pass_tz_explicitly).",
    # ORDINAL-RUECKVERSCHIEBUNG (#1727 S5b): der Muster-A-Fund in
    # _build_stage_trend (`today = date.today()`) ist behoben — er folgt jetzt
    # `trip_local_today(trip, now_utc)`. Damit entfaellt der Eintrag ::1, und
    # der Ternary rutscht von ::2 auf ::1 zurueck: die Gegenbewegung zu der mit
    # #1723 hier dokumentierten Verschiebung (s. Kommentar-Historie). Es ist
    # DIESELBE Codestelle wie bisher, nur mit kleinerem Ordinal; ohne diese
    # Umbenennung meldete der Waechter ::2 als veraltet UND ::1 als neuen,
    # unbekannten Verstoss, ohne dass sich dort etwas geaendert haette.
    "src/services/trip_report_scheduler.py::_build_stage_trend::1": "AUFRUFSEITE(#1402) (vormals :1427/:1869, Ordinal vormals ::2) — Ternary-Rückfall zum Default von _build_stage_trend, daran gekoppelt.",
    # -----------------------------------------------------------------------
    # ENTSCHEIDUNGS-SCHICHT (Issue #1723, Epic #1722 S1) — Bestandsaufnahme
    # von `src/services/**` + `api/**`, gemessen am 2026-08-11 gegen
    # origin/main `0db5eec6` (nach #1724, das zwei Europe/Vienna-Stellen
    # entfernt hat). 53 Einträge, ausschliesslich per AST-Scan erhoben, nicht
    # per grep gezaehlt. Sie sind AUFGENOMMEN, nicht entschuldigt: die
    # Bestandsaufnahme selbst blockt nur Neuzugaenge.
    #
    # ZUORDNUNG (korrigiert mit #1726, S4): #1726 hat NUR die vier
    # Entscheidungs-Stellen der Ruhezeit und des Alarm-Tageszaehlers behoben
    # (Muster B in `alert_daily_limit.py`/`deviation_alert_engine.py` samt der
    # zwei daran gekoppelten `raw_astimezone`-Funde) — die stehen deshalb
    # unten nicht mehr. Die verbleibenden ~25 Muster-A-Funde
    # (`date.today()`/`datetime.now()` ohne Zone) traegt **#1727** (S5); der
    # frueher hier stehende pauschale Verweis „die Behebung traegt #1726"
    # zeigte nach dem Schliessen von #1726 auf ein erledigtes Issue. Die
    # `(#1726)`-Vermerke in den Einzelzeilen unten sind aus demselben Grund
    # als **#1727** zu lesen; sie bleiben nur deshalb stehen, weil ihre
    # Massen-Umschrift den Shrink-Vergleich unnoetig verrauschen wuerde.
    # -----------------------------------------------------------------------
    # --- Muster A: Umgebungsuhr (`date.today()` / `datetime.now()` ohne tz) ---
    # #1727 S5d: alle sieben verbliebenen Muster-A-Funde dieser Rubrik sind
    # behoben — `gpx_to_stage_data` loest den Rueckfalltag ueber
    # `tz_for_coords` des ersten Wegpunkts auf, `compute_default_start_date`
    # ist ersatzlos entfernt (kein Aufrufer), `massif_closure` und
    # `meteo_forets.covers` rechnen ueber den Herausgebertag
    # (`tz_for_coords(lat, lon)`), `debug.py::trigger_radar_alert` ueber
    # `trip_local_today(trip, now_utc)`. Die Rubrik ist damit LEER — die mit
    # S5a begonnene Liste ist geschlossen. Eintraege entfallen:
    #   api/routers/debug.py::trigger_radar_alert::0 (vormals :61)
    #   src/services/gpx_processing.py::compute_default_start_date::0/1 (vormals :189/:193)
    #   src/services/gpx_processing.py::gpx_to_stage_data::0 (vormals :223)
    #   src/services/official_alerts/massif_closure.py::_do_request::0 (vormals :102)
    #   src/services/official_alerts/massif_closure.py::fetch::0 (vormals :127)
    #   src/services/official_alerts/meteo_forets.py::covers::0 (vormals :130)
    # --- Muster B: festes Nicht-UTC-Zonen-Literal — mit #1726 vollstaendig
    # abgeraeumt (beide `VIENNA`-Konstanten ersatzlos entfallen). Bleibt als
    # Rubrik stehen: ein neuer Fund dieser Art gehoert behoben, nicht gelistet.
    # --- Bestehende Fundart `raw_astimezone` auf der NEU hinzugekommenen
    # Flaeche: kein neuer Detektor, nur groesserer Geltungsbereich. Diese vier
    # rechnen BEWUSST nach UTC (Hausnorm #1345) — Zaehlwerke und Naiv-Guards,
    # kein Nutzerdatum; der Scanner unterscheidet das strukturell nicht,
    # deshalb gelistet statt ausgenommen. Sie tragen deshalb die Kategorie
    # BEWUSST-UTC(#1345) statt der Scanner-Fundart, die sie frueher wie einen
    # noch offenen Kandidaten aussehen liess (#1727 S5g Teil B).
    #
    # ABGERAEUMT mit #1727 S5g Teil A (Formbereinigung, kein Bugfix): die acht
    # uebrigen Eintraege dieser Rubrik folgen jetzt den zentralen Helfern aus
    # `src/utils/timezone.py` — `to_utc()` bei den fuenf UTC-Stellen,
    # `local_dt()`/`local_fmt()` bei den drei, die in die ORTSZONE rechnen
    # (ein pauschaler to_utc()-Umbau haette dort einen Zeitzonenfehler
    # eingefuehrt, wo keiner war). Eintraege entfallen:
    #   src/services/alert_briefing_anchor.py::record_briefing_sent::0
    #   src/services/compare_location_weather_source.py::_window_bound::0
    #   src/services/compare_location_weather_source.py::fetch::0
    #   src/services/compare_official_alert.py::_day_window_end::0
    #   src/services/scheduler_dispatch_service.py::run_compare_presets_daily::0
    #   src/services/stage_weather.py::_to_utc_date::0
    #   src/services/trip_alert.py::_briefing_precip_for_onset::0
    #   src/services/trip_alert.py::check_radar_alerts::0
    "src/services/forecast_budget.py::_today_utc::0": "BEWUSST-UTC(#1345) (vormals :130) — Kontingent-Tag bewusst in UTC gerechnet, NICHT in der Zeitzone des Nutzers: der Schnitt haengt am Konto des Anbieters, nicht am Kalender des Nutzers. Seit #2387 partitioniert derselbe Tagesschnitt auch die Toepfe je Nutzer (ADR-0075) — die Begruendung ist damit bewusst-UTC, nicht mehr nutzerlos.",
    "src/services/weather_extractor.py::_to_naive_utc::0": "BEWUSST-UTC(#1345) (vormals :32) — Naiv-Guard nach Hausnorm #1345: naiv == UTC, keine Ortszeit-Ausgabe.",
    # -----------------------------------------------------------------------
    # ERWEITERTE SCANFLAECHE + NEUE FUNDARTEN (Issue #2015). Mit ganz src/**
    # kamen Provider/Datenmodell/Analyse dazu, mit Muster B als String-
    # Konstante und Muster 3 (utc_calendar_field) zwei neue Detektoren.
    # Behoben statt gelistet (Formbereinigung auf ``to_utc()``, fuer alle
    # Eingaben verhaltensgleich): providers/dwd.py, dwd_eu.py,
    # meteofrance.py ``_as_utc``, providers/thunder_enrichment.py
    # ``_naiv_utc``, app/models.py ``__post_init__``, app/day_window.py
    # ``window_end_utc_exclusive``, analysis/thunder_replay.py ``etappentag``
    # (raw_astimezone); app/loader.py ``_parse_display_config`` (ambient_clock
    # -> UTC wie der Modell-Default); providers/openmeteo.py (``date.today()``
    # -> UTC-Tag, unten als BEWUSST-UTC gelistet).
    # --- Muster B als String-Konstante (C4-34) ---
    "src/providers/geosphere.py::_fetch_openmeteo_clouds::0": (
        "DAUERHAFT (#2015) — params['timezone'] = 'Europe/Vienna': GeoSphere "
        "deckt nur Oesterreich ab; die Wolken-Ergaenzung fragt Open-Meteo "
        "bewusst in Wiener Zeit ab und rechnet die Antwort unmittelbar "
        "danach (::1) nach UTC zurueck. Kein Nutzerdatum, keine geratene Zone."
    ),
    "src/providers/geosphere.py::_fetch_openmeteo_clouds::1": (
        "DAUERHAFT (#2015) — ZoneInfo('Europe/Vienna'): Rueckumrechnung der "
        "in Wiener Zeit angefragten Open-Meteo-Stunden nach UTC (Gegenstueck "
        "zu ::0); ZoneInfo kennt die Sommerzeit, ein fester Versatz waere "
        "eine Stunde falsch."
    ),
    "src/services/dispatch_orchestrator.py::<module>::0": (
        "DAUERHAFT (#2015) — MANUAL_TRIGGER_REFERENCE_ZONE: Referenzzone des "
        "manuellen ?hour=-Testausloesers (Ops-/Debug-Werkzeug ohne Preset-"
        "Bezug); die Faelligkeit selbst folgt seit #1726 der Ortszone des Presets."
    ),
    "src/services/alert_daily_limit.py::<module>::0": (
        "DAUERHAFT (#2015) — _LEGACY_ZONE_KEY: Zone, unter der ein Zaehler im "
        "ALTEN Schema uebernommen wird (Altbestand lief de facto nach Wiener "
        "Kalendertag); nur Migration des Bestands, jede andere Zone beginnt bei 0."
    ),
    "src/services/compare_alert_guard.py::<module>::0": (
        "DAUERHAFT (#2015) — _END_DATE_REFERENCE_ZONE: freigegebene AC #2422 "
        "S5 legt den Referenztag fuer end_date des Ortsvergleichs bewusst auf "
        "Europe/Vienna fest (PO-Entscheidung, keine geratene Ortszone)."
    ),
    # --- Muster 3: Kalenderfeld eines UTC-Zeitstempels (utc_calendar_field) ---
    "api/routers/validator.py::_load_trip_for_validator::0": (
        "BEWUSST-UTC(#1345) — Platzhalter-Etappe des Validator-Endpunkts "
        "(Ort 0/0, kein echter Ortsbezug): der UTC-Tag ist dort der einzig "
        "ehrliche Tag."
    ),
    "src/analysis/thunder_replay.py::etappentag::0": (
        "BEWUSST-UTC(#1345) — Analyse-Werkzeug, kein Produktpfad; der "
        "Docstring sagt ausdruecklich 'UTC-Kalenderdatum' als Gruppierschluessel."
    ),
    "src/providers/openmeteo.py::_load_availability_cache::0": (
        "BEWUSST-UTC(#1345) — Alter des Modell-Verfuegbarkeits-Caches: "
        "anbieterweit, ohne Ortsbezug; konsistent mit dem dort schon in UTC "
        "gerechneten Probe-Tag (#2015, vorher date.today())."
    ),
    "src/providers/openmeteo.py::probe_model_availability::0": (
        "BEWUSST-UTC(#1345) — probe_date des Verfuegbarkeits-Caches, "
        "derselbe UTC-Tag wie das dort in UTC gerechnete 'tomorrow'; kein "
        "Ortsbezug (#2015, vorher date.today())."
    ),
    "src/services/compare_alert.py::_protokolliere_fehlende_basis::0": (
        "DAUERHAFT (#2015) — Zweig OHNE Zone (Compare-Ort ohne aufloesbare "
        "Zeitzone, legitimer Domaenen-Zustand); mit Zone rechnet die Zeile "
        "davor den Ortstag. Nur Protokolltext."
    ),
    "src/services/comparison_engine.py::compare_fetch_window::0": (
        "BEWUSST-UTC(#1345) — Abruffenster beim Anbieter, der in UTC "
        "angefragt wird; kein Nutzer-Kalendertag."
    ),
    "src/services/gpx_processing.py::gpx_to_stage_data::0": (
        "DAUERHAFT (#2015) — Fail-soft-Zweig ohne Wegpunkt: ohne Koordinate "
        "gibt es keinen Ortstag; mit Wegpunkt rechnet die Zeile davor ueber "
        "tz_for_coords (#1727 S5d)."
    ),
    "src/services/sms_daily_limit.py::_today::0": (
        "BEWUSST-UTC(#1345) — Zaehlwerk-Tag des SMS-Tageslimits (#2412 S4a), "
        "bewusst UTC wie der Kontingent-Tag; kein Nutzerdatum."
    ),
    "src/services/trip_alert.py::_fetch_fresh_weather::0": (
        "BEWUSST-UTC(#1345) — today_utc nur als grober Abruf-Vorfilter; beide "
        "Vergleichsseiten liegen in UTC, die Ortstag-Entscheidung faellt "
        "spaeter in der Alarmauswertung."
    ),
    "src/services/stage_weather.py::_to_utc_date::0": (
        "OFFEN(#3546) — UTC-Kalendertag eines Zeitreihenpunkts, verglichen "
        "in _derive_is_day mit dem ORTS-Etappendatum: am Tagesrand falscher Tag."
    ),
    "src/services/trip_selection.py::resolve_active_target::0": (
        "OFFEN(#3546) — heute = now_utc.date() waehlt Etappe/Vorgabe nach "
        "dem UTC-Tag statt dem Ortstag des Trips."
    ),
    "src/services/trip_selection.py::resolve_trip_only_target::0": (
        "OFFEN(#3546) — heute = now_utc.date(), derselbe UTC-statt-Ortstag-"
        "Fehler wie resolve_active_target."
    ),
}

# Warum kein Zeilen-Ausnahme-Marker (``# tz-ok``, Issue #2015 C5-10, bewusst
# NICHT gebaut): dieses funktionsgeschluesselte, kategorisierte Register ist
# zeilenstabil (#1466) und die EINZIGE Wahrheitsquelle fuer hingenommene
# Funde. Ein zweiter Mechanismus im Quelltext wuerde sie teilen — ein Teil
# der Ausnahmen staende dann ohne Kategorie- und Begruendungspruefung und
# ohne Schrumpf-Ratsche im Code.


# ---------------------------------------------------------------------------
# Kategorie-Pflicht je Registereintrag (#1727 S5g Teil B). Bis dahin war der
# Unterschied zwischen "dauerhaft so gewollt" und "noch nicht behoben" reine
# Prosa: die bewusst-UTC-Eintraege begannen mit der FUNDART des Scanners
# (``raw_astimezone (:130) — …``) und sahen dadurch aus wie ein offener
# Kandidat. Issue #1727 verlangt, dass dieser Unterschied zitierbar ist —
# also maschinell geprueft. Muster (Marker + Mindestbegruendung):
# ``tests/tdd/test_repo_path_hardcoding_ratchet.py:346-352``.
#
# Regel-Budget (CLAUDE.md): ersetzt die ungepruefte Prosa-Konvention, traegt
# dennoch ein Pruefdatum 2026-11-18. Faengt der Waechter bis dahin keinen
# Eintrag ohne gueltige Kategorie/Begruendung, wird er zurueckgebaut.
# ---------------------------------------------------------------------------
_KATEGORIEN = ("DAUERHAFT", "AUFRUFSEITE(#1402)", "BEWUSST-UTC(#1345)")

# Vierte Kategorie (Issue #2015): ``OFFEN(#NNNN)`` — ein ECHTER, noch nicht
# behobener Fund, dessen Behebung ein benanntes Folge-Issue traegt. Anders
# als die drei festen Praefixe traegt sie eine variable Issue-Nummer und wird
# deshalb per Regex erkannt. So steht "noch nicht behoben" zitierbar neben
# "dauerhaft so gewollt", statt sich als BEWUSST-UTC zu tarnen.
_OFFEN_RE = re.compile(r"OFFEN\(#\d+\)")

# Mindestlaenge der Begruendung, gemessen in Buchstaben/Ziffern — haelt
# Alibi-Texte wie "— x" oder ein einzelnes Emoji draussen. Eine Ausnahme soll
# Arbeit kosten.
_MIN_BEGRUENDUNG = 15
_UNWORT = re.compile(r"[\W_]+")


def _kategorie_verstoesse(register: dict[str, str]) -> list[str]:
    """Registereintraege ohne gueltige Kategorie oder ohne Begruendung.

    Gibt die Befunde ZURUECK (eine Zeile je schlechtem Eintrag), statt selbst
    zu assertieren — nur so laesst sich die Pruefung gegen ein Fixture-Dict
    richten und damit ihre eigene Wirkung nachweisen (AC-5), ohne dass
    zufaellig gerade ein schlechter Eintrag im echten Bestand stehen muss.
    """
    befunde: list[str] = []
    for schluessel, wert in sorted(register.items()):
        treffer = [k for k in _KATEGORIEN if wert.startswith(k)]
        offen = _OFFEN_RE.match(wert)
        if offen:
            treffer.append(offen.group(0))
        if len(treffer) != 1:
            befunde.append(
                f"{schluessel}: kein gueltiges Kategorie-Praefix aus "
                f"{list(_KATEGORIEN)} oder OFFEN(#NNNN) — der Wert beginnt "
                f"mit {wert[:40]!r}"
            )
            continue
        begruendung = _UNWORT.sub("", wert[len(treffer[0]):])
        if len(begruendung) < _MIN_BEGRUENDUNG:
            befunde.append(
                f"{schluessel}: Begruendung zu duenn ({len(begruendung)} < "
                f"{_MIN_BEGRUENDUNG} Buchstaben/Ziffern nach Unwort-"
                f"Bereinigung) — {wert!r}"
            )
    return befunde


# Fundarten, die NIE als BEWUSST-UTC durchgehen duerfen (#2015 F001): eine
# Umgebungsuhr liefert Prozess-Lokalzeit, keine Weltzeit — "bewusst UTC" ist
# fuer sie schlicht falsch. Der Registerschluessel traegt die Fundart nicht;
# ohne diese Pruefung bliebe ein Rueckbau ``datetime.now(timezone.utc)`` ->
# ``date.today()`` unter demselben BEWUSST-UTC-Schluessel gruen.
_NIE_BEWUSST_UTC = frozenset({_KIND_AMBIENT_CLOCK})


def _fundart_kategorie_konflikte(found: dict[str, str], register: dict[str, str]) -> list[str]:
    """Registrierte Funde, deren Fundart der Kategorie widerspricht —
    zurueckgegeben statt assertiert, damit die Pruefung gegen ein Fixture
    ihre Wirkung nachweisen kann."""
    return [
        f"{k}: Fundart {found[k]!r} ist als BEWUSST-UTC(#1345) registriert — "
        "eine Umgebungsuhr ist Prozess-Lokalzeit, keine Weltzeit."
        for k in sorted(found)
        if found[k] in _NIE_BEWUSST_UTC
        and register.get(k, "").startswith("BEWUSST-UTC(#1345)")
    ]


def test_umgebungsuhr_nie_als_bewusst_utc_registriert():
    """GIVEN die echten Funde und das Register
    WHEN ein ``ambient_clock``-Fund unter BEWUSST-UTC(#1345) steht
    THEN ist das ein Widerspruch (Issue #2015 F001)."""
    konflikte = _fundart_kategorie_konflikte(_all_violations(), KNOWN_VIOLATIONS)
    assert not konflikte, "\n".join(konflikte)


def test_fundart_kategorie_pruefung_wirkt_gegen_fixture():
    """Wirkungsnachweis der Pruefung: nur der ambient_clock-Fund unter
    BEWUSST-UTC wird gemeldet — nicht derselbe Fund als DAUERHAFT und nicht
    ein utc_calendar_field unter BEWUSST-UTC."""
    found = {
        "src/x.py::uhr::0": _KIND_AMBIENT_CLOCK,
        "src/x.py::uhr_dauerhaft::0": _KIND_AMBIENT_CLOCK,
        "src/x.py::utc_tag::0": _KIND_UTC_CALENDAR_FIELD,
    }
    register = {
        "src/x.py::uhr::0": "BEWUSST-UTC(#1345) — Zaehlwerk-Tag in Weltzeit gerechnet.",
        "src/x.py::uhr_dauerhaft::0": "DAUERHAFT — legitimer Domaenen-Zustand ohne Ortsbezug.",
        "src/x.py::utc_tag::0": "BEWUSST-UTC(#1345) — Zaehlwerk-Tag in Weltzeit gerechnet.",
    }
    konflikte = _fundart_kategorie_konflikte(found, register)
    assert len(konflikte) == 1 and "src/x.py::uhr::0" in konflikte[0], konflikte


def test_scan_exemption_is_exactly_the_central_resolver():
    """GIVEN die Ausnahmemenge der Scanflaeche
    WHEN sie geprueft wird
    THEN enthaelt sie GENAU eine Datei — den zentralen Aufloeser
    ``src/utils/timezone.py`` — und diese Datei existiert.

    Issue #2015: die Scanflaeche ist ganz ``src/**`` + ``api/**``; jede
    weitere Ausnahme waere ein stiller blinder Fleck (#1465: ein Waechter, der
    nichts ansieht, ist immer gruen). Neue Ausnahmen gehoeren ins
    kategorisierte Register, nicht in diese Menge.
    """
    resolver = SRC / "utils" / "timezone.py"
    assert _SCAN_EXEMPT_FILES == frozenset({resolver}), (
        "Die Scan-Ausnahme darf nur den zentralen Aufloeser enthalten, "
        f"gefunden: {sorted(str(p) for p in _SCAN_EXEMPT_FILES)}"
    )
    assert resolver.exists(), (
        "Die Ausnahme zeigt ins Leere — der zentrale Aufloeser ist verschoben "
        "oder geloescht; Ausnahme nachziehen."
    )


def test_no_unlisted_output_timezone_violations():
    """GIVEN der Scan über ganz src/** + api/** (seit #2015)
    WHEN ein Fund NICHT in KNOWN_VIOLATIONS steht
    THEN ist das ein neuer, bislang unbemerkter Rückfall in Weltzeit-statt-
    Ortszeit — der Test benennt Datei:Zeile und Art des Fundes.
    """
    found = _all_violations()
    unlisted = {k: v for k, v in found.items() if k not in KNOWN_VIOLATIONS}
    assert not unlisted, (
        "Neue Uhrzeiten-ohne-Zeitzone-Verstöße im Ausgabepfad entdeckt "
        "(Issue #1402) — entweder über utils.timezone.local_dt/local_hour/"
        "local_fmt/local_stamp beheben, oder falls bewusst hingenommen: in "
        f"KNOWN_VIOLATIONS eintragen. Code reference: {sorted(unlisted.items())}"
    )


def test_known_violations_only_shrink():
    """Die Restliste ist Übergangs-Buchhaltung für #1402 Scheiben C/D und darf
    nur kleiner werden. Sobald eine gelistete Stelle behoben ist (der Scanner
    sie nicht mehr findet), MUSS der Eintrag entfernt werden — sonst bliebe
    die Liste eine Dauereinrichtung statt eines Fortschrittsnachweises."""
    found = _all_violations()
    stale = sorted(k for k in KNOWN_VIOLATIONS if k not in found)
    assert not stale, (
        "Diese Stellen sind inzwischen behoben (Scanner findet sie nicht "
        f"mehr): {stale} — aus KNOWN_VIOLATIONS entfernen (die Liste darf "
        "nur schrumpfen)."
    )


def test_jeder_eintrag_traegt_kategorie_und_begruendung():
    """GIVEN die Werte in KNOWN_VIOLATIONS
    WHEN sie auf Kategorie-Präfix und Mindestbegründung geprüft werden
    THEN trägt jeder Wert genau eines der drei Präfixe DAUERHAFT /
    AUFRUFSEITE(#1402) / BEWUSST-UTC(#1345), gefolgt von einer Begründung mit
    mindestens 15 Buchstaben/Ziffern (nach Entfernen aller Nicht-Wort-Zeichen).

    Issue #1727 S5g Teil B (AC-4): heute beginnen die bewusst-UTC-Einträge mit
    der FUNDART des Scanners (``raw_astimezone (:130) — …``) statt mit einer
    Kategorie und sehen dadurch aus wie ein noch offener Kandidat. Der
    Unterschied „dauerhaft so gewollt" vs. „noch nicht behoben" muss laut #1727
    zitierbar sein — also maschinell geprüft statt reiner Prosa.

    Muster: `_MARKER`/`_UNWORT`/`_MIN_BEGRUENDUNG` aus
    `tests/tdd/test_repo_path_hardcoding_ratchet.py:346-352`.
    """
    assert KNOWN_VIOLATIONS, (
        "Leeres Register — die Prüfung wäre dann trivial grün und bewiese "
        "nichts. Entweder ist die Liste versehentlich geleert worden, oder "
        "dieser Wächter gehört mit ihr zurückgebaut."
    )
    befunde = _kategorie_verstoesse(KNOWN_VIOLATIONS)
    assert not befunde, (
        "Diese KNOWN_VIOLATIONS-Einträge tragen keine gültige Kategorie oder "
        "keine ausreichende Begründung (Issue #1727 S5g Teil B). Jeder Wert "
        "beginnt mit DAUERHAFT, AUFRUFSEITE(#1402) oder BEWUSST-UTC(#1345) "
        "und nennt danach den Grund:\n" + "\n".join(befunde)
    )


def test_alibi_begruendung_zaehlt_nicht():
    """Ein einzelnes Zeichen oder ein Emoji ist keine bewusste Entscheidung,
    sondern das billigste Mittel, die Kategorie-Pflicht zu erfüllen, ohne etwas
    zu begründen (Vorbild: `test_ac8_alibi_begruendung_zaehlt_nicht`,
    `tests/tdd/test_repo_path_hardcoding_ratchet.py:180`).

    Prüft die Prüffunktion gegen ein FIXTURE-Dict statt gegen das echte
    Register — sonst hinge der Wirkungsnachweis daran, dass zufällig gerade ein
    schlechter Eintrag im Bestand steht. Diskriminierend: der gute
    Kontrolleintrag darf NICHT gemeldet werden, sonst wäre auch eine Funktion
    grün, die pauschal alles beanstandet.
    """
    fixture = {
        "src/x.py::gut::0": (
            "AUFRUFSEITE(#1402) — Wächter sitzt am Aufrufer statt an der "
            "Signatur (test_production_callsites_pass_tz_explicitly)."
        ),
        "src/x.py::alibi::0": "DAUERHAFT — x",
        "src/x.py::emoji::0": "BEWUSST-UTC(#1345) — 👍",
        "src/x.py::ohne_praefix::0": (
            "raw_astimezone (:130) — Kontingent-Tag bewusst in UTC gerechnet, "
            "Zählwerk statt Nutzerdatum."
        ),
    }
    befunde = _kategorie_verstoesse(fixture)
    gemeldet = {k for k in fixture if any(k in b for b in befunde)}
    assert gemeldet == {
        "src/x.py::alibi::0",
        "src/x.py::emoji::0",
        "src/x.py::ohne_praefix::0",
    }, (
        "Erwartet werden genau die drei schlechten Einträge (Alibi-Text, "
        "Emoji, fehlendes Kategorie-Präfix) — der gute Kontrolleintrag darf "
        f"nicht darunter sein. Gemeldet: {sorted(gemeldet)}\n"
        + "\n".join(befunde)
    )
    assert len(befunde) == 3, (
        f"Ein Befund je schlechtem Eintrag erwartet, bekommen: {befunde}"
    )


def test_production_callsites_pass_tz_explicitly():
    """PO-Entscheidung #1402: statt die Signatur der 6 grossflaechigen
    Funktionen (+ ihrer official_alerts.py-Kettenhelfer) umzubauen (250+
    Aufrufstellen, 65+ Testdateien, kein Produktionsrisiko-Gewinn), sitzt der
    Wächter an der Aufrufseite. JEDER Aufruf aus PRODUKTIVCODE (src/, api/)
    muss `tz=` explizit übergeben — Tests dürfen den stillen Default weiter
    nutzen (legitime Bequemlichkeit, kein Produktionspfad).
    """
    missing = _all_missing_tz_callsites()
    assert not missing, (
        "Produktivcode ruft eine der grossflaechigen Funktionen "
        f"({sorted(_CALLSITE_GUARDED_FUNCTIONS)}) ohne explizites `tz=` auf "
        f"(Issue #1402) — Code reference: {sorted(missing.items())}"
    )


def test_scanner_detects_missing_tz_callsite_in_synthetic_production_file(tmp_path):
    """Wirkungsnachweis: ein synthetischer Aufruf von `format_email(...)`
    OHNE `tz=` in einer Datei unter einem `src/`-artigen Pfad wird erkannt."""
    src_like = tmp_path / "src" / "services"
    src_like.mkdir(parents=True)
    bad_file = src_like / "synthetic_caller.py"
    bad_file.write_text(
        "def send():\n"
        "    formatter.format_email(segments, trip_name, report_type)\n",
        encoding="utf-8",
    )
    found = _find_missing_tz_callsites(bad_file)
    assert any(v == "callsite_missing_tz:format_email" for v in found.values()), (
        f"Scanner hat den fehlenden tz=-Aufruf nicht erkannt: {found}"
    )


def test_scanner_ignores_callsite_with_explicit_tz_kwarg(tmp_path):
    """Gegenprobe: derselbe Aufruf MIT `tz=` wird nicht gemeldet — sonst
    wäre der Wächter selbst nach korrekter Übergabe nie grün zu bekommen."""
    src_like = tmp_path / "src" / "services"
    src_like.mkdir(parents=True)
    good_file = src_like / "synthetic_caller_ok.py"
    good_file.write_text(
        "def send():\n"
        "    formatter.format_email(segments, trip_name, report_type, tz=alert_tz)\n",
        encoding="utf-8",
    )
    found = _find_missing_tz_callsites(good_file)
    assert not found, f"Aufruf MIT tz= faelschlich als Verstoß gezaehlt: {found}"


def test_scanner_detects_raw_astimezone_in_synthetic_output_file(tmp_path):
    """Wirkungsnachweis: eine SYNTHETISCHE Datei mit genau dem Bug-Muster
    (rohes .astimezone() auf einem Zeitstempel) wird erkannt — beweist, dass
    der Scanner nicht durch einen Parser-/Pfad-Fehler leer läuft und der
    Wächter kein zahnloses Bestandsprotokoll ist."""
    bad_file = tmp_path / "synthetic_bad_renderer.py"
    bad_file.write_text(
        "def render(dp, tz):\n"
        "    return dp.ts.astimezone(tz).strftime('%H:%M')\n",
        encoding="utf-8",
    )
    found = _find_violations(bad_file)
    assert any(v == "raw_astimezone" for v in found.values()), (
        f"Scanner hat den synthetischen .astimezone()-Verstoß nicht erkannt: {found}"
    )


def test_scanner_detects_mid_body_silent_fallbacks_in_synthetic_output_file(tmp_path):
    """Wirkungsnachweis für die drei Mid-Body-Rückfallformen (PO-Auflage zu
    Scheibe C): ``tz or ZoneInfo("UTC")``, ``getattr(self, "_tz", ...)``,
    ``if tz is None: tz = ZoneInfo(...)`` und die Ternary-Variante werden
    ALLE erkannt — nicht nur der Parameter-Default."""
    bad_file = tmp_path / "synthetic_mid_body_fallbacks.py"
    bad_file.write_text(
        "from zoneinfo import ZoneInfo\n"
        "\n"
        "def a(tz=None):\n"
        "    effective_tz = tz or ZoneInfo('UTC')\n"
        "    return effective_tz\n"
        "\n"
        "class C:\n"
        "    def b(self):\n"
        "        tz = getattr(self, '_tz', ZoneInfo('UTC'))\n"
        "        return tz\n"
        "\n"
        "def c(tz=None):\n"
        "    if tz is None:\n"
        "        tz = ZoneInfo('Europe/Vienna')\n"
        "    return tz\n"
        "\n"
        "def d(tz=None):\n"
        "    return tz if tz is not None else ZoneInfo('UTC')\n",
        encoding="utf-8",
    )
    found = _find_violations(bad_file)
    kinds = set(found.values())
    assert "silent_tz_or_fallback" in kinds, f"'or ZoneInfo(...)' nicht erkannt: {found}"
    assert "silent_tz_getattr_fallback" in kinds, f"getattr-Rückfall nicht erkannt: {found}"
    assert "silent_tz_none_guard" in kinds, f"'if tz is None'-Guard nicht erkannt: {found}"
    assert "silent_tz_ternary" in kinds, f"Ternary-Rückfall nicht erkannt: {found}"
    # Zusätzlich: die Funktionssignaturen a()/c() selbst tragen ebenfalls
    # einen stillen `tz=None`-Default -- auch das muss weiterhin anschlagen.
    assert "silent_tz_default" in kinds, f"Parameter-Default nicht (mehr) erkannt: {found}"


def test_scanner_ignores_astimezone_inside_resolver_pattern_when_file_excluded():
    """utils/timezone.py selbst (der EINE Aufloeser/Naiv-Guard) wird nicht
    gescannt — sonst würde der Wächter seine eigene Referenz-Implementierung
    als Verstoß melden."""
    resolver = SRC / "utils" / "timezone.py"
    assert resolver not in _scan_files(), (
        "utils/timezone.py darf nicht im Scan-Set liegen — es IST der "
        "zentrale Aufloeser und ruft .astimezone() legitim auf."
    )


def test_scanner_ignores_zone_abbreviation_mentioned_only_in_docstring(tmp_path):
    """Eine Docstring, die 'CEST'/'CET' beschreibend erwähnt (z. B. 'CEST im
    Sommer, CET im Winter'), ist kein Ausgabe-Literal und darf nicht als
    Verstoß zählen — sonst müsste man ehrliche Doku umschreiben, um den
    Wächter grün zu bekommen (F002-Analogie zu test_egress_inventory_drift).
    """
    docstring_file = tmp_path / "synthetic_docstring_only.py"
    docstring_file.write_text(
        'def f():\n'
        '    """Das Kuerzel ist zeitpunktabhaengig (CEST im Sommer, CET im '
        'Winter)."""\n'
        '    return 1\n',
        encoding="utf-8",
    )
    found = _find_violations(docstring_file)
    assert not found, f"Docstring-Erwähnung faelschlich als Verstoß gezaehlt: {found}"


# ---------------------------------------------------------------------------
# Entscheidungs-Schicht (Issue #1723, Epic #1722 S1)
#
# Der Wächter oben bewacht die DARSTELLUNG einer Uhrzeit. Die wiederkehrenden
# Zeitzonen-Bugs sitzen aber in der ENTSCHEIDUNG — welcher Kalendertag gemeint
# ist, ob ein Versand fällig ist, ob Ruhezeit gilt. Die Tests unten dehnen den
# Nachweis auf `src/services/**` + `api/**` aus (Scanfläche, AC-1) und auf die
# beiden dort greifenden Fundarten (Muster A/B, AC-2/AC-3/AC-9) inklusive der
# beiden bewussten Nicht-Fänge (E1/E2, AC-4/AC-5).
#
# Die synthetischen Dateien liegen bewusst unter `src/services/`- bzw.
# `api/`-artigen Pfaden in `tmp_path` — genau die Bäume, die `src/output/**`
# NICHT enthält.
# ---------------------------------------------------------------------------


def _scope_of(key: str) -> str:
    """Funktionsanteil aus einem Fundschlüssel ``"pfad::funktion::ordinal"``."""
    return key.split("::")[-2]


def test_scan_scope_covers_all_of_src_and_api_including_providers_and_app():
    """GIVEN ganz ``src/**`` + ``api/**``
    WHEN ``_scan_files()`` die Scanflaeche aufzaehlt
    THEN liegt JEDE ``.py``-Datei beider Baeume darin — ausser genau der
    benannten Ausnahme —, insbesondere ``src/providers/`` und ``src/app/``;
    die Flaeche ist nicht leer, kein Eintrag doppelt, keiner ausserhalb.

    Issue #2015 (Block B, C4-66/C5-11): Provider und Datenmodell lagen
    ausserhalb der alten Flaeche (output/ + services/ + api/ + Handliste) —
    dort sass u. a. ``default_factory=datetime.now`` (C4-65) unbewacht.
    """
    providers_files = set((SRC / "providers").rglob("*.py"))
    app_files = set((SRC / "app").rglob("*.py"))
    assert providers_files and app_files, (
        "Vorbedingung verletzt: src/providers/ oder src/app/ enthaelt keine "
        ".py-Datei — dann prueft dieser Test nichts."
    )
    scanned = _scan_files()
    assert scanned, "_scan_files() liefert eine LEERE Scanflaeche."
    assert len(scanned) == len(set(scanned)), "Scanflaeche enthaelt Dateien doppelt."

    scanned_set = set(scanned)
    for name, files in (("src/providers/", providers_files), ("src/app/", app_files)):
        missing = sorted(p.relative_to(REPO_ROOT).as_posix() for p in files - scanned_set)
        assert not missing, f"Diese Dateien aus {name} werden NICHT gescannt: {missing}"

    expected = (set(SRC.rglob("*.py")) | set(_API_DIR.rglob("*.py"))) - _SCAN_EXEMPT_FILES
    missing_any = sorted(p.relative_to(REPO_ROOT).as_posix() for p in expected - scanned_set)
    assert not missing_any, f"Unbewachte Dateien in src/ oder api/: {missing_any}"
    outside = sorted(str(p) for p in scanned_set - expected)
    assert not outside, f"Scanflaeche greift ueber src/** + api/** hinaus: {outside}"


def test_scanner_detects_ambient_clock_in_synthetic_services_file(tmp_path):
    """GIVEN eine synthetische Datei unter einem `src/services/`-artigen Pfad
    mit `date.today()` und `datetime.now()` OHNE `tz`-Argument
    WHEN der Scanner laeuft
    THEN meldet er genau diese zwei Stellen als `ambient_clock` — und die
    beiden `datetime.now(...)`-Aufrufe MIT Zone nicht.

    Wirkungsnachweis fuer Muster A, ausserhalb von `src/output/`. Der
    `kind`-Wert wird woertlich geprueft (AC-7): eine blosse `assert found`-
    Summe wuerde einen lautlos leerlaufenden Muster-A-Detektor verdecken,
    solange Muster B noch Funde liefert.
    """
    services_like = tmp_path / "src" / "services"
    services_like.mkdir(parents=True)
    bad_file = services_like / "synthetic_decision_clock.py"
    bad_file.write_text(
        "from datetime import date, datetime\n"
        "\n"
        "def faellig_heute():\n"
        "    return date.today()\n"
        "\n"
        "def naechster_lauf():\n"
        "    return datetime.now()\n"
        "\n"
        "def mit_zone_keyword(zone):\n"
        "    return datetime.now(tz=zone)\n"
        "\n"
        "def mit_zone_positional(zone):\n"
        "    return datetime.now(zone)\n",
        encoding="utf-8",
    )
    found = _find_violations(bad_file)
    assert len(found) == 2, (
        f"erwartete 2 Funde (date.today() + datetime.now() ohne tz), gefunden "
        f"{len(found)}: {found}"
    )
    assert set(found.values()) == {_KIND_AMBIENT_CLOCK}, (
        f"erwartete ausschliesslich Fundart {_KIND_AMBIENT_CLOCK!r}, "
        f"gefunden: {sorted(set(found.values()))}"
    )
    assert {_scope_of(k) for k in found} == {"faellig_heute", "naechster_lauf"}, (
        "Muster A haengt an den falschen Funktionen — erwartet "
        f"faellig_heute + naechster_lauf, gefunden: {sorted(found)}"
    )


def test_scanner_detects_hardcoded_non_utc_zone_in_synthetic_api_file(tmp_path):
    """GIVEN eine synthetische Datei unter einem `api/`-artigen Pfad mit
    `ZoneInfo("Europe/Vienna")`
    WHEN der Scanner laeuft
    THEN meldet er die Stelle als `hardcoded_non_utc_zone`.

    Wirkungsnachweis fuer Muster B, ausserhalb von `src/output/` und
    ausserhalb der bisherigen Mid-Body-Rueckfallformen (BoolOp/getattr/If/
    IfExp): eine schlichte Zuweisung im Funktionsrumpf ist bislang unsichtbar.
    Auch hier wird der `kind`-Wert woertlich geprueft (AC-7).
    """
    api_like = tmp_path / "api" / "routers"
    api_like.mkdir(parents=True)
    bad_file = api_like / "synthetic_decision_zone.py"
    bad_file.write_text(
        "from zoneinfo import ZoneInfo\n"
        "\n"
        "def fensterbeginn():\n"
        "    zone = ZoneInfo('Europe/Vienna')\n"
        "    return zone\n",
        encoding="utf-8",
    )
    found = _find_violations(bad_file)
    assert len(found) == 1, (
        f"erwartete 1 Fund (ZoneInfo('Europe/Vienna')), gefunden {len(found)}: {found}"
    )
    assert set(found.values()) == {_KIND_HARDCODED_NON_UTC_ZONE}, (
        f"erwartete Fundart {_KIND_HARDCODED_NON_UTC_ZONE!r}, "
        f"gefunden: {sorted(set(found.values()))}"
    )
    assert {_scope_of(k) for k in found} == {"fensterbeginn"}, (
        f"Muster B haengt an der falschen Funktion: {sorted(found)}"
    )


def test_scanner_ignores_utc_zone_literal_but_still_flags_the_guessed_zone(tmp_path):
    """GIVEN eine synthetische Datei, die BEIDES enthaelt — ein geratenes
    Nicht-UTC-Zonen-Literal und ein `ZoneInfo("UTC")`
    WHEN der Scanner laeuft
    THEN meldet er genau EINEN Fund, und zwar das geratene Literal.

    Gegenprobe zu E1 als DIFFERENZ, nicht als blosses "UTC wird nicht
    gefangen": letzteres waere heute schon gruen, weil ueberhaupt nichts
    gefangen wird — ein unfehlbarer Test. Nach Hausnorm #1345 ist ein naiver
    Zeitstempel UTC; bekaempft wird die GERATENE Ortszone, nicht UTC.
    """
    api_like = tmp_path / "api" / "routers"
    api_like.mkdir(parents=True)
    mixed_file = api_like / "synthetic_utc_vs_guessed.py"
    mixed_file.write_text(
        "from zoneinfo import ZoneInfo\n"
        "\n"
        "def geratene_zone():\n"
        "    return ZoneInfo('Europe/Rome')\n"
        "\n"
        "def ehrliche_weltzeit():\n"
        "    return ZoneInfo('UTC')\n",
        encoding="utf-8",
    )
    found = _find_violations(mixed_file)
    assert len(found) == 1, (
        "erwartete genau 1 Fund (nur das geratene Nicht-UTC-Literal), gefunden "
        f"{len(found)}: {found}"
    )
    assert {_scope_of(k) for k in found} == {"geratene_zone"}, (
        "der einzige Fund muss das GERATENE Literal sein, nicht ZoneInfo('UTC'): "
        f"{sorted(found)}"
    )
    assert set(found.values()) == {_KIND_HARDCODED_NON_UTC_ZONE}, (
        f"erwartete Fundart {_KIND_HARDCODED_NON_UTC_ZONE!r}, "
        f"gefunden: {sorted(set(found.values()))}"
    )


def test_scanner_ignores_utcnow_but_still_flags_the_naive_now(tmp_path):
    """GIVEN eine synthetische Datei, die BEIDES enthaelt — `datetime.now()`
    ohne Zone und `datetime.utcnow()`
    WHEN der Scanner laeuft
    THEN meldet er genau EINEN Fund, und zwar `datetime.now()`.

    Gegenprobe zu E2 als DIFFERENZ (s. Test darueber). `.utcnow()` liefert
    AUSDRUECKLICH Weltzeit, `.now()`/`.today()` liefern STILL Prozess-
    Lokalzeit — eine andere Fehlerklasse. Dass `.utcnow()` seit Python 3.12
    veraltet ist, ist Modernisierungsarbeit, kein Zeitzonen-Bug.
    """
    services_like = tmp_path / "src" / "services"
    services_like.mkdir(parents=True)
    mixed_file = services_like / "synthetic_now_vs_utcnow.py"
    mixed_file.write_text(
        "from datetime import datetime\n"
        "\n"
        "def prozess_lokalzeit():\n"
        "    return datetime.now()\n"
        "\n"
        "def ausdrueckliche_weltzeit():\n"
        "    return datetime.utcnow()\n",
        encoding="utf-8",
    )
    found = _find_violations(mixed_file)
    assert len(found) == 1, (
        "erwartete genau 1 Fund (nur datetime.now() ohne tz), gefunden "
        f"{len(found)}: {found}"
    )
    assert {_scope_of(k) for k in found} == {"prozess_lokalzeit"}, (
        "der einzige Fund muss datetime.now() sein, nicht datetime.utcnow(): "
        f"{sorted(found)}"
    )
    assert set(found.values()) == {_KIND_AMBIENT_CLOCK}, (
        f"erwartete Fundart {_KIND_AMBIENT_CLOCK!r}, "
        f"gefunden: {sorted(set(found.values()))}"
    )


def test_module_level_zone_literal_finding_names_the_module_scope(tmp_path):
    """GIVEN ein `VIENNA = ZoneInfo("Europe/Vienna")` auf MODULEBENE, ausserhalb
    jeder Funktion, unter einem `src/services/`-artigen Pfad
    WHEN der Scanner laeuft
    THEN traegt der Fundschlüssel `_MODULE_SCOPE` als Funktionsanteil, im
    selben Format `"pfad::funktion::ordinal"` wie jeder andere Fund.

    Analog `test_timezone_guard_finding_names_the_enclosing_function` im
    Meta-Waechter: ein Fund, der seinen Ort nicht benennen kann, ist beim
    Eintragen in KNOWN_VIOLATIONS nicht wiederzufinden (#1466 AP2).
    """
    services_like = tmp_path / "src" / "services"
    services_like.mkdir(parents=True)
    module_level_file = services_like / "synthetic_module_level_zone.py"
    module_level_file.write_text(
        "from zoneinfo import ZoneInfo\n"
        "\n"
        "VIENNA = ZoneInfo('Europe/Vienna')\n"
        "\n"
        "def fenster():\n"
        "    return VIENNA\n",
        encoding="utf-8",
    )
    found = _find_violations(module_level_file)
    assert len(found) == 1, (
        f"erwartete 1 Modulebene-Fund, gefunden {len(found)}: {found}"
    )
    key = next(iter(found))
    assert key.endswith(f"::{_MODULE_SCOPE}::0"), (
        f"Modulebene-Fund traegt den falschen Funktionsanteil: {key!r} — "
        f"erwartet wurde '…::{_MODULE_SCOPE}::0'"
    )
    assert found[key] == _KIND_HARDCODED_NON_UTC_ZONE, (
        f"erwartete Fundart {_KIND_HARDCODED_NON_UTC_ZONE!r}, gefunden: {found[key]!r}"
    )


# ---------------------------------------------------------------------------
# Issue #2015 — neue Ausdrucksformen (Referenz-Uhr, Zonen-String, Muster 3)
# und vierte Register-Kategorie OFFEN(#NNNN). Je Form ein roter synthetischer
# Wirkungsnachweis mit woertlich gepruefter Fundart (AC-7-Muster aus #1723)
# plus Gegenprobe, damit ein pauschal meldender Detektor nicht gruen wird.
# ---------------------------------------------------------------------------


def test_scanner_detects_ambient_clock_reference_as_default_factory(tmp_path):
    """GIVEN ``field(default_factory=datetime.now)`` und
    ``field(default_factory=date.today)`` (Referenz, kein Aufruf — C4-65)
    WHEN der Scanner laeuft
    THEN meldet er beide als ``ambient_clock`` — und weder die UTC-Lambda
    noch ``key=obj.now`` eines fremden Objekts."""
    app_like = tmp_path / "src" / "app"
    app_like.mkdir(parents=True)
    bad_file = app_like / "synthetic_model.py"
    bad_file.write_text(
        "from dataclasses import dataclass, field\n"
        "from datetime import date, datetime, timezone\n"
        "\n"
        "@dataclass\n"
        "class Modell:\n"
        "    def angelegt(self):\n"
        "        return field(default_factory=datetime.now)\n"
        "\n"
        "    def tag(self):\n"
        "        return field(default_factory=date.today)\n"
        "\n"
        "    def richtig(self):\n"
        "        return field(default_factory=lambda: datetime.now(timezone.utc))\n"
        "\n"
        "    def fremd(self, obj):\n"
        "        return sorted([], key=obj.now)\n",
        encoding="utf-8",
    )
    found = _find_violations(bad_file)
    assert set(found.values()) == {_KIND_AMBIENT_CLOCK}, f"Fundarten falsch: {found}"
    assert {_scope_of(k) for k in found} == {"angelegt", "tag"}, (
        f"erwartet genau angelegt + tag, gefunden: {sorted(found)}"
    )


def test_scanner_detects_iana_zone_string_constant(tmp_path):
    """GIVEN ein festes IANA-Zonen-Literal als Modulkonstante und als
    Parameterwert (C4-34)
    WHEN der Scanner laeuft
    THEN meldet er beide als ``hardcoded_non_utc_zone`` — nicht aber
    Docstring-Erwaehnung, String-Anweisung, ``"UTC"`` oder ``"Etc/GMT"``."""
    providers_like = tmp_path / "src" / "providers"
    providers_like.mkdir(parents=True)
    bad_file = providers_like / "synthetic_provider.py"
    bad_file.write_text(
        '"""Fragt in Europe/Vienna an (Prosa, kein Wert)."""\n'
        "\n"
        "REFERENZ_ZONE = 'Europe/Vienna'\n"
        "\n"
        "def anfrage(params):\n"
        "    params['timezone'] = 'America/New_York'\n"
        "    return params\n"
        "\n"
        "def ehrlich(params):\n"
        "    'Europe/Rome als String-Anweisung ist Kommentar.'\n"
        "    params['timezone'] = 'UTC'\n"
        "    params['fallback'] = 'Etc/GMT'\n"
        "    return params\n",
        encoding="utf-8",
    )
    found = _find_violations(bad_file)
    assert set(found.values()) == {_KIND_HARDCODED_NON_UTC_ZONE}, f"Fundarten falsch: {found}"
    assert {_scope_of(k) for k in found} == {_MODULE_SCOPE, "anfrage"}, (
        f"erwartet Modulkonstante + anfrage, gefunden: {sorted(found)}"
    )
    assert len(found) == 2, f"erwartet genau 2 Funde: {found}"


# Je Ausdrucksform von Muster 3 eine eigene Funktion — der Test prueft die
# MENGE der gemeldeten Funktionen, damit jede Form einzeln nachgewiesen ist.
_UTC_CALENDAR_FORMS = {
    "now_utc_zone": "def now_utc_zone():\n    return datetime.now(timezone.utc).date()\n",
    "now_dt_timezone": "def now_dt_timezone():\n    return datetime.now(dt.timezone.utc).hour\n",
    "now_utc_const": "def now_utc_const():\n    return datetime.now(tz=UTC).date()\n",
    "now_zoneinfo_utc": "def now_zoneinfo_utc():\n    return datetime.now(ZoneInfo('UTC')).hour\n",
    "utcnow": "def utcnow():\n    return datetime.utcnow().date()\n",
    "fromtimestamp": "def fromtimestamp(x):\n    return datetime.fromtimestamp(x, timezone.utc).date()\n",
    "astimezone_utc": "def astimezone_utc(ts):\n    return ts.astimezone(timezone.utc).date()\n",
    "replace_tzinfo": "def replace_tzinfo(ts):\n    return ts.replace(tzinfo=timezone.utc).hour\n",
    "to_utc_call": "def to_utc_call(ts):\n    return to_utc(ts).date()\n",
    "timedelta_offset": (
        "def timedelta_offset():\n"
        "    return (datetime.now(timezone.utc) + timedelta(hours=3)).date()\n"
    ),
    "suffix_name": "def suffix_name(now_utc):\n    return now_utc.date()\n",
    "prefix_attr": "def prefix_attr(msg):\n    return msg.utc_received.hour\n",
    # #1697: der UTC-Tag als Vergleichsbasis eines Etappenstarts.
    "assigned_name_1697": (
        "def assigned_name_1697(seg):\n"
        "    jetzt = datetime.now(timezone.utc)\n"
        "    heute = jetzt.date()\n"
        "    return seg.start_time.date() > heute\n"
    ),
    # #1470: UTC-Empfangszeit als Kalendertag.
    "assigned_received_1470": (
        "def assigned_received_1470(ts):\n"
        "    empfangen = datetime.fromtimestamp(ts, tz=timezone.utc)\n"
        "    return empfangen.date().isoformat()\n"
    ),
}


def test_scanner_detects_utc_calendar_field_in_every_expression_form(tmp_path):
    """GIVEN je eine Funktion pro Ausdrucksform von Muster 3 (``.date()``/
    ``.hour`` auf nachweislich UTC-gezontem Ausdruck)
    WHEN der Scanner laeuft
    THEN meldet er JEDE dieser Funktionen als ``utc_calendar_field``."""
    services_like = tmp_path / "src" / "services"
    services_like.mkdir(parents=True)
    bad_file = services_like / "synthetic_utc_calendar.py"
    bad_file.write_text(
        "import datetime as dt\n"
        "from datetime import datetime, timedelta, timezone\n"
        "from zoneinfo import ZoneInfo\n"
        "from utils.timezone import UTC, to_utc\n\n"
        + "\n".join(_UTC_CALENDAR_FORMS.values()),
        encoding="utf-8",
    )
    found = _find_violations(bad_file)
    utc_scopes = {_scope_of(k) for k, v in found.items() if v == _KIND_UTC_CALENDAR_FIELD}
    missing = sorted(set(_UTC_CALENDAR_FORMS) - utc_scopes)
    assert not missing, (
        f"Muster 3 nicht erkannt in den Formen {missing}. Gefunden: {sorted(found.items())}"
    )


def test_scanner_ignores_local_calendar_fields(tmp_path):
    """Gegenprobe zu Muster 3: Kalenderfelder eines ORTSZEIT-Ausdrucks sind
    kein Fund — ``local_dt(x, tz).date()``, ``datetime.now(tz).date()`` mit
    Ortszone, ein Name, der nach der UTC-Zuweisung auf Ortszeit umgesetzt
    wurde, ``.date(x)`` mit Argument und ein UTC-Name aus einer ANDEREN
    Funktion."""
    services_like = tmp_path / "src" / "services"
    services_like.mkdir(parents=True)
    good_file = services_like / "synthetic_local_calendar.py"
    good_file.write_text(
        "from datetime import datetime, timezone\n"
        "from utils.timezone import local_dt\n"
        "\n"
        "def ortstag(x, tz):\n"
        "    return local_dt(x, tz).date()\n"
        "\n"
        "def ortsjetzt(tz):\n"
        "    return datetime.now(tz).hour\n"
        "\n"
        "def umgesetzt(tz):\n"
        "    jetzt = datetime.now(timezone.utc)\n"
        "    jetzt = local_dt(jetzt, tz)\n"
        "    return jetzt.date()\n"
        "\n"
        "def mit_argument(kalender, x):\n"
        "    return kalender.date(x)\n"
        "\n"
        "def anderer_raum():\n"
        "    jetzt = datetime.now(timezone.utc)\n"
        "    return jetzt\n"
        "\n"
        "def fremder_name(jetzt):\n"
        "    return jetzt.date()\n",
        encoding="utf-8",
    )
    found = {k: v for k, v in _find_violations(good_file).items() if v == _KIND_UTC_CALENDAR_FIELD}
    assert not found, f"Ortszeit-Kalenderfelder faelschlich als Muster 3 gemeldet: {found}"


def test_offen_kategorie_braucht_issue_nummer_und_begruendung():
    """GIVEN Registerwerte mit der vierten Kategorie ``OFFEN(#NNNN)``
    WHEN die Kategorie-Pruefung laeuft
    THEN gilt ``OFFEN(#3546) — <Begruendung>`` als gueltig; ohne ``#``, ohne
    Nummer, ohne Klammer oder mit Alibi-Begruendung nicht (Issue #2015)."""
    fixture = {
        "src/x.py::gut::0": "OFFEN(#3546) — UTC-Tag statt Ortstag bei der Etappenwahl.",
        "src/x.py::ohne_raute::0": "OFFEN(3546) — UTC-Tag statt Ortstag bei der Etappenwahl.",
        "src/x.py::ohne_nummer::0": "OFFEN(#) — UTC-Tag statt Ortstag bei der Etappenwahl.",
        "src/x.py::ohne_klammer::0": "OFFEN — UTC-Tag statt Ortstag bei der Etappenwahl.",
        "src/x.py::alibi::0": "OFFEN(#3546) — x",
    }
    befunde = _kategorie_verstoesse(fixture)
    gemeldet = {k for k in fixture if any(k in b for b in befunde)}
    assert gemeldet == set(fixture) - {"src/x.py::gut::0"}, (
        f"Gemeldet: {sorted(gemeldet)}\n" + "\n".join(befunde)
    )


def test_utc_calendar_field_follows_annotated_and_attribute_assignments(tmp_path):
    """GIVEN ``jetzt: datetime = datetime.now(timezone.utc)`` und
    ``self.empfangen = to_utc(ts)`` im selben Funktionsraum
    WHEN danach ``.date()``/``.hour`` darauf gelesen wird
    THEN meldet der Scanner beides als ``utc_calendar_field`` (#2015 F002) —
    nicht aber ``self.empfangen`` nach Umsetzung auf Ortszeit."""
    services_like = tmp_path / "src" / "services"
    services_like.mkdir(parents=True)
    bad_file = services_like / "synthetic_tracked_targets.py"
    bad_file.write_text(
        "from datetime import datetime, timezone\n"
        "from utils.timezone import local_dt, to_utc\n"
        "\n"
        "def annotiert():\n"
        "    jetzt: datetime = datetime.now(timezone.utc)\n"
        "    return jetzt.date()\n"
        "\n"
        "class Eingang:\n"
        "    def attribut(self, ts):\n"
        "        self.empfangen = to_utc(ts)\n"
        "        return self.empfangen.hour\n"
        "\n"
        "    def umgesetzt(self, ts, tz):\n"
        "        self.empfangen = to_utc(ts)\n"
        "        self.empfangen = local_dt(self.empfangen, tz)\n"
        "        return self.empfangen.date()\n",
        encoding="utf-8",
    )
    found = _find_violations(bad_file)
    utc_scopes = {_scope_of(k) for k, v in found.items() if v == _KIND_UTC_CALENDAR_FIELD}
    assert utc_scopes == {"annotiert", "attribut"}, f"gefunden: {sorted(found.items())}"
