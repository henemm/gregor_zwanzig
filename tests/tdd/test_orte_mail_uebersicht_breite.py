"""Orte-Mail-Übersicht passt ihre Mindestbreite der Ortszahl an (#3907).

Bug aus Nutzersicht: In der Orte-Mail mit EINEM Ort liegt die Wert-Spalte der
Übersicht am Handy (393 pt) außerhalb des Bildes, weil die Tabelle fest
``min-width:760px`` trägt. Spec: docs/specs/fast/fix-3907-orte-mail-ein-ort.md

Kern-Schicht: echter Renderer (``render_compare_email``) mit Golden-Fixture,
kein Mock; AC-3 rendert das HTML in Chromium 393 px mobil und misst die
Bounding-Box der Zellen gegen die Viewport-Breite.
"""
from __future__ import annotations

import copy
import dataclasses
import re

import pytest

from tests.helpers.vergleichs_mail_fixture import build_result, render_mail

ABSCHNITT = {"de": "ÜBERSICHT", "en": "OVERVIEW"}
SCROLL_HINT = {"de": "← scrollen", "en": "← scroll"}


def _result_mit(n: int):
    """ComparisonResult mit genau ``n`` erfolgreichen Orten (ohne Fehlerort)."""
    res = build_result(mit_fehlerort=False)
    orte = list(res.locations)
    while len(orte) < n:
        extra = copy.deepcopy(orte[len(orte) % 3])
        # Location ist frozen: Kopie mit neuer Kennung/Name statt Zuweisung.
        extra.location = dataclasses.replace(
            extra.location, id=f"golden-extra-{len(orte)}", name=f"Ort{len(orte)}")
        orte.append(extra)
    res.locations = orte[:n]
    return res


def _uebersicht(html: str, lang: str) -> tuple[str, str]:
    """(Abschnittskopf, öffnendes <table>-Tag der Übersichtstabelle)."""
    start = html.index(ABSCHNITT[lang])
    kopf_start = html.rindex("<table", 0, start)
    kopf_ende = html.index("</table>", start)
    tab_start = html.index("<table", kopf_ende)
    tab_tag = html[tab_start:html.index(">", tab_start) + 1]
    return html[kopf_start:kopf_ende], tab_tag


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac1_ein_ort_ohne_mindestbreite_und_ohne_scrollhinweis(lang):
    """AC-1: GIVEN genau ein Ort WHEN Übersicht gerendert THEN kein min-width, kein Hinweis."""
    html, _ = render_mail(lang=lang, result=_result_mit(1))
    kopf, tag = _uebersicht(html, lang)
    assert "min-width" not in tag, f"Übersicht mit 1 Ort trägt noch Mindestbreite: {tag}"
    assert SCROLL_HINT[lang] not in kopf, "Hinweis „scrollen“ steht trotz 1 Ort im Kopf"


@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("n", [2, 3, 4])
def test_ac2_mehrere_orte_mindestbreite_nach_ortszahl(lang, n):
    """AC-2: GIVEN n>=2 Orte WHEN gerendert THEN min-width=(140+130n)px, Hinweis bleibt."""
    html, _ = render_mail(lang=lang, result=_result_mit(n))
    kopf, tag = _uebersicht(html, lang)
    m = re.search(r"min-width:(\d+)px", tag)
    assert m, f"Übersicht mit {n} Orten ohne Mindestbreite: {tag}"
    assert int(m.group(1)) == 140 + 130 * n, f"{n} Orte: min-width {m.group(1)}px"
    assert SCROLL_HINT[lang] in kopf, f"Hinweis „scrollen“ fehlt bei {n} Orten"


def _zellen_rechts(html: str, tmp_path, name: str) -> tuple[list[list[float]], float]:
    """Rendert in 393 px mobil; liefert je Zeile die rechten Kanten der Zellen."""
    from playwright.sync_api import sync_playwright

    _, tag = _uebersicht(html, "de")
    markiert = html.replace(tag, tag[:-1] + ' id="t3907">', 1)
    pfad = tmp_path / f"{name}.html"
    pfad.write_text(markiert, encoding="utf-8")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 393, "height": 852},
                                  device_scale_factor=3, is_mobile=True)
        page = ctx.new_page()
        page.goto(f"file://{pfad}")
        zeilen = page.evaluate("""() => Array.from(
            document.querySelectorAll('#t3907 tbody tr')).map(tr =>
            Array.from(tr.children).map(td => td.getBoundingClientRect().right))""")
        breite = page.evaluate("() => window.innerWidth")
        page.screenshot(path=str(tmp_path / f"{name}.png"), full_page=True)
        browser.close()
    return zeilen, breite


@pytest.mark.parametrize("n", [1, 3])
def test_ac3_erste_wertspalte_im_handybild_sichtbar(tmp_path, n):
    """AC-3: GIVEN 1 bzw. 3 Orte WHEN 393 px mobil THEN erste Wert-Spalte ganz sichtbar."""
    html, _ = render_mail(lang="de", result=_result_mit(n))
    zeilen, breite = _zellen_rechts(html, tmp_path, f"orte_{n}")
    assert zeilen, "Keine Zeilen in der Übersicht gefunden"
    for z in zeilen:
        assert len(z) >= 2 and z[1] <= breite, (
            f"{n} Orte: erste Wert-Spalte endet bei {z[1]:.0f}px, "
            f"Viewport {breite}px (Bild: {tmp_path})")
