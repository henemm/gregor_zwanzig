package handler

// TDD RED — Issue #3854: /api/health gibt Detailfelder nur mit Status-Token.
// Spec: docs/specs/modules/health_status_token.md — AC-1 bis AC-5.
//
// Ohne gueltigen Header X-GZ-Status-Token ist die Antwort exakt
// {"status":"ok"|"degraded"}; mit gueltigem Token kommen version, python_core,
// commit und webauthn_rpid dazu. Immer HTTP 200. Leer konfiguriertes Token ist
// nie gueltig (fail-closed).
//
// RED heute: HealthHandler hat nur drei Parameter (Kompilierfehler); in der
// Sache liefert er alle Felder bedingungslos.

import (
	"encoding/json"
	"net"
	"net/http/httptest"
	"sort"
	"strings"
	"testing"

	"github.com/henemm/gregor-api/internal/middleware"
)

const healthTestToken = "health-status-token-3854-0123456789abcdef"

// healthAbruf ruft den Handler; header == nil heisst: kein Token-Header.
func healthAbruf(t *testing.T, pythonURL, statusToken string, header *string) (int, map[string]any, string) {
	t.Helper()
	h := HealthHandler(pythonURL, "abc1234def5678", "gregor20.henemm.com", statusToken)
	req := httptest.NewRequest("GET", "/api/health", nil)
	if header != nil {
		req.Header.Set(middleware.StatusTokenHeader, *header)
	}
	w := httptest.NewRecorder()
	h.ServeHTTP(w, req)
	var body map[string]any
	if err := json.Unmarshal(w.Body.Bytes(), &body); err != nil {
		t.Fatalf("ungueltiges JSON: %v — %s", err, w.Body.String())
	}
	return w.Code, body, w.Body.String()
}

func schluessel(body map[string]any) []string {
	keys := make([]string, 0, len(body))
	for k := range body {
		keys = append(keys, k)
	}
	sort.Strings(keys)
	return keys
}

func hdr(s string) *string { return &s }

// pruefeKurzform verlangt HTTP 200 und exakt den Schluesselsatz {status}.
func pruefeKurzform(t *testing.T, fall string, code int, body map[string]any, raw, wantStatus string) {
	t.Helper()
	if code != 200 {
		t.Errorf("%s: erwartet HTTP 200, bekommen %d", fall, code)
	}
	if got := schluessel(body); len(got) != 1 || got[0] != "status" {
		t.Errorf("%s: erwartet exakt die Schluessel [status], bekommen %v (Antwort: %s)", fall, got, raw)
	}
	if body["status"] != wantStatus {
		t.Errorf("%s: erwartet status=%q, bekommen %v", fall, wantStatus, body["status"])
	}
	for _, geheim := range []string{"abc1234def5678", "gregor20.henemm.com", "0.1.0"} {
		if strings.Contains(raw, geheim) {
			t.Errorf("%s: Kurzform verraet Detailwert %q: %s", fall, geheim, raw)
		}
	}
}

// AC-1: ohne Header nur {status}.
func TestHealthOhneTokenHeaderNurStatus(t *testing.T) {
	py := startFakePython()
	defer py.Close()

	code, body, raw := healthAbruf(t, py.URL, healthTestToken, nil)
	pruefeKurzform(t, "ohne Header", code, body, raw, "ok")
}

// AC-2: falsches Token => dieselbe Kurzform, 200, kein Fehlerhinweis.
func TestHealthFalschesTokenNurStatusOhneFehlerhinweis(t *testing.T) {
	py := startFakePython()
	defer py.Close()

	faelle := map[string]string{
		"falsches Token":         "falsch",
		"Praefix des Tokens":     healthTestToken[:len(healthTestToken)-1],
		"Token plus ein Zeichen": healthTestToken + "x",
		"leerer Header-Wert":     "",
	}
	for name, wert := range faelle {
		code, body, raw := healthAbruf(t, py.URL, healthTestToken, hdr(wert))
		pruefeKurzform(t, name, code, body, raw, "ok")
		low := strings.ToLower(raw)
		for _, hinweis := range []string{"unauthorized", "token", "error"} {
			if strings.Contains(low, hinweis) {
				t.Errorf("%s: Antwort darf keinen Hinweis auf das Token tragen (%q): %s", name, hinweis, raw)
			}
		}
	}
}

// AC-3: leer konfiguriertes Token => nie gueltig, auch nicht mit leerem Header.
func TestHealthLeerKonfiguriertesTokenFailClosed(t *testing.T) {
	py := startFakePython()
	defer py.Close()

	code, body, raw := healthAbruf(t, py.URL, "", hdr(""))
	pruefeKurzform(t, "statusToken leer, leerer Header", code, body, raw, "ok")

	code, body, raw = healthAbruf(t, py.URL, "", nil)
	pruefeKurzform(t, "statusToken leer, ohne Header", code, body, raw, "ok")

	code, body, raw = healthAbruf(t, py.URL, "", hdr(healthTestToken))
	pruefeKurzform(t, "statusToken leer, beliebiger Header", code, body, raw, "ok")
}

// AC-4: gueltiges Token => alle fuenf Felder mit den bisherigen Werten.
func TestHealthGueltigesTokenVolleAntwort(t *testing.T) {
	py := startFakePython()
	defer py.Close()

	code, body, raw := healthAbruf(t, py.URL, healthTestToken, hdr(healthTestToken))
	if code != 200 {
		t.Fatalf("erwartet 200, bekommen %d", code)
	}
	want := map[string]any{
		"status":        "ok",
		"version":       version,
		"python_core":   "ok",
		"commit":        "abc1234def5678",
		"webauthn_rpid": "gregor20.henemm.com",
	}
	if got := schluessel(body); len(got) != len(want) {
		t.Errorf("erwartet Schluessel %v, bekommen %v (Antwort: %s)", schluessel(want), got, raw)
	}
	for k, v := range want {
		if body[k] != v {
			t.Errorf("Feld %s: erwartet %v, bekommen %v (Antwort: %s)", k, v, body[k], raw)
		}
	}
}

// unbelegteAdresse liefert eine Adresse, auf der garantiert kein Dienst lauscht:
// Listener oeffnen, Adresse merken, schliessen.
func unbelegteAdresse(t *testing.T) string {
	t.Helper()
	l, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatalf("kein Port: %v", err)
	}
	addr := l.Addr().String()
	l.Close()
	return "http://" + addr
}

// AC-5: Python-Core nicht erreichbar => 200, degraded; mit Token zusaetzlich
// python_core=unavailable, ohne Token nur {status}.
func TestHealthPythonCoreDownBleibt200Degraded(t *testing.T) {
	pyURL := unbelegteAdresse(t)

	code, body, raw := healthAbruf(t, pyURL, healthTestToken, nil)
	pruefeKurzform(t, "Python down, ohne Token", code, body, raw, "degraded")

	code, body, raw = healthAbruf(t, pyURL, healthTestToken, hdr(healthTestToken))
	if code != 200 {
		t.Errorf("Python down, mit Token: erwartet 200, bekommen %d", code)
	}
	if body["status"] != "degraded" {
		t.Errorf("Python down, mit Token: erwartet status=degraded, bekommen %v (%s)", body["status"], raw)
	}
	if body["python_core"] != "unavailable" {
		t.Errorf("Python down, mit Token: erwartet python_core=unavailable, bekommen %v (%s)", body["python_core"], raw)
	}
	if body["commit"] != "abc1234def5678" {
		t.Errorf("Python down, mit Token: commit fehlt (%s)", raw)
	}
}
