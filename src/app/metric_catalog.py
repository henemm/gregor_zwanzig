"""
MetricCatalog - Single Source of Truth for weather metrics.

SPEC: docs/specs/modules/weather_config.md v2.0

Defines all available weather metrics with:
- ForecastDataPoint field mapping
- Provider availability
- UI labels and units
- Default aggregations
- Formatter column definitions
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from collections.abc import Mapping
from typing import TYPE_CHECKING, Optional

logger = logging.getLogger(__name__)

if TYPE_CHECKING:
    from app.models import UnifiedWeatherDisplayConfig
    from app.profile import ActivityProfile


@dataclass(frozen=True)
class MetricDefinition:
    """Definition of a single weather metric."""
    id: str
    label_de: str
    unit: str
    dp_field: str
    category: str  # temperature, wind, precipitation, atmosphere, winter
    default_aggregations: tuple[str, ...]
    compact_label: str
    col_key: str
    col_label: str
    providers: dict[str, bool]
    default_enabled: bool = True
    friendly_label: str = ""
    summary_fields: dict[str, str] = field(default_factory=dict)
    default_change_threshold: Optional[float] = None
    # #1435 E1a: Alarmfaehigkeit haengt am Paar (Groesse, Auswertung).
    # alert_metrics: Auswertung -> Alarm-Identitaet (AlertMetric-Wert), strukturell
    # parallel zu summary_fields. Nur Identitaeten, die die Auswertungskette
    # (weather_change_detection._ALERT_METRIC_TO_CATALOG_ID) auch erreichen kann --
    # sonst waere es ein Bedienelement ohne Wirkung (Epic #1374 Invariante 1).
    alert_metrics: dict[str, str] = field(default_factory=dict)
    # Aenderungsraten-Alarm: KEINE Auswertung, deshalb orthogonal zu alert_metrics
    # (dessen Schluessel muessen echte Auswertungen aus _AGGREGATION_ORDER sein).
    change_alert_metric: Optional[str] = None
    display_unit: str = ""  # Unit for legend if different from `unit` (e.g. "km" for visibility)
    # RISK-04: Configurable display/risk thresholds (catalog defaults)
    display_thresholds: dict[str, float] = field(default_factory=dict)
    risk_thresholds: dict[str, float] = field(default_factory=dict)
    exposition_risk_thresholds: dict[str, float] = field(default_factory=dict)
    # Issue #435: Format-Modi pro Metrik. SPEC docs/specs/modules/issue_435_metric_format_modes.md
    # Erlaubte Werte: "raw" | "scale" | "simplified" | "symbol"
    format_modes: tuple[str, ...] = ("raw",)
    default_format_mode: str = "raw"
    # Issue #1948 S3: die Groesse ist eine Stufenleiter (0-3), keine Messzahl --
    # Alarm-SMS rendert sie als Buchstaben (LEVELS, output/tokens/metrics.py)
    # statt als Rohzahl. Bewusst getrennt von default_format_mode="symbol", das
    # auch nicht-stufige Groessen wie CAPE traegt.
    is_level: bool = False
    # Issue #710/#715: selectable=False excludes a metric from the user-visible
    # catalog (get_all_metrics(), /api/metrics) while keeping it in _METRICS for
    # internal computation/aggregation (e.g. confidence for forecast hints).
    # PO-Regel (dauerhaft): confidence ist KEINE waehlbare Wetter-Metrik.
    selectable: bool = True
    # Issue #914 Slice 1: Alert-Render-Stammdaten (Single Source of Truth)
    sms_code: str = ""           # GSM-7-tauglicher Token (1–2 Großbuchstaben, ASCII), kollisionsfrei
    # Fix #1887 E6 Scheibe A: das tatsaechlich in der Trip-Kurzform gesendete
    # Kuerzel dieser Groesse -- bewusst GETRENNT von sms_code (das fuer
    # Compare-/Alarm-SMS gilt und mit demselben Kuerzel wie eine andere
    # Groesse kollidieren darf, s. temperature/temperature_cold/wind_chill).
    # Quelle fuer SMS_MULTI_SYMBOLS_BY_METRIC (dort abgeleitet, nicht mehr
    # danebengepflegt).
    sms_multi_symbols: tuple[str, ...] = ()
    decimals: Optional[int] = None  # Rundungsstellen für Darstellung; None => Einheit-Heuristik
    cmp: str = ""                # "über" | "unter" — Seite, auf der die Schwelle alarmiert
    # Issue #952: Kurzform-Label für Nicht-SMS-Alert-Renderer (E-Mail/Telegram/Betreff).
    # Fällt in get_alert_label() auf label_de zurück, wenn leer.
    alert_label: str = ""
    # #3923: Katalogschluessel der absoluten Bezugs-Pille (Trip-Mail); leer = keine.
    pille_key: str = ""
    # Issue #914 / ADR-0010: Vorboten-Metriken haben sms_code + default_change_threshold
    # für Katalog-Vollständigkeit, lösen aber KEINEN Abweichungs-Alert aus.
    # from_alert_rules() ignoriert is_precursor=True.
    is_precursor: bool = False
    # Issue #1552: reine Zusatz-Markierung "gehoert zum Trip-Anlege-Standard",
    # unabhaengig von default_enabled (das Orte/Abonnements weiter versorgt).
    # Gesetzt auf genau 7 Groessen mit expliziter Rangfolge (Reihenfolge der
    # Sieben-ID-Liste in DEFAULT_TRIP_METRIC_IDS, trip_metric_ids.py).
    trip_default_rank: Optional[int] = None
    # Issue #3642: Groesse ist dem Trip vorbehalten und wird im Ortsvergleich
    # NIE angeboten (PO 2026-08-19, #1848 Scheibe C). Anker der
    # Trip-Exklusivitaets-Wache -- ersetzt den frueheren "(Gehzeit)"-Label-Anker.
    trip_exklusiv: bool = False
    # Issue #2417 AC-23: EINZIGE Definitionsstelle der Bedeutung jedes
    # Wetter-Kuerzels (Schluessel = Kuerzel wie in der SMS, ohne Grammatik-
    # Doppelpunkt). CODES (en) und KUERZEL (de) lesen sie zur Laufzeit.
    kuerzel_bedeutung_en: dict[str, str] = field(default_factory=dict)
    kuerzel_bedeutung_de: dict[str, str] = field(default_factory=dict)
    # Issue #2662 / ADR-0104: englische Anzeigenamen (Klasse 2 "voll" und
    # "Alarm-Kurzform", ADR-0042). Gesetzt ueber _ENGLISH_NAMES unten; leer
    # bedeutet Rueckfall auf die deutschen Felder. Token bleiben unberuehrt.
    label_en: str = ""
    alert_label_en: str = ""
    friendly_label_en: str = ""
    # Issue #3710 (PO-Regel 2): Symbol vor jeder Telegram-Wertzeile
    # ("Symbol Label Wert"). Sprachneutral, kein Protokoll-Token; gesetzt
    # ueber _SYMBOLE unten (eine Quelle, kein Literal im Renderer).
    symbol: str = ""
    # Issue #3840: Zeile des gedrehten Telegram-Ausblicks. ``None`` = keine eigene
    # Zeilenbezeichnung (Katalog-Label), sonst Einheit hinter dem Zeilennamen
    # (``""`` = Name ohne Einheit); Name im i18n-Katalog ``telegram.ausblick_zeile.<id>``.
    # Gesetzt ueber _AUSBLICK_EINHEIT unten (PO-Wortlaut Issue #3840).
    ausblick_einheit: Optional[str] = None
    # Issue #3903: Feld (Stundenpunkt und Tagesaggregat) mit dem Merkmal "Daten fehlen".
    luecken_feld: Optional[str] = None
    # Issue #4095 (#4019): Metrik-Wissen der Dienste und Kanal-Bausteine, das
    # vorher als Kennungs-Liste neben dem Katalog stand. Leser: Ableitungen in
    # ``output.metric_format`` bzw. die Dienste direkt am Eintrag.
    # Vortagsvergleich: Feld des DayComparisonEntry (= hat Richtungswort),
    # eigene Spuerbarkeits-Schwelle, von dieser Metrik verdraengte Kennungen.
    vortag_feld: Optional[str] = None
    vortag_salienz: Optional[float] = None
    vortag_verdraengt: tuple[str, ...] = ()
    # Telegram-Drilldown: Bestands-Button-Token und zweites Abruffeld.
    drilldown_token: Optional[str] = None
    drilldown_zusatzfeld: Optional[str] = None
    # Stundenfeld ist eine Aufzaehlung: Name der Enum-Klasse in ``app.models``
    # und i18n-Praefix der Klartexte (Befehls-Antwort).
    aufzaehlung: Optional[str] = None
    aufzaehlung_i18n: Optional[str] = None
    # Rang der Auto-Verteilung (channel_layout.METRIC_PRIORITY), hoeher = wichtiger.
    kanal_prioritaet: Optional[int] = None
    # Zusammengefuehrte Richtung steht in der Windzelle (keine eigene Spalte).
    windzelle_richtung: bool = False
    # Invers-Min-Kuerzel (SMS) liest die Ampel dieser Metrik.
    invers_min_ampel: bool = False
    # Issue #4091: Zeilenbildung der Trip-Mail (metric_format.nacht_wert,
    # in_fremder_spalte, nacht_hinweis_minimum). nacht_aggregation: "" =
    # Regelfall aus default_aggregations, "stufe_max" = hoechste Stufe,
    # "letzter" = letzter Wert des 2h-Blocks.
    nacht_aggregation: str = ""
    # Nachtblock zeigt das Minimum und nennt es im Hinweis unter der Tabelle.
    nacht_hinweis_minimum: bool = False
    # Kennung der Groesse, in deren Spalte diese im Format "scale" erscheint.
    in_spalte_von: str = ""
    # Issue #4092: Pille der Trip-Mail. Rang = Reihenfolge (None = keine Pille),
    # Klasse 1 = Ereignis (mit Uhrzeit), 2 = Bereich/Kontext; Aggregation =
    # (Feld, „gefuehlt“-Praefix, Nachkommastellen) der Spannen-Pille; Form =
    # Darstellungsname des Pillenbaus. Gesetzt ueber _PILLE unten.
    pille_rang: Optional[int] = None
    pille_klasse: Optional[int] = None
    pille_aggregation: Optional[tuple] = None
    pille_form: Optional[str] = None
    # Issue #4094: Telegram-Schmalform und Alarm-Bausteine. tiefst_quelle:
    # Tiefstwert-Quelle der Wanderextrema/Nachtzeile ("min" = Temperatur,
    # "gefuehlt" = gefuehlte Temperatur, "" = keine); stufenwert: Stundenwert
    # ist eine Stufe (Ordinale), keine Zahl; hagel_aussage: Alarm traegt das
    # Hagel-Kennzeichen; ampel_seite_label: i18n-Schluessel der
    # Seitenbeschriftung im Ampel-Alarm.
    tiefst_quelle: str = ""
    stufenwert: bool = False
    hagel_aussage: bool = False
    ampel_seite_label: str = ""
    # Issue #4093: Spalten der Mails. Ausblick-/Stunden-Rang = Stelle in der
    # festen Ausblick-Grundmenge bzw. Stunden-Grundauswahl (None = nicht dabei);
    # Alt-Schluessel = historischer Kurzschluessel der Orte-Stundenauswahl;
    # Sonderform/Stundenform/Stufenform = Darstellungsnamen (nie Kennungen).
    # Gesetzt ueber _MAIL_SPALTE unten.
    ausblick_rang: Optional[int] = None
    stunden_grundrang: Optional[int] = None
    stunden_alt_schluessel: Optional[str] = None
    zell_sonderform: Optional[str] = None
    stunden_form: Optional[str] = None
    stunden_stufen_form: Optional[str] = None

    @property
    def has_friendly_format(self) -> bool:
        return bool(self.friendly_label)

    def label(self, lang: str = "de") -> str:
        """Voller Anzeigename in ``lang`` (en ohne Eintrag: deutsch)."""
        return (self.label_en or self.label_de) if lang == "en" else self.label_de

    def alert_label_for(self, lang: str = "de") -> str:
        """Alarm-Kurzform in ``lang``; en: alert_label_en > label_en > deutsch."""
        deutsch = self.alert_label or self.label_de
        if lang == "en":
            return self.alert_label_en or self.label_en or deutsch
        return deutsch

    def friendly_label_for(self, lang: str = "de") -> str:
        """Klartext-/Symbol-Label in ``lang`` (heute sprachneutral)."""
        if lang == "en":
            return self.friendly_label_en or self.friendly_label
        return self.friendly_label


# Issue #1468: Auswertung "Beginn des Ereignisses". Bewusst KEIN Eintrag in
# `_AGGREGATION_ORDER` -- der Beginn ist keine vom Nutzer waehlbare
# Zusammenfassung einer Stundenreihe, sondern ein Zeitpunkt. Er traegt
# trotzdem einen `summary_fields`-Schluessel, weil das Alarm-Protokoll (#1954)
# seine Register-Paare ueber genau diese Zuordnung bildet.
ONSET_AGGREGATION: str = "onset"

# --- Metric Registry ---

_METRICS: list[MetricDefinition] = [
    # === TEMPERATURE ===
    MetricDefinition(
        id="temperature", label_de="Temperatur", unit="°C",
        vortag_feld="temp_max", kanal_prioritaet=95,  # #4095
        tiefst_quelle="min", ampel_seite_label="alarm.ampel.label.temp_max",  # #4094
        kuerzel_bedeutung_en={"T": "temp"}, kuerzel_bedeutung_de={"T": "Temperatur"},
        dp_field="t2m_c", category="temperature",
        default_aggregations=("min", "max", "avg"),
        nacht_hinweis_minimum=True,  # #4091
        compact_label="T", col_key="temp", col_label="Temp",
        providers={"openmeteo": True, "geosphere": True},
        summary_fields={"min": "temp_min_c", "max": "temp_max_c", "avg": "temp_avg_c"},
        default_change_threshold=5.0,
        # #1435 E1a: beide Richtungen haengen an der SICHTBAREN Groesse; die
        # interne Pseudo-Groesse temperature_cold bleibt ohne Deklaration.
        alert_metrics={"min": "temperature_min", "max": "temperature_max"},
        change_alert_metric="temperature_change",
        # Issue #1377 Scheibe A (PO-Entscheidung 2026-07-28): beidseitige
        # Ampel-Schwellen -- Hitze (yellow/orange/red) UND Kaelte
        # (yellow_lt/orange_lt/red_lt). Identisch zu wind_chill (s. dort).
        display_thresholds={
            "yellow": 28.0, "orange": 31.0, "red": 34.0,
            "yellow_lt": 0.0, "orange_lt": -5.0, "red_lt": -15.0,
        },
        # #2417 AC-12: "T" statt "D" -- "D" bedeutet in der SMS allein den
        # Tageshoechstwert (temperature_day_high).
        sms_code="T", decimals=0, cmp="über", alert_label="Temp",
        trip_default_rank=1,  # Issue #1552: Trip-Anlege-Standard, Rang 1
    ),
    # Issue #914: Internal-only entry for AlertMetric.TEMPERATURE_MIN (Kältealarm).
    # cmp="unter" because cold alarm fires when temp_min_c FALLS BELOW threshold.
    # selectable=False: never shown in user catalog or /api/metrics.
    # The "temperature" entry (above) covers the warm direction (cmp="über").
    MetricDefinition(
        id="temperature_cold", label_de="Tiefsttemperatur-Alarm", unit="°C",
        ampel_seite_label="alarm.ampel.label.temp_min",  # #4094
        dp_field="t2m_c", category="temperature",
        default_aggregations=("min",),
        compact_label="TN", col_key="temp_cold", col_label="TmpMin",
        providers={"openmeteo": True, "geosphere": True},
        summary_fields={"min": "temp_min_c"},
        # #2417 AC-28: "T" statt "N" (N = Nachtwert). Dieselbe Temperatur wie
        # "temperature"; eigene Kuerzel-Bedeutung entfaellt bewusst.
        sms_code="T", decimals=0, cmp="unter", alert_label="Temp",
        selectable=False,
    ),
    # Issue #1484: Nacht-Tiefsttemperatur am Etappenziel als EIGENE waehlbare
    # Groesse, getrennt von "temperature" (K/D). PO 2026-08-03: "N soll
    # getrennt waehlbar sein." Traegt das N-Kuerzel der Trip-SMS (Bindung:
    # sms_trip.SMS_MULTI_SYMBOLS_BY_METRIC), erscheint nur im Abend-Briefing.
    # NICHT temperature_cold (Alarm-Pseudogroesse, #914, s.o.). Der Wert
    # entsteht im Nachtfenster (day_window.night_temp_min_c), nicht aus einem
    # Etappen-Aggregat. Issue #3945: der Schluessel "night" ist wie "onset"
    # keine waehlbare Auswertung (nicht in _AGGREGATION_ORDER, also weder Pille
    # noch Spalte), nur der Rueckweg Feld -> Groesse fuer den Alarm "Nacht".
    MetricDefinition(
        id="temperature_night", label_de="Tiefsttemperatur Nacht", unit="°C",
        tiefst_quelle="min",  # #4094
        kuerzel_bedeutung_en={"N": "night"}, kuerzel_bedeutung_de={"N": "Nacht"},
        dp_field="t2m_c", category="temperature",
        default_aggregations=("min",),
        compact_label="TN", col_key="temp_night", col_label="Night",
        providers={"openmeteo": True, "geosphere": True},
        # Fix #1887 E6 Scheibe A (AC-3): der DEC-8-Kompromiss "TN" ist
        # aufgehoben, nicht nur verschoben -- "TN" erreichte KEINEN der
        # beiden get_sms_code()-Leser (comparison.py:647, alert/render.py:93)
        # und war damit ein toter Wert. Das tatsaechlich gesendete Kuerzel
        # "N" traegt jetzt ausschliesslich sms_multi_symbols; sms_code ist
        # leer (deckt sich mit "nicht gesetzt", get_sms_code() liefert "").
        sms_code="",
        sms_multi_symbols=("N",),
        summary_fields={"night": "temp_night_min_c"},
        decimals=0, cmp="unter", alert_label="Nacht",
    ),
    # Issue #1728 Scheibe 1: Tages-Tief und Tages-Hoch der GEMESSENEN
    # Temperatur als je eigene waehlbare Groesse (PO 2026-08-11), Muster
    # temperature_night (#1484, s.o.). Reine Sichtbarkeits-Gates fuer die
    # SMS-Token K/D: KEINE summary_fields (= keine Auswertungs-Pills, keine
    # Tabellenspalte), keine Alarm-Deklaration. Der Zahlenwert kommt
    # unveraendert aus sms_trip.py (seit #3091 Tagesfenster).
    # #3091: Fenster ist das TAGESFENSTER (build_day_window_points), wie bei
    # allen Ueberblickswerten (PO 2026-11-30, ADR-0035); die Gehzeit-
    # Fensterung (#1417) ist abgeloest; der Label-Zusatz "(Gehzeit)" ist seit
    # #3642 entfernt. Die Kennung bleibt trotzdem von temperature_min/_max
    # (Alarm-Vokabular, models.py:1123-1124) getrennt.
    MetricDefinition(
        id="temperature_day_low", label_de="Tages-Tiefsttemperatur",
        kuerzel_bedeutung_en={"L": "day min"}, kuerzel_bedeutung_de={"L": "Tagestiefstwert"},
        unit="°C", dp_field="t2m_c", category="temperature",
        default_aggregations=("min",),
        compact_label="L", col_key="temp_day_low", col_label="DayMin",
        providers={"openmeteo": True, "geosphere": True},
        sms_code="L", sms_multi_symbols=("L",), decimals=0,
        trip_default_rank=8,  # Issue #1728: neue Rangstufe, keine Umnummerierung
        trip_exklusiv=True,
    ),
    # Wie temperature_day_low, Gegenrichtung. Fix #1887 E6 Scheibe A (AC-3):
    # der DEC-8-Kompromiss "TD" ist aufgehoben, nicht nur verschoben -- "TD"
    # erreichte KEINEN der beiden get_sms_code()-Leser und war damit ein toter
    # Wert.
    # Fix #2232: sms_code bleibt LEER -- gemessen (2026-09-09), nicht
    # uebersehen. Der Ortsvergleich erreicht diese Groesse seit #2232 sehr wohl
    # (ueber compare_metric_catalog.kuerzel_metric_id), der frueher hier
    # vermerkte Grund ("kein get_sms_code()-Leser") ist also entfallen. Ein
    # sms_code="D" waere aber eine Doppelvergabe mit "temperature" (sms_code
    # "D", gelesen vom Alarm-Pfad alert/render.py::_code) und liesse drei
    # bestehende Eindeutigkeits-Waechter rot werden. Das gesendete Kuerzel
    # steht stattdessen weiterhin ausschliesslich in sms_multi_symbols und wird
    # ueber kurzform_kuerzel() aufgeloest -- DIESELBE Rangfolge, die auch
    # /api/sms-symbols und compact_label benutzen.
    # #3091: Fenster ist das TAGESFENSTER (build_day_window_points); die
    # Gehzeit-Fensterung ist abgeloest, Label-Zusatz "(Gehzeit)" seit #3642 weg. Das
    # KUERZEL "D" ("Tageshoechst") wird mit temperature geteilt -- die Kennung
    # selbst bleibt trip-exklusiv (#1848 Scheibe C).
    MetricDefinition(
        id="temperature_day_high", label_de="Tages-Höchsttemperatur",
        kuerzel_bedeutung_en={"D": "day max"}, kuerzel_bedeutung_de={"D": "Tageshöchstwert"},
        unit="°C", dp_field="t2m_c", category="temperature",
        default_aggregations=("max",),
        compact_label="D", col_key="temp_day_high", col_label="DayMax",
        providers={"openmeteo": True, "geosphere": True},
        sms_code="",
        sms_multi_symbols=("D",),
        decimals=0,
        trip_default_rank=9,
        trip_exklusiv=True,
    ),
    MetricDefinition(
        id="wind_chill", label_de="Gefühlte Temperatur", unit="°C",
        tiefst_quelle="gefuehlt",  # #4094
        vortag_feld="wind_chill_min", vortag_salienz=3.0,  # #4095
        vortag_verdraengt=("temperature",), kanal_prioritaet=70, invers_min_ampel=True,
        kuerzel_bedeutung_en={"TF": "feels like"}, kuerzel_bedeutung_de={"TF": "gefühlt"},
        dp_field="wind_chill_c", category="temperature",
        default_aggregations=("min", "max"),
        compact_label="TF", col_key="felt", col_label="Feels",
        providers={"openmeteo": True, "geosphere": True},
        summary_fields={"min": "wind_chill_min_c", "max": "wind_chill_max_c"},
        # Issue #889 / ADR-0010: Vorboten-Metrik — kein Abweichungs-Alert.
        # is_precursor=True verhindert Alerts in from_alert_rules.
        # Issue #2955: Katalogflag gesetzt (Reiter Wetter zeigt „Vorbote, kein Alarm“).
        default_change_threshold=None, is_precursor=True,
        # Issue #1377 Scheibe A (PO-Entscheidung 2026-07-28): dieselben Werte
        # wie "temperature" -- zwei Spalten mit demselben Mass duerfen nicht
        # verschieden faerben. risk_thresholds (Alarme) bleibt unangetastet,
        # das ist ein anderer Zweck.
        display_thresholds={
            "yellow": 28.0, "orange": 31.0, "red": 34.0,
            "yellow_lt": 0.0, "orange_lt": -5.0, "red_lt": -15.0,
        },
        risk_thresholds={"high_lt": -20.0},
        # Issue #1362 Scheibe S5b: sms_code = bestehender compact_label (keine
        # neue Abkuerzungsregel, s. Spec compare_kanal_metriken.md Punkt 3).
        sms_code="TF",
    ),
    # Issue #1660 Scheibe A: gefuehlte Nacht-Tiefsttemperatur am Etappenziel
    # als EIGENE waehlbare Groesse, getrennt von "wind_chill" (FK/FD).
    # Exakt nach dem Muster von "temperature_night" (#1484, s.o.) -- nur auf
    # der gefuehlten Seite. Traegt das FN-Kuerzel der Trip-SMS (Bindung:
    # sms_trip.SMS_MULTI_SYMBOLS_BY_METRIC), erscheint nur im Abend-Briefing.
    # Der Wert entsteht im Nachtfenster (day_window.night_wind_chill_min_c),
    # nicht aus einem Etappen-Aggregat -- deshalb keine summary_fields (=
    # keine Auswertungs-Pill, keine Tabellenspalte) und keine
    # Alarm-Deklaration (Kaeltealarm bleibt temperature_cold, der gefuehlte
    # Risikowert bleibt bei "wind_chill"). Fix #1887 E6 Scheibe A
    # (PO-Entscheid): "WC" (vormals Wintersport-Tageskennzahl bei
    # "wind_chill") entfaellt ERSATZLOS -- verdoppelte nachweislich "FK".
    MetricDefinition(
        id="wind_chill_night", label_de="Gefühlte Tiefsttemperatur Nacht",
        tiefst_quelle="gefuehlt",  # #4094
        kuerzel_bedeutung_en={"FN": "N feels like"}, kuerzel_bedeutung_de={"FN": "N gefühlt"},
        unit="°C", dp_field="wind_chill_c", category="temperature",
        default_aggregations=("min",),
        compact_label="TFN", col_key="felt_night", col_label="NightF",
        providers={"openmeteo": True, "geosphere": True},
        # sms_code = "FN": identisch mit dem SMS-Token-Symbol, das die
        # Groesse traegt (#1435 E3b Registerkonformitaet) -- kollisionsfrei
        # geprueft gegen alle heutigen sms_code-Werte des Katalogs.
        sms_code="FN",
        sms_multi_symbols=("FN",),
        decimals=0,
    ),
    # Issue #1728 Scheibe 1: dieselbe Aufloesung auf der GEFUEHLTEN Seite
    # (SMS-Token FK/FD), Muster wind_chill_night (#1660 A, s.o.). Ebenfalls
    # reine Sichtbarkeits-Gates ohne summary_fields und ohne Alarm.
    # KEIN trip_default_rank -- folgt exakt der heutigen Lage von
    # "wind_chill" (waehlbar, aber bei neuen Trips nicht vorbelegt, DEC-7).
    # Fix #1887 E6 Scheibe A (PO-Entscheid): "WC" (vormals Wintersport-
    # Tageskennzahl bei "wind_chill") entfaellt ERSATZLOS -- verdoppelte
    # nachweislich "FK" (identisches Feld, Fenster, Aggregation).
    # #3091: Fenster ist das TAGESFENSTER (build_day_window_points); die
    # Gehzeit-Fensterung ist abgeloest, Label-Zusatz "(Gehzeit)" seit #3642 weg.
    MetricDefinition(
        id="wind_chill_day_low",
        kuerzel_bedeutung_en={"FL": "L feels like"}, kuerzel_bedeutung_de={"FL": "L gefühlt"},
        label_de="Gefühlte Tages-Tiefsttemperatur",
        unit="°C", dp_field="wind_chill_c", category="temperature",
        default_aggregations=("min",),
        compact_label="FL", col_key="felt_day_low", col_label="DayMinF",
        providers={"openmeteo": True, "geosphere": True},
        sms_code="FL", sms_multi_symbols=("FL",), decimals=0,
        trip_exklusiv=True,
    ),
    # #3091: Fenster ist das TAGESFENSTER (build_day_window_points); die
    # Gehzeit-Fensterung ist abgeloest, Label-Zusatz "(Gehzeit)" seit #3642 weg.
    MetricDefinition(
        id="wind_chill_day_high",
        kuerzel_bedeutung_en={"FD": "D feels like"}, kuerzel_bedeutung_de={"FD": "D gefühlt"},
        label_de="Gefühlte Tages-Höchsttemperatur",
        unit="°C", dp_field="wind_chill_c", category="temperature",
        default_aggregations=("max",),
        compact_label="FD", col_key="felt_day_high", col_label="DayMaxF",
        providers={"openmeteo": True, "geosphere": True},
        sms_code="FD", sms_multi_symbols=("FD",), decimals=0,
        trip_exklusiv=True,
    ),
    MetricDefinition(
        id="humidity", label_de="Luftfeuchte", unit="%",
        vortag_feld="humidity_avg", vortag_salienz=12.0, kanal_prioritaet=25,  # #4095
        kuerzel_bedeutung_en={"HU": "humidity"}, kuerzel_bedeutung_de={"HU": "Luftfeuchte"},
        dp_field="humidity_pct", category="temperature",
        default_aggregations=("avg",),
        compact_label="H", col_key="humidity", col_label="Humid",
        providers={"openmeteo": True, "geosphere": True},
        default_enabled=False,
        summary_fields={"avg": "humidity_avg_pct"},
        # Issue #889 / ADR-0010: Vorboten-Metrik — kein Abweichungs-Alert.
        # is_precursor=True verhindert Alerts in from_alert_rules.
        default_change_threshold=None,
        sms_code="HU", decimals=0, cmp="über", is_precursor=True, alert_label="Feuchte",
    ),
    MetricDefinition(
        id="dewpoint", label_de="Taupunkt", unit="°C",
        vortag_feld="dewpoint_avg", vortag_salienz=3.0, kanal_prioritaet=20,  # #4095
        kuerzel_bedeutung_en={"DP": "dew point"}, kuerzel_bedeutung_de={"DP": "Taupunkt"},
        dp_field="dewpoint_c", category="temperature",
        default_aggregations=("avg",),
        # Issue #1453: "Cond°" benannte keine Groesse (Taupunkt ist kein
        # Kondensationsgrad) -- die Kurzform nennt jetzt die Groesse selbst.
        compact_label="DP", col_key="dewpoint", col_label="Dew",
        providers={"openmeteo": True, "geosphere": True},
        default_enabled=False,
        summary_fields={"avg": "dewpoint_avg_c"},
        # Issue #889 / ADR-0010: Vorboten-Metrik — kein Abweichungs-Alert.
        # Issue #2955: Katalogflag gesetzt (Reiter Wetter zeigt „Vorbote, kein Alarm“).
        default_change_threshold=None, is_precursor=True,
        # Issue #1362 Scheibe S5b: sms_code = bestehender compact_label.
        sms_code="DP",
    ),
    # === WIND ===
    MetricDefinition(
        id="wind", label_de="Wind", unit="km/h",
        vortag_feld="wind_max", drilldown_token="wind", kanal_prioritaet=90,  # #4095
        kuerzel_bedeutung_en={"W": "wind km/h"}, kuerzel_bedeutung_de={"W": "Wind km/h"},
        dp_field="wind10m_kmh", category="wind",
        default_aggregations=("max",),
        compact_label="W", col_key="wind", col_label="Wind",
        providers={"openmeteo": True, "geosphere": True},
        summary_fields={"max": "wind_max_kmh"},
        default_change_threshold=20.0,
        # #1435 E1a: Wind hat KEINEN absoluten Alarm -- "wind_gust" gehoert
        # ausschliesslich zu "gust" (Entkreuzung, AC-1).
        change_alert_metric="wind_change",
        display_thresholds={"yellow": 30.0, "orange": 50.0, "red": 70.0},
        risk_thresholds={"medium": 50.0, "high": 70.0},
        exposition_risk_thresholds={"medium": 30, "high": 50},
        format_modes=("raw", "simplified"),
        default_format_mode="raw",
        sms_code="W", decimals=0, cmp="über", alert_label="Wind",
        trip_default_rank=2,  # Issue #1552: Trip-Anlege-Standard, Rang 2
    ),
    MetricDefinition(
        id="gust", label_de="Böen", unit="km/h",
        vortag_feld="gust_max", kanal_prioritaet=88,  # #4095
        kuerzel_bedeutung_en={"G": "gusts"}, kuerzel_bedeutung_de={"G": "Böen"},
        dp_field="gust_kmh", category="wind",
        default_aggregations=("max",),
        compact_label="G", col_key="gust", col_label="Gust",
        providers={"openmeteo": True, "geosphere": True},
        summary_fields={"max": "gust_max_kmh"},
        default_change_threshold=20.0,
        alert_metrics={"max": "wind_gust"},  # #1435 E1a
        # Issue #1377 Scheibe A (PO-Entscheidung 2026-07-28): 30/45/60 statt
        # 50/65/80 -- vormals wich der Punkt-/Klartext-Wert von der
        # Zellfarbe derselben Mail ab, die schon 30 km/h nutzte.
        display_thresholds={"yellow": 30.0, "orange": 45.0, "red": 60.0},
        risk_thresholds={"medium": 50.0, "high": 70.0},
        exposition_risk_thresholds={"medium": 40, "high": 60},
        format_modes=("raw", "simplified"),
        default_format_mode="raw",
        sms_code="G", decimals=0, cmp="über", alert_label="Böen",
        trip_default_rank=3,  # Issue #1552: Trip-Anlege-Standard, Rang 3
    ),
    MetricDefinition(
        id="wind_direction", label_de="Windrichtung", unit="°",
        kanal_prioritaet=40, windzelle_richtung=True,  # #4095
        kuerzel_bedeutung_en={"WD": "wind dir"}, kuerzel_bedeutung_de={"WD": "Windrichtung"},
        dp_field="wind_direction_deg", category="wind",
        default_aggregations=("avg",),
        compact_label="WD", col_key="wind_dir", col_label="WDir",
        providers={"openmeteo": True, "geosphere": True},
        default_enabled=False,
        summary_fields={"avg": "wind_direction_avg_deg"},
        friendly_label="N/S/W/E",
        # Circular mean: no numeric delta comparison for alerts
        format_modes=("raw", "scale"),
        default_format_mode="scale",
        # Issue #1362 Scheibe S5b: sms_code = bestehender compact_label.
        sms_code="WD",
        in_spalte_von="wind",  # #4091: im Format "scale" in der Windspalte
    ),
    # === PRECIPITATION ===
    MetricDefinition(
        id="precipitation", label_de="Niederschlag", unit="mm",
        vortag_feld="precip_sum", drilldown_token="precip", kanal_prioritaet=78,  # #4095
        ampel_seite_label="alarm.ampel.label.precip",  # #4094
        kuerzel_bedeutung_en={"R": "rain mm"}, kuerzel_bedeutung_de={"R": "Regen mm"},
        dp_field="precip_1h_mm", category="precipitation",
        default_aggregations=("sum",),
        compact_label="R", col_key="precip", col_label="Rain",
        providers={"openmeteo": True, "geosphere": True},
        summary_fields={"sum": "precip_sum_mm",
                        ONSET_AGGREGATION: "precip_heavy_onset_utc"},  # #1468
        default_change_threshold=10.0,
        alert_metrics={"sum": "precipitation_sum",
                       ONSET_AGGREGATION: "precipitation_heavy_onset"},  # #1435 E1a, #1468
        change_alert_metric="precipitation_change",
        display_thresholds={"yellow": 1.0, "orange": 5.0, "red": 10.0},
        risk_thresholds={"medium": 20.0},
        format_modes=("raw", "simplified"),
        default_format_mode="raw",
        sms_code="R", decimals=1, cmp="über", alert_label="Niedersch",
        trip_default_rank=4,  # Issue #1552: Trip-Anlege-Standard, Rang 4
    ),
    MetricDefinition(
        id="rain_probability", label_de="Regenwahrscheinlichkeit", unit="%",
        vortag_feld="pop_max", vortag_salienz=12.0, kanal_prioritaet=85,  # #4095
        kuerzel_bedeutung_en={"PR": "rain %"},
        kuerzel_bedeutung_de={"PR": "Regenwahrscheinlichkeit %"},
        dp_field="pop_pct", category="precipitation",
        default_aggregations=("max",),
        compact_label="P%", col_key="pop", col_label="Rain%",
        providers={"openmeteo": True, "geosphere": False},
        default_enabled=False,
        summary_fields={"max": "pop_max_pct"},
        # Issue #889 / ADR-0010: Vorboten-Metrik — kein Abweichungs-Alert über
        # from_alert_rules (is_precursor=True). default_change_threshold gesetzt
        # für Katalog-Vollständigkeit (sms_code PR).
        default_change_threshold=20.0,
        display_thresholds={"yellow": 30.0, "orange": 60.0, "red": 80.0},
        risk_thresholds={"medium": 80},
        # Issue #3156: Einfach (Wortstufe im Text, Ampelpunkt im HTML) laut
        # STELLEN_ZWEI_FORMEN; Standard bleibt die Zahl.
        format_modes=("raw", "simplified"),
        default_format_mode="raw",
        sms_code="PR", decimals=0, cmp="über", is_precursor=True, alert_label="Regen%",
    ),
    # === FORECAST CONFIDENCE (Issue #121) ===
    # Issue #710/#715 PO-Regel (dauerhaft): confidence ist KEINE waehlbare
    # Wetter-Metrik. selectable=False schliesst sie aus dem user-sichtbaren
    # Katalog aus. Die MetricDefinition bleibt fuer interne Berechnung/
    # Aggregation/Vorhersage-Hinweis (build_confidence_hint) erhalten.
    # #3814 (ADR-0093, #2233): kein SMS-Kuerzel, daher keine kuerzel_bedeutung —
    # sonst erklaert die Kuerzel-Hilfe (codes_text) ein „C", das in keiner SMS steht.
    MetricDefinition(
        id="confidence", label_de="Sicherheit", unit="%",
        kanal_prioritaet=8,  # #4095
        dp_field="confidence_pct", category="atmosphere",
        default_aggregations=("min",),
        compact_label="Conf", col_key="confidence", col_label="Conf",
        providers={"openmeteo": True, "geosphere": False},
        summary_fields={"min": "confidence_pct_min"},
        default_enabled=False,
        selectable=False,
    ),
    MetricDefinition(
        id="thunder", label_de="Gewitter", unit="",
        stufenwert=True, hagel_aussage=True,  # #4094
        # #4095: Vortag nur bei Stufenwechsel (Salienz 0,5); Drilldown holt Hagel mit.
        vortag_feld="thunder", vortag_salienz=0.5, drilldown_token="thunder",
        drilldown_zusatzfeld="hail_flag", aufzaehlung="ThunderLevel", kanal_prioritaet=60,
        kuerzel_bedeutung_en={"TH": "thunder", "TH+": "next stage"},
        kuerzel_bedeutung_de={"TH": "Gewitter", "TH+": "Gewitter Folge-Etappe"},
        dp_field="thunder_level", category="precipitation",
        default_aggregations=("max",),
        nacht_aggregation="stufe_max",  # #4091
        compact_label="⚡", col_key="thunder", col_label="Thdr",
        providers={"openmeteo": True, "geosphere": False},
        summary_fields={"max": "thunder_level_max",
                        ONSET_AGGREGATION: "thunder_onset_utc"},  # #1468
        default_change_threshold=1.0,
        alert_metrics={"max": "thunder_level",
                       ONSET_AGGREGATION: "thunder_onset"},  # #1435 E1a, #1468
        friendly_label="⚡",
        # Issue #814 AC-6: "raw" in format_modes erlaubt explizites format_mode="raw"
        # im Renderer (matrix test setzt mc.format_mode="raw"). Der #435-Fallback-Test
        # nutzt jetzt temperature als Beispiel-Metrik (thunder hat seit #814 legitimerweise
        # raw+symbol). use_friendly_format=False-Pfad (loader.py:68) umgeht Validierung.
        format_modes=("raw", "symbol"),
        default_format_mode="symbol",
        sms_code="TH", decimals=0, cmp="über", alert_label="Gewitter",
        is_level=True,  # Issue #1948 S3
        luecken_feld="thunder_gap",
        trip_default_rank=5,  # Issue #1552: Trip-Anlege-Standard, Rang 5
    ),
    MetricDefinition(
        id="cape", label_de="Gewitterenergie (CAPE)", unit="J/kg",
        kanal_prioritaet=15,  # #4095
        kuerzel_bedeutung_en={"CP": "storm energy"},
        kuerzel_bedeutung_de={"CP": "Gewitterenergie"},
        dp_field="cape_jkg", category="precipitation",
        default_aggregations=("max",),
        compact_label="CP", col_key="cape", col_label="CAPE",
        providers={"openmeteo": True, "geosphere": False},
        default_enabled=False,
        friendly_label="\U0001f7e2\U0001f7e1\U0001f534",
        summary_fields={"max": "cape_max_jkg"},
        default_change_threshold=500.0,
        alert_metrics={"max": "cape"},  # #1435 E1a
        # #3819: keine ``display_thresholds`` mehr -- die CAPE-Ampel
        # (300/800/1500, Bergkalibrierung 2026-07-22) hatte keinen Leser
        # (``AMPEL_METRIC_IDS`` fuehrt CAPE nicht; Bewertung allein ueber die
        # Profil-Ampel, ADR-0106). default_change_threshold (Alarm-Schwelle)
        # bleibt (separate Metrik-Bedeutung).
        # risk_thresholds bewusst NICHT gesetzt (Issue #1592 Scheibe C2,
        # AC-7): die Leiter 1000/2000 J/kg war unbelegt und wurde nur von
        # der gestrichenen CAPE-Regel der RiskEngine gelesen.
        format_modes=("raw", "symbol"),
        default_format_mode="symbol",
        sms_code="CP", decimals=0, cmp="über", alert_label="CAPE",
        # Issue #1585 (PO-Regel 2026-08-10, Muster ADR-0005/#710): CAPE ist
        # fachlich nur eine Zutat der Gewitterstufen-Fusion, keine fuer sich
        # entscheidungsrelevante Groesse. Die Definition bleibt vollstaendig
        # erhalten -- die interne Berechnung (thunder_level_from_signals,
        # CAPE-Delta-Alarm #1592) liest cape_jkg direkt aus den Rohdaten.
        selectable=False,
    ),
    MetricDefinition(
        id="snowfall_limit", label_de="Schneefallgrenze", unit="m",
        kanal_prioritaet=35,  # #4095
        kuerzel_bedeutung_en={"SL": "snow line m"},
        kuerzel_bedeutung_de={"SL": "Schneefallgrenze m"},
        dp_field="snowfall_limit_m", category="precipitation",
        default_aggregations=("min", "max"),
        compact_label="SL", col_key="snow_limit", col_label="SnowL",
        providers={"openmeteo": True, "geosphere": True},
        # Issue #1391: MIN -- _compute_snowfall_limit() (weather_metrics.py)
        # rechnet das Minimum ueber die Segment-Stunden (kanonische Trip-Regel).
        summary_fields={"min": "snowfall_limit_m"},
        default_change_threshold=200.0,
        sms_code="SL", decimals=0, cmp="unter", alert_label="Schneefallgrenze",
        pille_key="mail.pille.schneefallgrenze",
    ),
    MetricDefinition(
        id="precip_type", label_de="Niederschlagsart", unit="",
        aufzaehlung="PrecipType", aufzaehlung_i18n="inbound.niederschlagsart",  # #4095
        kanal_prioritaet=35,
        kuerzel_bedeutung_en={"PT": "precip type"},
        kuerzel_bedeutung_de={"PT": "Niederschlagsart"},
        dp_field="precip_type", category="precipitation",
        default_aggregations=("max",),
        compact_label="PT", col_key="precip_type", col_label="PType",
        providers={"openmeteo": True, "geosphere": True},
        default_enabled=False,
        summary_fields={"max": "precip_type_dominant"},
        nacht_aggregation="letzter",  # #4091: letzter Wert des 2h-Blocks
        # Enum type: no numeric delta comparison for alerts
        # Issue #1362 Scheibe S5b: sms_code = bestehender compact_label.
        sms_code="PT",
    ),
    # === ATMOSPHERE ===
    MetricDefinition(
        id="cloud_total", label_de="Bewölkung", unit="%",
        vortag_feld="cloud_avg", vortag_salienz=18.0, kanal_prioritaet=65,  # #4095
        kuerzel_bedeutung_en={"CT": "clouds total"},
        kuerzel_bedeutung_de={"CT": "Bewölkung gesamt"},
        dp_field="cloud_total_pct", category="atmosphere",
        default_aggregations=("avg",),
        compact_label="C", col_key="cloud", col_label="Cloud",
        providers={"openmeteo": True, "geosphere": True},
        friendly_label="\u2600\ufe0f\u26c5\u2601\ufe0f",
        summary_fields={"avg": "cloud_avg_pct"},
        # Issue #889 / ADR-0010: Vorboten-Metrik — kein Abweichungs-Alert.
        # Issue #2955: Katalogflag gesetzt (Reiter Wetter zeigt „Vorbote, kein Alarm“).
        default_change_threshold=None, is_precursor=True,
        format_modes=("raw", "symbol"),
        default_format_mode="symbol",
        # Issue #1362 Scheibe S5b: eigener sms_code "CT" (NICHT der eigene
        # compact_label "C" -- zu generisch neben CL/CM/CH, s. Spec
        # compare_kanal_metriken.md Punkt 3).
        sms_code="CT",
    ),
    MetricDefinition(
        id="cloud_low", label_de="Tiefe Wolken", unit="%",
        kanal_prioritaet=30,  # #4095
        kuerzel_bedeutung_en={"CL": "clouds low"}, kuerzel_bedeutung_de={"CL": "Bewölkung tief"},
        dp_field="cloud_low_pct", category="atmosphere",
        default_aggregations=("avg",),
        compact_label="CL", col_key="cloud_low", col_label="CldLow",
        providers={"openmeteo": True, "geosphere": False},
        default_enabled=False,
        friendly_label="\u2600\ufe0f\u26c5\u2601\ufe0f",
        # Issue #1392: Tages-Mittelwert (gerundet, analog cloud_total).
        summary_fields={"avg": "cloud_low_avg_pct"},
        format_modes=("raw", "symbol"),
        default_format_mode="symbol",
        # Issue #1362 Scheibe S5b: sms_code = bestehender compact_label.
        sms_code="CL",
    ),
    MetricDefinition(
        id="cloud_mid", label_de="Mittelhohe Wolken", unit="%",
        kanal_prioritaet=12,  # #4095
        kuerzel_bedeutung_en={"CM": "clouds mid"}, kuerzel_bedeutung_de={"CM": "Bewölkung mittel"},
        dp_field="cloud_mid_pct", category="atmosphere",
        default_aggregations=("avg",),
        compact_label="CM", col_key="cloud_mid", col_label="CldMid",
        providers={"openmeteo": True, "geosphere": False},
        default_enabled=False,
        friendly_label="\u2600\ufe0f\u26c5\u2601\ufe0f",
        # Issue #1392: Tages-Mittelwert (gerundet, analog cloud_total).
        summary_fields={"avg": "cloud_mid_avg_pct"},
        format_modes=("raw", "symbol"),
        default_format_mode="symbol",
        # Issue #1362 Scheibe S5b: sms_code = bestehender compact_label.
        sms_code="CM",
    ),
    MetricDefinition(
        id="cloud_high", label_de="Hohe Wolken", unit="%",
        kanal_prioritaet=10,  # #4095
        kuerzel_bedeutung_en={"CH": "clouds high"}, kuerzel_bedeutung_de={"CH": "Bewölkung hoch"},
        dp_field="cloud_high_pct", category="atmosphere",
        default_aggregations=("avg",),
        compact_label="CH", col_key="cloud_high", col_label="CldHi",
        providers={"openmeteo": True, "geosphere": False},
        default_enabled=False,
        friendly_label="\u2600\ufe0f\u26c5\u2601\ufe0f",
        # Issue #1392: Tages-Mittelwert (gerundet, analog cloud_total).
        summary_fields={"avg": "cloud_high_avg_pct"},
        format_modes=("raw", "symbol"),
        default_format_mode="symbol",
        # Issue #1362 Scheibe S5b: sms_code = bestehender compact_label.
        sms_code="CH",
    ),
    MetricDefinition(
        id="visibility", label_de="Sichtweite", unit="m",
        vortag_feld="visibility_min", kanal_prioritaet=55, invers_min_ampel=True,  # #4095
        kuerzel_bedeutung_en={"VS": "visibility"}, kuerzel_bedeutung_de={"VS": "Sicht"},
        dp_field="visibility_m", category="atmosphere",
        default_aggregations=("min",),
        compact_label="V", col_key="visibility", col_label="Visib",
        providers={"openmeteo": True, "geosphere": False},
        default_enabled=False,
        # Issue #814 AC-5 / #819: Sicht ist numerisch-only (immer km-Zahl). Kein Einfach-Modus → has_friendly_format=False, nur Roh-Modus.
        display_unit="km",
        summary_fields={"min": "visibility_min_m"},
        default_change_threshold=1000,
        alert_metrics={"min": "visibility"},  # #1435 E1a
        # Issue #1377 Scheibe A (PO-Entscheidung 2026-07-28): vollstaendig
        # invertierte Dreier-Staffel statt bisher nur orange_lt allein --
        # die Klartext-Zeile blieb dadurch bisher IMMER gruen (F001-artig).
        display_thresholds={
            "yellow_lt": 2000.0, "orange_lt": 1000.0, "red_lt": 500.0,
        },
        risk_thresholds={"high_lt": 100.0},
        format_modes=("raw",),
        default_format_mode="raw",
        sms_code="VS", decimals=1, cmp="unter", alert_label="Sicht",
        trip_default_rank=7,  # Issue #1552: Trip-Anlege-Standard, Rang 7
    ),
    MetricDefinition(
        # #1401 A1: "Sonnenstunden" benennt die Einheit (h) korrekt (PO-Freigabe).
        id="sunshine", label_de="Sonnenstunden", unit="h",
        vortag_feld="sunshine_sum", kanal_prioritaet=25,  # #4095
        kuerzel_bedeutung_en={"SU": "sun h"}, kuerzel_bedeutung_de={"SU": "Sonnenstunden"},
        dp_field="dni_wm2", category="atmosphere",
        default_aggregations=("sum",),
        compact_label="☀", col_key="sunshine", col_label="Sun",
        providers={"openmeteo": True, "geosphere": False},
        default_enabled=True,
        friendly_label="☀️🌙☁️",
        # Issue #347: Sonnenstunden (h) statt DNI-Mittelwert (W/m²); DNI bleibt
        # intern als Hilfsgröße (Emoji-Logik) erhalten.
        summary_fields={"sum": "sunny_hours"},
        format_modes=("raw", "symbol"),
        default_format_mode="symbol",
        decimals=1,
        # Issue #1362 Scheibe S5b: eigener sms_code "SU" -- der eigene
        # compact_label ist das Emoji "☀", nicht GSM-7/ASCII-tauglich
        # (s. Spec compare_kanal_metriken.md Punkt 3).
        sms_code="SU",
    ),
    MetricDefinition(
        id="uv_index", label_de="UV-Index", unit="",
        vortag_feld="uv_index_max", kanal_prioritaet=45,  # #4095
        kuerzel_bedeutung_en={"UV": "index"}, kuerzel_bedeutung_de={"UV": "UV-Index"},
        dp_field="uv_index", category="atmosphere",
        default_aggregations=("max",),
        compact_label="UV", col_key="uv", col_label="UV",
        providers={"openmeteo": True, "geosphere": False},
        default_enabled=False,
        summary_fields={"max": "uv_index_max"},
        default_change_threshold=3.0,
        # Issue #1377 Scheibe A (PO-Entscheidung 2026-07-28): erstmals
        # Ampel-Schwellen -- bisher lieferte severity_for() hier "keine
        # Aussage".
        display_thresholds={"yellow": 3.0, "orange": 6.0, "red": 8.0},
        sms_code="UV", decimals=0, cmp="über", alert_label="UV-Index",
    ),
    MetricDefinition(
        id="pressure", label_de="Luftdruck", unit="hPa",
        vortag_feld="pressure_avg", vortag_salienz=6.0, kanal_prioritaet=18,  # #4095
        kuerzel_bedeutung_en={"HP": "pressure"}, kuerzel_bedeutung_de={"HP": "Luftdruck"},
        dp_field="pressure_msl_hpa", category="atmosphere",
        default_aggregations=("avg",),
        # Issue #1453: "hPa" war die Einheit, nicht der Name der Groesse.
        compact_label="P", col_key="pressure", col_label="Press",
        providers={"openmeteo": True, "geosphere": True},
        default_enabled=False,
        summary_fields={"avg": "pressure_avg_hpa"},
        # Issue #889 / ADR-0010: Vorboten-Metrik — kein Abweichungs-Alert.
        # Issue #2955: Katalogflag gesetzt (Reiter Wetter zeigt „Vorbote, kein Alarm“).
        default_change_threshold=None, is_precursor=True,
        # Issue #1362 Scheibe S5b: eigener sms_code "HP" (Hektopascal) --
        # der eigene compact_label ist "P", zu dicht an "R"/"PR"
        # (Niederschlag/Regenwahrscheinlichkeit), s. Spec Punkt 3.
        sms_code="HP",
    ),
    # === WINTER ===
    MetricDefinition(
        id="freezing_level", label_de="Nullgradgrenze", unit="m",
        vortag_feld="freezing_level", kanal_prioritaet=50,  # #4095
        kuerzel_bedeutung_en={"FZ": "0C level m"}, kuerzel_bedeutung_de={"FZ": "Nullgradgrenze m"},
        dp_field="freezing_level_m", category="winter",
        default_aggregations=("min", "max"),
        nacht_hinweis_minimum=True,  # #4091
        compact_label="FZ", col_key="freeze_lvl", col_label="0°Line",
        providers={"openmeteo": True, "geosphere": False},
        default_enabled=False,
        # Single field on SegmentWeatherSummary (not min/max split)
        summary_fields={"min": "freezing_level_m"},
        default_change_threshold=200,
        alert_metrics={"min": "freezing_level"},  # #1435 E1a
        sms_code="FZ", decimals=0, cmp="unter", alert_label="Nullgradgrenze",
        pille_key="mail.pille.nullgradlinie",
        trip_default_rank=6,  # Issue #1552: Trip-Anlege-Standard, Rang 6
    ),
    MetricDefinition(
        id="snow_depth", label_de="Schneehöhe", unit="cm",
        kanal_prioritaet=35,  # #4095
        kuerzel_bedeutung_en={"SD": "snow depth"}, kuerzel_bedeutung_de={"SD": "Schneehöhe"},
        dp_field="snow_depth_cm", category="winter",
        default_aggregations=("max",),
        compact_label="SD", col_key="snow_depth", col_label="SnowH",
        providers={"openmeteo": False, "geosphere": True},
        default_enabled=False,
        summary_fields={"max": "snow_depth_cm"},
        default_change_threshold=10.0,
        sms_code="SD", decimals=0, cmp="über", alert_label="Schneehöhe",  # #2417 AC-26
    ),
    MetricDefinition(
        id="fresh_snow", label_de="Neuschnee", unit="cm",
        kanal_prioritaet=55,  # #4095
        kuerzel_bedeutung_en={"NS24+": "new snow 24h"},
        kuerzel_bedeutung_de={"NS24+": "Neuschnee 24h"},
        dp_field="snow_new_24h_cm", category="winter",
        default_aggregations=("sum",),
        compact_label="NS", col_key="fresh_snow", col_label="NewSn",
        providers={"openmeteo": False, "geosphere": True},
        default_enabled=False,
        summary_fields={"sum": "snow_new_sum_cm"},
        default_change_threshold=5.0,
        alert_metrics={"sum": "fresh_snow"},  # #1435 E1a
        # PO-Korrektur 2026-07-29 (Adversary-Fund #1362 S5b): "SN" kollidierte
        # semantisch mit dem Trip-SMS-Symbol fuer Schneehoehe (sms_trip.py:61,
        # tokens/builder.py:186 -- eigenes, hartcodiertes Trip-Token-Vokabular,
        # nicht ueber get_sms_code()). Neuschnee != Altschnee fuer eine
        # Tourenentscheidung. "NS" = derselbe Wert wie der bestehende
        # compact_label dieser Metrik (kollisionsfrei, mnemonisch).
        sms_code="NS", decimals=0, cmp="über", alert_label="Neuschnee",  # #2417 AC-26
        # Issue #1927 v1.1: erstmals display_thresholds fuer Neuschnee,
        # abgeleitet aus den SLF/EAWS "kritischen Neuschneemengen" (europ.
        # Lawinen-Gefahrenskala): 10-20 cm/24h (unguenstig), 20-30 cm
        # (mittel), 30-50 cm (guenstig) -- konservative untere Bandgrenze je
        # Stufe als Schwelle (gelb=10, orange=20, rot=30).
        display_thresholds={"yellow": 10.0, "orange": 20.0, "red": 30.0},
    ),
]

# ═══════════════════════════════════════════════════════════════════════════
# Kurzform-Kürzel — EINE Quelle für SMS, Premium-SMS und Telegram (#1719 S4)
# ═══════════════════════════════════════════════════════════════════════════
# PO 2026-08-12: "Warum gibt es ein extra Telegram Kürzel? Das will ich nicht!"
# `compact_label` (Telegram) wird deshalb ABGELEITET statt zweitgepflegt:
# Vorgabe ist das Kürzel, das die Kurzform tatsächlich sendet; abweichen darf
# nur, was in COMPACT_LABEL_EXCEPTIONS mit Begründung steht.
#
# Die Kürzel-Tabellen wohnen deshalb hier und nicht mehr in `sms_trip.py` --
# der Katalog liest sie beim Ableiten, ein Import in die Gegenrichtung wäre
# zirkulär (sms_trip -> metric_catalog). `sms_trip` re-exportiert sie unter
# den bisherigen Namen; alle bestehenden Importstellen bleiben gültig.

# Issue #624: metric_id -> SMS-Symbol für threshold-fähige Metriken.
#
# Issue #1435 E3b: keine gepflegte Kürzel-Liste mehr, sondern eine ABLEITUNG
# aus dem zentralen Wetter-Register (`sms_code`). Damit kann diese Tabelle
# nicht mehr vom Register abdriften. Die app-freie Formatschicht
# `output/tokens/` darf das Register nicht lesen und führt die Kürzel dort
# weiterhin als Literale (Schichtgrenze, abgesichert durch die Ratsche
# tests/unit/test_sms_token_symbol_register_ratchet.py).
# Issue #1660 Scheibe B Fix-Loop (Muster #1410, DEC-1): die 14 waehlbaren
# Metriken als eigene, benannte Konstante -- Single Source fuer
# _SMS_SYMBOL_METRIC_IDS UNTEN und fuer build_extended_metric_specs()
# (sms_trip.py). Vorher standen dieselben 14 Ids literal in
# _SMS_SYMBOL_METRIC_IDS UND in trip_report.py's disabled-only-Schleife -- das
# Auseinanderdriften war genau die Ursache des Fix-Loop-Bugs (Root-Cause:
# aktive Metriken bekamen NIE eine MetricSpec, nur abgewaehlte).
# Issue #3816 (#3260 S5, PO-Entscheidung E2): keine Groesse hat in SMS/Premium-
# SMS/Telegram-Kurzform zwei Formen; Bewoelkung steht dort immer als Zahl. Die
# fruehere Konstante ``SMS_FORMAT_MODE_METRIC_IDS`` (#2422 S6) ist entfallen.

# Issue #2799 S7b2b (Entscheid 4): Groessen, bei denen ein Wert <= 0 "kein
# Wert" ist (Schneefallgrenze 0 = kein Schneefall); Leser ``metric_format.messwerte``.
NULL_KEIN_WERT: frozenset = frozenset({"snowfall_limit"})

# Issue #4039 (S6d3a, #4017): Groessen, deren Stundenwert fuer die Stunden-Token
# der Trip-SMS (Beginn@h, Spitze@h) nur ueber null zaehlt; Leser
# ``metric_format.stundenwert_zaehlt``. Issue #4040: + ``snowfall_limit``
# (Orte-SMS: Schneefallgrenze <= 0 = kein Wert).
STUNDENWERT_NUR_UEBER_NULL: frozenset = frozenset({
    "precipitation", "wind", "gust", "rain_probability", "thunder",
    "humidity", "dewpoint", "cape", "uv_index",
    "cloud_total", "cloud_low", "cloud_mid", "cloud_high",
    "snowfall_limit",
})

# Issue #4040 (S6d3b, #4017): Groessen, deren Zeile (Trip-Adapter: Wegpunkt-
# Detail, Tagesuebersicht) nur bei Wert ueber null erscheint; Leser
# ``metric_format.anzeige_zaehlt``.
ANZEIGE_NUR_UEBER_NULL: frozenset = frozenset({"precipitation", "fresh_snow"})

# Issue #4044 (S6d3f, #4017): Vorhersage-Sicherheit (%), unter der die
# Risiko-Bewertung den Unsicherheits-Hinweis gibt; Leser
# ``metric_format.vorhersage_unsicher``. Macht ``confidence`` nicht waehlbar (#710).
VORHERSAGE_UNSICHER_UNTER_PCT: int = 40

# Issue #4044: Tageswert, ab dem (einschliesslich) die Telegram-Zeitleiste den
# Detail-Knopf zeigt; Leser ``metric_format.aufklappen_lohnt``.
AUFKLAPPEN_AB: dict[str, float] = {
    "wind": 40, "rain_probability": 30, "precipitation": 1.0,
}

# Issue #4044: Regen den ganzen Tag -- ab dem Wievielfachen des Stundenschnitts
# die Kurzfassung die Spitzenstunde nennt; Leser
# ``metric_format.regen_spitze_sticht_heraus``.
REGEN_SPITZE_AB_SCHNITT_FAKTOR: int = 2

# Issue #4041 (S6d3c, #4017): plausibler Bereich (unten, oben) der Tageswerte,
# Grenzen eingeschlossen, ganze Zahlen (stehen so im Warntext); Leser
# ``metric_format.bereich_verletzt``.
PLAUSIBEL_BEREICH: dict[str, tuple[int, int]] = {
    "temperature": (-50, 50),
    "wind": (0, 300),
    "gust": (0, 300),
    "precipitation": (0, 500),
    "cloud_total": (0, 100),
    "humidity": (0, 100),
    "visibility": (0, 100000),
    "dewpoint": (-50, 40),
    "pressure": (800, 1100),
    "wind_chill": (-60, 30),
    "snow_depth": (0, 1000),
    "freezing_level": (0, 6000),
    "rain_probability": (0, 100),
    "cape": (0, 5000),
    "uv_index": (0, 15),
}

SMS_NULLFORM_METRIC_IDS: tuple[str, ...] = (
    "humidity",
    "dewpoint",
    "wind_direction",
    "cape",
    "precip_type",
    "cloud_total",
    "cloud_low",
    "cloud_mid",
    "cloud_high",
    "visibility",
    "sunshine",
    "uv_index",
    "pressure",
    "freezing_level",
)

_SMS_SYMBOL_METRIC_IDS: tuple[str, ...] = (
    "precipitation",
    "rain_probability",
    "wind",
    "gust",
    "thunder",
    "snow_depth",
    "snowfall_limit",
    "fresh_snow",
    # Issue #2422 S6 (B1, PO-Entscheid V1): die gefuehlte Temperatur traegt im
    # Trip das Stundenwert-Kuerzel 'TF' (Klasse (b) Invers-Min, Tagesfenster).
    # 'WC' bleibt ersatzlos entfallen (#1887 E6a).
    "wind_chill",
    # Issue #1660 Scheibe B: 14 waehlbare Metriken, bisher ohne SMS-Token.
    # Alle 1:1 (kein Kuerzel-Mehrfach wie wind_chill) -> gehoeren in diese
    # Register-Ableitung, NICHT in SMS_MULTI_SYMBOLS_BY_METRIC (DEC-1).
    *SMS_NULLFORM_METRIC_IDS,
)

# Benannte Ausnahme von der Register-Ableitung: 'TH:' ist Grammatikform (der
# Doppelpunkt trennt die Gewitter-Stufe vom Kürzel ab, builder.py:16), das
# Register kennt nur 'TH'. Ausdrücklich NICHT durch #1435 E3b aufgehoben.
# Fix #1450/Adversary-F001: 'fresh_snow' ebenso -- das Register-Kuerzel ist
# 'NS', der tatsaechlich gerenderte Wintersport-Token ist 'NS24+'
# (builder.py::_wintersport, '24+'-Suffix ist Grammatik fuer das
# 24-Stunden-Fenster). Ohne diese Ausnahme wuerde SMS_SYMBOL_BY_METRIC das
# falsche Symbol 'NS' fuehren, das nirgends mit dem gerenderten Token
# uebereinstimmt -- die Abwahl (#944) griffe dadurch weiterhin nicht.
# Issue #1824 (B): 'WD'/'PT' sind die einzigen zwei Kuerzel, deren Wert mit
# einem BUCHSTABEN beginnt ('WDNW', 'PTS') -- Kuerzel und Wert verschmelzen
# dort optisch zu einem Wort. Sie bekommen denselben Doppelpunkt, den 'TH:'
# bereits traegt; der Trenner gehoert ins SYMBOL, nicht in den Wert, damit
# Token.render() Leer- ('WD:-') und Lueckenform ('WD:?') ohne jede
# Sonderbehandlung mitzieht. Die Editor-Badge bleibt unveraendert 'WD'/'PT'
# (`.rstrip(":")` in _kurzform_kuerzel/_symbols_for).
SMS_SYMBOL_GRAMMAR: dict[str, str] = {
    "thunder": "TH:", "fresh_snow": "NS24+",
    "wind_direction": "WD:", "precip_type": "PT:",
}

_SMS_CODE_BY_ID: dict[str, str] = {m.id: m.sms_code for m in _METRICS}

SMS_SYMBOL_BY_METRIC: dict[str, str] = {
    metric_id: SMS_SYMBOL_GRAMMAR.get(metric_id) or _SMS_CODE_BY_ID[metric_id]
    for metric_id in _SMS_SYMBOL_METRIC_IDS
}

# Issue #1410: metric_id -> MEHRERE SMS-Kuerzel derselben Metrik. Eigene
# Zuordnung, weil eine Metrik hier mehrere Symbole traegt (Nacht/Tiefst/
# Hoechst) — SMS_SYMBOL_BY_METRIC bildet 1:1 ab und wird zusaetzlich fuer
# Schwellwerte gelesen (#624), wo diese Symbole nichts zu suchen haben.
# Fix #1450/Adversary-F001: 'WC' (Wintersport-Tageskennzahl, builder.py::
# _wintersport) ergaenzt -- ohne diesen Eintrag baut trip_report.py:283-287
# keinen disabled_specs-Eintrag fuer WC, und die Abwahl von "Gefuehlte
# Temperatur" im Trip-Editor wirkt sich nicht auf WC aus.
# Fix #1415 (PO-Entscheidung 2026-08-03): die GEMESSENE Temperatur folgt
# derselben Regel -- 'N'/'K'/'D' hingen an keinem Eintrag und erschienen
# deshalb auch bei abgewaehlter Metrik "Temperatur" (Beleg: Trip KHW 403,
# "K13 D16 FK13 FD16 ..." bei ausgeschalteter Temperatur). Register-Kuerzel
# taugen dafuer nicht: get_sms_code("temperature") == 'D' waere nur eines von
# dreien, get_sms_code("temperature_cold") == 'N' gehoert zur internen
# Alarm-Pseudogroesse (selectable=False), und ein Eintrag in
# SMS_SYMBOL_BY_METRIC wuerde zusaetzlich einen Schwellwert auf 'D' legen
# (#624), den es fuer Temperatur-Token gar nicht gibt. Daher hier, in der
# frueher 'FELT' benannten Mehrfach-Tabelle.
# Fix #1482: 'thunder' traegt ZWEI Kuerzel -- 'TH:' (berichtete Etappe) und
# 'TH+:' (Folge-Etappe). 'TH+:' hing an keinem Eintrag und blieb deshalb auch
# nach Abwahl der Metrik "Gewitter" in der Kurzform stehen. SMS_SYMBOL_BY_METRIC
# bildet 1:1 ab (nur 'TH:') und wird zusaetzlich fuer Schwellwerte gelesen
# (#624) -- ein zweiter Eintrag dort wuerde das Schwellwert-Dict verfaelschen.
# Fix #1484 (PO-Entscheidung 2026-08-03): 'N' wandert von "temperature" zur
# eigenen waehlbaren Groesse "temperature_night" -- Tages- und Nachttemperatur
# sind zwei unabhaengige Auswahl-Entscheidungen (Zelt vs. Huette).
# Fix #1660 Scheibe A: dieselbe Trennung jetzt auch auf der gefuehlten Seite --
# 'FN' wandert von "wind_chill" zur eigenen waehlbaren Groesse
# "wind_chill_night".
# Fix #1728 Scheibe 1 (PO-Entscheidung 2026-08-11): 'K'/'D' bzw. 'FK'/'FD'
# wandern von den Elterngroessen zu je eigenen waehlbaren Tagesrichtungen --
# Tages-Tief und Tages-Hoch sind zwei unabhaengige Auswahl-Entscheidungen.
# Fix #1887 E6 Scheibe A (PO-Entscheid, docs/specs/modules/
# fix_1887_e6a_sms_kuerzel_register.md): die Tabelle ist jetzt eine reine
# ABLEITUNG aus MetricDefinition.sms_multi_symbols (Muster SMS_SYMBOL_BY_METRIC
# seit E3b) statt einer eigenstaendig gepflegten Dict-Konstante -- kein
# hartkodiertes Kuerzel mehr fuer diese sechs Groessen. 'WC' (vormals
# Ein-Symbol-Eintrag bei "wind_chill", Wintersport-Tageskennzahl) entfaellt
# ERSATZLOS: verdoppelte nachweislich 'FK' (identisches Feld, Fenster,
# Aggregation) -- "wind_chill" traegt seitdem UEBERHAUPT keinen Eintrag mehr.
# 'thunder' bleibt bewusst AUSSERHALB der Feld-Ableitung: 'TH:' kommt
# weiterhin aus SMS_SYMBOL_GRAMMAR (zentrale Quelle seit E3b), 'TH+:' bleibt
# der seit #1482 dokumentierte literale Sonderfall (kein sms_code-Pendant).
SMS_MULTI_SYMBOLS_BY_METRIC: dict[str, tuple[str, ...]] = {
    m.id: m.sms_multi_symbols for m in _METRICS if m.sms_multi_symbols
} | {"thunder": (SMS_SYMBOL_GRAMMAR["thunder"], "TH+:")}

# #1719 S4: die einzigen Größen, deren Telegram-Kürzel vom Kurzform-Kürzel
# abweichen DARF. Wert = Begründung (Muster: SMS_SYMBOL_GRAMMAR oben,
# `gz-eigenstaendig` aus #1481 B). Ein Eintrag ohne Satz ist keine Ausnahme --
# der Wächter tests/unit/test_telegram_kuerzel_folgt_register.py besteht auf
# einer lesbaren Begründung.
# #2417 AC-12: "temperature" entfaellt -- mit sms_code "T" stimmen Register
# und Telegram-Kuerzel ueberein.
# #2422 S6 (B1): ``wind_chill`` steht nicht mehr darin -- mit dem Trip-Kurzform-
# Kuerzel 'TF' (SMS_SYMBOL_BY_METRIC) stimmen Register und Telegram-Spaltenkopf
# ueberein. Die benannte Liste bleibt als (leere) Struktur bestehen.
COMPACT_LABEL_EXCEPTIONS: dict[str, str] = {}


def _kurzform_kuerzel(metric_id: str, sms_code: str) -> Optional[str]:
    """Das Kürzel, das die Kurzform (SMS/Premium-SMS) für diese Größe sendet.

    ``None``, wenn die Kurzform für diese Größe gar kein Kürzel führt — dann
    gibt es nichts zu vereinheitlichen und der gepflegte ``compact_label``
    bleibt stehen.

    Dieselbe Auflösung wie ``/api/sms-symbols::_symbols_for``: Mehrfach-Token
    haben Vorrang, davon benennt das ERSTE die Größe (die weiteren benennen
    Auswertungen); ``':'`` trennt nur eine Stufenangabe ab und gehört nicht
    zum Kürzel.
    """
    mehrfach = SMS_MULTI_SYMBOLS_BY_METRIC.get(metric_id)
    if mehrfach:
        return mehrfach[0].rstrip(":")
    if metric_id not in _SMS_SYMBOL_METRIC_IDS:
        return None
    return (SMS_SYMBOL_GRAMMAR.get(metric_id) or sms_code).rstrip(":")


# Die Ableitung selbst: ab hier trägt jede MetricDefinition das Kürzel, das
# der Nutzer in seiner Kurzform liest. Ein neuer Katalog-Eintrag kann damit
# nicht mehr unbemerkt ein zweites Kürzel einführen.
_METRICS = [
    m if m.id in COMPACT_LABEL_EXCEPTIONS
    else replace(
        m, compact_label=_kurzform_kuerzel(m.id, m.sms_code) or m.compact_label
    )
    for m in _METRICS
]

# Issue #2662: englische Anzeigenamen (Konventionen Epic #2644 Abschnitt 4,
# Spec i18n_p1_python_kern_metrik_2662.md). Kennung -> (label_en,
# alert_label_en, friendly_label_en); "" = Rueckfall. Eine Tabelle statt 32
# Einzeleintraege, damit der Diff gegen die Konventionen 1:1 pruefbar bleibt.
_ENGLISH_NAMES: dict[str, tuple[str, str, str]] = {
    "temperature": ("Temperature", "Temp", ""),
    "temperature_cold": ("Low temperature alert", "Temp", ""),
    "temperature_night": ("Night low", "Night", ""),
    "temperature_day_low": ("Daytime low", "", ""),
    "temperature_day_high": ("Daytime high", "", ""),
    "wind_chill": ("Feels-like temperature", "", ""),
    "wind_chill_night": ("Feels-like night low", "", ""),
    "wind_chill_day_low": ("Feels-like daytime low", "", ""),
    "wind_chill_day_high": ("Feels-like daytime high", "", ""),
    "humidity": ("Humidity", "Humidity", ""),
    "dewpoint": ("Dew point", "", ""),
    "wind": ("Wind", "Wind", ""),
    "gust": ("Wind gusts", "Gusts", ""),
    "wind_direction": ("Wind direction", "", ""),
    "precipitation": ("Precipitation", "Precip", ""),
    "rain_probability": ("Rain probability", "Rain%", ""),
    "confidence": ("Confidence", "", ""),
    "thunder": ("Thunderstorm", "Thunder", ""),
    "cape": ("Thunderstorm energy (CAPE)", "CAPE", ""),
    "snowfall_limit": ("Snow line", "Snow line", ""),
    "precip_type": ("Precipitation type", "", ""),
    "cloud_total": ("Cloud cover", "", ""),
    "cloud_low": ("Low clouds", "", ""),
    "cloud_mid": ("Mid-level clouds", "", ""),
    "cloud_high": ("High clouds", "", ""),
    "visibility": ("Visibility", "Visib", ""),
    "sunshine": ("Sunshine hours", "", ""),
    "uv_index": ("UV index", "UV index", ""),
    "pressure": ("Air pressure", "", ""),
    "freezing_level": ("Freezing level", "Freezing lvl", ""),
    "snow_depth": ("Snow depth", "Snow depth", ""),
    "fresh_snow": ("Fresh snow", "Fresh snow", ""),
}

_METRICS = [
    replace(m, label_en=_ENGLISH_NAMES[m.id][0], alert_label_en=_ENGLISH_NAMES[m.id][1],
            friendly_label_en=_ENGLISH_NAMES[m.id][2])
    if m.id in _ENGLISH_NAMES else m
    for m in _METRICS
]

# Issue #3710: Symbol je Metrik fuer die Telegram-Wertzeilen ("Symbol Label
# Wert"). Jede Katalog-Metrik traegt genau eines (Test erzwingt Vollstaendigkeit).
_SYMBOLE: dict[str, str] = {
    "temperature": "🌡️", "temperature_cold": "🌡️", "temperature_night": "🌡️",
    "temperature_day_low": "🌡️", "temperature_day_high": "🌡️",
    "wind_chill": "🌡️", "wind_chill_night": "🌡️", "wind_chill_day_low": "🌡️",
    "wind_chill_day_high": "🌡️",
    "humidity": "💧", "dewpoint": "💧",
    "wind": "💨", "gust": "🌬️", "wind_direction": "🧭",
    "precipitation": "🌧️", "rain_probability": "☔", "precip_type": "🌦️",
    "confidence": "🎯",
    "thunder": "⚡", "cape": "⚡",
    "snowfall_limit": "🌨️", "freezing_level": "🏔️",
    "snow_depth": "❄️", "fresh_snow": "🌨️",
    "cloud_total": "☁️", "cloud_low": "☁️", "cloud_mid": "☁️", "cloud_high": "☁️",
    "visibility": "👁️", "sunshine": "☀️", "uv_index": "🕶️", "pressure": "📈",
}

_METRICS = [replace(m, symbol=_SYMBOLE.get(m.id, "")) for m in _METRICS]

#: Issue #3840 (PO-Entscheidung Entwurf A, Kommentar 7659562071): Einheit hinter
#: dem Zeilennamen des gedrehten Telegram-Ausblicks; "" = Zeile ohne Einheit.
_AUSBLICK_EINHEIT: dict[str, str] = {
    # #3869 (B7): auch diese sechs tragen die Einheit am Namen.
    "temperature": "°", "snow_depth": "cm", "fresh_snow": "cm", "freezing_level": "m",
    "snowfall_limit": "m", "pressure": "hPa",
    "wind_chill": "°", "wind": "km/h", "wind_direction": "", "gust": "km/h",
    "rain_probability": "%", "precipitation": "mm", "sunshine": "h", "thunder": "",
    "cloud_total": "%", "uv_index": "", "cloud_low": "%", "cloud_mid": "%",
    "cloud_high": "%", "humidity": "%", "precip_type": "", "dewpoint": "°",
    "visibility": "km",
}
_METRICS = [replace(m, ausblick_einheit=_AUSBLICK_EINHEIT.get(m.id)) for m in _METRICS]

#: Issue #4092: Pillen der Trip-Mail (vorher _PILL_CATALOG_ORDER, _PILL_CLASS1/2,
#: _AGGREGATION_PILL_METRICS und die Kennungs-Kette in email/helpers.py).
#: metric_id -> (Rang, Klasse, Aggregation, Form).
_PILLE: dict[str, tuple] = {
    "temperature":       (0, 2, ("t2m_c", False, 0), None),
    "wind_chill":        (1, 2, ("wind_chill_c", True, 1), None),
    "wind":              (2, 1, None, "wind_ereignis"),
    "gust":              (3, 1, None, "wind_ereignis"),
    "precipitation":     (4, 1, None, "regen_ereignis"),
    "rain_probability":  (5, 1, None, "regenw_ereignis"),
    "thunder":           (6, 1, None, "gewitter_stufe"),
    "cloud_total":       (7, 2, None, "bewoelkung_max"),
    "cloud_low":         (8, 2, None, "bereich_prozent"),
    "visibility":        (9, 1, None, "sicht_ereignis"),
    "uv_index":          (10, 2, None, "max_mit_zeit_ampel"),
    "freezing_level":    (11, 2, None, None),
    "snowfall_limit":    (12, 2, None, None),
    "humidity":          (13, 1, None, "feuchte_ereignis"),
    "dewpoint":          (14, 2, None, "min_mit_zeit"),
    "sunshine":          (15, 2, None, "stundensumme"),
    # Issue #2799 S7a3b: Nacht-Tiefsttemperatur (nur Abendbriefing).
    "temperature_night": (16, 2, None, None),
}
_METRICS = [
    replace(m, pille_rang=p[0], pille_klasse=p[1], pille_aggregation=p[2],
            pille_form=p[3]) if (p := _PILLE.get(m.id)) else m
    for m in _METRICS
]

#: Issue #4093: Spalten der Mails (vorher OUTLOOK_FIXED_METRIC_IDS in
#: email/helpers.py, HOURLY_DEFAULT_METRIC_IDS/FRONTEND_TO_HOURLY_METRIC_ID in
#: compare_hourly_metric_ids.py, _HOUR_FMT_OVERRIDES/_HOUR_SEV_OVERRIDES in
#: email/compare_html.py und die Gewitter-/Wind-Sonderzweige der Renderer).
#: metric_id -> (Ausblick-Rang, Stunden-Grundrang, Zell-Sonderform,
#: Stundenform, Stufenform).
_MAIL_SPALTE: dict[str, tuple] = {
    "temperature":      (0, 0, None, "grad", None),
    "wind_chill":       (None, 1, None, "grad", None),
    "wind":             (3, 2, "wind_mit_richtung", "kmh", None),
    "gust":             (4, 3, None, "kmh", None),
    "precipitation":    (1, 4, None, "regen", "regen_sicher"),
    "uv_index":         (None, 5, None, "uv", None),
    "thunder":          (5, 6, "gewitter", "gewitter_enum", "gewitter_enum"),
    "rain_probability": (2, 7, None, "prozent", None),
    "visibility":       (None, 8, None, "sicht", None),
    "precip_type":      (None, None, None, "niederschlagsart_enum", None),
}
#: Issue #4093 (vorher compare_hourly_metric_ids.FRONTEND_TO_HOURLY_METRIC_ID,
#: #1406 B): historischer Kurzschluessel der Orte-Stundenauswahl -> Kennung.
#: EINZIGE literale Alias-Tabelle (Ratsche test_compare_hourly_vocabulary_single_source);
#: sie waechst NICHT mehr, neue Groessen werden als Kennung gespeichert.
_STUNDEN_ALT_SCHLUESSEL: dict[str, str] = {
    "temp_c": "temperature",
    "wind_chill_c": "wind_chill",
    "wind_kmh": "wind",
    "gust_kmh": "gust",
    "precip_mm": "precipitation",
    "uv_index": "uv_index",
    "thunder_level": "thunder",
    "pop_pct": "rain_probability",
    "visibility_m": "visibility",
    # Issue #1335 Scheibe 1: reines Merge-Signal (Wind-Zelle, Kompass-Text),
    # keine eigene Stundenspalte.
    "wind_dir_deg": "wind_direction",
}
_ALT_SCHLUESSEL_JE_METRIK = {mid: alt for alt, mid in _STUNDEN_ALT_SCHLUESSEL.items()}
_METRICS = [
    replace(m, ausblick_rang=s[0], stunden_grundrang=s[1], zell_sonderform=s[2],
            stunden_form=s[3], stunden_stufen_form=s[4])
    if (s := _MAIL_SPALTE.get(m.id)) else m
    for m in _METRICS
]
_METRICS = [
    replace(m, stunden_alt_schluessel=_ALT_SCHLUESSEL_JE_METRIK[m.id])
    if m.id in _ALT_SCHLUESSEL_JE_METRIK else m
    for m in _METRICS
]

# Lookup by id
_METRICS_BY_ID: dict[str, MetricDefinition] = {m.id: m for m in _METRICS}

# Lookup by col_key (for formatter backward compat)
_METRICS_BY_COL_KEY: dict[str, MetricDefinition] = {m.col_key: m for m in _METRICS}

# Issue #3903: Groesse (id, Spalte oder Stundenfeld) -> Feld mit dem Lueckenmerkmal
LUECKEN_FELD: dict[str, str] = {
    k: m.luecken_feld for m in _METRICS if m.luecken_feld for k in (m.id, m.col_key, m.dp_field)}

# Issue #4095 (vorher Literal in weather_change_detection, #914/#961/#1468):
# Alarm-Wert (``AlertMetric``) -> Katalog-Kennungen. Das ERSTE Element bestimmt
# die Vergleichsrichtung (``cmp``), alle zusammen die Weather-Tab-Aktivierung
# (ODER). Reihenfolge der Eintraege und je Tupel ist Vertrag (alert_preset).
# Kaeltealarm: ``temperature_cold`` (cmp="unter") vor der sichtbaren Groesse;
# Schneegrenze: ODER ueber Schneefall- und Nullgradgrenze (#961).
ALARM_KATALOG_IDS: dict[str, tuple[str, ...]] = {
    "wind_gust": ("gust",),
    "precipitation_sum": ("precipitation",),
    "temperature_min": ("temperature_cold", "temperature"),
    "temperature_max": ("temperature",),
    "thunder_level": ("thunder",),
    "snow_line": ("snowfall_limit", "freezing_level"),
    "freezing_level": ("freezing_level",),
    "fresh_snow": ("fresh_snow",),
    "cape": ("cape",),
    # Delta-Change-Alarme und Sichtweite: nur Aktivierungs-Check (#961).
    "temperature_change": ("temperature",),
    "wind_change": ("wind",),
    "precipitation_change": ("precipitation",),
    "visibility": ("visibility",),
    # Beginn-Alarme haengen an denselben Groessen wie Stufe/Summe (#1468).
    "thunder_onset": ("thunder",),
    "precipitation_heavy_onset": ("precipitation",),
}


# Issue #1357: feste Reihenfolge der Tagesauswertungen und ihre deutschen
# Beschriftungen — EINE Quelle fuer Trip-Kachel (email/helpers.py) und
# Ortsvergleich (compare_metric_catalog.py / compare_outlook_metric_ids.py).
_AGGREGATION_ORDER: tuple[str, ...] = ("min", "max", "avg", "sum")
_AGGREGATION_LABELS_DE: dict[str, str] = {
    "min": "Minimum", "max": "Maximum", "avg": "Mittel", "sum": "Summe",
}
# Issue #2662: englische Beschriftungen derselben Auswertungen.
_AGGREGATION_LABELS_EN: dict[str, str] = {
    "min": "Minimum", "max": "Maximum", "avg": "Average", "sum": "Total",
}


def summary_field_for(metric_id: object, aggregation: object) -> Optional[str]:
    """``SegmentWeatherSummary``-Feldname der Tagesauswertung (oder ``None``).

    ``selectable=False`` (``confidence``, ADR-0005/#710; ``temperature_cold``)
    ist bewusst nicht aufloesbar — nur waehlbare Groessen werden angezeigt.
    """
    definition = _METRICS_BY_ID.get(metric_id) if isinstance(metric_id, str) else None
    if definition is None or not definition.selectable:
        return None
    if not isinstance(aggregation, str):
        return None
    return definition.summary_fields.get(aggregation)


def alert_metric_for(metric_id: object, aggregation: object) -> Optional[str]:
    """Alarm-Identitaet eines Groesse-Auswertung-Paares (oder ``None``).

    #1435 E1a: absolute Alarme haengen an der Auswertung (``alert_metrics``);
    hat die gewaehlte Auswertung keinen absoluten Alarm, greift der
    Aenderungsraten-Alarm der Groesse (``change_alert_metric``). Genau dieser
    Rueckfall entkreuzt Wind/Boeen: ``("wind","max")`` loest auf
    ``"wind_change"`` auf, ``"wind_gust"`` bleibt ``("gust","max")`` vorbehalten.

    Adversary-Fund F001 (#1435 E1a-1): der Rueckfall darf NICHT blind fuer
    jede uebergebene Auswertung greifen. Wahrheitsquelle fuer "gueltig" ist
    ``summary_fields`` (dieselbe Quelle wie ``available_aggregations()`` --
    was tatsaechlich berechnet wird). Deklariert eine Groesse ausserdem
    EIGENE, auswertungsspezifische Identitaeten (``alert_metrics`` nicht
    leer, z. B. Temperatur min/max), gilt der pauschale Change-Rueckfall nur
    fuer die Groesse als Ganzes, solange KEINE solcher Deklarationen
    existieren (z. B. Wind) -- sonst wuerde eine nicht abgedeckte, aber
    valide Auswertung (Temperatur/avg) stillschweigend die
    Aenderungsraten-Identitaet einer ANDEREN Auswertung erben.
    """
    if not isinstance(metric_id, str) or not isinstance(aggregation, str):
        return None
    definition = _METRICS_BY_ID.get(metric_id)
    if definition is None or aggregation not in definition.summary_fields:
        return None
    direct = definition.alert_metrics.get(aggregation)
    if direct or definition.alert_metrics:
        return direct
    return definition.change_alert_metric


def available_aggregations(metric_id: object) -> list[str]:
    """Tatsaechlich anzeigbare Auswertungen einer Groesse, in fester Reihenfolge.

    Quelle ist ``summary_fields`` (was berechnet wird), NICHT
    ``default_aggregations`` (verspricht bei ``snowfall_limit``/
    ``freezing_level`` mehr, als berechenbar ist).
    """
    definition = _METRICS_BY_ID.get(metric_id) if isinstance(metric_id, str) else None
    if definition is None or not definition.selectable:
        return []
    return [a for a in _AGGREGATION_ORDER if a in definition.summary_fields]


def normalize_outlook_metric_ids(stored: object) -> Optional[list[str]]:
    """Gespeicherte Ausblick-Auswahl -> reine Kennungen (Issue #1848 A2).

    Versteht BEIDE Speicherformen und zwar dauerhaft, nicht als
    Uebergangskruecke: reine Kennungen (``"temperature"``, das Format seit A2)
    und die Paar-Altform (``{"metric_id": ..., "aggregation": ...}``, ADR-0037).
    Zwei Paare derselben Groesse (Tief UND Hoch) werden zu EINER Kennung --
    die Auswertungen leitet der Katalog ab, sie sind kein Speicherinhalt mehr.

    Reine Elementform-Normalisierung OHNE Katalogpruefung: sie gehoert hierher
    (Vokabular), die Existenzpruefung dagegen in den Aufloeser des
    Renderpfades. Reihenfolge des ersten Auftretens bleibt erhalten (kein
    ``set``), ``None`` heisst "kein Array" und traegt die Drei-Werte-Semantik
    unveraendert weiter.
    """
    if not isinstance(stored, list):
        return None
    kennungen: list[str] = []
    for eintrag in stored:
        if isinstance(eintrag, str):
            metric_id: object = eintrag
        elif isinstance(eintrag, dict):
            metric_id = eintrag.get("metric_id")
        else:
            metric_id = None
        if isinstance(metric_id, str) and metric_id not in kennungen:
            kennungen.append(metric_id)
    return kennungen


def outlook_friendly_capable(metric_id: object) -> bool:
    """Hat diese Groesse im Ausblick eine Einfach-Form? (Issue #2049, AC-3;
    seit #3156 allein aus ``STELLEN_ZWEI_FORMEN``, Stelle ``outlook``)."""
    return "outlook" in zwei_formen_stellen(metric_id)


def normalize_outlook_metric_formats(stored: object) -> Optional[dict[str, bool]]:
    """Gespeicherte Roh/Einfach-Zuordnung des Ausblicks -> geprueftes Mapping.

    Ladepfad-Haelfte der Speicherform ``display_config.outlook_metric_formats``
    (Issue #2049, AC-1) -- Sibling von ``outlook_metrics``, das dadurch eine
    reine ``list[str]`` bleibt (keine Rueckkehr zur Objektform, #1848 A2).

    Dieselbe Drei-Werte-Semantik wie ``normalize_outlook_metric_ids()``:
    ``None`` heisst "kein Mapping" (nie eingestellt), ein leeres Mapping heisst
    "nichts auf Einfach gestellt".

    Verworfen wird alles, was einen wirkungslosen Zustand einschleppen wuerde:
    nicht-boolesche Werte (der Umschalter kennt nur zwei Stellungen) und
    Kennungen ohne Ausblick-Stelle in ``STELLEN_ZWEI_FORMEN`` -- fuer die gibt es
    im Ausblick gar keinen Umschalter, ein gespeichertes Flag koennte also nur
    aus einem Fehler stammen und nie etwas bewirken.
    """
    if not isinstance(stored, dict):
        return None
    return {k: v for k, v in stored.items()
            if isinstance(v, bool) and outlook_friendly_capable(k)}


# Issue #3122 (Spec feat_3122_was_steht_wo, Teil A Nr. 4): EINE Quelle fuer
# "an welchen Stellen der Tabelle 'Was steht wo' hat diese Metrik zwei Formen
# (Roh/Einfach)". Nur dort gibt es einen Umschalter, nur dort wirkt ein
# gespeichertes Format; die SMS hat nie eine Wahl. Seit dem Renderer-Nachzug
# (#3156) fragt der Renderpfad allein diese Tabelle (bzw. die daraus
# abgeleiteten ``OUTLOOK_FRIENDLY_CAPABLE``/``AMPEL_METRIC_IDS``); die Deckung
# sichert tests/tdd/test_katalog_stellen_formen.py.
_VIER_STELLEN: frozenset = frozenset({"email", "telegram", "hourly", "outlook"})
_OHNE_STUNDENVERLAUF: frozenset = frozenset({"email", "telegram", "outlook"})


# Issue #3260 S1b (ADR-0127 Nr. 1, Spec feat_3260_s1b_form_je_stelle Nr. 1):
# nicht nur OB eine Stelle zwei Formen hat, sondern WELCHE Form je Stelle,
# Ausgabeart und Modus gilt. Formen: ``zahl | wort | symbol | ampelpunkt |
# kompass``. Ausgabearten: ``html | text | ascii`` (ascii = Kompakt-Mail;
# fehlt eine Ausgabeart, gilt ``text``). Die Darstellung baut allein
# ``output.metric_format.darstellung`` aus dieser Tabelle.
@dataclass(frozen=True)
class FormPaar:
    """Form bei Roh (``raw``) und bei Einfach (``simplified``); ``tag`` =
    abweichende Einfach-Form fuer einen Tageswert (Wertart ``tag``)."""

    raw: str
    simplified: str
    tag: Optional[str] = None

    def fuer(self, fmt: object, wertart: object = "stunde") -> str:
        if fmt != "simplified":
            return self.raw
        return self.tag if (wertart == "tag" and self.tag) else self.simplified


def _je_stelle(stellen: frozenset, **ausgaben: FormPaar) -> dict[str, dict[str, FormPaar]]:
    return {stelle: dict(ausgaben) for stelle in stellen}


_AMPEL_FORMEN = _je_stelle(_VIER_STELLEN, html=FormPaar("zahl", "ampelpunkt"),
                           text=FormPaar("zahl", "wort"))
# Bewoelkung: Symbol in HTML und Text; in der Kompakt-Mail (ASCII) die
# Wortstufe -- nie ein Emoji-Kurzname wie ``:partly_sunny:`` (AC-4).
_WOLKEN_FORMEN = _je_stelle(_VIER_STELLEN, html=FormPaar("zahl", "symbol"),
                            text=FormPaar("zahl", "symbol"), ascii=FormPaar("zahl", "wort"))
STELLEN_FORMEN: dict[str, dict[str, dict[str, FormPaar]]] = {
    "wind": _AMPEL_FORMEN,
    "gust": _AMPEL_FORMEN,
    "precipitation": _AMPEL_FORMEN,
    "rain_probability": _AMPEL_FORMEN,
    "cloud_total": _WOLKEN_FORMEN,
    "cloud_low": _WOLKEN_FORMEN,
    "cloud_mid": _WOLKEN_FORMEN,
    "cloud_high": _WOLKEN_FORMEN,
    # Sonnenstunden (T7 "wie heute"): die Einfach-Form folgt der Wertart, nicht
    # der Flaeche -- Stundenwert Symbol (Trip-E-Mail/-Telegram), Tageswert
    # Wortstufe (Orte-Uebersicht, Orte-Telegram, Ausblick); im Stundenverlauf
    # gesperrt (kein Stundenwert).
    "sunshine": _je_stelle(_OHNE_STUNDENVERLAUF, text=FormPaar("zahl", "symbol", tag="wort")),
    # Windrichtung: Roh = Grad, Einfach = Kompass; im Stundenverlauf immer
    # Kompass (eine Form, nicht gesperrt).
    "wind_direction": {
        **_je_stelle(_OHNE_STUNDENVERLAUF, text=FormPaar("zahl", "kompass")),
        "hourly": {"text": FormPaar("kompass", "kompass")},
    },
    # Gewitter: Ampelpunkt in der HTML-Mail in Roh UND Einfach (PO-Freigabe
    # 2026-11-17/-21, #3515), sonst ueberall das Stufenwort. Die HTML-Zelle
    # der Alarm-Mail (``alarm_html``) steuert die Tabelle nicht (ADR-0124
    # Nr. 11): sie folgt weiter dem Format der Stelle E-Mail, Roh = Wort.
    "thunder": {
        "email": {"html": FormPaar("ampelpunkt", "ampelpunkt"), "text": FormPaar("wort", "wort"),
                  "alarm_html": FormPaar("wort", "ampelpunkt")},
        **_je_stelle(frozenset({"telegram", "hourly", "outlook"}),
                     text=FormPaar("wort", "wort")),
    },
}


def form(metric_id: object, stelle: object, ausgabeart: object, fmt: object,
         wertart: object = "stunde") -> str:
    """Form von ``metric_id`` an ``stelle`` in ``ausgabeart`` bei ``fmt``
    (``raw``/``simplified``) fuer einen Wert der ``wertart`` (``stunde``/
    ``tag``). Unbekanntes ergibt ``zahl``; eine fehlende Ausgabeart faellt
    auf ``text`` zurueck."""
    ausgaben = STELLEN_FORMEN.get(metric_id, {}).get(stelle) if isinstance(metric_id, str) else None
    if not ausgaben:
        return "zahl"
    paar = ausgaben.get(ausgabeart) or ausgaben.get("text")
    return paar.fuer(fmt, wertart) if paar else "zahl"


# Abgeleitet (nicht mehr von Hand): Stellen, an denen Roh und Einfach in
# irgendeiner Ausgabeart verschieden sind.
STELLEN_ZWEI_FORMEN: dict[str, frozenset] = {
    mid: frozenset(stelle for stelle, ausgaben in stellen.items()
                   if any(p.raw != p.simplified or (p.tag and p.tag != p.raw)
                          for p in ausgaben.values()))
    for mid, stellen in STELLEN_FORMEN.items()
}

# Wortskala je Metrik und Wertart (``stunde``/``tag``); die Namen loest
# ``output.metric_format`` zu den Wortfunktionen auf (vormals if-Ketten in
# den Renderern). Niederschlag: Stunden-Skala vs. Tagessummen-Skala (#2049).
_WIND_SKALA = {"stunde": "wind_strength", "tag": "wind_strength"}
_WOLKEN_SKALA = {"stunde": "wolken", "tag": "wolken"}
WORTSKALA: dict[str, dict[str, str]] = {
    "wind": _WIND_SKALA,
    "gust": _WIND_SKALA,
    "precipitation": {"stunde": "precip_intensity", "tag": "precip_daily_sum"},
    "rain_probability": {"stunde": "rain_probability", "tag": "rain_probability"},
    "sunshine": {"tag": "sunshine"},
    "cloud_total": _WOLKEN_SKALA,
    "cloud_low": _WOLKEN_SKALA,
    "cloud_mid": _WOLKEN_SKALA,
    "cloud_high": _WOLKEN_SKALA,
    "thunder": {"stunde": "gewitter", "tag": "gewitter"},
}

# 8-Sektor-Kompass je Sprache, im Uhrzeigersinn ab Nord, je 45 Grad (#4076,
# vormals ``utils.geo._COMPASS_LABELS``). Ausgewertet nur in
# ``output.metric_format.himmelsrichtung``.
KOMPASS_SEKTOREN: dict[str, tuple[str, ...]] = {
    "en": ("N", "NE", "E", "SE", "S", "SW", "W", "NW"),
    "de": ("N", "NO", "O", "SO", "S", "SW", "W", "NW"),
}

# Grundauswahl der Tages-Summe (``TripReportConfig.daily_summary_metrics``),
# Reihenfolge = Anzeige-Reihenfolge (#4096, vormals Literal in Loader und
# Modell). Gelesen ueber ``output.metric_format.tages_summe_grundauswahl``.
TAGES_SUMME_GRUNDAUSWAHL: tuple[str, ...] = ("precipitation", "wind", "visibility", "thunder")

# Issue #1981: Alt-Schluessel (Summary-Vokabular) in ``metric_alert_levels``
# -> Alarm-Name, ``None`` = verwerfen (#959 ``snow_line``; #4096, vormals
# ``app.loader._ALT_ALERT_LEVEL_KEYS``).
# Go liest dieselbe Tabelle als `legacyAlertLevelKeys`, erzeugt von
# scripts/generate_go_metrik_wissen.py (#4021); nach Aenderung laufen lassen.
ALARM_ALT_SCHLUESSEL: dict[str, Optional[str]] = {
    "temp_max_c": "temperature_max",
    "temp_min_c": "temperature_min",
    "gust_max_kmh": "wind_gust",
    "precip_sum_mm": "precipitation_sum",
    "visibility_min_m": "visibility",
    "cape_max_jkg": "cape",
    "thunder_level_max": "thunder_level",
    "wind_max_kmh": "wind_change",
    "snow_line": "freezing_level",  # Issue #959
    "wind_chill_min_c": None,
}

# Issue #1484/#1660 A/#1728 S1/S3: abgeleitete Groesse -> Elterngroesse, in
# Ableitungs-Reihenfolge (#4096, vormals ``app.loader._DERIVED_METRIC_RULES``).
# Die Ableitung haengt allein am ``enabled`` der Elterngroesse.
ABGELEITETE_GROESSEN: tuple[tuple[str, str], ...] = (
    ("temperature_night", "temperature"),
    ("wind_chill_night", "wind_chill"),
    ("temperature_day_low", "temperature"),
    ("temperature_day_high", "temperature"),
    ("wind_chill_day_low", "wind_chill"),
    ("wind_chill_day_high", "wind_chill"),
)


@dataclass(frozen=True)
class Wortskala:
    """EINE Wortskala je Groesse als Daten (#3260 S3a, E1/T2, ADR-0127).

    ``stufen``: ``(Grenze, Stufenschluessel)`` in Pruefreihenfolge; ein Wert
    faellt in die erste Stufe, deren Grenze er per ``vergleich`` (``<``,
    ``<=``, ``>=``) erfuellt, ``None`` als Grenze ist der Rest. ``null``:
    Stufe fuer ``None`` und Werte <= 0; fehlt sie, ergibt ``None`` "–".
    Wortschluessel = ``praefix`` + Stufenschluessel. Ausgewertet nur in
    ``output.metric_format.wortstufe``/``wort``."""

    praefix: str
    vergleich: str
    stufen: tuple[tuple[Optional[float], str], ...]
    null: Optional[str] = None


WORTSKALEN: dict[str, Wortskala] = {
    "wind_strength": Wortskala("api.skala.wind.", "<", (
        (10, "schwach"), (25, "maessig"), (40, "stark"), (None, "sehr_stark"))),
    "precip_intensity": Wortskala("api.skala.niederschlag.", "<=", (
        (2, "leicht"), (10, "maessig"), (None, "stark")), null="trocken"),
    "precip_daily_sum": Wortskala("api.skala.niederschlag.", "<=", (
        (5, "leicht"), (20, "maessig"), (None, "stark")), null="trocken"),
    "rain_probability": Wortskala("api.skala.regen.", "<", (
        (25, "unwahrscheinlich"), (50, "moeglich"), (75, "wahrscheinlich"),
        (None, "sehr_wahrscheinlich"))),
    "sicht": Wortskala("telegram.fuss.sicht_", ">=", (
        (10000, "gut"), (4000, "maessig"), (None, "schlecht"))),
    # Sonnenstunden einer Tagessumme (Issue #2049 AC-8, als Daten seit #4077).
    "sunshine": Wortskala("api.skala.sonne.", "<", (
        (2, "truebe"), (5, "wechselhaft"), (8, "freundlich"), (None, "sonnig"))),
}

# Bewoelkung in Prozent: Obergrenze (einschliesslich, ``None`` = Rest),
# Symbol und Wortstufe (Katalog-Schluessel). EINE Skala fuer Symbol und Wort
# (vormals nur in ``cloud_emoji``, Issue #1214 Scheibe 6).
WOLKEN_STUFEN: tuple[tuple[Optional[float], str, str], ...] = (
    (10, "☀️", "api.skala.wolken.klar"),
    (30, "🌤️", "api.skala.wolken.heiter"),
    (70, "⛅", "api.skala.wolken.wolkig"),
    (90, "🌥️", "api.skala.wolken.stark_bewoelkt"),
    (None, "☁️", "api.skala.wolken.bedeckt"),
)

# Issue #4042 (S6d3d, #4017): Wetter-Emoji-Grenzen als Daten; Leser
# ``metric_format.nacht_emoji`` / ``dni_emoji`` / ``wetter_symbol``.
# Nacht nach Wolken %: Obergrenze (ausschliesslich, ``None`` = Rest), Emoji.
NACHT_EMOJI_STUFEN: tuple[tuple[Optional[float], str], ...] = (
    (40, "🌙"),
    (80, "🌙☁️"),
    (None, "☁️"),
)
# WMO-Codes fuer Niederschlag/Nebel/Gewitter -> Emoji; schlaegt Nacht, DNI und
# Wolken (Leser ``metric_format.wetter_emoji``, aus weather_metrics seit #4077).
WMO_EMOJI: dict[int, str] = {
    45: "🌫️", 48: "🌫️",                       # Fog
    51: "🌦️", 53: "🌦️", 55: "🌧️",           # Drizzle
    56: "🌧️", 57: "🌧️",                       # Freezing drizzle
    61: "🌧️", 63: "🌧️", 65: "🌧️",           # Rain
    66: "🌨️", 67: "🌨️",                       # Freezing rain
    71: "❄️", 73: "❄️", 75: "❄️", 77: "❄️",   # Snow
    80: "🌦️", 81: "🌧️", 82: "🌧️",           # Rain showers
    85: "🌨️", 86: "🌨️",                       # Snow showers
    95: "⛈️", 96: "⛈️", 99: "⛈️",             # Thunderstorm
}
# Tag nach Direktstrahlung W/m2: Untergrenze, ob sie selbst NICHT zaehlt
# (strikt), Emoji; ``None`` = Rest.
DNI_EMOJI_STUFEN: tuple[tuple[Optional[float], bool, str], ...] = (
    (600, False, "☀️"),
    (300, False, "🌤️"),
    (120, False, "⛅"),
    (0, True, "🌥️"),
    (None, False, "☁️"),
)
# Wettersymbol des Altwegs (compare.py): Wolken %, Obergrenze ausschliesslich.
SYMBOL_WOLKEN_STUFEN: tuple[tuple[Optional[float], str], ...] = (
    (20, "☀️"),
    (50, "⛅"),
    (80, "🌥️"),
    (None, "☁️"),
)
# Niederschlag ueber dieser Menge (mm) schlaegt die Wolken; unter dieser
# Temperatur (Grad C) faellt er als Schnee.
SYMBOL_NIEDERSCHLAG_UEBER_MM = 0.5
SYMBOL_SCHNEE_UNTER_C = 0
SYMBOL_REGEN = "🌧️"
SYMBOL_SCHNEE = "❄️"

# Issue #4043 (S6d3e, #4017): Grenzen in Tagesvergleich, Trip-Alarm und
# Report-Planer als Daten; Leser ``metric_format.vortag_richtung`` /
# ``briefing_regen_angekuendigt`` / ``trend_notiz_spuerbar``.
# Vortags-Zeile (Altweg ohne Metrik-Auswahl): spuerbar, wenn der Betrag der
# Abweichung (Temperatur-Mittel Grad C, Regen-Summe mm) die Grenze UEBERsteigt.
VORTAG_ALTWEG_SPUERBAR_UEBER: dict[str, float] = {
    "temperature": 1.5,
    "precipitation": 1.0,
}
# Radar-Alarm: Regen gilt im Briefing als angekuendigt AB dieser Menge (mm).
BRIEFING_REGEN_ANGEKUENDIGT_AB_MM = 0.5
# Trend-Hinweis des Report-Planers: Regen (mm) bzw. Boeen (km/h) UEBER der Grenze.
TREND_NOTIZ_UEBER: dict[str, float] = {
    "precipitation": 5,
    "wind": 40,
}

# Issue #4045 (S6d3g, #4017): Grenzen der Mail-Bausteine als Daten; Leser
# ``metric_format.konfidenz_stufe`` / ``sicht_km_text``.
# Konfidenz-Stufe ab (einschliesslich), absteigend; darunter "niedrig".
KONFIDENZ_STUFE_AB: dict[str, float] = {
    "hoch": 80,
    "mittel": 60,
}
# Sichtweite (m): ab hier ganze km ohne Nachkommastelle in der Mail-Zelle.
SICHT_GANZE_KM_AB_M = 10000

# Issue #4046 (S6d3h, #4017): Gueltigkeitsbereich der nordamerikanischen
# Windchill-Formel (beide Grenzen einschliesslich); Leser
# ``metric_format.windchill_gueltig``.
WINDCHILL_GUELTIG_BIS_TEMP_C = 10
WINDCHILL_GUELTIG_AB_WIND_KMH = 4.8

# Orte-Telegram: Einfach traegt bei diesen Groessen die Stunden-Marke ``@h``
# (Spec feat_3122 Nr. 4, letzter Satz); Leser ab Scheibe C.
STUNDEN_MARKE: frozenset = frozenset({"wind", "gust", "precipitation", "rain_probability"})

# Spec Teil A Nr. 5: Groessen, die ein Zeitfenster zusammenfassen (Nacht,
# Tagestief/-hoch) -- ohne Stundenwert, daher keine eigene Spalte
# in der Stundentabelle der Trip-Mail und gesperrt im Stundenverlauf.
# #3819: einzige Quelle der gesperrten Stellen; die Renderer-Mengen
# (``email.helpers.NO_HOURLY_COLUMN_METRIC_IDS``,
# ``channel_layout.VISIBILITY_GATE_IDS``) sind Alias hierauf,
# ``compare_hourly_metric_ids.HOURLY_EXCLUDED_METRIC_IDS`` ist ueber
# ``stellen_sperre(., "hourly", .)`` abgeleitet (plus Sonnenstunden).
FENSTER_METRIC_IDS: frozenset = frozenset({
    "temperature_night", "wind_chill_night",
    "temperature_day_low", "temperature_day_high",
    "wind_chill_day_low", "wind_chill_day_high",
})


def zwei_formen_stellen(metric_id: object) -> frozenset:
    """Stellen, an denen ``metric_id`` zwei Formen hat (Spec #3122 Nr. 4)."""
    if not isinstance(metric_id, str):
        return frozenset()
    return STELLEN_ZWEI_FORMEN.get(metric_id, frozenset())


# Issue #2049/#3156: die Groessen mit Einfach-Form im 3-Tages-Ausblick --
# abgeleiteter Alias der Quelle (Stelle ``outlook``), bleibt fuer den
# Frontend-Drift-Test (`outlookFriendlyCapability.ts`) bis #3154.
OUTLOOK_FRIENDLY_CAPABLE: frozenset = frozenset(
    m for m, stellen in STELLEN_ZWEI_FORMEN.items() if "outlook" in stellen)

# Issue #3156 (ADR-0124 Nr. 5): Groessen, deren Einfach-Form in der HTML-Mail
# der Ampelpunkt ist -- zwei Formen an der E-Mail-Stelle UND Ampel-Schwellen.
# Gewitter hat keine Schwellen (eigener Zweig, Stufenwort im Text).
AMPEL_METRIC_IDS: frozenset = frozenset(
    m.id for m in _METRICS
    if "email" in zwei_formen_stellen(m.id) and m.display_thresholds)


def standard_form(metric_id: str) -> str:
    """Katalog-Standard ``raw | simplified`` einer Metrik (Trip und Orte
    gleich): Einfach, wenn der Katalog-Standard keine Rohzahl ist."""
    definition = _METRICS_BY_ID.get(metric_id)
    if definition is None or definition.default_format_mode == "raw":
        return "raw"
    return "simplified"


def _hat_sms_kuerzel(metric_id: str) -> bool:
    return bool(
        SMS_SYMBOL_BY_METRIC.get(metric_id)
        or SMS_MULTI_SYMBOLS_BY_METRIC.get(metric_id)
        or get_sms_code(metric_id)
    )


#: Sperrgrund "keine eigene Spalte" (Fenstergroessen in der Stundentabelle der
#: Trip-Mail); gelesen auch von ``services.placements`` (#3819, eine Quelle).
GRUND_KEINE_EIGENE_SPALTE = "keine_eigene_spalte"


def stellen_sperre(metric_id: object, stelle: object, surface: object) -> Optional[str]:
    """Grund-Schluessel, wenn ``metric_id`` an ``stelle`` keine eigene Ausgabe
    hat (Spec #3122 Nr. 5), sonst ``None``. Eine Bedingung (z. B. Nachttief
    in Telegram nur abends) ist keine Sperre. Unbekanntes sperrt nie."""
    if not isinstance(metric_id, str) or metric_id not in _METRICS_BY_ID:
        return None
    if stelle == "hourly" and (metric_id in FENSTER_METRIC_IDS or metric_id == "sunshine"):
        return "kein_stundenwert"
    if stelle == "email" and surface == "trip" and metric_id in FENSTER_METRIC_IDS:
        return GRUND_KEINE_EIGENE_SPALTE
    if stelle == "outlook" and not available_aggregations(metric_id):
        return "kein_tageswert"
    if stelle == "sms" and not _hat_sms_kuerzel(metric_id):
        return "kein_kuerzel"
    return None


def karten_sperre(metric_id: object, stelle: object, surface: object) -> Optional[str]:
    """Sperrgrund einer Zelle der Karte "Was steht wo": ``stellen_sperre``
    und dazu die SMS-Stelle einer Trip-Eltern-Metrik ohne eigenes Symbol
    (#3373, ``kein_kuerzel``). Nur Darstellung, nie Versand-Aufloesung."""
    grund = stellen_sperre(metric_id, stelle, surface)
    if grund is None and stelle == "sms" and surface == "trip" and isinstance(metric_id, str) \
            and eltern_ohne_trip_kuerzel(metric_id):
        return "kein_kuerzel"
    return grund


def eltern_ohne_trip_kuerzel(metric_id: str) -> bool:
    """Eltern-Metrik ohne eigenes Symbol der Trip-SMS (``temperature``): ihre
    Werte tragen die Kinder-Zeilen (``N``, ``D…``); ein Haken an der Eltern-
    Zeile haette keine Wirkung (#3373). ``wind_chill`` (``TF``) bleibt. Nur
    fuer die Darstellung der Karte -- die Versand-Aufloesung (``stellen_sperre``)
    kennt diese Sperre nicht, ``temperature`` bleibt dort in der SMS-Liste."""
    if SMS_SYMBOL_BY_METRIC.get(metric_id) or SMS_MULTI_SYMBOLS_BY_METRIC.get(metric_id):
        return False
    return any(elter == metric_id for _kind, elter in ABGELEITETE_GROESSEN)


def aggregation_label_de(aggregation: object) -> str:
    """Deutsche Beschriftung einer Auswertung (``""`` wenn unbekannt)."""
    return _AGGREGATION_LABELS_DE.get(aggregation, "") if isinstance(aggregation, str) else ""


def aggregation_label(aggregation: object, lang: str = "de") -> str:
    """Beschriftung einer Auswertung in ``lang`` (``""`` wenn unbekannt)."""
    if lang != "en":
        return aggregation_label_de(aggregation)
    return _AGGREGATION_LABELS_EN.get(aggregation, "") if isinstance(aggregation, str) else ""


def get_metric(metric_id: str) -> MetricDefinition:
    """Get metric definition by ID. Raises KeyError if not found."""
    return _METRICS_BY_ID[metric_id]


def get_metric_by_col_key(col_key: str) -> MetricDefinition:
    """Get metric definition by column key. Raises KeyError if not found."""
    return _METRICS_BY_COL_KEY[col_key]


def get_all_metrics() -> list[MetricDefinition]:
    """Get user-selectable metric definitions in display order.

    Excludes metrics with selectable=False (e.g. confidence) which are
    kept in _METRICS for internal computation but must not appear in the
    user-visible catalog (/api/metrics) or any selection UI.
    Use _METRICS directly when internal iteration over all metrics is needed.
    """
    return [m for m in _METRICS if m.selectable]


# Issue #2794 S3a (AC-27): Eigenschaften je Metrik fuer den Reiter Wetter, EINE
# Quelle fuer /api/metrics (keine Frontend-Kopie). Stammdaten aus
# docs/context/einstellungen_neu.md §4.2/§4.4. Je Metrik:
# (UI-Gruppe, alarmfaehig, erlaubte Ampel-Seiten, nur Anzeige).
# Seiten: both|upper|lower|level; None nur bei reiner Anzeige (keine Ampel).
# Metriken ohne Vorlagen-Zeile in ampel_templates (Tages-/Nacht-Varianten,
# Luftdruck, Niederschlagsart, mittlere/hohe Wolken) tragen keine Ampel und
# sind daher reine Anzeige. is_precursor kommt unveraendert aus dem Katalog.
WETTER_GRUPPEN: tuple[str, ...] = (
    "temperature", "wind", "precip_thunder", "sky_visibility", "snow_height",
)
_REITER_WETTER: dict[str, tuple[str, bool, Optional[str], bool]] = {
    # Issue #2955: Reihenfolge = Zeilenfolge im Reiter (Mockup Fassung 3), als
    # ``rang`` an /api/metrics. Mail-/SMS-Spalten folgen weiter ``_METRICS``.
    "temperature": ("temperature", True, "both", False),
    "temperature_night": ("temperature", True, "both", False),
    "temperature_day_low": ("temperature", False, None, True),
    "temperature_day_high": ("temperature", False, None, True),
    "wind_chill": ("temperature", False, "both", False),
    "wind_chill_night": ("temperature", False, None, True),
    "wind_chill_day_low": ("temperature", False, None, True),
    "wind_chill_day_high": ("temperature", False, None, True),
    "humidity": ("temperature", False, "upper", False),
    "dewpoint": ("temperature", False, "upper", False),
    "wind": ("wind", True, "both", False),
    "gust": ("wind", True, "upper", False),
    "wind_direction": ("wind", False, None, True),
    "precipitation": ("precip_thunder", True, "upper", False),
    "thunder": ("precip_thunder", True, "level", False),
    "rain_probability": ("precip_thunder", False, "upper", False),
    "precip_type": ("precip_thunder", False, None, True),
    "visibility": ("sky_visibility", True, "lower", False),
    "cloud_total": ("sky_visibility", False, "upper", False),
    "cloud_low": ("sky_visibility", False, "upper", False),
    "cloud_mid": ("sky_visibility", False, None, True),
    "cloud_high": ("sky_visibility", False, None, True),
    "uv_index": ("sky_visibility", True, "upper", False),
    "sunshine": ("sky_visibility", False, "lower", False),
    "pressure": ("sky_visibility", False, None, True),
    "freezing_level": ("snow_height", True, "both", False),
    "snowfall_limit": ("snow_height", True, "both", False),
    "fresh_snow": ("snow_height", True, "upper", False),
    "snow_depth": ("snow_height", True, "both", False),
}
_REITER_WETTER_RANG: dict[str, int] = {mid: i for i, mid in enumerate(_REITER_WETTER)}


def reiter_wetter_eigenschaften(m: MetricDefinition) -> dict:
    """Felder des Reiters Wetter fuer eine Metrik (Issue #2794 S3a, AC-27).
    Unbekannte Metrik -> ``KeyError`` (neue Metrik muss hier eingetragen werden)."""
    group, alertable, sides, display_only = _REITER_WETTER[m.id]
    return {
        "group": group,
        "alertable": alertable and not m.is_precursor and not display_only,
        "is_precursor": m.is_precursor,
        "allowed_sides": sides,
        "display_only": display_only,
        # Issue #2955: Zeilenfolge im Reiter (Reihenfolge von _REITER_WETTER).
        "rang": _REITER_WETTER_RANG[m.id],
    }


def normalize_command_word(word: str) -> str:
    """Normalisiert ein getipptes Abrufwort (Issue #2134).

    Kleingeschrieben, ``%`` -> ``pct``, ``°`` getilgt, uebrige
    Nicht-Alphanumerik getilgt. Die ``%``-Regel ist keine Kosmetik: ohne sie
    fielen ``Rain`` (precipitation) und ``Rain%`` (rain_probability) auf
    dasselbe Wort zusammen. ``0°Line`` -> ``0line``.
    """
    w = (word or "").strip().lower().replace("%", "pct").replace("°", "")
    return re.sub(r"[^a-z0-9]", "", w)


def metric_command_words() -> dict[str, str]:
    """Normalisiertes Abrufwort -> ``metric.id`` (Issue #2134).

    Einzige Quelle des Ad-hoc-Abrufvokabulars. Speist sich ausschliesslich aus
    ``get_all_metrics()`` und erbt damit die ``selectable=False``-Filterung
    (``confidence`` #710, ``temperature_cold``, ``cape``) — eine eigene
    Iteration ueber ``_METRICS`` wuerde diese Regel ein zweites Mal
    formulieren, also genau die Doppelpflege einfuehren, die dieses Ticket
    abschafft.

    Erste Schreibweise ist die Tabellenueberschrift ``col_label`` (PO-Vorgabe
    1), zweite der ``sms_code`` — er macht schwer tippbare Kuerzel wie
    ``0°Line`` ueber ``FZ`` erreichbar. Die Ueberschrift gewinnt bei Gleichheit
    (``setdefault`` in zwei Durchlaeufen), damit ein kuenftiges Kuerzel keine
    bestehende Ueberschrift verdraengt.
    """
    woerter: dict[str, str] = {}
    for metric in get_all_metrics():
        wort = normalize_command_word(metric.col_label)
        if wort:
            woerter.setdefault(wort, metric.id)
    for metric in get_all_metrics():
        wort = normalize_command_word(metric.sms_code)
        if wort:
            woerter.setdefault(wort, metric.id)
    # #2417 AC-13/AC-15: was man in der SMS liest, kann man zuruecksenden --
    # dritte Schreibweise sind die gesendeten Symbole (``D``, ``N``, ``NS24+``).
    for metric in get_all_metrics():
        gesendet = (*metric.sms_multi_symbols, SMS_SYMBOL_GRAMMAR.get(metric.id, ""))
        for symbol in gesendet:
            wort = normalize_command_word(symbol)
            if wort:
                woerter.setdefault(wort, metric.id)
    return woerter


def get_metrics_by_category(category: str) -> list[MetricDefinition]:
    """Get metrics filtered by category."""
    return [m for m in _METRICS if m.category == category]


def get_default_enabled_metrics() -> list[str]:
    """Get IDs of metrics enabled by default."""
    return [m.id for m in _METRICS if m.default_enabled]


def build_default_display_config(trip_id: str = "") -> "UnifiedWeatherDisplayConfig":
    """
    Build default UnifiedWeatherDisplayConfig matching current EmailReportDisplayConfig defaults.

    This ensures backward compatibility: reports without explicit config
    produce identical output to the current hardcoded defaults.
    """
    from app.models import MetricConfig, UnifiedWeatherDisplayConfig

    # Issue #89: Alerts are explicit opt-ins per sms_format.md v2.0.
    # default_change_threshold from MetricDefinition serves as the Δ-default
    # WHEN the user activates the alert — not as an activation trigger.
    metrics = []
    for m in _METRICS:
        metrics.append(MetricConfig(
            metric_id=m.id,
            enabled=m.default_enabled,
            alert_enabled=False,
        ))

    return UnifiedWeatherDisplayConfig(
        trip_id=trip_id,
        metrics=metrics,
        show_night_block=True,
        night_interval_hours=2,
        thunder_forecast_days=2,
        updated_at=datetime.now(timezone.utc),
    )


WEATHER_TEMPLATES: dict[str, dict] = {
    "alpen-trekking": {
        "label": "Alpen-Trekking",
        "metrics": [
            "temperature", "temperature_night", "wind_chill", "wind", "gust", "precipitation",
            "thunder", "rain_probability", "snowfall_limit",
            "freezing_level", "cloud_total", "cloud_low", "visibility", "uv_index",
        ],
    },
    "wandern": {
        "label": "Wandern",
        "metrics": [
            "temperature", "temperature_night", "humidity", "wind", "gust", "precipitation",
            "rain_probability", "cloud_total", "sunshine", "uv_index",
        ],
    },
    "skitouren": {
        "label": "Skitouren",
        "metrics": [
            "temperature", "temperature_night", "wind_chill", "wind", "gust", "precipitation",
            "fresh_snow", "snow_depth", "snowfall_limit", "freezing_level",
            "cloud_total", "cloud_low", "visibility",
        ],
    },
    "wintersport": {
        "label": "Wintersport",
        "metrics": [
            "temperature", "temperature_night", "wind_chill", "wind", "gust", "precipitation",
            "fresh_snow", "snow_depth", "cloud_total", "sunshine", "visibility",
        ],
    },
    "radtour": {
        "label": "Radtour",
        "metrics": [
            "temperature", "temperature_night", "wind", "wind_direction", "gust", "precipitation",
            "rain_probability", "thunder", "cloud_total", "sunshine", "uv_index",
        ],
    },
    "wassersport": {
        "label": "Wassersport",
        "metrics": [
            "temperature", "temperature_night", "wind", "gust", "wind_direction", "precipitation",
            "rain_probability", "thunder", "cloud_total", "visibility",
        ],
    },
    "allgemein": {
        "label": "Allgemein",
        "metrics": [
            "temperature", "temperature_night", "wind", "gust", "precipitation",
            "rain_probability", "cloud_total", "sunshine",
        ],
    },
}


def get_all_templates() -> list[dict]:
    """Return all weather templates as a list of structured dicts.

    Returns:
        List of {"id": str, "label": str, "metrics": list[str]}
        in insertion order (alpen-trekking first, allgemein last).

    Issue #1585: nicht waehlbare Groessen (``selectable=False``) fallen aus den
    Profil-Listen heraus. ``WEATHER_TEMPLATES`` nennt ``cape`` zwar bereits
    nicht mehr -- der Filter bleibt als strukturelle Sicherung, damit die
    naechste ``selectable=False``-Groesse hier nicht erneut vergessen wird.
    """
    selectable_ids = {m.id for m in get_all_metrics()}
    return [
        {
            "id": tid,
            "label": tdata["label"],
            "metrics": [m for m in tdata["metrics"] if m in selectable_ids],
        }
        for tid, tdata in WEATHER_TEMPLATES.items()
    ]


def build_default_display_config_for_profile(
    location_id: str,
    profile: "ActivityProfile",
) -> "UnifiedWeatherDisplayConfig":
    """Build a UnifiedWeatherDisplayConfig with metrics enabled for the given profile."""
    from app.models import MetricConfig, UnifiedWeatherDisplayConfig

    from app.profile import vorlage_fuer_profil

    template = WEATHER_TEMPLATES.get(vorlage_fuer_profil(profile.value), WEATHER_TEMPLATES["allgemein"])
    enabled_ids = set(template["metrics"])
    metrics = []
    for metric_def in get_all_metrics():
        metrics.append(MetricConfig(
            metric_id=metric_def.id,
            enabled=metric_def.id in enabled_ids,
        ))
    return UnifiedWeatherDisplayConfig(
        trip_id=location_id,
        metrics=metrics,
        updated_at=datetime.now(timezone.utc),
    )


def get_change_detection_map() -> dict[str, float]:
    """
    Build {summary_field: threshold} from MetricCatalog.

    Iterates all metrics, expands summary_fields, pairs each field
    with default_change_threshold. Skips metrics with threshold=None.

    Returns:
        Dict mapping SegmentWeatherSummary field names to thresholds.
        Example: {"temp_min_c": 5.0, "temp_max_c": 5.0, "wind_max_kmh": 20.0, ...}
    """
    result: dict[str, float] = {}
    for m in _METRICS:
        if m.default_change_threshold is None:
            continue
        # Issue #889 / #914: Vorboten-Metriken (is_precursor=True) tragen
        # default_change_threshold für Katalog-Vollständigkeit (sms_code),
        # sind aber NICHT Teil der Change-Detection-Map.
        if m.is_precursor:
            continue
        # Issue #1585: eine zentral nicht wählbare Größe (cape) darf keinen
        # Änderungs-Alarm mehr auslösen — sonst bliebe cape_max_jkg als
        # Schwelle stehen, obwohl die Größe nirgends mehr wählbar ist.
        if not m.selectable:
            continue
        for aggregation, summary_field in m.summary_fields.items():
            # Issue #1468: Beginn-Felder tragen einen ZEITPUNKT, keinen
            # Messwert -- `abs(delta) > threshold` waere dort ein Vergleich
            # von timedelta mit float (TypeError). Der Beginn-Alarm laeuft
            # ueber seine eigene Weiche in `detect_changes()`.
            if aggregation == ONSET_AGGREGATION:
                continue
            result[summary_field] = m.default_change_threshold
    return result


def get_compact_label_for_field(summary_field: str) -> tuple[str, str] | None:
    """
    Reverse-lookup: summary_field -> (compact_label, unit_short).

    Finds the MetricDefinition that maps to this summary field
    and returns compact label + short unit for SMS formatting.

    Args:
        summary_field: SegmentWeatherSummary field name (e.g. "temp_max_c")

    Returns:
        (compact_label, unit_short) or None if not found.
        Example: ("T", "C") for "temp_max_c"
    """
    for m in _METRICS:
        if summary_field in m.summary_fields.values():
            # Derive short unit from full unit (remove special chars)
            unit_short = m.unit.replace("°", "").replace("/", "").replace(" ", "")
            return (m.compact_label, unit_short)
    return None


def get_label_for_field(summary_field: str) -> tuple[str, str, str] | None:
    """
    Reverse-lookup: summary_field -> (label_de, aggregation, unit).

    For human-readable display in alert emails.
    Example: "temp_max_c" -> ("Temperatur", "max", "°C")
    """
    for m in _METRICS:
        for agg, field in m.summary_fields.items():
            if field == summary_field:
                return (m.label_de, agg, m.unit)
    return None


def metric_and_aggregation_for_field(
    summary_field: str, *, _registry: Optional[list] = None,
) -> Optional[tuple[str, str]]:
    """Reverse-lookup: summary_field -> (metric_id, aggregation).

    Issue #1459 (O1): liefert die Register-Kennung selbst -- das, was
    get_label_for_field()/get_compact_label_for_field() nicht tun.

    Anders als die beiden Vorbilder NICHT "erstes Treffer-Item gewinnt": bei
    mehreren Treffern entscheidet inhaltlich, welcher `selectable=True` ist
    (die nutzersichtbare Groesse; interne Pseudo-Groessen wie
    "temperature_cold" verlieren). Bleiben danach 0 oder >=2 Kandidaten, ist
    das Feld echt mehrdeutig -- das wird geloggt, NICHT stillschweigend ueber
    die Listenposition entschieden (Praezedenzfaelle #1257, #1444 S2a).

    Fail-soft per `None` statt Exception: die Funktion laeuft innerhalb eines
    Alarm-Laufs; eine Katalog-Inkonsistenz darf keine Gewitter- oder
    Amtswarnung scheitern lassen.

    `_registry` ist ein Test-Seam fuer den Reihenfolge-Unabhaengigkeits-
    Nachweis (Issue #1459 AC-5) -- Default ist die echte `_METRICS`.
    """
    registry = _registry if _registry is not None else _METRICS
    matches = [
        (m, agg)
        for m in registry
        for agg, field in m.summary_fields.items()
        if field == summary_field
    ]
    if len(matches) == 1:
        return (matches[0][0].id, matches[0][1])
    if not matches:
        return None
    selectable_matches = [(m, agg) for m, agg in matches if m.selectable]
    if len(selectable_matches) == 1:
        return (selectable_matches[0][0].id, selectable_matches[0][1])
    logger.warning(
        "metric_and_aggregation_for_field: mehrdeutiges Summary-Feld %r "
        "(%d Treffer, %d davon selectable) -- Register-Paar im Alarm-Protokoll "
        "ausgelassen",
        summary_field, len(matches), len(selectable_matches),
    )
    return None


def metric_id_for_field_direction(
    summary_field: str, direction: str, *, _registry: Optional[list] = None,
) -> str:
    """Richtungsbewusster Reverse-Lookup: summary_field -> metric_id (Issue #2408).

    Zweite Primitive neben dem richtungsblinden
    `metric_and_aggregation_for_field` (Kanalpfad, ADR-0077): der
    Alarm-Renderer braucht die Richtung, damit ein Kaeltealarm auf
    `temp_min_c` die cmp-'unter'-Metrik (`temperature_cold`) nennt und das
    Tageshoch die cmp-'über'-Metrik (`temperature`).

    Strikt, kein stiller Fallback: eindeutiges Feld -> dessen ID; mehrdeutig
    -> Wahl per cmp (`decrease` -> 'unter', sonst 'über'); unbekanntes Feld
    -> `KeyError`; mehrdeutig ohne cmp-Treffer -> `ValueError`.

    `_registry` ist ein Test-Seam -- Default ist die echte `_METRICS`.
    """
    registry = _registry if _registry is not None else _METRICS
    candidates = [m for m in registry if summary_field in m.summary_fields.values()]
    if not candidates:
        raise KeyError(f"Unbekanntes summary_field für Alert-Projektion: {summary_field!r}")  # i18n-log
    if len(candidates) == 1:
        return candidates[0].id
    want = "unter" if direction == "decrease" else "über"  # i18n-fest: cmp-Protokollwert, nie übersetzen
    for m in candidates:
        if m.cmp == want:
            return m.id
    raise ValueError(
        f"Mehrdeutiges Feld {summary_field!r} (direction={direction!r}) ohne passende cmp"  # i18n-log
    )


# Issue #914 Slice 1: Helper lookups for alert render stammdaten.

def get_sms_code(metric_id: str) -> str:
    """Get the SMS token for a metric.

    Returns empty string if metric not found or has no sms_code.
    """
    m = _METRICS_BY_ID.get(metric_id)
    return m.sms_code if m is not None else ""


def kuerzel_bedeutung(metric_id: str, kuerzel: str, lang: str) -> Optional[str]:
    """Bedeutung eines gesendeten Kuerzels aus ``kuerzel_bedeutung_de/en``
    der Metrik; ``None``, wo der Katalog keine fuehrt.

    #3122 B2b: Die Orte-SMS sendet das Register-Kuerzel (``NS``), die Trip-SMS
    dessen Grammatikform (``SMS_SYMBOL_GRAMMAR``, ``NS24+``); die Bedeutung
    steht einmal, unter der Grammatikform. Das Register-Kuerzel liest sie
    dort -- ein zweiter Schluessel im dict stuende sonst zusaetzlich in der
    CODES-/KUERZEL-Antwort (``codes_text`` nennt jeden Schluessel)."""
    m = _METRICS_BY_ID.get(metric_id)
    if m is None:
        return None
    bedeutung = m.kuerzel_bedeutung_en if lang == "en" else m.kuerzel_bedeutung_de
    if kuerzel in bedeutung:
        return bedeutung[kuerzel]
    grammatik = SMS_SYMBOL_GRAMMAR.get(metric_id, "").rstrip(":")
    if kuerzel and kuerzel == m.sms_code and grammatik:
        return bedeutung.get(grammatik)
    return None


def kurzform_kuerzel(
    metric_id: str,
    *,
    mehrfach_symbole: Optional[Mapping[str, tuple[str, ...]]] = None,
    sms_codes: Optional[Mapping[str, str]] = None,
) -> str:
    """Das Kuerzel, das die Kurzform (SMS/Premium-SMS) fuer diese Groesse
    TATSAECHLICH sendet -- ``""`` wenn sie keines fuehrt (#2232).

    Rangfolge identisch zu ``/api/sms-symbols::_symbols_for`` und
    ``_kurzform_kuerzel`` (oben): Mehrfach-Token haben Vorrang, davon benennt
    das ERSTE die Groesse; ``":"`` trennt nur eine Stufenangabe ab und gehoert
    nicht zum Kuerzel. Erst danach greift ``sms_code``.

    Warum es diese Funktion neben ``get_sms_code()`` gibt: ``sms_code`` ist
    global eindeutig (drei Waechter, u. a.
    ``test_sms_token_symbol_register_ratchet.py::
    test_register_kuerzel_bezeichnen_je_genau_eine_groesse``) und deshalb fuer
    Groessen, die ein Kuerzel mit ihrer Elterngroesse TEILEN, nicht besetzbar:
    ``temperature_day_high`` sendet dasselbe ``D`` wie ``temperature``, weil
    beide "Tageshoechst" bedeuten -- (seit #3091 dasselbe Tagesfenster; die Kennungen bleiben getrennt, #1848
    Scheibe C). Genau diese Groessen fuehren ihr Kuerzel in
    ``sms_multi_symbols``. Wer das gesendete Kuerzel braucht (Vergleichs-SMS,
    Editor-Marke), fragt hier; wer die eindeutige Registerkennung braucht
    (Alarm-Pfad), fragt ``get_sms_code()``.

    ``mehrfach_symbole``/``sms_codes`` injizieren Registerkopien (Muster
    ``compare_metric_catalog.kuerzel_identity_violations(entries=...)``).
    Gebraucht wird das fuer den Wirkungsnachweis der RANGFOLGE: im echten
    Register traegt keine Groesse zugleich ein ``sms_code`` UND ein davon
    ABWEICHENDES ``sms_multi_symbols[0]``, eine Vertauschung der beiden Zweige
    waere dort also unbeobachtbar (Adversary-Fund F001). Ueber die Parameter
    laesst sich genau so ein divergierender Datenpunkt vorlegen -- ohne
    ``patch()`` auf Modulglobale.
    """
    mehrfach = (
        SMS_MULTI_SYMBOLS_BY_METRIC if mehrfach_symbole is None else mehrfach_symbole
    ).get(metric_id)
    if mehrfach:
        return mehrfach[0].rstrip(":")
    if sms_codes is None:
        return get_sms_code(metric_id)
    return sms_codes.get(metric_id, "")


def get_decimals(metric_id: str) -> int:
    """Get the display decimal places for a metric.

    Returns 0 if metric not found or decimals is None.
    """
    m = _METRICS_BY_ID.get(metric_id)
    if m is None or m.decimals is None:
        return 0
    return m.decimals


def get_cmp(metric_id: str) -> str:
    """Get the comparison direction ('über' or 'unter') for a metric.

    Returns empty string if metric not found or has no cmp set.
    """
    m = _METRICS_BY_ID.get(metric_id)
    return m.cmp if m is not None else ""


def get_alert_label(metric_id: str, lang: str = "de") -> str:
    """Alert label for a metric (short form for alert renderers) in ``lang``.

    Falls back to label_de if alert_label is empty; unknown metric -> its id.
    Issue #2662: ``lang="en"`` via ``MetricDefinition.alert_label_for``.
    """
    m = _METRICS_BY_ID.get(metric_id)
    if m is None:
        return metric_id
    return m.alert_label_for(lang)


def _format_de_thousand(value: float) -> str:
    """12240 → '12.240', 12240.7 → '12.241' (gerundet, integer-Display)."""
    return f"{int(round(value)):,}".replace(",", ".")


def format_metric_value(
    unit: str, value: float, *, signed: bool = False, lang: str = "de",
) -> str:
    """
    Einheits-spezifische DE-Formatierung mit Tausender-Trenner.

    - m, km, hPa            → integer, Tausender-Trenner DE (Punkt)
    - %                     → integer (kaufmännische Rundung)
    - km/h                  → integer
    - °C, mm                → 1 NK, Dezimaltrenner Komma
    - sonst                 → str(value)

    signed=True präfixt '+' bei positiven Werten (Delta-Darstellung),
    Unicode-Minus '−' (U+2212) bei negativen Werten.
    signed=False: negative Werte bei m/km/hPa/%/km/h ebenfalls Unicode-Minus.

    Issue #2667: ``lang="en"`` mit Tausender-Komma und Dezimalpunkt
    (ADR-0104 Nr. 6); ``de`` bleibt byte-gleich.
    """
    abs_v = abs(value)
    en = lang == "en"
    if unit in ("m", "km", "hPa"):
        formatted = f"{int(round(abs_v)):,}" if en else _format_de_thousand(abs_v)
    elif unit in ("%", "km/h"):
        formatted = f"{int(round(abs_v))}"
    elif unit in ("°C", "mm"):
        formatted = f"{abs_v:.1f}" if en else f"{abs_v:.1f}".replace(".", ",")
    else:
        return str(value)

    sign = ""
    if signed:
        if value > 0:
            sign = "+"
        elif value < 0:
            sign = "−"  # U+2212
    elif value < 0 and unit in ("m", "km", "hPa", "%", "km/h", "°C", "mm"):
        sign = "−"

    return f"{sign}{formatted} {unit}".strip()


def get_col_defs() -> list[tuple[str, str, str]]:
    """
    Get column definitions for formatter, ordered by catalog order.

    Returns list of (col_key, col_label, col_key) tuples matching
    the old _COL_DEFS format.
    """
    return [(m.col_key, m.col_label, m.col_key) for m in _METRICS]
