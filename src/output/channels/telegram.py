"""Telegram output channel via Bot API."""
import html
import logging
import re
import threading
import time
from pathlib import Path

import httpx

from app.config import Settings
from app.origin_guard import running_origin
from output.channels.base import ChannelBlockedError, OutputConfigError, OutputError
from output.channels.recipient import (
    RecipientPurpose,
    TelegramRecipient,
    _current_inbound_sender,
    normalize_chat_id,
)
from output.channels.seven_io_base import mask_number
from output.channels.staging_mitschrift import schreibe_mitschrift

logger = logging.getLogger(__name__)

TELEGRAM_API_BASE = "https://api.telegram.org"
MAX_MESSAGE_LENGTH = 4096

# Issue #1370: Fallback-Wartezeit, wenn eine 429-Antwort keinen lesbaren
# `parameters.retry_after` mitliefert. Wird ebenfalls gedeckelt.
DEFAULT_RETRY_AFTER_SECONDS = 1.0
# Fix #1448 S3: harte Wall-Clock-Obergrenze fuer _reserve_send_slot() --
# analog FETCH_DEADLINE_SECONDS (dwd.py:69): im Normalfall wartet die Bremse
# GAR NICHT (unter telegram_rate_limit_max_per_window Nachrichten wird
# sofort gesendet). 30s treffen nur den echten Stau und bleiben deutlich
# unter dem 90s-Alarm-Lauf-Budget (ALERT_RUN_DEADLINE_SECONDS,
# trip_alert.py:40, #1447 S1).
SEND_SLOT_MAX_WAIT_SECONDS = 30.0
# Kleinste Schlafdauer im Warteschleifen-Durchlauf — verhindert Busy-Waiting,
# ohne den Normalfall (kein Warten) zu beruehren.
_MIN_SLEEP_SECONDS = 0.005
# Buchungsschluessel fuer Schreibzugriffe ohne Chat-Bezug (setMyCommands,
# getMyCommands, answerCallbackQuery).
_NO_CHAT_KEY = "_bot"

# Telegram-Bot-API erlaubt in parse_mode=HTML eine begrenzte Menge an Tags.
# Wir tracken nur Paare von öffnenden/schließenden Tags; self-closing Tags werden
# ignoriert, weil sie keine Balance benötigen.
_HTML_TAG_RE = re.compile(r"<(/?)([a-zA-Z][a-zA-Z0-9_]*)[^>]*>")

# Issue #1412 S4a (AC-6): bedingungslose Formpruefung der Chat-ID.
_CHAT_ID_RE = re.compile(r"-?\d{1,20}", re.ASCII)  # nur ASCII-Ziffern


def _truncate_html(message: str, max_len: int) -> str:
    """Kürze message auf max_len Zeichen, ohne HTML-Tags mittig abzuschneiden.

    Offene Tags am Ende werden automatisch geschlossen. Plaintext wird wie bisher
    hart gekürzt.
    """
    if len(message) <= max_len:
        return message

    open_tags: list[str] = []
    result_parts: list[str] = []
    pos = 0

    for match in _HTML_TAG_RE.finditer(message):
        # Text vor dem Tag
        text = message[pos:match.start()]
        pos = match.end()

        # So viel Text wie möglich unter Berücksichtigung der noch zu schließenden Tags
        closing_overhead = sum(len(f"</{tag}>") for tag in open_tags)
        available = max_len - sum(len(p) for p in result_parts) - closing_overhead
        if available > 0:
            result_parts.append(text[:available])

        if sum(len(p) for p in result_parts) + closing_overhead >= max_len:
            break

        slash, tag = match.group(1), match.group(2)
        tag_key = tag.lower()
        current_len = sum(len(p) for p in result_parts)

        if slash:
            # Schließendes Tag: IMMER den kanonischen </tag> emittieren statt des
            # rohen Match-Texts (Adversary-Finding F001) — dessen Länge ist die,
            # mit der closing_overhead reserviert wurde, egal wie viel Rauschen
            # (Whitespace/Attribute) im echten Tag steckt. Tag-Namen werden beim
            # Vergleichen/Poppen case-insensitiv normalisiert (Finding F002),
            # damit z.B. </B> das offene <b> schließt statt eine Waise zu bilden.
            if open_tags and open_tags[-1].lower() == tag_key:
                closing_tag = f"</{open_tags[-1]}>"
                open_tags.pop()
                result_parts.append(closing_tag)
        else:
            # Öffnendes Tag: nur anhängen, wenn danach noch Platz für das Tag
            # SELBST plus alle (inkl. dieses neuen) noch offenen Schließ-Tags bleibt.
            # Sonst Tag nicht öffnen und Schleife sauber beenden (Issue #976).
            new_closing_overhead = closing_overhead + len(f"</{tag}>")
            if current_len + len(match.group(0)) + new_closing_overhead > max_len:
                break
            result_parts.append(match.group(0))
            open_tags.append(tag)

        if sum(len(p) for p in result_parts) + sum(len(f"</{t}>") for t in open_tags) >= max_len:
            break

    else:
        # Kein weiteres Tag mehr: Resttext ggf. anhängen.
        closing_overhead = sum(len(f"</{tag}>") for tag in open_tags)
        available = max_len - sum(len(p) for p in result_parts) - closing_overhead
        if available > 0:
            result_parts.append(message[pos:pos + available])

    # Offene Tags in umgekehrter Reihenfolge schließen.
    for tag in reversed(open_tags):
        result_parts.append(f"</{tag}>")

    return "".join(result_parts)

# Issue #2417 (B3, "BOT_COMMANDS — Merge, nicht Ersatz"): die urspruenglich
# 8 handgepflegten Eintraege bleiben unveraendert, dazu kommen die restlichen
# 9 Woerter aus ``services.trip_command_processor._COMMAND_SPECS`` (heute,
# morgen, hilfe stehen dort bereits oben). BEWUSST ein ausgeschriebenes
# Listen-Literal statt einer Ableitung zur Laufzeit (Funktionsaufruf/Import):
# `.claude/hooks/prod_selftest.py::_load_bot_commands()` liest BOT_COMMANDS
# dependency-frei per `ast.literal_eval` direkt aus dieser Quelldatei (kein
# Import der output-Pakete, kein pydantic noetig) — nur ein einziges,
# literales `BOT_COMMANDS = [...]` ist dafuer auswertbar. Beschreibungen =
# Kopie aus `_COMMAND_SPECS`, statisch wegen `prod_selftest.py`
# (ast.literal_eval); Drift bewacht `test_befehlsangebot_vollstaendig.py`.
# i18n (#2751): das Menue ist botweit und bleibt deutsch mit den englischen
# Zusatzbefehlen (Spec P7 #2669, Known Limitations); Zeilen mit Umlaut tragen
# deshalb `# i18n-fest`. Eine Sprachwahl je Chat braeuchte eine eigene Spec.
BOT_COMMANDS = [
    {"command": "glance", "description": "🌤️ Wetter-Überblick (heute & morgen)"},  # i18n-fest: Bot-Menue (P7 #2669)
    {"command": "heute", "description": "📅 Nur heute"},
    {"command": "morgen", "description": "📅 Nur morgen"},
    {"command": "now", "description": "🌂 Nowcast — Regen/Gewitter in den nächsten 2h"},  # i18n-fest: Bot-Menue (P7 #2669)
    {"command": "heute_gewitter", "description": "⛈️ Gewitter-Fokus heute"},
    {"command": "timeline_heute", "description": "🕐 Timeline heute"},
    {"command": "timeline_morgen", "description": "🕐 Timeline morgen"},
    {"command": "hilfe", "description": "ℹ️ Verfügbare Befehle"},  # i18n-fest: Bot-Menue (P7 #2669)
    {"command": "jetzt", "description": "Nowcast Regen/Gewitter nächste ~2h (auch NOW)"},  # i18n-fest: Bot-Menue (P7 #2669)
    {"command": "gewitter", "description": "Gewittergefahr heutige Etappe"},
    {"command": "strecke", "description": "Regen-Ereignisflächen entlang der Reststrecke"},  # i18n-fest: Bot-Menue (P7 #2669)
    {"command": "ruhetag", "description": "Etappen um N Tage verschieben (Standard: 1)"},
    {"command": "status", "description": "Heute und kommende Etappen"},
    {"command": "pause", "description": "Briefings für Dauer unterbrechen"},  # i18n-fest: Bot-Menue (P7 #2669)
    {"command": "skip", "description": "Nächstes Briefing überspringen"},  # i18n-fest: Bot-Menue (P7 #2669)
    {"command": "stop", "description": "Briefings dauerhaft deaktivieren (auch ABBRUCH)"},
    {"command": "weiter", "description": "Briefings reaktivieren"},
    # #2417 Kurzform englisch AC-20: KUERZEL + englische Slash-Befehle
    # (gleich geschriebene now/status/pause/skip/stop stehen oben schon).
    {"command": "kuerzel", "description": "Kürzel-Bedeutungen anzeigen (auch CODES)"},  # i18n-fest: Bot-Menue (P7 #2669)
    {"command": "today", "description": "today's stage weather"},
    {"command": "tomorrow", "description": "tomorrow's stage weather"},
    {"command": "storms", "description": "storm risk today"},
    {"command": "route", "description": "rain areas ahead"},
    {"command": "restday", "description": "shift stages n days"},
    {"command": "resume", "description": "restart briefings"},
    {"command": "help", "description": "command list"},
    {"command": "codes", "description": "code meanings"},
    # #2420: STARTDATUM/REPORT (Beschreibung = Kopie aus _COMMAND_SPECS).
    {"command": "startdatum", "description": "Startdatum des Trips setzen, alle Etappen verschieben"},
    {"command": "startdate", "description": "move start"},
    {"command": "report", "description": "Briefing jetzt senden (Standard: morning)"},
]


def _api_ok(response: httpx.Response) -> bool:
    """True wenn die Bot-API-Antwort ein ok:true-JSON ist (HTTP 200 garantiert kein Erfolg)."""
    try:
        return bool(response.json().get("ok"))
    except ValueError:
        return False


class TelegramOutput:
    """Sends messages via the Telegram Bot API.

    Implements the OutputChannel protocol: send(subject, body).
    Uses fire-and-forget semantics — one attempt with a 10s timeout.
    On failure, logs the error; the next scheduled run is the implicit retry.
    """

    # Issue #1007 (Observability, "Kein Job ohne Observability"): der
    # Scheduler-Versand (send_on_demand_report → Briefing-Bubbles) läuft ohne
    # Reader-Instanz ab und ist sonst von außen nicht beobachtbar/aufräumbar.
    # Klassen-Register über alle Instanzen, gedeckelt auf die letzten 50 IDs.
    recent_message_ids: list[int] = []
    _RECENT_MESSAGE_IDS_MAX = 50

    # Issue #1370 (Sende-Drossel): Zeitstempel der letzten Schreibzugriffe je
    # chat_id, gleitendes Fenster. BEWUSST auf Klassenebene (prozessweit) —
    # notification_service.py:344 baut fuer JEDE Bubble eine frische
    # TelegramOutput-Instanz; ein Instanz-Attribut waere wirkungslos.
    _rate_limit_lock = threading.Lock()
    _rate_limit_stamps: dict[str, list[float]] = {}

    #: Issue #2961: False = bei voller Drossel sofort aufgeben statt warten
    #: (Antworten an unbekannte Chats duerfen den Worker nicht blockieren).
    wait_for_slot: bool = True

    def __init__(
        self, settings: Settings | None = None, *, recipient: TelegramRecipient | None = None,
    ) -> None:
        self._settings = settings if settings else Settings()
        self._recipient = recipient
        self._timeout = 10
        self.sent_message_ids: list[int] = []

    @property
    def name(self) -> str:
        return "telegram"

    def _guard_code_origin(self, chat_id):
        """Herkunftssperre (Issue #1476): haengt NICHT an is_test_mode/env,
        sondern am Ort, von dem dieser Code laeuft (`running_origin()` --
        `Path(__file__).resolve()`, von einem aufrufenden Skript nicht
        abschaltbar). Faengt genau den Fall, den die drei bestehenden
        Waechter (unten) NICHT abdecken: ein Skript, das `Settings()`
        normal laedt (is_test_mode=False, env='production'), aus einem
        Arbeitsordner/Worktree heraus.

        Bei Herkunft='test': ist eine Test-Chat-ID konfiguriert, wird
        DARAUF umgeschaltet (mit Protokollzeile) -- fehlt sie, harter
        Abbruch. Herkunft='production'/'staging' bleibt unangetastet (der
        Produktivbetrieb und Staging laufen unveraendert weiter).

        Gibt die tatsaechlich zu verwendende chat_id zurueck.
        """
        if running_origin(Path(__file__)) != "test":
            return chat_id
        test_chat_id = self._settings.telegram_test_chat_id
        if not test_chat_id:
            raise OutputConfigError(
                "telegram",
                "Herkunftssperre (Issue #1476): Code laeuft aus einem "  # i18n-log
                "Testlauf-Verzeichnis (nicht Prod-/Staging-Checkout), aber "
                "keine Test-Chat-ID konfiguriert (GZ_TELEGRAM_TEST_CHAT_ID) "
                f"-- Versand an chat_id={chat_id!r} abgebrochen.",
            )
        if str(chat_id) != str(test_chat_id):
            logger.warning(
                "Herkunftssperre (Issue #1476): Testlauf-Herkunft erkannt "
                "-- Ziel-Chat von %r auf Test-Chat-ID %r umgeschaltet.",
                mask_number(chat_id), test_chat_id,
            )
        return test_chat_id

    def _guard_test_mode_chat_id(self, chat_id) -> None:
        """Bedingungsloser Guard (Issue #1288, Vorbild email.py #1219): im
        Test-Modus (is_test_mode=True — gesetzt durch for_testing()/
        with_user_profile() bei Staging ODER is_test_user_id()) ist
        AUSSCHLIESSLICH die konfigurierte Test-Chat-ID erlaubt. Faengt genau
        die Fallback-Luecke aus config.py:225,237 ab: fehlt
        telegram_test_chat_id, bleibt telegram_chat_id sonst unveraendert
        die Prod-ID. Seit #1412 S4a wird der urspruengliche Ziel-Chat des
        Empfaengers geprueft, nicht mehr settings.telegram_chat_id.
        """
        if not self._settings.is_test_mode:
            return
        test_chat_id = self._settings.telegram_test_chat_id
        if not test_chat_id or str(chat_id) != str(test_chat_id):
            raise OutputConfigError(
                "telegram",
                f"Test-Modus aktiv, aber chat_id={chat_id!r} ist nicht die "  # i18n-log
                "konfigurierte Test-Chat-ID (GZ_TELEGRAM_TEST_CHAT_ID) — "
                "Versand blockiert (Issue #1288).",
            )

    def _guard_test_mode_bot_token(self) -> None:
        """Fail-closed Token-Guard (Issue #1363, Vorbild sms.py
        _guard_test_mode_sandbox_key #1336): im Test-Modus ist AUSSCHLIESSLICH
        der konfigurierte Test-Bot-Token erlaubt. Faengt die Fallback-Luecke
        aus config.py::for_testing() ab: fehlt telegram_test_bot_token, bleibt
        telegram_bot_token sonst unveraendert der Prod-Token.
        """
        if not self._settings.is_test_mode:
            return
        test_token = self._settings.telegram_test_bot_token
        active = self._settings.telegram_bot_token
        if not test_token or active != test_token:
            raise OutputConfigError(
                "telegram",
                "Test-Modus aktiv, aber es ist nicht der Test-Bot-Token "  # i18n-log
                "(GZ_TELEGRAM_TEST_BOT_TOKEN) — Versand blockiert (Issue #1363).",
            )

    def _guard_test_mode_target_chat(self, chat_id) -> None:
        """Argument-basierter Chat-Guard (Issue #1363): prueft die
        UEBERGEBENE chat_id, nicht settings.telegram_chat_id (das deckt
        bereits _guard_test_mode_chat_id, #1288). Faengt die drei
        argument-basierten schreibenden Methoden ab, die der bestehende Guard
        nicht erfasst.
        """
        if not self._settings.is_test_mode:
            return
        test_chat_id = self._settings.telegram_test_chat_id
        if not test_chat_id or str(chat_id) != str(test_chat_id):
            raise OutputConfigError(
                "telegram",
                f"Test-Modus aktiv, aber chat_id={chat_id!r} ist nicht die "  # i18n-log
                "konfigurierte Test-Chat-ID (GZ_TELEGRAM_TEST_CHAT_ID) — "
                "Versand blockiert (Issue #1363).",
            )

    def _check_recipient(self, chat_id) -> None:
        """Empfaengervertrag (Issue #1412 S4a), VOR jedem Umschreiben: Form
        (bedingungslos) -> Empfaenger vorhanden -> Herkunft je Zweck. Blockt
        mit ``ChannelBlockedError``; die Meldung nennt nie die Chat-ID."""
        def _block(reason_code: str, text: str):
            logger.warning("Telegram-Versand blockiert (%s): %s", reason_code, text)
            return ChannelBlockedError(self.name, text, reason_code=reason_code)

        chat = normalize_chat_id(chat_id)
        if not _CHAT_ID_RE.fullmatch(chat):
            raise _block("telegram_invalid_chat_id", "Chat-ID ist nicht numerisch.")  # i18n-log
        recipient = self._recipient
        if recipient is None:
            raise _block("telegram_no_recipient", "kein belegter Empfaenger uebergeben.")
        if recipient.chat_id != chat:
            raise _block("telegram_recipient_mismatch", "Ziel-Chat weicht vom Empfaenger ab.")
        if recipient.purpose == RecipientPurpose.inbound_reply:
            if normalize_chat_id(_current_inbound_sender.get()) != chat:
                raise _block(
                    "telegram_not_inbound_sender",
                    "Antwort-Ziel ist nicht der Absender des laufenden Updates.",  # i18n-log
                )
        elif recipient.purpose != RecipientPurpose.user_profile:
            raise _block("telegram_unknown_purpose", "unbekannter Empfaenger-Zweck.")

    def _reserve_send_slot(self, chat_key: str) -> None:
        """Drossel-Bremse (Issue #1370): haelt die Schreibzugriffe je Chat unter
        der Telegram-Grenze (~20/Minute). Gleitendes Fenster — liegen weniger
        als ``telegram_rate_limit_max_per_window`` Zeitstempel im Fenster, wird
        SOFORT gesendet (kein Warten im Normalfall). Sonst wird gewartet, bis
        der aelteste Eintrag aus dem Fenster faellt.

        Thread-Sicherheit: der Lock schuetzt ausschliesslich die Buchfuehrung;
        geschlafen wird ausserhalb der kritischen Sektion, danach wird erneut
        geprueft. Sonst blockierte ein wartender Chat alle anderen.

        Fix #1448 S3: harte Wall-Clock-Obergrenze ``SEND_SLOT_MAX_WAIT_SECONDS``
        — ohne sie koennte die Schleife bei anhaltendem Stau unbegrenzt weiter
        schlafen. Jede geplante Schlafdauer wird auf die verbleibende Zeit bis
        zur Frist gedeckelt, damit der Deadline-Check vor dem NAECHSTEN
        ``time.sleep`` tatsaechlich greift, statt von einem einzelnen, zu
        langen Schlaf ueberrannt zu werden.

        Raises:
            OutputError: wenn die Frist ueberschritten wird, BEVOR ein Slot
                frei wurde — die betroffene Nachricht wird nicht gesendet.
        """
        max_per_window = int(getattr(self._settings, "telegram_rate_limit_max_per_window", 18))
        window = float(getattr(self._settings, "telegram_rate_limit_window_seconds", 60))
        if max_per_window <= 0 or window <= 0:
            return

        start = time.monotonic()
        deadline_at = start + SEND_SLOT_MAX_WAIT_SECONDS

        while True:
            with TelegramOutput._rate_limit_lock:
                now = time.monotonic()
                book = TelegramOutput._rate_limit_stamps
                # Aufraeumen und Pruefen bleiben in EINER kritischen Sektion.
                # Aufgeraeumt wird die GANZE Buchfuehrung, nicht nur der eigene
                # Chat: sonst bliebe je jemals bedientem Chat ein Eintrag
                # zurueck und das Dict waechst ueber die Prozesslaufzeit
                # unbegrenzt (Gegenpruefungs-Befund F002). Die Fensterlaenge
                # stammt aus der prozessweiten Konfiguration (GZ_-Env), ist also
                # fuer alle Chats dieselbe.
                for key in list(book):
                    book[key] = [t for t in book[key] if now - t < window]
                    if not book[key]:
                        del book[key]
                stamps = book.setdefault(chat_key, [])
                if len(stamps) < max_per_window:
                    stamps.append(now)
                    return
                wait = window - (now - stamps[0])

            if not self.wait_for_slot:
                logger.info("Telegram-Drossel voll (chat=%s) -- Nachricht ohne Warten verworfen",
                            mask_number(chat_key))
                raise OutputError("telegram", "send slot busy (no wait)")

            remaining = deadline_at - time.monotonic()
            if remaining <= 0:
                waited = time.monotonic() - start
                logger.warning(
                    "Telegram-Drossel: Abbruch nach %.2fs Wartezeit (chat=%s) "  # i18n-log
                    "-- SEND_SLOT_MAX_WAIT_SECONDS (%.0fs) ueberschritten, "
                    "Nachricht wird NICHT gesendet",
                    waited, mask_number(chat_key), SEND_SLOT_MAX_WAIT_SECONDS,
                )
                raise OutputError(
                    "telegram",
                    f"_reserve_send_slot timed out after {waited:.2f}s "
                    f"(chat={mask_number(chat_key)})",
                )
            logger.info(
                "Telegram-Drossel: warte %.2fs vor dem naechsten Schreibzugriff "
                "(chat=%s, %d/%ds)", wait, mask_number(chat_key), max_per_window, window,
            )
            time.sleep(max(min(wait, remaining), _MIN_SLEEP_SECONDS))

    def _retry_after_seconds(self, response: httpx.Response) -> float:
        """Wartezeit aus einer 429-Antwort (Issue #1370). Gelesen wird der
        JSON-Rumpf (``parameters.retry_after``, Form belegt in
        ``tests/tdd/_telegram_live_fixture.py``) — NICHT der HTTP-Header.
        Gedeckelt auf ``telegram_retry_after_cap_seconds``, damit ein einzelner
        Wiederholversuch das 120-s-Budget des Scheduler-Laufs nicht sprengt.
        """
        cap = float(getattr(self._settings, "telegram_retry_after_cap_seconds", 45))
        seconds = DEFAULT_RETRY_AFTER_SECONDS
        try:
            seconds = float(response.json()["parameters"]["retry_after"])
        except (ValueError, KeyError, TypeError):
            pass
        return max(0.0, min(seconds, cap))

    def _post(
        self, url: str, payload: dict, *, chat_id=None, bound_chat: bool = False,
    ) -> httpx.Response:
        """Einziger Transportweg zur Bot-API (Issue #1370) und einziger
        geschuetzter Ausgang (Issue #1412 S3b). Ablauf: Egress-Guards ->
        Drossel-Bremse -> POST -> genau EINE 429-Wiederholung; gibt die rohe
        Antwort zurueck.

        Die Guards laufen HIER, fuer jede oeffentliche Methode, VOR
        ``_reserve_send_slot`` und genau EINMAL pro Aufruf (nicht erneut beim
        429-Wiederholungsversuch): Herkunftssperre (#1476) auf die chat_id der
        Nutzlast, Test-Bot-Token (#1363), bei ``bound_chat`` zusaetzlich der
        Settings-Chat (#1288), dann der Ziel-Chat (#1363). Eine neue Methode
        bekommt diesen Schutz, ohne selbst etwas pruefen zu muessen.

        Bewusst KEINE Statuscode-Auswertung: ob ein Nicht-200 eine Ausnahme
        wirft, fail-soft ist oder den 400-HTML-Fallback ausloest (ADR-0012),
        entscheidet weiterhin der Aufrufer.

        Args:
            chat_id: Chat aus der jeweiligen Anfrage (Nutzlast bzw. Argument),
                nicht aus ``self._settings`` — sonst liefe ``delete_message``
                auf das falsche Chat-Konto.
            bound_chat: nur ``send`` setzt True — dann wird zusaetzlich der
                Settings-Chat geprueft (#1288, alter Fehlertext).
        """
        if "chat_id" in payload:
            payload = dict(payload)
            original = payload["chat_id"]
            self._check_recipient(original)
            target = self._guard_code_origin(original)
            self._guard_test_mode_bot_token()
            if bound_chat:
                self._guard_test_mode_chat_id(original)
            self._guard_test_mode_target_chat(target)
            payload["chat_id"] = target
            chat_id = target
        else:
            self._guard_test_mode_bot_token()
        chat_key = _NO_CHAT_KEY if chat_id is None else str(chat_id)
        self._reserve_send_slot(chat_key)
        response = httpx.post(url, json=payload, timeout=self._timeout)
        if response.status_code != 429:
            return response

        wait = self._retry_after_seconds(response)
        logger.warning(
            "Telegram drosselt (HTTP 429, chat=%s) — warte %.2fs und sende "
            "genau einmal erneut", mask_number(chat_key), wait,
        )
        if wait > 0:
            time.sleep(wait)
        # BEWUSST keine zweite Slot-Reservierung: der beim ersten Versuch
        # gebuchte Platz gilt fuer diese Nachricht weiter — Telegram hat sie ja
        # gerade ABGELEHNT, sie zaehlt nicht als zugestellt. Sonst haengte an
        # der gedeckelten Wartezeit die UNGEDECKELTE Wartezeit von
        # `_reserve_send_slot` (bis zu einer vollen Fensterlaenge) dran, und
        # zwar im Regelfall: gedrosselt wird typischerweise genau dann, wenn das
        # eigene Fenster ohnehin an der Obergrenze steht.
        return httpx.post(url, json=payload, timeout=self._timeout)

    def send(
        self, subject: str, body: str, reply_markup: dict | None = None,
        *, parse_mode: str | None = None, suppress_subject_line: bool = False,
    ) -> int | None:
        """Send a Telegram message via Bot API.

        Args:
            subject: Message subject shown as header.
            body: Message body text.
            reply_markup: Optional Inline-Keyboard dict (Telegram Bot API format).
                          If None, payload is identical to the legacy format (no key added).
            parse_mode: Optional Bot-API parse mode (e.g. "HTML"). None (default)
                        omits the field — legacy behavior (Issue #952).
            suppress_subject_line: True omits the "[{subject}]\\n\\n" prefix, sending
                                    body verbatim. False (default) is legacy behavior.

        Returns:
            message_id (int) on success (HTTP 200 + ok:true), None otherwise.
            Backward-compatible: existing callers that ignore the return value are unaffected.

        Raises:
            OutputConfigError: Test-Modus mit fehlender/abweichender
                Test-Chat-ID (Issue #1288) — VOR jedem httpx.post.
        """
        # Issue #1412 S4a: Empfaenger kommt ausschliesslich aus dem belegten
        # Empfaenger-Objekt, nie aus settings.telegram_chat_id (Default: Block).
        if self._recipient is None:
            logger.warning("Telegram-Versand blockiert (telegram_no_recipient)")
            raise ChannelBlockedError(
                self.name, "kein belegter Empfaenger uebergeben.",
                reason_code="telegram_no_recipient",
            )
        chat_id = self._recipient.chat_id
        token = self._settings.telegram_bot_token
        url = f"{TELEGRAM_API_BASE}/bot{token}/sendMessage"

        message = body if suppress_subject_line else f"[{subject}]\n\n{body}"
        if len(message) > MAX_MESSAGE_LENGTH:
            is_html = parse_mode == "HTML"
            message = _truncate_html(message, MAX_MESSAGE_LENGTH) if is_html else message[:MAX_MESSAGE_LENGTH]
            logger.warning("Telegram message truncated to %d chars", MAX_MESSAGE_LENGTH)

        payload: dict = {"chat_id": chat_id, "text": message}
        if reply_markup is not None:
            payload["reply_markup"] = reply_markup
        if parse_mode is not None:
            payload["parse_mode"] = parse_mode

        try:
            response = self._post(url, payload, chat_id=chat_id, bound_chat=True)
            if response.status_code == 200 and _api_ok(response):
                logger.info("Telegram message sent (subject=%r)", subject)
                self._mitschrift(message)
                try:
                    mid = int(response.json()["result"]["message_id"])
                except (KeyError, TypeError, ValueError):
                    return None
                self.sent_message_ids.append(mid)
                TelegramOutput.recent_message_ids.append(mid)
                del TelegramOutput.recent_message_ids[:-self._RECENT_MESSAGE_IDS_MAX]
                return mid
            elif parse_mode is not None and response.status_code == 400:
                # Additive Haertung (Issue #1252): ein uebersehenes/nicht
                # escaptes Sonderzeichen darf eine Warnung nie stillschweigend
                # verschlucken. Einmal ohne parse_mode nachsenden, Tags
                # gestrippt UND html.unescape()-t (sonst "&amp;" statt "&").
                logger.warning(
                    "Telegram API rejected HTML payload (status 400), "
                    "retrying without parse_mode (subject=%r)", subject,
                )
                return self._send_fallback_without_parse_mode(
                    chat_id, message, reply_markup, subject,
                )
            else:
                logger.error(
                    "Telegram API returned status %d: %s",
                    response.status_code,
                    response.text[:200],
                )
                raise OutputError("telegram", f"Telegram API returned status {response.status_code}")
        except httpx.TimeoutException:
            logger.error("Telegram send timed out after %ds (subject=%r)", self._timeout, subject)
            raise OutputError("telegram", f"Telegram send timed out after {self._timeout}s")
        except httpx.HTTPError as exc:
            logger.error("Telegram send failed: %s", exc)
            raise OutputError("telegram", f"Telegram send failed: {exc}") from exc

    def _mitschrift(self, text: str) -> None:
        """Issue #3571: Staging-Mitschrift nach erfolgreichem Versand (nur
        env == "staging", Empfaenger maskiert, nie mit Ausnahme)."""
        recipient = self._recipient
        schreibe_mitschrift(
            self._settings, kanal="telegram", user_id=getattr(recipient, "user_id", None),
            empfaenger=getattr(recipient, "chat_id", None), text=text,
        )

    def _send_fallback_without_parse_mode(
        self, chat_id, message: str, reply_markup: dict | None, subject: str,
    ) -> int | None:
        """400-Fallback (Issue #1252, additive Haertung, kein ADR-0012-Konflikt):
        greift ausschliesslich, wenn der Aufrufer `parse_mode` gesetzt hatte UND
        der erste Sendeversuch mit Status 400 abgelehnt wurde. Sendet den Text
        OHNE `parse_mode`, mit gestrippten HTML-Tags UND `html.unescape()`ten
        Entities — sonst wuerde der Fallback "&amp;" statt "&" zeigen, ein
        kosmetischer Fehler gegen einen anderen getauscht."""
        token = self._settings.telegram_bot_token
        url = f"{TELEGRAM_API_BASE}/bot{token}/sendMessage"
        fallback_text = html.unescape(_HTML_TAG_RE.sub("", message))
        payload: dict = {"chat_id": chat_id, "text": fallback_text}
        if reply_markup is not None:
            payload["reply_markup"] = reply_markup

        response = self._post(url, payload, chat_id=chat_id)
        if response.status_code == 200 and _api_ok(response):
            logger.warning(
                "Telegram 400-fallback (no parse_mode) delivered (subject=%r)", subject,
            )
            self._mitschrift(fallback_text)
            try:
                mid = int(response.json()["result"]["message_id"])
            except (KeyError, TypeError, ValueError):
                return None
            self.sent_message_ids.append(mid)
            TelegramOutput.recent_message_ids.append(mid)
            del TelegramOutput.recent_message_ids[:-self._RECENT_MESSAGE_IDS_MAX]
            return mid
        logger.error(
            "Telegram 400-fallback also failed: status %d: %s",
            response.status_code, response.text[:200],
        )
        raise OutputError(
            "telegram", f"Telegram API returned status {response.status_code} (fallback)",
        )

    def delete_message(self, chat_id, message_id) -> bool:
        """Delete a message via deleteMessage.

        fail-soft: returns False on any error (non-200, API rejection, network issues).
        Used by the test fixture for cleanup after delivering test messages.

        Args:
            chat_id: Telegram chat ID (str or int).
            message_id: ID of the message to delete (int).

        Returns:
            True on HTTP 200 + ok:true, False otherwise.
        """
        token = self._settings.telegram_bot_token
        url = f"{TELEGRAM_API_BASE}/bot{token}/deleteMessage"
        payload: dict = {"chat_id": chat_id, "message_id": message_id}

        try:
            response = self._post(url, payload, chat_id=chat_id)
            if response.status_code == 200 and _api_ok(response):
                logger.info("Telegram deleteMessage ok (message_id=%r)", message_id)
                # Issue #1007: recent_message_ids trackt NUR noch existierende
                # Nachrichten — sonst würde ein Aufräum-Durchlauf dieselbe ID
                # ein zweites Mal löschen wollen (z.B. eine bereits vom Reader
                # selbst geräumte Lade-Nachricht) und Telegram meldet 400.
                try:
                    TelegramOutput.recent_message_ids.remove(message_id)
                except ValueError:
                    pass
                return True
            logger.warning(
                "deleteMessage returned status %d: %s",
                response.status_code,
                response.text[:200],
            )
            return False
        except httpx.HTTPError as exc:
            logger.warning("deleteMessage failed (fail-soft): %s", exc)
            return False

    def edit_message_text(
        self, chat_id, message_id, text: str, reply_markup: dict | None = None
    ) -> None:
        """Edit an existing message in-place via editMessageText (Zoom-Navigation).

        fail-soft: a non-200 / HTTPError / Timeout is only logged, never raised —
        "message is not modified" and stale messages must not crash the webhook.
        """
        token = self._settings.telegram_bot_token
        url = f"{TELEGRAM_API_BASE}/bot{token}/editMessageText"

        message = text
        if len(message) > MAX_MESSAGE_LENGTH:
            message = _truncate_html(message, MAX_MESSAGE_LENGTH)
            logger.warning("Telegram edit message truncated to %d chars", MAX_MESSAGE_LENGTH)

        payload: dict = {"chat_id": chat_id, "message_id": message_id, "text": message}
        if reply_markup is not None:
            payload["reply_markup"] = reply_markup

        try:
            response = self._post(url, payload, chat_id=chat_id)
            if response.status_code != 200:
                logger.warning(
                    "editMessageText returned status %d: %s",
                    response.status_code,
                    response.text[:200],
                )
        except httpx.HTTPError as exc:
            logger.warning("editMessageText failed (fail-soft): %s", exc)

    def answer_callback_query(self, callback_query_id, text: str | None = None) -> None:
        """Acknowledge a callback_query via answerCallbackQuery (stop loading spinner).

        fail-soft: errors are only logged, never raised.
        """
        token = self._settings.telegram_bot_token
        url = f"{TELEGRAM_API_BASE}/bot{token}/answerCallbackQuery"

        payload: dict = {"callback_query_id": callback_query_id}
        if text is not None:
            payload["text"] = text

        try:
            response = self._post(url, payload)
            if response.status_code != 200:
                logger.warning(
                    "answerCallbackQuery returned status %d: %s",
                    response.status_code,
                    response.text[:200],
                )
        except httpx.HTTPError as exc:
            logger.warning("answerCallbackQuery failed (fail-soft): %s", exc)

    def set_my_commands(self, commands: list[dict] | None = None) -> None:
        """Register Bot-Menü commands via setMyCommands.

        Args:
            commands: List of command dicts with 'command' and 'description' keys.
                      Defaults to BOT_COMMANDS when None.
        """
        token = self._settings.telegram_bot_token
        url = f"{TELEGRAM_API_BASE}/bot{token}/setMyCommands"
        payload = {"commands": commands if commands is not None else BOT_COMMANDS}

        try:
            response = self._post(url, payload)
            if response.status_code != 200:
                raise OutputError("telegram", f"setMyCommands returned status {response.status_code}")
            # Bot-API kann HTTP 200 mit ok:false liefern → als Fehler behandeln.
            if not _api_ok(response):
                raise OutputError("telegram", f"setMyCommands rejected: {response.text[:200]}")
            logger.info("Telegram setMyCommands succeeded (%d commands)", len(payload["commands"]))
        except httpx.TimeoutException:
            raise OutputError("telegram", f"setMyCommands timed out after {self._timeout}s")
        except httpx.HTTPError as exc:
            raise OutputError("telegram", f"setMyCommands failed: {exc}") from exc

    def get_my_commands(self) -> list[dict]:
        """Fetch the currently registered Bot-Menü commands via getMyCommands.

        Returns:
            List of command dicts as returned by the Telegram Bot API.
        """
        token = self._settings.telegram_bot_token
        url = f"{TELEGRAM_API_BASE}/bot{token}/getMyCommands"

        try:
            response = self._post(url, {})
            if response.status_code != 200:
                raise OutputError("telegram", f"getMyCommands returned status {response.status_code}")
            try:
                data = response.json()
            except ValueError as exc:  # nicht-JSON-Body → sauberer OutputError statt rohem Decode-Fehler
                raise OutputError("telegram", f"getMyCommands returned non-JSON body: {exc}") from exc
            if not data.get("ok"):
                raise OutputError("telegram", f"getMyCommands rejected: {response.text[:200]}")
            return data.get("result", [])
        except httpx.TimeoutException:
            raise OutputError("telegram", f"getMyCommands timed out after {self._timeout}s")
        except httpx.HTTPError as exc:
            raise OutputError("telegram", f"getMyCommands failed: {exc}") from exc


def reset_telegram_rate_limit_for_tests() -> None:
    """Leert die prozessweite Drossel-Buchfuehrung (Issue #1370).

    Vorbild: ``services.radar_cache.reset_shared_radar_cache_for_tests`` — ein
    Prozess-Singleton braucht einen expliziten Reset-Punkt, sonst schleppen
    aufeinanderfolgende Testfaelle, die dieselbe Chat-ID verwenden, fremde
    Zeitstempel mit und laufen in eine echte Wartezeit. KEIN Sonderpfad im
    Sendeweg — die Grenzwerte bleiben ausschliesslich Konfiguration (AC-8).
    """
    with TelegramOutput._rate_limit_lock:
        TelegramOutput._rate_limit_stamps.clear()
