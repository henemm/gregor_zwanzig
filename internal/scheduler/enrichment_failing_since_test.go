package scheduler

import (
	"net/http"
	"testing"
	"time"
)

// Issue #3879, AC-10: Feld failing_since je Pfad in /api/scheduler/status.
//
// Spec: docs/specs/modules/fix_3879_dwd_totalausfall.md (Implementation Details 5)
//
// failing_since = aeltester Eintrag nach dem letzten "ok", der selbst kein "ok"
// ist (auch "fallback" und "self_throttled"); null, wenn der juengste Stand ein
// Erfolg ist. Gelesen wird ueber das JSON der echten Statusantwort; Hilfen aus
// enrichment_health_test.go und diagnose_journal_rotation_test.go.

var failingSinceBasis = time.Date(2026, 12, 10, 8, 0, 0, 0, time.UTC)

// nach liefert eine Journalzeile h Stunden nach der Basis.
func nach(h int, path, outcome string) string {
	return enrichmentLine(failingSinceBasis.Add(time.Duration(h)*time.Hour), path, outcome, "")
}

// failingSince liest das Feld aus der Statusantwort; fehlt es, scheitert der Test.
func failingSince(t *testing.T, dir, path string) any {
	t.Helper()
	code, body, raw := callStatusEndpoint(t, newEnrichmentHealthTestScheduler(t, dir))
	if code != http.StatusOK {
		t.Fatalf("erwartet 200, bekommen %d (%s)", code, raw)
	}
	health, ok := body["enrichment_health"].(map[string]any)
	if !ok {
		t.Fatalf("enrichment_health fehlt im Status: %s", raw)
	}
	wert, vorhanden := enrichmentEntry(t, health, path)["failing_since"]
	if !vorhanden {
		t.Fatalf("failing_since fehlt fuer Pfad %q", path)
	}
	return wert
}

func TestFailingSince3879(t *testing.T) {
	const pfad = "thunder_de_direct"
	faelle := []struct {
		name         string
		vorgaenger   []string // Generation .1
		aktuell      []string
		erwarteteStd int // Stunden nach der Basis, -1 = null
	}{
		{"erfolg_dann_zwei_fehlversuche", nil,
			[]string{nach(0, pfad, "ok"), nach(2, pfad, "unavailable"), nach(5, pfad, "unavailable")}, 2},
		{"fehlversuch_dann_erfolg", nil,
			[]string{nach(0, pfad, "unavailable"), nach(3, pfad, "ok")}, -1},
		{"reine_erfolge", nil,
			[]string{nach(0, pfad, "ok"), nach(3, pfad, "ok")}, -1},
		{"dauerbetrieb_nur_ueber_vertretung", nil,
			[]string{nach(1, pfad, "fallback"), nach(4, pfad, "fallback")}, 1},
		{"eigene_drosselung_zaehlt_mit", nil,
			[]string{nach(0, pfad, "ok"), nach(1, pfad, "self_throttled"), nach(4, pfad, "unavailable")}, 1},
		{"nie_ein_erfolg", nil,
			[]string{nach(1, pfad, "unavailable"), nach(6, pfad, "unavailable")}, 1},
		{"frueherer_ausfall_zaehlt_nach_erholung_nicht", nil,
			[]string{nach(0, pfad, "unavailable"), nach(2, pfad, "ok"), nach(7, pfad, "unavailable")}, 7},
		{"zeilen_nicht_in_zeitfolge", nil,
			[]string{nach(5, pfad, "unavailable"), nach(2, pfad, "unavailable"), nach(0, pfad, "ok")}, 2},

		// Zwei Generationen: gelesen wird zuerst die aktuelle, dann .1.
		{"ausfall_beginnt_in_der_vorgaengerdatei",
			[]string{nach(0, pfad, "ok"), nach(2, pfad, "unavailable")},
			[]string{nach(5, pfad, "unavailable")}, 2},
		{"erfolg_in_der_aktuellen_verwirft_ausfall_der_vorgaengerdatei",
			[]string{nach(1, pfad, "unavailable")},
			[]string{nach(3, pfad, "ok"), nach(6, pfad, "fallback")}, 6},
		{"erfolg_am_ende_der_aktuellen",
			[]string{nach(0, pfad, "ok"), nach(1, pfad, "unavailable")},
			[]string{nach(3, pfad, "unavailable"), nach(6, pfad, "ok")}, -1},
		{"lesereihenfolge_egal_erfolg_steht_in_der_vorgaengerdatei_zuletzt",
			[]string{nach(4, pfad, "ok"), nach(8, pfad, "unavailable")},
			[]string{nach(1, pfad, "unavailable"), nach(6, pfad, "fallback")}, 6},
		{"alles_nur_in_der_vorgaengerdatei",
			[]string{nach(0, pfad, "ok"), nach(2, pfad, "unavailable")}, nil, 2},

		// Gleicher Zeitstempel: der Erfolg gewinnt, egal welche Zeile zuerst gelesen wird.
		{"gleichzeitig_erfolg_zuerst", nil,
			[]string{nach(2, pfad, "ok"), nach(2, pfad, "unavailable")}, -1},
		{"gleichzeitig_fehlversuch_zuerst", nil,
			[]string{nach(2, pfad, "unavailable"), nach(2, pfad, "ok")}, -1},
		{"gleichzeitig_erfolg_in_der_vorgaengerdatei",
			[]string{nach(2, pfad, "ok")},
			[]string{nach(2, pfad, "unavailable")}, -1},
		{"gleichzeitig_erfolg_in_der_aktuellen",
			[]string{nach(2, pfad, "unavailable")},
			[]string{nach(2, pfad, "ok")}, -1},
	}
	for _, fall := range faelle {
		t.Run(fall.name, func(t *testing.T) {
			dir := t.TempDir()
			if fall.vorgaenger != nil {
				writeEnrichmentPrev(t, dir, fall.vorgaenger...)
			}
			if fall.aktuell != nil {
				writeEnrichmentJournal(t, dir, fall.aktuell...)
			}
			var erwartet any
			if fall.erwarteteStd >= 0 {
				erwartet = failingSinceBasis.Add(time.Duration(fall.erwarteteStd) * time.Hour).Format(time.RFC3339)
			}
			if got := failingSince(t, dir, pfad); got != erwartet {
				t.Errorf("failing_since: erwartet %v, bekommen %v", erwartet, got)
			}
		})
	}
}

// AC-9/AC-10: jeder Pfad hat seinen eigenen Stand, der Erfolg in Frankreich
// beendet den Ausfall beim DWD nicht.
func TestFailingSince3879TrenntDiePfade(t *testing.T) {
	dir := t.TempDir()
	writeEnrichmentJournal(t, dir,
		nach(0, "thunder_de_direct", "ok"),
		nach(1, "thunder_de_direct", "unavailable"),
		nach(2, "thunder_fr_direct", "ok"),
		nach(3, "thunder", "ok"),
	)
	if got, want := failingSince(t, dir, "thunder_de_direct"),
		failingSinceBasis.Add(time.Hour).Format(time.RFC3339); got != want {
		t.Errorf("thunder_de_direct: erwartet %v, bekommen %v", want, got)
	}
	for _, pfad := range []string{"thunder_fr_direct", "thunder"} {
		if got := failingSince(t, dir, pfad); got != nil {
			t.Errorf("%s: erwartet null, bekommen %v", pfad, got)
		}
	}
}

// Issue #3909 (Tech-Lead-Entscheidung zu AC-10): "partial" (Teilausfall, einzelne
// Stunden ohne Gewitterwert) ist ein Erfolg wie "ok". Er beendet einen laufenden
// Ausfall (failing_since leer), zaehlt als last_success_at und erscheint nie in
// failed_units -- sonst loeste der Teilausfall die bestehende Ausfall-Alarmierung aus.
func TestFailingSince3909PartialIstErfolg(t *testing.T) {
	const pfad = "thunder_de_direct"
	faelle := []struct {
		name         string
		aktuell      []string
		erwarteteStd int // Stunden nach der Basis, -1 = null
	}{
		{"ausfall_dann_teilausfall", []string{
			nach(0, pfad, "ok"), nach(1, pfad, "unavailable"), nach(3, pfad, "partial")}, -1},
		{"nur_teilausfaelle", []string{nach(1, pfad, "partial"), nach(4, pfad, "partial")}, -1},
		{"teilausfall_dann_ausfall", []string{
			nach(1, pfad, "partial"), nach(4, pfad, "unavailable")}, 4},
	}
	for _, fall := range faelle {
		t.Run(fall.name, func(t *testing.T) {
			dir := t.TempDir()
			writeEnrichmentJournal(t, dir, fall.aktuell...)
			var erwartet any
			if fall.erwarteteStd >= 0 {
				erwartet = failingSinceBasis.Add(time.Duration(fall.erwarteteStd) * time.Hour).Format(time.RFC3339)
			}
			if got := failingSince(t, dir, pfad); got != erwartet {
				t.Errorf("failing_since: erwartet %v, bekommen %v", erwartet, got)
			}
		})
	}
}

// Issue #3909: last_success_at folgt dem juengsten "partial" wie einem "ok".
func TestEnrichmentHealth3909PartialSetztLastSuccess(t *testing.T) {
	dir := t.TempDir()
	writeEnrichmentJournal(t, dir,
		nach(0, "thunder", "ok"), nach(1, "thunder", "unavailable"), nach(2, "thunder", "partial"))
	eintrag := enrichmentEntry(t, newEnrichmentHealthTestScheduler(t, dir).EnrichmentHealth(), "thunder")
	if got, want := eintrag["last_success_at"], failingSinceBasis.Add(2*time.Hour).Format(time.RFC3339); got != want {
		t.Errorf("last_success_at: erwartet %v, bekommen %v", want, got)
	}
}

// Issue #3909: ein "partial" taucht nie in failed_units auf, auch nicht nach einem
// "unavailable" derselben Einheit (Schutz, darf schon gruen sein).
func TestEnrichmentHealth3909PartialNieInFailedUnits(t *testing.T) {
	dir := t.TempDir()
	writeEnrichmentJournal(t, dir,
		unitLine(failingSinceBasis, "thunder", "unavailable", "u1/trip-a"),
		unitLine(failingSinceBasis.Add(time.Hour), "thunder", "partial", "u1/trip-a"),
		unitLine(failingSinceBasis, "thunder", "partial", "u1/trip-b"),
	)
	if got := failedUnits(t, newEnrichmentHealthTestScheduler(t, dir).EnrichmentHealth(), "thunder"); len(got) != 0 {
		t.Errorf("failed_units: erwartet [], bekommen %v", got)
	}
}
