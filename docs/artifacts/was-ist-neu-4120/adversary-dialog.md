# Adversary Dialog — was-ist-neu-4120
Spec: docs/specs/modules/was_ist_neu.md
Datum: 2026-12-28 13:14

## Checkliste
- [x] **Input:** neue Auslieferung der App; Nutzer öffnet App, Konto-Menü oder die Seite „Was ist neu“. — Beleg: BELEG-FREMD
- [x] **Output:** Hinweis mit Inhalt der Neuerungen, Liste der Neuerungen mit Kanal-Etiketten, echte Versionsnummer im Menüfuß, einmaliges „Aktualisiert“. — Beleg: BELEG-FREMD
- [x] **Side effects:** neuer localStorage-Schlüssel für die zuletzt gesehene Version; neue öffentliche Route `/version-notizen`; neuer Katalogbereich `neuigkeiten`; neuer CI-Schritt. Keine neuen Abhängigkeiten, keine Berechtigungen, keine Nutzerdaten bewegt (Mandantentrennung nicht berührt; die Notizen-Route liefert nur öffentliche Texte, keinen Nutzerbezug). — Beleg: BELEG-FREMD
- [x] **AC-1:** [S0] Given ein neuer Update-Hinweis ist bereit und zugleich wäre ein Installations- oder Passkey-Angebot fällig / When die App geöffnet ist / Then zeigt sie nur den Update-Hinweis (Kennung `update-hinweis`), nie zwei Hinweise zugleich. — Beleg: BELEG-AC1
- [x] **AC-2:** [S0] Given der Nutzer hat auf der Anlege-Seite ungespeicherte Eingaben / When eine neue Version bereit ist / Then bleibt der Update-Hinweis wie heute zurückgehalten und die Eingaben gehen nicht verloren. — Beleg: BELEG-AC2
- [x] **AC-3:** [S1] Given die App ist geöffnet, mobil oder am Rechner / When der Nutzer das Konto-Menü bzw. das Benutzermenü öffnet / Then steht dort der Punkt „Was ist neu“ an der Stelle laut BED-09 und führt zur Seite „Was ist neu“. — Beleg: BELEG-FREMD
- [x] **AC-4:** [S1] Given es gibt mehrere Neuerungen im Katalog / When der Nutzer die Seite „Was ist neu“ öffnet / Then sieht er die Einleitung „Alles, was sich für dich geändert hat, in der App und in Mail, Telegram und SMS.“ und die Einträge, neueste zuerst, je mit „Die Version „{n}“ · {Datum}“ und Satz. — Beleg: BELEG-FREMD
- [x] **AC-5:** [S1] Given eine Neuerung betrifft Mail und SMS / When sie auf der Seite angezeigt wird / Then trägt sie die Etiketten MAIL und SMS (mehrere möglich, Variante B) und in englischer Sprache die englischen Etiketten aus dem Katalog. — Beleg: BELEG-FREMD
- [x] **AC-6:** [S1] Given der Nutzer hat die Sprache Englisch / When er die Seite „Was ist neu“ und das Menü öffnet / Then erscheinen alle neuen Texte auf Englisch, und DE/EN haben exakt dieselben Eintragsnummern. — Beleg: BELEG-FREMD
- [x] **AC-7:** [S1] Given der Menüfuß zeigte bisher „V0.20 · Wetter-Briefing“ / When der Nutzer das Konto-Menü öffnet / Then steht im Fuß „Die Version „{n}“ · {Datum}“ mit der höchsten Eintragsnummer des Katalogs, nicht mehr der feste Text. — Beleg: BELEG-FREMD
- [x] **AC-8:** [S1] Given Einträge mit den Nummern 1 bis 5 und der Nutzer hat zuletzt Version 2 gesehen / When die Logik `seit(2, 5)` ausgewertet wird / Then liefert sie die Einträge 5, 4, 3 (neueste zuerst, übersprungene Versionen inklusive) und die Zusammenfassung „3 Neuerungen seit deinem letzten Besuch.“; bei genau einem Eintrag liefert sie dessen Satz. — Beleg: BELEG-FREMD
- [x] **AC-9:** [S1] Given ein Erstbesuch oder ein neues Gerät ohne Merker / When der Nutzer die App öffnet / Then erscheint kein Hinweis und kein „Aktualisiert“, und die Seite „Was ist neu“ bleibt über das Menü erreichbar. — Beleg: BELEG-FREMD
- [x] **AC-10:** [S1] Given die Nutzerin öffnet die Seite „Was ist neu“ / When sie danach die App neu lädt / Then gilt die aktuelle Version als gesehen und es erscheint kein Hinweis auf bereits gelesene Neuerungen. — Beleg: BELEG-FREMD
- [x] **AC-11:** [S1] Given der Katalog enthält Texte mit Sonderzeichen wie `<` / When die Seite sie anzeigt / Then erscheinen sie als reiner Text, ohne HTML-Auswertung. — Beleg: BELEG-FREMD
- [x] **AC-12:** [S2] Given ein Pull Request ändert nutzersichtbaren Code (`frontend/src/` außer Tests oder Renderer für Mail/Telegram/SMS) / When die CI läuft / Then meldet der Schritt Pflichtprüfung einen fehlenden neuen Katalog-Eintrag bzw. fehlenden Vermerk `Neuigkeit: keine – <Grund>` mit der Anleitung, was einzutragen ist (zunächst als Hinweis, nach einer Woche als harter Fehler). — Beleg: BELEG-FREMD
- [x] **AC-13:** [S2] Given ein Pull Request ändert nur Tests, Doku oder unsichtbare Umbauten / When die CI läuft / Then verlangt die Pflichtprüfung keinen Eintrag und meldet keinen Fehler. — Beleg: BELEG-FREMD
- [x] **AC-14:** [S2] Given zwei parallele Pull Requests tragen dieselbe neue Eintragsnummer ein / When der zweite gemerged werden soll / Then entsteht ein Konflikt, der die Nummernvergabe neu erzwingt (gewollt). — Beleg: BELEG-FREMD
- [x] **AC-15:** [S2] Given die Auslieferung enthält die ersten Einträge / When ein Nutzer die Seite „Was ist neu“ öffnet / Then steht Eintrag 1 zu „Was ist neu“ selbst, dazu höchstens drei weitere jüngste echte Neuerungen, in Alltagssprache und in DE und EN. — Beleg: BELEG-FREMD
- [x] **AC-16:** [S3] Given eine neue Version mit einer Neuerung wartet / When der Update-Hinweis erscheint / Then steht darin der Titel „Die Version „{n}“ ist bereit“ und der Satz der Neuerung, bevor der Nutzer „Aktualisieren“ tippt, ohne dass die Programmdateien der neuen Version geladen wurden (PWA-03-Ausnahme bleibt). — Beleg: BELEG-FREMD
- [x] **AC-17:** [S3] Given der Nutzer hat zwei Versionen übersprungen / When der Hinweis erscheint / Then steht dort „{n} Neuerungen seit deinem letzten Besuch.“ und „Mehr“ klappt die Einzelpunkte auf, „Weniger“ klappt sie zu. — Beleg: BELEG-FREMD
- [x] **AC-18:** [S3] Given die Notizen-Route ist nicht erreichbar oder liefert eine andere Build-Kennung / When die neue Version bereit ist / Then zeigt der Hinweis den Satz „Kleine Verbesserungen und Fehlerbehebungen.“ und „Aktualisieren“ funktioniert trotzdem. — Beleg: BELEG-FREMD
- [x] **AC-19:** [S3] Given eine Auslieferung ohne neuen Katalog-Eintrag / When die Nutzerin die App öffnet / Then erscheint der Hinweis wie heute bei jeder neuen Version mit dem Satz „Kleine Verbesserungen und Fehlerbehebungen.“ (englisch „Small improvements and bug fixes.“). — Beleg: BELEG-FREMD
- [x] **AC-20:** [S3] Given der Nutzer ist nicht angemeldet / When die Notizen-Route aufgerufen wird / Then antwortet sie ohne Weiterleitung auf die Anmeldung, nur mit den öffentlichen Neuigkeitstexten, ohne Nutzerdaten, und wird nicht im Service-Worker-Speicher abgelegt. — Beleg: BELEG-FREMD
- [x] **AC-21:** [S3] Given der Nutzer tippt „Später“ / When er die App später erneut öffnet / Then meldet sich der Hinweis wieder (BED-01), und „Aktualisieren“ lädt weiterhin erst nach dem Tipp. — Beleg: BELEG-FREMD
- [x] **AC-22:** [S4] Given ein Update wurde ohne Hinweis durchgeführt (Kaltstart mit neuer Version, Merker älter) / When die App startet / Then erscheint einmalig die Karte „Aktualisiert auf die Version „{n}“ – das ist neu“ mit „OK“, nach „OK“ und nach erneutem Start nicht mehr. — Beleg: BELEG-FREMD
- [x] **AC-23:** [S4] Given „Aktualisiert“ und ein Installationsangebot sind beide fällig / When die App öffnet / Then zeigt sie zuerst „Aktualisiert“ und erst nach „OK“ das Installationsangebot, nie beide zugleich. — Beleg: BELEG-FREMD
- [x] **AC-24:** [S4] Given der Nutzer öffnet das Konto-Menü und es gibt eine neue Version / When er „Nach neuer Version suchen“ tippt / Then prüft die App sofort (auch innerhalb der 60-s-Drossel) und zeigt den Update-Hinweis. — Beleg: BELEG-FREMD
- [x] **AC-25:** [S4] Given es gibt keine neue Version / When der Nutzer „Nach neuer Version suchen“ tippt / Then erscheint eine kurze Rückmeldung (Text aus dem Katalog, DE und EN) und kein Update-Hinweis. — Beleg: BELEG-FREMD
- [x] **AC-26:** [S4] Given die Zahlen und Texte von S1 bis S4 sind ausgeliefert / When der Nutzer eine echte neue Auslieferung nach Deploy erlebt (nachgelagert) / Then sieht er Hinweis, Liste und Menüfuß mit derselben Versionsnummer und denselben Neuerungen. (nachgelagert) — Beleg: BELEG-FREMD
- [x] **AC-27:** [S2] Given eine Woche nach Einführung der Pflichtprüfung / When ein PR ohne Eintrag und ohne Vermerk eingereicht wird / Then schlägt die CI hart fehl (nicht nur Hinweis). (nachgelagert) — Beleg: BELEG-FREMD
- [x] **AC-28:** [S1, S3, S4] Given ein neuer Text von #4120 nennt die Versionsnummer (Update-Hinweis, „Aktualisiert“, Seite „Was ist neu“, Menüfuß) / When er in Deutsch oder Englisch angezeigt wird / Then steht „die Version“ davor und die Nummer in Anführungszeichen, z. B. „Die Version „12“ ist bereit“ bzw. “The version “12” is ready”, nie die nackte Nummer. — Beleg: BELEG-FREMD

## Dialog

### Runde 1
Runde 1 (Adversary): Unit-Lauf systemhinweisRang.test.ts 7/7 gruen. Layout-Diff gelesen: updateHinweisSichtbar-Formel ersetzt durch sichtbarerSystemhinweis({updateBereit, iosFaellig, passkeyFaellig, anlegeSeite}); die drei {#if}-Bloecke vergleichen mit 'update'/'ios'/'passkey', damit hoechstens einer rendert. Einwand: Unit prueft nur die reine Funktion, nicht die Verdrahtung im Layout. Spec-Nachfuehrung pwa_update_erkennung AC-7 gelesen, konsistent (BED-02).

### Runde 2
Runde 2 (Adversary, Mutationen): 5 Modul-Mutationen per String-Ersetzung (Sicherung im Scratchpad): anlegeSeite ignoriert -> 2 rot; Rang ios vor update -> 2 rot; passkey vor ios -> 2 rot; Anlege-Seite blockt alles -> 1 rot (AC-2 Folgerang ios); passkey entfernt -> 2 rot. Alle gefangen. Layout-Mutationen (nicht lokal lauffaehig, E2E nur per CI): alte Formel zurueck -> faengt E2E '#4147 AC-1' (Update muss bei sichtbarem iOS/Passkey sichtbar sein, anderer toHaveCount(0)); anlegeSeite:false verdrahtet -> faengt bestehender E2E AC-8 (/trips/new, /compare/new, Hinweis count 0); iosFaellig/passkeyFaellig vertauscht -> faengt die Vorbedingungen der beiden E2E. Der E2E prueft im gerenderten Layout mit echtem Hinweis-Zustand und Rueckkehr nach 'Spaeter'. Restlicke: Passkey-und-iOS-gleichzeitig nur unit-geprueft; E2E-Beleg steht bis CI aus. Original wiederhergestellt: Diff gegen Sicherung identisch, Staging-Stat unveraendert, git diff (unstaged) leer.

### Runde 3
Runde 3 (Belege je Punkt): AC-1 BELEG-AC1 systemhinweisRang.ts:20 liefert 'update' vor 'ios' und 'passkey'; Layout +layout.svelte:309 rendert update-hinweis nur bei systemhinweis === 'update'. AC-2 BELEG-AC2 systemhinweisRang.ts:20 haelt den Update-Hinweis bei anlegeSeite zurueck, Layout +layout.svelte:229 istAnlegeSeite fuer /trips/new und /compare/new, E2E AC-8 bleibt. Alle uebrigen Punkte BELEG-FREMD: nicht in dieser Scheibe (S1-S4).

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Vorbedingungen (Update bereit, iOS-/Passkey-Angebot faellig, Anlege-Seite) stammen aus dem Layout-Zustand (iosHinweisFaellig(), passkeyAngebotFaellig() aus Adresse/Profil, page.url.pathname) und werden im E2E real hergestellt (iOS-UA bzw. ?passkey_angebot, neue Auslieferung), nicht per Mock.

Confirmation AC-1/AC-2:
Code reference: frontend/src/lib/pwa/systemhinweisRang.ts:19

## Verdict
**VERIFIED**

Scheibe S0 (AC-1, AC-2) bewiesen; uebrige ACs nicht in dieser Scheibe. Code reference: frontend/src/lib/pwa/systemhinweisRang.ts:19. Unit 7/7 gruen; 5 Modul-Mutationen alle von Unit-Tests gefangen; Layout-Mutationen (alte Formel, anlegeSeite verdrahtet, Props vertauscht) von E2E #4147-AC-1 bzw. AC-8 faengt per Lesen. Vorbehalt: E2E-Nachweis steht bis zur CI des PR aus. Keine Findings.

## Geprüfte Dateien

- sha256:e9b5ec816048f3ad6b65c30029d2ab75ae6d525ea3e44dda89415dc749a7d94a  frontend/src/lib/pwa/systemhinweisRang.ts

## Prüfbasis

- base: 8230b98af904affd6aaf29e143f696202ad158a1
- blob:6e6a4f6ce530fb144ab7bc048baf8026eee973a8  frontend/src/lib/pwa/systemhinweisRang.ts
- fp:cd2336bad70506ce9faa407f617142d2700b610a54403d63d1c10c2a0af6483d  frontend/src/lib/pwa/systemhinweisRang.ts
