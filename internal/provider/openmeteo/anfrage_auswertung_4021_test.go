package openmeteo

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"path/filepath"
	"reflect"
	"sort"
	"strings"
	"sync"
	"testing"

	"github.com/henemm/gregor-api/internal/model"
)

// Issue #4021 AC-4: haelt vor dem Umbau (Parameternamen aus der Python-Liste
// erzeugt) das heutige Verhalten fest: angefragte Parametermenge und Auswertung
// einer Antwort mit fehlenden und unlesbaren Werten. Echter lokaler HTTP-Server,
// kein Mock. Das Soll steht hier bewusst von Hand, nicht aus HourlyParams.

// params4021 sind die 20 heute angefragten Parameter. Verglichen wird die Menge:
// die Reihenfolge folgt kuenftig der Python-Liste (Spec, Soll 3).
var params4021 = []string{
	"apparent_temperature", "cape", "cloud_cover", "cloud_cover_high",
	"cloud_cover_low", "cloud_cover_mid", "dewpoint_2m",
	"direct_normal_irradiance", "freezing_level_height", "is_day",
	"precipitation", "precipitation_probability", "pressure_msl",
	"relative_humidity_2m", "temperature_2m", "visibility", "weather_code",
	"wind_direction_10m", "wind_gusts_10m", "wind_speed_10m",
}

// feld4021: Antwortwert der ersten Stunde -> Feld und Wert im Datenpunkt.
// Alle Werte sind verschieden, damit ein vertauschter Name auffaellt;
// Ganzzahl-Felder schneiden Nachkommastellen ab.
var feld4021 = map[string]struct {
	roh  float64
	feld string
	soll float64
}{
	"temperature_2m":            {11.5, "t2m_c", 11.5},
	"apparent_temperature":      {9.5, "wind_chill_c", 9.5},
	"relative_humidity_2m":      {61.9, "humidity_pct", 61},
	"dewpoint_2m":               {4.5, "dewpoint_c", 4.5},
	"pressure_msl":              {1013.5, "pressure_msl_hpa", 1013.5},
	"cloud_cover":               {71.9, "cloud_total_pct", 71},
	"cloud_cover_low":           {21, "cloud_low_pct", 21},
	"cloud_cover_mid":           {31, "cloud_mid_pct", 31},
	"cloud_cover_high":          {41, "cloud_high_pct", 41},
	"wind_speed_10m":            {17.5, "wind10m_kmh", 17.5},
	"wind_direction_10m":        {225, "wind_direction_deg", 225},
	"wind_gusts_10m":            {38.5, "gust_kmh", 38.5},
	"precipitation":             {1.25, "precip_1h_mm", 1.25},
	"weather_code":              {95, "wmo_code", 95},
	"visibility":                {24000, "visibility_m", 24000},
	"precipitation_probability": {55, "pop_pct", 55},
	"cape":                      {640, "cape_jkg", 640},
	"freezing_level_height":     {2875, "freezing_level_m", 2875},
	"is_day":                    {1, "is_day", 1},
	"direct_normal_irradiance":  {512.5, "dni_wm2", 512.5},
}

type server4021 struct {
	mu       sync.Mutex
	anfragen map[string][]string // Pfad -> "hourly" je Anfrage
}

// abruf4021 startet den Server mit je einer Antwort pro Pfad und ruft Mallorca
// ab (Hauptmodell /v1/meteofrance, Ersatzmodell /v1/dwd-icon).
func abruf4021(t *testing.T, antworten map[string]map[string]interface{}) (*model.Timeseries, map[string][]string) {
	t.Helper()
	s := &server4021{anfragen: map[string][]string{}}
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		s.mu.Lock()
		s.anfragen[r.URL.Path] = append(s.anfragen[r.URL.Path], r.URL.Query().Get("hourly"))
		s.mu.Unlock()
		hourly, ok := antworten[r.URL.Path]
		if !ok {
			w.WriteHeader(http.StatusBadRequest)
			return
		}
		w.Header().Set("Content-Type", "application/json")
		_ = json.NewEncoder(w).Encode(map[string]interface{}{"hourly": hourly})
	}))
	t.Cleanup(srv.Close)
	alt := diagnosticsGoPath
	diagnosticsGoPath = filepath.Join(t.TempDir(), "openmeteo_calls_go.jsonl")
	t.Cleanup(func() { diagnosticsGoPath = alt })

	p := NewProvider(ProviderConfig{BaseURL: srv.URL, AQURL: srv.URL,
		TimeoutSec: 5, Retries: 1, CacheDir: t.TempDir()})
	ts, err := p.FetchForecast(39.7, 3.0, 24)
	if err != nil {
		t.Fatalf("FetchForecast: %v", err)
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	return ts, s.anfragen
}

// felder4021 liefert den Datenpunkt als JSON-Objekt ohne Zeitstempel: ein
// fehlender Schluessel heisst „kein Wert".
func felder4021(t *testing.T, dp model.ForecastDataPoint) map[string]interface{} {
	t.Helper()
	raw, err := json.Marshal(dp)
	if err != nil {
		t.Fatal(err)
	}
	var m map[string]interface{}
	if err := json.Unmarshal(raw, &m); err != nil {
		t.Fatal(err)
	}
	delete(m, "ts")
	return m
}

func pruefeParameter4021(t *testing.T, pfad string, anfragen []string) {
	t.Helper()
	if len(anfragen) != 1 {
		t.Fatalf("%s: %d Anfragen, erwartet 1", pfad, len(anfragen))
	}
	got := strings.Split(anfragen[0], ",")
	sort.Strings(got)
	if !reflect.DeepEqual(got, params4021) {
		t.Errorf("%s: angefragte Parameter\n%v\nerwartet (sortiert, je einmal)\n%v", pfad, got, params4021)
	}
}

func vollerPunkt4021() map[string]interface{} {
	soll := map[string]interface{}{"thunder_level": string(model.ThunderHigh)}
	for _, f := range feld4021 {
		soll[f.feld] = f.soll
	}
	return soll
}

// Vier Stunden: voller Wert, null, unlesbar (Text statt Zahl), Liste zu kurz.
func TestFetchForecast4021_FehlendeUndUnlesbareWerteWerdenZuKeinWert(t *testing.T) {
	hourly := map[string]interface{}{
		"time": []string{"2026-10-08T00:00", "2026-10-08T01:00", "2026-10-08T02:00", "2026-10-08T03:00"},
	}
	for name, f := range feld4021 {
		hourly[name] = []interface{}{f.roh, nil, "n/a"}
	}
	ts, anfragen := abruf4021(t, map[string]map[string]interface{}{
		"/v1/meteofrance": hourly,
		"/v1/air-quality": {"time": hourly["time"], "uv_index": []interface{}{6.5, nil, "n/a"}},
	})

	pruefeParameter4021(t, "/v1/meteofrance", anfragen["/v1/meteofrance"])
	if got := anfragen["/v1/air-quality"]; !reflect.DeepEqual(got, []string{"uv_index"}) {
		t.Errorf("UV-Abruf: %v, erwartet genau [uv_index]", got)
	}
	if len(ts.Data) != 4 {
		t.Fatalf("%d Datenpunkte, erwartet 4", len(ts.Data))
	}
	voll := vollerPunkt4021()
	voll["uv_index"] = 6.5
	if got := felder4021(t, ts.Data[0]); !reflect.DeepEqual(got, voll) {
		t.Errorf("Stunde 0: %v\nerwartet %v", got, voll)
	}
	// Ohne Wettercode bleibt auch die Gewitterstufe leer.
	for i, fall := range []string{"null", "unlesbar", "Liste zu kurz"} {
		if got := felder4021(t, ts.Data[i+1]); len(got) != 0 {
			t.Errorf("Stunde %d (%s): Werte %v, erwartet keinen Wert", i+1, fall, got)
		}
	}
}

// Ein ganz fehlender Parameter und eine Liste, die keine Liste ist, betreffen
// nur ihr eigenes Feld.
func TestFetchForecast4021_FehlenderParameterBetrifftNurSeinFeld(t *testing.T) {
	for name, f := range feld4021 {
		switch name {
		case "temperature_2m", "wind_speed_10m", "pressure_msl":
			continue // loesen den Ersatzabruf aus, siehe eigener Test
		}
		for _, art := range []string{"fehlt", "keine Liste"} {
			hourly := map[string]interface{}{"time": []string{"2026-10-08T00:00"}}
			for n, g := range feld4021 {
				hourly[n] = []interface{}{g.roh}
			}
			if art == "fehlt" {
				delete(hourly, name)
			} else {
				hourly[name] = "kaputt"
			}
			ts, _ := abruf4021(t, map[string]map[string]interface{}{"/v1/meteofrance": hourly})
			soll := vollerPunkt4021()
			delete(soll, f.feld)
			if name == "weather_code" {
				delete(soll, "thunder_level")
			}
			if got := felder4021(t, ts.Data[0]); !reflect.DeepEqual(got, soll) {
				t.Errorf("%s %s: %v\nerwartet %v", name, art, got, soll)
			}
		}
	}
}

// Fehlen Leitgroessen, fragt der Ersatzabruf dieselbe Parametermenge an, fuellt
// die Luecken und nennt die fehlenden Groessen beim Dienstnamen.
func TestFetchForecast4021_ErsatzabrufGleicheParameterUndGenannteLuecken(t *testing.T) {
	zeit := []string{"2026-10-08T00:00"}
	haupt := map[string]interface{}{"time": zeit}
	ersatz := map[string]interface{}{"time": zeit}
	for name, f := range feld4021 {
		haupt[name] = []interface{}{f.roh}
		ersatz[name] = []interface{}{f.roh}
	}
	fehlt := []string{"temperature_2m", "wind_speed_10m", "pressure_msl"}
	for _, name := range fehlt {
		haupt[name] = []interface{}{nil}
	}
	ts, anfragen := abruf4021(t, map[string]map[string]interface{}{
		"/v1/meteofrance": haupt, "/v1/dwd-icon": ersatz,
	})
	pruefeParameter4021(t, "/v1/meteofrance", anfragen["/v1/meteofrance"])
	pruefeParameter4021(t, "/v1/dwd-icon", anfragen["/v1/dwd-icon"])
	if got := felder4021(t, ts.Data[0]); !reflect.DeepEqual(got, vollerPunkt4021()) {
		t.Errorf("nach Ersatzabruf: %v\nerwartet %v", got, vollerPunkt4021())
	}
	if ts.Meta.FallbackModel != "icon_eu" || !reflect.DeepEqual(ts.Meta.FallbackMetrics, fehlt) {
		t.Errorf("Meta: %q %v, erwartet icon_eu %v", ts.Meta.FallbackModel, ts.Meta.FallbackMetrics, fehlt)
	}
}
