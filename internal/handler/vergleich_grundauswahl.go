package handler

import "github.com/henemm/gregor-api/internal/model"

// vergleichDisplayConfigAusVorlage baut die display_config eines neuen
// Orts-Briefings aus der Orts-Standardvorlage: Ampel wie bisher und
// (Issue #3047 E1) die Grundauswahl ausdruecklich als `active_metrics` in der
// Folge der Vorlage — sonst zeigte die Mail alle Zeilen, der Editor die Vorlage.
// Ohne waehlbare Groesse bleibt es beim Bestandsverhalten (nur Ampel). Die
// Auswertung je Groesse (vergleichAggregation) ist aus dem Vergleichs-Katalog
// erzeugt (#4021); Groessen ausserhalb (z. B. temperature_night) fehlen dort
// bewusst: die Mail wuerde sie verwerfen.
func vergleichDisplayConfigAusVorlage(p *model.MetricPreset) map[string]interface{} {
	dc := displayConfigAusVorlage(p, false)
	if p == nil {
		return dc
	}
	aktiv := []interface{}{}
	gesehen := map[string]bool{}
	for _, m := range p.Metrics {
		agg, ok := vergleichAggregation[m.MetricID]
		if !m.Enabled || !ok || gesehen[m.MetricID] {
			continue
		}
		gesehen[m.MetricID] = true
		aktiv = append(aktiv, map[string]interface{}{"metric_id": m.MetricID, "aggregation": agg})
	}
	if len(aktiv) == 0 {
		return dc
	}
	if dc == nil {
		dc = map[string]interface{}{}
	}
	dc["active_metrics"] = aktiv
	return dc
}
