package router

// Issue #3946 AC-7: der reine Pruef-Endpunkt detector-thresholds ist abgebaut.

import (
	"net/http"
	"testing"
)

func TestDetectorThresholdsRoute_Entfernt_404OhneUpstream(t *testing.T) {
	py := newVorschauUpstream(t, vorschauOwned)
	r, cookies := newVorschauRouter(t, py.srv.URL)

	py.take()
	w := serveVorschau(r, cookies[vorschauAlice], http.MethodGet,
		"/api/_validator/detector-thresholds?trip=trip-alice", "")
	if w.Code != http.StatusNotFound {
		t.Errorf("erwartet 404 (Route entfernt), bekommen %d (body=%q)", w.Code, w.Body.String())
	}
	if calls := py.take(); len(calls) != 0 {
		t.Errorf("entfernter Endpunkt erreicht weiterhin den Python-Core: %v", calls)
	}

	// Gegenprobe: ein verbleibender Pruef-Endpunkt wird weiter durchgereicht.
	serveVorschau(r, cookies[vorschauAlice], http.MethodGet, "/api/_validator/format-metric?unit=m&value=1", "")
	if calls := py.take(); len(calls) != 1 {
		t.Errorf("format-metric muss den Python-Core erreichen, Aufrufe: %v", calls)
	}
}
