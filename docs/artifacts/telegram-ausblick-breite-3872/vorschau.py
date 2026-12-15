"""Vorschau #3872: Heute (echter Renderer, erfundene Orte) neben Entwurf A, B, C.
Aufruf: uv run python docs/artifacts/telegram-ausblick-breite-3872/vorschau.py <zielordner>"""
import importlib.util
import re
import sys
from pathlib import Path

R = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(R), str(R / "src")]
from tests.tdd import _3869_orte_telegram_helfer as H  # noqa: E402

sp = importlib.util.spec_from_file_location(
    "render_ios", R / "docs/artifacts/orte-telegram-nachpruefung-3869/render_ios.py")
ios = importlib.util.module_from_spec(sp)
sp.loader.exec_module(ios)

GROESSEN = ["temperature", "wind_chill", "wind", "gust", "rain_probability", "fresh_snow"]
punkte = H.ausblick(je=lambda d, h: {"t2m_c": -12.0 + 2 * (h > 12),
                                     "wind_chill_c": -19.0 - d + 2 * (h > 12)})
heute = H.telegram(H.abo([H.zeile(m, hourly=False) for m in GROESSEN]),
                   result=H.ergebnis(H.ort(outlook=punkte)))[1]
heute = re.sub(r"\n?<blockquote expandable>.*?</blockquote>", "", heute, flags=re.S)
alt = re.findall(r"<pre>.*?</pre>", heute, flags=re.S)[-1]
zeilen = alt[5:-6].split("\n")
paare, i = [], 1
while i < len(zeilen):
    if i + 1 < len(zeilen) and zeilen[i + 1].startswith(" "):
        paare.append((zeilen[i], zeilen[i + 1].split()))
        i += 2
    else:
        teile = zeilen[i].split()
        paare.append((" ".join(teile[:-3]), teile[-3:]))
        i += 1


def tabelle(namen, tage, von, bis, ende0, breite=7):
    out = [" " * (ende0 - len(tage[von])) + tage[von]
           + "".join(f" {t:>{breite}}" for t in tage[von + 1:bis])]
    for (_, werte), name in zip(paare, namen):
        w = werte[von:bis]
        out.append(name + w[0].rjust(ende0 - len(name)) + "".join(f" {x:>{breite}}" for x in w[1:]))
    return "<pre>" + "\n".join(out) + "</pre>"


voll = [n for n, _ in paare]
kurz = [{"Temperatur °": "Temp °", "Gefühlt °": "Gef. °"}.get(n, n) for n in voll]
tage = zeilen[0].split()
a = heute.replace(alt, tabelle(kurz, tage, 0, 3, 16))
b = heute.replace(alt, tabelle(voll, tage, 0, 2, 20) + "\n" + tabelle(voll, tage, 2, 3, 20))
c = heute.replace(alt, tabelle(voll, tage, 0, 3, 20))
spalten = [
    ("Heute", "Werte rutschen unter den Namen, zwei Zeilen je Größe", [heute], False),
    ("Entwurf A (gewählt)", "Eine Zeile je Größe. Nur wo es eng wird: „Temp °“, „Gef. °“", [a], False),
    ("Alternative B", "Tabelle nach Tagen geteilt: volle Namen, jede Größe zweimal", [b], False),
    ("Alternative C", "Breitere Tabelle (36 statt 32 Zeichen): auf 375 pt ohne Reserve", [c], False)]
ziel = Path(sys.argv[1])
for thema in ("hell", "dunkel"):
    (ziel / f"vorschau-{thema}.html").write_text(ios.seite(spalten, thema, 375), encoding="utf-8")
print(a)
