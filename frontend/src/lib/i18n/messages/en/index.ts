// Issue #2647 (i18n S2) — vereinigt alle Bereichsdateien (en) zu EINER flachen Karte.
// Migrationspakete fassen nur ihre eigene Bereichsdatei an; diese Liste ist vollstaendig.
import start from './start.json' with { type: 'json' };
import auth from './auth.json' with { type: 'json' };
import nav from './nav.json' with { type: 'json' };
import home from './home.json' with { type: 'json' };
import listen from './listen.json' with { type: 'json' };
import konto from './konto.json' with { type: 'json' };
import admin from './admin.json' with { type: 'json' };
import wertebereiche from './wertebereiche.json' with { type: 'json' };
import versand from './versand.json' with { type: 'json' };
import alarme from './alarme.json' with { type: 'json' };
import layout from './layout.json' with { type: 'json' };
import trip from './trip.json' with { type: 'json' };
import vergleich from './vergleich.json' with { type: 'json' };
import aktionen from './aktionen.json' with { type: 'json' };
import bausteine from './bausteine.json' with { type: 'json' };
import fehler from './fehler.json' with { type: 'json' };
import hilfe from './hilfe.json' with { type: 'json' };
import wetter from './wetter.json' with { type: 'json' };
// Issue #2795 S3b Teilschritt 1b: Reiter Zustellung.
import zustellung from './zustellung.json' with { type: 'json' };
// Issue #3319 / #3320: oeffentliche Funktionsuebersicht und Level-Tabelle (funktionen.*, level.*).
import funktionen from './funktionen.json' with { type: 'json' };
// Issue #3440: Menü „Test schicken ▾“ im Hub-Kopf (test_schicken.*).
import test_schicken from './test_schicken.json' with { type: 'json' };
// Issue #4133: oeffentliche Datenschutzseite /datenschutz (datenschutz.*).
import datenschutz from './datenschutz.json' with { type: 'json' };
// Issue #4148: „Was ist neu“, je Neuerung ein Eintrag (neuigkeiten.<n>.*).
import neuigkeiten from './neuigkeiten.json' with { type: 'json' };
// Issue #4132 (PWA-19): Karte „Mit Claude verbinden“ im Konto (claude.verbinden.*).
import claude from './claude.json' with { type: 'json' };

export const en: Record<string, string> = {
	...start,
	...auth,
	...nav,
	...home,
	...listen,
	...konto,
	...admin,
	...wertebereiche,
	...versand,
	...alarme,
	...layout,
	...trip,
	...vergleich,
	...aktionen,
	...bausteine,
	...fehler,
	...hilfe,
	...wetter,
	...zustellung,
	...funktionen,
	...test_schicken,
	...datenschutz,
	...neuigkeiten,
	...claude
};
