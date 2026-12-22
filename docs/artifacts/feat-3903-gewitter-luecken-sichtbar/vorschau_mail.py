"""Orte-Mail: Heute (echter Renderer) neben Entwurf A, aus mail.html von heute.py."""
import re, sys
from pathlib import Path
out = Path(sys.argv[1]); h = (out / "mail.html").read_text()
zeile = re.search(r"<tr[^>]*>(?:(?!</tr>).)*>Gewitter<(?:(?!</tr>).)*</tr>", h, re.S)
neu = re.sub(r'<span[^>]*border-radius:50%[^>]*></span>', "?", zeile[0])
assert neu != zeile[0]
a = h.replace(zeile[0], neu)
def letzte(m):  # letzte Zelle (Thdr) einer Zeile mit "–"
    return re.sub(r"(.*)–", r"\1?", m[0], flags=re.S)
kopf, rest = a.split("Stundenverlauf", 1)
a = kopf + "Stundenverlauf" + re.sub(r"<tr[^>]*>(?:(?!</tr>).)*–(?:(?!</tr>).)*</tr>", letzte, rest, flags=re.S)
a = a.replace("Innsbruck: Gewitterdaten fehlen", "⚠️ Innsbruck: Gewitterdaten fehlen")
(out / "mail-a.html").write_text(a)
