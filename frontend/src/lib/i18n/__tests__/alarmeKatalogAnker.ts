// Issue #2656 (i18n F7), gekuerzt mit #3969 — feste Literal-Anker fuer JEDEN Katalogwert
// aus alarme.json: Schluessel -> de | en, Platzhalter als <name> eingesetzt. Genutzt werden
// die Texte im Reiter Wetter („Alarm ab“, MetrikZeile/AlarmAbKopf), an den Kanal-Schwellen
// im Reiter Zustellung (alertChannelState.ts, premiumSmsAlarmGate.ts) und im
// Schliessen-Knopf von LocationNewModal. Die Anker des alten Alarme-Bausteins sind mit
// ihren Katalogschluesseln entfallen (#3969).
// NICHT aus dem Katalog nachziehen: eine Abweichung ist ein Befund.
// Verwendet in alarme_katalog_anker.test.ts (Wertvergleich + statischer Gegencheck).

export const F7_ANKER: [schluessel: string, de: string, en: string][] = [
	['alarme.kanaele.stufe.low', 'gering', 'low'],
	['alarme.kanaele.stufe.moderate', 'mittel', 'moderate'],
	['alarme.kanaele.stufe.high', 'hoch', 'high'],
	['alarme.premium_sms.tarif_wird_geprueft', 'Tarif wird geprüft — der Kanal lässt sich einen Moment lang nicht umschalten.', 'Checking your level — the channel cannot be switched for a moment.'],
	['alarme.alarm_ab.titel', 'Alarm ab', 'Alert from'],
	['alarme.alarm_ab.stufe.never', 'Nie', 'Never'],
	['alarme.alarm_ab.stufe.yellow', 'Gelb', 'Yellow'],
	['alarme.alarm_ab.stufe.orange', 'Orange', 'Orange'],
	['alarme.alarm_ab.stufe.red', 'Rot', 'Red'],
	['alarme.preset.schliessen', 'Schließen', 'Close']
];
