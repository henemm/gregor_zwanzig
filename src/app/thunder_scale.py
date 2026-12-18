"""Kanonische Zahlen-Skalen fuer ``ThunderLevel`` — Domaenenschicht.

Hierher verschoben aus ``output/metric_format.py`` (#1196-Nacharbeit): der
Zeitplaner braucht beide Skalen (``trip_report_scheduler.py``), darf aber
keine Darstellungsschicht importieren (Waechter #1365,
``tests/unit/test_notification_service.py::test_scheduler_has_no_output_imports``).
Die Abbildung Enum -> Zahl ist reine Domaenenlogik ohne Render-Abhaengigkeit;
``output.metric_format`` re-exportiert beide Funktionen unveraendert, alle
bestehenden Importe bleiben gueltig.

Issue #1680 S5b: aus DEMSELBEN Grund und nach DEMSELBEN Muster sind
``union_of_max_carriers()`` (S2) sowie ``thunder_signal_label()``/
``THUNDER_SIGNAL_LABEL_DE`` (S1) nachgezogen -- die Gewitter-Vorschau baut
ihren Herkunfts-Zusatz im Zeitplaner (Spec E1), und ein direkter
``from output.metric_format import ...`` dort macht denselben Waechter rot.
Beide sind reine Domaenenlogik: eine Aggregationsregel ueber Stufen und ein
Beschriftungs-Dict, keine Render-Abhaengigkeit.
"""
from __future__ import annotations

from typing import Iterable, Optional

from app.models import ThunderLevel

__all__ = [
    "thunder_ordinal",
    "thunder_label_value",
    "thunder_signal_label",
    "THUNDER_SIGNAL_LABEL_DE",
    "THUNDER_SIGNAL_LABEL_EN",
    "THUNDER_NIGHT_ADJECTIVE_EN",
    "union_of_max_carriers",
    "thunder_low_statement",
    "thunder_low_statement_sentence",
    "THUNDER_LABEL_DE",
    "THUNDER_LABEL_EN",
    "thunder_label",
    "format_hail_note",
    "mit_luecke",
    "MODELLLAUF_ANHEBUNG_MIN_PCT",
    "MODELLLAUF_DAEMPFUNG_MAX_PCT",
    "dampen_thunder_level_by_one_step",
    "elevate_thunder_level_by_modelllauf",
]


def mit_luecke(wert: str, luecke: bool, suffix: str = "") -> str:
    """Die EINE Anzeigeregel fuer einen Gewitterwert mit Datenluecke (#3888,
    #3903), Kurz- und Langformen. Ohne gefundenen Wert ``?`` (vor dem Suffix,
    z. B. Hagel), sonst bleibt der Wert und ``?`` steht ganz am Ende."""
    if not luecke:
        return f"{wert}{suffix}"
    return f"?{suffix}" if wert in ("-", "–", "?") else f"{wert}{suffix}?"


def format_hail_note(hail_flag: Optional[bool], *, lang: str = "de") -> Optional[str]:
    """Der EINE gemeinsame Anzeige-Textbaustein fuer das Hagel-Kennzeichen
    (Trip-/Compare-Mail-Renderer UND ``GEWITTER``-Kommando, #1481 DRY-Pflicht).

    Rein deskriptiv, ohne Handlungsempfehlung (ADR-0007, Spec AC-8). Bei
    "unbekannt"/"nein" gibt es KEINEN Zusatztext (kein Rauschen).

    Issue #2205: aus ``output/metric_format.py`` hierher gezogen (dort
    re-exportiert) -- der Nacht-Halbsatz (``app/day_window.py``) liegt auf
    dem Zeitplaner-Pfad und darf keine Darstellungsschicht importieren.
    """
    if hail_flag is True:
        # Issue #2664: zweite Sprache als feste Tabelle -- kein i18n-Import
        # in die Domaenenschicht (Waechter #1365).
        return "Hail: yes" if lang == "en" else "Hagel: ja"
    return None

# Kanonische Ordnungsquelle fuer ThunderLevel (str-Enum ohne eigene Ordnung,
# app/models.py). ThunderLevel(str, Enum) hasht/vergleicht identisch zu
# seinem rohen String-Wert, daher funktioniert dieses Dict transparent auch
# mit rohen "NONE"/"LOW"/"MED"/"HIGH"-Strings als Key (day_comparison.py).
#
# Issue #1474: LOW ist additiv UNTERHALB von MED eingefuegt -- MED wandert von
# Ordinal 1 auf 2, HIGH von 2 auf 3. Jede Stelle, die diese Skala ueber eine
# rohe Zahl anspricht (statt ueber thunder_ordinal(ThunderLevel.X)), meint nach
# dieser Erweiterung etwas anderes als vorher (Spec Abschnitt 1/2).
_THUNDER_ORDER = {
    ThunderLevel.NONE: 0, ThunderLevel.LOW: 1,
    ThunderLevel.MED: 2, ThunderLevel.HIGH: 3,
}


def thunder_ordinal(level: Optional[ThunderLevel]) -> int:
    """Kanonisches Sortier-Ordinal fuer ``ThunderLevel``
    (NONE=0 < LOW=1 < MED=2 < HIGH=3).

    ``None`` sowie unbekannte Werte liefern 0. Nimmt sowohl ``ThunderLevel``-
    Instanzen als auch rohe Strings entgegen (str-Enum-Hash-Aequivalenz).
    """
    if level is None:
        return 0
    return _THUNDER_ORDER.get(level, 0)


# Render-Skala fuer ThunderLevel — zielt exakt auf
# ``src/output/tokens/metrics.LEVELS = {0:'-', 1:'L', 2:'M', 3:'H'}``.
# Issue #1474: LOW belegt endlich den bisher unerreichbaren Render-Platz 1.
# MED/HIGH behalten ihre bisherigen Render-Werte 2/3 (additiv, kein
# Render-Sprung fuer Bestandswerte, Spec AC-1).
_THUNDER_LABEL_VALUE = {
    ThunderLevel.NONE: 0, ThunderLevel.LOW: 1,
    ThunderLevel.MED: 2, ThunderLevel.HIGH: 3,
}


def thunder_label_value(level: Optional[ThunderLevel]) -> int:
    """Kanonischer Render-Wert fuer ``ThunderLevel`` (NONE=0, LOW=1, MED=2, HIGH=3).

    ``None`` sowie unbekannte Werte liefern 0. Nimmt sowohl ``ThunderLevel``-
    Instanzen als auch rohe Strings entgegen (str-Enum-Hash-Aequivalenz).

    Seit Issue #1474 sind Sortier- und Render-Skala fuer alle vier Werte
    zahlenmaessig deckungsgleich ({0,1,2,3} in beiden) — bleiben aber zwei
    separate, benannte Funktionen (ADR-0025, Entscheidung 3). Eine kuenftige
    Aenderung an einer der beiden darf sich nicht auf die andere verlassen:

    * ``thunder_ordinal()``    -> {NONE:0, LOW:1, MED:2, HIGH:3} — **Sortier-/
      Vergleichsordnung**. Nur fuer max()/Vergleiche/Peak-Ermittlung.
    * ``thunder_label_value()`` -> {NONE:0, LOW:1, MED:2, HIGH:3} — **Render-
      Skala** fuer ``tokens/metrics.LEVELS = {0:'-', 1:'L', 2:'M', 3:'H'}``. Nur
      diese Funktion darf Werte fuer ``DailyForecast.thunder_hourly`` bzw.
      ``HourlyValue.value`` auf dem SMS-Token-Pfad erzeugen.
    """
    if level is None:
        return 0
    return _THUNDER_LABEL_VALUE.get(level, 0)


# Die vier Zutaten der Fusion, deutsch beschriftet (Issue #1680 S1). Die
# Einfuegereihenfolge in `_signal_levels()` ist zugleich die Nenn-Reihenfolge
# der Herkunft -- deterministisch, ohne zweites Sortier-Vokabular.
# NICHT zu verwechseln mit `thunder_enrichment._SIGNAL_ZU_FELD`: das ist das
# Rohwert-Routing der Quellen (`"lpi"`, `"cin_ml"`, ...), eine andere Ebene.
THUNDER_SIGNAL_LABEL_DE: dict[str, str] = {
    "wettercode": "Wettercode",
    "blitzdichte": "Blitzdichte",
    "cape": "CAPE",
    "blitzpotenzial": "Blitzpotenzial",
    # Issue #1983 (Gewitter S6): fuenftes Signal, NICHT Teil der Fusion in
    # `_signal_levels()` (die bleibt bei den vier obigen Schluesseln) --
    # entsteht ausschliesslich in `trip_report_scheduler._apply_ensemble_spreads`
    # ueber `elevate_thunder_level_by_modelllauf()`.
    "modelllauf": "Modellläufe",
}

# Issue #2665: englische Parallel-Tabelle (kein Katalog-Import in die
# Domaenenschicht, Waechter #1365). Gleiche Schluessel wie oben.
THUNDER_SIGNAL_LABEL_EN: dict[str, str] = {
    "wettercode": "Weather code",
    "blitzdichte": "Lightning density",
    "cape": "CAPE",
    "blitzpotenzial": "Lightning potential",
    "modelllauf": "Model runs",
}


def thunder_signal_label(name: str, *, lang: str = "de") -> str:
    """Deutsche Beschriftung EINER Fusions-Zutat (Issue #1680 S1).

    Exakt-Treffer zuerst, sonst der rohe Name selbst -- nie ein erfundener
    Ersatztext (Muster ``official_alert_source_label``, ADR-0007). Ohne
    Heuristik-Stufe, weil die Signalmenge geschlossen ist (vier feste
    Schluessel, kein Namensraum mit Praefix-Varianten).
    """
    tabelle = THUNDER_SIGNAL_LABEL_EN if lang == "en" else THUNDER_SIGNAL_LABEL_DE
    return tabelle.get(name, name)


def union_of_max_carriers(
    pairs: Iterable[tuple[Optional[ThunderLevel], Optional[list[str]]]],
) -> Optional[list[str]]:
    """Vereinigt die Traeger DERJENIGEN Paare, die die Hoechststufe erreichen
    (Issue #1680 S2).

    Die EINE Stelle, an der die Aggregationsregel
    ``"thunder_level_max_signals": "union_of_max_carriers"`` (deklariert in
    ``WeatherMetricsService.compute_basis_metrics()``) tatsaechlich gerechnet
    wird. Herausgeloest aus ``_compute_thunder_level_signals()``, damit die
    unabhaengigen Aggregationswege (Stunden, Wegpunkte, spaeter Segmente) sie
    IMPORTIEREN statt sie zu kopieren — dieselbe Fehlerklasse, gegen die #1480
    laeuft. Muster: ``hail_priority()``.

    Genannt wird JEDE Zutat, die die Hoechststufe traegt (PO-Auslegung (ii),
    Scheibe 1) — es wird kein Gewinner gekuert, ein Paar unterhalb des Maximums
    steuert NICHTS bei. Dedupliziert unter Erhalt der ERSTauftrittsreihenfolge;
    da jede einzelne Traegerliste aus ``thunder_signal_carriers()`` bereits in
    der Katalogreihenfolge von ``THUNDER_SIGNAL_LABEL_DE`` steht, bleibt die
    Nennreihenfolge deterministisch — ohne zweites Sortier-Vokabular.

    ``None`` (nicht ``[]``) heisst "keine Aussage": kein Paar nennt eine Stufe
    (z.B. leere Auswahl) ODER kein Paar am Maximum nennt einen Traeger (z.B.
    ein Alt-Schnappschuss ohne das Feld). Eine Stufe ``NONE`` ist dabei eine
    ECHTE Stufe und kein Ausstiegsgrund — liegt das Maximum aber BEI ``NONE``,
    ist das Ergebnis ``None``, weil "kein Gewitter" keine Herkunft hat. Das
    garantiert die Funktion SELBST und verlaesst sich nicht darauf, dass ihre
    Aufrufer zu einem ``NONE``-Punkt ohnehin keine Traeger liefern — sie ist
    fuer die Wiederverwendung gebaut, und eine Zusicherung, die nur aus dem
    Verhalten der heutigen Aufrufer folgt, braeche beim naechsten.

    Rueckgabe ist bewusst eine ``list``, NIE ein ``set``: das Ergebnis landet
    ueber ``SegmentWeatherSummary.thunder_level_max_signals`` im Wetter-
    Schnappschuss, und ein ``set`` braeche dort ``json.dumps`` — der Fehler
    wird still geschluckt, der GESAMTE Schnappschuss waere weg (#1405).

    Issue #1680 S5b: hierher verschoben aus ``output/metric_format.py``. Der
    frueher benutzte Helfer ``max_thunder()`` ist durch sein eigenes Innenleben
    (``max(..., key=thunder_ordinal)``) ersetzt — dieselbe kanonische Ordnung,
    aber ohne Abhaengigkeit auf die Darstellungsschicht (s. Modul-Docstring).
    """
    paare = list(pairs)
    stufen = [s for s, _ in paare if s is not None]
    if not stufen:
        return None
    top = max(stufen, key=thunder_ordinal)
    if top == ThunderLevel.NONE:
        return None
    traeger: list[str] = []
    for stufe, liste in paare:
        if stufe != top:
            continue
        for name in liste or []:
            if name not in traeger:
                traeger.append(name)
    return traeger or None


# ---------------------------------------------------------------------------
# Issue #1983 (Gewitter S6): Modelllauf-Mehrheit als fuenftes Fusionssignal
# (nur anhebend) UND als Ein-Stufen-Daempfer auf die vier bestehenden Signale
# (nur bei ausgeprägter Uneinigkeit der Ensemble-Laeufe). Beide Helfer wirken
# NACH der eigentlichen Fusion auf das bereits gebildete `dp.thunder_level`
# (Spec "Architektur-Befund" -- der Ensemble-Abruf liegt zeitlich hinter
# `_signal_levels()`, ein mathematisch gleichwertiger Ersatz fuer "jedes
# Einzelsignal daempfen und neu fusionieren").
MODELLLAUF_ANHEBUNG_MIN_PCT = 60
MODELLLAUF_DAEMPFUNG_MAX_PCT = 10

# Umkehrabbildung von `_THUNDER_ORDER` fuer den Ein-Stufen-Daempfer.
_THUNDER_BY_ORDINAL = {ordinal: level for level, ordinal in _THUNDER_ORDER.items()}


def dampen_thunder_level_by_one_step(level: Optional[ThunderLevel]) -> Optional[ThunderLevel]:
    """Daempft `level` um GENAU eine Stufe, niemals unter `NONE` (Issue #1983 AC-4).

    `None` ("keine Aussage") bleibt `None` -- nichts zu daempfen. Die
    Traegerliste ist NICHT Teil dieser Funktion (Aufrufer-Verantwortung,
    Spec: Traeger bleiben unveraendert, ausser das Ergebnis faellt auf
    `NONE` -- dann leert sie der Aufrufer).
    """
    if level is None:
        return None
    return _THUNDER_BY_ORDINAL[max(0, thunder_ordinal(level) - 1)]


def elevate_thunder_level_by_modelllauf(
    level: Optional[ThunderLevel],
    carriers: Optional[list[str]],
) -> tuple[ThunderLevel, Optional[list[str]]]:
    """Hebt `level` auf `HIGH` an, Traegerliste ueber `union_of_max_carriers()`
    gebildet (Issue #1983 AC-2, S2-Wiederverwendung #1680).

    `modelllauf` ist ein fuenftes Signal auf der Skalen-Obergrenze `HIGH` --
    das neue Maximum ist deshalb nach Konstruktion immer `HIGH`, unabhaengig
    vom Ausgangswert.
    """
    new_carriers = union_of_max_carriers(
        [(level, carriers), (ThunderLevel.HIGH, ["modelllauf"])]
    )
    return ThunderLevel.HIGH, new_carriers


# ---------------------------------------------------------------------------
# Issue #2176: die LOW-Aussage OHNE Ereignisbehauptung
#
# `ThunderLevel.LOW` verlaesst mit dieser Scheibe die vier-stufige,
# nutzersichtbare Gewitterleiter (PO-Entscheid 2026-09-08, Epic #1419
# Abschnitt 9): "leicht" misst eine Luftmasse, kein Ereignis. Bis hierher baute
# JEDE der sechs+ Formulierungsstellen ihren LOW-Satz selbst aus
# "Gewitter"-Strings -- die geteilte Quelle liefert deshalb ein FERTIGES
# Satzfragment, nicht nur einen Baustein, sonst bliebe genau diese
# Sechsfach-Duplizierung bestehen.
#
# Domaenenschicht (nicht `output/metric_format.py`) aus DEMSELBEN Grund wie
# `thunder_signal_label` darueber: `app/day_window.py` und
# `services/trip_report_scheduler.py` brauchen den Baustein, duerfen aber keine
# Darstellungsschicht importieren (Waechter #1365). `output.metric_format`
# re-exportiert ihn unveraendert.
_LOW_KERN_REINE_LUFTMASSE = "instabile Luftmasse"
_LOW_KERN_GEMISCHT = "schwaches Signal"
# Issue #2665: englische Kernsaetze (Parallel-Tabelle, s. THUNDER_SIGNAL_LABEL_EN).
_LOW_KERN_EN = {True: "unstable air mass", False: "weak signal"}
_LOW_KERN_DE = {True: _LOW_KERN_REINE_LUFTMASSE, False: _LOW_KERN_GEMISCHT}


# Geteilte deutsche Beschriftung (Issue #1474, "geteilte Quelle statt Kopien"
# statt fuenffach dupliziertem Label). NONE fehlt bewusst nicht -- Konsumenten
# mit abweichender NONE-Darstellung (z.B. compare_html.py "—" statt "kein")
# ueberschreiben nur diesen einen Eintrag lokal.
#
# Issue #2176 hierher verschoben aus `output/metric_format.py`, nach DEMSELBEN
# Muster wie `THUNDER_SIGNAL_LABEL_DE` darueber: `thunder_low_statement()`
# haengt das Stufenwort an und braucht es deshalb in der Domaenenschicht -- ein
# Import aus `output.metric_format` waere hier ein Zirkelbezug UND ein
# Schichtbruch (Waechter #1365). `output.metric_format` re-exportiert das Dict
# unveraendert, alle bestehenden Importe bleiben gueltig.
THUNDER_LABEL_DE: dict[ThunderLevel, str] = {
    ThunderLevel.NONE: "kein",
    ThunderLevel.LOW: "leicht",
    ThunderLevel.MED: "mittel",
    ThunderLevel.HIGH: "hoch",
}

# Issue #2664: englische Stufenwoerter als PARALLELE Tabelle (Glossar
# docs/reference/i18n_glossar.md) -- die Domaenenschicht importiert keinen
# Katalog (Waechter #1365). Kurzformen/Token (SMS, Telegram) bleiben deutsch.
THUNDER_LABEL_EN: dict[ThunderLevel, str] = {
    ThunderLevel.NONE: "none",
    ThunderLevel.LOW: "light",
    ThunderLevel.MED: "medium",
    ThunderLevel.HIGH: "high",
}


def thunder_label(level, *, lang: str = "de", default: str = "–") -> str:
    """Stufenwort zu ``level`` in ``lang`` (jede Sprache ausser ``en`` = de)."""
    tabelle = THUNDER_LABEL_EN if lang == "en" else THUNDER_LABEL_DE
    return tabelle.get(level, default)


def _thunder_low_is_pure_cape(carriers: Optional[Iterable[str]]) -> bool:
    """True NUR wenn ``carriers`` eine NICHT-LEERE Menge ist und ausschliesslich
    ``"cape"`` enthaelt.

    ``None`` UND ``[]`` gelten BEIDE als unbekannte/fehlende Herkunft -- KEINE
    reine Luftmasse (Analogie ADR-0048 Regel 5: unbekannte Herkunft ist keine
    Aussage, nicht "unauffaellig"). LOW kann strukturell aus reiner
    Blitzdichte ohne jeden CAPE-Beitrag entstehen; eine pauschale
    "nur Luftmasse"-Behauptung waere dort sachlich falsch (Spec AC-4).
    """
    if not carriers:
        return False
    return set(carriers) <= {"cape"}


def thunder_low_statement(
    form: str,
    carriers: Optional[Iterable[str]],
    cape_jkg: Optional[float] = None,
    *,
    lang: str = "de",
) -> str:
    """Fertige LOW-Aussage OHNE Gewitterwort, herkunftsabhaengig (#2176).

    ``form="lang"`` (E-Mail-/Telegram-Fliesstext) traegt den CAPE-Wert, wenn
    bekannt (Spec AC-2: der Zahlenwert steht AN der Aussage, nicht nur in der
    ohnehin vorher bestehenden Stundentabellen-Spalte). ``form="kurz"``
    (Kompakt/Fusszeile/SMS-Umfeld) traegt ihn NICHT -- dort entscheidet das
    Zeichenbudget.

    Rueckgabe ist bewusst KLEIN geschrieben: der Baustein steht mal
    satzanfangs (Highlight, Pille), mal mitten im Satz (Nacht-Zusatz).
    Satzanfangs setzen die Aufrufer ``thunder_low_statement_sentence()``.

    Das STUFENWORT ("leicht") bleibt Teil der Aussage: #2176 nimmt die
    Ereignisbehauptung heraus, nicht die Stufe. `feat_1474` AC-11 ("jeder
    Kanal zeigt ein erkennbares 'leicht'") und `fix_1488` AC-4 bleiben laut
    Spec-Dependencies fuer das Stufenwort in Kraft -- nur die Satzform mit
    "Gewitter" entfaellt. Stufenwort und CAPE teilen sich EINE Klammer, sonst
    stuenden bei ``form="lang"`` zwei Klammern hintereinander.
    """
    if form not in ("lang", "kurz"):
        raise ValueError(f"Unbekannte thunder_low_statement-Form: {form!r}")
    kern = (_LOW_KERN_EN if lang == "en" else _LOW_KERN_DE)[
        _thunder_low_is_pure_cape(carriers)
    ]
    zusatz = [thunder_label(ThunderLevel.LOW, lang=lang)]
    if form == "lang" and cape_jkg is not None:
        zusatz.append(f"CAPE {cape_jkg:.0f} J/kg")
    return f"{kern} ({', '.join(zusatz)})"


def thunder_low_statement_sentence(
    form: str,
    carriers: Optional[Iterable[str]],
    cape_jkg: Optional[float] = None,
    *,
    lang: str = "de",
) -> str:
    """``thunder_low_statement()`` satzanfangs -- erster Buchstabe gross.

    Eigene Funktion statt ``str.capitalize()`` an vier Aufrufstellen:
    ``capitalize()`` wuerde den Rest KLEIN schreiben und aus
    "instabile Luftmasse" ein falsches "Instabile luftmasse" machen.
    """
    text = thunder_low_statement(form, carriers, cape_jkg, lang=lang)
    return text[:1].upper() + text[1:]


# Nacht-Adjektive des Nacht-Halbsatzes (#1651, kanonisiert #2028). Eigene
# Groesse statt Flexion von THUNDER_LABEL_DE: dort heisst HIGH "hoch", der
# Halbsatz braucht "starkes". LOW hat eine eigene ereignisfreie Aussage (#2176).
THUNDER_NIGHT_ADJECTIVE_DE: dict[ThunderLevel, str] = {
    ThunderLevel.MED: "mittleres",
    ThunderLevel.HIGH: "starkes",
}
# Issue #2665: englische Parallel-Tabelle (Nacht-Halbsatz, genutzt ab P9b).
THUNDER_NIGHT_ADJECTIVE_EN: dict[ThunderLevel, str] = {
    ThunderLevel.MED: "moderate",
    ThunderLevel.HIGH: "strong",
}


def thunder_headline_sentence(
    level: ThunderLevel,
    when: Optional[str],
    carriers: Optional[Iterable[str]],
    *,
    lang: str = "de",
) -> str:
    """Satzkopf der Gewitter-Tagesaussage (#2028) -- EINE Quelle fuer den
    Trend-Weg und den Fetch-Weg des Schedulers.

    ``when`` ist die bereits formatierte Uhrzeit (``None`` = unbekannt, dann
    ohne " ab ..."-Anhang). NONE traegt nie eine Uhrzeit. LOW delegiert an
    ``thunder_low_statement_sentence("kurz", carriers)`` (#2176).
    """
    if lang == "en":
        return _thunder_headline_sentence_en(level, when, carriers)
    if level == ThunderLevel.NONE:
        return "Kein Gewitter erwartet"
    if level == ThunderLevel.LOW:
        kern = thunder_low_statement_sentence("kurz", carriers)
    elif level == ThunderLevel.MED:
        kern = "Gewitter möglich"
    else:
        kern = "Starkes Gewitter erwartet"
    return f"{kern} ab {when}" if when else kern


def _thunder_headline_sentence_en(
    level: ThunderLevel,
    when: Optional[str],
    carriers: Optional[Iterable[str]],
) -> str:
    """Englische Parallel-Fassung von ``thunder_headline_sentence`` (#2665) --
    feste Saetze statt Katalog, weil die Domaenenschicht keinen ``src/i18n``-
    Import kennt (Waechter #1365)."""
    if level == ThunderLevel.NONE:
        return "No thunderstorm expected"
    if level == ThunderLevel.LOW:
        kern = thunder_low_statement_sentence("kurz", carriers, lang="en")
    elif level == ThunderLevel.MED:
        kern = "Thunderstorm possible"
    else:
        kern = "Strong thunderstorm expected"
    return f"{kern} from {when}" if when else kern
