package handler

import "net/http"

// Issue #3720: Mindest-Ruhezeit (alert_cooldown_minutes) fuer Trip und
// Ortsvergleich. Ein gemeinsamer Baustein fuer alle Schreibwege (POST/PUT
// Trip, POST/PUT Vergleich, Briefings-Pfad).

// MinAlertCooldownMinuten ist der kleinste neu setzbare Wert der Ruhezeit.
const MinAlertCooldownMinuten = 15

// alertCooldownUnzulaessig meldet, ob ein neuer Ruhezeit-Wert abgelehnt wird:
// nil (fehlt/geleert = Standard) ist erlaubt, ebenso ein unveraendert
// mitgesendeter Bestandswert (bestand) des anfragenden Nutzers, damit das
// Speichern anderer Felder nie an einem Altwert scheitert. Sonst gilt < 15
// als unzulaessig.
func alertCooldownUnzulaessig(neu, bestand *int) bool {
	if neu == nil {
		return false
	}
	if bestand != nil && *bestand == *neu {
		return false
	}
	return *neu < MinAlertCooldownMinuten
}

// alertCooldownVerletzt schreibt bei unzulaessigem Wert 400
// alert_cooldown_zu_klein und meldet true; der Aufrufer speichert dann nichts.
func alertCooldownVerletzt(w http.ResponseWriter, r *http.Request, neu, bestand *int) bool {
	return bailIf(w, r, alertCooldownUnzulaessig(neu, bestand), http.StatusBadRequest, "alert_cooldown_zu_klein")
}
