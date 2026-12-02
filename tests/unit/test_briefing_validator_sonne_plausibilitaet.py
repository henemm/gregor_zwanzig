# doc-compliance-test
"""Sonnen-Plausibilitaet des Briefing-Mail-Pruefers (#1432).

Zwei Fehlerbilder, eine Ursache: Jede Stundentabelle steht doppelt im HTML
(Desktop-Fassung + byte-identische Handy-Fassung aus demselben
_render_html_table-Aufruf). Der Pruefer summierte ueber ALLE Tabellenbloecke:

1. Roh-Modus: Summe exakt verdoppelt -> falscher Alarm bei korrekter Mail
   (Beleg #1432: "Pill 552 min vs. Tabelle 1104 min", 1104 = 2 x 552).
2. Emoji-Modus (Standardfall): Spalte ohne 'X h'-Zahlen -> Pruefung wurde
   uebersprungen und hat faktisch nie etwas geprueft.

Erwartung nach Fix: identische Tabellenbloecke werden dedupliziert (echte
Mehr-Etappen-Tabellen mit unterschiedlichen Zeitzellen summieren weiter),
und im Emoji-Modus greift eine Obergrenzen-Pruefung ueber die Sonne-Spalte.

Prueft den PRUEFER (Werkzeug-Compliance), kein Produkt-Verhalten — daher
``# doc-compliance-test``; die HTML-Prueflinge sind synthetisch.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

_HERE = Path(__file__).resolve()
_VALIDATOR = _HERE.parents[2] / ".claude" / "hooks" / "briefing_mail_validator.py"


def _load_validator():
    spec = importlib.util.spec_from_file_location("bmv1432", str(_VALIDATOR))
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def _tbl(rows: list[tuple[str, str]]) -> str:
    trs = "".join(f"<tr><td>{t}</td><td>{s}</td></tr>" for t, s in rows)
    return (
        "<table><tr><th>Zeit</th><th>Sonne</th></tr>" + trs + "</table>"
    )


def _mail(pill_min: int, desktop_tables: list[str]) -> str:
    """Baut das Renderer-Muster nach: Pill + je Tabelle Desktop- UND
    byte-identische Mobile-Fassung (nur anders gewickelt)."""
    parts = [f"<span>Sonne {pill_min / 60:.1f}h</span>"]
    for tbl in desktop_tables:
        parts.append('<div class="section desktop-only">' + tbl + "</div>")
        parts.append(
            '<div class="mobile-compact">'
            '<div style="overflow-x:auto;">' + tbl + "</div></div>"
        )
    return "".join(parts)


def test_doppelt_gerenderte_tabelle_zaehlt_einfach():
    """Given Pill 552 min und eine 9.2-h-Tabelle in Desktop- UND
    Mobile-Fassung / When der Pruefer die Plausibilitaet prueft / Then
    meldet er KEINEN Widerspruch (#1432 Fall 1: vorher 1104 vs. 552)."""
    v = _load_validator()
    tbl = _tbl([("09:00", "4.6 h"), ("10:00", "4.6 h")])
    errors = v._check_metric_plausibility(_mail(552, [tbl]))
    assert errors == []


def test_zwei_echte_etappen_summieren_weiter():
    """Given zwei VERSCHIEDENE Etappen-Tabellen (andere Zeitzellen) mit je
    4.6 h / When der Pruefer prueft / Then summiert er beide (Dedup frisst
    keine echten Etappen): Pill 552 ist stimmig, Pill 300 widerspricht."""
    v = _load_validator()
    t1 = _tbl([("09:00", "2.3 h"), ("10:00", "2.3 h")])
    t2 = _tbl([("13:00", "2.3 h"), ("14:00", "2.3 h")])
    assert v._check_metric_plausibility(_mail(552, [t1, t2])) == []
    errors = v._check_metric_plausibility(_mail(300, [t1, t2]))
    assert len(errors) == 1 and "Sonne" in errors[0]


def test_emoji_modus_obergrenze_greift():
    """Given Pill 552 min, aber die Sonne-Spalte zeigt nur 4 Emoji-Stunden
    (Obergrenze 240 min) / When der Pruefer prueft / Then schlaegt er an
    (#1432 Fall 2: vorher blind uebersprungen)."""
    v = _load_validator()
    tbl = _tbl(
        [("09:00", "☀️"), ("10:00", "🌤️"), ("11:00", "⛅"), ("12:00", "🌥️")]
    )
    errors = v._check_metric_plausibility(_mail(552, [tbl]))
    assert len(errors) == 1 and "Sonne" in errors[0]


def test_emoji_modus_plausible_pille_bleibt_stumm():
    """Given Pill 180 min bei 8 sonnenfaehigen Emoji-Stunden plus Nacht-,
    Wolken- und Leerzellen / When der Pruefer prueft / Then bleibt er stumm
    (Nacht/dichte Wolken/Leer zaehlen nicht als Fehl-Obergrenze)."""
    v = _load_validator()
    tbl = _tbl(
        [(f"{h:02d}:00", "☀️") for h in range(9, 17)]
        + [("06:00", "☁️"), ("21:00", "🌙"), ("22:00", "–")]
    )
    errors = v._check_metric_plausibility(_mail(180, [tbl]))
    assert errors == []


def test_ausblick_tabelle_mit_gleichem_header_verfaelscht_die_summe_nicht():
    """Given eine 'kein Regen'-Pille, eine Stundentabelle mit 0.0 mm Regen UND
    einen 3-Tages-Ausblick MIT eigener 'Rain'-Spalte (#2136/ADR-0068: der
    Ausblick traegt seither denselben col_label-Kuerzel-Text wie die
    Stundentabelle) / When der Pruefer prueft / Then zaehlt er NUR die
    Stundentabelle — der TAEGLICHE Ausblickswert (2.5/1.0 mm) darf die
    'kein Regen'-Summe nicht verfaelschen (#2136-Folgebug; Unterscheidungs-
    merkmal ist der feste 'Tag'-Erstkopf des Ausblicks)."""
    v = _load_validator()
    hourly = (
        "<table><tr><th>Zeit</th><th>Rain</th></tr>"
        "<tr><td>09:00</td><td>0.0</td></tr>"
        "<tr><td>10:00</td><td>0.0</td></tr></table>"
    )
    outlook = (
        "<table><tr><th>Tag</th><th>Rain</th></tr>"
        "<tr><td>Mo</td><td>2.5</td></tr>"
        "<tr><td>Di</td><td>1.0</td></tr></table>"
    )
    html = (
        "<span>kein Regen</span>"
        + '<div class="section desktop-only">' + hourly + "</div>"
        + '<div class="mobile-compact"><div style="overflow-x:auto;">'
        + hourly + "</div></div>"
        + outlook
    )
    assert v._check_metric_plausibility(html) == []


def _night_section(tbl: str) -> str:
    """Renderer-Muster der 'Nacht am Ziel'-Sektion (html.py): h3-Kopf vor
    der Desktop-Tabelle, Kopf-Div vor der Mobile-Fassung."""
    return (
        '<div class="section desktop-only"><h3>🌙 Nacht am Ziel (1800m)</h3>'
        "<p>Ankunft 19:00 → Morgen 06:00</p>" + tbl + "</div>"
        '<div class="mobile-compact"><div>🌙 Nacht am Ziel (1800m)</div>'
        + tbl + "</div>"
    )


def _mehrsegment_mail(pill_min: int) -> str:
    """Zwei Segmente mit doppelt gerenderter Nahtstunde 12:00 (5 distinkte
    Etappenstunden je 1.0 h = 300 min) plus 'Nacht am Ziel'-Tabelle."""
    s1 = _tbl([("09:00", "1.0 h"), ("10:00", "1.0 h"), ("11:00", "1.0 h"),
               ("12:00", "1.0 h")])
    s2 = _tbl([("12:00", "1.0 h"), ("13:00", "1.0 h")])
    night = _tbl([("18:00", "1.0 h"), ("20:00", "0.3 h")])
    return _mail(pill_min, [s1, s2]) + _night_section(night)


def test_mehrsegment_etappe_mit_nahtstunden_und_nacht_ist_bestehbar():
    """Given eine Etappe aus zwei Segmenten, deren Nahtstunde (12:00) bewusst
    in BEIDEN Segmenttabellen steht, plus eine 'Nacht am Ziel'-Tabelle, und
    eine Pill 300 min = 5 distinkte Etappenstunden / When der Pruefer prueft /
    Then meldet er KEINEN Widerspruch (#2104: vorher Summe ueber alle Zeilen
    = 6 h Segmente + 1.3 h Nacht = 438 min vs. 300)."""
    v = _load_validator()
    assert v._check_metric_plausibility(_mehrsegment_mail(300)) == []


def test_mehrsegment_etappe_echte_verletzung_faellt_weiter_auf():
    """Given dieselbe Mehrsegment-Etappe (300 min), aber eine Pill von
    120 min / When der Pruefer prueft / Then meldet er weiterhin einen
    Sonne-Widerspruch (Dedup/Nacht-Ausschluss frisst keine Verletzungen)."""
    v = _load_validator()
    errors = v._check_metric_plausibility(_mehrsegment_mail(120))
    assert len(errors) == 1 and "Sonne" in errors[0]


# --- #3091 F002: Pille liest das Tagesfenster, Tabellen nur den Etappenteil ---

def _zwei_zeilen():
    return _tbl([("09:00", "2.3 h"), ("10:00", "2.3 h")])  # 276 min, 2 Zeilen


def test_fenster_pille_gleich_summe_plus_restfenster_besteht():
    """Fenster 5 h, 2 Tabellenzeilen: Rest 3 h = 180 min. Summe 276 + 180 = 456
    besteht; Summe selbst (Rest ohne Sonne) besteht ebenso."""
    v = _load_validator()
    assert v._check_metric_plausibility(_mail(456, [_zwei_zeilen()]), "de", 5) == []
    assert v._check_metric_plausibility(_mail(276, [_zwei_zeilen()]), "de", 5) == []


def test_fenster_pille_ueber_summe_plus_rest_scheitert():
    """Summe + Restfenster + 10 min scheitert (Mutation rest_min=100000 wird rot)."""
    v = _load_validator()
    errors = v._check_metric_plausibility(_mail(466, [_zwei_zeilen()]), "de", 5)
    assert len(errors) == 1 and "Sonne" in errors[0]


def test_fenster_pille_unter_summe_scheitert():
    """Die Tabelle ist Teilmenge des Fensters: Pille < Summe ist immer ein Fehler."""
    v = _load_validator()
    errors = v._check_metric_plausibility(_mail(240, [_zwei_zeilen()]), "de", 5)
    assert len(errors) == 1 and "Sonne" in errors[0]


def test_fenster_ohne_angabe_bleibt_streng():
    """Ohne Fensterstunden (CLI ohne --konfig): Pille 456 vs Tabelle 276 scheitert."""
    v = _load_validator()
    errors = v._check_metric_plausibility(_mail(456, [_zwei_zeilen()]))
    assert len(errors) == 1 and "Sonne" in errors[0]


def _full_briefing(pill_min: int):
    """Echte Trip-Briefing-MIME (full, de) mit Sonne-Pille und EINER
    responsiven Stundentabelle (2 Zeilen, 276 min), wie sie IMAP liefert."""
    import email
    from email.message import EmailMessage

    html = (
        "<div>Tag 3 - GR20</div>"
        f"<span>Sonne {pill_min / 60:.1f}h</span>"
        + _zwei_zeilen().replace("<table>", '<table data-table="resp">')
        + "<div>05 · Ausblick</div><div>Nächste Etappen</div>"
        "<table><tr><td>Mi · Etappe 4</td></tr>"
        "<tr><td>12–18°C</td><td>2mm</td><td>15 km/h</td></tr></table>"
    )
    msg = EmailMessage()
    msg["Subject"] = "GR20 - Evening Report"
    msg["From"] = "gregor_zwanzig@henemm.com"
    msg["To"] = "gregor-test@henemm.com"
    msg["X-GZ-Mail-Type"] = "trip-briefing"
    msg["X-GZ-Format"] = "full"
    msg["X-GZ-Lang"] = "de"
    msg.set_content("GR20 Evening Report\nTag 3")
    msg.add_alternative(html, subtype="html")
    return email.message_from_bytes(msg.as_bytes())


def test_validate_message_ohne_konfig_ist_sonne_streng():
    """#3091 F-R4-1: der echte Einstieg validate_message OHNE soll/--konfig
    (CLI-Pfad) prueft die Sonne streng: Pille 456 vs Tabelle 276 scheitert
    (Mutation 'stunden = None -> 24' im else-Zweig wird rot)."""
    v = _load_validator()
    ok, errors = v.validate_message(_full_briefing(456))
    assert not ok
    assert any("Sonne" in e for e in errors), errors


def test_validate_message_ohne_konfig_stimmige_sonne_besteht():
    """Gegenprobe: Pille gleich Tabellensumme (276 min) -> bestanden,
    der strenge Test ist also nicht trivial rot."""
    v = _load_validator()
    ok, errors = v.validate_message(_full_briefing(276))
    assert ok and errors == [], errors


# --- #3091 F-R7-1: Tagesfenster aus der Trip-Konfiguration ins Soll ---

def _soll_fenster_6_12(v) -> dict:
    """Soll aus einem echten Trip-JSON mit Tagesfenster 06-12 (statt Vorgabe 04-19)."""
    from tests.tdd._einstellung_gleich_mail_trip_fixtures import trip_json

    daten = trip_json(["temperature", "wind", "precipitation"],
                      report_config={"day_window_start_hour": 6, "day_window_end_hour": 12})
    return v._soll_modul().soll_aus_daten(daten)


def _sonne_fehler(errors: list[str]) -> list[str]:
    return [e for e in errors if "Sonne-Widerspruch" in e]


def test_soll_traegt_tagesfenster_der_konfiguration():
    """Given report_config day_window 6/12 / When das Soll gebaut wird / Then
    steht (6, 12) in jedem Bericht (nicht die Vorgabe 4-19)."""
    v = _load_validator()
    soll = _soll_fenster_6_12(v)
    assert {r: s["tagesfenster"] for r, s in soll["je_report"].items()} == {
        "morning": (6, 12), "evening": (6, 12)}


def test_validate_message_sonne_rechnet_mit_fenster_der_konfiguration():
    """Fenster 06-12 = 7 h, 2 Tabellenzeilen (276 min): Rest 5 h = 300 min.
    Pille 576 ist stimmig, Pille 600 widerspricht -- mit der Vorgabe 4-19
    (Rest 14 h) waere 600 stimmig, die Mutation 'fester Wert' wird also rot.
    Geprueft wird nur das Sonne-Urteil; die synthetische Mail weicht vom
    uebrigen Soll (Spalten, Ausblick) bewusst ab."""
    v = _load_validator()
    soll = _soll_fenster_6_12(v)
    _ok, errors = v.validate_message(_full_briefing(576), soll=soll)
    assert _sonne_fehler(errors) == [], errors
    _ok, errors = v.validate_message(_full_briefing(600), soll=soll)
    assert len(_sonne_fehler(errors)) == 1, errors


def test_fenster_emoji_modus_obergrenze_plus_rest():
    """Emoji-Modus: 4 sonnige Zeilen (Obergrenze 240), Fenster 6 h -> Rest 120.
    Pille 360 besteht, 370 scheitert."""
    v = _load_validator()
    tbl = _tbl([("09:00", "☀️"), ("10:00", "🌤️"), ("11:00", "⛅"), ("12:00", "🌥️")])
    assert v._check_metric_plausibility(_mail(360, [tbl]), "de", 6) == []
    errors = v._check_metric_plausibility(_mail(370, [tbl]), "de", 6)
    assert len(errors) == 1 and "Sonne" in errors[0]
