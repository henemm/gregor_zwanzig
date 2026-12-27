package store

// Issue #4021 AC-3: haelt vor dem Umbau (Tabelle aus der Python-Quelle erzeugt)
// die Umschreibung ALLER zehn Alt-Schluessel fest. Die gemeinsame Fixture
// (metric_alert_levels_alt_vokabular/faelle.json) prueft den Vorrang nur an
// temp_max_c und nie alle zehn zusammen. Soll von Hand, ueber die echten
// Lesepfade von Trip und Orts-Vergleich (Liste und Einzelabruf).

import (
	"reflect"
	"testing"
)

// "" = der Alt-Schluessel wird verworfen.
var altSchluessel4021 = map[string]string{
	"temp_max_c":        "temperature_max",
	"temp_min_c":        "temperature_min",
	"gust_max_kmh":      "wind_gust",
	"precip_sum_mm":     "precipitation_sum",
	"visibility_min_m":  "visibility",
	"cape_max_jkg":      "cape",
	"thunder_level_max": "thunder_level",
	"wind_max_kmh":      "wind_change",
	"snow_line":         "freezing_level",
	"wind_chill_min_c":  "",
}

var lesewege4021 = map[string]func(*testing.T, map[string]interface{}) map[string]interface{}{
	"trip": loadTripLevels, "vergleich": loadLevelsBothPaths,
}

func TestAltSchluessel4021_AlleZehnMitFremdenSchluesseln(t *testing.T) {
	eingabe := map[string]interface{}{"zukunfts_metrik": "robust", "wind": "sensibel"}
	soll := map[string]interface{}{"zukunfts_metrik": "robust", "wind": "sensibel"}
	for alt, neu := range altSchluessel4021 {
		eingabe[alt] = "stufe-" + alt // je Schluessel eigen: Vertauschung faellt auf
		if neu != "" {
			soll[neu] = "stufe-" + alt
		}
	}
	for weg, lade := range lesewege4021 {
		if got := lade(t, eingabe); !reflect.DeepEqual(got, soll) {
			t.Errorf("%s: %v\nerwartet %v", weg, got, soll)
		}
	}
}

func TestAltSchluessel4021_VorhandenerNeuerSchluesselGewinntJeSchluessel(t *testing.T) {
	for alt, neu := range altSchluessel4021 {
		if neu == "" {
			continue
		}
		eingabe := map[string]interface{}{alt: "off", neu: "standard", "zukunfts_metrik": "robust"}
		soll := map[string]interface{}{neu: "standard", "zukunfts_metrik": "robust"}
		for weg, lade := range lesewege4021 {
			if got := lade(t, eingabe); !reflect.DeepEqual(got, soll) {
				t.Errorf("%s, %s: %v, erwartet %v", weg, alt, got, soll)
			}
		}
	}
}
