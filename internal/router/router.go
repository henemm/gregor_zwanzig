package router

import (
	"net/http"
	"os"
	"time"

	"github.com/go-chi/chi/v5"
	"github.com/go-webauthn/webauthn/webauthn"
	"golang.org/x/crypto/bcrypt"

	"github.com/henemm/gregor-api/internal/config"
	"github.com/henemm/gregor-api/internal/coreauth"
	"github.com/henemm/gregor-api/internal/handler"
	"github.com/henemm/gregor-api/internal/mcp"
	authmw "github.com/henemm/gregor-api/internal/middleware"
	"github.com/henemm/gregor-api/internal/provider"
	"github.com/henemm/gregor-api/internal/scheduler"
	"github.com/henemm/gregor-api/internal/store"
)

// Deps holds the dependencies required to build the application router.
type Deps struct {
	Config             *config.Config
	Store              *store.Store
	WeatherProvider    provider.WeatherProvider
	WebAuthn           *webauthn.WebAuthn
	ChallengeStore     *handler.ChallengeStore
	Scheduler          *scheduler.Scheduler
	TelegramTokenStore *handler.TelegramTokenStore
	// Issue #2519: Admin-Einladungslinks; nil => Store unter Config.DataDir.
	InviteStore *store.InviteStore
	// Issue #2154 Scheibe A: prozessweiter Fehlversuchszaehler fuer
	// Verknuepfungs-Code-Vergleiche, instanziiert in cmd/server/main.go.
	PremiumSmsRateLimiter *handler.PremiumSmsRateLimiter
	GitCommit             string
	// Issue #3281: Ortssuche des MCP-Konnektors; nil => resolver.OrtSuchen
	// (Nominatim ueber den abgeschotteten Client). Router-Tests setzen eine
	// feste Kandidatenliste, damit sie netzfrei bleiben.
	MCPOrtssuche mcp.Ortssuche
}

// Issue #2961: Rumpfgrenzen der globalen Schutzschicht.
const (
	maxAPIBodyBytes   int64 = 1 << 20
	maxGPXUploadBytes int64 = 10 << 20
	gpxUploadPath           = "/api/gpx/parse"
)

// New builds the chi router with all application routes.
// It does not start the scheduler or the HTTP server.
func New(deps Deps) chi.Router {
	r := chi.NewRouter()
	// Issue #2961 (ADR-0115): Mail-Konfiguration der Konto-Hinweis-Mails fuer
	// Handler ohne eigene Config (Passkey, Passwort, Bestaetigung).
	if deps.Config != nil {
		handler.SetAccountNoticeConfig(*deps.Config)
	}
	// Issue #2961: Zugriffslog ohne Pfad-/Query-Geheimnisse (statt chimw.Logger).
	r.Use(authmw.AccessLog())
	// Issue #2961 (ADR-0113): globale Schutzschicht fuer schreibende
	// Anfragen VOR der Anmeldepruefung — Rumpfgroesse (1 MB, GPX-Upload
	// 10 MB), Herkunft (Origin/Sec-Fetch-Site), JSON-Pflicht fuer Rumpfe.
	r.Use(authmw.LimitBody(maxAPIBodyBytes, map[string]int64{gpxUploadPath: maxGPXUploadBytes}))
	r.Use(authmw.OriginGuard(authmw.NewOriginPolicy(deps.Config)))
	r.Use(authmw.RequireJSONBody(gpxUploadPath))
	r.Use(authmw.AuthMiddleware(deps.Config.SessionSecret, deps.Store))
	// Issue #2675 (ADR-0104): Sprache einmal je Anfrage in den Kontext —
	// Nutzer aus dem Auth-Kontext > Cookie gz_lang > Accept-Language > de.
	r.Use(authmw.Lang(deps.Store))

	// Issue #2961: gesetzte, aber zu kurze Maschinen-Geheimnisse erzeugen
	// eine Warnzeile; der Endpunkt bleibt mit dem Wert in Betrieb (kein
	// stilles Schliessen beim Deploy). Der Seven-Signierschluessel kommt aus dem
	// seven.io-Dashboard (Format nicht in unserer Hand) und ist ausgenommen.
	statusToken := config.EffectiveMachineSecret("GZ_STATUS_TOKEN", deps.Config.StatusToken)
	telegramSecret := config.EffectiveMachineSecret("TELEGRAM_WEBHOOK_SECRET", deps.Config.TelegramWebhookSecret)
	sevenPathSecret := config.EffectiveMachineSecret("SEVEN_WEBHOOK_PATH_SECRET", deps.Config.SevenWebhookPathSecret)
	stalwartPathSecret := config.EffectiveMachineSecret("STALWART_WEBHOOK_PATH_SECRET", deps.Config.StalwartWebhookPathSecret)
	stalwartSecret := config.EffectiveMachineSecret("STALWART_WEBHOOK_SECRET", deps.Config.StalwartWebhookSecret)

	// Issue #2155 S1 (ADR-0078): Admin-Menge einmal aus GZ_ADMIN_USER_IDS.
	admins := config.ParseAdminUserIDs(deps.Config.AdminUserIDs)

	// Issue #2482: Mengen-Quoten-Policy ueber den Request-Kontext — Admin und
	// Ausnahme-Liste (GZ_QUOTA_EXEMPT_USER_IDS) sind unbegrenzt. Ueber den
	// Kontext erreicht sie jeden Anlage-Weg, auch POST /api/briefings, das
	// intern an die Trip-/Preset-Create-Handler delegiert. Die Ausnahme-Liste
	// verleiht KEINE Admin-Rechte (RequireAdmin/profileRole nutzen nur admins).
	r.Use(handler.QuotaPolicyMiddleware(admins, config.ParseAdminUserIDs(deps.Config.QuotaExemptUserIDs)))

	// Auth endpoints (register/login exempt from AuthMiddleware)
	// Rate-limit register: 5 attempts per IP per hour (Issue #117).
	inviteStore := deps.InviteStore
	if inviteStore == nil {
		inviteStore = store.NewInviteStore(deps.Config.DataDir)
	}
	registerLimiter := authmw.NewIPRateLimiter(5, time.Hour)
	r.Post("/api/auth/register",
		registerLimiter.Middleware(handler.RegisterHandlerWithInvites(deps.Store, bcrypt.DefaultCost, *deps.Config, inviteStore)).ServeHTTP,
	)
	// Issue #2519: oeffentlicher Vorab-Check per POST (Token im Body, nie im
	// Access-Log); 30/h je IP, grosszuegiger als Register (der Check ist nur Komfort).
	inviteCheckLimiter := authmw.NewIPRateLimiter(30, time.Hour)
	r.Post("/api/auth/invite/check", inviteCheckLimiter.Middleware(handler.InviteCheckHandler(inviteStore)).ServeHTTP)
	loginLimiter := authmw.NewIPRateLimiter(30, time.Hour)
	r.Post("/api/auth/login",
		loginLimiter.Middleware(handler.LoginHandler(deps.Store, deps.Config.SessionSecret, deps.Config.PublicHost)).ServeHTTP,
	)
	r.Post("/api/auth/logout", handler.LogoutHandler(deps.Store, deps.Config.SessionSecret))
	// Issue #2129: "auf allen Geraeten abmelden" — authentifiziert, bewusst
	// NICHT in der Public-Allowlist von AuthMiddleware: der Endpunkt braucht
	// die Nutzerkennung aus dem geprueften Merkmal.
	r.Post("/api/auth/logout-all", handler.LogoutAllHandler(deps.Store))
	forgotLimiter := authmw.NewIPRateLimiter(5, time.Hour)
	r.Post("/api/auth/forgot-password",
		forgotLimiter.Middleware(handler.ForgotPasswordHandler(deps.Store, bcrypt.DefaultCost, *deps.Config)).ServeHTTP,
	)
	resetLimiter := authmw.NewIPRateLimiter(10, time.Hour)
	r.Post("/api/auth/reset-password",
		resetLimiter.Middleware(handler.ResetPasswordHandler(deps.Store, bcrypt.DefaultCost)).ServeHTTP,
	)
	// Issue #1219 Scheibe 2a-ii — Einlösung des E-Mail-Bestätigungs-Tokens (public).
	verifyLimiter := authmw.NewIPRateLimiter(10, time.Hour)
	r.Post("/api/auth/verify-email",
		verifyLimiter.Middleware(handler.VerifyEmailHandler(deps.Store)).ServeHTTP,
	)
	// Issue #2304 — erneuter Versand der Bestätigungsmail (public, exakter
	// Eintrag in der Public-Allowlist; der Eintrag /api/auth/verify-email ist
	// ein Pfadvergleich und deckt diesen Unterpfad NICHT mit ab).
	resendVerifyLimiter := authmw.NewIPRateLimiter(5, time.Hour)
	// Issue #2404 — Rate-Limit auf Bestaetigungsmails aus Profil-Update und
	// Resend-Verification: je 10/h pro User-ID und pro Zieladresse, verhindert
	// Mail-Bombing ueber wiederholte Adresswechsel. EINE Instanz fuer beide
	// Endpunkte, damit das Adress-Limit endpointuebergreifend gilt.
	mailFloodLimiter := handler.NewMailFloodLimiter(10, time.Hour)
	r.Post("/api/auth/verify-email/resend",
		resendVerifyLimiter.Middleware(handler.ResendVerificationHandler(deps.Store, *deps.Config, mailFloodLimiter)).ServeHTTP,
	)
	// Issue #2304 — staging-only Testweg (Muster #830 unten): gibt das
	// Verifikations-Token ohne Mailversand heraus. ANMELDEPFLICHTIG — bewusst
	// NICHT in der Public-Allowlist und bewusst nicht unter /api/debug/,
	// /api/internal/ oder /api/webhooks/telegram/, die AuthMiddleware pauschal
	// freigibt.
	if os.Getenv("GZ_ENV") == "staging" {
		r.Post("/api/auth/verify-email/staging-token", handler.StagingVerificationTokenHandler(deps.Store))
	}
	// Issue #2160 (ADR-0081): Kontoloeschung nur mit frischem Nachweis
	// (Passwort oder Lösch-Code). Der alte DELETE /api/auth/account entfaellt.
	// Anmeldepflichtig, bewusst NICHT in der Public-Allowlist.
	accountDeleteLimiter := authmw.NewIPRateLimiter(5, 15*time.Minute)
	r.Post("/api/auth/account/delete",
		accountDeleteLimiter.Middleware(handler.DeleteAccountHandler(deps.Store, deps.TelegramTokenStore)).ServeHTTP,
	)
	// IP-Grenze plus Mindestpause je Nutzer/Adresse (1 Code pro Minute).
	deleteCodeLimiter := authmw.NewIPRateLimiter(3, 15*time.Minute)
	deleteCodeMailLimiter := handler.NewMailFloodLimiter(1, time.Minute)
	r.Post("/api/auth/account/delete-code",
		deleteCodeLimiter.Middleware(handler.RequestDeleteCodeHandler(deps.Store, *deps.Config, deleteCodeMailLimiter)).ServeHTTP,
	)
	// Issue #2961 (ADR-0115): frischer Nachweis vor Kontoaenderungen (Adresse,
	// Passkeys). Nachweis: 30 Anfragen je IP und 15 Minuten (falsche Passwoerter
	// bremst zusaetzlich der Handler mit 5 je Nutzer); Code-Anforderung wie
	// beim Lösch-Code. Eigene Instanzen.
	secret := deps.Config.SessionSecret
	reauthLimiter := authmw.NewIPRateLimiter(30, 15*time.Minute)
	r.Post("/api/auth/reauth", reauthLimiter.Middleware(handler.ReauthHandler(deps.Store, secret)).ServeHTTP)
	reauthCodeLimiter := authmw.NewIPRateLimiter(3, 15*time.Minute)
	reauthCodeMailLimiter := handler.NewMailFloodLimiter(1, time.Minute)
	r.Post("/api/auth/reauth/code",
		reauthCodeLimiter.Middleware(handler.RequestReauthCodeHandler(deps.Store, *deps.Config, reauthCodeMailLimiter)).ServeHTTP,
	)
	// Issue #2270: Datenexport nach DSGVO Art. 20 — authentifiziert, bewusst
	// NICHT in der Public-Allowlist von AuthMiddleware.
	r.Get("/api/auth/export", handler.ExportUserDataHandler(deps.Store))
	r.Get("/api/auth/profile", handler.GetProfileHandler(deps.Store, admins))
	// Issue #2412 S4b — SMS-Tageskontingent-Anzeige, anmeldepflichtig.
	r.Get("/api/auth/sms-daily-usage", handler.GetSmsDailyUsageHandler(*deps.Config))
	// Issue #2406 — EIGENES Kontingent fuer SMS-Bestaetigungscodes (3/h je
	// Nutzer und je Zielnummer, Retry-After 1200). Bewusst eine zweite,
	// eigenstaendige Instanz: SMS kostet Geld, und ein Angriff auf den einen
	// Kanal darf das Kontingent des anderen nicht leerlaufen lassen.
	smsFloodLimiter := handler.NewMailFloodLimiter(3, time.Hour)
	// Issue #2961: Adress-/Kennungswechsel nur mit frischem Nachweis.
	r.Put("/api/auth/profile", handler.RequireReauthForAddressChange(deps.Store, secret,
		handler.UpdateProfileHandler(deps.Store, *deps.Config, mailFloodLimiter, smsFloodLimiter)).ServeHTTP)
	// Issue #2406 — Bestaetigungscode einloesen / erneut anfordern.
	// Anmeldepflichtig (nicht in der Public-Allowlist): die Kennung kommt aus
	// der Sitzung, nie aus dem Rumpf.
	r.Post("/api/auth/sms/verify", handler.PostSmsVerifyHandler(deps.Store))
	r.Post("/api/auth/sms/resend", handler.PostSmsResendHandler(deps.Store, *deps.Config, smsFloodLimiter))
	// Staging-only Testweg (Muster verify-email/staging-token): gibt den
	// Klartext-Code des EIGENEN Kontos heraus, ohne Sendeversuch.
	if os.Getenv("GZ_ENV") == "staging" {
		r.Post("/api/auth/sms/staging-code", handler.StagingSmsCodeHandler(deps.Store))
		// Issue #2423 — Tarif/SMS-Tageszaehler des EIGENEN Kontos setzen.
		r.Post("/api/auth/staging-seed", handler.StagingSeedHandler(deps.Store, *deps.Config))
		// Issue #2244 — Wetter-Anker des EIGENEN Kontos fuer echte Alarm-Laeufe.
		r.Post("/api/auth/staging-weather-anchor", handler.StagingWeatherAnchorHandler(*deps.Config))
	}
	r.Put("/api/auth/password", handler.ChangePasswordHandler(deps.Store, bcrypt.DefaultCost, deps.Config.SessionSecret, deps.Config.PublicHost))
	// Issue #1071 — Level-Änderungs-Antrag (authentifiziert, NICHT in Public-Allowlist)
	r.Post("/api/auth/tier-change-request", handler.RequestTierChangeHandler(deps.Store, *deps.Config))
	// Bug #590: Telegram /start-Flow — link generation + status polling + internal connect
	r.Get("/api/auth/telegram-link", handler.GetTelegramLinkHandler(deps.Store, deps.TelegramTokenStore, deps.Config.TelegramBotUsername))
	r.Get("/api/auth/telegram-status", handler.GetTelegramStatusHandler(deps.Store))
	coreAuth := coreauth.RequireCoreAuth(deps.Config.CoreSharedSecret)
	r.With(coreAuth).Post("/api/internal/telegram-connect", handler.PostTelegramConnectHandler(deps.Store, deps.TelegramTokenStore))
	// Issue #1676 Scheibe S1: Premium-SMS-Rueckkanal — lernt die von Garmin
	// vergebene Rueckadresse (localhost-only, aufgerufen vom Python-Core).
	premiumSmsLimiter := deps.PremiumSmsRateLimiter
	if premiumSmsLimiter == nil {
		// Aufbauten ohne diese Abhaengigkeit (Router-Tests) duerfen nicht
		// abstuerzen; der Zaehler ist reiner Arbeitsspeicher, ein frischer ist
		// funktional gleichwertig.
		premiumSmsLimiter = handler.NewPremiumSmsRateLimiter(handler.DefaultPremiumSmsLinkCodeBudget)
	}
	r.With(coreAuth).Post("/api/internal/premium-sms-learn", handler.PostPremiumSmsLearnHandler(deps.Store, premiumSmsLimiter))
	// Issue #2154 Scheibe A: Verknuepfungs-Code im Konto — anmeldepflichtig
	// ueber die globale AuthMiddleware, bewusst NICHT in der Public-Allowlist.
	r.Post("/api/auth/premium-sms-link-code", handler.PostPremiumSmsLinkCodeHandler(deps.Store, bcrypt.DefaultCost))
	r.Get("/api/auth/premium-sms-link-code", handler.GetPremiumSmsLinkCodeHandler(deps.Store))
	// Issue #2961 Welle 2 (ADR-0116): Premium-SMS-Verbindung trennen.
	r.Delete("/api/auth/premium-sms-reply", handler.DeletePremiumSmsReplyHandler(deps.Store))
	// Issue #637: Telegram Inbound Webhook (public, secret-header-protected).
	// Issue #1814: registrierte URL ist die statische Route /inbound (kein Secret
	// im Pfad); Auth-Traeger ist allein der Header X-Telegram-Bot-Api-Secret-Token.
	// Die fruehere Route mit Secret im Pfad ist entfernt (#1814 Scheibe 2).
	telegramWebhook := handler.TelegramWebhookHandler(deps.Config.PythonCoreURL, telegramSecret)
	r.Post("/api/webhooks/telegram/inbound", telegramWebhook)
	// Issue #2439: Push-Eingang fuer Befehle (SMS seven.io, Mail Stalwart) --
	// oeffentlich, secret-/signaturgeschuetzt, weckt nur den Poll-Job (ADR-0088).
	r.Post("/api/webhooks/sms/{secret}", handler.InboundSMSWebhook(deps.Scheduler, deps.Config.PublicHost,
		sevenPathSecret, deps.Config.SevenWebhookSigningKey, time.Now))
	r.Post("/api/webhooks/mail/{secret}", handler.InboundMailWebhook(deps.Scheduler,
		stalwartPathSecret, stalwartSecret))
	r.Get("/api/auth/google/init", handler.GoogleOAuthInitHandler(deps.Config))
	r.Get("/api/auth/google/callback", handler.GoogleOAuthCallbackHandler(deps.Config, deps.Store))
	magicLinkLimiter := authmw.NewIPRateLimiter(5, 15*time.Minute)
	r.Post("/api/auth/magic-link",
		magicLinkLimiter.Middleware(handler.MagicLinkRequestHandler(deps.Store, deps.Config)).ServeHTTP,
	)
	magicVerifyLimiter := authmw.NewIPRateLimiter(10, 15*time.Minute)
	r.Post("/api/auth/magic-link/verify",
		magicVerifyLimiter.Middleware(handler.MagicLinkVerifyHandler(deps.Store, deps.Config)).ServeHTTP,
	)

	// Issue #450 — Passkey/WebAuthn endpoints
	passkeyLimiter := authmw.NewIPRateLimiter(30, time.Hour)
	// Public endpoints (exempted in middleware.AuthMiddleware)
	r.Post("/api/auth/passkey/login/begin",
		passkeyLimiter.Middleware(handler.PasskeyLoginBeginHandler(deps.Store, deps.WebAuthn, deps.ChallengeStore)).ServeHTTP,
	)
	r.Post("/api/auth/passkey/login/finish",
		passkeyLimiter.Middleware(handler.PasskeyLoginFinishHandler(deps.Store, deps.WebAuthn, deps.ChallengeStore, deps.Config.SessionSecret, deps.Config.PublicHost)).ServeHTTP,
	)
	// Issue #467 — Discoverable Credentials + Conditional UI (public)
	r.Post("/api/auth/passkey/discoverable/begin",
		passkeyLimiter.Middleware(handler.PasskeyLoginDiscoverableBeginHandler(deps.WebAuthn, deps.ChallengeStore)).ServeHTTP,
	)
	r.Post("/api/auth/passkey/discoverable/finish",
		passkeyLimiter.Middleware(handler.PasskeyLoginDiscoverableFinishHandler(deps.Store, deps.WebAuthn, deps.ChallengeStore, deps.Config.SessionSecret, deps.Config.PublicHost)).ServeHTTP,
	)
	// Authenticated endpoints (cookie required via AuthMiddleware)
	// Issue #2961 (ADR-0115): Passkey hinzufuegen/entfernen nur mit frischem Nachweis.
	r.Post("/api/auth/passkey/register/begin",
		passkeyLimiter.Middleware(handler.RequireFreshReauth(secret, handler.PasskeyRegisterBeginHandler(deps.Store, deps.WebAuthn, deps.ChallengeStore))).ServeHTTP,
	)
	r.Post("/api/auth/passkey/register/finish",
		passkeyLimiter.Middleware(handler.RequireFreshReauth(secret, handler.PasskeyRegisterFinishHandler(deps.Store, deps.WebAuthn, deps.ChallengeStore))).ServeHTTP,
	)
	r.Delete("/api/auth/passkey/credentials/{id}",
		passkeyLimiter.Middleware(handler.RequireFreshReauth(secret, handler.PasskeyDeleteCredentialHandler(deps.Store))).ServeHTTP,
	)
	passkeyRegPubLimiter := authmw.NewIPRateLimiter(5, time.Hour)
	r.Post("/api/auth/passkey/register/public/begin",
		passkeyRegPubLimiter.Middleware(handler.PasskeyRegisterPublicBeginHandler(deps.Store, deps.WebAuthn, deps.ChallengeStore)).ServeHTTP,
	)
	r.Post("/api/auth/passkey/register/public/finish",
		passkeyRegPubLimiter.Middleware(handler.PasskeyRegisterPublicFinishHandler(deps.Store, deps.WebAuthn, deps.ChallengeStore, deps.Config.SessionSecret, *deps.Config)).ServeHTTP,
	)

	// Issue #2130: Quelle ist die effektive RP-ID der real gebauten Instanz,
	// nicht deps.Config.WebAuthnRPID (der nicht abgeleitete Rohwert) — sonst
	// meldete /api/health etwas anderes, als der Browser bei begin bekommt.
	r.Get("/api/health", handler.HealthHandler(deps.Config.PythonCoreURL, deps.GitCommit, deps.WebAuthn.Config.RPID, statusToken))
	r.Get("/api/config", handler.ProxyHandler(deps.Config.PythonCoreURL, "/config"))
	r.Get("/api/metrics", handler.ProxyHandler(deps.Config.PythonCoreURL, "/metrics"))
	// Issue #1895 S3a (AC-35): Alarm-Zeile -> alert_metric_channels-Schluessel.
	r.Get("/api/alert-metric-channel-keys", handler.ProxyHandler(deps.Config.PythonCoreURL, "/alert-metric-channel-keys"))
	r.Get("/api/templates", handler.ProxyHandler(deps.Config.PythonCoreURL, "/templates"))
	// Issue #1318 AC-9: read-only SMS-Kuerzel-Katalog (Metriken + Gefahrenarten).
	r.Get("/api/sms-symbols", handler.ProxyHandler(deps.Config.PythonCoreURL, "/sms-symbols"))
	// Issue #4135 (PWA-25): Fehler und Haenger vom Geraet, ohne Inhalte.
	r.Post("/api/device-log", handler.DeviceLogHandler(deps.Store))
	r.Get("/api/locations", handler.LocationsHandler(deps.Store))
	r.Get("/api/locations/{id}", handler.LocationHandler(deps.Store))
	// Issue #2961 (ADR-0114): Mengenbremsen je Nutzer fuer interaktive
	// Ausloeser; Admins/GZ_QUOTA_EXEMPT_USER_IDS ausgenommen, im Fixture-Modus
	// (CI-Stack) nicht eingehaengt, auf Staging zehnfache Grenzen.
	bremsen := handler.NeueNutzerBremsen(deps.Config.TestFixtureDir != "", deps.Config.Env == "staging")
	r.Post("/api/locations/resolve", bremsen.Aufloesen(handler.ResolveLocationHandler()))
	// Issue #2961 (ADR-0117 Nachtrag): Vorhersage mit Mengenbremse je Nutzer.
	r.Get("/api/forecast", bremsen.Vorhersage(handler.ForecastHandler(deps.WeatherProvider, deps.Config.PythonCoreURL)))
	// Issue #3281 (ADR-0128): MCP-Konnektor „Gregor Wetter“ — OAuth 2.1 und
	// MCP-Endpunkt. Oeffentliche Pfade (AuthMiddleware), /token und /register
	// sind Maschinenpfade (request_guard.go), die Zustimmung bleibt unter
	// OriginGuard. Zugang nur fuer GZ_MCP_USER_IDS; der Konnektor teilt die
	// Mengenbremsen und das Tageskontingent mit /api/forecast.
	mcpKonnektor := mcp.Neu(mcp.Optionen{
		Basis: deps.Config.PublicHost, DataDir: deps.Config.DataDir, SessionSecret: deps.Config.SessionSecret,
		Nutzer: deps.Store, Freigegeben: config.ParseMCPUserIDs(deps.Config.MCPUserIDs),
		CoreURL: deps.Config.PythonCoreURL, Bremsen: bremsen, Ortssuche: deps.MCPOrtssuche,
	})
	r.Get("/.well-known/oauth-protected-resource", mcpKonnektor.MetadatenRessource)
	r.Get("/.well-known/oauth-protected-resource/api/mcp", mcpKonnektor.MetadatenRessource)
	r.Get("/.well-known/oauth-authorization-server", mcpKonnektor.MetadatenServer)
	mcpRegisterLimiter := authmw.NewIPRateLimiter(20, time.Hour)
	r.Post("/api/mcp/oauth/register", mcpRegisterLimiter.Middleware(http.HandlerFunc(mcpKonnektor.Registrieren)).ServeHTTP)
	r.Get("/api/mcp/oauth/authorize", mcpKonnektor.Autorisieren)
	r.Post("/api/mcp/oauth/authorize", mcpKonnektor.Autorisieren)
	r.Post("/api/mcp/oauth/token", mcpKonnektor.Token)
	r.Post("/api/mcp", mcpKonnektor.Endpunkt)
	// Issue #4132 (PWA-19): Verbindungen sehen und trennen, mit Sitzung (nicht oeffentlich).
	r.Get(mcp.VerbindungenPfad, mcpKonnektor.Verbindungen)
	r.Delete(mcp.VerbindungenPfad, mcpKonnektor.Trennen)
	r.Get("/api/mcp", mcpKonnektor.OhnePost)
	r.Delete("/api/mcp", mcpKonnektor.OhnePost)
	r.Post("/api/locations", handler.CreateLocationHandler(deps.Store))
	r.Put("/api/locations/{id}", handler.UpdateLocationHandler(deps.Store))
	r.Patch("/api/locations/{id}", handler.PatchLocationHandler(deps.Store))
	r.Delete("/api/locations/{id}", handler.DeleteLocationHandler(deps.Store))
	r.Get("/api/groups", handler.GroupsHandler(deps.Store))
	r.Post("/api/groups", handler.CreateGroupHandler(deps.Store))
	r.Patch("/api/groups/{id}", handler.UpdateGroupHandler(deps.Store))
	r.Delete("/api/groups/{id}", handler.DeleteGroupHandler(deps.Store))
	// Issue #4127 (PWA-05): Stand der Nutzerdaten fuer „frische Daten bei Rueckkehr".
	r.Get("/api/stand", handler.StandHandler(deps.Store))
	r.Get("/api/trips", handler.TripsHandler(deps.Store))
	r.Get("/api/trips/{id}", handler.TripHandler(deps.Store))
	r.Post("/api/trips", handler.CreateTripHandler(deps.Store, deps.Config.PythonCoreURL))
	r.Put("/api/trips/{id}", handler.UpdateTripHandler(deps.Store))
	r.Patch("/api/trips/{id}/state", handler.UpdateTripStateHandler(deps.Store))
	r.Patch("/api/trips/{id}/waypoints/{waypointId}/confirm", handler.ConfirmWaypointHandler(deps.Store))
	r.Delete("/api/trips/{id}", handler.DeleteTripHandler(deps.Store))
	r.Get("/api/trips/{id}/stages/weather", bremsen.Etappenwetter(handler.StagesWeatherProxyHandler(deps.Config.PythonCoreURL)))
	// Issue #1969: naechstes Briefing je Trip/Ortsvergleich (Python-Ableitung).
	r.Get("/api/next-briefings", handler.NextBriefingsProxyHandler(deps.Config.PythonCoreURL))
	r.Get("/api/trips/{id}/briefing-history", handler.TripBriefingHistoryHandler(deps.Store))
	r.Get("/api/trips/{id}/weather-config", handler.GetTripWeatherConfigHandler(deps.Store))
	r.Put("/api/trips/{id}/weather-config", handler.PutTripWeatherConfigHandler(deps.Store))
	r.Get("/api/locations/{id}/weather-config", handler.GetLocationWeatherConfigHandler(deps.Store))
	r.Put("/api/locations/{id}/weather-config", handler.PutLocationWeatherConfigHandler(deps.Store))
	r.Post(gpxUploadPath, bremsen.Gpx(handler.GpxProxyHandler(deps.Config.PythonCoreURL)))
	r.Post("/api/notify/test", bremsen.Testnachricht(handler.NotifyTestHandler(deps.Store, deps.Config.PythonCoreURL)))
	// Issue #2961 (ADR-0117): hoechstens so viele Orte wie die Tarif-Quote.
	r.Get("/api/compare", bremsen.Vergleich(handler.VergleichOrteGrenze(deps.Store, handler.CompareProxyHandler(deps.Config.PythonCoreURL))))
	// Issue #1350 Teil 1: read-only Compare-Metrik-Katalog (statisch, kein user_id-Bezug).
	r.Get("/api/compare/metrics", handler.ProxyHandler(deps.Config.PythonCoreURL, "/api/compare/metrics"))
	r.Get("/api/_internal/trip/{id}/loaded", handler.LoadedTripProxyHandler(deps.Config.PythonCoreURL))
	// Issue #221: External Validator observability endpoints (cookie-auth via global middleware).
	r.Get("/api/_validator/format-metric", handler.ValidatorFormatMetricProxyHandler(deps.Config.PythonCoreURL))
	r.Get("/api/_validator/metrics-for-channel", handler.MetricsForChannelProxyHandler(deps.Config.PythonCoreURL))
	r.Post("/api/_validator/compare-email-preview", handler.CompareEmailPreviewProxyHandler(deps.Config.PythonCoreURL))
	r.Post("/api/_validator/sms-fidelity-preview", handler.SmsFidelityPreviewProxyHandler(deps.Config.PythonCoreURL))
	r.Post("/api/trips/{id}/send", bremsen.Versand(handler.SendTripReportProxyHandler(deps.Config.PythonCoreURL)))
	r.Post("/api/trips/{id}/alert-preview", bremsen.Vorschau(handler.AlertPreviewProxyHandler(deps.Config.PythonCoreURL)))
	// Issue #140 / #189: SMS-Kurzform-Vorschau. Issue #1743: email/telegram und
	// POST /api/preview/compare/{id} entfallen mit der Briefing-Vorschau; /sms
	// bleibt, weil Staging-Specs damit die zugestellte SMS-Kurzform messen.
	r.Get("/api/preview/{trip_id}/sms", bremsen.Vorschau(handler.PreviewProxyHandler(deps.Config.PythonCoreURL, "sms")))
	// Epic #138 Issue #177: User-MetricPresets (+ #342 PATCH Read-Modify-Write)
	r.Get("/api/metric-presets", handler.ListMetricPresetsHandler(deps.Store))
	r.Post("/api/metric-presets", handler.CreateMetricPresetHandler(deps.Store))
	r.Patch("/api/metric-presets/{id}", handler.PatchMetricPresetHandler(deps.Store))
	r.Delete("/api/metric-presets/{id}", handler.DeleteMetricPresetHandler(deps.Store))
	// Issue #458: ComparePreset CRUD (List/Create/Update/Delete/Send-Stub)
	r.Get("/api/compare/presets", handler.ListComparePresetsHandler(deps.Store))
	r.Get("/api/compare/presets/{id}", handler.GetComparePresetHandler(deps.Store))
	r.Post("/api/compare/presets", handler.CreateComparePresetHandler(deps.Store, deps.Config.PythonCoreURL))
	r.Put("/api/compare/presets/{id}", handler.UpdateComparePresetHandler(deps.Store))
	r.Patch("/api/compare/presets/{id}/state", handler.UpdateComparePresetStateHandler(deps.Store)) // Issue #611
	r.Delete("/api/compare/presets/{id}", handler.DeleteComparePresetHandler(deps.Store))
	r.Post("/api/compare/presets/{id}/send", bremsen.Versand(handler.SendComparePresetHandler(deps.Config.PythonCoreURL)))
	// Issue #1250 Scheibe 6: kind-diskriminierte API-Konsolidierung — Dispatcher
	// ueber die bestehenden Trip-/ComparePreset-Stores (kein briefings/-Store).
	r.Get("/api/briefings", handler.ListBriefingsHandler(deps.Store))
	r.Get("/api/briefings/{id}", handler.GetBriefingHandler(deps.Store))
	r.Post("/api/briefings", handler.CreateBriefingHandler(deps.Store, deps.Config.PythonCoreURL))
	r.Put("/api/briefings/{id}", handler.UpdateBriefingHandler(deps.Store))
	r.Delete("/api/briefings/{id}", handler.DeleteBriefingHandler(deps.Store))
	// Issue #2283: kind-neutrale Alarm-Vorschau (Alt-Route oben als Delegate).
	// Die kind-neutrale Briefing-Vorschau ist mit #1743 entfallen.
	r.Get("/api/briefings/{id}/briefing-history", handler.BriefingHistoryHandler(deps.Store))
	// Issue #3122 B2: Tabelle "Was steht wo" (Lesen ueber den Python-Kern, Schreiben nur placements).
	r.Get("/api/briefings/{id}/placements", handler.BriefingPlacementsGetHandler(deps.Store, deps.Config.PythonCoreURL))
	r.Put("/api/briefings/{id}/placements", handler.BriefingPlacementsPutHandler(deps.Store, deps.Config.PythonCoreURL))
	// Issue #3304: Vorschau fuer einen noch nicht angelegten Entwurf (statischer
	// Pfad, chi bevorzugt ihn vor {id}; nichts wird gespeichert).
	r.Post("/api/briefings/placements/vorschau", handler.BriefingPlacementsPreviewHandler(deps.Config.PythonCoreURL))
	// Issue #2988 S2: Ampel fuer Entwuerfe aufloesen (zustandslos, Rechnung im Kern).
	r.Post("/api/ampel/aufloesung", handler.AmpelAufloesungHandler(deps.Config.PythonCoreURL))
	r.Post("/api/briefings/{id}/alert-preview", bremsen.Vorschau(handler.BriefingAlertPreviewHandler(deps.Config.PythonCoreURL)))
	// Issue #2280: kind-neutraler Handversand (Alt-Routen oben sind Delegates).
	r.Post("/api/briefings/{id}/send", bremsen.Versand(handler.BriefingSendHandler(deps.Config.PythonCoreURL)))
	// Issue #3441: Test-Alarm teilt die Versand-Bremse mit dem Handversand.
	r.Post("/api/briefings/{id}/test-alert", bremsen.Versand(handler.BriefingTestAlertHandler(deps.Config.PythonCoreURL)))
	// Issue #393: Cockpit-Kacheln — Versandstatus + Alarm-Historie (read-only Logs)
	r.Get("/api/cockpit/status", handler.CockpitStatusHandler(deps.Store))
	// Issue #396: Archiv-Statistiken — Briefings + Alarme pro Tour (Gesamtzahl, kein Zeitfilter)
	r.Get("/api/archive/stats", handler.ArchiveStatsHandler(deps.Store))

	// Scheduler status endpoints
	// Issue #2155 S2: voller Status nur mit Maschinen-Token (Header
	// X-GZ-Status-Token); die Route bleibt auf der Public-Allowlist, der
	// Schutz haengt ausschliesslich an der Route. Nutzer-Sicht: /status/me
	// (Session-Pflicht ueber die AuthMiddleware, nur eigener Laufzustand).
	statusGuard := authmw.RequireStatusToken(statusToken)
	r.With(statusGuard).Get("/api/scheduler/status", handler.SchedulerStatusHandler(deps.Scheduler))
	r.Get("/api/scheduler/status/me", handler.SchedulerStatusMeHandler(deps.Scheduler))

	// Issue #2155 S1: nur Admins (GZ_ADMIN_USER_IDS), sonst 403.
	requireAdmin := authmw.RequireAdmin(admins)

	// Issue #830 — Staging-only: Debug-Trigger-Endpoint fuer Radar-Alert-Mail-Tests.
	// Issue #2155 S2: nicht mehr oeffentlich — Session + RequireAdmin;
	// ProxyPostHandler ersetzt user_id durch die Session-Kennung.
	if os.Getenv("GZ_ENV") == "staging" {
		r.With(requireAdmin).Post("/api/debug/trigger-radar-alert", handler.ProxyPostHandler(deps.Config.PythonCoreURL, "/api/debug/trigger-radar-alert"))
	}

	// Issue #2155 S3: Admin-API (Nutzerliste, Tier setzen, Konto sperren).
	r.With(requireAdmin).Get("/api/admin/users", handler.AdminListUsersHandler(deps.Store, deps.Scheduler))
	r.With(requireAdmin).Put("/api/admin/users/{id}/tier", handler.AdminSetUserTierHandler(deps.Store, deps.Scheduler))
	r.With(requireAdmin).Put("/api/admin/users/{id}/disabled", handler.AdminSetUserDisabledHandler(deps.Store, deps.Scheduler))
	// Issue #2519: Admin-Einladungslinks.
	r.With(requireAdmin).Post("/api/admin/invites", handler.AdminCreateInviteHandler(inviteStore, deps.Config.PublicHost))
	r.With(requireAdmin).Get("/api/admin/invites", handler.AdminListInvitesHandler(inviteStore))
	r.With(requireAdmin).Post("/api/admin/invites/{id}/revoke", handler.AdminRevokeInviteHandler(inviteStore))

	// Scheduler trigger proxies (frontend → Go → Python)
	// Der Cron-Scheduler ruft Python direkt und haengt nicht an dieser Sperre.
	r.With(requireAdmin).Post("/api/scheduler/trip-reports", handler.ProxyPostHandler(deps.Config.PythonCoreURL, "/api/scheduler/trip-reports"))
	r.With(requireAdmin).Post("/api/scheduler/alert-checks", handler.ProxyPostHandler(deps.Config.PythonCoreURL, "/api/scheduler/alert-checks"))
	r.With(requireAdmin).Post("/api/scheduler/inbound-commands", handler.ProxyPostHandler(deps.Config.PythonCoreURL, "/api/scheduler/inbound-commands"))
	r.With(requireAdmin).Post("/api/scheduler/radar-alert-checks", handler.ProxyPostHandler(deps.Config.PythonCoreURL, "/api/scheduler/radar-alert-checks"))
	r.With(requireAdmin).Post("/api/scheduler/compare-alert-checks", handler.ProxyPostHandler(deps.Config.PythonCoreURL, "/api/scheduler/compare-alert-checks"))
	r.With(requireAdmin).Post("/api/scheduler/compare-radar-alert-checks", handler.ProxyPostHandler(deps.Config.PythonCoreURL, "/api/scheduler/compare-radar-alert-checks"))

	return r
}
