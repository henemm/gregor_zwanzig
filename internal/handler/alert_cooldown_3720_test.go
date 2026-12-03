package handler

// Issue #3720 — Ruhezeit (alert_cooldown_minutes) hat einen Mindestwert von
// 15 Minuten fuer Trip und Ortsvergleich (AC-6, AC-7).
//
// Spec: docs/specs/modules/fix_3720_ruhezeit_mindestwert.md
//
// Festgelegte Schnittstelle (GREEN baut genau diese):
//   - neuer Wert < 15 => 400 mit Fehlercode "alert_cooldown_zu_klein"
//     (Fehlerkatalog DE/EN), es wird nichts gespeichert;
//   - fehlend oder null bleibt erlaubt (= Standard 120);
//   - ein UNVERAENDERT mitgesendeter Bestandswert (z. B. 10) bleibt erlaubt,
//     eine Aenderung auf einen anderen Wert < 15 nicht;
//   - gilt fuer ALLE Schreibwege: POST/PUT /api/trips, POST/PUT
//     /api/compare/presets, POST /api/briefings und PUT /api/briefings/{id}
//     (kind=route delegiert an den Trip-Handler, kind=vergleich hat einen
//     eigenen Merge-Zweig in briefing_subscription.go).
//
// Echte Handler, echter Store im Temp-Verzeichnis, Sprache ueber die echte
// Lang-Middleware, user_id aus dem Auth-Kontext; zwei Nutzer (alice schreibt,
// bob bleibt unberuehrt). Kein Mock. Bewusst OHNE Referenz auf neue Symbole:
// das Paket kompiliert heute, die Tests sind ROT aus dem fachlichen Grund
// (der Server nimmt 14 heute an).

import (
	"bytes"
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"testing"

	"github.com/go-chi/chi/v5"

	"github.com/henemm/gregor-api/internal/middleware"
	"github.com/henemm/gregor-api/internal/model"
	"github.com/henemm/gregor-api/internal/store"
)

const ruhezeitFehlercode3720 = "alert_cooldown_zu_klein"

func ruhezeitRouter3720(s *store.Store) http.Handler {
	r := chi.NewRouter()
	r.Use(middleware.Lang(s))
	r.Post("/api/trips", CreateTripHandler(s, ""))
	r.Put("/api/trips/{id}", UpdateTripHandler(s))
	r.Post("/api/compare/presets", CreateComparePresetHandler(s, ""))
	r.Put("/api/compare/presets/{id}", UpdateComparePresetHandler(s))
	r.Post("/api/briefings", CreateBriefingHandler(s, ""))
	r.Put("/api/briefings/{id}", UpdateBriefingHandler(s))
	return r
}

// ruhezeitAnfrage3720 sendet body als JSON-Rohtext (so ist "null" und
// "Feld fehlt" exakt steuerbar).
func ruhezeitAnfrage3720(t *testing.T, h http.Handler, method, path, user, body string) *httptest.ResponseRecorder {
	t.Helper()
	req := httptest.NewRequest(method, path, bytes.NewReader([]byte(body)))
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("Accept-Language", "de")
	req = req.WithContext(middleware.ContextWithUserID(req.Context(), user))
	w := httptest.NewRecorder()
	h.ServeHTTP(w, req)
	return w
}

func intPtr3720(v int) *int { return &v }

// ruhezeitSeed3720 legt fuer user einen Trip "t1" und einen Vergleich "c1"
// mit der Ruhezeit bestand an (nil = Feld fehlt).
func ruhezeitSeed3720(t *testing.T, s *store.Store, user string, bestand *int) {
	t.Helper()
	us := s.WithUser(user)
	trip := model.Trip{ID: "t1", Name: "Trip " + user,
		Stages: []model.Stage{{ID: "S1", Name: "D1", Date: "2026-05-01",
			Waypoints: []model.Waypoint{{ID: "W1", Name: "P", Lat: 47.0, Lon: 11.0, ElevationM: 500}}}},
		AlertCooldownMinutes: bestand,
	}
	if err := us.SaveTrip(&trip); err != nil {
		t.Fatalf("SaveTrip %s: %v", user, err)
	}
	cp := model.ComparePreset{ID: "c1", Name: "Vergleich " + user, UserID: user, Schedule: "daily",
		Profil: "ALLGEMEIN", ForecastHours: 48, HourFrom: 6, HourTo: 18,
		LocationIDs:          []string{"loc-a"},
		AlertCooldownMinutes: bestand,
	}
	if err := us.SaveComparePreset(cp); err != nil {
		t.Fatalf("SaveComparePreset %s: %v", user, err)
	}
}

// ruhezeitGespeichert3720 liest die gespeicherte Ruhezeit (nil = leer).
func ruhezeitGespeichert3720(t *testing.T, s *store.Store, user, art, id string) *int {
	t.Helper()
	us := s.WithUser(user)
	if art == "trip" {
		trip, err := us.LoadTrip(id)
		if err != nil || trip == nil {
			t.Fatalf("LoadTrip %s/%s: %v (nil=%v)", user, id, err, trip == nil)
		}
		return trip.AlertCooldownMinutes
	}
	cp, err := us.LoadComparePreset(id)
	if err != nil {
		t.Fatalf("LoadComparePreset %s/%s: %v", user, id, err)
	}
	return cp.AlertCooldownMinutes
}

// ruhezeitStand3720 liefert den gesamten gespeicherten Stand eines Nutzers
// (Trips + Vergleiche) als JSON fuer Vorher/Nachher-Vergleiche.
func ruhezeitStand3720(t *testing.T, s *store.Store, user string) string {
	t.Helper()
	us := s.WithUser(user)
	trips, err := us.LoadTrips()
	if err != nil {
		t.Fatalf("LoadTrips %s: %v", user, err)
	}
	cps, err := us.LoadComparePresets()
	if err != nil {
		t.Fatalf("LoadComparePresets %s: %v", user, err)
	}
	raw, _ := json.Marshal([]interface{}{trips, cps})
	return string(raw)
}

func fmtPtr3720(p *int) string {
	if p == nil {
		return "<leer>"
	}
	return fmt.Sprintf("%d", *p)
}

func istErfolg3720(code int) bool { return code == http.StatusOK || code == http.StatusCreated }

// ruhezeitFeld3720 baut das JSON-Fragment fuer das Feld ("" = Feld fehlt).
func ruhezeitFeld3720(wert string) string {
	if wert == "" {
		return ""
	}
	return `,"alert_cooldown_minutes":` + wert
}

type schreibweg3720 struct {
	name   string
	method string
	path   string
	art    string // "trip" | "vergleich"
	id     string // fuer PUT: gespeicherte Kennung; fuer POST Trip: neue Kennung
	body   func(feld string) string
}

// aenderungsWege3720: alle PUT-Wege auf den Bestand t1/c1. Jeder Rumpf aendert
// zusaetzlich den Namen (= "anderes Feld speichern").
func aenderungsWege3720() []schreibweg3720 {
	return []schreibweg3720{
		{"trip-put", "PUT", "/api/trips/t1", "trip", "t1",
			func(f string) string { return `{"name":"Trip umbenannt"` + f + `}` }},
		{"briefing-put-route", "PUT", "/api/briefings/t1?kind=route", "trip", "t1",
			func(f string) string { return `{"name":"Trip umbenannt"` + f + `}` }},
		{"vergleich-put", "PUT", "/api/compare/presets/c1", "vergleich", "c1",
			func(f string) string { return `{"name":"Vergleich umbenannt"` + f + `}` }},
		{"briefing-put-vergleich", "PUT", "/api/briefings/c1?kind=vergleich", "vergleich", "c1",
			func(f string) string { return `{"name":"Vergleich umbenannt"` + f + `}` }},
	}
}

const tripRumpf3720 = `"name":"Neuer Trip","stages":[{"id":"S1","name":"D1","date":"2026-05-01",` +
	`"waypoints":[{"id":"W1","name":"P","lat":47.0,"lon":11.0,"elevation_m":500}]}]`

const vergleichRumpf3720 = `"name":"Neuer Vergleich","schedule":"daily","profil":"ALLGEMEIN",` +
	`"forecast_hours":48,"hour_from":6,"hour_to":18,"location_ids":["loc-a"]`

// anlageWege3720: alle POST-Wege (Neuanlage, kein Bestand).
func anlageWege3720() []schreibweg3720 {
	return []schreibweg3720{
		{"trip-post", "POST", "/api/trips", "trip", "t-neu",
			func(f string) string { return `{"id":"t-neu",` + tripRumpf3720 + f + `}` }},
		{"briefing-post-route", "POST", "/api/briefings", "trip", "t-neu",
			func(f string) string { return `{"kind":"route","id":"t-neu",` + tripRumpf3720 + f + `}` }},
		{"vergleich-post", "POST", "/api/compare/presets", "vergleich", "",
			func(f string) string { return `{` + vergleichRumpf3720 + f + `}` }},
		{"briefing-post-vergleich", "POST", "/api/briefings", "vergleich", "",
			func(f string) string { return `{"kind":"vergleich",` + vergleichRumpf3720 + f + `}` }},
	}
}

func pruefeFehlercode3720(t *testing.T, name string, w *httptest.ResponseRecorder) {
	t.Helper()
	if w.Code != http.StatusBadRequest {
		t.Errorf("%s: Status %d, erwartet 400 (%s): %.160s", name, w.Code, ruhezeitFehlercode3720, w.Body.String())
		return
	}
	var body map[string]interface{}
	_ = json.Unmarshal(w.Body.Bytes(), &body)
	if body["code"] != ruhezeitFehlercode3720 {
		t.Errorf("%s: Fehlercode %v, erwartet %q (Body %s)", name, body["code"], ruhezeitFehlercode3720, w.Body.String())
	}
	if msg, _ := body["message"].(string); msg == "" || msg == ruhezeitFehlercode3720 {
		t.Errorf("%s: Fehlermeldung fehlt im Katalog (message=%q)", name, msg)
	}
}

// AC-6 (Aendern): neuer Wert < 15 => 400 alert_cooldown_zu_klein, nichts
// gespeichert, Daten von bob unberuehrt.
func TestRuhezeit3720_AendernUnter15WirdAbgelehnt(t *testing.T) {
	for _, weg := range aenderungsWege3720() {
		for _, wert := range []string{"14", "0", "1"} {
			weg, wert, name := weg, wert, weg.name+" wert="+wert
			t.Run(name, func(t *testing.T) {
				s := newTestStore(t)
				ruhezeitSeed3720(t, s, "alice", intPtr3720(30))
				ruhezeitSeed3720(t, s, "bob", intPtr3720(30))
				vorherA, vorherB := ruhezeitStand3720(t, s, "alice"), ruhezeitStand3720(t, s, "bob")

				w := ruhezeitAnfrage3720(t, ruhezeitRouter3720(s), weg.method, weg.path, "alice", weg.body(ruhezeitFeld3720(wert)))
				pruefeFehlercode3720(t, name, w)
				if nachA := ruhezeitStand3720(t, s, "alice"); nachA != vorherA {
					t.Errorf("%s: abgelehnte Anfrage hat bei alice gespeichert:\nvorher %s\nnachher %s", name, vorherA, nachA)
				}
				if nachB := ruhezeitStand3720(t, s, "bob"); nachB != vorherB {
					t.Errorf("%s: Daten von bob veraendert:\nvorher %s\nnachher %s", name, vorherB, nachB)
				}
			})
		}
	}
}

// AC-6 (Anlegen): neuer Wert < 15 => 400, kein Trip/Vergleich angelegt.
func TestRuhezeit3720_AnlegenUnter15WirdAbgelehnt(t *testing.T) {
	for _, weg := range anlageWege3720() {
		for _, wert := range []string{"14", "0"} {
			weg, wert, name := weg, wert, weg.name+" wert="+wert
			t.Run(name, func(t *testing.T) {
				s := newTestStore(t)
				ruhezeitSeed3720(t, s, "alice", intPtr3720(30))
				ruhezeitSeed3720(t, s, "bob", intPtr3720(30))
				vorherA, vorherB := ruhezeitStand3720(t, s, "alice"), ruhezeitStand3720(t, s, "bob")

				w := ruhezeitAnfrage3720(t, ruhezeitRouter3720(s), weg.method, weg.path, "alice", weg.body(ruhezeitFeld3720(wert)))
				pruefeFehlercode3720(t, name, w)
				if nachA := ruhezeitStand3720(t, s, "alice"); nachA != vorherA {
					t.Errorf("%s: abgelehnte Anlage hat bei alice gespeichert:\nvorher %s\nnachher %s", name, vorherA, nachA)
				}
				if nachB := ruhezeitStand3720(t, s, "bob"); nachB != vorherB {
					t.Errorf("%s: Daten von bob veraendert", name)
				}
			})
		}
	}
}

// AC-6: 15 wird beim Aendern akzeptiert und gespeichert. [Regressionsschutz]
func TestRuhezeit3720_Aendern15WirdGespeichert(t *testing.T) {
	for _, weg := range aenderungsWege3720() {
		s := newTestStore(t)
		ruhezeitSeed3720(t, s, "alice", intPtr3720(30))
		ruhezeitSeed3720(t, s, "bob", intPtr3720(30))
		w := ruhezeitAnfrage3720(t, ruhezeitRouter3720(s), weg.method, weg.path, "alice", weg.body(ruhezeitFeld3720("15")))
		if !istErfolg3720(w.Code) {
			t.Fatalf("%s: 15 muss angenommen werden, Status %d: %s", weg.name, w.Code, w.Body.String())
		}
		if got := ruhezeitGespeichert3720(t, s, "alice", weg.art, weg.id); got == nil || *got != 15 {
			t.Errorf("%s: gespeichert %s, erwartet 15", weg.name, fmtPtr3720(got))
		}
		if got := ruhezeitGespeichert3720(t, s, "bob", weg.art, weg.id); got == nil || *got != 30 {
			t.Errorf("%s: bob veraendert: %s", weg.name, fmtPtr3720(got))
		}
	}
}

// AC-6: 15, fehlend und null werden beim Anlegen akzeptiert. [Regressionsschutz]
func TestRuhezeit3720_Anlegen15FehlendNullWirdAngenommen(t *testing.T) {
	for _, weg := range anlageWege3720() {
		for _, wert := range []string{"15", "", "null"} {
			name := weg.name + " wert=" + wert
			s := newTestStore(t)
			w := ruhezeitAnfrage3720(t, ruhezeitRouter3720(s), weg.method, weg.path, "alice", weg.body(ruhezeitFeld3720(wert)))
			if !istErfolg3720(w.Code) {
				t.Fatalf("%s: Status %d, erwartet 2xx: %s", name, w.Code, w.Body.String())
			}
		}
	}
}

// AC-6: fehlend (Bestand bleibt) und null (Feld geleert = Standard) beim
// Aendern akzeptiert. [Regressionsschutz]
func TestRuhezeit3720_AendernFehlendUndNullWirdAngenommen(t *testing.T) {
	for _, weg := range aenderungsWege3720() {
		for _, fall := range []struct {
			wert   string
			erwart *int
		}{{"", intPtr3720(30)}, {"null", nil}} {
			name := weg.name + " wert=" + fall.wert
			s := newTestStore(t)
			ruhezeitSeed3720(t, s, "alice", intPtr3720(30))
			w := ruhezeitAnfrage3720(t, ruhezeitRouter3720(s), weg.method, weg.path, "alice", weg.body(ruhezeitFeld3720(fall.wert)))
			if !istErfolg3720(w.Code) {
				t.Fatalf("%s: Status %d, erwartet 2xx: %s", name, w.Code, w.Body.String())
			}
			got := ruhezeitGespeichert3720(t, s, "alice", weg.art, weg.id)
			if fmtPtr3720(got) != fmtPtr3720(fall.erwart) {
				t.Errorf("%s: gespeichert %s, erwartet %s", name, fmtPtr3720(got), fmtPtr3720(fall.erwart))
			}
		}
	}
}

// AC-7: Bestandswert 10 unveraendert mitgesendet (anderes Feld geaendert)
// => 200, bleibt 10; ohne Feld => 200, bleibt 10. [Regressionsschutz]
func TestRuhezeit3720_Bestand10UnveraendertBleibtErlaubt(t *testing.T) {
	for _, weg := range aenderungsWege3720() {
		for _, wert := range []string{"10", ""} {
			name := weg.name + " wert=" + wert
			s := newTestStore(t)
			ruhezeitSeed3720(t, s, "alice", intPtr3720(10))
			w := ruhezeitAnfrage3720(t, ruhezeitRouter3720(s), weg.method, weg.path, "alice", weg.body(ruhezeitFeld3720(wert)))
			if !istErfolg3720(w.Code) {
				t.Fatalf("%s: Speichern eines anderen Feldes mit Bestand 10 muss gelingen, Status %d: %s", name, w.Code, w.Body.String())
			}
			if got := ruhezeitGespeichert3720(t, s, "alice", weg.art, weg.id); got == nil || *got != 10 {
				t.Errorf("%s: Bestand 10 muss bleiben, gespeichert %s", name, fmtPtr3720(got))
			}
		}
	}
}

// AC-7: Bestand 10, Aenderung auf 12 => 400, bleibt 10; bob (ebenfalls 10)
// unberuehrt.
func TestRuhezeit3720_Bestand10AenderungAuf12WirdAbgelehnt(t *testing.T) {
	for _, weg := range aenderungsWege3720() {
		s := newTestStore(t)
		ruhezeitSeed3720(t, s, "alice", intPtr3720(10))
		ruhezeitSeed3720(t, s, "bob", intPtr3720(10))
		vorherB := ruhezeitStand3720(t, s, "bob")
		w := ruhezeitAnfrage3720(t, ruhezeitRouter3720(s), weg.method, weg.path, "alice", weg.body(ruhezeitFeld3720("12")))
		pruefeFehlercode3720(t, weg.name, w)
		if got := ruhezeitGespeichert3720(t, s, "alice", weg.art, weg.id); got == nil || *got != 10 {
			t.Errorf("%s: Bestand 10 muss nach Ablehnung bleiben, gespeichert %s", weg.name, fmtPtr3720(got))
		}
		if nachB := ruhezeitStand3720(t, s, "bob"); nachB != vorherB {
			t.Errorf("%s: Daten von bob veraendert", weg.name)
		}
	}
}

// Mandantentrennung: der Bestandswert von bob (10) erlaubt alice NICHT, 10 zu
// setzen -- verglichen wird mit dem Bestand des anfragenden Nutzers.
func TestRuhezeit3720_BestandFremdesNutzersZaehltNicht(t *testing.T) {
	for _, weg := range aenderungsWege3720() {
		s := newTestStore(t)
		ruhezeitSeed3720(t, s, "alice", intPtr3720(30))
		ruhezeitSeed3720(t, s, "bob", intPtr3720(10))
		w := ruhezeitAnfrage3720(t, ruhezeitRouter3720(s), weg.method, weg.path, "alice", weg.body(ruhezeitFeld3720("10")))
		pruefeFehlercode3720(t, weg.name, w)
		if got := ruhezeitGespeichert3720(t, s, "alice", weg.art, weg.id); got == nil || *got != 30 {
			t.Errorf("%s: alice muss 30 behalten, gespeichert %s", weg.name, fmtPtr3720(got))
		}
	}
}

// AC-7 (Upsert, Adversary F001): POST /api/trips auf die EIGENE bestehende
// Kennung ist ein Upsert; der gespeicherte Wert dient als Bestand. 10
// unveraendert => 200, bleibt 10; 12 => 400, bleibt 10. bob (ebenfalls 10)
// unberuehrt.
func TestRuhezeit3720_TripPostUpsertBestand10(t *testing.T) {
	wege := []schreibweg3720{
		{"trip-post-upsert", "POST", "/api/trips", "trip", "t1",
			func(f string) string { return `{"id":"t1",` + tripRumpf3720 + f + `}` }},
		{"briefing-post-route-upsert", "POST", "/api/briefings", "trip", "t1",
			func(f string) string { return `{"kind":"route","id":"t1",` + tripRumpf3720 + f + `}` }},
	}
	for _, weg := range wege {
		t.Run(weg.name+" wert=10", func(t *testing.T) {
			s := newTestStore(t)
			ruhezeitSeed3720(t, s, "alice", intPtr3720(10))
			ruhezeitSeed3720(t, s, "bob", intPtr3720(10))
			vorherB := ruhezeitStand3720(t, s, "bob")
			w := ruhezeitAnfrage3720(t, ruhezeitRouter3720(s), weg.method, weg.path, "alice", weg.body(ruhezeitFeld3720("10")))
			if !istErfolg3720(w.Code) {
				t.Fatalf("%s: Upsert mit unveraendertem Bestand 10 muss gelingen, Status %d: %s", weg.name, w.Code, w.Body.String())
			}
			if got := ruhezeitGespeichert3720(t, s, "alice", weg.art, weg.id); got == nil || *got != 10 {
				t.Errorf("%s: Bestand 10 muss bleiben, gespeichert %s", weg.name, fmtPtr3720(got))
			}
			if nachB := ruhezeitStand3720(t, s, "bob"); nachB != vorherB {
				t.Errorf("%s: Daten von bob veraendert", weg.name)
			}
		})
		t.Run(weg.name+" wert=12", func(t *testing.T) {
			s := newTestStore(t)
			ruhezeitSeed3720(t, s, "alice", intPtr3720(10))
			ruhezeitSeed3720(t, s, "bob", intPtr3720(10))
			vorherB := ruhezeitStand3720(t, s, "bob")
			w := ruhezeitAnfrage3720(t, ruhezeitRouter3720(s), weg.method, weg.path, "alice", weg.body(ruhezeitFeld3720("12")))
			pruefeFehlercode3720(t, weg.name, w)
			if got := ruhezeitGespeichert3720(t, s, "alice", weg.art, weg.id); got == nil || *got != 10 {
				t.Errorf("%s: Bestand 10 muss nach Ablehnung bleiben, gespeichert %s", weg.name, fmtPtr3720(got))
			}
			if nachB := ruhezeitStand3720(t, s, "bob"); nachB != vorherB {
				t.Errorf("%s: Daten von bob veraendert", weg.name)
			}
		})
	}
}
