# Adversary Dialog — fix-3815-orte-wetterdialog
Spec: docs/specs/fast/fix-3815-orte-wetterdialog.md
Datum: 2026-12-05

## Checkliste
- [x] AC-1 PROVEN (frontend/src/routes/locations/+page.svelte:148-152; Test orte_wetterdialog_entfernt_3815.test.ts:60-72, DE+EN)
- [x] AC-2 PROVEN (frontend/src/lib/components/LocationForm.svelte:71 `...location`; internal/handler/location.go:152 Update, Test location_update_display_config_3815_test.go:25, zwei Nutzer)
- [x] AC-3 PROVEN (orte_wetterdialog_entfernt_3815.test.ts:121-150; grep ohne Verwender; Katalog-/Waisen-/Bausteine-Waechter 186/186 gruen)

## Dialog

### Runde 1
**Adversary:** Alle neuen Tests gruen (6 Frontend, 1 Go). Mutationen: (M1) `...location` aus LocationForm entfernt -> Test rot; (M2) Wetter-Knopf in +page.svelte wieder eingebaut -> DE+EN rot; (M3) `loc.DisplayConfig = nil` in UpdateLocationHandler -> Go-Test rot. Alle per String-Ersetzung, Sicherung im Scratchpad, cmp identisch zurueck.
**Implementierer:** n/a

### Runde 2
**Adversary:** Verwender der geloeschten Dateien/Schluessel: keine ausser Kommentar frontend/src/lib/types.ts:177 (LOW, historischer Verweis, Spec nennt types.ts-Anpassung). Goldens (tests/golden/f3_home_listen/orte_liste.{de,en}.html) nur um den Wetter-Button reduziert. BESTAND_OBERGRENZE 152->151 passt zum Entfernen genau einer BESTAND-Zeile (bausteine_waechter_regeln.ts:536/704). Go-PUT ersetzt komplett (location.go:152): Client ohne display_config verliert sie - Bestandsverhalten, ausserhalb Scope.
**Implementierer:** n/a

## Herkunft der Vorbedingungen
Tests laufen gegen echte Komponenten-Instanz (umgebungFuer) und echten Go-Handler/Store auf Platte; keine Mocks der Zusicherung.

## Verdict
VERDICT: VERIFIED (mit LOW-Finding F001: historischer Kommentar frontend/src/lib/types.ts:177, bewusst belassen)

Code reference: docs/reference/api_contract.md:2521
Code reference: frontend/src/lib/__tests__/bausteine_waechter_regeln.ts:704
Code reference: frontend/src/lib/components/WeatherConfigDialog.svelte:1 (geloescht)
Code reference: frontend/src/lib/components/__tests__/dialogRahmenHook.mjs:1
Code reference: frontend/src/lib/components/__tests__/f12KatalogAnker.ts:45
Code reference: frontend/src/lib/components/__tests__/f12_reste_sprache.test.ts:1
Code reference: frontend/src/lib/components/mobile/MTabBar.svelte:1
Code reference: frontend/src/lib/components/shared/weather-metrics-tab/__tests__/f5KatalogAnker.ts:18
Code reference: frontend/src/lib/components/trip-detail/bug_499_skala_label.test.ts:18
Code reference: frontend/src/lib/components/trip-detail/issue_392_category_labels.test.ts:6
Code reference: frontend/src/lib/i18n/__tests__/deutsch_unveraendert.test.ts:69
Code reference: frontend/src/lib/i18n/messages/de/listen.json:1
Code reference: frontend/src/lib/i18n/messages/de/wertebereiche.json:1
Code reference: frontend/src/lib/i18n/messages/en/listen.json:1
Code reference: frontend/src/lib/i18n/messages/en/wertebereiche.json:1
Code reference: frontend/src/lib/utils/scoreToggleHelpers.ts:1 (geloescht)
Code reference: frontend/src/lib/utils/scoreToggleHelpers.test.ts:1 (geloescht)
Code reference: frontend/src/routes/locations/+page.svelte:148
Code reference: tests/golden/f3_home_listen/orte_liste.de.html:1
Code reference: tests/golden/f3_home_listen/orte_liste.en.html:1
Code reference: frontend/src/routes/locations/__tests__/orte_wetterdialog_entfernt_3815.test.ts:60
Code reference: internal/handler/location_update_display_config_3815_test.go:25
Code reference: frontend/src/lib/components/LocationForm.svelte:71
Code reference: internal/handler/location.go:152
Code reference: docs/specs/fast/fix-3815-orte-wetterdialog.md:1

## Geprüfte Dateien

- sha256:0cd03e6112eb4add3dd107120f981b9badc6fc6617562861550ab394d3109c15  docs/reference/api_contract.md
- sha256:6a7dc129eae3e8bdbdef88a5db61439ef29a3c748ebf813ae6228702d9249058  docs/specs/fast/fix-3815-orte-wetterdialog.md
- sha256:71ec7d6c22089c8e79c2fb6040652742ef0617caf13fd359722b9975350cac2e  frontend/src/lib/__tests__/bausteine_waechter_regeln.ts
- sha256:cc2a512d786893bc70b9831e30f55ef4f3ada7167ea7ae4d06b99f7cf5a7398c  frontend/src/lib/components/LocationForm.svelte
- sha256:fedbd1a097f324f8c89d0f77f74d5f491bb3bf0f2d5f091c7d1569811d5b5afc  frontend/src/lib/components/__tests__/dialogRahmenHook.mjs
- sha256:cc324527487aac407ec69ef91f8f7a9a9b06f76e65d028948f8f4125e33adcca  frontend/src/lib/components/__tests__/f12KatalogAnker.ts
- sha256:812d796ac51c105a5e15d93e5fe10d6ac854b84a0d7e1c498c03a81ba903885d  frontend/src/lib/components/__tests__/f12_reste_sprache.test.ts
- sha256:0758b26217c10df2576886b172356dc33168510384a4f1a5423c459c63da93d1  frontend/src/lib/components/mobile/MTabBar.svelte
- sha256:5c83bc3b1bdd2b4d285d4bd52f0c20db7d609835a45922990b4778c924c8e885  frontend/src/lib/components/shared/weather-metrics-tab/__tests__/f5KatalogAnker.ts
- sha256:924b75838817bccbebb8f6c416b63a02d0ac31edbe7e482a7c0be84fc318e97e  frontend/src/lib/components/trip-detail/bug_499_skala_label.test.ts
- sha256:743ddf95312bbebfbd52fc48f3fc351dfb81a39af392edd5c39dfafe3a2a7c43  frontend/src/lib/components/trip-detail/issue_392_category_labels.test.ts
- sha256:6b65e630f183e2acbee4ff1b1f8516886e1705788bbe38e07e34c1b1f7fa06a1  frontend/src/lib/i18n/__tests__/deutsch_unveraendert.test.ts
- sha256:9aeb465f56c12b590400605346467479da7b07bcdda560ab1bfa4b3c6fdd3be2  frontend/src/lib/i18n/messages/de/listen.json
- sha256:de8796645cb98e82c8c48168d1f2ad81dae60e8dec84d04523099a7f6afc90c3  frontend/src/lib/i18n/messages/de/wertebereiche.json
- sha256:dc4380f717b4fdd67090a891d15549f34ee06ce960c17864994086594253d896  frontend/src/lib/i18n/messages/en/listen.json
- sha256:66c97ca9186afc76e6dafd1d39df4c9355494980c6220504b78dec97fe475659  frontend/src/lib/i18n/messages/en/wertebereiche.json
- sha256:48b29d0ae505dd01bd75280ffc11bfcc705417df735c5a509b6bf460e61c82ac  frontend/src/routes/locations/+page.svelte
- sha256:4a6d1e153bf7e46dba51aa9a94333754150bb2f5de86f81f14e875dc5330b0e9  frontend/src/routes/locations/__tests__/orte_wetterdialog_entfernt_3815.test.ts
- sha256:a962609bd019ab19daaace8c7d8b125e9c9fd72fc36a2bd18888e448a89a698d  internal/handler/location.go
- sha256:9cfc10da09fb65e6ca4659b44da0914fee9b4a26f7f072f09cc6ecdf2a3aa151  internal/handler/location_update_display_config_3815_test.go
- sha256:160b8bf5a0b3cf93871a54284cca9cb10a89415fe6c3ee9d3fab02716bfa8c0f  tests/golden/f3_home_listen/orte_liste.de.html
- sha256:22f8e66782ffec5202a4fe9947d9b5f120d819fb692f8490075bd0a3f10bf765  tests/golden/f3_home_listen/orte_liste.en.html

## Prüfbasis

- base: 21b5bee7789fb0886617955f12cca352b98b3866
- blob:367da8341c563a6de145c3636430a32614dac720  docs/reference/api_contract.md
- blob:85957736d28d76d3c7dbdec4be089a1168de9c55  docs/specs/fast/fix-3815-orte-wetterdialog.md
- blob:456a4bd1725badfc54ec0e79c0e27f3567302efb  frontend/src/lib/__tests__/bausteine_waechter_regeln.ts
- blob:c2fd0b10dda566f7a6affd29d22693365782be39  frontend/src/lib/components/LocationForm.svelte
- blob:0b9212fa71b3e83d28a72321b3e54ae0ef0ef738  frontend/src/lib/components/__tests__/dialogRahmenHook.mjs
- blob:87dc674c357fd4ea6df80cafb77dba0ddfb34050  frontend/src/lib/components/__tests__/f12KatalogAnker.ts
- blob:5011bd7547e41d2e54b786388769d0e68e8d0a1e  frontend/src/lib/components/__tests__/f12_reste_sprache.test.ts
- blob:2cc6822eecc93f2187e8cf7b46b9a72f2a2efc1a  frontend/src/lib/components/mobile/MTabBar.svelte
- blob:71dcf972c95840356e815d912ea9b7207d31009a  frontend/src/lib/components/shared/weather-metrics-tab/__tests__/f5KatalogAnker.ts
- blob:995c9c236a26b82ebf44307904b5514dd677f2b0  frontend/src/lib/components/trip-detail/bug_499_skala_label.test.ts
- blob:b3ddaa02b16a647903351db6932f0f4f0f06d1b0  frontend/src/lib/components/trip-detail/issue_392_category_labels.test.ts
- blob:d7b5aa009ff54c83bdc1722c7495b83aee687ccc  frontend/src/lib/i18n/__tests__/deutsch_unveraendert.test.ts
- blob:7c158303c122444c175d5d7c8ff926631ed6d4ed  frontend/src/lib/i18n/messages/de/listen.json
- blob:fa2a82df94225f3d84e8e84c6dc3c1857d649c6d  frontend/src/lib/i18n/messages/de/wertebereiche.json
- blob:189d5ddc92e4400b3e3ae155ae3c9811a48f847f  frontend/src/lib/i18n/messages/en/listen.json
- blob:b4198d7f6f2418223f8cbe8ae56f79fa53dc2f00  frontend/src/lib/i18n/messages/en/wertebereiche.json
- blob:10f40bcdab6ef3312d0cc0a37f76d7861babe35b  frontend/src/routes/locations/+page.svelte
- blob:83a2cf6fcd1b4121174588f337fd368811c23d7c  frontend/src/routes/locations/__tests__/orte_wetterdialog_entfernt_3815.test.ts
- blob:cfda09b94081b6dff5b880948637ccd86d439803  internal/handler/location.go
- blob:9f56627dd518b96c8549780c0f9cb6aaacd687c7  internal/handler/location_update_display_config_3815_test.go
- blob:69f9e680116e5c2b43ec2464773346e1161b12b6  tests/golden/f3_home_listen/orte_liste.de.html
- blob:e2fa01b5bcb485185a36e8f8feebf5aace022f0a  tests/golden/f3_home_listen/orte_liste.en.html
- fp:e64d8e1045a83ee0e45aaba8804297e2c8bc24c68589d1c8da76c79fe925c69d  docs/reference/api_contract.md
- fp:2f0112f0a7f05ea1c3e69d421ba123630c8105a44f1cb7978f3d922154e41582  docs/specs/fast/fix-3815-orte-wetterdialog.md
- fp:4639e659c13eeeb71f85a6b7f3eff11c998d3a59fec8dd7fbed3d4b2513ef528  frontend/src/lib/__tests__/bausteine_waechter_regeln.ts
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  frontend/src/lib/components/LocationForm.svelte
- fp:e7216bb79fcf06dd840dec25e5fcfa58da106764c3c6450d5bb4c31ef7be0339  frontend/src/lib/components/__tests__/dialogRahmenHook.mjs
- fp:388bc922b0a5670a83292350198a1307a71d670f795b5acb591b8ad54192e0ea  frontend/src/lib/components/__tests__/f12KatalogAnker.ts
- fp:3ee4c8783166ee44d70424ab4d50a7e38636e995d6357d95580de1717bb64f2a  frontend/src/lib/components/__tests__/f12_reste_sprache.test.ts
- fp:d60f0236b2491b03ad578c9bc121bb3a6956b87ea93f7449f6cdad62e404266b  frontend/src/lib/components/mobile/MTabBar.svelte
- fp:cd455fa72b310fe26120d62b90af7071e78a6cb0d37519c93f9753892ebff4d2  frontend/src/lib/components/shared/weather-metrics-tab/__tests__/f5KatalogAnker.ts
- fp:ad4dc610dd4401c04c2b9219107dece96635e79bb1532b371593ec0729db505d  frontend/src/lib/components/trip-detail/bug_499_skala_label.test.ts
- fp:ae48cd1d510fd772c3f11e015468700682d759add94b6111b8efe2f03ec43f39  frontend/src/lib/components/trip-detail/issue_392_category_labels.test.ts
- fp:a5f42d14bfc9b4d52346df73048e8c10779109d1aa39392814f3931519c5d7ee  frontend/src/lib/i18n/__tests__/deutsch_unveraendert.test.ts
- fp:317c3e2cc2bed961b1ba801e6f96758ca2aad70e02ab5958bf0d7f23e61d4ac4  frontend/src/lib/i18n/messages/de/listen.json
- fp:461aba67228fe2a77877a1b2201de3f30b9da8779b5980721f25df9cec88705d  frontend/src/lib/i18n/messages/de/wertebereiche.json
- fp:7c743b275d8b66acf40f33b1388bde2aa4aaddb88c52961b4fccdcdb8cb6e874  frontend/src/lib/i18n/messages/en/listen.json
- fp:2c02037992df8466f64908c1a841cb66fc9c478b665e68235a402cfb3babd18b  frontend/src/lib/i18n/messages/en/wertebereiche.json
- fp:bd76b9feb9cc63d9ab25dec7eeb2ededd0e393c08aee056b474901eacf7e8459  frontend/src/routes/locations/+page.svelte
- fp:cf1203e2ac65c11cd2194f294d5a53957d80d4af94a6e3c81c4dfbed53d626ee  frontend/src/routes/locations/__tests__/orte_wetterdialog_entfernt_3815.test.ts
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  internal/handler/location.go
- fp:b639acb635c22188b07fd4d9ae6fa34d3359b09d466e2477b57b02d464476db4  internal/handler/location_update_display_config_3815_test.go
- fp:ee1b0c14f679dcbff12ec5d70882853d86ed0674050fbf68afb4e29c18bfbe42  tests/golden/f3_home_listen/orte_liste.de.html
- fp:dfaacf4b82a79fa43dbaa0923a3129376219a32d059183352261f17ade69d7be  tests/golden/f3_home_listen/orte_liste.en.html

## Geprüfte Dateien

- sha256:0cd03e6112eb4add3dd107120f981b9badc6fc6617562861550ab394d3109c15  docs/reference/api_contract.md
- sha256:6a7dc129eae3e8bdbdef88a5db61439ef29a3c748ebf813ae6228702d9249058  docs/specs/fast/fix-3815-orte-wetterdialog.md
- sha256:71ec7d6c22089c8e79c2fb6040652742ef0617caf13fd359722b9975350cac2e  frontend/src/lib/__tests__/bausteine_waechter_regeln.ts
- sha256:cc2a512d786893bc70b9831e30f55ef4f3ada7167ea7ae4d06b99f7cf5a7398c  frontend/src/lib/components/LocationForm.svelte
- sha256:fedbd1a097f324f8c89d0f77f74d5f491bb3bf0f2d5f091c7d1569811d5b5afc  frontend/src/lib/components/__tests__/dialogRahmenHook.mjs
- sha256:cc324527487aac407ec69ef91f8f7a9a9b06f76e65d028948f8f4125e33adcca  frontend/src/lib/components/__tests__/f12KatalogAnker.ts
- sha256:812d796ac51c105a5e15d93e5fe10d6ac854b84a0d7e1c498c03a81ba903885d  frontend/src/lib/components/__tests__/f12_reste_sprache.test.ts
- sha256:0758b26217c10df2576886b172356dc33168510384a4f1a5423c459c63da93d1  frontend/src/lib/components/mobile/MTabBar.svelte
- sha256:5c83bc3b1bdd2b4d285d4bd52f0c20db7d609835a45922990b4778c924c8e885  frontend/src/lib/components/shared/weather-metrics-tab/__tests__/f5KatalogAnker.ts
- sha256:924b75838817bccbebb8f6c416b63a02d0ac31edbe7e482a7c0be84fc318e97e  frontend/src/lib/components/trip-detail/bug_499_skala_label.test.ts
- sha256:743ddf95312bbebfbd52fc48f3fc351dfb81a39af392edd5c39dfafe3a2a7c43  frontend/src/lib/components/trip-detail/issue_392_category_labels.test.ts
- sha256:6b65e630f183e2acbee4ff1b1f8516886e1705788bbe38e07e34c1b1f7fa06a1  frontend/src/lib/i18n/__tests__/deutsch_unveraendert.test.ts
- sha256:9aeb465f56c12b590400605346467479da7b07bcdda560ab1bfa4b3c6fdd3be2  frontend/src/lib/i18n/messages/de/listen.json
- sha256:de8796645cb98e82c8c48168d1f2ad81dae60e8dec84d04523099a7f6afc90c3  frontend/src/lib/i18n/messages/de/wertebereiche.json
- sha256:dc4380f717b4fdd67090a891d15549f34ee06ce960c17864994086594253d896  frontend/src/lib/i18n/messages/en/listen.json
- sha256:66c97ca9186afc76e6dafd1d39df4c9355494980c6220504b78dec97fe475659  frontend/src/lib/i18n/messages/en/wertebereiche.json
- sha256:48b29d0ae505dd01bd75280ffc11bfcc705417df735c5a509b6bf460e61c82ac  frontend/src/routes/locations/+page.svelte
- sha256:4a6d1e153bf7e46dba51aa9a94333754150bb2f5de86f81f14e875dc5330b0e9  frontend/src/routes/locations/__tests__/orte_wetterdialog_entfernt_3815.test.ts
- sha256:a962609bd019ab19daaace8c7d8b125e9c9fd72fc36a2bd18888e448a89a698d  internal/handler/location.go
- sha256:9cfc10da09fb65e6ca4659b44da0914fee9b4a26f7f072f09cc6ecdf2a3aa151  internal/handler/location_update_display_config_3815_test.go
- sha256:160b8bf5a0b3cf93871a54284cca9cb10a89415fe6c3ee9d3fab02716bfa8c0f  tests/golden/f3_home_listen/orte_liste.de.html
- sha256:22f8e66782ffec5202a4fe9947d9b5f120d819fb692f8490075bd0a3f10bf765  tests/golden/f3_home_listen/orte_liste.en.html

## Prüfbasis

- base: 21b5bee7789fb0886617955f12cca352b98b3866
- blob:367da8341c563a6de145c3636430a32614dac720  docs/reference/api_contract.md
- blob:85957736d28d76d3c7dbdec4be089a1168de9c55  docs/specs/fast/fix-3815-orte-wetterdialog.md
- blob:456a4bd1725badfc54ec0e79c0e27f3567302efb  frontend/src/lib/__tests__/bausteine_waechter_regeln.ts
- blob:c2fd0b10dda566f7a6affd29d22693365782be39  frontend/src/lib/components/LocationForm.svelte
- blob:0b9212fa71b3e83d28a72321b3e54ae0ef0ef738  frontend/src/lib/components/__tests__/dialogRahmenHook.mjs
- blob:87dc674c357fd4ea6df80cafb77dba0ddfb34050  frontend/src/lib/components/__tests__/f12KatalogAnker.ts
- blob:5011bd7547e41d2e54b786388769d0e68e8d0a1e  frontend/src/lib/components/__tests__/f12_reste_sprache.test.ts
- blob:2cc6822eecc93f2187e8cf7b46b9a72f2a2efc1a  frontend/src/lib/components/mobile/MTabBar.svelte
- blob:71dcf972c95840356e815d912ea9b7207d31009a  frontend/src/lib/components/shared/weather-metrics-tab/__tests__/f5KatalogAnker.ts
- blob:995c9c236a26b82ebf44307904b5514dd677f2b0  frontend/src/lib/components/trip-detail/bug_499_skala_label.test.ts
- blob:b3ddaa02b16a647903351db6932f0f4f0f06d1b0  frontend/src/lib/components/trip-detail/issue_392_category_labels.test.ts
- blob:d7b5aa009ff54c83bdc1722c7495b83aee687ccc  frontend/src/lib/i18n/__tests__/deutsch_unveraendert.test.ts
- blob:7c158303c122444c175d5d7c8ff926631ed6d4ed  frontend/src/lib/i18n/messages/de/listen.json
- blob:fa2a82df94225f3d84e8e84c6dc3c1857d649c6d  frontend/src/lib/i18n/messages/de/wertebereiche.json
- blob:189d5ddc92e4400b3e3ae155ae3c9811a48f847f  frontend/src/lib/i18n/messages/en/listen.json
- blob:b4198d7f6f2418223f8cbe8ae56f79fa53dc2f00  frontend/src/lib/i18n/messages/en/wertebereiche.json
- blob:10f40bcdab6ef3312d0cc0a37f76d7861babe35b  frontend/src/routes/locations/+page.svelte
- blob:83a2cf6fcd1b4121174588f337fd368811c23d7c  frontend/src/routes/locations/__tests__/orte_wetterdialog_entfernt_3815.test.ts
- blob:cfda09b94081b6dff5b880948637ccd86d439803  internal/handler/location.go
- blob:9f56627dd518b96c8549780c0f9cb6aaacd687c7  internal/handler/location_update_display_config_3815_test.go
- blob:69f9e680116e5c2b43ec2464773346e1161b12b6  tests/golden/f3_home_listen/orte_liste.de.html
- blob:e2fa01b5bcb485185a36e8f8feebf5aace022f0a  tests/golden/f3_home_listen/orte_liste.en.html
- fp:e64d8e1045a83ee0e45aaba8804297e2c8bc24c68589d1c8da76c79fe925c69d  docs/reference/api_contract.md
- fp:2f0112f0a7f05ea1c3e69d421ba123630c8105a44f1cb7978f3d922154e41582  docs/specs/fast/fix-3815-orte-wetterdialog.md
- fp:4639e659c13eeeb71f85a6b7f3eff11c998d3a59fec8dd7fbed3d4b2513ef528  frontend/src/lib/__tests__/bausteine_waechter_regeln.ts
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  frontend/src/lib/components/LocationForm.svelte
- fp:e7216bb79fcf06dd840dec25e5fcfa58da106764c3c6450d5bb4c31ef7be0339  frontend/src/lib/components/__tests__/dialogRahmenHook.mjs
- fp:388bc922b0a5670a83292350198a1307a71d670f795b5acb591b8ad54192e0ea  frontend/src/lib/components/__tests__/f12KatalogAnker.ts
- fp:3ee4c8783166ee44d70424ab4d50a7e38636e995d6357d95580de1717bb64f2a  frontend/src/lib/components/__tests__/f12_reste_sprache.test.ts
- fp:d60f0236b2491b03ad578c9bc121bb3a6956b87ea93f7449f6cdad62e404266b  frontend/src/lib/components/mobile/MTabBar.svelte
- fp:cd455fa72b310fe26120d62b90af7071e78a6cb0d37519c93f9753892ebff4d2  frontend/src/lib/components/shared/weather-metrics-tab/__tests__/f5KatalogAnker.ts
- fp:ad4dc610dd4401c04c2b9219107dece96635e79bb1532b371593ec0729db505d  frontend/src/lib/components/trip-detail/bug_499_skala_label.test.ts
- fp:ae48cd1d510fd772c3f11e015468700682d759add94b6111b8efe2f03ec43f39  frontend/src/lib/components/trip-detail/issue_392_category_labels.test.ts
- fp:a5f42d14bfc9b4d52346df73048e8c10779109d1aa39392814f3931519c5d7ee  frontend/src/lib/i18n/__tests__/deutsch_unveraendert.test.ts
- fp:317c3e2cc2bed961b1ba801e6f96758ca2aad70e02ab5958bf0d7f23e61d4ac4  frontend/src/lib/i18n/messages/de/listen.json
- fp:461aba67228fe2a77877a1b2201de3f30b9da8779b5980721f25df9cec88705d  frontend/src/lib/i18n/messages/de/wertebereiche.json
- fp:7c743b275d8b66acf40f33b1388bde2aa4aaddb88c52961b4fccdcdb8cb6e874  frontend/src/lib/i18n/messages/en/listen.json
- fp:2c02037992df8466f64908c1a841cb66fc9c478b665e68235a402cfb3babd18b  frontend/src/lib/i18n/messages/en/wertebereiche.json
- fp:bd76b9feb9cc63d9ab25dec7eeb2ededd0e393c08aee056b474901eacf7e8459  frontend/src/routes/locations/+page.svelte
- fp:cf1203e2ac65c11cd2194f294d5a53957d80d4af94a6e3c81c4dfbed53d626ee  frontend/src/routes/locations/__tests__/orte_wetterdialog_entfernt_3815.test.ts
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  internal/handler/location.go
- fp:b639acb635c22188b07fd4d9ae6fa34d3359b09d466e2477b57b02d464476db4  internal/handler/location_update_display_config_3815_test.go
- fp:ee1b0c14f679dcbff12ec5d70882853d86ed0674050fbf68afb4e29c18bfbe42  tests/golden/f3_home_listen/orte_liste.de.html
- fp:dfaacf4b82a79fa43dbaa0923a3129376219a32d059183352261f17ade69d7be  tests/golden/f3_home_listen/orte_liste.en.html
