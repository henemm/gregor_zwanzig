// Issue #2961 — "Erneut versuchen" der Offline-Seite ohne Inline-Handler.
// Liegt in static/, wird damit als Programmdatei im Gerätespeicher abgelegt
// und steht ohne Netz zur Verfuegung (wie offline.html selbst).
//
// Issue #4128 (PWA-07) — „Kein Netz“ zweisprachig: auf einem nicht deutschen
// Geraet werden Titel und Texte englisch gesetzt (samt `lang`). Der Ausgangswert
// `<html lang="de">` bleibt in der Datei; ihn liest der Service Worker fuer die
// Liste der vorgehaltenen Ansichten (standDokument.ts, offlineListe).
(function () {
	var EN = {
		seitentitel: 'No connection — Gregor Zwanzig',
		titel: 'No connection',
		text: 'Your device has no connection right now. The app is stored on your device; content returns as soon as you have signal again.',
		hinweis: 'Alerts cannot be fetched without a connection. Missing here does not mean “no warning” — it means “not checked”.',
		knopf: 'Try again'
	};
	var deutsch = true;
	try {
		deutsch = String(navigator.language || '').toLowerCase().indexOf('de') === 0;
	} catch (e) {
		deutsch = true;
	}
	if (!deutsch) {
		document.documentElement.setAttribute('lang', 'en');
		document.title = EN.seitentitel;
		var stellen = document.querySelectorAll('[data-gz-text]');
		for (var i = 0; i < stellen.length; i++) {
			var schluessel = stellen[i].getAttribute('data-gz-text');
			if (EN[schluessel]) stellen[i].textContent = EN[schluessel];
		}
	}

	var knopf = document.querySelector('[data-gz-erneut]');
	if (!knopf) return;
	knopf.addEventListener('click', function () {
		location.reload();
	});
})();
