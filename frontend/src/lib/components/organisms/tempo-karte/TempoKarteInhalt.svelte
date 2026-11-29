<script lang="ts">
	// Issue #3196 (ADR-0108 Nr. 2): Organismus der Karte „Fortbewegung + Grundtempo" (Seite:
	// shared/TempoKarte.svelte, ADR-0112). EINE Komponente für Anlegen und Bearbeiten. Auf-/Abstiegsraten
	// folgen dem Grundtempo und sind nirgends sichtbar. Wechsel der Fortbewegung setzt das
	// Grundtempo auf den Vorschlagswert (wechsleFortbewegung). Kein eigenes Speichern:
	// `onchange` meldet den neuen Stand, der Aufrufer speichert (Autosave/ETag-Pfad).
	// Spec: docs/specs/modules/feat_3196_trip_tempo_etappen.md (AC-1, AC-4, AC-7, AC-9).
	import type { Fortbewegung, Tempo } from '$lib/types';
	import { FORTBEWEGUNGEN, wechsleFortbewegung } from '$lib/utils/naismith';
	import { formatGrundtempo, grundtempoEingabe } from '$lib/components/organisms/tempo-karte/grundtempoEingabe';
	import { t, locale, type MessageKey } from '$lib/i18n';

	// Issue #3197: `nurGrundtempo` = Karte „Tempo ändern" einer Etappe — ohne Fortbewegung (bleibt
	// trip-weit, ADR-0108), mit der Aktion „Trip-Tempo verwenden" (`ontriptempo`).
	interface Props {
		tempo: Tempo;
		onchange?: (tempo: Tempo) => void;
		nurGrundtempo?: boolean;
		ontriptempo?: () => void;
	}
	let { tempo, onchange, nurGrundtempo = false, ontriptempo }: Props = $props();

	const NAME: Record<Fortbewegung, MessageKey> = {
		fuss: 'trip.tempo.fuss',
		rad: 'trip.tempo.rad',
		mtb: 'trip.tempo.mtb',
		ski: 'trip.tempo.ski'
	};

	function waehle(f: Fortbewegung): void {
		if (f === tempo.fortbewegung) return;
		onchange?.(wechsleFortbewegung(tempo, f));
	}
	// #3527 (Mockup Fassung 4 „4,0 km/h“): Wert sprachrichtig mit einer Nachkommastelle; daher
	// Textfeld mit Dezimaltastatur statt type=number (das nimmt kein Komma als Wert an). Die Eingabe
	// prüft grundtempoEingabe strikt (AC-2a): ungültig ⇒ Feld zeigt wieder den gültigen Wert.
	const wertText = $derived(formatGrundtempo(tempo.grundtempo_kmh, $locale));
	function grundtempo(e: Event): void {
		grundtempoEingabe(e.currentTarget as HTMLInputElement, tempo, $locale, onchange);
	}
</script>

<div class="tempo-karte" data-testid="tempo-karte">
	{#if !nurGrundtempo}<div class="tempo-feld">
		<span class="tempo-label">{$t('trip.tempo.fortbewegung')}</span>
		<div data-slot="segmented" data-variant="kompakt" role="group" aria-label={$t('trip.tempo.fortbewegung')}>
			{#each FORTBEWEGUNGEN as f (f)}
				<button
					type="button"
					data-slot="segmented-item"
					data-active={tempo.fortbewegung === f ? 'true' : 'false'}
					aria-pressed={tempo.fortbewegung === f}
					data-testid="tempo-fortbewegung-{f}"
					onclick={() => waehle(f)}>{$t(NAME[f])}</button
				>
			{/each}
		</div>
	</div>{/if}
	<label class="tempo-feld">
		<span class="tempo-label">{$t('trip.tempo.grundtempo')}</span>
		<span class="tempo-eingabe">
			<input
				class="tempo-zahl"
				type="text"
				inputmode="decimal"
				autocomplete="off"
				value={wertText}
				data-testid="tempo-grundtempo"
				onchange={grundtempo}
				onblur={grundtempo}
			/>
			<!-- #3527: Einheit sichtbar hinter der Zahl („4,0 km/h“), Desktop und Handy. -->
			<span class="tempo-einheit" aria-hidden="true">{$t('trip.tempo.einheit')}</span>
		</span>
	</label>
	{#if nurGrundtempo}
		<button type="button" class="tempo-trip-verwenden" data-testid="tempo-trip-verwenden" onclick={() => ontriptempo?.()}
			>{$t('trip.tempo.trip_tempo_verwenden')}</button
		>
	{:else}
		<span class="tempo-hinweis">{$t('trip.tempo.hinweis')}</span>
	{/if}
</div>

<style>
	.tempo-karte {
		display: flex;
		flex-wrap: wrap;
		align-items: flex-end;
		gap: var(--g-s-4) var(--g-s-5);
		padding: var(--g-size-14px) var(--g-s-5);
		border: 1px solid var(--g-rule);
		border-radius: var(--g-r-3);
		background: var(--g-card);
	}
	/* Tastaturfokus sichtbar wie beim Segmented als radiogroup (app.css, #2881). */
	.tempo-karte button:focus-visible {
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
	.tempo-eingabe {
		display: inline-flex;
		align-items: center;
		gap: var(--g-s-2);
	}
	/* #3527: Eingabefeld wie Mockup `.input` (36 × 96, Mono 14px, paper, Rahmen rule, Radius 4). */
	.tempo-zahl {
		box-sizing: border-box;
		width: var(--g-size-96px);
		height: var(--g-size-36px);
		padding: 0 var(--g-size-10px);
		border: 1px solid var(--g-rule);
		border-radius: var(--g-r-2);
		background: var(--g-paper);
		color: var(--g-ink);
		font-family: var(--g-font-mono);
		font-size: var(--g-size-14px);
		font-variant-numeric: tabular-nums;
	}
	.tempo-hinweis {
		font-size: var(--g-size-12-5px);
		color: var(--g-ink-3);
		max-width: var(--g-size-420px);
	}
	.tempo-trip-verwenden {
		min-height: var(--g-tap-min);
		padding: 0 var(--g-s-3);
		border: 1px solid var(--g-rule);
		border-radius: var(--g-r-2);
		background: var(--g-card);
		color: var(--g-ink);
		font: inherit;
		cursor: pointer;
	}
	.tempo-einheit {
		font-family: var(--g-font-mono);
		font-size: var(--g-size-14px);
		color: var(--g-ink-2);
	}
	/* #3527 Handy (Mockup Fassung 4, AC-3): „Fortbewegung“ und „Grundtempo“ nebeneinander in EINER
	   Zeile (Beschriftungen darüber), der Hinweis bzw. „Trip-Tempo verwenden“ in eigener Zeile darunter.
	   Raster statt umbrechendem Flex: die Zeile bricht nicht still um (Höhen-Ratsche AC13_TEMPO_KARTE_3196).
	   Das Zahlenfeld behält die Touch-Höhe 44px und 16px Schrift (kein Zoom beim Fokus auf iOS, #3010);
	   56px Breite (wie vor #3527) fassen „60,0“, damit beide Felder bei 375 px nebeneinander passen.
	   Abstände knapp (12/8/4px), damit die Etappenliste bei 375×667 über der Navigation beginnt. */
	@media (max-width: 899px) {
		.tempo-karte {
			display: grid;
			grid-template-columns: auto auto;
			justify-content: start;
			align-items: end;
			gap: var(--g-s-2) var(--g-s-3);
			padding: var(--g-s-3) var(--g-s-4);
		}
		/* Beschriftung 4px über dem Feld wie Mockup `.field label` (margin-bottom 4px). */
		.tempo-feld {
			gap: var(--g-s-1);
		}
		.tempo-hinweis,
		.tempo-trip-verwenden {
			grid-column: 1 / -1;
		}
		/* Vier Segmente in EINER Reihe (sonst bricht die Gruppe auf 375 px um). */
		.tempo-karte [data-slot='segmented'] {
			flex-wrap: nowrap;
		}
		.tempo-karte [data-slot='segmented-item'] {
			padding: var(--g-s-1) var(--g-size-6px);
			white-space: nowrap;
		}
		.tempo-label {
			white-space: nowrap;
		}
		.tempo-zahl {
			width: var(--g-size-56px);
			height: var(--g-tap-min);
			padding: 0 var(--g-size-6px);
			font-size: var(--g-text-16px);
		}
		.tempo-trip-verwenden {
			justify-self: start;
		}
	}
</style>
