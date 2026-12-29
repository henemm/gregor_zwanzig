// Issue #4147 (Epic #4120, Scheibe S0) — Rangfolge der Systemhinweise am
// unteren Bildschirmrand nach BED-02: Neue Version → „Aktualisiert“ (#4151)
// → Installieren (iOS) → übrige Angebote (Passkey). Nie zwei Hinweise zugleich. Auf den
// Anlege-Seiten bleibt der Update-Hinweis zurückgehalten (#2316 AC-8),
// dann gilt der nächste Rang.

export type Systemhinweis = 'update' | 'aktualisiert' | 'ios' | 'passkey';

export interface HinweisLage {
	updateBereit: boolean;
	/** #4151: ein Update ohne Hinweis ist passiert und noch nicht mit „OK“ bestaetigt. */
	aktualisiertFaellig: boolean;
	iosFaellig: boolean;
	passkeyFaellig: boolean;
	anlegeSeite: boolean;
}

/** Welcher Systemhinweis gerade sichtbar ist; `null` = keiner. */
export function sichtbarerSystemhinweis(lage: HinweisLage): Systemhinweis | null {
	if (lage.updateBereit && !lage.anlegeSeite) return 'update';
	if (lage.aktualisiertFaellig) return 'aktualisiert';
	if (lage.iosFaellig) return 'ios';
	if (lage.passkeyFaellig) return 'passkey';
	return null;
}
