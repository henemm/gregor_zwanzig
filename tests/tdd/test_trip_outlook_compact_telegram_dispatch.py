"""TDD RED — #1720 S2: die Ausblick-Auswahl wirkt bis in Kompakt-Mail und
Telegram-Bubble.

SPEC: docs/specs/modules/feat_1720_s2_ausblick_kompakt_telegram.md (AC-1..AC-5)

🔴 Prueforts-Regel: getrieben wird ``_send_trip_report_outcome()``, abgefangen
werden die realen ``EmailOutput.send(...)``/``TelegramOutput.send(...)``-Aufrufe
des ``NotificationService``. Der Kompakt-Zweig (``email/__init__.py:111``) und
die Ausblick-Bubble (``narrow.py:832``) entstehen NUR auf diesem Weg -- ein
isolierter ``render_compact()``/``_outlook_lines()``-Aufruf pruefte die
Durchreichung nicht, die diese Scheibe erst herstellt. Kein Mock-Framework,
kein Netz: s. ``tests/helpers/trip_outlook_channels.py``.

RED-Erwartung: beide Renderer kennen ``outlook_metrics`` nicht -- die Auswahl
erreicht sie gar nicht. AC-1 (Charakterisierung des Ist-Zustands) ist GRUEN
und muss es bleiben.
"""
from __future__ import annotations

import sys
from pathlib import Path

# Pfadregel #1409: Pruefling relativ zur eigenen Testdatei aufloesen.
REPO_ROOT = Path(__file__).resolve().parents[2]
for _pfad in (REPO_ROOT, REPO_ROOT / "src"):
    if str(_pfad) not in sys.path:
        sys.path.insert(0, str(_pfad))

from tests.helpers.trip_outlook_channels import (  # noqa: E402
    BOEEN, COMPACT_OUTLOOK_HEADING, NIEDERSCHLAG, TELEGRAM_OUTLOOK_HEADING, compact_outlook_block,
    maskiere_wochentage, telegram_outlook_bubble, trip, versendete_teile,
)

# Auswahlreihenfolge BEWUSST nicht die der Legacy-Felder (dort steht der
# Niederschlag hinter der Temperatur, die Böen hinter dem Wind) -- sonst
# koennte ein Test gruen bleiben, der Reihenfolge und Auswahlmenge
# verwechselt (Spec, Pruefhinweis 2).
AUSWAHL = [NIEDERSCHLAG, BOEEN]

# #2136/ADR-0068: Kompakt-Mail und Telegram lesen dieselbe
# `outlook_columns()`-Quelle wie Trip/Compare und erben deren Umstellung auf
# `MetricDefinition.col_label` automatisch (Spec "Known Limitations" --
# Kollateralwirkung, kein eigener Codepfad). Abgeleitet statt getippt.
from app.metric_catalog import get_metric  # noqa: E402

_NIEDERSCHLAG_LABEL = get_metric(NIEDERSCHLAG).col_label
_BOEEN_LABEL = get_metric(BOEEN).col_label

KOMPAKT_ERWARTET = [
    f"XX  {_NIEDERSCHLAG_LABEL} 2.5 mm  {_BOEEN_LABEL} 44 km/h",
    f"XX  {_NIEDERSCHLAG_LABEL} 0.0 mm  {_BOEEN_LABEL} 52 km/h",
    f"XX  {_NIEDERSCHLAG_LABEL} 7.1 mm  {_BOEEN_LABEL} 33 km/h",
]
TELEGRAM_ERWARTET = [
    f"XX TT.MM.  {_NIEDERSCHLAG_LABEL}: 2.5 mm  {_BOEEN_LABEL}: 44 km/h",
    f"XX TT.MM.  {_NIEDERSCHLAG_LABEL}: 0.0 mm  {_BOEEN_LABEL}: 52 km/h",
    f"XX TT.MM.  {_NIEDERSCHLAG_LABEL}: 7.1 mm  {_BOEEN_LABEL}: 33 km/h",
]


#: #3840 (gedrehter Ausblick): je gewaehlter Groesse eine Zeile ``Name Einheit``
#: in Auswahlreihenfolge, je Tag ein Wert ohne Einheit (Werte wie bisher).
TELEGRAM_ERWARTET_GEDREHT = [
    ("telegram.ausblick_zeile.precipitation", "mm", ["2.5", "0.0", "7.1"]),
    ("telegram.ausblick_zeile.gust", "km/h", ["44", "52", "33"]),
]


def _gedrehte_zeilen(bubble: str) -> list[tuple[str, list[str]]]:
    """(Zeilenname, Werte) der Tabellenzeilen des gedrehten Ausblicks in Folge."""
    from tests.helpers.ausblick_gedreht import ausblick_lesen

    a = ausblick_lesen(bubble, bubble.splitlines()[0])
    namen = [n for n in (_erwarteter_name(k, e) for k, e, _w in TELEGRAM_ERWARTET_GEDREHT)]
    zeilen = []
    for z in a.tabelle[1:]:
        name = next((n for n in namen if z.startswith(n + " ")), z.split("  ")[0])
        zeilen.append((name, a.werte(name) or []))
    return zeilen


def _erwarteter_name(schluessel: str, einheit: str) -> str:
    from i18n import t

    return f"{t(schluessel, 'de')} {einheit}"


def _gedreht_soll() -> list[tuple[str, list[str]]]:
    return [(_erwarteter_name(k, e), w) for k, e, w in TELEGRAM_ERWARTET_GEDREHT]


def _datenzeilen(block: str) -> list[str]:
    """Zeilen des Ausblick-Blocks ohne Ueberschrift und ohne Notizzeilen."""
    # #3712 (ADR-0136): der Telegram-Ausblick steht als <pre>-Tabelle.
    block = block.replace("<pre>", "").replace("</pre>", "")
    return [z for z in maskiere_wochentage(block).splitlines()[1:]
            if not z.lstrip().startswith("↳")]


def _diff(erwartet: list[str], ist: list[str]) -> str:
    return "\nerwartet:\n" + "\n".join(erwartet) + "\nist:\n" + "\n".join(ist)


# #3237: die beiden AC-1-Bestandsschutz-Tests (Kompakt-Mail und Telegram
# byte-identisch zur Referenz ``trip_outlook_reference``) sind entfallen. Sie
# bewachten den FESTEN Ausblick-Zweig, den nur ein Trip ganz ohne
# Grundauswahl erreichte (``metrics == []``, ADR-0050 D4) -- ein Rueckfall des
# Altpfads. Die Tabelle "Was steht wo" kennt keinen Rueckfall (ADR-0124):
# ohne Grundauswahl hat sie keine Zeile und damit keinen Ausblick.


# ═════════════ AC-1 — Bestandsschutz gegen die aufgezeichnete Referenz ═══════

# ═══════════ AC-2 / AC-3 — die Auswahl erreicht beide Kanaele ════════════════

def test_ac2_kompakt_mail_zeigt_genau_die_gewaehlten_spalten_mit_labels():
    """AC-2: Given der Nutzer hat "Niederschlag" und "Böen" gewaehlt und
    gespeichert / When die naechste Trip-Mail im Kurzformat versendet wird /
    Then zeigt der Kompakt-Ausblick ausschliesslich diese beiden Groessen in
    Auswahlreihenfolge mit deutschen Katalog-Labels -- nicht die bisherigen
    festen Felder.

    Mutation 1 am Wirkort: fehlt ``outlook_metrics=`` im
    ``render_compact(...)``-Aufruf (``email/__init__.py:112``), bleibt der
    Legacy-Zweig stehen -- genau die Regression, die diese Scheibe ausloest.
    """
    body, _ = versendete_teile(trip(outlook_metrics=AUSWAHL))
    block = compact_outlook_block(body)

    assert block is not None, "Kein Kompakt-Ausblick zugestellt (AC-2)."
    assert _datenzeilen(block) == KOMPAKT_ERWARTET, (
        "Der Kompakt-Ausblick folgt nicht der gespeicherten Auswahl."
        + _diff(KOMPAKT_ERWARTET, _datenzeilen(block)) + "\n(AC-2)"
    )


def test_ac3_telegram_bubble_zeigt_die_gewaehlten_spalten_mit_katalog_label():
    """AC-3: Given dieselbe gespeicherte Auswahl / When die Telegram-Bubbles
    ueber den echten Versandpfad erzeugt werden / Then zeigt die
    Ausblick-Bubble dieselben Groessen in derselben Reihenfolge, jede Zelle
    MIT ihrem Katalog-Label.

    Mutation 2 (kein ``outlook_metrics=`` am
    ``render_telegram_bubbles(...)``-Aufruf) und Mutation 6 (Labels
    weggelassen) fallen nur hier auf: ohne Label ist bei freier Auswahl nicht
    mehr erkennbar, welche Zahl zu welcher Groesse gehoert -- die
    Positionsgarantie der fuenf festen Felder gibt es dann nicht mehr.
    """
    _, bubbles = versendete_teile(trip(outlook_metrics=AUSWAHL))
    bubble = telegram_outlook_bubble(bubbles)

    assert bubble is not None, f"Keine Ausblick-Bubble: {bubbles!r} (AC-3)"
    # #3840: gedreht -- dieselben Groessen in derselben Folge, je Zeile Name + Einheit.
    assert _gedrehte_zeilen(bubble) == _gedreht_soll(), (
        "Die Ausblick-Bubble folgt nicht der gespeicherten Auswahl bzw. traegt "
        f"keine Zeilennamen: {_gedrehte_zeilen(bubble)} != {_gedreht_soll()} (AC-3)")


# ═════════ AC-4 — die bewusst geleerte Auswahl laesst alles entfallen ════════

def test_ac4_leere_auswahl_entfernt_den_ausblick_in_beiden_kanaelen():
    """AC-4: Given ein Trip mit ``outlook_metrics = []`` (bewusst geleert) /
    When Kompakt-Mail und Telegram erzeugt werden / Then entfaellt der gesamte
    Ausblick-Block in BEIDEN Kanaelen -- weder die Ueberschrift "Naechste
    Etappen" noch die Ausblick-Bubble.
    """
    body, bubbles = versendete_teile(trip(outlook_metrics=[]))

    assert COMPACT_OUTLOOK_HEADING not in body, (
        "Die Kompakt-Mail zeigt weiterhin die Ausblick-Ueberschrift, obwohl "
        f"der Nutzer den Abschnitt geleert hat (AC-4).\n{body}"
    )
    assert not any(TELEGRAM_OUTLOOK_HEADING in b for b in bubbles), (
        f"Telegram spricht weiterhin vom Ausblick: {bubbles!r} (AC-4)"
    )


def test_ac4_leere_auswahl_unterdrueckt_auch_den_zustands_fallback():
    """AC-4 (zweiter Zweig): Given eine Trip, die mit dem Zieltag endet -- der
    Ausblick meldet dann den Zustand ``NO_STAGES`` statt Zeilen -- UND die
    Auswahl ist bewusst geleert / When beide Kanaele erzeugt werden / Then
    tritt AUCH der Zustands-Hinweis nicht an die Stelle des Blocks.

    Mutation 3 am Wirkort: bleibt nur die innere ``if multi_day_trend:``
    -Bedingung erweitert und die aeussere ``if outlook_metrics != []:`` fehlt,
    erscheint bei geleerter Auswahl der Ersatztext -- der Nutzer hat aber den
    ganzen Abschnitt abgewaehlt, nicht nur die Spalten.

    Positivkontrolle voran: ohne sie waere die Abwesenheit unten kein Beweis,
    sondern koennte heissen, dass diese Trip-Form gar keinen Fallback erzeugt.
    """
    body_alt, bubbles_alt = versendete_teile(
        trip(outlook_metrics=None, stage_count=2))
    assert COMPACT_OUTLOOK_HEADING in body_alt, (
        f"Positivkontrolle: kein Zustands-Fallback in der Mail.\n{body_alt}"
    )
    assert telegram_outlook_bubble(bubbles_alt) is not None, (
        f"Positivkontrolle: keine Zustands-Bubble. Bubbles: {bubbles_alt!r}"
    )

    body, bubbles = versendete_teile(trip(outlook_metrics=[], stage_count=2))

    assert COMPACT_OUTLOOK_HEADING not in body, (
        f"Kompakt-Mail zeigt bei geleerter Auswahl den Fallback (AC-4).\n{body}"
    )
    assert telegram_outlook_bubble(bubbles) is None, (
        f"Telegram zeigt bei geleerter Auswahl die Zustands-Bubble: "
        f"{bubbles!r} (AC-4)"
    )


# ═══ AC-5 — der Ausblick hat keine Kanal-Ebene (S1 F001, jetzt Telegram) ═════

def test_ac5_enges_telegram_kanal_layout_schneidet_den_ausblick_nicht():
    """AC-5: Given ein Trip mit einem Telegram-eigenen Kanal-Layout, das
    "Böen" NICHT enthaelt, waehrend "Böen" in der Grundauswahl aktiv UND fuer
    die Vorschau gewaehlt ist / When die Telegram-Bubbles ueber den echten
    Versandpfad erzeugt werden / Then erscheint "Böen" trotzdem als Spalte im
    Ausblick, mit ihrem eigenen Wert.

    Mutation 5: wird die Aufloesung ein zweites Mal, diesmal aus dem
    kanal-kollabierten ``_dc_telegram``, gefahren (S1s F001 auf den zweiten
    Konsumenten uebertragen), faellt eine global aktive, ausdruecklich
    gewaehlte Groesse still aus dem Ausblick. Die exakte Zeilenpruefung faengt
    zusaetzlich den Versatz-Fall: bliebe das Label stehen und nur die Zelle
    wanderte, stuende das richtige Label vor der falschen Zahl.
    """
    t = trip(outlook_metrics=AUSWAHL,
             enabled_ids={"precipitation", "gust"},
             telegram_layout_ids={"precipitation"})
    from services.channel_list_resolver import resolve_channel_lists

    # #3237: die Telegram-Liste steht in der Tabelle "Was steht wo".
    assert {z.metric_id for z in
            resolve_channel_lists(t.display_config, "trip", "evening").telegram
            } == {"precipitation"}, (
        "Vorbedingung: das Telegram-Kanal-Layout muss enger sein als die "
        "Grundauswahl, sonst prueft dieser Test die Kanal-Kopplung nicht."
    )

    _, bubbles = versendete_teile(t)
    bubble = telegram_outlook_bubble(bubbles)

    assert bubble is not None, f"Keine Ausblick-Bubble: {bubbles!r} (AC-5)"
    assert _gedrehte_zeilen(bubble) == _gedreht_soll(), (
        "Das enge Telegram-Kanal-Layout hat den kanal-neutralen Ausblick "
        f"beschnitten oder die Zellen verschoben: {_gedrehte_zeilen(bubble)} (AC-5)")
