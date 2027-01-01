"""PROBEWOCHE #4195: ein Text aus einem Guss und seine strenge Prüfung (gehört zu ``probewoche_4195_vortag.py``).

Das Modell schreibt fortlaufend, liefert den Text aber in Stücken, jedes mit genau einem Bezug auf eine
gerechnete Aussage. Die Stücke ergeben hintereinander gelesen den Text. Geprüft wird jedes Stück nur gegen
seinen Bezug; der Bezug selbst wird nicht geglaubt: Themen, Steigerungen und Tageswörter müssen zu ihm passen.
"""
from __future__ import annotations

import re

from experiment_4192_vortag_llm import _ZAHLWORT, zahlen_im_text

WOERTER, SATZ_WOERTER = 80, 26

SYSTEM = """Du schreibst einen kurzen Wetterbericht auf Deutsch, aus einem Guss, so wie ein ortskundiger Mensch ihn einem Freund erzählt: fließend, freundlich-nüchtern, in einfachen Sätzen, die aufeinander aufbauen. Zwei Absätze, zusammen 45 bis 70 Wörter. Alle Urteile stehen fest.
Absatz 1: was sich gegenüber gestern spürbar ändert (das Wichtigste zuerst), dann knapp, was gleich bleibt.
Absatz 2: der Tag im Verlauf, mit bester und schlechtester Zeit, möglichst in zeitlicher Reihenfolge. Der übrige Verlauf von Regen und Wind nur, wenn er etwas Neues sagt.

FORM: Jeder Absatz ist eine Liste von Stücken. Hintereinander gelesen ergeben die Stücke den fertigen Text. Ein Stück ist ein ganzer Satz oder ein Satzteil und spricht nur über seinen „bezug“, einen Eintrag der Daten. Wechselt mitten im Satz das Thema, beginnt dort ein neues Stück. Alle Einträge unter „pflicht“ müssen vorkommen, die anderen dürfen fehlen.

REGELN
- Keine Überschriften oder Stichwörter mit Doppelpunkt („Wind:“), keine Aufzählung, keine Gedankenstriche, keine Ratschläge, kein Ortsname. „hintergrund“ hilft beim Gewichten, wird aber nicht erwähnt.
- Sätze höchstens 20 Wörter. „spürbar“ und „vor allem wegen“ klingen nach Amt: sage „deutlich“, „merklich“ oder einfach „mit“. Verbinde die Sätze sinnvoll („dafür“ und „trotzdem“ nur bei einem echten Gegensatz) und beginne nicht mehrere gleich.
- Zahlen sparsam: zum Vergleich je Thema ein Paar, zur schlechtesten Zeit eine, zur besten Zeit meist keine, sondern Worte („kaum Regen“, „der Wind hält sich zurück“). Nur aus dem Eintrag des Stücks, als Ziffern mit Einheit. Jede Menge höchstens einmal im ganzen Text. Nichts selbst rechnen, keine Zahlwörter, keine Verhältnisse.
- Vergleich mit gestern: „48 statt 73 km/h“ oder „gestern waren es 73 km/h“. Das Wort „gestern“ nur in Absatz 1.
- „seite“ mindestens heißt: so weit geht es hinunter („gefühlt geht es bis -4 °C hinunter, gestern nur bis 4 °C“); höchstens heißt: mehr wird es nicht.
- Temperaturen sind immer gefühlte: Jeder Satz über kalt, kälter, mild oder °C enthält „gefühlt“ oder „fühlt“.
- schlechteste_zeit: sage „am schlechtesten“ oder „am ungemütlichsten“, die Zeit als „von 16 bis 19 Uhr“ und den „hauptgrund“.
- beste_zeit: sage „am besten“ oder „am angenehmsten“, die Zeit als „von 10 bis 14 Uhr“ und was für sie spricht. Steht dort „regen_dann“, sage in diesem Stück auch, dass dann kaum, wenig oder weiter Regen fällt. Ist auch diese Zeit windig, sag es offen.
- Sonst keine Höchstwerte („am stärksten“, „am kältesten“), kein „besser“ oder „schlechter“.
- regenverlauf: lieber Tageszeiten („am Nachmittag“) als Uhrzeiten; keine Uhrzeit, die sich mit der besten Zeit überschneidet.
- bleibt: alle genannten Punkte in einem natürlichen Satz, nicht als Liste von Eigenschaften, ohne Zahlen, ohne Steigerung. „bedeckt“ heißt im Gespräch „grau“.

BEISPIELE (andere Daten, nicht abschreiben), Stücke durch | getrennt:
Heute wird es deutlich windiger als gestern, die Böen erreichen 62 statt 35 km/h. | Dazu fühlt es sich kälter an, mit höchstens 1 °C statt 6 °C. | Der Himmel bleibt grau, und nass ist es auch wieder.

Am angenehmsten ist es von 9 bis 12 Uhr: Dann fällt kaum Regen, und der Wind hält sich mit Böen bis 38 km/h noch zurück. | Am Nachmittag setzt Regen ein, | und von 17 bis 20 Uhr ist es mit 6 mm und stürmischen Böen am ungemütlichsten. | Ab 21 Uhr lässt der Wind nach.

Heute bleibt es trocken, nachdem es gestern noch nass war. | Auch der Wind meint es freundlicher, mit Böen bis 31 statt 54 km/h ist es deutlich ruhiger. | Nur kalt fühlt es sich weiterhin an, und der Himmel bleibt grau.

Der Tag beginnt ungemütlich: Von 7 bis 9 Uhr ist es am schlechtesten, weil es noch dunkel ist und der Wind kräftig weht. | Am besten wird es von 13 bis 16 Uhr, dann hält sich der Wind zurück."""

# Wovon ein Stück spricht
THEMEN = {
    "Regen": r"regen|regn|nass|nasse|nässe|trocken|schauer|niederschl|tropf|\bmm\b|feucht",
    "Wind": r"wind|böe|böig|ruppig|sturm|stürm|\bweh|ruhig|km/h|\bflaut",
    "Temperatur": r"fühl|kalt|kält|mild|warm|wärm|kühl|°|\bgrad\b|eisig|frost|frisch(?!t)",
    "Sonne/Wolken": r"wolk|wölk|bedeckt|grau|sonn|\bklar|trüb|himmel|heiter",
    "Gewitter/Glätte": r"gewitter|glätt|glatt|blitz|donner",
    "Licht": r"dunkel|\bhell|dämmer|tageslicht",
}
_STEIGT = r"windiger|stürmischer|kräftiger|stärker|ruppiger|böiger|rauer|heftiger|mehr wind|\bzu\b(?!r)|zunimmt|zulegt|auffrisch|frischt"
_SINKT = r"ruhiger|schwächer|weniger (?:wind|böig|stürm|stark)|nicht mehr so|lässt\b|lassen\b|nachl[aä]ss|\bflaut|abflau|legt sich|beruhigt"
_NASSER = r"nasser|nässer|mehr regen|regnerischer|nass statt|regen statt|regnet (?:deutlich |spürbar |viel )?mehr"
_TROCKENER = r"trockener|trockner|weniger (?:regen|nass)|trocken statt|regnet (?:deutlich |spürbar |viel )?weniger|nicht mehr so nass"
_KAELTER, _MILDER = r"kälter|kühler|eisiger|frostiger|frischer", r"milder|wärmer|weniger kalt|nicht mehr so kalt"
_SONNIGER = r"sonniger|mehr sonne|freundlicher|klarer|heller|heiterer|weniger wolken"
_TRUEBER = r"trüber|grauer|weniger sonn|mehr wolken|wolkiger|bewölkter"
RICHTUNG = {  # Urteil -> (muss vorkommen, darf nicht vorkommen)
    "spürbar milder": (_MILDER, _KAELTER), "spürbar kälter": (_KAELTER, _MILDER),
    "spürbar nasser": (_NASSER, _TROCKENER), "spürbar trockener": (_TROCKENER, _NASSER),
    "spürbar windiger": (_STEIGT, _SINKT), "spürbar ruhiger": (_SINKT, _STEIGT),
    "spürbar sonniger": (_SONNIGER, _TRUEBER), "spürbar trüber": (_TRUEBER, _SONNIGER)}
_STEIGERUNG = "|".join(p for p, _ in RICHTUNG.values())
_NICHT_NASS = r"trocken|(?:leicht|etwas|kaum|wenig) (?:nass|regen|feucht)"
ZUSTAND = {  # was bleibt -> darf nicht vorkommen
    "nass": _NICHT_NASS, "sehr nass": _NICHT_NASS, "etwas Regen": r"trocken", "trocken": r"nass|regn|regen(?!frei)",
    "bedeckt": r"sonn|klar|heiter", "wechselnd bewölkt": r"bedeckt|\bklar|grau",
    "meist klar": r"grau|bedeckt|trüb", "windig": r"ruhig|schwach|windstill"}
_BESTE = r"am besten|\bbeste[nr]?\b|am angenehmsten|\bangenehmste|am günstigsten|\bgünstigste"
_SCHLECHTESTE = (r"am schlechtesten|\bschlechteste|am ungemütlichsten|\bungemütlichste|am unangenehmsten|"
                 r"\bunangenehmste|am schlimmsten")
_ANDERE_HOECHSTE = (r"\bam (?!besten|angenehmsten|günstigsten|schlechtesten|ungemütlichsten|unangenehmsten|schlimmsten)"
                    r"\w+sten\b|\b(?:stärkst|kräftigst|heftigst|kältest|nassest|windigst|ruhigst|mildest|wärmst|trockenst)e|"
                    r"\bbesser|\bschlechter|höhepunkt")
_VERBOTEN = (
    (r"\b(?:vorgestern|übermorgen|vortag\w*|morgen früh|morgig\w*|\w+tags? (?:früh|abend)|(?:mon|diens|donners|frei|sams|sonn)tag\w*|mittwoch\w*)\b",
     "Zeitbezug nicht verwenden"),
    (r"\b(?:elf|zwölf|drittel|viertel|dutzend|verdoppel\w*|halbier\w*)\b", "Zahlwort oder Verhältnis"),
    (r"\bsoll(?:te|test|ten)\b|empfe?[hi]+l|\blohnt|\bjacke|\bdu\b|\bwer\b", "kein Ratschlag"),
    (r"\brad(?:eln|ler|fahr\w*)?\b|fahrrad|gegenwind|seitenwind|fahrtwind|\bwander|\bzu fuß", "Hintergrund nicht erwähnen"),
    (r"schnee|hagel|nebel|graupel|windstill|\b(?:nord|ost|süd|west)\w*(?:en|wind)\b|(?:je|pro) stunde|stündlich", "steht nicht in den Daten"),
    (r"(?:über|unter|ab|mehr als|weniger als|fast|knapp|mindestens) \d+(?:[.,]\d+)? ?(?:km/h|mm)", "Zahl ist ein genauer Wert"),
    (r"[–—;]| - |\n|[*#•]", "Zeichen nicht verwenden"))
# Erst der fertige Text rückt abends einen Tag weiter; Wörter, die das nicht mitmachen, sind verboten.
_FALSCH_ABENDS = (r"\b(?:(?i:jetzt|gerade|derzeit|momentan|aktuell|inzwischen|mittlerweile|bereits|sofort)|morgen)\b"
                  r"|(?<!am )(?<!frühen )(?<!heute )\bMorgen\b")
TAGESZEIT = ((r"heute früh|\b(?:am|zum|heute|frühen) Morgen\b|\bmorgens|in der Früh", 5, 10), (r"\bvormittag", 8, 12),
             (r"\bmittag", 11, 14), (r"\b(?:spät)?nachmittag", 12, 18), (r"\babend", 17, 22), (r"\bnachts?\b", 21, 23))
_DANACH = r"\b(?:danach|anschließend|später|hinterher|im anschluss)\b"
_DAVOR = r"\b(?:davor|vorher|zuvor|bis dahin)\b"
_OHNE_REGEN = r"trocken|kein\w* (?:regen|niederschlag|tropfen|schauer)|regenfrei|regnet es nicht|ohne regen|regen (?:hört|lässt|endet|zieht)|regenpause"
_KRAEFTIG = r"kräftig|stürm|stark|heftig|ruppig"


def _hat(muster: str, text: str) -> bool:
    return re.search(muster, text, re.I) is not None


def _gleich(b: dict) -> dict[str, str]:
    """Was wie gestern bleibt und heute eine Rolle spielt."""
    wolken, grad = b["Sonne/Wolken"]["heute_bewoelkt_prozent"], b["Temperatur"]["gefuehlt"]["heute"]
    alle = {"Temperatur": "gefühlt ähnlich " + ("kalt" if grad < 8 else "kühl" if grad < 15 else "warm"),
            "Regen": b["Regen"]["heute_ist"],
            "Sonne/Wolken": "bedeckt" if wolken >= 80 else "wechselnd bewölkt" if wolken >= 40 else "meist klar"}
    if b["Wind"]["boeen_bis"]["heute"] >= 40:
        alle["Wind"] = "windig"
    return {n: wort for n, wort in alle.items() if b[n]["urteil"] == "wie gestern"}


def _zeit(z: dict, gut: bool) -> dict:
    regen = z["regen"]["wert"]
    z = {k: v for k, v in z.items() if not (k == "regen" and regen < 0.1)}
    if gut and regen >= 0.1:
        je_stunde = regen / (z["bis_uhr"] - z["von_uhr"] + 1)
        z["regen_dann"] = "kaum Regen" if je_stunde <= 0.2 else "wenig Regen" if je_stunde <= 0.5 else "es regnet weiter"
    return z


def aussagen(e: dict) -> tuple[dict, dict, list[str]]:
    """Worauf sich Stücke beziehen dürfen, je Absatz, und was vorkommen muss."""
    eins = {n: b for n, b in e["bereiche"].items() if b["urteil"] != "wie gestern"}
    if "trocken" in (eins.get("Regen", {}).get("gestern_war"), eins.get("Regen", {}).get("heute_ist")):
        eins["Regen"] = {k: v for k, v in eins["Regen"].items() if k != "menge"}  # „0 statt 12 mm“ sagt niemand
    if gleich := _gleich(e["bereiche"]):
        eins["bleibt"] = gleich
    pflicht, zwei, wind = list(eins), {"regenverlauf": e["regen_ab_jetzt"]}, e["windverlauf_ab_jetzt"]
    zwei |= {"windverlauf": wind["wind"]} if "wind" in wind else {
        {"nimmt zu": "wind_nimmt_zu", "lässt nach": "wind_laesst_nach"}[k]: v for k, v in wind.items()}
    if e["am_besten"]:
        # Zwei fast gleich gute Zeiten überladen den Text: die längere genügt. Schlechte Zeiten alle.
        beste = max(e["am_besten"]["zeiten"], key=lambda z: z["bis_uhr"] - z["von_uhr"])
        zwei |= {"beste_zeit": [_zeit(beste, True)],
                 "schlechteste_zeit": [_zeit(z, False) for z in e["am_schlechtesten"]["zeiten"]]}
        pflicht += ["beste_zeit", "schlechteste_zeit"]
    else:
        zwei["gleichmaessig"] = "über den Tag ähnlich, keine Zeit ragt heraus"
        pflicht.append("gleichmaessig")
    return eins, zwei, pflicht


def schema(e: dict) -> dict:
    def liste(bezuege):
        return {"type": "array", "minItems": 1, "items": {
            "type": "object", "additionalProperties": False, "required": ["bezug", "text"],
            "properties": {"bezug": {"type": "string", "enum": list(bezuege)}, "text": {"type": "string"}}}}
    eins, zwei, _ = aussagen(e)
    return {"type": "object", "additionalProperties": False, "required": ["absatz_1", "absatz_2"],
            "properties": {"absatz_1": liste(eins), "absatz_2": liste(zwei)}}


def setze(a: dict) -> str:
    absaetze = [re.sub(r"\s+([,.:!?])", r"\1", " ".join(s["text"].strip() for s in a[n])) for n in ("absatz_1", "absatz_2")]
    return re.sub(r"(\d)\.(\d)", r"\1,\2", "\n\n".join(absaetze))


# ------------------------------------------------------------------- Zahlen
def _mengen(text: str) -> tuple[list[tuple[float, str, str]], list[str]]:
    """Zahlen außer Uhrzeiten mit dem Tag, zu dem der Satz sie stellt."""
    text = re.sub(r"\bstatt (?:(?:gestern|noch|bis|zu|nur|mit) )+(?=[-−\d])", "statt ", text)
    funde, fehler, ende = [], [], 0
    for m, (wert, einheit) in zip(re.finditer(r"(?<![\d:])[-−]?\d+(?:[.,]\d+)?", text), zahlen_im_text(text), strict=True):
        davor, danach, ende = text[ende:m.start()], text[m.end():], m.end()
        if einheit == "Uhr":
            continue
        # „ruhiger als gestern: Böen bis 48“ stellt die Zahl nicht zu gestern
        davor = re.sub(r"\b(?:als|wie|gegenüber|zu) gestern\b(?=\s*[,:.])", "", davor)
        marken = re.findall(r"\b(gestern|statt|heute)\b", davor, re.I)
        tag = "gestern" if marken and marken[-1].lower() != "heute" else "heute"
        if _hat(r"\bvon (?:bis zu )?$", davor) and _hat(r"^[^\d.,]*\bauf\b[^\d.,]*[-−\d]", danach):
            tag = "gestern"
        nach = re.match(r"\s*(?:°C|km/h|mm|%)?\s*(gestern|heute)\b|[^,.:\d]*(?<!als )(?<!wie )\b(gestern)\b", danach)
        if nach and (nach[1] or nach[2]) != tag:
            fehler.append(f"bei {wert:g} {einheit} ist unklar, ob heute oder gestern gemeint ist")
        funde.append((wert, einheit, tag))
    return funde, fehler


def _uhrzeiten(text: str) -> tuple[list[tuple], list[str]]:
    zeiten, rest = [], text
    for m in re.finditer(r"\b(?:von|zwischen) (\d+)(?: Uhr)? (?:bis|und) (\d+) Uhr", text, re.I):
        zeiten.append((m.start(), "spanne", int(m[1]), int(m[2])))
        rest = rest.replace(m[0], " " * len(m[0]), 1)
    for m in re.finditer(r"\b(ab|bis|nach|vor|um|gegen) (\d+) Uhr", rest, re.I):
        zeiten.append((m.start(), m[1].lower(), int(m[2]), int(m[2])))
    gezaehlt = sum(2 if z[1] == "spanne" else 1 for z in zeiten)
    offen = gezaehlt != len([1 for _, u in zahlen_im_text(text) if u == "Uhr"])
    return sorted(zeiten), ["Uhrzeiten nur als „von … bis … Uhr“, „ab … Uhr“, „bis … Uhr“ oder „um … Uhr“"] * offen


def _tageszeiten(text: str) -> list[tuple[str, set[int]]]:
    return [(m[0], set(range(a, b + 1))) for muster, a, b in TAGESZEIT for m in [re.search(muster, text, re.I)] if m]


# ------------------------------------------------------- Prüfung je Aussage
def _vergleich(name: str, b: dict, text: str) -> tuple[set, set, list[str]]:
    """Spürbare Änderung: Richtung, Werte von gestern und heute."""
    fehler, werte = [], next((v for v in b.values() if isinstance(v, dict)), None)
    erlaubt = {(float(werte[t]), werte["einheit"], t) for t in ("gestern", "heute")} if werte else set()
    if b["urteil"] in RICHTUNG:
        muss, nie = RICHTUNG[b["urteil"]]
        if b.get("heute_ist") == "trocken":
            muss = r"\btrocken\b|kein\w* regen|regenfrei"  # „trockener“ wäre zu wenig gesagt
        elif b.get("gestern_war") == "trocken":
            muss += r"|\bnass\b|\bregnet|\bregen\b"
            nie += r"|(?:bleibt|ist|wird) (?:es |heute )*trocken\b"
        if _hat(rf"(?<!als )\bgestern\b[^,.:]*(?:{ZUSTAND.get(b.get('gestern_war'), '(?!)')})", text):
            fehler.append(f"gestern war es {b['gestern_war']}")
        if _hat(nie, text):
            fehler.append("Richtung widerspricht den Daten")
        if not _hat(muss, text) and not (erlaubt and erlaubt <= set(_mengen(text)[0])):
            fehler.append(f"sage deutlich: {b['urteil']}")
        if _hat(rf"\b(?:nicht|kaum|kein\w*|nie) (?:\w+ )?(?:{muss})", text):
            fehler.append("Änderung ist verneint")
    else:
        for wort, muster in (("gewitter", r"gewitter|blitz|donner"), ("glaette", r"glätt|glatt")):
            heute, gestern = (b[f"{wort}_{t}"] not in (False, "keins") for t in ("heute", "gestern"))
            if heute != gestern and not _hat(muster, text):
                fehler.append(f"{wort} fehlt")
            if heute == gestern and _hat(muster, text):
                fehler.append(f"{wort} hat sich nicht geändert")
            if heute != gestern and heute == _hat(rf"\b(?:kein\w*|nicht|ohne|vorbei|weg) ?(?:mehr )?(?:\w+ )?(?:{muster})|(?:{muster})\w* (?:mehr|vorbei|ist weg)", text):
                fehler.append(f"{wort}: Richtung widerspricht den Daten")
    seite = werte.get("seite") if werte else None
    if seite == "mindestens" and _hat(r"höchstens|maximal|bis zu", text) or seite == "höchstens" and _hat(
            r"mindestens|hinunter|herunter|runter|hinab|sink|minimal", text):
        fehler.append(f"die Werte gelten für „{seite}“")
    if len(_mengen(text)[0]) > 2:
        fehler.append("höchstens zwei Zahlen")
    if _hat(r"(?:wie|als auch) gestern|unverändert|ähnlich|als heute", text):
        fehler.append("hat sich spürbar geändert, der Satz stellt es als gleich oder umgekehrt dar")
    if _hat(rf"gestern\b[^,.:]*\b(?:{_STEIGERUNG})", re.sub(r"(?:als|gegenüber|zu) gestern", "", text)):
        fehler.append("Steigerung gehört zu heute, nicht zu gestern")
    return {name}, erlaubt, fehler


def _bleibt(gleich: dict, text: str) -> tuple[set, set, list[str]]:
    fehler = [f"„{wort}“ widerspricht dem Text" for wort in gleich.values() if wort in ZUSTAND and _hat(ZUSTAND[wort], text)]
    grad = gleich.get("Temperatur", "")
    if ("kalt" in grad or "kühl" in grad) and _hat(r"mild|warm", text) or "warm" in grad and _hat(r"kalt|kühl|frost|eisig", text):
        fehler.append("Temperatur falsch beschrieben")
    if _hat(_STEIGERUNG.replace(r"|\bzu\b(?!r)", ""), text):
        fehler.append("keine Änderung behaupten")
    if _hat(r"himmel[^,.]*windig", text):
        fehler.append("nicht der Himmel ist windig, trenne Himmel und Wind")
    if not _hat(r"bleib|ähnlich|gestern|gleich|weiter|auch|wieder|erneut|unverändert|nach wie vor", text):
        fehler.append("sage, dass es so bleibt")
    return set(gleich), set(), fehler


def _regenverlauf(regen, text: str, bisher: int | None) -> list[str]:
    fehler, laeufe = [], [(r["von_uhr"], r["bis_uhr"]) for r in regen] if isinstance(regen, list) else []
    nass = set(range(6, 24)) if regen == "durchgehend" else {u for a, b in laeufe for u in range(a, b + 1)}
    ganz = _hat(r"durchgehend|durchweg|ganze[nr]? tag|tagsüber|ununterbrochen|pausenlos|den tag über", text)
    ohne = False
    for teil in re.split(r"[,:.](?!\d)| und (?!\d)| aber ", text):
        # „am Nachmittag trocken, am Abend auch“: ohne eigenes Regenwort gilt das vorige
        zeiten, ohne = _uhrzeiten(teil)[0], _hat(_OHNE_REGEN, teil) if _hat(THEMEN["Regen"], teil) else ohne
        if not zeiten and not _hat(THEMEN["Regen"], teil) and not _tageszeiten(teil):
            continue
        for _, art, a, b in zeiten:
            beginn, schluss = {x for x, _ in laeufe}, {y for _, y in laeufe}
            passt = {"spanne": not ohne and (a, b) in laeufe, "um": not ohne and a in beginn, "gegen": not ohne and a in beginn,
                     "ab": a in (schluss if ohne else beginn), "nach": ohne and a in schluss,
                     "bis": a in (beginn if ohne else schluss), "vor": ohne and a in beginn}[art]
            if not passt:
                fehler.append(f"Regenzeit „{art} {a} Uhr“ passt nicht zu den Daten")
        for wort, stunden in _tageszeiten(teil):
            if not (len(stunden - nass) * 2 > len(stunden) if ohne else stunden & nass):
                fehler.append(f"Regen „{wort}“ passt nicht zu den Daten")
        nach, vor = _hat(_DANACH, teil), _hat(_DAVOR, teil)
        if nach or vor:
            ziel = set(range(6, 24)) - nass if ohne else nass
            if bisher is None or not any(u > bisher if nach else u < bisher for u in ziel):
                fehler.append("„danach“ oder „davor“ passt nicht zu den Regenzeiten")
        elif ohne and nass and not zeiten and not _tageszeiten(teil) and not _hat(r"pause|dazwischen|sonst|zwischendurch|dann|hört|lässt|endet|zieht", teil):
            fehler.append("es bleibt nicht trocken")
        if zeiten:
            bisher = zeiten[-1][3]
    if ganz and regen != ("keiner" if _hat(_OHNE_REGEN, text) else "durchgehend"):
        fehler.append("gilt nicht für den ganzen Tag")
    if regen == "keiner" and not _hat(_OHNE_REGEN, text):
        fehler.append("es fällt kein Regen")
    return fehler


def _windverlauf(bezug: str, w, text: str, bisher: int | None) -> tuple[set, list[str]]:
    muss, nie = {"wind_nimmt_zu": (_STEIGT, _SINKT), "wind_laesst_nach": (_SINKT, _STEIGT),
                 "windverlauf": (r"", _STEIGT + "|" + _SINKT)}[bezug]
    fehler = [] if _hat(muss, text) and not _hat(nie, text) else ["Windverlauf widerspricht den Daten"]
    if isinstance(w, str):
        if "schwach" in w and _hat(_KRAEFTIG, text) or "stark" in w and _hat(r"schwach|ruhig|windstill|kaum", text):
            fehler.append("Windstärke widerspricht den Daten")
        return set(), fehler + ["keine Uhrzeit nennen"] * bool(_uhrzeiten(text)[0])
    ab = w["ab_uhr"]
    fehler += [f"Wind: Uhrzeit muss „ab {ab} Uhr“ sein" for _, art, a, _b in _uhrzeiten(text)[0]
               if (art, a) not in (("ab", ab), ("gegen", ab), ("um", ab))]
    fehler += [f"Wind „{wort}“ passt nicht zu {ab} Uhr" for wort, stunden in _tageszeiten(text) if ab not in stunden]
    if _hat(_DANACH, text) and not (bisher is not None and ab >= bisher) or _hat(_DAVOR, text):
        fehler.append("„danach“ oder „davor“ passt nicht zum Wind")
    return {(float(w["boeen_dann_bis"]), "km/h", "heute")} if "boeen_dann_bis" in w else set(), fehler


def _zeitpruefung(zeiten: list[dict], gut: bool, text: str, bisher: int | None) -> tuple[set, set, list[str]]:
    """Beste oder schlechteste Zeit: Uhrzeiten genau, Werte und Gründe nur aus der genannten Zeit."""
    fehler, themen = [], {"Regen", "Wind"}
    spannen = _uhrzeiten(text)[0]
    grenzen = [0, *(s[0] for s in spannen[1:]), len(text)]
    gehoert = {(z["von_uhr"], z["bis_uhr"]): z for z in zeiten}
    for (_, art, a, b), von, bis in zip(spannen, grenzen, grenzen[1:], strict=False):
        z, teil = gehoert.get((a, b)) if art == "spanne" else None, text[von:bis]
        if not z:
            fehler.append(f"Uhrzeit muss sein: {' und '.join(f'von {x} bis {y} Uhr' for x, y in gehoert)}")
            continue
        gruende = [z[k]["grund"] for k in ("hauptgrund", "dazu", "aber_auch_dann") if k in z]
        erlaubt = {(float(w["wert"]), w["einheit"], "heute") for w in z.values() if isinstance(w, dict) and "wert" in w}
        fehler += [f"{w:g} {u} gehört nicht zu dieser Zeit" for w, u, tag in _mengen(teil)[0] if (w, u, tag) not in erlaubt]
        themen |= {"Temperatur"} if any("gefühlt" in g for g in gruende) else set()
        themen |= {"Licht"} if any(_hat("hell|dunkel", g) for g in gruende) else set()
        haupt = next(t for t, m in (*THEMEN.items(),) if _hat(m, gruende[0]))
        if not _hat(THEMEN[haupt], teil):
            fehler.append(f"Hauptgrund fehlt: {gruende[0]}")
        regen, boeen = z.get("regen", {}).get("wert", 0), z["boeen"]["wert"]
        if not regen and _hat(THEMEN["Regen"], teil) and not _hat(_OHNE_REGEN, teil):
            fehler.append("in dieser Zeit fällt kein Regen")
        if regen and _hat(r"(?<!fast )(?<!meist )(?<!weitgehend )(?<!überwiegend )trocken(?!er)|kein\w* (?:regen|tropfen)|regenfrei|ohne regen", teil):
            fehler.append("in dieser Zeit fällt Regen")
        if gut and "regen_dann" in z:
            if not _hat(THEMEN["Regen"], teil):
                fehler.append(f"sage auch, dass in der besten Zeit Regen fällt ({z['regen_dann']})")
            if z["regen_dann"] == "es regnet weiter" and _hat(r"\bkaum|\bwenig\b|(?:fast|meist|weitgehend) trocken", teil):
                fehler.append("auch in der besten Zeit regnet es weiter")
        if _hat(r"\b(?:viel|kräftig\w*|stark\w*|heftig\w*|stärker\w*) (?:regen|nass)|regnet es (?:viel|stark|kräftig|heftig)", teil) and regen / (b - a + 1) <= 0.5 or (
                _hat(r"\b(?:etwas|leicht\w*|ein paar) (?:regen|nass|tropfen|schauer)|niesel|regnet es (?:etwas|leicht)", teil) and regen / (b - a + 1) > 0.5):
            fehler.append("Regenstärke passt nicht zu dieser Zeit")
        if boeen < 40 and _hat(rf"(?:{_KRAEFTIG})\w* (?:böen|wind)|stürm", teil) or boeen >= 40 and _hat(
                r"windstill|(?:kaum|wenig|kein\w*|schwache[rmn]?) (?:wind|böen)|\bruhig\b", teil):
            fehler.append("Windstärke passt nicht zu dieser Zeit")
        if _hat(rf"{_STEIGT}|{_NASSER}|{_KAELTER}" if gut else rf"{_SINKT}|{_TROCKENER}|{_MILDER}|\bkaum\b|\bwenig\b", teil):
            fehler.append("Richtung widerspricht den Daten")
        fehler += [f"„{wort}“ passt nicht zur Uhrzeit" for wort, stunden in _tageszeiten(teil) if not stunden & set(range(a, b + 1))]
    if not spannen:
        fehler.append("Uhrzeit fehlt")
    if not _hat(_BESTE if gut else _SCHLECHTESTE, text):
        fehler.append("sage, dass es die " + ("beste" if gut else "schlechteste") + " Zeit ist")
    if spannen and bisher is not None and spannen[0][2] >= bisher:
        text = re.sub(rf"^(?:und )?{_DANACH}", "", text, flags=re.I)  # am Anfang und zeitlich richtig
    if _hat(rf"{_DANACH}|{_DAVOR}|\bvor (?!allem)|\bnach\b|\baußer", text):
        fehler.append("„danach“, „davor“, „vor“ und „nach“ hier nicht verwenden")
    return themen, {x for z in zeiten for x in [(float(w["wert"]), w["einheit"], "heute") for w in z.values()
                                                if isinstance(w, dict) and "wert" in w]}, fehler


def _stueck(bezug: str, a, text: str, bisher: int | None, beste: dict | None) -> list[str]:
    if bezug in THEMEN:
        themen, erlaubt, fehler = _vergleich(bezug, a, text)
    elif bezug == "bleibt":
        themen, erlaubt, fehler = _bleibt(a, text)
    elif bezug == "regenverlauf":
        themen, erlaubt, fehler = {"Regen"}, set(), _regenverlauf(a, text, bisher)
        if beste and any(x <= beste["bis_uhr"] and y >= beste["von_uhr"] for _, art, x, y in _uhrzeiten(text)[0] if art == "spanne"):
            fehler.append("Regenzeit überschneidet sich mit der besten Zeit, nenne nur die Tageszeit")
    elif bezug in ("beste_zeit", "schlechteste_zeit"):
        themen, erlaubt, fehler = _zeitpruefung(a, bezug == "beste_zeit", text, bisher)
    elif bezug == "gleichmaessig":
        themen, erlaubt, fehler = set(), set(), [] if _hat(r"ähnlich|gleich|keine (?:\w+ )?zeit", text) else ["sage, dass es gleichmäßig bleibt"]
    else:
        themen = {"Wind"}
        erlaubt, fehler = _windverlauf(bezug, a, text, bisher)
    fehler += [f"spricht über {t}, das gehört in ein eigenes Stück" for t, m in THEMEN.items() if t not in themen and _hat(m, text)]
    if bezug not in ("regenverlauf", "Gewitter/Glätte") and _hat(r"\bnicht\b(?! mehr so)|\bnie\b", text):
        fehler.append("ohne Verneinung sagen")
    mengen, unklar = _mengen(text)
    fehler += unklar + _uhrzeiten(text)[1]
    fehler += [f"{w:g} {u} steht dort nicht für {tag}" for w, u, tag in mengen if (w, u, tag) not in erlaubt]
    if (bezug in THEMEN or bezug == "bleibt") and _uhrzeiten(text)[0]:
        fehler.append("im ersten Absatz keine Uhrzeiten")
    if bezug not in THEMEN and bezug != "bleibt" and _hat(r"\bgestern|\bstatt\b", text):
        fehler.append("Vergleich mit gestern gehört in Absatz 1")
    for eigen, muster in (("beste_zeit", _BESTE), ("schlechteste_zeit", _SCHLECHTESTE)):
        if bezug != eigen and _hat(muster, text):
            fehler.append(f"Aussage gehört zu {eigen}")
    return fehler


def pruefe(a: dict, e: dict, abend: bool = False) -> list[str]:
    eins, zwei, pflicht = aussagen(e)
    fehler, text, bisher = [], setze(a), None
    beste = zwei.get("beste_zeit", [None])[0]
    for absatz, daten in (("absatz_1", eins), ("absatz_2", zwei)):
        for s in a[absatz]:
            if s["bezug"] not in daten:
                fehler.append(f"{s['bezug']} gehört nicht in {absatz}")
                continue
            fehler += [f"{s['bezug']}: {f}" for f in _stueck(s["bezug"], daten[s["bezug"]], s["text"], bisher, beste)]
            zeiten = _uhrzeiten(s["text"])[0]
            bisher = zeiten[-1][3] if zeiten else bisher
    stuecke = [*a["absatz_1"], *a["absatz_2"]]
    fehler += [f"{p} fehlt" for p in pflicht if p not in {s["bezug"] for s in stuecke}]
    bleibt = " ".join(s["text"] for s in stuecke if s["bezug"] == "bleibt")
    fehler += [f"bleibt: {wort} fehlt" for n, wort in eins.get("bleibt", {}).items() if bleibt and not _hat(THEMEN[n], bleibt)]
    schlecht = {(z[2], z[3]) for s in stuecke if s["bezug"] == "schlechteste_zeit" for z in _uhrzeiten(s["text"])[0]}
    fehler += [f"schlechteste_zeit: von {z['von_uhr']} bis {z['bis_uhr']} Uhr fehlt" for z in zwei.get("schlechteste_zeit", [])
               if (z["von_uhr"], z["bis_uhr"]) not in schlecht]
    return fehler + _form(text, abend)


def _form(text: str, abend: bool) -> list[str]:
    fehler = [f"Zahlwort oder Verhältnis „{m}“" for m in _ZAHLWORT.findall(text)]
    for absatz in text.split("\n\n"):
        fehler += [f"{grund}: „{m[0].strip()}“" for muster, grund in _VERBOTEN for m in [re.search(muster, absatz, re.I)] if m]
        if absatz[-1:] not in ".!":
            fehler.append("Absatz endet nicht mit einem ganzen Satz")
        for satz in re.split(r"(?<=[.!?])\s+", absatz):
            if re.match(r"(?:[\wäöüß/]+ ){0,2}[\wäöüß/]+:", satz):
                fehler.append("keine Überschriften mit Doppelpunkt")
            if not satz[:1].isupper() and not satz[:1].isdigit():
                fehler.append(f"Satz beginnt klein: „{satz[:30]}“")
            if len(satz.split()) > SATZ_WOERTER:
                fehler.append(f"Satz zu lang, höchstens {SATZ_WOERTER} Wörter")
            if _hat(r"°|\bgrad\b|kalt|kält|kühl|mild|warm|wärm|eisig|frost", satz) and not _hat("fühl", satz):
                fehler.append("Temperatur nicht als gefühlt benannt")
    if m := re.search(_ANDERE_HOECHSTE, text, re.I):
        fehler.append(f"„{m[0]}“ ist nicht belegt")
    if abend and (m := re.search(_FALSCH_ABENDS, text)):
        fehler.append(f"Zeitbezug „{m[0]}“ nicht verwenden")
    mengen = [x for x in zahlen_im_text(text) if x[1] != "Uhr"]
    fehler += [f"{w:g} {u} kommt doppelt vor" for w, u in sorted({x for x in mengen if mengen.count(x) > 1})]
    if len(text.split()) > WOERTER:
        fehler.append(f"zu lang, höchstens {WOERTER} Wörter")
    return fehler
