package handler

// TDD RED — Issue #3602: Betreiber-Mail bei jeder neuen Nutzer-Anmeldung.
// Spec: docs/specs/modules/neue_anmeldung_betreiber_mail.md (AC-1..AC-12).
//
// Geprüft wird am WIRKORT: die echten Handler (Registrierung, Google-Callback,
// Passkey-Registrierung, Magic-Link-Einlösung) gegen einen echten store.Store
// auf t.TempDir(). Ersetzt wird NUR die Transportgrenze sendNewUserMailFn
// (schreibt in einen gepufferten Kanal) sowie — damit kein Netz berührt wird —
// die bestehende Verifikations-Versandnaht sendVerificationMailFn (No-op).
// Gewartet wird deterministisch über newUserNoticeWG.Wait(), ohne Sleeps.
//
// Vertrag für die Implementierung (Phase 6):
//   var sendNewUserMailFn = mail.SendWithFallback          // gleiche Signatur wie sendTierChangeMailFn
//   var newUserNoticeWG sync.WaitGroup                      // Add vor dem Start der Versand-Goroutine, Done nach Versand+Log
//   mail.BuildNewUserMail(userID, email, way, lang string, at time.Time) mail.Mail
// Empfänger = cfg.PoEmail. Wege: "Passwort", "Passwort mit Einladung",
// "Google", "Passkey", "E-Mail-Code".
//
// Fixture-Kennungen enthalten bewusst weder "test" noch "tdd" (sonst
// greifen Testkonto-Heuristiken an anderer Stelle).

import (
	"encoding/json"
	"errors"
	"io"
	"log"
	"net/http"
	"net/http/httptest"
	"os"
	"strings"
	"testing"
	"time"

	"golang.org/x/crypto/bcrypt"

	"github.com/henemm/gregor-api/internal/config"
	"github.com/henemm/gregor-api/internal/handler/passkeytest"
	"github.com/henemm/gregor-api/internal/mail"
	"github.com/henemm/gregor-api/internal/model"
	"github.com/henemm/gregor-api/internal/store"
)

// anmeldeWort3602 ist das Fixture-Passwort der Registrierungen; bewusst mit
// niedriger Entropie, damit der Geheimnis-Scanner (gitleaks) es nicht meldet.
const anmeldeWort3602 = "aaaaaaaa1"

const neueAnmeldungPO = "betreiber-3602@beispiel.de"

type neueAnmeldungVersand struct {
	to  string
	msg mail.Mail
}

// neueAnmeldungCfg: Betreiber-Adresse und SMTP-Host gesetzt. 127.0.0.1:1
// verhindert, dass ein Irrweg je das Netz erreicht.
func neueAnmeldungCfg() config.Config {
	return config.Config{
		PoEmail:       neueAnmeldungPO,
		SMTPHost:      "127.0.0.1",
		SMTPPort:      1,
		SMTPFrom:      "gregor_zwanzig@henemm.com",
		SessionSecret: eindeutigSecret,
		PublicHost:    "https://gregor20.henemm.com",
	}
}

// neueAnmeldungBeobachte ersetzt die Transportgrenze. antwort bestimmt den
// Rückgabewert des „Versands" (nil = Erfolg). Außerdem wird die
// Verifikations-Naht stillgelegt (kein Netz, nicht Gegenstand dieser Tests).
func neueAnmeldungBeobachte(t *testing.T, antwort error) chan neueAnmeldungVersand {
	t.Helper()
	log.SetOutput(io.Discard)
	t.Cleanup(func() { log.SetOutput(os.Stderr) })

	origVerify := sendVerificationMailFn
	sendVerificationMailFn = func(mail.MailConfig, string, mail.Mail) error { return nil }

	ch := make(chan neueAnmeldungVersand, 16)
	orig := sendNewUserMailFn
	sendNewUserMailFn = func(_, _ mail.MailConfig, to string, msg mail.Mail) error {
		select {
		case ch <- neueAnmeldungVersand{to: to, msg: msg}:
		default:
		}
		return antwort
	}
	t.Cleanup(func() {
		newUserNoticeWG.Wait()
		sendNewUserMailFn = orig
		sendVerificationMailFn = origVerify
	})
	return ch
}

// neueAnmeldungMails wartet alle Versand-Goroutinen ab und liefert die
// aufgefangenen Mails.
func neueAnmeldungMails(ch chan neueAnmeldungVersand) []neueAnmeldungVersand {
	newUserNoticeWG.Wait()
	var out []neueAnmeldungVersand
	for {
		select {
		case v := <-ch:
			out = append(out, v)
		default:
			return out
		}
	}
}

// neueAnmeldungGenauEine prüft: genau eine Mail, an die Betreiber-Adresse,
// Betreff nennt den Weg, Plain- und HTML-Teil nennen Kennung und Adresse.
func neueAnmeldungGenauEine(t *testing.T, ac string, ch chan neueAnmeldungVersand, way, uid, adresse string) neueAnmeldungVersand {
	t.Helper()
	mails := neueAnmeldungMails(ch)
	if len(mails) != 1 {
		t.Fatalf("%s: genau eine Betreiber-Mail erwartet, aufgefangen: %d", ac, len(mails))
	}
	m := mails[0]
	if m.to != neueAnmeldungPO {
		t.Errorf("%s: Empfänger muss die Betreiber-Adresse %q sein, ist %q", ac, neueAnmeldungPO, m.to)
	}
	wantSubject := "Gregor 20 — Neue Anmeldung (" + way + ")"
	if m.msg.Subject != wantSubject {
		t.Errorf("%s: Betreff erwartet %q, ist %q", ac, wantSubject, m.msg.Subject)
	}
	for name, body := range map[string]string{"PlainBody": m.msg.PlainBody, "HTMLBody": m.msg.HTMLBody} {
		if !strings.Contains(body, uid) {
			t.Errorf("%s: %s nennt die Kennung %q nicht: %q", ac, name, uid, body)
		}
		if !strings.Contains(body, adresse) {
			t.Errorf("%s: %s nennt die Adresse %q nicht: %q", ac, name, adresse, body)
		}
		if !strings.Contains(body, way) {
			t.Errorf("%s: %s nennt den Anmeldeweg %q nicht: %q", ac, name, way, body)
		}
	}
	return m
}

func neueAnmeldungKeine(t *testing.T, ac string, ch chan neueAnmeldungVersand) {
	t.Helper()
	if mails := neueAnmeldungMails(ch); len(mails) != 0 {
		t.Errorf("%s: keine Betreiber-Mail erwartet, aufgefangen: %d (%+v)", ac, len(mails), mails[0].msg.Subject)
	}
}

func neueAnmeldungRegistrieren(s *store.Store, cfg config.Config, inv *store.InviteStore, body string) *httptest.ResponseRecorder {
	w := httptest.NewRecorder()
	RegisterHandlerWithInvites(s, bcrypt.MinCost, cfg, inv).ServeHTTP(w,
		httptest.NewRequest(http.MethodPost, "/api/auth/register", strings.NewReader(body)))
	return w
}

func neueAnmeldungID(t *testing.T, ac string, w *httptest.ResponseRecorder) string {
	t.Helper()
	var resp struct {
		ID string `json:"id"`
	}
	if err := json.Unmarshal(w.Body.Bytes(), &resp); err != nil || resp.ID == "" {
		t.Fatalf("%s: Antwort ohne id: %s", ac, w.Body.String())
	}
	return resp.ID
}

// --- AC-1 --------------------------------------------------------------------

func TestNewUserNotice_AC1_PasswortRegistrierungMeldetGenauEinmal(t *testing.T) {
	s := newTestStore(t)
	ch := neueAnmeldungBeobachte(t, nil)
	const adresse = "nu3602-ac1@beispiel.de"

	w := neueAnmeldungRegistrieren(s, neueAnmeldungCfg(), nil,
		`{"password":"`+anmeldeWort3602+`","email":"`+adresse+`","language":"en"}`)
	if w.Code != http.StatusCreated {
		t.Fatalf("AC-1: Registrierung erwartet 201, bekommen %d: %s", w.Code, w.Body.String())
	}
	uid := neueAnmeldungID(t, "AC-1", w)
	m := neueAnmeldungGenauEine(t, "AC-1", ch, "Passwort", uid, adresse)
	if strings.Contains(m.msg.PlainBody, "nicht gesetzt") {
		t.Errorf("AC-1: Sprache war gesetzt, die Mail darf kein „nicht gesetzt“ zeigen: %q", m.msg.PlainBody)
	}
	if !strings.Contains(m.msg.PlainBody, time.Now().Format("02.01.2006")) {
		t.Errorf("AC-1: Zeitpunkt (heutiges Datum) fehlt in der Mail: %q", m.msg.PlainBody)
	}
}

// --- AC-2 --------------------------------------------------------------------

func TestNewUserNotice_AC2_EinladungErgibtWegPasswortMitEinladung(t *testing.T) {
	s := newTestStore(t)
	ch := neueAnmeldungBeobachte(t, nil)
	inv := store.NewInviteStore(s.DataDir)
	_, token, err := inv.Create("premium", "", "admin")
	if err != nil {
		t.Fatalf("Einladung anlegen: %v", err)
	}
	const adresse = "nu3602-ac2@beispiel.de"

	w := neueAnmeldungRegistrieren(s, neueAnmeldungCfg(), inv,
		`{"password":"`+anmeldeWort3602+`","email":"`+adresse+`","invite":"`+token+`"}`)
	if w.Code != http.StatusCreated {
		t.Fatalf("AC-2: Registrierung mit Einladung erwartet 201, bekommen %d: %s", w.Code, w.Body.String())
	}
	uid := neueAnmeldungID(t, "AC-2", w)
	neueAnmeldungGenauEine(t, "AC-2", ch, "Passwort mit Einladung", uid, adresse)
}

// --- AC-3 --------------------------------------------------------------------

func neueAnmeldungGoogle(t *testing.T, s *store.Store, sub, email string) *httptest.ResponseRecorder {
	t.Helper()
	g := googleLinkFakeGoogle(t)
	g.identitaet("code-3602", sub, email, true)
	cfg := neueAnmeldungCfg()
	cfg.GoogleClientID, cfg.GoogleClientSecret = "test-client-id", "test-secret"
	cfg.GoogleRedirectURL = "https://example.com/callback"
	w := httptest.NewRecorder()
	GoogleOAuthCallbackHandlerWithEndpoints(&cfg, s, g.userinfoURL, g.tokenURL).ServeHTTP(w, googleLinkAnfrage("code-3602"))
	return w
}

func TestNewUserNotice_AC3_GoogleNeuanlageMeldetWegGoogle(t *testing.T) {
	s := newTestStore(t)
	ch := neueAnmeldungBeobachte(t, nil)
	const sub, adresse = "sub-nu3602-ac3", "nu3602-ac3@beispiel.de"

	w := neueAnmeldungGoogle(t, s, sub, adresse)
	if w.Code != http.StatusFound {
		t.Fatalf("AC-3: Google-Callback erwartet 302, bekommen %d: %s", w.Code, w.Body.String())
	}
	u, err := s.FindUserByOAuthSub("google", sub)
	if err != nil || u == nil {
		t.Fatalf("AC-3: Neukonto mit google/%s fehlt: %v", sub, err)
	}
	neueAnmeldungGenauEine(t, "AC-3", ch, "Google", u.ID, adresse)
}

// --- AC-4 --------------------------------------------------------------------

func TestNewUserNotice_AC4_BestehendeKontenLoesenKeineMailAus(t *testing.T) {
	t.Run("google-login-bekannter-sub", func(t *testing.T) {
		s := newTestStore(t)
		ch := neueAnmeldungBeobachte(t, nil)
		const adresse, googleKennung = "nu3602-ac4a@beispiel.de", "nu3602-ac4a"
		speichereKonto(t, s, model.User{ID: "g-nu3602-ac4a", Email: adresse, MailTo: adresse,
			OAuthProvider: "google", OAuthSub: googleKennung, EmailVerifiedAt: jetztBestaetigt()})

		w := neueAnmeldungGoogle(t, s, googleKennung, adresse)
		if loc := w.Header().Get("Location"); w.Code != http.StatusFound || loc != "/" {
			t.Fatalf("AC-4: Login erwartet 302 auf \"/\", bekommen %d auf %q", w.Code, loc)
		}
		neueAnmeldungKeine(t, "AC-4/google-login", ch)
	})
	t.Run("google-verknuepfung", func(t *testing.T) {
		s := newTestStore(t)
		ch := neueAnmeldungBeobachte(t, nil)
		const adresse = "nu3602-ac4b@beispiel.de"
		speichereKonto(t, s, model.User{ID: "wanderer-nu3602-ac4b", Email: adresse, MailTo: adresse,
			PasswordHash: googleLinkPasswortHash(t), EmailVerifiedAt: jetztBestaetigt()})

		w := neueAnmeldungGoogle(t, s, "sub-nu3602-ac4b", adresse)
		if loc := w.Header().Get("Location"); w.Code != http.StatusFound || loc != "/" {
			t.Fatalf("AC-4: Verknüpfung erwartet 302 auf \"/\", bekommen %d auf %q", w.Code, loc)
		}
		if n := kontenAnzahl(t, s); n != 1 {
			t.Fatalf("AC-4: Verknüpfung darf kein Neukonto anlegen, %d Konten", n)
		}
		neueAnmeldungKeine(t, "AC-4/google-verknuepfung", ch)
	})
	t.Run("google-uebernahme", func(t *testing.T) {
		s := newTestStore(t)
		ch := neueAnmeldungBeobachte(t, nil)
		const adresse = "nu3602-ac4c@beispiel.de"
		speichereKonto(t, s, model.User{ID: "offen-nu3602-ac4c", Email: adresse, MailTo: adresse})

		w := neueAnmeldungGoogle(t, s, "sub-nu3602-ac4c", adresse)
		if loc := w.Header().Get("Location"); w.Code != http.StatusFound || loc != "/" {
			t.Fatalf("AC-4: Übernahme erwartet 302 auf \"/\", bekommen %d auf %q", w.Code, loc)
		}
		if n := kontenAnzahl(t, s); n != 1 {
			t.Fatalf("AC-4: Übernahme darf kein Neukonto anlegen, %d Konten", n)
		}
		neueAnmeldungKeine(t, "AC-4/google-uebernahme", ch)
	})
	t.Run("e-mail-code-bestehendes-konto", func(t *testing.T) {
		t.Cleanup(ResetOTPStoreForTest)
		s := newTestStore(t)
		ch := neueAnmeldungBeobachte(t, nil)
		const adresse = "nu3602-ac4d@beispiel.de"
		speichereKonto(t, s, model.User{ID: "wanderer-nu3602-ac4d", Email: adresse, MailTo: adresse,
			EmailVerifiedAt: jetztBestaetigt()})

		code := anfordern(t, s, eindeutigCfg(), adresse)
		cfg := neueAnmeldungCfg()
		w := einloesen(s, &cfg, adresse, code)
		if w.Code != http.StatusOK || angemeldetesKonto(w) != "wanderer-nu3602-ac4d" {
			t.Fatalf("AC-4: E-Mail-Code-Login erwartet 200 im Bestandskonto, bekommen %d: %s", w.Code, w.Body.String())
		}
		neueAnmeldungKeine(t, "AC-4/e-mail-code", ch)
	})
}

// --- AC-5 --------------------------------------------------------------------

func TestNewUserNotice_AC5_PasskeyRegistrierungMeldetWegPasskey(t *testing.T) {
	s := newTestStore(t)
	ch := neueAnmeldungBeobachte(t, nil)
	rpID, origin := "localhost", "http://localhost"
	wa := passkeytest.NewWebAuthn(t, rpID, origin)
	cs := NewChallengeStore()
	const adresse = "nu3602-ac5@beispiel.de"

	bw := httptest.NewRecorder()
	PasskeyRegisterPublicBeginHandler(s, wa, cs).ServeHTTP(bw, httptest.NewRequest(http.MethodPost,
		"/api/auth/passkey/register/public/begin", strings.NewReader(`{"email":"`+adresse+`"}`)))
	if bw.Code != http.StatusOK {
		t.Fatalf("AC-5 begin: erwartet 200, bekommen %d: %s", bw.Code, bw.Body.String())
	}
	var begin struct {
		PublicKey struct {
			Challenge string `json:"challenge"`
		} `json:"publicKey"`
	}
	if err := json.Unmarshal(bw.Body.Bytes(), &begin); err != nil {
		t.Fatalf("AC-5 begin decode: %v", err)
	}
	uid := passkeyBeginKontoID(t, bw.Body.Bytes())

	auth := passkeytest.NewAuthenticator(t, rpID, origin)
	fw := httptest.NewRecorder()
	PasskeyRegisterPublicFinishHandler(s, wa, cs, eindeutigSecret, neueAnmeldungCfg()).ServeHTTP(fw,
		httptest.NewRequest(http.MethodPost, "/api/auth/passkey/register/public/finish",
			strings.NewReader(string(auth.MakeAttestationResponse(t, begin.PublicKey.Challenge)))))
	if fw.Code != http.StatusCreated {
		t.Fatalf("AC-5 finish: erwartet 201, bekommen %d: %s", fw.Code, fw.Body.String())
	}
	neueAnmeldungGenauEine(t, "AC-5", ch, "Passkey", uid, adresse)
}

// --- AC-6 --------------------------------------------------------------------

func TestNewUserNotice_AC6_EMailCodeNeuanlageMeldetWegEMailCode(t *testing.T) {
	t.Cleanup(ResetOTPStoreForTest)
	s := newTestStore(t)
	ch := neueAnmeldungBeobachte(t, nil)
	const adresse = "nu3602-ac6@beispiel.de"

	code := anfordern(t, s, eindeutigCfg(), adresse)
	cfg := neueAnmeldungCfg()
	w := einloesen(s, &cfg, adresse, code)
	if w.Code != http.StatusOK || !hatSessionCookie(w) {
		t.Fatalf("AC-6: Einlösen erwartet 200 mit Session-Cookie, bekommen %d: %s", w.Code, w.Body.String())
	}
	uid := angemeldetesKonto(w)
	if !strings.HasPrefix(uid, "m-") {
		t.Fatalf("AC-6: Neukonto mit Präfix m- erwartet, bekommen %q", uid)
	}
	neueAnmeldungGenauEine(t, "AC-6", ch, "E-Mail-Code", uid, adresse)
}

// --- AC-7 --------------------------------------------------------------------

func TestNewUserNotice_AC7_TestkontoLoestKeineMailAus(t *testing.T) {
	s := newTestStore(t)
	ch := neueAnmeldungBeobachte(t, nil)
	cfg := neueAnmeldungCfg()
	cfg.Env = "staging" // is_test_user ist nur im Staging/Fixture-Modus erlaubt (#2961)

	w := neueAnmeldungRegistrieren(s, cfg, nil,
		`{"username":"nu3602-probekonto","password":"`+anmeldeWort3602+`","email":"nu3602-ac7@beispiel.de","is_test_user":true}`)
	if w.Code != http.StatusCreated {
		t.Fatalf("AC-7: Testkonto-Registrierung erwartet 201, bekommen %d: %s", w.Code, w.Body.String())
	}
	if u := ladeKonto(t, s, "nu3602-probekonto"); !model.IsTestAccount(u) {
		t.Fatalf("AC-7: Fixture fehlerhaft — Konto ist kein Testkonto")
	}
	neueAnmeldungKeine(t, "AC-7", ch)
}

// --- AC-8 --------------------------------------------------------------------

func TestNewUserNotice_AC8_VerdraengungErgibtGenauEineMail(t *testing.T) {
	s := newTestStore(t)
	ch := neueAnmeldungBeobachte(t, nil)
	const adresse = "nu3602-ac8@beispiel.de"
	jetzt := time.Now()
	unbestaetigteAnmeldung(t, s, "u-nu3602-vorweg", adresse, jetzt, jetzt.Add(24*time.Hour))

	w := neueAnmeldungRegistrieren(s, neueAnmeldungCfg(), nil,
		`{"password":"`+anmeldeWort3602+`","email":"`+adresse+`"}`)
	if w.Code != http.StatusCreated {
		t.Fatalf("AC-8: Registrierung über unbestätigtes Konto erwartet 201, bekommen %d: %s", w.Code, w.Body.String())
	}
	uid := neueAnmeldungID(t, "AC-8", w)
	if uid == "u-nu3602-vorweg" {
		t.Fatalf("AC-8: Neukonto erwartet, bekommen die verdrängte Kennung")
	}
	m := neueAnmeldungGenauEine(t, "AC-8", ch, "Passwort", uid, adresse)
	if strings.Contains(m.msg.PlainBody, "u-nu3602-vorweg") {
		t.Errorf("AC-8: die Mail darf das verdrängte Konto nicht nennen: %q", m.msg.PlainBody)
	}
}

// --- AC-9 --------------------------------------------------------------------

func TestNewUserNotice_AC9_FehlendeKonfigurationOderVersandfehlerBrechenNichtAb(t *testing.T) {
	t.Run("po-email-leer", func(t *testing.T) {
		s := newTestStore(t)
		ch := neueAnmeldungBeobachte(t, nil)
		cfg := neueAnmeldungCfg()
		cfg.PoEmail = ""
		w := neueAnmeldungRegistrieren(s, cfg, nil, `{"password":"`+anmeldeWort3602+`","email":"nu3602-ac9a@beispiel.de"}`)
		if w.Code != http.StatusCreated {
			t.Fatalf("AC-9: Registrierung erwartet 201, bekommen %d: %s", w.Code, w.Body.String())
		}
		neueAnmeldungID(t, "AC-9", w)
		neueAnmeldungKeine(t, "AC-9/po-email-leer", ch)
	})
	t.Run("smtp-host-leer", func(t *testing.T) {
		s := newTestStore(t)
		ch := neueAnmeldungBeobachte(t, nil)
		cfg := neueAnmeldungCfg()
		cfg.SMTPHost, cfg.SMTPPort = "", 0
		w := neueAnmeldungRegistrieren(s, cfg, nil, `{"password":"`+anmeldeWort3602+`","email":"nu3602-ac9b@beispiel.de"}`)
		if w.Code != http.StatusCreated {
			t.Fatalf("AC-9: Registrierung erwartet 201, bekommen %d: %s", w.Code, w.Body.String())
		}
		neueAnmeldungID(t, "AC-9", w)
		neueAnmeldungKeine(t, "AC-9/smtp-host-leer", ch)
	})
	t.Run("versandfehler-log-ohne-klartext-adresse", func(t *testing.T) {
		s := newTestStore(t)
		ch := neueAnmeldungBeobachte(t, errors.New("550 mailbox unavailable: <"+neueAnmeldungPO+">"))
		mitschnitt := googleLinkMitschnitt(t) // nach neueAnmeldungBeobachte, damit nicht überschrieben
		w := neueAnmeldungRegistrieren(s, neueAnmeldungCfg(), nil, `{"password":"`+anmeldeWort3602+`","email":"nu3602-ac9c@beispiel.de"}`)
		if w.Code != http.StatusCreated {
			t.Fatalf("AC-9: Registrierung trotz Versandfehler erwartet 201, bekommen %d: %s", w.Code, w.Body.String())
		}
		neueAnmeldungID(t, "AC-9", w)
		if n := len(neueAnmeldungMails(ch)); n != 1 {
			t.Fatalf("AC-9: der Versand muss genau einmal versucht worden sein, Versuche: %d", n)
		}
		if strings.Contains(mitschnitt.String(), neueAnmeldungPO) {
			t.Errorf("AC-9: Fehlerlog nennt die Betreiber-Adresse im Klartext: %q", mitschnitt.String())
		}
	})
}

// --- AC-10 -------------------------------------------------------------------

// AC-10: Die Registrierung kennt nur einen Fehlerpfad NACH dem Schreiben mit
// Rücknahme: die scheiternde Kontoanlage (createUserFn, bestehende Naht aus
// #2961) — ProvisionUserDirs-Fehler werden im Register-Handler nicht
// ausgewertet. Mit vorhandenem unbestätigtem Konto läuft zusätzlich die
// Verdrängung samt Rücknahme.
func TestNewUserNotice_AC10_ZurueckgerollteAnlageMeldetNichts(t *testing.T) {
	s := newTestStore(t)
	ch := neueAnmeldungBeobachte(t, nil)
	const adresse = "nu3602-ac10@beispiel.de"
	jetzt := time.Now()
	unbestaetigteAnmeldung(t, s, "u-nu3602-zurueck", adresse, jetzt, jetzt.Add(24*time.Hour))
	orig := createUserFn
	createUserFn = func(*store.Store, model.User) error { return errors.New("platte voll") }
	t.Cleanup(func() { createUserFn = orig })

	w := neueAnmeldungRegistrieren(s, neueAnmeldungCfg(), nil, `{"password":"`+anmeldeWort3602+`","email":"`+adresse+`"}`)
	if w.Code != http.StatusInternalServerError {
		t.Fatalf("AC-10: scheiternde Anlage erwartet 500, bekommen %d: %s", w.Code, w.Body.String())
	}
	neueAnmeldungKeine(t, "AC-10", ch)
}

// --- AC-11 -------------------------------------------------------------------

func TestNewUserNotice_AC11_ZweiAnmeldungenTragenJeEigeneKennung(t *testing.T) {
	s := newTestStore(t)
	ch := neueAnmeldungBeobachte(t, nil)
	const adresseA, adresseB = "nu3602-ac11a@beispiel.de", "nu3602-ac11b@beispiel.de"
	cfg := neueAnmeldungCfg()

	wA := neueAnmeldungRegistrieren(s, cfg, nil, `{"password":"`+anmeldeWort3602+`","email":"`+adresseA+`"}`)
	wB := neueAnmeldungRegistrieren(s, cfg, nil, `{"password":"`+anmeldeWort3602+`","email":"`+adresseB+`"}`)
	if wA.Code != http.StatusCreated || wB.Code != http.StatusCreated {
		t.Fatalf("AC-11: beide Registrierungen erwarten 201, bekommen %d und %d", wA.Code, wB.Code)
	}
	uidA, uidB := neueAnmeldungID(t, "AC-11", wA), neueAnmeldungID(t, "AC-11", wB)

	mails := neueAnmeldungMails(ch)
	if len(mails) != 2 {
		t.Fatalf("AC-11: zwei Betreiber-Mails erwartet, aufgefangen: %d", len(mails))
	}
	gefunden := map[string]bool{}
	for _, m := range mails {
		body := m.msg.PlainBody + m.msg.HTMLBody
		switch {
		case strings.Contains(body, uidA) && strings.Contains(body, adresseA):
			if strings.Contains(body, uidB) || strings.Contains(body, adresseB) {
				t.Errorf("AC-11: Mail für %s nennt auch das andere Konto", uidA)
			}
			gefunden[uidA] = true
		case strings.Contains(body, uidB) && strings.Contains(body, adresseB):
			if strings.Contains(body, uidA) || strings.Contains(body, adresseA) {
				t.Errorf("AC-11: Mail für %s nennt auch das andere Konto", uidB)
			}
			gefunden[uidB] = true
		default:
			t.Errorf("AC-11: Mail ohne passendes Paar Kennung/Adresse: %q", m.msg.PlainBody)
		}
	}
	if !gefunden[uidA] || !gefunden[uidB] {
		t.Errorf("AC-11: je eine Mail für %s und %s erwartet, gefunden: %v", uidA, uidB, gefunden)
	}
}

// --- AC-12 -------------------------------------------------------------------

func TestNewUserNotice_AC12_KeinGeheimnisLeereSpracheUndEscaping(t *testing.T) {
	s := newTestStore(t)
	ch := neueAnmeldungBeobachte(t, nil)
	const passwort = "Geheim-3602-<pw>"
	const adresse = "o'brien+nu3602@beispiel.de"

	w := neueAnmeldungRegistrieren(s, neueAnmeldungCfg(), nil,
		`{"password":"`+passwort+`","email":"`+adresse+`"}`)
	if w.Code != http.StatusCreated {
		t.Fatalf("AC-12: Registrierung erwartet 201, bekommen %d: %s", w.Code, w.Body.String())
	}
	uid := neueAnmeldungID(t, "AC-12", w)
	mails := neueAnmeldungMails(ch)
	if len(mails) != 1 {
		t.Fatalf("AC-12: genau eine Betreiber-Mail erwartet, aufgefangen: %d", len(mails))
	}
	m := mails[0].msg
	hash := ladeKonto(t, s, uid).PasswordHash
	for name, body := range map[string]string{"Betreff": m.Subject, "PlainBody": m.PlainBody, "HTMLBody": m.HTMLBody} {
		if strings.Contains(body, passwort) || strings.Contains(body, "Geheim-3602") {
			t.Errorf("AC-12: %s enthält das Passwort", name)
		}
		if hash == "" || strings.Contains(body, hash) || strings.Contains(body, "$2a$") || strings.Contains(body, "$2b$") {
			t.Errorf("AC-12: %s enthält einen Passwort-Hash (oder Fixture ohne Hash)", name)
		}
	}
	for name, body := range map[string]string{"PlainBody": m.PlainBody, "HTMLBody": m.HTMLBody} {
		if !strings.Contains(body, "nicht gesetzt") {
			t.Errorf("AC-12: %s muss die leere Sprache als „nicht gesetzt“ zeigen: %q", name, body)
		}
	}
	if !strings.Contains(m.PlainBody, adresse) {
		t.Errorf("AC-12: PlainBody muss die Adresse unverändert nennen: %q", m.PlainBody)
	}
	if strings.Contains(m.HTMLBody, adresse) || !strings.Contains(m.HTMLBody, "o&#39;brien+nu3602@beispiel.de") {
		t.Errorf("AC-12: HTMLBody muss die Adresse HTML-escaped enthalten: %q", m.HTMLBody)
	}
}

// --- Adversary-Finding F002: Anmeldung wartet nie auf den Versand -----------

// Die Naht blockiert, bis der Test sie freigibt. Die Registrierung muss ihre
// 201-Antwort liefern, WÄHREND der Versand noch hängt. Der Versand-Timeout
// liegt bewusst weit über der Wartefrist des Tests, damit ein synchroner
// Versand nicht durch den Timeout „gerettet“ wird.
func TestNewUserNotice_AnmeldungWartetNichtAufVersand(t *testing.T) {
	s := newTestStore(t)
	neueAnmeldungBeobachte(t, nil)

	origTimeout := newUserMailTimeout
	newUserMailTimeout = time.Minute
	betreten := make(chan struct{}, 1)
	freigabe := make(chan struct{})
	var freigegeben bool
	freigeben := func() {
		if !freigegeben {
			freigegeben = true
			close(freigabe)
		}
	}
	sendNewUserMailFn = func(_, _ mail.MailConfig, _ string, _ mail.Mail) error {
		select {
		case betreten <- struct{}{}:
		default:
		}
		<-freigabe
		return nil
	}
	// Läuft vor dem Cleanup von neueAnmeldungBeobachte (LIFO): erst freigeben,
	// dann wartet jenes auf die WaitGroup und stellt die Naht wieder her.
	t.Cleanup(func() {
		freigeben()
		newUserNoticeWG.Wait()
		newUserMailTimeout = origTimeout
	})

	antwort := make(chan *httptest.ResponseRecorder, 1)
	go func() {
		antwort <- neueAnmeldungRegistrieren(s, neueAnmeldungCfg(), nil,
			`{"password":"`+anmeldeWort3602+`","email":"nu3602-f002@beispiel.de"}`)
	}()

	var w *httptest.ResponseRecorder
	select {
	case w = <-antwort:
	case <-time.After(5 * time.Second):
		t.Fatalf("F002: Registrierung wartet auf den blockierten Versand der Betreiber-Mail")
	}
	if w.Code != http.StatusCreated {
		t.Fatalf("F002: Registrierung erwartet 201, bekommen %d: %s", w.Code, w.Body.String())
	}
	neueAnmeldungID(t, "F002", w)
	select {
	case <-betreten:
	case <-time.After(5 * time.Second):
		t.Fatalf("F002: Versand der Betreiber-Mail wurde nie angestoßen")
	}
	freigeben()
	newUserNoticeWG.Wait()
}
