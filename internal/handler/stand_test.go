package handler

import (
	"encoding/json"
	"net/http"
	"os"
	"path/filepath"
	"testing"
	"time"

	"github.com/go-chi/chi/v5"
	"github.com/henemm/gregor-api/internal/store"
)

// Issue #4127 (PWA-05) — GET /api/stand: ganze Zahl je Nutzer, steigt mit jeder
// Aenderung seiner Daten, faellt nie zurueck. Echte Dateien, echter Router.

func standLesen(t *testing.T, r http.Handler, user string) int64 {
	t.Helper()
	w := doReq(r, "GET", "/api/stand", "", "", user)
	if w.Code != 200 {
		t.Fatalf("GET /api/stand: Status %d", w.Code)
	}
	var out struct {
		Stand int64 `json:"stand"`
	}
	if err := json.Unmarshal(w.Body.Bytes(), &out); err != nil {
		t.Fatalf("keine Zahl im Antworttext: %v", err)
	}
	return out.Stand
}

func schreibenMit(t *testing.T, pfad string, mtime time.Time) {
	t.Helper()
	if err := os.MkdirAll(filepath.Dir(pfad), 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(pfad, []byte("{}"), 0o644); err != nil {
		t.Fatal(err)
	}
	if err := os.Chtimes(pfad, mtime, mtime); err != nil {
		t.Fatal(err)
	}
}

func TestStand_steigtMitAenderung_faelltNieZurueck_zweiNutzer(t *testing.T) {
	dir := t.TempDir()
	s := store.New(dir, "")
	r := chi.NewRouter()
	r.Get("/api/stand", StandHandler(s))

	t0 := time.Now().Add(-time.Hour).Truncate(time.Second)
	schreibenMit(t, filepath.Join(dir, "users", "anna", "briefings", "a.json"), t0)
	schreibenMit(t, filepath.Join(dir, "users", "bert", "briefings", "b.json"), t0.Add(30*time.Minute))

	annaVorher := standLesen(t, r, "anna")
	bertVorher := standLesen(t, r, "bert")
	if annaVorher <= 0 || bertVorher <= annaVorher {
		t.Fatalf("Stand je Nutzer erwartet (anna=%d bert=%d)", annaVorher, bertVorher)
	}

	// Annas Ort wird geaendert: nur ihr Stand steigt.
	schreibenMit(t, filepath.Join(dir, "users", "anna", "locations", "o.json"), t0.Add(45*time.Minute))
	if a := standLesen(t, r, "anna"); a <= annaVorher {
		t.Errorf("Annas Stand muss steigen: %d -> %d", annaVorher, a)
	}
	if b := standLesen(t, r, "bert"); b != bertVorher {
		t.Errorf("Berts Stand darf sich nicht aendern: %d -> %d", bertVorher, b)
	}

	// Loeschen einer Datei: Stand faellt nicht zurueck (Ordnerzeit zaehlt mit).
	vorLoeschen := standLesen(t, r, "anna")
	time.Sleep(20 * time.Millisecond)
	if err := os.Remove(filepath.Join(dir, "users", "anna", "locations", "o.json")); err != nil {
		t.Fatal(err)
	}
	if a := standLesen(t, r, "anna"); a < vorLoeschen {
		t.Errorf("Stand faellt nach Loeschen zurueck: %d -> %d", vorLoeschen, a)
	}
}

func TestStand_ohneAnmeldung_nichtOK_undNeuerNutzerNull(t *testing.T) {
	dir := t.TempDir()
	s := store.New(dir, "")
	r := chi.NewRouter()
	r.Get("/api/stand", StandHandler(s))

	if w := doReq(r, "GET", "/api/stand", "", "", ""); w.Code == 200 {
		t.Errorf("ohne Nutzerkennung darf es keinen Stand geben, Status %d", w.Code)
	}
	if got := standLesen(t, r, "neu"); got != 0 {
		t.Errorf("Nutzer ohne Daten: Stand 0 erwartet, war %d", got)
	}
}
