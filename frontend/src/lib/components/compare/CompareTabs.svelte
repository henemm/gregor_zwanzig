<script lang="ts">
	// Issue #517 — CompareTabs: 6-Tab-Orchestrator für /compare/[id] Detail-Seite.
	//
	// Tabs (#2794 S3a): Übersicht · Orte · Wetter (Metriken + Wertebereiche) · Zustellung (Versand #versand + Alarme)
	// Issue #1231, Slice 6 (Begriffs-Konsistenz): Label „Idealwerte" -> „Wertebereiche",
	// Issue #2287: Kennung jetzt `wertebereiche` (gemeinsam mit dem Trip-Hub). Reine Lesenansicht, keine
	// funktionale CorridorEditor-Migration hier (bleibt späterer Scope).
	//
	// URL-Sync via history.replaceState (?tab=VALUE), kein Hash wie TripTabs.
	// Mobile (<900px): scrollbare Pill-Tabs analog TripTabs.svelte.
	//
	// Spec: docs/specs/modules/issue_517_compare_hub.md

	import { Dot, Pill, Btn, Card } from '$lib/components/atoms';
	import Bereichskopf from '$lib/components/molecules/Bereichskopf.svelte';
	// Issue #3007: Orte-Zeile = geteilter Baustein Listenzeile (wie die Etappen-Liste, ADR-0097).
	import Listenzeile from '$lib/components/molecules/Listenzeile.svelte';
	// Issue #2794 S3a Teil-PR 3 (AC-38): Reiter Wetter = genau EIN WetterTab (Ampel).
	import WetterTab from '$lib/components/shared/WetterTab.svelte';
	// Issue #2682: die Übersicht ist der geteilte Baustein (context="vergleich").
	import HubUebersicht from '$lib/components/shared/hub-uebersicht/HubUebersicht.svelte';
	// Issue #2880: EINE Reiterfläche (Rand 28/40/60) für Übersicht und Orte, wie im Trip.
	import HubReiterflaeche from '$lib/components/shared/hub-reiterflaeche/HubReiterflaeche.svelte';
	// SaveStatus-Typ/Helper (der Chip selbst kommt seit #2284 S2 vom SubscriptionHeader).
	import type { SaveFn, SaveStatus } from '$lib/stores/saveStatusStore.svelte';
	import { extractMessage } from '$lib/stores/saveStatusStore.svelte';
	import { merkeNutzlast, wendeNutzlastAn } from '$lib/stores/nutzlastStand';
	import { deriveStatusWithScheduleOverride } from '$lib/components/compare/subscriptionHelpers.js';
	// Issue #2659 (i18n F10): Texte aus dem Katalog; Reiter/Aktionen wortgleich zum Trip (aktionen.*).
	import { locale, t } from '$lib/i18n';
	import type { ComparePreset, Location, Group } from '$lib/types.js';
	import { api } from '$lib/api.js';
	import { onMount } from 'svelte';
	// Issue #1256 Scheibe 6 (AC-14/15/16/31/32/33/34): Orte-Tab-Drag +
	// eingebetteter CorridorEditor im Idealwerte-Tab.
	import SortableList from '$lib/components/shared/dnd/SortableList.svelte';
	import DragHandle from '$lib/components/shared/dnd/DragHandle.svelte';
	// Issue #2795 S3b Teilschritt 1b: Reiter Zustellung (Neubau nach Mockup Fassung 3).
	import ZustellungTab from '$lib/components/shared/zustellung-tab/ZustellungTab.svelte';
	import { buildComparePresetPartialPayload } from './compareEditorSave.ts';
	import {
		snapshotForRollback,
		buildToggleActivePutPayload,
		statusZielNutzlast,
		hubActivationBanner,
		createPutQueue
	} from './compareHubPersistenz.ts';
	import {
		baueSpeicherung,
		mitKonfliktSchluessel,
		speichereOderMeldeKonflikt,
		type PutClient
	} from '../shared/tripSpeicherung.ts';
	import { sichereSelbstSpeichererVorReiterwechsel } from '../shared/wetter-tab/wertebereicheVergleichSpeicherung.ts';
	import { groupLocations } from './locationHelpers.js';
	// #3047 p10: Orts-Aufloesung des Orte-Reiters als reine Funktionen (Ortsfolge = Mail-Folge).
	import { ortsVerzeichnis, orteAufloesen, reiterNummer } from './orteAufloesung.ts';
	import { subscriptionTabs, resolveTab, bereinigteTabAdresse, versandSprungStart } from '../shared/subscriptionTabs.ts';
	import MTabBar from '$lib/components/mobile/MTabBar.svelte';

	interface Props {
		preset: ComparePreset;
		locations: Location[];
		initialTab?: string;
		/** Staging-Fund SF-2 (CRITICAL, AC-37): der Hub haelt seinen eigenen
		 * `localSchedule`-Zustand (Aktivierungs-Karte), waehrend die Header-
		 * Status-Pille in `compare/[id]/+page.svelte` weiterhin `data.preset`
		 * liest (nur via `invalidateAll()` im Kebab-Pfad aktualisiert) — ohne
		 * diesen Callback bleibt die Pille nach einem Pausieren/Aktivieren aus
		 * der Aktivierungs-Karte auf dem alten Status stehen, bis ein Reload
		 * erfolgt. Wird nach erfolgreichem PUT mit dem neuen `schedule` aufgerufen. */
		onScheduleChange?: (schedule: string) => void;
		/** Epic #1273 S1: geteilter Hub-SaveStatus-Controller (aus der Routen-
		 * Ebene). Orte/Wertebereiche/Versand/Aktiv-Status treiben ihn weiterhin
		 * manuell (setSaving/setSaved/setError/markPristine), NICHT via
		 * schedule() — die Netzwerk-Serialisierung bleibt bei hubPutQueue.
		 * Ausnahme seit Issue #2276 S2: der Alarme-Reiter (`AlarmeTab`) speichert
		 * selbst ueber saveController.schedule() (analog dem Trip-Zweig), s.
		 * shared/alarmeVergleichSpeicherung.ts. */
		saveController?: SaveStatus;
	}

	// `saveController = undefined`: ausdruecklicher Default (semantisch gleich) — ein Hub
	// ohne Controller ruft den Flush-Guard mit `undefined` (no-op), nie mit einer
	// ungebundenen Variablen.
	let { preset, locations, initialTab = 'uebersicht', onScheduleChange, saveController = undefined }: Props =
		$props();

	// Issue #2287: Tabelle und Aufloesung kommen aus der GEMEINSAMEN Reiter-Tabelle
	// (shared/subscriptionTabs.ts) — dieselben Kennungen wie im Trip-Hub; die
	// fruehere compareTabsResolve.ts (RETIRED_TABS) geht darin auf.
	// Issue #2283: synchron aus initialTab — SSR und erster Render zeigen sofort den
	// richtigen Reiter (der $effect unten bereinigt nur noch die Adresszeile).
	// svelte-ignore state_referenced_locally -- bewusst nur der Startwert; spaetere
	// initialTab-Aenderungen setzt der $effect unten.
	let activeTab = $state<string>(resolveTab('vergleich', initialTab, ankerDerAdresse()).tab);
	/** #2794 S3a: Anker der geladenen Adresse (`#versand` gewinnt gegen die Reiterkennung). */
	function ankerDerAdresse(): string | null {
		return typeof window === 'undefined' ? null : (window.location?.hash ?? null);
	}
	// Issue #1743: jede Erhoehung laesst den Baustein zum Versand-Abschnitt scrollen
	// (der Baustein mountet erst nach der Versand-Hydration, s. Template). Startwert aus
	// der Alt-Kennung; ein direkter Link mit `#versand` liest der Baustein beim Mount.
	// svelte-ignore state_referenced_locally -- bewusst nur der Startwert.
	// Startwert auch aus einem direkten Link mit `#versand`; jeder Reiterwechsel ohne
	// Anker setzt ihn auf 0 — ein spaeterer Remount des Bausteins scrollt nicht.
	let versandSprung = $state(versandSprungStart(resolveTab('vergleich', initialTab, ankerDerAdresse())));
	// E4: Alt-/kind-fremde Kennung → Adresszeile EINMAL per replaceState auf die neue
	// Kennung; unbekannte Kennung → Parameter `tab` entfernt. Keine Schleife: danach
	// ist die Kennung neu, und history.replaceState aendert `initialTab` nicht.
	// Issue #1743/#2794: `versand`/`briefings` (und jede Kennung mit `#versand`) →
	// `?tab=zustellung#versand`.
	$effect(() => {
		const r = resolveTab('vergleich', initialTab, ankerDerAdresse());
		activeTab = r.tab;
		if (typeof window === 'undefined') return;
		const ziel = bereinigteTabAdresse(window.location.href, r);
		if (ziel !== null) history.replaceState(history.state, '', ziel);
	});

	// Tab-Leisten-Items für den MTabBar-Baustein — Orte mit Zähler-Badge.
	// Issue #2659 (i18n F10): `$locale` — die Reiternamen folgen dem Sprachwechsel ohne Neuladen.
	const compareBarItems = $derived(
		(void $locale, subscriptionTabs('vergleich')).map((r) => ({
			value: r.id,
			label: r.label,
			testid: `compare-detail-tab-${r.id}`,
			badge: r.id === 'orte' ? orteCount : undefined
		}))
	);

	// Issue #1256 Scheibe 8 (AC-22): Viewport-Weiche fuer den Orte-Rahmen und den
	// Idealwerte-Tab (CorridorEditor vs. CorridorEditorMobile) — Muster
	// TripTabs.svelte:117-124. Die Weiche der Übersicht lebt seit #2682 im
	// geteilten Baustein shared/hub-uebersicht/HubUebersicht.svelte.
	let isMobileViewport = $state(false);
	onMount(() => {
		const mq = window.matchMedia('(max-width: 899px)');
		isMobileViewport = mq.matches;
		const onChange = (e: MediaQueryListEvent) => { isMobileViewport = e.matches; };
		mq.addEventListener('change', onChange);
		return () => mq.removeEventListener('change', onChange);
	});

	async function handleValueChange(value: string, anchor: 'versand' | null = null): Promise<void> {
		// Issue #2276 S2/S3 (TripTabs-Muster): eine ausstehende Aenderung eines
		// selbst speichernden Reiters (Alarme, Wertebereiche) vor dem Verlassen
		// senden — beide teilen den EINEN Speicher-Platz des Controllers.
		await sichereSelbstSpeichererVorReiterwechsel(activeTab, value, saveController);
		activeTab = value;
		versandSprung = anchor === 'versand' ? versandSprung + 1 : 0;
		if (typeof window !== 'undefined') {
			const url = new URL(window.location.href);
			url.searchParams.set('tab', value);
			// #1743: Sprungziel als Hash; ein Reiterwechsel ohne Anker verwirft den alten.
			url.hash = anchor ?? '';
			history.replaceState(history.state, '', url.toString());
		}
	}

	// Tab-Daten ──────────────────────────────────────────────────────────────────

	// Issue #2276 S6g (svelte-check-Fund, AC-10): VOR ihrer ersten Nutzung in
	// `status` unten deklariert (Nutzung-vor-Deklaration im Modul-Scope der
	// Instanz) — Verhalten von `status`/`statusInfo` bleibt unveraendert, reine
	// Reihenfolge-Korrektur. Issue #527/#558 + #631: Pause/Aktivieren-Zustand.
	let localSchedule = $state<string>(preset.schedule ?? 'manual');

	// Issue #2682: „Nächster Versand" (Issue #1969, Backend-Wert, neu geladen nach jedem
	// erfolgreichen Speichern ueber `saveController.savedAt`), Kanal-Namen, Profil-Label und
	// Briefing-Zeiten der Übersicht leitet der geteilte Baustein HubUebersicht ab
	// (shared/hub-uebersicht/hubUebersichtModell.ts).

	// Issue #1256 Scheibe 6 Fix-Loop 2 (F005, Adversary CRITICAL): EINE lokale,
	// mutable Read-Modify-Write-Baseline fuer BEIDE S6-Speicherpfade (Orte +
	// Idealwerte). Das `preset`-Prop bleibt sonst auf den Lade-Zeitpunkt
	// eingefroren (aktualisiert nur nach togglePause()/invalidateAll() im
	// Parent, routes/compare/[id]/+page.svelte:76) — ein zweiter S6-PUT im
	// selben Seitenbesuch wuerde sonst den ersten Edit still rueckgaengig
	// machen, weil ein Voll-Spread nicht-editierte Felder aus genau dieser
	// Baseline defaultet (seit #2375 senden Orte/Status nur ihre Eigenfelder). Wird nach JEDEM erfolgreichen S6-PUT aus dem
	// Response-Body aufgefrischt (internal/handler/compare_preset.go:390
	// liefert das gespeicherte Preset zurueck — writeJSON(w, 200, updated)).
	// Issue #2828: Auch die Uebersicht (HubUebersicht) und `status` lesen diesen
	// lebenden Stand, nicht die eingefrorene Prop `preset` — wie TripTabs den lebenden
	// `trip`. Der lokale Pausier-Override `localSchedule` gewinnt weiter vor dem Preset.
	let currentPreset = $state<ComparePreset>(snapshotForRollback(preset));
	const status = $derived(deriveStatusWithScheduleOverride(currentPreset, localSchedule));

	// Fix-Loop 3 (#1433, F201): Hydrationsquelle der Reiter ist dieser Stand. Bei einem 412
	// wird er lokal um die abgelehnte Eigenfeld-Nutzlast fortgeschrieben (Seitenstand =
	// Server ⊕ ausstehende Nutzlasten) — so liest ein ERSTMALS geoeffneter Reiter (z. B.
	// Zustellung, teilt Abkuehlzeit/Ruhezeit mit Alarme) die Eingabe und nicht den Altstand.
	// Bewusst NUR dieser interne Stand, nicht die Seiten-Prop `preset` (Preset-Sync unten).
	$effect(() => saveController?.registriereAbgelehnt((nutzlast) => {
		currentPreset = wendeNutzlastAn(currentPreset, nutzlast);
	}));

	// Fix-Loop 1 (F002, Adversary CRITICAL): EINE gemeinsame Serialisierungs-
	// Queue fuer ALLE Hub-PUT-Pfade (Orte/Idealwerte/Versand/Toggle-Active) —
	// verhindert, dass zwei schnell aufeinanderfolgende Aktionen (z. B. eine
	// Versand-Aenderung gefolgt vom Aktivieren-Klick) zwei parallele
	// api.put()-Aufrufe mit derselben, noch veralteten currentPreset-Baseline
	// ausloesen (compareHubPersistenz.ts: createPutQueue).
	const hubPutQueue = createPutQueue();

	// Issue #1256 Scheibe 6 (AC-14/15/31/32): lokaler, optimistischer Orte-Zustand.
	// Startet aus currentPreset.location_ids, wird bei Drag/Entfernen/Hinzufügen
	// sofort im UI aktualisiert und per PUT persistiert (Rollback bei Fehler).
	let currentLocationIds = $state<string[]>([...currentPreset.location_ids]);
	const orteCount = $derived(currentLocationIds.length);
	// Fix-Loop 2 (F003-Analogie): zuletzt ERFOLGREICH persistierter Orte-Stand,
	// analog zur Snapshot-Baseline der selbst speichernden Reiter — nur
	// so kann persistPickedIds beim Rollback auf den Stand NACH einem zuvor
	// in der Queue bereits erfolgreichen Edit zurueckfallen statt auf einen
	// aelteren, beim Funktionsaufruf gelesenen Stand.
	let lastPersistedLocationIds: string[] = [...currentLocationIds];

	// Orts-Auflösung: location_ids → locations[] (mit elevation_m für die Orte-Zeile).
	// allLocationsForAdd ergänzt Orte, die per Inline-Add-Panel neu hinzugefügt
	// wurden und daher noch nicht im gefilterten `locations`-Prop stecken.
	const locationById = $derived.by(() => ortsVerzeichnis(locations, allLocationsForAdd));
	const resolvedLocations = $derived(orteAufloesen(currentLocationIds, locationById));

	// Issue #1272: DnD-State/Sync/Flip liegen jetzt im geteilten SortableList
	// (ADR-0024). Vertrag: onDndReorder(newOrder) — nur bei finalize.
	async function handleOrteDndReorder(newOrder: string[]): Promise<void> {
		await persistPickedIds(newOrder);
	}

	function orteItemLabel(id: string, i: number): string {
		return `${reiterNummer(currentLocationIds, i, locationById)}. ${locationById.get(id)?.name ?? id}`;
	}

	// #3007 (AC-4/AC-5): Zweitzeile „Gruppe · Höhe m“; nur der vorhandene Teil, ohne verwaistes „·“.
	function ortZweitzeile(loc: Location): string | undefined {
		const hoehe = loc.elevation_m ?? null;
		if (loc.group && hoehe !== null) return $t('vergleich.hub.ort_gruppe_hoehe', { gruppe: loc.group, hoehe });
		if (loc.group) return loc.group;
		return hoehe !== null ? `${hoehe} m` : undefined;
	}

	async function removeLocation(locId: string): Promise<void> {
		await persistPickedIds(currentLocationIds.filter((id) => id !== locId));
	}

	// Issue #1433 Fix-Loop: der PUT-Weg der Schreiber ausserhalb von `schedule` (Orte,
	// Status) laeuft durch die Hub-Queue — auch, wenn „Nochmal speichern" die Funktion
	// spaeter direkt aufruft (F002: nie zwei Hub-PUTs parallel).
	function hubPut<T>(pfad: string, rumpf: unknown, init: RequestInit | undefined): Promise<T> {
		return hubPutQueue.enqueue(() => api.put<T>(pfad, rumpf, init));
	}
	const hubClient: PutClient = { put: hubPut };

	// Issue #1433 Fix-Loop (F805): Ortsliste des offenen 'orte'-Konflikts — die sendet
	// „Nochmal speichern". Ziel eines Rollbacks bei Nicht-412, solange der Konflikt offen ist.
	let offeneOrteIds: string[] | null = null;

	async function persistPickedIds(newIds: string[]): Promise<void> {
		currentLocationIds = newIds;
		saveController?.setSaving();
		// Issue #2375: nur das Eigenfeld. Issue #1433 Fix-Loop: eigener Eintrag 'orte' —
		// bei 412 „Nochmal speichern" statt Sackgasse.
		const { url, body } = buildComparePresetPartialPayload(currentPreset.id, { location_ids: newIds });
		const speichern = baueSpeicherung<ComparePreset>(hubClient, url, body, (result) => {
			// Fix-Loop 2 (F005): Baseline aus der Server-Antwort auffrischen.
			lastPersistedLocationIds = newIds;
			offeneOrteIds = null;
			currentPreset = result;
		}, 'orte');
		try {
			if ((await speichereOderMeldeKonflikt(speichern, saveController)) === 'gespeichert') {
				saveController?.setSaved();
			} else {
				// 'konflikt': KEIN Rollback (Falle 1) — B sieht die Liste, die der Retry sendet.
				offeneOrteIds = newIds;
			}
		} catch (e) {
			console.error('[CompareTabs] Orte-Persistenz fehlgeschlagen, Rollback:', e);
			// F805: bei offenem Konflikt zurueck auf dessen Liste (= was der Retry sendet).
			const offen = saveController?.state === 'conflict' ? offeneOrteIds : null;
			currentLocationIds = offen ?? lastPersistedLocationIds;
			saveController?.setError(extractMessage(e));
		}
	}

	// Inline-Add-Panel (AC-31): bespoke, kein Trip-Pendant (dokumentierte
	// Ausnahme, Programm-Spec Z.430-432). Lazy Fetch erst bei Panel-Öffnung
	// (S5-Muster), keine unbedingte Ladung beim Tab-/Seiten-Mount (S4-F001).
	let addPanelOpen = $state(false);
	let addPanelLoadStarted = false;
	let allLocationsForAdd = $state<Location[]>([]);
	let groupsForAdd = $state<Group[]>([]);

	async function toggleAddPanel(): Promise<void> {
		addPanelOpen = !addPanelOpen;
		if (!addPanelOpen || addPanelLoadStarted) return;
		addPanelLoadStarted = true;
		try {
			const [locs, groups] = await Promise.all([
				api.get<Location[]>('/api/locations'),
				api.get<Group[]>('/api/groups')
			]);
			allLocationsForAdd = locs;
			groupsForAdd = groups;
		} catch (e) {
			console.error('[CompareTabs] Orts-Bibliothek konnte nicht geladen werden:', e);
		}
	}

	const addPanelGroups = $derived.by(() => {
		const notPicked = allLocationsForAdd.filter((l) => !currentLocationIds.includes(l.id));
		const { sections, ungrouped } = groupLocations(notPicked, groupsForAdd);
		const result: [string, Location[]][] = [];
		for (const s of sections) if (s.locations.length > 0) result.push([s.group.name, s.locations]);
		if (ungrouped.length > 0) result.push([$t('vergleich.orte.weitere'), ungrouped]);
		return result;
	});

	async function addLocationToCompare(locId: string): Promise<void> {
		await persistPickedIds([...currentLocationIds, locId]);
	}

	// Issue #2276 S3: der Wertebereiche-Reiter speichert selbst (CorridorEditor/
	// Mobile -> shared/wetter-tab/wertebereicheVergleichSpeicherung.ts) —
	// EIN Speicherweg, kein Wrapper und kein fensterweiter pointerup-Auffang mehr.
	// Queue und Basis-Rueckmeldung als benannte Funktionen durchgereicht.
	function reiheHubSchreibvorgangEin<T>(fn: () => Promise<T>): Promise<T> {
		return hubPutQueue.enqueue(fn);
	}
	function uebernehmeHubAntwort(updated: ComparePreset): void {
		currentPreset = updated;
	}

	// Issue #1360 (Scheibe S1a von Epic #1372): CHANNEL_COLS/channels/
	// layoutLocationNames/layoutChipNamesFor sind ersatzlos entfallen. Sie
	// speisten ausschliesslich die Karte "Übersicht pro Kanal" des aufgeloesten
	// Layout-Reiters und wendeten ein SPALTEN-Budget des Trips auf ORTE an — im
	// Ortsvergleich sachlich falsch: alle drei Kanaele geben ALLE Orte aus
	// (gekappt werden Metrikwerte je Ort bzw. die Nachrichtenlaenge).

	// Issue #1256 S8c (AC-1/AC-2): Layout-Tab-Limit-Pillen, statisch nach
	// JSX-Vorbild (screen-compare-detail.jsx:247, mobile: :150) — keine neue
	// Datenquelle, SMS-Pille mobil ohne "· 0".
	// Issue #1360: LAYOUT_LIMIT_PILLS(_MOBILE) ersatzlos entfernt — die Pillen
	// behaupteten eine Orts-Kappung je Kanal ("Telegram · max 8"), die es im
	// Ortsvergleich nicht gibt (AC-4).

	// Issue #527/#558 + #631 — Pause/Aktivieren mit Schedule-Gedächtnis (persistiert).
	// previousSchedule initialisiert aus Backend-Feld (überlebt Reload).
	let previousSchedule = $state<string>(
		preset.previous_schedule || ((preset.schedule && preset.schedule !== 'manual') ? preset.schedule : 'daily')
	);

	// Liefert true/false statt zu werfen — der Hub-eigene CTA-Klick ignoriert
	// den Rueckgabewert (fire-and-forget wie bisher), der Kebab-Delegations-
	// pfad (toggleActiveFromParent, s.u.) braucht ihn dagegen, um seine eigene
	// `pauseError`-Anzeige in compare/[id]/+page.svelte zu steuern.
	async function handleToggleActive(): Promise<boolean> {
		const isPausing = localSchedule !== 'manual';
		if (isPausing) previousSchedule = localSchedule;
		const next = isPausing ? 'manual' : previousSchedule;
		// Issue #2276 S2/S3: ausstehende Aenderung der selbst speichernden Reiter
		// (Alarme, Wertebereiche) vorab senden — unabhaengig vom aktiven Reiter,
		// weil der Kebab auch von anderen Reitern aus pausiert (S3 AC-6).
		await saveController?.flush();
		// Issue #1433: bei offenem Konflikt ein No-op (der Konflikt endet nur per Retry).
		saveController?.setSaving();
		const pfad = `/api/compare/presets/${currentPreset.id}`;
		const gemerkt = previousSchedule;
		// Issue #1433 Fix-Loop: eigener Eintrag 'status' fuer „Nochmal speichern".
		const speichern: SaveFn = mitKonfliktSchluessel(async (init) => {
			const antwort = await hubPutQueue.enqueue(async () => {
				// F002: Nutzlast erst in der Queue bauen. Falle 2: beim Retry aus dem FRISCH
				// geholten Stand ableiten — der gemerkte `previous_schedule` kann veraltet sein.
				const body = saveController?.imWiederholen
					? statusZielNutzlast(await api.get<ComparePreset>(pfad), next, gemerkt)
					: buildToggleActivePutPayload(currentPreset, next, gemerkt).body;
				merkeNutzlast(speichern, body);
				return api.put<ComparePreset>(pfad, body, init);
			});
			currentPreset = antwort;
			localSchedule = antwort.schedule ?? next;
			if (antwort.previous_schedule) previousSchedule = antwort.previous_schedule;
			// Staging-Fund SF-2: die Header-Status-Pille (andere Status-Quelle) zieht mit.
			onScheduleChange?.(localSchedule);
		}, 'status');
		try {
			if ((await speichereOderMeldeKonflikt(speichern, saveController)) === 'gespeichert') {
				saveController?.setSaved();
			}
			// 'konflikt': die Konfliktanzeige uebernimmt — kein eigener Fehlertext im Kebab.
			return true;
		} catch (e) {
			console.error('[CompareTabs] toggleActive failed:', e);
			saveController?.setError(extractMessage(e));
			return false;
		}
	}

	/**
	 * Staging-Fund F004 (CRITICAL): Delegations-Einstiegspunkt fuer den
	 * Hub-Header-Kebab (compare/[id]/+page.svelte togglePause) — der Kebab
	 * rief bislang einen EIGENSTAENDIGEN fetch-Pfad mit vollem Objekt-Spread
	 * aus dem (potenziell veralteten) `data.preset` auf, komplett AUSSERHALB
	 * der `hubPutQueue`/`currentPreset`-Baseline dieser Komponente. Je nach
	 * Reihenfolge fuehrte das zu zwei Datenverlust-Varianten (Adversary-Proben
	 * probe_kebab_vs_hub_stale_data.mjs / probe_kebab_vs_hub_reverse.mjs):
	 * ein Hub-Edit (Orte/Idealwerte/Versand) konnte vom Kebab-Toggle
	 * ueberschrieben werden ODER umgekehrt. Der Kebab ruft jetzt (per
	 * `bind:this` durch CompareDetail durchgereicht) exakt denselben
	 * `handleToggleActive`-Pfad auf wie die Aktivierungs-Karte im
	 * Versand-Tab — EIN Schreibweg fuer Pausieren/Aktivieren, unabhaengig
	 * davon, von wo er ausgeloest wird.
	 */
	export function toggleActiveFromParent(): Promise<boolean> {
		return handleToggleActive();
	}

	// Staging-Fund F004 Robustheits-Zusatz (defensiv, KEIN aktuell
	// reproduzierbarer Bug): falls `preset` durch einen ECHTEN Prop-
	// Referenzwechsel aktualisiert wird (z. B. ein kuenftig wieder
	// eingefuehrter invalidateAll()-Pfad ausserhalb dieser Komponente — nach
	// F004 gibt es im Compare-Hub aktuell KEINEN solchen Pfad mehr, dieser
	// Effekt ist Verteidigung gegen zukuenftige Regressionen), synchronisiert
	// dieser Effekt `currentPreset` (#3495: die frueheren Hydrations-Flags samt
	// `wizardState` sind entfallen, die Reiter lesen das Preset selbst). Alle Hub-Edits sind event-diskretisiert UND ueber `hubPutQueue`
	// serialisiert persistiert — ein frischer Prop-Stand traegt daher immer
	// den Server-Superset (nie einen Stand, der einen bereits bestaetigten
	// Hub-Edit rueckgaengig macht). Reagiert NUR auf `preset` (die Prop),
	// NICHT auf `currentPreset` selbst — interne PUT-Updates von
	// `currentPreset` aendern `preset` nicht und loesen diesen Effekt daher
	// nicht aus.
	$effect(() => {
		currentPreset = snapshotForRollback(preset);
	});
</script>

<div class="compare-tabs" data-testid="compare-detail-tab-list" data-seite="hub">
	<!-- Tab-Leiste — geteilter MTabBar-Baustein (Mobile Usability Paket 2,
	     Spec mobile_tab_leisten_mtabbar, Iteration 2). Ersetzt das handgebaute
	     compare-tabs-bar-Markup + das 1:1-kopierte Mobil-CSS (AP-006-Drift).
	     Test-IDs bleiben.
	     #2913: Wrapper ohne Klasse/Style = unsichtbarer Haken für den Elementlisten-Abgleich. -->
	<div data-abschnitt="reiterleiste">
		<MTabBar
			items={compareBarItems}
			active={activeTab}
			onChange={(v) => void handleValueChange(v)}
			ariaLabel={$t('vergleich.hub.tabs_aria')}
		/>
	</div>

	<!-- Tab-Inhalte — Issue #2880: kein eigener Rand mehr (vorher 28/40/80 nach #582 plus
	     `.tab-panel` 24 px = doppelte Einrückung). Übersicht und Orte stehen in der geteilten
	     Reiterfläche, die übrigen Reiter tragen ihren Rand selbst — wie im Trip. -->
	<div class="compare-tabs-content" style="position: relative">

	{#if activeTab === 'uebersicht'}
		<div data-testid="compare-detail-panel-uebersicht">
			<!-- Issue #2682: geteilter Baustein (Kennzahlen, Orte-/Wertebereiche-/Versand-Karten bzw.
			     mobile Pfeil-Zeilen, Versand-Historie). `status` traegt das lokale Pausieren/
			     Aktivieren, `orte` die aufgeloesten Orte dieser Sitzung. -->
			<HubReiterflaeche testid="compare-detail-uebersicht-reiterflaeche">
				<HubUebersicht
					context="vergleich"
					preset={currentPreset}
					{status}
					orte={resolvedLocations}
					{saveController}
					onJump={handleValueChange}
				/>
			</HubReiterflaeche>
		</div>
	{/if}

	{#if activeTab === 'orte'}
		<div data-testid="compare-detail-panel-orte">
			<HubReiterflaeche testid="compare-detail-orte-reiterflaeche">
			<!-- #3006 (Mockup Fassung 3, viewOrte): Bereichskopf „Orte“ mit „+ Ort hinzufügen“ rechts
			     (gleicher Handler wie zuvor der Knopf unten in der Card). Die frühere SectionH
			     „Verglichene Orte“ entfällt; der Reihenfolge-Hinweis gehört zur Liste (#3007). -->
			<div class="hub-orte-kopf">
				<Bereichskopf titel={$t('aktionen.reiter.orte')} erklaerung={$t('vergleich.hub.kopf.orte_erklaer')} testid="orte">
					{#snippet aktion()}
						<Btn variant="ghost" size="sm" data-testid="hub-orte-add" onclick={toggleAddPanel}>{$t('vergleich.hub.kopf.ort_hinzufuegen')}</Btn>
					{/snippet}
				</Bereichskopf>
			</div>
			<!-- #3007 (Mockup Fassung 3, viewOrte): Liste aus dem Baustein Listenzeile — Name, „Gruppe · Höhe m“,
			     Textknopf „entfernen“. Rang, Reihenfolge-Hinweis, Wechselfarbe und ✕ entfallen; Sortieren per
			     textlosem Ziehgriff bleibt (Reihenfolge = Spalten der Vergleichstabelle). -->
			<Card padding={0} style="overflow: hidden" data-abschnitt="liste">
				{#if resolvedLocations.length === 0}
					<p class="empty-state" style="padding: 0 16px">{$t('vergleich.hub.keine_orte')}</p>
				{:else}
					<SortableList
						items={currentLocationIds}
						onDndReorder={handleOrteDndReorder}
						ariaLabel={$t('trip.layout.reihenfolge_aria', { titel: $t('vergleich.hub.verglichene_orte') })}
						itemLabel={orteItemLabel}
						flipDurationMs={150}
						zoneClass="hub-orte-list"
					>
						{#snippet row(id: string)}
							{@const loc = locationById.get(id)}
							{#if loc}
								<Listenzeile titel={$t('vergleich.hub.ort_name', { name: loc.name })} zweitzeile={ortZweitzeile(loc)} testid="hub-orte-row" data-loc-id={id}>
									{#snippet griff()}<DragHandle label={$t('vergleich.hub.ziehen_sortieren')} />{/snippet}
									<Btn variant="quiet" size="sm" data-testid="hub-orte-remove" onclick={() => removeLocation(id)}>{$t('vergleich.hub.ort_entfernen')}</Btn>
								</Listenzeile>
							{/if}
						{/snippet}
					</SortableList>
				{/if}
			</Card>
			{#if addPanelOpen}
				<div class="hub-add-panel" data-testid="hub-orte-panel">
					{#if addPanelGroups.length === 0}
						<p class="empty-state">{$t('vergleich.hub.keine_weiteren')}</p>
					{:else}
						{#each addPanelGroups as [groupName, groupLocs] (groupName)}
							<div class="hub-add-group">
								<div class="hub-add-group-header">{groupName} · {groupLocs.length}</div>
								{#each groupLocs as loc (loc.id)}
									<button type="button" class="hub-add-item" onclick={() => addLocationToCompare(loc.id)}>＋ {loc.name}</button>
								{/each}
							</div>
						{/each}
					{/if}
				</div>
			{/if}
			</HubReiterflaeche>
		</div>
	{/if}

	{#if activeTab === 'wetter'}
		<div data-testid="compare-detail-panel-wetter">
			<!-- Issue #2794 S3a Teil-PR 3 (AC-38): genau EIN WetterTab, der Reiter speichert
			     selbst (Hub-Schreibschlange mit ETag). #3022: mountet sofort, sobald der Reiter aktiv
			     ist (wie TripTabs) — er liest seinen Stand aus dem Preset und zeigt beim Katalog-Laden
			     seinen eigenen Ladezustand, kein Hydrations-Gate mehr. -->
			<WetterTab
				context="vergleich"
				preset={currentPreset}
				{saveController}
				enqueueHubWrite={reiheHubSchreibvorgangEin}
				onCompareUpdate={uebernehmeHubAntwort}
			/>
		</div>
	{/if}

	{#if activeTab === 'zustellung'}
		<div data-testid="compare-detail-panel-zustellung">
			<!-- Issue #2276 S4: der Reiter speichert selbst (saveController, Hub-Queue,
			     Basis-Rueckmeldung) — kein Wrapper und keine getrennten Commit-Funktionen.
			     Issue #2795 S3b Teilschritt 1b: der Reiter speichert Briefing und Alarme ueber
			     EINEN Speicherer; die Aktivierungs-Karte steht als fester Abschnitt darin
			     (Beispiel-Alarm entfernt, #3458).
			     Issue #3154: ohne Metrik-Oberflaeche — Listen, Stundenverlauf und Ausblick bedient die
			     Karte „Was steht wo“ im Reiter Wetter.
			     #3022: mountet sofort, sobald der Reiter aktiv ist (wie TripTabs) — der Reiter liest
			     seinen Stand direkt aus dem Preset (Speicher-Basis startStand), kein Hydrations-Gate
			     mehr auf Wetter-/Versand-/Alarm-Hydration. -->
			<ZustellungTab
				context="vergleich"
				activation={hubActivationCard}
				preset={currentPreset}
				{saveController}
				enqueueHubWrite={reiheHubSchreibvorgangEin}
				onCompareUpdate={uebernehmeHubAntwort}
				{versandSprung}
			/>
		</div>
	{/if}

	<!-- Issue #1360 (Scheibe S1a von Epic #1372): das Layout-Panel ist
	     ersatzlos entfallen. Seine einzige wirksame Einstellung (Stundenverlauf)
	     liegt jetzt im Reiter "Wetter-Metriken" oben — inklusive ihres
	     Bubble-Wrappers `.hub-layout-hourly-wrap`, damit der Speicherweg
	     (damals der Layout-Speicherer, mit #3389 entfernt) mitwandert. Alles
	     uebrige (Karte "Übersicht pro Kanal", Limit-Pillen, CompareLayoutRow)
	     war bedienlose Attrappe mit sachlich falscher Kappungs-Aussage. -->

	<!-- Issue #1743: das eigene Versand-Panel entfaellt — der Versand-Abschnitt steht
	     seit #2794 S3a im Reiter Zustellung (ZustellungTab oben), ebenso der
	     Alarm-Baustein (vorher eigener Reiter Alarme), der als Snippet hineinrendert. -->

	{#snippet hubActivationCard()}
		{@const banner = (void $locale, hubActivationBanner(status))}
		<Card padding={20} style="border-left: 3px solid {banner.border}" data-testid="compare-hub-activation-card">
			<div style="display: flex; align-items: center; gap: 9px; margin-bottom: 10px">
				<Dot tone={banner.dotTone} size={8} />
				<span style="font-size: 15px; font-weight: 600">{banner.statusLabel}</span>
			</div>
			<div style="font-size: 13px; color: var(--g-ink-2); line-height: 1.55; margin-bottom: 16px">{banner.text}</div>
			<Btn
				variant={status === 'active' ? 'ghost' : 'primary'}
				size="md"
				style="width: 100%; justify-content: center"
				data-testid="compare-hub-activation-cta"
				onclick={handleToggleActive}
			>
				{banner.cta}
			</Btn>
		</Card>
	{/snippet}

	</div>
</div>

<style>
	/* Tab-Leiste: Segmented entfernt — custom buttons in Template (Issue #582) */

	.empty-state {
		font-size: 0.875rem;
		color: var(--g-ink-3);
		padding: 1rem 0;
	}


	@media (max-width: 899px) {
		/* Tab-Band-Regeln (Fade/Snap) leben im MTabBar-Baustein — das frueher
		   1:1 aus TripTabs.svelte kopierte Mobil-CSS der compare-tabs-bar ist
		   mit der Umstellung (Spec mobile_tab_leisten_mtabbar, Iteration 2)
		   ersatzlos entfernt (AP-006). */
	}

	@media (max-width: 899px) {
	}

	/* ── Issue #526 — Übersicht-Tab ─────────────────────────────────────────── */



	@media (max-width: 899px) {
	}

	/* ── Issue #1256 Scheibe 6 — Hub-Orte-Tab (Add-Panel); Zeilen seit #3007 aus dem Baustein Listenzeile ── */
	.hub-add-panel {
		margin-top: 12px;
		padding: 14px 16px;
		background: var(--g-card);
		border: 1px solid var(--g-rule);
		border-radius: var(--g-r-3, 10px);
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
		gap: 16px;
	}
	.hub-add-group-header {
		font-family: var(--g-font-mono);
		font-size: 11px;
		letter-spacing: 0.1em;
		text-transform: uppercase;
		color: var(--g-ink-3);
		font-weight: 600;
		padding-bottom: 8px;
		margin-bottom: 4px;
		border-bottom: 1px solid var(--g-rule-soft);
	}
	.hub-add-item {
		display: block;
		width: 100%;
		text-align: left;
		padding: 6px 8px;
		background: transparent;
		border: none;
		border-radius: var(--g-r-2, 4px);
		font-size: 12.5px;
		color: var(--g-ink);
		cursor: pointer;
	}
	.hub-add-item:hover {
		background: var(--g-accent-tint);
	}

	/* #3006: Abstand Kopf → Liste (vorher margin-bottom der SectionH). */
	.hub-orte-kopf {
		margin-bottom: var(--g-s-4);
	}

	/* Issue #1256 S8c (AC-1/AC-2) — Layout-Tab Limit-Pillen. */

	/* #3007 (Mockup `.lrow`): Trennlinie zwischen den Orte-Zeilen, die erste ohne. Jede Listenzeile steht
	   allein in ihrem Sortier-Element, daher die Linie an der Zeile IM Element — nie am Element selbst:
	   der leere Ziehplatzhalter von svelte-dnd-action hätte sonst 1 px Höhe, das Angleichen des gezogenen
	   Klons daran (morphDraggedElementToBeLike) schiebt ihn aus dem Dokument und das Ziehen bricht ohne
	   neue Reihenfolge ab (Fix-Runde 2, compare-hub-inline-edit AC-14/AC-15). :global, weil `hub-orte-list`
	   als zoneClass an SortableList durchgereicht wird und dort den Scope-Hash nicht trägt (#1272). */
	:global(.hub-orte-list > .sortable-item + .sortable-item > [data-slot='einstellungszeile']) {
		border-top: 1px solid var(--g-rule-soft);
	}
</style>
