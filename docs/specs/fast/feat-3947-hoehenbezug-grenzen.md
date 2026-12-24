---
entity_id: feat_3947_hoehenbezug_grenzen
type: feature
created: 2026-12-24
updated: 2026-12-24
status: implemented
supersedes: []
version: "1.0"
workflow: feat-3947-hoehenbezug-grenzen
---

# Mini-Spec: feat-3947-hoehenbezug-grenzen

Issue #3947 (Epic #2791, Rest von #2799). Setzt AC-21 der freigegebenen Gesamt-Spec
`docs/specs/modules/feat_2799_s7_ampel_weitere.md` um. Wortlaute stehen dort und im Issue fest.

## Was ändert sich

Im Reiter Wetter (Trip und Orte, derselbe Baustein) nennen die Zeilen Nullgradgrenze und
Schneefallgrenze, worauf sich ihre einstellbaren Grenzen beziehen:

| Stelle | Heute | Neu Trip | Neu Orte |
|---|---|---|---|
| Unter dem Namen (DE) | m · m über höchster Stelle | m rel. · m über höchster Stelle | m rel. · m über Ortshöhe |
| Unter dem Namen (EN) | m · m above highest point | m rel. · m above highest point | m rel. · m above location elevation |
| Grün-Angabe | grün: ab 300 m | grün: ab 300 m rel. | grün: ab 300 m rel. |
| Alarm-Satz | … unter 0 m fällt … | … unter 0 m rel. fällt … | … unter 0 m rel. fällt … |

## Scope

Betroffen: `frontend/src/lib/components/shared/wetter-tab/ampelModell.ts` (Einheit und Hinweis je
Kontext, als Tabelle statt Verzweigung), `MetrikZeile.svelte` und `WetterTabInhalt.svelte`
(Kontext durchreichen), `messages/{de,en}/wetter.json`. Rund 30 Zeilen, nur Oberfläche.

Alternative: Einheit „m rel.“ aus der Schnittstelle `/api/metrics` liefern. Verworfen: `threshold_unit`
ist dort vertraglich die Speichereinheit (#2946), und der Bezug hängt vom Kontext ab, den nur die
Oberfläche kennt. Kein ADR wird berührt.

## Acceptance Criteria
- **AC-1:** Given ein Trip mit Nullgrad- und Schneefallgrenze im Reiter Wetter / When der Nutzer die beiden Zeilen ansieht und „Grenzen ändern“ öffnet / Then steht unter dem Namen „m rel. · m über höchster Stelle“, auf Englisch „m rel. · m above highest point“
- **AC-2:** Given ein Orte-Abo mit denselben beiden Größen im Reiter Wetter / When der Nutzer die beiden Zeilen ansieht und „Grenzen ändern“ öffnet / Then steht unter dem Namen „m rel. · m über Ortshöhe“, auf Englisch „m rel. · m above location elevation“, und nirgends „höchster Stelle“
- **AC-3:** Given gesetzte Grenzen und „Alarm ab“ für eine der beiden Größen / When der Nutzer Grün-Angabe und Alarm-Satz der Zeile liest / Then tragen alle Grenzzahlen dort die Einheit „m rel.“, in Trip und Orte, DE und EN
- **AC-4:** Given alle übrigen Größen, etwa Sichtweite oder Schneehöhe / When der Reiter Wetter in Trip oder Orte geöffnet wird / Then sind Untertitel, Grün-Angabe und Alarm-Satz unverändert, Sichtweite steht weiter in „m“
- **AC-5:** Given eine falsche Reihenfolge der Grenzen, etwa rot unten größer als orange unten / When der Nutzer sie bei der Nullgradgrenze eingibt / Then erscheint dieselbe Fehlermeldung wie bisher, und negative Grenzen bleiben erlaubt

## Was darf sich nicht ändern
- Wetterwerte in allen Nachrichten bleiben in Metern über Meer (PO 21.12.2026).
- Grenzwerte, Färbung, Alarme, Speicherung und die bestehenden Felder von `/api/metrics`.
- Ein Baustein für Trip und Orte, keine zweite Komponente.

## Klarstellungen
- 2026-12-24 (Tech Lead, nach rotem Komplettlauf): Die Kennungen der beiden relativen Größen dürfen nicht als
  Liste im Frontend stehen (ADR-0127 Nr. 3, Ratsche „Ein Katalog, eine Verarbeitung“). `/api/metrics` liefert
  deshalb je Größe zusätzlich `threshold_relative` (bool), abgeleitet aus `AMPEL_RELATIV` in `src/app/ampel.py`.
  Alle bestehenden Felder, auch `threshold_unit`, bleiben unverändert. Die Oberfläche bildet daraus „rel.“ und den
  Orte-Hinweis; fehlt das Feld (ältere Antwort), gilt es als falsch. Ausnahmeliste und Höchststand der Ratsche
  steigen nicht. Sichtbare Texte und AC-1 bis AC-5 bleiben gleich.

## Manuelle Test-Schritte
Macht Claude per Playwright auf Staging, Trip und Orte, DE und EN, Desktop und Mobil:
1. Reiter Wetter öffnen, beide Zeilen lesen, „Grenzen ändern“ öffnen.
2. Falsche Reihenfolge eingeben, Fehlermeldung prüfen, ohne Speichern verlassen.

## Test Plan
- [ ] `node --test`: Untertitel, Grün-Angabe, Alarm-Satz je Kontext und Sprache; Server-Render von `MetrikZeile`; Verdrahtung des Kontexts in `WetterTabInhalt`; Gegenprobe übrige Größen
- [ ] Playwright Staging: Untertitel beider Zeilen in Trip und Orte, DE und EN

## Definition of Done
- [ ] AC-1 bis AC-5 durch grüne Tests belegt, die neuen Tests waren vorher rot
- [ ] Staging-Durchlauf Trip und Orte, DE und EN belegt, danach live und Selbsttest bestanden
- [ ] Glossar (`docs/reference/i18n_glossar.md`) stimmt mit den Texten überein
