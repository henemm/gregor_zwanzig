// Issue #3671 — Kontosprache im gemeinsamen Staging-Setup auf die Laufsprache setzen.
//
// Die Sprache ist am Nutzer gespeichert (ADR-0104). Bleibt das geteilte Staging-Konto nach
// einem abgebrochenen Lauf auf Englisch stehen, werden deutsche Specs rot. Der Setup-Schritt
// (fix-1895-modus-rueckbau.staging.setup.ts) setzt deshalb vor jedem Lauf die Kontosprache
// auf die Laufsprache und prüft sie (Test: e2e/kontosprache.test.ts).

export type Umgebung = Record<string, string | undefined>;
export type Sprache = 'de' | 'en';

interface Antwort {
	status(): number;
	ok(): boolean;
	json(): Promise<unknown>;
}

/** Minimaler Ausschnitt eines angemeldeten Request-Kontexts (Playwright APIRequestContext). */
export interface ProfilApi {
	put(pfad: string, optionen: { data: { language: string } }): Promise<Antwort>;
	get(pfad: string): Promise<Antwort>;
}

const PROFIL = '/api/auth/profile';

/** Laufsprache: `en` bei RUNLANG=en (spec-run --lang en), sonst `de`. */
export function laufSprache(env: Umgebung): Sprache {
	return env.RUNLANG === 'en' ? 'en' : 'de';
}

/** Setzt die Kontosprache per PUT und kontrolliert sie per GET; bricht bei Abweichung ab. */
export async function setzeKontosprache(api: ProfilApi, sprache: Sprache): Promise<void> {
	const put = await api.put(PROFIL, { data: { language: sprache } });
	if (!put.ok()) {
		throw new Error(`Kontosprache konnte nicht auf ${sprache} gesetzt werden: PUT ${PROFIL} HTTP ${put.status()}`);
	}
	const get = await api.get(PROFIL);
	if (!get.ok()) {
		throw new Error(`Kontosprache konnte nicht geprüft werden: GET ${PROFIL} HTTP ${get.status()}`);
	}
	const profil = (await get.json()) as { username?: string; language?: string };
	if (profil.language !== sprache) {
		throw new Error(
			`Kontosprache des Kontos ${profil.username ?? '?'} weicht ab: erwartet ${sprache}, gefunden ${profil.language ?? '(keine)'}`
		);
	}
}
