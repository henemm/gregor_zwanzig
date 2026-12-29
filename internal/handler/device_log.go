package handler

// Issue #4135 (PWA-25, Epic #4125): Fehler und Haenger vom Geraet des Nutzers
// an den eigenen Dienst melden, OHNE Inhalte. Vorbild: kotoba_line
// server/src/routes/device-log.js. Spec: docs/specs/fast/geraete-fehlermeldung.md.
//
// Ablage je Nutzer: data/users/<user_id>/device_log.jsonl (eine Zeile je
// Eintrag, Kennung des Geraets und laufende Nummer dienen der Entdoppelung).

import (
	"bytes"
	"encoding/json"
	"net/http"
	"os"
	"path/filepath"
	"regexp"
	"strconv"
	"sync"
	"time"

	"github.com/henemm/gregor-api/internal/middleware"
	"github.com/henemm/gregor-api/internal/store"
)

const (
	deviceLogKeepDays  = 60
	deviceLogMaxLines  = 20000
	deviceLogMaxBatch  = 500
	deviceLogDataMax   = 2000
	deviceLogBodyLimit = 512 << 10
)

var (
	deviceLogDeviceRe = regexp.MustCompile(`^[A-Za-z0-9-]{8,64}$`)
	deviceLogKindRe   = regexp.MustCompile(`^[a-z_]{1,32}$`)
	deviceLogMu       sync.Mutex
)

type deviceLogLine struct {
	S int64           `json:"s"`
	T int64           `json:"t"`
	K string          `json:"k"`
	D json.RawMessage `json:"d,omitempty"`
}

type deviceLogBody struct {
	Device string          `json:"device"`
	Lines  []deviceLogLine `json:"lines"`
}

// storedDeviceLogLine ist die abgelegte Zeile (mit Geraet).
type storedDeviceLogLine struct {
	Device string          `json:"device"`
	S      int64           `json:"s"`
	T      int64           `json:"t"`
	K      string          `json:"k"`
	D      json.RawMessage `json:"d,omitempty"`
}

func deviceLogValid(b *deviceLogBody) bool {
	if !deviceLogDeviceRe.MatchString(b.Device) || len(b.Lines) < 1 || len(b.Lines) > deviceLogMaxBatch {
		return false
	}
	for _, l := range b.Lines {
		if l.S < 1 || l.T < 0 || !deviceLogKindRe.MatchString(l.K) || len(l.D) > deviceLogDataMax {
			return false
		}
		if len(l.D) > 0 && l.D[0] != '{' {
			return false
		}
	}
	return true
}

// DeviceLogHandler: POST /api/device-log (nur angemeldet).
func DeviceLogHandler(s *store.Store) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		userID := middleware.UserIDFromContext(r.Context())
		if userID == "" || !store.ValidUserID(userID) {
			WriteError(w, r, http.StatusUnauthorized, "unauthorized", nil)
			return
		}
		dec := json.NewDecoder(http.MaxBytesReader(w, r.Body, deviceLogBodyLimit))
		dec.DisallowUnknownFields()
		var body deviceLogBody
		if err := dec.Decode(&body); err != nil || !deviceLogValid(&body) {
			WriteError(w, r, http.StatusBadRequest, "invalid_request", nil)
			return
		}
		if err := appendDeviceLog(filepath.Join(s.DataDir, "users", userID, "device_log.jsonl"), &body, time.Now()); err != nil {
			WriteError(w, r, http.StatusInternalServerError, "internal_error", nil)
			return
		}
		w.Header().Set("Content-Type", "application/json")
		_, _ = w.Write([]byte(`{"ok":true}`))
	}
}

func appendDeviceLog(path string, body *deviceLogBody, now time.Time) error {
	deviceLogMu.Lock()
	defer deviceLogMu.Unlock()
	cutoff := now.Add(-deviceLogKeepDays * 24 * time.Hour).UnixMilli()
	var kept []storedDeviceLogLine
	seen := map[string]bool{}
	if raw, err := os.ReadFile(path); err == nil {
		for _, ln := range bytes.Split(raw, []byte("\n")) {
			var e storedDeviceLogLine
			if len(ln) == 0 || json.Unmarshal(ln, &e) != nil || e.T < cutoff {
				continue
			}
			kept = append(kept, e)
			seen[deviceLogKey(e.Device, e.S)] = true
		}
	}
	for _, l := range body.Lines {
		if l.T < cutoff || seen[deviceLogKey(body.Device, l.S)] {
			continue
		}
		seen[deviceLogKey(body.Device, l.S)] = true
		kept = append(kept, storedDeviceLogLine{Device: body.Device, S: l.S, T: l.T, K: l.K, D: l.D})
	}
	if len(kept) > deviceLogMaxLines {
		kept = kept[len(kept)-deviceLogMaxLines:]
	}
	var out bytes.Buffer
	for _, e := range kept {
		b, _ := json.Marshal(e)
		out.Write(b)
		out.WriteByte('\n')
	}
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return err
	}
	tmp := path + ".tmp"
	if err := os.WriteFile(tmp, out.Bytes(), 0o644); err != nil {
		return err
	}
	return os.Rename(tmp, path)
}

func deviceLogKey(device string, s int64) string {
	return device + ":" + strconv.FormatInt(s, 10)
}
