<script lang="ts">
	import '../app.css';
	import { page } from '$app/state';
	import { browser } from '$app/environment';
	import { Sidebar } from '$lib/components/ui/sidebar';
	import BottomNav from '$lib/components/ui/sidebar/BottomNav.svelte';
	// Mobile-Shell S2 — kein fixer Balken oben mehr: Seitentitel kommen aus dem
	// <PageHeader> der Seite, Konto/Abmelden aus dem Konto-Sheet, das der
	// Konto-Kreis neben der Tabbar oeffnet (docs/design-requests/
	// mobile_shell_ohne_topbar.md).
	import KontoSheet from '$lib/components/ui/sidebar/KontoSheet.svelte';
	import {
		aktuelleVersion,
		eintraege,
		erstbesuchMerken,
		gesehenMerken,
		gesehenVersion,
		seit,
		zusammenfassung,
		type Neuigkeit
	} from '$lib/neuigkeiten/neuigkeiten';
	import { holeNotizen, hinweisInhalt, type Notizen } from '$lib/pwa/versionNotizen';
	// Namensraum statt benanntem Import: die SSR-Test-Stubs von `$app/environment` kennen `version` nicht.
	import * as appUmgebung from '$app/environment';
	import { initialen } from '$lib/utils/initialen';
	// Issue #2128/#2316 — die app-weiten Systemhinweise der PWA. Sie haengen
	// BEWUSST ausserhalb des Chrome-Blocks: der Update-Hinweis gehoert auch auf
	// die Anmeldeseite, die ohne Sidebar/BottomNav rendert.
	// Issue #4135 (PWA-25): Fehler und Haenger vom Geraet an den eigenen Dienst melden.
	import { starteGeraetelog } from '$lib/pwa/geraetelog';
	import { initServiceWorkerUpdate } from '$lib/pwa/serviceWorkerUpdate';
	import { starteTastaturMessung } from '$lib/pwa/tastatur';
	import { sichtbarerSystemhinweis } from '$lib/pwa/systemhinweisRang';
	import { setContext, untrack } from 'svelte';
	import { AKTIVE_SPEICHERUNG, erzeugeSpeicherAnmeldestelle } from '$lib/stores/aktiveSpeicherung';
	// Issue #2131 — Offline-Ansicht mit Stand-Kennzeichnung.
	import { afterNavigate, goto, invalidateAll } from '$app/navigation';
	// Issue #4127 (PWA-05) — frische Daten bei Rueckkehr in die App.
	import { starteFrischeDaten } from '$lib/pwa/frischeDaten';
	import { initOfflineStand, standAnwenden } from '$lib/pwa/offlineStand';
	import { applyDarkMode } from '$lib/darkMode';
	import OfflineSperre from '$lib/components/shared/OfflineSperre.svelte';
	// Issue #2268 — app-weiter Footer mit „Impressum" und „Datenschutz".
	import AppFooter from '$lib/components/shared/AppFooter.svelte';
	// Issue #3319 — oeffentliche Funktionsseiten (exakte Pfade).
	import { FUNKTIONEN_PFADE } from '$lib/funktionen_seiten';
	// Issue #2248 — einmaliges, geraeteuebergreifend abweisbares Passkey-Angebot.
	import {
		ANGEBOT_MARKER,
		KONTO_PASSKEY_EINRICHTEN,
		angebotFehlerFolge,
		passkeyAngebotFaellig
	} from '$lib/passkeyAngebot.js';
	import { isWebAuthnSupported, registerPasskey } from '$lib/passkey';
	import { api } from '$lib/api.js';
	// Issue #2647 (i18n S2) — Oberflaechensprache aus data.lang.
	import { locale, t } from '$lib/i18n';

	let { children, data } = $props();

	// Synchron VOR dem ersten Kind: wirkt beim Serverrendern (jede Anfrage setzt
	// ihre eigene Sprache, das Rendern ist synchron). $effect.pre folgt
	// Client-Navigationen.
	locale.set(untrack(() => data.lang) ?? 'de');
	$effect.pre(() => {
		locale.set(data.lang ?? 'de');
	});
	// #2661 (F12): <html lang> folgt der Sprache auch ohne Neuladen (Konto-Wechsel);
	// beim Serverrendern setzt hooks.server.ts den Wert (%lang%).
	$effect(() => {
		document.documentElement.lang = $locale;
	});

	// #4129 (PWA-09): bei offener Bildschirmtastatur bleibt der Fuss (Speichern/Weiter) sichtbar.
	$effect(() => starteTastaturMessung(window, document));

	let updateBereit = $state(false);
	let updateFehlgeschlagen = $state(false);
	// Issue #4150: Neuigkeiten der wartenden Version (frisch vom Netz, nie aus dem Worker-Speicher);
	// bis sie da sind oder wenn sie fehlen, zeigt der Hinweis den Standardsatz.
	let notizen = $state<Notizen | null>(null);
	let mehrOffen = $state(false);
	const hinweisText = $derived(hinweisInhalt(notizen, aktuelleVersion()?.nummer ?? 0, $locale));
	let updateUebernehmen: (() => void | Promise<void>) | null = null;
	// Issue #4151: „Aktualisiert“ nach einem Update ohne Hinweis (Kaltstart) und „Nach neuer Version suchen“.
	let aktualisiertNeue = $state<Neuigkeit[]>([]);
	let updatePruefen: (() => Promise<'neu' | 'keine' | 'fehler'>) | null = null;
	const versionSuchen = async () => (await updatePruefen?.()) ?? 'fehler';
	/** Hat der Nutzer „Aktualisieren“ getippt? Dann kennt er die Neuerungen: nach dem Neuladen nur den Merker setzen. */
	const ANGETIPPT = 'gz-update-angetippt';

	// Issue #2317 Baustein 2: die Detailseiten melden hier ihren SaveStatus an;
	// „Aktualisieren" schliesst eine ausstehende Speicherung vorher regulaer ab.
	const speicherAnmeldestelle = erzeugeSpeicherAnmeldestelle();
	setContext(AKTIVE_SPEICHERUNG, speicherAnmeldestelle);
	let updateSpaeter: (() => void) | null = null;
	let iosHinweisSichtbar = $state(false);

	/** Geraeteweiter Merker (keine nutzerbezogene Angabe, ADR-0003 unberuehrt). */
	const IOS_HINWEIS_MERKER = 'gz-ios-install-hint';

	/** Nur Safari auf iOS und nur, wenn die App NICHT vom Startbildschirm laeuft. */
	function iosHinweisFaellig(): boolean {
		if (localStorage.getItem(IOS_HINWEIS_MERKER) === 'gesehen') return false;
		const ua = navigator.userAgent;
		const istIos = /iPad|iPhone|iPod/.test(ua);
		const istSafari = /Safari/.test(ua) && !/CriOS|FxiOS|EdgiOS|OPiOS/.test(ua);
		const vomStartbildschirm =
			window.matchMedia('(display-mode: standalone)').matches ||
			(navigator as Navigator & { standalone?: boolean }).standalone === true;
		return istIos && istSafari && !vomStartbildschirm;
	}

	function iosHinweisSchliessen() {
		iosHinweisSichtbar = false;
		localStorage.setItem(IOS_HINWEIS_MERKER, 'gesehen');
	}

	// Issue #2248 — das Passkey-Angebot. Eigener Sichtbarkeits-Zustand, weil das
	// Banner nach seiner Erfuellung sofort weg muss: der serverseitig geladene
	// hasPasskey-Wert sagt in diesem Moment noch "kein Passkey".
	let passkeyAngebotSichtbar = $state(false);

	let passkeyAngebotFehler = $state<string | null>(null);

	async function passkeyAngebotEinrichten() {
		passkeyAngebotFehler = null;
		try {
			await registerPasskey('Dieses Gerät');
			passkeyAngebotSichtbar = false;
		} catch (e: unknown) {
			// Issue #2961 (ADR-0115): ohne frischen Nachweis weiter zur
			// Passkey-Karte der Konto-Seite (Nachweis-Dialog oeffnet von selbst).
			// Sonst bleibt das Angebot stehen und sagt, was schiefging.
			const folge = angebotFehlerFolge(e);
			if (folge === 'nachweis') {
				passkeyAngebotSichtbar = false;
				await goto(KONTO_PASSKEY_EINRICHTEN);
				return;
			}
			passkeyAngebotFehler =
				folge === 'abgebrochen' ? $t('konto.passkey.abgebrochen') : $t('konto.passkey.anlegen_fehler');
		}
	}

	async function passkeyAngebotAbweisen() {
		passkeyAngebotSichtbar = false;
		try {
			// AUSSCHLIESSLICH das eigene Feld: kaeme ein abweichender
			// email/mail_to-Wert mit, setzte der Profil-Endpunkt die
			// Adress-Bestaetigung zurueck — nach #2271 eine Aussperr-Falle.
			// Seit #2147 Scheibe B2 entfaellt diese Falle allgemein (eine
			// Adressaenderung eines bestaetigten Kontos wartet als ausstehend
			// auf den Bestaetigungslink); die Beschraenkung bleibt trotzdem
			// richtig, das Angebot aendert nie eine Adresse.
			await api.put('/api/auth/profile', { passkey_prompt_dismissed: true });
		} catch {
			// Ein abgelehntes Angebot ist kein Vorgang, dessen Scheitern der Nutzer
			// beheben muesste (Spec, Known Limitations). Es kann dann bei der
			// naechsten Anmeldung erneut erscheinen.
		}
	}

	let darkMode = $state(false);
	// Mobile-Shell S2 — Konto-Sheet; schliesst bei jeder Navigation.
	let kontoOpen = $state(false);
	const kontoInitialen = $derived(initialen(data.displayName, data.userId));
	// Issue #2370 — bei offenem Konto-Sheet duerfen die Rand-Hinweise (iOS-
	// Install, Update, Passkey) nicht rendern: sie lagen ueber den
	// Sheet-Zeilen "Dunkles Design"/"Datenexport" und fingen deren Klicks ab.
	// Eine Stelle fuer alle drei Hinweise statt drei Einzelregeln.
	const hinweiseErlaubt = $derived(!kontoOpen);


	// Issue #2131: die Stand-Zeile des DOKUMENTS steht schon im ausgelieferten
	// Bytestrom (der Worker schreibt sie beim Ablegen ein). Hier wird sie nur
	// bei einer Client-Navigation nachgefuehrt — dort entsteht kein neues
	// Dokument, und der Stand der vorigen Ansicht bliebe sonst stehen (AC-5).
	if (browser) initOfflineStand();
	afterNavigate(() => {
		standAnwenden();
		kontoOpen = false;
	});


	// #4127: einmal je Seite, nur fuer angemeldete Nutzer (der Stand ist nutzerbezogen).
	let frischeDatenGestartet = false;
	$effect(() => {
		if (!browser || !data.userId || frischeDatenGestartet) return;
		frischeDatenGestartet = true;
		starteFrischeDaten({
			standHolen: () => api.get<{ stand: number }>('/api/stand'),
			neuLaden: () => invalidateAll(),
			speicherungOffen: () => speicherAnmeldestelle.speicherungOffen()
		});
	});

	if (browser) {
		darkMode = localStorage.getItem('gz-dark') === '1';
		if (darkMode) applyDarkMode(document, true);

		iosHinweisSichtbar = iosHinweisFaellig();
		erstbesuchMerken(); // #4148: ein neues Geraet gilt als auf aktuellem Stand
		try {
			if (sessionStorage.getItem(ANGETIPPT)) {
				sessionStorage.removeItem(ANGETIPPT);
				gesehenMerken();
			}
		} catch {
			// gesperrter Speicher: dann lieber einmal zu viel „Aktualisiert“ als ein Fehler
		}
		const aktuell = aktuelleVersion();
		if (aktuell) aktualisiertNeue = seit(gesehenVersion(), aktuell.nummer, eintraege($locale));
		if (data.userId) starteGeraetelog(); // #4135: nur angemeldet; ohne Inhalte

		// Issue #2248: der Marker steht in der Adresse des gerade geladenen
		// Dokuments — genau dann, wenn die Passwort-Anmeldung eben hierher
		// weitergeleitet hat. Er wird NICHT abgestreift (Spec): sonst waere die
		// Reload-Zusicherung trivial wahr, weil das Neuladen eine markerfreie
		// Adresse holte.
		passkeyAngebotSichtbar = passkeyAngebotFaellig({
			marker: new URLSearchParams(window.location.search).has(ANGEBOT_MARKER),
			hasPasskey: data.hasPasskey === true,
			dismissed: data.passkeyPromptDismissed === true,
			webauthnFaehig: isWebAuthnSupported()
		});

		// SvelteKit registriert den Worker selbst (config.kit.serviceWorker.register
		// = true) -- hier wird NICHT registriert, sondern nur zugehoert.
		if ('serviceWorker' in navigator) {
			navigator.serviceWorker.ready
				.then((registration) => {
					// Issue #2316 Scheibe B: aktive Pruef-Ausloeser (sichtbar/pageshow/
					// 30-Min-Intervall), Drossel ueber die echte Browser-Uhr, Rueckfall
					// bei ausbleibendem controllerchange, Fehlschlag-Meldung des Workers.
					const steuerung = initServiceWorkerUpdate({
						registration,
						container: navigator.serviceWorker,
						onUpdateReady: () => {
							updateBereit = true;
							void holeNotizen(fetch, $locale, appUmgebung.version ?? '').then((n) => (notizen = n));
						},
						reload: () => location.reload(),
						document,
						window,
						uhr: { now: () => Date.now() },
						timer: {
							setTimeout: (fn, ms) => window.setTimeout(fn, ms),
							clearTimeout: (id) => window.clearTimeout(id),
							setInterval: (fn, ms) => window.setInterval(fn, ms),
							clearInterval: (id) => window.clearInterval(id)
						},
						onUpdateFailed: () => {
							updateFehlgeschlagen = true;
						},
						awaitPendingSave: () => speicherAnmeldestelle.wartenAufAusstehendeSpeicherung()
					});
					updateUebernehmen = steuerung.applyUpdate;
					updateSpaeter = steuerung.spaeter;
					updatePruefen = steuerung.jetztPruefen;
				})
				.catch(() => {});
		}
	}

	function toggleDark() {
		darkMode = !darkMode;
		applyDarkMode(document, darkMode);
		localStorage.setItem('gz-dark', darkMode ? '1' : '0');
	}

	const publicPages = ['/login', '/register', '/forgot-password', '/reset-password', '/verify-email'];
	// Issue #2520 — `/` ist fuer Ausgeloggte die oeffentliche Startseite (ohne Chrome).
	// Issue #3319 — die oeffentlichen Funktionsseiten (exakte Pfade aus derselben
	// Seitenliste wie der Auth-Hook) rendern ohne Sidebar, mit Footer.
	// Issue #4133 — die Datenschutzseite ebenso (exakter Pfad, auch fuer Angemeldete).
	const isLogin = $derived(
		publicPages.includes(page.url.pathname) ||
			FUNKTIONEN_PFADE.has(page.url.pathname) ||
			page.url.pathname === '/datenschutz' ||
			(page.url.pathname === '/' && !data.userId)
	);
	// Showcase-Route (#370): ohne App-Chrome (Sidebar/BottomNav), damit
	// die Brand-Demos die einzigen App-Bausteine auf der Seite sind.
	const isShowcase = $derived(page.url.pathname === '/_design');

	// Issue #2316 (AC-8): auf den Anlege-Seiten lebt der Zwischenstand nur im
	// Speicher — ein Reload ueber den Update-Hinweis wuerde ihn unbemerkt
	// loeschen. Zurueckgehalten bis zum Verlassen dieser Seiten.
	const istAnlegeSeite = $derived(
		page.url.pathname === '/trips/new' || page.url.pathname === '/compare/new'
	);
	// Issue #4147 (BED-02, loest #2316 AC-7 ab): nie zwei Systemhinweise am
	// unteren Bildschirmrand uebereinander — der Update-Hinweis hat den hoechsten
	// Rang, dann iOS-Installation, dann Passkey. Verdraengte Hinweise behalten
	// ihren Zustand und erscheinen nach „Später" wieder.
	const systemhinweis = $derived(
		sichtbarerSystemhinweis({
			updateBereit,
			aktualisiertFaellig: aktualisiertNeue.length > 0,
			iosFaellig: iosHinweisSichtbar,
			passkeyFaellig: passkeyAngebotSichtbar,
			anlegeSeite: istAnlegeSeite
		})
	);

	function aktualisiertBestaetigen(): void {
		gesehenMerken();
		aktualisiertNeue = [];
	}

	function updateAnwenden(): void {
		updateFehlgeschlagen = false;
		try {
			sessionStorage.setItem(ANGETIPPT, '1');
		} catch {
			// siehe oben
		}
		// #2317: bei gescheiterter Speicherung bleibt der Hinweis stehen und die
		// Konflikt-/Fehleranzeige des Reiters sichtbar — erneut antippbar.
		void Promise.resolve(updateUebernehmen?.()).catch(() => {});
	}
	function updateSpaeterKlicken(): void {
		updateBereit = false;
		updateSpaeter?.();
	}
</script>

{#if isShowcase}
	<!-- Showcase-Route (#370): hier steht BEWUSST kein Footer (#2268), damit die
	     Brand-Demos die einzigen App-Bausteine auf der Seite bleiben. -->
	{@render children()}
{:else if isLogin}
	{@render children()}
	<!-- Issue #2268 — oeffentlicher Zweig: Footer unter dem min-h-screen-
	     zentrierten Anmelde-/Registrier-Block, ohne Sidebar und BottomNav. -->
	<AppFooter />
{:else}
	<!-- Issue #2131 — sichtbare Begruendung der Bearbeitungssperre; sperrt
	     zugleich die Bedienelemente der Ansicht (ADR-0034: gesperrt und
	     begruendet, nicht versteckt). -->
	<OfflineSperre />
	<div class="flex h-screen">
		<Sidebar
			userId={data.userId}
			displayName={data.displayName}
			isAdmin={data.isAdmin === true}
			currentPath={page.url.pathname}
			{darkMode}
			ontoggleDark={toggleDark}
			onVersionSuchen={versionSuchen}
		/>
		<main
			class="mobile-scroll-pad flex-1 overflow-auto px-4 desktop:p-6 desktop:pt-6"
			class:mobile-scroll-pad--ohne-nav={istAnlegeSeite}
		>
			{@render children()}
			<!-- Issue #2268 — letztes Kind INNERHALB <main>, nicht Geschwister
			     daneben: so scrollt der Footer mit dem Inhalt und erbt die
			     BottomNav-Freihaltung .mobile-scroll-pad. -->
			<AppFooter />
		</main>
	</div>
	{#if !istAnlegeSeite}
		<BottomNav initials={kontoInitialen} {kontoOpen} onKonto={() => (kontoOpen = true)} />
		<KontoSheet
			open={kontoOpen}
			onClose={() => (kontoOpen = false)}
			initials={kontoInitialen}
			displayName={data.displayName}
			userId={data.userId}
			isAdmin={data.isAdmin === true}
			{darkMode}
			ontoggleDark={toggleDark}
			onVersionSuchen={versionSuchen}
		/>
	{/if}
{/if}

<!-- Issue #2128 — Systemhinweise, app-weit und ausserhalb des Chrome-Blocks.
     Der feste Rahmen ist nur der Bezugspunkt fuer die absolut positionierte
     Toast-Optik; er hat selbst keine Hoehe und faengt daher keine Klicks ab. -->
{#if systemhinweis === 'update' && hinweiseErlaubt}
	<!-- Issue #2316 — Zweiknopf-Hinweis nach Vorlage des Passkey-Banners
	     (Muster unten): "Aktualisieren"/"Später" statt der frueheren
	     Einknopf-Toast-Variante (#2128). -->
	<div
		data-testid="update-hinweis"
		role="status"
		style="position: fixed; left: 16px; right: 16px; bottom: calc(var(--g-nav-clearance) + var(--g-s-3)); z-index: 59;
		       display: flex; flex-direction: column; gap: 10px; padding: 12px 16px;
		       border-radius: var(--g-radius-lg, 0.75rem); background: var(--g-ink, #1a1a18);
		       color: var(--g-paper, #f6f4ee); box-shadow: var(--g-elev-3, 0 8px 24px rgba(26,26,24,0.16));
		       font-size: 14px; line-height: 1.4;"
	>
		<div>
			{#if updateFehlgeschlagen}
				{$t('bausteine.hinweis.update_fehlgeschlagen')}
			{:else}
				{#if hinweisText.version !== null}
					<strong data-testid="update-hinweis-titel" style="display: block;"
						>{$t('neuigkeiten.hinweis.titel', { version: hinweisText.version })}</strong
					>
				{/if}
				<span data-testid="update-hinweis-satz" style="display: block;">{hinweisText.satz}</span>
				{#if hinweisText.punkte.length > 0}
					{#if mehrOffen}
						<ul data-testid="update-hinweis-punkte" style="margin: 6px 0 0; padding-left: 18px;">
							{#each hinweisText.punkte as punkt}
								<li>{punkt}</li>
							{/each}
						</ul>
					{/if}
					<button
						type="button"
						data-testid="update-hinweis-mehr"
						aria-expanded={mehrOffen}
						onclick={() => (mehrOffen = !mehrOffen)}
						style="background: transparent; border: none; color: inherit; font-size: 13px;
						       text-decoration: underline; cursor: pointer; min-height: 44px; padding: 0;"
					>{mehrOffen ? $t('neuigkeiten.hinweis.weniger') : $t('neuigkeiten.hinweis.mehr')}</button>
				{/if}
				<span style="display: block; opacity: 0.8;">{$t('bausteine.hinweis.update_verfuegbar')}</span>
			{/if}
		</div>
		<div style="display: flex; align-items: center; gap: 16px; justify-content: flex-end;">
			<button
				type="button"
				onclick={updateSpaeterKlicken}
				style="background: transparent; border: none; color: inherit; font-size: 13px;
				       font-weight: 600; text-transform: uppercase; letter-spacing: 0.06em;
				       font-family: var(--g-font-data); cursor: pointer; min-height: 44px; padding: 0 4px;"
			>{$t('bausteine.hinweis.spaeter')}</button>
			<button
				type="button"
				onclick={updateAnwenden}
				style="background: var(--g-paper, #f6f4ee); border: none; color: var(--g-ink, #1a1a18);
				       font-size: 13px; font-weight: 600; text-transform: uppercase;
				       letter-spacing: 0.06em; font-family: var(--g-font-data); cursor: pointer;
				       min-height: 44px; padding: 0 16px; border-radius: var(--g-radius-md, 0.5rem);"
			>{$t('bausteine.hinweis.aktualisieren')}</button>
		</div>
	</div>
{/if}

<!-- Issue #4151 — einmaliges „Aktualisiert“ nach einem Update ohne Hinweis (Rang 2 nach BED-02). -->
{#if systemhinweis === 'aktualisiert' && hinweiseErlaubt}
	<div
		data-testid="aktualisiert-hinweis"
		role="status"
		style="position: fixed; left: 16px; right: 16px; bottom: calc(var(--g-nav-clearance) + var(--g-s-3)); z-index: 59;
		       display: flex; flex-direction: column; gap: 10px; padding: 12px 16px;
		       border-radius: var(--g-radius-lg); background: var(--g-ink);
		       color: var(--g-paper); box-shadow: var(--g-elev-3);
		       font-size: 14px; line-height: 1.4;"
	>
		<div>
			<strong data-testid="aktualisiert-titel" style="display: block;"
				>{$t('neuigkeiten.aktualisiert.titel', { version: aktuelleVersion()?.nummer ?? 0 })}</strong
			>
			<span data-testid="aktualisiert-satz" style="display: block;">{zusammenfassung(aktualisiertNeue, $locale)}</span>
		</div>
		<div style="display: flex; align-items: center; gap: 16px; justify-content: flex-end;">
			<button
				type="button"
				data-testid="aktualisiert-ok"
				onclick={aktualisiertBestaetigen}
				style="background: var(--g-paper); border: none; color: var(--g-ink);
				       font-size: 13px; font-weight: 600; text-transform: uppercase;
				       letter-spacing: 0.06em; font-family: var(--g-font-data); cursor: pointer;
				       min-height: 44px; padding: 0 16px; border-radius: var(--g-radius-md);"
			>{$t('neuigkeiten.aktualisiert.ok')}</button>
		</div>
	</div>
{/if}

{#if systemhinweis === 'ios' && hinweiseErlaubt}
	<!-- z-index 59 (Issue #2370): unter dem Sheet-Backdrop (60), ueber der
	     bottom-shell (50). Vorher 61 — lag ueber dem Konto-Sheet-Panel. -->
	<div
		data-testid="ios-install-hint"
		role="status"
		style="position: fixed; left: 16px; right: 16px; bottom: calc(var(--g-nav-clearance) + var(--g-s-3)); z-index: 59;
		       display: flex; align-items: center; gap: 12px; padding: 12px 16px;
		       border-radius: var(--g-radius-lg, 0.75rem); background: var(--g-ink, #1a1a18);
		       color: var(--g-paper, #f6f4ee); box-shadow: var(--g-elev-3, 0 8px 24px rgba(26,26,24,0.16));
		       font-size: 14px; line-height: 1.4;"
	>
		<div style="flex: 1; min-width: 0;">
			{$t('bausteine.hinweis.ios')}
		</div>
		<button
			type="button"
			onclick={iosHinweisSchliessen}
			style="background: transparent; border: none; color: inherit; font-size: 13px;
			       font-weight: 600; text-transform: uppercase; letter-spacing: 0.06em;
			       font-family: var(--g-font-data); cursor: pointer; min-height: 44px; padding: 0 4px;"
		>{$t('bausteine.hinweis.schliessen')}</button>
	</div>
{/if}

<!-- Issue #2248 — Passkey-Angebot nach der Passwort-Anmeldung. Gleiche Bauart
     wie der iOS-Hinweis daneben, aber mit ZWEI Aktionen; der Toast-Baustein
     kennt nur eine. -->
{#if systemhinweis === 'passkey' && hinweiseErlaubt}
	<div
		data-testid="passkey-angebot"
		role="status"
		style="position: fixed; left: 16px; right: 16px; bottom: calc(var(--g-nav-clearance) + var(--g-s-3)); z-index: 59;
		       display: flex; flex-direction: column; gap: 10px; padding: 12px 16px;
		       border-radius: var(--g-radius-lg, 0.75rem); background: var(--g-ink, #1a1a18);
		       color: var(--g-paper, #f6f4ee); box-shadow: var(--g-elev-3, 0 8px 24px rgba(26,26,24,0.16));
		       font-size: 14px; line-height: 1.4;"
	>
		<div>
			{$t('bausteine.hinweis.passkey')}
		</div>
		{#if passkeyAngebotFehler}
			<div data-testid="passkey-angebot-fehler" role="alert">{passkeyAngebotFehler}</div>
		{/if}
		<div style="display: flex; align-items: center; gap: 16px; justify-content: flex-end;">
			<button
				type="button"
				onclick={passkeyAngebotAbweisen}
				style="background: transparent; border: none; color: inherit; font-size: 13px;
				       font-weight: 600; text-transform: uppercase; letter-spacing: 0.06em;
				       font-family: var(--g-font-data); cursor: pointer; min-height: 44px; padding: 0 4px;"
			>{$t('bausteine.hinweis.nicht_jetzt')}</button>
			<button
				type="button"
				onclick={passkeyAngebotEinrichten}
				style="background: var(--g-paper, #f6f4ee); border: none; color: var(--g-ink, #1a1a18);
				       font-size: 13px; font-weight: 600; text-transform: uppercase;
				       letter-spacing: 0.06em; font-family: var(--g-font-data); cursor: pointer;
				       min-height: 44px; padding: 0 16px; border-radius: var(--g-radius-md, 0.5rem);"
			>{$t('bausteine.hinweis.einrichten')}</button>
		</div>
	</div>
{/if}
