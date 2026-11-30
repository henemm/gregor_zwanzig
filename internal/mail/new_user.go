package mail

import (
	"fmt"
	"html"
	"time"

	"github.com/henemm/gregor-api/internal/i18n"
)

// BuildNewUserMail produces the PO notification mail for a newly created
// account (Issue #3602). Purely informational: identifier, address, sign-up
// way, language and time — never credentials. German texts, Plain+HTML,
// analog BuildTierChangeRequestMail.
// i18n-log: Betreiber-Text, bleibt deutsch (ADR-0104, Issue #3602).
func BuildNewUserMail(userID, email, way, lang string, at time.Time) Mail {
	const unset = "nicht gesetzt"
	if email == "" {
		email = unset
	}
	if lang == "" {
		lang = unset
	}
	ts := at.Format("02.01.2006 15:04")
	subject := fmt.Sprintf("Gregor 20 — Neue Anmeldung (%s)", way)
	plain := fmt.Sprintf(
		"Ein neues Nutzerkonto wurde angelegt.\n\n"+
			"Kennung: %s\n"+
			"E-Mail-Adresse: %s\n"+
			"Anmeldeweg: %s\n"+
			"Sprache: %s\n"+
			"Angelegt am: %s\n",
		userID, email, way, lang, ts,
	)
	row := `<tr><td style="padding:2px 12px 2px 0"><b>%s</b></td><td>%s</td></tr>`
	htmlBody := `<!DOCTYPE html><html><body style="font-family:sans-serif;line-height:1.5">` +
		`<p>Ein neues Nutzerkonto wurde angelegt.</p>` +
		`<table style="border-collapse:collapse">` +
		fmt.Sprintf(row, "Kennung", html.EscapeString(userID)) +
		fmt.Sprintf(row, "E-Mail-Adresse", html.EscapeString(email)) +
		fmt.Sprintf(row, "Anmeldeweg", html.EscapeString(way)) +
		fmt.Sprintf(row, "Sprache", html.EscapeString(lang)) +
		fmt.Sprintf(row, "Angelegt am", ts) +
		`</table></body></html>`
	return Mail{
		Subject:   subject,
		PlainBody: plain,
		HTMLBody:  htmlBody,
		Lang:      i18n.De,
	}
}
