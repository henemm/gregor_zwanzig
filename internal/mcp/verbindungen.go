package mcp

// Verbindungen des Nutzers (Issue #4132, PWA-19): die App zeigt, welche
// Claude-Verbindungen bestehen, und der Nutzer trennt sie selbst. Vorbild:
// unified-inbox-app oberflaeche/app.js (#verbinden, #zugang). Der Nutzer
// kommt immer aus dem Auth-Kontext (Sitzung), nie aus der Anfrage.

import (
	"net/http"
	"sort"
	"time"

	authmw "github.com/henemm/gregor-api/internal/middleware"
)

// VerbindungenPfad ist der Sitzungs-Endpunkt der App (nicht Teil des MCP-Protokolls).
const VerbindungenPfad = "/api/mcp/verbindungen"

type verbindung struct {
	ID       string    `json:"id"`
	Name     string    `json:"name"`
	Erneuert time.Time `json:"erneuert"`
	Ablauf   time.Time `json:"ablauf"`
}

// verbindungenVon fasst die Refresh-Tokens des Nutzers je Familie zusammen.
func (a *Ablage) verbindungenVon(uid string) []verbindung {
	ablageSperre.Lock()
	t, err := a.tokensLesen()
	ablageSperre.Unlock()
	out := []verbindung{}
	if err != nil {
		return out
	}
	jetzt := a.jetzt()
	for _, e := range t.Tokens {
		if e.UserID != uid || e.Art != "refresh" || e.Benutzt != nil || e.Ablauf.Before(jetzt) {
			continue
		}
		name := "Claude"
		if c, ok := a.client(e.ClientID); ok && c.Name != "" {
			name = c.Name
		}
		out = append(out, verbindung{ID: e.Familie, Name: name,
			Erneuert: e.Ablauf.Add(-RefreshTage * 24 * time.Hour), Ablauf: e.Ablauf})
	}
	sort.Slice(out, func(i, j int) bool { return out[i].Erneuert.After(out[j].Erneuert) })
	return out
}

// trennen entfernt alle Tokens des Nutzers (familie leer) oder nur die einer Verbindung.
func (a *Ablage) trennen(uid, familie string) error {
	ablageSperre.Lock()
	defer ablageSperre.Unlock()
	t, err := a.tokensLesen()
	if err != nil {
		return err
	}
	for h, e := range t.Tokens {
		if e.UserID == uid && (familie == "" || e.Familie == familie) {
			delete(t.Tokens, h)
		}
	}
	for h, c := range a.codes {
		if c.UserID == uid && (familie == "" || c.Familie == familie) {
			delete(a.codes, h)
		}
	}
	return a.schreiben("tokens.json", t)
}

// Verbindungen: GET /api/mcp/verbindungen.
func (h *Handler) Verbindungen(w http.ResponseWriter, r *http.Request) {
	uid := authmw.UserIDFromContext(r.Context())
	_, frei := h.o.Freigegeben[uid]
	frei = frei && uid != ""
	liste := []verbindung{}
	if frei {
		liste = h.ablage.verbindungenVon(uid)
	}
	jsonAntwort(w, http.StatusOK, map[string]any{"freigegeben": frei, "adresse": h.ressource(), "verbindungen": liste})
}

// Trennen: DELETE /api/mcp/verbindungen[?id=<Verbindung>]; ohne id endet alles.
// Auch ohne Freigabe erlaubt: wer den Zugang verliert, kann Reste entfernen.
func (h *Handler) Trennen(w http.ResponseWriter, r *http.Request) {
	uid := authmw.UserIDFromContext(r.Context())
	if uid == "" {
		jsonAntwort(w, http.StatusUnauthorized, map[string]string{"error": "unauthorized"})
		return
	}
	if err := h.ablage.trennen(uid, r.URL.Query().Get("id")); err != nil {
		jsonAntwort(w, http.StatusInternalServerError, map[string]string{"error": "server_error"})
		return
	}
	jsonAntwort(w, http.StatusOK, map[string]any{"ok": true})
}
