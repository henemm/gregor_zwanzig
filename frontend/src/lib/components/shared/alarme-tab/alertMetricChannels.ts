// Issue #1895 S3b1 — Kanäle je Wettergröße (Spec alert_metric_channels.md, AC-44, AC-46, AC-56).
// Reine Regeln der Speicherwege. Der Server ersetzt je Speicherschlüssel den ganzen Eintrag
// ⇒ immer vier Flags oder `null`, nur der Diff wird gesendet. Die Bedienoberfläche dazu ist mit
// dem alten Alarme-Baustein entfallen (#3969).

export const KANAELE = ['email', 'telegram', 'sms', 'premium_sms'] as const;
export type Kanal = (typeof KANAELE)[number];
export type KanalEintrag = Record<Kanal, boolean> | null;
export type KanalMap = Record<string, KanalEintrag>;

/** Immer alle vier Flags; kein Kanal gewählt ⇒ `null` (erbt, E5). */
export function normalisiereEintrag(flags: Partial<Record<Kanal, boolean>> | null | undefined): KanalEintrag {
	const e = Object.fromEntries(KANAELE.map((k) => [k, flags?.[k] === true])) as Record<Kanal, boolean>;
	return KANAELE.some((k) => e[k]) ? e : null;
}

const gleich = (a: KanalEintrag | undefined, b: KanalEintrag | undefined): boolean =>
	KANAELE.every((k) => (a?.[k] ?? false) === (b?.[k] ?? false)) && !a === !b;

/** Nur Schlüssel aus `aktuell`, die vom hydrierten Stand abweichen; fehlend = null (erbt). */
export function baueDiff(hydriert: KanalMap | null | undefined, aktuell: KanalMap | null | undefined): KanalMap {
	const diff: KanalMap = {};
	for (const [k, e] of Object.entries(aktuell ?? {})) {
		if (!gleich(hydriert?.[k] ?? null, e ?? null)) diff[k] = e ? normalisiereEintrag(e) : null;
	}
	return diff;
}
