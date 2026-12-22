#!/usr/bin/env python3
"""Staging-Kanalpruefung: Trip-SMS, Trip-Premium-SMS und Trip-Telegram gegen die Konfiguration.

Spec: docs/specs/modules/feat_3571_kanal_pruefung_s1.md (AC-10, #3571),
      docs/specs/modules/feat_3573_kanal_pruefung_s3_telegram_trip.md (AC-9, #3573)

Legt einen Wegwerf-Nutzer mit Trip auf Staging an, liest das gespeicherte
Trip-JSON (privat, 0600), loest je Kanal "Test schicken" aus
(``POST /api/briefings/{id}/send?kind=route&channel=sms|premium_sms``, #3440),
liest danach die Staging-Mitschrift (``src/output/channels/staging_mitschrift.py``)
und prueft NUR die Eintraege dieses Nutzers ab der Ausloesezeit mit
``.claude/hooks/kanal_validator.py``. Telegram (#3573): der Wegwerf-Nutzer wird
vorher mit einer erfundenen Chat-ID verbunden (Staging leitet auf den Test-Chat um),
der Validator bekommt ALLE Telegram-Eintraege des Nutzers ab Ausloesezeit (die
Bubbles des Briefings) in Zeitfolge, getrennt durch eine Zeile ``---``; im Kurzstil
nur den juengsten. Im ``finally``: Trip, Nutzer und private
Dateien weg, auch bei Fehlschlag; bleibt der Nutzer stehen, steht seine
Kennung in der Ausgabe.

#3572 (S2): ``--kontext trip|orte|beide`` (Standard ``beide``). Der Orte-Lauf
nutzt DENSELBEN Wegwerf-Nutzer (Staging-Limit 5 Registrierungen), legt Orte und
zwei Orts-Vergleiche an (3 Orte: Kuerzung Stufe 1; 8 Orte: Stufe 2 ``+k Orte``),
loest je Kanal ``kind=vergleich`` aus und prueft mit ``--kontext orte``. Warn-
Regeln, die im Live-Text nicht vorkommen, stehen als "nicht vorgekommen" in der
Ausgabe. Im ``finally`` gehen Presets, Orte, Trip, Nutzer und private Dateien weg.
#3574 (S4): ist ``telegram`` unter den Kanaelen, prueft derselbe Orte-Lauf je
Orts-Vergleich auch Telegram (``kind=vergleich&channel=telegram``, Stil ``rich``):
alle Nachrichten des Nutzers ab Ausloesezeit (seit #3710: Kopf + je Ort eine, getrennt
durch ``---``) gehen mit dem gespeicherten Preset,
den Ortsnamen (``--orte``, privat 0600) und der Konto-Sprache an den Validator
(``--kontext orte``).

Aufruf:  python3 .claude/tools/staging_kanal_pruefen.py
             [--kanal sms|premium_sms|telegram|beide|alle] [--kontext trip|orte|beide]
             [--lang de|en] [--stil rich|kurzform]
         ``beide`` = SMS und Premium-SMS (S1), ``alle`` = zusaetzlich Telegram.
Exit:    0 = jeder Kanal bestanden (Validator Exit 0),
         1 = Befund (Validator Exit 1, Versand abgelehnt, kein Mitschrift-Eintrag),
         2 = Umgebungs-/Aufraeumfehler (Zugangsdaten, Registrierung, Nutzer bleibt stehen).
Der hoehere Code gewinnt.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, quote, urlencode, urlsplit

_HIER = Path(__file__).resolve().parent
REPO_ROOT = _HIER.parents[1]
VALIDATOR = REPO_ROOT / ".claude" / "hooks" / "kanal_validator.py"

KANAELE = ("sms", "premium_sms")
TELEGRAM = "telegram"
ALLE_KANAELE = KANAELE + (TELEGRAM,)
#: Trennzeile zwischen den Bubbles in der Textdatei (``_telegram_pruefung.BUBBLE_TRENNER``).
BUBBLE_TRENNER = "\n---\n"
STANDARD_BASIS = "https://staging.gregor20.henemm.com"
#: Mitschrift des Staging-Dienstes (Datenwurzel /var/lib/gregor-staging, 0600 des Dienstnutzers).
STANDARD_MITSCHRIFT = "/var/lib/gregor-staging/staging_mitschrift/kanal_mitschrift.jsonl"
#: Eigentuemer der Mitschrift = Dienstnutzer von Staging. Datei 0600 in Verzeichnis 0700
#: (AC-3) setzt die ACL-Maske auf ``---``: lesen kann nur der Eigentuemer, nicht claude-gregor.
STANDARD_LESE_NUTZER = "gregor-staging"
#: Interne Go-Routen (Loopback der Staging-Go-API, Core-Auth), wie der Pruefkonto-Seed
#: (``scripts/staging_pruefkonto_mockupdaten.py``).
STANDARD_INTERN = "http://localhost:8091"
PFLICHT = ("GZ_AUTH_USER", "GZ_AUTH_PASS", "GZ_CORE_SHARED_SECRET")
#: Live-Schluessel von seven.io; Staging versendet nur ueber den Sandbox-Schluessel.
LIVE_SMS_SCHLUESSEL = "GZ_SEVEN_API_KEY"
KONTEXTE = ("trip", "orte", "beide")
#: Briefing-Art des Testversands ``kind=vergleich`` (#3574 F002): die Go-API reicht
#: ``report_type`` nur bei ``kind=route`` weiter (``briefing_send.go``); der Einzelversand
#: (``send_compare_preset`` ohne Zieltag) setzt ``tage_ab_ortstag = 0`` und
#: ``scheduler_dispatch_service._compare_slot`` leitet daraus ``morning`` ab.
#: Drift-Waechter: ``tests/tdd/test_3574_staging_kanal_pruefen.py``.
VERGLEICH_TESTVERSAND_BRIEFING = "morning"
#: Orts-Vergleiche des Orte-Laufs: 3 Orte (Kuerzung Stufe 1) und 8 Orte (Stufe 2, ``+k Orte``).
ORTE_ANZAHLEN = (3, 8)
#: Acht Alpen-Koordinaten (die ersten drei wie ``staging_mail_pruefen.baue_orte``).
_ORTE_KOORDINATEN = ((47.27, 11.39), (47.42, 10.98), (47.07, 12.69), (46.50, 11.35),
                     (47.80, 13.04), (46.62, 13.85), (47.07, 15.44), (46.92, 11.00))
#: Warn-Regeln der Orte-SMS, die im Live-Text selten vorkommen (Kennzeichen-Token, Name).
_WARN_REGELN = (("!", "amtliche Warnung: !-Block bleibt bei der Kuerzung, Ort entfaellt nie"),
                ("X?", "Warndienst-Ausfall: X? genau einmal am Ende, faellt nie weg"))


def _lade_modul(name: str, datei: str):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, _HIER / datei)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    try:
        spec.loader.exec_module(mod)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return mod


# ---------------------------------------------------------------------------
# Reine Bausteine
# ---------------------------------------------------------------------------

def _zeit(wert) -> datetime | None:
    try:
        zeit = datetime.fromisoformat(str(wert).replace("Z", "+00:00"))
    except ValueError:
        return None
    return zeit if zeit.tzinfo else zeit.replace(tzinfo=timezone.utc)


def eigener_eintrag(eintraege: list, kanal: str, user_id: str, seit: datetime) -> dict | None:
    """Juengster Mitschrift-Eintrag des Kanals von ``user_id`` ab ``seit``."""
    treffer = []
    for e in eintraege:
        if not isinstance(e, dict) or e.get("kanal") != kanal or e.get("user_id") != user_id:
            continue
        zeit = _zeit(e.get("zeit"))
        if zeit is None or zeit < seit:
            continue
        treffer.append((zeit, e))
    return max(treffer, key=lambda p: p[0])[1] if treffer else None


def eigene_eintraege(eintraege: list, kanal: str, user_id: str, seit: datetime) -> list[dict]:
    """Alle Mitschrift-Eintraege des Kanals von ``user_id`` ab ``seit`` in Zeitfolge
    (Telegram: die Bubbles eines Briefings)."""
    treffer = []
    for e in eintraege:
        if not isinstance(e, dict) or e.get("kanal") != kanal or e.get("user_id") != user_id:
            continue
        zeit = _zeit(e.get("zeit"))
        if zeit is None or zeit < seit:
            continue
        treffer.append((zeit, e))
    return [e for _z, e in sorted(treffer, key=lambda p: p[0])]


def test_chat_id(tag: str) -> str:
    """Erfundene Telegram-Chat-ID des Wegwerf-Nutzers, je Lauf eindeutig (die Chat-ID
    ist kontenweit eindeutig, sonst 409). Zugestellt wird nichts an sie: Staging leitet
    jeden Versand auf den Test-Chat um (``telegram._guard_test_mode_*``). Ungleich der
    Chat-ID des Pruefkonto-Seeds (``2967000001``)."""
    ziffern = str(int(hashlib.sha256(("chat" + tag).encode()).hexdigest(), 16) % 10**6).zfill(6)
    return f"2968{ziffern}"


def test_nummern(tag: str) -> tuple[str, str]:
    """(SMS-Nummer, Premium-Rueckadresse) des Wegwerf-Nutzers: erfunden, je Lauf
    eindeutig (Premium-Rueckadressen muessen kontenweit eindeutig sein, ADR-0116).
    Zugestellt wird nichts: Staging sendet nur ueber den seven.io-Sandbox-Schluessel."""
    ziffern = str(int(hashlib.sha256(tag.encode()).hexdigest(), 16) % 10**7).zfill(7)
    return f"+4917135{ziffern}", f"+4917136{ziffern}"


def pruefe_kein_live_versand(env: dict) -> None:
    """Aktiver Live-Schluessel in der Staging-.env => Abbruch vor jedem Schreibzugriff
    (``PUT sms_to`` loest einen Code-Versand aus; der darf nur in die Sandbox)."""
    if any(k.upper() == LIVE_SMS_SCHLUESSEL and v for k, v in env.items()):
        raise RuntimeError(f"{LIVE_SMS_SCHLUESSEL} ist aktiv - SMS-Schritt wuerde echt versenden")


def richte_konto_ein(api, kanaele, *, tag: str, lang: str) -> None:
    """Wegwerf-Konto so einrichten, dass die Testversaende zugelassen sind -- ueber
    dieselben Wege wie der Pruefkonto-Seed: Tarif premium (Staging-Route), Sprache,
    bestaetigte SMS-Nummer (Staging-Code), gelernte Premium-Rueckadresse (interne
    Lernroute, erst Trockenlauf). Wirft bei jeder Abweichung."""
    sms_nummer, rueckadresse = test_nummern(tag)
    api.setze_tarif_premium()
    api.setze_sprache(lang)
    if any(k in kanaele for k in KANAELE):
        api.bestaetige_sms_nummer(sms_nummer)
    if TELEGRAM in kanaele:
        api.verbinde_telegram(test_chat_id(tag))
    if "premium_sms" in kanaele:
        api.lerne_premium_rueckadresse(rueckadresse)
    profil = api.profil()
    if profil.get("language") != lang:
        raise RuntimeError(f"Konto-Sprache ist {profil.get('language')!r} statt {lang!r}")


def _schreibe_privat(datei: Path, inhalt: str) -> str:
    fd = os.open(datei, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(inhalt)
    return str(datei)


def baue_trip(tag: str, heute: date, stil: str = "rich") -> dict:
    pw = _lade_modul("_gz_staging_befehl_pruefen", "staging_befehl_pruefen.py")
    trip = pw.baue_trip("B", tag, heute)
    trip["id"], trip["name"] = f"gzk-{tag}-trip", f"GZK {tag}"
    trip["report_config"] = {"send_email": False, "send_sms": True, "send_premium_sms": True,
                             "send_telegram": True, "telegram_style": stil}
    return trip


def _mail_werkzeug():
    return _lade_modul("_gz_staging_mail_pruefen", "staging_mail_pruefen.py")


def baue_orte(tag: str, anzahl: int) -> list[dict]:
    """Orte des Wegwerf-Nutzers (Form wie ``staging_mail_pruefen.baue_orte``, bis 8)."""
    return [{"id": f"gzk-{tag}-ort{i + 1}", "name": f"GZK {tag} Ort {i + 1}", "lat": lat, "lon": lon}
            for i, (lat, lon) in enumerate(_ORTE_KOORDINATEN[:anzahl])]


def baue_preset(tag: str, location_ids: list[str]) -> dict:
    """Orts-Vergleich ueber ``staging_mail_pruefen.baue_preset``; nur Kurzkanaele an."""
    preset = _mail_werkzeug().baue_preset(f"{tag}-{len(location_ids)}", location_ids)
    preset.update({"send_email": False, "send_sms": True, "send_premium_sms": True})
    return preset


def warn_regeln_ausweisen(texte: list[str]) -> None:
    """Warn-Regeln ohne Vorkommen im Live-Text: "nicht vorgekommen" (nur Kern-Schicht belegt)."""
    tokens = [t for text in texte for t in text.split(" ")]
    for kennzeichen, regel in _WARN_REGELN:
        if not any(t.startswith(kennzeichen) for t in tokens):
            print(f"HINWEIS Orte-Regel '{regel}': nicht vorgekommen "
                  "(nur in der Kern-Schicht mit fixierten Texten belegt)")


def bestimme_exit(codes: list[int]) -> int:
    return max(codes) if codes else 2


# ---------------------------------------------------------------------------
# Lauf
# ---------------------------------------------------------------------------

def _pruefe_telegram(eintraege, uid, seit, *, ordner, konfig_pfad, validator_runner, lang,
                     stil, kind="route", orte_pfad=None) -> int:
    """Telegram: alle Bubbles des Nutzers ab Ausloesezeit (Kurzstil: der juengste Text).
    Orte (#3574, seit #3710 / ADR-0134): Kopf + je Ort eine Nachricht -- ebenfalls alle
    Eintraege ab Ausloesezeit (eine Zustellung); Validator mit ``--kontext orte`` und
    den Ortsnamen (``--orte``)."""
    texte = [str(e.get("text") or "") for e in eigene_eintraege(eintraege, TELEGRAM, uid, seit)]
    if stil == "kurzform":
        # #3706 (AC-16): die Kurzform ist mehrzeilig (ein Token je Zeile); der
        # Validator prueft die SMS-Form -> Umbruch-Folgen zu einem Leerzeichen.
        texte = [re.sub(r"\s*\n+\s*", " ", t) for t in texte[-1:]]
    text_pfad = _schreibe_privat(Path(ordner) / "telegram.txt", BUBBLE_TRENNER.join(texte))
    argv = ["uv", "run", "python3", str(VALIDATOR), "--kanal", TELEGRAM, "--konfig", konfig_pfad,
            "--text-datei", text_pfad, "--lang", lang]
    if kind == "vergleich":
        argv += ["--kontext", "orte", "--briefing", VERGLEICH_TESTVERSAND_BRIEFING]
        if orte_pfad:
            argv += ["--orte", orte_pfad]
    code = validator_runner(argv)
    print(f"{'PASS' if code == 0 else 'FAIL'} telegram ({lang}, {stil}): Validator Exit {code}")
    return code


def _pruefe_kanal(kanal, *, api, objekt_id, ordner, konfig_pfad, mitschrift_leser,
                  validator_runner, lang, sms_texte, kind="route", stil="rich",
                  orte_pfad=None) -> int:
    uid = api.nutzer_id
    seit = datetime.now(timezone.utc)
    try:
        if kind == "route":
            api.sende_test(objekt_id, kanal)
        else:
            api.sende_test(objekt_id, kanal, kind=kind)
    except Exception as exc:  # noqa: BLE001 -- Befund, Aufraeumen folgt im finally
        print(f"FAIL {kanal}: Testversand abgelehnt - {exc}", file=sys.stderr)
        return 1
    try:
        eintraege = mitschrift_leser()
    except Exception as exc:  # noqa: BLE001
        print(f"FAIL {kanal}: Mitschrift nicht lesbar - {exc}", file=sys.stderr)
        return 2
    eintrag = (eigene_eintraege(eintraege, kanal, uid, seit) or [None])[-1]
    if eintrag is None:
        print(f"FAIL {kanal}: kein Mitschrift-Eintrag des Nutzers ab Ausloesezeit "
              "(Mitschrift aus oder Versand nicht erfolgt) - nie bestanden", file=sys.stderr)
        return 1
    if kanal == TELEGRAM:
        return _pruefe_telegram(eintraege, uid, seit, ordner=ordner, konfig_pfad=konfig_pfad,
                                validator_runner=validator_runner, lang=lang, stil=stil,
                                kind=kind, orte_pfad=orte_pfad)
    text = str(eintrag.get("text") or "")
    sms_texte[kanal] = text
    text_pfad = _schreibe_privat(Path(ordner) / f"{kanal}.txt", text)
    # uv run: das Werkzeug laeuft per System-python3, der Validator braucht die
    # Projektabhaengigkeiten (pydantic), wie staging_mail_pruefen.py.
    argv = ["uv", "run", "python3", str(VALIDATOR), "--kanal", kanal, "--konfig", konfig_pfad,
            "--text-datei", text_pfad, "--lang", lang]
    if kind == "vergleich":
        argv += ["--kontext", "orte"]
    if kanal == "premium_sms":
        bezug = sms_texte.get("sms")
        if bezug is None:
            sms_eintrag = eigener_eintrag(eintraege, "sms", uid, datetime.min.replace(tzinfo=timezone.utc))
            bezug = str(sms_eintrag.get("text") or "") if sms_eintrag else None
        if bezug is None:
            print("FAIL premium_sms: kein SMS-Text desselben Nutzers als Bezug", file=sys.stderr)
            return 1
        argv += ["--sms-text-datei", _schreibe_privat(Path(ordner) / "sms_bezug.txt", bezug)]
    code = validator_runner(argv)
    print(f"{'PASS' if code == 0 else 'FAIL'} {kanal} ({lang}): Validator Exit {code}")
    return code


def _loesche_alle(ids: list, loescher, was: str) -> int:
    """Loescht jede Kennung; ein Fehlschlag nennt die Kennung und ergibt 2."""
    code = 0
    for oid in ids:
        try:
            loescher(oid)
        except Exception as exc:  # noqa: BLE001
            print(f"WARNUNG: {was} {oid} nicht geloescht ({type(exc).__name__}) - "
                  f"uebrig geblieben: {oid}", file=sys.stderr)
            code = 2
    return code


def _raeume_auf(api, angelegt: dict, ordner) -> int:
    """Presets vor Orten (Verweise), dann Trips, zuletzt der Nutzer."""
    code = 0
    if ordner:
        shutil.rmtree(ordner, ignore_errors=True)
        if Path(ordner).exists():
            print(f"WARNUNG: private Dateien uebrig: {ordner}", file=sys.stderr)
            code = 2
    if angelegt["presets"]:
        code = max(code, _loesche_alle(angelegt["presets"], api.loesche_preset, "Preset"))
    if angelegt["orte"]:
        code = max(code, _loesche_alle(angelegt["orte"], api.loesche_ort, "Ort"))
    for tid in angelegt["trips"]:
        try:
            api.loesche_trip(tid)
        except Exception as exc:  # noqa: BLE001
            print(f"WARNUNG: Trip {tid} nicht geloescht ({type(exc).__name__})", file=sys.stderr)
    kennung = getattr(api, "nutzer_id", None)
    if kennung is None:
        return code
    try:
        api.loesche_nutzer()
    except Exception as exc:  # noqa: BLE001
        print(f"WARNUNG: Wegwerf-Nutzer nicht geloescht ({type(exc).__name__}) - "
              f"uebrig geblieben: {kennung}", file=sys.stderr)
        return 2
    print(f"Wegwerf-Nutzer geloescht: {kennung}")
    return code


def _trip_lauf(kanaele, *, api, ordner, angelegt, tag, heute, stil, **raender) -> int:
    trip = baue_trip(tag, heute or date.today(), stil)
    try:
        api.lege_trip_an(trip)
        angelegt["trips"].append(trip["id"])
        gespeichert = api.hole_trip(trip["id"])
    except Exception as exc:  # noqa: BLE001
        print(f"Abbruch: Trip nicht angelegt oder nicht lesbar - {exc}", file=sys.stderr)
        return 2
    konfig_pfad = _schreibe_privat(Path(ordner) / "konfig.json",
                                   json.dumps(gespeichert, ensure_ascii=False))
    sms_texte: dict[str, str] = {}
    return bestimme_exit([_pruefe_kanal(kanal, api=api, objekt_id=trip["id"], ordner=ordner,
                                        konfig_pfad=konfig_pfad, sms_texte=sms_texte,
                                        stil=stil, **raender)
                          for kanal in kanaele])


def _orte_lauf(kanaele, *, api, ordner, angelegt, tag, stil="rich", **raender) -> int:
    """Orte anlegen (8, die ersten 3 teilen sich beide Vergleiche), je Anzahl ein
    Preset, je Kanal ``kind=vergleich`` und Validator mit ``--kontext orte``.
    SMS, Premium-SMS (#3572) und Telegram (#3574, Stil ``rich``: die eine Nachricht
    des Nutzers ab Ausloesezeit, Validator mit den Ortsnamen ``--orte``).
    #3758: ``stil="kurzform"`` setzt nach dem Anlegen ``display_config.telegram_style``
    per Merge-PUT (wie der Editor; die Orts-Standardvorlage der Erstanlage bleibt)."""
    kanaele = [k for k in kanaele if k in ALLE_KANAELE]
    if not kanaele:
        return 0
    namen: dict[str, str] = {}
    try:
        ids = []
        for ort in baue_orte(tag, max(ORTE_ANZAHLEN)):
            ids.append(api.lege_ort_an(ort))
            angelegt["orte"].append(ids[-1])
            namen[ids[-1]] = ort["name"]
        presets = []
        for anzahl in ORTE_ANZAHLEN:
            # Kein send_telegram noetig: der Testversand mit channel=telegram setzt den
            # Anfragekanal selbst (user_tier.resolve_restricted_channel_flags, #2282).
            presets.append(api.lege_preset_an(baue_preset(tag, ids[:anzahl])))
            angelegt["presets"].append(presets[-1])
            if stil != "rich":
                api.setze_telegram_stil(presets[-1], stil)
        gespeichert = {pid: api.lies_objekt("compare", pid) for pid in presets}
    except Exception as exc:  # noqa: BLE001
        print(f"Abbruch: Orte/Orts-Vergleich nicht angelegt oder nicht lesbar - {exc}",
              file=sys.stderr)
        return 2
    codes: list[int] = []
    texte: list[str] = []
    for nr, pid in enumerate(presets, start=1):
        unter = Path(ordner) / f"orte-{nr}"
        unter.mkdir(mode=0o700)
        konfig_pfad = _schreibe_privat(unter / "konfig.json",
                                       json.dumps(gespeichert[pid], ensure_ascii=False))
        orte_pfad = None
        if TELEGRAM in kanaele:
            orte_pfad = _schreibe_privat(unter / "orte.json", json.dumps(namen, ensure_ascii=False))
        sms_texte: dict[str, str] = {}
        for kanal in kanaele:
            codes.append(_pruefe_kanal(kanal, api=api, objekt_id=pid, ordner=unter,
                                       konfig_pfad=konfig_pfad, sms_texte=sms_texte,
                                       kind="vergleich", orte_pfad=orte_pfad, stil=stil,
                                       **raender))
        texte += list(sms_texte.values())
    warn_regeln_ausweisen(texte)
    return bestimme_exit(codes)


def fuehre_lauf(kanaele, *, api, mitschrift_leser, validator_runner, tag, lang="de",
                heute: date | None = None, kontext: str = "beide", stil: str = "rich") -> int:
    codes: list[int] = []
    angelegt: dict[str, list] = {"trips": [], "orte": [], "presets": []}
    ordner = None
    try:
        try:
            uid = api.registriere(f"gregor-test+{tag}@henemm.com")
        except Exception as exc:  # noqa: BLE001
            print(f"Abbruch: Registrierung abgelehnt - {exc}", file=sys.stderr)
            codes.append(2)
            return 2
        print(f"Wegwerf-Nutzer {uid} angelegt")
        try:
            richte_konto_ein(api, kanaele, tag=tag, lang=lang)
        except Exception as exc:  # noqa: BLE001
            print(f"Abbruch: Konto nicht einrichtbar - {exc}", file=sys.stderr)
            codes.append(2)
            return 2
        ordner = tempfile.mkdtemp(prefix="gzk-kanal-")
        os.chmod(ordner, 0o700)
        raender = {"api": api, "ordner": ordner, "angelegt": angelegt, "tag": tag,
                   "mitschrift_leser": mitschrift_leser, "validator_runner": validator_runner,
                   "lang": lang}
        if kontext in ("trip", "beide"):
            codes.append(_trip_lauf(kanaele, heute=heute, stil=stil, **raender))
        if kontext in ("orte", "beide"):
            codes.append(_orte_lauf(kanaele, stil=stil, **raender))
    finally:
        codes.append(_raeume_auf(api, angelegt, ordner))
    return bestimme_exit(codes)


# ---------------------------------------------------------------------------
# Echte Raender
# ---------------------------------------------------------------------------

def _kanal_api_klasse():
    pw = _lade_modul("_gz_staging_befehl_pruefen", "staging_befehl_pruefen.py")

    class KanalApi(_mail_werkzeug().MailApi):
        """StagingApi plus Konto-Einrichtung, Trip lesen und Testversand je Kanal
        (Go-API mit Nutzer-Sitzung; interne Lernroute am Loopback mit Core-Auth).
        Orte und Presets anlegen, lesen, loeschen erbt sie von ``MailApi`` (#3572)."""

        def __init__(self, *args, intern_url: str = STANDARD_INTERN, **kwargs):
            super().__init__(*args, **kwargs)
            self._intern = intern_url.rstrip("/")

        def _intern_rufe(self, pfad: str, body: dict) -> dict:
            return self._rufe("POST", f"{self._intern}{pfad}", body,
                              {"X-GZ-Core-Auth": self._secret})

        def profil(self) -> dict:
            antwort = self._rufe("GET", f"{self._basis}/api/auth/profile")
            return antwort if isinstance(antwort, dict) else {}

        def setze_tarif_premium(self) -> None:
            self._rufe("POST", f"{self._basis}/api/auth/staging-seed",
                       {"tier": "premium", "sms": 0, "premium_sms": 0})

        def setze_sprache(self, lang: str) -> None:
            self._rufe("PUT", f"{self._basis}/api/auth/profile", {"language": lang})

        def verbinde_telegram(self, chat_id: str) -> None:
            """Wie der Pruefkonto-Seed: Verbindungs-Token der Go-API, dann die interne
            Route ``telegram-connect`` (Loopback, Core-Auth) mit der erfundenen Chat-ID."""
            link = self._rufe("GET", f"{self._basis}/api/auth/telegram-link").get("link", "")
            token = (parse_qs(urlsplit(link).query).get("start") or [""])[0]
            if not token:
                raise pw.StagingFehler("telegram-link ohne Token")
            antwort = self._intern_rufe("/api/internal/telegram-connect",
                                        {"token": token, "chat_id": chat_id})
            if antwort.get("status") != "ok":
                raise pw.StagingFehler("telegram-connect ohne status ok")

        def bestaetige_sms_nummer(self, nummer: str) -> None:
            self._rufe("PUT", f"{self._basis}/api/auth/profile", {"sms_to": nummer})
            code = self._rufe("POST", f"{self._basis}/api/auth/sms/staging-code").get("code")
            if not code:
                raise pw.StagingFehler("staging-code ohne Code")
            self._rufe("POST", f"{self._basis}/api/auth/sms/verify", {"code": code})

        def lerne_premium_rueckadresse(self, von: str) -> None:
            code = self._rufe("POST", f"{self._basis}/api/auth/premium-sms-link-code").get("code")
            if not code:
                raise pw.StagingFehler("premium-sms-link-code ohne Code")
            probe = self._intern_rufe("/api/internal/premium-sms-learn",
                                      {"from": von, "code": code, "dry_run": True})
            if probe.get("outcome") != "would_learn" or probe.get("user_id") != self._username:
                raise pw.StagingFehler("premium-sms-learn Trockenlauf ohne would_learn")
            self._intern_rufe("/api/internal/premium-sms-learn",
                              {"from": von, "code": code, "dry_run": False})

        def hole_trip(self, trip_id: str) -> dict:
            antwort = self._rufe("GET", f"{self._basis}/api/trips/{quote(trip_id, safe='')}")
            if not isinstance(antwort, dict) or not antwort:
                raise pw.StagingFehler("GET /api/trips/... ohne Objekt")
            return antwort

        def setze_telegram_stil(self, preset_id: str, stil: str) -> None:
            """#3758: Telegram-Stil des Orts-Vergleichs; die Go-API mergt display_config
            eine Ebene tief (mergeBriefingPatch), die Tabelle der Erstanlage bleibt."""
            self._rufe("PUT", f"{self._basis}/api/compare/presets/{quote(preset_id, safe='')}",
                       {"display_config": {"telegram_style": stil}})

        def sende_test(self, objekt_id: str, kanal: str, kind: str = "route") -> dict:
            if not self._username or self._username == "default":
                raise pw.StagingFehler("Testversand ohne Wegwerf-Nutzer verweigert")
            if kind not in ("route", "vergleich"):
                raise pw.StagingFehler(f"unbekannte Art {kind!r}")
            query = urlencode({"kind": kind, "channel": kanal})
            return self._rufe("POST", f"{self._basis}/api/briefings/"
                                      f"{quote(objekt_id, safe='')}/send?{query}")

    return KanalApi


def mitschrift_leser_echt(pfad: str, lese_nutzer: str, lauf=subprocess.run):
    """Liest die 0600-Datei des Staging-Dienstes per ``sudo -n -u <nutzer> cat``."""
    def lies() -> list[dict]:
        p = lauf(["sudo", "-n", "-u", lese_nutzer, "cat", pfad],
                 capture_output=True, text=True, timeout=30)
        if p.returncode != 0:
            raise RuntimeError(f"sudo cat {pfad} -> Exit {p.returncode}")
        eintraege = []
        for zeile in p.stdout.splitlines():
            try:
                eintraege.append(json.loads(zeile))
            except ValueError:
                continue
        return eintraege
    return lies


def mitschrift_leser_aus_env(env: dict, lauf=subprocess.run):
    """Mitschrift-Leser aus der Staging-.env (Pfad und Lesenutzer ueberschreibbar)."""
    return mitschrift_leser_echt(env.get("GZ_STAGING_MITSCHRIFT_PFAD", STANDARD_MITSCHRIFT),
                                 env.get("GZ_STAGING_MITSCHRIFT_LESER", STANDARD_LESE_NUTZER),
                                 lauf=lauf)


def validator_runner_echt(argv: list[str]) -> int:
    sys.stdout.flush()
    return subprocess.run(argv, cwd=REPO_ROOT).returncode


def _argumente(argv):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--kanal", choices=("sms", "premium_sms", "telegram", "beide", "alle"),
                   default="beide")
    p.add_argument("--kontext", choices=KONTEXTE, default="beide",
                   help="trip, orte oder beide (Telegram nur im Trip-Lauf, Orte folgt #3574)")
    p.add_argument("--lang", choices=("de", "en"), default="de")
    p.add_argument("--stil", choices=("rich", "kurzform"), default="rich",
                   help="Telegram-Stil des Wegwerf-Trips")
    return p.parse_args(argv)


def main(argv=None) -> int:
    try:
        args = _argumente(argv)
    except SystemExit as exc:
        return 2 if exc.code else 0
    pw = _lade_modul("_gz_staging_befehl_pruefen", "staging_befehl_pruefen.py")
    env = pw._lade_env()
    fehlend = [k for k in PFLICHT if not env.get(k)]
    if fehlend:
        print(f"Zugangsdaten fehlen: {', '.join(fehlend)}", file=sys.stderr)
        return 2
    try:
        pruefe_kein_live_versand(env)
    except RuntimeError as exc:
        print(f"Abbruch: {exc}", file=sys.stderr)
        return 2
    api = _kanal_api_klasse()(
        env.get("GZ_STAGING_BASE_URL", STANDARD_BASIS), env.get("GZ_STAGING_CORE_URL", ""),
        env["GZ_CORE_SHARED_SECRET"], pw.http_transport(),
        helfer_transport=pw.http_transport(), helfer_zugang=(env["GZ_AUTH_USER"], env["GZ_AUTH_PASS"]),
        intern_url=env.get("GZ_STAGING_INTERN_URL", STANDARD_INTERN))
    leser = mitschrift_leser_aus_env(env)
    kanaele = {"beide": list(KANAELE), "alle": list(ALLE_KANAELE)}.get(args.kanal, [args.kanal])
    from zoneinfo import ZoneInfo
    return fuehre_lauf(kanaele, api=api, mitschrift_leser=leser,
                       validator_runner=validator_runner_echt, tag=pw.baue_tag(), lang=args.lang,
                       heute=datetime.now(ZoneInfo("Europe/Vienna")).date(), stil=args.stil,
                       kontext=args.kontext)


if __name__ == "__main__":
    sys.exit(main())
