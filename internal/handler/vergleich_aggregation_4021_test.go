package handler

// Issue #4021 AC-5: haelt vor dem Umbau (Aggregation aus dem Vergleichskatalog
// erzeugt) fest, was ein neuer Orts-Vergleich aus der Standardvorlage je
// Groesse speichert. Der #3047-Test zeigt das nur an sechs Groessen; hier laufen
// alle 23 durch die echten Handler. Soll von Hand, Folge der Vorlage.

import (
	"encoding/json"
	"net/http"
	"reflect"
	"testing"
)

var aggregation4021 = [][2]string{
	{"wind_chill", "min"}, {"temperature", "max"}, {"wind", "max"}, {"gust", "max"},
	{"wind_direction", "avg"}, {"precipitation", "sum"}, {"rain_probability", "max"},
	{"precip_type", "max"}, {"thunder", "max"}, {"cloud_total", "avg"}, {"cloud_low", "avg"},
	{"cloud_mid", "avg"}, {"cloud_high", "avg"}, {"sunshine", "sum"}, {"uv_index", "max"},
	{"visibility", "min"}, {"humidity", "avg"}, {"dewpoint", "avg"}, {"pressure", "avg"},
	{"freezing_level", "min"}, {"snowfall_limit", "min"}, {"snow_depth", "max"}, {"fresh_snow", "sum"},
}

func TestVergleichAggregation4021_AlleGroessenDerStandardvorlage(t *testing.T) {
	s := newTestStore(t)
	h := v2794Router(s)
	var vorlage []obj
	soll := []interface{}{}
	for _, m := range aggregation4021 {
		vorlage = append(vorlage, obj{"metric_id": m[0], "enabled": true, "use_friendly_format": false})
		soll = append(soll, map[string]interface{}{"metric_id": m[0], "aggregation": m[1]})
	}
	body := obj{"name": "Alles", "kind": "vergleich", "is_default": true,
		"ampel": v2794Ampel(40, "orange"), "metrics": vorlage}
	if code, resp := v2794Vorlage(t, h, "alice", body); code != http.StatusCreated {
		t.Fatalf("POST Vorlage: %d %v", code, resp)
	}
	neu := func(user string) interface{} {
		w := v2794Anfrage(t, h, "POST", "/api/compare/presets", user, "de", validPresetBody())
		var resp struct {
			ID string `json:"id"`
		}
		_ = json.Unmarshal(w.Body.Bytes(), &resp)
		cp, err := s.WithUser(user).LoadComparePreset(resp.ID)
		if w.Code != http.StatusCreated || err != nil || cp == nil {
			t.Fatalf("Orts-Vergleich %s: %d %s (%v)", user, w.Code, w.Body.String(), err)
		}
		return cp.DisplayConfig["active_metrics"]
	}
	if got := neu("alice"); !reflect.DeepEqual(got, interface{}(soll)) {
		t.Errorf("active_metrics %v\nerwartet %v", got, soll)
	}
	if got := neu("bob"); got != nil {
		t.Errorf("bob ohne eigene Vorlage: active_metrics %v, erwartet keine", got)
	}
}
