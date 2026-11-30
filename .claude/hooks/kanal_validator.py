#!/usr/bin/env python3
"""Kanal-Validator SMS und Premium-SMS, Trip (Issue #3571, S1 von Epic #3090).

Prueft den tatsaechlich gesendeten Text einer Kurznachricht gegen die
gespeicherte Konfiguration des Trips:

    kanal_validator.py --kanal sms|premium_sms --konfig PFAD
                       (--text-datei PFAD | --mitschrift PFAD [--user-id U] [--seit ISO])
                       [--sms-text-datei PFAD] [--lang de|en] [--log-dir DIR]

Soll kommt allein aus dem ROHEN ``display_config.placements.rows`` und dem
statischen Register (``_soll_aus_konfiguration.sms_soll``), nie aus einem
Produkt-Resolver oder Renderer (Spiegel-Test-Verbot). Ist kommt aus dem Text
(``_kanal_parser.sms_tokens``).

Geprueft (``docs/reference/sms_format.md`` §2, §3.4c/d, §6;
``premium_sms_format.md`` §1):

* Auswahl: jede gewaehlte Zeile steht im Text, keine nicht gewaehlte;
* Reihenfolge der Zeilen wie in der Tabelle;
* Roh/Einfach je Zeile (SMS ohne Wahl: Standardform des Registers, #3237);
* Laenge: SMS hoechstens 160, Premium-SMS hoechstens 153 Zeichen;
* Kuerzung nur vom Listenende und nur bei Platznot; amtlicher Warnblock,
  ``X?`` und ``DBG`` stehen am Ende;
* Premium-SMS = SMS-Text oder dessen Neukuerzung auf 153 nach denselben
  Regeln (DBG, hinterste Listenzeile als Ganzes, amtliche Bausteine zuletzt,
  einer bleibt, ``X?`` nie) -- Bezug ist der SMS-Text derselben Sendung;
* Kurzform sprachunabhaengig (ADR-0104): jedes Token ist ein Register-Kuerzel,
  ein uebersetztes Kuerzel ist ein Verstoss.

Telegram, Trip (#3573, S3 von Epic #3090)::

    kanal_validator.py --kanal telegram --konfig PFAD
                       (--text-datei PFAD | --mitschrift PFAD [--user-id U] [--seit ISO])
                       --lang de|en [--kontext route] [--log-dir DIR]

Ausfuehrlicher Stil: die Bubbles (``--text-datei``: getrennt durch eine Zeile
``---``; Mitschrift: alle Telegram-Eintraege des Nutzers ab ``--seit``) werden von
``_telegram_pruefung`` gegen ``telegram_soll`` geprueft (Kurzuebersicht,
Tabelle der ersten 7 Zeilen, Hinweis, Roh/Einfach, Sprache). Kurzstil
(``report_config.telegram_style == "kurzform"``): die eine Nachricht ist der
SMS-Text und wird mit den SMS-Regeln gegen ``sms_soll`` geprueft. Der Aufbau ist
kontextneutral (``--kontext``); ``vergleich`` folgt mit S4 (#3574).

Exit 0 bestanden, 1 Verstoss, 2 Lade- oder Argumentfehler. Jeder Lauf
schreibt ``*_kanal_validation.yaml`` ueber ``_validator_log``.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

_HOOKS = Path(__file__).resolve().parent
if str(_HOOKS) not in sys.path:
    sys.path.insert(0, str(_HOOKS))

import _kanal_parser  # noqa: E402
import _telegram_pruefung  # noqa: E402
import _validator_log  # noqa: E402

GRENZEN = {"sms": 160, "premium_sms": 153}
KANAELE = sorted(GRENZEN) + ["telegram"]
KONTEXTE = ("route", "vergleich")
#: Obergrenze der Wertlaenge eines Kuerzels (``G45@14(60@16)``, ``TH:H@14+HL``)
#: fuer den Platznot-Nachweis: fehlt eine Zeile am Listenende, obwohl sie
#: selbst in dieser Laenge noch passen wuerde, war es keine Kuerzung.
_MAX_WERT = 14

_RANG = {"metrik": 0, "unbekannt": 0, "vigilance": 1, "warnung": 2, "brand": 3,
         "nicht_abrufbar": 4, "debug": 5}
_ART_NAME = {"warnung": "amtliche Warnung", "nicht_abrufbar": "Warndaten nicht abrufbar",
             "debug": "Debug", "vigilance": "Vigilance (amtlich)", "brand": "Brandzonen (amtlich)"}
_AMTLICH = ("brand", "vigilance", "warnung")


class Ladefehler(Exception):
    """Exit 2: Konfiguration, Text oder Argumente nicht nutzbar."""


class _Argumente(argparse.ArgumentParser):
    def error(self, message):  # noqa: D102 -- Exit 2 mit Log statt SystemExit
        raise Ladefehler(f"Argumentfehler: {message}")


# --------------------------------------------------------------------------- #
# Soll
# --------------------------------------------------------------------------- #
def _lade_konfig(pfad: Path) -> dict:
    try:
        return json.loads(Path(pfad).read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise Ladefehler(f"Konfiguration nicht gefunden: {pfad}") from exc
    except (OSError, ValueError) as exc:
        raise Ladefehler(f"Konfiguration nicht lesbar ({pfad}): {exc}") from exc


def lade_soll(pfad: Path) -> list[dict]:
    import _soll_aus_konfiguration as soll_modul

    daten = _lade_konfig(pfad)
    try:
        return soll_modul.sms_soll(daten)
    except ValueError as exc:
        raise Ladefehler(str(exc)) from exc


def lade_telegram_soll(pfad: Path) -> dict:
    """Telegram-Soll des Trips aus dem rohen Trip-JSON (``ValueError`` -> Exit 2)."""
    import _soll_aus_konfiguration as soll_modul

    try:
        return soll_modul.telegram_soll(_lade_konfig(pfad))
    except ValueError as exc:
        raise Ladefehler(str(exc)) from exc


def _name(einheit: dict) -> str:
    return "+".join(einheit["zeilen"])


def _symbol_index(soll: list[dict]) -> dict[str, tuple[int, int]]:
    """Kuerzel -> (Zeilen-Index im Soll, Index des Kuerzels in der Zeile)."""
    index: dict[str, tuple[int, int]] = {}
    for i, einheit in enumerate(soll):
        for k, (symbol, _opt) in enumerate(einheit["symbole"]):
            index[symbol] = (i, k)
    return index


# --------------------------------------------------------------------------- #
# Pruefung eines Textes
# --------------------------------------------------------------------------- #
def _token_laenge_obergrenze(einheit: dict) -> int:
    return sum(len(s) + _MAX_WERT + 1 for s, opt in einheit["symbole"] if not opt)


def pruefe_struktur(text: str, soll: list[dict], grenze: int, *,
                    platznot_pruefen: bool = True) -> list[str]:
    """Verstoesse eines SMS-artigen Textes gegen das Soll (leer = bestanden)."""
    fehler: list[str] = []
    if len(text) > grenze:
        fehler.append(f"Laenge {len(text)} Zeichen ueber der Grenze {grenze}")
    tokens = _kanal_parser.sms_tokens(text)
    index = _symbol_index(soll)

    # Kurzform sprachunabhaengig: jedes Token muss ein Register-Kuerzel sein.
    for t in tokens:
        if t["art"] == "unbekannt":
            fehler.append(
                f"Token '{t['token']}' ist kein Register-Kuerzel (uebersetztes oder "
                "fremdes Kuerzel? die Kurzform ist in jeder Sprache gleich, ADR-0104)")

    # Schlussblock: amtliche Warnung, X? und DBG stehen hinter allen Listenzeilen.
    hoechster: dict | None = None
    for t in tokens[1:]:
        if t["art"] == "kopf":
            continue
        rang = _RANG[t["art"]]
        if hoechster is not None and rang < _RANG[hoechster["art"]]:
            was = t.get("metric_id") or t["art"]
            fehler.append(
                f"'{t['token']}' ({was}) steht hinter '{hoechster['token']}' "
                f"({_ART_NAME[hoechster['art']]}) -- dieser Block gehoert ans Ende")
        elif hoechster is None or rang > _RANG[hoechster["art"]]:
            if rang > 0:
                hoechster = t
    if sum(1 for t in tokens if t["token"].startswith("!")) > 1:
        fehler.append("amtlicher Warnblock traegt das '!' mehr als einmal")

    # Zeilen zuordnen.
    gesehen: dict[str, dict] = {}
    folge: list[tuple[int, int, dict]] = []
    for t in tokens:
        if t["art"] != "metrik":
            continue
        symbol, mid = t["symbol"], t["metric_id"]
        if symbol not in index:
            fehler.append(f"Zusaetzliche, nicht gewaehlte Zeile {mid} ('{t['token']}')")
            continue
        if symbol in gesehen:
            fehler.append(f"Zeile {mid}: Kuerzel '{symbol}' steht doppelt ('{t['token']}')")
            continue
        gesehen[symbol] = t
        i, k = index[symbol]
        einheit = soll[i]
        folge.append((i, k, t))
        if einheit["einfach"] is not None and t["modus"] is not None:
            ist_einfach = t["modus"] == "friendly"
            if ist_einfach != einheit["einfach"]:
                soll_form = "Einfach" if einheit["einfach"] else "Roh"
                ist_form = "Einfach" if ist_einfach else "Roh"
                fehler.append(f"Zeile {mid} ('{t['token']}'): {ist_form} statt {soll_form} "
                              "(SMS ohne Wahl: Standardform des Registers, #3237)")
        if einheit["bereich"] and "/" not in t["wert"]:
            fehler.append(f"Zeile {_name(einheit)} ('{t['token']}'): Bereich Tiefst/Hoechst erwartet")
        if not einheit["bereich"] and "/" in t["wert"]:
            fehler.append(f"Zeile {mid} ('{t['token']}'): Bereich ohne gewaehlte Tiefstwert-Zeile")

    # Reihenfolge: Zeilen in Tabellenfolge, Kuerzel einer Zeile in Registerfolge.
    for (i0, k0, t0), (i1, k1, t1) in zip(folge, folge[1:]):
        if (i1, k1) < (i0, k0):
            fehler.append(
                f"Reihenfolge: Zeile {_name(soll[i1])} ('{t1['token']}') steht hinter "
                f"Zeile {_name(soll[i0])} ('{t0['token']}'), Soll ist umgekehrt")

    # Fehlende Zeilen: nur vom Listenende und nur bei Platznot erlaubt.
    vorhanden = {i for i, _k, _t in folge}
    letzte = max(vorhanden) if vorhanden else -1
    for i, einheit in enumerate(soll):
        pflicht = [s for s, opt in einheit["symbole"] if not opt]
        if i in vorhanden:
            fehlt = [s for s in pflicht if s not in gesehen]
            if fehlt:
                fehler.append(f"Zeile {_name(einheit)} unvollstaendig: {', '.join(fehlt)} fehlt "
                              "(eine Zeile faellt nur als Ganzes)")
            continue
        if not pflicht:
            continue
        if i < letzte:
            fehler.append(
                f"Gewaehlte Zeile {_name(einheit)} ({', '.join(pflicht)}) fehlt mitten in der "
                "Liste -- gekuerzt wird nur vom Listenende")
        elif platznot_pruefen and len(text) + _token_laenge_obergrenze(einheit) <= grenze:
            fehler.append(
                f"Gewaehlte Zeile {_name(einheit)} ({', '.join(pflicht)}) fehlt, obwohl Platz "
                f"war (Laenge {len(text)}, Grenze {grenze}) -- gekuerzt wird nur bei Ueberlaenge")
            break
        else:
            break  # ab hier legitime Kuerzung vom Listenende
    return fehler


# --------------------------------------------------------------------------- #
# Premium-SMS: Neukuerzung des SMS-Textes auf 153 (sms_format.md §6)
# --------------------------------------------------------------------------- #
def kuerze(text: str, grenze: int, soll: list[dict]) -> str:
    """Kuerzt einen SMS-Text nach §6: DBG, Token ausserhalb der Liste, die
    hinterste Listenzeile als Ganzes, dann amtliche Bausteine (Brand, Vigilance,
    Warnung), einer bleibt; ``X?`` faellt nie."""
    tokens = _kanal_parser.sms_tokens(text)
    index = _symbol_index(soll)

    def laenge() -> int:
        return len(" ".join(t["token"] for t in tokens))

    def ohne(pruef) -> bool:
        vorher = len(tokens)
        tokens[:] = [t for t in tokens if not pruef(t)]
        return len(tokens) < vorher

    if laenge() <= grenze:
        return text
    ohne(lambda t: t["art"] == "debug")
    while laenge() > grenze:
        ausserhalb = [t for t in tokens if t["art"] in ("metrik", "unbekannt")
                      and t.get("symbol") not in index]
        if ausserhalb:
            letzte = ausserhalb[-1]
            ohne(lambda t, x=letzte: t is x)
            continue
        zeilen = [index[t["symbol"]][0] for t in tokens if t["art"] == "metrik"]
        if not zeilen:
            break
        hinterste = max(zeilen)
        ohne(lambda t, h=hinterste: t["art"] == "metrik" and index[t["symbol"]][0] == h)
    # Wie render._truncate: das erste Token der niedrigsten Prioritaet
    # (Brand < Vigilance < Warnung) faellt, einer bleibt; faellt das Token mit
    # dem '!'-Marker, traegt ihn das naechste Warn-Token.
    for art in _AMTLICH:
        while laenge() > grenze:
            amtlich = [t for t in tokens if t["art"] in _AMTLICH]
            kandidaten = [t for t in amtlich if t["art"] == art]
            if len(amtlich) <= 1 or not kandidaten:
                break
            opfer = kandidaten[0]
            ohne(lambda t, x=opfer: t is x)
            if opfer["token"].startswith("!") and len(kandidaten) > 1:
                kandidaten[1]["token"] = "!" + kandidaten[1]["token"]
    return " ".join(t["token"] for t in tokens)


def _art_hinweis(token: str) -> str:
    if token == "X?":
        return " (Warndaten nicht abrufbar -- faellt nie weg)"
    if token.startswith("!"):
        return " (amtliche Warnung -- faellt zuletzt, nach allen Listenzeilen)"
    return ""


def pruefe_premium(text: str, sms_text: str, soll: list[dict]) -> list[str]:
    grenze = GRENZEN["premium_sms"]
    fehler = pruefe_struktur(text, soll, grenze, platznot_pruefen=False)
    erwartet = kuerze(sms_text, grenze, soll)
    if text != erwartet:
        ist_t, soll_t = text.split(" "), erwartet.split(" ")
        teile = []
        fehlt = [t for t in soll_t if t not in ist_t]
        zuviel = [t for t in ist_t if t not in soll_t]
        if fehlt:
            teile.append("fehlt " + ", ".join(f"'{t}'{_art_hinweis(t)}" for t in fehlt))
        if zuviel:
            teile.append("zu viel " + ", ".join(f"'{t}'" for t in zuviel))
        if not teile:
            teile.append("andere Reihenfolge")
        fehler.append(
            "Premium-SMS ist weder der SMS-Text noch dessen Neukuerzung auf 153 Zeichen: "
            + "; ".join(teile) + f" (Soll {erwartet!r})")
    return fehler


# --------------------------------------------------------------------------- #
# Ist-Texte
# --------------------------------------------------------------------------- #
def _lies_text(pfad: str) -> str:
    try:
        return Path(pfad).read_text(encoding="utf-8").rstrip("\n")
    except OSError as exc:
        raise Ladefehler(f"Text nicht lesbar ({pfad}): {exc}") from exc


def _zeit(wert: str) -> datetime:
    zeit = datetime.fromisoformat(str(wert).replace("Z", "+00:00"))
    return zeit if zeit.tzinfo else zeit.replace(tzinfo=timezone.utc)


def mitschrift_eintrag(pfad: str, kanal: str, user_id: str | None, seit: str | None) -> dict | None:
    """Juengster Eintrag des Kanals von ``user_id`` ab ``seit`` (oder ``None``)."""
    treffer = mitschrift_eintraege(pfad, kanal, user_id, seit)
    return max(treffer, key=lambda e: _zeit(e["zeit"])) if treffer else None


def mitschrift_eintraege(pfad: str, kanal: str, user_id: str | None,
                         seit: str | None) -> list[dict]:
    """Alle Eintraege des Kanals von ``user_id`` ab ``seit`` in Zeitfolge (bei
    gleicher Zeit in Dateifolge)."""
    try:
        zeilen = Path(pfad).read_text(encoding="utf-8").splitlines()
    except FileNotFoundError as exc:
        raise Ladefehler(f"Mitschrift nicht gefunden: {pfad}") from exc
    except OSError as exc:
        raise Ladefehler(f"Mitschrift nicht lesbar ({pfad}): {exc}") from exc
    ab = _zeit(seit) if seit else None
    treffer: list[dict] = []
    for zeile in zeilen:
        if not zeile.strip():
            continue
        try:
            e = json.loads(zeile)
        except ValueError:
            continue
        if not isinstance(e, dict) or e.get("kanal") != kanal:
            continue
        if user_id is not None and e.get("user_id") != user_id:
            continue
        try:
            if ab is not None and _zeit(e.get("zeit", "")) < ab:
                continue
        except ValueError:
            continue
        treffer.append(e)
    return sorted(treffer, key=lambda e: _zeit(e["zeit"]))


# --------------------------------------------------------------------------- #
# Log
# --------------------------------------------------------------------------- #
def _standard_log_dir() -> Path:
    try:
        import _e2e_paths

        shared = _e2e_paths.shared_repo_dir(cwd=_HOOKS)
    except Exception:
        shared = None
    return (shared / ".claude" / "workflows" / "_log") if shared else _HOOKS.parent / "workflows" / "_log"


def schreibe_log(log_dir: Path | None, *, code: int, kanal: str | None, fehler: list[str],
                 lang: str | None, text: str | None) -> None:
    try:
        import yaml

        ziel = Path(log_dir) if log_dir else _standard_log_dir()
        ziel.mkdir(parents=True, exist_ok=True)
        workflow_id = os.environ.get("OPENSPEC_ACTIVE_WORKFLOW", "unknown")
        daten = {
            "validator": "kanal_validator",
            "validated_at": datetime.now(timezone.utc).isoformat(),
            "workflow_id": workflow_id,
            "kanal": kanal,
            "lang": lang,
            "exit_code": code,
            "passed": code == 0,
            "error_count": len(fehler),
            "errors": list(fehler),
            "text": text,
        }
        fd, tmp = tempfile.mkstemp(dir=str(ziel), suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            yaml.safe_dump(daten, f, allow_unicode=True)
        _validator_log.place_exclusively(tmp, ziel, workflow_id, "kanal_validation")
    except Exception as exc:  # noqa: BLE001 -- Log ist Beleg, nie Absturzgrund
        print(f"WARNUNG: Validator-Log nicht geschrieben: {exc}", file=sys.stderr)


# --------------------------------------------------------------------------- #
# Ablauf
# --------------------------------------------------------------------------- #
def _vorab_log_dir(argv: list[str]) -> str | None:
    for i, a in enumerate(argv):
        if a == "--log-dir" and i + 1 < len(argv):
            return argv[i + 1]
        if a.startswith("--log-dir="):
            return a.split("=", 1)[1]
    return None


def _argumente() -> _Argumente:
    p = _Argumente(description="Kanal-Validator SMS/Premium-SMS/Telegram Trip (#3571, #3573)")
    p.add_argument("--kanal", required=True, choices=KANAELE)
    p.add_argument("--konfig", required=True, help="rohes Trip-JSON (wie die Go-API es liefert)")
    quelle = p.add_mutually_exclusive_group(required=True)
    quelle.add_argument("--text-datei", help="gesendeter Text")
    quelle.add_argument("--mitschrift", help="Staging-Mitschrift (JSONL)")
    p.add_argument("--user-id", help="nur Eintraege dieses Nutzers (Mitschrift-Modus)")
    p.add_argument("--seit", help="nur Eintraege ab diesem Zeitpunkt (ISO 8601)")
    p.add_argument("--sms-text-datei", help="SMS-Text derselben Sendung (Bezug der Premium-SMS)")
    p.add_argument("--lang", choices=("de", "en"),
                   help="Konto-Sprache (Kurzform bleibt gleich; Telegram ausfuehrlich: Pflicht)")
    p.add_argument("--kontext", choices=KONTEXTE, default="route",
                   help="Telegram: route (Trip); vergleich (Orte) folgt mit S4 #3574")
    p.add_argument("--log-dir", help="Ablage des YAML-Logs")
    return p


def _telegram_texte(args, kurzform: bool) -> list[str]:
    """Bubbles (ausfuehrlich) bzw. der eine Text (Kurzstil) des Telegram-Briefings."""
    if args.mitschrift:
        eintraege = mitschrift_eintraege(args.mitschrift, "telegram", args.user_id, args.seit)
        if not eintraege:
            raise Ladefehler(f"kein telegram-Eintrag in der Mitschrift (Nutzer "
                             f"{args.user_id!r}, ab {args.seit!r}) -- nichts zu pruefen")
        texte = [str(e.get("text") or "") for e in eintraege]
        return texte[-1:] if kurzform else texte
    text = _lies_text(args.text_datei)
    return [text] if kurzform else _telegram_pruefung.bubbles_aus_text(text)


def pruefe_telegram_kanal(args) -> tuple[list[str], str]:
    if args.kontext != "route":
        raise Ladefehler("Kontext 'vergleich' (Orts-Vergleich) folgt mit S4 (#3574)")
    soll = lade_telegram_soll(Path(args.konfig))
    kurzform = soll["stil"] == "kurzform"
    if not kurzform and not args.lang:
        raise Ladefehler("--lang de|en fehlt: der ausfuehrliche Telegram-Stil wird gegen die "
                         "Konto-Sprache geprueft")
    texte = _telegram_texte(args, kurzform)
    if not any(t.strip() for t in texte):
        raise Ladefehler("leerer Text -- nichts zu pruefen")
    if kurzform:
        # Kurzstil = SMS-Text zur SMS-Liste, in jeder Sprache gleich (#3047 AC-22).
        return pruefe_struktur(texte[0], lade_soll(Path(args.konfig)), GRENZEN["sms"]), texte[0]
    fehler, hinweise = _telegram_pruefung.pruefe_telegram(texte, soll, args.lang, args.kontext)
    for h in hinweise:
        print(f"HINWEIS: {h}")
    return fehler, _telegram_pruefung.BUBBLE_TRENNER.join(texte)


def pruefe(args) -> tuple[list[str], str]:
    if args.kanal == "telegram":
        return pruefe_telegram_kanal(args)
    soll = lade_soll(Path(args.konfig))
    if args.mitschrift:
        eintrag = mitschrift_eintrag(args.mitschrift, args.kanal, args.user_id, args.seit)
        if eintrag is None:
            raise Ladefehler(f"kein {args.kanal}-Eintrag in der Mitschrift (Nutzer "
                             f"{args.user_id!r}, ab {args.seit!r}) -- nichts zu pruefen")
        text = str(eintrag.get("text") or "")
    else:
        text = _lies_text(args.text_datei)
    if not text.strip():
        raise Ladefehler("leerer Text -- nichts zu pruefen")
    if args.kanal == "sms":
        return pruefe_struktur(text, soll, GRENZEN["sms"]), text
    if args.sms_text_datei:
        sms_text = _lies_text(args.sms_text_datei)
    elif args.mitschrift:
        bezug = mitschrift_eintrag(args.mitschrift, "sms", args.user_id, args.seit)
        if bezug is None:
            raise Ladefehler("Premium-SMS ohne SMS-Bezug: kein sms-Eintrag desselben Nutzers")
        sms_text = str(bezug.get("text") or "")
    else:
        raise Ladefehler("Premium-SMS braucht den SMS-Text derselben Sendung "
                         "(--sms-text-datei oder --mitschrift)")
    return pruefe_premium(text, sms_text, soll), text


def main(argv: list[str] | None = None) -> int:
    for strom in (sys.stdout, sys.stderr):  # Meldungen nennen Katalogtexte mit Umlauten
        if hasattr(strom, "reconfigure"):
            strom.reconfigure(encoding="utf-8", errors="replace")
    argv = list(sys.argv[1:] if argv is None else argv)
    log_dir = _vorab_log_dir(argv)
    kanal = lang = text = None
    try:
        args = _argumente().parse_args(argv)
        kanal, lang = args.kanal, args.lang
        fehler, text = pruefe(args)
    except Ladefehler as exc:
        print(f"FEHLER (Exit 2): {exc}", file=sys.stderr)
        schreibe_log(log_dir, code=2, kanal=kanal, fehler=[str(exc)], lang=lang, text=text)
        return 2
    if fehler:
        print(f"VERSTOSS ({kanal}, Exit 1): {text!r}")
        for f in fehler:
            print(f"  - {f}")
        schreibe_log(log_dir, code=1, kanal=kanal, fehler=fehler, lang=lang, text=text)
        return 1
    print(f"BESTANDEN ({kanal}): {text!r}")
    schreibe_log(log_dir, code=0, kanal=kanal, fehler=[], lang=lang, text=text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
