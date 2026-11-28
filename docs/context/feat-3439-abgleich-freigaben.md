# Kontext: feat-3439-abgleich-freigaben (Issue #3439, Epic #2913, vor Abnahme #3009)

## Request Summary
Der Elementlisten-Abgleich `--strict` (DE und EN, Prüfkonto geseedet) soll `abweichend + nicht_pruefbar = 0`
liefern und keinen Zusatztext ohne Besitzer zeigen. Übrig sind nur Abweichungen, die keinen Produktfehler zeigen:
Daten des Prüfkontos, bewusste Entscheidungen, geteilte Textknoten. Lösungswege laut Issue: Seed liefert
Mockup-Daten · Elementliste beschreibt Text als Muster · Abgleich erkennt geteilte Textknoten · Freigabe mit
Spec-Stelle (`elementliste_freigaben.json`). Besitzer-Einträge mit Verweis auf geschlossene Issues auflösen.

## Ausgangsmessung 28.11.2026 (Staging, Prüfkonto frisch geseedet, `--strict --abnahme`)
Bericht: Scratchpad `mess0/{de,en}/bericht.json` (nicht versioniert; Werte hier festgehalten).

| Sprache | gefunden | abweichend | nicht prüfbar | freigegeben | zusätzlich | ohne Besitzer |
|---|---|---|---|---|---|---|
| DE | 2884 | 80 | 0 | 34 | 58 | 28 |
| EN | 2876 | 60 | 28 | 34 | 62 | 29 |

Die beiden Nebenbefunde im Issue (Trip `zustellung/laedt` Kanäle 10×, Etappen `liste` „Tempo ändern“) treten
in dieser Messung nicht mehr auf (durch #3022/#3436 erledigt).

### Cluster (je Zustand normal/laedt/fehler/luecken, daher ×4)
1. **Geteilte Textknoten (Kopf, Vorlage):** Soll „Trips /“, „Orte /“, „▾ 1 Abweichung“ (Muster `▾ {zahl} Abweichung`),
   „▾ unverändert“ ⇒ live einzelne Knoten „Trips“ + „/“, „▾“ + „1 Abweichung“, „▾“ + „unverändert“ (letztere als
   `zusaetzlich`, Besitzer #2913/#3419). Lösung: Abgleich erkennt aufeinanderfolgende Textblöcke als ein Soll-Element.
   EN zusätzlich: „▾ 1 Abweichung“/„▾ unverändert“ sind EN-Lücke (Generator findet Katalogschlüssel wegen „▾ “-Präfix nicht).
2. **Trip-Status „fertig“ (kopf, rolle status):** Mockup klein „fertig“ (Katalog `listen.status.fertig`); live
   gemeinsames `StatusSchild` mit `trip.status.finished` = „Fertig“ (Trip und Orte gleich). Nur Groß-/Kleinschreibung.
   Live „Fertig“/„Finished“ erscheint als `zusaetzlich` (Besitzer #2913) in zustellung/etappen.
3. **Orte-Status „Entwurf“ + Knopf/Kebab „Aktivieren“:** Mockup zeigt Entwurf; Seed legt den Orts-Vergleich aktiv an
   ⇒ live „Aktiv“, „Läuft automatisch — …“, „Pausieren“ (zusätzlich, Besitzer #2913/#2797). Lösung: Seed legt den
   Vergleich als Entwurf an (Status-Herleitung `compareHubPersistenz.ts:100` `hubActivationBanner`). Danach neu messen
   (Entwurfs-Text `vergleich.aktivierung.entwurf_text` muss zum Mockup passen).
4. **aria-Beschriftungen Briefing-Zeiten / Stille Stunden** (Tech-Lead-Entscheidung 15.11., #2795): Soll
   „Uhrzeit Morgen“/„Uhrzeit Abend“/„von“/„bis“, live „Uhrzeit Morgen-Briefing“, „Stille Stunden von“ usw.
   DE abweichend, EN Briefing-Zeiten = EN-Lücke (Freigabe deckt EN-Lücke seit #3436). Lösung: Freigabe mit Spec-Stelle
   + Ausnahmen für die Live-Texte (statt Besitzer #2795).
5. **Prüfkonto-Adresse „bestätigt · henning@…“** (kanaele): live „bestätigt · gregor-test+pruefkonto@…“. Lösung:
   Muster `bestätigt · {adresse}` (Elementliste/Generator) bzw. Freigabe+Ausnahme mit Muster.
6. **Orte-Liste „Stadt · 60 m“, „Ems · 52 m“, „Teutoburger Wald · 235 m“** (Muster `{gruppe} · {hoehe} m`, ohne
   Besitzer): Seed setzt `elevation_m`, aber kein `group` (`scripts/staging_pruefkonto_mockupdaten.py:543`,
   `_ORTE` Z.125; Modell `internal/model/location.go:14` `group`). Live zeigt die Zweitzeile nur mit group
   (`CompareTabs.svelte:268 ortZweitzeile`). Lösung: Seed setzt group Stadt/Ems/Teutoburger Wald.
7. **EN-Lücken:** Kopf-Metazeile „23.–26. Februar 2026 · 4 Etappen · 31,5 km · ↑1.737 m“ (live EN „23–26 February 2026 ·
   4 stages · 31.5 km · ↑1,737 m“, zusätzlich), Vorlagenname „Mallorca Frühling“ (Eigenname → `daten/eigennamen.json`?),
   „eigene · aus GR221 gespeichert“ (Besitzer #3151, zu).
8. **Übersicht, Zusatztexte ohne Besitzer** (Versandprotokoll, datenabhängig): „Email · Telegram“, „✈“, „·“, „◆“,
   „Morgen“, „· von Hand“, „27.11.2026 17:56“, „email, telegram“, „telegram“, „email“; EN „Morning“, „· sent manually“,
   „Fri 27 Nov 2026 17:56“, „27 Nov 2026“; „Allgemein“/„General“ (Besitzer #2796, zu). Übersicht-Inhalt steht bewusst
   nicht in der Elementliste (Mockup-Notiz, #2969); vorhandene Ausnahmen verweisen auf `feat_2969_elementliste_uebersicht.md`.
   Lösung: Ausnahmen mit Muster + Spec.
9. **Weitere Zusatztexte mit Besitzer #2913** (wird mit der Abnahme geschlossen): „Gespeichert“/„Saved“
   (Speicheranzeige), „−“, „Aktiv“, „Fertig“. Lösung: Ausnahmen mit Spec, damit nichts auf ein bald geschlossenes Issue zeigt.

## Besitzer-Datei (`docs/context/einstellungen_neu/elementliste_besitzer.json`)
200 Besitzer-Einträge, 106 Ausnahmen. Verweise: #2913 86 (offen), #2795 40 (offen), #2796 37 (ZU), #3009 12 (offen),
#2797 10 (offen), #3438 4 (ZU), #3258 4 (ZU), #2913-e 2, #3419 2 (ZU), #3151 2 (ZU), #3436 1 (ZU).
In der Messung genutzt werden nur wenige (DE: #2913 56, #2795 40, #3009 10, #2797 2, #3419 1, #2796 1; EN ähnlich +#3151 2).
Alle übrigen Einträge decken nichts mehr ⇒ veraltet, entfernen (Zielbild: Besitzer-Datei leer oder nur offene Verweise
mit tatsächlichem Treffer; Ausnahmen/Freigaben mit Spec statt Besitzer).

## Related Files
- `frontend/e2e/elementliste_abgleich_logik.ts` (1758 Z.): `wendeFreigabenAn` Z.1133 (deckt `abweichend` und
  EN-Lücke), `exitCode` Z.139 (strict = abweichend+nicht_pruefbar), `herrenlos` Z.128, `sichtbareTextBloecke` Z.636,
  `bewerteFrei` Z.1657, `bewerteAbschnitt` Z.1669, `findeZusaetzliche` Z.1286, `leseAusnahmen` Z.1219, `leseBesitzer` Z.1353,
  `normalisiere`/`musterAlsRegExp` Z.199/209. Unit-Tests: `frontend/e2e/elementliste_abgleich_logik.test.ts` (node --test).
- `frontend/e2e/elementliste-abgleich.staging.spec.ts` (Browser-Seite), Starter `scripts/elementliste_abgleich.ts`.
- `scripts/elementliste_aus_mockup.ts` (Generator, Hash-Check `elementliste_aktuell.test.ts`), Daten
  `docs/context/einstellungen_neu/daten/{eigennamen.json,abgleich/*.json}`.
- `docs/context/einstellungen_neu/{elementliste.json,elementliste_freigaben.json,elementliste_besitzer.json}`.
- Seed `scripts/staging_pruefkonto_mockupdaten.py` (+ Tests unter `tests/`), Runbook `docs/runbooks/staging_pruefkonto_seed.md`.
- Specs: `feat_2913_abgleich_ganzseite.md` (Known Limitations: Abschluss verlangt --strict grün),
  `feat_2969_elementliste_uebersicht.md`, `feat_2795_s3b_teil1_zustellung.md`, `feat_3440_test_schicken_menue.md` (Freigabe-Muster `text:`).

## Messrezept
`/tmp/claude-1000/-home-hem-gregor-zwanzig/893768a7-fe97-4915-863c-52609a8f8fc0/scratchpad/mess.sh <ordner>` (Ausgangsbericht dort unter `mess0/`): Seed (`uv run python scripts/staging_pruefkonto_mockupdaten.py`), Staging-.env laden,
`GZ_AUTH_USER=$GZ_PRUEFKONTO_USER …`, `npm run elementliste:abgleich -- --strict --abnahme [--sprache en]` mit
`ELEMENTLISTE_BERICHT_DIR`. Im Worktree `frontend/node_modules` als Symlink auf den Haupt-Checkout (nicht committen).

## Risks
- Seed-Umstellung Orts-Vergleich auf Entwurf: kann neue Abweichungen im Zustellungs-Reiter erzeugen (Entwurfs-Banner);
  Prüfkonto sendet dann keine geplanten Briefings (nur Prüfzweck, unkritisch).
- Geteilte Textknoten: Erkennung darf keine echten Fehler maskieren (nur direkt aufeinanderfolgende Blöcke im selben
  Abschnitt, Gesamttext exakt gleich); verbrauchte Blöcke dürfen nicht zusätzlich gezählt werden.
- Elementliste ist generiert (Hash-Check): Muster nur über Generator-Daten ändern, nie von Hand in elementliste.json.
- Freigabe-Datei klein halten; jede Freigabe/Ausnahme mit Spec-Stelle (neue Spec feat_3439 dokumentiert die Entscheidungen).

## Analysis

**Type:** Feature (Prüfwerkzeug/Prüfdaten; keine Änderung am Produktverhalten).

### Affected Files (Change Type)
| Datei | Change | Zweck |
|---|---|---|
| `frontend/e2e/elementliste_abgleich_logik.ts` | MODIFY | Cluster 1: in `bewerteAbschnitt` (~Z.1681) direkt benachbarte Textblöcke (max. 3, selber Abschnitt) zusammenführen, wenn ihre Verkettung mit Leerzeichen genau ein Soll trifft und kein Einzelblock es trifft; verbrauchte Blöcke nicht in `findeZusaetzliche` (Z.1286) zählen. `sichtbareTextBloecke` bleibt unverändert (Vertrag „nie verklebt“). |
| Unit-Test (neu, z. B. `frontend/src/lib/__tests__/elementliste_geteilte_knoten_3439.test.ts`) | CREATE | Positiv- und Negativfälle (vertauscht, Lücke, fehlender Block, Einzelblock-Vorrang). |
| `scripts/elementliste_aus_mockup.ts` | MODIFY | EN-Lücke „▾ …“: `ohneAuswahlpfeil` (Z.485, bisher nur Abschnitt `vorlage-abweichung` Z.851) auch vor `ermittleEn` (~Z.532) in Kopf/Vorlage; ggf. Muster für Cluster 5/7. Danach `elementliste.json` neu generieren (Hash-Check). |
| `docs/context/einstellungen_neu/elementliste.json` | REGENERATE | nur über Generator. |
| `scripts/staging_pruefkonto_mockupdaten.py` + `tests/tdd/test_staging_pruefkonto_mockupdaten.py` | MODIFY | Cluster 6: `_ORTE` um `group` (Stadt/Ems/Teutoburger Wald) ergänzen, Anlage Z.544 schreibt `group` (RMW mit Merge). |
| `docs/context/einstellungen_neu/elementliste_freigaben.json` | MODIFY | Freigaben Cluster 2, 3, 4 (+EN-Lücken), je `spec: docs/specs/modules/feat_3439_abgleich_freigaben.md AC-n`. |
| `docs/context/einstellungen_neu/elementliste_besitzer.json` | MODIFY | Ausnahmen (mit Spec) für Zusatztexte Cluster 2, 3, 4, 7, 8, 9; Besitzer-Einträge ohne Treffer bzw. mit geschlossenem Verweis entfernen; #2913-Einträge in Ausnahmen überführen. |
| `docs/specs/modules/feat_3439_abgleich_freigaben.md` | CREATE | Spec mit nummerierten ACs (Spec-Stellen der Freigaben, Test verlangt `docs/specs/.+AC-\d+`). |

### Entscheidungen je Cluster (Tech Lead)
1. Geteilte Textknoten → **Abgleich-Logik** (Variante A). Freigabe für „▾“/„/“ würde diese Zeichen überall erlauben (Maskier-Risiko hoch); Elementliste umschreiben bricht Mockup-Treue.
2. Status „fertig“ (Mockup) vs. „Fertig“ (live, gemeinsames StatusSchild) → **Freigabe + Ausnahme**. Produkttext wird nicht für ein Prüfziel geändert.
3. Orts-Vergleich „Entwurf“/„Aktivieren“ → **Freigabe + Ausnahmen**, NICHT Seed: `deriveStatusFromPreset` (subscriptionHelpers.ts:97) liefert `draft` nur ohne Namen oder ohne Orte; ein Entwurf mit Orten ist im Datenmodell unmöglich (bestätigt feat_3443 Z.81, PO-Entscheidung 27.11. Variante B). Die im Request genannte Seed-Lösung entfällt.
4. aria Briefing-Zeiten/Stille Stunden → Freigabe + Ausnahmen (Tech-Lead-Entscheidung 15.11., #2795).
5. Prüfkonto-Adresse → Muster mit engem Präfix (`bestätigt · gregor-test+…`) bzw. Freigabe+Ausnahme; nicht `{adresse}` allein (`.+?` zu breit).
6. Orte-Zweitzeile → **Seed setzt `group`**.
7. EN-Lücken → Generator (▾-Präfix); Meta-Zeile/Vorlagenname per Freigabe mit Muster oder Eigennamen; „eigene · aus GR221 gespeichert“ per Ausnahme mit Spec (Besitzer #3151 zu).
8. Übersicht-Zusatztexte → Ausnahmen mit Muster + Spec (Übersicht bewusst nicht in der Elementliste, #2969). Zeitstempel als Muster, sonst bricht die Messung beim nächsten Versand.
9. Besitzer #2913 (schließt mit Abnahme) → Ausnahmen mit Spec, Besitzer-Einträge löschen.

### Scope / Risk
- Code ca. 150–200 LoC (Logik ~60, Generator ~20, Seed ~10) + ~150 LoC Tests; Daten-JSON ~+150/−150 Zeilen; Spec ~100 Zeilen.
- Risiko **mittel**: Hauptgefahr ist, dass Zusammenführung oder breite Muster echte Fehler verdecken. Gegenmaßnahmen: enge Regeln + Negativtests, Muster mit festem Präfix, jede Freigabe/Ausnahme mit Spec-AC.
- Seed-Änderung nur Prüfkonto (Staging), RMW mit Merge.

### Technical Approach / Reihenfolge
1. Spec feat_3439 mit ACs. 2. TDD rot: Logik (geteilte Knoten), Seed `group`, Datei-Invarianten (keine Besitzer auf geschlossene Issues, Freigaben mit AC). 3. Seed `group`. 4. Logik A. 5. Generator ▾-Fix + Neugenerierung. 6. Freigaben/Ausnahmen. 7. Neumessung DE+EN auf Staging (`--strict --abnahme`), Rest nachziehen. 8. Besitzer-Datei bereinigen (erst nach Messung, damit klar ist, was greift), zweite Neumessung.

### Dependencies
- Abgleich-Logik importiert von vielen Unit-/e2e-Tests (`elementliste_abgleich_*.test.ts`, `feat3154_karte_abgleich.test.ts`, `feat3419_*`, `elementliste-abgleich.staging.spec.ts`).
- Invarianten: `elementliste_abgleich_fixloop2.test.ts:145` (spec ~ AC), `elementliste_ganzseite_wetter_3438.test.ts:104/108` (keine verwaisten IDs), `elementliste_abgleich_bedienplan.test.ts:400`, `kebab_seiten_bindung.test.ts:349`, Python `tests/test_3007_besitzerliste.py`, `tests/test_2913_c2_besitzerliste.py`, `tests/tdd/test_besitzerliste_orte_laedt_ohne_sperrkopf.py` — beim Löschen von Besitzer-Einträgen prüfen, ob diese Tests bestimmte Einträge erwarten.
- Hash-Check `elementliste_aktuell.test.ts` nach Generator-Änderung.

### Open Questions
Keine Produktfrage offen: alle Cluster sind Prüfdaten oder bereits entschiedene Abweichungen (Belege oben). Der Status-Text „Fertig“ bleibt wie im Produkt.
