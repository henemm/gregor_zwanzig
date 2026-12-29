// Issue #4135 (PWA-25, Epic #4125) — Fehler und Haenger vom Geraet an den
// eigenen Dienst melden, OHNE Inhalte. Vorbild: kotoba_line client/src/trace.js.
// Spec: docs/specs/fast/geraete-fehlermeldung.md.
//
// Der Flugschreiber haelt im Geraetespeicher (localStorage, synchron) fest, was
// die App getan hat, und schickt Ungesendetes an POST /api/device-log, sobald
// eine Anfrage durchkommt. Nie Eingaben, Seitentexte oder Abfrageparameter.

export interface LogZeile {
	s: number;
	t: number;
	k: string;
	d?: Record<string, unknown>;
}

const LOG = 'trace.log';
const GESENDET = 'trace.sent';
const GERAET = 'trace.device';
export const BEHALTEN_MS = 7 * 24 * 60 * 60 * 1000;
export const MAX_ZEILEN = 3000;
export const PAKET = 500;
export const HAENGT_MS = 5000;
const MARKEN_MS = [HAENGT_MS, 30_000, 120_000];

// ── rein ──────────────────────────────────────────────────────────────

/** Pfad fuer das Log: hoechstens zwei Segmente, ohne Abfrage und Fragment. */
export function logPfad(pfad: string): string {
	let p = String(pfad);
	p = p.replace(/^[a-z][a-z0-9+.-]*:\/\/[^/]*/i, '');
	p = p.split('#')[0].split('?')[0];
	return '/' + p.split('/').filter(Boolean).slice(0, 2).join('/');
}

export function trimmed(
	zeilen: LogZeile[],
	jetzt: number,
	{ behaltenMs = BEHALTEN_MS, max = MAX_ZEILEN } = {}
): LogZeile[] {
	const frisch = zeilen.filter((z) => jetzt - z.t < behaltenMs);
	return frisch.length > max ? frisch.slice(frisch.length - max) : frisch;
}

export function unsent(zeilen: LogZeile[], gesendetBis: number, paket = PAKET): LogZeile[] {
	return zeilen.filter((z) => z.s > (gesendetBis ?? 0)).slice(0, paket);
}

// ── Geraetespeicher ───────────────────────────────────────────────────

function speicher(): Storage | undefined {
	try {
		return typeof localStorage === 'undefined' ? undefined : localStorage;
	} catch {
		return undefined;
	}
}
function lies<T>(schluessel: string, rueckfall: T): T {
	try {
		const roh = speicher()?.getItem(schluessel);
		return roh == null ? rueckfall : (JSON.parse(roh) as T);
	} catch {
		return rueckfall;
	}
}
function schreibe(schluessel: string, wert: unknown): void {
	try {
		speicher()?.setItem(schluessel, JSON.stringify(wert));
	} catch {
		/* voll oder verweigert: die Zeilen bleiben in diesem Lauf im Speicher */
	}
}

let log: LogZeile[] | undefined;
let nummer = 0;
let gesendetLokal = 0;
let spaeter: ReturnType<typeof setTimeout> | undefined;

function laden(): LogZeile[] {
	if (!log) {
		log = trimmed(lies<LogZeile[]>(LOG, []), Date.now());
		gesendetLokal = lies<number>(GESENDET, 0);
		nummer = Math.max(log.length ? log[log.length - 1].s : 0, gesendetLokal);
	}
	return log;
}

function sichern(): void {
	spaeter = undefined;
	if (log) schreibe(LOG, log);
}

/** Nur fuer Tests. */
export function rekorderZuruecksetzen(): void {
	log = [];
	nummer = 0;
	gesendetLokal = 0;
	offene.clear();
	if (spaeter) clearTimeout(spaeter);
	spaeter = undefined;
	try {
		speicher()?.removeItem(LOG);
		speicher()?.removeItem(GESENDET);
	} catch {
		/* egal */
	}
}

export function zeilen(): LogZeile[] {
	return laden().slice();
}

/** Zeile schreiben. Wirft nie und wartet nie. */
export function notiere(art: string, daten?: Record<string, unknown>): void {
	try {
		const l = laden();
		nummer += 1;
		const z: LogZeile = { s: nummer, t: Date.now(), k: art };
		if (daten && Object.keys(daten).length) z.d = daten;
		l.push(z);
		if (l.length > MAX_ZEILEN + 100) log = trimmed(l, Date.now());
		spaeter ??= setTimeout(sichern, 1000);
	} catch {
		/* nie */
	}
}

function geraeteKennung(): string {
	let id = lies<string | undefined>(GERAET, undefined);
	if (!id) {
		id =
			globalThis.crypto?.randomUUID?.() ??
			`${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`;
		schreibe(GERAET, id);
	}
	return id;
}

// ── Senden ────────────────────────────────────────────────────────────

let sendet: Promise<void> | undefined;

/**
 * Ungesendetes in Paketen an den Dienst. Netzfehler: spaeter nochmal; 400/413: Paket verwerfen.
 * Ein Lauf schickt nur, was bei seinem Beginn ungesendet war (#4183): Zeilen, die
 * waehrend des Sendens entstehen (jede beendete Anfrage schreibt eine), warten auf
 * den naechsten Anlass, sonst liefen POSTs bis in einen Netzausfall hinein.
 */
export function senden(holen: typeof fetch = fetch.bind(globalThis)): Promise<void> {
	if (typeof navigator !== 'undefined' && navigator.onLine === false) return Promise.resolve();
	sendet ??= (async () => {
		const l = laden();
		const bis = nummer;
		for (let runde = 0; runde < 10; runde++) {
			const paket = unsent(l, gesendetLokal).filter((z) => z.s <= bis);
			if (paket.length === 0) return;
			const antwort = await holen('/api/device-log', {
				method: 'POST',
				headers: { 'content-type': 'application/json' },
				body: JSON.stringify({ device: geraeteKennung(), lines: paket }),
				credentials: 'same-origin'
			});
			if (!antwort.ok && antwort.status !== 400 && antwort.status !== 413) return;
			gesendetLokal = paket[paket.length - 1].s;
			schreibe(GESENDET, gesendetLokal);
		}
	})()
		.catch(() => {
			/* offline oder abgemeldet: naechstes Mal */
		})
		.finally(() => {
			sendet = undefined;
		});
	return sendet;
}

// ── Wachhund fuer offene Anfragen ─────────────────────────────────────

const offene = new Map<number, { pfad: string; start: number; gemeldet: number }>();
let offeneId = 0;

export const offeneAnfragenWachhund = {
	/** Anfrage beginnt; gibt die Funktion zurueck, die sie beendet. */
	beginn(pfad: string): (ergebnis: string) => void {
		const id = ++offeneId;
		const start = Date.now();
		const p = logPfad(pfad);
		offene.set(id, { pfad: p, start, gemeldet: 0 });
		return (ergebnis) => {
			const o = offene.get(id);
			offene.delete(id);
			notiere('req', { p, ms: Date.now() - start, r: ergebnis });
			if (o && o.gemeldet > 0) notiere('unstuck', { p, ms: Date.now() - start });
		};
	},
	/** Meldet Anfragen, die laenger als 5 s, 30 s, 2 min offen sind (je einmal). */
	pruefe(jetzt: number): void {
		for (const o of offene.values()) {
			const alter = jetzt - o.start;
			if (o.gemeldet < MARKEN_MS.length && alter >= MARKEN_MS[o.gemeldet]) {
				o.gemeldet += 1;
				notiere('stuck', {
					p: o.pfad,
					ms: alter,
					offen: [...offene.values()].map((x) => x.pfad),
					online: typeof navigator === 'undefined' ? undefined : navigator.onLine
				});
			}
		}
	}
};

// ── Start ─────────────────────────────────────────────────────────────

let gestartet = false;

export function starteGeraetelog(): void {
	if (typeof window === 'undefined' || gestartet) return;
	gestartet = true;
	const echtesFetch = window.fetch.bind(window);
	notiere('start', {
		online: navigator.onLine,
		standalone:
			matchMedia?.('(display-mode: standalone)').matches ||
			(navigator as unknown as { standalone?: boolean }).standalone === true
	});
	// Eigene Anfragen (Senden) und Fremdadressen bleiben ausser Betracht.
	window.fetch = (async (eingabe: RequestInfo | URL, init?: RequestInit) => {
		const adresse = typeof eingabe === 'string' ? eingabe : eingabe instanceof URL ? eingabe.href : eingabe.url;
		let ende: ((e: string) => void) | undefined;
		try {
			const lokal = new URL(adresse, location.href);
			if (lokal.origin === location.origin && lokal.pathname.startsWith('/api/') && lokal.pathname !== '/api/device-log') {
				ende = offeneAnfragenWachhund.beginn(lokal.pathname);
			}
		} catch {
			/* nie */
		}
		try {
			const antwort = await echtesFetch(eingabe, init);
			ende?.(String(antwort.status));
			return antwort;
		} catch (fehler) {
			ende?.((fehler as Error)?.name ?? 'fehler');
			throw fehler;
		}
	}) as typeof fetch;
	addEventListener('online', () => {
		notiere('online');
		void senden();
	});
	addEventListener('offline', () => notiere('offline'));
	document.addEventListener('visibilitychange', () => {
		const sichtbar = document.visibilityState === 'visible';
		notiere(sichtbar ? 'shown' : 'hidden', { online: navigator.onLine });
		// Kein Senden beim Sichtbarwerden: der Update-Nachweis (PWA-Update-Erkennung
		// AC-14) verlangt dort ausser dem Worker-Skript keine weiteren Abrufe.
		if (!sichtbar) sichern();
	});
	addEventListener('pagehide', sichern);
	addEventListener('error', (e) =>
		notiere('error', {
			m: String(e.message ?? '').slice(0, 120),
			at: `${String(e.filename ?? '').split('/').pop()}:${e.lineno ?? ''}`
		})
	);
	addEventListener('unhandledrejection', (e) =>
		notiere('rejection', { m: String((e.reason as Error)?.message ?? e.reason ?? '').slice(0, 120) })
	);
	setInterval(() => {
		if (document.visibilityState === 'visible') offeneAnfragenWachhund.pruefe(Date.now());
	}, 1000);
	// Gesendet wird beim Start und wenn das Netz wiederkommt, nicht nach der Uhr:
	// Hintergrund-Abrufe stoeren die Nachweise zu Update-Erkennung (AC-14) und
	// Offline-Sperre (AC-10/11).
	void senden();
}
