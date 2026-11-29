package router

// TDD RED — Staging-Wetter-Anker setzen, Go-Seite (Issue #2244).
// Spec: docs/specs/modules/feat_2244_staging_wetter_anker.md
// (AC-1 Go-Seite, AC-5 Auth-Kontext, AC-11 Fehlfaelle, AC-12 401/502).
//
// Gebaut wird der ECHTE Produktions-Router (Deps-Verdrahtung wie
// cmd/server/main.go, Muster staging_seed_route_test.go) inklusive
// AuthMiddleware. Nur der Python-Core ist ein Testdouble (httptest-Server
// statt cfg.PythonCoreURL): er zeichnet jeden Aufruf der Core-Route
// POST /api/_internal/staging/weather-anchor auf (Query user_id + Rumpf) und
// antwortet nach dem Vertrag der Spec (200-Antwortform, 400 mit
// Fehlerkennung, 404 fremd/unbekannt, 409 trip_not_active_today). Der ECHTE
// Python-Pfad (Abruf, Delta, Schreiben, Reset, Diagnose) ist in
// tests/tdd/test_staging_weather_anchor.py bewacht; hier geht es um Sperre,
// Anmeldepflicht, Nutzerkennung aus der Sitzung, Weiterreichen der
// Fehlerkennungen und Fehlerabbildung bei totem Core.
//
// RED heute: die Route POST /api/auth/staging-weather-anchor ist nirgends
// registriert -> 404 auch in Staging-Lage. Getestet wird nur ueber HTTP,
// damit das Paket ohne den kuenftigen Handler kompiliert.

import (
	"bytes"
	"encoding/json"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/go-webauthn/webauthn/webauthn"

	"github.com/henemm/gregor-api/internal/config"
	"github.com/henemm/gregor-api/internal/handler"
	"github.com/henemm/gregor-api/internal/model"
	"github.com/henemm/gregor-api/internal/scheduler"
	"github.com/henemm/gregor-api/internal/store"
)

const anchorPath = "/api/auth/staging-weather-anchor"
const anchorCorePath = "/api/_internal/staging/weather-anchor"

type anchorCall struct {
	userID string
	body   map[string]any
	raw    string
	status int
}

// fakeAnchorCore bildet den Vertrag der Core-Route nach (Spec, Implementation
// Details): Validierung mit Fehlerkennung, 404 fuer "fremd"/unbekannt, 409
// fuer einen Trip ohne Etappe heute, sonst 200 mit der Antwortform.
type fakeAnchorCore struct {
	mu    sync.Mutex
	calls []anchorCall
}

var anchorErlaubteFelder = map[string]bool{
	"gust_max_kmh": true, "precip_sum_mm": true, "temp_min_c": true, "temp_max_c": true,
	"thunder_level_max": true, "freezing_level_m": true, "snow_new_sum_cm": true,
	"cape_max_jkg": true, "visibility_min_m": true, "wind_max_kmh": true,
}

func (f *fakeAnchorCore) antwort(body map[string]any) (int, map[string]any) {
	surface, _ := body["surface"].(string)
	if surface != "trip" && surface != "compare" {
		return http.StatusBadRequest, map[string]any{"detail": "surface", "code": "invalid_surface"}
	}
	if loc, _ := body["location_id"].(string); surface == "compare" && loc == "" {
		return http.StatusBadRequest, map[string]any{"detail": "location", "code": "location_id_required"}
	}
	deltas, _ := body["deltas"].(map[string]any)
	fresh, anchor := map[string]any{}, map[string]any{}
	for feld, wert := range deltas {
		if !anchorErlaubteFelder[feld] {
			return http.StatusBadRequest, map[string]any{"detail": feld, "code": "unknown_metric"}
		}
		zahl, ok := wert.(float64)
		if !ok {
			return http.StatusBadRequest, map[string]any{"detail": feld, "code": "invalid_delta"}
		}
		fresh[feld] = 30.0
		anchor[feld] = 30.0 - zahl
	}
	entity, _ := body["entity_id"].(string)
	switch entity {
	case "fremd", "gibt-es-nicht":
		return http.StatusNotFound, map[string]any{"detail": "Not Found"}
	case "nur-morgen":
		return http.StatusConflict, map[string]any{"detail": "kein Tag", "code": "trip_not_active_today"}
	case "core-kaputt":
		return http.StatusInternalServerError, map[string]any{"detail": "Internal Server Error", "code": "interner_fehler"}
	}
	return http.StatusOK, map[string]any{
		"surface": surface, "entity_id": entity, "target_date": "2026-11-29",
		"fresh": fresh, "anchor": anchor,
		"reset":    map[string]bool{"throttle": true, "alert_state": true, "daily_count": true},
		"warnings": []string{},
	}
}

func (f *fakeAnchorCore) handler() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc(anchorCorePath, func(w http.ResponseWriter, r *http.Request) {
		raw, _ := io.ReadAll(r.Body)
		var body map[string]any
		_ = json.Unmarshal(raw, &body)
		status, resp := f.antwort(body)
		f.mu.Lock()
		f.calls = append(f.calls, anchorCall{userID: r.URL.Query().Get("user_id"), body: body, raw: string(raw), status: status})
		f.mu.Unlock()
		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(status)
		_ = json.NewEncoder(w).Encode(resp)
	})
	return mux
}

func (f *fakeAnchorCore) snapshot() []anchorCall {
	f.mu.Lock()
	defer f.mu.Unlock()
	return append([]anchorCall(nil), f.calls...)
}

// newAnchorRouter baut den Produktions-Router; env "" = Produktionslage.
// deadCore=true laesst cfg.PythonCoreURL auf einen toten Port zeigen.
func newAnchorRouter(t *testing.T, gzEnv string, deadCore bool) (http.Handler, *store.Store, string, *fakeAnchorCore) {
	t.Helper()
	t.Setenv("GZ_ENV", gzEnv)

	cfg, err := config.Load()
	if err != nil {
		t.Fatalf("config.Load: %v", err)
	}
	cfg.DataDir = t.TempDir()
	s := store.New(cfg.DataDir, cfg.UserID)

	core := &fakeAnchorCore{}
	srv := httptest.NewServer(core.handler())
	t.Cleanup(srv.Close)
	cfg.PythonCoreURL = srv.URL
	if deadCore {
		cfg.PythonCoreURL = "http://127.0.0.1:1"
	}

	for _, id := range []string{"anchorA", "anchorB"} {
		if err := s.SaveUser(model.User{ID: id, Tier: "free", CreatedAt: time.Now()}); err != nil {
			t.Fatalf("SaveUser %s: %v", id, err)
		}
		if err := s.AddSession(id, sessionIDFor(id)); err != nil {
			t.Fatalf("AddSession %s: %v", id, err)
		}
	}

	wa, err := webauthn.New(&webauthn.Config{
		RPID:          cfg.WebAuthnRPID,
		RPDisplayName: cfg.WebAuthnRPDisplayName,
		RPOrigins:     []string{"http://localhost:5173"},
	})
	if err != nil {
		t.Fatalf("webauthn.New: %v", err)
	}
	sched, err := scheduler.New(cfg, s)
	if err != nil {
		t.Fatalf("scheduler.New: %v", err)
	}
	t.Cleanup(sched.Stop)

	r := New(Deps{
		Config:             cfg,
		Store:              s,
		WebAuthn:           wa,
		ChallengeStore:     handler.NewChallengeStore(),
		Scheduler:          sched,
		TelegramTokenStore: handler.NewTelegramTokenStore(cfg.DataDir),
		GitCommit:          "test",
	})
	return r, s, cfg.SessionSecret, core
}

func postAnchor(t *testing.T, r http.Handler, uid, secret, body string) *httptest.ResponseRecorder {
	t.Helper()
	return doBriefingRequest(t, r, http.MethodPost, anchorPath, []byte(body), sessionCookieFor(uid, secret))
}

// anchorTexte sammelt alle Strings einer JSON-Antwort: die Spec legt die
// Fehlerkennung fest, nicht den Behaelter (error/code/detail).
func anchorTexte(v any) []string {
	switch x := v.(type) {
	case string:
		return []string{x}
	case map[string]any:
		var out []string
		for _, w := range x {
			out = append(out, anchorTexte(w)...)
		}
		return out
	case []any:
		var out []string
		for _, w := range x {
			out = append(out, anchorTexte(w)...)
		}
		return out
	}
	return nil
}

func anchorHatKennung(t *testing.T, rr *httptest.ResponseRecorder, kennung string) bool {
	t.Helper()
	var v any
	if err := json.Unmarshal(rr.Body.Bytes(), &v); err != nil {
		return strings.Contains(rr.Body.String(), kennung)
	}
	for _, s := range anchorTexte(v) {
		if s == kennung {
			return true
		}
	}
	return false
}

const anchorGueltig = `{"surface":"trip","entity_id":"trip-2244","deltas":{"gust_max_kmh":40}}`

// AC-1: Produktionslage -> 404 (Route nicht registriert), Core nie gerufen.
func TestStagingWeatherAnchorIstInProduktionslageNichtRegistriert(t *testing.T) {
	for _, env := range []string{"", "production", "Staging"} {
		r, _, secret, core := newAnchorRouter(t, env, false)
		rr := postAnchor(t, r, "anchorA", secret, anchorGueltig)
		if rr.Code != http.StatusNotFound {
			t.Errorf("AC-1: GZ_ENV=%q erwartet 404, bekam %d body=%s", env, rr.Code, rr.Body.String())
		}
		if calls := core.snapshot(); len(calls) != 0 {
			t.Errorf("AC-1: GZ_ENV=%q, Core darf nicht gerufen werden, Aufrufe=%v", env, calls)
		}
	}
}

// AC-1 Gegenprobe: Staging -> 200, Antwort des Core wird durchgereicht.
func TestStagingWeatherAnchorIstInStagingLageErreichbar(t *testing.T) {
	r, _, secret, core := newAnchorRouter(t, "staging", false)
	rr := postAnchor(t, r, "anchorA", secret, anchorGueltig)
	if rr.Code != http.StatusOK {
		t.Fatalf("AC-1 Gegenprobe: Staging erwartet 200, bekam %d body=%s", rr.Code, rr.Body.String())
	}
	var resp map[string]any
	if err := json.Unmarshal(rr.Body.Bytes(), &resp); err != nil {
		t.Fatalf("Antwort nicht JSON: %v (%s)", err, rr.Body.String())
	}
	for _, feld := range []string{"surface", "entity_id", "target_date", "fresh", "anchor", "reset", "warnings"} {
		if _, ok := resp[feld]; !ok {
			t.Errorf("AC-1: Antwortfeld %q fehlt: %v", feld, resp)
		}
	}
	if anchor, _ := resp["anchor"].(map[string]any); anchor["gust_max_kmh"] != float64(-10) {
		t.Errorf("AC-1: anchor muss vom Core stammen (30-40=-10), war %v", resp["anchor"])
	}
	if calls := core.snapshot(); len(calls) != 1 {
		t.Errorf("AC-1: Core genau einmal erwartet, Aufrufe=%v", calls)
	}
}

// AC-12: ohne Anmeldung 401 (Middleware), Core nie gerufen.
func TestStagingWeatherAnchorOhneAnmeldungLiefert401(t *testing.T) {
	r, _, secret, core := newAnchorRouter(t, "staging", false)
	// Positivkontrolle: mit Sitzung ist die Route erreichbar (sonst bewiese
	// das 401 unten nur eine fehlende Route hinter der Middleware).
	if rr := postAnchor(t, r, "anchorA", secret, anchorGueltig); rr.Code != http.StatusOK {
		t.Fatalf("AC-12 Positivkontrolle: mit Sitzung erwartet 200, bekam %d body=%s", rr.Code, rr.Body.String())
	}
	vorher := len(core.snapshot())
	req := httptest.NewRequest(http.MethodPost, anchorPath, bytes.NewReader([]byte(anchorGueltig)))
	req.Header.Set("Content-Type", "application/json")
	w := httptest.NewRecorder()
	r.ServeHTTP(w, req)
	if w.Code != http.StatusUnauthorized {
		t.Fatalf("AC-12: ohne Sitzung erwartet 401, bekam %d body=%s", w.Code, w.Body.String())
	}
	if calls := core.snapshot(); len(calls) != vorher {
		t.Errorf("AC-12: Core darf ohne Anmeldung nicht gerufen werden: %v", calls)
	}
}

// AC-12: toter Core -> 502 core_unavailable, kein stilles 200.
func TestStagingWeatherAnchorToterCoreLiefert502CoreUnavailable(t *testing.T) {
	r, _, secret, _ := newAnchorRouter(t, "staging", true)
	rr := postAnchor(t, r, "anchorA", secret, anchorGueltig)
	if rr.Code != http.StatusBadGateway {
		t.Fatalf("AC-12: toter Core erwartet 502, bekam %d body=%s", rr.Code, rr.Body.String())
	}
	if !anchorHatKennung(t, rr, "core_unavailable") {
		t.Errorf("AC-12: Fehlerkennung core_unavailable fehlt: %s", rr.Body.String())
	}
}

// AC-12 / F004: ein erreichbarer Core, der 5xx liefert, ergibt 502
// core_unavailable -- der Core-Fehler wird nicht durchgereicht.
func TestStagingWeatherAnchorCore5xxLiefert502CoreUnavailable(t *testing.T) {
	r, _, secret, core := newAnchorRouter(t, "staging", false)
	rr := postAnchor(t, r, "anchorA", secret, `{"surface":"trip","entity_id":"core-kaputt","deltas":{"gust_max_kmh":40}}`)
	if calls := core.snapshot(); len(calls) != 1 || calls[0].status != http.StatusInternalServerError {
		t.Fatalf("Fixtur-Schutz: Core muss genau einmal mit 500 geantwortet haben, Aufrufe=%v", calls)
	}
	if rr.Code != http.StatusBadGateway {
		t.Fatalf("AC-12 / F004: Core-5xx erwartet 502, bekam %d body=%s", rr.Code, rr.Body.String())
	}
	if !anchorHatKennung(t, rr, "core_unavailable") {
		t.Errorf("AC-12 / F004: Fehlerkennung core_unavailable fehlt: %s", rr.Body.String())
	}
	if anchorHatKennung(t, rr, "interner_fehler") {
		t.Errorf("AC-12 / F004: Core-Fehlerrumpf darf nicht durchgereicht werden: %s", rr.Body.String())
	}
}

// AC-5: user_id nur aus der Sitzung; Nutzerfelder im Rumpf werden ignoriert
// und nicht an den Core weitergereicht; kein Ordner users/default.
func TestStagingWeatherAnchorNutzerStammtNurAusDerSitzung(t *testing.T) {
	r, s, secret, core := newAnchorRouter(t, "staging", false)
	body := `{"surface":"trip","entity_id":"trip-2244","deltas":{"gust_max_kmh":40},"user_id":"anchorB","username":"anchorB"}`
	rr := postAnchor(t, r, "anchorA", secret, body)
	if rr.Code != http.StatusOK {
		t.Fatalf("AC-5: erwartet 200, bekam %d body=%s", rr.Code, rr.Body.String())
	}
	calls := core.snapshot()
	if len(calls) != 1 {
		t.Fatalf("AC-5: Core genau einmal erwartet, Aufrufe=%v", calls)
	}
	if calls[0].userID != "anchorA" {
		t.Errorf("AC-5 Datenleck: Core bekam user_id=%q, erwartet anchorA (Sitzung)", calls[0].userID)
	}
	for _, feld := range []string{"user_id", "username"} {
		if v, ok := calls[0].body[feld]; ok && v == "anchorB" {
			t.Errorf("AC-5: Rumpf-Feld %s=anchorB darf nicht an den Core gehen: %s", feld, calls[0].raw)
		}
	}
	if calls[0].body["entity_id"] != "trip-2244" || calls[0].body["surface"] != "trip" {
		t.Errorf("AC-5: Anker-Felder muessen unveraendert ankommen: %s", calls[0].raw)
	}
	if _, err := os.Stat(filepath.Join(s.DataDir, "users", "default")); err == nil {
		t.Errorf("AC-5: Verzeichnis users/default darf nicht entstehen")
	}
}

// AC-5: zwei Nutzer -> jeder Aufruf traegt die eigene Kennung.
func TestStagingWeatherAnchorZweiNutzerJeEigeneKennung(t *testing.T) {
	r, _, secret, core := newAnchorRouter(t, "staging", false)
	for _, uid := range []string{"anchorA", "anchorB"} {
		if rr := postAnchor(t, r, uid, secret, anchorGueltig); rr.Code != http.StatusOK {
			t.Fatalf("AC-5 %s: erwartet 200, bekam %d body=%s", uid, rr.Code, rr.Body.String())
		}
	}
	calls := core.snapshot()
	if len(calls) != 2 || calls[0].userID != "anchorA" || calls[1].userID != "anchorB" {
		t.Errorf("AC-5: erwartet user_id anchorA dann anchorB, war %v", calls)
	}
}

// AC-5: fremde bzw. unbekannte ID -> der 404 des Core kommt als 404 an.
func TestStagingWeatherAnchorFremdeIdLiefert404(t *testing.T) {
	r, _, secret, _ := newAnchorRouter(t, "staging", false)
	if rr := postAnchor(t, r, "anchorA", secret, anchorGueltig); rr.Code != http.StatusOK {
		t.Fatalf("AC-5 Positivkontrolle: eigene ID erwartet 200, bekam %d body=%s", rr.Code, rr.Body.String())
	}
	for _, id := range []string{"fremd", "gibt-es-nicht"} {
		rr := postAnchor(t, r, "anchorA", secret, `{"surface":"trip","entity_id":"`+id+`","deltas":{"gust_max_kmh":40}}`)
		if rr.Code != http.StatusNotFound {
			t.Errorf("AC-5 %s: erwartet 404, bekam %d body=%s", id, rr.Code, rr.Body.String())
		}
	}
}

// AC-6 (Go-Weiterreichung): 409 trip_not_active_today kommt mit Kennung an.
func TestStagingWeatherAnchorTripNichtAktivLiefert409(t *testing.T) {
	r, _, secret, _ := newAnchorRouter(t, "staging", false)
	rr := postAnchor(t, r, "anchorA", secret, `{"surface":"trip","entity_id":"nur-morgen","deltas":{"gust_max_kmh":40}}`)
	if rr.Code != http.StatusConflict {
		t.Fatalf("AC-6: erwartet 409, bekam %d body=%s", rr.Code, rr.Body.String())
	}
	if !anchorHatKennung(t, rr, "trip_not_active_today") {
		t.Errorf("AC-6: Kennung trip_not_active_today fehlt: %s", rr.Body.String())
	}
}

// AC-11: Fehlfaelle -> 400 mit Kennung (Go validiert selbst ODER reicht die
// Core-400 durch); in keinem Fall ein erfolgreicher Core-Schreibaufruf.
func TestStagingWeatherAnchorFehlfaelleLiefern400MitKennung(t *testing.T) {
	cases := []struct{ name, body, code string }{
		{"unbekannte_metrik", `{"surface":"trip","entity_id":"trip-2244","deltas":{"gibt_es_nicht":5}}`, "unknown_metric"},
		{"text_delta", `{"surface":"trip","entity_id":"trip-2244","deltas":{"gust_max_kmh":"viel"}}`, "invalid_delta"},
		{"null_delta", `{"surface":"trip","entity_id":"trip-2244","deltas":{"gust_max_kmh":null}}`, "invalid_delta"},
		{"unbekanntes_surface", `{"surface":"radar","entity_id":"trip-2244","deltas":{"gust_max_kmh":5}}`, "invalid_surface"},
		{"compare_ohne_ort", `{"surface":"compare","entity_id":"cp-2244","deltas":{"gust_max_kmh":5}}`, "location_id_required"},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			r, _, secret, core := newAnchorRouter(t, "staging", false)
			rr := postAnchor(t, r, "anchorA", secret, c.body)
			if rr.Code != http.StatusBadRequest {
				t.Fatalf("AC-11 %s: erwartet 400, bekam %d body=%s", c.name, rr.Code, rr.Body.String())
			}
			if !anchorHatKennung(t, rr, c.code) {
				t.Errorf("AC-11 %s: Kennung %q fehlt: %s", c.name, c.code, rr.Body.String())
			}
			for _, call := range core.snapshot() {
				if call.status/100 == 2 {
					t.Errorf("AC-11 %s: Core-Aufruf mit Erfolg (Schreiben) darf nicht passieren: %v", c.name, call)
				}
			}
		})
	}
}

// AC-11: gueltige Grenzfaelle (Delta 0, negatives Delta) -> 200.
func TestStagingWeatherAnchorGrenzfaelleNullUndNegativSindGueltig(t *testing.T) {
	for _, d := range []string{"0", "-12.5"} {
		r, _, secret, _ := newAnchorRouter(t, "staging", false)
		rr := postAnchor(t, r, "anchorA", secret, `{"surface":"trip","entity_id":"trip-2244","deltas":{"gust_max_kmh":`+d+`}}`)
		if rr.Code != http.StatusOK {
			t.Errorf("AC-11: Delta %s erwartet 200, bekam %d body=%s", d, rr.Code, rr.Body.String())
		}
	}
}
