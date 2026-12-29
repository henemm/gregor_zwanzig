package handler

// Issue #4135 (PWA-25): Fehler und Haenger vom Geraet an den eigenen Dienst.
// Spec: docs/specs/fast/geraete-fehlermeldung.md (AC-1 bis AC-5).

import (
	"bytes"
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"github.com/henemm/gregor-api/internal/middleware"
)

func sendeGeraeteLog(t *testing.T, h http.HandlerFunc, nutzer string, body any) *httptest.ResponseRecorder {
	t.Helper()
	raw, _ := json.Marshal(body)
	req := httptest.NewRequest("POST", "/api/device-log", bytes.NewReader(raw))
	if nutzer != "" {
		req = req.WithContext(middleware.ContextWithUserID(context.Background(), nutzer))
	}
	w := httptest.NewRecorder()
	h(w, req)
	return w
}

func zeile(s int, k string) map[string]any {
	return map[string]any{"s": s, "t": time.Now().UnixMilli(), "k": k, "d": map[string]any{"p": "/api/trips"}}
}

func dateiZeilen(t *testing.T, dir, nutzer string) []string {
	t.Helper()
	raw, err := os.ReadFile(filepath.Join(dir, "users", nutzer, "device_log.jsonl"))
	if err != nil {
		return nil
	}
	return strings.Split(strings.TrimSpace(string(raw)), "\n")
}

func TestDeviceLog_GueltigeZeilenLandenBeimNutzer(t *testing.T) { // AC-1
	s := newTestStore(t)
	h := DeviceLogHandler(s)
	w := sendeGeraeteLog(t, h, "alice", map[string]any{"device": "geraet-0001", "lines": []any{zeile(1, "start"), zeile(2, "error")}})
	if w.Code != 200 {
		t.Fatalf("erwartet 200, war %d: %s", w.Code, w.Body.String())
	}
	if n := len(dateiZeilen(t, s.DataDir, "alice")); n != 2 {
		t.Fatalf("erwartet 2 Zeilen, waren %d", n)
	}
}

func TestDeviceLog_ZweiNutzerGetrenntUndAnonym401(t *testing.T) { // AC-2
	s := newTestStore(t)
	h := DeviceLogHandler(s)
	sendeGeraeteLog(t, h, "alice", map[string]any{"device": "geraet-0001", "lines": []any{zeile(1, "start")}})
	sendeGeraeteLog(t, h, "bob", map[string]any{"device": "geraet-0002", "lines": []any{zeile(1, "offline"), zeile(2, "online")}})
	if n := len(dateiZeilen(t, s.DataDir, "alice")); n != 1 {
		t.Fatalf("alice: erwartet 1, war %d", n)
	}
	if n := len(dateiZeilen(t, s.DataDir, "bob")); n != 2 {
		t.Fatalf("bob: erwartet 2, war %d", n)
	}
	for _, z := range dateiZeilen(t, s.DataDir, "alice") {
		if strings.Contains(z, "offline") {
			t.Fatalf("Zeile von bob bei alice: %s", z)
		}
	}
	w := sendeGeraeteLog(t, h, "", map[string]any{"device": "geraet-0003", "lines": []any{zeile(1, "start")}})
	if w.Code != 401 {
		t.Fatalf("anonym: erwartet 401, war %d", w.Code)
	}
	if _, err := os.Stat(filepath.Join(s.DataDir, "users", "default")); err == nil {
		t.Fatal("anonymer Aufruf darf keinen default-Ordner anlegen")
	}
}

func TestDeviceLog_UngueltigeBodysAbgelehnt(t *testing.T) { // AC-3
	s := newTestStore(t)
	h := DeviceLogHandler(s)
	viele := make([]any, 501)
	for i := range viele {
		viele[i] = zeile(i+1, "req")
	}
	gross := zeile(1, "error")
	gross["d"] = map[string]any{"m": strings.Repeat("x", 2100)}
	fremd := zeile(1, "error")
	fremd["extra"] = "x"
	faelle := map[string]any{
		"leer":           map[string]any{"device": "geraet-0001", "lines": []any{}},
		"zu viele":       map[string]any{"device": "geraet-0001", "lines": viele},
		"pfad im gerät":  map[string]any{"device": "../../etc", "lines": []any{zeile(1, "start")}},
		"gross-art":      map[string]any{"device": "geraet-0001", "lines": []any{zeile(1, "Start")}},
		"daten zu gross": map[string]any{"device": "geraet-0001", "lines": []any{gross}},
		"unbekanntes":    map[string]any{"device": "geraet-0001", "lines": []any{fremd}},
		"feld oben":      map[string]any{"device": "geraet-0001", "lines": []any{zeile(1, "start")}, "inhalt": "x"},
	}
	for name, body := range faelle {
		if w := sendeGeraeteLog(t, h, "alice", body); w.Code != 400 {
			t.Errorf("%s: erwartet 400, war %d", name, w.Code)
		}
	}
	if n := len(dateiZeilen(t, s.DataDir, "alice")); n > 0 {
		t.Fatalf("nichts darf geschrieben sein, waren %d", n)
	}
}

func TestDeviceLog_WiederholtesSendenSpeichertNichtDoppelt(t *testing.T) { // AC-4
	s := newTestStore(t)
	h := DeviceLogHandler(s)
	body := map[string]any{"device": "geraet-0001", "lines": []any{zeile(1, "start"), zeile(2, "error")}}
	sendeGeraeteLog(t, h, "alice", body)
	sendeGeraeteLog(t, h, "alice", body)
	if n := len(dateiZeilen(t, s.DataDir, "alice")); n != 2 {
		t.Fatalf("erwartet 2, waren %d", n)
	}
}

func TestDeviceLog_AlteZeilenFallenWegUndObergrenze(t *testing.T) { // AC-5
	s := newTestStore(t)
	h := DeviceLogHandler(s)
	alt := zeile(1, "start")
	alt["t"] = time.Now().Add(-61 * 24 * time.Hour).UnixMilli()
	sendeGeraeteLog(t, h, "alice", map[string]any{"device": "geraet-0001", "lines": []any{alt, zeile(2, "error")}})
	z := dateiZeilen(t, s.DataDir, "alice")
	if len(z) != 1 || !strings.Contains(z[0], "error") {
		t.Fatalf("nur die frische Zeile erwartet, war %v", z)
	}
	for batch := 0; batch < 45; batch++ {
		lines := make([]any, 500)
		for i := range lines {
			lines[i] = zeile(1000+batch*500+i, "req")
		}
		sendeGeraeteLog(t, h, "alice", map[string]any{"device": "geraet-0001", "lines": lines})
	}
	if n := len(dateiZeilen(t, s.DataDir, "alice")); n != 20000 {
		t.Fatalf("Obergrenze 20000 erwartet, war %d", n)
	}
}
