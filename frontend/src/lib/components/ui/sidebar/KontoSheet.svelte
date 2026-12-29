<script lang="ts">
	// Mobile-Shell S2 — Konto-Sheet: ersetzt den mobilen Drawer (Hamburger).
	// Oeffnet sich von unten ueber den Konto-Kreis der Tabbar. Inhalt (PO
	// 2026-09-19): Kanaele & Empfaenger · Einstellungen · System-Status ·
	// Dunkles Design · Was ist neu (#4148, BED-09) · Datenexport · Abmelden. KEINE Benachrichtigungen-Zeile,
	// bis ein echter Posteingang existiert (#1701).
	// Soll: Design-Canvas „Gregor Mobile Shell", Artboard „Konto-Sheet".
	// Konzept: docs/design-requests/mobile_shell_ohne_topbar.md §3, §8.
	import Sheet from '$lib/components/mobile/Sheet.svelte';
	import { Switch } from '$lib/components/atoms';
	import MessageSquare from '@lucide/svelte/icons/message-square';
	import SettingsIcon from '@lucide/svelte/icons/settings';
	import MonitorIcon from '@lucide/svelte/icons/monitor';
	import DownloadIcon from '@lucide/svelte/icons/download';
	import MoonIcon from '@lucide/svelte/icons/moon';
	import LogOut from '@lucide/svelte/icons/log-out';
	import ShieldIcon from '@lucide/svelte/icons/shield';
	import XIcon from '@lucide/svelte/icons/x';
	import HelpIcon from '@lucide/svelte/icons/circle-question-mark';
	import StarIcon from '@lucide/svelte/icons/star';
	import { t, locale } from '$lib/i18n';
	import { aktuelleVersion, versionText } from '$lib/neuigkeiten/neuigkeiten';

	interface Props {
		open: boolean;
		onClose: () => void;
		initials: string;
		displayName?: string | null;
		userId?: string | null;
		isAdmin?: boolean;
		darkMode: boolean;
		ontoggleDark: () => void;
		/** #4151: sofortige Pruefung auf eine neue Version. */
		onVersionSuchen: () => Promise<'neu' | 'keine' | 'fehler'>;
	}

	let { open, onClose, initials, displayName, userId, isAdmin = false, darkMode, ontoggleDark, onVersionSuchen }: Props = $props();

	// Anzeigename hat Vorrang (#642); die Login-Kennung steht darunter, wenn sie
	// etwas anderes sagt.
	const name = $derived((displayName && displayName.trim()) || userId || '');
	const sub = $derived(userId && userId !== name ? userId : null);

	const version = aktuelleVersion();

	// #4151 (BED-09): „Nach neuer Version suchen“ — sofortige Pruefung, Ergebnis als kurzer Satz.
	// i18n-dynamic: neuigkeiten.suchen.
	let suchStatus = $state<'ruhig' | 'sucht' | 'keine' | 'fehler'>('ruhig');
	async function versionSuchen(): Promise<void> {
		if (suchStatus === 'sucht') return;
		suchStatus = 'sucht';
		const ergebnis = await onVersionSuchen();
		suchStatus = ergebnis === 'neu' ? 'ruhig' : ergebnis;
		if (ergebnis === 'neu') onClose();
	}

	const links = $derived([
		{ href: '/account#kanaele', label: $t('nav.konto_sheet.kanaele_empfaenger'), icon: MessageSquare, testid: 'konto-sheet-kanaele' },
		{ href: '/account', label: $t('nav.konto_sheet.einstellungen'), icon: SettingsIcon, testid: 'konto-sheet-einstellungen' },
		{ href: '/account#system-status', label: $t('nav.system_status'), icon: MonitorIcon, testid: 'konto-sheet-status' },
		// Issue #2521 S3 — Hilfeseite.
		{ href: '/hilfe', label: $t('nav.hilfe'), icon: HelpIcon, testid: 'konto-sheet-hilfe' },
	]);
</script>

<Sheet {open} {onClose} snap="auto">
	<div data-testid="konto-sheet" role="dialog" aria-label={$t('nav.konto')} class="konto">
		<div class="konto__kopf">
			<span class="konto__avatar mono" aria-hidden="true">{initials}</span>
			<div class="konto__name">
				<div data-testid="konto-sheet-name">{name}</div>
				{#if sub}<div class="mono konto__sub">{sub}</div>{/if}
			</div>
			<button type="button" class="konto__close" aria-label={$t('nav.konto_sheet.schliessen')} onclick={onClose}>
				<XIcon class="size-[18px]" />
			</button>
		</div>

		<div class="konto__liste">
			{#each links as l (l.href)}
				<a href={l.href} data-testid={l.testid} class="konto__zeile" onclick={onClose}>
					<svelte:component this={l.icon} class="size-[22px] shrink-0" />
					<span class="konto__label">{l.label}</span>
					<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="var(--g-ink-4)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 6l6 6-6 6" /></svg>
				</a>
			{/each}
			<div class="konto__zeile" data-testid="konto-sheet-dark">
				<MoonIcon class="size-[22px] shrink-0" />
				<span class="konto__label">{$t('nav.konto_sheet.dunkles_design')}</span>
				<Switch checked={darkMode} size="lg" tone="accent" aria-label={$t('nav.konto_sheet.dunkles_design')} onchange={ontoggleDark} />
			</div>
			{#if isAdmin}
				<a href="/admin" data-testid="konto-sheet-admin" class="konto__zeile" onclick={onClose}>
					<ShieldIcon class="size-[22px] shrink-0" />
					<span class="konto__label">{$t('nav.admin')}</span>
					<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="var(--g-ink-4)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 6l6 6-6 6" /></svg>
				</a>
			{/if}
			<a href="/neuigkeiten" data-testid="konto-sheet-neuigkeiten" class="konto__zeile" onclick={onClose}>
				<StarIcon class="size-[22px] shrink-0" />
				<span class="konto__label">{$t('neuigkeiten.titel')}</span>
				<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="var(--g-ink-4)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 6l6 6-6 6" /></svg>
			</a>
			<a href="/account#datenexport" data-testid="konto-sheet-export" class="konto__zeile" onclick={onClose}>
				<DownloadIcon class="size-[22px] shrink-0" />
				<span class="konto__label">{$t('nav.konto_sheet.datenexport')}</span>
				<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="var(--g-ink-4)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 6l6 6-6 6" /></svg>
			</a>
		</div>

		<div class="konto__fuss">
			<div>
				<span data-testid="konto-sheet-version" class="konto__version">{version ? versionText(version, $locale) : ''}</span>
				<button type="button" data-testid="version-suchen" class="konto__suchen" disabled={suchStatus === 'sucht'} onclick={versionSuchen}>
					{$t('neuigkeiten.suchen.knopf')}
				</button>
				<div data-testid="version-suchen-status" role="status" class="konto__suchstatus">{suchStatus !== 'ruhig' ? $t(`neuigkeiten.suchen.${suchStatus}`) : ''}</div>
			</div>
			<form method="POST" action="/logout">
				<button type="submit" data-testid="konto-sheet-logout" class="konto__logout">
					<LogOut class="size-[18px]" />
					{$t('nav.abmelden')}
				</button>
			</form>
		</div>
	</div>
</Sheet>

<style>
	.konto {
		display: flex;
		flex-direction: column;
		gap: 14px;
		padding-bottom: env(safe-area-inset-bottom);
		color: var(--g-ink);
	}
	.konto__kopf {
		display: flex;
		align-items: center;
		gap: 12px;
		padding: 8px 4px 6px;
	}
	.konto__avatar {
		width: 44px;
		height: 44px;
		border-radius: 22px;
		/* #2879: Accent unter Text = accent-deep (Weiß 7,45:1 statt 4,34:1). */
		background: var(--g-accent-deep);
		color: var(--g-on-accent);
		display: flex;
		align-items: center;
		justify-content: center;
		font-size: 15px;
		font-weight: 600;
		letter-spacing: 0.02em;
		flex-shrink: 0;
	}
	.konto__name {
		flex: 1;
		min-width: 0;
		font-size: 16px;
		font-weight: 600;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.konto__sub {
		font-size: 12px;
		font-weight: 400;
		color: var(--g-ink-3);
		margin-top: 2px;
	}
	.konto__close {
		width: 44px;
		height: 44px;
		border-radius: 22px;
		border: none;
		background: var(--g-paper);
		color: var(--g-ink);
		display: flex;
		align-items: center;
		justify-content: center;
		cursor: pointer;
		flex-shrink: 0;
	}
	.konto__liste {
		display: flex;
		flex-direction: column;
		border: 1px solid var(--g-rule-soft);
		border-radius: var(--g-r-3);
		overflow: hidden;
	}
	.konto__zeile {
		display: flex;
		align-items: center;
		gap: 12px;
		min-height: 56px;
		padding: 0 16px;
		text-decoration: none;
		color: var(--g-ink);
		font-size: 15px;
		background: var(--g-card);
	}
	/* #4148: Mit acht Zeilen (Admin) braucht das Blatt 618 px, es darf aber nur 84 % der
	   Fensterhoehe nutzen. Unter 736 px laege „Abmelden“ sonst unter dem Bildschirmrand. */
	@media (max-height: 735px) {
		.konto__zeile {
			min-height: 48px;
		}
	}
	.konto__zeile + .konto__zeile {
		border-top: 1px solid var(--g-rule-soft);
	}
	.konto__label {
		flex: 1;
	}
	.konto__fuss {
		display: flex;
		align-items: flex-end;
		justify-content: space-between;
		gap: 12px;
		padding: 2px 4px 0;
	}
	.konto__version {
		font-size: 11px;
		color: var(--g-ink-3);
	}
	.konto__suchen {
		display: block;
		min-height: 44px;
		padding: 0;
		border: none;
		background: transparent;
		font-size: 12px;
		color: var(--g-ink-2);
		text-decoration: underline;
		cursor: pointer;
	}
	.konto__suchen:disabled {
		opacity: 0.6;
	}
	.konto__suchstatus {
		font-size: 11px;
		color: var(--g-ink-3);
	}
	.konto__suchstatus:empty {
		display: none;
	}
	.konto__logout {
		display: inline-flex;
		align-items: center;
		gap: 8px;
		height: 44px;
		padding: 0 14px;
		border: 1px solid var(--g-rule);
		border-radius: var(--g-r-3);
		background: var(--g-card);
		color: var(--g-danger);
		font-size: 15px;
		font-weight: 500;
		cursor: pointer;
	}
</style>
