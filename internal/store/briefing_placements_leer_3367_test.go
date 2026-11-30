package store

// Issue #3367: Das erste Speichern der Tabelle "Was steht wo" darf die Briefing-Groessen eines Trips mit leerer
// Anzeige-Einstellung nicht aendern. Der Python-Lader liest `display_config` nur mit `placements` als "nie
// eingestellt" (Profil-Vorgabe), `{}`/null dagegen als Register-Standard. Darum traegt ein zuvor leeres
// display_config nach dem Speichern `metrics: []` (= Altbestand, Register-Standard, #3047 H5).

import (
	"bytes"
	"encoding/json"
	"os"
	"path/filepath"
	"testing"
)

func schreibeAbo(t *testing.T, s *Store, id, dc string) {
	t.Helper()
	dir := s.briefingsDir()
	if err := os.MkdirAll(dir, 0o755); err != nil {
		t.Fatal(err)
	}
	doc := `{"id":"` + id + `","name":"T"` + dc + `}`
	if err := os.WriteFile(filepath.Join(dir, id+".json"), []byte(doc), 0o644); err != nil {
		t.Fatal(err)
	}
}

func leseDC(t *testing.T, s *Store, id string) map[string]json.RawMessage {
	t.Helper()
	data, err := os.ReadFile(filepath.Join(s.briefingsDir(), id+".json"))
	if err != nil {
		t.Fatal(err)
	}
	var doc struct {
		DC map[string]json.RawMessage `json:"display_config"`
	}
	if err := json.Unmarshal(data, &doc); err != nil {
		t.Fatal(err)
	}
	for k, v := range doc.DC { // Einrueckung des Dateiformats ist nicht Gegenstand
		var buf bytes.Buffer
		if json.Compact(&buf, v) == nil {
			doc.DC[k] = buf.Bytes()
		}
	}
	return doc.DC
}

func TestSaveBriefingPlacements_LeeresDisplayConfigBleibtRegisterStandard(t *testing.T) {
	cases := []struct {
		name, dc   string
		wantMetric string // "" = Schluessel metrics darf NICHT entstehen
	}{
		{"leeres Objekt", `,"display_config":{}`, "[]"},
		{"null", `,"display_config":null`, "[]"},
		{"fehlt", ``, ""},
		{"nur Fremdfeld", `,"display_config":{"telegram_style":"rich"}`, ""},
		{"Metriken vorhanden", `,"display_config":{"metrics":[{"metric_id":"wind","enabled":true}]}`, `[{"metric_id":"wind","enabled":true}]`},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			dir := t.TempDir()
			a, b := New(dir, "nutzer-a"), New(dir, "nutzer-b")
			schreibeAbo(t, a, "t1", c.dc)
			schreibeAbo(t, b, "t1", `,"display_config":{}`) // gleiche Kennung, anderer Nutzer
			if err := a.SaveBriefingPlacements("t1", false, json.RawMessage(`{"email":{}}`)); err != nil {
				t.Fatal(err)
			}
			dc := leseDC(t, a, "t1")
			got, ok := dc["metrics"]
			if c.wantMetric == "" && ok {
				t.Fatalf("metrics darf nicht entstehen, ist %s", got)
			}
			if c.wantMetric != "" && string(got) != c.wantMetric {
				t.Fatalf("metrics = %s, want %s", got, c.wantMetric)
			}
			if string(dc["placements"]) != `{"email":{}}` {
				t.Fatalf("placements = %s", dc["placements"])
			}
			// Nutzer B bleibt unberuehrt
			if len(leseDC(t, b, "t1")) != 0 {
				t.Fatalf("Trip von Nutzer B veraendert: %v", leseDC(t, b, "t1"))
			}
		})
	}
}

func TestSaveBriefingPlacements_VergleichBekommtKeinMetrics(t *testing.T) {
	dir := t.TempDir()
	s := New(dir, "nutzer-a")
	schreibeAbo(t, s, "c1", `,"kind":"vergleich","display_config":{}`)
	if err := s.SaveBriefingPlacements("c1", true, json.RawMessage(`{"email":{}}`)); err != nil {
		t.Fatal(err)
	}
	if _, ok := leseDC(t, s, "c1")["metrics"]; ok {
		t.Fatal("Orte-Abo darf kein metrics bekommen (Orte bleiben unberuehrt, #3048 AC-4)")
	}
}
