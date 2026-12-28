package mcp

// Issue #4132 (PWA-19): Verbindungen des Nutzers sehen und selbst trennen.
// Echte Handler, echte Dateiablage; Nutzer kommt aus dem Auth-Kontext.

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"

	authmw "github.com/henemm/gregor-api/internal/middleware"
	"github.com/henemm/gregor-api/internal/model"
)

func (w *zWelt) verbindungen(methode, uid, query string) (int, map[string]any) {
	req := httptest.NewRequest(methode, VerbindungenPfad+query, nil)
	req = req.WithContext(authmw.ContextWithUserID(req.Context(), uid))
	rec := httptest.NewRecorder()
	if methode == http.MethodDelete {
		w.h.Trennen(rec, req)
	} else {
		w.h.Verbindungen(rec, req)
	}
	var m map[string]any
	json.Unmarshal(rec.Body.Bytes(), &m)
	return rec.Code, m
}

func liste(m map[string]any) []any { l, _ := m["verbindungen"].([]any); return l }

func TestVerbindungen_ZeigtAdresseUndEigeneVerbindung(t *testing.T) {
	w := neueZWelt(t)
	_, client := w.registrieren(ClaudeCallback)
	w.tokens(client)
	status, m := w.verbindungen(http.MethodGet, "anna", "")
	if status != 200 || m["freigegeben"] != true || m["adresse"] != zBasis+RessourcePfad {
		t.Fatalf("Antwort: %d %v", status, m)
	}
	if len(liste(m)) != 1 {
		t.Fatalf("erwartet 1 Verbindung: %v", m)
	}
	v := liste(m)[0].(map[string]any)
	if v["name"] != "Claude" || v["id"] == "" || v["id"] == nil {
		t.Fatalf("Verbindung: %v", v)
	}
}

func TestVerbindungen_NurEigeneUndOhneFreigabeLeer(t *testing.T) {
	w := neueZWelt(t)
	_, client := w.registrieren(ClaudeCallback)
	w.tokens(client)
	if err := w.s.SaveUser(model.User{ID: "bert", CreatedAt: time.Now()}); err != nil {
		t.Fatal(err)
	}
	status, m := w.verbindungen(http.MethodGet, "bert", "")
	if status != 200 || m["freigegeben"] != false || len(liste(m)) != 0 {
		t.Fatalf("bert darf nichts von anna sehen: %d %v", status, m)
	}
}

func TestTrennen_BeendetTokensSofort(t *testing.T) {
	w := neueZWelt(t)
	_, client := w.registrieren(ClaudeCallback)
	tok := w.tokens(client)
	access, refresh := tok["access_token"].(string), tok["refresh_token"].(string)
	if w.mcp(access, `{"jsonrpc":"2.0","id":1,"method":"tools/list"}`).Code != 200 {
		t.Fatal("Access vor dem Trennen muss gehen")
	}
	if status, _ := w.verbindungen(http.MethodDelete, "anna", ""); status != 200 {
		t.Fatalf("Trennen: %d", status)
	}
	if w.mcp(access, `{"jsonrpc":"2.0","id":1,"method":"tools/list"}`).Code != 401 {
		t.Fatal("Access nach dem Trennen muss 401 sein")
	}
	if status, _ := w.token(refreshForm(refresh, client)); status == 200 {
		t.Fatal("Refresh nach dem Trennen darf nicht gehen")
	}
	if _, m := w.verbindungen(http.MethodGet, "anna", ""); len(liste(m)) != 0 {
		t.Fatalf("Liste muss leer sein: %v", m)
	}
}

func TestTrennen_EineVerbindungLaesstAndereUndFremdeUnberuehrt(t *testing.T) {
	w := neueZWelt(t)
	_, client := w.registrieren(ClaudeCallback)
	a := w.tokens(client)["access_token"].(string)
	b := w.tokens(client)["access_token"].(string)
	_, m := w.verbindungen(http.MethodGet, "anna", "")
	if len(liste(m)) != 2 {
		t.Fatalf("erwartet 2 Verbindungen: %v", m)
	}
	id := liste(m)[0].(map[string]any)["id"].(string)
	// Ein fremder Nutzer kann die Verbindung nicht trennen.
	w.verbindungen(http.MethodDelete, "bert", "?id="+id)
	if _, m2 := w.verbindungen(http.MethodGet, "anna", ""); len(liste(m2)) != 2 {
		t.Fatalf("fremdes Trennen wirkte: %v", m2)
	}
	w.verbindungen(http.MethodDelete, "anna", "?id="+id)
	_, m3 := w.verbindungen(http.MethodGet, "anna", "")
	if len(liste(m3)) != 1 {
		t.Fatalf("erwartet 1 Verbindung: %v", m3)
	}
	codes := []int{w.mcp(a, `{"jsonrpc":"2.0","id":1,"method":"tools/list"}`).Code, w.mcp(b, `{"jsonrpc":"2.0","id":1,"method":"tools/list"}`).Code}
	if !((codes[0] == 401 && codes[1] == 200) || (codes[0] == 200 && codes[1] == 401)) {
		t.Fatalf("genau eine Verbindung darf bleiben: %v", codes)
	}
}
