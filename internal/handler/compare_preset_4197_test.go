package handler

// Issue #4197: Fortbewegung am Ortsvergleich (gleiche Werte wie Trip.Tempo).

import (
	"encoding/json"
	"net/http"
	"reflect"
	"testing"

	"github.com/henemm/gregor-api/internal/model"
	"github.com/henemm/gregor-api/internal/store"
)

func lade4197(t *testing.T, s *store.Store, user, id string) model.ComparePreset {
	t.Helper()
	p, err := s.WithUser(user).LoadComparePreset(id)
	if err != nil || p == nil {
		t.Fatalf("laden %s/%s: %v", user, id, err)
	}
	return *p
}

func alsMap4197(t *testing.T, p model.ComparePreset) map[string]interface{} {
	t.Helper()
	raw, _ := json.Marshal(p)
	var m map[string]interface{}
	if err := json.Unmarshal(raw, &m); err != nil {
		t.Fatal(err)
	}
	return m
}

func TestFortbewegung4197_SpeichertOhneSonstEtwasZuAendern(t *testing.T) {
	s := store.New(t.TempDir(), "default")
	ruhezeitSeed3720(t, s, "alice4197", nil)
	ruhezeitSeed3720(t, s, "bob4197", nil)
	h := ruhezeitRouter3720(s)
	// Erster Schreibvorgang materialisiert Lade-Defaults; erst danach messen.
	if w := ruhezeitAnfrage3720(t, h, http.MethodPut, "/api/compare/presets/c1", "alice4197", `{}`); w.Code != http.StatusOK {
		t.Fatalf("PUT {}: %d %s", w.Code, w.Body.String())
	}
	vorher := alsMap4197(t, lade4197(t, s, "alice4197", "c1"))
	bobVorher := alsMap4197(t, lade4197(t, s, "bob4197", "c1"))

	w := ruhezeitAnfrage3720(t, h, http.MethodPut, "/api/compare/presets/c1", "alice4197", `{"fortbewegung":"rad"}`)
	if w.Code != http.StatusOK {
		t.Fatalf("PUT: %d %s", w.Code, w.Body.String())
	}
	nachher := alsMap4197(t, lade4197(t, s, "alice4197", "c1"))
	if nachher["fortbewegung"] != "rad" {
		t.Fatalf("fortbewegung = %v, erwartet rad", nachher["fortbewegung"])
	}
	delete(nachher, "fortbewegung")
	if !reflect.DeepEqual(vorher, nachher) {
		t.Errorf("andere Felder geaendert:\nvorher  %v\nnachher %v", vorher, nachher)
	}
	if got := alsMap4197(t, lade4197(t, s, "bob4197", "c1")); !reflect.DeepEqual(bobVorher, got) {
		t.Errorf("fremder Nutzer geaendert: %v", got)
	}

	// Ein spaeterer Teil-PUT ohne das Feld behaelt es.
	w = ruhezeitAnfrage3720(t, h, http.MethodPut, "/api/compare/presets/c1", "alice4197", `{"name":"neu"}`)
	if w.Code != http.StatusOK || lade4197(t, s, "alice4197", "c1").Fortbewegung != "rad" {
		t.Errorf("Teil-PUT verliert fortbewegung: %d", w.Code)
	}
}

func TestFortbewegung4197_UnbekannterWertAbgelehnt(t *testing.T) {
	s := store.New(t.TempDir(), "default")
	ruhezeitSeed3720(t, s, "alice4197", nil)
	h := ruhezeitRouter3720(s)
	w := ruhezeitAnfrage3720(t, h, http.MethodPut, "/api/compare/presets/c1", "alice4197", `{"fortbewegung":"boot"}`)
	if w.Code != http.StatusBadRequest {
		t.Fatalf("PUT boot: %d, erwartet 400", w.Code)
	}
	if got := lade4197(t, s, "alice4197", "c1").Fortbewegung; got != "" {
		t.Errorf("gespeichert: %q", got)
	}
}
