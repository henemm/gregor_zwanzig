"""Bildet die Darstellung von Telegram iOS nach (Regeln aus dem offenen Quelltext
TelegramMessenger/Telegram-iOS: StringWithAppliedEntities, InteractiveTextComponent):
Text 17pt SF, Zitat 14pt, <pre> Menlo 13pt, Zitat ueber 3 Zeilen eingeklappt, ein <pre>
im Zitat TEILT es in mehrere Bloecke; Blasenbreite = Geraet - 36, Text - 28, Block - 18."""
import html, re, sys

CSS = """
body{margin:0;font-family:-apple-system,"SF Pro Text",sans-serif;background:var(--bg);color:var(--fg)}
.hell{--bg:#d5dfe8;--bub:#fff;--fg:#000;--mut:#8a8f94;--q:#3b82d6;--qb:rgba(59,130,214,.10);--c:#6b7683;--cb:rgba(107,118,131,.12)}
.dunkel{--bg:#0e1621;--bub:#212d3b;--fg:#fff;--mut:#8ea0b2;--q:#6ab2f2;--qb:rgba(106,178,242,.13);--c:#93a7bb;--cb:rgba(0,0,0,.28)}
.reihe{display:flex;gap:26px;padding:18px;align-items:flex-start;width:max-content}
.sp h2{font-size:19px;margin:0 0 4px}.sp p{font-size:14px;color:var(--mut);margin:0 0 10px;min-height:54px;max-width:380px}
.bub{background:var(--bub);border-radius:17px;padding:7px 11px 9px 17px;box-sizing:border-box;margin:0 0 8px 3px;font-size:17px;line-height:21px;width:fit-content}
.b{position:relative;padding:3px 7px 3px 9px;border-radius:4px;margin:3px 0;font-size:14px;line-height:17.5px;white-space:pre-wrap}
.q{background:var(--qb);border-left:3px solid var(--q);padding-left:6px}
.c{background:var(--cb);border-left:3px solid var(--c);padding-left:6px;font:13px/16px Menlo,monospace;white-space:pre-wrap;overflow-wrap:anywhere}
.zu{max-height:52.5px;overflow:hidden;-webkit-mask-image:linear-gradient(#000 62%,rgba(0,0,0,.25))}
.pf{position:absolute;right:6px;bottom:2px;color:var(--q);font-size:13px;font-weight:700}
.t{white-space:pre-wrap}
"""


def bloecke(nachricht):
    """[(art, html)] wie iOS: pre teilt das Zitat."""
    out = []
    for teil in re.split(r"(<blockquote expandable>.*?</blockquote>)", nachricht, flags=re.S):
        zitat = teil.startswith("<blockquote")
        inner = re.sub(r"</?blockquote[^>]*>", "", teil)
        for s in re.split(r"(<pre>.*?</pre>)", inner, flags=re.S):
            if not s.strip("\n"):
                continue
            if s.startswith("<pre>"):
                out.append(("c", s[5:-6]))
            else:
                out.append(("q" if zitat else "t", s.strip("\n")))
    return out


def blase(nachricht, breite, auf=False):
    text = breite - 36 - 6 - 6 - 22 - 0
    teile = []
    for art, h in bloecke(nachricht):
        if art == "t":
            teile.append(f'<div class="t">{h}</div>')
        elif art == "c":
            teile.append(f'<div class="b c">{h}</div>')
        else:
            teile.append(f'<div class="b q z" data-auf="{int(auf)}"><div class="i">{h}</div></div>')
    return f'<div class="bub" style="max-width:{text + 28}px">{"".join(teile)}</div>'


JS = """<script>document.querySelectorAll('.z').forEach(z=>{const i=z.firstChild;const zeilen=i.getBoundingClientRect().height/17.5;
if(zeilen>3.2){z.insertAdjacentHTML('beforeend','<span class=pf>'+(z.dataset.auf=='1'?'⌃':'⌄')+'</span>');if(z.dataset.auf!='1')i.classList.add('zu')}})</script>"""


def seite(spalten, thema, breite=393):
    """spalten: [(titel, untertitel, [nachrichten], auf)]"""
    s = "".join(f'<div class="sp" style="width:{breite}px"><h2>{html.escape(t)}</h2><p>{u}</p>'
                + "".join(blase(n, breite, auf) for n in ns) + "</div>" for t, u, ns, auf in spalten)
    return f'<!doctype html><html lang="de"><meta charset="utf-8"><style>{CSS}</style><body class="{thema}"><div class="reihe">{s}</div>{JS}'
