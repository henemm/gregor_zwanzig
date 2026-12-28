# Prüfumfang Scheibe S1 (#4148)

Wörtlicher Auszug der [S1]-Punkte aus docs/specs/modules/was_ist_neu.md (maßgeblich bleibt die Spec).
Nicht Teil dieser Scheibe und hier nicht geprüft: AC-1, AC-2 (#4147) · AC-12 bis AC-15, AC-27 (#4149) · AC-16 bis AC-21 (#4150) · AC-22 bis AC-26 (#4151).

## Acceptance Criteria

- **AC-3:** [S1] Given die App ist geöffnet, mobil oder am Rechner / When der Nutzer das Konto-Menü bzw. das Benutzermenü öffnet / Then steht dort der Punkt „Was ist neu“ an der Stelle laut BED-09 und führt zur Seite „Was ist neu“.
- **AC-4:** [S1] Given es gibt mehrere Neuerungen im Katalog / When der Nutzer die Seite „Was ist neu“ öffnet / Then sieht er die Einleitung „Alles, was sich für dich geändert hat, in der App und in Mail, Telegram und SMS.“ und die Einträge, neueste zuerst, je mit „Die Version „{n}“ · {Datum}“ und Satz.
- **AC-5:** [S1] Given eine Neuerung betrifft Mail und SMS / When sie auf der Seite angezeigt wird / Then trägt sie die Etiketten MAIL und SMS (mehrere möglich, Variante B) und in englischer Sprache die englischen Etiketten aus dem Katalog.
- **AC-6:** [S1] Given der Nutzer hat die Sprache Englisch / When er die Seite „Was ist neu“ und das Menü öffnet / Then erscheinen alle neuen Texte auf Englisch, und DE/EN haben exakt dieselben Eintragsnummern.
- **AC-7:** [S1] Given der Menüfuß zeigte bisher „V0.20 · Wetter-Briefing“ / When der Nutzer das Konto-Menü öffnet / Then steht im Fuß „Die Version „{n}“ · {Datum}“ mit der höchsten Eintragsnummer des Katalogs, nicht mehr der feste Text.
- **AC-8:** [S1] Given Einträge mit den Nummern 1 bis 5 und der Nutzer hat zuletzt Version 2 gesehen / When die Logik `seit(2, 5)` ausgewertet wird / Then liefert sie die Einträge 5, 4, 3 (neueste zuerst, übersprungene Versionen inklusive) und die Zusammenfassung „3 Neuerungen seit deinem letzten Besuch.“; bei genau einem Eintrag liefert sie dessen Satz.
- **AC-9:** [S1] Given ein Erstbesuch oder ein neues Gerät ohne Merker / When der Nutzer die App öffnet / Then erscheint kein Hinweis und kein „Aktualisiert“, und die Seite „Was ist neu“ bleibt über das Menü erreichbar.
- **AC-10:** [S1] Given die Nutzerin öffnet die Seite „Was ist neu“ / When sie danach die App neu lädt / Then gilt die aktuelle Version als gesehen und es erscheint kein Hinweis auf bereits gelesene Neuerungen.
- **AC-11:** [S1] Given der Katalog enthält Texte mit Sonderzeichen wie `<` / When die Seite sie anzeigt / Then erscheinen sie als reiner Text, ohne HTML-Auswertung.
- **AC-28:** [S1, S3, S4] Given ein neuer Text von #4120 nennt die Versionsnummer (Update-Hinweis, „Aktualisiert“, Seite „Was ist neu“, Menüfuß) / When er in Deutsch oder Englisch angezeigt wird / Then steht „die Version“ davor und die Nummer in Anführungszeichen, z. B. „Die Version „12“ ist bereit“ bzw. “The version “12” is ready”, nie die nackte Nummer.
