"""Ratsche „Ein Katalog, eine Verarbeitung“ (ADR-0127, Issue #3260 Schritt 1a).

SPEC: docs/specs/modules/feat_3260_s1a_ratsche_ein_katalog.md — AC-1..AC-6.

Metrik-Wissen steht nur in ``src/app/metric_catalog.py``, Metrik-Verarbeitung
nur in ``src/output/metric_format``. Der heutige Bestand ausserhalb steht je
Datei und Art als Anzahl in ``tests/unit/ein_katalog_ausnahmen.json`` und darf
nur schrumpfen. Der Erkennungs-Kern liegt in
``tests/helpers/katalog_verarbeitung_scan.py``; die Gegenproben schreiben
erfundene Verstoesse in ein temporaeres Verzeichnis, damit die Ratsche nicht
nur am Bestand gruen ist, ohne je etwas geprueft zu haben.

Liste nach einem Abbau neu erzeugen (der Test schreibt nie)::

    uv run python -m tests.helpers.katalog_verarbeitung_scan --schreibe-ausnahmen

Danach ``HOECHSTSTAND`` unten auf den neuen ``hoechststand`` senken.

Regel-Budget: Pruefdatum 2027-02-19 (ersetzt die Entdeckungsstufe der
Metrik-Listen-Ratsche aus #1856).
"""
from __future__ import annotations

import copy
import json
import subprocess
from pathlib import Path

import pytest

from tests.helpers.katalog_verarbeitung_scan import (
    ARTEN, FRONTEND_LISTE, FRONTEND_SCHWELLE, GO_LISTE, GO_SCHWELLE, GO_VERZWEIGUNG,
    ID_SAMMLUNG, ID_VERZWEIGUNG, MAIN_REF, SCHWELLE, VALIDATOR_IMPORT, VERARBEITUNG_AUSSEN, Fund,
    lade_ausnahmen,
    lade_main_ausnahmen, scanne_alles, scanne_frontend, scanne_go, scanne_python,
    scanne_validatoren, vergleiche, vergleiche_mit_main,
)

#: Festgeschriebener Hoechststand (Regel d). Wird nur gesenkt, nie erhoeht.
#: Vorstand 58, #4082: -13 (Bewertungsregeln der Risiko-Bewertung als metric_format.gewitter_risiko_stufe/risiko_stufe/exposition_risiko_stufe; RiskEngine._check_thunder/_check_catalog_metric/_check_confidence/_check_wind_exposition ersatzlos entfernt; risk_engine.py VERARBEITUNG_AUSSEN 13 auf 0); #4092: -16 (Pillen der Trip-Mail als pille_rang/-klasse/-aggregation/-form im Katalog; email/helpers.py ID_SAMMLUNG 6 auf 1, ID_VERZWEIGUNG 11 auf 0); #4021: -9 (Go ohne eigenes Metrik-Wissen: Alarm-Namen, Standard-Schwellen, Alt-Schluessel, Vergleichs-Aggregation, Ampel-Kennungen und Open-Meteo-Parameter aus den Python-Quellen erzeugt, scripts/generate_go_metrik_wissen.py; DefaultAlertThreshold geloescht; GO_LISTE 7 und GO_VERZWEIGUNG 2 auf 0); #4091: -13 (Zeilenbildung der Trip-Mail fragt den Katalog: Felder nacht_aggregation/nacht_hinweis_minimum/in_spalte_von, metric_format.nacht_wert/in_fremder_spalte/nacht_hinweis_minimum; email/helpers.py ID_VERZWEIGUNG 6, trip_report.py 5 auf 0, html.py/plain.py ID_SAMMLUNG je 1); #4096: -9 (Grundauswahl Tages-Summe, Alt-Schluessel-Zuordnung und abgeleitete Groessen samt Eltern als TAGES_SUMME_GRUNDAUSWAHL, ALARM_ALT_SCHLUESSEL, ABGELEITETE_GROESSEN im Katalog, metric_format.tages_summe_grundauswahl/alarm_alt_schluessel/abgeleitete_groessen; loader.py ID_SAMMLUNG 8, models.py 1 auf 0); #4081: -10 (Gewitterstufe und Tagesfuss der Telegram-Kurzform nach metric_format.tagesfenster_gewitter/tg_tagesfuss; narrow.py VERARBEITUNG_AUSSEN 10 auf 0); #4095: -14 (Metrik-Kennungen der Dienste und Kanal-Bausteine als Katalogfelder: vortag_feld/vortag_salienz/vortag_verdraengt, drilldown_token/-zusatzfeld, aufzaehlung, kanal_prioritaet, windzelle_richtung, invers_min_ampel, ALARM_KATALOG_IDS; sechs Dateien ohne ID-Fund); #4079: -11 (Formwahl der Orte-Zellen und Ausblick-Texte nach metric_format.tageswort/ausblick_zelle/ausblick_zahl_text/stunden_einfach; compare_outlook_metric_ids.py 3, comparison.py 3, compare_html.py 5 auf 0); #4080: -12 (Wolken-, Niederschlags-, Wind- und Gewittersatz der Kurzfassung als metric_format.wolken_satz/niederschlag_satz/wind_satz/gewitter_satz; compact_summary.py VERARBEITUNG_AUSSEN 12 auf 0); Zusammenfuehrung #4078 mit #4076 und #4077 (Kompass-Umstellung und Wortfunktionen greifen in den fmt_val-Umzug; Stand per Scan); #4078: -28 (Zellformatierung fmt_val samt Rumpf nach metric_format.fmt_val, fmt_val aus VERARBEITUNGS_FUNKTIONEN ausgetragen; VERARBEITUNG_AUSSEN -17: hours.py 2, helpers.py 7, html.py 1, plain.py 2 auf 0, narrow.py 13 auf 10, compare_html.py 8 auf 6; helpers.py ID_VERZWEIGUNG 26 auf 17, ID_SAMMLUNG 8 auf 6); #4046: -10 (Windchill-Gueltigkeitsgrenzen als WINDCHILL_GUELTIG_BIS_TEMP_C, WINDCHILL_GUELTIG_AB_WIND_KMH im Katalog, metric_format.windchill_gueltig/ist_positiv; Vergleiche ohne Messwert umgebaut: segment_builder._dauer_h, Stundenbereich als range(24), _env_int ohne Messwertnamen; geosphere.py SCHWELLE 5, segment_builder.py 3, compare.py 1, parallel_fetch.py 1 auf 0); #4044: -4 (Grenzen in Risiko-Bewertung, Befehls-Antwort und Kurzfassung als VORHERSAGE_UNSICHER_UNTER_PCT, AUFKLAPPEN_AB, REGEN_SPITZE_AB_SCHNITT_FAKTOR im Katalog, metric_format.vorhersage_unsicher/aufklappen_lohnt/regen_spitze_sticht_heraus; trip_command_processor.py 2, risk_engine.py 1, compact_summary.py 1); #4045: -4 (Konfidenz-Stufen und Sicht-Grenze der Mail-Bausteine als KONFIDENZ_STUFE_AB, SICHT_GANZE_KM_AB_M im Katalog, metric_format.konfidenz_stufe/sicht_km_text; html.py SCHWELLE 2, helpers.py 2 auf 0); #4043: -7 (Grenzen in Tagesvergleich, Trip-Alarm und Report-Planer als VORTAG_ALTWEG_SPUERBAR_UEBER, BRIEFING_REGEN_ANGEKUENDIGT_AB_MM, TREND_NOTIZ_UEBER im Katalog, metric_format.vortag_richtung/briefing_regen_angekuendigt/trend_notiz_spuerbar; day_comparison.py SCHWELLE 4, trip_alert.py 1, trip_report_scheduler.py 2 auf 0); #4042: -8 (Wetter-Emoji-Grenzen als NACHT_EMOJI_STUFEN, DNI_EMOJI_STUFEN, SYMBOL_* im Katalog, metric_format.nacht_emoji/dni_emoji/wetter_symbol; weather_metrics.py SCHWELLE 8 auf 0); #4040: -7 (Null-Regeln in Trip-Adapter, Orte-SMS, Token-Metriken als ANZEIGE_NUR_UEBER_NULL/STUNDENWERT_NUR_UEBER_NULL im Katalog, metric_format.anzeige_zaehlt/spitze_zaehlt/stufe_ab_gelb; trip_result.py 4, orte_sms.py 1, tokens/metrics.py 2); #4041: -16 (Plausibilitaetsgrenzen als PLAUSIBEL_BEREICH im Katalog, metric_format.bereich_verletzt; weather_metrics.py SCHWELLE 24 auf 8); #4039: -15 (Null-Regel der Trip-SMS-Stundenwerte als STUNDENWERT_NUR_UEBER_NULL im Katalog, metric_format.stundenwert_zaehlt; sms_trip.py SCHWELLE 15); #4016: -14 (#4016: -14 (Validator-Soll ohne Produktimport: Ausblick-Regel und Grundauswahl-Tabelle in _soll_aus_konfiguration 11 als Handregel, Gleichlauf-Waechter in pytest; RFC-8601-Auswertung fuer _mail_trust 3 nach utils.authentication_results); #3829: -46 (comparison_scoring.py geloescht, SCHWELLE 46); #4015: -18 (Validator-Soll: Metrik-Fakten in _soll_aus_konfiguration 14 und email_spec_validator 4 durch Handregister _soll_register.py ersetzt, Drift-Waechter in pytest); #3741: -1 (compareMetricOrder.ts geloescht, tote Wertebereiche-Speicherung; FRONTEND_LISTE 1); #3969: -10 (alter Alarme-Baustein geloescht: alertMetricTable.ts 5, alertMetricLabels.ts 2, Schwellentabellen in alarmAbAnzeige.ts 3); #3926: -1 (Sonderzweig freezing_level in _pill_for_metric entfernt, beide Grenzen ueber AMPEL_RELATIV); #3819 (#3260 S6c): -6 (Validator-Soll: HOURLY_EXCLUDED_METRIC_IDS und NO_HOURLY_COLUMN_METRIC_IDS durch eigene Handmengen ersetzt, VALIDATOR_IMPORT -2; gesperrte Stellen aus dem Katalog: compare_hourly_metric_ids ID_SAMMLUNG -2 (HOURLY_EXCLUDED_METRIC_IDS abgeleitet, HOURLY_EXCLUSION_REASON entfernt), email.helpers -1 und channel_layout -1 (Alias auf FENSTER_METRIC_IDS)); #3774: -1 (StageDetailRow.svelte geloescht, FRONTEND_SCHWELLE); #3260 S3b2: -1 (severities-Dict in html._row_risk durch metric_format.zeilen_stufe ersetzt); #3091: -1 (_DAY_WINDOW_PILL_IDS entfernt, Tagesfenster fuer alle Pillen); #3260 S3a: -19 (Wortskalen als Daten im Katalog: compact_summary SCHWELLE -5, VERARBEITUNG_AUSSEN -2; weather_metrics SCHWELLE -12); #3260 S2c: -1 (_SUMMARY_KEY_TO_CATALOG_ID in compare_alert durch Katalog-Ableitung ersetzt); #2799 S7a2: -3 (narrow-Durchreicher _gelb entfernt; Validator-Ampel-Spalten von Hand, Drift-Ratsche in pytest); #3260 S1d: -2 (AMPEL_METRIC_IDS, OUTLOOK_FRIENDLY_CAPABLE im Validator-Soll); #2799 S7a1: -2 (_FALLBACK_COL_KEY_TO_METRIC_ID, AMPEL_METRIK_JE_KUERZEL aus faerbt_an abgeleitet); #3260 S1c: -1 (degrees_to_compass in compact_summary durch darstellung ersetzt); #3458: -1 (alertPreviewHelpers.ts geloescht); #2994: -1 (Handliteral AlertableMetrics in trip.go durch go:embed ersetzt); #3425: -2 (Stundenzellen-Bausteine der Vergleichsmail geteilt); #2992: -1 (RENDERER_TO_TRIP_METRIC_ID geloescht); #2988 S4: -1 (windrichtungUngueltig im Ampel-Spiegel geloescht); #3384 S4: -8 (alertMetricCatalogIds 2, weatherEmoji 6 geloescht); #3383 S1: -3; #3020 R2: -5 (BucketSectionOff 1, TablePreview 4 geloescht)
HOECHSTSTAND = 45  # #4094: -13 (Tiefstwert-Quelle, Stufenwert, Hagelaussage und Ampel-Seitenbeschriftung als Katalogfelder tiefst_quelle/stufenwert/hagel_aussage/ampel_seite_label, metric_format.tiefst_quelle/ist_stufenwert/traegt_hagel/ampel_seite_label, Windzeile ueber in_windzelle; narrow.py ID_SAMMLUNG 1 und ID_VERZWEIGUNG 7, alert/hours.py 3, alert/project.py 1, alert/render.py ID_SAMMLUNG 1 auf 0); #4092: -16 (Pillen der Trip-Mail als pille_rang/-klasse/-aggregation/-form im Katalog; email/helpers.py ID_SAMMLUNG 6 auf 1, ID_VERZWEIGUNG 11 auf 0); #4021: -9 (Go ohne eigenes Metrik-Wissen: Alarm-Namen, Standard-Schwellen, Alt-Schluessel, Vergleichs-Aggregation, Ampel-Kennungen und Open-Meteo-Parameter aus den Python-Quellen erzeugt, scripts/generate_go_metrik_wissen.py; DefaultAlertThreshold geloescht; GO_LISTE 7 und GO_VERZWEIGUNG 2 auf 0); #4091: -13 (Zeilenbildung der Trip-Mail fragt den Katalog: Felder nacht_aggregation/nacht_hinweis_minimum/in_spalte_von, metric_format.nacht_wert/in_fremder_spalte/nacht_hinweis_minimum; email/helpers.py ID_VERZWEIGUNG 6, trip_report.py 5 auf 0, html.py/plain.py ID_SAMMLUNG je 1); #4096: -9 (Grundauswahl Tages-Summe, Alt-Schluessel-Zuordnung und abgeleitete Groessen samt Eltern als TAGES_SUMME_GRUNDAUSWAHL, ALARM_ALT_SCHLUESSEL, ABGELEITETE_GROESSEN im Katalog, metric_format.tages_summe_grundauswahl/alarm_alt_schluessel/abgeleitete_groessen; loader.py ID_SAMMLUNG 8, models.py 1 auf 0); #4081: -10 (Gewitterstufe und Tagesfuss der Telegram-Kurzform nach metric_format.tagesfenster_gewitter/tg_tagesfuss; narrow.py VERARBEITUNG_AUSSEN 10 auf 0); #4095: -14 (Metrik-Kennungen der Dienste und Kanal-Bausteine als Katalogfelder: vortag_feld/vortag_salienz/vortag_verdraengt, drilldown_token/-zusatzfeld, aufzaehlung, kanal_prioritaet, windzelle_richtung, invers_min_ampel, ALARM_KATALOG_IDS; sechs Dateien ohne ID-Fund); #4079: -11 (Formwahl der Orte-Zellen und Ausblick-Texte nach metric_format.tageswort/ausblick_zelle/ausblick_zahl_text/stunden_einfach; compare_outlook_metric_ids.py 3, comparison.py 3, compare_html.py 5 auf 0); #4080: -12 (Wolken-, Niederschlags-, Wind- und Gewittersatz der Kurzfassung als metric_format.wolken_satz/niederschlag_satz/wind_satz/gewitter_satz; compact_summary.py VERARBEITUNG_AUSSEN 12 auf 0); Zusammenfuehrung #4078 mit #4076 und #4077 (Kompass-Umstellung und Wortfunktionen greifen in den fmt_val-Umzug; Stand per Scan); #4078: -28 (Zellformatierung fmt_val samt Rumpf nach metric_format.fmt_val, fmt_val aus VERARBEITUNGS_FUNKTIONEN ausgetragen; VERARBEITUNG_AUSSEN -17: hours.py 2, helpers.py 7, html.py 1, plain.py 2 auf 0, narrow.py 13 auf 10, compare_html.py 8 auf 6; helpers.py ID_VERZWEIGUNG 26 auf 17, ID_SAMMLUNG 8 auf 6); #4046: -10 (Windchill-Gueltigkeitsgrenzen als WINDCHILL_GUELTIG_BIS_TEMP_C, WINDCHILL_GUELTIG_AB_WIND_KMH im Katalog, metric_format.windchill_gueltig/ist_positiv; Vergleiche ohne Messwert umgebaut: segment_builder._dauer_h, Stundenbereich als range(24), _env_int ohne Messwertnamen; geosphere.py SCHWELLE 5, segment_builder.py 3, compare.py 1, parallel_fetch.py 1 auf 0); #4044: -4 (Grenzen in Risiko-Bewertung, Befehls-Antwort und Kurzfassung als VORHERSAGE_UNSICHER_UNTER_PCT, AUFKLAPPEN_AB, REGEN_SPITZE_AB_SCHNITT_FAKTOR im Katalog, metric_format.vorhersage_unsicher/aufklappen_lohnt/regen_spitze_sticht_heraus; trip_command_processor.py 2, risk_engine.py 1, compact_summary.py 1); #4045: -4 (Konfidenz-Stufen und Sicht-Grenze der Mail-Bausteine als KONFIDENZ_STUFE_AB, SICHT_GANZE_KM_AB_M im Katalog, metric_format.konfidenz_stufe/sicht_km_text; html.py SCHWELLE 2, helpers.py 2 auf 0); #4043: -7 (Grenzen in Tagesvergleich, Trip-Alarm und Report-Planer als VORTAG_ALTWEG_SPUERBAR_UEBER, BRIEFING_REGEN_ANGEKUENDIGT_AB_MM, TREND_NOTIZ_UEBER im Katalog, metric_format.vortag_richtung/briefing_regen_angekuendigt/trend_notiz_spuerbar; day_comparison.py SCHWELLE 4, trip_alert.py 1, trip_report_scheduler.py 2 auf 0); #4042: -8 (Wetter-Emoji-Grenzen als NACHT_EMOJI_STUFEN, DNI_EMOJI_STUFEN, SYMBOL_* im Katalog, metric_format.nacht_emoji/dni_emoji/wetter_symbol; weather_metrics.py SCHWELLE 8 auf 0); #4040: -7 (Null-Regeln in Trip-Adapter, Orte-SMS, Token-Metriken als ANZEIGE_NUR_UEBER_NULL/STUNDENWERT_NUR_UEBER_NULL im Katalog, metric_format.anzeige_zaehlt/spitze_zaehlt/stufe_ab_gelb; trip_result.py 4, orte_sms.py 1, tokens/metrics.py 2); #4041: -16 (Plausibilitaetsgrenzen als PLAUSIBEL_BEREICH im Katalog, metric_format.bereich_verletzt; weather_metrics.py SCHWELLE 24 auf 8); #4039: -15 (Null-Regel der Trip-SMS-Stundenwerte als STUNDENWERT_NUR_UEBER_NULL im Katalog, metric_format.stundenwert_zaehlt; sms_trip.py SCHWELLE 15); #4016: -14 (#4016: -14 (Validator-Soll ohne Produktimport: Ausblick-Regel und Grundauswahl-Tabelle in _soll_aus_konfiguration 11 als Handregel, Gleichlauf-Waechter in pytest; RFC-8601-Auswertung fuer _mail_trust 3 nach utils.authentication_results); #3829: -46 (comparison_scoring.py geloescht, SCHWELLE 46); #4015: -18 (Validator-Soll: Metrik-Fakten in _soll_aus_konfiguration 14 und email_spec_validator 4 durch Handregister _soll_register.py ersetzt, Drift-Waechter in pytest); #3741: -1 (compareMetricOrder.ts geloescht, tote Wertebereiche-Speicherung; FRONTEND_LISTE 1); #3969: -10 (alter Alarme-Baustein geloescht: alertMetricTable.ts 5, alertMetricLabels.ts 2, Schwellentabellen in alarmAbAnzeige.ts 3); #3926: -1 (Sonderzweig freezing_level in _pill_for_metric entfernt, beide Grenzen ueber AMPEL_RELATIV); #3819 (#3260 S6c): -6 (Validator-Soll: HOURLY_EXCLUDED_METRIC_IDS und NO_HOURLY_COLUMN_METRIC_IDS durch eigene Handmengen ersetzt, VALIDATOR_IMPORT -2; gesperrte Stellen aus dem Katalog: compare_hourly_metric_ids ID_SAMMLUNG -2 (HOURLY_EXCLUDED_METRIC_IDS abgeleitet, HOURLY_EXCLUSION_REASON entfernt), email.helpers -1 und channel_layout -1 (Alias auf FENSTER_METRIC_IDS)); #3774: -1 (StageDetailRow.svelte geloescht, FRONTEND_SCHWELLE); #3260 S3b2: -1 (severities-Dict in html._row_risk durch metric_format.zeilen_stufe ersetzt); #3091: -1 (_DAY_WINDOW_PILL_IDS entfernt, Tagesfenster fuer alle Pillen); #3260 S3a: -19 (Wortskalen als Daten im Katalog: compact_summary SCHWELLE -5, VERARBEITUNG_AUSSEN -2; weather_metrics SCHWELLE -12); #3260 S2c: -1 (_SUMMARY_KEY_TO_CATALOG_ID in compare_alert durch Katalog-Ableitung ersetzt); #2799 S7a2: -3 (narrow-Durchreicher _gelb entfernt; Validator-Ampel-Spalten von Hand, Drift-Ratsche in pytest); #3260 S1d: -2 (AMPEL_METRIC_IDS, OUTLOOK_FRIENDLY_CAPABLE im Validator-Soll); #2799 S7a1: -2 (_FALLBACK_COL_KEY_TO_METRIC_ID, AMPEL_METRIK_JE_KUERZEL aus faerbt_an abgeleitet); #3260 S1c: -1 (degrees_to_compass in compact_summary durch darstellung ersetzt); #3458: -1 (alertPreviewHelpers.ts geloescht); #2994: -1 (Handliteral AlertableMetrics in trip.go durch go:embed ersetzt); #3425: -2 (Stundenzellen-Bausteine der Vergleichsmail geteilt); #2992: -1 (RENDERER_TO_TRIP_METRIC_ID geloescht); #2988 S4: -1 (windrichtungUngueltig im Ampel-Spiegel geloescht); #3384 S4: -8 (alertMetricCatalogIds 2, weatherEmoji 6 geloescht); #3383 S1: -3; #3020 R2: -5 (BucketSectionOff 1, TablePreview 4 geloescht)

#: Arten ohne Fund im heutigen Bestand. Ihre Wirksamkeit belegen allein die
#: Gegenproben unten (Go haelt seit #4021 kein Metrik-Wissen mehr, Beleg fuer
#: GO_LISTE/GO_VERZWEIGUNG/GO_SCHWELLE sind die test_go_*-Gegenproben; seit #4016
#: hat kein Validator mehr einen VALIDATOR_IMPORT-Fund (Rest ausserhalb des
#: Scanners: app.loader._DERIVED_METRIC_RULES, #3825), Beleg fuer VALIDATOR_IMPORT ist
#: test_validator_mit_produktimport_meldet_den_import). Seit #4046 haelt auch
#: Python keine SCHWELLE mehr (Beleg: test_renderer_mit_zweiter_liste_oder_schwelle_meldet_genau_seine_art);
#: seit #4082 auch keine VERARBEITUNG_AUSSEN mehr (Beleg: test_aufruf_einer_verarbeitungsfunktion_meldet_verarbeitung_aussen).
OHNE_BESTAND = frozenset({GO_LISTE, GO_VERZWEIGUNG, GO_SCHWELLE, VALIDATOR_IMPORT, SCHWELLE,
                          VERARBEITUNG_AUSSEN})


@pytest.fixture(scope="module")
def bestand() -> list[Fund]:
    return scanne_alles()


@pytest.fixture(scope="module")
def ausnahmen() -> dict:
    return lade_ausnahmen()


def _schreibe(wurzel: Path, rel: str, text: str) -> Path:
    pfad = wurzel / rel
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(text, encoding="utf-8")
    return pfad


def _kurz(funde: list[Fund]) -> list[tuple[str, int, str]]:
    return [(f.datei, f.zeile, f.art) for f in funde]


# ------------------------------------------------------------------ AC-1

def test_bestand_entspricht_der_ausnahmeliste(bestand, ausnahmen):
    """AC-1: heutiger Stand + vollstaendige Liste = gruen (Regeln a–d)."""
    befunde = vergleiche(bestand, ausnahmen, HOECHSTSTAND)
    assert not befunde, "Ratsche Ein Katalog (ADR-0127):\n" + "\n".join(befunde)


def test_jede_art_findet_im_bestand_mindestens_eine_stelle(bestand):
    """AC-1: Nichtstun ist kein Bestehen — jede Erkennung arbeitet im echten Baum."""
    gefunden = {f.art for f in bestand}
    fehlend = [art for art in ARTEN if art not in gefunden and art not in OHNE_BESTAND]
    assert not fehlend, f"Erkennung ohne Fund im Bestand (ausgeschaltet?): {fehlend}"
    assert not (OHNE_BESTAND & gefunden), (
        f"{sorted(OHNE_BESTAND & gefunden)} hat jetzt Bestand: aus OHNE_BESTAND streichen")


def test_liste_waechst_nicht_gegenueber_main(ausnahmen):
    """Regel e: Liste und Konstante gemeinsam anheben ist kein Ausweg."""
    main, grund = lade_main_ausnahmen()
    if main is None:
        pytest.skip(f"Regel e uebersprungen — {grund}")
    befunde = vergleiche_mit_main(ausnahmen, main)
    assert not befunde, "\n".join(befunde)


def test_bekannte_fundstellen_der_bestandsaufnahme_werden_erkannt(bestand):
    """AC-1: Stichproben aus docs/context/3260/ (je Art eine bekannte Stelle)."""
    stellen = {(f.datei, f.art) for f in bestand}
    erwartet = {
        ("frontend/src/lib/components/trip-detail/metricsEditor.ts", FRONTEND_LISTE),
        # #4021: Go haelt kein Metrik-Wissen mehr (OHNE_BESTAND).
        # #4046: Python haelt keine SCHWELLE mehr (OHNE_BESTAND).
        ("src/output/renderers/email/helpers.py", ID_SAMMLUNG),
        # #2988 S4: die Stelle in ampelModell.ts (Spiegel windrichtungUngueltig) faellt weg.
        ("frontend/src/lib/components/ui/wicon/WIcon.svelte", "FRONTEND_VERZWEIGUNG"),
    }
    assert erwartet <= stellen, f"nicht erkannt: {sorted(erwartet - stellen)}"
    windworte = {f.zeile for f in bestand
                 if f.datei == "src/output/renderers/compact_summary.py" and f.art == SCHWELLE
                 and "speed >" in f.auszug}
    # #3260 S3a: die Wind-Wortgrenzen 60/35/15 sind in die Katalog-Skala
    # ``wind_strength`` gewandert; die Erkennung selbst prueft AC-8 der S3a
    # (Mutation ``if speed > 35`` auf einer Kopie, tests/tdd/test_feat_3260_s3a_wortskala.py).
    assert not windworte, f"Wind-Wortgrenzen wieder im Renderer: {windworte}"


# ------------------------------------------------------------ AC-2/AC-3/AC-4

R = "src/output/renderers/neu_renderer.py"


@pytest.mark.parametrize(("text", "zeile", "art"), [
    ('"""Renderer."""\n\nZWEITE = ("wind", "gust")\n', 3, ID_SAMMLUNG),
    ('def zelle(wind_kmh):\n    if wind_kmh > 40:\n        return "stark"\n    return ""\n',
     2, SCHWELLE),
    ('def zelle(wind_kmh):\n    if 40 < wind_kmh:\n        return "stark"\n    return ""\n',
     2, SCHWELLE),
    ('def zelle(wind_kmh):\n    if wind_kmh >= 40.0:\n        return "stark"\n    return ""\n',
     2, SCHWELLE),
    ('def zelle(metric_id):\n    if metric_id == "precipitation":\n        return 1\n',
     2, ID_VERZWEIGUNG),
])
def test_renderer_mit_zweiter_liste_oder_schwelle_meldet_genau_seine_art(
        tmp_path, text, zeile, art):
    """AC-2: genau die eine Art, mit Datei und Zeile."""
    _schreibe(tmp_path, R, text)
    assert _kurz(scanne_python([tmp_path / "src"], tmp_path)) == [(R, zeile, art)]


def test_aufruf_einer_verarbeitungsfunktion_meldet_verarbeitung_aussen(tmp_path):
    """#4082: Gegenprobe der Art ohne Bestand, Datei und Zeile des Aufrufs."""
    _schreibe(tmp_path, R, 'def zelle(w):\n    return get_weather_emoji(w)\n')
    assert _kurz(scanne_python([tmp_path / "src"], tmp_path)) == [(R, 2, VERARBEITUNG_AUSSEN)]


def test_neuer_verstoss_im_renderer_macht_die_ratsche_rot(tmp_path, bestand, ausnahmen):
    """AC-2: im Gesamtvergleich nennt die Meldung Datei, Zeile und Art."""
    _schreibe(tmp_path, R, 'def zelle(wind_kmh):\n    return wind_kmh > 40\n')
    neu = scanne_python([tmp_path / "src"], tmp_path)
    befunde = vergleiche(bestand + neu, ausnahmen, HOECHSTSTAND)
    assert len(befunde) == 1 and befunde[0].startswith("(a)")
    assert f"{R}:2 [{SCHWELLE}] return wind_kmh > 40" in befunde[0]


def test_zusaetzlicher_fund_in_gelisteter_datei_nennt_alle_stellen(bestand, ausnahmen):
    """Regel a: die Meldung listet JEDE Fundstelle dieser Datei/Art."""
    vorlage = next(f for f in bestand if f.art == ID_SAMMLUNG)
    gleich = [f for f in bestand if f.datei == vorlage.datei and f.art == ID_SAMMLUNG]
    extra = Fund(vorlage.datei, 99999, ID_SAMMLUNG, 'ZWEITE = ("wind", "gust")')
    befunde = vergleiche(bestand + [extra], ausnahmen, HOECHSTSTAND)
    assert len(befunde) == 1
    for fund in [*gleich, extra]:
        assert f"{fund.datei}:{fund.zeile} [{ID_SAMMLUNG}]" in befunde[0]


def test_frontend_liste_mit_zwei_kennungen_meldet_datei_und_zeile(tmp_path):
    """AC-3 (Frontend)."""
    rel = "frontend/src/lib/neu.ts"
    _schreibe(tmp_path, rel, '// Liste\n\nconst X = ["wind", "gust"];\n')
    assert _kurz(scanne_frontend([tmp_path / "frontend" / "src"], tmp_path)) == [
        (rel, 3, FRONTEND_LISTE)]


def test_go_map_mit_zwei_kennungen_meldet_datei_und_zeile(tmp_path):
    """AC-3 (Go)."""
    rel = "internal/neu/neu.go"
    _schreibe(tmp_path, rel,
              'package neu\n\nvar X = map[string]float64{"wind": 1, "gust": 2}\n')
    assert _kurz(scanne_go([tmp_path / "internal"], tmp_path)) == [(rel, 3, GO_LISTE)]


def test_go_verzweigung_auf_kennung_meldet_datei_und_zeile(tmp_path):
    """AC-3 (Go): seit #4021 ohne Bestand, die Gegenprobe belegt die Erkennung."""
    rel = "internal/neu/zweig.go"
    _schreibe(tmp_path, rel,
              'package neu\n\nfunc f(mid string) bool {\n\treturn mid == "thunder"\n}\n')
    assert _kurz(scanne_go([tmp_path / "internal"], tmp_path)) == [(rel, 4, GO_VERZWEIGUNG)]


@pytest.mark.parametrize("zeile", [
    "if (wind_kmh > 40) { x = 1; }",
    "if (40 < wind_kmh) { x = 1; }",
    "if (row.gust_kmh >= -5.5) { x = 1; }",
    "if (row?.precip_mm <= 2) { x = 1; }",
])
def test_frontend_schwelle_auf_messwert_meldet_datei_und_zeile(tmp_path, zeile):
    """F002 (Frontend): fester Vergleich eines Messwerts, beide Seiten, Member-Ausdruck."""
    rel = "frontend/src/lib/neu_schwelle.ts"
    _schreibe(tmp_path, rel, f"// 40 < wind_kmh im Kommentar zaehlt nicht\n\n{zeile}\n")
    assert _kurz(scanne_frontend([tmp_path / "frontend" / "src"], tmp_path)) == [
        (rel, 3, FRONTEND_SCHWELLE)]


def test_svelte_schwelle_im_markup_wird_erkannt(tmp_path):
    rel = "frontend/src/lib/Neu.svelte"
    _schreibe(tmp_path, rel, "<script>\n  let x = 1;\n</script>\n{#if cloud_pct > 80}<b/>{/if}\n")
    assert _kurz(scanne_frontend([tmp_path / "frontend" / "src"], tmp_path)) == [
        (rel, 4, FRONTEND_SCHWELLE)]


@pytest.mark.parametrize("zeile", [
    "\tif windKmh > 40 {\n\t\treturn\n\t}",
    "\tif 40 < s.GustKmh {\n\t\treturn\n\t}",
    "\tif temp <= -5 {\n\t\treturn\n\t}",
])
def test_go_schwelle_auf_messwert_meldet_datei_und_zeile(tmp_path, zeile):
    """F002 (Go): heute ohne Bestand, die Gegenprobe belegt die Erkennung."""
    rel = "internal/neu/schwelle.go"
    _schreibe(tmp_path, rel, f"package neu\n\nfunc f() {{\n{zeile}\n}}\n")
    assert _kurz(scanne_go([tmp_path / "internal"], tmp_path)) == [(rel, 4, GO_SCHWELLE)]


def test_validator_mit_produktimport_meldet_den_import(tmp_path):
    """AC-4: Import einer Produktliste, auch verzoegert in einer Funktion."""
    rel = ".claude/hooks/neu_validator.py"
    _schreibe(tmp_path, rel,
              "from app.metric_catalog import AMPEL_METRIC_IDS\n\n\n"
              "def soll():\n    from output.renderers.email.helpers import fmt_val\n"
              "    return fmt_val\n")
    assert _kurz(scanne_validatoren([tmp_path / ".claude" / "hooks"], tmp_path)) == [
        (rel, 1, VALIDATOR_IMPORT), (rel, 5, VALIDATOR_IMPORT)]


def test_validator_mit_handgeschriebener_erwartung_meldet_nichts(tmp_path):
    """AC-4: das Soll von Hand ist die erlaubte Ausnahme (ADR-0127 Nr. 5)."""
    _schreibe(tmp_path, ".claude/hooks/hand_validator.py",
              'import re\n_AMPEL_SPALTEN = ("wind", "gust", "precipitation")\n\n\n'
              'def pruefe(spalte, wert):\n    return spalte == "wind" and wert > 30\n')
    assert scanne_validatoren([tmp_path / ".claude" / "hooks"], tmp_path) == []


def test_validator_import_zaehlt_nur_metrik_wissen(tmp_path):
    """AC-4 (Tech-Lead-Entscheid): Konfiguration, Texte und Modelle sind kein
    Metrik-Wissen; ``app.*metric*``/``app.*compare*`` und ``services.*`` schon."""
    rel = ".claude/hooks/misch_validator.py"
    _schreibe(tmp_path, rel,
              "from app.config import Settings\nfrom i18n import t\n"
              "from app.models import AlertMetric\nimport app.user\n"
              "from app.compare_metrics import X\nimport services.placements\n")
    assert _kurz(scanne_validatoren([tmp_path / ".claude" / "hooks"], tmp_path)) == [
        (rel, 5, VALIDATOR_IMPORT), (rel, 6, VALIDATOR_IMPORT)]


def test_erlaubte_orte_werden_nicht_gescannt(tmp_path):
    """Katalog und Verarbeitungsmodul duerfen Metrik-Wissen halten."""
    for rel in ("src/app/metric_catalog.py", "src/output/metric_format.py"):
        _schreibe(tmp_path, rel, 'L = ("wind", "gust")\n\n\ndef f(wind):\n'
                                 '    return wind > 40\n')
    assert scanne_python([tmp_path / "src"], tmp_path) == []


# ------------------------------------------------------------------ AC-5

def test_abgebaute_stelle_ohne_verkleinerte_liste_macht_rot(bestand, ausnahmen):
    """AC-5 / Regel b: weniger Funde als gelistet verlangt das Verkleinern."""
    weg = bestand[0]
    befunde = vergleiche(bestand[1:], ausnahmen, HOECHSTSTAND)
    assert len(befunde) == 1 and befunde[0].startswith("(b)")
    assert weg.datei in befunde[0] and "verkleinern" in befunde[0]


def test_erhoehte_anzahl_in_der_liste_macht_rot(bestand, ausnahmen):
    """AC-5 / Regeln b und c: eine Anzahl hochsetzen ist kein Ausweg."""
    erhoeht = copy.deepcopy(ausnahmen)
    datei = next(iter(erhoeht["eintraege"]))
    art = next(iter(erhoeht["eintraege"][datei]))
    erhoeht["eintraege"][datei][art] += 1
    befunde = vergleiche(bestand, erhoeht, HOECHSTSTAND)
    assert any(b.startswith("(b)") and datei in b for b in befunde)
    assert any(b.startswith("(c)") for b in befunde)


def test_erhoehter_hoechststand_macht_rot(bestand, ausnahmen):
    """AC-5 / Regel d: der Hoechststand der Liste steigt nie ueber die Konstante."""
    erhoeht = copy.deepcopy(ausnahmen)
    erhoeht["hoechststand"] = HOECHSTSTAND + 1
    befunde = vergleiche(bestand, erhoeht, HOECHSTSTAND)
    assert befunde == [befunde[0]] and befunde[0].startswith("(d)")


def test_neue_datei_mit_erhoehtem_hoechststand_bleibt_rot(tmp_path, bestand, ausnahmen):
    """AC-5: neuer Eintrag + hoeherer Hoechststand in der Liste — trotzdem rot (d)."""
    _schreibe(tmp_path, R, 'L = ("wind", "gust")\n')
    neu = scanne_python([tmp_path / "src"], tmp_path)
    erweitert = copy.deepcopy(ausnahmen)
    erweitert["eintraege"][R] = {ID_SAMMLUNG: 1}
    erweitert["hoechststand"] += 1
    befunde = vergleiche(bestand + neu, erweitert, HOECHSTSTAND)
    assert [b[:3] for b in befunde] == ["(d)"]


# ------------------------------------------------------------------ AC-6

def test_harmlose_dateien_melden_nichts(tmp_path):
    """AC-6: Laengenvergleich und Liste fremder Woerter sind kein Metrik-Wissen."""
    _schreibe(tmp_path, R, 'def f(items):\n    if len(items) > 2:\n'
                           '        return ("a", "b")\n    return None\n')
    _schreibe(tmp_path, "frontend/src/lib/harmlos.ts",
              'const X = ["a", "b"];\nif (x === "a") {}\n')
    _schreibe(tmp_path, "internal/harmlos/h.go",
              'package harmlos\n\nvar X = map[string]int{"a": 1, "b": 2}\n')
    assert scanne_python([tmp_path / "src"], tmp_path) == []
    assert scanne_frontend([tmp_path / "frontend" / "src"], tmp_path) == []
    assert scanne_go([tmp_path / "internal"], tmp_path) == []


def test_harmlose_vergleiche_in_ts_und_go_melden_nichts(tmp_path):
    """AC-6: Laenge, Zaehler, Fenster, Aufruf und Kanal-Sendung sind keine Schwelle."""
    _schreibe(tmp_path, "frontend/src/lib/h2.ts",
              "if (items.length > 2 && value.length > 0 && attempt < 3) {}\n"
              "if (day_window_start >= 0 && Math.max(a, b) > 3) {}\n"
              "const f = (x: Array<number>) => x;\n")
    _schreibe(tmp_path, "internal/harmlos/h2.go",
              "package harmlos\n\nfunc g(ch chan int, items []int) {\n"
              "\tif len(items) > 2 {\n\t\tch <- 5\n\t}\n}\n")
    assert scanne_frontend([tmp_path / "frontend" / "src"], tmp_path) == []
    assert scanne_go([tmp_path / "internal"], tmp_path) == []


# ------------------------------------------------------------- Regel e (main)

def _BASIS() -> str:
    return "abc123"


def _main_liste(daten: dict):
    return lambda ref: json.dumps(daten)


def test_regel_e_hoechststand_ueber_main_macht_rot(ausnahmen):
    main = copy.deepcopy(ausnahmen)
    erhoeht = copy.deepcopy(ausnahmen)
    erhoeht["hoechststand"] += 1
    geladen, _ = lade_main_ausnahmen(_main_liste(main), _BASIS)
    assert vergleiche_mit_main(ausnahmen, geladen) == []
    befunde = vergleiche_mit_main(erhoeht, geladen)
    assert len(befunde) == 1 and befunde[0].startswith("(e) hoechststand")


def test_regel_e_hoehere_anzahl_als_main_macht_rot(ausnahmen):
    datei = next(iter(ausnahmen["eintraege"]))
    art = next(iter(ausnahmen["eintraege"][datei]))
    erhoeht = copy.deepcopy(ausnahmen)
    erhoeht["eintraege"][datei][art] += 1
    geladen, _ = lade_main_ausnahmen(_main_liste(ausnahmen), _BASIS)
    befunde = vergleiche_mit_main(erhoeht, geladen)
    assert len(befunde) == 1 and befunde[0].startswith(f"(e) {datei} [{art}]")


def test_regel_e_neuer_eintrag_ohne_main_pendant_bleibt_erlaubt(ausnahmen):
    """Neue Eintraege faengt Regel a/d; e vergleicht nur bestehende Eintraege."""
    erweitert = copy.deepcopy(ausnahmen)
    erweitert["eintraege"]["src/neu.py"] = {SCHWELLE: 1}
    geladen, _ = lade_main_ausnahmen(_main_liste(ausnahmen), _BASIS)
    assert vergleiche_mit_main(erweitert, geladen) == []


def test_regel_e_ohne_git_liefert_grund_statt_stillem_gruen():
    def kein_git(ref):
        raise subprocess.CalledProcessError(128, ["git", "show", ref],
                                            stderr="fatal: invalid object name 'origin/main'")
    geladen, grund = lade_main_ausnahmen(kein_git, _BASIS)
    assert geladen is None and MAIN_REF in grund and "invalid object name" in grund


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True,
                          capture_output=True, text=True).stdout.strip()


def _repo_mit_vorgerueckter_main(wurzel: Path, vorher: int, nachher: int) -> Path:
    """Zweig steht auf Stand ``vorher``; ``origin/main`` ist inzwischen auf ``nachher``
    gerueckt (ein anderer PR hat den Hoechststand gesenkt)."""
    repo = wurzel / "r"
    repo.mkdir()
    datei = "tests/unit/ein_katalog_ausnahmen.json"

    def schreibe(wert: int) -> None:
        (repo / "tests/unit").mkdir(parents=True, exist_ok=True)
        (repo / datei).write_text(json.dumps({"hoechststand": wert, "eintraege": {}}))
        _git(repo, "add", "-A")
        _git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", str(wert))

    _git(wurzel, "init", "-q", "-b", "main", str(repo))
    schreibe(vorher)
    _git(repo, "checkout", "-q", "-b", "zweig")
    _git(repo, "checkout", "-q", "main")
    schreibe(nachher)
    _git(repo, "update-ref", "refs/remotes/origin/main", "main")
    _git(repo, "checkout", "-q", "zweig")
    return repo


def test_regel_e_vergleicht_gegen_merge_base_nicht_gegen_vorgerueckte_main(tmp_path, ausnahmen):
    """#4038: Rueckt main waehrend des Laufs vor und senkt den Hoechststand, darf der
    unveraenderte Zweig nicht rot werden; er wird gegen den Stand verglichen, auf dem er aufbaut."""
    from functools import partial

    from tests.helpers.katalog_verarbeitung_scan import _git_show, _merge_base
    repo = _repo_mit_vorgerueckter_main(tmp_path, vorher=298, nachher=284)
    main, grund = lade_main_ausnahmen(partial(_git_show, repo=repo), partial(_merge_base, repo=repo))
    assert main is not None, grund
    assert main["hoechststand"] == 298
    zweig_liste = {"hoechststand": 298, "eintraege": {}}
    assert vergleiche_mit_main(zweig_liste, main) == []
    # Zusicherung bleibt voll: ein Anstieg gegenueber dem Aufbau-Stand ist weiter rot.
    assert vergleiche_mit_main({"hoechststand": 299, "eintraege": {}}, main)

