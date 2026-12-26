---
entity_id: weather_change_detection
type: module
created: 2026-02-02
updated: 2026-09-09
status: draft
version: "2.3"
tags: [story-2, weather, change-detection, alerts, metric-catalog, per-metric-config]
---

# Weather Change Detection Service

## Approval

- [x] Approved

## Purpose

Detect significant weather changes by comparing cached (old) vs fresh (new) weather forecasts for trip segments. Calculates deltas for all metrics, checks against configurable thresholds, and classifies changes by severity to trigger alerts when conditions deteriorate or improve significantly.

**v2.0 Change:** Thresholds and metric-to-field mappings are now derived from MetricCatalog instead of being hardcoded. This enables automatic support for new metrics and user-configurable thresholds via TripReportConfig.

**Rückbau 2026-12-26 (#3958):** `from_display_config()` und `from_trip_config()` sind entfernt (seit #3946 ohne Aufrufer im Produktivcode). Wo diese Spec sie noch beschreibt (v2.0/v2.1-Abschnitte, Changelog), ist das Verlaufsdokumentation; maßgeblich sind `__init__` (Katalog-Schwellen) und `from_alert_rules()`.

**v2.1 Change:** New `from_display_config()` factory creates detection service from per-metric alert settings in UnifiedWeatherDisplayConfig. Only metrics with `alert_enabled=True` are included. User-set `alert_threshold` overrides MetricCatalog default. `from_trip_config()` remains as legacy fallback.

**v2.2 Change:** Thunder now has `default_change_threshold=1.0` and participates in change detection. Enum values (ThunderLevel) are converted to ordinals (NONE=0, MED=1, HIGH=2) before delta calculation. Skip-block for `thunder_level_max` removed. Detection map grows from 18 to 19 entries.

**v2.3 (2026-09-09, Nachzug #2236 C3-74):** Kein neues Verhalten — diese Fassung zieht die Spec auf den
Code-Stand nach, der seit v2.2 ueber rund zwei Dutzend Issues gewachsen ist (Absolut-/Schwellen-/
Beginn-Weichen, ordinale Gefahrenstufen, Severity als Dringlichkeit statt Filter, 13 statt 19
Eintraege in der Detection-Map). Was sich geaendert hat, steht gebuendelt in „Stand 2026-09-09
(v2.3)" unter Implementation Details; die aelteren Abschnitte bleiben als Entwurfs-Historie stehen.

## Source

- **File:** `src/services/weather_change_detection.py`
- **Class:** `WeatherChangeDetectionService`

## Dependencies

### Upstream Dependencies (what we USE)

| Entity | Type | Purpose |
|--------|------|------------|
| `SegmentWeatherData` | DTO | Contains old and new weather summaries (src/app/models.py) |
| `SegmentWeatherSummary` | DTO | Aggregated metrics to compare (src/app/models.py) |
| `WeatherChange` | DTO | Output structure for detected changes (src/app/models.py) |
| `MetricCatalog` | Registry | Provides summary_fields + default_change_threshold (src/app/metric_catalog.py) |
| `TripReportConfig` | DTO | User-configured thresholds (src/app/models.py) |

### Downstream Dependencies (what USES us)

| Entity | Type | Purpose |
|--------|------|------------|
| `TripAlertService` | Service | Uses changes to trigger alerts (Story 3, Feature 3.4) |
| `SegmentWeatherService` | Service | Optional integration for change logging |

## Implementation Details

### Phase 1: MetricCatalog Bridge

Two new fields on `MetricDefinition` in `src/app/metric_catalog.py`:

```python
@dataclass(frozen=True)
class MetricDefinition:
    # ... existing fields ...
    summary_fields: dict[str, str] = field(default_factory=dict)
    #  Maps aggregation → SegmentWeatherSummary field name
    #  Example: {"min": "temp_min_c", "max": "temp_max_c", "avg": "temp_avg_c"}

    default_change_threshold: Optional[float] = None
    #  Default threshold for change detection.
    #  None = skip this metric in change detection (e.g. wind_direction = circular, precip_type = Enum)
```

#### Summary Fields Mapping (Complete)

| metric_id | summary_fields | default_change_threshold |
|-----------|---------------|--------------------------|
| temperature | `{"min":"temp_min_c","max":"temp_max_c","avg":"temp_avg_c"}` | 5.0 |
| wind_chill | `{"min":"wind_chill_min_c"}` | 5.0 |
| wind | `{"max":"wind_max_kmh"}` | 20.0 |
| gust | `{"max":"gust_max_kmh"}` | 20.0 |
| precipitation | `{"sum":"precip_sum_mm"}` | 10.0 |
| thunder | `{"max":"thunder_level_max"}` | 1.0 (Enum→Ordinal; seit #1474 vierstufig NONE=0/LOW=1/MED=2/HIGH=3 ueber `thunder_ordinal()`, s. v2.3) |
| snowfall_limit | `{"min":"snowfall_limit_m"}` | 200.0 (seit #1391 — nimmt an der Erkennung teil) |
| cloud_total | `{"avg":"cloud_avg_pct"}` | 30 |
| cloud_low | `{"avg":"cloud_low_avg_pct"}` | None (Feld existiert seit #1392, aber keine Schwelle) |
| cloud_mid | `{"avg":"cloud_mid_avg_pct"}` | None (Feld existiert seit #1392, aber keine Schwelle) |
| cloud_high | `{"avg":"cloud_high_avg_pct"}` | None (Feld existiert seit #1392, aber keine Schwelle) |
| humidity | `{"avg":"humidity_avg_pct"}` | 20 |
| dewpoint | `{"avg":"dewpoint_avg_c"}` | 5.0 |
| pressure | `{"avg":"pressure_avg_hpa"}` | 10.0 |
| visibility | `{"min":"visibility_min_m"}` | 1000 |
| rain_probability | `{"max":"pop_max_pct"}` | 20 |
| cape | `{"max":"cape_max_jkg"}` | 500.0 |
| freezing_level | `{"min":"freezing_level_m"}` | 200 |
| snow_depth | `{"max":"snow_depth_cm"}` | 10.0 |

**Note:** Metrics where `default_change_threshold = None` are skipped in change detection. This covers metrics without a threshold (cloud_low/mid/high — their daily fields exist since #1392, but no alert threshold is defined), circular metrics (wind_direction), and non-numeric Enums (precip_type). Thunder uses Enum→Ordinal conversion and participates in detection.

**Changed 2026-07-26 (#1391):** `snowfall_limit` previously carried no `summary_fields` at all — with an incorrect comment claiming the field was not on `SegmentWeatherSummary`. It is, and it is populated (MIN over the segment). Two gaps had to be closed: the catalog entry AND the trip path (`compute_extended_metrics()` did not compute the value; only the compare path `summarize_points()` did). Before that, `from_display_config()` produced no threshold for this metric and its deviation alert could never fire, despite `default_change_threshold=200.0` being set all along.

**Special case: `freezing_level`** - SegmentWeatherSummary has a single `freezing_level_m` field (not min/max split), so `summary_fields={"min": "freezing_level_m"}` maps to the actual field.

#### New Helper Function

```python
def get_change_detection_map() -> dict[str, float]:
    """
    Build {summary_field: threshold} from MetricCatalog.

    Iterates all metrics, expands summary_fields, pairs each field
    with default_change_threshold. Skips metrics with threshold=None.

    Returns:
        Dict mapping SegmentWeatherSummary field names to thresholds.
        Example: {"temp_min_c": 5.0, "temp_max_c": 5.0, "wind_max_kmh": 20.0, ...}
    """
```

**Expected output (19 entries):**

```python
{
    "temp_min_c": 5.0,
    "temp_max_c": 5.0,
    "temp_avg_c": 5.0,
    "wind_chill_min_c": 5.0,
    "wind_max_kmh": 20.0,
    "gust_max_kmh": 20.0,
    "precip_sum_mm": 10.0,
    "cloud_avg_pct": 30,
    "humidity_avg_pct": 20,
    "dewpoint_avg_c": 5.0,
    "pressure_avg_hpa": 10.0,
    "visibility_min_m": 1000,
    "pop_max_pct": 20,
    "cape_max_jkg": 500.0,
    "snow_depth_cm": 10.0,
    "freezing_level_m": 200,
    "uv_index_max": 3.0,
    "snow_new_sum_cm": 5.0,
    "thunder_level_max": 1.0,
}
```

**Note:** `freezing_level_m` maps via `freezing_level` metric with `summary_fields={"min": "freezing_level_m"}` and `default_change_threshold=200`.

### Phase 2: Catalog-Driven Change Detection

Refactored `WeatherChangeDetectionService`:

```python
class WeatherChangeDetectionService:
    """
    Service for detecting significant weather changes.

    v2.0: Thresholds derived from MetricCatalog via get_change_detection_map().
    User-configured overrides from TripReportConfig applied on top.
    """

    def __init__(
        self,
        thresholds: Optional[dict[str, float]] = None,
    ):
        """
        Initialize with thresholds.

        Args:
            thresholds: Custom {field: threshold} dict.
                        If None, uses get_change_detection_map() defaults.
        """
        if thresholds is None:
            from app.metric_catalog import get_change_detection_map
            self._thresholds = get_change_detection_map()
        else:
            self._thresholds = thresholds

    @classmethod
    def from_trip_config(cls, config: "TripReportConfig") -> "WeatherChangeDetectionService":
        """
        Factory: Create service with user-configured thresholds.

        Starts with MetricCatalog defaults, then overrides
        temp/wind/precip thresholds from TripReportConfig.

        Args:
            config: User's trip report configuration

        Returns:
            WeatherChangeDetectionService with merged thresholds
        """
        from app.metric_catalog import get_change_detection_map
        thresholds = get_change_detection_map()

        # Override temp fields
        for field in ("temp_min_c", "temp_max_c", "temp_avg_c",
                      "wind_chill_min_c", "dewpoint_avg_c"):
            if field in thresholds:
                thresholds[field] = config.change_threshold_temp_c

        # Override wind fields
        for field in ("wind_max_kmh", "gust_max_kmh"):
            if field in thresholds:
                thresholds[field] = config.change_threshold_wind_kmh

        # Override precip fields
        for field in ("precip_sum_mm",):
            if field in thresholds:
                thresholds[field] = config.change_threshold_precip_mm

        return cls(thresholds=thresholds)

    @classmethod
    def from_display_config(cls, display_config: "UnifiedWeatherDisplayConfig") -> "WeatherChangeDetectionService":
        """
        Factory: Create service from per-metric alert settings.

        Only metrics with alert_enabled=True are included.
        User-set alert_threshold overrides MetricCatalog default.

        Args:
            display_config: Unified weather display config with per-metric alert settings

        Returns:
            WeatherChangeDetectionService with filtered thresholds
        """
        thresholds = {}
        for mc in display_config.metrics:
            if not mc.alert_enabled:
                continue
            metric_def = get_metric(mc.metric_id)
            if metric_def.default_change_threshold is None:
                continue  # Skip non-numeric metrics (wind_direction, precip_type)
            threshold = mc.alert_threshold or metric_def.default_change_threshold
            for field in metric_def.summary_fields.values():
                thresholds[field] = threshold
        return cls(thresholds=thresholds)

    # detect_changes() and _classify_severity() unchanged from v1.0
```

### TripAlertService Update (v2.1)

Priority order for change detector creation:
1. `display_config` with `get_alert_enabled_metrics()` → `from_display_config()`
2. `report_config` → `from_trip_config()` (legacy fallback)
3. No config → `WeatherChangeDetectionService()` (catalog defaults)

### TripAlertService Update (v2.0, legacy)

```python
# In TripAlertService.__init__() or check_and_send_alerts():
# OLD (v1.0):
self._change_detector = WeatherChangeDetectionService()

# NEW (v2.0):
if trip.report_config:
    self._change_detector = WeatherChangeDetectionService.from_trip_config(trip.report_config)
else:
    self._change_detector = WeatherChangeDetectionService()  # Catalog defaults
```

### DTO Structure (unchanged from v1.0)

```python
class ChangeSeverity(str, Enum):
    MINOR = "minor"       # 10-50% over threshold
    MODERATE = "moderate" # 50-100% over threshold
    MAJOR = "major"       # >100% over threshold

@dataclass
class WeatherChange:
    metric: str                    # e.g., "temp_max_c", "wind_max_kmh"
    old_value: float
    new_value: float
    delta: float                   # new_value - old_value (signed)
    threshold: float
    severity: ChangeSeverity
    direction: str                 # "increase" or "decrease"
```

### Algorithm (unchanged from v1.0)

```
DETECT_CHANGES(old_data, new_data):
1. Extract old_summary = old_data.aggregated
2. Extract new_summary = new_data.aggregated
3. Initialize changes = []

4. FOR EACH (metric_field, threshold) IN self._thresholds:
   a. Get old_value = getattr(old_summary, metric_field, None)
   b. Get new_value = getattr(new_summary, metric_field, None)
   c. IF old_value or new_value is Enum: convert to ordinal (e.g. ThunderLevel → 0/1/2)
   d. IF old_value is None OR new_value is None: SKIP
   e. Calculate delta = new_value - old_value
   f. IF |delta| > threshold:
      i.   severity = _classify_severity(|delta|, threshold)
      ii.  direction = "increase" if delta > 0 else "decrease"
      iii. Append WeatherChange(metric_field, old_value, new_value, delta, threshold, severity, direction)

5. RETURN changes
```

### Metrics Comparison Matrix

| Metric | Summary Field | Threshold | Source |
|--------|--------------|-----------|--------|
| temperature | temp_min_c | 5.0 | MetricCatalog |
| temperature | temp_max_c | 5.0 | MetricCatalog |
| temperature | temp_avg_c | 5.0 | MetricCatalog |
| wind_chill | wind_chill_min_c | 5.0 | MetricCatalog |
| wind | wind_max_kmh | 20.0 | MetricCatalog |
| gust | gust_max_kmh | 20.0 | MetricCatalog |
| precipitation | precip_sum_mm | 10.0 | MetricCatalog |
| cloud_total | cloud_avg_pct | 30 | MetricCatalog |
| humidity | humidity_avg_pct | 20 | MetricCatalog |
| dewpoint | dewpoint_avg_c | 5.0 | MetricCatalog |
| pressure | pressure_avg_hpa | 10.0 | MetricCatalog |
| visibility | visibility_min_m | 1000 | MetricCatalog |
| rain_probability | pop_max_pct | 20 | MetricCatalog |
| cape | cape_max_jkg | 500.0 | MetricCatalog |
| snow_depth | snow_depth_cm | 10.0 | MetricCatalog |
| freezing_level | freezing_level_m | 200 | MetricCatalog |
| uv_index | uv_index_max | 3.0 | MetricCatalog |
| fresh_snow | snow_new_sum_cm | 5.0 | MetricCatalog |
| thunder | thunder_level_max | 1.0 | MetricCatalog (Enum→Ordinal) |

**Skipped (threshold=None):** snowfall_limit, cloud_low/mid/high (not on Summary), wind_direction (circular mean, not numeric delta), precip_type (Enum)

**Note:** `freezing_level` uses `summary_fields={"min": "freezing_level_m"}` because SegmentWeatherSummary stores a single `freezing_level_m` field (not separate min/max).

### Backward Compatibility

**Critical:** `get_change_detection_map()` produces 19 entries (original 16 + uv_index_max, snow_new_sum_cm, thunder_level_max). *(Stand v2.2 — heute 13 Eintraege, s. „Stand 2026-09-09 (v2.3)".)* All 10 existing unit test **assertions** remain unchanged; only the test fixture constructor call changes from named params to no-args (proving catalog defaults match).

**Test fixture change (Bug 2 fix):**
```python
# OLD (v1.0): explicit named params
service = WeatherChangeDetectionService(temp_threshold_c=5.0, wind_threshold_kmh=20.0, ...)

# NEW (v2.0): catalog defaults (produces identical thresholds)
service = WeatherChangeDetectionService()
```

### Stand 2026-09-09 (v2.3 — was sich seit v2.2 geaendert hat)

Nachzug aus #2236 (C3-74). Quelle ist der Code (`src/services/weather_change_detection.py`,
`src/app/metric_catalog.py::get_change_detection_map`); Issue-Nummern sind die jeweilige Spec-Spur.

**Fabriken und Regelquellen**
- `from_alert_rules(rules)` (#205/#222 W1) ist der Produktivweg: baut den Detektor aus der
  `AlertRule`-Liste des Trips (kind `delta`/`absolute`). `from_display_config()` (v2.1) und
  `from_trip_config()` (v2.0) bleiben als Fallback.
- Bruecke `AlertMetric → Katalog-ID` ist `_ALERT_METRIC_TO_CATALOG_ID` (#914 AC-2, Katalog als
  einzige Quelle); der Wert ist seit #961 ein **Tupel** (OR-Policy, z. B. `SNOW_LINE →
  ("snowfall_limit", "freezing_level")` als Uebergang zu #959). `catalog_id_to_alert_metrics()`
  liefert die Umkehrung fuer das Go-Alarmvokabular (#1257).
- Explizite DELTA-Regel schlaegt den ABSOLUTE-Seed (#816/#821); rein geseedete Felder sind
  markiert, damit sie im Versandpfad (`include_absolute=False`) nicht mitlaufen. Feldgranulare
  Backfill-Unterdrueckung (#961 F004).

**Drei Erkennungs-Weichen statt einer**
1. Delta (`abs(delta) > threshold`) — unveraendert der Kern.
2. Niveau (#1460 P1b): Gefahrenstufen-Groessen (heute `thunder_level_max`) loesen ueber die
   gewaehlte Empfindlichkeitsstufe aus (`_ordinal_change_triggers`), nicht ueber die Sprunggroesse.
3. Beginn (#1468): `thunder_onset_utc` / `precip_heavy_onset_utc` tragen einen **Zeitpunkt**
   (Epochensekunden, naiv = UTC); `_onset_change()` prueft ein richtungsabhaengiges Schwellenpaar.

Dazu `_detect_absolute_changes()` (#222, im Versandpfad ausgeschlossen, #816) und
`_detect_threshold_crossing_changes()` (#846 — Sichtweite feuert nur beim erstmaligen
Unterschreiten, cmp „unter"; nicht Teil der Absolut-/Delta-Map, Testvertrag #917).

**Metriken**
- #846: FRESH_SNOW, CAPE, VISIBILITY (und HUMIDITY) als Alarm-Metriken; HUMIDITY ist seit #889 /
  ADR-0010 Vorboten-Metrik **ohne** Field-Mapping — auch alt-persistierte Regeln erzeugen keinen
  Change. Vorboten-Metriken (`is_precursor`) fehlen in der Detection-Map (#889/#914).
- #959: Nullgradgrenze auf `freezing_level` konsolidiert (`freezing_level_m`, cmp „unter").
- #1585: nicht waehlbare Groessen (`selectable=False`, heute `cape`) fallen aus der Detection-Map;
  #1592 C3: CAPE-Aenderungsalarme rechnen die Empfindlichkeitsstufe in die modellabhaengige
  Schwelle um (ADR-0048). #1601: Delta-Anker und frischer Wert stammen aus derselben Quelle.
- Thunder-Ordinal seit #1474 vierstufig `{NONE:0, LOW:1, MED:2, HIGH:3}` ueber
  `output.metric_format.thunder_ordinal()` (#1214 S6: kanonische Ordnungsquelle statt lokalem
  Dict) — die v2.2-Angabe NONE=0/MED=1/HIGH=2 ist ueberholt.
- Detection-Map heute **13** Eintraege (gemessen 2026-09-09): `freezing_level_m`, `gust_max_kmh`,
  `precip_sum_mm`, `snow_depth_cm`, `snow_new_sum_cm`, `snowfall_limit_m` (#1391), `temp_avg_c`,
  `temp_max_c`, `temp_min_c`, `thunder_level_max`, `uv_index_max`, `visibility_min_m`,
  `wind_max_kmh`. Die Matrix oben (19, inkl. cloud/humidity/dewpoint/pressure/pop/cape) ist v2.2-Stand.

**Severity und Zeit**
- Severity ist **Label/Dringlichkeit, kein Filter** (#638, s. `weather_snapshot_service.md`). Seit
  #1503 folgt sie dem Ausmass der Aenderung (`_classify_severity`) bzw. bei Niveau-Groessen dem
  gefaehrlicheren der beiden Niveaus (`_ordinal_severity`); `rule.severity` (seit #946 konstant
  WARNING) wird nicht gelesen.
- `WeatherChange.occurred_at` liefert `_peak_occurred_at()` als **rohen** Zeitpunkt (#1386, naiv =
  UTC; Deutung entdoppelt in #1402), kein fertiges „HH:MM".
- #2020 S2: `_precip_remaining()` — Restmenge ab Versandzeit (`now_utc`) und letzte Regenstunde
  fuer den Alarmtext.

## Expected Behavior

### No Changes Detected
- **Given:** Old and new summaries with similar values
- **When:** detect_changes(old_data, new_data)
- **Then:** Returns empty list []

### Single Change Detected
- **Given:** Temp changed from 18C to 25C (delta = +7C, threshold = 5C)
- **When:** detect_changes(old_data, new_data)
- **Then:** Returns [WeatherChange(metric="temp_max_c", delta=+7.0, severity=MODERATE)]

### Multiple Changes
- **Given:** Temp +7C, Wind +30 km/h, Precip +20 mm
- **When:** detect_changes(old_data, new_data)
- **Then:** Returns 3 WeatherChange objects

### Catalog-Driven Defaults Match Hardcoded
- **Given:** WeatherChangeDetectionService() with no args
- **When:** self._thresholds inspected
- **Then:** Contains exactly 19 entries (original 16 + uv_index_max, snow_new_sum_cm, thunder_level_max)

### from_trip_config() Overrides
- **Given:** TripReportConfig(change_threshold_temp_c=3.0, change_threshold_wind_kmh=15.0)
- **When:** WeatherChangeDetectionService.from_trip_config(config)
- **Then:** temp_min_c/max_c/avg_c thresholds = 3.0, wind_max_kmh = 15.0, others = catalog defaults

### Missing Values Skipped
- **Given:** old_summary.dewpoint_avg_c = None
- **When:** detect_changes(old_data, new_data)
- **Then:** Skips dewpoint_avg_c comparison (no error)

## Test Scenarios

### Unit Tests (Known Values) - Existing (assertions unchanged, fixture uses no-args constructor)

1. **No changes** - Identical summaries
2. **Single minor change** - Temp +6C (1.2x threshold)
3. **Single moderate change** - Wind +30 km/h (1.5x threshold)
4. **Single major change** - Precip +25 mm (2.5x threshold)
5. **Multiple changes** - Temp +7C, Wind +25 km/h
6. **Negative delta** - Temp decrease -8C
7. **Below threshold** - Temp +3C (ignored)
8. **None values skipped** - dewpoint_avg_c = None
9. **Severity edge cases** - Test 1.0x, 1.5x, 2.0x boundaries
10. **Direction classification** - Positive vs negative deltas

### New Unit Tests (v2.0)

11. **get_change_detection_map() returns 19 entries** - Includes thunder_level_max, uv_index_max, snow_new_sum_cm
12. **get_change_detection_map() values match v1.0** - Same thresholds as before
13. **from_trip_config() overrides temp** - Custom temp threshold applied to all temp fields
14. **from_trip_config() overrides wind** - Custom wind threshold applied
15. **from_trip_config() overrides precip** - Custom precip threshold applied
16. **from_trip_config() preserves non-overridden** - cloud/humidity/pressure unchanged
17. **Default constructor uses catalog** - No args = catalog defaults

### Integration Tests (Real Providers)

1. **Cache vs fresh comparison** - Fetch same segment twice with time delay
2. **Provider consistency** - Compare GeoSphere vs Open-Meteo deltas
3. **Realistic scenario** - Approaching storm (multiple major changes)

## Known Limitations

1. **No Temporal Context** - Doesn't know if change is improvement or worsening
2. **No Trend Analysis** - Only compares two snapshots
3. **Per-Metric Thresholds via display_config** - v2.1: `from_display_config()` enables per-metric alert control. Legacy `from_trip_config()` with 3 sliders deprecated.
4. **No Per-Segment Thresholds** - Same thresholds for all segments (no elevation/season adjustment)
5. **Thunder Ordinal Mapping** - Only 3 levels (NONE=0, MED=1, HIGH=2). If ThunderLevel enum grows, ordinal map must be updated.

## Files to Change

### Phase 1: MetricCatalog Bridge (~100 LoC)

1. **src/app/metric_catalog.py** (MODIFY, +60 LoC)
   - Add `summary_fields` + `default_change_threshold` to MetricDefinition
   - Fill all 18 metrics with mappings
   - Add `get_change_detection_map()` function

2. **docs/specs/modules/weather_change_detection.md** (UPDATE)
   - This spec update (v1.0 -> v2.0)

### Phase 2: Catalog-Driven Detection + Config Passthrough (~120 LoC)

3. **src/services/weather_change_detection.py** (MODIFY, ~40 LoC)
   - Replace hardcoded `_thresholds` with `get_change_detection_map()`
   - Add `from_trip_config()` classmethod

4. **src/services/trip_alert.py** (MODIFY, ~10 LoC)
   - Use `from_trip_config()` when trip has report_config

5. **tests/unit/test_change_detection.py** (MODIFY, +70 LoC)
   - Add tests 11-17 for catalog integration

## Standards Compliance

- Provider-Agnostic (Works with any SegmentWeatherSummary)
- No Mocked Tests (Real weather data comparisons)
- Dataclass DTOs (WeatherChange immutable)
- MetricCatalog-Driven (no hardcoded metric lists)
- Configurable Thresholds (catalog defaults + user overrides)
- Type Hints (Full type annotations)
- Backward Compatible (existing 10 tests unchanged)

## Changelog

- 2026-02-02: v1.0 - Initial spec for Feature 2.5
- 2026-02-13: v2.0 - MetricCatalog bridge: summary_fields, default_change_threshold, get_change_detection_map(), from_trip_config() factory
- 2026-02-13: v2.1 - Per-metric alert config: from_display_config() factory, uv_index + fresh_snow in detection matrix (18 entries), from_trip_config() deprecated
- 2026-09-09: v2.3 - Nachzug #2236 (C3-74): Spec auf Code-Stand (drei Erkennungs-Weichen, from_alert_rules, ordinale Stufen, Severity = Dringlichkeit, 13-Eintraege-Map, vierstufiges Thunder-Ordinal); kein Verhaltens-Change
- 2026-02-13: v2.2 - Thunder alerts: default_change_threshold=1.0, Enum→Ordinal conversion (NONE=0, MED=1, HIGH=2), skip-block removed, detection matrix now 19 entries
- 2026-12-26: Rückbau `from_display_config()` / `from_trip_config()` (#3958)
