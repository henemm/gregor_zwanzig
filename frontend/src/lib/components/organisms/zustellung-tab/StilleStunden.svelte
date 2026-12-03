<script lang="ts">
	// Issue #2795 S3b, Teilschritt 1b (AC-24, AC-26): Stille Stunden (von–bis + Schalter) und
	// darunter „Anpassen“ mit dem Mindestabstand zwischen zwei Alarmen derselben Metrik
	// (`alert_cooldown_minutes`, zeigt den gespeicherten Wert, Standard 120). Speichert nicht selbst.
	import { Input, Switch } from '$lib/components/atoms';
	import { Aufklapper, Einstellungszeile } from '$lib/components/molecules';
	import UhrzeitFeld from '$lib/components/molecules/UhrzeitFeld.svelte';
	import { t } from '$lib/i18n';
	import type { ZustellungStand } from '../../shared/zustellung-tab/zustellungModell.ts';
	import { MIN_RUHEZEIT_MINUTEN, ruhezeitGueltig } from '../../shared/zustellung-tab/zustellungModell.ts';

	interface Props {
		stand: ZustellungStand;
		onaendern: (neu: ZustellungStand) => void;
	}
	let { stand, onaendern }: Props = $props();

	// Minutenfeld: jede gueltige Eingabe (ganze Zahl >= 15, #3720) geht sofort als neuer Stand an den
	// Speicherer (entprellt, ueberlebt so ein Neuladen ohne Verlassen des Felds, #2316/#2317 wie
	// das fruehere Cooldown-Feld); ungueltige Zwischenstaende (leer, Komma, < 15) werden nie gemeldet.
	function cooldownEingabe(e: Event): void {
		const roh = (e.currentTarget as HTMLInputElement).value.trim();
		const n = Number(roh);
		if (roh !== '' && ruhezeitGueltig(n) && n !== stand.cooldown) onaendern({ ...stand, cooldown: n });
	}
	// Beim Verlassen: ungueltige Eingabe (auch < 15) auf den gespeicherten Wert zuruecksetzen.
	function cooldownUebernehmen(e: Event): void {
		const roh = (e.currentTarget as HTMLInputElement).value.trim();
		const n = Number(roh);
		if (roh === '' || !ruhezeitGueltig(n)) {
			(e.currentTarget as HTMLInputElement).value = String(stand.cooldown);
			return;
		}
		if (n !== stand.cooldown) onaendern({ ...stand, cooldown: n });
	}
</script>

<div class="zt-karte" data-abschnitt="stille-stunden">
	<div class="zt-zeile">
		<div class="zt-text">
			<b>{$t('zustellung.stille.titel')}</b>
			<small data-testid="zustellung-stille-unterzeile">{$t('zustellung.stille.unterzeile')}</small>
		</div>
		<div class="zt-bedienung">
			<UhrzeitFeld value={stand.stilleVon} testid="zustellung-stille-von" ariaLabel={$t('zustellung.stille.von')} onchange={(hhmm) => onaendern({ ...stand, stilleVon: hhmm })} />
			<span class="zt-strich" aria-hidden="true">–</span>
			<UhrzeitFeld value={stand.stilleBis} testid="zustellung-stille-bis" ariaLabel={$t('zustellung.stille.bis')} onchange={(hhmm) => onaendern({ ...stand, stilleBis: hhmm })} />
			<Switch
				checked={stand.stilleAn}
				tap
				aria-label={$t('zustellung.stille.titel')}
				testid="zustellung-stille-schalter"
				onchange={(an) => onaendern({ ...stand, stilleAn: an })}
			/>
		</div>
	</div>
	<Aufklapper titel={$t('zustellung.anpassen.titel')} testid="zustellung-anpassen">
		<Einstellungszeile titel={$t('zustellung.anpassen.cooldown')} hinweis={$t('zustellung.anpassen.cooldown_sub')}>
			<span class="zt-minuten">
				<Input
					type="number"
					min={MIN_RUHEZEIT_MINUTEN}
					step="1"
					inputmode="numeric"
					value={stand.cooldown}
					aria-label={$t('zustellung.anpassen.minuten')}
					data-testid="zustellung-cooldown"
					oninput={cooldownEingabe}
					onchange={cooldownUebernehmen}
				/>
			</span>
			<span class="zt-einheit">{$t('zustellung.anpassen.minuten')}</span>
		</Einstellungszeile>
	</Aufklapper>
</div>

<style>
	.zt-karte {
		border: 1px solid var(--g-rule);
		border-radius: var(--g-r-3);
		background: var(--g-card);
	}
	.zt-zeile {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: var(--g-size-10px) var(--g-s-4);
		padding: var(--g-size-14px) var(--g-s-5);
	}
	.zt-text {
		display: flex;
		flex-direction: column;
		gap: var(--g-size-2px);
	}
	.zt-text small,
	.zt-einheit {
		font-size: var(--g-size-12-5px);
		color: var(--g-ink-2);
	}
	.zt-bedienung {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: var(--g-s-2);
	}
	.zt-strich {
		color: var(--g-ink-2);
	}
	.zt-minuten {
		display: inline-block;
		width: var(--g-size-72px);
	}
	/* Mockup `.input` (Z. 85), wie die Zeitfelder (molecules/UhrzeitFeld): beige Flaeche, feiner Rand,
	   kleiner Radius, Mono mit Tabellenziffern. */
	.zt-minuten :global([data-slot='input']) {
		min-height: var(--g-s-10);
		padding: 0 var(--g-s-3);
		border: 1px solid var(--g-rule);
		border-radius: var(--g-r-2);
		background: var(--g-paper);
		color: var(--g-ink);
		font-family: var(--g-font-mono);
		font-feature-settings: 'tnum', 'zero';
		font-size: var(--g-size-14px);
	}
	.zt-minuten :global([data-slot='input']:focus-visible) {
		border-color: var(--g-ink);
	}
	@media (max-width: 899px), (pointer: coarse) {
		.zt-minuten :global([data-slot='input']) {
			font-size: var(--g-text-16px);
		}
	}
</style>
