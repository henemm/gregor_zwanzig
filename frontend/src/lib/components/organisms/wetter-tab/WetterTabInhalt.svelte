<script lang="ts">
	// Issue #2794 S3a, Teil-PR 3 (Stufe 3.2): Reiter „Wetter" fuer Trip (`route`) und
	// Orts-Briefing (`vergleich`) — Hub und Anlege-Kette, EIN Code (Trip/Ortsvergleich-Teilung, #1170).
	// Spec: docs/specs/modules/feat_2794_s3a_teil3_wetter.md §4 (Mockup Fassung 3), AC-9 bis AC-21, AC-38 bis AC-42.
	//
	// Kopf mit Lade-/Fehlerzustand (W1), Vorlage-Karte (W4), „Alarm ab für alle" (A3, A5),
	// Metrik-Zeilen in fuenf Gruppen, „Nicht im Briefing", Amtliche Warnungen & Radar, Anpassen.
	// Genau EIN Speicherer (AC-38): Trip zwei disjunkte PUTs, Orts-Briefing ein Eintrag in der
	// Hub-Schreibschlange (wetterTabSpeicherung.ts); beim Anlegen geht der Stand an die Anlege-Seite.
	// Der Reiter liest das Abo nur beim ersten Laden (Seitenneuaufbau nach Konflikt-Retry, #2317).
	// #2913 Teil 2 (K-1, K-6): Organismus mit Zustand, Laden und Speichern; die Seite ist
	// shared/WetterTab.svelte. Ladeanzeige aus dem Atom Skelett, „Erneut laden“ als Btn.
	import { onMount } from 'svelte';
	import { Btn, Skelett } from '$lib/components/atoms';
	import Bereichskopf from '$lib/components/molecules/Bereichskopf.svelte';
	import { api } from '$lib/api';
	import type { ComparePreset, Fortbewegung, MetricPreset, Trip } from '$lib/types';
	import type { SaveStatus } from '$lib/stores/saveStatusStore.svelte';
	import { t, locale } from '$lib/i18n';
	import { metricLabel } from '$lib/i18n/metricLabel';
	import { loadCompareSelectionEntries } from '../../shared/wetter-tab/compareMetricCatalogLoader.ts';
	import type { CompareSelectionEntry } from '../../shared/weather-metrics-tab/compareMetricSelection.ts';
	import VorlageKarte from './VorlageKarte.svelte';
	import FortbewegungWahl from '../tempo-karte/FortbewegungWahl.svelte';
	import AlarmAbKopf from './AlarmAbKopf.svelte';
	import MetrikZeile from './MetrikZeile.svelte';
	import NichtImBriefing from './NichtImBriefing.svelte';
	import WarnungenRadarKarte from './WarnungenRadarKarte.svelte';
	import { radarZiel } from './warnungenRadarZeilen.ts';
	import AnpassenKarte from './AnpassenKarte.svelte';
	import WasStehtWoKarte from './WasStehtWoKarte.svelte';
	import { alarmZaehler, altSchluesselAusKatalog, ausgebbarTeilen, briefingAngebot, gewitterFehler, grenzenFehler, zeilenGruppen } from '../../shared/wetter-tab/ampelModell.ts';
	import type { AlarmAb, AltSchluessel, Farbe, Grundauswahl, Kontext } from '../../shared/wetter-tab/ampelModell.ts';
	import { eigeneVorlageAus, ladeGrundauswahl, ladeWetterDaten, ortAnzahlVon, vorlageHerkunft, type WetterDaten } from '../../shared/wetter-tab/wetterTabLaden.ts';
	import { eintragAusAbo, loeseAmpelnAuf, type Aufgeloest } from '../../shared/wetter-tab/ampelAufloesung.ts';
	import { SPEICHERER, anlegeSpeicherer, fortbewegungMelden, type SpeicherOptionen } from '../../shared/wetter-tab/wetterTabSpeicherung.ts';
	import * as Z from '../../shared/wetter-tab/wetterZustand.ts';
	import { vorlageFuerFortbewegung } from '../../shared/wetter-tab/vorlageFortbewegung.ts';
	import type { KarteAnlegeStand } from '../../shared/wetter-tab/wasStehtWoSpeicherung.ts';

	interface Props {
		context: Kontext;
		trip?: Trip;
		preset?: ComparePreset | Record<string, unknown>;
		/** Anlege-Kette: kein PUT, der Stand geht per `onAnlegeStand` an die Anlege-Seite. */
		createMode?: boolean;
		saveController?: SaveStatus;
		enqueueHubWrite?: <T>(fn: () => Promise<T>) => Promise<T>;
		onTripUpdate?: (t: Trip) => void;
		onCompareUpdate?: (p: ComparePreset) => void;
		onAnlegeStand?: (nutzlast: unknown) => void;
		/** #3305: Stand der Karte „Was steht wo“ im Anlegen (Start nach Neuaufbau, eigener Rückkanal). */
		karteStart?: KarteAnlegeStand;
		onAnlegeKarte?: (s: KarteAnlegeStand) => void;
		/** #4197: Wahl der Fortbewegung im Anlegen (nur Orte). */
		onAnlegeFortbewegung?: (f: Fortbewegung) => void;
	}
	let { context, trip, preset, createMode = false, saveController, enqueueHubWrite, onTripUpdate, onCompareUpdate, onAnlegeStand, karteStart, onAnlegeKarte, onAnlegeFortbewegung }: Props = $props();

	/** Kontext-Unterschiede als Daten (Ratsche context_herkunft_zweige_eingefroren). */
	// #2800 (S8): Radar-Regen auch im Trip; der Hinweis nennt dort „deine Etappe".
	const MIT_RADAR: Record<Kontext, boolean> = { route: true, vergleich: true };
	// #4197: Trips waehlen die Fortbewegung im Reiter Etappen (Tempo-Karte), Orte hier bei der Vorlage.
	const MIT_FORTBEWEGUNG: Record<Kontext, boolean> = { route: false, vergleich: true };
	// Vergleichs-Katalog: Auswertung neuer Metriken und Altformat-Schluessel von `active_metrics`
	// (Fix-Loop 3, C2 — muss VOR der Erst-Hydration da sein). Scheitert er, ist das ein Ladefehler
	// wie beim Metrik-Katalog (Fix-Loop 4, F001): Fehlerzustand AC-9, keine Hydration, kein Speichern;
	// „Erneut laden" fragt ihn neu an (der Lader cacht keinen Fehler). Der Trip braucht ihn nicht.
	const VERGLEICHS_KATALOG: Record<Kontext, () => Promise<CompareSelectionEntry[]>> = {
		route: async () => [],
		vergleich: () => loadCompareSelectionEntries()
	};

	let phase = $state<'laedt' | 'fehler' | 'bereit'>('laedt');
	let daten = $state<WetterDaten | null>(null);
	let stand = $state<Z.WetterStand | null>(null);
	let offen = $state<string | null>(null);
	let entwurf = $state<Z.Entwurf | null>(null);
	let fehler = $state<string[]>([]);
	let hinzu = $state<string | null>(null);
	let aggregation: (id: string) => string = () => 'max';
	let altSchluessel: AltSchluessel = {};
	let katalogIds = $state<Set<string>>(new Set());
	let gemeldet = '';
	// #3358: Vorlage folgt der Fortbewegung nur beim Anlegen, nur solange der Nutzer nichts angefasst hat
	// und nur bei frischem Start (noch keine gemeldete Ampel an der Abo-Sicht; nach einem Neuaufbau gilt
	// der gemeldete Stand). Einfache Merker, keine Reaktivitaet noetig.
	let angefasst = false;
	let frischerStart = false;
	// #3122 B3b: Karte „Was steht wo“ (Grundauswahl „−“/„+“ schreibt ihre Zeile im selben Speichervorgang mit).
	let karte = $state<WasStehtWoKarte | undefined>();
	const aboId = $derived(String((trip ?? preset)?.id ?? ''));
	// #3111 AC-6: Zahl der Orte für die Vorlagen-Bestätigung („für diesen Ort“ / „für diese Orte“).
	const ortAnzahl = $derived(ortAnzahlVon(preset as { location_ids?: unknown } | undefined));
	// #3189 AC-1/AC-5: Herkunft eigener Vorlagen (Trip bzw. Orts-Vergleich), nie im Anlege-Modus.
	const herkunft = $derived(vorlageHerkunft((trip ?? preset) as { id?: unknown; name?: unknown } | undefined, createMode));

	const abo = (): Z.AboSicht => (trip ?? preset ?? {}) as Z.AboSicht;
	const uebernahme: Record<Kontext, (a: unknown) => void> = {
		route: (a) => onTripUpdate?.(a as Trip),
		vergleich: (a) => onCompareUpdate?.(a as ComparePreset)
	};

	/** #3725: Zahl der „Vorlage uebernehmen/zuruecksetzen“-Vorgaenge; erkennt eine Uebernahme waehrend eines Speicherns. */
	let uebernahmen = 0;

	function optionen(): SpeicherOptionen {
		// Der Stand, aus dem die Nutzlast gebaut wird, wird erst beim Senden gelesen: der Zaehler wird dort gemerkt.
		let bezug: number | undefined;
		return {
			client: api,
			stand: () => {
				bezug ??= uebernahmen; // erste Lesung = Aufbau der Nutzlast; der Trip-Teil liest spaeter noch einmal
				return stand!;
			},
			vorlagen: () => daten!.vorlagen,
			abo,
			saveController,
			enqueueHubWrite,
			uebernehmen: (a, gesendet) => {
				uebernahme[context](a);
				// #3725: erfolgreich gespeichert (dieser Rueckruf laeuft nie im Anlegen): die Vorlagen-Folge ist geschrieben.
				if (stand && bezug !== undefined && uebernahmen === bezug) stand = Z.ohneFolgeKennzeichen(stand);
				karte?.nachFremdemSpeichern(gesendet);
			},
			placements: () => karte?.placementsZumMitspeichern(),
			neuGeladen,
			anlegen: onAnlegeStand,
			aggregationFuer: (id) => aggregation(id),
			altSchluessel
		};
	}
	const melden = () => (createMode ? anlegeSpeicherer(optionen(), context) : SPEICHERER[context](optionen())).melden();
	const signatur = (s: Z.WetterStand) => JSON.stringify([Z.mengeVon(s, daten!.vorlagen, context, altSchluessel), s.auswahl, s.warnungenAn, s.radarAn, s.tagesfenster]);

	async function laden(): Promise<void> {
		phase = 'laedt';
		const eintrag = () => JSON.stringify(eintragAusAbo(abo()));
		try {
			let gefragt = eintrag();
			// #3718: ohne eigene Anzeige-Einstellung gilt die Grundauswahl des Laders (wie Karte und Mail).
			const [d, katalog, grundauswahl] = await Promise.all([
				ladeWetterDaten(api, context, abo()),
				VERGLEICHS_KATALOG[context](),
				stand ? undefined : ladeGrundauswahl(api, context, abo(), createMode)
			]);
			// Aendert sich das Abo waehrend des Ladens (noch laufendes Speichern), gilt die Antwort nicht mehr.
			while (gefragt !== eintrag()) {
				gefragt = eintrag();
				[d.aufgeloest] = await loeseAmpelnAuf(api, [eintragAusAbo(abo())]);
			}
			aggregation = (id) => katalog.find((e) => e.metric_id === id)?.aggregation ?? 'max';
			altSchluessel = altSchluesselAusKatalog(katalog);
			katalogIds = new Set(katalog.flatMap((e) => (e.metric_id ? [e.metric_id] : [])));
			daten = d;
			if (!stand) {
				stand = Z.standAusAbo(context, abo(), d.aufgeloest, altSchluessel, { eig: d.eig, alsVorlage: createMode, grundauswahl });
				gemeldet = signatur(stand);
				frischerStart = createMode && !(abo().display_config as { ampel?: unknown } | undefined)?.ampel;
				if (createMode) melden();
			}
			phase = 'bereit';
		} catch {
			phase = 'fehler';
		}
	}
	onMount(() => {
		void laden();
	});

	/** Jede Aenderung: neuer Stand; nur wenn sich Gespeichertes aendert, meldet der Speicherer. */
	function aendern(neu: Z.WetterStand, vomNutzer = true): void {
		if (vomNutzer) angefasst = true;
		// #3122 B3b (Spec Nr. 13, Fix-Loop F2): „−“, „+“ und Vorlagenwechsel schreiben die Tabelle im selben Vorgang mit.
		if (stand) karte?.grundauswahlGeaendert(stand.auswahl, neu.auswahl);
		const metrikVorher = JSON.stringify(stand?.auswahl ?? []);
		stand = neu;
		const sig = signatur(neu);
		if (sig === gemeldet) return;
		gemeldet = sig;
		melden();
		// #3305 (AC-10): im Anlegen lädt die Vorschau der Karte nur nach einer Metrikänderung nach — nach dem
		// Melden, damit der Entwurf die neue Auswahl trägt. Der Kartenstand fließt nie in den Entwurf zurück.
		if (createMode && JSON.stringify(neu.auswahl) !== metrikVorher) karte?.vorschauNachMetrik();
	}
	// #3358 (AC-7): Anlegen, Fortbewegung gewaehlt und noch nichts angefasst => Vorlage der Fortbewegung.
	$effect(() => {
		if (!createMode || !stand || !daten || angefasst || !frischerStart) return;
		const id = vorlageFuerFortbewegung(trip?.tempo, daten.vorlagen);
		if (id && id !== stand.vorlageId) aendern(Z.mitVorlage(stand, id, daten.vorlagen, context, altSchluessel), false);
	});
	function neuGeladen(frisch: Z.AboSicht, aufgeloest: Aufgeloest): void {
		if (!daten) return;
		const eig = daten.eig;
		const setzen = (grundauswahl: Grundauswahl | null | undefined) => {
			stand = Z.standAusAbo(context, frisch, aufgeloest, altSchluessel, { eig, grundauswahl });
			gemeldet = signatur(stand);
			offen = null;
			entwurf = null;
			fehler = [];
		};
		try {
			setzen(undefined);
		} catch (e) {
			// #3718 AC-7: ohne eigene Anzeige-Einstellung erst die Grundauswahl des Laders holen; scheitert das, Fehler.
			if (!(e instanceof Z.GrundauswahlFehlt)) throw e;
			phase = 'laedt';
			ladeGrundauswahl(api, context, frisch)
				.then((g) => {
					setzen(g);
					phase = 'bereit';
				})
				.catch(() => {
					stand = null; // „Erneut laden“ hydriert dann neu
					phase = 'fehler';
				});
		}
	}

	// ── Grenzen ändern (AC-16, AC-17, AC-18) ──────────────────────────────────
	function entwurfFehler(e: Z.Entwurf): string[] {
		return e.thunder ? gewitterFehler({ ...(stand!.ampel.thunder ?? {}), ...e.thunder }) : grenzenFehler(e);
	}
	function fertig(): boolean {
		if (!stand || !offen) return true;
		const f = entwurf ? entwurfFehler(entwurf) : [];
		if (f.length) return ((fehler = f), false);
		const neu = Z.mitEntwurf(stand, entwurf);
		offen = null;
		entwurf = null;
		fehler = [];
		aendern(neu);
		return true;
	}
	function grenzenUmschalten(id: string): void {
		if (offen === id) return void fertig();
		if (offen && !fertig()) return;
		offen = id;
		entwurf = null;
		fehler = [];
	}
	function grenzWert(id: string, seite: 'lower' | 'upper', farbe: Farbe, w: number | null): void {
		const z = stand!.ampel.metrics?.[id] ?? {};
		const basis: Z.Entwurf = entwurf?.id === id ? entwurf : { id, lower: { ...(z.lower ?? {}) }, upper: { ...(z.upper ?? {}) } };
		entwurf = { ...basis, [seite]: { ...(basis[seite] ?? {}), [farbe]: w } };
	}
	function gewitterWahl(stufe: 'mittel' | 'hoch', farbe: Farbe): void {
		const basis: Z.Entwurf = entwurf?.thunder ? entwurf : { id: 'thunder', thunder: {} };
		entwurf = { ...basis, thunder: { ...basis.thunder, [stufe]: farbe } };
	}

	// #4197: eigene Angabe des Abos, unabhaengig von Vorlage, Metriken und Grenzen (eigener PUT).
	let fortbewegung = $derived((preset as { fortbewegung?: Fortbewegung } | undefined)?.fortbewegung);
	function fortbewegungWaehlen(f: Fortbewegung): void {
		fortbewegung = f;
		if (createMode) onAnlegeFortbewegung?.(f);
		else fortbewegungMelden(optionen(), f);
	}

	// ── Auswahl, Vorlage, Karten ─────────────────────────────────────────────
	function entfernen(id: string): void {
		if (offen === id) ((offen = null), (entwurf = null), (fehler = []));
		hinzu = null;
		aendern(Z.ohneMetrik(stand!, id, context));
	}
	function hinzufuegen(id: string): void {
		aendern(Z.mitMetrik(stand!, id, context));
		hinzu = name(id);
	}
	function vorlageSetzen(neu: Z.WetterStand): void {
		uebernahmen++;
		offen = null;
		entwurf = null;
		fehler = [];
		aendern(neu);
	}
	function eigeneUebernehmen(id: string): void {
		const e = daten!.eigene.find((x) => x.id === id);
		if (e) vorlageSetzen(Z.mitEigenerVorlage(stand!, e.ampel, daten!.vorlagen, context, altSchluessel));
	}
	function vorlageGespeichert(p: MetricPreset): void {
		// #2988: Ampel aus der Antwort; fehlt sie, kommt die Vorlage beim naechsten Laden in die Liste.
		if (!daten || !p.ampel) return;
		const neu = eigeneVorlageAus(p, p.ampel);
		if ((p.kind ?? context) === context) daten = { ...daten, eigene: [neu, ...daten.eigene] };
	}

	function name(id: string): string {
		const e = daten?.eig[id];
		return metricLabel({ label: e?.label_de ?? id, label_de: e?.label_de, label_en: e?.label_en }, $locale);
	}

	const anzeige = $derived(stand ? Z.mitEntwurf(stand, entwurf, true) : null);
	const vorlagen = $derived(daten?.vorlagen ?? {});
	const abweichungen = $derived(anzeige && daten ? Z.abweichungenVon(anzeige, vorlagen, context, altSchluessel) : 0);
	const anzeigeMenge = $derived(anzeige && daten ? Z.mengeVon(anzeige, vorlagen, context, altSchluessel) : null);
	// #3047 E6: nur ausgebbare Groessen sind Zeilen; gespeicherte, nicht ausgebbare stehen gesperrt mit Grund.
	const teile = $derived(anzeige ? ausgebbarTeilen(context, anzeige.auswahl, katalogIds) : { zeilen: [], gesperrt: [] });
	const gruppen = $derived(anzeige && daten ? zeilenGruppen(teile.zeilen, daten.eig) : []);
	const zaehler = $derived(anzeige && daten ? alarmZaehler(anzeige.ampel, teile.zeilen, daten.eig) : null);
	const gesperrt = $derived(teile.gesperrt.map((id) => ({ id, name: name(id) })));
	const nichtIm = $derived(
		anzeige && daten
			? briefingAngebot(context, daten.eig, anzeige.auswahl, katalogIds).map((id) => ({ id, name: name(id) }))
			: []
	);
	// #3193: dieselbe Basis wie Zaehler und Speicherweg (die Kinder leitet `mitEigenerVorlage` beim Anwenden wieder ab).
	const aboAmpel = $derived(stand && daten ? Z.aboAmpelVon(stand, vorlagen, context, altSchluessel) : {});
	const vorlageLabel = $derived(daten?.liste.find((v) => v.id === stand?.vorlageId)?.label ?? stand?.vorlageId ?? '');

	/** Weicht die Zeile in Grenzen (bzw. Gewitterfarben) von der Vorlage ab? */
	function grenzenAbweichend(id: string): boolean {
		if (daten?.eig[id]?.allowed_sides === 'level') return Object.keys(anzeigeMenge?.thunder ?? {}).length > 0;
		const z = anzeigeMenge?.metrics?.[id];
		return !!z && ('lower' in z || 'upper' in z);
	}
	// i18n-dynamic: wetter.gruppe.
	const gruppenTitel = (g: string) => $t(`wetter.gruppe.${g}` as 'wetter.gruppe.wind');
</script>

<section class="wt" data-testid="wetter-tab" data-context={context}>
	<!-- #3006: Bereichskopf aus dem Baustein, vor der Lade-/Fehler-Weiche (genau ein Marker). -->
	<Bereichskopf titel={$t('wetter.kopf.titel')} erklaerung={$t('wetter.kopf.erklaerung')} testid="wetter-tab" />

	{#if phase === 'laedt'}
		<!-- #2966 AC-2: Laden-Text sichtbar und einmal vorgelesen; das Skelett ist nur Optik (aria-hidden). -->
		<div class="wt-karte wt-laden" data-testid="wetter-tab-laden" aria-busy="true" data-abschnitt="laden">
			<span role="status">{$t('wetter.kopf.laden')}</span>
			<div aria-hidden="true"><Skelett label={$t('wetter.kopf.laden')} /></div>
		</div>
	{:else if phase === 'fehler'}
		<div class="wt-karte wt-fehler" role="alert" data-testid="wetter-tab-fehler" data-abschnitt="warnung">
			<!-- #2966 AC-3: zwei Absätze, ohne zusätzlichen Kartenabstand dazwischen. -->
			<div>
				<p>{$t('wetter.kopf.fehler')}</p>
				<p>{$t('wetter.kopf.fehler_verbindung')}</p>
			</div>
			<Btn variant="accent" size="tap" data-testid="wetter-tab-erneut-laden" onclick={() => void laden()}>{$t('wetter.kopf.erneut_laden')}</Btn>
		</div>
	{:else if stand && daten && anzeige && zaehler}
		<VorlageKarte
			{context}
			vorlageId={stand.vorlageId}
			liste={daten.liste}
			eigene={daten.eigene}
			{abweichungen}
			metrikName={name}
			{aboAmpel}
			onUebernehmen={(id) => vorlageSetzen(Z.mitVorlage(stand!, id, vorlagen, context, altSchluessel))}
			onEigene={eigeneUebernehmen}
			onZuruecksetzen={() => vorlageSetzen(Z.mitVorlage(stand!, stand!.vorlageId, vorlagen, context, altSchluessel))}
			onGespeichert={vorlageGespeichert}
			{ortAnzahl}
			{herkunft}
		/>
		{#if MIT_FORTBEWEGUNG[context]}
			<div class="wt-karte wt-fortbewegung" data-abschnitt="fortbewegung">
				<FortbewegungWahl wert={fortbewegung} onwahl={fortbewegungWaehlen} />
			</div>
		{/if}
		<div class="wt-karte wt-metriken" data-abschnitt="metriken">
			<AlarmAbKopf {zaehler} onAlle={(s: AlarmAb) => aendern(Z.mitAlarmAbFuerAlle(stand!, s, daten!.eig))} />
			{#each gruppen as g (g.gruppe)}
				<div class="wt-gruppe" data-testid="wetter-gruppe-{g.gruppe}">
					<div class="wt-gh">{gruppenTitel(g.gruppe)}</div>
					{#each g.metriken as id (id)}
						<MetrikZeile
							{id}
							{context}
							name={name(id)}
							eig={daten.eig[id]}
							eintrag={anzeige.ampel.metrics?.[id]}
							thunder={anzeige.ampel.thunder}
							offen={offen === id}
							abweichend={grenzenAbweichend(id)}
							{vorlageLabel}
							fehler={offen === id ? fehler : []}
							onEntfernen={() => entfernen(id)}
							onAlarmAb={(s) => aendern(Z.mitAlarmAb(stand!, id, s))}
							onGrenzen={() => grenzenUmschalten(id)}
							onWert={(seite, farbe, w) => grenzWert(id, seite, farbe, w)}
							onGewitter={gewitterWahl}
						/>
					{/each}
				</div>
			{/each}
			<NichtImBriefing metriken={nichtIm} {gesperrt} hinzugefuegt={hinzu} onHinzufuegen={hinzufuegen} />
		</div>
		<WarnungenRadarKarte
			warnungenAn={stand.warnungenAn}
			radarAn={stand.radarAn}
			mitRadar={MIT_RADAR[context]}
			radarZiel={radarZiel(context, ortAnzahl)}
			onWarnungen={(an) => aendern({ ...stand!, warnungenAn: an })}
			onRadar={(an) => aendern({ ...stand!, radarAn: an })}
		/>
		<!-- #3305: im Anlegen nur mit Rückkanal (sonst ginge der Kartenstand nicht in den POST; Orte folgen in #3306). -->
		{#if createMode ? !!onAnlegeKarte : aboId}
			<WasStehtWoKarte
				bind:this={karte}
				{context}
				id={createMode ? '' : aboId}
				{saveController}
				{enqueueHubWrite}
				onUebernahme={(a) => uebernahme[context](a)}
				{createMode}
				entwurf={() => abo() as unknown as Trip}
				start={karteStart}
				onAnlegeStand={onAnlegeKarte}
			/>
		{/if}
		<AnpassenKarte
			tagesfenster={stand.tagesfenster}
			onStart={(h) => aendern({ ...stand!, tagesfenster: { ...stand!.tagesfenster, start: h } })}
			onEnde={(h) => aendern({ ...stand!, tagesfenster: { ...stand!.tagesfenster, end: h } })}
		/>
	{/if}
</section>

<style>
	.wt {
		display: flex;
		flex-direction: column;
		gap: var(--g-s-4);
		box-sizing: border-box;
		max-width: var(--g-size-1100px);
		/* #2913 Fix Metrik-Liste (AC-3): kein seitliches Innen-Padding zusätzlich zu <main>. */
		padding: var(--g-size-28px) 0 var(--g-size-60px);
		color: var(--g-ink);
	}
	.wt-karte {
		border: 1px solid var(--g-rule);
		border-radius: var(--g-r-3);
		background: var(--g-card);
	}
	/* #2913 Fix Metrik-Liste (AC-2): die Karte ist Container; MetrikZeile bricht an ihrer Breite um. */
	.wt-metriken {
		overflow: hidden;
		container-type: inline-size;
	}
	/* #4197: die Auswahl so breit wie ihre Werte (wie in der Tempo-Karte), nicht kartenbreit. */
	.wt-fortbewegung {
		display: flex;
		padding: var(--g-size-14px) var(--g-s-5);
	}
	.wt-laden {
		display: flex;
		flex-direction: column;
		gap: var(--g-s-3);
		padding: var(--g-s-5);
		color: var(--g-ink-2);
	}
	.wt-fehler {
		display: flex;
		flex-direction: column;
		align-items: flex-start;
		gap: var(--g-size-10px);
		padding: var(--g-s-4) var(--g-s-5);
		border-color: var(--g-danger);
	}
	.wt-fehler p {
		margin: 0;
		font-size: var(--g-size-14px);
		color: var(--g-ink);
	}
	.wt-fehler :global([data-slot='btn']) {
		font-size: var(--g-size-14px);
	}
	.wt-gh {
		padding: var(--g-size-14px) var(--g-s-5) var(--g-s-1);
		font-family: var(--g-font-mono);
		font-size: var(--g-text-xs);
		letter-spacing: var(--g-size-0-1em);
		text-transform: uppercase;
		color: var(--g-ink-3);
		border-top: 1px solid var(--g-rule-soft);
	}
	@media (max-width: 899px) {
		.wt {
			padding: var(--g-s-4) 0 var(--g-s-10);
		}
		.wt-fortbewegung {
			padding: var(--g-s-3) var(--g-s-4);
		}
		.wt-gh {
			padding: var(--g-size-14px) var(--g-s-4) var(--g-s-1);
		}
	}
</style>
