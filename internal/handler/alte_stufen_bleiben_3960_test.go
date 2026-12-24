package handler

// Issue #3960 AC-8: die alten Alarm-Stufen (`metric_alert_levels`) wirken nicht
// mehr, bleiben aber gespeichert. Zwei Nutzer mit derselben Abo-Kennung und
// verschiedenen Stufen speichern je eine andere Aenderung ueber den echten
// Handler; danach stehen die eigenen Stufen unveraendert in der eigenen Datei,
// und die Datei des anderen ist unberuehrt. Kein Mock.
//
// Spec: docs/specs/fast/feat-3960-alarme-folgen-alarm-ab.md

import (
	"net/http"
	"reflect"
	"testing"

	"github.com/henemm/gregor-api/internal/store"
)

var stufen3960 = map[string]obj{
	"nutzer-a": {"thunder_onset": "off", "freezing_level": "off", "wind_gust": "sensibel"},
	"nutzer-b": {"thunder_level": "entspannt", "precipitation_heavy_onset": "sensibel"},
}

func pruefeAlteStufen3960(
	t *testing.T, s *store.Store, h http.Handler, pfad, id string,
	aenderung func(user string) obj, stufenVon func(user string) interface{},
) {
	t.Helper()
	anderer := map[string]string{"nutzer-a": "nutzer-b", "nutzer-b": "nutzer-a"}
	for _, user := range []string{"nutzer-a", "nutzer-b"} {
		vorherAnderer := teil3Fingerprint(t, s, anderer[user], id)
		vorherSelbst := teil3Fingerprint(t, s, user, id)
		if w := ampelAnfrage(t, h, "PUT", pfad, user, "de", aenderung(user)); w.Code != http.StatusOK {
			t.Fatalf("PUT %s: %d %s", user, w.Code, w.Body.String())
		}
		if teil3Fingerprint(t, s, user, id) == vorherSelbst {
			t.Fatalf("%s: Messaufbau, die Aenderung wurde nicht gespeichert", user)
		}
		if got := stufenVon(user); !reflect.DeepEqual(got, map[string]interface{}(stufen3960[user])) {
			t.Errorf("%s: alte Stufen veraendert: %v", user, got)
		}
		if teil3Fingerprint(t, s, anderer[user], id) != vorherAnderer {
			t.Errorf("Speichern von %s veraendert die Datei von %s", user, anderer[user])
		}
	}
}

func TestAlteStufenBleiben3960_Trip_ZweiNutzer(t *testing.T) {
	s := newTestStore(t)
	for user, stufen := range stufen3960 {
		teil3SeedTrip(t, s, user, teil3AmpelA(), obj{"metric_alert_levels": stufen})
	}
	pruefeAlteStufen3960(t, s, teil3TripRouter(s), "/api/trips/"+teil3TripID+"/weather-config", teil3TripID,
		func(string) obj { return teil3BPayloadWetter() },
		func(user string) interface{} {
			return teil3LoadTrip(t, s, user).DisplayConfig["metric_alert_levels"]
		})
}

func TestAlteStufenBleiben3960_Orte_ZweiNutzer(t *testing.T) {
	s := newTestStore(t)
	for user, stufen := range stufen3960 {
		teil3SeedPreset(t, s, user, teil3AmpelA(), obj{"metric_alert_levels": stufen})
	}
	pruefeAlteStufen3960(t, s, teil3CompareRouter(s), "/api/compare/presets/"+teil3PresetID, teil3PresetID,
		func(user string) obj {
			return obj{"name": "Neu " + user, "display_config": obj{"active_metrics": []interface{}{"gust"}}}
		},
		func(user string) interface{} {
			return teil3LoadPreset(t, s, user).DisplayConfig["metric_alert_levels"]
		})
}
