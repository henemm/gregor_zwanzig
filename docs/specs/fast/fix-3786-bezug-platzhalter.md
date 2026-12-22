# Mini-Spec: fix-3786-bezug-platzhalter

Issue #3786 (Nebenbefund aus #3766, F001 LOW). Der Briefing-Mail-Validator
(`.claude/hooks/briefing_mail_validator.py`, `_bezug_aus_pille`) holt die Katalogvorlagen
`geteilt.bezug.ueber_hoechste` / `geteilt.bezug.unter_hoechste` per `t(key, lang)` ohne Parameter.
Der i18n-Katalog meldet deshalb bei jedem Lauf je Schlüssel eine Warnzeile
„i18n placeholder: … {rel}“ / „… {abs}“. Das Prüfergebnis ist korrekt, nur das Protokoll ist verrauscht.

## Was ändert sich
- `_bezug_aus_pille` ruft `t(f"geteilt.bezug.{key}", lang, rel="{rel}", abs="{abs}")` auf
  (Muster wie #3766): Die Vorlage kommt mit unveränderten Platzhaltern zurück, aber ohne
  Fehlplatzhalter-Meldung.
- Neuer Test `tests/tdd/test_3786_bezug_platzhalter.py`: leert vorher die Dedupe-Menge des
  Katalogs (sonst unterdrückt eine frühere Meldung die neue), ruft `_bezug_aus_pille` /
  `pruefe_bezug_pille` für DE und EN auf und prüft per `caplog`, dass keine Warnung
  „i18n placeholder“ entsteht.

## Was darf sich nicht ändern
- Erkennung der Pille: „+250 m über höchster Stelle (2650 m)“ (DE) und
  „+250 m above highest point (2650 m)“ (EN), Vorzeichen `+`, `-` und U+2212, liefert
  weiterhin `(250, 2650)` bzw. `(-250, 2650)`; andere Texte liefern `None`.
- `pruefe_bezug_pille` meldet weiterhin eine Abweichung, wenn der Bezug nicht zu den
  Etappen-Maximalhöhen passt (±1 m).
- Keine Nutzertexte, kein Katalog, kein Produktionscode unter `src/` geändert.

## Acceptance Criteria
**AC-1:** Given eine Briefing-Mail-Pille „+250 m über höchster Stelle (2650 m)“ (DE) bzw. „+250 m above highest point (2650 m)“ (EN) und eine geleerte Dedupe-Menge des i18n-Katalogs, When der Validator die Pille liest, Then erscheint im Protokoll keine Warnzeile „i18n placeholder“ für `geteilt.bezug.ueber_hoechste` oder `geteilt.bezug.unter_hoechste`.
**AC-2:** Given dieselben Pillen in DE und EN mit Vorzeichen `+`, ASCII `-` und U+2212, When der Validator sie liest, Then liefert er unverändert relativ/absolut (z. B. 250/2650 bzw. −250/2650), und eine fremde Pille ergibt kein Ergebnis.
**AC-3:** Given ein Bezug, der zu keiner Etappen-Maximalhöhe passt, When `pruefe_bezug_pille` läuft, Then meldet er wie bisher eine SOLL-Abweichung; passt er (±1 m), meldet er nichts.

## Manuelle Test-Schritte
1. Die neue Testdatei gezielt mit pytest laufen lassen: grün; vor dem Fix rot (Warnung im `caplog`).
2. Gezielte Mutation: Parameter `rel=`/`abs=` wieder entfernen → AC-1-Test wird rot.

## Inline-Test (wird während Implementierung geschrieben)
- [ ] Test keine Platzhalter-Warnung (DE/EN, Dedupe geleert)
- [ ] Test Erkennung unverändert (Vorzeichen-Varianten, fremde Pille)
- [ ] Test Bezugsprüfung passt / passt nicht
