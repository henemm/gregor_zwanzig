# Kontext: Alarm bei Schneehöhe und Nacht-Tiefsttemperatur (#3945, S7c2)

Gesamt-Spec: `docs/specs/modules/feat_2799_s7_ampel_weitere.md` (AC-15 Alarmteil, AC-16, AC-24).
Vorlage für Form und Umfang der Teil-Spec: `docs/specs/fast/feat-3944-alarm-hoehengrenzen.md`.

## Befunde (gelesen am 23.12.2026, Stand 9db897c0b)

1. `AMPEL_FELDER` (`src/services/ampel_alarm.py`) hat für beide Größen keinen Eintrag, einen `AlertMetric` gibt es
   auch nicht. Muster ohne eigenen `AlertMetric`: UV und Schneefallgrenze (`aktivierung=None`, aktiv über die
   Metrik selbst).
2. **Schneehöhe, frischer Wert fehlt:** Der Alarmabruf holt sie nie: `enrich_snow=False` in `trip_alert.py`
   (`_segment_fetcher`) und in `compare_location_weather_source.py`. Ein Eintrag in `AMPEL_FELDER` allein alarmiert
   also nie. Der Wert kommt aus SNOWGRID (GeoSphere, nur Alpenraum); `openmeteo._stamp_snow` setzt einen einzigen
   Messwert auf alle Stunden, also keine Vorhersage und keine sinnvolle Spitzenstunde. `enrich_snow` ist Teil des
   Cache-Schlüssels in `SegmentWeatherService`.
3. **Schneehöhe, Seite:** Grenzen nur unten: Skitouren 15/30/50, Wintersport 10/20/40, Alarm ab Orange; die übrigen
   Vorlagen haben keine Grenze, Alarm nie.
4. **Nacht-Tiefst, Wert fehlt:** Das Briefing rechnet `night_temp_min_c(night_weather, segments, tz)`
   (`day_window.py`, Ankunft bis 06:00 Folgetag). `SegmentWeatherSummary` hat kein Feld dafür, der Schnappschuss
   speichert die Nachtreihe nicht. `_serialize_summary` schreibt neue Summary-Felder von selbst mit; alte
   Schnappschüsse ergeben `None`, also keinen Alarm. Gespeichert wird in `trip_report_scheduler.py:2021-2022`, die
   Nachtreihe liegt dort seit Zeile 1935 vor. Frischer Abruf: `segment_weather.fetch_night_weather`.
5. **Nacht-Tiefst, Seiten:** Skitouren hat Grenzen unten (-25/-18/-12) UND oben (0/2/5), Alarm ab Orange. Wandern
   und die erste Vorlage in `ampel_templates.py` unten -8/-3/0, Allgemein -10/-5/0, Alarm ab Orange. Wintersport,
   Radtour, Wassersport: Alarm nie. Die Seite „beide“ liest in `_werte` die Stundenreihe des Abschnitts; für die
   Nacht muss sie den einen Nachtwert nehmen.
6. **Orte:** `temperature_night` hat im Orts-Vergleich keinen Katalogeintrag, der Alarm gilt nur für Trips.
   Schneehöhe gibt es dort; `_aktive_alarm_katalog_ids` nimmt Felder ohne `AlertMetric` auf.
7. `_fetch_fresh_weather` lässt Abschnitte weg, deren Ende vorbei ist: Nach der Ankunft gibt es kein Ziel-Segment mehr.
8. `alert/hours.py` kennt den Spaltenalias `temp_night`.
9. `temp_min_c` alarmiert schon („temperature“, unten); die Nacht braucht ein eigenes Feld im Melde-Gedächtnis.
10. `staging_weather_anchor.ERLAUBTE_FELDER` leitet sich aus `_ALERT_METRIC_TO_SUMMARY_FIELD` ab und kennt beide
    Felder nicht. `.claude/hooks/deviation_alert_mail_validator.py` und `_deviation_schwelle.py` ebenso wenig.

## Vorschlag (ungeprüft, in der Spec festzulegen)

- Feld `snow_depth_cm`, Seite „unten“; `enrich_snow` im Alarmabruf nur, wenn `alarmfaehige_felder` die Schneehöhe prüft.
- Neues Summary-Feld `temp_night_min_c` am letzten Abschnitt, gesetzt beim Briefing-Schnappschuss und beim frischen
  Alarmabruf, gerechnet nur über `night_temp_min_c`; Nachtabruf nur, wenn die Größe geprüft wird.
- Puffer: Temperatur 1,0 °C und Neuschnee 1,0 cm sind Bestand; Schneehöhe noch zu wählen. Sprung: Temperatur-Min
  nutzt die Spalte „standard“ der `_PRESET_TABLE`; für Schneehöhe gibt es dort keinen `AlertMetric`.
- Alternative: Nachtreihe statt eines Einzelwerts im Schnappschuss speichern; größere Datei, kein Vorteil erkennbar.

## Nicht geprüft

- Wie `src/output/renderers/alert/` ein neues Feld auf Name, Einheit und SMS-Kürzel abbildet (`temperature_night` hat
  `sms_code=""` und keine `summary_fields`).
- Ob der rollierende Alarm-Anker nach einem Alarm beide Werte behält.
