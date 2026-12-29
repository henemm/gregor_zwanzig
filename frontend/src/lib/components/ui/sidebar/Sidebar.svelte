<script lang="ts">
	// Issue #578 — Sidebar 1:1 nach brand-kit.jsx::BrandSidebar (Zeilen 266–351).
	// Desktop: Inline-Styles + eigene SVG-Icons (kein Lucide, kein Tailwind im aside).
	// Mobile: kein Drawer mehr (Mobile-Shell S2) — Konto/Abmelden liegen im
	// Konto-Sheet (ui/sidebar/KontoSheet.svelte), das die Tabbar oeffnet.
	import UserIcon from '@lucide/svelte/icons/user';
	import MonitorIcon from '@lucide/svelte/icons/monitor';
	import ChevronUp from '@lucide/svelte/icons/chevron-up';
	import LogOut from '@lucide/svelte/icons/log-out';
	import MoonIcon from '@lucide/svelte/icons/moon';
	import SunIcon from '@lucide/svelte/icons/sun';
	import StarIcon from '@lucide/svelte/icons/star';
	import Wordmark from '$lib/components/ui/wordmark/Wordmark.svelte';
	import { t, locale } from '$lib/i18n';
	import { aktuelleVersion, versionText } from '$lib/neuigkeiten/neuigkeiten';

	interface SidebarProps {
		userId: string | null | undefined;
		displayName?: string | null | undefined;
		isAdmin?: boolean;
		currentPath: string;
		darkMode: boolean;
		ontoggleDark: () => void;
		/** #4151: sofortige Pruefung auf eine neue Version. */
		onVersionSuchen: () => Promise<'neu' | 'keine' | 'fehler'>;
	}

	let { userId, displayName, isAdmin = false, currentPath, darkMode, ontoggleDark, onVersionSuchen }: SidebarProps = $props();

	// Issue #642 — Anzeigename hat Vorrang vor dem Login-Namen.
	const shownName = $derived((displayName && displayName.trim()) || userId || '');

	let userMenuOpen = $state(false);
	const version = aktuelleVersion();

	// #4151 (BED-09): „Nach neuer Version suchen“ — sofortige Pruefung, Ergebnis als kurzer Satz.
	// i18n-dynamic: neuigkeiten.suchen.
	let suchStatus = $state<'ruhig' | 'sucht' | 'keine' | 'fehler'>('ruhig');
	async function versionSuchen(): Promise<void> {
		if (suchStatus === 'sucht') return;
		suchStatus = 'sucht';
		const ergebnis = await onVersionSuchen();
		suchStatus = ergebnis === 'neu' ? 'ruhig' : ergebnis;
		if (ergebnis === 'neu') closeUserMenu();
	}

	// Nav-Items fest nach JSX BRAND_NAV_ITEMS (brand-kit.jsx Zeile 259–264).
	const baseNavItems = $derived([
		{ id: 'home',    href: '/',        label: $t('nav.hauptmenue.startseite'),  icon: 'home'    },
		{ id: 'trips',   href: '/trips',   label: $t('nav.hauptmenue.meine_trips'), icon: 'trip'    },
		{ id: 'compare', href: '/compare', label: $t('nav.hauptmenue.vergleich'),   icon: 'compare' },
		{ id: 'archive', href: '/archiv',  label: $t('nav.hauptmenue.archiv'),      icon: 'archive' },
		// Issue #2521 S3 — Hilfeseite (BottomNav bleibt unveraendert).
		{ id: 'hilfe',   href: '/hilfe',   label: $t('nav.hilfe'),   icon: 'hilfe'   },
	]);
	// Issue #2155 S4 — Eintrag nur fuer Admins (Komfort; Go bleibt die Sperre).
	const navItems = $derived(
		isAdmin
			? [...baseNavItems, { id: 'admin', href: '/admin', label: $t('nav.admin'), icon: 'admin' }]
			: baseNavItems
	);

	// Bestimme aktives Item per href-Match (wie bisher currentPath).
	function isActive(href: string): boolean {
		if (href === '/') return currentPath === '/';
		return currentPath.startsWith(href);
	}

	function closeUserMenu() { userMenuOpen = false; }
	function userInitial(id: string | null | undefined): string {
		return (id ?? '?').charAt(0).toUpperCase();
	}
</script>

<!--
  DESKTOP: Statische aside mit Inline-Styles 1:1 nach brand-kit.jsx::BrandSidebar.
  Kein Tailwind bg-sidebar* im Desktop-Block (AC-10).
-->
<aside
	data-testid="desktop-sidebar"
	style="
		width: 220px;
		flex: 0 0 220px;
		background: var(--g-paper-deep);
		border-right: 1px solid var(--g-rule);
		flex-direction: column;
		padding: 24px 0 0;
		height: 100%;
		font-family: var(--g-font-sans);
		position: relative;
		z-index: 40;
	"
	class="hidden desktop:flex"
>
	<!-- Wordmark-Header, Padding 1:1 nach JSX -->
	<div style="padding: 0 18px 24px;">
		<Wordmark size="md" />
	</div>

	<!-- Nav-Liste, gap: 2px, padding: 0 12px -->
	<nav style="display: flex; flex-direction: column; gap: 2px; padding: 0 12px;">
		{#each navItems as item}
			{@const active = isActive(item.href)}
			<a
				href={item.href}
				data-testid="nav-{item.id}"
				style="
					display: flex;
					align-items: center;
					gap: 10px;
					padding: 8px 12px;
					border-radius: var(--g-r-3);
					background: {active ? 'var(--g-sidebar-active-bg)' : 'transparent'};
					color: {active ? 'var(--g-sidebar-active-fg)' : 'var(--g-ink-2)'};
					font-size: 13px;
					font-weight: {active ? 600 : 500};
					text-decoration: none;
					cursor: pointer;
					transition: background 120ms;
				"
			>
				<!-- Inline-SVG-Icons 1:1 nach brand-kit.jsx::BrandSidebarIcon -->
				{#if item.icon === 'home'}
					<svg width="16" height="16" viewBox="0 0 24 24" fill="none"
						stroke={active ? 'var(--g-accent)' : 'var(--g-ink-3)'}
						stroke-width="1.7" stroke-linejoin="round">
						<path d="M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z"/>
					</svg>
				{:else if item.icon === 'trip'}
					<svg width="16" height="16" viewBox="0 0 24 24" fill="none"
						stroke={active ? 'var(--g-accent)' : 'var(--g-ink-3)'}
						stroke-width="1.7" stroke-linejoin="round">
						<path d="M3 19l5-9 4 6 4-3 5 6"/>
						<circle cx="8" cy="10" r="1.2" fill={active ? 'var(--g-accent)' : 'var(--g-ink-3)'}/>
						<circle cx="16" cy="13" r="1.2" fill={active ? 'var(--g-accent)' : 'var(--g-ink-3)'}/>
					</svg>
				{:else if item.icon === 'compare'}
					<svg width="16" height="16" viewBox="0 0 24 24" fill="none"
						stroke={active ? 'var(--g-accent)' : 'var(--g-ink-3)'}
						stroke-width="1.7">
						<path d="M5 8h7M5 12h5M5 16h7M14 8l4-3v14l-4-3"/>
					</svg>
				{:else if item.icon === 'archive'}
					<svg width="16" height="16" viewBox="0 0 24 24" fill="none"
						stroke={active ? 'var(--g-accent)' : 'var(--g-ink-3)'}
						stroke-width="1.7" stroke-linejoin="round">
						<rect x="3" y="5" width="18" height="4" rx="1"/>
						<path d="M5 9v10a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V9M10 13h4"/>
					</svg>
				{:else if item.icon === 'hilfe'}
					<svg width="16" height="16" viewBox="0 0 24 24" fill="none"
						stroke={active ? 'var(--g-accent)' : 'var(--g-ink-3)'}
						stroke-width="1.7" stroke-linecap="round">
						<circle cx="12" cy="12" r="9"/>
						<path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .9-1 1.6v.6M12 17h.01"/>
					</svg>
				{:else if item.icon === 'admin'}
					<svg width="16" height="16" viewBox="0 0 24 24" fill="none"
						stroke={active ? 'var(--g-accent)' : 'var(--g-ink-3)'}
						stroke-width="1.7" stroke-linejoin="round">
						<path d="M12 3l8 3v6c0 4.5-3.2 8.3-8 9-4.8-.7-8-4.5-8-9V6z"/>
					</svg>
				{/if}
				<span style="flex: 1;">{item.label}</span>
			</a>
		{/each}
	</nav>

	<!-- Spacer -->
	<div style="flex: 1;"></div>

	<!-- Footer mit User-Badge + Dropdown (Container per Inline-Style, Lucide im Dropdown erlaubt) -->
	<div style="padding: 16px 18px; border-top: 1px solid var(--g-rule-soft); position: relative;">
		<button
			data-testid="benutzermenue-knopf"
			onclick={() => userMenuOpen = !userMenuOpen}
			class="flex w-full items-center gap-2.5 rounded-md px-3 py-2 text-sm transition-colors hover:bg-[var(--g-sidebar-active-bg)]"
		>
			<span class="flex size-7 shrink-0 items-center justify-center rounded-full bg-primary text-xs font-semibold text-primary-foreground">
				{userInitial(shownName)}
			</span>
			<span class="truncate">{shownName}</span>
			<ChevronUp class="ml-auto size-4 text-muted-foreground transition-transform {userMenuOpen ? '' : 'rotate-180'}" />
		</button>

		{#if userMenuOpen}
			<!-- svelte-ignore a11y_no_static_element_interactions -->
			<div
				class="fixed inset-0 z-[70]"
				onclick={closeUserMenu}
				onkeydown={(e) => e.key === 'Escape' && closeUserMenu()}
			></div>

			<div class="absolute bottom-full left-2 right-2 z-[80] mb-1 rounded-md border bg-popover p-1 text-popover-foreground shadow-md">
				<a
					href="/account"
					class="flex items-center gap-2 rounded-sm px-2 py-1.5 text-sm hover:bg-[var(--g-accent-deep)] hover:text-[var(--g-on-accent)] transition-colors"
					onclick={() => { closeUserMenu(); }}
				>
					<UserIcon class="size-4 opacity-70" />
					{$t('nav.konto')}
				</a>
				<a
					href="/account#system-status"
					class="flex items-center gap-2 rounded-sm px-2 py-1.5 text-sm hover:bg-[var(--g-accent-deep)] hover:text-[var(--g-on-accent)] transition-colors"
					onclick={() => { closeUserMenu(); }}
				>
					<MonitorIcon class="size-4 opacity-70" />
					{$t('nav.system_status')}
				</a>
				<button
					onclick={() => { ontoggleDark(); closeUserMenu(); }}
					class="flex w-full items-center gap-2 rounded-sm px-2 py-1.5 text-sm hover:bg-[var(--g-accent-deep)] hover:text-[var(--g-on-accent)] transition-colors"
				>
					{#if darkMode}
						<SunIcon class="size-4 opacity-70" />
						{$t('nav.hell')}
					{:else}
						<MoonIcon class="size-4 opacity-70" />
						{$t('nav.dunkel')}
					{/if}
				</button>
				<!-- #4148 (BED-09): „Was ist neu“; die Version steht zuletzt. -->
				<a
					href="/neuigkeiten"
					class="flex items-center gap-2 rounded-sm px-2 py-1.5 text-sm hover:bg-[var(--g-accent-deep)] hover:text-[var(--g-on-accent)] transition-colors"
					onclick={closeUserMenu}
				>
					<StarIcon class="size-4 opacity-70" />
					{$t('neuigkeiten.titel')}
				</a>
				<div class="my-1 h-px bg-border"></div>
				<form method="POST" action="/logout">
					<button type="submit" class="flex w-full items-center gap-2 rounded-sm px-2 py-1.5 text-sm text-destructive hover:bg-destructive/10 transition-colors">
						<LogOut class="size-4 opacity-70" />
						{$t('nav.abmelden')}
					</button>
				</form>
				{#if version}
					<div data-testid="benutzermenue-version" class="px-2 py-1.5 text-xs text-[var(--g-ink-3)]">{versionText(version, $locale)}</div>
				{/if}
				<button
					type="button"
					data-testid="version-suchen"
					disabled={suchStatus === 'sucht'}
					onclick={versionSuchen}
					class="mx-2 min-h-11 text-left text-xs text-[var(--g-ink-2)] underline disabled:opacity-60"
				>{$t('neuigkeiten.suchen.knopf')}</button>
				{#if suchStatus !== 'ruhig'}
					<div data-testid="version-suchen-status" role="status" class="px-2 pb-1.5 text-xs text-[var(--g-ink-3)]">{$t(`neuigkeiten.suchen.${suchStatus}`)}</div>
				{/if}
			</div>
		{/if}
	</div>
</aside>
