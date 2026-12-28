<!--
	Issue #4128 (PWA-07) — App-interne Fehlerseite. Spec:
	docs/specs/modules/pwa_dienst_gestoert.md, Abschnitt E.
	Status >= 500: derselbe Text wie static/stoerung.html, aus dem Katalog
	(ohne Knopf- und Statuszeile). Alle anderen Status (404, 403, ...): genau
	die Anzeige der SvelteKit-Standard-Fehlerseite wie vor der Aenderung.
-->
<script lang="ts">
	import { page } from '$app/state';
	import { t } from '$lib/i18n';
	import { istDienstStoerung } from '$lib/pwa/stoerung.js';
</script>

{#if istDienstStoerung(page.status)}
	<main class="dienst-gestoert" data-testid="dienst-gestoert">
		<h1>{$t('fehler.dienst_gestoert.titel')}</h1>
		<p>{$t('fehler.dienst_gestoert.text')}</p>
		<p class="hinweis">{$t('fehler.dienst_gestoert.hinweis')}</p>
	</main>
{:else}
	<h1>{page.status}</h1>
	<p>{page.error?.message}</p>
{/if}

<style>
	.dienst-gestoert {
		max-width: 26rem;
		margin: 48px auto;
		padding: 24px;
		background: var(--g-card);
		color: var(--g-ink);
		border: 1px solid var(--g-ink-faint);
		border-radius: 0.75rem;
	}
	.dienst-gestoert h1 {
		margin: 0 0 12px;
		font-size: 22px;
		line-height: 1.25;
		font-weight: 700;
	}
	.dienst-gestoert p {
		margin: 0 0 20px;
		font-size: 15px;
		color: var(--g-ink-muted);
	}
	.dienst-gestoert .hinweis {
		margin: 0;
		padding: 10px 12px;
		border-left: 3px solid var(--g-danger);
		background: var(--g-danger-bg);
		color: var(--g-danger-fg);
		font-size: 14px;
		font-weight: 600;
	}
</style>
