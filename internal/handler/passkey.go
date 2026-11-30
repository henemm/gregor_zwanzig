package handler

import (
	"bytes"
	"encoding/base64"
	"encoding/json"
	"errors"
	"io"
	"log"
	"net/http"
	"strings"
	"time"

	"github.com/go-chi/chi/v5"
	"github.com/go-webauthn/webauthn/protocol"
	"github.com/go-webauthn/webauthn/webauthn"

	"github.com/henemm/gregor-api/internal/config"
	"github.com/henemm/gregor-api/internal/middleware"
	"github.com/henemm/gregor-api/internal/model"
	"github.com/henemm/gregor-api/internal/store"
)

// validUsernameRe haengt an der kanonischen Quelle in internal/store
// (Issue #2140) — ein zweites Regex-Literal koennte von der Pfad-Sperre
// abdriften und Kennungen durchlassen, die der Store dann ablehnt.
var validUsernameRe = store.ValidUserIDRe

// Passkey/WebAuthn handlers — Issue #450 V1 Add-on.
//
// Five endpoints: Register Begin/Finish (auth-protected), Login Begin/Finish
// (public), and Delete-Credential (auth-protected). Challenge state is held in
// an in-memory ChallengeStore with a 5-minute TTL. Take() is destructive →
// replay attempts on the same challenge fail with 400/401.

const challengeTTL = 5 * time.Minute

// maxWebAuthnBodyBytes caps the request body for the WebAuthn finish endpoints.
// Real attestation/assertion payloads are well below 5 KB; 64 KB gives a generous
// buffer while preventing memory-exhaustion via oversized POSTs (F004).
const maxWebAuthnBodyBytes = 64 * 1024

// PasskeyRegisterBeginHandler starts a new WebAuthn registration ceremony for
// the currently-authenticated user. The challenge is persisted in the
// challenge store for 5 minutes; the client must POST the resulting
// AttestationResponse back to /register/finish within that window.
func PasskeyRegisterBeginHandler(s *store.Store, wa *webauthn.WebAuthn, cs *ChallengeStore) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		userID := middleware.UserIDFromContext(r.Context())
		if userID == "" {
			WriteError(w, r, http.StatusUnauthorized, "unauthorized", nil)
			return
		}
		user, err := s.LoadUser(userID)
		if err != nil || user == nil {
			WriteError(w, r, http.StatusNotFound, "not_found", nil)
			return
		}

		creation, sessionData, err := wa.BeginRegistration(user)
		if err != nil {
			WriteError(w, r, http.StatusInternalServerError, "webauthn_begin_failed", nil)
			return
		}

		cs.Put(sessionData.Challenge, &ChallengeEntry{
			SessionData: *sessionData,
			UserID:      userID,
			ExpiresAt:   time.Now().Add(challengeTTL),
		})

		w.Header().Set("Content-Type", "application/json")
		_ = json.NewEncoder(w).Encode(map[string]any{"publicKey": creation.Response})
	}
}

// PasskeyRegisterFinishHandler completes a WebAuthn registration ceremony.
// Parses the AttestationResponse, looks up the pending challenge, verifies the
// attestation via the go-webauthn library, and appends a new credential to the
// user's PasskeyCredentials list.
func PasskeyRegisterFinishHandler(s *store.Store, wa *webauthn.WebAuthn, cs *ChallengeStore) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		userID := middleware.UserIDFromContext(r.Context())
		if userID == "" {
			WriteError(w, r, http.StatusUnauthorized, "unauthorized", nil)
			return
		}

		// Cap the body size to prevent memory exhaustion (F004).
		r.Body = http.MaxBytesReader(w, r.Body, maxWebAuthnBodyBytes)

		// Read the body once into a buffer so we can both extract the optional
		// label and feed it to the WebAuthn parser.
		bodyBytes, err := io.ReadAll(r.Body)
		if err != nil {
			WriteError(w, r, http.StatusBadRequest, "invalid_body", nil)
			return
		}

		var labelEnvelope struct {
			Label string `json:"label,omitempty"`
		}
		_ = json.Unmarshal(bodyBytes, &labelEnvelope) // best-effort, ignore decode errors

		parsedResponse, err := protocol.ParseCredentialCreationResponseBody(bytes.NewReader(bodyBytes))
		if err != nil {
			WriteError(w, r, http.StatusBadRequest, "attestation_invalid", nil)
			return
		}

		challenge := parsedResponse.Response.CollectedClientData.Challenge
		entry, ok := cs.Take(challenge)
		if !ok {
			WriteError(w, r, http.StatusBadRequest, "challenge_expired_or_missing", nil)
			return
		}
		if entry.UserID != userID {
			WriteError(w, r, http.StatusBadRequest, "user_mismatch", nil)
			return
		}

		user, err := s.LoadUser(userID)
		if err != nil || user == nil {
			WriteError(w, r, http.StatusNotFound, "not_found", nil)
			return
		}

		credential, err := wa.CreateCredential(user, entry.SessionData, parsedResponse)
		if err != nil {
			WriteError(w, r, http.StatusBadRequest, "attestation_invalid", nil)
			return
		}

		newCred := model.WebAuthnCredential{
			ID:              credential.ID,
			PublicKey:       credential.PublicKey,
			AttestationType: credential.AttestationType,
			Transport:       transportsToStrings(credential.Transport),
			Flags:           credential.Flags,
			Authenticator:   credential.Authenticator,
			CreatedAt:       time.Now().UTC(),
			Label:           labelEnvelope.Label,
		}
		// Issue #2961 (GA6): Passkeys sind ein Sicherheitsfeld — frisch laden
		// und anhaengen (UpdateUser), nie den vorher geladenen Stand schreiben.
		mitPasskey, err := s.UpdateUser(userID, func(u *model.User) error {
			u.PasskeyCredentials = append(u.PasskeyCredentials, newCred)
			return nil
		})
		if err != nil {
			WriteError(w, r, http.StatusInternalServerError, "store_error", nil)
			return
		}
		// Issue #2961 (ADR-0115): Hinweis an die bestaetigte Adresse.
		notifyAccountChange(mitPasskey, confirmedNoticeAddress(mitPasskey), hinweisPasskeyNeu, nil, nil)

		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(http.StatusCreated)
		_ = json.NewEncoder(w).Encode(map[string]any{
			"id":         base64.RawURLEncoding.EncodeToString(newCred.ID),
			"label":      newCred.Label,
			"created_at": newCred.CreatedAt.Format(time.RFC3339),
		})
	}
}

// PasskeyLoginBeginHandler starts a WebAuthn login ceremony for the supplied
// username. Public endpoint — no session required. Returns 401 with the same
// generic error message whether the user is unknown or has no passkeys, to
// avoid trivial enumeration.
func PasskeyLoginBeginHandler(s *store.Store, wa *webauthn.WebAuthn, cs *ChallengeStore) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		var req struct {
			Username string `json:"username"`
		}
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil || req.Username == "" {
			WriteError(w, r, http.StatusBadRequest, "invalid_request", nil)
			return
		}

		// Issue #2194: @-Weiche — eine E-Mail-Kennung loest genau ein echtes
		// Konto auf; unbekannte, mehrfach vergebene oder Testkonto-Adressen
		// antworten wie eine unbekannte Kennung.
		uid := req.Username
		var user *model.User
		var err error
		if isLoginEmail(req.Username) {
			user = resolveLoginEmail(s, req.Username, "passkey login begin")
			if user != nil {
				uid = user.ID
			}
		} else {
			user, err = s.LoadUser(req.Username)
		}
		if err != nil || user == nil || len(user.PasskeyCredentials) == 0 {
			WriteError(w, r, http.StatusUnauthorized, "invalid_credentials", nil)
			return
		}

		assertion, sessionData, err := wa.BeginLogin(user)
		if err != nil {
			WriteError(w, r, http.StatusInternalServerError, "webauthn_begin_failed", nil)
			return
		}

		cs.Put(sessionData.Challenge, &ChallengeEntry{
			SessionData: *sessionData,
			UserID:      uid,
			ExpiresAt:   time.Now().Add(challengeTTL),
		})

		w.Header().Set("Content-Type", "application/json")
		_ = json.NewEncoder(w).Encode(map[string]any{"publicKey": assertion.Response})
	}
}

// PasskeyLoginFinishHandler completes a WebAuthn login ceremony, validates the
// assertion via go-webauthn, persists the updated SignCount/LastUsedAt on the
// matched credential, and sets a session cookie with the same shape as the
// classic Username/Password login flow.
func PasskeyLoginFinishHandler(s *store.Store, wa *webauthn.WebAuthn, cs *ChallengeStore, secret, publicHost string) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		// Cap the body size to prevent memory exhaustion (F004).
		r.Body = http.MaxBytesReader(w, r.Body, maxWebAuthnBodyBytes)

		parsedResponse, err := protocol.ParseCredentialRequestResponseBody(r.Body)
		if err != nil {
			WriteError(w, r, http.StatusUnauthorized, "invalid_credentials", nil)
			return
		}

		// Identifier-First flow: the userHandle from the authenticator is
		// redundant here because we keyed the challenge to a known username at
		// Begin-time. Clearing it skips the library's userHandle-match check,
		// which is only meaningful for discoverable (passwordless) credentials.
		parsedResponse.Response.UserHandle = nil

		challenge := parsedResponse.Response.CollectedClientData.Challenge
		entry, ok := cs.Take(challenge)
		if !ok {
			WriteError(w, r, http.StatusUnauthorized, "invalid_credentials", nil)
			return
		}

		user, err := s.LoadUser(entry.UserID)
		if err != nil || user == nil {
			WriteError(w, r, http.StatusUnauthorized, "invalid_credentials", nil)
			return
		}

		credential, err := wa.ValidateLogin(user, entry.SessionData, parsedResponse)
		if err != nil {
			WriteError(w, r, http.StatusUnauthorized, "invalid_credentials", nil)
			return
		}

		if !recordPasskeyUse(w, r, s, entry.UserID, credential) {
			return
		}

		if !issueSession(w, r, s, entry.UserID, secret, publicHost) {
			return
		}

		w.Header().Set("Content-Type", "application/json")
		_ = json.NewEncoder(w).Encode(map[string]string{"id": entry.UserID})
	}
}

// PasskeyLoginDiscoverableBeginHandler starts a Discoverable (usernameless) WebAuthn
// login ceremony with Conditional Mediation. No request body is required — the
// browser will surface all registered passkeys for the RP as an autofill picker.
// Issue #467 — V3 Add-on (Conditional UI / Discoverable Credentials).
func PasskeyLoginDiscoverableBeginHandler(wa *webauthn.WebAuthn, cs *ChallengeStore) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		// BeginDiscoverableMediatedLogin emits "mediation":"conditional" in the
		// top-level JSON — required for the browser to render the inline picker.
		assertion, sessionData, err := wa.BeginDiscoverableMediatedLogin(protocol.MediationConditional)
		if err != nil {
			WriteError(w, r, http.StatusInternalServerError, "begin_failed", nil)
			return
		}

		// UserID MUST stay empty: ValidatePasskeyLogin refuses any session that
		// was initiated with a non-empty UserID (see go-webauthn login.go:254).
		cs.Put(sessionData.Challenge, &ChallengeEntry{
			SessionData: *sessionData,
			UserID:      "",
			ExpiresAt:   time.Now().Add(challengeTTL),
		})

		// Serialise the FULL assertion object (not just assertion.Response) so
		// the top-level "mediation":"conditional" survives the wire — without
		// it the browser falls back to a modal prompt.
		w.Header().Set("Content-Type", "application/json")
		_ = json.NewEncoder(w).Encode(assertion)
	}
}

// PasskeyLoginDiscoverableFinishHandler completes a Discoverable login ceremony.
// The browser supplies the user identity via the assertion's userHandle; we look
// up the user via that handle and validate the signature against their stored
// credentials. Issue #467 — V3 Add-on.
func PasskeyLoginDiscoverableFinishHandler(s *store.Store, wa *webauthn.WebAuthn, cs *ChallengeStore, secret, publicHost string) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		// Cap body size — same as V1 (F004).
		r.Body = http.MaxBytesReader(w, r.Body, maxWebAuthnBodyBytes)

		parsedResponse, err := protocol.ParseCredentialRequestResponseBody(r.Body)
		if err != nil {
			WriteError(w, r, http.StatusUnauthorized, "invalid_credentials", nil)
			return
		}

		// NOTE: Unlike V1 we do NOT clear parsedResponse.Response.UserHandle —
		// the Discoverable flow uses userHandle as the SOLE user identifier.

		challenge := parsedResponse.Response.CollectedClientData.Challenge
		entry, ok := cs.Take(challenge)
		if !ok {
			WriteError(w, r, http.StatusUnauthorized, "invalid_credentials", nil)
			return
		}

		// DiscoverableUserHandler: load user by userHandle (== user.ID bytes).
		discoverableHandler := func(rawID, userHandle []byte) (webauthn.User, error) {
			u, lerr := s.LoadUser(string(userHandle))
			if lerr != nil || u == nil {
				return nil, lerr
			}
			return u, nil
		}

		user, credential, err := wa.ValidatePasskeyLogin(discoverableHandler, entry.SessionData, parsedResponse)
		if err != nil || user == nil || credential == nil {
			WriteError(w, r, http.StatusUnauthorized, "invalid_credentials", nil)
			return
		}

		mu, ok := user.(*model.User)
		if !ok {
			WriteError(w, r, http.StatusUnauthorized, "invalid_credentials", nil)
			return
		}

		userID := mu.WebAuthnName()
		if !recordPasskeyUse(w, r, s, userID, credential) {
			return
		}
		if !issueSession(w, r, s, userID, secret, publicHost) {
			return
		}

		w.Header().Set("Content-Type", "application/json")
		_ = json.NewEncoder(w).Encode(map[string]string{"id": userID})
	}
}

// PasskeyDeleteCredentialHandler removes a single registered Passkey from the
// authenticated user's credential list. Refuses to remove the last passkey of
// a passwordless user (lock-out protection) — in V1 this branch is defensive
// because every user is guaranteed to have a PasswordHash.
func PasskeyDeleteCredentialHandler(s *store.Store) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		userID := middleware.UserIDFromContext(r.Context())
		if userID == "" {
			WriteError(w, r, http.StatusUnauthorized, "unauthorized", nil)
			return
		}

		// Prefer chi.URLParam; fall back to the last URL path segment so the
		// handler can be exercised from unit tests that drive it directly
		// without going through a chi router.
		credIDB64 := chi.URLParam(r, "id")
		if credIDB64 == "" {
			credIDB64 = lastPathSegment(r.URL.Path)
		}
		if credIDB64 == "" {
			WriteError(w, r, http.StatusBadRequest, "missing_credential_id", nil)
			return
		}
		credID, err := base64.RawURLEncoding.DecodeString(credIDB64)
		if err != nil {
			WriteError(w, r, http.StatusBadRequest, "invalid_credential_id", nil)
			return
		}

		user, err := s.LoadUser(userID)
		if err != nil || user == nil {
			WriteError(w, r, http.StatusNotFound, "not_found", nil)
			return
		}

		// Issue #2961 (GA6): frisch laden und filtern (UpdateUser); die
		// Aussperr-Pruefung laeuft auf demselben frischen Stand.
		removed := false
		ohnePasskey, err := s.UpdateUser(userID, func(u *model.User) error {
			// Lock-out protection: refuse to delete the last passkey of a
			// password-less user (defensive — V1 always has a PasswordHash).
			if u.PasswordHash == "" && len(u.PasskeyCredentials) <= 1 {
				return errLastPasskey
			}
			filtered := make([]model.WebAuthnCredential, 0, len(u.PasskeyCredentials))
			for _, pc := range u.PasskeyCredentials {
				if !bytes.Equal(pc.ID, credID) {
					filtered = append(filtered, pc)
				}
			}
			removed = len(filtered) != len(u.PasskeyCredentials)
			u.PasskeyCredentials = filtered
			return nil
		})
		if errors.Is(err, errLastPasskey) {
			WriteError(w, r, http.StatusBadRequest, "cannot_remove_last_passkey_without_password", nil)
			return
		}
		if err != nil {
			WriteError(w, r, http.StatusInternalServerError, "store_error", nil)
			return
		}
		if removed {
			// Issue #2961 (ADR-0115): Hinweis an die bestaetigte Adresse.
			notifyAccountChange(ohnePasskey, confirmedNoticeAddress(ohnePasskey), hinweisPasskeyWeg, nil, nil)
		}

		w.Header().Set("Content-Type", "application/json")
		_ = json.NewEncoder(w).Encode(map[string]string{"status": "deleted"})
	}
}

// errLastPasskey: der letzte Passkey eines Kontos ohne Passwort bleibt.
var errLastPasskey = errors.New("cannot remove last passkey without password")

// recordPasskeyUse schreibt SignCount, CloneWarning und LastUsedAt des
// benutzten Passkeys (Issue #2961, GA6: frisch geladen ueber UpdateUser). Ist
// der Passkey inzwischen entfernt (z. B. durch einen Passwort-Reset), wird er
// nie wieder angelegt und die Anmeldung scheitert. Liefert false, wenn bereits
// geantwortet wurde.
func recordPasskeyUse(w http.ResponseWriter, r *http.Request, s *store.Store, userID string, credential *webauthn.Credential) bool {
	now := time.Now().UTC()
	_, err := s.UpdateUser(userID, func(u *model.User) error {
		for i, pc := range u.PasskeyCredentials {
			if bytes.Equal(pc.ID, credential.ID) {
				u.PasskeyCredentials[i].Authenticator.SignCount = credential.Authenticator.SignCount
				u.PasskeyCredentials[i].Authenticator.CloneWarning = credential.Authenticator.CloneWarning
				u.PasskeyCredentials[i].LastUsedAt = now
				return nil
			}
		}
		return errPasskeyGone
	})
	if errors.Is(err, errPasskeyGone) {
		WriteError(w, r, http.StatusUnauthorized, "invalid_credentials", nil)
		return false
	}
	if err != nil {
		WriteError(w, r, http.StatusInternalServerError, "store_error", nil)
		return false
	}
	return true
}

// errPasskeyGone: der benutzte Passkey steht nicht mehr am Konto.
var errPasskeyGone = errors.New("passkey no longer registered")

// transportsToStrings converts the library's typed transports to the plain
// strings we persist in user.json (kept stable across library upgrades).
func transportsToStrings(in []protocol.AuthenticatorTransport) []string {
	if len(in) == 0 {
		return nil
	}
	out := make([]string, 0, len(in))
	for _, t := range in {
		out = append(out, string(t))
	}
	return out
}

// lastPathSegment returns the last non-empty segment of an URL path, with any
// trailing slash trimmed. Returns "" for an empty path.
func lastPathSegment(p string) string {
	p = strings.TrimRight(p, "/")
	if i := strings.LastIndex(p, "/"); i >= 0 {
		return p[i+1:]
	}
	return p
}

// PasskeyRegisterPublicBeginHandler starts a public WebAuthn registration ceremony.
// No session required — takes {"username","email"}, validates, checks availability,
// and returns a WebAuthn challenge. Issue #466 — V2 Add-on.
func PasskeyRegisterPublicBeginHandler(s *store.Store, wa *webauthn.WebAuthn, cs *ChallengeStore) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		var req struct {
			Username string `json:"username"`
			Email    string `json:"email"`
		}
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			WriteError(w, r, http.StatusBadRequest, "invalid_request", nil)
			return
		}
		// Issue #2194 (AC-13): ein mitgesendeter username wird ignoriert (auch
		// nicht mehr validiert) — das Konto bekommt eine generierte ID.
		if !strings.Contains(req.Email, "@") {
			WriteError(w, r, http.StatusBadRequest, "validation_failed", nil)
			return
		}

		// Issue #2147 Scheibe B1 (AC-5): Belegt-Pruefung vor dem Ablegen im
		// ChallengeStore — kein Lock hier, die endgueltige Pruefung passiert
		// unter Lock im Finish-Schritt (AC-6).
		// Issue #2961 (GA2a): nur von unbestaetigten Anmeldungen gehaltene
		// Adressen gelten als frei; ersetzt wird erst im Finish unter Lock.
		free, err := addressFreeForSignup(s, req.Email)
		if err != nil {
			log.Printf("passkey register public begin: address uniqueness check failed: %v", err)
			WriteError(w, r, http.StatusInternalServerError, "internal_error", nil)
			return
		}
		if !free {
			// Bewusstes Restrisiko (Enumeration): auth_haertung_go_2163.md, ADR-0003, #2147 B1
			WriteError(w, r, http.StatusConflict, "email_taken", nil)
			return
		}

		// Issue #2194 (AC-13): die ID entsteht HIER, nicht im Finish — die
		// WebAuthn-Nutzerkennung (userHandle) wird in BeginRegistration fest
		// an sie gebunden, und der Discoverable-Login laedt das Konto ueber
		// userHandle == user.ID. Der Finish-Schritt prueft erneut auf Belegung.
		newID, err := s.NewOpaqueUserID("u")
		if err != nil {
			log.Printf("passkey register public begin: id generation failed: %v", err)
			WriteError(w, r, http.StatusInternalServerError, "internal_error", nil)
			return
		}

		// Issue #2130: hier zwingend auffindbar (discoverable) — ohne Passwort
		// und ohne auffindbaren Passkey haette der Nutzer keinen Wiedereinstieg.
		tempUser := &model.User{ID: newID}
		creation, sessionData, err := wa.BeginRegistration(tempUser,
			webauthn.WithResidentKeyRequirement(protocol.ResidentKeyRequirementRequired))
		if err != nil {
			WriteError(w, r, http.StatusInternalServerError, "webauthn_begin_failed", nil)
			return
		}

		cs.Put(sessionData.Challenge, &ChallengeEntry{
			SessionData: *sessionData,
			UserID:      newID,
			Email:       req.Email,
			ExpiresAt:   time.Now().Add(challengeTTL),
		})

		w.Header().Set("Content-Type", "application/json")
		_ = json.NewEncoder(w).Encode(map[string]any{"publicKey": creation.Response})
	}
}

// PasskeyRegisterPublicFinishHandler completes a public WebAuthn registration.
// Verifies attestation, creates a passwordless user, and sets gz_session cookie.
// Issue #466 — V2 Add-on.
func PasskeyRegisterPublicFinishHandler(s *store.Store, wa *webauthn.WebAuthn, cs *ChallengeStore, secret string, cfg config.Config) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		r.Body = http.MaxBytesReader(w, r.Body, maxWebAuthnBodyBytes)

		bodyBytes, err := io.ReadAll(r.Body)
		if err != nil {
			WriteError(w, r, http.StatusBadRequest, "invalid_body", nil)
			return
		}

		parsedResponse, err := protocol.ParseCredentialCreationResponseBody(bytes.NewReader(bodyBytes))
		if err != nil {
			WriteError(w, r, http.StatusBadRequest, "attestation_invalid", nil)
			return
		}

		challenge := parsedResponse.Response.CollectedClientData.Challenge
		entry, ok := cs.Take(challenge)
		if !ok {
			WriteError(w, r, http.StatusBadRequest, "challenge_expired_or_missing", nil)
			return
		}

		// Race protection: die in Begin erzeugte ID kann zwischen Begin und
		// Finish belegt worden sein — nie ueberschreiben (Issue #2194 AC-13).
		if s.UserExists(entry.UserID) {
			// Bewusstes Restrisiko (Enumeration): auth_haertung_go_2163.md, ADR-0003, #2147 B1
			WriteError(w, r, http.StatusConflict, "user_already_exists", nil)
			return
		}

		// Issue #2147 Scheibe B1 (AC-6): die im Begin-Schritt hinterlegte
		// Adresse kann zwischenzeitlich an ein anderes Konto vergeben worden
		// sein — erneute Belegt-Pruefung unter Lock, bevor das Konto entsteht.
		normalizedEmail := store.NormalizeEmailAddress(entry.Email)
		unlock := store.LockEmailAddress(normalizedEmail)
		defer unlock()

		taken, err := s.IsAddressTakenByOtherAccount(normalizedEmail, "")
		// Issue #2961 (GA2a): leere unbestaetigte Anmeldungen werden ersetzt —
		// geplant hier, verdraengt erst nach gueltiger Attestierung.
		var verdraengen []*model.User
		if err == nil && taken {
			var ok bool
			verdraengen, ok, err = planUnconfirmedReplacement(s, normalizedEmail, time.Now())
			taken = !ok
		}
		if err != nil {
			log.Printf("passkey register public finish: address uniqueness check failed: %v", err)
			WriteError(w, r, http.StatusInternalServerError, "internal_error", nil)
			return
		}
		if taken {
			// Bewusstes Restrisiko (Enumeration): auth_haertung_go_2163.md, ADR-0003, #2147 B1
			WriteError(w, r, http.StatusConflict, "email_taken", nil)
			return
		}

		tempUser := &model.User{ID: entry.UserID}
		credential, err := wa.CreateCredential(tempUser, entry.SessionData, parsedResponse)
		if err != nil {
			WriteError(w, r, http.StatusBadRequest, "attestation_invalid", nil)
			return
		}

		now := time.Now().UTC()
		newUser := model.User{
			ID:        entry.UserID,
			Email:     normalizedEmail,
			MailTo:    normalizedEmail,
			CreatedAt: now,
			PasskeyCredentials: []model.WebAuthnCredential{{
				ID:              credential.ID,
				PublicKey:       credential.PublicKey,
				AttestationType: credential.AttestationType,
				Transport:       transportsToStrings(credential.Transport),
				Flags:           credential.Flags,
				Authenticator:   credential.Authenticator,
				CreatedAt:       now,
			}},
		}
		model.MarkOnboardingPending(&newUser)
		zurueck := func() {}
		if len(verdraengen) > 0 {
			z, verr := verdraengeUnbestaetigte(s, verdraengen, time.Now())
			if verr != nil {
				if istVerdraengenAbgelehnt(verr) {
					WriteError(w, r, http.StatusConflict, "email_taken", nil)
					return
				}
				log.Printf("passkey register public finish: replacing unconfirmed holders failed: %v", verr)
				WriteError(w, r, http.StatusInternalServerError, "internal_error", nil)
				return
			}
			zurueck = z
		}
		if err := s.CreateUser(newUser); err != nil {
			zurueck()
			WriteError(w, r, http.StatusInternalServerError, "store_error", nil)
			return
		}
		if len(verdraengen) > 0 {
			merkeErsetzung(normalizedEmail, time.Now())
		}
		s.ProvisionUserDirs(entry.UserID)

		// Issue #1226: passwortloses Konto durchläuft denselben #1219-Double-Opt-In
		// wie die anderen beiden Kontoerstellungspfade — sonst bliebe die im
		// Begin-Schritt übermittelte Adresse dauerhaft unverifiziert.
		dispatchVerificationMail(s, cfg, entry.UserID, &newUser)
		notifyNewUser(cfg, &newUser, "Passkey") // Issue #3602

		// Issue #2271: KEIN Auto-Login mehr. Die Kontoerstellung war
		// erfolgreich (201, kein 403), aber eine Sitzung gibt es erst nach
		// der Bestaetigung der Adresse — wie bei RegisterHandler (auth.go:117),
		// der schon immer ohne Auto-Login auskam. Der Hinweis reist
		// maschinenlesbar im Feld status, damit kein Aufrufer an einer
		// Formulierung haengt.
		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(http.StatusCreated)
		_ = json.NewEncoder(w).Encode(map[string]string{
			"id":     entry.UserID,
			"status": "verification_pending",
		})
	}
}
