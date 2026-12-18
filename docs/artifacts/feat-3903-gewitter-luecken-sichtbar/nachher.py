"""Sichtnachweis nach der Umsetzung: echte Renderer mit Gewitterausfall, netzfrei.

Links Trip-Mail, dann Orte-Mail (ein Ort betroffen), rechts beide Telegram-Texte."""
import sys
from pathlib import Path

R = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(R), str(R / "src"), str(R / "tests"), str(R / "tests/tdd")]
from playwright.sync_api import sync_playwright  # noqa: E402

from tests.helpers.gewitterquellen import AUSFALL, KEIN_AUSFALL, orte_formate, trip_formate  # noqa: E402

out, ziel = Path(sys.argv[1]), Path(sys.argv[2])
trip, orte = trip_formate(AUSFALL), orte_formate({"Seefeld": AUSFALL, "Innsbruck": KEIN_AUSFALL})
tg = "".join(f"<h2>{n}</h2>" + "".join(f"<div class=b>{b}</div>" for b in f["telegram"])
             for n, f in (("Trip-Telegram", trip), ("Orte-Telegram", orte)))
(out / "tg.html").write_text("<meta charset=utf-8><style>body{font:14px sans-serif;background:#cfe3c8}"
                             ".b{background:#fff;white-space:pre-wrap;border-radius:10px;padding:8px;"
                             "margin:8px}</style>" + tg)
(out / "trip.html").write_text(trip["html"])
(out / "orte.html").write_text(orte["html"])
rahmen = "".join(f"<iframe src='{n}.html' style='width:{b}px;height:{h}px;border:0'></iframe>"
                 for n, b, h in (("trip", 700, 2900), ("orte", 700, 2900), ("tg", 480, 2900)))
(out / "alle.html").write_text(f"<meta charset=utf-8><body style='display:flex;margin:0'>{rahmen}")
with sync_playwright() as p:
    b = p.chromium.launch()
    s = b.new_page(viewport={"width": 1890, "height": 2900})
    s.goto((out / "alle.html").as_uri())
    s.screenshot(path=str(ziel))
    b.close()
