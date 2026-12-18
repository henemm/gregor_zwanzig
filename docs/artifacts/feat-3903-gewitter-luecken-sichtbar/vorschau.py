"""Vorschau #3903: Heute (echter Renderer) neben Entwurf A/B; tg.json aus heute.py."""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "orte-telegram-nachpruefung-3869"))
from render_ios import seite
out = Path(sys.argv[1])
heute = json.loads((out / "tg.json").read_text())[1]
HINWEIS = re.search(r"\n<blockquote expandable>(Gewitterdaten.*?)</blockquote>", heute, re.S)
ohne = heute.replace(HINWEIS.group(0), "")
FEHLT = "⚠️ Gewitterdaten fehlen: Quelle nicht erreichbar, Einschätzung nur aus der Grundvorhersage"
LUECKE = "⚠️ Gewitterdaten lückenhaft: heute 12–16 Uhr und Sa, So ohne Daten, Einschätzung dort nur aus der Grundvorhersage"

def frage(text, stunden, tage):
    text = text.replace("⚡ Gewitter –", "⚡ Gewitter ?")
    text = re.sub(r"^(\d\d .*)–(?=$|</pre>)", lambda m: m[1] + ("?" if int(m[1][:2]) in stunden else "–"), text, flags=re.M)
    def ausblick(m):
        z = iter(range(3))
        return re.sub("–", lambda _: "?" if next(z) in tage else "–", m[0])
    return re.sub(r"^Gewitter  .*$", ausblick, text, flags=re.M)

def satz(text, s):
    return text.replace("⚡ Gewitter ?", "⚡ Gewitter ?\n" + s)

def zu(text, s):
    return text + "\n<blockquote expandable>" + s.replace("⚠️ ", "") + "</blockquote>"

alle, teil = range(24), range(12, 17)
voll_f, teil_f = frage(ohne, alle, {0, 1, 2}), frage(ohne, teil, {1, 2})
reihen = {
  "ausfall": [("Heute", "Quelle ganz ausgefallen. Überall steht „–“, der Hinweis ganz unten im Zusatzblock.", [heute], False),
              ("Entwurf A (Empfehlung)", "„?“ statt „–“, der Grund steht direkt unter den Werten.", [satz(voll_f, FEHLT)], False),
              ("Entwurf B", "Nur „?“, der Grund bleibt unten im Zusatzblock.", [zu(voll_f, FEHLT)], False)],
  "luecke": [("Heute", "Quelle liefert nur einen Teil. Kein Hinweis.", [ohne], False),
             ("Entwurf A (Empfehlung)", "„?“ nur dort, wo Daten fehlen, der Satz nennt Stunden und Tage.", [satz(teil_f, LUECKE)], False),
             ("Entwurf B", "Nur „?“, der Grund unten im Zusatzblock.", [zu(teil_f, LUECKE)], False)],
}
for n, sp in reihen.items():
    for thema in ("hell", "dunkel"):
        (out / f"{n}-{thema}.html").write_text(seite(sp, thema))
