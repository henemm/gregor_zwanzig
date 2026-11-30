package handler

import (
	"crypto/rand"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"log"
	"net/http"
	"sort"
	"strings"
	"sync"
	"time"
	"unicode"
	"unicode/utf8"

	"golang.org/x/crypto/bcrypt"

	"github.com/henemm/gregor-api/internal/config"
	"github.com/henemm/gregor-api/internal/i18n"
	"github.com/henemm/gregor-api/internal/mail"
	"github.com/henemm/gregor-api/internal/middleware"
	"github.com/henemm/gregor-api/internal/model"
	"github.com/henemm/gregor-api/internal/store"
)

// Issue #2163 Punkte 3/4: Nicht-Treffer-Zweige von Login und "Passwort
// vergessen" vergleichen gegen diesen Dummy-Hash, damit die Antwortzeit nicht
// verraet, ob ein Konto existiert. Einmal pro Prozess, Cost wie beim Speichern
// (router.go: bcrypt.DefaultCost), Klartext zufaellig.
var (
	dummyHashOnce sync.Once
	dummyHash     []byte
)

func dummyPasswordHash() []byte {
	dummyHashOnce.Do(func() {
		pw := make([]byte, 32)
		if _, err := rand.Read(pw); err != nil {
			log.Printf("auth: dummy hash: random source failed: %v", err)
		}
		h, err := bcrypt.GenerateFromPassword([]byte(hex.EncodeToString(pw)), bcrypt.DefaultCost)
		if err != nil {
			log.Printf("auth: dummy hash generation failed: %v", err)
		}
		dummyHash = h
	})
	return dummyHash
}

// bcryptCompareFn ist die EINZIGE Funktion, ueber die der Login bcrypt-
// Vergleiche ausfuehrt (Issue #2194 AC-3): burnDummyCompare und der echte
// Passwortvergleich in LoginHandler laufen beide hierueber, damit "genau ein
// Vergleich je Anmeldeversuch" am Wirkort zaehlbar ist.
var bcryptCompareFn = bcrypt.CompareHashAndPassword

// burnDummyCompare fuehrt einen bcrypt-Vergleich gegen den Dummy-Hash aus und
// verwirft das Ergebnis — er entscheidet NIE ueber die Anmeldung.
func burnDummyCompare(password string) {
	_ = bcryptCompareFn(dummyPasswordHash(), []byte(password))
}

// isLoginEmail ist die @-Weiche (Issue #2194): eine Kennung mit "@" ist eine
// E-Mail-Adresse, ohne "@" eine Konto-ID ("@" ist in IDs verboten).
func isLoginEmail(kennung string) bool {
	return strings.Contains(kennung, "@")
}

// resolveLoginEmail loest eine E-Mail-Kennung auf genau ein echtes Konto auf
// (Issue #2194). 0 Treffer, mehrere Treffer oder ein Lesefehler liefern nil —
// der Aufrufer behandelt das wie eine unbekannte Kennung. Geloggt werden nur
// Anzahlen, nie die Adresse.
func resolveLoginEmail(s *store.Store, kennung, ctx string) *model.User {
	treffer, err := s.FindUsersByLoginEmail(kennung)
	if err != nil {
		log.Printf("%s: login email lookup failed: %v", ctx, err)
		return nil
	}
	if len(treffer) != 1 {
		if len(treffer) > 1 {
			log.Printf("%s: login email ambiguous — %d account(s)", ctx, len(treffer))
		}
		return nil
	}
	return treffer[0]
}

type authRequest struct {
	Username string `json:"username"`
	Password string `json:"password"`
	Email    string `json:"email"`
	// Issue #2152: optionales Testkonto-Flag bei der Anlage (Projekt-Testkonten
	// wie validator-issue110); wird persistiert, sonst bleibt es abwesend.
	IsTestUser bool `json:"is_test_user,omitempty"`
	// Issue #2519: optionaler Einladungs-Token (Admin-Einladungslink).
	Invite string `json:"invite,omitempty"`
	// Issue #2646: optionale Sprachwahl ("de"|"en"); leer = Feld bleibt leer.
	Language string `json:"language,omitempty"`
}

// RegisterHandler: offene Registrierung ohne Einladungslinks (Bestandsweg).
func RegisterHandler(s *store.Store, bcryptCost int, cfg config.Config) http.HandlerFunc {
	return RegisterHandlerWithInvites(s, bcryptCost, cfg, nil)
}

// RegisterHandlerWithInvites loest zusaetzlich Admin-Einladungen ein (Issue
// #2519, ADR-0084). Ohne invite-Feld ist das Verhalten identisch zur offenen
// Registrierung; mit ungueltigem Token gibt es 400 invite_invalid und KEIN Konto.
func RegisterHandlerWithInvites(s *store.Store, bcryptCost int, cfg config.Config, invites *store.InviteStore) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		var req authRequest
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			WriteError(w, r, http.StatusBadRequest, "invalid_request", nil)
			return
		}

		// Issue #2194 (AC-10/AC-11): nur ein Testkonto (is_test_user=true)
		// bestimmt seine ID selbst (Validator-Skript, Fixtures, E2E-Zweitnutzer).
		// Sonst wird der Body-username ignoriert — auch nicht validiert — und
		// die ID nach allen Pruefungen per NewOpaqueUserID erzeugt.
		if req.IsTestUser {
			// Issue #2961 (ADR-0113): der Schalter (und damit die frei
			// waehlbare Kennung) gilt nur im Staging, im Fixture-Modus oder
			// fuer eine Admin-Sitzung — sonst Ablehnung statt stillem Ignorieren.
			admin := hasAdminSession(r, s, cfg)
			if !admin && cfg.Env != "staging" && cfg.TestFixtureDir == "" {
				log.Printf("register: is_test_user rejected outside staging/fixture without admin session")
				WriteError(w, r, http.StatusBadRequest, "validation_failed", nil)
				return
			}
			if store.IsReservedUserID(req.Username) {
				WriteError(w, r, http.StatusBadRequest, "validation_failed", nil)
				return
			}
			// Privilegierte Kennungen (Admin-/Ausnahmeliste) belegt nur eine
			// Admin-Sitzung, auch im Staging/Fixture-Modus.
			if !admin && isPrivilegedUserID(req.Username, cfg) {
				log.Printf("register: privileged id rejected without admin session")
				WriteError(w, r, http.StatusBadRequest, "validation_failed", nil)
				return
			}
			if len(req.Username) < 3 || len(req.Username) > 50 {
				WriteError(w, r, http.StatusBadRequest, "validation_failed", nil)
				return
			}
			if !validUsernameRe.MatchString(req.Username) {
				WriteError(w, r, http.StatusBadRequest, "validation_failed", nil)
				return
			}
		}
		if len(req.Password) < 8 {
			WriteError(w, r, http.StatusBadRequest, "validation_failed", nil)
			return
		}
		// Issue #1517: Existenzprüfung wandert VOR die E-Mail-Pflichtprüfung —
		// ein Register-Aufruf ohne email gegen einen bereits existierenden User
		// muss 409 liefern, nicht fälschlich 400 (bricht sonst
		// scripts/setup-validator-user.sh, das nie ein email-Feld sendet).
		// Bewusstes Restrisiko (Enumeration, 409): docs/specs/modules/auth_haertung_go_2163.md
		// "Bewusst nicht geaendert"; ADR-0003, #2147 B1; gebremst per registerLimiter.
		if req.IsTestUser && s.UserExists(req.Username) {
			WriteError(w, r, http.StatusConflict, "user_already_exists", nil)
			return
		}

		// Issue #1226: E-Mail ist ab jetzt Pflichtfeld — nur mit gesetzter,
		// formal gültiger Adresse kann der Verifikations-Dispatch (Double-Opt-In)
		// überhaupt greifen. Leeres Feld → generischer "validation failed"; Feld
		// ohne "@" → eigener Fehlercode "invalid_email", damit das Frontend gezielt
		// mappen kann. Formatprüfung minimal (strings.Contains) — Precedent aus
		// PasskeyRegisterPublicBeginHandler.
		if req.Email == "" {
			WriteError(w, r, http.StatusBadRequest, "validation_failed", nil)
			return
		}
		if !strings.Contains(req.Email, "@") {
			WriteError(w, r, http.StatusBadRequest, "invalid_email", nil)
			return
		}
		// Issue #2646: VOR SaveUser und Einladungseinloesung — kein Konto,
		// keine verbrauchte Einladung bei ungueltiger Sprache.
		if req.Language != "" && !model.IsValidLanguage(req.Language) {
			writeInvalidLanguage(w, r)
			return
		}

		hash, err := bcrypt.GenerateFromPassword([]byte(req.Password), bcryptCost)
		if err != nil {
			WriteError(w, r, http.StatusInternalServerError, "internal_error", nil)
			return
		}

		// Issue #2147 Scheibe B1: Adress-Eindeutigkeit unter Lock — zwei
		// gleichzeitige Registrierungen (oder Registrierung/Profil-Update) auf
		// dieselbe Adresse duerfen zusammen nur genau ein Konto ergeben (AC-13).
		normalizedEmail := store.NormalizeEmailAddress(req.Email)
		unlock := store.LockEmailAddress(normalizedEmail)
		defer unlock()

		taken, err := s.IsAddressTakenByOtherAccount(normalizedEmail, "")
		if err != nil {
			log.Printf("register: address uniqueness check failed: %v", err)
			WriteError(w, r, http.StatusInternalServerError, "internal_error", nil)
			return
		}
		// Issue #2961 (GA2a, ADR-0115): halten nur leere unbestaetigte
		// Anmeldungen die Adresse, ersetzt diese Registrierung sie — geplant
		// wird hier, verdraengt erst unmittelbar vor der Kontoanlage.
		var verdraengen []*model.User
		if taken {
			var ok bool
			var rerr error
			verdraengen, ok, rerr = planUnconfirmedReplacement(s, normalizedEmail, time.Now())
			if rerr != nil {
				log.Printf("register: replacing unconfirmed holders failed: %v", rerr)
				WriteError(w, r, http.StatusInternalServerError, "internal_error", nil)
				return
			}
			if !ok { // Restrisiko wie oben (auth_haertung_go_2163.md, ADR-0003, #2147 B1)
				WriteError(w, r, http.StatusConflict, "email_taken", nil)
				return
			}
		}

		userID := req.Username
		if !req.IsTestUser {
			userID, err = s.NewOpaqueUserID("u")
			if err != nil {
				log.Printf("register: id generation failed: %v", err)
				WriteError(w, r, http.StatusInternalServerError, "internal_error", nil)
				return
			}
		}

		user := model.User{
			ID:           userID,
			PasswordHash: string(hash),
			Email:        normalizedEmail,
			MailTo:       normalizedEmail,
			CreatedAt:    time.Now(),
			IsTestUser:   req.IsTestUser,
			Language:     req.Language,
		}

		// Issue #2519: Einladung erst NACH allen Validierungen reservieren (ein
		// Tippfehler verbrennt sie nicht), aber VOR SaveUser (sonst Race: zwei
		// Konten). Ein Fehlschlag danach rollt die Reservierung zurueck.
		var redeemed *model.Invite
		if req.Invite != "" {
			var ok bool
			var inv model.Invite
			var rerr error
			if invites != nil {
				// Issue #2194 (AC-12): Einloeser ist die generierte Konto-ID.
				inv, ok, rerr = invites.Redeem(req.Invite, userID)
			}
			if rerr != nil {
				log.Printf("register: invite redeem failed: %v", rerr)
				WriteError(w, r, http.StatusInternalServerError, "store_error", nil)
				return
			}
			if !ok {
				WriteError(w, r, http.StatusBadRequest, "invite_invalid", nil)
				return
			}
			redeemed = &inv
			user.Tier = inv.Tier
			log.Printf("register: invite %s redeemed by %s", inv.ID, userID)
		}
		rollbackInvite := func() {
			if redeemed != nil {
				if err := invites.Rollback(redeemed.ID); err != nil {
					log.Printf("register: invite %s rollback failed: %v", redeemed.ID, err)
				}
			}
		}
		model.MarkOnboardingPending(&user)
		// Issue #2961 (GA2a): alle Pruefungen bestanden — jetzt verdraengen;
		// scheitert die Anlage danach, kommen die Verdraengten zurueck.
		zurueck := func() {}
		if len(verdraengen) > 0 {
			z, verr := verdraengeUnbestaetigte(s, verdraengen, time.Now())
			if verr != nil {
				rollbackInvite()
				if istVerdraengenAbgelehnt(verr) {
					WriteError(w, r, http.StatusConflict, "email_taken", nil)
					return
				}
				log.Printf("register: replacing unconfirmed holders failed: %v", verr)
				WriteError(w, r, http.StatusInternalServerError, "internal_error", nil)
				return
			}
			zurueck = z
		}
		// Issue #2961: exklusive Anlage — ein vorhandener (auch verwaister)
		// Kontoordner oder eine gleichzeitige Anlage derselben Kennung ergibt 409.
		if err := createUserFn(s, user); err != nil {
			zurueck()
			rollbackInvite()
			if errors.Is(err, store.ErrUserIDTaken) {
				WriteError(w, r, http.StatusConflict, "user_already_exists", nil)
				return
			}
			WriteError(w, r, http.StatusInternalServerError, "store_error", nil)
			return
		}

		if len(verdraengen) > 0 {
			merkeErsetzung(normalizedEmail, time.Now())
			log.Printf("register: %d unbestaetigte Anmeldung(en) fuer die Adresse ersetzt (in die Ablage verschoben)", len(verdraengen))
		}
		s.ProvisionUserDirs(userID)

		// Issue #1226: nach erfolgreicher Persistenz denselben #1219-Verifikations-
		// Trigger auslösen wie UpdateProfileHandler — sonst bliebe EmailVerifiedAt
		// für immer nil und die Adresse dauerhaft von Resend-Versand ausgeschlossen.
		dispatchVerificationMail(s, cfg, userID, &user)

		// Issue #3602: Betreiber-Mail bei neuer Anmeldung (asynchron, fail-soft).
		way := "Passwort"
		if redeemed != nil {
			way = "Passwort mit Einladung"
		}
		notifyNewUser(cfg, &user, way)

		// Issue #2675 (G1 AC-6): nur bei gespeicherter Sprache; ohne Wahl
		// bleibt die Browser-Vorbelegung (Cookie/Accept-Language) unberuehrt.
		if user.Language != "" {
			middleware.SetLangCookie(w, r, i18n.Parse(user.Language), cfg.PublicHost)
		}
		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(201)
		json.NewEncoder(w).Encode(map[string]string{"id": userID})
	}
}

// createUserFn ist die Kontoanlage der Registrierung — Test-Naht, um eine
// nach dem Verdraengen scheiternde Anlage nachzustellen (Issue #2961).
var createUserFn = func(s *store.Store, u model.User) error { return s.CreateUser(u) }

// isPrivilegedUserID: die Kennung steht in GZ_ADMIN_USER_IDS oder
// GZ_QUOTA_EXEMPT_USER_IDS (Vergleich ohne Gross-/Kleinschreibung).
func isPrivilegedUserID(id string, cfg config.Config) bool {
	for _, raw := range []string{cfg.AdminUserIDs, cfg.QuotaExemptUserIDs} {
		for p := range config.ParseAdminUserIDs(raw) {
			if strings.EqualFold(p, id) {
				return true
			}
		}
	}
	return false
}

// hasAdminSession: gueltige, nicht widerrufene Sitzung eines Kontos aus
// GZ_ADMIN_USER_IDS (Issue #2961, ADR-0113). Die Registrierung ist ein
// oeffentlicher Pfad, die Sitzung wird deshalb hier selbst geprueft.
// Testkonten (is_test_user, frei waehlbare Kennung) gibt es nur im Staging,
// im Fixture-Modus oder mit einer solchen Sitzung.
func hasAdminSession(r *http.Request, s *store.Store, cfg config.Config) bool {
	cookie, err := r.Cookie("gz_session")
	if err != nil {
		return false
	}
	uid, sid, ok := middleware.SessionFromCookie(cookie.Value, cfg.SessionSecret)
	if !ok {
		return false
	}
	if _, admin := config.ParseAdminUserIDs(cfg.AdminUserIDs)[uid]; !admin {
		return false
	}
	listed, err := s.HasSession(uid, sid)
	return err == nil && listed
}

// hasVerifiedEmail liest den Bestaetigungsstand IMMER frisch von der Platte
// (Issue #2271). Das ist kein Zierrat: selfHealEmailVerification schreibt per
// SaveUser (auth.go:812) und laesst die Struct des Aufrufers unberuehrt — ein
// Praedikat auf einer mitgereichten model.User saehe den im selben Request
// geheilten Stand nicht und sperrte genau das Konto aus, das sich gerade heilt.
//
// Zweiter Rueckgabewert: false, wenn der Nutzer gar nicht lesbar war. Dann ist
// "nicht bestaetigt" die falsche Aussage — der Aufrufer quittiert mit 500.
func hasVerifiedEmail(s *store.Store, userId string) (verified bool, readable bool) {
	user, err := s.LoadUser(userId)
	if err != nil {
		log.Printf("email verify gate: user.json unreadable for %s: %v", userId, err)
		return false, false
	}
	if user == nil {
		return false, true
	}
	return user.EmailVerifiedAt != nil, true
}

// issueSession ist der Weg fuer ANMELDUNGEN (Issue #2271): erst das
// Bestaetigungs-Gate, dann die Ausstellung. Bewusst OHNE Parameter der
// Aufrufer — ein Flag koennte ein kuenftiger siebter Anmeldeweg vergessen oder
// als Abkuerzung setzen; das Gate liegt deshalb unumgehbar hier.
//
// Liefert false, wenn bereits geantwortet wurde (Gate oder Fehlerfall).
func issueSession(w http.ResponseWriter, r *http.Request, s *store.Store, userId, secret, publicHost string) bool {
	verified, readable := hasVerifiedEmail(s, userId)
	if !readable {
		WriteError(w, r, http.StatusInternalServerError, "internal_error", nil)
		return false
	}
	if !verified {
		WriteError(w, r, http.StatusForbidden, "email_not_verified", nil)
		return false
	}
	return issueSessionWithoutVerificationGate(w, r, s, userId, secret, publicHost)
}

// issueSessionWithoutVerificationGate mintet eine Anmelde-Kennung, traegt sie
// in die Gaesteliste des Nutzers ein und setzt das Anmelde-Cookie (Issue
// #2129). EINE Stelle fuer alle Anmeldewege: wird eine davon vergessen, sperrt
// dieser Weg alle seine Nutzer aus, weil ihr Merkmal zwar wohlgeformt, aber
// nicht gelistet waere.
//
// Diese Variante laesst das Bestaetigungs-Gate aus und hat genau EINEN
// legitimen Aufrufer: ChangePasswordHandler (Issue #2271). Wer gerade seine
// E-Mail-Adresse geaendert hat, steht auf EmailVerifiedAt == nil (auth.go:708/713)
// — liefe das Gate dort mit, koennte er sein Passwort nicht mehr aendern und
// verloere im selben Zug seine Sitzung. Der sprechende Name macht die Ausnahme
// sichtbar; ein Parameter an issueSession haette sie unsichtbar gemacht.
//
// Liefert false, wenn bereits geantwortet wurde (Fehlerfall).
func issueSessionWithoutVerificationGate(w http.ResponseWriter, r *http.Request, s *store.Store, userId, secret, publicHost string) bool {
	// Issue #2155 S3 (ADR-0080): gesperrte Konten bekommen keine Sitzung.
	// Ladefehler => fail-closed. Nach der Credential-Pruefung, damit ein
	// falsches Passwort weiter 401 liefert (kein Existenz-Leak).
	u, err := s.LoadUser(userId)
	if err != nil {
		log.Printf("session issue: load user failed for %s: %v", userId, err)
		WriteError(w, r, http.StatusInternalServerError, "store_error", nil)
		return false
	}
	if u != nil && u.Disabled {
		WriteError(w, r, http.StatusForbidden, "account_disabled", nil)
		return false
	}
	sessionId, err := middleware.NewSessionID()
	if err != nil {
		log.Printf("session issue: id generation failed for %s: %v", userId, err)
		WriteError(w, r, http.StatusInternalServerError, "internal_error", nil)
		return false
	}
	if err := s.AddSession(userId, sessionId); err != nil {
		log.Printf("session issue: allowlist write failed for %s: %v", userId, err)
		WriteError(w, r, http.StatusInternalServerError, "store_error", nil)
		return false
	}
	// Issue #2961 (ADR-0115): eine frische Anmeldung ist selbst ein Nachweis
	// (Passwort, Passkey, Code an die Adresse oder Google) — 10 Minuten lang
	// verlangt eine Kontoaenderung in DIESER Sitzung keinen weiteren.
	grantReauth(userId, sessionId, time.Now())
	middleware.SetSessionCookie(w, r, middleware.SignSessionWithID(userId, sessionId, secret), publicHost)
	// Issue #2675 (G1 AC-6): EINE Stelle fuer alle Anmeldewege (Passwort,
	// Magic-Link, Passkey, Google) — gz_lang nur bei gespeicherter Sprache.
	if u != nil && u.Language != "" {
		middleware.SetLangCookie(w, r, i18n.Parse(u.Language), publicHost)
	}
	return true
}

func LoginHandler(s *store.Store, secret, publicHost string) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		var req authRequest
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			WriteError(w, r, http.StatusBadRequest, "invalid_request", nil)
			return
		}

		var user *model.User
		uid := req.Username
		if isLoginEmail(req.Username) {
			// Issue #2194: E-Mail-Pfad. 0 oder >1 Treffer = wie unbekannt
			// (Dummy-Vergleich, identische 401) — nie gegen mehrere Passwoerter
			// pruefen, sonst verraete das Timing die Trefferzahl.
			user = resolveLoginEmail(s, req.Username, "login")
			if user == nil {
				burnDummyCompare(req.Password)
				WriteError(w, r, http.StatusUnauthorized, "invalid_credentials", nil)
				return
			}
			uid = user.ID
		} else {
			// Issue #2140: pfadunsichere Kennung wird abgewiesen, BEVOR sie in den
			// Pfadbau geht — und zwar mit exakt der Antwort des "Nutzer unbekannt"-
			// Zweigs unten, damit die Route nicht verraet, welche Kennungen
			// syntaktisch auffallen.
			if !store.ValidUserID(req.Username) {
				log.Printf("login: rejected path-unsafe user id %q", req.Username)
				burnDummyCompare(req.Password)
				WriteError(w, r, http.StatusUnauthorized, "invalid_credentials", nil)
				return
			}

			var err error
			user, err = s.LoadUser(req.Username)
			if err != nil {
				log.Printf("login: user.json unreadable/corrupt for %s: %v", req.Username, err)
				burnDummyCompare(req.Password)
				WriteError(w, r, http.StatusUnauthorized, "invalid_credentials", nil)
				return
			}
			if user == nil {
				burnDummyCompare(req.Password)
				WriteError(w, r, http.StatusUnauthorized, "invalid_credentials", nil)
				return
			}
		}

		if err := bcryptCompareFn([]byte(user.PasswordHash), []byte(req.Password)); err != nil {
			// Leerer/kaputter Hash (Passkey-/Google-Konto) scheitert ohne
			// bcrypt-Arbeit; ein gueltiger Hash mit falschem Passwort ist schon langsam.
			if !errors.Is(err, bcrypt.ErrMismatchedHashAndPassword) {
				burnDummyCompare(req.Password)
			}
			WriteError(w, r, http.StatusUnauthorized, "invalid_credentials", nil)
			return
		}

		// Issue #2194: Sitzung und Antwort gehoeren der AUFGELOESTEN ID, nie
		// der Eingabe (auf dem ID-Pfad sind beide gleich).
		if !issueSession(w, r, s, uid, secret, publicHost) {
			return
		}

		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]string{"id": uid})
	}
}

// DeleteAccountHandler: POST /api/auth/account/delete mit Body
// {password?, code?} (Issue #2160, ADR-0081). Ohne frischen Nachweis wird
// nichts veraendert; mit Nachweis raeumt deleteAccountCascade alle Reste.
func DeleteAccountHandler(s *store.Store, ts *TelegramTokenStore) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		userId := middleware.UserIDFromContext(r.Context())
		var req struct {
			Password string `json:"password"`
			Code     string `json:"code"`
		}
		_ = json.NewDecoder(r.Body).Decode(&req) // leerer/kaputter Body = kein Nachweis
		user, err := s.LoadUser(userId)
		if err != nil || user == nil {
			WriteError(w, r, http.StatusNotFound, "not_found", nil)
			return
		}
		if req.Password == "" && req.Code == "" {
			WriteError(w, r, http.StatusBadRequest, "reauth_required", nil)
			return
		}
		var verbraucht *deleteCodeEntry
		if req.Password != "" {
			// Passwortweg beruehrt den Lösch-Code nie (auch nicht den Zaehler).
			if user.PasswordHash == "" ||
				bcrypt.CompareHashAndPassword([]byte(user.PasswordHash), []byte(req.Password)) != nil {
				WriteError(w, r, http.StatusForbidden, "wrong_password", nil)
				return
			}
		} else {
			e, ok := consumeDeleteCode(userId, req.Code, time.Now())
			if !ok {
				WriteError(w, r, http.StatusForbidden, "invalid_code", nil)
				return
			}
			verbraucht = e
		}
		if err := deleteAccountCascade(s, ts, user); err != nil {
			// AC-13: wiederholbar — auch mit demselben Lösch-Code.
			if verbraucht != nil {
				restoreDeleteCode(userId, verbraucht)
			}
			log.Printf("account delete: %s nicht geloescht: %v", userId, err)
			WriteError(w, r, http.StatusInternalServerError, "internal_error", nil)
			return
		}
		// Die Gaesteliste liegt IM Nutzerordner und ist mit DeleteUser bereits
		// verschwunden — jedes Merkmal dieses Kontos ist damit dauerhaft
		// ungueltig, auch nach einem Dienst-Neustart (Issue #2129 AC-16).
		middleware.ClearSessionCookie(w)
		w.Header().Set("Content-Type", "application/json")
		w.Write([]byte(`{"status":"deleted"}`))
	}
}

// deleteAccountCascade raeumt alle Reste des Nutzers (Issue #2160): Telegram-
// Tokens (persistiert), Login-OTPs seiner Adressen, Lösch-Code, Nutzerordner.
// Serialisiert gegen Telegram-Connect ueber telegramConnectMu. Scheitert die
// Token-Persistierung, bleibt der Ordner und die Löschung ist wiederholbar.
func deleteAccountCascade(s *store.Store, ts *TelegramTokenStore, user *model.User) error {
	telegramConnectMu.Lock()
	defer telegramConnectMu.Unlock()
	if ts != nil {
		if err := ts.RemoveByUser(user.ID); err != nil {
			return err
		}
	}
	removeLoginOTPs(user.Email, user.MailTo, user.PendingContactAddress)
	deleteCodeStore.Delete(user.ID)
	reauthCodeStore.Delete(user.ID)
	return s.DeleteUser(user.ID)
}

// sendResetMailFn ist ein Test-Seam (Issue #2152 Fix-Loop 1, AC-6) analog zu
// sendVerificationMailFn: package-private Funktionsvariable statt eines
// direkten mail.SendWithFallback-Aufrufs im Passwort-Reset-Versand, damit
// Tests die vom Testkonto-Profilfeld gesteuerte SMTP-Weiche (Gmail vs.
// Resend) AM WIRKORT beobachten können — an der gewählten Konfiguration
// selbst statt an einem Log-Wortlaut. Produktionsverhalten unverändert,
// Default ist mail.SendWithFallback selbst.
var sendResetMailFn = mail.SendWithFallback

// resetHostClass reduziert den Primär-Host für die Block-Logzeile des
// Passwort-Resets (Issue #1412 S5, AC-7) auf resend/lokal/andere.
func resetHostClass(host string) string {
	h := strings.ToLower(host)
	switch {
	case strings.Contains(h, "resend"):
		return "resend"
	case h == "mail.henemm.com" || h == "localhost" || h == "127.0.0.1":
		return "lokal"
	default:
		return "andere"
	}
}

func ForgotPasswordHandler(s *store.Store, bcryptCost int, cfg config.Config) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		var req struct {
			Username string `json:"username"`
		}
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil || req.Username == "" {
			WriteError(w, r, http.StatusBadRequest, "invalid_request", nil)
			return
		}

		// Always return 200 (no user enumeration)
		w.Header().Set("Content-Type", "application/json")

		var user *model.User
		if isLoginEmail(req.Username) {
			// Issue #2194: E-Mail-Pfad. Nur bei genau einem echten Treffer
			// geht es weiter; sonst dieselbe neutrale Antwort wie "unbekannt".
			user = resolveLoginEmail(s, req.Username, "password reset")
			if user == nil {
				burnDummyCompare(req.Username)
				w.Write([]byte(`{"status":"ok"}`))
				return
			}
			// Ab hier traegt req.Username die aufgeloeste Konto-ID — Token,
			// Link (?user=<ID>) und Logs nutzen nie die Adresse.
			req.Username = user.ID
		} else {
			// Issue #2140: identischer Antwortpfad wie der "user == nil"-Zweig
			// unten — der Enumerationsschutz dieser Route darf durch die neue
			// Ablehnung keinen unterscheidbaren Fall bekommen.
			if !store.ValidUserID(req.Username) {
				log.Printf("password reset: rejected path-unsafe user id %q", req.Username)
				burnDummyCompare(req.Username)
				w.Write([]byte(`{"status":"ok"}`))
				return
			}

			user, _ = s.LoadUser(req.Username)
			if user == nil {
				burnDummyCompare(req.Username)
				w.Write([]byte(`{"status":"ok"}`))
				return
			}
		}

		// Generate random token
		tokenBytes := make([]byte, 32)
		if _, err := rand.Read(tokenBytes); err != nil {
			WriteError(w, r, http.StatusInternalServerError, "internal_error", nil)
			return
		}
		token := hex.EncodeToString(tokenBytes)

		// Hash token for storage
		hash, err := bcrypt.GenerateFromPassword([]byte(token), bcryptCost)
		if err != nil {
			WriteError(w, r, http.StatusInternalServerError, "internal_error", nil)
			return
		}

		resetToken := model.PasswordResetToken{
			TokenHash: string(hash),
			ExpiresAt: time.Now().Add(30 * time.Minute),
		}
		s.SaveResetToken(req.Username, resetToken)

		// --- Mail dispatch (Issue #124) ---
		recipient := user.MailTo
		if recipient == "" {
			recipient = user.Email
		}
		if recipient == "" {
			log.Printf("password reset: no email address for user %s — token written but not sent", req.Username)
			w.Write([]byte(`{"status":"ok"}`))
			return
		}

		// Select SMTP config: test users → Gmail, normal users → Resend (cfg.SMTP*)
		// — entschieden ueber das geladene Profil (Issue #2152), nicht den Namen.
		var mailCfg mail.MailConfig
		if mail.IsTestUser(user) {
			if cfg.GoogleSMTPHost == "" {
				log.Printf("password reset: Google SMTP not configured, mail not sent for test user %s", req.Username)
				w.Write([]byte(`{"status":"ok"}`))
				return
			}
			mailCfg = mail.MailConfig{
				Host: cfg.GoogleSMTPHost, Port: cfg.GoogleSMTPPort,
				User: cfg.GoogleSMTPUser, Pass: cfg.GoogleSMTPPass,
				From: cfg.GoogleSMTPUser,
			}
		} else {
			if cfg.SMTPHost == "" {
				log.Printf("password reset: SMTP not configured, mail not sent for user %s", req.Username)
				w.Write([]byte(`{"status":"ok"}`))
				return
			}
			mailCfg = mail.MailConfig{
				Host: cfg.SMTPHost, Port: cfg.SMTPPort,
				User: cfg.SMTPUser, Pass: cfg.SMTPPass,
				From: cfg.SMTPFrom,
			}
		}

		msg := mail.BuildResetMail(i18n.Parse(user.Language), cfg.PublicHost, req.Username, token)

		// Goroutine with timeout — endpoint must not block on SMTP.
		fallbackCfg := mail.MailConfig{
			Host: cfg.FallbackSMTPHost, Port: 587,
			User: cfg.FallbackSMTPUser, Pass: cfg.FallbackSMTPPass,
		}
		go func(to string, msg mail.Mail, c, fb mail.MailConfig, username string) {
			done := make(chan error, 1)
			go func() { done <- sendResetMailFn(c, fb, to, msg) }()
			select {
			case err := <-done:
				// Issue #1412 S5 (AC-7): Empfängerschutz-Block bekommt EINE
				// eigene Markerzeile -- ohne Empfänger, ohne Benutzername, ohne
				// err (enthält maskierte Domains). Antwort bleibt "ok".
				if errors.Is(err, mail.ErrGuardBlocked) {
					log.Printf("password reset: Empfängerschutz hat Versand blockiert "+
						"(Host-Klasse %s, kein Fallback)", resetHostClass(c.Host))
				} else if err != nil {
					log.Printf("password reset: mail send failed for %s: %v", username, err)
				}
			case <-time.After(20 * time.Second):
				log.Printf("password reset: mail send timeout (20s) for %s", username)
			}
		}(recipient, msg, mailCfg, fallbackCfg, req.Username)

		w.Write([]byte(`{"status":"ok"}`))
	}
}

func ResetPasswordHandler(s *store.Store, bcryptCost int) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		var req struct {
			Username    string `json:"username"`
			Token       string `json:"token"`
			NewPassword string `json:"new_password"`
			// Issue #2961 (ADR-0115): alle anderen Zugangswege (Passkeys,
			// Google-Verknuepfung) entfernen. Fehlt das Feld, gilt ja.
			RemoveOtherAccess *bool `json:"remove_other_access"`
		}
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			WriteError(w, r, http.StatusBadRequest, "invalid_request", nil)
			return
		}

		w.Header().Set("Content-Type", "application/json")

		if len(req.NewPassword) < 8 {
			WriteError(w, r, http.StatusBadRequest, "validation_failed", nil)
			return
		}

		// Issue #2140: vor dem ersten Store-Zugriff, Antwort identisch zum
		// "Token fehlt/passt nicht"-Zweig direkt darunter.
		if !store.ValidUserID(req.Username) {
			log.Printf("password reset confirm: rejected path-unsafe user id %q", req.Username)
			WriteError(w, r, http.StatusBadRequest, "invalid_token", nil)
			return
		}

		resetToken, err := s.LoadResetToken(req.Username)
		if err != nil || resetToken == nil {
			WriteError(w, r, http.StatusBadRequest, "invalid_token", nil)
			return
		}

		// Issue #2961: erst vergleichen, dann den Ablauf melden — sonst
		// verriete "abgelaufen" ohne gueltiges Token, dass ein Reset laeuft.
		if err := bcrypt.CompareHashAndPassword([]byte(resetToken.TokenHash), []byte(req.Token)); err != nil {
			WriteError(w, r, http.StatusBadRequest, "invalid_token", nil)
			return
		}

		if time.Now().After(resetToken.ExpiresAt) {
			WriteError(w, r, http.StatusBadRequest, "token_expired", nil)
			return
		}

		// Update password
		user, err := s.LoadUser(req.Username)
		if err != nil || user == nil {
			WriteError(w, r, http.StatusBadRequest, "invalid_token", nil)
			return
		}

		newHash, err := bcrypt.GenerateFromPassword([]byte(req.NewPassword), bcryptCost)
		if err != nil {
			WriteError(w, r, http.StatusInternalServerError, "internal_error", nil)
			return
		}

		// Issue #2961 (GA6): Passwort-Hash nur frisch geladen schreiben.
		// GA2/GA3: auf Wunsch (Vorgabe ja) und bei einem unbestaetigten Konto
		// immer zusaetzlich Passkeys und Google-Verknuepfung entfernen.
		entfernen := req.RemoveOtherAccess == nil || *req.RemoveOtherAccess
		var entferntePasskeys int
		var googleEntfernt, andereBleiben bool
		geaendert, err := s.UpdateUser(req.Username, func(u *model.User) error {
			u.PasswordHash = string(newHash)
			if entfernen || u.EmailVerifiedAt == nil {
				entferntePasskeys, googleEntfernt = len(u.PasskeyCredentials), u.OAuthSub != ""
				u.PasskeyCredentials = nil
				u.OAuthProvider, u.OAuthSub = "", ""
			} else {
				andereBleiben = len(u.PasskeyCredentials) > 0 || u.OAuthSub != ""
			}
			return nil
		})
		if err != nil {
			WriteError(w, r, http.StatusInternalServerError, "store_error", nil)
			return
		}

		// Issue #2129 AC-9: Wer sein Passwort zuruecksetzt, WEIL es abgegriffen
		// wurde, muss den Angreifer damit hinauswerfen — also alle Anmeldungen
		// widerrufen, nicht nur das Passwort tauschen.
		if err := s.ClearSessions(req.Username); err != nil {
			log.Printf("password reset: allowlist clear failed for %s: %v", req.Username, err)
		}

		s.DeleteResetToken(req.Username)

		notifyAccountChange(geaendert, confirmedNoticeAddress(geaendert), hinweisReset, nil,
			resetRemovedLines(i18n.Parse(geaendert.Language), entferntePasskeys, googleEntfernt, andereBleiben))

		w.Write([]byte(`{"status":"ok"}`))
	}
}

// VerifyEmailHandler — Issue #1219 Scheibe 2a-ii: Einlösung des in Scheibe
// 2a-i erzeugten E-Mail-Bestätigungs-Tokens. Struktureller Zwilling von
// ResetPasswordHandler auf model.EmailVerificationToken. Public (kein
// Auth-Kontext) — Nutzer klickt den Link unangemeldet aus der Mail heraus.
// Der Token wird NUR bei erfolgreicher Verifikation gelöscht.
func VerifyEmailHandler(s *store.Store) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		var req struct {
			User  string `json:"user"`
			Token string `json:"token"`
		}
		w.Header().Set("Content-Type", "application/json")
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil || req.User == "" || req.Token == "" {
			WriteError(w, r, http.StatusBadRequest, "invalid_request", nil)
			return
		}

		// Issue #2140: vor dem ersten Store-Zugriff, Antwort identisch zum
		// "Token fehlt/passt nicht"-Zweig direkt darunter.
		if !store.ValidUserID(req.User) {
			log.Printf("email verification: rejected path-unsafe user id %q", req.User)
			WriteError(w, r, http.StatusBadRequest, "invalid_token", nil)
			return
		}

		vt, err := s.LoadVerificationToken(req.User)
		if err != nil || vt == nil {
			WriteError(w, r, http.StatusBadRequest, "invalid_token", nil)
			return
		}
		// Issue #2961: Ablauf erst NACH dem Vergleich melden (siehe Reset).
		if err := bcrypt.CompareHashAndPassword([]byte(vt.TokenHash), []byte(req.Token)); err != nil {
			// Issue #2147 Scheibe B2 (AC-3): es gibt nur EIN Token je Konto —
			// ein zweiter Adresswechsel ueberschreibt das erste, dessen Hash
			// passt danach nicht mehr. Steht eine Aenderung aus, ist genau das
			// der Fall "ersetzter Link" und wird wie ein abgelaufener Link
			// beantwortet; ohne ausstehende Aenderung bleibt es "invalid_token".
			if u, lerr := s.LoadUser(req.User); lerr == nil && u != nil && u.PendingContactAddress != "" {
				WriteError(w, r, http.StatusBadRequest, "token_expired", nil)
				return
			}
			WriteError(w, r, http.StatusBadRequest, "invalid_token", nil)
			return
		}
		if time.Now().After(vt.ExpiresAt) {
			WriteError(w, r, http.StatusBadRequest, "token_expired", nil)
			return
		}

		// Adressgebundenes Token (B2 §2): unter der Adresssperre frisch laden,
		// damit Belegt-Pruefung und Uebernahme nicht mit einem gleichzeitigen
		// Profil-Update/einer Registrierung auf dieselbe Adresse verzahnen.
		address := store.NormalizeEmailAddress(vt.Address)
		if address != "" {
			unlock := store.LockEmailAddress(address)
			defer unlock()
		}

		user, err := s.LoadUser(req.User) // RMW: vollständiges Objekt laden
		if err != nil || user == nil {
			WriteError(w, r, http.StatusBadRequest, "invalid_token", nil)
			return
		}

		pending := store.NormalizeEmailAddress(user.PendingContactAddress)
		// Issue #2961 (ADR-0115): Hinweis an die ALTE bestaetigte Adresse,
		// wenn hier eine ausstehende Aenderung wirksam wird.
		var hinweisAn, hinweisArt string
		if user.EmailVerifiedAt != nil && pending != "" {
			hinweisAn = store.EffectiveContactAddress(user)
			hinweisArt = hinweisAdresse
			if user.PendingContactField == "email" {
				hinweisArt = hinweisKennung
			}
		}
		switch {
		case address == "" && pending != "":
			// Alt-Token (ohne Adresse) gegen ein Konto mit ausstehender
			// Aenderung: kann nach dem Deploy nicht neu entstehen, defensiv
			// ungueltig (B2 §2 Punkt 1).
			WriteError(w, r, http.StatusBadRequest, "invalid_token", nil)
			return
		case address != "" && pending == "":
			// Adressgebundenes Token ohne ausstehende Aenderung (Erst-
			// bestaetigung): nur die aktuell wirksame Adresse ist beweisbar.
			if address != store.EffectiveContactAddress(user) {
				WriteError(w, r, http.StatusBadRequest, "token_expired", nil)
				return
			}
		case address != "" && pending != "":
			if address != pending {
				// Ein neuerer Wechsel hat die Aenderung ersetzt (AC-3).
				WriteError(w, r, http.StatusBadRequest, "token_expired", nil)
				return
			}
			taken, terr := s.IsAddressTakenByOtherAccount(pending, req.User)
			if terr != nil {
				log.Printf("email verification: address uniqueness check failed: %v", terr)
				WriteError(w, r, http.StatusInternalServerError, "internal_error", nil)
				return
			}
			if taken {
				// Zwischenzeitlich an ein anderes Konto vergeben (AC-8/AC-9):
				// nichts uebernehmen, ausstehende Aenderung + Token verwerfen —
				// frisch geladen (Issue #2961 F-C), nur wenn sie noch dieselbe ist.
				if _, err := s.UpdateUser(req.User, func(u *model.User) error {
					if store.NormalizeEmailAddress(u.PendingContactAddress) == pending {
						u.PendingContactAddress, u.PendingContactField = "", ""
					}
					return nil
				}); err != nil {
					WriteError(w, r, http.StatusInternalServerError, "store_error", nil)
					return
				}
				s.DeleteVerificationToken(req.User)
				WriteError(w, r, http.StatusConflict, "address_taken", nil)
				return
			}
			if user.PendingContactField != "mail_to" && user.PendingContactField != "email" {
				WriteError(w, r, http.StatusBadRequest, "invalid_token", nil)
				return
			}
		}

		// Issue #2961 (GA6, F-C): Bestaetigung und Adressfelder werden auf dem
		// unter der Nutzersperre FRISCH geladenen Stand angewandt; hat er sich
		// seit der Pruefung oben veraendert, gilt der Link als ueberholt.
		feld := user.PendingContactField
		now := time.Now().UTC()
		bestaetigt, err := s.UpdateUser(req.User, func(u *model.User) error {
			if store.NormalizeEmailAddress(u.PendingContactAddress) != pending || (pending != "" && u.PendingContactField != feld) {
				return errLinkUeberholt
			}
			switch {
			case pending == "":
				if address != "" && address != store.EffectiveContactAddress(u) {
					return errLinkUeberholt
				}
			case feld == "mail_to":
				if pending == store.NormalizeEmailAddress(u.Email) {
					u.MailTo = "" // "mail_to leeren"-Sonderfall (B2 §1/AC-4)
				} else {
					u.MailTo = pending
				}
			default: // "email"
				u.Email = pending
			}
			u.PendingContactAddress, u.PendingContactField = "", ""
			u.EmailVerifiedAt = &now
			return nil
		})
		if errors.Is(err, errLinkUeberholt) {
			WriteError(w, r, http.StatusBadRequest, "token_expired", nil)
			return
		}
		if err != nil {
			WriteError(w, r, http.StatusInternalServerError, "store_error", nil)
			return
		}
		s.DeleteVerificationToken(req.User)
		if hinweisAn != "" {
			notifyAccountChange(bestaetigt, hinweisAn, hinweisArt, i18n.Args{"adresse": pending}, nil)
		}

		w.Write([]byte(`{"status":"ok"}`))
	}
}

// errLinkUeberholt: der Kontostand hat sich seit der Pruefung des
// Bestaetigungslinks veraendert (neuerer Wechsel) — der Link wirkt nicht.
var errLinkUeberholt = errors.New("verification link superseded")

// LogoutHandler meldet GENAU DIESES Geraet ab: der Eintrag der Anmelde-Kennung
// verlaesst die Gaesteliste des Nutzers. Weil das dateibasiert geschieht, wirkt
// der Widerruf auch nach einem Dienst-Neustart (Issue #2129 AC-4); die
// bisherige prozesslokale Sperrliste ist damit abgeloest.
//
// Der Endpunkt ist oeffentlich (kein Auth-Kontext), die Nutzerkennung kommt
// deshalb aus dem geprueften Merkmal selbst — nie aus einem Standardwert.
func LogoutHandler(s *store.Store, secret string) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		cookie, err := r.Cookie("gz_session")
		if err == nil && cookie.Value != "" {
			if userId, sessionId, ok := middleware.SessionFromCookie(cookie.Value, secret); ok {
				if err := s.RemoveSession(userId, sessionId); err != nil {
					log.Printf("logout: allowlist removal failed for %s: %v", userId, err)
				}
			}
		}

		middleware.ClearSessionCookie(w)

		w.Header().Set("Content-Type", "application/json")
		w.Write([]byte(`{"status":"ok"}`))
	}
}

// LogoutAllHandler meldet den Nutzer auf ALLEN Geraeten ab: die Gaesteliste
// wird geleert (Issue #2129 AC-6). Authentifiziert — die Nutzerkennung kommt
// aus dem geprueften Merkmal, nie aus einem Standardwert, sonst waere es ein
// Widerruf auf fremden Konten.
func LogoutAllHandler(s *store.Store) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		userId := middleware.UserIDFromContext(r.Context())
		w.Header().Set("Content-Type", "application/json")
		if userId == "" {
			WriteError(w, r, http.StatusUnauthorized, "unauthorized", nil)
			return
		}

		if err := s.ClearSessions(userId); err != nil {
			log.Printf("logout-all: allowlist clear failed for %s: %v", userId, err)
			WriteError(w, r, http.StatusInternalServerError, "store_error", nil)
			return
		}

		middleware.ClearSessionCookie(w)
		w.Write([]byte(`{"status":"ok"}`))
	}
}

// profileResponse is the public view of a User (no password_hash, no public_key).
// Issue #450 adds the Passkey-summary fields.
type profileResponse struct {
	ID             string `json:"id"`
	Email          string `json:"email,omitempty"`
	DisplayName    string `json:"display_name,omitempty"`
	MailTo         string `json:"mail_to,omitempty"`
	SmsTo          string `json:"sms_to,omitempty"`
	TelegramChatID string `json:"telegram_chat_id,omitempty"`
	Tier           string `json:"tier"`
	SmsAllowed     bool   `json:"sms_allowed"`
	// Issue #1258 S6 (R1) — aus EmailVerifiedAt abgeleitet, NIE der Zeitstempel
	// selbst (AC-20).
	EmailVerified bool `json:"email_verified"`
	// Issue #1071 — offener Level-Änderungs-Antrag. Fehlt im JSON, solange kein
	// Antrag vorliegt (omitempty bzw. nil-Pointer).
	RequestedTier string     `json:"requested_tier,omitempty"`
	RequestedAt   *time.Time `json:"requested_at,omitempty"`
	// Issue #2436 — Betreiber benachrichtigt (nur bei Erfolg gesetzt).
	RequestedNotifiedAt *time.Time `json:"requested_notified_at,omitempty"`
	// Issue #1717 S3 — Premium-SMS (Garmin inReach) in der Oberflaeche. REIN
	// LESEND: die Rueckadresse lernt ausschliesslich der interne Rueckkanal
	// (S1), UpdateProfileHandler nimmt die Felder nicht entgegen (AC-7).
	//
	// Rohwerte, Muster RequestedAt (hier IST der Zeitstempel die Nutzinformation
	// — anders als EmailVerifiedAt, das nie ausgegeben wird): fehlen im JSON,
	// solange das Geraet sich nie gemeldet hat. Pointer, weil omitempty bei
	// time.Time-Werten nicht greift.
	PremiumSmsReplyTo string     `json:"premium_sms_reply_to,omitempty"`
	PremiumSmsReplyAt *time.Time `json:"premium_sms_reply_at,omitempty"`
	// Abgeleiteter Zustand ("none"|"stale"|"fresh"), Muster EmailVerified —
	// die Verfallsfrist bleibt serverseitig, damit die Oberflaeche keine zweite
	// 30-Tage-Konstante braucht. Immer vorhanden.
	PremiumSmsReplyState string `json:"premium_sms_reply_state"`
	// Eigenes Tarif-Gate (nur premium), NICHT von SmsAllowed abgeleitet —
	// Muster SmsAllowed. Immer vorhanden.
	PremiumSmsAllowed bool   `json:"premium_sms_allowed"`
	CreatedAt         string `json:"created_at"`
	HasPasskey        bool   `json:"has_passkey"`
	// Issue #2160 — Konto hat ein Passwort (nie der Hash). Immer vorhanden
	// (Muster HasPasskey): der Löschen-Dialog entscheidet daran, ob er ein
	// Passwortfeld zeigt.
	HasPassword bool                  `json:"has_password"`
	Passkeys    []passkeyProfileEntry `json:"passkeys,omitempty"`
	// Issue #2248 — Abweisung des Passkey-Angebots. Immer vorhanden (Muster
	// HasPasskey): die Oberflaeche entscheidet an diesem Wert und darf nicht
	// zwischen "false" und "Feld fehlt" unterscheiden muessen.
	PasskeyPromptDismissed bool `json:"passkey_prompt_dismissed"`
	// Issue #2521 S2 — Onboarding. Die drei Bools immer (kein "Feld fehlt"),
	// Zeitstempel nur wenn vorhanden. first_briefing_at setzt GET
	// (aus first_briefing.json), nie user.json.
	OnboardingPending   bool   `json:"onboarding_pending"`
	OnboardingDismissed bool   `json:"onboarding_dismissed"`
	ChecklistDismissed  bool   `json:"checklist_dismissed"`
	TestMailSentAt      string `json:"test_mail_sent_at,omitempty"`
	FirstBriefingAt     string `json:"first_briefing_at,omitempty"`
	// Issue #2147 Scheibe B2 — ausstehende (noch nicht bestaetigte) neue
	// Kontaktadresse. Fehlt, solange nichts aussteht; mail_to/email zeigen
	// bis zur Bestaetigung die alten, wirksamen Werte.
	PendingContactAddress string `json:"pending_contact_address,omitempty"`
	// Issue #2406 — SMS-Nummer-Verifikation. SmsVerified ist abgeleitet
	// (bewiesene Nummer == wirksame Nummer) und IMMER vorhanden, kein
	// omitempty: die Oberflaeche entscheidet an diesem Wert und darf "false"
	// nicht von "Feld fehlt" unterscheiden muessen (Muster SmsAllowed).
	SmsVerified  bool   `json:"sms_verified"`
	PendingSmsTo string `json:"pending_sms_to,omitempty"`
	// Issue #2155 S1 (ADR-0078) — abgeleitete Rolle "admin"|"user", NIE aus
	// user.json oder Nutzereingabe: "admin" genau dann, wenn die Kennung in
	// GZ_ADMIN_USER_IDS steht. GET /api/auth/profile setzt sie immer; Antworten
	// ohne Admin-Menge (PUT, SMS-Bestaetigung) lassen sie weg statt zu raten.
	Role string `json:"role,omitempty"`
	// Issue #2482 — Mengengrenzen je Ressource; null = unbegrenzt
	// (Admin/Ausnahme-Konto). Wie Role nur in GET /api/auth/profile gesetzt.
	Quota *profileQuota `json:"quota,omitempty"`
	// Issue #2646 — wirksame Sprache (u.Lang()), immer vorhanden: ohne
	// gespeichertes Feld "de", die user.json wird dabei nur gelesen.
	Language string `json:"language"`
}

// profileRole leitet die Rolle aus der Admin-Menge ab (Issue #2155 S1).
func profileRole(userID string, admins map[string]struct{}) string {
	if _, ok := admins[userID]; ok && userID != "" {
		return "admin"
	}
	return "user"
}

// passkeyProfileEntry exposes a registered Passkey to the client WITHOUT the
// public key — that material is server-side only.
type passkeyProfileEntry struct {
	ID                string `json:"id"`
	Label             string `json:"label,omitempty"`
	AuthenticatorName string `json:"authenticator_name,omitempty"`
	CreatedAt         string `json:"created_at"`
	LastUsedAt        string `json:"last_used_at,omitempty"`
}

func formatTimePtr(t *time.Time) string {
	if t == nil {
		return ""
	}
	return t.Format(time.RFC3339)
}

func toProfileResponse(u *model.User) profileResponse {
	passkeys := make([]passkeyProfileEntry, 0, len(u.PasskeyCredentials))
	for _, pc := range u.PasskeyCredentials {
		entry := passkeyProfileEntry{
			ID:                base64.RawURLEncoding.EncodeToString(pc.ID),
			Label:             pc.Label,
			AuthenticatorName: aaguidToName(pc.Authenticator.AAGUID),
			CreatedAt:         pc.CreatedAt.Format(time.RFC3339),
		}
		if !pc.LastUsedAt.IsZero() {
			entry.LastUsedAt = pc.LastUsedAt.Format(time.RFC3339)
		}
		passkeys = append(passkeys, entry)
	}
	// Default-Fallback nur am Lesezeitpunkt — kein Schreibpfad setzt "free"
	// zurück in die user.json (Read-Modify-Write-Prinzip, Issue #1068).
	// Issue #1074: auch ungültige Werte (Tippfehler, Legacy-Daten) normalisieren.
	// Issue #1555: eine Quelle für alle Leser — model.EffectiveTier().
	tier := model.EffectiveTier(u.Tier)
	return profileResponse{
		ID:                  u.ID,
		Email:               u.Email,
		DisplayName:         u.DisplayName,
		MailTo:              u.MailTo,
		SmsTo:               u.SmsTo,
		TelegramChatID:      u.TelegramChatID,
		Tier:                tier,
		SmsAllowed:          model.SmsAllowed(tier),
		EmailVerified:       u.EmailVerifiedAt != nil,
		RequestedTier:       u.RequestedTier,
		RequestedAt:         u.RequestedAt,
		RequestedNotifiedAt: u.RequestedNotifiedAt,
		// Issue #1717 S3: Rohwerte durchgereicht, Zustand + Tarif-Gate abgeleitet.
		PremiumSmsReplyTo:    u.PremiumSmsReplyTo,
		PremiumSmsReplyAt:    u.PremiumSmsReplyAt,
		PremiumSmsReplyState: model.DerivePremiumSmsReplyState(u.PremiumSmsReplyTo, u.PremiumSmsReplyAt),
		PremiumSmsAllowed:    model.PremiumSmsAllowed(tier),
		CreatedAt:            u.CreatedAt.Format(time.RFC3339),
		HasPasskey:           len(u.PasskeyCredentials) > 0,
		HasPassword:          u.PasswordHash != "",
		Passkeys:             passkeys,
		// Issue #2248: auf diesem Weg erfaehrt die Oberflaeche die Abweisung
		// beim naechsten Laden.
		PasskeyPromptDismissed: u.PasskeyPromptDismissed,
		OnboardingPending:      u.OnboardingPending,
		OnboardingDismissed:    u.OnboardingDismissed,
		ChecklistDismissed:     u.ChecklistDismissed,
		TestMailSentAt:         formatTimePtr(u.TestMailSentAt),
		PendingContactAddress:  u.PendingContactAddress,
		// Issue #2406: dieselbe Frage wie die Sperre in config.py stellt —
		// eine Quelle (smsVerifiziert), damit Anzeige und Wirkung nicht
		// auseinanderlaufen koennen.
		SmsVerified:  smsVerifiziert(u),
		PendingSmsTo: u.PendingSmsTo,
		Language:     u.Lang(),
	}
}

func GetProfileHandler(s *store.Store, admins map[string]struct{}) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		userId := middleware.UserIDFromContext(r.Context())
		user, err := s.LoadUser(userId)
		if err != nil || user == nil {
			WriteError(w, r, http.StatusNotFound, "not_found", nil)
			return
		}

		resp := toProfileResponse(user)
		resp.Role = profileRole(userId, admins)
		resp.FirstBriefingAt = s.LoadFirstBriefingAt(userId)
		// Issue #2482: dieselbe Quelle wie die Pruefung (userQuota). Bei einem
		// Ladefehler fehlt das Feld, statt faelschlich free auszuweisen.
		if q, qerr := userQuota(r.Context(), s, userId); qerr == nil {
			resp.Quota = toProfileQuota(q)
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(resp)
	}
}

// profileUpdateBeforeFreshReload ist eine Test-Naht (Issue #2147 Scheibe B1,
// spiegelt magicLinkBeforeTakeoverReload aus auth_magic.go): im Normalbetrieb
// nil und damit wirkungslos. Tests koennen sie setzen, um unmittelbar VOR dem
// erneuten Laden des eigenen Kontos (innerhalb der Adress-Sperre) eine
// Zwischenzeit-Aenderung einzuspielen.
var profileUpdateBeforeFreshReload func(userID string)

// profileUpdateAfterFirstAddressLock ist eine Test-Naht (Issue #2147 Scheibe
// B1, F008-Fix): im Normalbetrieb nil und damit wirkungslos. Sie feuert
// unmittelbar NACHDEM die erste Adresssperre der Sperrmenge genommen wurde
// und BEVOR eine etwaige zweite genommen wird — genau die Stelle, an der die
// Sortierung von addrs (sort.Strings) die Verklemmungsgefahr bei zwei
// gleichzeitigen Anfragen mit ueberlappender Adressmenge abwendet. Tests
// koennen hier eine Barriere setzen, die beide Anfragen erst gemeinsam
// weiterlaufen laesst.
var profileUpdateAfterFirstAddressLock func(userID string)

func UpdateProfileHandler(s *store.Store, cfg config.Config, mailLimiter *MailFloodLimiter, smsLimiter *MailFloodLimiter) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		userId := middleware.UserIDFromContext(r.Context())
		user, err := s.LoadUser(userId)
		if err != nil || user == nil {
			WriteError(w, r, http.StatusNotFound, "not_found", nil)
			return
		}

		var update struct {
			Email          *string `json:"email"`
			DisplayName    *string `json:"display_name"`
			MailTo         *string `json:"mail_to"`
			SmsTo          *string `json:"sms_to"`
			TelegramChatID *string `json:"telegram_chat_id"`
			// Issue #2248 — Pointer (Muster DisplayName): nur ein mitgeschickter
			// Wert wird uebernommen, ein fehlendes Feld laesst die Abweisung
			// unberuehrt.
			PasskeyPromptDismissed *bool `json:"passkey_prompt_dismissed"`
			// Issue #2521 S2 — Dismiss-Flags (nur diese zwei, nie pending/Zeitstempel).
			OnboardingDismissed *bool `json:"onboarding_dismissed"`
			ChecklistDismissed  *bool `json:"checklist_dismissed"`
			// Issue #2646 — Pointer: nur ein gesendeter Wert wird geprueft/uebernommen.
			Language *string `json:"language"`
		}
		if err := json.NewDecoder(r.Body).Decode(&update); err != nil {
			WriteError(w, r, http.StatusBadRequest, "invalid_request", nil)
			return
		}
		// Issue #2646: Sprachpruefung VOR jedem Schreibzugriff (strikt).
		if update.Language != nil && !model.IsValidLanguage(*update.Language) {
			writeInvalidLanguage(w, r)
			return
		}
		noOtherField := update.Email == nil && update.DisplayName == nil && update.MailTo == nil &&
			update.SmsTo == nil && update.TelegramChatID == nil && update.PasskeyPromptDismissed == nil
		// Nur language: Merge-Setter, kein Adress-/Nummernpfad (keine Mail, kein SMS-Code).
		if update.Language != nil && noOtherField && update.OnboardingDismissed == nil && update.ChecklistDismissed == nil {
			updateLanguageOnly(w, r, s, cfg, userId, *update.Language)
			return
		}

		if update.OnboardingDismissed != nil || update.ChecklistDismissed != nil {
			if noOtherField && update.Language == nil {
				// Nur Dismiss-Flags: Merge-Setter statt SaveUser (Fremdfelder bleiben).
				if err := s.SetUserOnboardingFlags(userId, update.OnboardingDismissed, update.ChecklistDismissed); err != nil {
					WriteError(w, r, http.StatusInternalServerError, "store_error", nil)
					return
				}
				if fresh, err := s.LoadUser(userId); err == nil && fresh != nil {
					user = fresh
				}
				w.Header().Set("Content-Type", "application/json")
				json.NewEncoder(w).Encode(toProfileResponse(user))
				return
			}
		}
		// Gemischter PUT: Flags am geladenen Objekt, SaveUser unten. Wird nach
		// jedem frischen Laden (TOCTOU-Absicherung) erneut angewendet.
		applyDismissFlags := func() {
			if update.OnboardingDismissed != nil {
				user.OnboardingDismissed = *update.OnboardingDismissed
			}
			if update.ChecklistDismissed != nil {
				user.ChecklistDismissed = *update.ChecklistDismissed
			}
		}
		applyDismissFlags()

		// Display-Name-Format-Pruefung VOR jedem Schreibzugriff — bei einem
		// ungueltigen Wert darf noch nichts (auch keine Adress-Sperre) berührt
		// worden sein.
		var newDisplayName string
		if update.DisplayName != nil {
			newDisplayName = strings.TrimSpace(*update.DisplayName)
			if newDisplayName != "" && (utf8.RuneCountInString(newDisplayName) > 50 || hasControlChars(newDisplayName)) {
				WriteError(w, r, http.StatusBadRequest, "invalid_display_name", nil)
				return
			}
		}

		// Issue #2406: E.164-Formatpruefung VOR jedem Schreibzugriff (wie die
		// Display-Name-Pruefung darueber) — bei einem ungueltigen Wert bleibt
		// user.json byteidentisch, auch fuer gleichzeitig gesendete harmlose
		// Felder. Der Leerstring bleibt erlaubt: er heisst "Nummer entfernen".
		var newSmsTo string
		if update.SmsTo != nil {
			newSmsTo = strings.TrimSpace(*update.SmsTo)
			if newSmsTo != "" && !store.IsValidE164(newSmsTo) {
				WriteError(w, r, http.StatusBadRequest, "invalid_sms_number", nil)
				return
			}
		}

		// Issue #2147 Scheibe B1: ZWEI getrennte Praedikate.
		// - "Feld geaendert": Feld gesendet UND normalisierter neuer Wert !=
		//   normalisierter Bestandswert — leer zaehlt als Wert. Bestimmt die
		//   Sperrmenge; OB und WIE die Aenderung wirkt, entscheidet seit B2 die
		//   wirksame Kontaktadresse (siehe unten, "Adressaenderung wirkt").
		// - "geaendert UND belegbar" (Sperr-/Belegt-Praedikat): zusaetzlich neuer
		//   Wert nicht leer — Leeren kann nie 409 ausloesen (Spec §3).
		emailFieldChanged := update.Email != nil &&
			store.NormalizeEmailAddress(*update.Email) != store.NormalizeEmailAddress(user.Email)
		mailToFieldChanged := update.MailTo != nil &&
			store.NormalizeEmailAddress(*update.MailTo) != store.NormalizeEmailAddress(user.MailTo)
		emailChanged := emailFieldChanged && store.NormalizeEmailAddress(*update.Email) != ""
		mailToChanged := mailToFieldChanged && store.NormalizeEmailAddress(*update.MailTo) != ""

		if emailFieldChanged || mailToFieldChanged {
			// Die alte Adresse eines geleerten Felds gehoert mit in die
			// Sperrmenge — sie wird gerade frei.
			addrSet := map[string]struct{}{}
			if emailFieldChanged {
				if o := store.NormalizeEmailAddress(user.Email); o != "" {
					addrSet[o] = struct{}{}
				}
				if n := store.NormalizeEmailAddress(*update.Email); n != "" {
					addrSet[n] = struct{}{}
				}
			}
			if mailToFieldChanged {
				if o := store.NormalizeEmailAddress(user.MailTo); o != "" {
					addrSet[o] = struct{}{}
				}
				if n := store.NormalizeEmailAddress(*update.MailTo); n != "" {
					addrSet[n] = struct{}{}
				}
			}
			addrs := make([]string, 0, len(addrSet))
			for a := range addrSet {
				addrs = append(addrs, a)
			}
			sort.Strings(addrs)
			unlocks := make([]func(), len(addrs))
			for i, a := range addrs {
				unlocks[i] = store.LockEmailAddress(a)
				if i == 0 && profileUpdateAfterFirstAddressLock != nil {
					profileUpdateAfterFirstAddressLock(userId)
				}
			}
			defer func() {
				for i := len(unlocks) - 1; i >= 0; i-- {
					unlocks[i]()
				}
			}()

			// Read-Modify-Write: das eigene Konto FRISCH laden (Spec §3,
			// dieselbe TOCTOU-Absicherung wie F003 fuer den Magic-Link-Pfad).
			if profileUpdateBeforeFreshReload != nil {
				profileUpdateBeforeFreshReload(userId)
			}
			fresh, ferr := s.LoadUser(userId)
			if ferr != nil || fresh == nil {
				WriteError(w, r, http.StatusInternalServerError, "internal_error", nil)
				return
			}
			user = fresh
			applyDismissFlags()

			if emailChanged {
				taken, terr := s.IsAddressTakenByOtherAccount(*update.Email, userId)
				if terr != nil {
					log.Printf("profile update: address uniqueness check failed: %v", terr)
					WriteError(w, r, http.StatusInternalServerError, "internal_error", nil)
					return
				}
				if taken {
					WriteError(w, r, http.StatusConflict, "email_taken", nil)
					return
				}
			}
			if mailToChanged {
				taken, terr := s.IsAddressTakenByOtherAccount(*update.MailTo, userId)
				if terr != nil {
					log.Printf("profile update: address uniqueness check failed: %v", terr)
					WriteError(w, r, http.StatusInternalServerError, "internal_error", nil)
					return
				}
				if taken {
					WriteError(w, r, http.StatusConflict, "email_taken", nil)
					return
				}
			}
		}

		if update.DisplayName != nil {
			user.DisplayName = newDisplayName // "" => Fallback auf Login-Name
		}

		// Adressaenderung wirkt — Issue #2147 Scheibe B2 (ersetzt den
		// #1219-Reset): ein bestaetigtes Konto wird nie auf eine ungepruefte
		// Adresse umgebogen, aber auch nicht mehr ausgesperrt. Massgeblich ist
		// die wirksame Kontaktadresse (mail_to, ersatzweise email):
		// 1. sie aendert sich nicht (inaktives Feld, "mail_to leeren" bei
		//    gleichem email) -> sofort schreiben, kein Reset, keine Mail;
		// 2. Konto unbestaetigt -> sofort schreiben + Bestaetigungsmail;
		// 3. Konto bestaetigt, neue wirksame Adresse -> email/mail_to bleiben
		//    auf den alten Werten, die Aenderung wartet als Pending-Feld auf
		//    den Bestaetigungslink (VerifyEmailHandler).
		// Issue #2961 (F-C): Adressstand, auf dem die Entscheidung unten beruht
		// (Vorbedingung des Schreibens).
		adressStand := model.User{Email: user.Email, MailTo: user.MailTo,
			PendingContactAddress: user.PendingContactAddress, PendingContactField: user.PendingContactField}
		sendVerification := false
		// Issue #2961 (F-F): Art der Hinweis-Mail, wenn hier ein Wechsel
		// angefordert wird (leer: keiner).
		angefordertArt := ""
		// Issue #2404: die Adresse, an die die Bestaetigungsmail ginge — in
		// beiden Zweigen, die sendVerification setzen, ist das die neue
		// wirksame Adresse (Pending-Zweig schreibt sie nach
		// PendingContactAddress, der unbestaetigte Zweig direkt nach
		// email/mail_to). Schluessel des Adress-Buckets.
		verificationAddress := ""
		if emailFieldChanged || mailToFieldChanged {
			newEmail := user.Email
			if update.Email != nil {
				newEmail = store.NormalizeEmailAddress(*update.Email)
			}
			newMailTo := user.MailTo
			if update.MailTo != nil {
				newMailTo = store.NormalizeEmailAddress(*update.MailTo)
			}
			oldEffective := store.EffectiveContactAddress(user)
			newEffective := store.EffectiveContactAddress(&model.User{Email: newEmail, MailTo: newMailTo})
			verificationAddress = newEffective
			// Issue #2961 (GA9, ADR-0115): eine neue Login-Kennung eines
			// bestaetigten Kontos wird erst mit dem Bestaetigungslink an die
			// neue Adresse wirksam — auch wenn mail_to gleich bleibt.
			emailNeedsProof := user.EmailVerifiedAt != nil && emailChanged

			switch {
			case newEffective == oldEffective && !emailNeedsProof:
				user.Email, user.MailTo = newEmail, newMailTo
			case user.EmailVerifiedAt == nil || newEffective == "":
				// Unbestaetigt: wie bisher direkt. Beide Felder leer: es gibt
				// keine Adresse zu beweisen — direkt, Bestaetigungsstand bleibt.
				user.Email, user.MailTo = newEmail, newMailTo
				user.PendingContactAddress, user.PendingContactField = "", ""
				sendVerification = user.EmailVerifiedAt == nil
			case mailToFieldChanged && newEffective != oldEffective:
				user.PendingContactField = "mail_to"
				angefordertArt = hinweisAdresseAngefordert
				user.PendingContactAddress = newEffective
				// Ein gleichzeitig GELEERTES email wird sofort geschrieben,
				// solange es das inaktive Feld ist. Eine neue Kennung braucht
				// einen eigenen Nachweis (GA9) und wird hier nicht uebernommen
				// — es gibt nur eine ausstehende Aenderung je Konto.
				if emailFieldChanged {
					if !emailChanged && store.NormalizeEmailAddress(user.MailTo) != "" {
						user.Email = newEmail
					} else {
						log.Printf("profile update: email change for %s not applied while mail_to change is pending", userId)
					}
				}
				sendVerification = true
			default:
				// Neue Login-Kennung (GA9): die Zustelladresse bleibt wirksam
				// (ein mitgeschicktes mail_to aendert sie hier nicht), die neue
				// Kennung wartet auf den Link an genau diese Adresse.
				user.MailTo = newMailTo
				user.PendingContactField = "email"
				angefordertArt = hinweisKennungAngefordert
				user.PendingContactAddress = newEmail
				verificationAddress = newEmail
				sendVerification = true
			}
		} else {
			if update.Email != nil {
				user.Email = store.NormalizeEmailAddress(*update.Email)
			}
			if update.MailTo != nil {
				user.MailTo = store.NormalizeEmailAddress(*update.MailTo)
			}
		}
		// Issue #2406 — SMS-Nummernwechsel (Spec §2). Das Aenderungs-Praedikat
		// vergleicht gegen BEIDE Felder: `account/+page.svelte` schickt
		// `sms_to` bei JEDEM Speichern mit, auch bei einer reinen
		// display_name-Aenderung. Ein blosses `update.SmsTo != nil` loeste
		// einen bezahlten SMS-Versand pro Klick auf "Speichern" aus (AC-5);
		// der Vergleich gegen PendingSmsTo macht zusaetzlich das erneute
		// Absenden eines bereits ausstehenden Werts zum No-op.
		smsCodeTarget := ""
		deleteSmsVerification := false
		// Der No-op-Vergleich gegen PendingSmsTo gilt NUR fuer eine echte
		// Nummer: beim Leeren ("Nummer entfernen") ist PendingSmsTo haeufig
		// selbst leer — eine unbedingte Gleichheitspruefung wuerde genau die
		// Aufraeum-Aenderung aus AC-9 verschlucken.
		smsGeaendert := update.SmsTo != nil && newSmsTo != user.SmsTo &&
			(newSmsTo == "" || newSmsTo != user.PendingSmsTo)
		if smsGeaendert {
			switch {
			case newSmsTo == "":
				// AC-9: vollstaendig aufraeumen — keine ueberlebende
				// Bestaetigung, kein ueberlebender Code.
				user.SmsTo, user.PendingSmsTo = "", ""
				user.SmsVerifiedNumber, user.SmsVerifiedAt = "", nil
				deleteSmsVerification = true
			case !smsVerifiziert(user):
				// Keine wirksame bestaetigte Nummer (Erst-Eintrag oder
				// Bestandskonto): direkt schreiben. Fuer den Versand bleibt
				// sie bis zur Bestaetigung gesperrt — das entscheidet die
				// Wirkstelle in config.py, nicht dieser Schreibweg.
				user.SmsTo = newSmsTo
				user.PendingSmsTo = ""
				smsCodeTarget = newSmsTo
			default:
				// Bestaetigte Nummer bleibt wirksam, die neue wartet.
				user.PendingSmsTo = newSmsTo
				smsCodeTarget = newSmsTo
			}
		}
		// Tier-Gate VOR jedem Code-Versand: ein Free-Konto darf die Nummer
		// eintragen, loest aber keine kostenpflichtige SMS aus (AC-7). Der Weg
		// zurueck nach einem Tarif-Upgrade ist der Resend-Knopf, nicht ein
		// erneutes Speichern desselben Werts (das waere ein No-op).
		sendSmsCode := smsCodeTarget != "" && model.SmsAllowed(model.EffectiveTier(user.Tier))
		// Issue #2141: die Telegram-Chat-ID ist eine Identitätszuordnung, keine
		// Einstellung — gesetzt wird sie ausschließlich über den
		// localhost-gesperrten Einmal-Token-Flow (PostTelegramConnectHandler).
		// Über diesen generischen Profil-Decoder kommt nur der Leerstring durch,
		// damit "Telegram trennen" im Konto-Bereich weiter funktioniert. Ein
		// nicht-leerer Wert fließt nirgends ein; die Antwort (toProfileResponse)
		// zeigt den unveränderten gespeicherten Wert, der Aufrufer sieht die
		// Nicht-Übernahme also unmittelbar. Muster wie premium_sms_reply_to.
		if update.TelegramChatID != nil && *update.TelegramChatID == "" {
			user.TelegramChatID = ""
		}
		// Issue #2248: Read-Modify-Write — das geladene Objekt wird geaendert,
		// nicht ersetzt (BUG-DATALOSS-GR221).
		if update.PasskeyPromptDismissed != nil {
			user.PasskeyPromptDismissed = *update.PasskeyPromptDismissed
		}
		// Issue #2646: typisiertes Feld, ueberlebt SaveUser (gemischter PUT).
		if update.Language != nil {
			user.Language = *update.Language
		}

		// Issue #2404: die Mengenbremse greift genau dort, wo eine
		// Bestaetigungsmail entstuende — Profil-Updates ohne wirksame
		// Adressaenderung verbrauchen kein Kontingent (AC-5). Die Pruefung
		// steht VOR SaveUser: bei Ablehnung bleibt kein Teil-Zustand zurueck,
		// auch nicht fuer harmlose Felder im selben Request (AC-6). In
		// dispatchVerificationMail waere sie strukturell zu spaet.
		// verificationAddress != "": ohne Adresse verschickt
		// dispatchVerificationMail nichts (beide Felder geleert bei einem
		// unbestaetigten Konto) — dann darf auch kein Kontingent fallen. Sonst
		// teilten sich alle Nutzer den Bucket des Leerstrings und der elfte,
		// voellig unbeteiligte bekaeme 429.
		if sendVerification && verificationAddress != "" && !mailLimiter.Allow(userId, verificationAddress) {
			w.Header().Set("Retry-After", mailLimiter.RetryAfterHeader())
			WriteError(w, r, http.StatusTooManyRequests, "rate_limit_exceeded", nil)
			return
		}

		// Issue #2406: eigenstaendige Mengenbremse (3/h je Nutzer UND je
		// Zielnummer) — ein SMS-Angriff soll nicht das Mail-Kontingent
		// verbrauchen und umgekehrt. Wie oben VOR SaveUser: bei Ablehnung
		// bleibt kein Teilzustand zurueck (AC-6).
		if sendSmsCode && !smsLimiter.Allow(userId, smsCodeTarget) {
			w.Header().Set("Retry-After", smsLimiter.RetryAfterHeader())
			WriteError(w, r, http.StatusTooManyRequests, "rate_limit_exceeded", nil)
			return
		}

		// Issue #2961 (F-C): nur die Felder, die dieser PUT aendert, werden auf
		// den unter der Nutzersperre FRISCH geladenen Stand geschrieben — ein
		// veralteter Stand dreht Adresse, Kennung oder ausstehende Aenderung
		// nie zurueck. Hat sich der Adressstand seit dem Laden veraendert
		// (z. B. gleichzeitig eingeloester Bestaetigungslink), wird nichts
		// geschrieben (412).
		adressAenderung := emailFieldChanged || mailToFieldChanged
		gespeichert, err := s.UpdateUser(userId, func(u *model.User) error {
			if adressAenderung {
				if u.Email != adressStand.Email || u.MailTo != adressStand.MailTo ||
					u.PendingContactAddress != adressStand.PendingContactAddress ||
					u.PendingContactField != adressStand.PendingContactField {
					return errProfilVeraltet
				}
				u.Email, u.MailTo = user.Email, user.MailTo
				u.PendingContactAddress, u.PendingContactField = user.PendingContactAddress, user.PendingContactField
			}
			uebernehmeProfilFelder(u, user, profilFelderGesendet{
				displayName: update.DisplayName != nil, sms: smsGeaendert,
				telegram:      update.TelegramChatID != nil && *update.TelegramChatID == "",
				passkeyPrompt: update.PasskeyPromptDismissed != nil, language: update.Language != nil,
				onboarding: update.OnboardingDismissed != nil, checklist: update.ChecklistDismissed != nil,
			})
			return nil
		})
		if errors.Is(err, errProfilVeraltet) {
			WriteError(w, r, http.StatusPreconditionFailed, "precondition_failed", nil)
			return
		}
		if err != nil {
			WriteError(w, r, http.StatusInternalServerError, "store_error", nil)
			return
		}
		user = gespeichert
		if angefordertArt != "" {
			// Hinweis an die bisherige bestaetigte Adresse schon beim Anstossen.
			notifyAccountChange(user, confirmedNoticeAddress(user), angefordertArt,
				i18n.Args{"adresse": user.PendingContactAddress}, nil)
		}

		if deleteSmsVerification {
			if err := s.DeleteSmsVerification(userId); err != nil {
				log.Printf("sms verification: cleanup after removal failed for %s: %v", userId, err)
			}
		}
		if sendVerification {
			dispatchVerificationMail(s, cfg, userId, user)
		}
		if sendSmsCode {
			dispatchSmsVerificationCode(s, cfg, userId, smsCodeTarget)
		}
		if user.Language != "" {
			middleware.SetLangCookie(w, r, i18n.Parse(user.Language), cfg.PublicHost)
		}

		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(toProfileResponse(user))
	}
}

// errProfilVeraltet: der Adressstand hat sich zwischen Laden und Schreiben
// des Profil-PUT veraendert.
var errProfilVeraltet = errors.New("profile address state changed concurrently")

// profilFelderGesendet: welche Nicht-Adress-Felder ein Profil-PUT aendert.
type profilFelderGesendet struct {
	displayName, sms, telegram, passkeyPrompt, language, onboarding, checklist bool
}

// uebernehmeProfilFelder kopiert genau die gesendeten Felder von neu nach u
// (Issue #2961 F-C: Delta statt Ganzobjekt).
func uebernehmeProfilFelder(u, neu *model.User, g profilFelderGesendet) {
	if g.displayName {
		u.DisplayName = neu.DisplayName
	}
	if g.sms {
		u.SmsTo, u.PendingSmsTo = neu.SmsTo, neu.PendingSmsTo
		u.SmsVerifiedNumber, u.SmsVerifiedAt = neu.SmsVerifiedNumber, neu.SmsVerifiedAt
	}
	if g.telegram {
		u.TelegramChatID = ""
	}
	if g.passkeyPrompt {
		u.PasskeyPromptDismissed = neu.PasskeyPromptDismissed
	}
	if g.language {
		u.Language = neu.Language
	}
	if g.onboarding {
		u.OnboardingDismissed = neu.OnboardingDismissed
	}
	if g.checklist {
		u.ChecklistDismissed = neu.ChecklistDismissed
	}
}

// writeInvalidLanguage: 400 mit code invalid_language im Fehlerobjekt {code, message} (Issue #2646, #2676).
func writeInvalidLanguage(w http.ResponseWriter, r *http.Request) {
	WriteError(w, r, http.StatusBadRequest, "invalid_language", nil)
}

// updateLanguageOnly: Profil-PUT mit NUR language (Issue #2646) — Merge statt
// SaveUser, danach frisch laden und Cookie setzen.
func updateLanguageOnly(w http.ResponseWriter, r *http.Request, s *store.Store, cfg config.Config, userId, lang string) {
	if err := s.SetUserLanguage(userId, lang); err != nil {
		WriteError(w, r, http.StatusInternalServerError, "store_error", nil)
		return
	}
	user, err := s.LoadUser(userId)
	if err != nil || user == nil {
		WriteError(w, r, http.StatusInternalServerError, "store_error", nil)
		return
	}
	middleware.SetLangCookie(w, r, i18n.Parse(user.Lang()), cfg.PublicHost)
	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(toProfileResponse(user))
}

// sendVerificationMailFn ist ein Test-Seam (Issue #1219 F001, PO-Wunsch):
// package-private Funktionsvariable statt eines direkten
// mail.SendVerificationMail-Aufrufs, damit Tests den Resend-Sonderpfad-
// Aufruf (Empfänger, Anzahl) beobachten können, ohne einen echten SMTP-Dial
// zu benötigen. Produktionsverhalten unverändert — Default ist
// mail.SendVerificationMail selbst.
var sendVerificationMailFn = mail.SendVerificationMail

// issueVerificationToken erzeugt einen 24h-Verifikations-Token für userId,
// persistiert seinen bcrypt-Hash und gibt den Klartext zurück (Issue #2304).
// Herausgelöst aus dispatchVerificationMail, damit der staging-only Testweg
// denselben Mechanismus benutzt, statt einen zweiten Token-Pfad zu bauen —
// der Klartext ist nur hier und in der Bestätigungsmail zu sehen.
//
// Issue #2147 Scheibe B2: das Token wird an address gebunden (die zu
// beweisende Adresse, normalisiert gespeichert) — VerifyEmailHandler
// bestaetigt nur genau diese Adresse.
func issueVerificationToken(s *store.Store, userId, address string) (string, error) {
	tokenBytes := make([]byte, 32)
	if _, err := rand.Read(tokenBytes); err != nil {
		return "", fmt.Errorf("token generation failed: %w", err)
	}
	token := hex.EncodeToString(tokenBytes)

	hash, err := bcrypt.GenerateFromPassword([]byte(token), bcrypt.DefaultCost)
	if err != nil {
		return "", fmt.Errorf("token hash failed: %w", err)
	}

	if err := s.SaveVerificationToken(userId, model.EmailVerificationToken{
		TokenHash: string(hash),
		ExpiresAt: time.Now().Add(24 * time.Hour),
		Address:   store.NormalizeEmailAddress(address),
	}); err != nil {
		return "", fmt.Errorf("SaveVerificationToken failed: %w", err)
	}
	return token, nil
}

// selfHealEmailVerification setzt `EmailVerifiedAt`, wenn provenAddress — die
// von einem Anmeldeweg NACHGEWIESENE Adresse (Magic-Link: Empfang des Codes im
// Postfach; Google: `email_verified`) — der effektiven Kontaktadresse des
// Kontos entspricht (mail_to, Rückfall email; dieselbe Vorrangregel wie
// dispatchVerificationMail). Issue #2304, AC-4..AC-6.
//
// Der Adressvergleich steht bewusst HIER und nicht in den Aufrufern: nur so
// ist er an einer Stelle prüfbar und mutierbar. Weicht die Adresse ab, bleibt
// das Feld unangetastet — die Anmeldung selbst hängt nicht daran (S1 sperrt
// nichts). Ein bereits gesetzter Zeitstempel wird nie neu gestempelt.
func selfHealEmailVerification(s *store.Store, userId, provenAddress string) {
	proven := strings.ToLower(strings.TrimSpace(provenAddress))
	if proven == "" {
		return
	}
	if u, err := s.LoadUser(userId); err != nil || u == nil {
		return
	}
	// Issue #2961 (GA6): frisch geladen unter der Nutzersperre (UpdateUser).
	_, err := s.UpdateUser(userId, func(user *model.User) error {
		if user.EmailVerifiedAt != nil {
			return errNichtsZuTun
		}
		contact := user.MailTo
		if contact == "" {
			contact = user.Email
		}
		if !strings.EqualFold(strings.TrimSpace(contact), proven) {
			return errNichtsZuTun
		}
		now := time.Now().UTC()
		user.EmailVerifiedAt = &now
		return nil
	})
	if err != nil && !errors.Is(err, errNichtsZuTun) {
		log.Printf("email verification self-heal: SaveUser failed for %s: %v", userId, err)
	}
}

// errNichtsZuTun bricht ein UpdateUser ohne Schreiben ab (kein Fehlerfall).
var errNichtsZuTun = errors.New("nothing to do")

// ResendVerificationHandler verschickt die Bestätigungsmail erneut (Issue
// #2304, AC-7/AC-8). Nutzlast ist die Kennung, nicht die Adresse — analog
// ForgotPasswordHandler, damit sich keine Adresse einem Konto zuordnen lässt.
//
// Die Antwort ist IMMER `200 {"status":"ok"}`: ob das Konto existiert, bereits
// bestätigt ist oder keine Kontaktadresse hält, darf von außen nicht
// unterscheidbar sein.
func ResendVerificationHandler(s *store.Store, cfg config.Config, mailLimiter *MailFloodLimiter) http.HandlerFunc {
	const ok = `{"status":"ok"}`
	return func(w http.ResponseWriter, r *http.Request) {
		var req struct {
			Username string `json:"username"`
		}
		w.Header().Set("Content-Type", "application/json")
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil || req.Username == "" {
			w.Write([]byte(ok))
			return
		}
		var user *model.User
		if isLoginEmail(req.Username) {
			// Issue #2194: E-Mail-Pfad; nur ein eindeutig gefundenes Konto
			// bekommt Token und Mail (Link ?user=<ID>), sonst neutral.
			user = resolveLoginEmail(s, req.Username, "email verification resend")
			if user == nil {
				w.Write([]byte(ok))
				return
			}
			req.Username = user.ID
		} else {
			if !store.ValidUserID(req.Username) {
				log.Printf("email verification resend: rejected path-unsafe user id %q", req.Username)
				w.Write([]byte(ok))
				return
			}
			user, _ = s.LoadUser(req.Username)
		}
		// Issue #2147 Scheibe B2 (AC-11): auch ein bestaetigtes Konto mit
		// ausstehender Aenderung bekommt den Link erneut — an die ausstehende
		// Adresse (dispatchVerificationMail waehlt sie).
		if user != nil && (user.EmailVerifiedAt == nil || user.PendingContactAddress != "") {
			// Issue #2404: ausschliesslich der Adress-Bucket. req.Username
			// kommt aus dem Rumpf und ist faelschbar — ein User-Bucket-Verbrauch
			// liesse einen Fremden das Profil-Kontingent des Opfers leerlaufen
			// (AC-8). Zieladresse identisch zur Wahl in
			// dispatchVerificationMail, hier bewusst dupliziert statt
			// herausgeloest, um dessen Signatur unberuehrt zu lassen.
			ziel := user.MailTo
			if ziel == "" {
				ziel = user.Email
			}
			if user.PendingContactAddress != "" {
				ziel = user.PendingContactAddress
			}
			// Normalisiert, weil der Profil-Pfad auf der normalisierten
			// Adresse keyt — sonst teilen beide Endpunkte den Bucket nur
			// scheinbar. Leer heisst: keine Mail, also auch kein
			// Bucket-Verbrauch (sonst teilten sich alle Konten den Bucket des
			// Leerstrings).
			zielNorm := store.NormalizeEmailAddress(ziel)
			if zielNorm != "" && mailLimiter.AllowAddressOnly(zielNorm) {
				dispatchVerificationMail(s, cfg, req.Username, user)
			}
		}
		w.Write([]byte(ok))
	}
}

// dispatchVerificationMail erzeugt einen 24h-Verifikations-Token für userId
// und verschickt eine Bestätigungsmail an die neue Empfänger-Adresse (Issue
// #1219 Scheibe 2a-i) — Muster identisch zu ForgotPasswordHandler
// (Token-Erzeugung, Goroutine mit 20s-Timeout, Test-User→Gmail-Weiche). Die
// effektive Adresse ist mail_to, Rückfall email; ist beides leer, passiert
// nichts (kein Token, keine Mail). Steht eine Adressaenderung aus (Issue
// #2147 Scheibe B2), geht die Mail an die AUSSTEHENDE Adresse.
func dispatchVerificationMail(s *store.Store, cfg config.Config, userId string, user *model.User) {
	recipient := user.MailTo
	if recipient == "" {
		recipient = user.Email
	}
	if user.PendingContactAddress != "" {
		recipient = user.PendingContactAddress
	}
	if recipient == "" {
		log.Printf("email verification: no address for user %s — no token generated", userId)
		return
	}

	token, err := issueVerificationToken(s, userId, recipient)
	if err != nil {
		log.Printf("email verification: token issuance failed for %s: %v", userId, err)
		return
	}

	msg := mail.BuildVerificationMail(i18n.Parse(user.Language), cfg.PublicHost, userId, token)

	// Select SMTP config synchronously (identisches Muster zu
	// ForgotPasswordHandler): Test-User (IsTestUser ueber das geladene Profil,
	// Issue #2152) → Gmail-Config; echte User → Resend-Sonderpfad
	// SendVerificationMail (NICHT SendWithFallback/Send — die Allowlist-Prüfung
	// darf hier nicht greifen, die Adresse ist per Definition unverifiziert).
	// Nur der eigentliche Sendevorgang läuft in der Goroutine mit 20s-Timeout,
	// der Endpoint blockiert nicht.
	isTestUser := mail.IsTestUser(user)
	if isTestUser && cfg.GoogleSMTPHost == "" {
		log.Printf("email verification: Google SMTP not configured, mail not sent for test user %s", userId)
		return
	}
	if !isTestUser && cfg.SMTPHost == "" {
		log.Printf("email verification: SMTP not configured, mail not sent for user %s", userId)
		return
	}

	go func(to string, msg mail.Mail, username string) {
		done := make(chan error, 1)
		if isTestUser {
			mailCfg := mail.MailConfig{
				Host: cfg.GoogleSMTPHost, Port: cfg.GoogleSMTPPort,
				User: cfg.GoogleSMTPUser, Pass: cfg.GoogleSMTPPass,
				From: cfg.GoogleSMTPUser,
			}
			fallbackCfg := mail.MailConfig{
				Host: cfg.FallbackSMTPHost, Port: 587,
				User: cfg.FallbackSMTPUser, Pass: cfg.FallbackSMTPPass,
			}
			go func() { done <- mail.SendWithFallback(mailCfg, fallbackCfg, to, msg) }()
		} else {
			mailCfg := mail.MailConfig{
				Host: cfg.SMTPHost, Port: cfg.SMTPPort,
				User: cfg.SMTPUser, Pass: cfg.SMTPPass,
				From: cfg.SMTPFrom,
			}
			go func() { done <- sendVerificationMailFn(mailCfg, to, msg) }()
		}
		select {
		case err := <-done:
			if err != nil {
				log.Printf("email verification: mail send failed for %s: %v", username, err)
			}
		case <-time.After(20 * time.Second):
			log.Printf("email verification: mail send timeout (20s) for %s", username)
		}
	}(recipient, msg, userId)
}

// hasControlChars reports whether s contains any Unicode control character
// (incl. newlines/tabs) — disallowed in a display name (Issue #642).
func hasControlChars(s string) bool {
	for _, r := range s {
		if unicode.IsControl(r) {
			return true
		}
	}
	return false
}

func ChangePasswordHandler(s *store.Store, bcryptCost int, secret, publicHost string) http.HandlerFunc {
	// Issue #2961: hoechstens 5 Fehlversuche des alten Passworts je Nutzer und
	// 15 Minuten (gezaehlt vor dem Vergleich).
	guard := newAttemptGuard(5, 15*time.Minute, 15*time.Minute)
	return func(w http.ResponseWriter, r *http.Request) {
		userId := middleware.UserIDFromContext(r.Context())
		w.Header().Set("Content-Type", "application/json")

		var req struct {
			OldPassword string `json:"old_password"`
			NewPassword string `json:"new_password"`
		}
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			WriteError(w, r, http.StatusBadRequest, "invalid_request", nil)
			return
		}

		if len(req.NewPassword) < 8 {
			WriteError(w, r, http.StatusBadRequest, "validation_failed", nil)
			return
		}

		user, err := s.LoadUser(userId)
		if err != nil || user == nil {
			WriteError(w, r, http.StatusInternalServerError, "internal_error", nil)
			return
		}

		if !guard.Reserve(userId) {
			w.Header().Set("Retry-After", "900")
			WriteError(w, r, http.StatusTooManyRequests, "rate_limit_exceeded", nil)
			return
		}
		if err := bcrypt.CompareHashAndPassword([]byte(user.PasswordHash), []byte(req.OldPassword)); err != nil {
			WriteError(w, r, http.StatusForbidden, "wrong_password", nil)
			return
		}
		guard.Success(userId)

		newHash, err := bcrypt.GenerateFromPassword([]byte(req.NewPassword), bcryptCost)
		if err != nil {
			WriteError(w, r, http.StatusInternalServerError, "internal_error", nil)
			return
		}

		geaendert, err := s.UpdateUser(userId, func(u *model.User) error {
			u.PasswordHash = string(newHash)
			return nil
		})
		if err != nil {
			WriteError(w, r, http.StatusInternalServerError, "internal_error", nil)
			return
		}
		// Issue #2961 (ADR-0115): Hinweis an die bestaetigte Adresse.
		notifyAccountChange(geaendert, confirmedNoticeAddress(geaendert), hinweisPasswort, nil, nil)

		// Issue #2129 AC-8: Der Passwortwechsel meldet auf allen ANDEREN
		// Geraeten ab. Bislang hatte er ueberhaupt keine Session-Wirkung — es
		// gab damit keinen wirksamen Notweg, ein verlorenes Geraet
		// auszusperren.
		//
		// Das Geraet, an dem gewechselt wird, bekommt sofort einen frischen
		// Nachweis: Liste leeren, neue Anmelde-Kennung eintragen, neues Cookie
		// in dieser Antwort. Sonst saehe der Nutzer unmittelbar nach dem
		// Wechsel eine Seite, deren Datenabrufe alle 401 geben.
		//
		// Bewusst NUR hier: Passwort-Zuruecksetzen, Kontoloeschung und "auf
		// allen Geraeten abmelden" stellen KEIN neues Merkmal aus. Wer
		// zuruecksetzt, weil das Passwort abgegriffen wurde, soll ausgesperrt
		// bleiben.
		if err := s.ClearSessions(userId); err != nil {
			log.Printf("password change: allowlist clear failed for %s: %v", userId, err)
			WriteError(w, r, http.StatusInternalServerError, "internal_error", nil)
			return
		}
		// Issue #2271: bewusst OHNE Bestaetigungs-Gate. Wer gerade seine
		// Adresse geaendert hat, steht auf EmailVerifiedAt == nil — er muss
		// sein Passwort weiter aendern koennen, ohne dabei ausgesperrt zu
		// werden. Das ist die einzige Stelle, die die Ausnahme nutzen darf.
		if !issueSessionWithoutVerificationGate(w, r, s, userId, secret, publicHost) {
			return
		}

		json.NewEncoder(w).Encode(map[string]string{"status": "ok"})
	}
}

// RequestTierChangeHandler nimmt einen Level-Änderungs-Antrag entgegen (Issue
// #1071). Der Antrag wird per Read-Modify-Write in der user.json vermerkt
// (requested_tier/requested_at) und löst asynchron eine Benachrichtigungsmail
// an den PO aus. Das effektive tier-Feld bleibt unverändert — die Freigabe
// erfolgt weiterhin manuell durch den PO.
func RequestTierChangeHandler(s *store.Store, cfg config.Config) http.HandlerFunc {
	// Issue #2961: hoechstens 3 Antraege (= Betreiber-Mails) je Nutzer und Tag.
	limiter := NewMailFloodLimiter(3, 24*time.Hour)
	return func(w http.ResponseWriter, r *http.Request) {
		userId := middleware.UserIDFromContext(r.Context())
		w.Header().Set("Content-Type", "application/json")

		user, err := s.LoadUser(userId)
		if err != nil || user == nil {
			WriteError(w, r, http.StatusNotFound, "not_found", nil)
			return
		}

		var req struct {
			RequestedTier string `json:"requested_tier"`
		}
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			WriteError(w, r, http.StatusBadRequest, "invalid_request", nil)
			return
		}

		if req.RequestedTier != "free" && req.RequestedTier != "standard" && req.RequestedTier != "premium" {
			WriteError(w, r, http.StatusBadRequest, "invalid_tier", nil)
			return
		}

		currentTier := model.EffectiveTier(user.Tier)
		if req.RequestedTier == currentTier {
			WriteError(w, r, http.StatusBadRequest, "already_current_tier", nil)
			return
		}

		// Issue #2961: derselbe, bereits gemeldete Antrag erneut — keine
		// zweite Mail, kein Kontingentverbrauch, Antrag bleibt unveraendert.
		if user.RequestedTier == req.RequestedTier && user.RequestedNotifiedAt != nil {
			json.NewEncoder(w).Encode(map[string]any{"status": "ok", "po_notified": true})
			return
		}
		if !limiter.AllowAddressOnly(userId) {
			w.Header().Set("Retry-After", limiter.RetryAfterHeader())
			WriteError(w, r, http.StatusTooManyRequests, "rate_limit_exceeded", nil)
			return
		}

		now := time.Now()
		user.RequestedTier = req.RequestedTier
		user.RequestedAt = &now
		// Ein alter Nachweis gilt nie fuer einen neuen Antrag (Issue #2436 AC-5).
		user.RequestedNotifiedAt = nil
		if err := s.SaveUser(*user); err != nil {
			WriteError(w, r, http.StatusInternalServerError, "store_error", nil)
			return
		}

		// Der Antrag ist gespeichert: HTTP 200 bleibt in jedem Fall. Ob der
		// Betreiber erreicht wurde, sagt po_notified (Issue #2436).
		notified := sendTierChangeNotification(cfg, userId, currentTier, req.RequestedTier)
		if notified {
			// Frisch laden (Read-Modify-Write), damit kein Zwischenstand ueberschrieben wird.
			// Nur stempeln, wenn der gesendete Antrag noch der aktuelle ist (F001):
			// sonst Freigabe/Folgeantrag waehrend des Versands -> kein Nachweis.
			if fresh, err := s.LoadUser(userId); err == nil && fresh != nil &&
				fresh.RequestedTier == req.RequestedTier &&
				fresh.RequestedAt != nil && fresh.RequestedAt.Equal(now) {
				ts := time.Now()
				fresh.RequestedNotifiedAt = &ts
				if err := s.SaveUser(*fresh); err != nil {
					log.Printf("tier-change: could not persist requested_notified_at for %s: %v", userId, err)
					notified = false
				}
			} else {
				notified = false
			}
		}
		json.NewEncoder(w).Encode(map[string]any{"status": "ok", "po_notified": notified})
	}
}

// sendTierChangeMailFn ist die Transportgrenze fuer die PO-Benachrichtigung
// (Issue #2436), Muster sendResetMailFn.
var sendTierChangeMailFn = mail.SendWithFallback

// tierChangeMailTimeout begrenzt die synchrone Wartezeit auf den Versand.
var tierChangeMailTimeout = 15 * time.Second

// sendTierChangeNotification versendet die PO-Mail synchron mit hartem Timeout
// und meldet, ob der Betreiber erreicht wurde.
func sendTierChangeNotification(cfg config.Config, userId, currentTier, requestedTier string) bool {
	if cfg.PoEmail == "" {
		log.Printf("tier-change: PO_EMAIL not configured — request stored for %s but no mail sent", userId)
		return false
	}
	if cfg.SMTPHost == "" {
		log.Printf("tier-change: SMTP not configured — request stored for %s but no mail sent", userId)
		return false
	}
	mailCfg := mail.MailConfig{
		Host: cfg.SMTPHost, Port: cfg.SMTPPort,
		User: cfg.SMTPUser, Pass: cfg.SMTPPass,
		From: cfg.SMTPFrom,
	}
	fallbackCfg := mail.MailConfig{
		Host: cfg.FallbackSMTPHost, Port: 587,
		User: cfg.FallbackSMTPUser, Pass: cfg.FallbackSMTPPass,
	}
	msg := mail.BuildTierChangeRequestMail(userId, currentTier, requestedTier)

	done := make(chan error, 1)
	go func() { done <- sendTierChangeMailFn(mailCfg, fallbackCfg, cfg.PoEmail, msg) }()
	select {
	case err := <-done:
		if err != nil {
			log.Printf("tier-change: mail send failed for %s: %v", userId, err)
			return false
		}
		return true
	case <-time.After(tierChangeMailTimeout):
		log.Printf("tier-change: mail send timeout (%s) for %s", tierChangeMailTimeout, userId)
		return false
	}
}
