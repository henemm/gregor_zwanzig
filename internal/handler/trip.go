package handler

import (
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"strconv"
	"strings"
	"time"

	"github.com/go-chi/chi/v5"
	"github.com/henemm/gregor-api/internal/i18n"
	"github.com/henemm/gregor-api/internal/middleware"
	"github.com/henemm/gregor-api/internal/model"
	"github.com/henemm/gregor-api/internal/store"
)

// Issue #1395 S2 — WARUM ":=" und nicht "=" beim WithUser-Aufruf in jedem
// Handler dieser Datei:
//
// "s = s.WithUser(...)" schreibt in die von der Closure GETEILTE Variable. Der
// http.Server ruft denselben Handler-Wert aus einer Goroutine je Anfrage auf —
// zwei gleichzeitige Anfragen ueberschrieben sich damit gegenseitig den Store,
// im schlimmsten Fall ueber Nutzergrenzen hinweg (Anfrage A schreibt danach mit
// der UserID von Anfrage B). Der Race-Detektor weist das an dieser Zeile nach,
// sobald ein Test denselben Handler nebenlaeufig aufruft
// (TestUpdateTripHandler_ConcurrentWritesWithoutIfMatch_FileStaysValid).
// ":=" legt eine anfragelokale Variable an (die rechte Seite meint weiterhin
// die aeussere) — sonst waere der Sperr-/Fingerabdruck-Schluessel dieser
// Scheibe unter Last nicht verlaesslich.
func TripsHandler(s *store.Store) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		s := s.WithUser(middleware.UserIDFromContext(r.Context()))
		trips, err := s.LoadTrips()
		if err != nil {
			WriteError(w, r, 500, "store_error", nil)
			return
		}

		// Issue #1280: Read-Heilung laeuft seit dem Adversary-Nachtrag zentral
		// in s.LoadTrips() (internal/store/trip.go) — trips kommen hier bereits
		// geheilt an, kein Handler-spezifischer Heal-Call mehr noetig.
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(trips)
	}
}

func TripHandler(s *store.Store) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		s := s.WithUser(middleware.UserIDFromContext(r.Context()))
		id := chi.URLParam(r, "id")
		if rejectInvalidEntityID(w, r, id) {
			return
		}

		// Issue #1395 S2: Sperre auch beim Lesen — sonst koennte ein
		// gleichzeitiger PUT zwischen Fingerabdruck und Serialisierung
		// dazwischenfunken, und der Client haelt einen Stempel, der nicht zum
		// ausgelieferten Rumpf gehoert.
		unlockB, okB := lockBriefingOr503(w, r, s, id)
		if !okB {
			return
		}
		defer unlockB()

		trip, err := s.LoadTrip(id)
		if err != nil {
			WriteError(w, r, 500, "store_error", nil)
			return
		}

		if trip == nil {
			WriteError(w, r, 404, "not_found", nil)
			return
		}

		// Issue #1280: Read-Heilung laeuft seit dem Adversary-Nachtrag zentral
		// in s.LoadTrip() (internal/store/trip.go) — trip kommt hier bereits
		// geheilt an (verschachtelt + Flach-Feld), kein Handler-Heal-Call mehr.
		//
		// Issue #1395 S2: Stempel des ausgelieferten Standes. Der Fingerabdruck
		// kommt aus den Bytes AUF PLATTE, nicht aus dem geheilten Objekt — er
		// muss zu dem passen, was ein PUT spaeter als Vorbedingung prueft.
		fp, fpErr := s.BriefingFingerprint(id)
		setETagHeader(w, fp, fpErr)
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(trip)
	}
}

// rejectInvalidEntityID weist eine Entitaets-Kennung ab, die kein sicheres
// Pfadsegment ist (Issue #2140 Scheibe 2). Vor-Pruefung VOR dem ersten
// Store-Aufruf, damit die Route einen sauberen 400er im bestehenden
// validation_error-Muster liefert statt eines 404/204/500 aus dem Store.
// Die eigentliche Sperre sitzt im Store (store.ValidEntityID) und faengt
// auch Aufrufer, die hier nicht vorbeikommen.
func rejectInvalidEntityID(w http.ResponseWriter, r *http.Request, id string) bool {
	if store.ValidEntityID(id) {
		return false
	}
	WriteError(w, r, 400, "validation_error", i18n.Args{"detail": "invalid id"})
	return true
}

func validateTrip(t model.Trip) error {
	if t.ID == "" {
		return fmt.Errorf("id required")
	}
	// Issue #2140 Scheibe 2: die Kennung landet ueber SaveTrip in einem
	// Dateipfad — ein Trenner darin bricht aus dem Nutzerverzeichnis aus.
	if !store.ValidEntityID(t.ID) {
		return fmt.Errorf("invalid id")
	}
	if t.Name == "" {
		return fmt.Errorf("name required")
	}
	// Stages-leer ist zulaessig: Trip-Detail-Overview muss einen leeren Empty-State
	// rendern koennen (Epic #135 Step 4, AC-15). Wizard-Drafts und frisch
	// erstellte Trips landen ohne Stages im Store, bevor der User Etappen plant.
	// Der Backend-Validator beschraenkt sich auf die echten Korrektheitskriterien.
	for _, s := range t.Stages {
		for _, wp := range s.Waypoints {
			if wp.Lat == 0 && wp.Lon == 0 {
				return fmt.Errorf("waypoint %s: coordinates required", wp.ID)
			}
		}
	}
	return nil
}

// randomShortID liefert 8 zufaellige Hex-Zeichen (4 Bytes).
func randomShortID() string {
	b := make([]byte, 4)
	if _, err := rand.Read(b); err != nil {
		panic("crypto/rand unavailable: " + err.Error())
	}
	return hex.EncodeToString(b)
}

// etappenTempoUngueltig meldet, ob eine Etappe ein Grundtempo ausserhalb
// 0.5..60 km/h traegt (Issue #3197). Kein Zahlwert scheitert schon beim
// Dekodieren (422, writeTripDecodeError).
func etappenTempoUngueltig(stages []model.Stage) bool {
	for _, st := range stages {
		if st.GrundtempoKmh != nil && !model.ValidGrundtempo(*st.GrundtempoKmh) {
			return true
		}
	}
	return false
}

// feldpfadOhneIndex entfernt rein numerische Segmente aus einem JSON-Feldpfad
// (Issue #3294): Go 1.25 meldet in UnmarshalTypeError.Field
// "stages.grundtempo_kmh", Go 1.27 mit Array-Index "stages.1.grundtempo_kmh".
// Ohne Index vergleichen macht die 422-Erkennung versionsunabhaengig.
func feldpfadOhneIndex(feld string) string {
	teile := strings.Split(feld, ".")
	behalten := teile[:0]
	for _, t := range teile {
		if _, err := strconv.Atoi(t); err == nil {
			continue
		}
		behalten = append(behalten, t)
	}
	return strings.Join(behalten, ".")
}

// writeTripDecodeError: falscher Typ fuer stages[].grundtempo_kmh ("3", true)
// -> 422 (Issue #3197, AC-8); jeder andere Dekodierfehler bleibt 400.
func writeTripDecodeError(w http.ResponseWriter, r *http.Request, err error) {
	var te *json.UnmarshalTypeError
	if errors.As(err, &te) && feldpfadOhneIndex(te.Field) == "stages.grundtempo_kmh" {
		WriteError(w, r, http.StatusUnprocessableEntity, "invalid_params", nil)
		return
	}
	WriteError(w, r, 400, "bad_request", nil)
}

// ensureStageIDs belegt leere Stage.ID-Felder mit einer generierten ID.
// Issue #243: Verhindert dass leere Stage-IDs ins Backend gelangen und
// Svelte each_key_duplicate-Fehler im Frontend ausloesen.
func ensureStageIDs(stages []model.Stage) []model.Stage {
	for i := range stages {
		if stages[i].ID == "" {
			stages[i].ID = randomShortID()
		}
	}
	return stages
}

// writeSaveError bildet Save-Fehler von SaveTrip/SaveComparePreset EINHEITLICH
// ab (Issue #2359): store.ErrKindConflict (Kennung von der anderen Art belegt)
// ⇒ 409 id_conflict mit deutscher Meldung, jeder andere Fehler ⇒ 500.
func writeSaveError(w http.ResponseWriter, r *http.Request, err error) {
	if errors.Is(err, store.ErrKindConflict) {
		WriteError(w, r, http.StatusConflict, "id_conflict", nil)
		return
	}
	// Issue #2961: Datei waere groesser als store.MaxEntityFileBytes.
	if errors.Is(err, store.ErrEntityTooLarge) {
		WriteError(w, r, http.StatusRequestEntityTooLarge, "entity_too_large", nil)
		return
	}
	WriteError(w, r, http.StatusInternalServerError, "store_error", nil)
}

// CreateTripHandler: POST /api/trips. pythonURL: Python-Kern fuer die
// Anlage-Tabelle "Was steht wo" (anlageTabelle, Issue #3275/#3237); leer =
// keine Abfrage (Tests ohne Kern).
func CreateTripHandler(s *store.Store, pythonURL string) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		s := s.WithUser(middleware.UserIDFromContext(r.Context()))
		var trip model.Trip
		if err := json.NewDecoder(r.Body).Decode(&trip); err != nil {
			writeTripDecodeError(w, r, err)
			return
		}

		trip.Stages = ensureStageIDs(trip.Stages)
		// Issue #3196 (F-A2-2): tempo wie im PUT pruefen; fehlend bleibt erlaubt (Ableitung).
		if bailIf(w, r, trip.Tempo != nil && !model.ValidTempo(*trip.Tempo), http.StatusUnprocessableEntity, "invalid_params") {
			return
		}
		// Issue #3197: Etappen-Grundtempo wie im PUT pruefen.
		if bailIf(w, r, etappenTempoUngueltig(trip.Stages), http.StatusUnprocessableEntity, "invalid_params") {
			return
		}

		// Issue #1280 (Adversary F002): Write-Normalisierung auch im
		// Anlege-Pfad — der Anlege-Wizard (TripNewEditor.svelte) POSTet direkt
		// hierher; ohne diesen Schritt wuerde eine krumme Versandzeit
		// unnormalisiert persistiert (und die Flach-Felder wuerden beim
		// nachfolgenden SaveTrip aus dem noch krummen ReportConfig abgeleitet).
		// Issue #2795: Viertelstunden-Raster statt Kappen; unzulaessige Minute -> 400.
		if err := store.ValidateReportConfigSlotTimes(trip.ReportConfig); err != nil {
			WriteError(w, r, http.StatusBadRequest, "validation_error", i18n.Args{"detail": err.Error()})
			return
		}
		// Issue #1319 Scheibe B (F001 Fix): Write-Seam-Klemmung analog
		// NormalizeReportConfigSlotTimes — ein ungueltiges day_window-Paar
		// (start>=end oder ausserhalb 0-23) darf nie auf die Platte kommen,
		// auch nicht ueber einen direkten API-/Import-POST an diesen Pfad.
		store.ClampReportConfigDayWindow(trip.ReportConfig)

		// Issue #3047 Runde 7 (PO 2026-11-16, loest #1258 AC-4 ab): Neuanlage
		// schreibt beide Warn-Felder nach der gemeinsamen Regel ausdruecklich.
		amtlicheWarnungenNeuanlage(&trip.OfficialAlertsEnabled, &trip.OfficialWarnings, trip.OfficialAlertTriggersEnabled)

		if err := validateTrip(trip); err != nil {
			WriteError(w, r, 400, "validation_error", i18n.Args{"detail": err.Error()})
			return
		}
		// Issue #2792 S1a: ungueltige Profil-Ampel nie speichern.
		if bailIf(w, r, displayConfigAmpelUngueltig(trip.DisplayConfig, false), 400, "ampel_ungueltig") {
			return
		}
		// Issue #3047 E3: metrics[]-Eintrag ohne metric_id nie speichern.
		if bailIf(w, r, tripMetrikenUngueltig(trip.DisplayConfig), 400, "invalid_params") {
			return
		}
		// Issue #2961: Wachstumsgrenzen auch bei der Anlage.
		if etappenGrenzeVerletzt(w, r, trip.Stages) || configMergesVerletzt(w, r,
			[2]map[string]interface{}{nil, trip.Aggregation},
			[2]map[string]interface{}{nil, trip.WeatherConfig},
			[2]map[string]interface{}{nil, trip.DisplayConfig},
			[2]map[string]interface{}{nil, trip.AlertMetricChannels},
			[2]map[string]interface{}{nil, trip.ReportConfig},
		) {
			return
		}

		// Issue #1395 S2: Sperre um den Schreibvorgang. Die ID steht erst nach
		// der Validierung fest (sie kommt aus dem Rumpf), darum hier und nicht
		// am Handler-Anfang. Kein If-Match, kein ETag: beim Anlegen gibt es
		// keinen Vorstand, gegen den geprueft werden koennte, und der Client
		// holt danach ohnehin frisch (AC-12).
		//
		// Issue #2482: Mengen-Quote. Der Quoten-Lock (LockQuota) kommt VOR
		// LockBriefing; die Upsert-Pruefung (eigene ID existiert schon -> keine
		// Neuanlage, keine Pruefung) laeuft innerhalb des Quoten-Locks.
		defer s.LockQuota()()
		vorhanden, err := s.LoadTrip(trip.ID)
		if err != nil {
			WriteError(w, r, 500, "store_error", nil)
			return
		}
		// Geprueft wird die Neuanlage UND der Upsert, der einen archivierten
		// Trip reaktiviert (fachlich ein Wiederherstellen, AC-9). Das reine
		// Ueberschreiben bleibt frei (AC-6).
		reaktiviert := vorhanden != nil && vorhanden.ArchivedAt != nil && trip.ArchivedAt == nil
		// Issue #3720: Mindest-Ruhezeit; ein Upsert darf den eigenen
		// Bestandswert unveraendert mitsenden, eine Neuanlage hat keinen.
		var cooldownBestand *int
		if vorhanden != nil {
			cooldownBestand = vorhanden.AlertCooldownMinutes
		}
		if alertCooldownVerletzt(w, r, trip.AlertCooldownMinutes, cooldownBestand) {
			return
		}
		// Issue #2359: Kennung von einem Ortsvergleich belegt ⇒ 409, VOR der
		// Quota-Pruefung (sonst maskiert eine Quota-Ablehnung den Konflikt).
		if vorhanden == nil {
			belegt, err := s.LoadComparePreset(trip.ID)
			if err != nil {
				WriteError(w, r, http.StatusInternalServerError, "store_error", nil)
				return
			}
			if belegt != nil {
				WriteError(w, r, http.StatusConflict, "id_conflict", i18n.Args{"variante": "vergleich"})
				return
			}
		}
		if (vorhanden == nil || reaktiviert) && !quotaAllows(w, r, s, quotaTrips) {
			return
		}
		// Issue #2794 S3a (AC-25): Neuanlage ohne mitgeschickte display_config
		// bekommt die Trip-Standardvorlage DIESES Nutzers.
		if vorhanden == nil && trip.DisplayConfig == nil {
			std, err := standardVorlage(s, model.PresetKindRoute)
			if err != nil {
				WriteError(w, r, http.StatusInternalServerError, "store_error", nil)
				return
			}
			trip.DisplayConfig = displayConfigAusVorlage(std, true)
		}

		unlockB, okB := lockBriefingOr503(w, r, s, trip.ID)
		if !okB {
			return
		}
		defer unlockB()

		if err := s.SaveTrip(&trip); err != nil {
			writeSaveError(w, r, err)
			return
		}
		anlageTabelle(r, s, pythonURL, briefingKindRoute, trip.ID, &trip.DisplayConfig)

		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(201)
		json.NewEncoder(w).Encode(trip)
	}
}

// tripUpdateRequest is the PUT /api/trips/{id} input DTO. Pointer fields let the
// JSON decoder distinguish "absent in body" (nil) from "explicitly sent" (non-nil),
// so optional configs are merged into the existing trip instead of being silently
// dropped. See docs/specs/bugfix/update_trip_handler_merge.md (Issue #99).
type tripUpdateRequest struct {
	Name             *string                 `json:"name"`
	Stages           *[]model.Stage          `json:"stages"`
	AvalancheRegions *[]string               `json:"avalanche_regions,omitempty"`
	Aggregation      *map[string]interface{} `json:"aggregation,omitempty"`
	WeatherConfig    *map[string]interface{} `json:"weather_config,omitempty"`
	DisplayConfig    *map[string]interface{} `json:"display_config,omitempty"`
	ReportConfig     *map[string]interface{} `json:"report_config,omitempty"`
	AlertRules       *[]model.AlertRule      `json:"alert_rules,omitempty"`
	// Corridors — Issue #1231, Slice 3: additiv neben AlertRules, RMW-Kontrakt
	// analog AlertRules (nil = im Body nicht gesendet -> bestehende Corridors
	// bleiben erhalten, statt geloescht zu werden).
	Corridors *[]model.Corridor `json:"corridors,omitempty"`
	// Issue #2211: die 7 Skalar-Optionals sind drei-zustaendig (Optional[T]):
	// Key fehlt = behalten, null = leeren, Wert = setzen. Alle anderen Felder
	// (Name, Listen, Maps, Structs) behalten bei null weiter den Bestand.
	AlertCooldownMinutes Optional[int]    `json:"alert_cooldown_minutes"`
	AlertQuietFrom       Optional[string] `json:"alert_quiet_from"`
	AlertQuietTo         Optional[string] `json:"alert_quiet_to"`
	Region               Optional[string] `json:"region"`
	Activity             Optional[string] `json:"activity"`
	// Tempo — Issue #3196: nil = im Body nicht gesendet -> Bestand bleibt.
	Tempo                        *model.Tempo   `json:"tempo,omitempty"`
	OfficialAlertsEnabled        Optional[bool] `json:"official_alerts_enabled"`
	RadarAlertEnabled            Optional[bool] `json:"radar_alert_enabled"` // Issue #2800
	OfficialAlertTriggersEnabled Optional[bool] `json:"official_alert_triggers_enabled"`
	// OfficialWarnings — Issue #1258, RMW-Kontrakt analog OfficialAlertTriggersEnabled
	// (nil = im Body nicht gesendet -> bestehender Wert bleibt erhalten).
	OfficialWarnings *model.OfficialWarningsConfig `json:"official_warnings,omitempty"`
	// AlertChannels — Issue #1258 Scheibe S3 (D2), RMW-Kontrakt analog
	// OfficialWarnings (nil = im Body nicht gesendet -> bestehender Wert
	// bleibt erhalten) PLUS Feld-Level-Merge innerhalb des Unterobjekts seit
	// Issue #1701 (S2b, D3) -- die fruehere All-or-nothing-Praemisse ist mit
	// dem vierten Feld PremiumSms abgeloest (fehlt ein Feld im Body, bleibt
	// dessen Bestandswert erhalten statt geloescht zu werden).
	AlertChannels *model.AlertChannelsConfig `json:"alert_channels,omitempty"`
	// AlertChannelThresholds — Issue #1461 S3b-2a, RMW-Kontrakt analog
	// OfficialWarnings (nil = im Body nicht gesendet -> bestehender Wert
	// bleibt erhalten) PLUS Feld-Level-Merge innerhalb des Unterobjekts
	// (analog OfficialWarnings.Sources) -- fehlt im Body nur ein Kanal,
	// bleibt dessen Bestandswert erhalten.
	AlertChannelThresholds *model.AlertChannelThresholdsConfig `json:"alert_channel_thresholds,omitempty"`
	// AlertMetricChannels — Issue #1895 Scheibe S1 (Epic #1230), RMW-Kontrakt
	// analog DisplayConfig: nil = im Body nicht gesendet -> bestehende
	// Zuordnungen bleiben erhalten; gesetzt = Feld-Level-Merge je Metrik
	// (mergeConfigMap), eine im Body fehlende Metrik behaelt ihren
	// Bestandswert statt geloescht zu werden.
	AlertMetricChannels *map[string]interface{} `json:"alert_metric_channels,omitempty"`
}

func UpdateTripHandler(s *store.Store) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		s := s.WithUser(middleware.UserIDFromContext(r.Context()))
		id := chi.URLParam(r, "id")
		if rejectInvalidEntityID(w, r, id) {
			return
		}

		// Issue #1395 S2: Sperre ueber den GANZEN Lesen-Pruefen-Schreiben-Zyklus.
		// ACHTUNG: PUT /api/briefings/{id}?kind=route reicht per ServeHTTP hierher
		// durch (briefing_subscription.go) — dort darf KEINE zweite Sperre auf
		// dieselbe <Nutzer, ID> genommen werden (sync.Mutex, nicht wiedereintritts-
		// faehig -> sicherer Selbst-Blockierer).
		unlockB, okB := lockBriefingOr503(w, r, s, id)
		if !okB {
			return
		}
		defer unlockB()

		// Fingerabdruck des Standes VOR dem Schreiben — Bezugspunkt der
		// If-Match-Pruefung. Ein echter Lesefehler ist ein Store-Fehler; eine
		// fehlende Datei liefert "" ohne Fehler und faellt unten in den 404.
		oldFp, fpErr := s.BriefingFingerprint(id)
		if fpErr != nil {
			WriteError(w, r, 500, "store_error", nil)
			return
		}

		existing, err := s.LoadTrip(id)
		if err != nil {
			WriteError(w, r, 500, "store_error", nil)
			return
		}
		if existing == nil {
			WriteError(w, r, 404, "not_found", nil)
			return
		}

		// Vorbedingung VOR dem Dekodieren des Rumpfes: stimmt sie nicht, ist der
		// Rumpf irrelevant und es wird nichts geschrieben (AC-5).
		if !ifMatchAllows(r.Header.Get("If-Match"), oldFp) {
			writePreconditionFailed(w, r)
			return
		}

		var req tripUpdateRequest
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			writeTripDecodeError(w, r, err)
			return
		}
		// Issue #2961: Wachstumsgrenzen vor jedem Merge (wachstumsgrenzen.go).
		if configMergesVerletzt(w, r,
			[2]map[string]interface{}{existing.Aggregation, derefMap(req.Aggregation)},
			[2]map[string]interface{}{existing.WeatherConfig, derefMap(req.WeatherConfig)},
			[2]map[string]interface{}{existing.DisplayConfig, derefMap(req.DisplayConfig)},
			[2]map[string]interface{}{existing.AlertMetricChannels, derefMap(req.AlertMetricChannels)},
			[2]map[string]interface{}{existing.ReportConfig, derefMap(req.ReportConfig)},
		) {
			return
		}
		if req.Stages != nil && etappenGrenzeVerletzt(w, r, *req.Stages) {
			return
		}
		// Issue #3197: Etappen-Grundtempo ausserhalb 0.5..60 -> 422, nichts
		// wird geschrieben. Die Etappen werden als Ganzes ersetzt: fehlt das
		// Feld an einer Etappe, ist die Ueberschreibung zurueckgenommen.
		if req.Stages != nil && bailIf(w, r, etappenTempoUngueltig(*req.Stages), http.StatusUnprocessableEntity, "invalid_params") {
			return
		}
		// Issue #3720: Mindest-Ruhezeit 15; fehlt/null erlaubt, unveraenderter
		// Bestandswert erlaubt. Vor jedem Merge, nichts wird geschrieben.
		if req.AlertCooldownMinutes.Set && !req.AlertCooldownMinutes.Null {
			neu := req.AlertCooldownMinutes.Value
			if alertCooldownVerletzt(w, r, &neu, existing.AlertCooldownMinutes) {
				return
			}
		}

		// Issue #3196: tempo (Fortbewegung + Grundtempo) -- fehlt = behalten,
		// gesetzt = nur dieses Feld ersetzen; ungueltig -> 422, nichts wird
		// geschrieben. arrival_calculated rechnet SaveTrip mit dem neuen Tempo.
		if req.Tempo != nil {
			if bailIf(w, r, !model.ValidTempo(*req.Tempo), http.StatusUnprocessableEntity, "invalid_params") {
				return
			}
			t := *req.Tempo
			existing.Tempo = &t
		}

		if req.Name != nil {
			existing.Name = *req.Name
		}
		if req.Stages != nil {
			existing.Stages = *req.Stages
		}
		existing.Stages = ensureStageIDs(existing.Stages)
		if req.AvalancheRegions != nil {
			existing.AvalancheRegions = *req.AvalancheRegions
		}
		if req.Aggregation != nil {
			// Issue #1129: Feld-Level-Merge statt Blind-Replace, analog #1103.
			// Issue #1159: konsolidiert auf den gemeinsamen mergeConfigMap-Helfer.
			existing.Aggregation = mergeConfigMap(existing.Aggregation, *req.Aggregation)
		}
		if req.WeatherConfig != nil {
			existing.WeatherConfig = mergeConfigMap(existing.WeatherConfig, *req.WeatherConfig)
		}
		if req.DisplayConfig != nil {
			// Issue #2792 S1a: Ampel pruefen, bevor irgendetwas gemergt wird;
			// mergeConfigMap ersetzt den Unterbaum "ampel" als Ganzes (Spec §1).
			if bailIf(w, r, displayConfigAmpelUngueltig(*req.DisplayConfig, false), 400, "ampel_ungueltig") {
				return
			}
			// Issue #3047 E3: gleiche metrics[]-Pruefung wie /weather-config.
			if bailIf(w, r, tripMetrikenUngueltig(*req.DisplayConfig), 400, "invalid_params") {
				return
			}
			existing.DisplayConfig = mergeConfigMap(existing.DisplayConfig, *req.DisplayConfig)
		}
		if req.AlertMetricChannels != nil {
			// Issue #1895 S1: Feld-Level-Merge je Metrik statt Blind-Replace —
			// ein PUT mit nur einer Metrik darf die uebrigen nicht loeschen.
			existing.AlertMetricChannels = mergeConfigMap(existing.AlertMetricChannels, *req.AlertMetricChannels)
		}
		if req.ReportConfig != nil {
			// Issue #1103: Feld-Level-Merge statt Blind-Replace — Teil-Updates
			// duerfen bestehende report_config-Keys nicht loeschen.
			existing.ReportConfig = mergeConfigMap(existing.ReportConfig, *req.ReportConfig)
			// Issue #2795 (vorher #1280 Kappen auf volle Stunde): morning_time/
			// evening_time muessen im Viertelstunden-Raster liegen; sonst 400,
			// keine stille Rundung. Nichts wird geschrieben (Save folgt erst unten).
			if err := store.ValidateReportConfigSlotTimes(existing.ReportConfig); err != nil {
				WriteError(w, r, http.StatusBadRequest, "validation_error", i18n.Args{"detail": err.Error()})
				return
			}
			// Issue #1319 Scheibe B (F001 Fix): gleicher Write-Seam-Schutz fuer
			// day_window_start_hour/_end_hour — ein ungueltiges Paar wird hier
			// entfernt (statt erst beim naechsten Load), damit auch die
			// PUT-Antwort (existing wird direkt zurueckgegeben) konsistent ist.
			store.ClampReportConfigDayWindow(existing.ReportConfig)
		}
		if req.AlertRules != nil {
			existing.AlertRules = *req.AlertRules
		}
		if req.Corridors != nil {
			existing.Corridors = *req.Corridors
		}
		// Issue #2211 (Kontrakt #99): fehlt = behalten, null = leeren, Wert = setzen.
		// Issue #674 (Activity), #1087/#1088 (OfficialAlerts*): gleicher Merge.
		req.AlertCooldownMinutes.ApplyPtr(&existing.AlertCooldownMinutes)
		req.AlertQuietFrom.ApplyPtr(&existing.AlertQuietFrom)
		req.AlertQuietTo.ApplyPtr(&existing.AlertQuietTo)
		req.Region.ApplyValue(&existing.Region)
		req.Activity.ApplyValue(&existing.Activity)
		req.OfficialAlertsEnabled.ApplyPtr(&existing.OfficialAlertsEnabled)
		req.RadarAlertEnabled.ApplyPtr(&existing.RadarAlertEnabled) // Issue #2800, Dreizustand
		req.OfficialAlertTriggersEnabled.ApplyPtr(&existing.OfficialAlertTriggersEnabled)
		// Issue #1258 — gleiches RMW-Merge-Muster wie OfficialAlertTriggersEnabled.
		if req.OfficialWarnings != nil {
			// Fix-Loop F002: RMW griff bisher nur auf Objekt-Ebene — ein PUT mit
			// z.B. nur {"enabled":false} (sources im Body fehlt -> nil nach
			// Decode) hat bestehende Sources geloescht, weil der ganze Pointer
			// ersetzt wurde. Sources nur uebernehmen, wenn der Body sie
			// mitschickt (explizites "sources":[] bleibt non-nil und wird
			// respektiert — nur das Fehlen des Keys bedeutet "unveraendert").
			if req.OfficialWarnings.Sources == nil && existing.OfficialWarnings != nil {
				req.OfficialWarnings.Sources = existing.OfficialWarnings.Sources
			}
			existing.OfficialWarnings = req.OfficialWarnings
		}
		// Issue #1258 Scheibe S3 (D2), Issue #1701 (S2b, D3) — RMW-Merge
		// analog OfficialWarnings. Die fruehere All-or-nothing-Praemisse
		// entfaellt mit dem vierten Feld PremiumSms: Feld-Level-Merge
		// INNERHALB des Unterobjekts (Muster AlertChannelThresholds direkt
		// darunter) -- fehlt im Body ein Feld, bleibt dessen Bestandswert
		// erhalten statt dass das ganze Unterobjekt ersetzt wird (AC-7).
		if req.AlertChannels != nil {
			if req.AlertChannels.Email == nil && existing.AlertChannels != nil {
				req.AlertChannels.Email = existing.AlertChannels.Email
			}
			if req.AlertChannels.Telegram == nil && existing.AlertChannels != nil {
				req.AlertChannels.Telegram = existing.AlertChannels.Telegram
			}
			if req.AlertChannels.Sms == nil && existing.AlertChannels != nil {
				req.AlertChannels.Sms = existing.AlertChannels.Sms
			}
			if req.AlertChannels.PremiumSms == nil && existing.AlertChannels != nil {
				req.AlertChannels.PremiumSms = existing.AlertChannels.PremiumSms
			}
			existing.AlertChannels = req.AlertChannels
		}
		// Issue #1461 S3b-2a — ZWEI Ebenen Datenverlustschutz (Pflicht, kein
		// Kann): Top-Level-nil-Erbe (dieses if) UND Feld-Level-Merge INNERHALB
		// des Unterobjekts (die vier folgenden ifs, Muster OfficialWarnings.
		// Sources F002) -- fehlt im Body nur ein Kanal, bleibt dessen
		// Bestandswert erhalten statt dass das ganze Unterobjekt ersetzt wird.
		// PremiumSms (Issue #1701 S2b, D6): viertes Geschwisterfeld,
		// identisches Muster.
		if req.AlertChannelThresholds != nil {
			if req.AlertChannelThresholds.Email == nil && existing.AlertChannelThresholds != nil {
				req.AlertChannelThresholds.Email = existing.AlertChannelThresholds.Email
			}
			if req.AlertChannelThresholds.Telegram == nil && existing.AlertChannelThresholds != nil {
				req.AlertChannelThresholds.Telegram = existing.AlertChannelThresholds.Telegram
			}
			if req.AlertChannelThresholds.Sms == nil && existing.AlertChannelThresholds != nil {
				req.AlertChannelThresholds.Sms = existing.AlertChannelThresholds.Sms
			}
			if req.AlertChannelThresholds.PremiumSms == nil && existing.AlertChannelThresholds != nil {
				req.AlertChannelThresholds.PremiumSms = existing.AlertChannelThresholds.PremiumSms
			}
			existing.AlertChannelThresholds = req.AlertChannelThresholds
		}
		existing.ID = id

		// Issue #802: ComputeStageArrivals wird jetzt zentral in store.SaveTrip
		// gerufen — hier nicht mehr nötig (Doppelberechnung vermeiden).

		if err := validateTrip(*existing); err != nil {
			WriteError(w, r, 400, "validation_error", i18n.Args{"detail": err.Error()})
			return
		}

		if err := s.SaveTrip(existing); err != nil {
			writeSaveError(w, r, err)
			return
		}

		// Issue #1395 S2: NEUER Stempel. Der Stand kann sich hier auch dann
		// geaendert haben, wenn der Nutzer inhaltlich nichts geaendert hat —
		// LoadTrip heilt beim Lesen (z.B. krumme Versandzeiten) ohne
		// Rueckschreiben, der erste SaveTrip persistiert die Heilung. Ohne
		// diesen Rueckgabewert liefe der Client danach dauerhaft ins 412.
		newFp, newFpErr := s.BriefingFingerprint(id)
		setETagHeader(w, newFp, newFpErr)
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(existing)
	}
}

// tripStateRequest is the PATCH /api/trips/{id}/state input DTO.
// Pointer fields distinguish "absent in body" (nil) from "explicitly sent" (non-nil),
// so a caller can toggle paused or archived independently without touching the other.
// See docs/specs/modules/epic_135_step2_trip_detail_actions.md §2 (Issue #153).
type tripStateRequest struct {
	Paused   *bool `json:"paused"`
	Archived *bool `json:"archived"`
}

// UpdateTripStateHandler handles PATCH /api/trips/{id}/state for the
// trip-detail pause/archive actions. Only paused_at and archived_at are
// mutated; all other trip fields stay untouched (read-modify-write).
func UpdateTripStateHandler(s *store.Store) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		s := s.WithUser(middleware.UserIDFromContext(r.Context()))
		id := chi.URLParam(r, "id")
		if rejectInvalidEntityID(w, r, id) {
			return
		}

		// Issue #1395 S2: Sperre um den Lesen-Aendern-Schreiben-Zyklus, damit
		// dieser PATCH nicht mitten in einen laufenden PUT hineinschreibt.
		// Bewusst OHNE If-Match-Pruefung (AC-15): eine Pruefung hier wuerde S3
		// zwingen, auch fuer die PATCH-Pfade ETags zu fuehren — nicht beauftragt.
		//
		// Issue #2482: Quoten-Lock IMMER vor LockBriefing (feste Reihenfolge).
		// Er serialisiert nur die Zustandswechsel eines Nutzers; abgelehnt wird
		// ausschliesslich das Wiederherstellen aus dem Archiv (AC-9).
		defer s.LockQuota()()
		unlockB, okB := lockBriefingOr503(w, r, s, id)
		if !okB {
			return
		}
		defer unlockB()

		existing, err := s.LoadTrip(id)
		if err != nil {
			WriteError(w, r, 500, "store_error", nil)
			return
		}
		if existing == nil {
			WriteError(w, r, 404, "not_found", nil)
			return
		}

		var req tripStateRequest
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			WriteError(w, r, 400, "bad_request", nil)
			return
		}

		// Issue #2482 AC-9: Wiederherstellen erzeugt einen aktiven Trip und
		// wird wie eine Neuanlage gegen die Grenze geprueft.
		if existing.ArchivedAt != nil && req.Archived != nil && !*req.Archived {
			if !quotaAllows(w, r, s, quotaTrips) {
				return
			}
		}

		now := time.Now().UTC()
		if req.Paused != nil {
			if *req.Paused {
				t := now
				existing.PausedAt = &t
			} else {
				existing.PausedAt = nil
			}
		}
		if req.Archived != nil {
			if *req.Archived {
				t := now
				existing.ArchivedAt = &t
			} else {
				existing.ArchivedAt = nil
			}
		}
		existing.ID = id

		if err := s.SaveTrip(existing); err != nil {
			WriteError(w, r, 500, "store_error", nil)
			return
		}

		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(existing)
	}
}

// confirmWaypointRequest is the PATCH /api/trips/{id}/waypoints/{waypointId}/confirm
// input DTO (Issue #303). arrival_override is optional and only honored when
// confirmed is true.
type confirmWaypointRequest struct {
	Confirmed       bool    `json:"confirmed"`
	ArrivalOverride *string `json:"arrival_override,omitempty"`
}

// ConfirmWaypointHandler confirms (or unconfirms) a waypoint suggestion and
// optionally stores a manual arrival_override. Issue #303 §5.
//
// arrival_calculated is recomputed via ComputeStageArrivals so the persisted
// Naismith value stays current alongside the user override.
func ConfirmWaypointHandler(s *store.Store) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		s := s.WithUser(middleware.UserIDFromContext(r.Context()))
		tripID := chi.URLParam(r, "id")
		waypointID := chi.URLParam(r, "waypointId")

		// Issue #1395 S2: Sperre analog UpdateTripStateHandler — kein If-Match
		// (AC-15), aber kein Hineinschreiben in einen laufenden PUT.
		unlockB, okB := lockBriefingOr503(w, r, s, tripID)
		if !okB {
			return
		}
		defer unlockB()

		trip, err := s.LoadTrip(tripID)
		if err != nil || trip == nil {
			http.NotFound(w, r)
			return
		}

		var req confirmWaypointRequest
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			WriteError(w, r, http.StatusBadRequest, "bad_request", nil)
			return
		}

		found := false
		for si := range trip.Stages {
			for wi := range trip.Stages[si].Waypoints {
				wp := &trip.Stages[si].Waypoints[wi]
				if wp.ID != waypointID {
					continue
				}
				found = true
				confirmed := req.Confirmed
				wp.Confirmed = &confirmed
				if req.Confirmed {
					wp.ArrivalOverride = req.ArrivalOverride
				} else {
					wp.ArrivalOverride = nil
				}
			}
		}
		if !found {
			http.NotFound(w, r)
			return
		}

		// Issue #802: ComputeStageArrivals wird jetzt zentral in store.SaveTrip
		// gerufen — hier nicht mehr nötig (Doppelberechnung vermeiden).

		// Issue #1395 S2 (Adversary F002, Geschwisterfall): Kennung auf den
		// URL-Parameter setzen wie in UpdateTripHandler/UpdateTripStateHandler.
		// Ohne das schreibt SaveTrip nach der INNEREN Kennung der geladenen
		// Datei — die Bestaetigung landet dann in einer fremden Tour, die
		// angefragte bleibt unveraendert, und der Nutzer bekommt 200.
		trip.ID = tripID

		if err := s.SaveTrip(trip); err != nil {
			WriteError(w, r, http.StatusInternalServerError, "internal_error", nil)
			return
		}

		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(trip)
	}
}

func DeleteTripHandler(s *store.Store) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		s := s.WithUser(middleware.UserIDFromContext(r.Context()))
		id := chi.URLParam(r, "id")
		if rejectInvalidEntityID(w, r, id) {
			return
		}

		// Issue #1395 S2: Der Loeschpfad veraendert dieselbe Datei wie alle
		// Schreibpfade und braucht darum dieselbe Sperre. Ohne sie faellt ein
		// DELETE mitten in einen laufenden PUT: die Datei ist geloescht, der
		// PUT schreibt sie danach aus seinem bereits geladenen Stand wieder hin
		// — die geloeschte Tour ersteht wieder auf. Mit Sperre sind nur die
		// beiden unbedenklichen Reihenfolgen moeglich (PUT dann DELETE = weg;
		// DELETE dann PUT = 404, es wird nichts geschrieben).
		unlockB, okB := lockBriefingOr503(w, r, s, id)
		if !okB {
			return
		}
		// Issue #2237: verwaiste Sperrdatei erst NACH der Freigabe entfernen
		// (Reihenfolge fest in EINER Closure: erst unlock, dann entfernen),
		// damit die Sperre bis zur Antwort belegt bleibt (ADR-0083).
		// #2815: auch bei 404 aufraeumen, sonst bliebe pro fremder/unbekannter
		// ID eine verwaiste Sperrdatei zurueck.
		cleanup := false
		defer func() {
			unlockB()
			if cleanup {
				// gz-store-scope-call: Closure nutzt den oben per WithUser gebundenen Store s dieses Handlers
				s.RemoveBriefingLockFile(id)
			}
		}()

		err := s.DeleteTrip(id)
		if errors.Is(err, store.ErrNotFound) {
			cleanup = true
			WriteError(w, r, 404, "not_found", nil)
			return
		}
		if err != nil {
			WriteError(w, r, 500, "store_error", nil)
			return
		}
		cleanup = true

		w.WriteHeader(204)
	}
}

// amtlicheWarnungenNeuanlage — Issue #3047 Runde 7, PO 2026-11-16 „Amtliche Warnungen
// Neuanlage" (loest #1258 AC-4 ab). Gemeinsame Regel wie Python
// services/amtliche_warnungen_schalter.py: Briefing (fehlend = an) ODER Alarm
// (official_warnings.enabled, sonst Altfeld; fehlend = an) an -> beides an. Bei der
// Neuanlage werden beide Felder ausdruecklich geschrieben (kein Mischzustand);
// weitere Felder von official_warnings (sources) bleiben erhalten.
func amtlicheWarnungenNeuanlage(briefing **bool, ow **model.OfficialWarningsConfig, altfeld *bool) {
	alarm := altfeld == nil || *altfeld
	if *ow != nil {
		alarm = (*ow).Enabled
	}
	an := *briefing == nil || **briefing || alarm
	*briefing = &an
	if *ow == nil {
		*ow = &model.OfficialWarningsConfig{}
	}
	(*ow).Enabled = an
}
