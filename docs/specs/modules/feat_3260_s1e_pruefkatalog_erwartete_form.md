---
entity_id: feat_3260_s1e_pruefkatalog_erwartete_form
type: feature
created: 2026-11-29
updated: 2026-11-29
status: approved
version: "1.0"
tags: [issue-3260, issue-3047, adr-0127, pruefkatalog, erwartete-form, schritt-1]
workflow: feat-3260-s1e-pruefkatalog-orte-matrix
---

# Schritt 1, Scheibe E1: Prüfkatalog kennt die „erwartete Form“ je Darstellungs-Fall

## Approval

- [x] Approved
- PO-Freigabe 2026-11-21, Issue #3260 (Auftrag „Alles, ohne Rückfrage“; E1–E5, T1–T9, Pflicht-Nachtrag P1–P3). Diese Scheiben-Spec setzt den Epic-Wächter-Punkt „Prüfkatalog aus #3047: Darstellungs-Fälle bekommen ein Feld ‚erwartete Form‘ statt ‚Zahl oder nicht Zahl‘“ um. Die zweite offene Wächter-Aufgabe (Orte-Renderer in der Modus-Matrix, Renderer-Gate) ist die Folge-Scheibe E2.

## Purpose

Die Prüfungen „Einstellung = Mail“ (#3047) unterscheiden bei einer Darstellungs-Einstellung (Roh oder Einfach) heute nur „Zahl“ oder „nicht Zahl“. Ob ein Wert als Wort, Symbol, Ampelpunkt oder Kompass erscheint, wird nicht geprüft; ein Renderer, der „mäßig“ statt eines Ampelpunkts zeigt, besteht. Nach dieser Scheibe gehört zu jedem Darstellungs-Fall eine erwartete Form (`zahl`, `wort`, `symbol`, `ampelpunkt`, `kompass`), und die paarweisen Darstellungs-Tests für Trip und Orte prüfen je Metrik genau diese Form. Das Soll steht von Hand in der freigegebenen Tabelle `SOLL` und wird nicht aus Produktlisten abgeleitet (Pflicht-Nachtrag T6).

## Source

- `tests/tdd/test_feat_3260_tabelle_form_je_stelle.py`: `SOLL` (:135), `form_von` (:83), Formkonstanten; die handgeschriebene Tabelle (Scheibe B).
- `tests/helpers/einstellung_gleich_mail_trip.py`: `zellform` (:98), `soll_stundenformen` (:322), `soll_ausblickformen` (:382), Produktimporte `OUTLOOK_FRIENDLY_CAPABLE`, `has_friendly_format` (:32, :44).
- `tests/helpers/einstellung_gleich_mail_orte.py`: `soll_vergleichsformen` (:388), liest `format_modes` aus dem Produkt-Katalog.
- `tests/tdd/test_einstellung_gleich_mail_trip.py` (`_pruefe_formen` :160, `test_paarweise_*`), `test_einstellung_gleich_mail_orte.py` (:161-174), `test_einstellung_gleich_mail_fallliste.py` (Schema-Wächter).
- Fallisten `tests/fixtures/einstellung_gleich_mail/fallliste_{trip,orte,validatoren,telegram,sms,premium_sms}.json` (136 Fälle mit `pruefung: "darstellung"`, davon Trip 63, Orte 26).
- Kontext und Analyse: `docs/context/feat-3260-s1e-pruefkatalog-orte-matrix.md`.

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `tests/helpers/einstellung_gleich_mail_trip.py` | MODIFY | `soll_stundenformen`, `soll_ausblickformen` aus der handgeschriebenen Tabelle; Produktimporte `OUTLOOK_FRIENDLY_CAPABLE`, `has_friendly_format`, `format_modes` entfallen; `LABEL_ZU_ID`/`_SELECTABLE` bleiben (Parser-Register, kein Form-Soll); neu: Auflösung (liste, format) → SOLL-Schlüssel und Fünf-Formen-Prüfung neben dem binären `zellform` |
| `tests/helpers/einstellung_gleich_mail_orte.py` | MODIFY | `soll_vergleichsformen` ohne `format_modes`, aus der Tabelle |
| `tests/tdd/test_einstellung_gleich_mail_trip.py` | MODIFY | `_pruefe_formen` prüft zusätzlich die Fünf Formen gegen `SOLL` (Stunden, Nacht, Ausblick) |
| `tests/tdd/test_einstellung_gleich_mail_orte.py` | MODIFY | dito für Vergleichstabelle, Ausblick, Stundenverlauf, soweit Darstellungs-Fälle existieren |
| `tests/tdd/test_einstellung_gleich_mail_fallliste.py` | MODIFY | Wächter: jeder Darstellungs-Fall der Teillisten trip und orte ist auflösbar oder ausdrücklich ausgewiesen |

Höchstens fünf Dateien. Keine JSON-Änderung an den Falllisten, kein Produktcode (`src/`), kein Hook.

### Estimated Changes

- Files: 5 (nur Tests und Test-Helfer).
- LoC: ca. +200/-40, innerhalb der Grenze von ±250.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `feat_3260_s1b_form_je_stelle` (Scheibe B) | Spec | `SOLL`-Tabelle und `form_von`, freigegebene Form je Stelle |
| `feat_3122_was_steht_wo` | Spec | Tabelle Teil A Nr. 4, fachliche Quelle des Soll |
| #3047 | Issue | Prüfkatalog „Einstellung = Mail“, Falllisten und Schema-Wächter |
| #3515 | Issue | Gewitter roh im HTML weicht ab (benannte Ausnahme) |
| ADR-0127 (Nr. 4/5) | ADR | Ratsche: keine neuen Produktimporte im Prüfcode; Soll von Hand |
| `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` | Test | Ratsche, darf nicht wachsen |
| Folge-Scheibe E2 | Scope | Orte-Fälle in Modus-Matrix und `renderer_mail_gate` (nicht hier) |

## Implementation Details

1. **Entscheidung „Feld = auflösbarer Tabellenschlüssel, vom Wächter erzwungen“.** Die Form ist eine Funktion von Fläche × Stelle × Ausgabe × Modus × Metrik. Das steht einmal von Hand in `SOLL`. Ein Formfeld in jedem der 138 Fälle wäre eine zweite Tabelle, die beim Pflegen auseinanderlaufen kann (Widerspruch zu P1/T6) und das LoC-Limit sprengt. Das „Feld“ ist deshalb der Schlüssel `(Fläche, Stelle, Ausgabe)`, den eine handgeschriebene Zuordnung `(liste, format)` → SOLL-Schlüssel liefert. Der Fallisten-Wächter erzwingt, dass diese Auflösung für jeden Darstellungs-Fall gelingt. Das ist eine bewusste Entscheidung des Tech Lead, keine Produktfrage.
2. **Zuordnung (liste, format) → SOLL-Schlüssel** (von Hand), z. B. Orte-Vergleichstabelle `html` → `("orte","email","html")`, `klartext` → `("orte","email","text")`, Orte-Stundenverlauf → `("orte","hourly",…)`, Ausblick → `("…","outlook",…)`, Trip-Stundentabelle → `("trip","email",…)`. Der Modus (Roh oder Einfach) wählt die erste oder zweite Form im Tupel; die Metrik wählt die Zeile.
3. **Ausdrücklich nicht tabellengebunden** sind Fälle, deren Form ein eigener Test belegt: SMS, Premium-SMS, Telegram-Resolver-Fälle (nicht die Telegram-Tabellen-Stellen) und Validator-Fälle. Sie tragen eine feste, handgeschriebene Ausweisung mit Verweis auf den prüfenden Test. Ein Fall mit `pruefung: "darstellung"`, der weder auflösbar noch ausgewiesen ist, macht den Wächter rot und nennt die Fall-ID.
4. **Soll ohne Produktimport:** `soll_stundenformen` und `soll_ausblickformen` (Trip) und `soll_vergleichsformen` (Orte) lesen nur `SOLL` und die handgeschriebenen Konstanten (`AMPEL_GROESSEN`, `AUSBLICK_FAEHIG`, `AUSBLICK_OHNE_EINFACH`). `LABEL_ZU_ID` und `_SELECTABLE` bleiben als Parser-Register (Beschriftung → Metrik-ID), sie legen kein Form-Soll fest.
5. **Prüfung:** Das binäre `zellform` bleibt für Bestandsprüfungen. Zusätzlich liefert `form_von(text, fragment)` die Ist-Form je Zelle; `_pruefe_formen` vergleicht sie je Metrik mit dem Soll aus `SOLL`. Zellen ohne Wert (Platzhalter) und gesperrte Stellen (`gesperrt`, `ohne Wert`) werden nach der Tabelle behandelt, nicht still übersprungen.
6. **Benannte Ausnahmen:** Bekannte echte Renderer-Abweichungen (Gewitter roh im HTML, #3515; offene Reste aus Scheibe B, F002) stehen im Prüfcode als benannte Ausnahme mit Issue-Nummer. Das Soll wird nicht aufgeweicht. Ein Zähltest lässt nur sinkende Ausnahmezahlen zu.
7. **Nutzerbezug:** Die Prüfung nimmt Modus und Auswahl aus der Konfiguration des jeweils geprüften Nutzers; jeder Lauf baut seine eigene Konfiguration und erwartet die eigene Form.

## Expected Behavior

- **Input:** Falllisten Trip und Orte, in-process erzeugte Mails mit dem echten Renderer, Konfiguration je Nutzer.
- **Output:** Tests grün, wenn jede Zelle die in `SOLL` verlangte Form zeigt; rot mit Fall-ID, Metrik, Ist-Form und Soll-Form sonst. Wächter rot mit Fall-ID bei nicht auflösbarem Darstellungs-Fall.
- **Side effects:** keine; es ändern sich nur Tests und Test-Helfer, kein Produktverhalten. Kein Prod-Deploy nötig (wie Scheibe A und D1).

## Acceptance Criteria

- **AC-1:** Given die Falllisten Trip und Orte mit allen Fällen der Prüfart `darstellung` / When der Fallisten-Wächter läuft / Then ist jeder dieser Fälle über (liste, format) auf einen Schlüssel der Tabelle `SOLL` auflösbar oder ausdrücklich als nicht tabellengebunden mit Verweis auf seinen eigenen Test ausgewiesen, und ein unbekannter Fall macht den Wächter rot mit seiner Fall-ID.
  - Test: Wächter auf den echten Falllisten grün; eine Kopie der Liste mit einem Darstellungs-Fall unbekannter Liste und Fall-ID `X-TEST` liefert rot mit dieser ID.
- **AC-2:** Given ein Trip- oder Orte-Darstellungs-Fall mit Modus Roh oder Einfach und einer ausgewählten Metrik / When der paarweise Darstellungs-Test die echte Mail erzeugt / Then prüft er je Metrik, dass die Zelle genau eine der fünf Formen zeigt, nämlich die in der handgeschriebenen Tabelle `SOLL` für Fläche, Stelle, Ausgabe und Modus verlangte (Trip Stunden, Nacht, Ausblick; Orte Vergleichstabelle, Ausblick, Stundenverlauf, soweit Darstellungs-Fälle existieren).
  - Test: `test_paarweise_*` Trip und Orte mit echtem Renderer; Wind Einfach HTML zeigt einen Ampelpunkt, Wind Roh eine Zahl, Windrichtung einen Kompass, Bewölkung ein Symbol.
- **AC-3:** Given die Test-Helfer `soll_stundenformen`, `soll_ausblickformen` und `soll_vergleichsformen` / When ihr Quelltext auf Importe aus dem Produkt geprüft wird / Then enthalten sie keinen Import von `OUTLOOK_FRIENDLY_CAPABLE`, `has_friendly_format` oder `format_modes`, und das Soll entsteht ausschließlich aus der handgeschriebenen Tabelle und Konstanten.
  - Test: Import-Prüfung der beiden Helfer-Dateien (Ausnahme `# doc-compliance-test`) plus Verhaltenstest: ändert man testweise eine Form in `SOLL`, folgt das Helfer-Soll dieser Änderung.
- **AC-4:** Given die Darstellungs-Tests mit echtem Renderer / When ich als Gegenprobe im Renderer ein Wort statt eines Ampelpunkts erzeuge oder in der Tabelle `SOLL` eine Form verfälsche / Then wird mindestens ein Darstellungs-Test rot und nennt Metrik, Ist-Form und Soll-Form; ohne Verfälschung sind alle grün.
  - Test: Mutation per String-Ersetzung mit externer Sicherungskopie (keine Git-Befehle) an der Renderer-Stelle des Ampelpunkts und an einer `SOLL`-Zeile; der Adversary weist den roten Test nach.
- **AC-5:** Given eine bekannte Renderer-Abweichung (Gewitter roh im HTML, #3515; Reste F002 aus Scheibe B) / When der Prüfcode sie toleriert / Then steht sie als benannte Ausnahme mit Issue-Nummer im Code, eine Ausnahme ohne Issue-Verweis macht den Test rot, und die Zahl der Ausnahmen darf nur sinken.
  - Test: Zähltest über die benannten Ausnahmen; eine zusätzliche Ausnahme ohne Verweis lässt ihn scheitern, mit Verweis auf eine zusätzliche Stelle scheitert die Obergrenze.
- **AC-6:** Given der Prüfcode nach dieser Scheibe / When die Produktimporte der Ratsche gezählt werden / Then wächst die Ausnahmeliste der Ratsche `test_ein_katalog_eine_verarbeitung_ratsche.py` nicht, und die Ratsche bleibt grün.
  - Test: Ratsche grün; Vergleich der Zählung vor und nach der Änderung zeigt keine Zunahme.
- **AC-7:** Given Nutzer A mit Darstellung Einfach und Nutzer B mit Darstellung Roh, je mit eigener Konfiguration und eigener Mail / When die Formprüfung für beide läuft / Then erwartet sie für A die Einfach-Form und für B die Roh-Form (z. B. Ampelpunkt gegen Zahl bei Wind), und die Mail von B besteht die Prüfung nicht gegen das Soll von A.
  - Test: zwei Nutzer mit eigenen `user_id`, zwei Mails, je Nutzer grün gegen das eigene Soll, Kreuzprüfung rot.

## Definition of Done

- Neue Tests rot vor, grün nach der Änderung (rot nachgewiesen: ein Darstellungs-Fall ohne Auflösung und eine falsche Form bestehen heute); alle Bestandstests der betroffenen Dateien grün; Ratsche grün.
- Adversary mit Mutations-Gegenprobe (AC-4) bestanden; benannte Ausnahmen mit Issue-Nummer geführt.
- Kein Hook, kein Gate, kein Produktcode geändert; keine Schritte mit menschlicher Sperre (override).

## Nicht in dieser Scheibe

- **E2:** Orte-Fälle in der Modus-Matrix (`test_issue_811_mode_matrix.py`, echter `render_compare_html`, Roh und Einfach) und Renderer-Gate (`renderer_mail_gate.py` verlangt bei `compare_html.py` einen Matrix-Nachweis mit `orte`).
- Verschiebung von `SOLL` und `form_von` nach `tests/helpers/` (ca. 480 Diff-LoC); bis dahin Import aus der Tabellen-Testdatei.
- Formfeld je Fall in den JSON-Falllisten (bewusst verworfen, siehe Implementation Details Nr. 1).
- Prüfung der Formen in SMS, Premium-SMS und Telegram-Resolver-Fällen; sie haben eigene Tests.

## Test Plan

### Automated Tests (TDD RED)

- [ ] Test 1: GIVEN die echten Falllisten WHEN Wächter THEN jeder Darstellungs-Fall auflösbar oder ausgewiesen; unbekannter Fall `X-TEST` THEN rot mit Fall-ID.
- [ ] Test 2: GIVEN Trip-Darstellungs-Fall (Stunden, Nacht, Ausblick) WHEN paarweiser Test THEN je Metrik Form gleich `SOLL`.
- [ ] Test 3: GIVEN Orte-Darstellungs-Fall (Vergleichstabelle, Ausblick, Stundenverlauf) WHEN paarweiser Test THEN je Metrik Form gleich `SOLL`.
- [ ] Test 4: GIVEN die Helfer WHEN Importprüfung THEN kein Produktimport von `OUTLOOK_FRIENDLY_CAPABLE`, `has_friendly_format`, `format_modes`.
- [ ] Test 5: GIVEN verfälschte `SOLL`-Zeile oder verfälschter Renderer (Wort statt Ampelpunkt) WHEN Darstellungs-Test THEN rot mit Metrik, Ist- und Soll-Form.
- [ ] Test 6: GIVEN benannte Ausnahmen WHEN Zähltest THEN Ausnahme ohne Issue-Nummer oder zusätzliche Ausnahme rot.
- [ ] Test 7: GIVEN zwei Nutzer (Einfach, Roh) WHEN Formprüfung THEN je eigenes Soll grün, Kreuzprüfung rot.
- [ ] Test 8: GIVEN die Ratsche WHEN Lauf THEN grün, Ausnahmeliste nicht gewachsen.

Alle Tests in den fünf genannten Dateien, echte Renderer, keine Mocks, deterministisch ohne Netz.

## Known Limitations

- `SOLL` und `form_von` liegen vorerst in einer Testdatei und werden von dort importiert (Verschiebung später).
- Die genaue Zuordnung (liste, format) → SOLL-Schlüssel deckt nur Stellen ab, für die `SOLL` eine Zeile hat; weitere Stellen brauchen zuerst eine freigegebene Tabellenzeile.
- Präzisere Formprüfung kann weitere echte Renderer-Abweichungen aufdecken; diese werden als benannte Ausnahme mit neuem Issue geführt, nicht als Aufweichung des Soll.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** ADR-0127 (Umsetzung, keine neue Entscheidung)
- **Rationale:** Das Soll bleibt von Hand geschrieben und unabhängig vom Produkt; es gibt eine Tabelle als einzige Quelle der erwarteten Form, kein Doppel-Feld je Fall. Keine Entscheidungsfläche ändert sich.

## Changelog

- 2026-11-29: Erstfassung (Workflow feat-3260-s1e-pruefkatalog-orte-matrix, Scheibe E1).
