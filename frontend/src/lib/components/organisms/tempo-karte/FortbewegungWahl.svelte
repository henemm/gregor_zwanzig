<script lang="ts">
	// Issue #4197: Auswahl „Fortbewegung“ (aus TempoKarteInhalt herausgelöst) — EINE Darstellung für die
	// Tempo-Karte des Trips und den Reiter Wetter des Ortsvergleichs. Kein eigenes Speichern.
	import type { Fortbewegung } from '$lib/types';
	import { FORTBEWEGUNGEN } from '$lib/utils/naismith';
	import { t, type MessageKey } from '$lib/i18n';

	/** `wert` fehlt = keine Wahl aktiv. `onwahl` nur bei einer Änderung. */
	interface Props {
		wert?: Fortbewegung;
		onwahl: (f: Fortbewegung) => void;
	}
	let { wert, onwahl }: Props = $props();

	const NAME: Record<Fortbewegung, MessageKey> = {
		fuss: 'trip.tempo.fuss',
		rad: 'trip.tempo.rad',
		mtb: 'trip.tempo.mtb',
		ski: 'trip.tempo.ski'
	};

	function waehle(f: Fortbewegung): void {
		if (f !== wert) onwahl(f);
	}
</script>

<div class="tempo-feld">
	<span class="tempo-label">{$t('trip.tempo.fortbewegung')}</span>
	<div data-slot="segmented" data-variant="kompakt" role="group" aria-label={$t('trip.tempo.fortbewegung')}>
		{#each FORTBEWEGUNGEN as f (f)}
			<button
				type="button"
				data-slot="segmented-item"
				data-active={wert === f ? 'true' : 'false'}
				aria-pressed={wert === f}
				data-testid="tempo-fortbewegung-{f}"
				onclick={() => waehle(f)}>{$t(NAME[f])}</button
			>
		{/each}
	</div>
</div>

<style>
	/* Tastaturfokus sichtbar wie beim Segmented als radiogroup (app.css, #2881). */
	.tempo-feld button:focus-visible {
		outline: var(--g-size-2px) solid var(--g-accent);
		outline-offset: calc(-1 * var(--g-size-3px));
	}
	.tempo-feld {
		display: flex;
		flex-direction: column;
		gap: var(--g-size-6px);
	}
	/* #3527: Feld-Label wie Mockup `.field label` (Mono 10px, Versal, .08em, ink-3). */
	.tempo-label {
		font-family: var(--g-font-mono);
		font-size: var(--g-size-10px);
		letter-spacing: var(--g-size-0-08em);
		text-transform: uppercase;
		color: var(--g-ink-3);
	}
	/* #3527 Handy: vier Segmente in EINER Reihe (sonst bricht die Gruppe auf 375 px um). */
	@media (max-width: 899px) {
		.tempo-feld {
			gap: var(--g-s-1);
		}
		.tempo-feld [data-slot='segmented'] {
			flex-wrap: nowrap;
		}
		.tempo-feld [data-slot='segmented-item'] {
			padding: var(--g-s-1) var(--g-size-6px);
			white-space: nowrap;
		}
		.tempo-label {
			white-space: nowrap;
		}
	}
</style>
