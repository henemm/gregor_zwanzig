package handler

import (
	"context"
	"log"
	"strings"
	"sync"
	"time"

	"github.com/henemm/gregor-api/internal/config"
	"github.com/henemm/gregor-api/internal/mail"
	"github.com/henemm/gregor-api/internal/model"
)

// sendNewUserMailFn ist die Transportgrenze fuer die Betreiber-Mail bei
// neuer Anmeldung (Issue #3602), Muster sendTierChangeMailFn.
var sendNewUserMailFn = mail.SendWithFallback

// newUserNoticeWG zaehlt laufende Versand-Goroutinen (Tests warten darauf).
var newUserNoticeWG sync.WaitGroup

// newUserMailTimeout begrenzt die Wartezeit der Versand-Goroutine.
var newUserMailTimeout = 15 * time.Second

// notifyNewUser meldet ein frisch angelegtes Konto an cfg.PoEmail. Asynchron
// und fail-soft: die Anmeldung wartet nie, Fehler landen nur maskiert im Log.
// Testkonten und fehlende Konfiguration loesen keine Mail aus.
func notifyNewUser(cfg config.Config, u *model.User, way string) {
	if u == nil || model.IsTestAccount(u) {
		return
	}
	if cfg.PoEmail == "" || cfg.SMTPHost == "" {
		log.Printf("new-user: PO_EMAIL or SMTP not configured — no notice for %s", u.ID)
		return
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
	msg := mail.BuildNewUserMail(u.ID, u.Email, way, u.Language, time.Now())
	to, userID := cfg.PoEmail, u.ID

	newUserNoticeWG.Add(1)
	go func() {
		defer newUserNoticeWG.Done()
		ctx, cancel := context.WithTimeout(context.Background(), newUserMailTimeout)
		defer cancel()
		done := make(chan error, 1)
		go func() { done <- sendNewUserMailFn(mailCfg, fallbackCfg, to, msg) }()
		select {
		case err := <-done:
			if err != nil {
				masked := strings.ReplaceAll(err.Error(), to, mail.MaskAddrForLog(to))
				log.Printf("new-user: notice to %s failed for %s: %s", mail.MaskAddrForLog(to), userID, masked)
			}
		case <-ctx.Done():
			log.Printf("new-user: notice to %s timed out (%s) for %s", mail.MaskAddrForLog(to), newUserMailTimeout, userID)
		}
	}()
}
