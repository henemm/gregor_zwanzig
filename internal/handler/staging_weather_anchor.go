package handler

// Staging-only: Wetter-Anker des EIGENEN Kontos setzen — Issue #2244.
// Spec: docs/specs/modules/feat_2244_staging_wetter_anker.md
//
// Registriert nur bei GZ_ENV=staging (router.go), anmeldepflichtig. Die
// Nutzerkennung stammt ausschliesslich aus dem Auth-Kontext und geht als
// Query an den Python-Core; Nutzerfelder im Rumpf werden entfernt, bevor er
// weitergereicht wird. Abruf, Delta, Schreiben, Reset und Diagnose leben im
// Core (POST /api/_internal/staging/weather-anchor, eigene Laufzeitsperre).
// Antworten 2xx/4xx des Core werden unveraendert durchgereicht (Fehler-
// kennungen wie unknown_metric oder trip_not_active_today); ein nicht
// erreichbarer Core bzw. ein 5xx ergibt 502 core_unavailable.

import (
	"bytes"
	"encoding/json"
	"io"
	"net/http"
	"net/url"
	"time"

	"github.com/henemm/gregor-api/internal/config"
	"github.com/henemm/gregor-api/internal/middleware"
)

const anchorCoreRoute = "/api/_internal/staging/weather-anchor"

// anchorNutzerfelder werden nie an den Core weitergereicht (AC-5).
var anchorNutzerfelder = []string{"user_id", "username", "userId", "user"}

func StagingWeatherAnchorHandler(cfg config.Config) http.HandlerFunc {
	// Frischer Wetterabruf im Core kann einige Sekunden dauern.
	client := &http.Client{Timeout: 60 * time.Second}
	return func(w http.ResponseWriter, r *http.Request) {
		userID := middleware.UserIDFromContext(r.Context())
		var raw map[string]json.RawMessage
		if err := json.NewDecoder(io.LimitReader(r.Body, 16384)).Decode(&raw); err != nil || raw == nil {
			WriteError(w, r, http.StatusBadRequest, "validation_error", nil)
			return
		}
		for _, feld := range anchorNutzerfelder {
			delete(raw, feld)
		}
		payload, _ := json.Marshal(raw)
		ziel := cfg.PythonCoreURL + anchorCoreRoute + "?user_id=" + url.QueryEscape(userID)
		cr, err := client.Post(ziel, "application/json", bytes.NewReader(payload))
		if err != nil {
			WriteError(w, r, http.StatusBadGateway, "core_unavailable", nil)
			return
		}
		defer cr.Body.Close()
		body, err := io.ReadAll(io.LimitReader(cr.Body, 1<<20))
		durchreichen := cr.StatusCode/100 == 2 || cr.StatusCode/100 == 4
		if err != nil || !durchreichen {
			WriteError(w, r, http.StatusBadGateway, "core_unavailable", nil)
			return
		}
		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(cr.StatusCode)
		w.Write(body)
	}
}
