package handler

// Issue #4022 AC-4: das gespeicherte Feld top_ort_letzter_versand ist
// entfernt. Ein Client-Wert landet beim Anlegen und Aendern weder in der
// Datei noch in der Antwort; ein noch vorhandener Altwert in der Datei bleibt
// vom Go-Pfad unveraendert (Bereinigung nur ueber Python-Speichern bzw. den
// Datenlauf migrate_3277_altfelder.py).
//
// Ausfuehrung:
//   go test ./internal/handler/... -run TestTopOrt4022 -v

import (
	"bytes"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"

	"github.com/henemm/gregor-api/internal/store"
)

const topOrtFeld4022 = "top_ort_letzter_versand"

func topOrtBody4022(name string) string {
	return `{
	"name": "` + name + `",
	"location_ids": ["loc-x"],
	"schedule": "daily",
	"profil": "ALLGEMEIN",
	"hour_from": 6,
	"hour_to": 18,
	"empfaenger": ["a@example.com"],
	"top_ort_letzter_versand": "Client-Ort"
}`
}

func leseRoh4022(t *testing.T, pfad string) map[string]json.RawMessage {
	t.Helper()
	b, err := os.ReadFile(pfad)
	if err != nil {
		t.Fatalf("Datei lesen %s: %v", pfad, err)
	}
	var m map[string]json.RawMessage
	if err := json.Unmarshal(b, &m); err != nil {
		t.Fatalf("Datei dekodieren %s: %v", pfad, err)
	}
	return m
}

func TestTopOrt4022_AnlegenUebernimmtKeinenClientWert(t *testing.T) {
	s := newTestStore(t)
	h := CreateComparePresetHandler(s, "")
	req := httptest.NewRequest("POST", "/api/compare/presets", bytes.NewReader([]byte(topOrtBody4022("Neu"))))
	req.Header.Set("Content-Type", "application/json")
	req = addUserToContext(req, "nutzera")
	w := httptest.NewRecorder()
	h.ServeHTTP(w, req)
	if w.Code != http.StatusCreated {
		t.Fatalf("expected 201, got %d: %s", w.Code, w.Body.String())
	}
	if strings.Contains(w.Body.String(), topOrtFeld4022) {
		t.Errorf("Antwort traegt %s: %s", topOrtFeld4022, w.Body.String())
	}
	var resp struct {
		ID string `json:"id"`
	}
	if err := json.Unmarshal(w.Body.Bytes(), &resp); err != nil || resp.ID == "" {
		t.Fatalf("Antwort ohne id: %v %s", err, w.Body.String())
	}
	sA := s.WithUser("nutzera")
	roh := leseRoh4022(t, filepath.Join(sA.BriefingsDir(), resp.ID+".json"))
	if v, ok := roh[topOrtFeld4022]; ok {
		t.Errorf("Datei traegt Client-Wert %s=%s", topOrtFeld4022, v)
	}
}

// seedMitAltwert4022 legt ein Abo ueber den Store an und schreibt danach den
// Altwert direkt in die Datei (wie ein Bestand vor #4022).
func seedMitAltwert4022(t *testing.T, s *store.Store, id, uid string) string {
	t.Helper()
	su := s.WithUser(uid)
	if err := su.SaveComparePreset(comparePresetPutBodyStruct(id, uid)); err != nil {
		t.Fatalf("seed: %v", err)
	}
	pfad := filepath.Join(su.BriefingsDir(), id+".json")
	roh := leseRoh4022(t, pfad)
	roh[topOrtFeld4022] = json.RawMessage(`"Alt-Ort"`)
	b, err := json.MarshalIndent(roh, "", "  ")
	if err != nil {
		t.Fatalf("marshal: %v", err)
	}
	if err := os.WriteFile(pfad, b, 0o600); err != nil {
		t.Fatalf("seed schreiben: %v", err)
	}
	return pfad
}

func TestTopOrt4022_AendernUebernimmtKeinenClientWert_AltwertBleibt(t *testing.T) {
	for _, tc := range []struct{ name, path string }{
		{"ComparePresetDirectPUT", "/api/compare/presets/"},
		{"BriefingVergleichPUT", "/api/briefings/"},
	} {
		t.Run(tc.name, func(t *testing.T) {
			s := newTestStore(t)
			id := "cp-4022-" + strings.ToLower(tc.name)
			pfad := seedMitAltwert4022(t, s, id, "nutzera")
			pfadB := seedMitAltwert4022(t, s, id, "nutzerb")
			vorherB, _ := os.ReadFile(pfadB)

			path := tc.path + id
			if tc.name == "BriefingVergleichPUT" {
				path += "?kind=vergleich"
			}
			w := doReq(briefingVergleichEtagRouter(s), http.MethodPut, path, topOrtBody4022("Geaendert"), "", "nutzera")
			if w.Code != http.StatusOK {
				t.Fatalf("expected 200, got %d: %s", w.Code, w.Body.String())
			}
			if strings.Contains(w.Body.String(), topOrtFeld4022) {
				t.Errorf("Antwort traegt %s: %s", topOrtFeld4022, w.Body.String())
			}
			roh := leseRoh4022(t, pfad)
			if string(roh["name"]) != `"Geaendert"` {
				t.Fatalf("PUT hat die Datei nicht geschrieben (name=%s)", roh["name"])
			}
			if got := string(roh[topOrtFeld4022]); got != `"Alt-Ort"` {
				t.Errorf("Altwert durch Go-Pfad veraendert: got %s, want \"Alt-Ort\"", got)
			}
			nachherB, _ := os.ReadFile(pfadB)
			if !bytes.Equal(vorherB, nachherB) {
				t.Errorf("Datei von nutzerb durch PUT von nutzera veraendert")
			}
		})
	}
}
