// Issue #4128 (PWA-07) — Skript der Seite „Dienst gestört“ (static/stoerung.html).
// Spec: docs/specs/modules/pwa_dienst_gestoert.md, Abschnitt C.
// Liegt in static/, kommt damit als Programmdatei in den Vorab-Speicher und
// steht auch bei einem Ausfall des Dienstes bereit. Kein Inline-Handler.
//
// Neu geladen wird NUR, wenn /api/health mit einer echten 2xx-Antwort
// antwortet. Das Browser-Ereignis `online` allein loest bewusst nichts aus:
// es sagt etwas ueber das Geraet, nicht ueber den Dienst.
(function () {
	var ABSTAND_MS = 15000;
	var ZEITGRENZE_MS = 10000;

	var TEXTE = {
		de: {
			seitentitel: 'Dienst gestört — Gregor Zwanzig',
			titel: 'Dienst gestört',
			text: 'Dein Netz ist in Ordnung, aber Gregor Zwanzig antwortet gerade nicht. Das liegt nicht an dir. Wir fragen automatisch weiter und laden die Seite, sobald der Dienst wieder da ist.',
			hinweis: 'Alarme und Briefings können gerade verzögert sein. Was hier fehlt, heißt nicht „keine Warnung“.',
			knopf: 'Jetzt erneut versuchen',
			status: function (uhr, s) {
				return 'Letzter Versuch ' + uhr + ' · nächster in ' + s + ' s';
			}
		},
		en: {
			seitentitel: 'Service unavailable — Gregor Zwanzig',
			titel: 'Service unavailable',
			text: 'Your connection is fine, but Gregor Zwanzig is not responding right now. It is not your fault. We keep checking and reload as soon as the service is back.',
			hinweis: 'Alerts and briefings may be delayed. Missing here does not mean “no warning”.',
			knopf: 'Try again now',
			status: function (uhr, s) {
				return 'Last try ' + uhr + ' · next in ' + s + ' s';
			}
		}
	};

	var sprache = 'de';
	try {
		var geraet = String(navigator.language || '').toLowerCase();
		if (geraet.indexOf('de') !== 0) sprache = 'en';
	} catch (e) {
		sprache = 'de';
	}
	var t = TEXTE[sprache];

	if (sprache !== 'de') {
		document.documentElement.setAttribute('lang', sprache);
		document.title = t.seitentitel;
		var stellen = document.querySelectorAll('[data-gz-text]');
		for (var i = 0; i < stellen.length; i++) {
			var schluessel = stellen[i].getAttribute('data-gz-text');
			if (t[schluessel]) stellen[i].textContent = t[schluessel];
		}
	}

	var knopf = document.querySelector('[data-gz-erneut]');
	var statusZeile = document.querySelector('[data-gz-status]');

	var letzterVersuch = null;
	var naechsterUm = 0;
	var naechsterTimer = null;

	function zweistellig(n) {
		return n < 10 ? '0' + n : String(n);
	}

	function zeigeStatus() {
		if (!statusZeile || !letzterVersuch) return;
		var uhr = zweistellig(letzterVersuch.getHours()) + ':' + zweistellig(letzterVersuch.getMinutes());
		var rest = Math.max(0, Math.ceil((naechsterUm - Date.now()) / 1000));
		statusZeile.textContent = t.status(uhr, rest);
	}

	function planen() {
		if (naechsterTimer) clearTimeout(naechsterTimer);
		naechsterUm = Date.now() + ABSTAND_MS;
		naechsterTimer = setTimeout(pruefen, ABSTAND_MS);
		zeigeStatus();
	}

	function pruefen() {
		if (naechsterTimer) clearTimeout(naechsterTimer);
		naechsterTimer = null;
		var steuerung = typeof AbortController === 'function' ? new AbortController() : null;
		var grenze = setTimeout(function () {
			if (steuerung) steuerung.abort();
		}, ZEITGRENZE_MS);
		var optionen = { cache: 'no-store' };
		if (steuerung) optionen.signal = steuerung.signal;

		fetch('/api/health', optionen)
			.then(function (antwort) {
				clearTimeout(grenze);
				if (antwort.status >= 200 && antwort.status <= 299) {
					location.reload();
					return;
				}
				nochGestoert();
			})
			.catch(function () {
				// Zeitueberschreitung oder Netzfehler: zaehlt als „noch gestoert“.
				clearTimeout(grenze);
				nochGestoert();
			});
	}

	function nochGestoert() {
		letzterVersuch = new Date();
		planen();
	}

	if (knopf) knopf.addEventListener('click', pruefen);
	setInterval(zeigeStatus, 1000);
	pruefen();
})();
