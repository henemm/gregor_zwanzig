#!/usr/bin/env python3
"""Staging-Pfad Orts-Vergleich fuer ``staging_kanal_pruefen.py`` (#3574, S4 von Epic #3090).

Spec: docs/specs/modules/feat_3574_kanal_pruefung_s4_telegram_orte.md (AC-11)

Legt einen Wegwerf-Nutzer mit drei Orten und einem Wegwerf-Vergleich-Abo an
(Ausblick fuer beide Briefings, damit der Briefing-Typ des Testversands keine Rolle
spielt), verbindet ihn mit einer erfundenen Telegram-Chat-ID, loest
``POST /api/briefings/{id}/send?kind=vergleich&channel=telegram`` aus, liest die
Mitschrift und prueft die Nachricht dieses Nutzers ab der Ausloesezeit mit
``kanal_validator.py --kanal telegram --kontext vergleich`` gegen das gespeicherte
Preset und die Ortsnamen. Im ``finally``: Abo, Orte, Nutzer und private Dateien weg.

Der Code liegt in einem eigenen Modul, damit ``staging_kanal_pruefen.py`` (Trip, SMS,
Premium-SMS, Telegram-Trip) nur minimal angefasst wird; die Bausteine des Trip-Pfads
(Konto einrichten, Mitschrift-Filter, private Dateien, Aufraeumen) kommen als
Parameter herein.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlencode

#: Orte des Wegwerf-Vergleichs (Innsbruck, Zugspitze, Grossglockner), wie ``staging_mail_pruefen``.
_KOORDINATEN = ((47.27, 11.39), (47.42, 10.98), (47.07, 12.69))
BRIEFINGS = ["morning", "evening"]


def baue_orte(tag: str, anzahl: int = 3) -> list[dict]:
    return [{"id": f"gzk-{tag}-ort{i + 1}", "name": f"GZK {tag} Ort {i + 1}", "lat": lat, "lon": lon}
            for i, (lat, lon) in enumerate(_KOORDINATEN[:anzahl])]


def baue_preset(tag: str, location_ids: list[str]) -> dict:
    """Mindestfelder nach validateComparePreset (internal/handler/compare_preset.go),
    dazu der Telegram-Opt-in des Abos."""
    return {"name": f"GZK {tag} Vergleich", "schedule": "manual", "profil": "ALLGEMEIN",
            "forecast_hours": 48, "hour_from": 6, "hour_to": 20,
            "location_ids": list(location_ids), "send_telegram": True}


def mit_ausblick_beide_briefings(placements) -> dict:
    """Tabelle "Was steht wo" mit Ausblick in beiden Briefings; alles andere bleibt (Merge)."""
    tabelle = json.loads(json.dumps(placements)) if isinstance(placements, dict) else {"version": 1}
    tabelle["outlook_reports"] = list(BRIEFINGS)
    return tabelle


class OrteApi:
    """Zusatz-Methoden der Staging-API fuer Orte, Vergleich-Abo und Testversand
    (Mixin zu ``StagingApi`` mit ``self._rufe``/``self._basis``)."""

    def lege_ort_an(self, ort: dict) -> str:
        self._rufe("POST", f"{self._basis}/api/locations", ort)
        return ort["id"]

    def lege_preset_an(self, preset: dict) -> str:
        antwort = self._rufe("POST", f"{self._basis}/api/compare/presets", preset)
        preset_id = antwort.get("id") if isinstance(antwort, dict) else None
        if not isinstance(preset_id, str) or not preset_id:
            raise RuntimeError("Preset-Antwort ohne id")
        return preset_id

    def lies_preset(self, preset_id: str) -> dict:
        antwort = self._rufe("GET", f"{self._basis}/api/compare/presets/{quote(preset_id, safe='')}")
        if not isinstance(antwort, dict) or not antwort:
            raise RuntimeError("GET /api/compare/presets/... ohne Objekt")
        return antwort

    def setze_placements_vergleich(self, preset_id: str, placements: dict) -> None:
        self._rufe("PUT", f"{self._basis}/api/briefings/{quote(preset_id, safe='')}/placements"
                          "?kind=vergleich", placements)

    def loesche_ort(self, ort_id: str) -> None:
        self._rufe("DELETE", f"{self._basis}/api/locations/{quote(ort_id, safe='')}")

    def loesche_preset(self, preset_id: str) -> None:
        self._rufe("DELETE", f"{self._basis}/api/compare/presets/{quote(preset_id, safe='')}")

    def sende_test_vergleich(self, preset_id: str, kanal: str) -> dict:
        if not self._username or self._username == "default":
            raise RuntimeError("Testversand ohne Wegwerf-Nutzer verweigert")
        query = urlencode({"kind": "vergleich", "channel": kanal})
        return self._rufe("POST", f"{self._basis}/api/briefings/{quote(preset_id, safe='')}/send?{query}")


def _schreibe_privat(datei: Path, inhalt: str) -> str:
    fd = os.open(datei, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(inhalt)
    return str(datei)


def _raeume_auf(api, angelegt: dict, ordner) -> int:
    code = 0
    if ordner:
        shutil.rmtree(ordner, ignore_errors=True)
        if Path(ordner).exists():
            print(f"WARNUNG: private Dateien uebrig: {ordner}", file=sys.stderr)
            code = 2
    for pid in angelegt["preset"]:
        try:
            api.loesche_preset(pid)
        except Exception as exc:  # noqa: BLE001
            print(f"WARNUNG: Vergleich-Abo {pid} nicht geloescht ({type(exc).__name__})", file=sys.stderr)
    for oid in angelegt["orte"]:
        try:
            api.loesche_ort(oid)
        except Exception as exc:  # noqa: BLE001
            print(f"WARNUNG: Ort {oid} nicht geloescht ({type(exc).__name__})", file=sys.stderr)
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


def _bereite_vorbedingungen(api, tag: str, angelegt: dict) -> tuple[str, list[dict]]:
    """Orte und Abo anlegen, Ausblick fuer beide Briefings setzen (Read-Modify-Write)."""
    orte = baue_orte(tag)
    for ort in orte:
        angelegt["orte"].append(api.lege_ort_an(ort))
    preset_id = api.lege_preset_an(baue_preset(tag, [o["id"] for o in orte]))
    angelegt["preset"].append(preset_id)
    dc = api.lies_preset(preset_id).get("display_config") or {}
    api.setze_placements_vergleich(preset_id, mit_ausblick_beide_briefings(dc.get("placements")))
    return preset_id, orte


def _pruefe(api, preset_id: str, orte: list[dict], *, ordner, mitschrift_leser, validator_runner,
            validator, lang: str, eigene_eintraege) -> int:
    uid = api.nutzer_id
    seit = datetime.now(timezone.utc)
    try:
        api.sende_test_vergleich(preset_id, "telegram")
    except Exception as exc:  # noqa: BLE001 -- Befund, Aufraeumen folgt im finally
        print(f"FAIL telegram (Orte): Testversand abgelehnt - {exc}", file=sys.stderr)
        return 1
    try:
        eintraege = mitschrift_leser()
    except Exception as exc:  # noqa: BLE001
        print(f"FAIL telegram (Orte): Mitschrift nicht lesbar - {exc}", file=sys.stderr)
        return 2
    eigene = eigene_eintraege(eintraege, "telegram", uid, seit)
    if not eigene:
        print("FAIL telegram (Orte): kein Mitschrift-Eintrag des Nutzers ab Ausloesezeit "
              "(Mitschrift aus oder Versand nicht erfolgt) - nie bestanden", file=sys.stderr)
        return 1
    konfig = _schreibe_privat(Path(ordner) / "konfig.json",
                              json.dumps(api.lies_preset(preset_id), ensure_ascii=False))
    namen = _schreibe_privat(Path(ordner) / "orte.json",
                             json.dumps({o["id"]: o["name"] for o in orte}, ensure_ascii=False))
    text = _schreibe_privat(Path(ordner) / "telegram.txt", str(eigene[-1].get("text") or ""))
    argv = ["uv", "run", "python3", str(validator), "--kanal", "telegram", "--kontext", "vergleich",
            "--konfig", konfig, "--orte", namen, "--text-datei", text, "--lang", lang]
    code = validator_runner(argv)
    print(f"{'PASS' if code == 0 else 'FAIL'} telegram (Orte, {lang}): Validator Exit {code}")
    return code


def _lauf_innen(*, api, mitschrift_leser, validator_runner, validator, tag, lang, richte_konto_ein,
                eigene_eintraege, angelegt: dict, ordner_ref: list) -> int:
    try:
        uid = api.registriere(f"gregor-test+{tag}@henemm.com")
    except Exception as exc:  # noqa: BLE001
        print(f"Abbruch: Registrierung abgelehnt - {exc}", file=sys.stderr)
        return 2
    print(f"Wegwerf-Nutzer {uid} angelegt")
    try:
        richte_konto_ein(api, ["telegram"], tag=tag, lang=lang)
    except Exception as exc:  # noqa: BLE001
        print(f"Abbruch: Konto nicht einrichtbar - {exc}", file=sys.stderr)
        return 2
    ordner = tempfile.mkdtemp(prefix="gzk-kanal-orte-")
    ordner_ref.append(ordner)
    os.chmod(ordner, 0o700)
    try:
        preset_id, orte = _bereite_vorbedingungen(api, tag, angelegt)
    except Exception as exc:  # noqa: BLE001
        print(f"Abbruch: Orte oder Vergleich-Abo nicht angelegt - {exc}", file=sys.stderr)
        return 2
    return _pruefe(api, preset_id, orte, ordner=ordner, mitschrift_leser=mitschrift_leser,
                   validator_runner=validator_runner, validator=validator, lang=lang,
                   eigene_eintraege=eigene_eintraege)


def fuehre_lauf_orte(*, api, mitschrift_leser, validator_runner, validator, tag: str, lang: str,
                     richte_konto_ein, eigene_eintraege, bestimme_exit) -> int:
    """Ein Lauf des Orte-Telegram-Pfads; Exit 0 bestanden, 1 Befund, 2 Umgebungs-/Aufraeumfehler."""
    codes: list[int] = []
    angelegt: dict = {"orte": [], "preset": []}
    ordner_ref: list = []
    try:
        codes.append(_lauf_innen(
            api=api, mitschrift_leser=mitschrift_leser, validator_runner=validator_runner,
            validator=validator, tag=tag, lang=lang, richte_konto_ein=richte_konto_ein,
            eigene_eintraege=eigene_eintraege, angelegt=angelegt, ordner_ref=ordner_ref))
    finally:
        codes.append(_raeume_auf(api, angelegt, ordner_ref[0] if ordner_ref else None))
    return bestimme_exit(codes)
