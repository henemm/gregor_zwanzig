// Issue #3969 — umgezogen aus dem Test des geloeschten Alarme-Bausteins (compare_alarme_wertprops,
// Befunde F001/F003 aus #2276 S6c), jetzt direkt an der erhaltenen Speicherstelle
// `shared/alarmeVergleichSpeicherung.ts` (#3094), ohne Komponente.
//
//   * Messgrundlage: der Alarm-Snapshot fuehrt genau elf Felder.
//   * Frische: `alarmZustandsBruecke()` liest JEDES Feld bei JEDEM Zugriff neu; ein eingefrorenes
//     Feld wuerde ab der ersten Aenderung lautlos nicht mehr gespeichert.
//   * Diff-Gate: jede Feldaenderung plant ueber die Bruecke genau einen Speichervorgang.
//   * Rollback: `rollbackAlarmSnapshot()` bedient dieselben Felder wie der Snapshot.
//
//   cd frontend && npm test -- src/lib/components/shared/__tests__/alarm_zustandsbruecke_frische_3969.test.ts

import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import {
	alarmSnapshotAus,
	alarmZustandsBruecke,
	erstelleAlarmeVergleichSpeicherung,
	rollbackAlarmSnapshot
} from '../alarmeVergleichSpeicherung.ts';

type Felder = Record<string, unknown>;

/** Eingefrorene Maechtigkeit: die Schleifen unten duerfen nicht still ueber weniger Felder laufen. */
const SNAPSHOT_FELDER_SOLL = 11;

/** Je Snapshot-Feld: Name der Wertprop, Ausgangswert, abweichender Wert. */
const FELDER: Record<string, { prop: string; alt: unknown; neu: unknown }> = {
	officialAlertsEnabled: { prop: 'amtlicheWarnungenImBericht', alt: true, neu: false },
	officialWarningsEnabled: { prop: 'officialWarningsEnabled', alt: true, neu: false },
	radarAlertEnabled: { prop: 'radarAlertEnabled', alt: false, neu: true },
	metricAlertLevels: { prop: 'metricAlertLevels', alt: { wind_gust: 'standard' }, neu: { wind_gust: 'sensibel' } },
	alertCooldownMinutes: { prop: 'cooldownMinutes', alt: 30, neu: 45 },
	alertQuietFrom: { prop: 'quietFrom', alt: '22:00', neu: '23:00' },
	alertQuietTo: { prop: 'quietTo', alt: '07:00', neu: '06:00' },
	telegramStyle: { prop: 'telegramStyle', alt: 'rich', neu: 'kurzform' },
	channelThresholds: { prop: 'channelThresholds', alt: { telegram: 'MODERATE' }, neu: { telegram: 'HIGH' } },
	channels: {
		prop: 'channels',
		alt: { email: true, telegram: true, sms: false, premium_sms: false },
		neu: { email: true, telegram: false, sms: true, premium_sms: true }
	},
	// Gleicher Schluessel, andere Wahl: ein NEUER Schluessel ginge beim Rollback bewusst als `null` zurueck.
	alertMetricChannels: {
		prop: 'alertMetricChannels',
		alt: { gust: { email: true, telegram: false, sms: false, premium_sms: false } },
		neu: { gust: { email: false, telegram: true, sms: false, premium_sms: false } }
	}
};

const stand = (schluessel: 'alt' | 'neu'): Felder =>
	Object.fromEntries(Object.entries(FELDER).map(([feld, f]) => [feld, structuredClone(f[schluessel])]));

/** Wertprops wie ein Halter des Zustands sie fuehrt, dazu die echte Bruecke darueber. */
function mitBruecke() {
	const werte: Felder = Object.fromEntries(Object.values(FELDER).map((f) => [f.prop, structuredClone(f.alt)]));
	return { werte, bruecke: alarmZustandsBruecke(() => werte) };
}

const schnappschuss = (quelle: unknown): Felder => alarmSnapshotAus(quelle as never) as unknown as Felder;

describe('#3969 Alarm-Speicherstelle des Ortsvergleichs: Frische, Diff-Gate, Rollback', () => {
	test('Messgrundlage: der Snapshot fuehrt genau die elf zugeordneten Felder', () => {
		const felder = Object.keys(schnappschuss(stand('alt'))).sort();
		assert.equal(felder.length, SNAPSHOT_FELDER_SOLL, `gefunden: ${felder.join(', ')}`);
		assert.deepEqual(Object.keys(FELDER).sort(), felder);
	});

	for (const [feld, { prop, alt, neu }] of Object.entries(FELDER)) {
		test(`${feld}: eine Aenderung zwischen zwei Lesungen erreicht den Alarmstand`, () => {
			const { werte, bruecke } = mitBruecke();
			assert.deepEqual(schnappschuss(bruecke)[feld], alt, `Prop ${prop} wird nicht als ${feld} gelesen`);
			werte[prop] = neu;
			assert.deepEqual(schnappschuss(bruecke)[feld], neu, `zweite Lesung von ${feld} liefert den alten Stand`);
		});

		test(`${feld}: die Aenderung plant genau einen Speichervorgang`, () => {
			const { werte, bruecke } = mitBruecke();
			const geplant: unknown[] = [];
			const speicherung = erstelleAlarmeVergleichSpeicherung({
				client: { put: async () => ({}) } as never,
				zustand: bruecke,
				preset: () => ({ id: 'p1', name: 'x', location_ids: [], display_config: {} }) as never,
				enqueueHubWrite: (fn) => fn(),
				onCompareUpdate: () => {},
				saveController: { schedule: (fn: unknown) => geplant.push(fn), cancel: () => {}, markPristine: () => {} } as never
			});
			speicherung.aenderungMelden();
			assert.equal(geplant.length, 0, 'ohne Aenderung darf nichts eingeplant werden');
			werte[prop] = neu;
			speicherung.aenderungMelden();
			assert.equal(geplant.length, 1, `Aenderung an ${feld} erreicht den Speicherweg nicht`);
		});
	}

	test('der Rollback setzt jedes Snapshot-Feld auf den Stand vor dem Versuch zurueck', () => {
		const vorher = schnappschuss(stand('alt'));
		const versucht = schnappschuss(stand('neu'));
		const ziel: Felder = structuredClone(versucht);
		rollbackAlarmSnapshot(ziel as never, vorher as never, versucht as never);
		assert.deepEqual(ziel, vorher);
	});
});
