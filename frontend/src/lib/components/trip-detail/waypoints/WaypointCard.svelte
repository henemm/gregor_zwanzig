<script lang="ts">
	// WaypointCard — Listeneintrag für einen Wegpunkt in der rechten Spalte.
	// Spec: docs/specs/modules/issue_522_waypoint_card_design.md
	//
	// Visual-Redesign (Issue #522):
	//   Normal:   [Kreis-Pin (weiß+accent-Rand+accent-Zahl)] NAME / Typ · Höhe · Ankunft
	//   Aktiv:    Left-Border accent 3px + leichter Tint + Text-Buttons (Umbenennen / Verschieben / Löschen)

	import { Btn } from '$lib/components/atoms';
	import type { Waypoint } from '$lib/types';
	import { t, type MessageKey } from '$lib/i18n';

	interface Props {
		waypoint: Waypoint;
		index: number;
		active?: boolean;
		onActivate: () => void;
		onRename: () => void;
		onDelete: () => void;
		// Issue #296-FE: berechnete Ankunftszeit "HH:MM" (computeArrivalTimes).
		// Nur im Trip-Editor gesetzt; Detail-View gibt das Prop NICHT → unverändert.
		arrival?: string | null;
	}

	let {
		waypoint,
		index,
		active = false,
		onActivate,
		onRename,
		onDelete,
		arrival = null
	}: Props = $props();

	function handleKeydown(e: KeyboardEvent): void {
		if (e.key === 'Enter' || e.key === ' ') {
			e.preventDefault();
			onActivate();
		}
	}

	// Factory-Pattern für Button-Handler (Safari-Kompatibilität)
	function makeRenameClick() {
		return (e: MouseEvent) => {
			e.stopPropagation();
			onRename();
		};
	}
	function makeMoveClick() {
		return (e: MouseEvent) => {
			e.stopPropagation();
			onActivate();
		};
	}
	function makeDeleteClick() {
		return (e: MouseEvent) => {
			e.stopPropagation();
			onDelete();
		};
	}

	// Issue #585 — Typ-Label-Mapping (waypoint.type → lesbares Label)
	const TYPE_LABELS: Record<string, MessageKey> = {
		start: 'trip.wegpunkt.typ.start', end: 'trip.wegpunkt.typ.end', summit: 'trip.wegpunkt.typ.summit',
		pass: 'trip.wegpunkt.typ.pass', valley: 'trip.wegpunkt.typ.valley', hut: 'trip.wegpunkt.typ.hut'
	};
	const typeLabel = $derived(waypoint.type ? $t(TYPE_LABELS[waypoint.type] ?? 'trip.wegpunkt.typ.andere') : null);
</script>

<!-- svelte-ignore a11y_no_static_element_interactions -->
<div
	data-testid="waypoint-card-{index}"
	class="waypoint-card {active ? 'waypoint-card--active' : ''}"
	onclick={onActivate}
	onkeydown={handleKeydown}
	role="button"
	tabindex="0"
>
	<div class="waypoint-card-row">
		<!-- Kreis-Pin (22×22 px, accent-Rand) -->
		<span class="waypoint-pin {active ? 'waypoint-pin--active' : ''}" aria-hidden="true">
			{index + 1}
		</span>

		<!-- Text-Block: Name + Meta -->
		<div class="waypoint-body">
			<div class="waypoint-name">{waypoint.name}</div>
			{#if typeLabel || waypoint.elevation_m || arrival}
				<div class="waypoint-meta">
					{#if typeLabel}<span>{typeLabel}</span><span class="waypoint-meta-sep">·</span>{/if}
					{#if waypoint.elevation_m}<span>{`${waypoint.elevation_m} m`}</span>{/if}
					{#if (waypoint.elevation_m) && arrival}
						<span class="waypoint-meta-sep">·</span>
					{/if}
					{#if arrival}
						<span data-testid="wp-arrival-{index}">{arrival}</span>
					{/if}
				</div>
			{/if}
		</div>
	</div>

	{#if active}
		<div class="waypoint-actions">
			<Btn
				variant="ghost"
				size="xs"
				data-testid="waypoint-rename-{index}"
				onclick={makeRenameClick()}
				aria-label={$t('trip.wegpunkt.umbenennen')}
			>
				{$t('aktionen.umbenennen')}
			</Btn>
			<Btn
				variant="ghost"
				size="xs"
				data-testid="waypoint-move-{index}"
				onclick={makeMoveClick()}
				aria-label={$t('trip.wegpunkt.verschieben_aria')}
			>
				{$t('trip.wegpunkt.verschieben')}
			</Btn>
			<Btn
				variant="ghost"
				size="xs"
				data-testid="waypoint-delete-{index}"
				onclick={makeDeleteClick()}
				aria-label={$t('trip.wegpunkt.entfernen')}
			>
				{$t('aktionen.delete')}
			</Btn>
		</div>
	{/if}
</div>

<style>
	.waypoint-card {
		padding: 12px 18px;
		border-left: 3px solid transparent;
		cursor: pointer;
		transition: background 0.1s ease;
	}
	.waypoint-card:hover {
		background: var(--g-accent-tint-faint);
	}
	.waypoint-card--active {
		background: var(--g-accent-tint-soft);
		border-left: 3px solid var(--g-accent);
	}
	.waypoint-card-row {
		display: flex;
		align-items: center;
		gap: 10px;
	}
	.waypoint-pin {
		width: 22px;
		height: 22px;
		border-radius: 50%;
		border: 2px solid var(--g-accent);
		background: var(--g-card);
		color: var(--g-accent-deep, var(--g-accent));
		font-family: var(--g-font-data);
		font-size: 10px;
		font-weight: 700;
		display: inline-flex;
		align-items: center;
		justify-content: center;
		flex-shrink: 0;
		line-height: 1;
	}
	.waypoint-pin--active {
		background: var(--g-accent-deep);
		color: var(--g-on-accent);
	}
	.waypoint-body {
		flex: 1;
		min-width: 0;
	}
	.waypoint-name {
		font-size: 13px;
		font-weight: 600;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
		color: var(--g-ink-1, inherit);
	}
	.waypoint-meta {
		font-size: 10px;
		font-family: var(--g-font-data);
		color: var(--g-ink-3);
		display: flex;
		gap: 4px;
		align-items: center;
	}
	/* #2879: Trenner ohne Opacity-Verdünnung (vorher 0.6 ⇒ 2,5:1) — Farbe --g-ink-3 der Meta-Zeile. */
	.waypoint-meta-sep {
		color: inherit;
	}
	.waypoint-actions {
		display: flex;
		gap: 6px;
		margin-top: 8px;
		margin-left: 32px;
	}
</style>
