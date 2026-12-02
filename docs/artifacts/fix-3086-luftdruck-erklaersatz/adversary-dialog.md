# Adversary Dialog — fix-3086-luftdruck-erklaersatz
Spec: docs/specs/modules/fix_3086_luftdruck_erklaersatz.md
Datum: 2026-12-02 19:34

## Checkliste
- [x] **AC-1:** Given Luftdruck ist ein Vorbote ohne Ampel (reine Anzeige) / When die Zeile im Reiter Wetter in Deutsch angezeigt wird / Then lautet der Erklärsatz „Vorbote ohne Ampel: nur zur Anzeige, kein Alarm. Roh oder Einfach stellst du unten unter „Was steht wo“ ein.“ und enthält nicht „gefärbt“.
- [x] **AC-2:** Given dieselbe Zeile / When die Sprache Englisch ist / Then lautet der Erklärsatz „Precursor without a traffic light: display only, no alert. You set raw or simple below under ‘What goes where’.“ aus dem Nachrichtenkatalog.
- [x] **AC-3:** Given Gefühlte Temperatur, Bewölkung und Taupunkt (Vorboten mit Ampel) / When die Zeilen angezeigt werden / Then zeigen sie unverändert „Nur im Briefing gefärbt. Vorboten lösen keinen Alarm aus.“
- [x] **AC-4:** Given eine reine Anzeige-Metrik, die kein Vorbote ist (z. B. Windrichtung) / When die Zeile angezeigt wird / Then zeigt sie unverändert den Anzeige-Satz „Nur Anzeige: keine Ampel und kein Alarm. …“
- [x] **AC-5:** Given die Luftdruck-Zeile / When sie angezeigt wird / Then bleiben Untertitel „Vorbote, kein Alarm“ und rechte Beschriftung „kein Alarm (Vorbote)“ erhalten (AC-1 #2955).
- [x] **AC-6:** Given der Schlüssel `wetter.erklaer.vorbote_anzeige` / When die Kataloge de und en verglichen werden / Then existiert er in beiden mit derselben Platzhaltermenge (keine).

## Dialog

### Runde 1
**Adversary:** Lauf der 4 Zieldateien: 57 pass / 0 fail. Beweise je AC: AC-1/2/6 de/en wetter.json Zeile "wetter.erklaer.vorbote_anzeige" (de ohne "gefaerbt", en gleicher Wortlaut wie Spec, keine Platzhalter); AC-3/4/5 Weiche unveraendert, Untertitel ueber hinweisSchluessel.
Code reference: frontend/src/lib/components/shared/wetter-tab/ampelModell.ts:248 (Weiche `!alertable && is_precursor && display_only` -> `wetter.erklaer.vorbote_anzeige`), :249 (Vorbote mit Ampel), :250 (Anzeige), :220 (Untertitel Vorbote).
Wirkstelle: MetrikZeile.svelte:44 ruft erklaersatz() auf; Backend src/app/metric_catalog.py:1490 + :1505 liefert fuer pressure display_only=True, is_precursor=True, alertable=False; dewpoint/cloud_total display_only=False (:1475/:1484), wind_direction display_only ohne Vorbote (:1478). Die Weiche greift also real nur beim Luftdruck.
**Implementierer:** (entfaellt, Adversary-Lauf ohne Rueckfrage)

### Runde 2
**Adversary:** Edge Cases: eig=undefined faellt auf `nie` (Zeile 252, nicht auf vorbote_anzeige, da `eig?.`-Kette undefined ergibt); widerspruechliche Flags (alertable=true + Vorbote + display_only) -> kein Vorbote-Anzeige-Satz (Test "auch bei widerspruechlichen Flags", faengt M3). Mutationsprobe (externe Sicherung im scratchpad mut/, nach jeder Mutation cmp identisch): 13 Mutationen, alle von mindestens einem Test gefangen:
M1 Weiche deaktivieren: gefangen (5). M2 display_only-Bedingung weg: gefangen (4+). M3 alertable-Bedingung weg: gefangen (Weiche-Test, 1). M4 falscher Schluessel: gefangen (4). M5 Reihenfolge anzeige/vorbote_anzeige vertauscht: gefangen (5). M6 DE-Text mit "gefaerbt": gefangen (3). M7 EN-Text geaendert: gefangen (3). M8 EN-Key entfernt: gefangen (4+). M9 EN-Platzhalter ergaenzt: gefangen (3). M10 Untertitel-Vorbote entfernt: gefangen (9). M11 DE-Vorbote-Satz (AC-3) veraendert: gefangen (7). M12 DE-Anzeige-Satz (AC-4) veraendert: gefangen (2). M13 DE-Key entfernt: gefangen (4+).
Keine ungefangene Mutation, keine Findings. Randnotiz (kein Finding): kein Test mit echtem Backend-Payload, aber Katalog-Flags des Luftdrucks sind oben belegt.
**Implementierer:** (entfaellt)

## Herkunft der Vorbedingungen

Vorbedingung "Luftdruck ist Vorbote ohne Ampel": Herkunft src/app/metric_catalog.py:1490 (`_REITER_WETTER["pressure"]` display_only=True) und :715-726 (is_precursor=True), ausgeliefert ueber api/routers/config.py:179 (`reiter_wetter_eigenschaften`); kein Testdaten-Artefakt.

## Verdict

VERDICT: VERIFIED

## Geprüfte Dateien

- sha256:b7b5fa13675c936f61faad84fc693848340e58351b5358f84bbba89e1296fe52  frontend/src/lib/components/shared/wetter-tab/ampelModell.ts

## Prüfbasis

- base: f216beb690e7e031f190a6202c38d5a9f3936074
- blob:1055f75fa59edfe81bc7b3312c7d901f0baf69af  frontend/src/lib/components/shared/wetter-tab/ampelModell.ts
- fp:2fa3796c926c7975ff32176bf9de986763646a59f73ca86fe7ba62656233f0e2  frontend/src/lib/components/shared/wetter-tab/ampelModell.ts
