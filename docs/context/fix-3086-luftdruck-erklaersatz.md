# Kontext: Luftdruck-Zeile im Reiter Wetter widerspricht sich (#3086)

## Befund

Luftdruck (`pressure`) ist zugleich Vorbote (`is_precursor`) und reine Anzeige (`display_only`, keine Ampel,
nicht alarmfähig). Die Zeile im Reiter Wetter (Trip und Orte, gleiche Komponente `MetrikZeile.svelte`) zeigt:

- Mitte: Marke „keine Ampel, nur Anzeige“ (`wetter.zeile.nur_anzeige`), die Ampelleiste entfällt;
- darunter der Erklärsatz „Nur im Briefing gefärbt. Vorboten lösen keinen Alarm aus.“ (`wetter.erklaer.vorbote`).

Beides zusammen widerspricht sich: Luftdruck hat keine Ampel, wird also nirgends „gefärbt“.

## Ursache

`erklaersatz()` in `frontend/src/lib/components/shared/wetter-tab/ampelModell.ts` prüft den Vorbote-Fall
(`!alertable && is_precursor`) vor dem Anzeige-Fall (`display_only`). Der Vorbote-Satz ist für Vorboten mit
Ampel gedacht (Gefühlte Temperatur, Bewölkung, Taupunkt), die im Briefing gefärbt werden.

## Entscheidung (Tech Lead, Wortlaut laut Issue frei zu formulieren)

Eigener Erklärsatz für Vorboten ohne Ampel: neuer Katalogschlüssel `wetter.erklaer.vorbote_anzeige`
(de + en). Reihenfolge in `erklaersatz()`: Vorbote UND `display_only` zuerst. Untertitel („Vorbote, kein
Alarm“) und rechte Beschriftung („kein Alarm (Vorbote)“) bleiben (AC-1 #2955). Vorboten mit Ampel unverändert.

## Betroffen

- `frontend/src/lib/components/shared/wetter-tab/ampelModell.ts` (Auswahl des Satzes, Typ `ErklaerArt`)
- `frontend/src/lib/i18n/messages/{de,en}/wetter.json` (neuer Schlüssel)
- Tests: `fix2955_metrik_inhalte.test.ts` (Luftdruck erwartet nun den neuen Satz), `deutsch_unveraendert.test.ts`,
  E2E-Staging-Spec `fix2955-metrik-inhalte.staging.spec.ts`.

Keine Änderung an Python-Katalog, Go, Datenmodell, Alarm-Erzeugung oder Briefing. Ein Code für Trip und Orte.
