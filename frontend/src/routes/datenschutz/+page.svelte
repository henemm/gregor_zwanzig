<script lang="ts">
	// Issue #4133 (Teil von #4125, PWA-Standard PWA-20) — Datenschutzseite
	// /datenschutz (DE/EN). Ohne Anmeldung erreichbar (hooks.server.ts, exakter
	// Pfad), ohne Sidebar mit Footer (+layout.svelte). Duenne Seite in SEITEN_SCOPE
	// (Regel (a), ADR-0112): Aufbau im Organismus DatenschutzInhalt.
	// Spec: docs/specs/fast/datenschutzseite-app-4133.md
	import { t } from '$lib/i18n';
	import DatenschutzInhalt from '$lib/components/organisms/datenschutz/DatenschutzInhalt.svelte';
</script>

<svelte:head>
	<title>{$t('datenschutz.titel')}</title>
</svelte:head>

<DatenschutzInhalt />
