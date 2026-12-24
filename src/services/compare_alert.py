"""Ortsvergleich als zweiter Consumer der Deviation-Alert-Engine.

Issue #1169 — Scheibe 2/3, Epic #1095.

`CompareAlertService` ist analog `TripAlertService` aufgebaut: pro Nutzer
instanziiert (`user_id`-Parameter, NIE ein `"default"`-Fallback), lädt
`compare_presets.json`, baut je Preset/Ort eine hartkodierte
`AlertEvaluationConfig` (B2 — editierbare UI folgt in Scheibe 3, #1170), ruft
`DeviationAlertEngine.evaluate()`, prüft Cooldown (neuer Store, keyed
`preset_id`) und Alert-State-Dedup (`entity_id = f"{preset_id}:{location_id}"`)
und versendet über `NotificationService.send_location_deviation_alert()`.

SPEC: docs/specs/modules/issue_1169_compare_alert_consumer.md
"""
from __future__ import annotations

import dataclasses
import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Optional

from app.config import Settings
from i18n import Lang, resolve_user_lang
from app.loader import load_all_locations
from providers.enrichment_health import (
    OUTCOME_OK, OUTCOME_UNAVAILABLE, PATH_ALERT_FETCH, log_enrichment_call,
)
from services import alert_channel_threshold, alert_daily_limit, alert_log
from services import alert_retry_backoff, parallel_fetch
import services.alert_urgency as alert_urgency
from services.alert_gate import check_briefing_imminent
from services.alarm_anchor_basis import aelteste_basis, kanal_basis
from services.alert_preset import _PRESET_TABLE
from services.alert_check_state import report_unit_failure
from services.briefing_slots import compare_slot_store
from services.alert_state import AlertStateService
from services.alert_channels import effective_alert_channels
from services.ampel_alarm import mit_bisherigem_wert
from services.compare_alert_channels import effective_compare_telegram_style
from services.compare_alert_guard import is_silenced
from services.compare_location_weather_source import CompareLocationWeatherSource
from app.ampel import bezug_fuer, resolve_ampel
from services.compare_preset_access import (
    load_compare_alert_presets,
    notification_service_for_preset,
)
from services.compare_slot_scheduler import due_or_raise, presets_due_for_hour
from services.compare_weather_snapshot import CompareWeatherSnapshotService
from services.deviation_alert_engine import DeviationAlertEngine
from services.notification_service import NotificationService
from services.point_weather import AlertEvaluationConfig
from services.report_config_resolver import resolve_compare_time_window
from services.throttle_store import ThrottleStore
from utils.timezone import (
    first_resolvable_tz, format_reference_at, resolve_location_tz, tz_for_coords,
)

logger = logging.getLogger("compare_alert")

# B2 (Spec): alle 12 Tabellenmetriken auf "standard" — äquivalent zu
# expand_per_metric_levels(..., display_config=None) mit allen Stufen "standard".
_STANDARD_METRIC_LEVELS: dict[str, str] = {row[0].value: "standard" for row in _PRESET_TABLE}
_DEFAULT_COOLDOWN_MINUTES = 120
# Issue #1584 Scheibe C: Hoechstalter des Δ-Ankers. Ohne aktuellen
# Briefing-Stand gibt es keinen validen Vergleichspunkt (ADR-0009) — ein
# aelterer Anker vergleicht gegen eine Vorhersage von vorgestern.
_MAX_ANCHOR_AGE = timedelta(hours=26)


def resolve_compare_anchor(snapshots, preset_id: str, location_id: str, channels) -> tuple:
    """Issue #1987 S2 (ADR-0056): Vergleichsbasis eines Ortes ueber die
    ROHEN Alarm-Kanaele -- je Kanal der neueste gueltige Stand aus
    Briefing-Anker und Kanal-Merker, davon der aelteste. Rein lesend; auch
    die Alarm-Vorschau nutzt genau diese Aufloesung (AC-10).

    Rueckgabe `(basis, vorhanden)`: `basis` als 0/1-Liste (wie `load()`),
    `vorhanden` alle geladenen Staende, Briefing-Anker zuerst."""
    briefing = next(iter(snapshots.load(preset_id, location_id)), None)
    merker = [
        next(iter(snapshots.load_alarm_anchor(preset_id, location_id, c)), None)
        for c in sorted(channels)
    ] or [None]
    now = datetime.now(timezone.utc)
    basis = aelteste_basis(
        kanal_basis(briefing, m, now=now, max_age=_MAX_ANCHOR_AGE) for m in merker
    )
    vorhanden = [p for p in (briefing, *merker) if p is not None]
    return ([basis] if basis is not None else []), vorhanden

def _aktive_alarm_katalog_ids(renderer_ids) -> set[str]:
    """Issue #3260 S2c (ADR-0127): Alarm-Katalog-IDs, die die Grundauswahl
    eines Orts-Vergleichs aktiviert -- aus denselben Quellen wie beim Trip,
    keine eigene Orte-Liste. (1) Katalog ``alert_metric_for`` -> erste ID aus
    ``_ALERT_METRIC_TO_CATALOG_ID`` (TEMPERATURE_MIN -> ``temperature_cold``);
    (2) Ampel-Felder ohne AlertMetric (z. B. UV) ueber ihre ``catalog_id``."""
    from app.metric_catalog import alert_metric_for
    from app.models import AlertMetric
    from output.renderers.compare_metric_ids import (
        FRONTEND_TO_RENDERER_METRIC_ID, katalog_paar,
    )
    from services import ampel_alarm
    from services.weather_change_detection import _ALERT_METRIC_TO_CATALOG_ID

    aktiv: set[str] = set()
    for rid in renderer_ids:
        paar = katalog_paar(rid)
        am = alert_metric_for(*paar) if paar else None
        if am is not None:
            aktiv.add(_ALERT_METRIC_TO_CATALOG_ID[AlertMetric(am)][0])
    for feld in ampel_alarm.AMPEL_FELDER:
        if feld.aktivierung is None and (
            FRONTEND_TO_RENDERER_METRIC_ID.get(feld.field) in renderer_ids
        ):
            aktiv.add(feld.catalog_id)
    return aktiv


def vergleich_alarm_groessen(preset: dict) -> dict:
    """Die Felder von ``AlertEvaluationConfig``, die bestimmen, welche Groessen
    der Alarm fuer dieses Preset prueft."""
    return {
        "metric_alert_levels": (
            (preset.get("display_config") or {}).get("metric_alert_levels")
            or _STANDARD_METRIC_LEVELS
        ),
        "display_config": CompareAlertService._display_config_from_active_metrics(preset),
        # Issue #1971: das Preset-`metric_alert_levels` ist eine TEIL-Angabe —
        # eine später eingeführte Metrik (Beginn-Alarme #1468) steht darin
        # nicht und bliebe ohne `active_metrics` (display_config=None) still.
        # Wirkt ausschliesslich in diesem Fall; sobald `active_metrics`
        # vorliegt, schliesst der #961-Backfill die Lücke wie bisher.
        "supplement_missing_levels": True,
        # Issue #2793 S2b: Abo-Ampel des Presets (ampel.template -> profil).
        "ampel": resolve_ampel(preset),
    }


def vergleich_schnee_abruf(preset: Optional[dict]) -> dict:
    """Issue #3945: ``schnee_abruf`` fuer ein Preset -- dieselbe Entscheidung
    beim Briefing-Anker und beim Alarm-Lauf."""
    from services.ampel_alarm import alarmfaehige_felder, schnee_abruf

    g = vergleich_alarm_groessen(preset or {})
    return schnee_abruf(alarmfaehige_felder(
        g["ampel"], g["display_config"], g["supplement_missing_levels"],
        g["metric_alert_levels"]))


def _gelistete_alarm_katalog_ids() -> list[str]:
    """Alle alarmrelevanten Katalog-IDs (``_ALERT_METRIC_TO_CATALOG_ID`` und
    ``AMPEL_FELDER.catalog_id``), damit z. B. ``uv_index`` explizit gelistet ist."""
    from services import ampel_alarm
    from services.weather_change_detection import _ALERT_METRIC_TO_CATALOG_ID

    ids: list[str] = []
    for cid in [c for t in _ALERT_METRIC_TO_CATALOG_ID.values() for c in t] + [
        f.catalog_id for f in ampel_alarm.AMPEL_FELDER
    ]:
        if cid not in ids:
            ids.append(cid)
    return ids


def run_deadline_from(started_at: float) -> float:
    """Issue #1539 S6: Lauf-Frist ab Laufbeginn (ADR-0038). Die Konstante wird
    zur Laufzeit aus `services.trip_alert` gelesen (dieselbe wie S3)."""
    from services import trip_alert

    return started_at + trip_alert.ALERT_RUN_DEADLINE_SECONDS


def preset_deadline(run_deadline_at: Optional[float]) -> float:
    """Issue #1539 S6: Frist je Preset (60 s wie S3), nie spaeter als die Lauf-Frist."""
    from services import trip_alert

    marke = time.monotonic() + trip_alert.FRESH_WEATHER_DEFAULT_DEADLINE_SECONDS
    return marke if run_deadline_at is None else min(marke, run_deadline_at)


class CompareAlertService:
    """Wertet frisches Wetter je Compare-Preset/Ort gegen den Δ-Anker aus und
    versendet Deviation-Alert-Mails an die Preset-Empfänger."""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        *,
        user_id: str,
        weather_source: Optional[object] = None,
        mail_sink: Optional[object] = None,
    ) -> None:
        self._settings = settings if settings else Settings().with_user_profile(user_id)
        self._user_id = user_id
        # Issue #2672: Sprache EINMAL je Dienstobjekt (Nutzer), kein Modulzustand.
        self._lang: Lang = resolve_user_lang(user_id)
        self._weather_source = weather_source or CompareLocationWeatherSource()
        self._mail_sink = mail_sink
        self._snapshot_service = CompareWeatherSnapshotService(user_id=user_id)
        # Issue #1213: gemeinsamer ThrottleStore ersetzt das In-Memory-Dict
        # + die dateibasierte `compare_alert_throttle.json`-Persistenz.
        self._throttle_store = ThrottleStore(user_id)

    def _protokolliere_unterdrueckung(
        self, preset: dict, gate_reason: str, **felder,
    ) -> None:
        """Unterdrueckungs-Protokoll des Vergleichs-Aenderungsalarms
        (Issue #2050 S3b, Szenario 10 — bis dahin schwieg dieser Pfad, Luecke
        O3). Spiegelbild des Trip-Pendants, nur mit `entity_type="compare"`.

        Die Protokollierung darf den Stapellauf NIE mitreissen: ein
        Ortsvergleich, dessen Eintrag scheitert, kostet sonst ALLE uebrigen
        Ortsvergleiche dieses Nutzers ihren Alarm (Muster `fix_1479`)."""
        preset_id = preset.get("id", "")
        try:
            alert_log.append_suppressed_entry(
                self._user_id, entity_id=preset_id, entity_type="compare",
                reason=alert_log.REASON_FORECAST_CHANGE, gate_reason=gate_reason,
                effective_channels=effective_alert_channels(
                    preset, self._settings, self._user_id,
                ),
                **felder,
            )
        except Exception as e:
            logger.error(
                "Compare-Alert: Unterdrueckungs-Protokoll fuer Preset %s "  # i18n-log
                "fehlgeschlagen (%s) — der Alarm blieb aus (Grund: %s), nur "
                "der Protokoll-Eintrag fehlt.", preset_id, e, gate_reason,
            )

    def _protokolliere_fehlende_basis(
        self, preset: Optional[dict], preset_id: str, zone, gap: str,
        reference_at: Optional[str] = None,
    ) -> None:
        """Issue #2050 Sz.12 (D-2/E-1): keine gueltige Vergleichsbasis ins
        Protokoll — je PRESET + Tag + Untergrund hoechstens einmal (nicht je
        Ort). Beruehrt weder `alert_state` noch Cooldown. Fail-soft."""
        if not preset:
            logger.warning(
                "Compare-Alert: keine gueltige Vergleichsbasis (%s) fuer Preset %s, "  # i18n-log
                "aber kein Preset uebergeben — Protokoll-Eintrag entfaellt.",
                gap, preset_id,
            )
            return
        preset_id = preset.get("id", "")
        tag = datetime.now(zone).date().isoformat() if zone else \
            datetime.now(timezone.utc).date().isoformat()
        try:
            if alert_log.has_no_reference_entry(
                self._user_id, entity_id=preset_id, entity_type="compare",
                reference_gap=gap, reference_day=tag,
            ):
                return
        except Exception as e:
            logger.error(
                "Compare-Alert: Vergleichsbasis-Entdopplung fuer Preset %s "  # i18n-log
                "fehlgeschlagen (%s)", preset_id, e,
            )
        self._protokolliere_unterdrueckung(
            preset, alert_log.REASON_NO_REFERENCE_BASIS,
            reference_gap=gap, reference_day=tag, reference_at=reference_at,
        )

    # Issue #2217: Zahl der im letzten Lauf gescheiterten Presets (Router -> failed).
    last_failed_count: int = 0
    # Issue #1405 S4b (B21): gescheiterte "unvollstaendig"-Hinweise bei
    # zugestelltem Alarm im letzten Lauf (Router -> notice_failed, partial).
    last_notice_failed: int = 0
    # Issue #1539 S0: Messung des letzten Laufs (Router -> checked/duration_s).
    last_checked_count: int = 0
    last_duration_s: float = 0.0
    # Issue #1539 S6: Lauf-Frist (absolut, monotonic); None = keine Lauf-Frist.
    _run_deadline_at: Optional[float] = None

    def check_all_compare_presets(self) -> int:
        """Kompatibilitaets-Huelle: Anzahl Preset-Laeufe mit Versand; die Zahl
        der gescheiterten Presets steht danach in ``last_failed_count``."""
        started_at = time.monotonic()
        self._run_deadline_at = run_deadline_from(started_at)
        try:
            sent, self.last_failed_count = self._check_all_counted()
        finally:
            self._run_deadline_at = None
        self.last_duration_s = time.monotonic() - started_at
        logger.info(
            f"compare_alert: Lauf beendet nach {self.last_duration_s:.3f}s fuer "
            f"user_id={self._user_id} (checked={self.last_checked_count} "
            f"alerts_sent={sent} failed={self.last_failed_count})"
        )
        return sent

    def _check_all_counted(self) -> tuple[int, int]:
        """Prüft alle Compare-Presets dieses Nutzers und versendet Alarme.

        Issue #1170 (Adversary F001): ALLE gleichzeitig betroffenen Orte
        EINES Presets werden in EINER gebündelten Mail zusammengefasst statt
        je Ort einzeln versendet — unverändert für JEDEN Kanal, für den KEINE
        Schwelle die Orte unterschiedlich behandelt (Normalfall).

        Issue #1461 S3b-2b: hat ein Nutzer für einen Kanal eine Schwelle
        gesetzt, die bei unterschiedlich dringlichen Orten NICHT alle Orte
        gleich behandelt, teilt sich dieser eine Preset-Lauf in mehrere
        Versand-Aufrufe — je Kanal-Gruppe mit IDENTISCHER Ortsliste einen.
        Kanäle mit identischer Ortsliste bleiben weiterhin gebündelt (Team-
        Lead-Korrektur: eine Gruppierung nach der Dringlichkeit selbst hätte
        das ohne jede gesetzte Schwelle bereits verdoppelt — Regress-Test
        `test_ac1_zwei_orte_unterschiedlicher_dringlichkeit_ohne_schwelle_bleibt_ein_versand`).

        Returns:
            Anzahl der Preset-Läufe mit ≥1 tatsächlich zugestelltem Versand —
            EINE je Preset-Lauf, unabhängig davon, wie viele Kanal-Gruppen
            dieser Lauf intern erzeugt hat.
        """
        failed = 0
        self.last_notice_failed = 0  # Issue #1405 S4b: Reset je Lauf
        presets = self._load_presets()
        self.last_checked_count = len(presets)
        if not presets:
            return 0, 0

        all_locations = {loc.id: loc for loc in load_all_locations(user_id=self._user_id)}
        sent = 0

        for preset in presets:
            try:
                if self._check_one_preset(preset, all_locations):
                    sent += 1
            except Exception:
                # Issue #2217: ein kaputtes Preset reisst die Folge-Presets nicht mit.
                report_unit_failure("Compare-Alarmlauf", preset.get("id", ""))
                failed += 1

        return sent, failed

    def _check_one_preset(self, preset: dict, all_locations: dict) -> bool:
        """Prueft EIN Preset des Abweichungs-Alarmlaufs; True bei Versand.

        Issue #2217: aus der Schleife herausgeloest, damit der Schutz je Preset
        am Aufruf sitzt -- NICHT um die Ruhezeit-Pruefung (#1479).
        """
        preset_id = preset.get("id", "")
        location_ids = preset.get("location_ids") or []
        if not preset_id or not location_ids:
            return False

        # Issue #1467 S2 AG6: pausierte/archivierte Ortsvergleiche
        # verhalten sich, als gaebe es sie nicht (PO-Vorgabe). Der Riegel
        # sitzt bewusst GANZ vorne — vor Sperrzeit, Tageslimit, Ruhezeit
        # und vor jedem Wetterabruf (AC-20b): ein stillgelegter Vergleich
        # darf weder Abruf-Kontingent noch Laufzeit kosten. Die Regel
        # steht nur im geteilten Baustein (AC-28), nie hier inline.
        if is_silenced(preset):
            logger.debug(f"Compare-Alert skipped: preset {preset_id} is paused/archived")
            return False

        # Issue #1213 (AC-4): `None`/fehlend muss VOR dem Store-Aufruf auf
        # denselben Default wie der Trip-Pfad aufgelöst werden — `.get(key,
        # default)` griff nur, wenn der Key ganz fehlte, nicht bei explizitem
        # `None` (heutiger Bug: Compare lief dadurch ungedrosselt).
        cooldown_minutes = preset.get("alert_cooldown_minutes")
        if cooldown_minutes is None:
            cooldown_minutes = _DEFAULT_COOLDOWN_MINUTES
        now = datetime.now(timezone.utc)
        if self._throttle_store.is_throttled("compare_preset", preset_id, cooldown_minutes, now):
            logger.debug(f"Compare-Alert cooldown active for preset {preset_id}")
            # Issue #2050 S3b (Szenario 10, AC-6).
            self._protokolliere_unterdrueckung(
                preset, alert_log.REASON_COOLDOWN,
            )
            return False

        # Issue #1726: die Konfiguration entsteht VOR der Tageslimit-Frage,
        # weil sie die Ortszone traegt — Ruhezeit, Zaehler und Engine
        # benutzen danach DIESELBE Aufloesung. Reine Vorverlegung eines
        # seiteneffektfreien Erbauers, kein Verhaltenswechsel.
        config = self._build_eval_config(preset, cooldown_minutes, all_locations)

        # Issue #1213 (AC-6): Compare an dieselbe Tageslimit-Prüfung
        # anbinden wie der Trip-Pfad (Epic #1067 Slice 3, #1070).
        # Issue #1555: reason="forecast_change" reserviert einen Anteil für NowCast.
        if not alert_daily_limit.is_allowed(
            self._user_id, now, config.zone, reason="forecast_change",
        ):
            logger.debug(f"Compare-Alert suppressed: daily limit reached for preset {preset_id}")
            # Issue #2050 S3b (Szenario 10, AC-7).
            self._protokolliere_unterdrueckung(
                preset, alert_log.REASON_DAILY_LIMIT,
            )
            return False

        # Issue #1467 S2 AG2: Ruhezeit VOR den Wetterabruf ziehen — bisher
        # prüfte nur die Engine (`DeviationAlertEngine.evaluate()`), NACH
        # dem Fetch in `_detect_triggered_locations()`. Muster übernommen aus
        # `compare_official_alert.py:105-113`. Dieselbe geteilte Funktion
        # wie dort (`DeviationAlertEngine.is_quiet_hours`) — keine zweite
        # Fassung. Sperrzeit/Tageslimit oben wurden nur GELESEN, hier wird
        # ebenfalls nur gelesen: kein Zähler wird durch den Riegel veraendert.
        #
        # Issue #1479 (Wurzel-Härtung): der Behelfs-Schutz aus AG2
        # (`try/except` + Protokollzeile + Neutralisieren von
        # `config.quiet_from`/`config.quiet_to` vor der Weitergabe an
        # `DeviationAlertEngine.evaluate()`) ist hier entfallen. Ein
        # unbrauchbarer Ruhezeit-Wert wird jetzt in der geteilten Funktion
        # selbst abgefangen und protokolliert — auch beim zweiten,
        # Preset-internen Aufruf in `evaluate()`
        # (`deviation_alert_engine.py:243`), weshalb das Neutralisieren
        # überflüssig wurde. Kein eigener `try/except` an dieser
        # Aufrufstelle: der Schutz gehört in den geteilten Baustein
        # (ADR-0021), nicht in eine vierte Kopie.
        quiet_hours_active = DeviationAlertEngine.is_quiet_hours(
            now, config.quiet_from, config.quiet_to, config.zone,
            context_label=preset_id,
        )
        if quiet_hours_active:
            logger.debug(f"Compare-Alert quiet hours active for preset {preset_id}")
            # Issue #2050 S3b (Szenario 10, AC-8).
            self._protokolliere_unterdrueckung(
                preset, alert_log.REASON_QUIET_HOURS,
            )
            return False

        # Issue #1594: steht das geplante Briefing dieses Vergleichs
        # unmittelbar bevor und wurde es noch nicht versucht, waere dieser
        # Alarm eine Doppel-Meldung. Zusaetzliche, rein lesende Stufe nach
        # der Ruhezeit und VOR dem Wetterabruf. Die Faelligkeit wird GEFRAGT —
        # `presets_due_for_hour` prueft `is_silenced`, `end_date`,
        # `weekly` und die Slot-Schalter selbst, ein Preset ohne geplantes
        # Briefing faellt dadurch von allein aus der Sperre (AC-7).
        if check_briefing_imminent(
            user_id=self._user_id, entity_id=preset_id, entity_type="compare",
            now=now, zone=config.zone,
            # Issue #1777: Fenster + abgeschlossener Vermerk (is_recorded).
            briefing_due_at=lambda moment, store=compare_slot_store(self._user_id): due_or_raise(
                presets_due_for_hour([preset], all_locations, moment, store=store)
            ),
        ):
            logger.debug(f"Compare-Alert briefing imminent for preset {preset_id}")
            return False

        # Issue #1584 Scheibe C: das Tagesfenster dieses Presets kommt aus
        # DERSELBEN Quelle wie Anzeige und Versand (ADR-0035) und wird an
        # den Wetterabruf durchgereicht — der Frisch-Abruf bekommt damit
        # denselben Zuschnitt wie der beim Report-Versand geschriebene
        # Δ-Anker (`scheduler_dispatch_service._write_compare_alert_snapshots`).
        day_window = resolve_compare_time_window(preset)

        triggered = self._detect_triggered_locations(
            preset_id, location_ids, all_locations, config, day_window,
            preset=preset,
        )
        if not triggered:
            return False

        # Issue #1452: Versandobjekt erst NACH der Detect-Phase bauen — die
        # Warnung bei fehlendem `mail_to` gehört an die Stelle, an der ein
        # Versand tatsächlich anstünde (sonst Log-Rauschen je Leerlauf).
        notification_service = self._notification_service_for(preset)
        location_positions = self._location_positions(location_ids, all_locations)
        telegram_style = effective_compare_telegram_style(preset)
        thresholds = preset.get("alert_channel_thresholds")

        # Issue #1461 S3b-2b (AC-3, Schleifen-Falle — Team-Lead-Korrektur):
        # das Kanal-Set (`config.channels`) entsteht einmal je PRESET,
        # aber jeder Ort kann eine EIGENE Dringlichkeit ausloesen. Nicht
        # nach Dringlichkeit gruppieren (das erzeugt einen zweiten Versand
        # schon dann, wenn zwei Orte verschieden dringlich sind — auch
        # OHNE gesetzte Schwelle, Regress auf AC-1: aus einer Mail werden
        # zwei, ohne dass der Nutzer etwas eingestellt hat). Stattdessen:
        # je KANAL die Ortsliste bestimmen, die dessen Schwelle (an der
        # EIGENEN Dringlichkeit jedes Ortes gemessen) erreicht, dann
        # Kanaele mit IDENTISCHER Ortsliste zu einem gemeinsamen Versand
        # buendeln. Ohne gesetzte Schwelle haben alle Kanaele dieselbe
        # (volle) Ortsliste -> genau EIN Aufruf mit allen Kanaelen, byte-
        # identisch zum Verhalten vor dieser Scheibe.
        entity_by_id = {t["entity_id"]: t for t in triggered}
        below_threshold_all: set[str] = set()
        #
        # Issue #1895 S2: die Kanalmenge entsteht METRIK-BEWUSST JE ORT —
        # erst hier liegt `t["changes"]` vor. `_build_eval_config` kennt
        # die ausloesenden Metriken noch nicht und liefert weiter nur den
        # preset-weiten Startwert (AC-11/AC-16). Seit Issue #2795 wird
        # `alert_metric_channels` ignoriert: das Ergebnis je Ort ist identisch
        # mit `config.channels` (Kanal-Tabelle, fuer alle Metriken gleich).
        kanaele_je_ort = {
            t["entity_id"]: self._kanaele_fuer_ort(preset, config, t)
            for t in triggered
        }
        # AC-17: die Vorbelegung muss auch Kanaele abdecken, die ERST
        # durch einen Metrik-Eintrag hinzukommen — sonst wirft die
        # Zuweisung unten `KeyError` und der GANZE Vergleichs-Alarm
        # dieses Ortes faellt aus.
        alle_kanaele: set[str] = set(config.channels)
        for _ort_kanaele in kanaele_je_ort.values():
            alle_kanaele |= _ort_kanaele
        ids_by_channel: dict[str, list[str]] = {c: [] for c in alle_kanaele}
        for t in triggered:
            ort_kanaele = kanaele_je_ort[t["entity_id"]]
            t_urgency = alert_urgency.urgency_from_changes(t["changes"])
            allowed, suppressed = alert_channel_threshold.split_by_threshold(
                ort_kanaele, t_urgency, thresholds,
            )
            below_threshold_all |= suppressed
            for c in allowed:
                ids_by_channel[c].append(t["entity_id"])

        # Kanaele mit identischer (Reihenfolge-unabhaengiger) Ortsliste
        # teilen sich EINEN Versand-Aufruf.
        groups_by_ids: dict[tuple, set[str]] = {}
        for channel, ids in ids_by_channel.items():
            if not ids:
                continue
            key = tuple(sorted(ids))
            groups_by_ids.setdefault(key, set()).add(channel)

        delivered_all: set[str] = set()
        reachable_all: set[str] = set()
        # Issue #1701 (S2b, D5): ueber alle Dringlichkeits-Gruppen hinweg
        # gesammelt, analog `delivered_all`/`reachable_all`.
        blocked_reason_codes_all: dict[str, str] = {}
        outcomes: list[str] = []
        im_backoff = 0
        finalized_ids: set[str] = set()
        failed_ids: set[str] = set()
        # Issue #1987 S2: deterministische Gruppenfolge (nicht Set-Iteration),
        # damit Versand und Merker-Schreiben reproduzierbar sind.
        for ids_key, channels in sorted(
            groups_by_ids.items(), key=lambda kv: (kv[0], sorted(kv[1])),
        ):
            group = [entity_by_id[eid] for eid in ids_key]
            # Issue #1405 S1 (ADR-0086): Backoff je EREIGNIS (Ort + Metrik/
            # Abschnitt), nicht je Gruppe -- eine Gruppe, die nach einer
            # Teilzustellung schrumpft, behaelt so ihren Backoff (AC-11).
            # Uebersprungen wird nur, wenn ALLE ihre Ereignisse im Backoff sind.
            if all(
                alert_retry_backoff.backoff_active(self._throttle_store, "compare_preset", fp)
                for fp in self._retry_fps(preset_id, group)
            ):
                im_backoff += 1
                continue
            entities = [(t["loc"].name, [t["fresh_point"]], t["changes"]) for t in group]
            # Issue #1916 (AC-4): Referenz-Zeitpunkt des ERSTEN Ortes
            # dieser Buendel-Gruppe -- analog zur `alert_tz`-Herleitung in
            # `NotificationService.send_multi_location_deviation_alert()`
            # (`entities[0]`). Die Compare-eigene Snapshot-Quelle
            # (`CompareWeatherSnapshotService`) bleibt dabei unveraendert
            # (AC-13); nur ihr bereits geladener `fetched_at`-Wert wird
            # hier zusaetzlich formatiert durchgereicht.
            # Issue #3120: Orts-Zeitzone (Orts-Einstellung vor Koordinaten) --
            # die des ersten Ortes fuer `reference_at`/„Stand", je Ort fuer
            # dessen Stundenzeilen.
            first_loc = group[0]["loc"]
            first_tz = resolve_location_tz(first_loc) or tz_for_coords(
                first_loc.lat, first_loc.lon
            )
            location_tzs = {
                t["loc"].name: z for t in group if (z := resolve_location_tz(t["loc"]))
            }
            reference_at = None
            first_anchor_fetched_at = group[0].get("anchor_fetched_at")
            if first_anchor_fetched_at is not None:
                if first_anchor_fetched_at.tzinfo is None:
                    first_anchor_fetched_at = first_anchor_fetched_at.replace(
                        tzinfo=timezone.utc
                    )
                reference_at = format_reference_at(
                    first_anchor_fetched_at, first_tz, lang=self._lang,
                )
            notif_result = notification_service.send_multi_location_deviation_alert(
                entities=entities,
                effective_channels=channels,
                mail_sink=self._mail_sink,
                location_positions=location_positions,
                # Issue #1467 S2, Korrektur K-5: der Kurzstil-Schalter (#1260)
                # wirkte auf genau diesem Versandweg bisher gar nicht. Gelesen
                # wird er ueber DENSELBEN Aufloeser wie beim amtlichen
                # Ortsvergleich-Alarm (ADR-0021, keine zweite Fassung).
                telegram_style=telegram_style,
                reference_at=reference_at,
                tz=first_tz,
                location_tzs=location_tzs,
                # Issue #2792 S1c-4a: Preset durchreichen (Wirkung erst in 4b).
                preset=preset,
                # Issue #1737: ALTE Reihe je Ort. Ein Orts-Vergleich kennt noch
                # keine ROH/EINFACH-Einstellung je Kanal (Datenmodell-Konvergenz,
                # Epic #2345) -> kein `display_config`, Stundenzeilen in ROH.
                anchor_points={
                    t["loc"].name: t["anchor_point"] for t in group if t.get("anchor_point")
                },
            )
            delivered_all |= set(notif_result.delivered_channels)
            self._schreibe_alarm_anker(preset_id, group, notif_result.delivered_channels)
            # Issue #1405 S4b (B21): Hinweis-Fehlschlag bei zugestelltem Alarm
            # -> notice_failed des Laufs; Backoff/Protokoll bleiben unberuehrt.
            if notif_result.delivered_channels:
                self.last_notice_failed += len(notif_result.notice_failures)
            reachable_all |= set(notif_result.attempted_channels)
            blocked_reason_codes_all.update(notif_result.blocked_reason_codes)
            outcomes.append(notif_result.delivery_outcome)
            if notif_result.delivery_outcome in alert_retry_backoff.BOOKING_OUTCOMES:
                finalized_ids |= set(ids_key)
            elif notif_result.delivery_outcome == alert_retry_backoff.TRANSPORT_FAILED:
                failed_ids |= set(ids_key)
        if im_backoff and not outcomes:
            return False  # alle Gruppen im Backoff: kein Versuch, kein Eintrag
        self._settle_retry_backoffs(preset_id, entity_by_id, finalized_ids, failed_ids)
        finalized = [entity_by_id[eid] for eid in finalized_ids]

        # Issue #1459: der Ortsvergleich protokollierte bisher gar nicht
        # (B1). Seit #1467 S1 traegt der Eintrag die Preset-Kennung im
        # gemeinsamen Feld `entity_id`, unterschieden durch `entity_type`.
        # Issue #1461 S3b-2b: EIN Protokoll-Eintrag je Preset-Lauf (D1),
        # unabhaengig davon wie viele Dringlichkeits-Gruppen oben gesendet
        # wurden — `effective_channels` bleibt das ROHE Opt-in
        # (`config.channels`), nur der tatsaechliche Versand wurde gefiltert
        # (rote Linie #638).
        alle_changes = [c for t in triggered for c in t["changes"]]
        # Issue #2050 S6 (E-1): Ereigniszeit/Messpunkt nur, wenn ALLE
        # gebuendelten Aenderungen bzw. Orte uebereinstimmen
        # (`unique_or_none`) -- Abweichungszweig kennt strukturell keine
        # Vorwarnzeit und kein Ereignisende (analog Trip).
        _e1_event_at_dt = alert_log.unique_or_none(
            c.occurred_at for c in alle_changes
        )
        _e1_event_at = (
            _e1_event_at_dt.isoformat() if _e1_event_at_dt is not None else None
        )
        _e1_loc_id = alert_log.unique_or_none(t["loc"].id for t in triggered)
        _e1_measurement_point = (
            {"location_id": _e1_loc_id} if _e1_loc_id is not None else None
        )
        _e1_reference_at_dt = alert_log.unique_or_none(
            t["anchor_fetched_at"] for t in triggered
        )
        _e1_reference_at = (
            _e1_reference_at_dt.isoformat() if _e1_reference_at_dt is not None else None
        )
        _e1_source = alert_log.unique_or_none(
            t["anchor_provider"] for t in triggered
        )
        alert_log.append_entry(
            self._user_id, entity_id=preset_id, entity_type="compare",
            changes_count=len(alle_changes),
            severity=alert_urgency.urgency_from_changes(alle_changes),
            metrics=alert_log.register_pairs_from_changes(alle_changes),
            reason=alert_log.REASON_FORECAST_CHANGE,
            effective_channels=config.channels,
            sent_channels=sorted(delivered_all),
            reachable_channels=sorted(reachable_all),
            below_threshold_channels=below_threshold_all,
            blocked_reason_codes=blocked_reason_codes_all,
            event_at=_e1_event_at,
            measurement_point=_e1_measurement_point,
            reference_at=_e1_reference_at,
            source=_e1_source,
        )
        if not finalized:
            return False

        self._finalize_triggered_state(finalized)
        # Eine gescheiterte Gruppe darf ihren Retry nicht an der Preset-
        # Sperrzeit verlieren: dann keine Sperrzeit (zugestellte Orte sind
        # finalisiert und loesen nicht erneut aus).
        if alert_retry_backoff.TRANSPORT_FAILED not in outcomes:
            self._throttle_store.record("compare_preset", preset_id, now)
        alert_daily_limit.increment(self._user_id, now, config.zone)
        return bool(delivered_all)

    @staticmethod
    def _location_positions(location_ids: list[str], all_locations: dict) -> dict[str, int]:
        """Ortsname → 1-basierte Position in der KONFIGURIERTEN Ortsliste des
        Presets (Issue #1467 S2 AG3b, PO E2).

        Quelle der Reihenfolge ist ausdruecklich `preset["location_ids"]` und
        NICHT die Trefferreihenfolge — dieselbe Reihenfolge, in der die
        Vergleichs-E-Mail ihre Ortsspalten fuehrt. Die Zuordnung deckt ALLE
        Orte des Presets ab, auch die, die diesmal nicht ausgeloest haben:
        sonst verschoeben sich die Zahlen von Lauf zu Lauf.

        Korrektur-Runde 2026-08-04 (K-4, PO woertlich): "die nummer soll
        immer die Reihenfolge darstellen. Wenn ein Ort geloescht wird, ruecken
        die anderen nach." Gezaehlt wird deshalb nur ueber die AUFLOESBAREN
        Orte — eine Kennung ohne gespeicherten Ort (Nutzer hat ihn geloescht)
        zaehlt NICHT mehr mit, die folgenden ruecken auf. Die fruehere
        Zusicherung "nicht aufloesbare Kennungen behalten ihre Position" ist
        damit hinfaellig: sie hinterliess eine Luecke, die auf einen Ort
        zeigte, den der Empfaenger in seiner Liste gar nicht mehr findet.

        Unveraendert bleibt die andere Art von Luecke: ein Ort, der NOCH in
        der Liste steht und diesmal nur nicht ausgeloest hat, zaehlt mit —
        seine Zahl bleibt vergeben, die folgenden ruecken NICHT auf."""
        positions: dict[str, int] = {}
        index = 0
        for location_id in location_ids:
            loc = all_locations.get(location_id)
            if loc is None:
                continue
            index += 1
            positions[loc.name] = index
        return positions

    def _detect_triggered_locations(
        self, preset_id: str, location_ids: list[str], all_locations: dict, config,
        day_window: tuple[int, int], preset: Optional[dict] = None,
    ) -> list[dict]:
        """Wertet jeden Ort des Presets gegen den Δ-Anker aus (Detect-Phase,
        kein Versand). Sammelt alle Treffer für den nachfolgenden gebündelten
        Versand (Issue #1170).

        #1539 S6: vorbereiten seriell, NUR der Frisch-Abruf parallel, bewerten
        seriell -- alles Schreibende im Hauptfaden, in Eingabereihenfolge."""
        plan: list[tuple[str, Optional[dict]]] = []
        for location_id in location_ids:
            loc = all_locations.get(location_id)
            if loc is None:
                logger.warning(
                    f"Compare-Alert: Ort {location_id} nicht aufloesbar fuer Preset {preset_id}"  # i18n-log
                )
                continue
            try:
                plan.append((location_id, self._vorbereite_ort(
                    preset_id, location_id, loc, config, day_window, preset=preset,
                )))
            except Exception as e:
                self._ort_gescheitert(preset_id, location_id, e)
        outcomes = iter(parallel_fetch.fetch_ordered(
            [a for _, a in plan if a is not None], self._abruf,
            provider="open_meteo", deadline_at=preset_deadline(self._run_deadline_at),
        ))
        triggered: list[dict] = []
        for location_id, auftrag in plan:
            entry, grund = None, None
            if auftrag is not None:  # None: Anker zu alt, kein Abruf (wie bisher OK)
                entry, grund = self._auswerten(preset_id, auftrag, next(outcomes), config)
            if grund is not None:
                self._ort_gescheitert(preset_id, location_id, grund)
                continue
            log_enrichment_call(
                PATH_ALERT_FETCH, OUTCOME_OK,
                unit=f"{self._user_id}/{preset_id}/{location_id}",
            )
            if entry is not None:
                triggered.append(entry)
        return triggered

    def _auswerten(self, preset_id: str, auftrag: dict, out, config) -> tuple:
        """Phase 3 je Ort: `(Treffer|None, Fehlergrund|None)`; `skipped` ist nie still."""
        if out.error is not None or out.skipped:
            return None, out.error if out.error is not None else f"skipped ({out.skipped})"
        try:
            return self._bewerte_ort(preset_id, auftrag, out.value, config), None
        except Exception as e:
            return None, e

    def _ort_gescheitert(self, preset_id: str, location_id: str, grund) -> None:
        """Teilausfall EINES Ortes: laut loggen und buchen, die anderen laufen weiter."""
        logger.error(f"Compare-Alert check failed for {preset_id}/{location_id}: {grund}")
        log_enrichment_call(
            PATH_ALERT_FETCH, OUTCOME_UNAVAILABLE,
            unit=f"{self._user_id}/{preset_id}/{location_id}",
        )

    def _evaluate_one_location(
        self, preset_id: str, location_id: str, loc, config,
        day_window: tuple[int, int], preset: Optional[dict] = None,
    ) -> Optional[dict]:
        """Serielle Δ-Auswertung EINES Ortes aus denselben Teilen wie der
        parallele Lauf (#1539 S6): vorbereiten -> Frisch-Abruf -> bewerten."""
        auftrag = self._vorbereite_ort(
            preset_id, location_id, loc, config, day_window, preset=preset,
        )
        if auftrag is None:
            return None
        return self._bewerte_ort(preset_id, auftrag, self._abruf(auftrag), config)

    def _abruf(self, auftrag: dict):
        """Worker (#1539 S6): NUR der Frisch-Abruf, kein geteilter Zustand."""
        loc = auftrag["loc"]
        return self._weather_source.fetch(
            auftrag["location_id"], loc.lat, loc.lon,
            auftrag["start_hour"], auftrag["end_hour"], **auftrag["zusatz"],
        )

    def _vorbereite_ort(
        self, preset_id: str, location_id: str, loc, config,
        day_window: tuple[int, int], preset: Optional[dict] = None,
    ) -> Optional[dict]:
        """Phase 1 (Hauptfaden): Anker laden, fehlende Basis protokollieren,
        Abruf-Parameter bilden. `None`, wenn der Ort ohne Abruf ausfaellt."""
        # Issue #1987 S2: Basis je Kanal der ROHEN `config.channels`, davon
        # die aelteste; ohne gueltigen Stand wie bisher too_old/missing.
        cached, vorhanden = resolve_compare_anchor(
            self._snapshot_service, preset_id, location_id, config.channels,
        )
        if not cached and vorhanden:
            self._anchor_too_old(vorhanden[0], preset_id, location_id)  # Warn-Log
            ankerzeit = vorhanden[0].fetched_at
            if ankerzeit.tzinfo is None:  # Hausnorm #1345: naiv = UTC
                ankerzeit = ankerzeit.replace(tzinfo=timezone.utc)
            self._protokolliere_fehlende_basis(
                preset, preset_id, config.zone, "too_old", ankerzeit.isoformat(),
            )
            return None
        if not cached:  # bisher "Bootstrap": der Waechter ist blind (#2050 Sz.12)
            self._protokolliere_fehlende_basis(
                preset, preset_id, config.zone, "missing",
            )
        start_hour, end_hour = day_window
        # Issue #1661 (B2): traegt der Anker einen Tagesbezug, holt der
        # Frisch-Abruf DENSELBEN Kalendertag — sonst misst das Δ den
        # Tagesunterschied statt der Vorhersage-Aenderung (Abend-Slot-Preset:
        # Anker beschreibt morgen, der Check laeuft heute). Die Weitergabe ist
        # bewusst KONDITIONAL: ohne Anker-Datum (Morgen-Slot, Altbestand) gibt
        # es nichts abzugleichen, und eine bedingungslose Uebergabe braeche
        # jede Quelle ohne dieses Schluesselwort ohne fachlichen Gewinn.
        # `_anchor_too_old` laeuft unveraendert davor (B3) — Alter und
        # Tagesbezug sind zwei unabhaengige Fragen.
        anchor_target_date = cached[0].target_date if cached else None
        # Issue #1991 (AC-6, N2-Nachbesserung): `elevation_m` wird
        # BEDINGUNGSLOS uebergeben -- das `LocationWeatherSource.fetch`-
        # Protocol (services/point_weather.py:84) traegt den Parameter
        # ohnehin. Eine konditionale Weitergabe wuerde eine Implementierung
        # ohne den Parameter still ohne Hoehe weiterlaufen lassen -- genau
        # der Fehler, den dieses Ticket beseitigt.
        zusatz = {"elevation_m": loc.elevation_m, "user_id": self._user_id,
                  **vergleich_schnee_abruf(preset)}
        if anchor_target_date is not None:
            zusatz["target_date"] = anchor_target_date
        return {"location_id": location_id, "loc": loc, "cached": cached,
                "start_hour": start_hour, "end_hour": end_hour, "zusatz": zusatz}

    def _bewerte_ort(
        self, preset_id: str, auftrag: dict, fresh_point, config,
    ) -> Optional[dict]:
        """Phase 3 (Hauptfaden): Δ-Auswertung ohne Versand/State-Update (das
        übernimmt `_finalize_triggered_state()` NUR für tatsächlich versendete
        Treffer, Issue #1170)."""
        loc, cached = auftrag["loc"], auftrag["cached"]
        # Issue #3944: Ortshoehe = Bezug der relativen Grenzen (auch Stundenzeilen).
        fresh_point = dataclasses.replace(fresh_point, bezug_m=bezug_fuer(loc))
        entity_id = f"{preset_id}:{auftrag['location_id']}"
        state_svc = AlertStateService(user_id=self._user_id)
        alert_state = state_svc.load(entity_id)

        engine = DeviationAlertEngine()
        result = engine.evaluate(
            cached=cached, fresh=[fresh_point], config=config, alert_state=alert_state
        )
        if not result.triggered:
            return None

        return {
            "loc": loc,
            "fresh_point": fresh_point,
            "changes": result.changes,
            "entity_id": entity_id,
            "state_svc": state_svc,
            "alert_state": alert_state,
            # Issue #1916 (AC-4): Referenz-Zeitpunkt der Compare-eigenen
            # Snapshot-Quelle (`CompareWeatherSnapshotService`) fuer den
            # Alarm-Footer -- `None`, wenn kein Anker geladen wurde
            # (Bootstrap-Fall, `cached=[]`).
            "anchor_fetched_at": cached[0].fetched_at if cached else None,
            # Issue #2050 S6 (E-1): Rohwert-Quelle desselben Ankers, additiv
            # mitgefuehrt -- fuer `alert_log.append_entry(source=...)`.
            "anchor_provider": cached[0].provider if cached else None,
            # Issue #1737: die ALTE Reihe dieses Ortes fuer die Stundenzeilen.
            "anchor_point": cached[0] if cached else None,
        }

    def _schreibe_alarm_anker(self, preset_id: str, group: list[dict], delivered) -> None:
        """Issue #1987 S2: je Ort DIESER Gruppe und je in DIESER Gruppe
        zugestelltem Kanal den Kanal-Merker schieben. Fail-soft und nach dem
        Versand: Gedaechtnis, Backoff, Protokoll, Throttle bleiben unberuehrt.
        `target_date`: das des Frischpunkts, sonst das der Basis (nie erfunden)."""
        for t in group:
            punkt = t["fresh_point"]
            basis = t.get("anchor_point")
            if punkt.target_date is None and basis is not None:
                punkt = dataclasses.replace(punkt, target_date=basis.target_date)
            punkt = mit_bisherigem_wert(punkt, basis)  # Issue #3945
            for channel in sorted(delivered):
                try:
                    self._snapshot_service.save_alarm_anchor(
                        preset_id, t["loc"].id, punkt, channel,
                    )
                except Exception as e:  # noqa: BLE001 -- Zustellung bleibt gueltig
                    logger.error(
                        "Compare-Alarm-Merker %s/%s/%s nicht geschrieben: %s",  # i18n-log
                        preset_id, t["loc"].id, channel, e,
                    )

    @staticmethod
    def _anchor_too_old(anchor, preset_id: str, location_id: str) -> bool:
        """Issue #1584 Scheibe C: ein Δ-Anker aelter als 26 h taugt nicht mehr
        als Vergleichspunkt (ADR-0009 — kein Vergleichsanker ohne Briefing).

        Der Anker wird dabei BEWUSST nicht neu geschrieben (das verkuerzte die
        Δ-Wache auf den Alarm-Takt); der naechste regulaere Report-Versand
        stellt ihn ueber `_write_compare_alert_snapshots()` wieder her. Ebenso
        bewusst wird WEDER `alert_state` NOCH der Cooldown angefasst — sonst
        gaelte die Aenderung als gemeldet und aus der zeitweiligen
        Unterdrueckung wuerde Dauerstille (Spec AC-7).

        Die Pruefung sitzt hier und nicht in der geteilten
        `DeviationAlertEngine`: die Anker-Frische haengt am Versandrhythmus des
        jeweiligen Ortsvergleichs, ist also Compare-eigene Politik (ADR-0021).
        """
        fetched_at = anchor.fetched_at
        if fetched_at.tzinfo is None:
            # Hausnorm #1345: naive Zeitstempel sind UTC.
            fetched_at = fetched_at.replace(tzinfo=timezone.utc)
        age = datetime.now(timezone.utc) - fetched_at
        if age <= _MAX_ANCHOR_AGE:
            return False
        logger.warning(
            "Compare-Alert: Delta-Anker fuer Preset %s / Ort %s ist %.1f h alt "
            "(Grenze %.0f h) — kein Aenderungsalarm bis zum naechsten Briefing-Versand",
            preset_id, location_id,
            age.total_seconds() / 3600, _MAX_ANCHOR_AGE.total_seconds() / 3600,
        )
        return True

    @staticmethod
    def _retry_fps(preset_id: str, group: list[dict]) -> list[str]:
        """Issue #1405 S1: ein Fingerabdruck je Ereignis (Ort + Metrik/Abschnitt)."""
        return [
            alert_retry_backoff.event_fingerprint(
                preset_id, [f"{t['loc'].id}/{c.metric}:{c.segment_id}"],
            )
            for t in group for c in t["changes"]
        ]

    def _settle_retry_backoffs(
        self, preset_id: str, entity_by_id: dict, finalized_ids: set, failed_ids: set,
    ) -> None:
        """Gebuchte Orte: Backoff ihrer Ereignisse loeschen; Orte, die nur in
        gescheiterten Gruppen standen: Backoff setzen (Issue #1405 S1)."""
        for eid in finalized_ids | failed_ids:
            outcome = (
                alert_retry_backoff.DELIVERED if eid in finalized_ids
                else alert_retry_backoff.TRANSPORT_FAILED
            )
            for fp in self._retry_fps(preset_id, [entity_by_id[eid]]):
                alert_retry_backoff.settle(self._throttle_store, "compare_preset", fp, outcome)

    def _finalize_triggered_state(self, triggered: list[dict]) -> None:
        """Alert-State-Update nach ERFOLGREICHEM gebündeltem Versand — pro
        Ort (Cooldown bleibt preset-weit, s. Aufrufer)."""
        now_iso = datetime.now(timezone.utc).isoformat()
        for entry in triggered:
            alert_state = entry["alert_state"]
            for change in entry["changes"]:
                key = f"{change.metric}:{change.segment_id}"
                alert_state[key] = {
                    "last_reported_value": float(change.new_value), "reported_at": now_iso,
                }
            entry["state_svc"].save(entry["entity_id"], alert_state)

    def _kanaele_fuer_ort(self, preset: dict, config, t: dict) -> set[str]:
        """Issue #1895 S2 (AC-11/AC-16/AC-17): Kanalmenge DIESES Ortes —
        dieselbe geteilte Aufloesung wie preset-weit (ADR-0021), zusaetzlich
        mit den rohen Summary-Keys der tatsaechlich ausloesenden Aenderungen.
        Ohne ausloesende Metrik bleibt es beim preset-weiten Satz."""
        metriken = [c.metric for c in (t.get("changes") or [])]
        if not metriken:
            return set(config.channels)
        return effective_alert_channels(
            preset, self._settings, self._user_id, metrics=metriken,
        )

    def _build_eval_config(
        self, preset: dict, cooldown_minutes, all_locations: dict,
    ) -> AlertEvaluationConfig:
        """B2-Defaults, vorwärtskompatible Overrides via `preset.get(feld, DEFAULT)`.

        Issue #1467 S2 AG4: die Kanalliste war hier fest `{"email"}` verdrahtet —
        der Telegram-/SMS-Schalter im Alarme-Tab (`AlertChannelPicker`,
        `AlarmeTab.svelte:295`) war dadurch wirkungslos. Issue #2279 S1: die
        Aufloesung laeuft jetzt ueber die EINE geteilte Alarm-Auflösung
        `services.alert_channels.effective_alert_channels` (ADR-0021), die
        auch der Trip-Pfad und die beiden anderen Compare-Alarmpfade nutzen.

        Bug #1191: `display_config` wird jetzt IMMER durchgereicht (analog
        Trip-Pfad `trip_alert.py:191`) — aus `active_metrics` (Summary-Keys)
        via Mapper in ein `UnifiedWeatherDisplayConfig` mit Katalog-IDs
        übersetzt. Der #961-Filter (`expand_per_metric_levels`) unterdrückt so
        im Compare-Editor DEAKTIVIERTE Metriken."""
        return AlertEvaluationConfig(
            cooldown_minutes=cooldown_minutes,
            quiet_from=preset.get("alert_quiet_from"),
            quiet_to=preset.get("alert_quiet_to"),
            channels=effective_alert_channels(preset, self._settings, self._user_id),
            # Issue #1726: Zone des ERSTEN aufloesbaren Orts (#1378 AC-4,
            # AC-15) — die EINE Stelle, an der der Vergleich sie bildet.
            zone=first_resolvable_tz(
                (all_locations.get(lid) for lid in preset.get("location_ids") or []),
                context_label=preset.get("id", ""),
            ),
            **vergleich_alarm_groessen(preset),
        )

    @staticmethod
    def _display_config_from_active_metrics(preset: dict):
        """Baut ein `UnifiedWeatherDisplayConfig`, das den im Compare-Editor
        gesetzten Aktivierungsstatus je alarmfähiger Metrik EXPLIZIT abbildet.

        Bug #1191 (Adversary F001) — kritische Unterscheidung:
          - `active_metrics` FEHLT ganz (Key absent / `None`) = Legacy-Preset vor
            der Migration → `display_config=None` → der #961-Filter greift NICHT →
            konservatives Alt-Verhalten (alle Metriken feuern). Die Migration setzt
            `active_metrics` ohnehin, sodass dieser Pfad nur echte Alt-Presets trifft.
          - `active_metrics` VORHANDEN (eine Liste, auch leer `[]`) = der Nutzer hat
            im Editor bewusst (evtl. alles) ab-/ausgewählt → JEDE alarmfähige
            Katalog-ID wird EXPLIZIT gelistet mit `enabled=(id in aktive_ids)`.
            Deaktivierte Metriken stehen als `enabled=False` drin → die `metrics`-
            Liste ist NIE leer → `is_alert_metric_active` triggert die „nie
            konfiguriert = alles aktiv"-Heuristik (leeres `metrics[]`) NICHT mehr →
            „deaktiviert = stumm" statt „alles feuert" (Adversary F001)."""
        from app.models import MetricConfig, UnifiedWeatherDisplayConfig
        from services.channel_list_resolver import grundauswahl

        # Issue #3122 B1b: die Grundauswahl kommt ueber DIESELBE Resolver-Hilfe
        # wie die Briefing-Ausgaben (eine Lesestelle, beide Speicherformate,
        # #1373). Die Tabelle "Was steht wo" steuert Alarme nicht (ADR-0124
        # Nr. 11): gelesen wird nur die Grundauswahl, nie ``placements``.
        grund = grundauswahl(preset.get("display_config") or {}, "compare", None)
        if grund.nie_eingestellt:
            return None  # Legacy: nie migriert → konservativer None-Fallback

        # Issue #3260 S2c: Aktivierung aus Katalog und AMPEL_FELDER (wie Trip).
        active_catalog_ids = _aktive_alarm_katalog_ids(grund.renderer)

        # Jede alarmrelevante Katalog-ID EXPLIZIT mit ihrem Aktivierungsstatus,
        # damit der OR-Check je AlertMetric deterministisch gegen echte
        # Einträge läuft (fehlende ID ⇒ False).
        return UnifiedWeatherDisplayConfig(
            metrics=[
                MetricConfig(metric_id=cid, enabled=(cid in active_catalog_ids))
                for cid in _gelistete_alarm_katalog_ids()
            ]
        )

    def _notification_service_for(self, preset: dict) -> NotificationService:
        """Dünner Wrapper (Issue #1467 S4a) auf den geteilten Helfer
        `compare_preset_access.notification_service_for_preset`."""
        return notification_service_for_preset(
            self._settings, self._user_id, preset, log_label="Compare-Alert:",
            lang=self._lang,
        )

    def _load_presets(self) -> list[dict]:
        """Dünner Wrapper (Issue #1467 S4a) auf den geteilten Helfer
        `compare_preset_access.load_compare_alert_presets`."""
        return load_compare_alert_presets(self._user_id)

