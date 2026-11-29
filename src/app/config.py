"""
Application configuration.

Centralized settings with support for:
- Environment variables (GZ_ prefix)
- .env file
- CLI argument overrides
"""
from __future__ import annotations

import json
import logging
import os
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)

# Issue #1676 S2a (ADR-0049): die gelernte Premium-SMS-Rueckadresse und ihr
# Zeitstempel duerfen NIE aus der Umgebung kommen -- nur aus user.json.
_PREMIUM_SMS_ENV_VARS = ("GZ_PREMIUM_SMS_REPLY_TO", "GZ_PREMIUM_SMS_REPLY_AT")
_PREMIUM_SMS_FIELDS = ("premium_sms_reply_to", "premium_sms_reply_at")


def _in_pytest() -> bool:
    """True, wenn der aktuelle Prozess ein pytest-Lauf ist (Issue #1122)."""
    return "PYTEST_CURRENT_TEST" in os.environ or "pytest" in sys.modules


def _parse_learned_timestamp(raw: Any) -> Optional[datetime]:
    """RFC3339-Zeitstempel aus `user.json` als zeitzonenbehaftetes datetime.

    Der Go-Schreiber (`internal/handler/premium_sms_connect.go`) legt UTC mit
    `Z`-Endung ab, das `fromisoformat` aelterer Python-Versionen kennt nur
    `+00:00`. Ohne Zeitzone gelesene Werte gelten als UTC — ein naiver
    Zeitstempel wuerde beim Fristvergleich je nach Serverzeit um Stunden
    verrutschen. Unlesbares ergibt `None` (fail-closed beim Aufrufer).
    """
    if isinstance(raw, datetime):
        return raw if raw.tzinfo else raw.replace(tzinfo=timezone.utc)
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        parsed = datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def is_test_user_id(user_id: str, data_dir: str | None = None) -> bool:
    """Zentrales Test-User-Prädikat (Issue #1013 — eine Quelle statt zwei Konventionen).

    True ausschließlich für den Fixture-User tg-live-e2e (case-insensitive,
    Adversary-Finding F002 Fix-Loop 1) oder wenn das Profil
    (data_dir/users/<user_id>/user.json) is_test_user=True setzt. Die frühere
    "test"/"tdd"-Substring-Heuristik ist ersatzlos entfallen (Issue #2152,
    ADR-0072): sie traf echte Nutzer ("protester") und verfehlte Testkonten
    mit neutralem Namen — Go-Pendant ``model.IsTestAccount``. Kein Fallback
    auf den Namen, wenn das Feld fehlt.

    ``data_dir=None`` liest unter der konfigurierten Datenwurzel
    (``get_data_root()``: ``_DATA_ROOT`` > ``GZ_DATA_DIR`` > ``data``), nicht
    unter einem literalen Pfad — respektiert die Testisolation (#1133/#1265).
    Fail-soft: fehlt/kaputt die Profildatei, ist das Konto ein echter Nutzer.
    """
    if user_id.lower() == "tg-live-e2e":
        return True
    try:
        if data_dir is None:
            # Lokaler Import: app.loader importiert app.config (Zirkularität).
            from app.loader import get_data_root

            root = get_data_root()
        else:
            root = Path(data_dir)
        from app.loader import user_dir

        # #2163 S2: ungueltige Kennung wirft hier, fail-soft => False, nichts gelesen.
        profile_path = user_dir(root, user_id) / "user.json"
        if profile_path.exists():
            profile = json.loads(profile_path.read_text(encoding="utf-8"))
            if profile.get("is_test_user") is True:
                return True
    except Exception:
        pass
    return False


@dataclass(frozen=True)
class Location:
    """
    Geographic location for weather queries.

    Immutable value object representing a point on Earth.
    """

    latitude: float
    longitude: float
    name: Optional[str] = None
    elevation_m: Optional[int] = None

    def __str__(self) -> str:
        if self.name:
            return f"{self.name} ({self.latitude:.4f}N, {self.longitude:.4f}E)"
        return f"{self.latitude:.4f}N, {self.longitude:.4f}E"


class Settings(BaseSettings):
    """
    Application settings with environment variable support.

    Priority: CLI args > Environment > .env file > defaults

    Environment variables use GZ_ prefix:
    - GZ_LATITUDE, GZ_LONGITUDE, GZ_LOCATION_NAME
    - GZ_PROVIDER, GZ_REPORT_TYPE, GZ_CHANNEL
    - GZ_SMTP_HOST, GZ_SMTP_PORT, etc.
    """

    model_config = SettingsConfigDict(
        env_prefix="GZ_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Location (required for weather queries)
    latitude: float = Field(default=47.2692, description="Latitude (default: Innsbruck)")
    longitude: float = Field(default=11.4041, description="Longitude (default: Innsbruck)")
    location_name: str = Field(default="Innsbruck", description="Location name for display")
    elevation_m: Optional[int] = Field(default=None, description="Elevation in meters")

    # Provider selection
    provider: str = Field(default="geosphere", description="Weather provider")

    # Report settings
    report_type: str = Field(default="evening", description="Report type: evening, morning, alert")
    channel: str = Field(default="console", description="Output channel: console, email, none")
    debug_level: str = Field(default="info", description="Debug level: info, verbose")
    dry_run: bool = Field(default=False, description="Don't send, only preview")

    # Forecast settings
    forecast_hours: int = Field(default=48, description="Hours to forecast ahead")
    include_snow: bool = Field(default=True, description="Include snow data if available")

    # Sunny-hours calculation (Issue #347): DNI interpolation band + cloud-fallback threshold
    sunny_dni_min_wm2: float = Field(default=60.0, description="DNI lower bound (W/m²); below = 0 sunny hours")
    sunny_dni_max_wm2: float = Field(default=180.0, description="DNI upper bound (W/m²); at/above = full sunny hour")
    sunny_cloud_threshold_pct: int = Field(default=30, description="Reserved cloud threshold for sunny-hours (Issue #347)")

    # SMTP settings (for email channel)
    smtp_host: Optional[str] = Field(default=None, description="SMTP server host")
    smtp_port: int = Field(default=587, description="SMTP server port")
    smtp_user: Optional[str] = Field(default=None, description="SMTP username")
    smtp_pass: Optional[str] = Field(default=None, description="SMTP password")
    mail_to: Optional[str] = Field(default=None, description="Recipient email address")
    mail_from: Optional[str] = Field(default=None, description="Sender email address")
    inbound_address: Optional[str] = Field(default=None, description="Plus-address for inbound commands (e.g. user+gregor@gmail.com)")
    imap_host: Optional[str] = Field(default=None, description="IMAP server host (default: smtp_host)")
    imap_port: int = Field(default=993, description="IMAP server port")
    imap_user: Optional[str] = Field(default=None, description="IMAP username (default: smtp_user)")
    imap_pass: Optional[str] = Field(default=None, description="IMAP password (default: smtp_pass)")

    # Test-Account-Credentials (gregor-test@henemm.com auf Stalwart)
    test_smtp_host: str = Field(default="mail.henemm.com", description="Test SMTP host (Stalwart, GZ_TEST_SMTP_HOST)")
    test_smtp_port: int = Field(default=587, description="Test SMTP port (GZ_TEST_SMTP_PORT)")
    test_smtp_user: Optional[str] = Field(default=None, description="Test SMTP username (GZ_TEST_SMTP_USER)")
    test_smtp_pass: Optional[str] = Field(default=None, description="Test SMTP password (GZ_TEST_SMTP_PASS)")
    test_mail_from: Optional[str] = Field(default=None, description="Test sender address (GZ_TEST_MAIL_FROM)")
    test_imap_user: Optional[str] = Field(default=None, description="Test IMAP username (GZ_TEST_IMAP_USER)")
    test_imap_pass: Optional[str] = Field(default=None, description="Test IMAP password (GZ_TEST_IMAP_PASS)")

    # Internal flag set by for_testing() / Test-User-Routing.
    # Wenn True, blockiert EmailOutput jeden Versand über Resend (Production-Versanddienst).
    is_test_mode: bool = Field(default=False, description="Test-Modus: blockiert Resend-Versand")

    # Issue #1122 — Resend Default-Deny: Resend-Versand ist grundsätzlich gesperrt.
    # Nur die Prod-Systemd-Units setzen GZ_RESEND_ALLOWED=1. Ohne Token lenkt der
    # Validator _resend_default_deny jeden Resend-Host auf den Stalwart-Test-Host um.
    resend_allowed: bool = Field(
        default=False,
        description="Explizite Resend-Freigabe (GZ_RESEND_ALLOWED=1) — nur Prod-Units (#1122)",
    )

    # Deployment environment (GZ_ENV)
    env: str = Field(default="production", description="Deployment environment (GZ_ENV)")

    # Issue #3571: Ort der Staging-Mitschrift ausgehender Kurznachrichten
    # (nur env == "staging"); ohne Wert ein Standardort unter der Datenwurzel.
    staging_mitschrift_pfad: Optional[str] = Field(
        default=None,
        description="Pfad der Staging-Mitschrift (env: GZ_STAGING_MITSCHRIFT_PFAD, #3571)",
    )

    # Issue #2142 — gemeinsames Geheimnis Go-API -> Python-Core. Dieselbe
    # Umgebungsvariable, die die Go-Seite als GZ_CORE_SHARED_SECRET liest;
    # beide Prozesse lesen je Umgebung dieselbe .env, ein Abgleich entfaellt.
    # Bewusst KEIN Fail-Fast hier (wie bei _resend_default_deny): Settings()
    # wird auch von CLI und Tests gebaut, die den Core gar nicht ansprechen.
    # Die Durchsetzung sitzt in der Middleware von api/main.py.
    core_shared_secret: str = Field(
        default="",
        description="Gemeinsames Geheimnis Go -> Python-Core (env: GZ_CORE_SHARED_SECRET, #2142)",
    )

    # Issue #2159 — Basis-URL der Go-API fuer interne Aufrufe (Staging: :8091).
    go_api_url: str = Field(
        default="http://localhost:8090",
        description="Basis-URL der Go-API (env: GZ_GO_API_URL, #2159)",
    )

    # Issue #2272 — oeffentliche Basis-URL fuer Nutzer-Links. Bewusst OHNE
    # Default: ein fehlender Wert ist ein Konfigurationsfehler, ein Fallback
    # auf die Produktionsadresse waere derselbe Bug mit Log-Zeile.
    public_host: Optional[str] = Field(
        default=None,
        description="Oeffentliche Basis-URL fuer Nutzer-Links (env: GZ_PUBLIC_HOST, #2272)",
    )

    # SMS settings (for sms channel)
    sms_gateway_url: str = Field(default="https://gateway.seven.io/api/sms", description="SMS gateway HTTP endpoint")
    seven_api_key: Optional[str] = Field(default=None, description="seven.io API key (env: GZ_SEVEN_API_KEY)")
    seven_sandbox_key: Optional[str] = Field(
        default=None,
        description="seven.io Sandbox-API-Key (env: GZ_SEVEN_SANDBOX_KEY) — sendet nie, kostet nie",
    )
    sms_from: Optional[str] = Field(default=None, description="SMS sender ID or number")
    sms_to: Optional[str] = Field(default=None, description="SMS recipient phone number")

    # Premium-SMS (Garmin inReach, Issue #1676 S2a, ADR-0049): die von S1
    # gelernte Rueckadresse des Geraets und der Zeitpunkt, zu dem sie gelernt
    # wurde. Einzige Quelle ist user.json (with_user_profile); als Settings-
    # Feld deklariert, weil extra="ignore" undeklarierte Werte lautlos
    # verschluckt -- der Profilwert waere sonst spurlos verschwunden. Ein
    # GZ_-Override ist per _premium_sms_reply_env_deny gesperrt.
    premium_sms_reply_to: Optional[str] = Field(
        default=None,
        description="Gelernte Garmin-Rueckadresse — NUR aus user.json (nie GZ_*)",
    )
    premium_sms_reply_at: Optional[datetime] = Field(
        default=None,
        description="Zeitpunkt, zu dem die Rueckadresse gelernt wurde (30-Tage-Frist)",
    )
    email_verified_at: Optional[str] = Field(
        default=None,
        description="RFC3339 Verifizierungszeitpunkt der mail_to-Adresse (#2143) -- NUR aus user.json, analog premium_sms_reply_to: extra='ignore' (Zeile ~117) wuerde das Feld sonst beim Laden des Nutzerprofils stillschweigend verwerfen.",
    )
    mail_server_hostname: Optional[str] = Field(
        default="mail.henemm.com",
        description="Eigener Mailserver-Hostname fuer den authserv-id-Abgleich bei der SPF/DKIM-Pruefung eingehender Mails (#2143, env: GZ_MAIL_SERVER_HOSTNAME)",
    )

    # Telegram settings (for telegram channel via Bot API)
    telegram_bot_token: str = Field(default="", description="Telegram Bot API token from @BotFather")
    telegram_chat_id: str = Field(default="", description="Telegram chat ID of recipient")
    telegram_test_chat_id: str = Field(default="", description="Telegram test chat ID (staging/test users) — GZ_TELEGRAM_TEST_CHAT_ID")
    telegram_test_bot_token: str = Field(
        default="",
        description="Telegram Test-Bot-Token (env: GZ_TELEGRAM_TEST_BOT_TOKEN) — "
                    "Staging-Bot, nie der Produktiv-Bot",
    )
    # Sende-Drossel (Issue #1370): gleitendes Zeitfenster je Chat. Telegram
    # drosselt ab ~20 Nachrichten/Minute pro Chat mit HTTP 429. Die Obergrenze
    # liegt bewusst UEBER dem real ueblichen Briefing-Umfang (5-13 Bubbles),
    # damit der Normalfall ungebremst bleibt.
    telegram_rate_limit_max_per_window: int = Field(
        default=18,
        description="Telegram: max. Schreibzugriffe je Chat und Zeitfenster "
                    "(env: GZ_TELEGRAM_RATE_LIMIT_MAX_PER_WINDOW)",
    )
    telegram_rate_limit_window_seconds: float = Field(
        default=60,
        description="Telegram: Laenge des gleitenden Drossel-Fensters in Sekunden "
                    "(env: GZ_TELEGRAM_RATE_LIMIT_WINDOW_SECONDS)",
    )
    telegram_retry_after_cap_seconds: float = Field(
        default=45,
        description="Telegram: Obergrenze fuer die aus einer 429-Antwort gelesene "
                    "Wartezeit vor dem einen Wiederholversuch "
                    "(env: GZ_TELEGRAM_RETRY_AFTER_CAP_SECONDS)",
    )

    @model_validator(mode="before")
    @classmethod
    def _premium_sms_reply_env_deny(cls, data: Any) -> Any:
        """Issue #1676 S2a (AC-9, ADR-0049): die gelernte Rueckadresse und ihr
        Alter sind per Umgebungsvariable NICHT setzbar.

        Abbruch statt Umlenkung (anders als `_resend_default_deny` darunter):
        die Vorgabe lautet „niemals editierbar" — ein stiller Reroute waere
        hier selbst der Verstoss. Ein Override von
        `GZ_PREMIUM_SMS_REPLY_AT` wuerde ausserdem die 30-Tage-Frist
        kuenstlich auffrischen und damit den Versand an eine laengst neu
        vergebene Fremdnummer freigeben; eine Frist, die man mit einer
        Umgebungsvariable abschalten kann, ist keine.

        `mode="before"` statt `mode="after"`, gemessen und nicht geraten:
        pydantic haengt an eine im Validator geworfene `ValueError` den
        Eingabewert an (`input_value={...}`). In einem `after`-Validator ist
        das die Quell-Zuordnung MIT der injizierten Rufnummer — die
        Fehlermeldung wuerde die Nummer unmaskiert ausplaudern (S1: nur
        maskiert protokollieren). Hier werden die beiden Werte deshalb VOR dem
        Abbruch aus der Zuordnung entfernt; die Meldung nennt nur die
        verbotene Variable.
        """
        offenders = [name for name in _PREMIUM_SMS_ENV_VARS if os.environ.get(name)]
        if not offenders:
            return data
        if isinstance(data, dict):
            for field_name in _PREMIUM_SMS_FIELDS:
                data.pop(field_name, None)
        raise ValueError(
            "Premium-SMS-Rueckadresse ist nicht konfigurierbar (Issue #1676, "
            f"ADR-0049): {', '.join(offenders)} im Prozess-Environment gesetzt. "
            "Die gelernte Rueckadresse und ihr Zeitstempel kommen "
            "ausschliesslich aus user.json — Variable entfernen.",
        )

    @model_validator(mode="after")
    def _resend_default_deny(self) -> "Settings":
        """Issue #1122 — Default-Deny: kein Prozess ohne Token hält einen Resend-Host.

        Umlenkung (statt Raise): ein Raise würde ganze Apps beim Settings-Konstrukt
        crashen. Credentials werden bewusst NICHT mitgeswappt — Resend-Creds gegen
        Stalwart ergeben einen lauten 535-Auth-Fehler statt eines stillen Reroutes.
        Der sanktionierte Testpfad bleibt for_testing(). pytest-Prozesse sind auch
        MIT Token gesperrt. model_copy() umgeht Validatoren — dafür bleiben die
        Guards in EmailOutput (#879/#924) als zweite Linie.
        """
        if "resend" not in (self.smtp_host or "").lower():
            return self
        if self.resend_allowed and not _in_pytest():
            return self
        reason = "pytest-Lauf" if _in_pytest() else "GZ_RESEND_ALLOWED fehlt"
        logger.error(
            "Resend Default-Deny (#1122): smtp_host %r wird auf %r umgelenkt (%s). "
            "Produktiver Resend-Versand erfordert GZ_RESEND_ALLOWED=1 in der Prod-Unit.",
            self.smtp_host, self.test_smtp_host, reason,
        )
        self.smtp_host = self.test_smtp_host or "mail.henemm.com"
        self.smtp_port = self.test_smtp_port
        return self

    def get_location(self) -> Location:
        """Create Location object from settings."""
        return Location(
            latitude=self.latitude,
            longitude=self.longitude,
            name=self.location_name,
            elevation_m=self.elevation_m,
        )

    def can_send_email(self) -> bool:
        """Check if email configuration is complete."""
        return all([
            self.smtp_host,
            self.smtp_user,
            self.smtp_pass,
            self.mail_to,
        ])

    def get_inbound_address(self) -> str | None:
        """Get inbound command address (plus-address or smtp_user fallback)."""
        return self.inbound_address or self.smtp_user

    def for_testing(self) -> "Settings":
        """Return a copy routed to the local Stalwart test host (away from Resend).

        Lenkt smtp_host/-port immer auf test_smtp_host/-port (Default mail.henemm.com),
        damit Test-/E2E-Mails NIE das Resend-Produktivkontingent belasten. Auch ohne
        Test-Credentials wird der Host von Resend weggenommen.
        """
        test_host = self.test_smtp_host or "mail.henemm.com"
        if not self.test_smtp_user or not self.test_smtp_pass:
            return self.model_copy(update={
                "is_test_mode": True,
                "smtp_host": test_host,
                "smtp_port": self.test_smtp_port,
                "telegram_chat_id": self.telegram_test_chat_id or self.telegram_chat_id,
                "telegram_bot_token": self.telegram_test_bot_token or self.telegram_bot_token,
                "seven_api_key": self.seven_sandbox_key or self.seven_api_key,
            })
        return self.model_copy(update={
            "smtp_host": test_host,
            "smtp_port": self.test_smtp_port,
            "smtp_user": self.test_smtp_user,
            "smtp_pass": self.test_smtp_pass,
            "mail_from": self.test_mail_from or f"{self.test_smtp_user}@henemm.com",
            "inbound_address": f"{self.test_smtp_user}@henemm.com",
            "imap_user": self.test_imap_user or self.test_smtp_user,
            "imap_pass": self.test_imap_pass or self.test_smtp_pass,
            "is_test_mode": True,
            "telegram_chat_id": self.telegram_test_chat_id or self.telegram_chat_id,
            "telegram_bot_token": self.telegram_test_bot_token or self.telegram_bot_token,
            "seven_api_key": self.seven_sandbox_key or self.seven_api_key,
        })

    @staticmethod
    def _is_test_user(user_id: str) -> bool:
        """Detect test user IDs. Thin wrapper — siehe is_test_user_id() (Issue #1013);
        liest das Profilfeld unter der konfigurierten Datenwurzel (#2152)."""
        return is_test_user_id(user_id)

    def with_user_profile(self, user_id: str) -> "Settings":
        """Return a copy with recipient settings from user profile.

        Loads data/users/{user_id}/user.json and overrides recipient fields.
        SMTP/Telegram infrastructure stays global.
        Test users automatically use Stalwart test credentials instead of Resend.
        Falls back to global settings if profile doesn't exist or fields are empty.
        """
        import json

        from app.loader import InvalidUserIdError, get_data_dir, is_valid_user_id

        # #2163 S2: Kennung als ERSTE Handlung pruefen, vor jedem Lesen.
        if not is_valid_user_id(user_id):
            raise InvalidUserIdError("invalid user_id")

        # Test users AND staging always use the Stalwart test account: staging must
        # never send real briefings over Resend to real recipients (burns prod quota).
        force_test = (self.env or "").lower() == "staging" or self._is_test_user(user_id)
        base = self.for_testing() if force_test else self

        # Issue #1265: get_data_dir() statt hartkodiertem "data/users/..." --
        # respektiert die pytest-Isolation (tests/conftest.py, #1133), sonst
        # liest dieser Read-Pfad am isolierten Test-User vorbei.
        # Issue #1412 S4b: ohne lesbares Profil keine SMS-Nummer -- sonst bliebe
        # die globale GZ_SMS_TO-Betreibernummer stehen (Cross-Tenant).
        # Issue #2961: ebenso kein Mail-Empfaenger und (ausser im Testmodus)
        # kein Telegram-Chat -- sonst bliebe die globale Betreiber-Adresse
        # (GZ_MAIL_TO) bzw. der globale Chat als Ziel stehen.
        ohne_profil = {"sms_to": None, "mail_to": None, "email_verified_at": None}
        if not force_test:
            ohne_profil["telegram_chat_id"] = None
        profile_path = get_data_dir(user_id) / "user.json"
        if not profile_path.exists():
            return base.model_copy(update=ohne_profil)

        try:
            profile = json.loads(profile_path.read_text())
        except (json.JSONDecodeError, OSError):
            return base.model_copy(update=ohne_profil)
        if not isinstance(profile, dict):
            return base.model_copy(update=ohne_profil)

        # Issue #2144: immer explizit setzen (auch auf None), statt nur bei
        # vorhandenem Profilwert zu ueberschreiben -- sonst bleibt bei einem
        # Nutzer ohne eigenen Empfaenger der globale .env-Fallback (Betreiber-
        # Adresse) auf base/self stehen (Cross-Tenant-Zustellung).
        # Issue #2406: Fail-closed-Wirkstelle. `sms_to` erreicht Settings NUR,
        # wenn die Nummer bewiesen ist -- `sms_verified_number` muss mit ihr
        # uebereinstimmen. Beide Seiten werden identisch getrimmt (AC-12): das
        # Backfill-Skript kopiert einen Altbestand mit Randleerzeichen
        # byteidentisch, ein asymmetrischer Vergleich spaerrte danach genau das
        # Konto aus, das der Nachtrag schuetzen sollte.
        sms_verified_number = (profile.get("sms_verified_number") or "").strip()
        raw_sms_to = (profile.get("sms_to") or "").strip()
        overrides = {
            "mail_to": profile.get("mail_to") or None,
            "sms_to": raw_sms_to if (sms_verified_number and sms_verified_number == raw_sms_to) else None,
            "email_verified_at": profile.get("email_verified_at") or None,
        }
        if not force_test:
            overrides["telegram_chat_id"] = profile.get("telegram_chat_id") or None
        # Issue #1676 S2a: gelernte Premium-SMS-Rueckadresse (S1 schreibt sie
        # hier hinein). Der Zeitstempel wird zu einem zeitzonenbehafteten
        # datetime aufgeloest — model_copy() unten umgeht die Feld-Validierung,
        # ein roher Text kaeme sonst beim Fristvergleich an. Laesst er sich
        # nicht lesen, bleibt das Feld leer und der Kanal blockt fail-closed.
        if profile.get("premium_sms_reply_to"):
            overrides["premium_sms_reply_to"] = profile["premium_sms_reply_to"]
        reply_at = _parse_learned_timestamp(profile.get("premium_sms_reply_at"))
        if reply_at is not None:
            overrides["premium_sms_reply_at"] = reply_at

        return base.model_copy(update=overrides)

    def can_send_sms(self) -> bool:
        """Check if SMS configuration is complete."""
        return all([
            self.sms_gateway_url,
            self.seven_api_key,
            self.sms_to,
        ])

    # Issue #1676 S2a, Adversary-Fund F003: hier stand ein
    # `can_send_premium_sms()`. Es ist ENTFERNT und kommt nicht zurueck, solange
    # es keinen Wirkort hat: Die Sendebereitschaft des Premium-Kanals
    # entscheidet ausschliesslich `PremiumSmsOutput._resolve_recipient()` zur
    # Sendezeit (Spec D3) — nur dort ist die 30-Tage-Frist pruefbar und nur von
    # dort kommt der sichtbare Grund (Spec D4). Eine zweite, namentlich an
    # `can_send_sms()`/`can_send_telegram()` erinnernde Bereitschaftsfrage
    # (die im Versandzweig SEHR WOHL vorgeschaltet sind) laedt dazu ein, sie
    # fuer den wirksamen Schutz zu halten und den echten zu entfernen.
    def can_send_telegram(self) -> bool:
        """Check if Telegram configuration is complete."""
        return bool(self.telegram_bot_token and self.telegram_chat_id)

    _SENSITIVE_FIELDS = {
        "smtp_pass", "imap_pass", "test_smtp_pass", "test_imap_pass",
        "seven_api_key", "telegram_bot_token",
        # Issue #2961: auch die Test-/Sandbox-Zugaenge sind Geheimnisse.
        "seven_sandbox_key", "telegram_test_bot_token",
        # Issue #2142: repr(settings) landet in Logzeilen — das gemeinsame
        # Geheimnis darf dort nie im Klartext auftauchen.
        "core_shared_secret",
        # Issue #1676: die gelernte Geraete-Rufnummer gehoert nach S1-Vorgabe
        # nur maskiert in Protokolle — repr(settings) landet in Logzeilen.
        "premium_sms_reply_to",
    }

    def __repr__(self) -> str:
        fields = []
        for name, value in self.__iter__():
            if name in self._SENSITIVE_FIELDS and value:
                fields.append(f"{name}='***'")
            else:
                fields.append(f"{name}={value!r}")
        return f"Settings({', '.join(fields)})"

    def __repr_args__(self):
        """Issue #2961: auch ``str(settings)`` (pydantic) maskiert Geheimnisse."""
        for name, value in super().__repr_args__():
            yield name, ("***" if name in self._SENSITIVE_FIELDS and value else value)


def resolve_public_host(settings: Settings) -> Optional[str]:
    """Oeffentliche Basis-URL ohne trailing Slash — `None`, wenn nicht gesetzt.

    Issue #2272: einzige Ableitungsquelle fuer alle Nutzer-Links des
    Python-Core. Ein trailing Slash in GZ_PUBLIC_HOST erzeugte sonst
    Doppel-Slashes in `resolve_public_url`.
    """
    value = settings.public_host
    return value.rstrip("/") if value else None


def resolve_public_url(settings: Settings, path: str) -> Optional[str]:
    """Vollstaendige oeffentliche URL — `None`, wenn kein Host konfiguriert ist."""
    host = resolve_public_host(settings)
    return f"{host}{path}" if host else None
