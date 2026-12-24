"""Issue #846 — Alert-Preset-Expansion (Epic #813 Slice 3).

Expandiert Empfindlichkeitsstufen je Metrik (`expand_per_metric_levels`) in
eine Liste von AlertRule-Objekten. Die fruehere Expansion eines globalen
Preset-Namens hatte keinen Aufrufer mehr und ist mit #1895 S4 entfernt
(ADR-0043).

Stufen:
- "off"         → keine Regel fuer diese Metrik
- "entspannt"   → lockere Schwellen
- "standard"    → empfohlene Schwellen (Default)
- "sensibel"    → enge Schwellen

Schwellwert-Tabelle:
    Metrik                  Art               Entspannt  Standard  Sensibel
    wind_gust               delta ↑              35         20        12
    precipitation_sum       delta ↑              20         10         5
    thunder_level           delta ↑               1          1         1
    freezing_level          delta ↓             600        400       200
    temperature_min         delta ↓               8          5         3
    temperature_max         delta ↑              10          6         4
    temperature_change      delta ↑              14         10         6
    wind_change             delta ↑              35         25        15
    precipitation_change    delta ↑              15          7         3
    fresh_snow              delta ↑              20          8         2
    cape                    delta ↑            1200        600       200
    visibility   threshold_crossing ↓           500       1000      3000
    thunder_onset           delta (h)             2/4       1/3       1/2
    precipitation_heavy_onset delta (h)           2/4       1/3       1/2

Die beiden Beginn-Zeilen tragen ZWEI Schwellen je Stufe (frueher/spaeter,
Issue #1468) — die Tabelle fuehrt die schaerfere („frueher"), das Paar steht
in ONSET_SHIFT_BOUNDS.
"""
from __future__ import annotations

import uuid
from typing import TYPE_CHECKING, Final

from app.models import AlertMetric, AlertRule, AlertRuleKind, AlertSeverity, ThunderLevel

if TYPE_CHECKING:
    from app.models import UnifiedWeatherDisplayConfig

# ───────────────────────── Schwellwert-Tabelle ──────────────────────────────

# Jede Zeile: (metric, kind, threshold_entspannt, threshold_standard, threshold_sensibel)
#
# Fix #1435 Etappe E4: diese Tabelle ist die EINZIGE Quelle der Schwellwerte.
# Das Frontend (`alertMetricTable.ts`, Alarme-Reiter) leitet seine
# Anzeigewerte NICHT mehr per Handkopie, sondern aus der generierten Datei
# `frontend/src/lib/generated/alertPresetThresholds.generated.json` ab.
# Nach jeder Aenderung hier `scripts/generate_alert_preset_table.py`
# ausfuehren -- sonst meldet die Frische-Ratsche
# (`tests/tdd/test_alert_preset_table_parity.py`) die Abweichung.
_PRESET_TABLE: Final[list[tuple]] = [
    (AlertMetric.WIND_GUST,            AlertRuleKind.DELTA,              35,    20,    12),
    (AlertMetric.PRECIPITATION_SUM,    AlertRuleKind.DELTA,              20,    10,     5),
    (AlertMetric.THUNDER_LEVEL,        AlertRuleKind.DELTA,               1,     1,     1),
    # Issue #959: Nullgradgrenze konsolidiert zu EINER Zeile (freezing_level) mit den
    # bisher wirksamen snow_line-Schwellen 600/400/200 (PO-freigegeben). Die frühere
    # separate SNOW_LINE-Zeile entfällt; alt-persistierte snow_line-Levels werden
    # beim Trip-Laden auf freezing_level migriert (loader._migrate_metric_alert_levels).
    (AlertMetric.FREEZING_LEVEL,       AlertRuleKind.DELTA,             600,   400,   200),
    (AlertMetric.TEMPERATURE_MIN,      AlertRuleKind.DELTA,               8,     5,     3),
    (AlertMetric.TEMPERATURE_MAX,      AlertRuleKind.DELTA,              10,     6,     4),
    (AlertMetric.TEMPERATURE_CHANGE,   AlertRuleKind.DELTA,              14,    10,     6),
    (AlertMetric.WIND_CHANGE,          AlertRuleKind.DELTA,              35,    25,    15),
    (AlertMetric.PRECIPITATION_CHANGE, AlertRuleKind.DELTA,              15,     7,     3),
    (AlertMetric.FRESH_SNOW,           AlertRuleKind.DELTA,              20,     8,     2),
    (AlertMetric.CAPE,                 AlertRuleKind.DELTA,            1200,   600,   200),
    (AlertMetric.VISIBILITY,           AlertRuleKind.THRESHOLD_CROSSING, 500,  1000,  3000),
    # Issue #1468: Beginn-Verschiebung in STUNDEN. Die Spalte traegt die
    # Schwelle fuer den VORGEZOGENEN Beginn (die schaerfere Richtung, siehe
    # ONSET_SHIFT_BOUNDS) -- sie ist die Zahl, die der Alarme-Reiter als
    # "Δ ≥ N h" anzeigt.
    (AlertMetric.THUNDER_ONSET,        AlertRuleKind.DELTA,               2,     1,     1),
    (AlertMetric.PRECIPITATION_HEAVY_ONSET, AlertRuleKind.DELTA,          2,     1,     1),
    # Issue #889 / ADR-0010: HUMIDITY ist Vorboten-Metrik — kein Preset-Alert mehr.
]

# Spaltenindex in _PRESET_TABLE (2=entspannt, 3=standard, 4=sensibel)
_COL: Final[dict[str, int]] = {
    "entspannt": 2,
    "standard":  3,
    "sensibel":  4,
}

# ─────────────── Issue #1460 (P1b): Niveau statt Sprunggroesse ──────────────
#
# Gefahrenstufen-Groessen (aktuell nur THUNDER_LEVEL, Skala NONE=0/LOW=1/
# MED=2/HIGH=3) lassen sich nicht ueber eine Delta-Zahl steuern: "Mittelstufe
# erreicht" und "Hoechststufe von der Mittelstufe erreicht" sind derselbe
# Sprung (1), sollen aber unterschiedlich melden. Massgeblich ist deshalb das
# erreichte (Verschaerfung) bzw. verlassene (Entwarnung) NIVEAU.
#
# Je Empfindlichkeitsstufe: (reach_min, from_max) — gemeldet wird
#   Verschaerfung: neu > alt AND neu >= reach_min AND alt <= from_max
#   Entwarnung:    neu < alt AND alt >= reach_min AND neu <= from_max
#
#   sensibel  (1, 2): jeder Stufenwechsel
#   standard  (2, 2): die Hoechststufe wird erreicht bzw. verlassen
#   entspannt (2, 0): nur der volle Sprung "kein Gewitter" <-> Hoechststufe
#
# Bewusst KEINE generische "welche Felder sind ordinal"-Registry (ADR-0043,
# Known Limitations der Spec): mit genau einer betroffenen Groesse waere das
# Struktur ohne zweiten Anwendungsfall.
#
# Issue #1474: auf benannte ThunderLevel-Tupel umgestellt (vorher rohe
# Ordinalzahlen 2/0/1). Grund: ThunderLevel.LOW schiebt sich additiv
# UNTERHALB von MED ein -- MED wandert von Ordinal 1 auf 2, HIGH von 2 auf 3
# (metric_format._THUNDER_ORDER). Rohe Zahlen wuerden nach der Erweiterung
# etwas anderes meinen als vorher ("standard" alarmierte sonst kuenftig schon
# bei MED statt erst bei HIGH). Dieselbe Bedeutung wie vorher, jetzt
# namentlich -- aufgeloest zu Ordinalen erst zur Auswertungszeit
# (``weather_change_detection._ordinal_change_triggers``).
ORDINAL_LEVEL_BOUNDS: Final[dict[str, tuple[ThunderLevel, ThunderLevel]]] = {
    "entspannt": (ThunderLevel.HIGH, ThunderLevel.NONE),
    "standard":  (ThunderLevel.HIGH, ThunderLevel.HIGH),
    "sensibel":  (ThunderLevel.MED, ThunderLevel.HIGH),
}

# Metriken, fuer die die Stufe als Niveau statt als Sprunggroesse gilt.
ORDINAL_LEVEL_METRICS: Final[frozenset[str]] = frozenset({
    AlertMetric.THUNDER_LEVEL.value,
})

# ───────────── Issue #1468: Beginn-Verschiebung, ASYMMETRISCH ───────────────
#
# Je Empfindlichkeitsstufe: (frueher_h, spaeter_h) — gemeldet wird, sobald
# sich der Beginn um mindestens so viele Stunden verschiebt. Zwei Zahlen statt
# einer, weil ein VORGEZOGENER Beginn gefaehrlicher ist als ein
# hinausgezoegerter: wer um 15 statt 17 Uhr ins Gewitter laeuft, ist bereits
# im Gelaende. PO-freigegeben 2026-08-18 (Spec feat_1468).
#
#   entspannt: ab 2 h frueher / ab 4 h spaeter
#   standard:  ab 1 h frueher / ab 3 h spaeter
#   sensibel:  ab 1 h frueher / ab 2 h spaeter
ONSET_SHIFT_BOUNDS: Final[dict[str, tuple[int, int]]] = {
    "entspannt": (2, 4),
    "standard":  (1, 3),
    "sensibel":  (1, 2),
}

# Metriken, deren Stufe als Verschiebungs-Schwellenpaar gilt (Beginn-Alarm).
ONSET_METRICS: Final[frozenset[str]] = frozenset({
    AlertMetric.THUNDER_ONSET.value,
    AlertMetric.PRECIPITATION_HEAVY_ONSET.value,
})


def explicitly_disabled_fields(display_config: "UnifiedWeatherDisplayConfig | None") -> set[str]:
    """Bug #1191 (Adversary F002): Summary-Felder, die eine SYNTHETISCHE,
    richtungs-spezifische Katalog-Metrik (``selectable=False``, heute nur
    ``temperature_cold``) mit EXPLIZITEM ``enabled=False`` verbindlich abwaehlt.
    Geteilt vom Δ-Pfad (unten) und der Ampel-Ausloesung (#2793 S2b)."""
    if display_config is None:
        return set()
    from app.metric_catalog import get_metric as _get_metric

    fields: set[str] = set()
    for mc in getattr(display_config, "metrics", None) or []:
        if mc.enabled:
            continue
        try:
            _md = _get_metric(mc.metric_id)
        except KeyError:
            continue
        if getattr(_md, "selectable", True):
            continue  # nur synthetische Richtungs-IDs opten Felder verbindlich aus
        fields.update(_md.summary_fields.values())
    return fields


def make_level_rule(metric_str: str, level: str) -> "AlertRule | None":
    """AlertRule einer Metrik auf einer Stufe aus der ``_PRESET_TABLE``; ``None``
    bei 'off', unbekannter Stufe oder unbekannter Metrik."""
    col = _COL.get(level)
    row = next((r for r in _PRESET_TABLE if r[0].value == metric_str), None)
    if col is None or row is None:
        return None
    _metric, kind, *thresholds = row
    # metric_str direkt speichern: str(rule.metric) == "wind_gust" (Test-Erwartung)
    rule = AlertRule(
        id=str(uuid.uuid4()),
        kind=kind,
        metric=metric_str,  # type: ignore[arg-type]
        threshold=float(thresholds[col - 2]),
        severity=AlertSeverity.WARNING,
        enabled=True,
    )
    # Issue #1460 (P1b): Gefahrenstufen-Groessen tragen die gewaehlte Stufe
    # mit — der Detektor wertet sie als Niveau, nicht als Sprunggroesse.
    # Issue #1468: Beginn-Groessen ebenso -- dort loest die Stufe das
    # Schwellenpaar (frueher/spaeter) aus ONSET_SHIFT_BOUNDS auf.
    if metric_str in ORDINAL_LEVEL_METRICS or metric_str in ONSET_METRICS:
        rule.sensitivity_level = level
    return rule


def expand_per_metric_levels(
    levels: dict[str, str],
    display_config: "UnifiedWeatherDisplayConfig | None" = None,
    supplement_missing_levels: bool = False,
) -> list[AlertRule]:
    """Konvertiert metric_alert_levels (metric → SensLevel) in AlertRule-Liste.

    Level 'off' wird übersprungen. Nutzt die _PRESET_TABLE (Spalte je Stufe, _COL).

    Issue #961 — Vertrag `should_fire = weather_tab_enabled AND level != 'off'`:
    Wird `display_config` übergeben (nicht None), wird der Weather-Tab-
    Aktivierungsstatus berücksichtigt:
      - **Deaktivieren-Lücke:** Ein `metric_alert_levels`-Eintrag für eine Metrik,
        deren Weather-Tab-Metrik(en) NICHT aktiv sind, wird übersprungen (keine
        AlertRule), unabhängig vom Level.
      - **Aktivieren-Lücke:** Metriken, die auf dem Weather-Tab aktiv sind, aber in
        `levels` fehlen, bekommen implizit 'standard' (Backfill-Default) — analog
        zur UI-Anzeige. Explizit gesetztes `level: 'off'` bleibt Opt-out (kein
        Backfill-Overwrite).
    Ohne `display_config` (Default None): altes Verhalten (Abwärtskompatibilität,
    keine Filterung, kein Backfill).

    Issue #1971 — `supplement_missing_levels` (nur wirksam ohne `display_config`):
    Der Aufrufer erklärt damit, dass `levels` eine TEIL-Angabe ist und fehlende
    `_PRESET_TABLE`-Metriken auf 'standard' zu ergänzen sind. Gesetzt wird der
    Schalter allein vom Vergleichs-Pfad (`CompareAlertService._build_eval_config`)
    für Presets ohne `display_config.active_metrics`; der Trip-Pfad lässt ihn beim
    Default `False` und bleibt unverändert.

    `levels` (die Trip-JSON-Quelle) wird NIE verändert — reine Auswertungslogik.
    """
    from services.weather_change_detection import (
        _ALERT_DELTA_METRIC_TO_FIELDS,
        _ALERT_METRIC_TO_CATALOG_ID,
        _ALERT_METRIC_TO_SUMMARY_FIELD,
        is_alert_metric_active,
    )

    # Issue #959: Legacy-Schlüssel snow_line auf die konsolidierte freezing_level-
    # Metrik normalisieren, falls er der Loader-Migration entgangen ist (z. B.
    # in-memory konstruierte Trips). `levels` (die Trip-JSON-Quelle) bleibt
    # unangetastet — es wird nur eine lokale Kopie umbenannt. Ein bereits
    # gesetzter freezing_level-Eintrag gewinnt.
    if "snow_line" in levels:
        _normalized = dict(levels)
        _normalized.setdefault("freezing_level", _normalized.pop("snow_line"))
        levels = _normalized

    # Aufbau: metric.value (str) → (kind, entspannt, standard, sensibel)
    metric_to_row: dict[str, tuple] = {
        row[0].value: row for row in _PRESET_TABLE
    }

    def _fields_for(metric_str: str) -> set[str]:
        """Summary-/Delta-Felder, die eine Metrik in `_thresholds` belegt.
        Issue #961: Wird gebraucht, um Feld-Kollisionen zwischen Metriken zu
        erkennen (z. B. temperature_change teilt sich temp_min_c mit temperature_min,
        precipitation_change teilt sich precip_sum_mm mit precipitation_sum)."""
        try:
            am = AlertMetric(metric_str)
        except ValueError:
            return set()
        delta = _ALERT_DELTA_METRIC_TO_FIELDS.get(am)
        if delta:
            return set(delta)
        summary = _ALERT_METRIC_TO_SUMMARY_FIELD.get(am)
        return {summary} if summary else set()

    def _make_rule(metric_str: str, level: str) -> "AlertRule | None":
        col = _COL.get(level)
        if col is None:
            return None
        row = metric_to_row.get(metric_str)
        if row is None:
            return None
        _metric, kind, *thresholds = row
        threshold = float(thresholds[col - 2])
        # metric_str direkt speichern: str(rule.metric) == "wind_gust" (Test-Erwartung)
        rule = AlertRule(
            id=str(uuid.uuid4()),
            kind=kind,
            metric=metric_str,  # type: ignore[arg-type]
            threshold=threshold,
            severity=AlertSeverity.WARNING,
            enabled=True,
        )
        # Issue #1460 (P1b): Gefahrenstufen-Groessen tragen die gewaehlte Stufe
        # mit — der Detektor wertet sie als Niveau, nicht als Sprunggroesse.
        # Issue #1468: Beginn-Groessen ebenso -- dort loest die Stufe das
        # Schwellenpaar (frueher/spaeter) aus ONSET_SHIFT_BOUNDS auf.
        if metric_str in ORDINAL_LEVEL_METRICS or metric_str in ONSET_METRICS:
            rule.sensitivity_level = level
        return rule

    # Bug #1191 (Adversary F002): explizit ab-gewählte Direction-Felder.
    # Eine SYNTHETISCHE, richtungs-spezifische Katalog-Metrik (selectable=False —
    # aktuell nur "temperature_cold" für die Kälte-/Min-Richtung, Feld temp_min_c),
    # die im display_config EXPLIZIT mit enabled=False vorliegt, ist ein
    # verbindliches Opt-out für ihr(e) Summary-Feld(er) — SELBST wenn die
    # Umbrella-Metrik "temperature" (spannt min+max+avg) aktiv ist. Diese Felder
    # werden aus JEDER Regel unterdrückt (auch aus temperature_change, das
    # temp_min_c mit-belegt). So bleibt bei aktivem temp_max_c die Min-Temp stumm.
    #
    # Für den Trip-Pfad ist diese Feld-Unterdrückung heute ein No-op — aber per
    # KONVENTION, nicht backendseitig erzwungen: der einzige aktuelle Schreiber
    # von Trip-display_configs (das Trip-Editor-Frontend) speist seine Auswahl aus
    # GET /api/metrics (nur selectable=True) und emittiert daher NIE einen
    # selectable=False-Eintrag → diese Menge bleibt für Trips leer → der Umbrella-
    # „temperature"-Toggle armt Min UND Max wie bisher. Der Go-Handler
    # PutTripWeatherConfigHandler validiert die Metrik-IDs beim Schreiben NICHT;
    # eine backendseitige Erzwingung wird separat als Nebenbefund (#1199) verfolgt.
    explicitly_disabled = explicitly_disabled_fields(display_config)

    def _apply_field_optout(rule: "AlertRule", metric_str: str) -> "AlertRule | None":
        """Unterdrückt explizit ab-gewählte Direction-Felder in `rule`. Gibt None
        zurück, wenn dadurch KEIN scharfes Feld übrig bleibt (Regel komplett fallen
        lassen). No-op, wenn nichts ab-gewählt ist (Trip-Pfad)."""
        if not explicitly_disabled:
            return rule
        rfields = _fields_for(metric_str)
        colliding = rfields & explicitly_disabled
        if rfields and colliding == rfields:
            return None  # jedes Feld ab-gewählt → Regel entfällt
        if colliding:
            existing = set(getattr(rule, "suppressed_fields", None) or set())
            rule.suppressed_fields = existing | colliding
        return rule

    rules: list[AlertRule] = []
    for metric_str, level in levels.items():
        if level == "off":
            continue
        # Issue #961: Deaktivieren-Lücke schließen (nur mit display_config).
        if display_config is not None:
            try:
                alert_metric = AlertMetric(metric_str)
            except ValueError:
                alert_metric = None
            if alert_metric is None or not is_alert_metric_active(alert_metric, display_config):
                continue
        rule = _make_rule(metric_str, level)
        if rule is not None:
            rule = _apply_field_optout(rule, metric_str)
        if rule is not None:
            rules.append(rule)

    # Issue #961: Aktivieren-Lücke schließen — Backfill 'standard' für Weather-Tab-
    # aktive Metriken, die (noch) nicht in `levels` stehen. Explizites 'off' bleibt.
    #
    # Feld-Kollisions-Schutz (AC-6): Metriken, die der Nutzer EXPLIZIT in `levels`
    # konfiguriert hat, belegen bestimmte Summary-Felder. Ein Backfill einer ANDEREN
    # Metrik, die sich ein solches Feld teilt, würde die explizite Nutzer-Entscheidung
    # aushebeln — insbesondere ein explizites 'off' (z. B. temperature_min='off' darf
    # nicht durch Backfill von temperature_change wieder scharf werden — beide belegen
    # temp_min_c). Solche Backfills werden feld-granular unterdrückt: eine Backfill-
    # Metrik armiert nur die Felder, die NICHT bereits von einer explizit gesetzten
    # Metrik belegt sind.
    #
    # Finding F001 (AC-3): Ein Feld blockiert den Backfill NUR, wenn die
    # beanspruchende explizite Metrik tatsächlich AKTIV ist (Weather-Tab aktiv). Eine
    # explizit gesetzte, aber Weather-Tab-INAKTIVE Metrik (z. B. Level gesetzt, aber
    # Weather-Tab-Metrik deaktiviert) belegt kein Feld — so kann eine dritte,
    # Weather-Tab-aktive Metrik ihr Feld gebackfillt bekommen. Explizites 'off' bei
    # AKTIVER Weather-Tab-Metrik bleibt dagegen ein wirksames Opt-out (AC-6).
    if display_config is not None:
        claimed_fields: set[str] = set()
        for metric_str in levels:
            try:
                claiming_metric = AlertMetric(metric_str)
            except ValueError:
                continue
            # F001: Nur Weather-Tab-aktive Metriken belegen ihr Feld (schützen es vor
            # Backfill). Ein Level-Eintrag für eine deaktivierte Weather-Tab-Metrik
            # ist ohnehin wirkungslos und darf keinen Backfill blockieren.
            if not is_alert_metric_active(claiming_metric, display_config):
                continue
            claimed_fields |= _fields_for(metric_str)
        for alert_metric in _ALERT_METRIC_TO_CATALOG_ID:
            metric_str = alert_metric.value
            if metric_str in levels:
                continue  # bereits behandelt (inkl. explizitem 'off')
            if not is_alert_metric_active(alert_metric, display_config):
                continue
            # Finding F004 (feld-granular): Nur die Felder aus der Backfill-Metrik
            # entfernen, die bereits von einer explizit gesetzten AKTIVEN Metrik
            # belegt sind. Bleibt danach KEIN Feld übrig → Regel komplett überspringen
            # (z. B. temperature_change, wenn temperature_min UND temperature_max beide
            # off/aktiv sind → beide temp-Felder belegt → AC-6-Konflikt, korrekt
            # unterdrückt). Bleibt mindestens ein Feld übrig → Regel erzeugen, aber die
            # kollidierenden Felder als suppressed_fields markieren, sodass sie NICHT
            # scharf gestellt werden (from_alert_rules zieht sie beim Threshold-Aufbau ab).
            metric_fields = _fields_for(metric_str)
            # Bug #1191 F002: explizit ab-gewählte Direction-Felder wirken wie
            # belegte Felder — sie werden ebenfalls unterdrückt.
            blocked = claimed_fields | explicitly_disabled
            colliding = metric_fields & blocked
            remaining = metric_fields - blocked
            if metric_fields and not remaining:
                continue  # alle Felder belegt/ab-gewählt → Regel komplett unterdrücken (AC-6)
            rule = _make_rule(metric_str, "standard")
            if rule is not None:
                if colliding:
                    rule.suppressed_fields = set(colliding)
                rules.append(rule)

    # Issue #1971: Ergänzung ohne `display_config`. Fehlt im Vergleichs-Preset
    # `active_metrics`, bleibt `display_config` bewusst None (sonst schaltete der
    # #961-Filter CAPE stumm, `selectable=False` seit #1585) — dann greift der
    # Backfill oben nicht, und ein `metric_alert_levels`, das eine später
    # eingeführte Metrik (Beginn-Alarme #1468) nicht auflistet, lässt sie still.
    # Hier wird auf 'standard' ergänzt, mit DEMSELBEN Feld-Schutz wie oben:
    # explizit gesetzte Metriken (jede Stufe, auch 'off') belegen ihre
    # Summary-Felder, eine ergänzte Metrik armiert sie nicht nach. Sonst
    # unterwanderte die Ergänzung die Nutzer-Entscheidung gleich doppelt — eine
    # Abwahl (wind_change ⊃ gust_max_kmh bei wind_gust='off') ebenso wie eine
    # bewusste Schwellenwahl (precipitation_change 'standard' überschriebe
    # precipitation_sum 'entspannt' auf demselben Feld precip_sum_mm, Issue
    # #1170 AC-5).
    if display_config is None and supplement_missing_levels:
        claimed_fields = set()
        for metric_str in levels:
            claimed_fields |= _fields_for(metric_str)
        for row in _PRESET_TABLE:
            metric_str = row[0].value
            if metric_str in levels:
                continue  # explizit gesetzt (inkl. 'off') → Nutzer entscheidet
            metric_fields = _fields_for(metric_str)
            colliding = metric_fields & claimed_fields
            if metric_fields and not (metric_fields - claimed_fields):
                continue  # jedes Feld belegt → Ergänzung komplett unterdrücken
            rule = _make_rule(metric_str, "standard")
            if rule is not None:
                if colliding:
                    rule.suppressed_fields = set(colliding)
                rules.append(rule)

    return rules
