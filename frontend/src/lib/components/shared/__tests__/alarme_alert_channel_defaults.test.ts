// Issue #1258 AC-11 / #1745 AC-2, AC-3: Vorbelegung und Bestandserkennung der vier Alarm-Kanaele
// (`resolveAlertChannels`). Reihenfolge und Warnhinweis des alten AlertChannelPicker sind mit ihm
// entfallen (#3969).
// Spec: docs/specs/modules/issue_1258_alarme_tab_official_warnings.md (AC-11),
//       docs/specs/modules/fix_1745_a_alarm_kanal_premium_sms_ui.md
//
// Ausführen:
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types --test \
//     src/lib/components/shared/__tests__/alarme_alert_channel_defaults.test.ts

import { test } from 'node:test';
import assert from 'node:assert/strict';

import { resolveAlertChannels } from '../alarme-tab/alertChannelState.ts';

test('#1258 AC-11 / #1745 AC-2: resolveAlertChannels(undefined) liefert Neuanlage-Default TG/E-Mail an, SMS aus (#2518)', () => {
	const state = resolveAlertChannels(undefined);
	assert.deepEqual(state, { telegram: true, sms: false, email: true, premium_sms: false });
});

test('#1258 AC-11: resolveAlertChannels(null) liefert denselben Default wie undefined', () => {
	assert.deepEqual(resolveAlertChannels(null), {
		telegram: true,
		sms: false,
		email: true,
		premium_sms: false
	});
});

test('#1258 AC-11: resolveAlertChannels mit Bestand {email:true, telegram:false, sms:false} bleibt unangetastet (kein Default-Overwrite)', () => {
	const state = resolveAlertChannels({ email: true, telegram: false, sms: false });
	assert.deepEqual(state, { telegram: false, sms: false, email: true, premium_sms: false });
});

test('#1258 AC-11: resolveAlertChannels mit teilweisem Bestand füllt fehlende Keys mit false (nicht mit Default)', () => {
	// Nur telegram im Bestand bekannt -> sms/email fehlen im Objekt und müssen
	// false werden, NICHT der Neuanlage-Default (kein stiller Kanal-Wechsel,
	// AC-15 verlangt spätere Ist-Zustand-Rekonstruktion, keine Defaults).
	const state = resolveAlertChannels({ telegram: true });
	assert.deepEqual(state, { telegram: true, sms: false, email: false, premium_sms: false });
});

// ─────────────────────────────────────────────────────────────────────────────
// #1745 AC-2 — Neuanlage-Default: Premium-SMS ist AUS (D1, Kostenkanal).
// ROT HEUTE: resolveAlertChannels(undefined).premium_sms ist `undefined`
// (NEW_ENTITY_DEFAULT kennt das Feld nicht).
// Mutation (Spec): NEW_ENTITY_DEFAULT.premium_sms auf `true` gesetzt.
// ─────────────────────────────────────────────────────────────────────────────
test('#1745 AC-2: neuanlage_default_premium_sms_aus', () => {
	const state = resolveAlertChannels(undefined);
	assert.strictEqual(
		state.premium_sms,
		false,
		'Premium-SMS ist ein Kostenkanal (Satelliten-SMS) und muss beim Anlegen ausdrücklich ' +
			`angehakt werden — erhalten: ${JSON.stringify(state)}`
	);
	// Gegenprobe an derselben Stelle: Telegram/SMS bleiben unverändert AN, der
	// vierte Kanal darf den Design-Default der drei Bestandskanäle nicht kippen.
	assert.strictEqual(state.telegram, true);
	assert.strictEqual(state.sms, false);
	assert.strictEqual(state.email, true);
});

// ─────────────────────────────────────────────────────────────────────────────
// #1745 AC-3 — Bestand mit AUSSCHLIESSLICH Premium-SMS wird als Bestand erkannt
// (Landmine 2: hasAnyExplicitChannelValue() prüft heute nur drei Felder).
// ROT HEUTE: `{premium_sms:true}` gilt als „kein Bestand" → Neuanlage-Default
// {telegram:true, sms:true, email:false} überschreibt die Nutzer-Einstellung.
// Mutation (Spec): hasAnyExplicitChannelValue() bleibt bei der Drei-Felder-Prüfung.
// ─────────────────────────────────────────────────────────────────────────────
test('#1745 AC-3: bestand_nur_premium_sms_wird_erkannt', () => {
	const state = resolveAlertChannels({ premium_sms: true } as Record<string, boolean>);
	assert.deepEqual(
		state,
		{ telegram: false, sms: false, email: false, premium_sms: true },
		'Ein Bestand, der NUR beim vierten Kanal einen expliziten Wert trägt, darf nicht vom ' +
			'Neuanlage-Default überschrieben werden (dieselbe Fehlerklasse wie Adversary ' +
			'Fix-Loop 1/F001 für die drei Bestandskanäle).'
	);
});

test('#1745 AC-3 (Gegenprobe): {premium_sms:false} ist ebenfalls ein expliziter Bestand, kein Default-Fall', () => {
	// `false` ist ein echter, gesetzter Wert — die Weiche darf nicht auf
	// Wahrheitswert, sondern muss auf `typeof === 'boolean'` prüfen.
	assert.deepEqual(resolveAlertChannels({ premium_sms: false } as Record<string, boolean>), {
		telegram: false,
		sms: false,
		email: false,
		premium_sms: false
	});
});

// Adversary Fix-Loop 1, F001: ein Bestands-Objekt OHNE einen einzigen
// explizit gesetzten boolean-Wert (leeres Objekt oder nur undefined-Werte)
// ist kein echter Bestand — muss wie undefined behandelt werden (Default),
// sonst Foot-Gun fuer die S3-Bestand-Rekonstruktion (versehentlich `{}`
// statt `undefined` uebergeben wuerde sonst "alles aus" + Warnhinweis ergeben).
test('#1258 AC-11/F001: resolveAlertChannels({}) liefert den Neuanlage-Default (kein "alles aus")', () => {
	assert.deepEqual(resolveAlertChannels({}), {
		telegram: true,
		sms: false,
		email: true,
		premium_sms: false
	});
});

test('#1258 AC-11/F001: resolveAlertChannels({telegram: undefined}) liefert den Neuanlage-Default (kein explizit gesetzter Wert)', () => {
	assert.deepEqual(resolveAlertChannels({ telegram: undefined }), {
		telegram: true,
		sms: false,
		email: true,
		premium_sms: false
	});
});

test('#1258 AC-11/F001 (#1745): resolveAlertChannels({premium_sms: undefined}) liefert ebenfalls den Neuanlage-Default', () => {
	assert.deepEqual(
		resolveAlertChannels({ premium_sms: undefined } as Record<string, boolean | undefined>),
		{ telegram: true, sms: false, email: true, premium_sms: false }
	);
});
