// Issue #2647 (i18n S2) — AC-5 (Golden): die deutschen Texte sind nach dem
// Umzug in die Bereichsdateien byte-gleich zum Stand vor diesem Paket.
// `fixtures/de_katalog_vor_i18n.json` ist die unveraenderte Kopie der alten
// `messages/de.json` (vor dem Loeschen gesichert). Verglichen wird die
// vereinigte `de`-Karte, die auch die Oberflaeche nutzt, und die deutsche
// Ausgabe von `trFor('de', …)` bzw. `tr(…)` mit Standard-Locale.
// Spec: docs/specs/modules/i18n_s2_frontend_sprachkern_2647.md
//
//   cd frontend && npm test -- src/lib/i18n/__tests__/deutsch_unveraendert.test.ts

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
import { de } from '../messages/de/index.ts';
import { en } from '../messages/en/index.ts';
import { tr, trFor, type MessageKey } from '../index.ts';
import { F5_ANKER } from '../../components/shared/weather-metrics-tab/__tests__/f5KatalogAnker.ts';
import { F9_ANKER } from '../../components/trip-detail/__tests__/f9KatalogAnker.ts';
import { F7_ANKER } from './alarmeKatalogAnker.ts';
import { F10_ANKER } from '../../components/compare/__tests__/f10KatalogAnker.ts';
import { F12_ANKER } from '../../components/__tests__/f12KatalogAnker.ts';
import ZUSTELLUNG_DE from '../messages/de/zustellung.json' with { type: 'json' };
import FUNKTIONEN_DE from '../messages/de/funktionen.json' with { type: 'json' };
import TEST_SCHICKEN_DE from '../messages/de/test_schicken.json' with { type: 'json' };
import DATENSCHUTZ_DE from '../messages/de/datenschutz.json' with { type: 'json' };
import NEUIGKEITEN_DE from '../messages/de/neuigkeiten.json' with { type: 'json' };

const GOLDEN = JSON.parse(
	readFileSync(join(dirname(fileURLToPath(import.meta.url)), 'fixtures', 'de_katalog_vor_i18n.json'), 'utf-8')
) as Record<string, string>;

/** Neue Schluessel dieses Pakets (nicht im Bestand). */
const NEU_IN_S2 = ['aktionen.zeit.vor_minuten.one', 'aktionen.zeit.vor_minuten.other', 'aktionen.zeit.gerade_eben'];
/** #2652 (F3) Cockpit und Listen: Bereiche home.json (home.*) und listen.json. */
const NEU_IN_F3 = [
	'home.cockpit.eyebrow', 'home.cockpit.titel', 'home.cockpit.ausserdem', 'home.cockpit.nebenher.one',
	'home.cockpit.nebenher.other', 'home.cockpit.alle_vergleiche', 'home.cockpit.alle_anzeigen',
	'home.hero.naechster_versand', 'home.hero.kanaele', 'home.hero.schnell_eingreifen',
	'home.hero.schnellaktionen', 'home.hero.oeffnen.trip', 'home.hero.oeffnen.vergleich',
	'home.hero.orte_verglichen.one', 'home.hero.orte_verglichen.other', 'home.kachel.bearbeiten',
	'home.trip.live_tag', 'home.trip.tag_von', 'home.trip.keine_briefings_geplant', 'home.aktion.pausentag',
	'home.aktion.pausentag_ziel', 'home.aktion.metriken', 'home.aktion.metriken_ziel', 'home.aktion.zeitplan',
	'home.aktion.zeitplan_ziel', 'home.aktion.test_briefing', 'home.aktion.eigene_kanaele',
	'home.aktion.orte_bearbeiten', 'home.aktion.orte_ziel', 'home.aktion.ideal_werte', 'home.aktion.ideal_ziel',
	'home.aktion.zeitplan_kanaele_ziel', 'home.aktion.test_vergleich', 'home.alarm.aenderungen.one',
	'home.alarm.aenderungen.other', 'home.alarm.leer', 'home.vergleich.aktiv_automatisch',
	'home.vergleich.zeitplan', 'home.vergleich.versand_automatisch', 'home.zeitplan.taeglich',
	'home.zeitplan.woechentlich', 'home.zeitplan.manuell', 'home.planung.banner', 'home.planung.kein_trip',
	'home.planung.naechster_trip', 'home.planung.setup_fortsetzen', 'home.planung.oeffnen',
	'home.planung.orts_vergleich', 'home.planung.wizard',
	'home.abschnitt.weiter_einrichten', 'home.abschnitt.weiter_titel', 'home.abschnitt.weiter_text',
	'home.abschnitt.schnell_anlegen', 'home.abschnitt.neu_starten', 'home.abschnitt.einrichten',
	'home.abschnitt.archiv', 'home.abschnitt.fruehere_trips', 'home.abschnitt.kein_trip',
	'home.abschnitt.kein_trip_text', 'home.archiv.mehrtages.one', 'home.archiv.mehrtages.other',
	'home.archiv.abgeschlossen.one', 'home.archiv.abgeschlossen.other', 'home.timeline.zuletzt',
	'home.timeline.naechster', 'home.timeline.morgen', 'home.timeline.abend', 'home.tage.heute',
	// #2913 c2: übrige home.tage.* entfernt (einziger Nutzer getDaysLabel entfiel mit dem Zusatz neben der Pill).
	'home.monat.1', 'home.monat.2', 'home.monat.3',
	'home.monat.4', 'home.monat.5', 'home.monat.6', 'home.monat.7', 'home.monat.8', 'home.monat.9',
	'home.monat.10', 'home.monat.11', 'home.monat.12', 'home.monat_kurz.1', 'home.monat_kurz.2',
	'home.monat_kurz.3', 'home.monat_kurz.4', 'home.monat_kurz.5', 'home.monat_kurz.6', 'home.monat_kurz.7',
	'home.monat_kurz.8', 'home.monat_kurz.9', 'home.monat_kurz.10', 'home.monat_kurz.11', 'home.monat_kurz.12',
	'home.zeitraum.tag', 'home.zeitraum.gleicher_monat', 'home.zeitraum.verschiedene_monate',
	'home.zeitraum.verschiedene_jahre', 'home.zeit.heute_um', 'home.zeit.morgen_um', 'home.stand.zeile',
	'home.stand.kurz', 'home.stand.herkunft', 'listen.workspace_anzahl', 'listen.neuer_trip',
	'listen.trips.eyebrow', 'listen.trips.titel', 'listen.trips.intro', 'listen.trips.intro_mobil',
	'listen.vergleiche.eyebrow', 'listen.vergleiche.titel', 'listen.vergleiche.intro',
	'listen.vergleiche.intro_mobil', 'listen.vergleiche.ohne_namen', 'listen.orte.titel', 'listen.orte.neu',
	'listen.orte.leer_titel', 'listen.orte.leer_text', 'listen.orte.hinzufuegen',
	// #3815: listen.orte.wetter und listen.meldung.fehler_wetter_konfiguration mit dem Wetter-Dialog der Orte-Liste entfernt.
	'listen.orte.bearbeiten_titel', 'listen.orte.loeschen_titel', 'listen.orte.loeschen_text',
	'listen.archiv.eyebrow', 'listen.archiv.titel', 'listen.archiv.intro', 'listen.archiv.alle',
	'listen.archiv.vergleiche', 'listen.archiv.wieder_aktivieren', 'listen.archiv.endgueltig_loeschen',
	'listen.archiv.endgueltig_loeschen_frage', 'listen.typ.trip', 'listen.typ.vergleich',
	'listen.suche.platzhalter', 'listen.suche.platzhalter_punkte', 'listen.stat.aktiv', 'listen.stat.geplant',
	'listen.stat.abgeschlossen', 'listen.stat.pausiert', 'listen.stat.drafts', 'listen.status.aktiv',
	'listen.status.geplant', 'listen.status.pausiert', 'listen.status.fertig', 'listen.status.draft',
	'listen.spalte.name', 'listen.spalte.etappen', 'listen.spalte.zeitraum', 'listen.spalte.orte',
	'listen.spalte.profil', 'listen.spalte.kanaele', 'listen.spalte.zeitplan', 'listen.spalte.koordinaten',
	'listen.spalte.hoehe', 'listen.spalte.umfang', 'listen.spalte.archiviert', 'listen.tabelle.aktionen',
	'listen.tabelle.leer', 'listen.leer.trip', 'listen.leer.trip_text', 'listen.leer.trip_suche',
	'listen.leer.vergleich', 'listen.leer.vergleich_suche', 'listen.leer.archiv', 'listen.leer.archiv_suche',
	'listen.zaehler.trips', 'listen.zaehler.vergleiche', 'listen.zaehler.archiv', 'listen.anzahl.etappen.one',
	'listen.anzahl.etappen.other', 'listen.anzahl.orte.one', 'listen.anzahl.orte.other',
	'listen.aktion.briefing_senden', 'listen.aktion.loeschen', 'listen.dialog.trip_loeschen',
	'listen.dialog.vergleich_loeschen', 'listen.dialog.nicht_rueckgaengig', 'listen.dialog.unwiderruflich',
	'listen.meldung.versendet', 'listen.meldung.fehler_pausieren', 'listen.meldung.fehler_loeschen',
	'listen.meldung.fehler_reaktivieren', 'listen.meldung.fehler_speichern',
	'listen.meldung.status_fehlgeschlagen',
	'listen.meldung.loeschen_fehlgeschlagen',
];
/** Neue Schluessel spaeterer Pakete (je Paket ein Eintrag, nur ergaenzen). */
/** #2653 (F4) Konto, Admin, Navigation, Speicher-Anzeige: konto.json, admin.json, nav.json. */
const NEU_IN_F4 = [
	'konto.titel', 'konto.aktion.speichern', 'konto.aktion.loeschen', 'konto.aktion.loeschen_fehlgeschlagen',
	'konto.aktion.test_senden', 'konto.aktion.gesendet', 'konto.aktion.senden_fehlgeschlagen',
	'konto.profil.titel', 'konto.profil.benutzername', 'konto.profil.anzeigename', 'konto.profil.mitglied_seit',
	'konto.profil.gespeichert', 'konto.kanaele.titel', 'konto.kanaele.beschreibung', 'konto.kanaele.mail_label',
	'konto.kanaele.mail_platzhalter', 'konto.adresse.ausstehend', 'konto.adresse.mail_erneut',
	'konto.adresse.mail_verschickt', 'konto.sms.label', 'konto.sms.format_hinweis', 'konto.sms.ausstehend',
	'konto.sms.code_platzhalter', 'konto.sms.code_bestaetigen', 'konto.sms.code_erneut',
	'konto.sms.code_verschickt', 'konto.telegram.verbunden', 'konto.telegram.trennen',
	'konto.telegram.nicht_verbunden', 'konto.telegram.warte', 'konto.telegram.verbinden',
	'konto.kopplung.titel', 'konto.kopplung.beschreibung', 'konto.kopplung.erzeugen', 'konto.kopplung.erneuern',
	'konto.kopplung.einmalig', 'konto.kopplung.erneuern_frage', 'konto.kopplung.bestaetigen',
	'konto.kopplung.fehlgeschlagen', 'konto.passkey.titel', 'konto.passkey.leer', 'konto.passkey.angelegt_am',
	'konto.passkey.zuletzt_verwendet', 'konto.passkey.hinzufuegen', 'konto.passkey.nicht_unterstuetzt',
	'konto.passkey.unbenannt', 'konto.passkey.abgebrochen', 'konto.passkey.angelegt',
	'konto.passkey.anlegen_fehler', 'konto.passkey.entfernt', 'konto.passkey.entfernen_fehler',
	'konto.passkey.loeschen_titel', 'konto.passkey.loeschen_frage', 'konto.passkey.dialog_text',
	'konto.passkey.bezeichnung', 'konto.passkey.warte', 'konto.passkey.anlegen', 'konto.passwort.titel',
	'konto.passwort.aktuell', 'konto.passwort.neu', 'konto.passwort.neu_bestaetigen', 'konto.passwort.ungleich',
	'konto.passwort.geaendert', 'konto.passwort.falsch', 'konto.passwort.fehlgeschlagen',
	'konto.wetter_profile.titel', 'konto.wetter_profile.beschreibung', 'konto.wetter_profile.leer',
	'konto.wetter_profile.standard', 'konto.wetter_profile.umbenennen',
	'konto.wetter_profile.umbenennen_fehler', 'konto.wetter_profile.loeschen_titel',
	'konto.wetter_profile.loeschen_frage', 'konto.metriken.one', 'konto.metriken.other', 'konto.reports.titel',
	'konto.reports.nicht_verfuegbar', 'konto.reports.naechste_pruefung', 'konto.reports.zuletzt',
	'konto.reports.lauf_fehlgeschlagen', 'konto.reports.lauf_fehlgeschlagen_mit', 'konto.reports.keine',
	'konto.job.trip_checks', 'konto.zeit.vor_stunden.one', 'konto.zeit.vor_stunden.other',
	'konto.zeit.vor_tagen.one', 'konto.zeit.vor_tagen.other', 'konto.account.titel', 'konto.level.titel',
	'konto.level.wechsel_titel', 'konto.level.ausstehend', 'konto.level.nicht_benachrichtigt',
	'konto.level.wird_gesendet', 'konto.level.antrag_stellen', 'konto.level.antrag_gesendet',
	'konto.level.bereits_aktiv', 'konto.level.ungueltig', 'konto.level.antrag_fehlgeschlagen',
	'konto.menge.aktive_trips', 'konto.menge.aktive_vergleiche', 'konto.menge.locations', 'konto.menge.von',
	'konto.kontingent.titel', 'konto.kontingent.antworten_zeile',
	'konto.kontingent.davon', 'konto.benachrichtigung.titel', 'konto.benachrichtigung.keine',
	'konto.benachrichtigung.einrichten', 'konto.modelle.titel', 'konto.modelle.keine', 'konto.modelle.anlegen',
	'konto.status.titel', 'konto.status.nicht_erreichbar', 'konto.status.laeuft', 'konto.status.eingeschraenkt',
	'konto.templates.titel', 'konto.templates.beschreibung', 'konto.templates.keine', 'konto.anmeldungen.titel',
	'konto.anmeldungen.text', 'konto.anmeldungen.alle_abmelden', 'konto.anmeldungen.dialog_text',
	'konto.anmeldungen.fehlgeschlagen', 'konto.daten.titel', 'konto.daten.text', 'konto.daten.wird_erstellt',
	'konto.daten.herunterladen', 'konto.daten.fehlgeschlagen', 'konto.loeschen.zone_titel',
	'konto.loeschen.zone_text', 'konto.loeschen.titel', 'konto.loeschen.frage_mit_passwort',
	'konto.loeschen.frage_ohne_passwort', 'konto.loeschen.passwort', 'konto.loeschen.code_senden',
	'konto.loeschen.code_verschickt', 'konto.loeschen.code', 'konto.loeschen.code_versand_fehlgeschlagen',
	'konto.fehler.reauth_required', 'konto.fehler.wrong_password', 'konto.fehler.loeschcode_ungueltig',
	'konto.fehler.zu_viele_versuche', 'konto.fehler.mail_failed', 'konto.fehler.email_taken',
	'konto.fehler.invalid_sms_number', 'konto.fehler.invalid_code', 'konto.fehler.code_expired',
	'konto.fehler.sms_not_allowed', 'konto.fehler.no_number', 'konto.fehler.rate_limit_exceeded',
	'konto.fehler.speichern_fehlgeschlagen', 'admin.kopf.eyebrow', 'admin.kopf.sub', 'admin.einladung.titel',
	'admin.einladung.notiz', 'admin.einladung.erstellen', 'admin.einladung.kopiert',
	'admin.einladung.link_kopieren', 'admin.einladung.nur_jetzt', 'admin.einladung.ohne_notiz',
	'admin.einladung.erstellt', 'admin.einladung.widerrufen', 'admin.einladung.status_offen',
	'admin.einladung.status_benutzt', 'admin.einladung.status_widerrufen', 'admin.einladung.widerrufen_titel',
	'admin.einladung.widerrufen_text', 'admin.nutzer.testnutzer', 'admin.nutzer.gesperrt', 'admin.nutzer.tier',
	'admin.nutzer.offener_antrag', 'admin.nutzer.seit', 'admin.nutzer.letzter_report', 'admin.nutzer.kein_lauf',
	'admin.nutzer.verbrauch', 'admin.nutzer.tier_von', 'admin.nutzer.entsperren', 'admin.nutzer.sperren',
	'admin.nutzer.sperren_titel', 'admin.nutzer.sperren_text', 'admin.fehler.keine_berechtigung',
	'admin.fehler.nutzer_nicht_gefunden', 'admin.fehler.selbst_sperren', 'admin.fehler.ungueltig',
	'admin.fehler.fehlgeschlagen', 'admin.fehler.einladung_nicht_gefunden', 'admin.fehler.einladung_benutzt',
	'admin.fehler.einladung_ungueltig', 'nav.hauptmenue.startseite', 'nav.hauptmenue.meine_trips',
	'nav.hauptmenue.vergleich', 'nav.hauptmenue.archiv', 'nav.admin', 'nav.konto', 'nav.system_status',
	'nav.hell', 'nav.dunkel', 'nav.abmelden', 'nav.unten.uebersicht', 'nav.unten.vergleich',
	'nav.konto_sheet.kanaele_empfaenger', 'nav.konto_sheet.einstellungen', 'nav.konto_sheet.dunkles_design',
	'nav.konto_sheet.datenexport', 'nav.konto_sheet.schliessen', 'nav.gespeichert',
	'nav.nicht_gespeichert', 'nav.speichere', 'nav.nochmal_speichern', 'nav.konflikt', 'nav.speicherfehler',
	'nav.speicherfehler_mit'
];
/** #2655 (F6) Versand-Reiter: versand.json (telegram_kurzstil.checkbox entfallen mit #3969). */
// #3385: versand.kanaele.*, versand.kanal.*, versand.briefing.*, versand.zeitplan.*,
// versand.laufzeit.* und versand.naechstes.titel entfallen mit den geloeschten Bausteinen.
const NEU_IN_F6 = [
	'versand.status.nicht_verbunden', 'versand.status.bestaetigt', 'versand.status.nicht_bestaetigt',
	'versand.status.verbunden', 'versand.status.hinterlegt', 'versand.status.eingetragen_unbestaetigt',
	'versand.premium_sms.nicht_verfuegbar', 'versand.premium_sms.hinweis.nicht_verfuegbar',
	'versand.premium_sms.gelernt', 'versand.premium_sms.hinweis.gelernt', 'versand.premium_sms.verfallen',
	'versand.premium_sms.hinweis.verfallen', 'versand.premium_sms.hinweis.nie_gemeldet',
	'versand.premium_sms.zuletzt_gemeldet',
	'versand.naechstes.pausiert', 'versand.naechstes.pausiert_bis', 'versand.naechstes.beendet.route',
	'versand.naechstes.beendet.vergleich', 'versand.naechstes.grund.manual', 'versand.naechstes.grund.disabled',
	'versand.naechstes.grund.none', 'versand.naechstes.uebersprungen', 'versand.naechstes.nachgeholt',
	'versand.wochentag.0', 'versand.wochentag.1', 'versand.wochentag.2', 'versand.wochentag.3',
	'versand.wochentag.4', 'versand.wochentag.5', 'versand.wochentag.6', 'versand.ziel.unbekannt',
	'versand.ziel.keine_adresse', 'versand.ziel.unbestaetigt', 'versand.ziel.geht_an'
];
/** #2654 (F5) Wertebereiche-Reiter: alle Schluessel von wertebereiche.json (feste Anker-Tabelle). */
const NEU_IN_F5 = F5_ANKER.map(([k]) => k);
/** #2657 (F8) Layout-Reiter, Korridor-Editor, Ausgabe-Layout, Mail-Inhalt, GPX: Bereich layout.json. */
const NEU_IN_F8 = [
	// #3366: layout.tab.eyebrow und layout.kappung.schnittlinie_route/_vergleich entfallen mit
	// LayoutTab/LTCutLine (Waisen, geloescht).
	'layout.kappung.zeigt_alles', 'layout.kappung.zeichen',
	'layout.kappung.anzahl_passt', 'layout.kappung.anzahl_zu_breit', 'layout.kappung.spalten_passt.one',
	'layout.kappung.spalten_passt.other', 'layout.kappung.spalten_zu_breit.one',
	'layout.kappung.spalten_zu_breit.other', 'layout.hinweis.kanal_abwahl',
	// #2794 S3a Teil-PR 4a: layout.korridor.* (Korridor-Editor) mit der Oberflaeche entfernt.
	// #4020 C2: die Zeilennamen und Hinweise des toten Trip-Korridors entfallen samt Route-Teil.
	'layout.profil_metrik.snow_depth_cm', 'layout.profil_metrik.snow_new_sum_cm',
	'layout.profil_metrik.sunny_hours_h', 'layout.profil_metrik.wind_max_kmh',
	'layout.profil_metrik.cloud_avg_pct', 'layout.profil_metrik.visibility_min_m',
	'layout.profil_metrik.precip_sum_mm', 'layout.profil_metrik.thunder_level_max',
	'layout.profil_metrik.uv_index_max', 'layout.profil_metrik.temp_max_c',
	// #3297/#3020: layout.ausblick.* und layout.mail_inhalt.titel/format/ausfuehrlich/kompakt/kompakt_hinweis
	// entfallen mit OutlookLayoutControls/MailInhaltCard (geloescht). #3155: layout.mail_inhalt.ausblick/_text
	// entfallen. #4020 B1: die 12 Bausteintexte layout.mail_inhalt.* entfallen mit mailInhaltKonstanten.ts.
	'layout.gpx.titel', 'layout.gpx.import_titel',
	'layout.gpx.import_text', 'layout.gpx.datei', 'layout.gpx.datum', 'layout.gpx.startzeit',
	'layout.gpx.hochladen', 'layout.gpx.wird_hochgeladen', 'layout.gpx.vorschau', 'layout.gpx.spalte_name',
	'layout.gpx.spalte_lat', 'layout.gpx.spalte_lon', 'layout.gpx.spalte_hoehe', 'layout.gpx.spalte_zeitfenster',
	'layout.gpx.als_trip_speichern', 'layout.gpx.wird_gespeichert', 'layout.gpx.trip_name',
	'layout.gpx.trip_name_eingeben', 'layout.gpx.gespeichert', 'layout.gpx.zu_den_trips',
	'layout.gpx.fehler_keine_datei', 'layout.gpx.fehler_zu_gross', 'layout.gpx.fehler_nur_gpx',
	'layout.gpx.fehler_hochladen', 'layout.gpx.fehler_name', 'layout.gpx.fehler_speichern'
];
/** #2658 (F9) Trip-Flaechen: neue Schluessel aktionen.*, trip.*, vergleich.anlegen.* (feste Anker-Tabelle). */
const NEU_IN_F9 = F9_ANKER.map(([k]) => k);
/** #2656 (F7): alle Schluessel von alarme.json (feste Anker-Tabelle). */
const NEU_IN_F7 = F7_ANKER.map(([k]) => k);
/** #2659 (F10) Ortsvergleich-Flaechen: vergleich.* und aktionen.uebersicht.* (feste Anker-Tabelle). */
const NEU_IN_F10 = F10_ANKER.map(([k]) => k);
/** #2661 (F12) letzte Allowlist-Dateien: bausteine.marke/footer/hinweis.*, listen.orte.form/metriken.* (feste Anker-Tabelle). */
const NEU_IN_F12 = F12_ANKER.map(([k]) => k);
/** #2764 (F13) AUSDRUCK_OFFEN: Name-Rueckfall der Karte (wertebereiche.symbolzeile.* stehen in F5_ANKER). */
const NEU_IN_F13 = ['bausteine.karte.ohne_namen'];
const NEU_IN_FOLGEPAKETEN = [
	// #3791 Offline-Sperrtexte aus dem Katalog (statt fest in offlineGate.ts)
	'bausteine.offline.hint_aus_speicher',
	'bausteine.offline.hint_netz_weg',
	'bausteine.offline.kurz_aus_speicher',
	'bausteine.offline.kurz_netz_weg',
	// #3653 SMS-Antworten auf Befehle (SMS-Befehlseingang #3652)
	'konto.kontingent.sms_antworten_zeile',
	// #2966 Warnung im Reiter Wetter als zwei Absätze (Satz 1 | Sätze 2 und 3, Wortlaut unverändert)
	'wetter.kopf.fehler_verbindung',
	// #3047 R8 (AC-24): Orts-Vergleich-Telegram — alle Zeilen, ab Platz 8 zweite Zeile je Ort.
	// #3385: 'versand.briefing.sub.telegram_vergleich' entfaellt mit vtBriefingChannelsText.ts.
	'layout.kappung.zeilen_umbruch', 'layout.kappung.zeilen_eine',
	// #3047 H1 / #3276: 'vergleich.stundenverlauf.nicht_in_grundauswahl' ist mit
	// CompareHourlyLayoutControls entfallen (stand als Anker in F10_ANKER).
	// #2999 Datumsfeld: Meldung bei einem Datum, das es nicht gibt
	'bausteine.datum.ungueltig',
	// #2961 Welle 2 (ADR-0116) Premium-SMS-Verbindung trennen
	'konto.kopplung.verbunden',
	'konto.kopplung.trennen',
	'konto.kopplung.trennen_frage',
	'konto.kopplung.trennen_fehlgeschlagen',
	'konto.kopplung.altes_format',
	// #2648 (S3) Sprachumschalter und Konto-Sprache
	'konto.sprache.titel',
	'konto.sprache.option_de',
	'konto.sprache.option_en',
	'konto.sprache.gespeichert',
	'konto.sprache.fehler',
	'konto.sprache.umschalter_label',
	// #3337 Konto-Hinweis fuer Angemeldete auf den Funktionsseiten
	'konto.sprache.hinweis_angemeldet',
	'konto.sprache.hinweis_link',
	// #2650 (F1) Auth-Routen: Bereich auth.json (79 Schluessel)
	'auth.anmelden',
	'auth.oder',
	'auth.zurueck_login',
	'auth.feld.passwort',
	'auth.feld.email',
	'auth.feld.email_adresse',
	'auth.fehler.zu_viele_versuche',
	'auth.login.untertitel',
	'auth.login.registriert_hinweis',
	'auth.login.sitzung_abgelaufen',
	'auth.login.google_fehler_verknuepfung',
	'auth.login.google_fehler_allgemein',
	'auth.login.email_nicht_bestaetigt',
	'auth.login.erneut_gesendet',
	'auth.login.erneut_senden',
	'auth.login.ungueltige_daten',
	'auth.login.pflichtfelder',
	'auth.login.passkey_anmelden',
	'auth.login.passkey_nicht_unterstuetzt',
	'auth.login.passkey_abgebrochen',
	'auth.login.passkey_fehlgeschlagen',
	'auth.login.google_knopf',
	'auth.login.zu_registrieren',
	'auth.login.zu_passwort_vergessen',
	'auth.login.zu_magic_link',
	'auth.register.titel',
	'auth.register.untertitel',
	'auth.register.passwort_bestaetigen',
	'auth.register.einladung_gueltig',
	'auth.register.einladung_unbekannt',
	'auth.register.einladung_ungueltig',
	'auth.register.datenschutz_hinweis',
	'auth.register.datenschutz_link',
	'auth.register.google_knopf',
	'auth.register.zu_login',
	'auth.register.passwoerter_ungleich',
	'auth.register.email_vergeben',
	'auth.register.benutzername_vergeben',
	'auth.register.fehler_einladung_ungueltig',
	'auth.register.fehler_email_ungueltig',
	'auth.register.fehler_pflichtfelder',
	'auth.register.fehler_allgemein',
	'auth.forgot.titel',
	'auth.forgot.erfolg',
	'auth.forgot.knopf',
	'auth.forgot.fehler_benutzername',
	'auth.reset.titel',
	'auth.reset.erfolg',
	'auth.reset.zum_login',
	'auth.reset.token_platzhalter',
	'auth.reset.passwort_platzhalter',
	'auth.reset.knopf',
	'auth.reset.fehler_pflichtfelder',
	'auth.reset.fehler_passwort_kurz',
	'auth.reset.fehler_token_abgelaufen',
	'auth.reset.fehler_token_ungueltig',
	'auth.magic.titel',
	'auth.magic.untertitel',
	'auth.magic.gesendet',
	'auth.magic.profil_hinweis',
	'auth.magic.knopf',
	'auth.magic.fehler_email_pflicht',
	'auth.code.titel',
	'auth.code.untertitel',
	'auth.code.feld',
	'auth.code.neu_anfordern',
	'auth.code.fehler_pflicht',
	'auth.code.fehler_zu_viele',
	'auth.code.fehler_ungueltig',
	'auth.bestaetigen.titel',
	'auth.bestaetigen.erfolg',
	'auth.bestaetigen.zur_app',
	'auth.bestaetigen.unvollstaendig',
	'auth.bestaetigen.fehler_ungueltig_link',
	'auth.bestaetigen.fehler_adresse_vergeben',
	'auth.bestaetigen.fehler_abgelaufen',
	'auth.bestaetigen.fehler_ungueltig',
	// #2660 (F11) Bausteine und TypeScript-Texte: aktionen/bausteine/fehler (114 Schluessel)
	'aktionen.abbrechen',
	'aktionen.weitere',
	'aktionen.zurueck_zu',
	'aktionen.senden',
	'aktionen.schliessen',
	'bausteine.senden_dialog.titel',
	'bausteine.senden_dialog.berichtsart',
	'bausteine.senden_dialog.morgen',
	'bausteine.senden_dialog.abend',
	'bausteine.dialog.schliessen',
	'bausteine.wordmark.home',
	'bausteine.etappe.pausentag',
	'bausteine.etappe.pause',
	// #3527: bausteine.etappe.km entfällt — StageCardM nutzt die sprachrichtigen Kennzahlen (etappenListe).
	'bausteine.etappe.wegpunkte',
	'bausteine.etappe.hoehe',
	'bausteine.etappe.eta',
	'bausteine.etappe.wegpunkt',
	'bausteine.setup.fortschritt',
	'bausteine.setup.weiter_bei',
	'bausteine.setup.bereit',
	'bausteine.alarme.titel',
	'bausteine.alarme.ausgeloest',
	'bausteine.alarme.keine',
	'bausteine.alarme.schwellen',
	// #3829: bausteine.metriken.im_score/nicht_im_score entfallen mit ScoreToggle.svelte.
	'bausteine.versand.heute',
	'bausteine.versand.was_geht_raus',
	'bausteine.versand.alle_kanaele_ok',
	'bausteine.profil.wintersport',
	'bausteine.profil.wandern',
	'bausteine.profil.summer_trekking',
	'bausteine.profil.allgemein',
	'bausteine.abo.keine_kanaele',
	'bausteine.abo.naechster',
	'bausteine.abo.zuletzt',
	'bausteine.abo.setup_unvollstaendig',
	'bausteine.abo.etappen',
	// #3813 (ADR-0109): Checkliste nach Reitern; route/layout/reports/vergleich entfallen, zustellung neu.
	'bausteine.checkliste.etappen',
	'bausteine.checkliste.wetter',
	'bausteine.checkliste.zustellung',
	'bausteine.checkliste.orte',
	'bausteine.checkliste.versand',
	'bausteine.risiko.rot',
	'bausteine.risiko.gelb',
	'bausteine.risiko.gruen',
	'bausteine.risiko.orange', // #3260 B1: vierte Stufe „Kritisch“
	'fehler.verbindung.zeitlimit',
	'fehler.verbindung.schreiben_offline',
	'fehler.sitzung.abgelaufen',
	'fehler.speichern.allgemein',
	'fehler.download.fehlgeschlagen',
	'fehler.versand.unklar',
	'fehler.versand.laeuft_bereits',
	'fehler.versand.fehlgeschlagen',
	'fehler.versand.abgelehnt',
	'fehler.versand.orte_fehlten',
	'fehler.ort.in_verwendung',
	'fehler.code.etag_mismatch',
	'fehler.code.not_found',
	'fehler.code.unauthorized',
	'fehler.code.forbidden',
	'fehler.code.store_error',
	'fehler.code.validation_error',
	'fehler.code.bad_request',
	'fehler.code.invalid_request',
	'fehler.code.internal_error',
	'fehler.code.kind_required',
	'fehler.code.rate_limit_exceeded',
	'fehler.code.service_unavailable',
	'fehler.code.core_unavailable',
	'fehler.code.nothing_to_set',
	'fehler.code.proxy_error',
	// #2651 (F2) Leerzustand des Cockpits (Bestandskonten): home.json
	'onboarding.leer.titel',
	'onboarding.leer.beschreibung',
	// #2881 Lieferung B: Baustein molecules/DatumFeld (Kalender-Knopf, Monat blättern): bausteine.json
	'bausteine.datum.kalender_oeffnen',
	'bausteine.datum.voriger_monat',
	'bausteine.datum.naechster_monat',
	// #2913 Teil 2 (K-4): Standard-Beschriftung des Atoms atoms/Skelett: bausteine.json
	'bausteine.skelett.laedt',
	// #3122 B3a: Bausteine der Einstell-Tabelle „Was steht wo“ (Haken, RohEinfachKnopf, EinstellTabelle): bausteine.json
	'bausteine.haken.name_mit_grund',
	'bausteine.darstellung.name',
	'bausteine.darstellung.raw',
	'bausteine.darstellung.simplified',
	'bausteine.darstellung.simplified_kurz',
	'bausteine.einstelltabelle.zeilen_sortieren',
	'bausteine.einstelltabelle.zeile_verschieben',
	// #3122 B3b: Karte „Was steht wo“ im Reiter Wetter (wetter.json).
	'wetter.wsw.titel',
	'wetter.wsw.text_route',
	'wetter.wsw.text_vergleich',
	'wetter.wsw.metrik',
	'wetter.wsw.spalte.email',
	'wetter.wsw.spalte.telegram',
	'wetter.wsw.spalte.telegram_kurz',
	'wetter.wsw.spalte.sms',
	'wetter.wsw.spalte.hourly',
	'wetter.wsw.spalte.hourly_kurz',
	'wetter.wsw.spalte.outlook',
	'wetter.wsw.spalte.outlook_kurz',
	'wetter.wsw.unterzeile.stundentabelle',
	'wetter.wsw.unterzeile.uebersicht',
	'wetter.wsw.unterzeile.nachricht',
	'wetter.wsw.unterzeile.kurzstil',
	'wetter.wsw.unterzeile.und_premium_sms',
	'wetter.wsw.unterzeile.nur_email',
	'wetter.wsw.unterzeile.email_und_telegram',
	'wetter.wsw.zelle.email',
	'wetter.wsw.zelle.telegram',
	'wetter.wsw.zelle.sms',
	'wetter.wsw.zelle.hourly',
	'wetter.wsw.zelle.outlook',
	'wetter.wsw.grund.kein_stundenwert',
	'wetter.wsw.grund.keine_eigene_spalte',
	'wetter.wsw.grund.kein_tageswert',
	'wetter.wsw.grund.kein_kuerzel',
	'wetter.wsw.grund.nicht_in_email',
	'wetter.wsw.marke.passt_nicht_mehr',
	'wetter.wsw.marke.nur_tageswert',
	'wetter.wsw.warnungen.name',
	'wetter.wsw.warnungen.hinweis',
	'wetter.wsw.warnungen.grund',
	'wetter.wsw.sms.beispiel',
	'wetter.wsw.sms.zeichen',
	'wetter.wsw.sms_passt_nicht.one',
	'wetter.wsw.sms_passt_nicht.other',
	'wetter.wsw.sms_orte_passt_nicht.one',
	'wetter.wsw.sms_orte_passt_nicht.other',
	// #3172 (ADR-0125): 'wetter.wsw.sms.plus_je_ort' entfaellt -- die Orte-SMS kennt keinen Rest-Zaehler „+N“ je Ort mehr.
	'wetter.wsw.sms.hochziehen',
	'wetter.wsw.legende.titel',
	'wetter.wsw.legende.zeit_ab_gelb',
	'wetter.wsw.legende.amtliche_warnung',
	'wetter.wsw.legende.stufe_gelb',
	'wetter.wsw.legende.stufe_orange',
	'wetter.wsw.legende.stufe_rot',
	'wetter.wsw.legende.warnung_wind',
	'wetter.wsw.legende.warnung_starkregen',
	'wetter.wsw.legende.lawinenstufe',
	'wetter.wsw.legende.warnquelle_nicht_erreichbar',
	'wetter.wsw.bloecke.titel',
	'wetter.wsw.bloecke.stundenverlauf',
	'wetter.wsw.bloecke.stundenverlauf_hinweis',
	'wetter.wsw.bloecke.stundenverlauf_hinweis_ein_ort',
	'wetter.wsw.bloecke.ausblick',
	'wetter.wsw.bloecke.ausblick_hinweis_route',
	'wetter.wsw.bloecke.ausblick_hinweis_vergleich',
	'wetter.wsw.bloecke.morgen',
	'wetter.wsw.bloecke.abend',
	'wetter.wsw.bloecke.ausblick_morgen',
	'wetter.wsw.bloecke.ausblick_abend',
	'wetter.wsw.bloecke.etappen',
	'wetter.wsw.bloecke.etappen_hinweis',
	'wetter.wsw.bloecke.vortag',
	'wetter.wsw.bloecke.vortag_hinweis',
	'wetter.wsw.bloecke.vortag_hinweis_vergleich',
	'wetter.wsw.bloecke.nacht',
	'wetter.wsw.bloecke.nacht_hinweis',
	// #3154: Grund der Kompakt-Sperre (Etappen-Kennzahlen, Vortag-Vergleich, Nacht-Stundentabelle).
	'wetter.wsw.bloecke.nur_ausfuehrlich',
	// #3036: Schalter Kurz-Zusammenfassung und Großwetterlage (nur Trip, ausführliche E-Mail).
	'wetter.wsw.bloecke.kurz',
	'wetter.wsw.bloecke.kurz_hinweis',
	'wetter.wsw.bloecke.grosswetterlage',
	'wetter.wsw.bloecke.grosswetterlage_hinweis',
	'wetter.wsw.kanal.titel',
	'wetter.wsw.kanal.email_format',
	'wetter.wsw.kanal.email_format_hinweis',
	'wetter.wsw.kanal.ausfuehrlich',
	'wetter.wsw.kanal.kompakt',
	'wetter.wsw.kanal.kurzstil',
	'wetter.wsw.kanal.kurzstil_hinweis',
	'wetter.wsw.kanal.kurzstil_name',
	'wetter.wsw.kanal.premium',
	'wetter.wsw.kanal.premium_hinweis',
	'wetter.wsw.laden',
	'wetter.wsw.fehler',
	'wetter.wsw.leer',
	'wetter.wsw.konflikt',
	'wetter.wsw.speicherfehler',
	// #2794 S3a Teil-PR 3: Reiter Wetter und Dialog „Als eigene Vorlage speichern“: wetter.json
	'wetter.kopf.titel',
	'wetter.kopf.erklaerung',
	'wetter.kopf.laden',
	'wetter.kopf.fehler',
	'wetter.kopf.erneut_laden',
	'wetter.vorlage.titel',
	'wetter.vorlage.systemvorlagen',
	'wetter.vorlage.eigene',
	'wetter.vorlage.unveraendert',
	'wetter.vorlage.abweichungen.one',
	'wetter.vorlage.abweichungen.other',
	'wetter.vorlage.metrikzahl',
	// #3111 (Mockup Fassung 4): 'wetter.vorlage.frage_route'/'frage_vergleich' entfallen -- Bestätigung
	// zweiteilig aus frage_titel und ersetzt_* (siehe Block #3111 unten).
	'wetter.vorlage.verlust.one',
	'wetter.vorlage.verlust.other',
	'wetter.vorlage.bleibt',
	'wetter.vorlage.uebernehmen',
	'wetter.vorlage.zuruecksetzen',
	'wetter.vorlage.speichern',
	'wetter.alarm_ab.fuer_alle',
	'wetter.alarm_ab.zaehler',
	'wetter.alarm_ab.keine_alarmfaehig',
	'wetter.alarm_ab.wert',
	'wetter.alarm_ab.kein_alarm',
	'wetter.alarm_ab.vorbote',
	'wetter.gruppe.temperature',
	'wetter.gruppe.wind',
	'wetter.gruppe.precip_thunder',
	'wetter.gruppe.sky_visibility',
	'wetter.gruppe.snow_height',
	'wetter.zeile.entfernen',
	'wetter.zeile.nur_anzeige',
	'wetter.gruen.von_bis',
	'wetter.gruen.ab',
	'wetter.gruen.bis',
	'wetter.gruen.immer',
	'wetter.farbe.green',
	'wetter.farbe.yellow',
	'wetter.farbe.orange',
	'wetter.farbe.red',
	'wetter.erklaer.normal_oben',
	'wetter.erklaer.normal_unten',
	'wetter.erklaer.normal_beidseitig',
	'wetter.erklaer.gewitter',
	'wetter.erklaer.gewitter_nie',
	'wetter.erklaer.nie',
	'wetter.erklaer.vorbote',
	'wetter.erklaer.vorbote_anzeige',
	'wetter.erklaer.anzeige',
	'wetter.erklaer.ohne_grenze',
	'wetter.gewitter.mittel',
	'wetter.gewitter.hoch',
	'wetter.gewitter.keins_gruen',
	'wetter.gewitter.fehler_farbe',
	'wetter.gewitter.fehler_hoch_gelb',
	'wetter.gewitter.fehler_hoch_schwaecher',
	'wetter.grenzen.aendern',
	'wetter.grenzen.fertig',
	// #3111 (Mockup Fassung 4): 'wetter.grenzen.unten'/'oben' entfallen -- Titel zweizeilig aus unten_1/_2, oben_1/_2.
	'wetter.grenzen.hinweis',
	'wetter.grenzen.abweichend',
	'wetter.grenzen.fehler_oben',
	'wetter.grenzen.fehler_unten',
	'wetter.grenzen.fehler_kreuz',
	'wetter.grenzen.fehler_zahl',
	// #2988 S4: 'wetter.grenzen.fehler_ungueltig' entfaellt mit dem Spiegel `ampelFehler` (einziger Verwender).
	'wetter.nicht_im_briefing.titel',
	'wetter.nicht_im_briefing.hinzufuegen',
	'wetter.nicht_im_briefing.hinzugefuegt',
	'wetter.warnungen.titel',
	'wetter.warnungen.beschreibung',
	'wetter.radar.titel',
	'wetter.radar.beschreibung',
	'wetter.radar.deine_orte',
	// #2800 (S8): Radar-Hinweis im Trip.
	'wetter.radar.deine_etappe',
	// #3430: Radar-Hinweis bei genau einem Ort („deinen Ort“).
	'wetter.radar.dein_ort',
	'wetter.anpassen.titel',
	'wetter.anpassen.tagesfenster',
	'wetter.anpassen.von',
	'wetter.anpassen.bis',
	// #2913 Scheibe (c): Hinweis der Zeile „Tagesfenster“ und Über-Mitternacht-Hinweis im wetter-Namensraum.
	'wetter.anpassen.hinweis',
	'wetter.anpassen.ueber_mitternacht',
	'wetter.dialog.titel',
	'wetter.dialog.name',
	'wetter.dialog.beschreibung',
	'wetter.dialog.name_pflicht',
	'wetter.dialog.standard_route',
	'wetter.dialog.standard_vergleich',
	'wetter.dialog.hinweis',
	'wetter.dialog.name_vergeben',
	'wetter.dialog.gespeichert',
	// #2919 EN-Restbegriffe: Filterchip „Alle“, Kartenstatus „archiviert“, Aktionsblatt-Eyebrow, Logo-Untertitel.
	'listen.filter.alle',
	'listen.status.archiviert',
	'aktionen.sheet.eyebrow',
	'bausteine.wordmark.caption',
	// #2913 Runde 2 (Befund 1): Beschriftung der grünen Gewitter-Zone (Mockup „keins · mittel · hoch“).
	'wetter.gewitter.keins',
	// #2913 Fix Metrik-Liste (AC-5): Untertitel-Hinweise der Metrik-Zeile (Mockup Fassung 3).
	'wetter.untertitel.vorbote',
	'wetter.untertitel.nur_anzeige',
	'wetter.hinweis.temperature',
	'wetter.hinweis.temperature_night',
	'wetter.hinweis.wind',
	'wetter.hinweis.gust',
	'wetter.hinweis.precipitation',
	'wetter.hinweis.thunder',
	'wetter.hinweis.visibility',
	'wetter.hinweis.cloud_low',
	'wetter.hinweis.uv_index',
	'wetter.hinweis.freezing_level',
	'wetter.hinweis.snowfall_limit',
	// #3947: Bezug der relativen Höhengrenzen im Orts-Briefing.
	'wetter.hinweis.ueber_ortshoehe',
	'wetter.hinweis.sunshine',
	// #2961 (ADR-0115): Nachweis-Dialog, Passkey-Hinweis beim Abmelden, Reset-Auswahl.
	'konto.nachweis.titel',
	'konto.nachweis.frage_mit_passwort',
	'konto.nachweis.frage_ohne_passwort',
	'konto.nachweis.code',
	'konto.nachweis.bestaetigen',
	'konto.nachweis.fehlt',
	'konto.nachweis.fehlgeschlagen',
	'konto.anmeldungen.passkeys_bleiben.one',
	'konto.anmeldungen.passkeys_bleiben.other',
	'konto.anmeldungen.passkeys_verwalten',
	'auth.reset.andere_zugangswege',
	'auth.reset.andere_zugangswege_hinweis',
	// #2981: Namen der sieben eingebauten Wetter-Vorlagen (DE = heutiges Server-Label).
	'wetter.vorlage.name.alpen_trekking',
	'wetter.vorlage.name.wandern',
	'wetter.vorlage.name.skitouren',
	'wetter.vorlage.name.wintersport',
	'wetter.vorlage.name.radtour',
	'wetter.vorlage.name.wassersport',
	'wetter.vorlage.name.allgemein',
	// #3047 Runde 7 (AC-26, Befund E6): Grund fuer gespeicherte, im Orts-Vergleich nicht ausgebbare Groessen.
	'wetter.gesperrt.grund',
	// #3111 (Mockup Fassung 4): Wetter-Dialoge -- Grenzen-Titel zweizeilig, Bestätigung zweiteilig,
	// „· aktiv“, Unterzeile eigener Vorlagen, kuratierte Stichworte, Platzhalter im Speichern-Dialog.
	'wetter.grenzen.unten_1',
	'wetter.grenzen.unten_2',
	'wetter.grenzen.oben_1',
	'wetter.grenzen.oben_2',
	'wetter.vorlage.frage_titel',
	'wetter.vorlage.ersetzt_route',
	'wetter.vorlage.ersetzt_vergleich',
	'wetter.vorlage.ersetzt_vergleich_ein',
	'wetter.vorlage.aktiv_marker',
	'wetter.vorlage.eigene_unterzeile',
	'wetter.vorlage.stichworte.alpen_trekking',
	'wetter.vorlage.stichworte.wandern',
	'wetter.vorlage.stichworte.skitouren',
	'wetter.vorlage.stichworte.wintersport',
	'wetter.vorlage.stichworte.radtour',
	'wetter.vorlage.stichworte.wassersport',
	'wetter.vorlage.stichworte.allgemein',
	'wetter.dialog.name_platzhalter',
	'wetter.dialog.beschreibung_platzhalter',
	// #3189 AC-4: Unterzeile „aus {name} gespeichert“ eigener Vorlagen.
	'wetter.vorlage.eigene_aus_herkunft',
	// #2955 (AC-2): Gewitter-Satz „mittel oder hoch“, wenn schon „mittel“ die Alarmstufe erreicht.
	'wetter.gewitter.mittel_ab',
	// #3006: Erklaersatz des geteilten Reiters Uebersicht (Mockup Fassung 3, `.sectionh`; Titel = aktionen.reiter.uebersicht); die Koepfe
	// Etappen (trip.hub.kopf.*) und Orte (vergleich.hub.kopf.*) zaehlen ueber F9_ANKER bzw. F10_ANKER.
	'bausteine.hub_uebersicht.kopf_erklaer',
	// #2796 S4a (ADR-0108 P3): Spaltenkopf der Orte-Liste nennt die Vorlage statt des Profils.
	'listen.spalte.vorlage',
	// #2795 S3b Teilschritt 1b: neuer Bereich zustellung.json (Reiter Zustellung) — vollstaendig neu,
	// kein Bestandsschluessel; die Pflichttexte prueft s3b2795_zustellung_katalog.test.ts.
	...Object.keys(ZUSTELLUNG_DE),
	// #3319: Level-Kurzform der Startseite (start.level.*) und neuer Bereich funktionen.json
	// (funktionen.*, level.*) — vollstaendig neu; Inhalt prueft funktionen_seite.test.ts.
	'start.level.eyebrow', 'start.level.title', 'start.level.text', 'start.level.wechsel',
	'start.level.details', 'start.level.mehr',
	...Object.keys(FUNKTIONEN_DE),
	// #3440: neuer Bereich test_schicken.json (Menü „Test schicken ▾“) — vollständig neu.
	...Object.keys(TEST_SCHICKEN_DE),
	// #4133: neuer Bereich datenschutz.json (Datenschutzseite /datenschutz) — vollständig neu;
	// Inhalt prueft routes/datenschutz/__tests__/datenschutz_seite.test.ts.
	...Object.keys(DATENSCHUTZ_DE),
	// #4148: neuer Bereich neuigkeiten.json („Was ist neu“, waechst je Version) — vollständig neu;
	// Inhalt prueft lib/neuigkeiten/__tests__/neuigkeiten.test.ts. Dafuer entfaellt nav.konto_sheet.version.
	...Object.keys(NEUIGKEITEN_DE),
	// #3364: Zeilenmarke der Karte „Was steht wo“ fuer Groessen, die nur ein Briefing fuehrt.
	'wetter.wsw.nur_briefing.morning', 'wetter.wsw.nur_briefing.evening',
	// #3442: Rückfrage im Kebab-Menü (aktionen.kebab.*) — Wortlaut verankert in kebab_bestaetigung.test.ts.
	...Object.keys(de).filter((k) => k.startsWith('aktionen.kebab.')),
	// #3443: Hinweise und Meldungen „Aktivieren“ (aktionen.aktivieren.*) — Wortlaut verankert in entwurf_aktivieren.test.ts.
	...Object.keys(de).filter((k) => k.startsWith('aktionen.aktivieren.')),
	// #4128 (PWA-07): Seite „Dienst gestört“ (+error.svelte, stoerung.html) — Wortlaut verankert in stoerung_seiten.test.ts.
	...Object.keys(de).filter((k) => k.startsWith('fehler.dienst_gestoert.')),
	// #4132 (PWA-19): Karte „Mit Claude verbinden“ (aktionen.claude_verbinden.*) — Darstellung prueft claude_verbinden_card_render.test.ts.
	...Object.keys(de).filter((k) => k.startsWith('aktionen.claude_verbinden.'))
];

test('AC-5: das Golden enthaelt die 112 Bestandsschluessel', () => {
	assert.equal(Object.keys(GOLDEN).length, 112);
});

/**
 * Bewusst geaenderte Bestandstexte — je Schluessel der neue Wortlaut (byte-genau) und der
 * Grund. Der Golden-Fixture bleibt die unveraenderte Kopie vor #2647; nur hier steht,
 * was ein spaeteres Paket mit Absicht geaendert hat.
 * #2794 S3a Teil-PR 4b (AC-33/AC-49): die Texte nannten die alten Reiter Layout, Versand
 * und Alarme; seit S3a gibt es nur Uebersicht · Etappen/Orte · Wetter · Zustellung.
 */
const GEAENDERT: Record<string, string> = {
	// #3639 (S6c, ADR-0124 Nr. 10): Anlege-Knopf der Startseite nennt den Bereich „Orte“ statt „Vergleich“.
	'onboarding.willkommen.neuer_vergleich': '+ Neues Orte-Abo',
	// #3657 (Rest aus #3639, ADR-0124 Nr. 10): Hilfe und Willkommen-Text nennen „Orte-Abo“ statt „Ortsvergleich“.
	'hilfe.briefing.morgens':
		'Morgens kommt ein Briefing mit dem Wetter für die Etappe des Tages bzw. für dein Orte-Abo (Standard: 07:00 Uhr).',
	'onboarding.willkommen.text':
		'Gregor schickt dir morgens und abends ein Briefing zu deinen Trips und Orte-Abos und meldet Alarme, wenn sich das Wetter ändert. Du kannst einen Trip oder ein Orte-Abo anlegen und vorab eine Testmail an deine bestätigte Adresse senden.',
	'hilfe.briefing.abends':
		'Abends kommt ein Briefing mit dem Wetter für die Etappe des nächsten Tages (Standard beim Trip: 18:00 Uhr). Die Zeiten stehen im Reiter Zustellung deines Trips bzw. Orte-Abos.',
	'hilfe.alarme.text':
		'Zwischen den Briefings meldet Gregor einen Alarm, wenn sich das Wetter für deine Strecke relevant ändert, etwa bei Gewitter, Starkregen oder Sturm. Welche Stufe über welchen Kanal kommt, legt die Dringlichkeits-Schwelle im Reiter Zustellung fest.',
	// #3319 AC-1 (loest #2520 AC-6 ab): alle vier Kanaele sind verfuegbar (ADR-0095, ADR-0049).
	'start.meta.description':
		'Gregor Zwanzig liefert eine hyperlokale Wettervorhersage für deine Etappenpunkte und Orte – als Briefing per E-Mail, Telegram, SMS oder Premium-SMS (Garmin inReach), plus Alarme.',
	'start.hero.lead':
		'Gregor Zwanzig schickt dir das Wetter für deine Trips als kompaktes Briefing – per E-Mail, Telegram, SMS oder Premium-SMS über Garmin inReach, je nachdem, was unterwegs ankommt.',
	// #3653 AC-8 (loest #3319 ab): seit #3652 kommen Befehle auch per normaler SMS an.
	'start.ankommt.kanaele':
		'Vier Kanäle stehen zur Verfügung: E-Mail, Telegram, SMS und Premium-SMS über Garmin inReach (Satellit). Per E-Mail, Telegram, SMS und Premium-SMS kannst du Gregor auch Befehle schicken.'
};
const soll = (k: string): string => GEAENDERT[k] ?? GOLDEN[k];

/**
 * Entfallene Bestandsschluessel: ihr letzter Verwender ist geloescht. Der Golden-Fixture
 * bleibt unveraendert; jeder Eintrag muss dort stehen und im Katalog (de und en) fehlen.
 * #3969: alter Alarme-Baustein samt ⓘ-Erklaerung (tip.*), Infobox `alarme` und Kurzstil-Schalter.
 */
const ENTFALLEN: readonly string[] = [
	'info.alarme.route', 'info.alarme.vergleich',
	'tip.wertebereiche', 'tip.kanal_schwelle', 'tip.cape', 'tip.cooldown',
	'tip.aria.wertebereiche', 'tip.aria.kanal_schwelle', 'tip.aria.cape', 'tip.aria.cooldown',
	'telegram_kurzstil.hinweis_aktiv', 'telegram_kurzstil.hinweis_inaktiv'
];
const BESTAND = Object.keys(GOLDEN).filter((k) => !ENTFALLEN.includes(k));

test('#3969: jeder entfallene Schluessel steht im Golden und fehlt im Katalog (de und en)', () => {
	assert.equal(new Set(ENTFALLEN).size, ENTFALLEN.length, 'doppelter Eintrag');
	for (const k of ENTFALLEN) {
		assert.ok(k in GOLDEN, `${k} ist kein Bestandsschluessel`);
		assert.ok(!(k in de), `${k} steht noch im deutschen Katalog`);
		assert.ok(!(k in en), `${k} steht noch im englischen Katalog`);
		assert.ok(!(k in GEAENDERT), `${k} ist entfallen und kann nicht geaendert sein`);
	}
	assert.equal(BESTAND.length, 100);
});

test('AC-5: jeder bewusst geaenderte Schluessel ist ein Bestandsschluessel mit anderem Wert', () => {
	for (const [k, v] of Object.entries(GEAENDERT)) {
		assert.ok(k in GOLDEN, `${k} ist kein Bestandsschluessel`);
		assert.notEqual(v, GOLDEN[k], `${k} ist unveraendert und gehoert nicht in GEAENDERT`);
	}
});

test('AC-5: jeder nicht entfallene Bestandsschluessel ist mit byte-gleichem Wert in der de-Karte', () => {
	const karte = de as Record<string, string>;
	const abweichend = BESTAND.filter((k) => karte[k] !== soll(k));
	assert.deepEqual(abweichend, []);
});

test('AC-5: die de-Karte enthaelt ausser dem Bestand nur die neuen Schluessel dieses und der Folgepakete', () => {
	const extra = Object.keys(de).filter((k) => !(k in GOLDEN)).sort();
	assert.deepEqual(extra, [...NEU_IN_S2, ...NEU_IN_F3, ...NEU_IN_F4, ...NEU_IN_F6, ...NEU_IN_F5, ...NEU_IN_F7, ...NEU_IN_F8, ...NEU_IN_F9, ...NEU_IN_F10, ...NEU_IN_F12, ...NEU_IN_F13, ...NEU_IN_FOLGEPAKETEN].sort());
});

test('AC-5: trFor(de) und tr() mit Standard-Locale liefern die Bestandstexte unveraendert', () => {
	for (const k of BESTAND) {
		const v = soll(k);
		assert.equal(trFor('de', k as MessageKey), v, k);
		assert.equal(trFor(undefined, k as MessageKey), v, k);
		assert.equal(tr(k as MessageKey), v, k);
	}
});
