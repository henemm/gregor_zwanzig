package mail

// TDD RED — Issue #3602 AC-12: Aufbau der Betreiber-Mail „Neue Anmeldung“.
// Spec: docs/specs/modules/neue_anmeldung_betreiber_mail.md
//
// KEINE Mocks: echter Aufruf von BuildNewUserMail, echte Bodies.
// Vertrag: BuildNewUserMail(userID, email, way, lang string, at time.Time) Mail

import (
	"strings"
	"testing"
	"time"

	"github.com/henemm/gregor-api/internal/i18n"
)

func TestNewUserMail_AC12_BetreffFelderUndSprache(t *testing.T) {
	at := time.Date(2026, 11, 30, 12, 0, 0, 0, time.UTC)
	m := BuildNewUserMail("u-1a2b3c4d", "wanderer@beispiel.de", "Passkey", "en", at)

	if m.Subject != "Gregor 20 — Neue Anmeldung (Passkey)" {
		t.Errorf("Betreff falsch: %q", m.Subject)
	}
	if m.Lang != i18n.De {
		t.Errorf("Betreiber-Mail muss deutsch sein (ADR-0104), Lang=%v", m.Lang)
	}
	for name, body := range map[string]string{"PlainBody": m.PlainBody, "HTMLBody": m.HTMLBody} {
		for _, want := range []string{"u-1a2b3c4d", "wanderer@beispiel.de", "Passkey", "en", "30.11.2026"} {
			if !strings.Contains(body, want) {
				t.Errorf("%s: %q fehlt: %q", name, want, body)
			}
		}
		if strings.Contains(body, "nicht gesetzt") {
			t.Errorf("%s: Sprache und Adresse sind gesetzt, „nicht gesetzt“ darf nicht erscheinen: %q", name, body)
		}
	}
}

func TestNewUserMail_AC12_LeereWerteUndEscaping(t *testing.T) {
	at := time.Date(2026, 11, 30, 12, 0, 0, 0, time.UTC)
	m := BuildNewUserMail("u-<script>alert(1)</script>", "", "E-Mail-Code", "", at)

	if m.Subject != "Gregor 20 — Neue Anmeldung (E-Mail-Code)" {
		t.Errorf("Betreff falsch: %q", m.Subject)
	}
	for name, body := range map[string]string{"PlainBody": m.PlainBody, "HTMLBody": m.HTMLBody} {
		// Sprache UND Adresse leer → beide als „nicht gesetzt“.
		if n := strings.Count(body, "nicht gesetzt"); n < 2 {
			t.Errorf("%s: leere Sprache und leere Adresse müssen je als „nicht gesetzt“ erscheinen (gezählt %d): %q", name, n, body)
		}
		lower := strings.ToLower(body)
		for _, verboten := range []string{"passwort:", "password", "token", "$2a$", "$2b$"} {
			if strings.Contains(lower, verboten) {
				t.Errorf("%s: enthält Geheimnis-Hinweis %q: %q", name, verboten, body)
			}
		}
	}
	if strings.Contains(m.HTMLBody, "<script>") {
		t.Errorf("HTMLBody: Kennung nicht escaped: %q", m.HTMLBody)
	}
	if !strings.Contains(m.HTMLBody, "&lt;script&gt;alert(1)&lt;/script&gt;") {
		t.Errorf("HTMLBody: escapte Kennung fehlt: %q", m.HTMLBody)
	}
	if !strings.Contains(m.PlainBody, "u-<script>alert(1)</script>") {
		t.Errorf("PlainBody: Kennung muss unverändert erscheinen: %q", m.PlainBody)
	}
}

// Adversary-Finding F001: auch Anmeldeweg und Sprache werden im HTML-Teil
// escaped (der Plain-Teil bleibt unverändert).
func TestNewUserMail_AC12_EscapingVonWegUndSprache(t *testing.T) {
	at := time.Date(2026, 11, 30, 12, 0, 0, 0, time.UTC)
	m := BuildNewUserMail("u-1a2b3c4d", "wanderer@beispiel.de", `weg<b>&"`, `lang<b>&"`, at)

	for _, roh := range []string{`weg<b>&"`, `lang<b>&"`} {
		if strings.Contains(m.HTMLBody, roh) {
			t.Errorf("HTMLBody: %q steht roh (nicht escaped) drin: %q", roh, m.HTMLBody)
		}
		if !strings.Contains(m.PlainBody, roh) {
			t.Errorf("PlainBody: %q muss unverändert erscheinen: %q", roh, m.PlainBody)
		}
	}
	for _, escaped := range []string{"weg&lt;b&gt;&amp;&#34;", "lang&lt;b&gt;&amp;&#34;"} {
		if !strings.Contains(m.HTMLBody, escaped) {
			t.Errorf("HTMLBody: escapter Wert %q fehlt: %q", escaped, m.HTMLBody)
		}
	}
}
