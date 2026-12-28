<script lang="ts">
	// Issue #4148 (Epic #4120, PWA-27) — Inhalt der Seite „Was ist neu“: Titel, Einleitung,
	// je Neuerung eine Karte mit Version, Datum, Kanal-Etiketten (Variante B, PO 28.12.2026),
	// Satz und Punkten. Ausgabe nur als Text. Kartenmuster wie /hilfe.
	// Spec: docs/specs/modules/was_ist_neu.md
	import { t, locale, type MessageKey } from '$lib/i18n';
	import { versionText, type Kanal, type Neuigkeit } from '$lib/neuigkeiten/neuigkeiten';

	let { eintraege }: { eintraege: Neuigkeit[] } = $props();

	const ETIKETT: Record<Kanal, MessageKey> = {
		app: 'neuigkeiten.kanal.app',
		mail: 'neuigkeiten.kanal.mail',
		telegram: 'neuigkeiten.kanal.telegram',
		sms: 'neuigkeiten.kanal.sms'
	};
</script>

<div class="rahmen">
	<h1>{$t('neuigkeiten.titel')}</h1>
	<p class="lead">{$t('neuigkeiten.einleitung')}</p>

	{#each eintraege as e (e.nummer)}
		<section data-testid="neuigkeit-{e.nummer}" class="karte">
			<div class="kopf">
				<span data-testid="neuigkeit-version" class="mono version">{versionText(e, $locale)}</span>
				<ul class="kanaele">
					{#each e.kanaele as k (k)}
						<li data-testid="neuigkeit-kanal" class="mono kanal">{$t(ETIKETT[k])}</li>
					{/each}
				</ul>
			</div>
			<h2>{e.satz}</h2>
			{#if e.punkte.length > 0}
				<ul data-testid="neuigkeit-punkte" class="punkte">
					{#each e.punkte as p (p)}
						<li>{p}</li>
					{/each}
				</ul>
			{/if}
		</section>
	{/each}
</div>

<style>
	.rahmen {
		max-width: calc(var(--g-size-420px) * 1.8);
		padding: var(--g-s-6) var(--g-s-6) var(--g-s-16);
		overflow-wrap: anywhere;
	}
	h1 {
		font-size: var(--g-size-28px);
		font-weight: 600;
		margin: 0 0 var(--g-s-2);
		color: var(--g-ink);
	}
	.lead {
		font-size: var(--g-size-14px);
		line-height: 1.55;
		margin: 0 0 var(--g-s-5);
		color: var(--g-ink-2);
	}
	.karte {
		background: var(--g-card);
		border: 1px solid var(--g-rule);
		border-radius: var(--g-r-4);
		padding: var(--g-s-4) var(--g-s-5);
		margin-bottom: var(--g-s-4);
	}
	/* Viele Etiketten rutschen auf dem Handy unter die Version statt sie zu quetschen. */
	.kopf {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: var(--g-s-1) var(--g-s-2);
		margin-bottom: var(--g-s-2);
	}
	.version {
		font-size: var(--g-text-12px);
		color: var(--g-ink-3);
	}
	.kanaele {
		display: flex;
		flex-wrap: wrap;
		gap: var(--g-s-1);
		list-style: none;
		margin: 0;
		padding: 0;
	}
	.kanal {
		font-size: var(--g-size-10-5px);
		letter-spacing: var(--g-size-0-08em);
		padding: var(--g-size-2px) var(--g-s-2);
		border: 1px solid var(--g-ink-3);
		border-radius: var(--g-r-pill);
		color: var(--g-ink-2);
	}
	h2 {
		font-size: var(--g-text-16px);
		font-weight: 600;
		line-height: 1.35;
		margin: 0;
		color: var(--g-ink);
	}
	.punkte {
		list-style: disc;
		margin: var(--g-s-1) 0 0;
		padding-left: var(--g-s-5);
		font-size: var(--g-size-14px);
		line-height: 1.55;
		color: var(--g-ink-2);
	}
</style>
