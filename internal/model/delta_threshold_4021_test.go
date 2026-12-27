package model

import "testing"

// Issue #4021 AC-5: haelt vor dem Umbau (Standard-Schwellen aus der
// Python-Quelle erzeugt) Schwelle, Einheit UND Schweregrad fest; der
// Schweregrad war bisher ungeprueft. Soll von Hand, geprueft dort, wo die Werte
// wirken: in den von SyncAlertRules angelegten bzw. umgestellten Regeln.

type schwelle4021 struct {
	threshold float64
	unit      string
	severity  AlertSeverity
}

var schwellen4021 = map[string]schwelle4021{
	"wind_gust":         {20, "km/h", "warning"},
	"precipitation_sum": {10, "mm", "warning"},
	"temperature_min":   {5, "°C", "warning"},
	"temperature_max":   {5, "°C", "info"},
	"thunder_level":     {1, "", "warning"},
	"snow_line":         {200, "m", "info"},
}

func TestStandardSchwellen4021_NeueRegelMitEinheitUndSchweregrad(t *testing.T) {
	if len(DefaultDeltaThreshold) != len(schwellen4021) {
		t.Errorf("%d Standard-Schwellen, erwartet %d", len(DefaultDeltaThreshold), len(schwellen4021))
	}
	for metrik, soll := range schwellen4021 {
		regeln := SyncAlertRules(nil, []string{metrik})
		if len(regeln) != 1 {
			t.Errorf("%s: %d Regeln, erwartet 1", metrik, len(regeln))
			continue
		}
		r := regeln[0]
		if ist := (schwelle4021{r.Threshold, r.Unit, r.Severity}); ist != soll || r.Kind != AlertRuleKindDelta || !r.Enabled {
			t.Errorf("%s: %+v, erwartet aktive Delta-Regel %+v", metrik, r, soll)
		}
	}
}

// Umgestellte Absolut-Regel: Schwelle und Einheit vom Standard, der
// Schweregrad bleibt der des Nutzers.
func TestStandardSchwellen4021_UmgestellteRegelBehaeltSchweregrad(t *testing.T) {
	for metrik, soll := range schwellen4021 {
		alt := AlertRule{ID: "r1", Kind: AlertRuleKindAbsolute, Metric: AlertMetric(metrik),
			Threshold: 999, Unit: "alt", Severity: AlertSeverityCritical, Enabled: true}
		regeln := SyncAlertRules([]AlertRule{alt}, []string{metrik})
		if len(regeln) != 1 || regeln[0].Threshold != soll.threshold || regeln[0].Unit != soll.unit ||
			regeln[0].Severity != AlertSeverityCritical {
			t.Errorf("%s: %+v, erwartet Schwelle %v %q und Schweregrad critical", metrik, regeln, soll.threshold, soll.unit)
		}
	}
}

// Alarm-Namen: die gespeicherten Werte duerfen sich mit der Erzeugung nicht
// aendern (Datenformat), auch nicht bei den nur hier benannten drei Aenderungs-Alarmen.
func TestAlarmNamen4021_GespeicherteWerteUnveraendert(t *testing.T) {
	for ist, soll := range map[AlertMetric]string{
		AlertMetricWindGust: "wind_gust", AlertMetricPrecipitationSum: "precipitation_sum",
		AlertMetricTemperatureMin: "temperature_min", AlertMetricTemperatureMax: "temperature_max",
		AlertMetricThunderLevel: "thunder_level", AlertMetricSnowLine: "snow_line",
		AlertMetricTemperatureChange: "temperature_change", AlertMetricWindChange: "wind_change",
		AlertMetricPrecipitationChange: "precipitation_change",
	} {
		if string(ist) != soll {
			t.Errorf("Alarm-Name %q, erwartet %q", ist, soll)
		}
	}
}
