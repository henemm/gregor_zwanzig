// Issue #4148 (Epic #4120, PWA-27) — „Was ist neu“: reine Logik ueber den Katalogbereich
// `neuigkeiten`. Je Eintrag n (lueckenlos ab 1): neuigkeiten.<n>.satz, .datum (JJJJ-MM-TT),
// .kanaele (Liste aus APP, MAIL, TELEGRAM, SMS) und optional .punkt.<k>. Die sichtbare
// Version ist die hoechste Eintragsnummer, nicht der Build-Zeitstempel.
// Spec: docs/specs/modules/was_ist_neu.md
import { trFor, type Lang } from '../i18n/index.ts';
import { fmtDateNumeric } from '../i18n/format.ts';
import { de } from '../i18n/messages/de/index.ts';
import { en } from '../i18n/messages/en/index.ts';

export type Kanal = 'app' | 'mail' | 'telegram' | 'sms';
export interface Neuigkeit {
	nummer: number;
	datum: Date;
	satz: string;
	punkte: string[];
	kanaele: Kanal[];
}

/** Zuletzt gesehene Version, je Geraet. */
const MERKER = 'gz-version-gesehen';

const SATZ = /^neuigkeiten\.(\d+)\.satz$/;

// i18n-dynamic: neuigkeiten.
/** Alle Eintraege einer Katalogkarte, neueste zuerst. */
export function leseEintraege(karte: Record<string, string>): Neuigkeit[] {
	const schluessel = Object.keys(karte);
	const nummern = schluessel.flatMap((k) => SATZ.exec(k)?.[1] ?? []).map(Number);
	return nummern
		.sort((a, b) => b - a)
		.map((nummer) => {
			const p = `neuigkeiten.${nummer}.`;
			return {
				nummer,
				datum: new Date(karte[`${p}datum`]),
				satz: karte[`${p}satz`],
				punkte: schluessel
					.filter((k) => k.startsWith(`${p}punkt.`))
					.sort((a, b) => Number(a.split('.')[3]) - Number(b.split('.')[3]))
					.map((k) => karte[k]),
				kanaele: (karte[`${p}kanaele`] ?? '').split(',').map((k) => k.trim().toLowerCase() as Kanal)
			};
		});
}

export function eintraege(lang: Lang): Neuigkeit[] {
	return leseEintraege(lang === 'en' ? en : de);
}

/** Neuester Eintrag = die Version, die der Nutzer benutzt. */
export function aktuelleVersion(liste: Neuigkeit[] = eintraege('de')): Neuigkeit | null {
	return liste[0] ?? null;
}

/** „Die Version „12“ · 28.12.2026“ (PO 28.12.2026: nie die nackte Nummer). */
export function versionText(v: Pick<Neuigkeit, 'nummer' | 'datum'>, lang: Lang): string {
	return trFor(lang, 'neuigkeiten.version', { version: v.nummer, datum: fmtDateNumeric(v.datum, lang) });
}

/** Eintraege nach `gesehen` bis einschliesslich `aktuell`; ohne Merker ist nichts neu. */
export function seit(gesehen: number | null, aktuell: number, liste: Neuigkeit[]): Neuigkeit[] {
	if (gesehen === null) return [];
	return liste.filter((e) => e.nummer > gesehen && e.nummer <= aktuell);
}

/** Ein Satz zu den neuen Eintraegen: Standardsatz, der Satz selbst oder die Anzahl. */
export function zusammenfassung(neue: Neuigkeit[], lang: Lang): string {
	if (neue.length === 0) return trFor(lang, 'neuigkeiten.standardsatz');
	if (neue.length === 1) return neue[0].satz;
	return trFor(lang, 'neuigkeiten.mehrere', { n: neue.length });
}

// Der Merker ist Komfort: ein gesperrter Speicher (privater Modus) darf nie stoeren. Schon der
// Zugriff auf `localStorage` kann werfen, deshalb steht er im try und nicht als Vorgabewert.
export function gesehenVersion(speicher?: Storage): number | null {
	try {
		const wert = (speicher ?? localStorage).getItem(MERKER) ?? '';
		return /^\d+$/.test(wert) ? Number(wert) : null;
	} catch {
		return null;
	}
}

export function gesehenMerken(
	speicher?: Storage,
	nummer: number = aktuelleVersion()?.nummer ?? 0
): void {
	try {
		(speicher ?? localStorage).setItem(MERKER, String(nummer));
	} catch {
		// siehe oben
	}
}

/** Erstbesuch oder neues Geraet: still auf die aktuelle Version setzen, nichts zeigen. */
export function erstbesuchMerken(speicher?: Storage): void {
	if (gesehenVersion(speicher) === null) gesehenMerken(speicher);
}
