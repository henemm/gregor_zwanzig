package handler

// Issue #1250 Scheibe 6 (ADR-0023 KL-6): /api/briefings* dispatcht per kind ueber
// die BESTEHENDEN Stores (route->Trip, vergleich->ComparePreset, kein briefings/-Store); kind ist immer explizit, nie per Store-Probing geraten.

import (
	"bytes"
	"encoding/json"
	"io"
	"net/http"
	"time"

	"github.com/go-chi/chi/v5"
	"github.com/henemm/gregor-api/internal/i18n"
	"github.com/henemm/gregor-api/internal/middleware"
	"github.com/henemm/gregor-api/internal/store"
)

// Issue #1396 S1: ":=" statt "=" beim WithUser-Aufruf — Begruendung
// ausfuehrlich in trip.go:10-28 (Kommentar ueber TripsHandler).

const (
	briefingKindRoute     = "route"
	briefingKindVergleich = "vergleich"
)

func isValidBriefingKind(kind string) bool {
	return kind == briefingKindRoute || kind == briefingKindVergleich
}

// bailIf schreibt das Fehlerobjekt (WriteError, Issue #2675) mit status und
// meldet true, wenn cond gilt — fasst die wiederholten Fehler-/Nicht-gefunden-
// Pruefungen unten in einen Aufruf. Das Alt-Feld error (= code) bleibt.
func bailIf(w http.ResponseWriter, r *http.Request, cond bool, status int, code string) bool {
	if !cond {
		return false
	}
	WriteError(w, r, status, code, nil)
	return true
}

// GET /api/briefings/{id}?kind=route|vergleich
func GetBriefingHandler(s *store.Store) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		kind := r.URL.Query().Get("kind")
		if !isValidBriefingKind(kind) {
			WriteError(w, r, http.StatusBadRequest, "kind_required", nil)
			return
		}
		// Issue #1395 S6: ":=" statt "=" — die Closure-Variable ist zwischen
		// allen gleichzeitigen Anfragen geteilt, und der Sperrschluessel
		// (LockBriefing) haengt an s.UserID. Siehe compare_preset.go.
		s := s.WithUser(middleware.UserIDFromContext(r.Context()))
		id := chi.URLParam(r, "id")
		// Issue #2140 Scheibe 2: Segment-Pruefung vor dem ersten Store-Aufruf.
		if bailIf(w, r, !store.ValidEntityID(id), http.StatusBadRequest, "validation_error") {
			return
		}

		if kind == briefingKindRoute {
			// Issue #2285 AC-4: Sperre + ETag symmetrisch zum vergleich-Zweig
			// unten und zu GetTripHandler (trip.go) -- Sperre VOR LoadTrip,
			// kein Selbst-Blockierer: dieser Zweig laedt selbst und
			// delegiert NICHT an GetTripHandler.
			unlockB, okB := lockBriefingOr503(w, r, s, id)
			if !okB {
				return
			}
			defer unlockB()
			trip, err := s.LoadTrip(id)
			if bailIf(w, r, err != nil, http.StatusInternalServerError, "store_error") {
				return
			}
			if bailIf(w, r, trip == nil, http.StatusNotFound, "not_found") {
				return
			}
			trip.Kind = briefingKindRoute
			fp, fpErr := s.BriefingFingerprint(id)
			setETagHeader(w, fp, fpErr)
			writeJSON(w, http.StatusOK, trip)
			return
		}

		// Issue #1395 S6: Sperre beim Lesen — nur so gehoert der ausgelieferte
		// Stempel zum ausgelieferten Rumpf (analog GetComparePresetHandler).
		// Ausschliesslich im vergleich-Zweig: der route-Zweig oben laedt selbst
		// und ist nicht Teil dieser Scheibe.
		unlockB, okB := lockBriefingOr503(w, r, s, id)
		if !okB {
			return
		}
		defer unlockB()

		// Issue #1250 Scheibe 7b: per-Datei-Read ueber die neue Store-API
		// (kind-Guard inklusive) statt Array-Scan.
		preset, err := s.LoadComparePreset(id)
		if bailIf(w, r, err != nil, http.StatusInternalServerError, "store_error") {
			return
		}
		if bailIf(w, r, preset == nil, http.StatusNotFound, "not_found") {
			return
		}
		preset.Kind = briefingKindVergleich
		fp, fpErr := s.BriefingFingerprint(id)
		setETagHeader(w, fp, fpErr)
		writeJSON(w, http.StatusOK, preset)
	}
}

// GET /api/briefings — Aggregat aus beiden Alt-Stores, kind-getaggt.
func ListBriefingsHandler(s *store.Store) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		s := s.WithUser(middleware.UserIDFromContext(r.Context()))
		trips, err := s.LoadTrips()
		if bailIf(w, r, err != nil, http.StatusInternalServerError, "store_error") {
			return
		}
		presets, err := s.LoadComparePresets()
		if bailIf(w, r, err != nil, http.StatusInternalServerError, "store_error") {
			return
		}
		items := make([]interface{}, 0, len(trips)+len(presets))
		for i := range trips {
			trips[i].Kind = briefingKindRoute
			items = append(items, trips[i])
		}
		for i := range presets {
			presets[i].Kind = briefingKindVergleich
			items = append(items, presets[i])
		}
		writeJSON(w, http.StatusOK, items)
	}
}

// POST /api/briefings — kind aus Body, delegiert an Create*Handler (kein
// duplizierter Validierungs-/Persistenzcode).
func CreateBriefingHandler(s *store.Store, pythonURL string) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		bodyBytes, err := io.ReadAll(r.Body)
		if bailIf(w, r, err != nil, http.StatusBadRequest, "bad_request") {
			return
		}
		var probe struct {
			Kind string `json:"kind"`
		}
		if err := json.Unmarshal(bodyBytes, &probe); bailIf(w, r, err != nil || !isValidBriefingKind(probe.Kind), http.StatusBadRequest, "kind_required") {
			return
		}
		r.Body = io.NopCloser(bytes.NewReader(bodyBytes))
		if probe.Kind == briefingKindRoute {
			CreateTripHandler(s, pythonURL).ServeHTTP(w, r)
			return
		}
		CreateComparePresetHandler(s, pythonURL).ServeHTTP(w, r)
	}
}

// DELETE /api/briefings/{id}?kind=route|vergleich — delegiert an Delete*Handler.
func DeleteBriefingHandler(s *store.Store) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		kind := r.URL.Query().Get("kind")
		if !isValidBriefingKind(kind) {
			WriteError(w, r, http.StatusBadRequest, "kind_required", nil)
			return
		}
		if kind == briefingKindRoute {
			DeleteTripHandler(s).ServeHTTP(w, r)
			return
		}
		DeleteComparePresetHandler(s).ServeHTTP(w, r)
	}
}

// mergeBriefingPatch mergt Patch-Felder in existing (AC-22): Top-Level-Felder
// ueberschreiben, fehlende bleiben erhalten. Ist ein Feld auf BEIDEN Seiten
// selbst ein JSON-Objekt (z.B. display_config), wird es zusaetzlich per
// mergeConfigMap (#1159-Kernel, config_merge.go) eine Ebene tiefer gemergt
// statt blind ersetzt — sonst loescht {"display_config":{"A":9}} alle
// anderen display_config-Keys (GR221-Klasse).
//
// Issue #1895 S3a (AC-36/AC-37): ein Top-Level-null auf GENAU
// alert_metric_channels ist ein No-Op (wie beim Trip-Pointer-DTO); fuer alle
// anderen Felder ueberschreibt null den Bestandswert wie bisher.
func mergeBriefingPatch(existing interface{}, patch []byte) ([]byte, error) {
	existingBytes, err := json.Marshal(existing)
	if err != nil {
		return nil, err
	}
	var base map[string]interface{}
	if err := json.Unmarshal(existingBytes, &base); err != nil {
		return nil, err
	}
	var overlay map[string]interface{}
	if err := json.Unmarshal(patch, &overlay); err != nil {
		return nil, err
	}
	for k, v := range overlay {
		if v == nil && k == "alert_metric_channels" {
			continue
		}
		if nestedNew, ok := v.(map[string]interface{}); ok {
			if nestedOld, ok2 := base[k].(map[string]interface{}); ok2 {
				base[k] = mergeConfigMap(nestedOld, nestedNew)
				continue
			}
		}
		base[k] = v
	}
	return json.Marshal(base)
}

// PUT /api/briefings/{id}?kind=route|vergleich. route delegiert an
// UpdateTripHandler (dessen Pointer-DTO ist bereits teil-body-sicher UND
// fälschungssicher — kein paused_at/archived_at im DTO). vergleich behaelt
// den Merge (Alt-Compare-PUT ist fuer Klartext-Felder wie location_ids NICHT
// teil-body-sicher), restauriert danach dieselben server-verwalteten Felder
// wie UpdateComparePresetHandler (compare_preset.go:278-283, :394-402) und
// ehrt den end_date:""-Loesch-Sentinel (compare_preset.go:408).
func UpdateBriefingHandler(s *store.Store) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		kind := r.URL.Query().Get("kind")
		if !isValidBriefingKind(kind) {
			WriteError(w, r, http.StatusBadRequest, "kind_required", nil)
			return
		}
		// Issue #1395 S6: KEINE Sperre vor dieser Weiche. UpdateTripHandler nimmt
		// fuer dieselbe <Nutzer, ID> bereits dieselbe Sperre (S2), und
		// LockBriefing ist eine sync.Mutex-Sperre — nicht wiedereintrittsfaehig.
		// Eine Sperre hier waere fuer jeden kind=route-Aufruf ein sicherer
		// Selbst-Blockierer (AC-11).
		if kind == briefingKindRoute {
			UpdateTripHandler(s).ServeHTTP(w, r)
			return
		}

		s := s.WithUser(middleware.UserIDFromContext(r.Context()))
		id := chi.URLParam(r, "id")
		// Issue #2140 Scheibe 2: Segment-Pruefung vor dem ersten Store-Aufruf.
		if bailIf(w, r, !store.ValidEntityID(id), http.StatusBadRequest, "validation_error") {
			return
		}

		// Ab hier gilt der volle Nebenlaeufigkeitsschutz des Preset-Schreibwegs:
		// dieselbe Sperre und derselbe Fingerabdruck wie
		// UpdateComparePresetHandler — sonst waere dieser Weg dessen Umgehung.
		unlockB, okB := lockBriefingOr503(w, r, s, id)
		if !okB {
			return
		}
		defer unlockB()

		oldFp, fpErr := s.BriefingFingerprint(id)
		if bailIf(w, r, fpErr != nil, http.StatusInternalServerError, "store_error") {
			return
		}

		patch, err := io.ReadAll(r.Body)
		if bailIf(w, r, err != nil, http.StatusBadRequest, "bad_request") {
			return
		}
		// Issue #2792 S1a: ungueltige Profil-Ampel nie speichern.
		if bailIf(w, r, patchAmpelUngueltig(patch, true), http.StatusBadRequest, "ampel_ungueltig") {
			return
		}

		presets, err := s.LoadComparePresets()
		if bailIf(w, r, err != nil, http.StatusInternalServerError, "store_error") {
			return
		}
		idx := findComparePresetIdx(presets, id)
		if bailIf(w, r, idx < 0, http.StatusNotFound, "not_found") {
			return
		}
		original := presets[idx]

		// Vorbedingung VOR dem Merge: stimmt sie nicht, wird nichts geschrieben.
		if !ifMatchAllows(r.Header.Get("If-Match"), oldFp) {
			writePreconditionFailed(w, r)
			return
		}

		// Issue #2285: derselbe Merge-Kernel wie UpdateComparePresetHandler
		// (compare_preset.go) -- Server-Feld-Restauration, Legacy-Sentinels
		// und Normalisierung leben jetzt an EINER Stelle statt zweimal.
		preset, err := applyComparePresetPatch(original, id, patch, time.Now().UTC())
		if bailIf(w, r, err != nil, http.StatusBadRequest, "bad_request") {
			return
		}
		if err := validateComparePreset(preset); err != nil {
			WriteError(w, r, http.StatusBadRequest, "validation_error", i18n.Args{"detail": err.Error()})
			return
		}
		if presetGrenzenVerletzt(w, r, &original, preset) {
			return
		}
		// Issue #3720: Mindest-Ruhezeit wie UpdateComparePresetHandler.
		if alertCooldownVerletzt(w, r, preset.AlertCooldownMinutes, original.AlertCooldownMinutes) {
			return
		}
		// Issue #1250 Scheibe 7b: nur die eigene Datei per-Datei zurueckschreiben.
		if err := s.SaveComparePreset(preset); err != nil {
			writeSaveError(w, r, err)
			return
		}
		newFp, newFpErr := s.BriefingFingerprint(id)
		setETagHeader(w, newFp, newFpErr)
		writeJSON(w, http.StatusOK, preset)
	}
}
