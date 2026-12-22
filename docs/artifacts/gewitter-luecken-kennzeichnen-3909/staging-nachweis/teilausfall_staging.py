"""#3909 AC-14 Staging-Nachweis: erzwungener Gewitter-TEILausfall (thunder_gap an 12-16 Uhr
Ortszeit), echt zugestellt ins Stalwart-Testpostfach, per IMAP zurueckgelesen.

Laeuft im Staging-Checkout (cwd) mit dessen .env. Rendert mit den echten Renderern des
ausgelieferten Stands; das Merkmal `thunder_gap` sitzt genau an den Punkten der UTC-Stunden
11-15 (wie es die Anreicherung bei einzelnen fehlenden Stunden setzt). Prueftdaten ohne
echte Namen (Testtrip, Seefeld/Innsbruck).
"""
import email
import imaplib
import json
import secrets
import sys
import time
from email.header import decode_header, make_header
from pathlib import Path

R = Path.cwd()
sys.path[:0] = [str(R), str(R / "src"), str(R / "tests"), str(R / "tests/tdd")]

from app.config import Settings  # noqa: E402
from output.channels.email import EmailOutput  # noqa: E402
from tests.helpers.gewitterquellen import (FEHLT, KEIN_AUSFALL, ascii_form,  # noqa: E402
                                           orte_formate, teilausfall, trip_formate,
                                           trip_reihe)
from tests.unit.test_gewitter_ausfall_sichtbar_3903 import (  # noqa: E402
    _saetze, _satz, orte_stellen, trip_stellen)
from datetime import date  # noqa: E402

OUT = Path(sys.argv[1])
EML = Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
EML.mkdir(parents=True, exist_ok=True)
TAG = f"GZ3909 {secrets.token_hex(3)}"
MITTAG_UTC = (11, 12, 13, 14, 15)
MITTAG_ORTSZEIT = ("12", "13", "14", "15", "16")
BERICHTSTAG = date(2026, 10, 29)
LUECKENHAFT = {
    "de": "Gewitterdaten lückenhaft: heute 12–16 Uhr ohne Daten, "
          "Einschätzung dort nur aus der Grundvorhersage",
    "en": "Thunderstorm data incomplete: today 12–16h without data, "
          "assessment there based on the general forecast only",
}
ergebnis = {"tag": TAG, "stand": (R / ".git/refs/heads/main").read_text().strip()
            if (R / ".git/refs/heads/main").exists() else None,
            "luecke": "thunder_gap an UTC 11-15 (Ortszeit 12-16 Uhr) am Berichtstag; "
                      "Orte: nur Seefeld, Innsbruck gesund",
            "mails": []}
soll = {}
ergebnis["pruefdaten"] = ("Trip-Etappe mit dni_wm2=0 (bedeckt), damit Sonne-Pille und Sonne-Spalte "
                          "zusammenpassen; die Fixture-Reihe ohne DNI loest im Validator den Sonne-"
                          "Widerspruch auch ohne Luecke aus (unabhaengig von #3909)")


def bedeckt(merkmal):
    r = trip_reihe({}, merkmal, bis=16)
    for dp in r.data:
        dp.dni_wm2 = 0.0
    return r


for lang in ("de", "en"):
    basis = Settings().for_testing()
    an = "gregor-test@henemm.com" if lang == "de" else "gregor-test+en@henemm.com"
    s = basis.model_copy(update={"mail_to": an})
    trip = trip_formate(teilausfall(*MITTAG_UTC), ankunft_utc=16, lang=lang,
                        reihe=bedeckt(teilausfall(*MITTAG_UTC)))
    trip_ok = trip_formate(ankunft_utc=16, lang=lang, reihe=bedeckt(KEIN_AUSFALL))
    orte = orte_formate({"Innsbruck": KEIN_AUSFALL,
                         "Seefeld": teilausfall(*MITTAG_UTC, tag=BERICHTSTAG)}, lang=lang)
    orte_ok = orte_formate({"Innsbruck": KEIN_AUSFALL, "Seefeld": KEIN_AUSFALL}, lang=lang)
    soll[lang] = {"Trip": (trip, trip_ok), "Orte": (orte, orte_ok)}
    for name, f, typ in (("Trip", trip, "trip-briefing"), ("Orte", orte, "compare")):
        for form in ("full", "compact"):
            betreff = f"[{TAG}] {name} {form} {lang}"
            if form == "full":
                EmailOutput(s).send(subject=betreff, body=f["html"], plain_text_body=f["text"],
                                    mail_type=typ, mail_format="full", lang=lang)
            else:
                EmailOutput(s).send(subject=betreff, body=f["kompakt"], html=False, mail_type=typ,
                                    mail_format="compact", lang=lang)
            ergebnis["mails"].append({"betreff": betreff, "lang": lang, "form": form,
                                      "name": name, "mail_type": typ})
            time.sleep(2)

st = Settings()
imap = imaplib.IMAP4_SSL(st.imap_host or st.smtp_host, st.imap_port)
imap.login(st.test_imap_user or st.imap_user, st.test_imap_pass or st.imap_pass)
imap.select("INBOX", readonly=True)
gefunden = {}
for _ in range(30):
    _, ids = imap.search(None, "SINCE", time.strftime("%d-%b-%Y"))
    for mid in ids[0].split()[-80:]:
        _, d = imap.fetch(mid, "(BODY.PEEK[])")
        roh = d[0][1]
        m = email.message_from_bytes(roh)
        sub = str(make_header(decode_header(m.get("Subject", ""))))
        if TAG in sub and sub not in gefunden:
            gefunden[sub] = (m, roh)
    if len(gefunden) >= len(ergebnis["mails"]):
        break
    time.sleep(10)
imap.logout()


def stellen(name, ausgabe_name, ausgaben):
    if name == "Trip":
        return [t for t in trip_stellen(ausgabe_name, ausgaben)["stunden"]
                if any(k[:2] == "12" for k in t)]
    return orte_stellen(ausgabe_name, ausgaben, "Seefeld")["stunden"]


def fragezeichen_genau(name, ausgabe_name, got, ok_render):
    mit, ohne = stellen(name, ausgabe_name, {ausgabe_name: got}), stellen(name, ausgabe_name, ok_render)
    if not mit or len(mit) != len(ohne):
        return False, f"Tabellen {len(mit)} vs {len(ohne)}"
    for t, b in zip(mit, ohne):
        erwartet = {k: ("?" if k[:2] in MITTAG_ORTSZEIT else v) for k, v in b.items()}
        if t != erwartet:
            return False, f"ist {t} soll {erwartet}"
    return True, {k: v for t in mit for k, v in t.items() if k[:2] in MITTAG_ORTSZEIT}


for e in ergebnis["mails"]:
    treffer = gefunden.get(e["betreff"])
    e["zugestellt"] = treffer is not None
    if not treffer:
        continue
    m, roh = treffer
    teile = {p.get_content_type(): p.get_payload(decode=True).decode(p.get_content_charset() or "utf-8")
             .replace("\r\n", "\n")
             for p in m.walk() if p.get_content_type() in ("text/html", "text/plain")}
    stamm = f"{e['name']}_{e['form']}_{e['lang']}"
    (EML / f"{stamm}.eml").write_bytes(roh)
    e["kopf"] = {k: m.get(k) for k in ("X-GZ-Mail-Type", "X-GZ-Lang", "X-GZ-Format", "To")}
    render, render_ok = soll[e["lang"]][e["name"]]
    ort = "Seefeld" if e["name"] == "Orte" else ""
    e["satz"], e["fragezeichen"], e["fehlt_satz_abwesend"] = {}, {}, {}
    for typ, inhalt in teile.items():
        aus = "kompakt" if e["form"] == "compact" else ("html" if typ == "text/html" else "text")
        erw = _satz(aus, LUECKENHAFT[e["lang"]], ort)
        e["satz"][typ] = _saetze(inhalt) == [erw]
        e["fehlt_satz_abwesend"][typ] = FEHLT[e["lang"]] not in inhalt \
            and ascii_form(FEHLT[e["lang"]]) not in inhalt
        if aus == "kompakt":
            e["fragezeichen"][typ] = "kompakt ohne Stundenverlauf (nur Satz)"
        else:
            ok, beleg = fragezeichen_genau(e["name"], aus, inhalt, render_ok)
            e["fragezeichen"][typ] = {"genau_12_16": ok, "stunden": beleg}
        (OUT / f"{stamm}.{'html' if typ == 'text/html' else 'txt'}").write_text(inhalt)

(OUT / "ergebnis.json").write_text(json.dumps(ergebnis, ensure_ascii=False, indent=1, default=str))


def gut(e):
    if not e.get("zugestellt"):
        return False
    fz = [v["genau_12_16"] for v in e["fragezeichen"].values() if isinstance(v, dict)]
    return all(e["satz"].values()) and all(e["fehlt_satz_abwesend"].values()) and all(fz) \
        and (e["form"] == "compact" or len(fz) == 2)


ok = all(gut(e) for e in ergebnis["mails"])
print(json.dumps({"tag": TAG, "ok": ok, "mails": [(e["betreff"], gut(e)) for e in ergebnis["mails"]]},
                 ensure_ascii=False, indent=1))
sys.exit(0 if ok else 1)
