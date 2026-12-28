<script lang="ts" module>
	// Issue #4132 (PWA-19) — Claude verbinden: Anleitung und Trennen in der App.
	// Vorbild: unified-inbox-app oberflaeche/app.js (#verbinden, #zugang). Die
	// Karte zeigt sich nur, wenn der Nutzer den Konnektor nutzen darf; die
	// Liste und das Trennen laufen ueber die Sitzung (Go: /api/mcp/verbindungen),
	// der Nutzer kommt dort aus dem Auth-Kontext.
	import { api } from '$lib/api.js';

	export type Verbindung = { id: string; name: string; erneuert: string };
	export type Verbindungen = { freigegeben: boolean; adresse: string; verbindungen: Verbindung[] };

	export async function ladeVerbindungen(): Promise<Verbindungen> {
		return api.get<Verbindungen>('/api/mcp/verbindungen');
	}

	/** Ohne Kennung enden alle Verbindungen des Nutzers. */
	export async function trenneVerbindung(id: string | null = null): Promise<void> {
		await api.del('/api/mcp/verbindungen' + (id ? `?id=${encodeURIComponent(id)}` : ''));
	}
</script>

<script lang="ts">
	import { untrack, onMount } from 'svelte';
	import * as Card from '$lib/components/ui/card/index.js';
	import { Btn } from '$lib/components/atoms';
	import { t, locale } from '$lib/i18n';

	// `anfang` nur fuer SSR-Nachweise; die Kontoseite bindet die Karte ohne Props ein.
	let { anfang }: { anfang?: Verbindungen } = $props();
	let stand = $state<Verbindungen | null>(untrack(() => anfang ?? null));
	let fehler = $state('');
	let meldung = $state('');
	let kopiert = $state(false);
	let laeuft = $state(false);

	async function neuLaden() {
		try {
			stand = await ladeVerbindungen();
			fehler = '';
		} catch {
			fehler = $t('aktionen.claude_verbinden.fehler_laden');
		}
	}

	async function trennen(id: string | null = null) {
		laeuft = true;
		meldung = '';
		try {
			await trenneVerbindung(id);
			meldung = $t('aktionen.claude_verbinden.getrennt');
			await neuLaden();
		} catch {
			fehler = $t('aktionen.claude_verbinden.fehler_trennen');
		} finally {
			laeuft = false;
		}
	}

	async function kopieren() {
		try {
			await navigator.clipboard.writeText(stand?.adresse ?? '');
			kopiert = true;
			setTimeout(() => (kopiert = false), 3000);
		} catch {
			/* Adresse bleibt markierbar sichtbar */
		}
	}

	const datum = (iso: string) => new Date(iso).toLocaleDateString($locale);

	onMount(() => {
		if (!anfang) neuLaden();
	});
</script>

{#if stand?.freigegeben}
	<Card.Root data-testid="claude-verbinden-card">
		<Card.Header>
			<Card.Title>{$t('aktionen.claude_verbinden.titel')}</Card.Title>
		</Card.Header>
		<Card.Content class="space-y-4">
			<p class="text-sm text-muted-foreground">{$t('aktionen.claude_verbinden.einleitung')}</p>

			<div>
				<h3 class="mb-2 text-sm font-semibold">{$t('aktionen.claude_verbinden.schritte_titel')}</h3>
				<ol class="list-decimal space-y-1 pl-5 text-sm" data-testid="claude-anleitung">
					<li>{$t('aktionen.claude_verbinden.schritt1')}</li>
					<li>
						{$t('aktionen.claude_verbinden.schritt2')}
						<div class="my-1 flex flex-wrap items-center gap-2">
							<code class="break-all rounded bg-muted px-2 py-1 text-sm" data-testid="claude-adresse">{stand.adresse}</code>
							<Btn variant="outline" data-testid="claude-adresse-kopieren" onclick={kopieren}>
								{kopiert ? $t('aktionen.claude_verbinden.kopiert') : $t('aktionen.claude_verbinden.kopieren')}
							</Btn>
						</div>
					</li>
					<li>{$t('aktionen.claude_verbinden.schritt3')}</li>
					<li>{$t('aktionen.claude_verbinden.schritt4')}</li>
				</ol>
			</div>

			<p class="text-sm" data-testid="claude-nur-lesen">{$t('aktionen.claude_verbinden.nur_lesen')}</p>

			<div>
				<h3 class="mb-2 text-sm font-semibold">{$t('aktionen.claude_verbinden.verbindungen_titel')}</h3>
				{#if stand.verbindungen.length === 0}
					<p class="text-sm text-muted-foreground" data-testid="claude-keine">{$t('aktionen.claude_verbinden.keine')}</p>
				{:else}
					<ul class="space-y-2">
						{#each stand.verbindungen as v (v.id)}
							<li class="flex items-center justify-between gap-2 text-sm" data-testid="claude-verbindung">
								<span>
									<span class="font-medium">{v.name}</span>
									<span class="block text-muted-foreground">{$t('aktionen.claude_verbinden.erneuert', { datum: datum(v.erneuert) })}</span>
								</span>
								<Btn variant="outline" data-testid="claude-trennen" disabled={laeuft} onclick={() => trennen(v.id)}>
									{$t('aktionen.claude_verbinden.trennen')}
								</Btn>
							</li>
						{/each}
					</ul>
					{#if stand.verbindungen.length > 1}
						<Btn class="mt-3" variant="destructive" data-testid="claude-alle-trennen" disabled={laeuft} onclick={() => trennen()}>
							{$t('aktionen.claude_verbinden.alle_trennen')}
						</Btn>
					{/if}
				{/if}
			</div>

			{#if meldung}
				<p class="text-sm" role="status" data-testid="claude-getrennt">{meldung}</p>
			{/if}
			{#if fehler}
				<p class="text-sm text-[var(--g-danger-fg)]" role="alert" data-testid="claude-fehler">{fehler}</p>
			{/if}
		</Card.Content>
	</Card.Root>
{/if}
