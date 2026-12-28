<script lang="ts">
	// Issue #4133 (Teil von #4125, PWA-Standard PWA-20) — Inhalt der Datenschutzseite
	// /datenschutz: „← Zurück", Titel, Einleitung mit Stand, sieben Karten nach dem
	// Muster der Hilfe-Seite. Wortlaut ist PO-Vorgabe aus der Vorschau (Entwurf A),
	// alle Texte aus dem Katalog datenschutz.*. Die Empfaengerliste „Weitergabe"
	// folgt dem Host-Inventar des Codes (src/app/egress_guard.py,
	// internal/egress/inventory.go); Ratsche:
	// routes/datenschutz/__tests__/datenschutz_seite.test.ts.
	// Spec: docs/specs/fast/datenschutzseite-app-4133.md
	import { t, type MessageKey } from '$lib/i18n';

	const IMPRESSUM_URL = 'https://www.henemm.com/footer-information/imprint/';

	const KARTEN: { id: string; titel: MessageKey; text: MessageKey }[] = [
		{ id: 'konto', titel: 'datenschutz.konto.titel', text: 'datenschutz.konto.text' },
		{ id: 'planungen', titel: 'datenschutz.planungen.titel', text: 'datenschutz.planungen.text' },
		{ id: 'wetterdaten', titel: 'datenschutz.wetterdaten.titel', text: 'datenschutz.wetterdaten.text' },
		{ id: 'zustellung', titel: 'datenschutz.zustellung.titel', text: 'datenschutz.zustellung.text' },
		{ id: 'cookies', titel: 'datenschutz.cookies.titel', text: 'datenschutz.cookies.text' }
	];

	const EMPFAENGER: MessageKey[] = [
		'datenschutz.weitergabe.email',
		'datenschutz.weitergabe.telegram',
		'datenschutz.weitergabe.sms',
		'datenschutz.weitergabe.wetter',
		'datenschutz.weitergabe.warnungen',
		'datenschutz.weitergabe.ortssuche',
		'datenschutz.weitergabe.google'
	];
</script>

<main class="rahmen">
	<a href="/" class="link">{$t('datenschutz.zurueck')}</a>
	<h1>{$t('datenschutz.titel')}</h1>
	<p class="lead">{$t('datenschutz.einleitung')}</p>

	{#each KARTEN as k (k.id)}
		<section data-testid="datenschutz-{k.id}" class="karte">
			<h2>{$t(k.titel)}</h2>
			<p>{$t(k.text)}</p>
		</section>
	{/each}

	<section data-testid="datenschutz-weitergabe" class="karte">
		<h2>{$t('datenschutz.weitergabe.titel')}</h2>
		<p>{$t('datenschutz.weitergabe.einleitung')}</p>
		<ul>
			{#each EMPFAENGER as key (key)}
				<li>{$t(key)}</li>
			{/each}
		</ul>
	</section>

	<section data-testid="datenschutz-rechte" class="karte">
		<h2>{$t('datenschutz.rechte.titel')}</h2>
		<p>{$t('datenschutz.rechte.loeschen', { konto: $t('nav.konto') })}</p>
		<p>
			{$t('datenschutz.rechte.kontakt')}
			<!-- extern wie im Footer: neuer Tab, damit die PWA (Standalone) offen bleibt -->
			<a href={IMPRESSUM_URL} target="_blank" rel="noopener noreferrer" class="link">{$t('bausteine.footer.impressum')}</a>.
		</p>
	</section>
</main>

<style>
	/* Hoher Kontrast (--g-ink / --g-ink-2, nie --g-ink-3/4), Links mit 44px
	   Tippflaeche wie im Footer; overflow-wrap haelt lange Hostnamen auf 390px. */
	.rahmen {
		max-width: var(--g-size-1100px);
		margin: 0 auto;
		padding: var(--g-s-4) var(--g-s-4) var(--g-s-6);
		min-width: 0;
		overflow-wrap: anywhere;
	}
	.link {
		display: inline-flex;
		align-items: center;
		min-height: var(--g-tap-min);
		color: var(--g-ink);
		text-decoration: underline;
	}
	h1 {
		font-size: var(--g-size-28px);
		font-weight: 600;
		margin: var(--g-s-2) 0;
		color: var(--g-ink);
	}
	.lead {
		max-width: 62ch;
		margin: 0 0 var(--g-s-5);
		font-size: var(--g-text-md);
		line-height: 1.55;
		color: var(--g-ink-2);
	}
	.karte {
		background: var(--g-card);
		border: 1px solid var(--g-rule);
		border-radius: var(--g-r-4);
		padding: var(--g-s-4) var(--g-s-5);
		margin-bottom: var(--g-s-4);
	}
	h2 {
		font-size: var(--g-size-18px);
		font-weight: 600;
		margin: 0 0 var(--g-s-2);
		color: var(--g-ink);
	}
	p,
	li {
		font-size: var(--g-text-md);
		line-height: 1.55;
		margin: 0 0 var(--g-s-2);
		color: var(--g-ink-2);
	}
	ul {
		margin: 0;
		padding-left: var(--g-s-5);
	}
</style>
