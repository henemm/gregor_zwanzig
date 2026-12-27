"""Erkennungs-Kern der Metrik-Listen-Ratsche (Issue #1856, Epic #1435 E7).

SPEC: docs/specs/modules/fix_1856_e7_metrik_listen_waechter.md

Stufe 1 — Entdeckung (``scanne_register_listen``): AST-Scan ueber
``dict``/``set``/``list``/``tuple``. Eine Sammlung gilt als Register-Liste,
wenn sie >= 2 verschiedene konstante String-Elemente hat und ALLE davon
Register-Kennungen sind. Bei ``dict`` zaehlen Schluessel und Werte getrennt —
eine Uebersetzungstabelle INS Register traegt die Kennungen als Werte.

Stufe 2 — Gueltigkeit (``REGISTERED_LISTS``, ``pruefe_registrierte_liste``):
jede registrierte Liste wird ueber ihren NAMEN aufgeloest und ihre Kennungen
UNGEFILTERT gegen ``_METRICS`` geprueft.

🔴 Stufe 2 haengt bewusst nicht an der Quote aus Stufe 1. Haengte sie daran,
kippte ein einzelner Tippfehler die Liste aus der Prueffmenge — und der
Waechter schwiege genau dort, wo er reden soll. ``_literal`` gibt deshalb
zurueck, was im Quelltext STEHT, nicht was das Register kennt.

Bauprinzipien (E3b-Ratsche): echter AST statt Regex · Soll-Kennungen aus dem
Register statt von Hand · Nichtstun ist kein Bestehen · Pruefling aus DIESEM
Arbeitsbaum (#1409, ``parents[2]``).

Grenzen (Spec „Known Limitations"):

* ``if metric_id == "…"``-Ketten und Comprehensions bleiben unsichtbar. Dazu
  zaehlt ``if metric_id in ("wind", "gust")``: ein Tupel rechts von ``in``
  ordnet nichts je Groesse ZU, es prueft Zugehoerigkeit — keine Festlegung im
  Sinne von AC-2. Wuerde es gemeldet, braeuchten fuenf harmlose Stellen ein
  Fluchtventil, und eine Ausnahmeliste aus Rauschen entwertet die echten
  Eintraege. Ausgeschlossen wird strukturell (Elternknoten ``ast.Compare``
  mit ``ast.In``), nicht per Namensheuristik.
* Quote 0 % bleibt unsichtbar (Pruefstein ``HAZARD_SMS_SYMBOLS``, 0/10):
  Falsch-Positive sind schlimmer als eine Restluecke.
* ``_literal`` sieht nur Literale, keine zur Laufzeit berechnete Sammlung.
  Zwei Registrierungen lesen deshalb das ECHTE Objekt statt des Literals:
  ``METRIC_PRIORITY`` (dort zaehlt der Laufzeitstand fuer die
  Vollstaendigkeit); ``HOURLY_EXCLUSION_REASON`` (#1728 S1) ist mit #3819
  entfallen. Die uebrigen bleiben literal —
  Laufzeit-Lesen fuer alle hiesse, den Wirksamkeitsnachweis gegen ERFUNDENE
  Eingaben aufzugeben: eine Wegwerf-Datei laesst sich scannen, aber nicht
  importieren.
* Sind bei einem ``dict`` BEIDE Seiten vollstaendig Kennungen, meldet Stufe 1
  nur die Schluesselseite (``_scanne_datei`` bricht nach der ersten
  qualifizierenden Seite ab). Bewusst so: keine reale Registrierung hat diese
  Form, und zwei Fundstellen je Sammlung verdoppelten die Registrierung jeder
  gewoehnlichen Tabelle. Wer eine solche Tabelle anlegt, registriert die
  Werteseite ausdruecklich — Stufe 2 prueft sie dann unabhaengig vom Scan.

Regel-Budget (CLAUDE.md): Pruefdatum 2026-11-15.
"""
from __future__ import annotations

import ast
import io
import re
import tokenize
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Callable, Iterable, Iterator, Mapping, Optional

from app.metric_catalog import (
    _METRICS, AMPEL_METRIC_IDS, OUTLOOK_FRIENDLY_CAPABLE, SMS_MULTI_SYMBOLS_BY_METRIC,
    get_all_metrics,
)
from output.renderers.channel_layout import METRIC_PRIORITY

REPO_ROOT = Path(__file__).resolve().parents[2]

#: Soll-Menge: alle 32 Registereinheiten (28 vor #1728 S1). NICHT
#: ``get_all_metrics()`` (29) — dessen ``selectable=False``-Filter wirft
#: ``cape``, ``confidence`` und ``temperature_cold`` weg, die dann
#: faelschlich als unbekannt gaelten.
KENNUNGEN: frozenset[str] = frozenset(m.id for m in _METRICS)

MARKER = "gz-fremdvokabular:"
MINDEST_BEGRUENDUNG = 15
MINDEST_ELEMENTE = 2
TICKET = re.compile(r"#\d+")


@dataclass(frozen=True)
class Fundstelle:
    """Eine Sammlung, die nach Wettergroesse schluesselt."""

    datei: Path
    zeile: int
    seite: str                          # "schluessel" | "wert" | "element"
    kennungen: tuple[str, ...]
    name: Optional[str] = None
    freigestellt: Optional[str] = None  # Begruendung aus dem Fluchtventil

    @property
    def schluessel(self) -> str:
        """Registrierungs-Schluessel: Modulname + Name der Sammlung."""
        return f"{self.datei.stem}.{self.name}"

    def __str__(self) -> str:
        try:
            pfad = self.datei.resolve().relative_to(REPO_ROOT).as_posix()
        except ValueError:
            pfad = str(self.datei)
        return f"{pfad}:{self.zeile} {self.name or '<unbenannt>'} [{self.seite}]"

def _seiten(knoten: ast.AST) -> list[tuple[str, list[str]]]:
    """Die getrennt zu zaehlenden Seiten einer Sammlung."""
    def konstant(teile: Iterable[Optional[ast.expr]]) -> list[str]:
        return [t.value for t in teile
                if isinstance(t, ast.Constant) and isinstance(t.value, str)]
    if isinstance(knoten, ast.Dict):
        return [("schluessel", konstant(knoten.keys)),
                ("wert", konstant(knoten.values))]
    if isinstance(knoten, (ast.Set, ast.List, ast.Tuple)):
        return [("element", konstant(knoten.elts))]
    return []

def _benennung(baum: ast.AST) -> dict[int, tuple[str, int]]:
    """Knoten-Id -> (Name, Zeile). Steigt durch Sammlungen, Aufrufe und
    ``lambda`` hindurch ab, damit auch verschachtelte Listen einen sprechenden
    Namen tragen (``WEATHER_TEMPLATES['wandern']['metrics']``)."""
    treffer: dict[int, tuple[str, int]] = {}

    def vergib(knoten: ast.AST, name: str, zeile: int) -> None:
        treffer.setdefault(id(knoten), (name, zeile))
        if isinstance(knoten, ast.Dict):
            for schl, wert in zip(knoten.keys, knoten.values):
                if schl is not None:
                    vergib(wert, f"{name}[{ast.unparse(schl)}]", wert.lineno)
        elif isinstance(knoten, (ast.List, ast.Tuple, ast.Set)):
            for nr, teil in enumerate(knoten.elts):
                vergib(teil, f"{name}[{nr}]", teil.lineno)
        elif isinstance(knoten, ast.Call):
            for arg in knoten.args:
                vergib(arg, name, arg.lineno)
            for kw in knoten.keywords:
                vergib(kw.value, name if kw.arg is None else f"{name}.{kw.arg}",
                       kw.value.lineno)
        elif isinstance(knoten, ast.Lambda):
            vergib(knoten.body, name, knoten.body.lineno)

    for anw in ast.walk(baum):
        ziel = None
        if (isinstance(anw, ast.Assign) and len(anw.targets) == 1
                and isinstance(anw.targets[0], ast.Name)):
            ziel = anw.targets[0].id
        elif isinstance(anw, ast.AnnAssign) and isinstance(anw.target, ast.Name):
            ziel = anw.target.id
        if ziel is not None and anw.value is not None:
            vergib(anw.value, ziel, anw.lineno)
    return treffer

def _mitglieds_operanden(baum: ast.AST) -> set[int]:
    """Ids der Literale rechts von ``in``/``not in`` — Zugehoerigkeitspruefung,
    keine Festlegung je Groesse (s. Modul-Docstring, Grenzen)."""
    ids: set[int] = set()
    for knoten in ast.walk(baum):
        if isinstance(knoten, ast.Compare) and any(
                isinstance(op, (ast.In, ast.NotIn)) for op in knoten.ops):
            ids.update(id(v) for v in knoten.comparators)
    return ids

def _kommentare(quelltext: str) -> dict[int, tuple[str, bool]]:
    """Zeile -> (Kommentartext, steht allein auf der Zeile)."""
    zeilen = quelltext.splitlines()
    gefunden: dict[int, tuple[str, bool]] = {}
    try:
        for tok in tokenize.generate_tokens(io.StringIO(quelltext).readline):
            if tok.type == tokenize.COMMENT:
                nr, spalte = tok.start
                vorspann = zeilen[nr - 1][:spalte] if nr <= len(zeilen) else ""
                gefunden[nr] = (tok.string, not vorspann.strip())
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return {}
    return gefunden

def _begruendung(kommentar: str) -> Optional[str]:
    if MARKER not in kommentar:
        return None
    text = kommentar.split(MARKER, 1)[1].strip()
    return text if len(text) >= MINDEST_BEGRUENDUNG else None

def _freistellung(kommentare: dict[int, tuple[str, bool]],
                  von: int, bis: int) -> Optional[str]:
    """``# gz-fremdvokabular:`` AN der Fundstelle oder im zusammenhaengenden
    Kommentarblock DIREKT darueber — nicht als Umgebungsfenster. Sonst stellte
    ein Kommentar alles frei, was zufaellig in der Naehe steht (in
    ``metric_catalog.py`` liegen sieben Register-Listen dicht beieinander)."""
    for nr in range(von, bis + 1):
        eintrag = kommentare.get(nr)
        if eintrag and (grund := _begruendung(eintrag[0])):
            return grund
    nr = von - 1
    while (eintrag := kommentare.get(nr)) is not None and eintrag[1]:
        if grund := _begruendung(eintrag[0]):
            return grund
        nr -= 1
    return None

def _python_dateien(wurzeln: Iterable[Path | str]) -> Iterator[Path]:
    """``wurzeln`` sind Verzeichnisse ODER einzelne Dateien."""
    for wurzel in wurzeln:
        pfad = Path(wurzel)
        if pfad.is_dir():
            yield from sorted(pfad.rglob("*.py"))
        elif pfad.suffix == ".py":
            yield pfad

def _scanne_datei(pfad: Path) -> list[Fundstelle]:
    quelltext = pfad.read_text(encoding="utf-8")
    baum = ast.parse(quelltext, filename=str(pfad))
    namen, bedingungen = _benennung(baum), _mitglieds_operanden(baum)
    kommentare = _kommentare(quelltext)
    funde: list[Fundstelle] = []
    for knoten in ast.walk(baum):
        if id(knoten) in bedingungen:
            continue
        for seite, strings in _seiten(knoten):
            kennungen = set(strings)
            if len(kennungen) < MINDEST_ELEMENTE or not kennungen <= KENNUNGEN:
                continue
            name, zeile = namen.get(id(knoten), (None, knoten.lineno))
            funde.append(Fundstelle(
                datei=pfad, zeile=zeile, seite=seite,
                kennungen=tuple(sorted(kennungen)), name=name,
                freigestellt=_freistellung(kommentare, min(zeile, knoten.lineno),
                                           knoten.end_lineno or knoten.lineno)))
            break  # Schluesselseite hat Vorrang vor der Wertseite
    return funde

def scanne_register_listen(wurzeln: Iterable[Path | str]) -> list[Fundstelle]:
    """Alle Sammlungen unter ``wurzeln``, die nach Wettergroesse schluesseln —
    einschliesslich der registrierten und der freigestellten."""
    funde: list[Fundstelle] = []
    for pfad in _python_dateien(wurzeln):
        funde.extend(_scanne_datei(pfad))
    return funde


@dataclass(frozen=True)
class RegisteredList:
    """Eine bekannte Register-Liste und wie ihre Kennungen zu lesen sind."""

    ist: Callable[[], set[str]]
    ort: str
    soll_vollstaendig: Optional[Callable[[], set[str]]] = None
    fehlend_erlaubt: frozenset[str] = frozenset()
    begruendung: str = ""

_CACHE: dict[Path, tuple[dict[int, tuple[str, int]], ast.AST]] = {}

def _literal(pfad: Path, name: str, seite: str) -> tuple[list[str], int]:
    """Die konstanten Strings der benannten Sammlung — UNGEFILTERT.

    Aufgeloest wird ueber den NAMEN, nie ueber die Quote aus Stufe 1: nur so
    faellt ein Tippfehler auf, statt die Liste aus der Prueffmenge zu kippen.
    Steht derselbe Name mehrfach in einer Datei (zwei Funktionen, dieselbe
    lokale Tabelle), werden ALLE Vorkommen zusammengefasst — sonst bliebe das
    zweite unter demselben Schluessel ungeprueft.
    """
    if pfad not in _CACHE:
        baum = ast.parse(pfad.read_text(encoding="utf-8"), filename=str(pfad))
        _CACHE[pfad] = (_benennung(baum), baum)
    namen, baum = _CACHE[pfad]
    strings: list[str] = []
    zeile: Optional[int] = None
    for knoten in ast.walk(baum):
        treffer = namen.get(id(knoten))
        if treffer is None or treffer[0] != name:
            continue
        for gefunden, gelesen in _seiten(knoten):
            if gefunden == seite:
                strings += gelesen
                zeile = treffer[1] if zeile is None else zeile
    if zeile is None:
        raise LookupError(f"{name!r} ({seite}) steht nicht mehr in {pfad.name} "
                          "— umbenannt oder geloescht?")
    return strings, zeile

# Alle Fundstellen des AC-2-Scans (nachgemessen 2026-08-15 NACH #1728 S3:
# 46 in 12 Dateien unter src/ + api/; vor S3 waren es 42 — die vier
# Tagesrichtungs-Regelzeilen wurden erst sichtbar, als das Auswertungswort
# aus ``_DERIVED_METRIC_RULES`` fiel). Hier stehen 44 davon, die beiden
# uebrigen (``METRIC_PRIORITY``, ``HOURLY_EXCLUSION_REASON``) stehen unten als
# Laufzeit-Eintraege — zusammen 46 Registrierungen fuer 46 Fundstellen, 1:1;
# eigenstaendige Sammlungen 34 (``WEATHER_TEMPLATES`` 7,
# ``_ALERT_METRIC_TO_CATALOG_ID`` 2 und ``_DERIVED_METRIC_RULES`` 6 Zeilen
# gehoeren je zu einer).
# Nachtrag #2792 S1c-1: ``ampel.AMPEL_LESER`` kam als 47. Fundstelle hinzu
# (literal, damit 45 hier + 2 Laufzeit-Eintraege).
# Datei, Name, geprueffte Seite — je Fundstelle EINE Zeile; die Aufloesung
# macht ``_literal`` generisch. Die Seite ist fachlich verschieden:
# "schluessel"/"element" = die Kennung STEHT dort; "wert" = Uebersetzung INS
# Register, deren Schluessel bewusst fremdes Vokabular sind (``col_key``,
# ``frontend_key``) und deshalb NIE geprueft werden.
_R = "src/output/renderers/"
_BESTAND: tuple[tuple[str, str, str], ...] = (
    # Issue #2792 S1c-1: AMPEL_LESER = Metriken, die vor dem Umschalten eine
    # Ampelfarbe tragen (Katalog-Kennungen aus _METRICS).
    ("src/app/ampel.py", "AMPEL_LESER", "element"),
    # Issue #2799 S7a1: benannte Bestandsausnahmen je Faerbe-Stelle.
    ("src/app/ampel.py", "AMPEL_BESTANDSAUSNAHMEN['stundentabelle']", "element"),
    # Issue #2799 S7b1a: Metriken mit relativ (Offset zur Bezugshoehe)
    # gespeicherten Grenzen (Katalog-Kennungen aus _METRICS).
    ("src/app/ampel.py", "AMPEL_RELATIV", "element"),
    ("src/app/ampel.py", "AMPEL_OHNE_STUNDE", "element"),  # Issue #3945
    # Issue #4096: Grundauswahl der Tages-Summe und abgeleitete Groessen
    # stehen im Katalog (vormals Literal in loader.py ``report_config.
    # daily_summary_metrics`` / models.py ``default_factory`` und
    # ``loader._DERIVED_METRIC_RULES``); Loader und Modell lesen sie nur noch.
    ("src/app/metric_catalog.py", "TAGES_SUMME_GRUNDAUSWAHL", "element"),
    # #1728 S1/S3: je Regel-Zeile eine Fundstelle. Bis S3 trugen die vier
    # Tagesrichtungs-Zeilen ([2]..[5]) neben den Kennungen ein Auswertungswort
    # ("min"/"max") und blieben damit beiden Stufen verborgen (Quote-Grenze,
    # s. Modul-Docstring). Mit S3 DEC-1 ist ``MetricConfig.aggregations``
    # abgeschafft, alle sechs Zeilen fuehren nur noch Kennungen — alle sechs
    # sind deshalb registriert.
    ("src/app/metric_catalog.py", "ABGELEITETE_GROESSEN[0]", "element"),
    ("src/app/metric_catalog.py", "ABGELEITETE_GROESSEN[1]", "element"),
    ("src/app/metric_catalog.py", "ABGELEITETE_GROESSEN[2]", "element"),
    ("src/app/metric_catalog.py", "ABGELEITETE_GROESSEN[3]", "element"),
    ("src/app/metric_catalog.py", "ABGELEITETE_GROESSEN[4]", "element"),
    ("src/app/metric_catalog.py", "ABGELEITETE_GROESSEN[5]", "element"),
    ("src/app/metric_catalog.py", "SMS_NULLFORM_METRIC_IDS", "element"),
    ("src/app/metric_catalog.py", "_SMS_SYMBOL_METRIC_IDS", "element"),
    ("src/app/metric_catalog.py", "SMS_SYMBOL_GRAMMAR", "schluessel"),
    # Fix #1887 E6 Scheibe A: SMS_MULTI_SYMBOLS_BY_METRIC wird zur
    # Dict-Comprehension ueber MetricDefinition.sms_multi_symbols -- eine
    # Comprehension liefert in ``_seiten()`` keine konstanten Strings mehr.
    # Registrierung wandert deshalb unten zum Laufzeit-Eintrag (Muster
    # METRIC_PRIORITY/HOURLY_EXCLUSION_REASON).
    ("src/app/metric_catalog.py", "COMPACT_LABEL_EXCEPTIONS", "schluessel"),
    # Issue #3156: OUTLOOK_FRIENDLY_CAPABLE ist kein Literal mehr, sondern aus
    # STELLEN_ZWEI_FORMEN abgeleitet -- Laufzeit-Eintrag unten.
    # Issue #3816 (#3260 S5): SMS_FORMAT_MODE_METRIC_IDS (#2422 S6) entfallen --
    # die SMS hat keine Formwahl mehr, Bewoelkung steht dort immer als Zahl.
    # Issue #3122 (Spec feat_3122_was_steht_wo Nr. 4/5): EINE Quelle fuer
    # Roh/Einfach je Stelle der Tabelle "Was steht wo" und die Fenstergroessen
    # ohne Stundenwert (gesperrte Stellen). Deckung mit den alten Listen:
    # tests/tdd/test_katalog_stellen_formen.py.
    # Issue #3260 S1b (ADR-0127): STELLEN_ZWEI_FORMEN ist jetzt aus
    # STELLEN_FORMEN abgeleitet; die Form je Stelle, die Wortskala und die
    # Stunden-Marke sind die Katalog-Quellen.
    ("src/app/metric_catalog.py", "STELLEN_FORMEN", "schluessel"),
    ("src/app/metric_catalog.py", "WORTSKALA", "schluessel"),
    ("src/app/metric_catalog.py", "STUNDEN_MARKE", "element"),
    # Issue #4039 (S6d3a, #4017): Null-Regel der Trip-SMS-Stundenwerte im Katalog.
    ("src/app/metric_catalog.py", "STUNDENWERT_NUR_UEBER_NULL", "element"),
    # Issue #4040 (S6d3b, #4017): Null-Regel der Trip-Adapter-Zeilen im Katalog.
    ("src/app/metric_catalog.py", "ANZEIGE_NUR_UEBER_NULL", "element"),
    # Issue #4041 (S6d3c, #4017): plausible Bereiche der Tageswerte im Katalog.
    ("src/app/metric_catalog.py", "PLAUSIBEL_BEREICH", "schluessel"),
    # Issue #4092: Rang, Klasse, Aggregation und Form der Trip-Mail-Pillen im
    # Katalog (vorher vier Listen in email/helpers.py).
    ("src/app/metric_catalog.py", "_PILLE", "schluessel"),
    # Issue #4093: Spalten der Mails im Katalog (vorher OUTLOOK_FIXED_METRIC_IDS,
    # _COL_KEY_TO_METRIC_ID, _HOUR_FMT_OVERRIDES/_HOUR_SEV_OVERRIDES,
    # FRONTEND_TO_HOURLY_METRIC_ID, HOURLY_DEFAULT_METRIC_IDS).
    ("src/app/metric_catalog.py", "_MAIL_SPALTE", "schluessel"),
    ("src/app/metric_catalog.py", "_STUNDEN_ALT_SCHLUESSEL", "wert"),
    # Issue #4043 (S6d3e, #4017): Grenzen der Vortags-Zeile (Altweg) und des
    # Trend-Hinweises im Katalog.
    ("src/app/metric_catalog.py", "VORTAG_ALTWEG_SPUERBAR_UEBER", "schluessel"),
    ("src/app/metric_catalog.py", "TREND_NOTIZ_UEBER", "schluessel"),
    # Issue #4044 (S6d3f, #4017): Grenzen der Detail-Knoepfe im Katalog.
    ("src/app/metric_catalog.py", "AUFKLAPPEN_AB", "schluessel"),
    ("src/app/metric_catalog.py", "FENSTER_METRIC_IDS", "element"),
    ("src/app/metric_catalog.py", "WEATHER_TEMPLATES['alpen-trekking']['metrics']", "element"),
    ("src/app/metric_catalog.py", "WEATHER_TEMPLATES['wandern']['metrics']", "element"),
    ("src/app/metric_catalog.py", "WEATHER_TEMPLATES['skitouren']['metrics']", "element"),
    ("src/app/metric_catalog.py", "WEATHER_TEMPLATES['wintersport']['metrics']", "element"),
    ("src/app/metric_catalog.py", "WEATHER_TEMPLATES['radtour']['metrics']", "element"),
    ("src/app/metric_catalog.py", "WEATHER_TEMPLATES['wassersport']['metrics']", "element"),
    ("src/app/metric_catalog.py", "WEATHER_TEMPLATES['allgemein']['metrics']", "element"),
    # Issue #3819 (#3260 S6c, ADR-0127): ``channel_layout.VISIBILITY_GATE_IDS``
    # und ``email.helpers.NO_HOURLY_COLUMN_METRIC_IDS`` sind Aliase auf
    # ``metric_catalog.FENSTER_METRIC_IDS`` (oben registriert),
    # ``compare_hourly_metric_ids.HOURLY_EXCLUDED_METRIC_IDS`` ist ueber
    # ``stellen_sperre`` abgeleitet, ``HOURLY_EXCLUSION_REASON`` entfiel --
    # alle vier ausgetragen.
    # #4093: ``FRONTEND_TO_HOURLY_METRIC_ID`` und ``HOURLY_DEFAULT_METRIC_IDS``
    # sind aus dem Katalog abgeleitet (``_MAIL_SPALTE``) -- ausgetragen.
    # Issue #2992: ``RENDERER_TO_TRIP_METRIC_ID`` entfiel -- die Trip-ID je
    # Satz-Zeile wird aus dem Vergleichs-Katalog abgeleitet
    # (``renderer_to_trip_metric_id``); ``SUMMARY_SENTENCE_RENDERER_IDS`` traegt
    # Renderer-IDs, keine Register-Kennungen.
    # Issue #2049: `_FRIENDLY_CLOUD_IDS` entfiel mit #3260 S1b (Form aus dem
    # Katalog, ADR-0127).
    # #4093: ``_HOUR_FMT_OVERRIDES``/``_HOUR_SEV_OVERRIDES`` werden aus den
    # Katalog-Formen gebaut (``stunden_form``/``stunden_stufen_form``) -- ausgetragen.
    # Issue #3156: ``compare_html._FRIENDLY_AMPEL_METRIC_IDS`` und
    # ``helpers._AMPEL_CAPABLE_METRIC_IDS`` sind keine eigenen Listen mehr,
    # sondern Aliase auf ``metric_catalog.AMPEL_METRIC_IDS`` (Laufzeit-Eintrag
    # unten) -- ausgetragen.
    # #2136/#4093: die sechs festen Ausblick-Groessen (Pfad 1) kommen aus
    # ``ausblick_rang`` im Katalog -- ausgetragen.
    # #4078: ``_AMPEL_KEY_TO_METRIC_ID`` entfiel (``get_metric_by_col_key(key).id``
    # in ``metric_format._z_wind``) -- ausgetragen.
    # #4092: ``_PILL_CATALOG_ORDER`` (aus ``metric_format.pille_reihenfolge``),
    # ``_PILL_CLASS1``/``_PILL_CLASS2`` und ``_AGGREGATION_PILL_METRICS``
    # entfielen -- Katalog-Eigenschaften ``pille_*`` (ausgetragen).
    # Issue #2792 S1c-4b (E1): ``_id_to_sms_symbol`` diente nur dem
    # ``sms_threshold``-Nachschlag in ``format_trend_tokens`` und ist mit ihm
    # entfallen. Issue #2799 S7a1: ``AMPEL_METRIK_JE_KUERZEL`` ist kein
    # Literal mehr, sondern ``ampel_metrik_je_kuerzel()`` (Umkehrung von
    # ``SMS_SYMBOL_BY_METRIC`` ueber ``faerbt_an("sms", …)``) -- ausgetragen.
    # Nachtrag VS: Invers-Min-Kuerzel (VS/TF) -> Ampel-Metrik -- seit #4095
    # Katalog-Eigenschaft ``invers_min_ampel`` (Liste ausgetragen).
    # #4094: ``alert/render._AMPEL_SEITEN_LABEL`` (#2793 S2b) entfiel --
    # Katalog-Eigenschaft ``ampel_seite_label`` (ausgetragen).
    # #4093: ``_COL_KEY_TO_METRIC_ID`` entfiel (``metric_format.metrik_zu_spalte``).
    # Issue #2799 S7a1: ``_FALLBACK_COL_KEY_TO_METRIC_ID`` entfiel -- die
    # Rueckfall-Toenung leitet aus Katalog-``col_key`` und
    # ``faerbt_an("stundentabelle", …)`` ab (``_stundentabelle_metrik``).
    # Issue #1927 Wiedereroeffnung (v1.1, Spec fix_1927_risk_dot_kombi_regel.md):
    # drei neue Fundstellen. ``_PAIR_WATCH_ESCALATIONS`` ist eine 3-Tupel-Liste
    # von Metrik-Paaren; jedes Paar-Tupel qualifiziert einzeln als Sammlung
    # (Muster ``_DERIVED_METRIC_RULES`` oben), das mittlere Paar hat als
    # zweites Element selbst ein Alternativ-Tupel ([1][1]).
    ("src/output/metric_format.py", "_PAIR_WATCH_ESCALATIONS[0]", "element"),
    ("src/output/metric_format.py", "_PAIR_WATCH_ESCALATIONS[1][1]", "element"),
    ("src/output/metric_format.py", "_PAIR_WATCH_ESCALATIONS[2]", "element"),
    # #3260 S3b2: von html.py::_row_risk (``severities``-Dict) nach
    # metric_format.py::zeilen_stufe umgezogen; die Metrikmenge, die
    # ``escalate_pair_watch`` dort konsumiert, steht in diesen zwei Tupeln.
    ("src/output/metric_format.py", "_ZEILEN_METRIKEN", "element"),
    ("src/output/metric_format.py", "_PAAR_PARTNER", "element"),
    # Issue #4095: ``day_comparison._METRIC_ID_TO_ENTRY_ATTR``/``_DIRECTION_METRICS``/
    # ``_DISPLAY_SALIENCE_OVERRIDES`` und ``trip_command_processor.
    # _DRILLDOWN_TOKEN_METRIC`` sind Katalog-Eigenschaften (``vortag_feld``,
    # ``vortag_salienz``, ``drilldown_token``) -- ausgetragen. Die zwei
    # Mehrfach-Tupel von ``_ALERT_METRIC_TO_CATALOG_ID`` stehen jetzt in der
    # Katalog-Tabelle ``ALARM_KATALOG_IDS`` (Kennungs-Pruefung dort).
    ("src/app/metric_catalog.py", "ALARM_KATALOG_IDS['temperature_min']", "element"),
    ("src/app/metric_catalog.py", "ALARM_KATALOG_IDS['snow_line']", "element"),
)

def _registriere(pfad_rel: str, name: str, seite: str) -> RegisteredList:
    pfad = REPO_ROOT / pfad_rel
    try:
        ort = f"{pfad_rel}:{_literal(pfad, name, seite)[1]}"
    except LookupError:
        ort = pfad_rel
    return RegisteredList(ist=lambda: set(_literal(pfad, name, seite)[0]), ort=ort)

REGISTERED_LISTS: dict[str, RegisteredList] = {
    f"{Path(pfad).stem}.{name}": _registriere(pfad, name, seite)
    for pfad, name, seite in _BESTAND
}

# Sondereintrag: die einzige Liste, bei der auch VOLLSTAENDIGKEIT fachlich
# gilt — sie entscheidet die Top-5-Anzeige fuer ALLE waehlbaren Groessen
# (channel_layout.py:143, ``METRIC_PRIORITY.get(pair[1], 0)``). Gelesen wird
# hier das echte Objekt statt des Literals: bei dieser einen zaehlt der Stand
# zur Laufzeit.
REGISTERED_LISTS["channel_layout.METRIC_PRIORITY"] = RegisteredList(
    ist=lambda: set(METRIC_PRIORITY),
    ort="src/output/renderers/channel_layout.py:60",
    soll_vollstaendig=lambda: {m.id for m in get_all_metrics()},
    fehlend_erlaubt=frozenset({
        "temperature_night", "wind_chill_night",
        "temperature_day_low", "temperature_day_high",
        "wind_chill_day_low", "wind_chill_day_high",
    }),
    begruendung=(
        "Befund #1856 (Epic #1435, Etappe E7): alle sechs Groessen sind "
        "eigenstaendig waehlbar (Nachtfenster seit #1484/#1660 A, die vier "
        "Tagesrichtungen seit #1728 Scheibe 1), stehen aber nicht in "
        "METRIC_PRIORITY und liegen ueber ``.get(pair[1], 0)`` "
        "(channel_layout.py:143) daher auf Prioritaet 0 — bei knappem Platz "
        "fallen sie als erste heraus. #1728 S1 haelt das fuer folgenlos, weil "
        "``VISIBILITY_GATE_IDS`` sie in ``render_for_channel`` (Zeile 107) "
        "vorher wegfiltert; ``auto_distribute`` filtert sie NICHT, weshalb die "
        "Bewertung offen ist. Entschieden und behoben wird sie in E6, nicht "
        "hier — E7 macht sie nur mechanisch reproduzierbar. Die Ausnahme darf "
        "nur schrumpfen; gewachsen ist sie allein um die vier neuen Groessen "
        "aus #1728, nicht um neue Nachsicht bei bestehenden."
    ),
)

# Der fruehere zweite Laufzeit-Eintrag (``HOURLY_EXCLUSION_REASON``) ist mit
# #3819 entfallen: die Begruendungstexte hatten keinen Leser.

# Fix #1887 E6 Scheibe A: dritter Laufzeit-Eintrag. SMS_MULTI_SYMBOLS_BY_METRIC
# wird ab dieser Scheibe aus MetricDefinition.sms_multi_symbols abgeleitet
# (Dict-Comprehension + literaler thunder-Merge) statt handgetippt zu sein --
# ``_seiten()`` erkennt nur ast.Dict/Set/List/Tuple, keine ast.DictComp
# (SPEC docs/specs/modules/fix_1887_e6a_sms_kuerzel_register.md, Implementation
# Details Punkt 4). Ohne diesen Laufzeit-Eintrag zeigt die Registrierung ins
# Leere und die Ratsche prueft nichts mehr, statt still gruen zu bleiben.
REGISTERED_LISTS["metric_catalog.SMS_MULTI_SYMBOLS_BY_METRIC"] = RegisteredList(
    ist=lambda: set(SMS_MULTI_SYMBOLS_BY_METRIC),
    ort="src/app/metric_catalog.py:778",
)

# Issue #3156 (ADR-0124 Nr. 5): zwei aus ``STELLEN_ZWEI_FORMEN`` ABGELEITETE
# Mengen (Comprehension, fuer ``_seiten()`` unsichtbar) -- Laufzeit-Eintraege
# nach dem Muster oben. ``AMPEL_METRIC_IDS`` ersetzt die frueheren Literale
# ``compare_html._FRIENDLY_AMPEL_METRIC_IDS`` und
# ``helpers._AMPEL_CAPABLE_METRIC_IDS`` (beide jetzt Aliase);
# ``OUTLOOK_FRIENDLY_CAPABLE`` bleibt Alias fuer den Frontend-Drift-Test (#3154).
REGISTERED_LISTS["metric_catalog.AMPEL_METRIC_IDS"] = RegisteredList(
    ist=lambda: set(AMPEL_METRIC_IDS),
    ort="src/app/metric_catalog.py:1220",
)
REGISTERED_LISTS["metric_catalog.OUTLOOK_FRIENDLY_CAPABLE"] = RegisteredList(
    ist=lambda: set(OUTLOOK_FRIENDLY_CAPABLE),
    ort="src/app/metric_catalog.py:1214",
)

# Issue #2794 S3a (AC-27): Eigenschaften des Reiters Wetter je Groesse. Jede
# waehlbare Groesse muss drinstehen (/api/metrics liest sie fuer alle).
REGISTERED_LISTS["metric_catalog._REITER_WETTER"] = replace(
    _registriere("src/app/metric_catalog.py", "_REITER_WETTER", "schluessel"),
    soll_vollstaendig=lambda: {m.id for m in get_all_metrics()},
)

# Issue #2662 (ADR-0104): englische Anzeigenamen je Groesse. Teil des Registers
# selbst (per ``dataclasses.replace`` in ``_METRICS`` eingetragen), deshalb
# registriert statt freigestellt. Vollstaendigkeit gilt fuer ALLE 32
# ``_METRICS``-Eintraege (auch ``selectable=False``): jede Groesse braucht ein
# ``label_en`` (AC-4, test_metric_catalog_englische_namen.py), keine Ausnahme.
REGISTERED_LISTS["metric_catalog._ENGLISH_NAMES"] = RegisteredList(
    ist=_registriere("src/app/metric_catalog.py", "_ENGLISH_NAMES", "schluessel").ist,
    ort=_registriere("src/app/metric_catalog.py", "_ENGLISH_NAMES", "schluessel").ort,
    soll_vollstaendig=lambda: {m.id for m in _METRICS},
)

# Issue #3710: Symbol je Groesse vor den Telegram-Wertzeilen. Teil des Registers
# (per ``dataclasses.replace`` als ``MetricDefinition.symbol`` eingetragen);
# vollstaendig fuer ALLE 32 ``_METRICS``-Eintraege, keine Ausnahme.
REGISTERED_LISTS["metric_catalog._SYMBOLE"] = RegisteredList(
    ist=_registriere("src/app/metric_catalog.py", "_SYMBOLE", "schluessel").ist,
    ort=_registriere("src/app/metric_catalog.py", "_SYMBOLE", "schluessel").ort,
    soll_vollstaendig=lambda: {m.id for m in _METRICS},
)

# Issue #3840: Zeilen des gedrehten Telegram-Ausblicks (Einheit hinter dem
# Zeilennamen, PO-Wortlaut). Teil des Registers (per ``dataclasses.replace`` als
# ``MetricDefinition.ausblick_einheit``); bewusst nur die 17 Ausblick-Groessen
# mit eigenem Zeilennamen -- alle anderen nutzen ihr Katalog-Label (``None``).
REGISTERED_LISTS["metric_catalog._AUSBLICK_EINHEIT"] = RegisteredList(
    ist=_registriere("src/app/metric_catalog.py", "_AUSBLICK_EINHEIT", "schluessel").ist,
    ort=_registriere("src/app/metric_catalog.py", "_AUSBLICK_EINHEIT", "schluessel").ort,
    begruendung="#3840: nur Ausblick-Groessen mit eigenem Zeilennamen (PO-Wortlaut)",
)

def _ort_passt(fund: Fundstelle, ort: str) -> bool:
    """Schuetzt gegen gleiche Modulnamen in verschiedenen Verzeichnissen."""
    return fund.datei.resolve().as_posix().endswith(ort.rsplit(":", 1)[0])

def unregistrierte_register_listen(
        wurzeln: Iterable[Path | str]) -> list[Fundstelle]:
    """Die Fundstellen, die weder registriert noch freigestellt sind."""
    offen: list[Fundstelle] = []
    for fund in scanne_register_listen(wurzeln):
        reg = REGISTERED_LISTS.get(fund.schluessel)
        if fund.freigestellt or (reg is not None and _ort_passt(fund, reg.ort)):
            continue
        offen.append(fund)
    return offen

def pruefe_registrierte_liste(schluessel: str, reg: RegisteredList) -> list[str]:
    """Befund-Zeilen zu einer registrierten Liste; leere Liste = in Ordnung."""
    try:
        ist = set(reg.ist())
    except LookupError as fehler:
        return [f"{schluessel}: {fehler} Die Registrierung zeigt ins Leere."]
    befunde = [
        f"{schluessel}: {kennung!r} ist keine Register-Kennung — Tippfehler "
        f"oder geloeschte Groesse? Fundstelle {reg.ort}"
        for kennung in sorted(ist - KENNUNGEN)
    ]
    if reg.soll_vollstaendig is not None:
        befunde += [
            f"{schluessel}: {kennung!r} ist waehlbar, fehlt in dieser Liste "
            f"aber und steht in keiner Ausnahme. Fundstelle {reg.ort}"
            for kennung in sorted(
                set(reg.soll_vollstaendig()) - ist - set(reg.fehlend_erlaubt))
        ]
    text = reg.begruendung.strip()
    if reg.fehlend_erlaubt and (
            len(text) < MINDEST_BEGRUENDUNG or not TICKET.search(text)):
        befunde.append(
            f"{schluessel}: die Ausnahme {sorted(reg.fehlend_erlaubt)!r} traegt "
            f"keine Begruendung mit Ticket-Bezug (mind. {MINDEST_BEGRUENDUNG} "
            f"Zeichen und eine '#N'-Nummer) — {text!r}. Ein stiller Filter ist "
            "keine Ausnahme.")
    return befunde

def finde_kuerzel_kollisionen(kuerzel: Mapping[str, str]) -> list[str]:
    """Kuerzel, die zwei VERSCHIEDENE Groessen bezeichnen (AC-1).

    Gruppiert wird nach Metrik-Kennung (Schluessel), nicht nach Kuerzel-Wert —
    ``TH`` steht zweimal fuer dieselbe Groesse ``thunder``. Leere Kuerzel
    werden uebersprungen, nicht gruppiert: ``confidence`` fuehrt bewusst
    keines (#710), und zwei Luecken sind keine Doppelvergabe.
    """
    nach_wert: dict[str, list[str]] = {}
    for kennung, wert in sorted(kuerzel.items()):
        if wert and wert.strip():
            nach_wert.setdefault(wert, []).append(kennung)
    return [f"{wert!r} bezeichnet {len(kenn)} verschiedene Groessen: "
            + ", ".join(kenn)
            for wert, kenn in sorted(nach_wert.items()) if len(kenn) > 1]
