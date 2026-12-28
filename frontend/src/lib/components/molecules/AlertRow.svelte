<script lang="ts">
	// Issue #372 — AlertRow-Molecule (kanonisch aus molecules.jsx, Svelte 5).
	//
	// Eine Alert-/Warn-Meldung in einer Liste. Drei Varianten:
	//   variant="icon"  — WIcon links (alert.icon, Rueckfall breeze; Farbe aus alert.tone).
	//   variant="dot"   — kleiner Accent-Dot-Marker, kein Wetter-Icon.
	//   variant="plain" — nur when + msg, kein Marker.
	//
	// alert: { kind, icon?, tone?, when, msg, channel? }
	// last: unterdrueckt den Bottom-Divider. divider: dashed|solid|none.
	//
	// Kontrast: when nutzt --g-ink-3 statt Vorlagen-Wert --g-ink-3 (bereits AA).
	//
	// Spec: docs/specs/modules/issue_372_molecules.md (AC-4)

	import { WIcon } from '$lib/components/atoms';
	import type { WIconKind } from '$lib/utils/weatherUtils.js';

	type Variant = 'icon' | 'dot' | 'plain';
	type Divider = 'dashed' | 'solid' | 'none';

	interface Alert {
		kind: string;
		icon?: WIconKind;
		tone?: 'bad' | 'warn';
		when?: string;
		msg?: string;
		channel?: string;
	}

	interface Props {
		alert: Alert;
		variant?: Variant;
		last?: boolean;
		divider?: Divider;
		class?: string;
	}

	let {
		alert,
		variant = 'icon',
		last = false,
		divider = 'dashed',
		class: className = ''
	}: Props = $props();

	// Unbekannte variant/divider -> Default-Fallback (kein Crash).
	const resolvedVariant = $derived<Variant>(
		variant === 'icon' || variant === 'dot' || variant === 'plain' ? variant : 'icon'
	);
	const resolvedDivider = $derived<Divider>(
		divider === 'dashed' || divider === 'solid' || divider === 'none' ? divider : 'dashed'
	);

	// #4020 C1: Symbol und Ton sagt der Aufrufer an (keine Zuordnung von
	// Metrik-Kennungen, ADR-0127 Nr. 3). kind ist ein freies Etikett.
	const tone = $derived<'bad' | 'warn'>(alert.tone === 'bad' ? 'bad' : 'warn');
	const toneColor = $derived(tone === 'bad' ? 'var(--g-danger)' : 'var(--g-warning)');
	const iconKind = $derived<WIconKind>(alert.icon ?? 'breeze');
	const borderBottom = $derived(
		last || resolvedDivider === 'none' ? 'none' : `1px ${resolvedDivider} var(--g-rule-soft)`
	);
</script>

<div
	class={className}
	style:display="flex"
	style:gap="10px"
	style:padding="10px 0"
	style:border-bottom={borderBottom}
>
	{#if resolvedVariant === 'icon'}
		<div style:margin-top="2px" style:flex-shrink="0">
			<WIcon kind={iconKind} size={18} color={toneColor} />
		</div>
	{:else if resolvedVariant === 'dot'}
		<div style:padding-top="6px" style:flex-shrink="0">
			<span
				style:display="inline-block"
				style:width="6px"
				style:height="6px"
				style:border-radius="50%"
				style:background="var(--g-accent)"
			></span>
		</div>
	{/if}
	<div style:flex="1" style:min-width="0">
		<div
			style:font-family="var(--g-font-mono)"
			style:font-size="11px"
			style:color="var(--g-ink-3)"
			style:margin-bottom="2px"
		>
			{alert.when}{#if alert.channel}<span> · {alert.channel}</span>{/if}
		</div>
		<div style:font-size="13px" style:color="var(--g-ink)" style:line-height="1.4">{alert.msg}</div>
	</div>
</div>
