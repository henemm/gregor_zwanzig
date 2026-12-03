package store

// TDD RED: Issue #16 (Workflow feat-16-nacht-ueberwachen)
// Spec: docs/specs/modules/feat_16_nacht_ueberwachen.md (AC-1, AC-2, AC-3)
//
// Stage.NightWatch ("Nacht nach dieser Etappe ueberwachen") muss durch
// Speichern und Laden erhalten bleiben (Go-Stage kennt sonst unbekannte Felder
// nicht und wuerde sie still verlieren) und bei Bestandsetappen NICHT entstehen.
//
// Ausfuehrung: go test ./internal/store/ -run 'TestNightWatch16' -v

import (
	"os"
	"path/filepath"
	"strings"
	"testing"

	"github.com/henemm/gregor-api/internal/model"
)

func etappe16(id string, wach *bool) model.Stage {
	return model.Stage{
		ID: id, Name: id, Date: "2026-10-1" + id[1:],
		Waypoints: []model.Waypoint{
			{ID: "A" + id, Name: "Start", Lat: 47.0, Lon: 11.0, ElevationM: 1000},
			{ID: "B" + id, Name: "Ziel", Lat: 47.05, Lon: 11.05, ElevationM: 1500},
		},
		NightWatch: wach,
	}
}

// AC-1/AC-2: Etappe 2 traegt das Feld nach Speichern, Aendern anderer Felder und Reload; Etappe 1 nicht.
func TestNightWatch16_Roundtrip(t *testing.T) {
	dir := t.TempDir()
	s := New(dir, "u1")
	an := true
	trip := model.Trip{ID: "t16", Name: "T", Stages: []model.Stage{etappe16("S1", nil), etappe16("S2", &an)}}
	if err := s.SaveTrip(&trip); err != nil {
		t.Fatal(err)
	}
	tr, err := s.LoadTrip("t16")
	if err != nil || tr == nil {
		t.Fatalf("LoadTrip: %v", err)
	}
	if tr.Stages[1].NightWatch == nil || !*tr.Stages[1].NightWatch {
		t.Fatalf("S2: night_watch nach Reload verloren: %v", tr.Stages[1].NightWatch)
	}
	if tr.Stages[0].NightWatch != nil {
		t.Errorf("S1: night_watch darf nicht entstehen")
	}
	tr.Name = "Umbenannt"
	if err := s.SaveTrip(tr); err != nil {
		t.Fatal(err)
	}
	tr2, _ := s.LoadTrip("t16")
	if tr2.Stages[1].NightWatch == nil || !*tr2.Stages[1].NightWatch {
		t.Errorf("S2: night_watch nach Speichern eines anderen Feldes verloren")
	}
}

// AC-3: Bestand ohne Feld -> in der Datei steht kein night_watch.
func TestNightWatch16_BestandOhneFeld(t *testing.T) {
	dir := t.TempDir()
	s := New(dir, "u1")
	trip := model.Trip{ID: "bestand16", Name: "B", Stages: []model.Stage{etappe16("S1", nil), etappe16("S2", nil)}}
	if err := s.SaveTrip(&trip); err != nil {
		t.Fatal(err)
	}
	raw, _ := os.ReadFile(filepath.Join(dir, "users", "u1", "briefings", "bestand16.json"))
	if strings.Contains(string(raw), "night_watch") {
		t.Errorf("Bestand: night_watch darf nicht geschrieben werden: %s", raw)
	}
}
