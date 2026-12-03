# Adversary Dialog — feat-3657-orte-hilfe-willkommen
Spec: docs/specs/modules/feat_3657_orte_hilfe_willkommen.md
Datum: 2026-12-03 19:27

## Checkliste
- [x] **Input:** Nutzer öffnet die Hilfeseite oder die Startseite mit Willkommen-Karte in DE oder EN.
- [x] **Output:** Briefing-Abschnitt der Hilfe und Willkommen-Text sprechen von „Orte-Abo“ bzw. „locations subscription“; „Ortsvergleich“/„comparison“ kommt dort nicht mehr vor.
- [x] **Side effects:** keine.
- [x] **AC-1:** Given die Hilfeseite in deutscher bzw. englischer Oberfläche / When der Abschnitt zum Briefing gerendert wird / Then nennt er „Orte-Abo“ bzw. „locations subscription“ (morgens und abends) und enthält weder „Ortsvergleich“ noch „comparison“.
- [x] **AC-2:** Given die Willkommen-Karte der Startseite in deutscher bzw. englischer Oberfläche / When sie gerendert wird / Then nennt der Text „Orte-Abos“ und „ein Orte-Abo“ bzw. „locations subscriptions“ und „a locations subscription“ und enthält keinen alten Namen („Ortsvergleich“, „comparison“).
- [x] **AC-3:** Given die Kataloge DE und EN / When die Schlüssel `hilfe.briefing.morgens`, `hilfe.briefing.abends` und `onboarding.willkommen.text` gelesen werden / Then entsprechen sie byte-genau dem Sollwortlaut dieser Spec und kein Text setzt mehrere Orte voraus (der Sollwortlaut nennt das Abo in der Einzahl „Orte-Abo“ / „locations subscription“ bzw. in der Mehrzahl nur „Orte-Abos“ als mehrere Abos, nie „deine Orte“ oder „alle Orte“; geprüft über den byte-genauen Literalvergleich).
- [x] **AC-4:** Given die Bestandsprüfstände (Deutsch-unverändert-Golden, DE-Fixtures, Glossar-Konformität) / When die Frontend-Tests laufen / Then sind alle grün, die drei Änderungen stehen bewusst in `GEAENDERT`, `hilfe.de.html` und `onboarding.de.html` sind neu erzeugt, die Glossar-Gegenprobe prüft `onboarding.checkliste.trip_oder_vergleich`, und der übrige deutsche Text bleibt byte-gleich.
- [x] **AC-5:** Given das Glossar `docs/reference/i18n_glossar.md` / When die Zeile „Ortsvergleich“ gelesen wird / Then nennt sie Hilfe- und Willkommen-Texte als umgestellt und führt sie nicht mehr als Rest.

## Dialog

### Runde 1
**Adversary:** Tests laufen lassen (Output: docs/artifacts/feat-3657-orte-hilfe-willkommen/adversary-test-output.txt): orte_hilfe_willkommen_3657, deutsch_unveraendert, glossar_konformitaet_de_en, hilfe_zweisprachig, onboarding_zweisprachig, alle weiteren Tests unter routes/hilfe und routes/_home: 160 tests, 160 pass, 0 fail. Der neue Test (ac1/ac2/ac3) wurde mitgelaufen.
- Confirmation AC-1: Code reference: frontend/src/lib/i18n/messages/de/hilfe.json:4 (morgens, "dein Orte-Abo"), :5 (abends, "Orte-Abos"); frontend/src/lib/i18n/messages/en/hilfe.json:4-5 ("locations subscription"). SSR-Render der echten Hilfeseite in ac1_hilfe_gerendert, ganze Seite ohne "ortsvergleich|location comparison". grep "vergleich|comparison" in beiden hilfe.json: keine Treffer. CONFIRMED.
- Confirmation AC-2: Code reference: frontend/src/lib/i18n/messages/de/home.json:105 und frontend/src/lib/i18n/messages/en/home.json:105. SSR-Render der EmptyKachel (ac2) gruen, kein /vergleich|comparison/. CONFIRMED.
- Confirmation AC-3: Katalogwerte byte-gleich zu festen Literalen (ac3), nur 3 Schluessel je Sprache im Diff der Kataloge (6 Zeilen), kein "deine Orte". CONFIRMED.
- Confirmation AC-4: Code reference: frontend/src/lib/i18n/__tests__/deutsch_unveraendert.test.ts:722-727 (GEAENDERT, 3 Eintraege, abends ueberschreibt Altwert); frontend/src/routes/hilfe/__tests__/fixtures/hilfe.de.html:1; frontend/src/routes/_home/__tests__/fixtures/onboarding.de.html:1 (je eine Zeile geaendert); frontend/src/lib/i18n/__tests__/glossar_konformitaet_de_en.test.ts:104 und :145-147 (Gegenprobe auf onboarding.checkliste.trip_oder_vergleich). Alle gruen. CONFIRMED.
- Confirmation AC-5: Code reference: docs/reference/i18n_glossar.md:28 (Zeile Ortsvergleich: "Hilfe (Briefing) und Willkommen-Text seit #3657 als Orte-Abo; Reste: uebrige Erklaertexte ..."); Test glossar_konformitaet_de_en.test.ts:149-158. CONFIRMED.
- Side effects: git diff --name-only = 9 Dateien (wie Spec), keine Komponenten, keine neuen/entfernten Schluessel; Restnamen aus #3734 (onboarding.checkliste.trip_oder_vergleich, neuer_vergleich) unveraendert. CONFIRMED.
**Implementierer:** (nicht beteiligt, Kontextisolation)

### Runde 2
**Adversary:** Mutations-Gegenprobe, 19 Verfaelschungen per String-Ersetzung mit externer Sicherung (Scratchpad bak/), nach jeder Mutation Rueckspielen und Gleichheitspruefung. Zielsuite = die 5 Testdateien. Ergebnis 19/19 gefangen, 0 ueberlebt:
- DE hilfe morgens -> Ortsvergleich / "deine Orte"; DE hilfe abends -> Ortsvergleichs: gefangen (deutsch_unveraendert, ac1/ac3, glossar)
- EN hilfe morgens -> comparison / "your locations"; EN hilfe abends -> comparison: gefangen (ac1, ac3, glossar AC-3, hilfe_zweisprachig)
- DE home -> Ortsvergleichen / einen Ortsvergleich / deine Orte: gefangen (deutsch_unveraendert, ac2, ac3)
- EN home -> comparisons / a comparison / your locations: gefangen (ac2, ac3)
- Fixture hilfe.de.html und onboarding.de.html verfaelscht: gefangen (Golden-Tests in hilfe_zweisprachig, onboarding_zweisprachig, deutsch_unveraendert AC-2)
- GEAENDERT-Eintraege morgens/willkommen/abends verfaelscht: gefangen (deutsch_unveraendert AC-5)
- Glossar-Zeile (Reste zurueck / "#3657" entfernt): gefangen (glossar AC-5-Test und #3639-Test)
Nach den Laeufen: git diff-Pruefsumme und git diff --stat identisch zu vorher (d14560f9...), 9 Dateien, kein checkout/stash/reset benutzt.
Zweite Pflichtfrage (pruefen Tests, was sie behaupten): neue Tests nutzen feste Literale (nicht aus Katalog), echten SSR-Render ohne Mock; Gegenprobe-Test im Glossar-Test prueft jetzt einen Schluessel, der den Altnamen wirklich traegt. Kein Test nur wegen eines Fehlers gruen.
Randbeobachtung (kein Finding): Der Spec-Satz "Mehrzahl-Falle" ist nur ueber Regex im ac3 abgedeckt; EN "your locations subscriptions" waere nicht als Mehrzahl-Fehler erkannt, ist aber per Literalvergleich ausgeschlossen.
**Implementierer:** (nicht beteiligt)

### Code-Referenzen (Zeilenform für den Stempel, Inhalt wie Runde 1)

Code reference: frontend/src/lib/i18n/messages/de/hilfe.json:4
Code reference: frontend/src/lib/i18n/messages/en/hilfe.json:4
Code reference: frontend/src/lib/i18n/messages/de/home.json:105
Code reference: frontend/src/lib/i18n/messages/en/home.json:105
Code reference: frontend/src/lib/i18n/__tests__/deutsch_unveraendert.test.ts:722
Code reference: frontend/src/lib/i18n/__tests__/glossar_konformitaet_de_en.test.ts:104
Code reference: frontend/src/routes/hilfe/__tests__/fixtures/hilfe.de.html:1
Code reference: frontend/src/routes/_home/__tests__/fixtures/onboarding.de.html:1
Code reference: docs/reference/i18n_glossar.md:28

## Herkunft der Vorbedingungen
- Sollwortlaute: feste Literale aus der Spec (Implementation Details), nicht aus dem Katalog abgeleitet.
- Testzustand: echter Lauf im Worktree auf dem uncommitteten Stand (Basis 51a096e44, RED ae9061724); Output in adversary-test-output.txt.
- Mutationsbasis: Sicherungskopien der 9 geaenderten Dateien im Scratchpad vor der ersten Mutation.

## Verdict
Findings: keine.
Mutationsbilanz: 19/19 gefangen.
VERDICT: VERIFIED

## Geprüfte Dateien

- sha256:be6850f16a56c96c4087006da45d55215e4383bd6b17ca9641a6904bf82bec6d  docs/reference/i18n_glossar.md
- sha256:65a9eab0048d40b77e824aa85773ffb5063824b022c307abfb4576f14a90c5ad  frontend/src/lib/i18n/__tests__/deutsch_unveraendert.test.ts
- sha256:599e6bd142371f76adde2338468b4024e8745033a76aa13cc597dd354af935a4  frontend/src/lib/i18n/__tests__/glossar_konformitaet_de_en.test.ts
- sha256:14a7892500aa576ed2af0ce39488a5071d0c24a643b46278ede3e61a91b70a42  frontend/src/lib/i18n/messages/de/hilfe.json
- sha256:63e5c21f72c287e0f1e1744c87ec04e66a985e3bec08bad3c891d7ceab4c1e2e  frontend/src/lib/i18n/messages/de/home.json
- sha256:35567b9a35476678c3aa315b7517c0f667facfb828bd255ca77fca53c1cd528a  frontend/src/lib/i18n/messages/en/hilfe.json
- sha256:043d2109efe19332f0f76bac71502686464dd157cc642944118a427daed15cac  frontend/src/lib/i18n/messages/en/home.json
- sha256:5032aa70b8263ca9dc463535adecad36726c539ac7a02cb6af8a1b0fa9933b69  frontend/src/routes/_home/__tests__/fixtures/onboarding.de.html
- sha256:063f3127ca5515d35b05703f6a9b56ee0cddae3c336deece658ec4f6cb5b4403  frontend/src/routes/hilfe/__tests__/fixtures/hilfe.de.html

## Prüfbasis

- base: 51a096e440620c015ee6e9bda12d4221da119b67
- blob:0ba1ed0c13f0dfc6576c5d805bf250c55f7ce354  docs/reference/i18n_glossar.md
- blob:8b2ed473fc53851bdc9a7aefe642ff39a2cafa08  frontend/src/lib/i18n/__tests__/deutsch_unveraendert.test.ts
- blob:32a772724ef81c07eb5031f3b9609a8cca14f587  frontend/src/lib/i18n/__tests__/glossar_konformitaet_de_en.test.ts
- blob:81e55af31b77a2b7bbe8a8bf7661268c88366143  frontend/src/lib/i18n/messages/de/hilfe.json
- blob:5d28d391b480e4e4d2934c1440a1c19ce5ffe9f9  frontend/src/lib/i18n/messages/de/home.json
- blob:f7ae9fb1b8bfc877e5a91dcf1bb9b208f4385043  frontend/src/lib/i18n/messages/en/hilfe.json
- blob:120ec56bf338b241f6263cfbba95bd7eaa2a6c56  frontend/src/lib/i18n/messages/en/home.json
- blob:15df23cadf3ea054cd843d1f77d4efeaaf81fce2  frontend/src/routes/_home/__tests__/fixtures/onboarding.de.html
- blob:453459feec2dd1809799e0d963e2fe67e8b48921  frontend/src/routes/hilfe/__tests__/fixtures/hilfe.de.html
- fp:6ca96b4a9f9eab1ab871a360f39a264dfed6869f219571ac4debf02a721c3f2f  docs/reference/i18n_glossar.md
- fp:836dd1dec1f4eaf9a011468282397a57e32e077cb47fc48023613181897f9c24  frontend/src/lib/i18n/__tests__/deutsch_unveraendert.test.ts
- fp:65d1a9ae9460dd96289de47468f79dad2ebe44e410172e93d7b46ae434150da6  frontend/src/lib/i18n/__tests__/glossar_konformitaet_de_en.test.ts
- fp:9cf9fed23efac8405737570999457c001a0151ffa8d216131604c3e986370b63  frontend/src/lib/i18n/messages/de/hilfe.json
- fp:e16a319293dbfee20253845a5c1c385e7b9e12b0b20294576aa17b2d88762d46  frontend/src/lib/i18n/messages/de/home.json
- fp:08b738abafc48cbc6686db6c898b23f1eb43ddb01da43c0a02ee7dd5793987f3  frontend/src/lib/i18n/messages/en/hilfe.json
- fp:2e810c4d450ecfe0aac01d18afdb44088a48e4f1b7883cc70b6a97c1eca87b2c  frontend/src/lib/i18n/messages/en/home.json
- fp:c55f0cdf2ba1582938f907e2486bd543d91cf5307f1c433c4b62bfeffcb27962  frontend/src/routes/_home/__tests__/fixtures/onboarding.de.html
- fp:940cd51af88e215b17899fa9878c9c7710e284517e7c3b2f78a515b5038bc4b9  frontend/src/routes/hilfe/__tests__/fixtures/hilfe.de.html
