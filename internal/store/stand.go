package store

import (
	"os"
	"path/filepath"
)

// Issue #4127 (PWA-05) — Stand der Nutzerdaten.
//
// Eine ganze Zahl (Mikrosekunden der juengsten Aenderungszeit), die mit jeder
// Aenderung der Daten dieses Nutzers steigt. Zaehlt die Zeit der Ordner mit:
// Loeschen und Anlegen aendern den Ordner, der Stand faellt also nie zurueck.
// Nur Nutzerdaten, die die Oberflaeche zeigt (Briefings/Trips, Orte, Gruppen,
// Metrik-Vorlagen) — Protokolle und Zwischenstaende des Zeitplans zaehlen nicht,
// sonst wuerde jede Nacht-Ausfuehrung ein Neuzeichnen ausloesen.
// Zahl bleibt unter 2^53 (JavaScript-sicher): Mikrosekunden seit 1970 ~ 1,8e15.
func (s *Store) Stand() (int64, error) {
	if err := s.requireUser(); err != nil {
		return 0, err
	}
	basis := filepath.Join(s.DataDir, "users", s.UserID)
	var neuester int64
	zeit := func(pfad string) {
		if fi, err := os.Stat(pfad); err == nil {
			if us := fi.ModTime().UnixMicro(); us > neuester {
				neuester = us
			}
		}
	}
	for _, datei := range []string{"groups.json", "metric_presets.json"} {
		zeit(filepath.Join(basis, datei))
	}
	for _, ordner := range []string{"briefings", "locations"} {
		pfad := filepath.Join(basis, ordner)
		zeit(pfad)
		eintraege, err := os.ReadDir(pfad)
		if err != nil {
			continue
		}
		for _, e := range eintraege {
			zeit(filepath.Join(pfad, e.Name()))
		}
	}
	return neuester, nil
}
