#!/usr/bin/env python3
"""
Radar-Alert-Mail-Validator -- Issue #830.

Kanonischer Acceptance-Validator fuer Radar-Alert-Mails. Holt die zuletzt
zugestellte Mail aus dem Test-Postfach, erkennt anhand des Marker-Headers
X-GZ-Mail-Type: radar-alert und prueft sie auf Plausibilitaet.

Vorbild: briefing_mail_validator.py (IMAP-Fetch, Exit 0/1/2, YAML-Log).
Stdlib only -- als isoliertes Modul ladbar (keine relativen Importe).

Einstellungs-Abgleich (#3628, Scheibe S4): optional ``--konfig <json>`` und
``--kontext trip|vergleich``. Das Soll steht als Handtabelle in diesem Modul
(T6, ADR-0127; Wortlaute aus src/i18n/messages/{de,en}/alarm.json
abgeschrieben, kein Import aus src/): Ruhezeit unmittelbar nach dem Praefix,
Trip-Name bzw. Orte des Vergleichs in der Betreff-Klammer. Log-Feld
``einstellung_geprueft``.

Exit codes:
    0 = alle Checks bestanden
    1 = Spec-Verletzung mit konkreter Fehlerliste (auch fremder/fehlender
        Mailtyp: No-Op ist kein Bestehen, #3627)
    2 = technischer Fehler (IMAP nicht erreichbar), Konfiguration unlesbar,
        --konfig ohne --kontext, Soll nicht definierbar (Ruhezeit negativ/kein
        Ganzzahlwert; leer = 120 Minuten, 0 = kein Cooldown-Satz, #3720)
"""
from __future__ import annotations

import email
import imaplib
import json
import os
import re
import sys
from email.header import decode_header, make_header
from email.message import Message
from pathlib import Path

# Issue #1282 AC-4: shared-repo _log-Aufloesung (git-common-dir) -- gleiches
# Muster wie renderer_mail_gate.py fuer hook_utils (sys.path-Erweiterung fuer
# standalone-Aufruf, kein relativer Import noetig).
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _e2e_paths  # noqa: E402
import _validator_log  # noqa: E402  (#1408 F005: kollisionsfreie Log-Ablage)
import _mail_trust  # noqa: E402  (#2961: Absender/DKIM-SPF des eigenen Servers)

# Muster fuer Onset-Zeit (HH:MM, z.B. "14:30")
_TIME_RE = re.compile(r"\b([01]?\d|2[0-3]):[0-5]\d\b")

# Bekannte Intensitaetsstufen aus radar_service.py / format_now_text()
_INTENSITY_LABELS = [
    "Leichter Regen",
    "Maessiger Regen",
    "Mäßiger Regen",
    "Starker Regen",
    "Starker Hagel",
    "Gewitter",
    "Regen",     # Fallback: Teilstring
]

# Segment-Erkennungs-Muster: "Etappe N", "km X-Y", generischer Segment-Label
# oder die Ziel-Form.
#
# Issue #1744 A1 (2026-08-12, an der zugestellten Mail gemessen): seit die
# Alarme EINE Ortssprache sprechen, nennt eine Radar-Alarm-Mail fuer die letzte
# Etappe den Ort als "🏁 Ziel" (`segments.format_segment_reference`). Das traf
# KEINE der vier bisherigen Alternativen — der Waechter beanstandete eine
# korrekte, PO-freigegebene Ausgabe (P-1, Exit 1) und haette damit jede
# Ziel-Segment-Warnung blockiert. Die Ziel-Form kommt additiv dazu; keine der
# vier bestehenden Alternativen wurde entfernt oder gelockert.
#
# Das Flaggen-Symbol ist BEWUSST nicht Teil der Bedingung: geprueft wird das
# Ortswort, nicht seine Dekoration — sonst haengt der Waechter an einem Emoji.
# Dass die Pruefung ihre Zaehne behaelt (Body ganz ohne Ortsbezug faellt
# weiterhin durch), sichert
# tests/tdd/test_radar_alert_validator_location_forms.py.
#
# Issue #2902: Ortsvergleich-Radar-Mails nennen den Ort beim NAMEN statt in
# einer dieser Segment-Formen. P-1 besteht deshalb ALTERNATIV, wenn der Body an
# Ortsposition ("Wo & wann: <Name> · ..." bzw. Zeilenanfang "<Name> · ...")
# einen Namen nennt, der ein ganzes Element oder eine zusammenhaengende
# Elementfolge der Betreff-Klammer ist (siehe `_ortsname_treffer`). Teilstuecke
# innerhalb eines Elements zaehlen nicht -- die Pruefung behaelt ihre Zaehne.
_SEGMENT_RE = re.compile(
    r"(Etappe\s+\d+|km\s+\d+\s*[–\-]\s*\d+|\bseg\b|\bSegment\b|\bZiel\b)",
    re.IGNORECASE,
)


# Issue #2663: dieselben Erwartungen aus dem Katalog (alarm.*) in der Sprache
# des Kopfes X-GZ-Lang. Die Modulkonstanten oben bleiben die deutsche Fassung.
_INTENSITY_KEYS = [
    "alarm.radar.intensitaet.leicht", "alarm.radar.intensitaet.maessig",
    "alarm.radar.intensitaet.stark", "alarm.radar.intensitaet.hagel",
    "alarm.radar.intensitaet.gewitter", "alarm.radar.intensitaet.regen",
]
_LANG_MARKER_KEYS = [*_INTENSITY_KEYS, "alarm.radar.cooldown_praefix",
                     "alarm.segment.etappe", "alarm.segment.ziel"]
_UMLAUTE = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "Ä": "Ae", "Ö": "Oe", "Ü": "Ue", "ß": "ss"})


def _ml():
    """Sprach-Hilfe ``_mail_lang`` (Issue #2663), lazy geladen: das Modul bleibt
    ohne Hilfsmodul importierbar (Log-Tests kopieren nur diese Datei)."""
    import _mail_lang

    return _mail_lang


def _mit_umschrift(texte: list[str]) -> list[str]:
    """Texte plus ASCII-Umschrift ('Mäßiger' -> 'Maessiger', Bestandsform)."""
    return list(dict.fromkeys(t for text in texte for t in (text, text.translate(_UMLAUTE))))


def _lang_patterns(lang: str) -> dict:
    ml = _ml()
    etappe = ml.vorlage("alarm.segment.etappe", lang).split("{n}")[0].strip()
    ziel = ml.erwartet("alarm.segment.ziel", lang)
    return {
        "intensity": _mit_umschrift([ml.erwartet(k, lang) for k in _INTENSITY_KEYS]),
        "segment": re.compile(
            rf"({re.escape(etappe)}\s+\d+|km\s+\d+\s*[–\-]\s*\d+|\bseg\b|\bSegment\b|\b{re.escape(ziel)}\b)",
            re.IGNORECASE,
        ),
        "cooldown": _mit_umschrift([ml.erwartet("alarm.radar.cooldown_praefix", lang)]),
    }


def _part_text(part: Message) -> str:
    """Dekodierter Payload eines Parts (bytes->str, fail-soft)."""
    payload = part.get_payload(decode=True)
    if payload is None:
        return part.get_payload() or ""
    charset = part.get_content_charset() or "utf-8"
    try:
        return payload.decode(charset, errors="replace")
    except (LookupError, TypeError):
        return payload.decode("utf-8", errors="replace")


def _extract_body(msg: Message) -> str:
    """Extrahiert den plain-text Body aus der Mail (alle Parts)."""
    if msg.is_multipart():
        parts = []
        for part in msg.walk():
            if part.get_content_type() == "text/plain":
                parts.append(_part_text(part))
        return "\n".join(parts)
    return _part_text(msg)


def _ortsname_treffer(msg: Message, body: str, lang: str) -> bool:
    """Issue #2902: nennt der Body an Ortsposition einen Ortsnamen aus der
    Betreff-Klammer? Klammer = Text der fuehrenden ``[...]`` (bis ``] ``),
    Elemente = Split an ``, ``. Treffer nur fuer ganze Elemente bzw.
    zusammenhaengende Elementfolgen (z. B. "Bozen, Südtirol")."""
    try:
        betreff = str(make_header(decode_header(msg.get("Subject") or "")))
    except (LookupError, UnicodeDecodeError):
        # Nicht dekodierbarer Betreff (unbekannter Zeichensatz, kaputte
        # Bytes): fail-closed -- kein Ortsname-Treffer, P-1 haengt dann
        # allein an der Segment-Form.
        return False
    ende = betreff.find("] ")
    if not betreff.startswith("[") or ende < 2:
        return False
    elemente = betreff[1:ende].split(", ")
    folgen = {", ".join(elemente[i:j])
              for i in range(len(elemente)) for j in range(i + 1, len(elemente) + 1)}
    wo_wann = _ml().erwartet("alarm.mail.wo_wann", lang) + ": "
    for zeile in body.splitlines():
        kandidat = zeile.strip()
        if kandidat.startswith(wo_wann):
            kandidat = kandidat[len(wo_wann):]
        if " · " in kandidat and kandidat.split(" · ", 1)[0] in folgen:
            return True
    return False


# Issue #3628 (T6): Soll-Handtabelle, abgeschrieben aus alarm.json
# (alarm.radar.cooldown_praefix, alarm.dauer.stunden.*, alarm.dauer.minuten.*).
_SOLL_PRAEFIX = {"de": ("höchstens einmal in", "hoechstens einmal in"),
                 "en": ("at most once in",)}
_SOLL_DAUER = {"de": {"h1": "{n} Stunde", "h": "{n} Stunden", "m1": "{n} Minuten", "m": "{n} Minuten"},
               "en": {"h1": "{n} hour", "h": "{n} hours", "m1": "{n} minute", "m": "{n} minutes"}}
_SOLL_UNDEFINIERT = "Soll nicht definiert (erwartet leer, 0 oder ganze Minuten > 0)"
# #3720: leere Ruhezeit = Standard-Drossel 120 Minuten; 0 = keine Drossel, kein Cooldown-Satz.
_SOLL_STANDARD_MINUTEN = 120
_KLAMMER_RE = re.compile(r"\s*\[([^\]]*)\]")


class SollFehler(ValueError):
    """Einstellung unlesbar oder Soll nicht definierbar: Exit 2."""


def soll_aus_konfig(konfig, kontext: str | None) -> dict:
    """Soll des Abgleichs aus der Einstellung (Trip- bzw. Vergleichs-JSON)."""
    if not kontext:
        raise SollFehler("--konfig verlangt --kontext trip|vergleich")
    if not isinstance(konfig, dict):
        raise SollFehler("--konfig: kein JSON-Objekt")
    minuten = konfig.get("alert_cooldown_minutes")
    if minuten is None or minuten == "":
        minuten = _SOLL_STANDARD_MINUTEN
    if isinstance(minuten, bool) or not isinstance(minuten, int) or minuten < 0:
        raise SollFehler(f"Ruhezeit alert_cooldown_minutes={minuten!r}: {_SOLL_UNDEFINIERT}")
    soll = {"kontext": kontext, "minuten": minuten}
    if kontext == "trip":
        if not konfig.get("name"):
            raise SollFehler("--konfig ohne Trip-Namen (name)")
        soll["name"] = konfig["name"]
    else:
        orte = [o.get("name") for o in konfig.get("locations") or [] if isinstance(o, dict)]
        if not orte or not all(orte):
            raise SollFehler("--konfig ohne Orte (locations[].name)")
        soll["orte"] = orte
    return soll


def soll_dauer(minuten: int, lang: str) -> str:
    """Ruhezeit-Wortlaut: volle Stunden mit Singular/Plural, sonst Minuten."""
    if minuten % 60 == 0:
        n = minuten // 60
        art = "h1" if n == 1 else "h"
    else:
        n = minuten
        art = "m1" if n == 1 else "m"
    return _SOLL_DAUER[lang][art].format(n=n)


def _dauer_fehler(body: str, minuten: int, lang: str) -> list[str]:
    """Jede Fundstelle des Praefixes muss unmittelbar die Soll-Dauer tragen.

    Ruhezeit 0 (#3720): keine Drossel, daher ist jeder Cooldown-Satz ein Fehler."""
    if minuten == 0:
        ist0 = [m.group(0).strip() for p in _SOLL_PRAEFIX[lang]
                for m in re.finditer(rf"{re.escape(p)}[^.\n]*", body)]
        return [f"Ruhezeit 0 (keine Drossel): Soll kein Cooldown-Satz, Ist '{wert}'"
                for wert in ist0]
    soll = soll_dauer(minuten, lang)
    ist = [m.group(2).strip() for p in _SOLL_PRAEFIX[lang]
           for m in re.finditer(rf"({re.escape(p)}) ([^.\n]*)", body)]
    if not ist:
        return [f"Ruhezeit: Soll '{soll}' unmittelbar nach '{_SOLL_PRAEFIX[lang][0]}', "
                "Ist: Praefix fehlt im Body"]
    return [f"Ruhezeit: Soll '{soll}' unmittelbar nach '{_SOLL_PRAEFIX[lang][0]}', Ist '{wert}'"
            for wert in ist if wert != soll]


def _ort_im_body(ort: str, body: str, lang: str) -> bool:
    """Ort an Ortsposition ('Wo & wann: <Ort> · ...' bzw. '<Ort> · ...')."""
    wo_wann = _ml().erwartet("alarm.mail.wo_wann", lang) + ": "
    for zeile in body.splitlines():
        kandidat = zeile.strip()
        if kandidat.startswith(wo_wann):
            kandidat = kandidat[len(wo_wann):]
        if " · " in kandidat and kandidat.split(" · ", 1)[0] == ort:
            return True
    return False


def _soll_fehler(msg: Message, body: str, lang: str, soll: dict) -> list[str]:
    """Abgleich gegen die Einstellung (#3628): Ruhezeit, Trip-Name bzw. Orte."""
    fehler = _dauer_fehler(body, soll["minuten"], lang)
    treffer = _KLAMMER_RE.match(_e2e_paths.betreff_text(msg))
    klammer = treffer.group(1).strip() if treffer else None
    if soll["kontext"] == "trip":
        if klammer != soll["name"]:
            fehler.append(f"Betreff-Klammer: Soll-Trip-Name '{soll['name']}', Ist '{klammer}'")
        return fehler
    if not klammer:
        return fehler + [f"Betreff-Klammer fehlt (Soll: Orte aus {soll['orte']})"]
    for ort in klammer.split(", "):
        if ort not in soll["orte"]:
            fehler.append(f"Betreff-Klammer: Ort '{ort}' gehört nicht zum Vergleich "
                          f"(Soll-Orte {soll['orte']})")
        elif not _ort_im_body(ort, body, lang):
            fehler.append(f"Ort '{ort}' aus der Betreff-Klammer steht nicht an Ortsposition im Body")
    return fehler


def validate_message(msg: Message, warnungen: list | None = None,
                     soll: dict | None = None) -> tuple[bool, list[str]]:
    """Faellt das Urteil ueber ein geparstes email.message.Message-Objekt.

    Returnt (ok, errors):
    - Fremder/fehlender Mail-Typ: (False, [Meldung]) -- No-Op ist kein
      Bestehen (#3627, Grundsatz #1282).
    - Alle Checks bestanden: (True, []).
    - Mind. ein Check schlaegt fehl: (False, [Fehlerliste]).
    ``soll`` (#3628, aus ``soll_aus_konfig``): zusaetzlicher Einstellungs-Abgleich.
    """
    mail_type = msg.get("X-GZ-Mail-Type")

    if mail_type != "radar-alert":
        return False, [
            f"Keine radar-alert-Mail geprueft (X-GZ-Mail-Type={mail_type!r}) "
            "-- No-Op ist kein Bestehen"
        ]

    # Issue #2663: Erwartungen in der Sprache des Kopfes X-GZ-Lang.
    try:
        lang, hinweise = _ml().mail_lang(msg)
    except ValueError as exc:
        return False, [f"SPRACHE: {exc}"]
    if warnungen is not None:
        warnungen.extend(hinweise)
    w = _lang_patterns(lang)

    body = _extract_body(msg)
    errors: list[str] = []
    widerspruch = _ml().widerspruch(body, lang, _LANG_MARKER_KEYS)
    if widerspruch:
        errors.append(widerspruch)

    # P-1: Segment-Label ODER Ortsname aus der Betreff-Klammer (#2902)
    if not w["segment"].search(body) and not _ortsname_treffer(msg, body, lang):
        errors.append(
            "P-1: Kein Segment-Label gefunden (erwartet 'Etappe N', 'km X-Y' o.ae.) "
            "und kein Ortsname aus der Betreff-Klammer an Ortsposition "
            "('Wo & wann: <Ortsname> · ...' bzw. '<Ortsname> · ...') "
            f"im Body. Body-Ausschnitt: {body[:120]!r}"
        )

    # P-2: Onset-Zeit im Format HH:MM vorhanden
    times = _TIME_RE.findall(body)
    if not times:
        errors.append(
            "P-2: Keine Onset-Zeit im Format HH:MM gefunden. "
            "Kein 'None' oder UTC-Rohwert erlaubt."
        )

    # P-3: Intensitaetsstufe erkennbar
    body_lower = body.lower()
    found_intensity = any(label.lower() in body_lower for label in w["intensity"])
    if not found_intensity:
        errors.append(
            "P-3: Keine Intensitaetsstufe erkannt. "
            "Erwartet: eines von Leichter/Maessiger/Starker Regen, Starker Hagel, Gewitter."
        )

    # P-4: Cooldown-Hinweis vorhanden (entfaellt bei Soll-Ruhezeit 0, #3720)
    ruhezeit_null = soll is not None and soll.get("minuten") == 0
    if not ruhezeit_null and not any(hinweis in body for hinweis in w["cooldown"]):
        errors.append(
            "P-4: Cooldown-Hinweis ('hoechstens einmal in') fehlt im Body."
        )

    if soll is not None:  # #3628: Einstellungs-Abgleich
        errors.extend(f"SOLL: {f}" for f in _soll_fehler(msg, body, lang, soll))

    return len(errors) == 0, errors


def _write_validation_log(success: bool, errors: list, warnings: list | None = None,
                         einstellung: bool = False) -> None:
    """Strukturiertes Validator-Log YAML (fail-soft).

    Issue #1282 AC-4: log_dir liegt im shared-repo (git-common-dir via
    _e2e_paths.shared_repo_dir), Fail-soft-Fallback auf die alte __file__-
    relative Berechnung (z.B. ausserhalb eines Git-Repos).
    """
    try:
        from datetime import datetime
        import tempfile

        hooks_dir = Path(__file__).resolve().parent
        fallback_log_dir = hooks_dir.parent / "workflows" / "_log"
        try:
            shared = _e2e_paths.shared_repo_dir(cwd=hooks_dir)
        except Exception:
            shared = None
        log_dir = _validator_log.log_dir_override() or ((shared / ".claude" / "workflows" / "_log") if shared else fallback_log_dir)
        log_dir.mkdir(parents=True, exist_ok=True)
        workflow_id = os.environ.get("OPENSPEC_ACTIVE_WORKFLOW", "unknown")

        lines = [
            f"validator: radar_alert_mail_validator",
            f"validated_at: '{datetime.utcnow().isoformat()}'",
            f"workflow_id: '{workflow_id}'",
            f"passed: {str(success).lower()}",
            f"error_count: {len(errors)}",
            "errors:",
        ]
        for err in errors:
            safe = err.replace("'", "''")
            lines.append(f"  - '{safe}'")
        # Issue #2663: Warnungen (z. B. fehlender Kopf X-GZ-Lang), auch leer.
        lines.append("warnings:" if warnings else "warnings: []")
        for hinweis in warnings or []:
            safe = hinweis.replace("'", "''")
            lines.append(f"  - '{safe}'")
        # #3628: nur ein Lauf mit Einstellungs-Abgleich zaehlt fuer das Renderer-Gate.
        lines.append(f"einstellung_geprueft: {str(bool(einstellung)).lower()}")

        fd, tmp = tempfile.mkstemp(dir=str(log_dir), suffix=".tmp")
        with os.fdopen(fd, "w") as f:
            f.write("\n".join(lines) + "\n")
        # #1408 F005: Mikrosekunden + exklusive Ablage, Zaehler im Praefix --
        # zwei Laeufe in derselben Sekunde duerfen einander weder
        # ueberschreiben noch aus dem Suchmuster des Gates fallen.
        _validator_log.place_exclusively(tmp, log_dir, workflow_id, "radar_alert_validation")
    except Exception:
        pass  # fail-soft


def _message_matches(headers, lang: str = "de", to_contains: str | None = None,
                     subject_contains: str | None = None) -> bool:
    """Praedikat der Mail-Auswahl: Typ radar-alert, Sprache, Empfaenger, Betreff (#2681, #2813)."""
    return (headers.get("X-GZ-Mail-Type") == "radar-alert"
            and _e2e_paths.mail_waehlbar(headers, lang, to_contains)
            and _e2e_paths.betreff_enthaelt(headers, subject_contains))


def fetch_latest_message(max_scan: int = 50, lang: str = "de",
                         to_contains: str | None = None, imap=None,
                         subject_contains: str | None = None,
                         vertrauen=None, max_age_minutes: float | None = None,
                         ignore_mail_age_reason: str | None = None) -> Message:
    """Holt die neueste passende radar-alert-Mail aus dem Test-Postfach.

    ``imap``: fertige, angemeldete Verbindung (Test-Seam, #2681). #2961: nur
    Mails des Dienst-Absenders (``_mail_trust``); mit eigener Verbindung kommt
    ``vertrauen`` aus der Konfiguration. #2035: der Treffer muss frisch sein
    (``_mail_trust.alter_erzwingen``, INTERNALDATE)."""
    _e2e_paths.betreff_fragment_pruefen(subject_contains)
    _mail_trust.alter_pruefen_argumente(max_age_minutes, ignore_mail_age_reason)
    own_connection = imap is None
    if own_connection:
        imap = _open_test_imap()
        if vertrauen is None:
            vertrauen = _mail_trust.aus_konfiguration()
    verworfen: list = []
    try:
        imap.select("INBOX")
        _, data = imap.search(None, "ALL")
        all_ids = data[0].split()
        if not all_ids:
            raise ValueError("Keine E-Mails gefunden")

        for mid in reversed(all_ids[-max_scan:]):
            _, hdr_data = imap.fetch(mid, _mail_trust.ALTER_FETCH)
            headers = email.message_from_bytes(hdr_data[0][1])
            if _message_matches(headers, lang, to_contains, subject_contains):
                grund = _mail_trust.fehler(headers, vertrauen) if vertrauen else None
                if grund:
                    verworfen.append(grund)
                    continue
                _mail_trust.alter_erzwingen(
                    hdr_data, _e2e_paths.betreff_text(headers),
                    max_age_minutes, ignore_mail_age_reason)
                _, msg_data = imap.fetch(mid, "(RFC822)")
                return email.message_from_bytes(msg_data[0][1])

        raise ValueError(
            f"Keine passende radar-alert-Mail gefunden (lang={lang!r}, "
            f"to_contains={to_contains!r}, subject_contains={subject_contains!r}, "
            f"scan={max_scan} Mails)"
            + _mail_trust.hinweis(verworfen)
        )
    finally:
        if own_connection:
            try:
                imap.close()
                imap.logout()
            except Exception:
                pass


def _open_test_imap():
    """Angemeldete Verbindung zum Test-Postfach (GZ_TEST_IMAP_* zuerst, #972)."""
    src_dir = Path(__file__).resolve().parents[2] / "src"
    if str(src_dir) not in sys.path:
        sys.path.insert(0, str(src_dir))
    from app.config import Settings

    settings = Settings()
    imap_host = settings.imap_host or settings.smtp_host
    imap_user = settings.test_imap_user or settings.imap_user or settings.smtp_user
    imap_pass = settings.test_imap_pass or settings.imap_pass or settings.smtp_pass
    if not imap_user or not imap_pass:
        raise ValueError("IMAP nicht konfiguriert (GZ_TEST_IMAP_USER/GZ_IMAP_USER)")

    imap = imaplib.IMAP4_SSL(imap_host, settings.imap_port)
    imap.login(imap_user, imap_pass)
    return imap


def _soll_laden(args) -> dict | None:
    """Soll aus ``--konfig`` (#3628); ohne ``--konfig`` None (auch mit ``--kontext``:
    reine Strukturpruefung, Log ``einstellung_geprueft: false``). Fehler: SollFehler."""
    if args.konfig is None:
        return None
    try:
        konfig = json.loads(Path(args.konfig).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SollFehler(f"--konfig {args.konfig} unlesbar: {exc}") from exc
    return soll_aus_konfig(konfig, args.kontext)


def _pruefen(args, soll, warnungen: list) -> tuple[bool, list[str]]:
    if args.eml:  # #2663: Mail aus Datei statt IMAP
        msg = email.message_from_bytes(Path(args.eml).read_bytes())
    else:
        msg = fetch_latest_message(lang=args.lang or "de", to_contains=args.to_contains,
                                   subject_contains=args.subject_contains,
                                   max_age_minutes=args.max_age_minutes,
                                   ignore_mail_age_reason=args.ignore_mail_age)
    success, errors = validate_message(msg, warnungen=warnungen, soll=soll)
    if args.eml:  # #2681/#2816: Sprache, Empfaenger, Betreff gelten auch fuer die Datei
        auswahl = _e2e_paths.eml_auswahl_fehler(msg, args.lang, args.to_contains,
                                               args.subject_contains)
        success, errors = success and not auswahl, auswahl + errors
    return success, errors


def _argumente():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--eml", metavar="PFAD", default=None,
                        help="Mail aus dieser .eml-Datei pruefen statt per IMAP (#2663)")
    _e2e_paths.sprach_argumente(parser)
    _mail_trust.alter_argumente(parser)
    parser.add_argument("--subject-contains", default=None,
                        help="nur Mails, deren dekodierter Betreff diesen Text enthaelt (#2813)")
    parser.add_argument("--konfig", default=None,
                        help="Trip- bzw. Vergleichs-JSON: Einstellungs-Abgleich (#3628)")
    parser.add_argument("--kontext", choices=("trip", "vergleich"), default=None,
                        help="Pflicht mit --konfig: Trip oder Orts-Vergleich (#3628)")
    return parser.parse_args()


def main() -> None:
    args = _argumente()

    print("=" * 70)
    print("RADAR-ALERT-MAIL-VALIDATOR -- #830")
    print("=" * 70)
    print()

    warnungen: list = []
    try:
        soll = _soll_laden(args)
    except SollFehler as exc:
        print(f"  UNGUELTIGE EINSTELLUNG: {exc}")
        _write_validation_log(success=False, errors=[str(exc)])
        sys.exit(2)
    try:
        success, errors = _pruefen(args, soll, warnungen)
    except Exception as exc:
        print(f"  TECHNISCHER FEHLER: Mail konnte nicht geladen werden: {exc}")
        _write_validation_log(success=False, errors=[str(exc)], warnings=warnungen)
        sys.exit(2)

    for hinweis in warnungen:
        print(f"WARNUNG: {hinweis}", file=sys.stderr)
    if soll is None:
        print("HINWEIS: Einstellungs-Abgleich nicht geprüft (ohne --konfig zählt der "
              "Lauf nicht als Nachweis für das Renderer-Gate, #3628).", file=sys.stderr)
    _write_validation_log(success=success, errors=errors, warnings=warnungen,
                          einstellung=soll is not None)

    if success:
        for note in errors:
            print(f"  i {note}")
        print("OK Radar-Alert-Mail-Checks bestanden.")
        sys.exit(0)

    print("SPEC-VERLETZUNGEN GEFUNDEN:")
    print()
    for err in errors:
        print(f"  - {err}", file=sys.stderr)
    print()
    sys.exit(1)


if __name__ == "__main__":
    main()
