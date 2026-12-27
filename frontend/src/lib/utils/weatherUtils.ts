// Issue #322 — WIcon-Komponente: WIconKind + degToCardinal.
// Issue #4020: WMO-Abbildung ohne Produktaufrufer geloescht (ADR-0127).
//
// Spec: docs/specs/modules/issue_322_wicon_komponente.md
//
// Ersetzt das bisherige Emoji-Mapping aus weatherEmoji.ts (das unberührt
// bleibt). Konsumenten verwenden den zurückgegebenen WIconKind in
// <WIcon kind={...} />, um ein Lucide-SVG zu rendern.

export type WIconKind =
	| 'sun'
	| 'cloud'
	| 'rain'
	| 'thunder'
	| 'snow'
	| 'wind'
	| 'moon'
	| 'headlamp';

/**
 * Konvertiert einen Windrichtungs-Grad-Wert (0–360) in eine 8-Punkte-Himmelsrichtung.
 * Identische Logik wie der bisherige Export aus weatherEmoji.ts.
 */
export function degToCardinal(deg?: number | null): string {
	if (deg == null) return '—';
	const idx = Math.round((((deg % 360) + 360) % 360) / 45) % 8;
	return ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'][idx];
}
