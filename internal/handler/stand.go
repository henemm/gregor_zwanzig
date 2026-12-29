package handler

import (
	"encoding/json"
	"net/http"

	"github.com/henemm/gregor-api/internal/middleware"
	"github.com/henemm/gregor-api/internal/store"
)

// StandHandler — GET /api/stand (Issue #4127, PWA-05).
// Antwort {"stand": <ganze Zahl>}: Stand der Daten des angemeldeten Nutzers.
// Die App fragt damit bei Rueckkehr nur „gibt es Neues?" und laedt erst dann.
func StandHandler(s *store.Store) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		s := s.WithUser(middleware.UserIDFromContext(r.Context()))
		stand, err := s.Stand()
		if err != nil {
			WriteError(w, r, 401, "unauthorized", nil)
			return
		}
		w.Header().Set("Content-Type", "application/json")
		w.Header().Set("Cache-Control", "no-store")
		json.NewEncoder(w).Encode(map[string]int64{"stand": stand})
	}
}
