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
	import { Card } from '$lib/components/atoms';
	import { AlertRow } from '$lib/components/molecules';
</script>

{#if istDienstStoerung(page.status)}
	<main data-testid="dienst-gestoert">
		<Card>
			<h1>{$t('fehler.dienst_gestoert.titel')}</h1>
			<p>{$t('fehler.dienst_gestoert.text')}</p>
			<AlertRow alert={{ kind: 'dienst', tone: 'bad', msg: $t('fehler.dienst_gestoert.hinweis') }} variant="icon" last />
		</Card>
	</main>
{:else}
	<h1>{page.status}</h1>
	<p>{page.error?.message}</p>
{/if}
