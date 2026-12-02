# Kontext: s6c-orte-anlegen-namen (#3639, Kind von #2798 S6, Epic #2791)

## Request Summary
ADR-0124 Nr. 10 / Glossar `docs/reference/i18n_glossar.md` Z. 11–28: Der Bereich heißt „Orte“ (EN „Locations“); „Vergleich“, „Orts-Vergleich“ entfallen als Name. Die Oberfläche (Anlegen, Menü, Listen; #2798 Umfang 1, AC-4 „Menüpunkt Locations“) trägt den alten Namen noch („bis zum Bau im Bestand“). Gefunden am Bild des Anlege-Assistenten (#3587).

## Related Files / Keys (Explore 01.12., main 829a2a8)
Alle Texte kommen aus Katalogen `frontend/src/lib/i18n/messages/{de,en}/*.json`, kein hartkodierter Text:
| Key | DE heute | EN heute | genutzt |
|---|---|---|---|
| `vergleich.anlegen.reiter` | Vergleich | Comparison | `shared/subscriptionTabs.ts:64` → Reiterleiste Anlegen (Desktop/Handy-Titel) |
| `vergleich.anlegen.sperre_orte` | erst Vergleich benennen | name the comparison first | `subscriptionTabs.ts:65` |
| `vergleich.neu.neuer_vergleich` | Neuer Vergleich | New comparison | `anlege-rahmen/AnlegeRahmen.svelte:58`, `CompareNewEditor.svelte:478/490` |
| `listen.vergleiche.titel` | Orts-Vergleiche | Location comparisons | Brotkrumen Anlegen + Hub-Kopf, H1 Liste `routes/compare/+page.svelte:223/292`, `CompareNewEditor.svelte:588` |
| `vergleich.neu.name` | Name des Vergleichs | Comparison name | `CompareNewEditor.svelte:533/603` |
| `vergleich.orte.zum_vergleich` | ＋ Zum Vergleich hinzufügen | ＋ Add to comparison | `compare/steps/Step2Orte.svelte:313` |
| `vergleich.orte.im_vergleich` | Im Vergleich · {anzahl} | In comparison · {anzahl} | `Step2Orte.svelte:321/406` |
| `nav.hauptmenue.vergleich` | Orts-Vergleich | Location comparison | Hauptmenü |
| `nav.unten.vergleich` | Vergleich | Comparison | Handy-Leiste unten |
| `onboarding.willkommen.neuer_vergleich` | + Neuer Vergleich | + New comparison | Startseite (Willkommen) |

## Tests/Goldens, die die Texte festschreiben
Goldens `tests/golden/f10_vergleich_flaechen/{anlegen_vergleich,anlegen_orte,anlegen_toast,anlegen_weiter,orte_schritt}.de.html`, `tests/golden/f9_trip_flaechen/funktionen.de.txt:28` (Golden-Freigabe fachlich nötig, #1996). Frontend: `shared/anlege-rahmen/__tests__/anlege_rahmen.test.ts`, `hub-kopf/__tests__/hub_kopf_baustein.test.ts:69/305`, `lib/i18n/__tests__/deutsch_unveraendert.test.ts`, `glossar_konformitaet_de_en.test.ts` (Paar ortsvergleich→location comparison), Katalog-Anker `compare/__tests__/f10KatalogAnker.ts`, `trip-detail/__tests__/f9KatalogAnker.ts`. E2E (Staging): `anlege-rahmen-paritaet.spec.ts`, `compare-editor-fidelity-s8d.spec.ts:80`, `compare-flow-navigation.spec.ts:76/103`, `helpers.ts:1173/1176`, `hub-anlegen-ablauf.spec.ts:75`, `design-system-trip-vergleich.spec.ts:99`, `bug-320-sidebar-archiv.spec.ts:43`. Elementliste: keine Treffer.

## Risks
Geteilter Schlüssel `listen.vergleiche.titel` ändert Liste, Hub-Brotkrumen und Anlegen zugleich – gewollt (ein Name). Interne Bezeichner (`vergleich.*`-Schlüssel, Route `/compare`) bleiben (ADR-0107 Nr. 6). Hilfe-/Erklärtexte mit „Ortsvergleich“ (z. B. `hilfe.*`) außerhalb dieses Umfangs; als Rest im Issue vermerken.

## Analysis
Type: Feature (Text/i18n, Frontend). Ansatz: nur Katalogwerte DE/EN ändern + Glossar-Zeile „Ortsvergleich … bis zum Bau im Bestand“ auf „umgestellt“ ziehen + Bestands-Tests/Goldens/E2E-Texte nachziehen. Neue Wortlaute nach Glossar („Orte“, „Orte-Abo“). Kein Produktivcode außer Katalogen. Risiko niedrig.
