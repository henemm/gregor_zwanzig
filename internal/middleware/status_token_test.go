package middleware

// TDD RED — Issue #3854: geteilte Vergleichslogik StatusTokenValid.
// Spec: docs/specs/modules/health_status_token.md — AC-9 (und Grundlage AC-1–4).
//
// StatusTokenValid(token, r) vergleicht den Header X-GZ-Status-Token mit dem
// konfigurierten Token (sha256 + ConstantTimeCompare); token == "" ist nie
// gueltig (fail-closed). RequireStatusToken nutzt sie und verhaelt sich
// unveraendert (200 bei gueltigem, 401 {"error":"unauthorized"} sonst).
// Router-Ebene: internal/router/status_token_test.go (#2155 S2) bleibt gruen.
//
// RED heute: StatusTokenValid existiert nicht (Kompilierfehler).

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

const mwTestToken = "mw-status-token-3854-0123456789abcdef"

func tokenAnfrage(header *string) *http.Request {
	r := httptest.NewRequest(http.MethodGet, "/api/scheduler/status", nil)
	if header != nil {
		r.Header.Set(StatusTokenHeader, *header)
	}
	return r
}

func sp(s string) *string { return &s }

func TestStatusTokenValid(t *testing.T) {
	faelle := []struct {
		name   string
		token  string
		header *string
		want   bool
	}{
		{"gueltiges Token", mwTestToken, sp(mwTestToken), true},
		{"falsches Token", mwTestToken, sp("falsch"), false},
		{"Praefix des Tokens", mwTestToken, sp(mwTestToken[:len(mwTestToken)-1]), false},
		{"Token plus ein Zeichen", mwTestToken, sp(mwTestToken + "x"), false},
		{"fehlender Header", mwTestToken, nil, false},
		{"leerer Header", mwTestToken, sp(""), false},
		{"leer konfiguriert, leerer Header", "", sp(""), false},
		{"leer konfiguriert, ohne Header", "", nil, false},
		{"leer konfiguriert, beliebiger Header", "", sp(mwTestToken), false},
	}
	for _, f := range faelle {
		if got := StatusTokenValid(f.token, tokenAnfrage(f.header)); got != f.want {
			t.Errorf("%s: StatusTokenValid = %v, erwartet %v", f.name, got, f.want)
		}
	}
}

// AC-9: RequireStatusToken verhaelt sich nach der Auslagerung unveraendert.
func TestRequireStatusTokenUnveraendert(t *testing.T) {
	faelle := []struct {
		name   string
		token  string
		header *string
		want   int
	}{
		{"gueltiges Token", mwTestToken, sp(mwTestToken), http.StatusOK},
		{"falsches Token", mwTestToken, sp("falsch"), http.StatusUnauthorized},
		{"fehlender Header", mwTestToken, nil, http.StatusUnauthorized},
		{"leer konfiguriert, leerer Header", "", sp(""), http.StatusUnauthorized},
		{"leer konfiguriert, ohne Header", "", nil, http.StatusUnauthorized},
	}
	for _, f := range faelle {
		erreicht := false
		next := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			erreicht = true
			w.WriteHeader(http.StatusOK)
		})
		w := httptest.NewRecorder()
		RequireStatusToken(f.token)(next).ServeHTTP(w, tokenAnfrage(f.header))

		if w.Code != f.want {
			t.Errorf("%s: erwartet %d, bekommen %d", f.name, f.want, w.Code)
		}
		if f.want == http.StatusOK && !erreicht {
			t.Errorf("%s: Handler wurde nicht erreicht", f.name)
		}
		if f.want == http.StatusUnauthorized {
			if erreicht {
				t.Errorf("%s: Handler darf bei 401 nicht laufen", f.name)
			}
			if got := strings.TrimSpace(w.Body.String()); got != `{"error":"unauthorized"}` {
				t.Errorf("%s: Body erwartet {\"error\":\"unauthorized\"}, bekommen %q", f.name, got)
			}
		}
	}
}
