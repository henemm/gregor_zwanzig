"""Geteilter Baustein fuer Alarm-Nachricht und Kanaltexte (Issue #2986).

Spec: docs/specs/modules/alert_channel_texts.md

EINE Stelle fuer Nachrichtenbau (Ortsvergleich-Abweichung/Radar), Kanal-
Rendern (Betreff, Mail, SMS mit Limit und Ortsnummern, Telegram), den
Telegram-Plan (Kurzform VOR Auffaecherung je Ort, #1467 K-6) und die
amtliche Komposition. Alarm-Vorschau (`compare_alert_preview_service`) und
Versand (`notification_service`) rufen ihn gemeinsam auf (ADR-0011,
ADR-0021). Reine Funktionen, kein I/O, kein Versand, kein Kontingent.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable, Optional
from zoneinfo import ZoneInfo

from app.ampel import resolve_ampel
from i18n import Lang, t
from output.renderers.alert import project as _project
from output.renderers.alert.model import AlertMessage
from output.renderers.alert.render import (
    render_email, render_sms, render_subject, render_telegram, render_telegram_parts,
)
from utils.timezone import local_fmt, resolve_location_tz, tz_for_coords

# Projektionen bewusst ueber das Modul aufgerufen (nicht per from-Import):
# so sieht jeder Aufruf die zur Laufzeit gueltige Projektion -- wie zuvor die
# lazy Imports der Vorschau.

SMS_LIMIT = 140  # Alarm-SMS-Limit -- die EINZIGE Stelle (#2986)
#: Issue #3441: Kennung des Test-Alarms in Betreff, Telegram und SMS. Ein
#: Protokoll-Token wie die SMS-Kuerzel, in jeder Sprache gleich.
TEST_PREFIX = "[TEST] "


@dataclass(frozen=True)
class AlertChannelTexts:
    subject: str
    html: str
    plain: str
    telegram_body: str
    sms_body: str
    #: Issue #3794: Telegram-Langform als Teile (je eine Blase); Standard
    #: `(telegram_body,)`. Mehr als ein Teil nur beim zu langen Radar-Buendel.
    telegram_parts: tuple[str, ...] = ()
    #: Issue #3759: Telegram-Kurzform (ein Token je Zeile, je Ort ein Block);
    #: normalisiert == `sms_body`. Standard: `sms_body`.
    telegram_kurzform: str = ""

    def __post_init__(self) -> None:
        if not self.telegram_parts:
            object.__setattr__(self, "telegram_parts", (self.telegram_body,))
        if not self.telegram_kurzform:
            object.__setattr__(self, "telegram_kurzform", self.sms_body)


@dataclass(frozen=True)
class TelegramBubble:
    label: str
    parse_mode: Optional[str]
    render: Callable[[], str]


@dataclass(frozen=True)
class TelegramPlan:
    fan_out: bool
    bubbles: list[TelegramBubble] = field(default_factory=list)


def _now_local(tz) -> str:
    return local_fmt(datetime.now(timezone.utc), tz)


def build_deviation_message(
    groups: list[tuple], *, preset: Optional[dict], reference_at: Optional[str] = None,
    anchor_points: Optional[dict] = None, tz: Optional[ZoneInfo] = None,
    location_tzs: Optional[dict] = None,
) -> tuple[AlertMessage, ZoneInfo]:
    """Ortsvergleich-Abweichung: `groups = [(ortsname, changes, punkt)]`.
    `tz` (Override, Orts-Zeitzone #3120) > Koordinaten des ersten Punkts;
    `location_tzs` (`{Ortsname: ZoneInfo}`) setzt die Stundenzeilen je Ort."""
    first = groups[0][2]
    tz = tz or tz_for_coords(first.lat, first.lon)
    msg = _project.to_multi_point_alert_message(
        groups, tz=tz, stand_at=_now_local(tz), reference_at=reference_at,
        anchor_points=anchor_points, location_tzs=location_tzs,
        ampel=resolve_ampel(preset),  # Issue #2792 S1c-4b: Ampel des Presets
        format_modes=_preset_format_modes(preset),  # Issue #3260 S2d
    )
    return msg, tz


def _preset_format_modes(preset: Optional[dict]) -> dict:
    """#3260 S2d (ADR-0124 Nr. 11): Roh/Einfach der Stundenzeilen je Kanal
    aus der Tabelle DIESES Presets; ohne Preset/``display_config`` roh."""
    dc = (preset or {}).get("display_config")
    if not dc:
        return {}
    from services.alert_format_modes import _alert_format_modes
    from services.report_config_resolver import compare_enabled_reports

    return _alert_format_modes(
        dc, surface="compare", enabled_reports=compare_enabled_reports(preset),
        hourly_enabled=bool(preset.get("hourly_enabled", True)),
    )


def build_onset_message(
    entities: list[tuple], *, preset: Optional[dict], cooldown_display: Optional[str] = None,
    tz: Optional[ZoneInfo] = None, stand_at: Optional[str] = None,
) -> tuple[AlertMessage, ZoneInfo]:
    """Ortsvergleich-Radar: `entities = [(ortsname, ort, NowcastResult)]`.
    `tz` (Override) > `resolve_location_tz(erster Ort)` > UTC (#1383, #1402)."""
    alert_tz = tz or resolve_location_tz(entities[0][1]) or ZoneInfo("UTC")
    msg = _project.to_multi_location_onset_alert_message(
        list(entities), tz=alert_tz, stand_at=stand_at or _now_local(alert_tz),
        cooldown_display=cooldown_display,
        ampel=resolve_ampel(preset),  # Issue #2792 S1c-4b: Ampel des Presets
    )
    return msg, alert_tz


def render_channel_texts(
    msg: AlertMessage, *, lang: Lang, location_positions: Optional[dict[str, int]] = None,
    sms_suffix: str = "", prefix: str = "",
) -> AlertChannelTexts:
    """Betreff, Mail, Telegram-Text und SMS (Limit `SMS_LIMIT`). Ein
    `sms_suffix` (amtlicher Hinweis, #2422 S4) kuerzt das Limit VOR dem
    Rendern um seine Laenge und wird angehaengt. Ein `prefix` (Test-Alarm,
    #3441) steht vor Betreff, Telegram-Text und SMS; er kuerzt das SMS-Limit
    genauso VOR dem Rendern."""
    html, plain = render_email(msg, lang=lang)
    parts = render_telegram_parts(msg, lang=lang)  # Issue #3794
    body = parts[0] if len(parts) == 1 else render_telegram(msg, lang=lang)
    limit = SMS_LIMIT - len(sms_suffix) - len(prefix)
    sms = render_sms(msg, limit=limit, location_positions=location_positions)
    # Issue #3759: dieselbe Kuerzung, Zeilen statt Leerzeichen; `[TEST]` und
    # der amtliche Hinweis je eine eigene Zeile.
    kurz = render_sms(msg, limit=limit, location_positions=location_positions,
                      telegram=True)
    kurz = (prefix.rstrip() + "\n" if prefix else "") + kurz + (
        "\n" + sms_suffix.lstrip() if sms_suffix else "")
    return AlertChannelTexts(
        subject=prefix + render_subject(msg, lang=lang), html=html, plain=plain,
        telegram_body=prefix + body,
        sms_body=prefix + sms + sms_suffix,
        telegram_parts=tuple(prefix + p for p in parts),
        telegram_kurzform=kurz,
    )


def _group_bubble(msg: AlertMessage, group: tuple, *, tz, anchor_points, lang,
                  prefix: str = "", location_tzs: Optional[dict] = None) -> TelegramBubble:
    def render() -> str:
        # Genau eine Gruppe = die erprobte Einzel-Ort-Form (#1467 S2 AG3a).
        single = _project.to_multi_point_alert_message(
            [group], tz=tz, stand_at=msg.stand_at,
            anchor_points=anchor_points,  # Issue #1737: Anker je Ort
            format_modes=msg.format_modes, indicator_keys=msg.indicator_keys,
            ampel=msg.ampel, location_tzs=location_tzs,  # Issue #3120
        )
        return prefix + render_telegram(single, lang=lang)

    return TelegramBubble(label=group[0], parse_mode="HTML", render=render)


def plan_telegram(
    msg: AlertMessage, texts: AlertChannelTexts, *, style: str,
    groups: Optional[list[tuple]] = None, tz, anchor_points: Optional[dict] = None,
    lang: Lang, prefix: str = "", location_tzs: Optional[dict] = None,
) -> TelegramPlan:
    """Kurzform hat VORRANG vor der Auffaecherung je Ort (#1467 K-6): genau
    EINE Blase ohne parse_mode = SMS-Text mit Zeilen (#3759). Mit `groups` eine HTML-Blase je
    Ort (lazy gerendert, Fehlerhaertung je Ort im Dispatcher), sonst eine.
    `prefix` (Test-Alarm, #3441) steht vor jeder Blase je Ort; die anderen
    Blasen tragen ihn bereits ueber `texts`."""
    if style == "kurzform":
        return TelegramPlan(False, [TelegramBubble("", None, lambda: texts.telegram_kurzform)])
    if groups:
        return TelegramPlan(True, [
            _group_bubble(msg, g, tz=tz, anchor_points=anchor_points, lang=lang,
                          prefix=prefix, location_tzs=location_tzs)
            for g in groups
        ])
    if len(texts.telegram_parts) > 1:
        # Issue #3794: zu langes Radar-Buendel, eine HTML-Blase je Teil.
        return TelegramPlan(True, [
            TelegramBubble(f"Teil {i}", "HTML", lambda p=p: p)
            for i, p in enumerate(texts.telegram_parts, 1)
        ])
    return TelegramPlan(False, [TelegramBubble("", "HTML", lambda: texts.telegram_body)])


@dataclass(frozen=True)
class OfficialHeaderTexts:
    source_label: str
    subject: str
    html: str
    plain: str
    _dto: list = field(repr=False, default_factory=list)
    _ac: list = field(repr=False, default_factory=list)
    _tz: object = field(repr=False, default=None)

    @property
    def sms(self) -> str:
        """Amtlicher SMS-Text, erst bei Bedarf gerendert (keine eager Komposition)."""
        from output.renderers.alert.official_alerts import (
            render_official_alert_sms_with_allclears,
        )

        return render_official_alert_sms_with_allclears(self._dto, self._ac, tz=self._tz)[0]


def official_header_texts(
    dto_notices: list, ac_notices: list, *, prefix: str, tz, lang: Lang,
) -> OfficialHeaderTexts:
    """Amtlich (Ortsvergleich): Quelle, Betreff, Mail (HTML, Klartext), SMS."""
    from services.notification_service import (
        _official_allclear_source_label, _official_mail_bodies, _official_source_url_for,
        _official_subject,
    )

    source_label = _official_allclear_source_label(dto_notices, ac_notices, lang=lang)
    source_url = _official_source_url_for(dto_notices)
    # #1233 AC-12: Betreff und Body nutzen dieselbe tz-aware Quelle.
    subject = _official_subject(dto_notices, ac_notices, prefix=prefix, tz=tz, lang=lang)
    html, plain = _official_mail_bodies(
        dto_notices, ac_notices, source_label=source_label, source_url=source_url,
        stand_at=_now_local(tz), tz=tz,
        context_label=t("versand.kontext.ortsvergleich", lang), lang=lang,
    )
    return OfficialHeaderTexts(source_label, subject, html, plain, dto_notices, ac_notices, tz)


def official_telegram_text(
    dto_notices: list, ac_notices: list, *, style: str, prefix: str,
    source_label: str, tz, lang: Lang,
) -> str:
    """Amtlich, Telegram: Kurzform = amtlicher SMS-Text (#1260 S4) mit einem
    Wertepaar je Zeile (#3760, normalisiert == SMS), sonst die reiche
    Compare-Warnvorlage."""
    from output.renderers.alert.official_alerts import (
        render_official_alert_sms_with_allclears,
    )
    from services.notification_service import _official_telegram_rich

    if style == "kurzform":
        return render_official_alert_sms_with_allclears(
            dto_notices, ac_notices, tz=tz, sep="\n")[0]
    return _official_telegram_rich(
        dto_notices, ac_notices, prefix=prefix, source_label=source_label, tz=tz, lang=lang,
    )
