package handler

// TDD RED — Issue #3652 (Epic #3584), AC-5: eine bestaetigte Handynummer wird
// NIE als Garmin-Rueckadresse gelernt.
// Spec: docs/specs/modules/feat_3652_sms_befehlseingang.md (AC-5, Go-Sperre
// `verified_phone`).
//
// Hintergrund: Normale SMS (Handy) und Premium-SMS (Garmin) kommen ueber
// dieselbe seven.io-Dienstnummer herein. Schickt ein Nutzer von seiner
// BESTAETIGTEN Handynummer eine Nachricht, die zufaellig (oder absichtlich)
// einen gueltigen Verknuepfungscode enthaelt, darf der Lern-Endpunkt die
// Handynummer nicht als `premium_sms_reply_to` speichern — sonst ueberschriebe
// sie die Garmin-Rueckadresse und Satelliten-Antworten gingen ans Handy.
//
// Vertrag (Spec, Implementation Details "Go"):
//   From (normalisiert) == SmsVerifiedNumber (normalisiert) IRGENDEINES
//   Kontos -> HTTP 409, Antwortkoerper {"status":"skipped","reason":"verified_phone"},
//   kein Schreiben (auch nicht mit gueltigem Code).
//
// Bewusst der WIRE-STRING "verified_phone" statt einer noch nicht
// existierenden Konstante — sonst waere der RED-Beleg ein Uebersetzungsfehler
// statt eines Verhaltensbeweises (Lehre aus #2154/#2328).
//
// Gemessen wird an der echten user.json (Byte-Vergleich vorher/nachher) im
// echten Store auf einem temporaeren Verzeichnis — kein Mock.
//
// Rufnummern sind erfunden (491700036520x).

import (
	"bytes"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"testing"
	"time"

	"github.com/henemm/gregor-api/internal/model"
	"github.com/henemm/gregor-api/internal/store"
)

const (
	verifiedHandyAnna = "+4917000365205" // so legt sms_verify.go SmsTo/SmsVerifiedNumber ab
	verifiedHandyBert = "+4917000365206"
	// Absender im seven.io-Journal: ohne "+" (Beleg #1676 S1).
	journalFromAnna = "4917000365205"
	journalFromBert = "4917000365206"
	// Bisherige, frisch gelernte Garmin-Rueckadresse von Anna.
	garminReplyAnna = "4917000365299"
	// Eine Nummer, die bei KEINEM Konto bestaetigt ist.
	unverifiedGarmin = "4917000365277"

	linkCode3652Anna = "XXABCDE234"
)

func freshReplyAt() *time.Time {
	t := time.Now().UTC().Add(-time.Hour)
	return &t
}

// annaMitGarminUndHandy: Premium-Konto mit bestaetigter Handynummer,
// gespeicherter (frischer) Garmin-Rueckadresse und gueltigem Verknuepfungscode.
func annaMitGarminUndHandy(t *testing.T) (*store.Store, http.HandlerFunc, func() []byte) {
	t.Helper()
	s := learnTestStore(t)
	mustSaveUser(t, s, model.User{
		ID: "premium-anna", Tier: "premium",
		SmsTo: verifiedHandyAnna, SmsVerifiedNumber: verifiedHandyAnna,
		PremiumSmsReplyTo: garminReplyAnna, PremiumSmsReplyAt: freshReplyAt(),
	})
	mustSaveUser(t, s, model.User{
		ID: "standard-bert", Tier: "standard",
		SmsTo: verifiedHandyBert, SmsVerifiedNumber: verifiedHandyBert,
	})
	mustSaveLinkCode(t, s, "premium-anna", linkCode3652Anna)
	return s, PostPremiumSmsLearnHandler(s, NewPremiumSmsRateLimiter(5)),
		func() []byte { return readUserJSON2154(t, s, "premium-anna") }
}

func assertVerifiedPhoneRejection(t *testing.T, rr *httptest.ResponseRecorder, kontext string) {
	t.Helper()
	if rr.Code != http.StatusConflict {
		t.Fatalf("AC-5 (%s): erwartet HTTP 409, bekam %d, body=%s", kontext, rr.Code, rr.Body.String())
	}
	resp := learnResponseBody(t, rr)
	if resp["reason"] != "verified_phone" {
		t.Errorf("AC-5 (%s): erwartet Ablehnungsgrund \"verified_phone\", bekam %v (body=%s)",
			kontext, resp["reason"], rr.Body.String())
	}
}

// AC-5 Kernfall: Code-Nachricht von der EIGENEN bestaetigten Handynummer.
// Heute: gueltiger Code -> 200 und die Handynummer ueberschreibt die
// Garmin-Rueckadresse.
func TestVerifiedPhoneWithValidCodeIsNotLearned(t *testing.T) {
	_, h, snapshot := annaMitGarminUndHandy(t)
	before := snapshot()

	rr := httptest.NewRecorder()
	h(rr, newLearnRequest("127.0.0.1:54321", map[string]any{
		"from": journalFromAnna, "code": linkCode3652Anna,
	}))

	assertVerifiedPhoneRejection(t, rr, "eigene Handynummer mit gueltigem Code")
	if after := snapshot(); !bytes.Equal(before, after) {
		t.Errorf("AC-5: die user.json von Anna darf sich NICHT aendern (bisherige "+
			"Rueckadresse %s bleibt).\nvorher:  %s\nnachher: %s", garminReplyAnna, before, after)
	}
}

// AC-5 "irgendeines Kontos": die Nummer ist bei einem ANDEREN Konto (Bert,
// Standard-Tarif, kein Premium-Kandidat) bestaetigt; Anna's Code wird von
// dieser Nummer geschickt. Auch das darf Anna's Rueckadresse nicht kippen.
func TestVerifiedPhoneOfOtherAccountIsNotLearned(t *testing.T) {
	_, h, snapshot := annaMitGarminUndHandy(t)
	before := snapshot()

	rr := httptest.NewRecorder()
	h(rr, newLearnRequest("127.0.0.1:54321", map[string]any{
		"from": journalFromBert, "code": linkCode3652Anna,
	}))

	assertVerifiedPhoneRejection(t, rr, "Handynummer eines anderen Kontos")
	if after := snapshot(); !bytes.Equal(before, after) {
		t.Errorf("AC-5: die bestaetigte Handynummer eines anderen Kontos darf nie als "+
			"Rueckadresse gelernt werden.\nvorher:  %s\nnachher: %s", before, after)
	}
}

// AC-5 Normalform: gleiche Nummer in anderer Schreibweise ("+49..." im
// Journal, "0049..." usw.) ist derselbe Absender (ADR-0116, Normalform).
func TestVerifiedPhoneMatchesInNormalForm(t *testing.T) {
	_, h, snapshot := annaMitGarminUndHandy(t)
	before := snapshot()

	for _, from := range []string{"+" + journalFromAnna, "00" + journalFromAnna} {
		rr := httptest.NewRecorder()
		h(rr, newLearnRequest("127.0.0.1:54321", map[string]any{
			"from": from, "code": linkCode3652Anna,
		}))
		assertVerifiedPhoneRejection(t, rr, "Schreibweise "+from)
	}
	if after := snapshot(); !bytes.Equal(before, after) {
		t.Errorf("AC-5: keine Schreibweise der Handynummer darf gelernt werden.\nvorher:  %s\nnachher: %s",
			before, after)
	}
}

// AC-5 Trockenlauf: auch der Dry-Run meldet die Sperre statt "would_learn".
func TestVerifiedPhoneDryRunDoesNotReportWouldLearn(t *testing.T) {
	_, h, snapshot := annaMitGarminUndHandy(t)
	before := snapshot()

	rr := httptest.NewRecorder()
	h(rr, newLearnRequest("127.0.0.1:54321", map[string]any{
		"from": journalFromAnna, "code": linkCode3652Anna, "dry_run": true,
	}))
	resp := learnResponseBody(t, rr)
	if resp["outcome"] == "would_learn" {
		t.Errorf("AC-5: der Trockenlauf darf fuer eine bestaetigte Handynummer kein "+
			"\"would_learn\" melden, body=%s", rr.Body.String())
	}
	if after := snapshot(); !bytes.Equal(before, after) {
		t.Errorf("AC-5: Trockenlauf darf nie schreiben.\nvorher:  %s\nnachher: %s", before, after)
	}
}

// Regression (heute GRUEN, bleibt GRUEN): eine NICHT bestaetigte Nummer mit
// gueltigem Code wird weiterhin gelernt — die Sperre darf den Garmin-Weg
// nicht pauschal schliessen (AC-15).
func TestVerifiedPhoneRegression_UnverifiedNumberWithCodeStillLearned(t *testing.T) {
	s, h, _ := annaMitGarminUndHandy(t)

	rr := httptest.NewRecorder()
	h(rr, newLearnRequest("127.0.0.1:54321", map[string]any{
		"from": unverifiedGarmin, "code": linkCode3652Anna,
	}))
	if rr.Code != http.StatusOK {
		t.Fatalf("AC-15 Regression: nicht bestaetigte Nummer mit gueltigem Code muss "+
			"weiter gelernt werden, bekam %d, body=%s", rr.Code, rr.Body.String())
	}
	if got := mustLoadUser(t, s, "premium-anna").PremiumSmsReplyTo; got != unverifiedGarmin {
		t.Errorf("AC-15 Regression: erwartet Rueckadresse %q, bekam %q", unverifiedGarmin, got)
	}
}

// F012 (Adversary): ist die user.json EINES Kontos nicht lesbar, kann der
// Endpunkt nicht wissen, ob die Nummer dort die bestaetigte Handynummer ist.
// Fail-closed nur fuers Lernen: 409 "account_unreadable" (der Poll-Zeiger
// rueckt weiter, kein Stillstand des Eingangs), Rueckadresse unveraendert,
// nie still "nicht bestaetigt" annehmen.
func TestVerifiedPhoneUnreadableAccountFailsClosed(t *testing.T) {
	s, h, snapshot := annaMitGarminUndHandy(t)
	kaputt := filepath.Join(s.DataDir, "users", "kaputt-carl")
	if err := os.MkdirAll(kaputt, 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(kaputt, "user.json"), []byte("{kaputt"), 0o644); err != nil {
		t.Fatal(err)
	}
	before := snapshot()

	rr := httptest.NewRecorder()
	h(rr, newLearnRequest("127.0.0.1:54321", map[string]any{
		"from": unverifiedGarmin, "code": linkCode3652Anna,
	}))

	if rr.Code != http.StatusConflict {
		t.Errorf("F012: unlesbares Konto -> 409 (nicht gelernt, kein 5xx-Stillstand), bekam %d, body=%s",
			rr.Code, rr.Body.String())
	}
	if resp := learnResponseBody(t, rr); resp["reason"] != "account_unreadable" {
		t.Errorf("F012: erwartet reason account_unreadable, body=%s", rr.Body.String())
	}
	if after := snapshot(); !bytes.Equal(before, after) {
		t.Errorf("F012: bei unlesbarem Konto darf nichts gelernt werden.\nvorher:  %s\nnachher: %s",
			before, after)
	}
	if _, err := s.IsVerifiedSmsNumber(unverifiedGarmin); err == nil {
		t.Errorf("F012: IsVerifiedSmsNumber muss den Lesefehler melden, nicht schlucken")
	}
}
