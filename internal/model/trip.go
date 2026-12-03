package model

import (
	"crypto/rand"
	_ "embed"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"time"
)

// shortID generates a random 8-character hex string for new alert rule IDs.
func shortID() string {
	b := make([]byte, 4)
	if _, err := rand.Read(b); err != nil {
		panic("crypto/rand unavailable: " + err.Error())
	}
	return hex.EncodeToString(b)
}

// AlertRuleKind classifies an alert rule as absolute threshold or delta change.
type AlertRuleKind string

const (
	AlertRuleKindAbsolute AlertRuleKind = "absolute"
	AlertRuleKindDelta    AlertRuleKind = "delta"
)

// AlertSeverity classifies the severity of an alert rule.
type AlertSeverity string

const (
	AlertSeverityInfo     AlertSeverity = "info"
	AlertSeverityWarning  AlertSeverity = "warning"
	AlertSeverityCritical AlertSeverity = "critical"
)

// AlertMetric identifies which weather metric an alert observes.
type AlertMetric string

const (
	AlertMetricWindGust            AlertMetric = "wind_gust"
	AlertMetricPrecipitationSum    AlertMetric = "precipitation_sum"
	AlertMetricTemperatureMin      AlertMetric = "temperature_min"
	AlertMetricTemperatureMax      AlertMetric = "temperature_max"
	AlertMetricThunderLevel        AlertMetric = "thunder_level"
	AlertMetricSnowLine            AlertMetric = "snow_line"
	AlertMetricTemperatureChange   AlertMetric = "temperature_change"
	AlertMetricWindChange          AlertMetric = "wind_change"
	AlertMetricPrecipitationChange AlertMetric = "precipitation_change"
)

// AlertRule is a single configurable alert rule on a Trip (Issue #205).
// Issue #297 — PairID + DeltaWindow als optionale Felder (omitempty) ergänzt.
// Issue #638 — Channels: per-alert channel override (empty = inherit from report_config).
type AlertRule struct {
	ID          string        `json:"id"`
	Kind        AlertRuleKind `json:"kind"`
	Metric      AlertMetric   `json:"metric"`
	Threshold   float64       `json:"threshold"`
	Unit        string        `json:"unit,omitempty"`
	Severity    AlertSeverity `json:"severity"`
	Enabled     bool          `json:"enabled"`
	PairID      *string       `json:"pair_id,omitempty"`
	DeltaWindow *string       `json:"delta_window,omitempty"`
	Channels    []string      `json:"channels,omitempty"`
}

// Corridor is a value range for a metric that unifies Trip alert thresholds
// (Notify) and Compare ideal ranges (Mark) into one structure (Issue #1231).
// Additiv neben AlertRules/DisplayConfig["ideal_ranges"], die bis zu einem
// spaeteren Cutover die technische Wahrheit fuer den Delta-Waechter bleiben.
// Range ist ein 2er-Array [min, max]; jede Seite kann nil sein (offen, C2).
type Corridor struct {
	Metric string      `json:"metric"`
	Range  [2]*float64 `json:"range"`
	Notify bool        `json:"notify"`
	Mark   bool        `json:"mark"`
	Prio   string      `json:"prio,omitempty"` // "hoch"|"mittel"|"niedrig" — nur Anzeige-Reihenfolge (C1)
}

type Waypoint struct {
	ID                string  `json:"id"`
	Name              string  `json:"name"`
	Lat               float64 `json:"lat"`
	Lon               float64 `json:"lon"`
	ElevationM        int     `json:"elevation_m"`
	TimeWindow        *string `json:"time_window,omitempty"`
	ArrivalCalculated *string `json:"arrival_calculated,omitempty"` // Issue #296 — "HH:MM", vom Backend berechnet (Naismith)
	// Issue #303 — algorithmische Wegpunktvorschläge + Override.
	Origin          string  `json:"origin,omitempty"`           // "manual" | "algorithmic"; leer = "manual"
	Confirmed       *bool   `json:"confirmed,omitempty"`        // *bool: false bleibt serialisierbar, nur nil wird ausgelassen
	ArrivalOverride *string `json:"arrival_override,omitempty"` // User-Override "HH:MM"
	// Issue #2036 — gemessene Wegstrecke vom Etappenstart [km] aus dem
	// Original-GPX-Track. *float64: 0.0 ist ein gueltiger Etappenstart und
	// muss serialisierbar bleiben, nur nil ("nicht gemessen") faellt weg.
	// Ohne dieses Feld wischt der erste Editor-Save den vom Python-Kern
	// geschriebenen Wert stumm weg (Praezedenzfall suggestion_reason).
	DistanceFromStartKm *float64 `json:"distance_from_start_km,omitempty"`
	// Issue #2058 — Begruendung des algorithmischen Wegpunktvorschlags
	// (Python-Kern schreibt sie). Ohne dieses Feld verwirft der erste
	// Editor-Save den Wert stumm; bewacht durch trip_schema_drift_test.go.
	SuggestionReason string `json:"suggestion_reason,omitempty"`
}

type Stage struct {
	ID        string     `json:"id"`
	Name      string     `json:"name"`
	Date      string     `json:"date"`
	Waypoints []Waypoint `json:"waypoints"`
	StartTime *string    `json:"start_time,omitempty"`
	// Issue #3197 (ADR-0108): eigenes Grundtempo dieser Etappe in km/h
	// (0.5..60). nil = Trip-Tempo gilt; Fortbewegung bleibt trip-weit.
	GrundtempoKmh *float64 `json:"grundtempo_kmh,omitempty"`
	// Issue #16: "Nacht nach dieser Etappe ueberwachen" (Gewitter-Warnung am
	// Etappenziel). nil/fehlt = aus; nur true wird geschrieben (Bestand bleibt
	// byteweise unveraendert).
	NightWatch *bool `json:"night_watch,omitempty"`
}

type Trip struct {
	ID               string                 `json:"id"`
	Name             string                 `json:"name"`
	Stages           []Stage                `json:"stages"`
	AvalancheRegions []string               `json:"avalanche_regions,omitempty"`
	Aggregation      map[string]interface{} `json:"aggregation,omitempty"`
	WeatherConfig    map[string]interface{} `json:"weather_config,omitempty"`
	DisplayConfig    map[string]interface{} `json:"display_config,omitempty"`
	ReportConfig     map[string]interface{} `json:"report_config,omitempty"`
	AlertRules       []AlertRule            `json:"alert_rules"`
	// Corridors — Issue #1231, Slice 1: additiv, kein omitempty (analog
	// AlertRules), damit Go konsistent zum Python-Verhalten (app.loader
	// emittiert corridors immer, auch leer) bleibt.
	Corridors            []Corridor `json:"corridors"`
	AlertCooldownMinutes *int       `json:"alert_cooldown_minutes,omitempty"`
	AlertQuietFrom       *string    `json:"alert_quiet_from,omitempty"`
	AlertQuietTo         *string    `json:"alert_quiet_to,omitempty"`
	Shortcode            string     `json:"shortcode,omitempty"`
	Activity             string     `json:"activity,omitempty"`
	// Tempo — Issue #3196 (ADR-0108 Nr. 2): Fortbewegung + Grundtempo,
	// Quelle der Gehzeit. nil = Altdatei, wird beim Lesen aus Activity
	// abgeleitet (store.normalizeTrip). Activity bleibt als Altfeld stehen.
	Tempo      *Tempo     `json:"tempo,omitempty"`
	Region     string     `json:"region,omitempty"`
	PausedAt   *time.Time `json:"paused_at,omitempty"`
	ArchivedAt *time.Time `json:"archived_at,omitempty"`
	// OfficialAlertsEnabled — Issue #1087, Pointer-Muster analog #1040:
	// nil = Feld fehlte (Altdaten/Default aktiv), false = strukturell kein
	// Fetch amtlicher Warnungen fuer diesen Trip.
	OfficialAlertsEnabled *bool `json:"official_alerts_enabled,omitempty"`
	// RadarAlertEnabled — Issue #2800, Trip-Radar-Alarm-Schalter, gleiches
	// Pointer-Muster: nil/true = an (Bestandstrips), false = kein Nowcast-Abruf.
	// Abweichung: beim Ortsvergleich bedeutet nil = aus.
	RadarAlertEnabled *bool `json:"radar_alert_enabled,omitempty"`
	// OfficialAlertTriggersEnabled — Issue #1088, gleiches Pointer-Muster wie
	// OfficialAlertsEnabled: nil/true = eigenstaendiger Sofort-Alert-Trigger
	// bei amtlichen Warnungen aktiv, false = kein Sofort-Alert-Trigger.
	OfficialAlertTriggersEnabled *bool `json:"official_alert_triggers_enabled,omitempty"`
	// OfficialWarnings — Issue #1258, loest OfficialAlertTriggersEnabled
	// funktional ab (Legacy-Feld bleibt fuer Rollback-Sicherheit unveraendert
	// bestehen). nil = Feld fehlte (Altdaten, noch nicht migriert, s.
	// internal/store/migrate_1258.go), gesetzt = massgeblich fuer die
	// Sofort-Alarm-Pipeline.
	OfficialWarnings *OfficialWarningsConfig `json:"official_warnings,omitempty"`
	// AlertChannels — Issue #1258 Scheibe S3 (D2), Pointer-Muster analog
	// OfficialWarnings: nil = Legacy-Verhalten (Alert-Kanaele erben die
	// Briefing-Kanaele aus ReportConfig), gesetzt = ersetzt in
	// TripAlertService._effective_alert_channels NUR den geerbten
	// Briefing-Anteil (all-or-nothing, alle drei Felder explizit).
	AlertChannels *AlertChannelsConfig `json:"alert_channels,omitempty"`
	// AlertChannelThresholds — Issue #1461 S3b-2a, additives Geschwisterfeld
	// zu AlertChannels (NICHT darin, s. AlertChannelThresholdsConfig-
	// Docstring): nil = kein Kanal hat eine Schwelle gesetzt (Python-Startwert
	// "LOW" je Kanal), gesetzt = Feld-Level-Merge innerhalb des Unterobjekts
	// (Pflicht, s. internal/handler/trip.go).
	AlertChannelThresholds *AlertChannelThresholdsConfig `json:"alert_channel_thresholds,omitempty"`
	// AlertMetricChannels — Issue #1895 Scheibe S1 (Epic #1230), metrik-genaue
	// Kanal-Schicht neben AlertChannels (je Abo) und AlertChannelThresholds
	// (je Kanal). Schluessel = Metrikname, Wert = Kanal-Repraesentation, in S1
	// bewusst unvalidiert (ADR-0077). nil / fehlender Metrik-Eintrag = die
	// Metrik erbt den Abo-weiten Kanal-Satz — S1 hat keinen Leser, das Feld
	// ist damit verhaltensneutral. Typ map[string]interface{} (nicht Struct),
	// damit der Teil-PUT ueber mergeConfigMap eine Ebene tief mergt und nicht
	// alle uebrigen Metriken blind ersetzt (Muster DisplayConfig,
	// internal/handler/trip.go).
	AlertMetricChannels map[string]interface{} `json:"alert_metric_channels,omitempty"`
	// Issue #1250 Scheibe 4: additive flache Slot-/Kanal-Felder + EndDate,
	// ABGELEITET aus ReportConfig/Stages bei jedem Load (store.normalizeTrip)
	// — nicht autoritativ, ReportConfig bleibt die einzige Wahrheit fuer den
	// Versand. Pointer-Muster analog OfficialAlertsEnabled: nil = (noch) nicht
	// ableitbar (z.B. kein ReportConfig/keine Stages).
	MorningTime    *string `json:"morning_time,omitempty"`
	EveningTime    *string `json:"evening_time,omitempty"`
	MorningEnabled *bool   `json:"morning_enabled,omitempty"`
	EveningEnabled *bool   `json:"evening_enabled,omitempty"`
	SendEmail      *bool   `json:"send_email,omitempty"`
	SendSms        *bool   `json:"send_sms,omitempty"`
	SendTelegram   *bool   `json:"send_telegram,omitempty"`
	// SendPremiumSms — Issue #1717 S3, viertes Kanal-Flach-Feld (Premium-SMS,
	// Garmin inReach). Wie die drei darueber: abgeleitet, nicht autoritativ.
	SendPremiumSms *bool `json:"send_premium_sms,omitempty"`
	// EndDate — max(stage.date), ISO-normalisiert (analog Python @property
	// trip.end_date). Kein Roundtrip-Verlustrisiko wie bei Corridors, da
	// Struct-Feld (nicht Extra-Map).
	EndDate *string `json:"end_date,omitempty"`
	// Kind — Issue #1250 Scheibe 5 (ADR-0023): additiver Diskriminator fuer
	// das kuenftige gemeinsame BriefingSubscription-Modell ("route" bei
	// Trip). Rein additiv, NICHT von der App konsumiert/erzwungen — bestehende
	// Schreibpfade setzen ihn nicht, nur die Migration (scripts/migrate_1250_briefings.py).
	Kind string `json:"kind,omitempty"`
}

// OfficialWarningsConfig — Issue #1258, geteilt zwischen Trip und
// ComparePreset (Pointer-Feld-Pattern analog OfficialAlertsEnabled/#1040/
// #1087). Sources unset/leer = alle registrierten Quellen beruecksichtigt.
type OfficialWarningsConfig struct {
	Enabled bool     `json:"enabled"`
	Sources []string `json:"sources,omitempty"`
}

// AlertChannelsConfig — Issue #1258 Scheibe S3 (D2), additives Trip-Kanal-
// Set fuer die Alert-Zustellung (Pointer-Feld-Pattern analog
// OfficialWarningsConfig).
//
// Issue #1701 (S2b, D3): die fruehere "All-or-nothing"-Praemisse ("alle drei
// Felder werden vom Client immer explizit gesendet, kein Feld-Level-Merge
// noetig") entfaellt mit dem VIERTEN Feld PremiumSms -- die Oberflaeche
// (S3) kennt es noch gar nicht, ein PUT eines alten Frontend-Builds wuerde
// es sonst bei JEDEM Speichern als Zero-Value stillschweigend abschalten
// (Muster BUG-DATALOSS-GR221, #102). Alle vier Felder sind deshalb `*bool`
// und werden im Handler feld-weise gemergt (Vorbild
// AlertChannelThresholdsConfig direkt darunter, internal/handler/trip.go).
type AlertChannelsConfig struct {
	Email      *bool `json:"email,omitempty"`
	Telegram   *bool `json:"telegram,omitempty"`
	Sms        *bool `json:"sms,omitempty"`
	PremiumSms *bool `json:"premium_sms,omitempty"`
}

// AlertChannelThresholdsConfig — Issue #1461 S3b-2a, additives Geschwister-
// feld zu AlertChannelsConfig. Je Kanal die Dringlichkeits-Schwelle als
// String-Pointer ("LOW"|"MODERATE"|"HIGH") -- Pointer statt Wert, damit
// "Kanal fehlt im Body" (nil, Feld-Level-Merge bewahrt den Bestandswert)
// von "Kanal explizit auf einen Wert gesetzt" unterscheidbar bleibt
// (internal/handler/trip.go). PremiumSms (Issue #1701 S2b, ADR-0046-
// Pflicht D6): viertes Geschwisterfeld, identisches Merge-Muster.
type AlertChannelThresholdsConfig struct {
	Email      *string `json:"email,omitempty"`
	Telegram   *string `json:"telegram,omitempty"`
	Sms        *string `json:"sms,omitempty"`
	PremiumSms *string `json:"premium_sms,omitempty"`
}

// alertableMetricsJSON embeds the alertable AlertMetric vocabulary (metrics
// that can receive an alert rule, delta-based since #817; *_change metrics
// excluded). Issue #2994: the single source is `_ALERTABLE_METRIC_VALUES`
// (src/services/weather_change_detection.py); this file is produced by
// scripts/generate_alert_metric_mapping.py and kept in sync via the ratchet
// test tests/tdd/test_alert_metric_mapping_parity.py. No Go hand literal.
//
//go:embed alertable_metrics.generated.json
var alertableMetricsJSON []byte

// AlertableMetrics are metrics that can receive an alert rule, parsed once at
// package-init time from the embedded generated artifact above.
var AlertableMetrics = mustParseAlertableMetrics(alertableMetricsJSON)

// mustParseAlertableMetrics decodes the embedded alertable vocabulary. It is a
// dedicated, testable function and panics loudly on invalid JSON, an empty
// list (would silently drop every alert rule in SyncAlertRules) or an entry
// without DefaultDeltaThreshold (would silently yield a zero threshold).
func mustParseAlertableMetrics(raw []byte) map[AlertMetric]struct{} {
	const file = "alertable_metrics.generated.json"
	var parsed []string
	if err := json.Unmarshal(raw, &parsed); err != nil {
		panic(fmt.Sprintf("internal/model: embedded %s is invalid: %v", file, err))
	}
	if len(parsed) == 0 {
		panic(fmt.Sprintf("internal/model: embedded %s is empty", file))
	}
	result := make(map[AlertMetric]struct{}, len(parsed))
	for _, m := range parsed {
		metric := AlertMetric(m)
		if _, ok := DefaultDeltaThreshold[metric]; !ok {
			panic(fmt.Sprintf("internal/model: %q from embedded %s has no DefaultDeltaThreshold", m, file))
		}
		result[metric] = struct{}{}
	}
	return result
}

// DefaultDeltaThreshold spiegelt Python metric_catalog.default_change_threshold
// (Cross-Lang-Wertekontrakt — Präzedenz: #802 naismith, Issue #817).
// Einheit entspricht der jeweiligen AlertRule.Unit.
var DefaultDeltaThreshold = map[AlertMetric]struct {
	Threshold float64
	Unit      string
	Severity  AlertSeverity
}{
	AlertMetricWindGust:         {20, "km/h", AlertSeverityWarning},
	AlertMetricPrecipitationSum: {10, "mm", AlertSeverityWarning},
	AlertMetricTemperatureMin:   {5, "°C", AlertSeverityWarning},
	AlertMetricTemperatureMax:   {5, "°C", AlertSeverityInfo},
	AlertMetricThunderLevel:     {1, "", AlertSeverityWarning},
	AlertMetricSnowLine:         {200, "m", AlertSeverityInfo},
}

// DefaultAlertThreshold contains default values for new absolute alert rules.
var DefaultAlertThreshold = map[AlertMetric]struct {
	Threshold float64
	Unit      string
	Severity  AlertSeverity
}{
	AlertMetricWindGust:         {50, "km/h", AlertSeverityWarning},
	AlertMetricPrecipitationSum: {20, "mm", AlertSeverityWarning},
	AlertMetricTemperatureMin:   {-5, "°C", AlertSeverityWarning},
	AlertMetricTemperatureMax:   {35, "°C", AlertSeverityInfo},
	AlertMetricSnowLine:         {1500, "m", AlertSeverityInfo},
}

// alertMetricMappingJSON embeds the generated forward mapping from
// metric-catalog IDs (src/app/metric_catalog.py, e.g. "gust", "temperature")
// to the AlertMetric value(s) they activate. Fix #1435 Etappe E5: the single
// source is `catalog_id_to_alert_metrics()`
// (src/services/weather_change_detection.py); this file is produced by
// scripts/generate_alert_metric_mapping.py and kept in sync via the
// ratchet test tests/tdd/test_alert_metric_mapping_parity.py, which compares
// the freshly computed Python mapping against this checked-in artifact. Go
// no longer hand-maintains its own copy of the mapping — it just embeds and
// parses it at package-init time.
//
//go:embed alert_metric_mapping.generated.json
var alertMetricMappingJSON []byte

// catalogIDToAlertMetrics is parsed once at package-init time from the
// embedded generated JSON artifact (see alertMetricMappingJSON above).
var catalogIDToAlertMetrics = mustParseAlertMetricMapping(alertMetricMappingJSON)

// mustParseAlertMetricMapping decodes the embedded catalog-ID -> AlertMetric
// mapping. It is a dedicated, testable function (not an anonymous var
// initializer) so a Go test can call it directly with broken bytes without
// touching the real embed (AC-4). It panics loudly on invalid JSON rather
// than silently returning an empty map — an empty map would make
// ActiveAlertableMetricIDs() quietly stop synchronizing any alert rule on
// every trip save.
func mustParseAlertMetricMapping(raw []byte) map[string][]AlertMetric {
	var parsed map[string][]string
	if err := json.Unmarshal(raw, &parsed); err != nil {
		panic(fmt.Sprintf("internal/model: embedded alert_metric_mapping.generated.json is invalid: %v", err))
	}
	result := make(map[string][]AlertMetric, len(parsed))
	for catalogID, metrics := range parsed {
		vals := make([]AlertMetric, len(metrics))
		for i, m := range metrics {
			vals[i] = AlertMetric(m)
		}
		result[catalogID] = vals
	}
	return result
}

// ActiveAlertableMetricIDs reads display_config["metrics"], translates each
// enabled=true catalog metric_id via catalogIDToAlertMetrics into the
// AlertMetric vocabulary, and returns the deduplicated AlertMetric values
// that are also contained in AlertableMetrics (safety net).
// This allows store.SaveTrip and store.LoadTrip to call SyncAlertRules centrally
// without importing the handler package (which would create an import cycle).
// Issue #809, forward-mapping fix Issue #1257.
func ActiveAlertableMetricIDs(displayConfig map[string]interface{}) []string {
	if displayConfig == nil {
		return nil
	}
	raw, ok := displayConfig["metrics"]
	if !ok {
		return nil
	}
	metrics, ok := raw.([]interface{})
	if !ok {
		return nil
	}
	seen := map[AlertMetric]bool{}
	var ids []string
	for _, m := range metrics {
		mm, ok := m.(map[string]interface{})
		if !ok {
			continue
		}
		enabled, _ := mm["enabled"].(bool)
		if !enabled {
			continue
		}
		catalogID, _ := mm["metric_id"].(string)
		if catalogID == "" {
			continue
		}
		for _, alertMetric := range catalogIDToAlertMetrics[catalogID] {
			if _, alertable := AlertableMetrics[alertMetric]; !alertable {
				continue
			}
			if seen[alertMetric] {
				continue
			}
			seen[alertMetric] = true
			ids = append(ids, string(alertMetric))
		}
	}
	return ids
}

// SyncAlertRules synchronizes alert_rules with the active weather metrics.
// Issue #817 — Invariant: exactly one kind="delta" rule per active alertable metric.
//
// Migration logic:
//   - Existing delta rule → preserved as-is (incl. user-configured threshold, idempotent).
//   - Existing absolute rule → migrated to kind="delta" with DefaultDeltaThreshold value;
//     enabled/severity/channels/pair_id are preserved (read-modify-write, no replace).
//   - No existing rule for a metric → new kind="delta" rule with DefaultDeltaThreshold.
//   - Rules for inactive metrics → removed.
func SyncAlertRules(existing []AlertRule, activeMetricIDs []string) []AlertRule {
	// Index existing rules per metric.
	// Issue #817 F003: wenn fuer dieselbe Metrik sowohl eine absolute ALS AUCH
	// eine delta-Regel vorliegt (z.B. stale client state), gewinnt die delta-Regel
	// — damit geht der nutzerkonfigurierte Δ-Threshold nicht verloren.
	existingByMetric := map[AlertMetric]AlertRule{}
	for _, r := range existing {
		cur, seen := existingByMetric[r.Metric]
		if !seen {
			existingByMetric[r.Metric] = r
		} else if cur.Kind == AlertRuleKindAbsolute && r.Kind == AlertRuleKindDelta {
			existingByMetric[r.Metric] = r // delta mit Custom-Threshold gewinnt
		}
	}

	result := []AlertRule{}
	for _, id := range activeMetricIDs {
		m := AlertMetric(id)
		if _, alertable := AlertableMetrics[m]; !alertable {
			continue
		}
		if ex, ok := existingByMetric[m]; ok {
			// Read-modify-write: migrate kind to delta, reset threshold only if was absolute.
			rule := ex
			rule.Kind = AlertRuleKindDelta
			if ex.Kind == AlertRuleKindAbsolute {
				def := DefaultDeltaThreshold[m]
				rule.Threshold = def.Threshold
				rule.Unit = def.Unit
			}
			result = append(result, rule)
		} else {
			def := DefaultDeltaThreshold[m]
			result = append(result, AlertRule{
				ID:        shortID(),
				Kind:      AlertRuleKindDelta,
				Metric:    m,
				Threshold: def.Threshold,
				Unit:      def.Unit,
				Severity:  def.Severity,
				Enabled:   true,
			})
		}
	}
	return result
}
