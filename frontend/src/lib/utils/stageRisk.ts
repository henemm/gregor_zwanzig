// Issue #1223 — Cockpit-Etappen-Kacheln: Wetter-Risiko-Farben.
// Spec: docs/specs/modules/fix_1223_cockpit_stage_risk_colors.md
//
// Reines TS-Helfermodul: Pill-Mapping + lazy Client-Fetch des
// Stage-Wetter-Endpoints. Wird von TripStageRow.svelte und
// HubOverview.svelte konsumiert.

import type { StagesWeatherResponse } from '../types';
import { tr } from '../i18n/index.ts';

export type StageRisk = 'green' | 'yellow' | 'orange' | 'red' | null;

export interface RiskPill {
	tone: 'good' | 'warn' | 'orange' | 'bad' | 'neutral';
	label: string;
}

// Mapping (PO-bestätigt): red→bad/'Risiko', yellow→warn/'Achten', green→good/'OK',
// #3260 B1 (E5): orange→orange/'Kritisch' (vierte Stufe, löst das Drei-Wörter-Mapping ab).
// null|undefined → neutral/'—' (KEIN Falsch-Grün).
export function riskToPill(risk: StageRisk | undefined): RiskPill {
	if (risk === 'red') return { tone: 'bad', label: tr('bausteine.risiko.rot') };
	if (risk === 'orange') return { tone: 'orange', label: tr('bausteine.risiko.orange') };
	if (risk === 'yellow') return { tone: 'warn', label: tr('bausteine.risiko.gelb') };
	if (risk === 'green') return { tone: 'good', label: tr('bausteine.risiko.gruen') };
	return { tone: 'neutral', label: '—' };
}

// Lazy Client-Fetch des Risiko-Endpoints. Gibt Map stageId→risk zurück.
// Fail-soft: bei !ok oder Exception → leeres Objekt {} (kein Throw).
export async function fetchStageRisk(
	tripId: string,
	fetchFn: typeof fetch = fetch
): Promise<Record<string, StageRisk>> {
	try {
		const res = await fetchFn(`/api/trips/${tripId}/stages/weather`);
		if (!res.ok) return {};
		const data = (await res.json()) as StagesWeatherResponse;
		const map: Record<string, StageRisk> = {};
		for (const stageId of Object.keys(data.results ?? {})) {
			map[stageId] = data.results[stageId]?.risk ?? null;
		}
		return map;
	} catch {
		return {};
	}
}
