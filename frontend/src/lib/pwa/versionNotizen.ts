// Issue #4150 (Epic #4120, S3) — Notizen der WARTENDEN Version fuer den Update-Hinweis.
// Wegen der Ausnahme PWA-03 (Update erst nach dem Tipp laden) liegt die neue Version vor dem
// Tipp nicht im Vorrat; die Route /version-notizen liefert ihre Neuigkeiten frisch vom Netz.
// Dieses Modul ist die reine Logik: Antwortkoerper (Server) und Abruf/Rueckfall (Client).
// Spec: docs/specs/modules/was_ist_neu.md
import { trFor, type Lang } from '../i18n/index.ts';
import { seit, zusammenfassung, type Kanal, type Neuigkeit } from '../neuigkeiten/neuigkeiten.ts';

/** Ein Eintrag auf dem Draht: wie `Neuigkeit`, das Datum als JJJJ-MM-TT. */
export interface NotizEintrag {
	nummer: number;
	datum: string;
	satz: string;
	punkte: string[];
	kanaele: Kanal[];
}

export interface Notizen {
	/** Build-Kennung der ausliefernden Fassung (Gegenpruefung auf dem Client). */
	build: string;
	lang: Lang;
	/** Neueste zuerst. */
	eintraege: NotizEintrag[];
}

export interface HinweisInhalt {
	/** Nummer der wartenden Version; `null` = kein neuer Eintrag, dann keine Titelzeile. */
	version: number | null;
	satz: string;
	/** Inhalt hinter „Mehr“. */
	punkte: string[];
}

/** Antwortkoerper der Route (Server). */
export function notizenFuer(liste: Neuigkeit[], lang: Lang, build: string): Notizen {
	return {
		build,
		lang,
		eintraege: liste.map((e) => ({
			nummer: e.nummer,
			datum: e.datum.toISOString().slice(0, 10),
			satz: e.satz,
			punkte: e.punkte,
			kanaele: e.kanaele
		}))
	};
}

function istNotizen(x: unknown): x is Notizen {
	const n = x as Notizen | null;
	return (
		!!n &&
		typeof n.build === 'string' &&
		n.build !== '' &&
		Array.isArray(n.eintraege) &&
		n.eintraege.every(
			(e) =>
				typeof e?.nummer === 'number' &&
				typeof e.satz === 'string' &&
				typeof e.datum === 'string' &&
				Array.isArray(e.punkte) &&
				Array.isArray(e.kanaele)
		)
	);
}

/**
 * Holt die Notizen frisch vom Netz. `null` bei jedem Misserfolg (Netz, Status, Form) und wenn
 * die Build-Kennung der laufenden gleicht: dann gehoeren die Notizen nicht zu einer wartenden
 * Version. Der Aufrufer zeigt in allen diesen Faellen den Standardsatz; „Aktualisieren“ bleibt.
 */
export async function holeNotizen(
	holen: typeof fetch,
	lang: Lang,
	laufendeBuild: string
): Promise<Notizen | null> {
	try {
		const antwort = await holen(`/version-notizen?lang=${lang}`, { cache: 'no-store' });
		if (!antwort.ok) return null;
		const notizen: unknown = await antwort.json();
		if (!istNotizen(notizen) || notizen.build === laufendeBuild) return null;
		return notizen;
	} catch {
		return null;
	}
}

/** Titelversion, Satz und Mehr-Inhalt fuer den Hinweis; `eigeneNummer` = laufende Version. */
export function hinweisInhalt(
	notizen: Notizen | null,
	eigeneNummer: number,
	lang: Lang
): HinweisInhalt {
	const liste: Neuigkeit[] = (notizen?.eintraege ?? []).map((e) => ({
		...e,
		datum: new Date(e.datum)
	}));
	const hoechste = liste.reduce((m, e) => Math.max(m, e.nummer), 0);
	const neue = seit(eigeneNummer, hoechste, liste);
	if (neue.length === 0) {
		return { version: null, satz: trFor(lang, 'neuigkeiten.standardsatz'), punkte: [] };
	}
	return {
		version: neue[0].nummer,
		satz: zusammenfassung(neue, lang),
		punkte: neue.length === 1 ? neue[0].punkte : neue.map((e) => e.satz)
	};
}
