package router

// Issue #4132 (PWA-19): Verbindungen sehen und trennen, durch den echten Router.

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"testing"

	"github.com/henemm/gregor-api/internal/model"
)

func (w *mcpWelt) verbindungenAnfrage(methode string, keks *http.Cookie) (int, map[string]any) {
	req := httptest.NewRequest(methode, "/api/mcp/verbindungen", nil)
	req.Header.Set("Origin", mcpBasis)
	if keks != nil {
		req.AddCookie(keks)
	}
	rec := w.anfrage(req)
	var m map[string]any
	json.Unmarshal(rec.Body.Bytes(), &m)
	return rec.Code, m
}

func TestMCP_Verbindungen_NurMitSitzungSehenUndTrennen(t *testing.T) {
	w := neueMCPWelt(t, "anna")
	keks := w.konto(model.User{ID: "anna"})
	tokens, _ := w.verbinden(keks)

	if status, _ := w.verbindungenAnfrage(http.MethodGet, nil); status != http.StatusUnauthorized {
		t.Fatalf("ohne Sitzung 401 erwartet, war %d", status)
	}
	if status, _ := w.verbindungenAnfrage(http.MethodDelete, nil); status != http.StatusUnauthorized {
		t.Fatalf("Trennen ohne Sitzung 401 erwartet, war %d", status)
	}
	status, m := w.verbindungenAnfrage(http.MethodGet, keks)
	if v, _ := m["verbindungen"].([]any); status != 200 || len(v) != 1 || m["adresse"] != mcpBasis+"/api/mcp" {
		t.Fatalf("Liste: %d %v", status, m)
	}
	access, _ := tokens["access_token"].(string)
	if rec, _ := w.mcp(access, "tools/list", nil); rec.Code != 200 {
		t.Fatalf("vor dem Trennen: %d", rec.Code)
	}
	if status, _ := w.verbindungenAnfrage(http.MethodDelete, keks); status != 200 {
		t.Fatalf("Trennen: %d", status)
	}
	if rec, _ := w.mcp(access, "tools/list", nil); rec.Code != http.StatusUnauthorized {
		t.Fatalf("nach dem Trennen 401 erwartet, war %d", rec.Code)
	}
}

func TestMCP_Verbindungen_ZweiNutzerSehenNurIhre(t *testing.T) {
	w := neueMCPWelt(t, "anna", "bert")
	ka := w.konto(model.User{ID: "anna"})
	kb := w.konto(model.User{ID: "bert"})
	w.verbinden(ka)
	if _, m := w.verbindungenAnfrage(http.MethodGet, kb); len(m["verbindungen"].([]any)) != 0 {
		t.Fatalf("bert sieht Annas Verbindung: %v", m)
	}
	w.verbindungenAnfrage(http.MethodDelete, kb)
	if _, m := w.verbindungenAnfrage(http.MethodGet, ka); len(m["verbindungen"].([]any)) != 1 {
		t.Fatalf("Bert trennte Annas Verbindung: %v", m)
	}
}
