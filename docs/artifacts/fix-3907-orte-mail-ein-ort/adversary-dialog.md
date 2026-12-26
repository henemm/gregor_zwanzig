# Adversary Dialog — fix-3907-orte-mail-ein-ort
Spec: docs/specs/fast/fix-3907-orte-mail-ein-ort.md
Datum: 2026-12-26 00:16

## Checkliste
- [x] **AC-1:** Given eine Orte-Mail mit genau einem Ort, When die Übersicht gerendert wird, Then trägt die Übersichtstabelle kein `min-width` und der Abschnittskopf zeigt keinen Hinweis „← scrollen“ (DE) bzw. dessen EN-Pendant. — Beleg: test_ac1_ein_ort_ohne_mindestbreite_und_ohne_scrollhinweis
- [x] **AC-2:** Given eine Orte-Mail mit n ≥ 2 Orten (geprüft für 2, 3 und 4), When die Übersicht gerendert wird, Then trägt die Übersichtstabelle `min-width:(140+130·n)px` und der Hinweis „← scrollen“ steht weiterhin im Abschnittskopf. — Beleg: test_ac2_mehrere_orte_mindestbreite_nach_ortszahl
- [x] **AC-3:** Given eine Orte-Mail mit einem bzw. drei Orten, When die gerenderte Mail in 393 px Breite (mobil) als Bild aufgenommen wird, Then ist bei einem Ort die Wert-Spalte jeder Metrik ohne seitliches Schieben vollständig sichtbar und bei drei Orten die Spalte des ersten Orts vollständig sichtbar. — Beleg: test_ac3_erste_wertspalte_im_handybild_sichtbar
- [x] **AC-4:** (nachgelagert) Given Staging nach Deploy, When je eine echte Orte-Mail mit einem und mit drei Orten ins Stalwart-Testpostfach zugestellt und in 393 pt gerendert wird, Then gelten AC-1 bis AC-3 für die zugestellte Mail und `email_spec_validator.py` endet mit Exit 0. — Beleg: AC-4 (Vorprüfung)

## Dialog

### Runde 1
**Adversary:** Beweis je AC gefordert. AC-1: Wo entfällt min-width bei 1 Ort, wo der Hinweis? AC-2: exakte Formel für 2/3/4 in DE+EN? AC-3: echte Sichtbarkeit am Handy, nicht nur Attribut? AC-4: verlangt ein Validator noch 760px oder den Hinweis? Wie zählt n Fehlerorte?
**Implementierer:** AC-1: `min_w` leer bei n<2 (Code reference: src/output/renderers/email/compare_html.py:1133), Hinweis "" bei <2 Orten (Code reference: src/output/renderers/email/compare_html.py:2135); test_ac1_ein_ort_ohne_mindestbreite_und_ohne_scrollhinweis[de|en] grün. AC-2: `140 + 130 * n` ab n>=2; test_ac2_mehrere_orte_mindestbreite_nach_ortszahl[2,3,4 × de|en] grün mit exaktem Wert. AC-3: test_ac3_erste_wertspalte_im_handybild_sichtbar[1|3] misst in Chromium mobil 393 px die rechte Kante der ersten Wert-Zelle jeder Zeile gegen die Viewport-Breite, grün. AC-4 (Vorprüfung): .claude/hooks/email_spec_validator.py und übrige Hooks ohne Treffer für min-width/760/scroll/data-gz; Lauf selbst erst nach Deploy auf Staging. n = len(locations) inkl. Fehlerorte, passend zu den Spalten (Code reference: src/output/renderers/email/compare_html.py:1132). Gezielter Lauf: 1297 passed (green-targeted.txt).

### Runde 2
**Adversary:** Mutations-Gegenprobe per String-Ersetzung mit Sicherungskopie: Formel 140+120·n, Schwelle n>=1, Schwelle n>=3, Hinweis immer an, Hinweis erst ab 3, data-gz entfernt, n ohne Fehlerorte.
**Implementierer:** Alle sieben Mutationen rot: 140+120·n → test_ac2[2-de]; n>=1 → test_ac1 + test_3277 ac9; n>=3 → test_ac2[2-*] + Golden 3277; Hinweis immer an → test_ac1 + test_ac9; Hinweis ab 3 → test_ac2[2-de]; data-gz entfernt → Goldens; n ohne Fehlerorte → Golden mit Fehlerort. Original nach jeder Mutation wiederhergestellt, git diff --stat leer. Kein Finding. Lücke LOW ohne Finding: Fehlerort-Zählung nur durch Golden abgesichert. Golden-Diffs: nur data-gz-Marker, min-width-Wert nach Spaltenzahl (660/530/400/keins) und 2× entfallener Hinweis bei 1 Ort; .eml dekodiert nur min-width 530 + data-gz. Trip-Briefing und andere Abschnitte im src-Diff unberührt.

Code reference: src/output/renderers/email/compare_html.py:1132
Code reference: src/output/renderers/email/compare_html.py:2135

## Herkunft der Vorbedingungen

Vorbedingungen stammen aus der Golden-Fixture `tests/helpers/vergleichs_mail_fixture.build_result` (erfundene Orte), keine Nutzerdaten.

## Verdict

VERDICT: VERIFIED

## Geprüfte Dateien

- sha256:4939c6d295f05af3b00902c67cca5383302407b6a3576e0d01782fd9ff0e9d9f  src/output/renderers/email/compare_html.py

## Prüfbasis

- base: f13653abeacb0ba593c9acb101f89b09842081e3
- blob:c61fc71f76c52cc99b78e52d8a1a98f7c2793c46  src/output/renderers/email/compare_html.py
- fp:9715ab0abfc8bb53c4de1ad833ae2a55d15fb3ca2f63651d750caee6958159c5  src/output/renderers/email/compare_html.py

## Geprüfte Dateien

- sha256:4939c6d295f05af3b00902c67cca5383302407b6a3576e0d01782fd9ff0e9d9f  src/output/renderers/email/compare_html.py

## Prüfbasis

- base: 02ae65e007e9bdeb82e168e197527b2546f73c6d
- blob:c61fc71f76c52cc99b78e52d8a1a98f7c2793c46  src/output/renderers/email/compare_html.py
- fp:9715ab0abfc8bb53c4de1ad833ae2a55d15fb3ca2f63651d750caee6958159c5  src/output/renderers/email/compare_html.py
