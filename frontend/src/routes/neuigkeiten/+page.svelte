<script lang="ts">
	// Issue #4148 (Epic #4120, PWA-27) — Seite „Was ist neu“, nur fuer Angemeldete
	// (nicht in publicPaths). Duenne Seite (ADR-0112): Aufbau in NeuigkeitenListe.
	// Das Oeffnen der Liste gilt als gelesen (Merker im Geraet).
	// Spec: docs/specs/modules/was_ist_neu.md
	import { onMount } from 'svelte';
	import { t, locale } from '$lib/i18n';
	import { eintraege, gesehenMerken } from '$lib/neuigkeiten/neuigkeiten';
	import NeuigkeitenListe from '$lib/components/organisms/neuigkeiten/NeuigkeitenListe.svelte';

	onMount(() => gesehenMerken());
</script>

<svelte:head>
	<title>{$t('neuigkeiten.titel')}</title>
</svelte:head>

<NeuigkeitenListe eintraege={eintraege($locale)} />
