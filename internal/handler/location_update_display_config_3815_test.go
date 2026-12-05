package handler

// Issue #3815 AC-2: der Wetter-Dialog der Orte-Liste entfällt. Ein Ort mit
// gespeicherter display_config behält sie, wenn der Nutzer ihn über die
// Orte-Liste bearbeitet und speichert. Die Orte-Liste schickt dabei per
// PUT /api/locations/{id} das ganze Ort-Objekt, das LocationForm per
// Read-Modify-Write (`...location`) aus dem geladenen Ort bildet — also
// inklusive display_config (Frontend-Hälfte: orte_wetterdialog_entfernt_3815.test.ts).
// Hier: der Server schreibt sie unverändert in die Ortsdatei, je Nutzer getrennt.

import (
	"encoding/json"
	"os"
	"path/filepath"
	"reflect"
	"testing"

	"github.com/henemm/gregor-api/internal/model"
	"github.com/henemm/gregor-api/internal/store"
)

func TestUpdateLocation_3815_BearbeitenBehaeltDisplayConfig_ZweiNutzer(t *testing.T) {
	root := t.TempDir()
	dcA := map[string]interface{}{
		"metrics":   []interface{}{map[string]interface{}{"metric_id": "temperature", "enabled": true, "use_friendly_format": false}},
		"show_wind": true,
	}
	dcB := map[string]interface{}{"region": "nur-bei-b"}

	for _, u := range []struct {
		user string
		dc   map[string]interface{}
	}{{"alice", dcA}, {"bob", dcB}} {
		if err := store.New(root, u.user).SaveLocation(model.Location{ID: "ort-1", Name: "Ort " + u.user, Lat: 47, Lon: 11, DisplayConfig: u.dc}); err != nil {
			t.Fatalf("seed %s: %v", u.user, err)
		}
	}

	// Body wie aus LocationForm: geladener Ort mit geändertem Namen, display_config mitgeschickt.
	body, _ := json.Marshal(map[string]interface{}{
		"id": "ort-1", "name": "Ort alice neu", "lat": 47.1, "lon": 11.1, "display_config": dcA,
	})
	w := p2158Do(UpdateLocationHandler(store.New(root, "alice")), "PUT", "/api/locations/{id}", "/api/locations/ort-1", string(body), "alice")
	if w.Code != 200 {
		t.Fatalf("PUT: %d %s", w.Code, w.Body.String())
	}

	// Ortsdatei von alice auf der Platte: Name neu, display_config unverändert.
	sA := store.New(root, "alice")
	roh, err := os.ReadFile(filepath.Join(sA.LocationsDir(), "ort-1.json"))
	if err != nil {
		t.Fatalf("Ortsdatei alice: %v", err)
	}
	var datei map[string]interface{}
	if err := json.Unmarshal(roh, &datei); err != nil {
		t.Fatalf("Ortsdatei alice kein JSON: %v", err)
	}
	if datei["name"] != "Ort alice neu" {
		t.Fatalf("Name nicht gespeichert: %v", datei["name"])
	}
	if !reflect.DeepEqual(datei["display_config"], dcA) {
		t.Fatalf("display_config verloren/verändert: %v", datei["display_config"])
	}

	// Bob bleibt unberührt (Mandantentrennung).
	locB, err := store.New(root, "bob").LoadLocation("ort-1")
	if err != nil || locB == nil {
		t.Fatalf("bob laden: %v", err)
	}
	if locB.Name != "Ort bob" || !reflect.DeepEqual(locB.DisplayConfig, dcB) {
		t.Fatalf("bob verändert: %s %v", locB.Name, locB.DisplayConfig)
	}
}
