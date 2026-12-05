# ADR-0107: „Orte“ statt „Ortsvergleich“ — ein Orts-Briefing gilt ab einem Ort, die Vergleichstabelle ab zwei, ohne Rangfolge

- **Status:** Akzeptiert — Nr. 2 (Name) abgelöst durch 0124 Nr. 10 (PO 2026-11-17, Issue #3122; siehe [ADR-0124](0124-was-steht-wo-eine-tabelle.md)): Der Bereich heißt einheitlich „Orte“, auch bei einem Ort. Nr. 1 und Nr. 3 bis 6 sind unberührt und gebaut (Validator ab einem Ort #3588, kein Ranking). Status „Akzeptiert“ seit 2026-12-05 (#3818).
- **Datum:** 2026-11-03
- **Bezug:** Epic #2791, Scheibe S6 #2798, Kontext `docs/context/einstellungen_neu.md` §2.1, §2.2 (Karte `ein_ort`); berührt `.claude/hooks/email_spec_validator.py` (`min_locations: int = 3`, Zeilen 1096 und 1129; Prüfung Zeile 980), das Compare-Mail-Template, `docs/reference/mail_validators.md` und CLAUDE.md §„Mail-Validatoren“ (≥3 Orte); **bestätigt** ADR-0097 (Code-Teilung Trip/Ortsvergleich) und ADR-0095 (Kanal-Parität)
- **Ergänzt durch:** [ADR-0124](0124-was-steht-wo-eine-tabelle.md) (Nr. 10: ein Name „Orte“, EN „Locations“; „Vergleich“, „Orts-Vergleich“ und „Orts-Briefing“ entfallen als Name in Oberfläche, Mail, Telegram und SMS; kein Text setzt mehrere Orte voraus; die E-Mail-Tabelle der Orte heißt „Übersicht“)

## Kontext

Der Ortsvergleich ist heute als Vergleich gebaut: Die Mail ist eine Vergleichstabelle, und der Mail-Validator verlangt mindestens drei Orte. Der PO will ausdrücklich **kein Ranking** und einen Bericht für **einen einzigen Ort** (Schritt 1, 2026-11-03). Wer nur wissen will, wie das Wetter auf seiner Hütte oder in seinem Heimatort wird, muss heute einen Vergleich mit Füllorten anlegen.

## Entscheidung

1. Das Produkt heißt in Oberfläche, Menü und Mails **„Orte“** (EN „Locations“). Ein Abo hat **1..n Orte**.
2. **Ein Ort** ergibt ein **Orts-Briefing**: dieselben Metriken, dieselbe Ampel, dieselben Kanäle wie beim Vergleich, aber ohne Vergleichstabelle. Ab **zwei Orten** kommt die Vergleichstabelle dazu.

   > **Nachtrag 2026-11-17 (Issue #3122):** Der Name „Orts-Briefing“ ist durch ADR-0124 Nr. 10 abgelöst. Auch ein einzelner Ort läuft unter „Orte“; kein Text setzt mehrere Orte voraus (nicht „alle Orte“, nicht „1 Orte“). Die E-Mail-Tabelle der Orte heißt „Übersicht“, nicht „Vergleichstabelle“. Der Inhalt von Nr. 2 (ein Ort genügt, gleiche Metriken, Ampel und Kanäle) bleibt.

   > **Nachtrag 2026-12-05 (Issue #3818):** Gebauter Stand zur Tabelle: Die Orte-Mail zeigt die Übersicht bei **jeder** Ortszahl gleich aufgebaut, auch bei einem Ort (dann eine Ortsspalte); es gibt keinen eigenen Ein-Ort-Zweig ohne Tabelle (`render_compare_html` in `src/output/renderers/email/compare_html.py`, Klartext je Ort in `src/output/renderers/comparison.py`). Nur der Titel richtet sich nach der Zahl („Gewählte Metriken“ bei einem Ort, „Alle Orte · gewählte Metriken“ ab zwei, #3122 B5 AC-36). Der Halbsatz „ohne Vergleichstabelle, ab zwei Orten kommt sie dazu“ ist damit überholt.

3. **Kein Ranking**, kein Score, keine Rangfolge der Orte (B7 bleibt entfallen).
4. Jeder Kanal beantwortet die Frage auch für einen Ort (ADR-0095): E-Mail, Telegram, SMS, Premium-SMS.
5. Der Mail-Validator des Pfads prüft die Ortszahl gegen die Ortszahl des Abos (≥1), nicht gegen eine feste Untergrenze von 3. Der Ein-Ort-Fall wird ein eigener, validierter Mail-Zustand.
6. Interne Bezeichner (`compare`, `vergleich`, `ComparePreset`, Route `/compare`) dürfen bleiben. Umbenannt wird, was Nutzer sehen.

## Verworfene Alternativen

- **„Ortsvergleich“ bleibt, ein Ort ist ein Sonderfall:** Der Name verspricht einen Vergleich, den es bei einem Ort nicht gibt.
- **Zwei Dinge („Orts-Briefing“ und „Ortsvergleich“) mit demselben Editor:** zwei Listen und zwei Einstiege für dasselbe Datenmodell, entgegen dem Ziel „so einfach wie möglich“.

## Konsequenzen

- **Positiv:** Der häufige Fall „ein Ort“ braucht keine Füllorte mehr. Ein Begriff, eine Liste.
- **Negativ / Preis:** Compare-Mail-Template, Telegram-/SMS-Renderer und Validator brauchen den Ein-Ort-Zweig. Texte, Glossar (bisher „Ortsvergleich = location comparison“) und CLAUDE.md müssen nachgezogen werden.
- **Folgepflichten:** Validator und Mail-Template werden nur zusammen geändert (Lehre #1381/#1404/#1420). CLAUDE.md §„Mail-Validatoren“ verliert die Angabe „≥3 Orte“. Alle Texte in DE und EN (ADR-0104).
