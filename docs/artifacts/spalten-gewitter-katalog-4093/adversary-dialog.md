# Adversary Dialog — spalten-gewitter-katalog-4093
Spec: docs/specs/modules/katalog_spalten_gewitter_4093.md
Datum: 2026-12-27 17:16

## Checkliste
- [x] **AC-1:** Given der Katalog mit den neuen Eigenschaften, When Ausblick-Grundmenge, Stunden-Grundauswahl, Alt-Schlüssel, Spaltenschlüssel-Zuordnung und Sonderformen abgefragt werden, Then stimmen sie mit einer im Test von Hand geführten Tabelle der bisherigen Werte und Reihenfolgen überein. — Beleg: wind Sonderform None -> rot
- [x] **AC-2:** Given ein 3-Tages-Ausblick ohne Auswahl und einer mit Auswahl, When Mail und Spaltenlegende gebaut werden, Then sind Spalten, Reihenfolge und Legendentexte in DE und EN identisch zu vorher. — Beleg: Ausblick-Grundmenge und Stunden-Grundauswahl live ausgegeben: Reihenfolge identisch zu vorher
- [x] **AC-3:** Given eine Trip-Mail mit Wind-, Böen-, Niederschlags-, Regenwahrscheinlichkeits- und Gewitterzellen, When sie gebaut wird, Then sind Zellwerte und Tönungen Zeichen für Zeichen identisch zu vorher, auch die Windzelle mit Windrichtung und die Gewitterzelle in Stufen- und Zahlenform. — Beleg: Windzelle mit Richtung if False: in den neuen Zieldateien NICHT rot
- [x] **AC-4:** Given eine Orte-Mail mit Stundenverlauf (Standard-Grundauswahl und eigene Auswahl in Alt- und Katalog-Schreibweise), When sie gebaut wird, Then sind Spalten, Zellformate und Ampel-Tönungen identisch zu vorher, die Gewitterzelle trägt weiter Symbol, Hagel- und Lücken-Zusatz. — Beleg: compare_html.py Gewitter-Symbolzelle if False -> rot
- [x] **AC-5:** Given der Katalog-Scan und die Ratsche, When sie nach dem Umbau laufen, Then melden die fünf Dateien 0 Funde, die Ausnahmeliste ist neu erzeugt, `HOECHSTSTAND` um 10 gesenkt und die ältere Listen-Ratsche grün. — Beleg: AC-5: HOECHSTSTAND 71 -> 61
- [ ] **AC-6 (nachgelagert):** Given der Stand auf Staging, When Trip-Briefing-Validator und Orte-Mail-Validator gegen echt zugestellte Mails laufen, Then bestehen beide (Exit 0). — NACHGELAGERT

## Dialog

### Runde 1
Runde 1: Diff 543c31769 gegen b08b6fee0 gelesen. Code reference: src/app/metric_catalog.py:1241 (_MAIL_SPALTE, Tabelle Rang/Sonderform/Form), src/output/metric_format.py:596 (Ableitungen), src/output/renderers/email/helpers.py:561, src/output/renderers/email/html.py:493, src/output/renderers/email/compare_html.py:424, src/output/renderers/email/thunder_branch.py:287, src/output/renderers/compare_hourly_metric_ids.py:35. 208 benannte Tests gruen (adversary-test-output.txt). Unterschiedssuche: metrik_zu_spalte liefert jetzt fuer JEDEN Katalog-col_key eine Kennung (vorher nur 5 Schluessel). Geprueft: html.py nutzt es nur fuer indicator_keys (nur gust/precip/pop/wind sind ampelfaehig, AMPEL_METRIC_IDS) und fuer Windzelle -> kein sichtbarer Unterschied. Ausblick-Grundmenge und Stunden-Grundauswahl live ausgegeben: Reihenfolge identisch zu vorher. cape->cape, thunder->thunder, unbekannt->None.
Mutationen Runde 1 (Katalogtabelle): wind Sonderform None -> rot; thunder Sonderform None -> rot (4); gust Form kmh->grad -> rot; precipitation Stufenform None -> rot; rain_probability Rang 7->9 -> rot; thunder Stufenform None -> rot; precip_type Form None -> rot; metrik_zu_spalte cape ausgeschlossen -> rot.

### Runde 2
Runde 2 (Wirkungsstelle): Mutation thunder_branch.py Sonderform-Vergleich and False -> rot (2). compare_html.py Gewitter-Symbolzelle if False -> rot (Golden altbestand_ohne_grundauswahl). html.py Windzelle mit Richtung if False: in den neuen Zieldateien NICHT rot, aber test_feat_3228_windrichtung_mail.py rot (5) -> bewacht. html.py Gewitter-Toenung elif False: in den Zieldateien NICHT rot, aber test_thunder_column_ampel/test_thunder_risk_dot_and_tint rot (4) -> bewacht. Hinweis (LOW, kein Blocker): die beiden html.py-Zweige sind nur durch aeltere Tests, nicht durch den neuen Test 4093 bewacht. Alle Mutationen per String-Ersetzung mit Sicherung im Scratchpad zurueckgenommen, diff identisch, git status --short sauber. Randfaelle: thunder_column_index ohne Gewitterspalte -> None, Spalte ohne metric_id -> kein Fehler (Test vorhanden). AC-5: HOECHSTSTAND 71 -> 61, Ausnahmeliste ohne die fuenf Dateien, Ratsche-Tests gruen. AC-6 nachgelagert (Staging).

### Runde 3
Runde 3 (Belege je Pflichtdatei):
Code reference: src/app/metric_catalog.py:1241
Code reference: src/output/metric_format.py:596
Code reference: src/output/renderers/compare_hourly_metric_ids.py:35
Code reference: src/output/renderers/email/compare_html.py:424
Code reference: src/output/renderers/email/helpers.py:561
Code reference: src/output/renderers/email/html.py:581
Code reference: src/output/renderers/email/thunder_branch.py:289

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Keine Vorbedingungen aus Fremdquellen: Soll-Tabellen stehen von Hand im Test (tests/unit/test_katalog_spalten_gewitter_4093.py:116-290); Produktwerte per eigenem Aufruf (scratchpad p.py) gegen Alt-Zustand aus dem Diff verglichen.

## Verdict
**VERIFIED**

Alle fuenf AC im Code und per Mutation bewiesen; AC-6 nachgelagert. Kein Finding ueber LOW (html.py-Zweige nur durch aeltere Tests bewacht).

## Verdict
**VERIFIED**

Alle fuenf AC im Code und per Mutation bewiesen; AC-6 nachgelagert. Kein Finding ueber LOW.

## Geprüfte Dateien

- sha256:82abd2314bb4c07370cb66e6211c4d0615d99205a3134542e7d9ec7d00b54379  src/app/metric_catalog.py
- sha256:082109a6ccae222ea5701da83fb8142f56dbc7c6d739a023d09cdd8acc5cf3e1  src/output/metric_format.py
- sha256:92d1360560917f64be89c64ec7fcfbb58515f12d455602db9eb9aecd2911a144  src/output/renderers/compare_hourly_metric_ids.py
- sha256:fd980d483ee2a1e996fd9cf7121b1fe5eaec0bb0162799e98153bfde311b2e13  src/output/renderers/email/compare_html.py
- sha256:c410652d990cfdff3745f46e2fc2d157453d22ea9f2cc9d0b3fb11254909d84c  src/output/renderers/email/helpers.py
- sha256:4d055b4fb941e5a60a5e01a2ca50b5ac79460663d78be1924397f4d749150e85  src/output/renderers/email/html.py
- sha256:c9525ad084038bd413ad1469be77e320d9b589710e641661dee493fe35abf100  src/output/renderers/email/thunder_branch.py

## Prüfbasis

- base: 8a0a37bc933f5f29497cdb7d709f99d5ccd29f5f
- blob:db7ed8616b9e476e51614d2aebe8f9d411fbffe5  src/app/metric_catalog.py
- blob:bc64665782a90dcb9e0aa033fa4a168f6a00e748  src/output/metric_format.py
- blob:fcf9b95ea436b16862a8d2364f3d8afc19f1ae81  src/output/renderers/compare_hourly_metric_ids.py
- blob:4c81b2f855f1a3a5dd49ad77fc9ae996247d5de3  src/output/renderers/email/compare_html.py
- blob:601edf6adbeeedecd96bf7ce44b13fe6ce00552b  src/output/renderers/email/helpers.py
- blob:7e4418dd7a88e82e54205e10c3a708c2aefbae20  src/output/renderers/email/html.py
- blob:ab4181cb0a908c83ef2a85f407c8efb09395455c  src/output/renderers/email/thunder_branch.py
- fp:524ae2d16b299f92aeb7538d7b7bef314d0a6ffe2f7218555842ba2847e25913  src/app/metric_catalog.py
- fp:a903c534060a8852e76943aadbae448dc0bb9c702d8ab556846f3909da3a9d91  src/output/metric_format.py
- fp:0b7b34bec59362840553ad7ba38efe2581eeea57382c93037707ab784321cb7f  src/output/renderers/compare_hourly_metric_ids.py
- fp:e74e62628b59434f3c3206f67865960b8de38f11cd5acf0ee8a3b8a243957d25  src/output/renderers/email/compare_html.py
- fp:fd4e3669540060d14c848ea4f40666b22671bce56e549217364882d1df61d542  src/output/renderers/email/helpers.py
- fp:71e5bced028be4c54a7b409a6cc3abefb4863364bcaed28458c878dcc608b2a1  src/output/renderers/email/html.py
- fp:b1241d68eac3c1461fd32fd59da520daa97b15ee7dab738a0d0f1fd45564e794  src/output/renderers/email/thunder_branch.py

## Geprüfte Dateien

- sha256:82abd2314bb4c07370cb66e6211c4d0615d99205a3134542e7d9ec7d00b54379  src/app/metric_catalog.py
- sha256:082109a6ccae222ea5701da83fb8142f56dbc7c6d739a023d09cdd8acc5cf3e1  src/output/metric_format.py
- sha256:92d1360560917f64be89c64ec7fcfbb58515f12d455602db9eb9aecd2911a144  src/output/renderers/compare_hourly_metric_ids.py
- sha256:fd980d483ee2a1e996fd9cf7121b1fe5eaec0bb0162799e98153bfde311b2e13  src/output/renderers/email/compare_html.py
- sha256:c410652d990cfdff3745f46e2fc2d157453d22ea9f2cc9d0b3fb11254909d84c  src/output/renderers/email/helpers.py
- sha256:4d055b4fb941e5a60a5e01a2ca50b5ac79460663d78be1924397f4d749150e85  src/output/renderers/email/html.py
- sha256:c9525ad084038bd413ad1469be77e320d9b589710e641661dee493fe35abf100  src/output/renderers/email/thunder_branch.py

## Prüfbasis

- base: 8a0a37bc933f5f29497cdb7d709f99d5ccd29f5f
- blob:db7ed8616b9e476e51614d2aebe8f9d411fbffe5  src/app/metric_catalog.py
- blob:bc64665782a90dcb9e0aa033fa4a168f6a00e748  src/output/metric_format.py
- blob:fcf9b95ea436b16862a8d2364f3d8afc19f1ae81  src/output/renderers/compare_hourly_metric_ids.py
- blob:4c81b2f855f1a3a5dd49ad77fc9ae996247d5de3  src/output/renderers/email/compare_html.py
- blob:601edf6adbeeedecd96bf7ce44b13fe6ce00552b  src/output/renderers/email/helpers.py
- blob:7e4418dd7a88e82e54205e10c3a708c2aefbae20  src/output/renderers/email/html.py
- blob:ab4181cb0a908c83ef2a85f407c8efb09395455c  src/output/renderers/email/thunder_branch.py
- fp:524ae2d16b299f92aeb7538d7b7bef314d0a6ffe2f7218555842ba2847e25913  src/app/metric_catalog.py
- fp:a903c534060a8852e76943aadbae448dc0bb9c702d8ab556846f3909da3a9d91  src/output/metric_format.py
- fp:0b7b34bec59362840553ad7ba38efe2581eeea57382c93037707ab784321cb7f  src/output/renderers/compare_hourly_metric_ids.py
- fp:e74e62628b59434f3c3206f67865960b8de38f11cd5acf0ee8a3b8a243957d25  src/output/renderers/email/compare_html.py
- fp:fd4e3669540060d14c848ea4f40666b22671bce56e549217364882d1df61d542  src/output/renderers/email/helpers.py
- fp:71e5bced028be4c54a7b409a6cc3abefb4863364bcaed28458c878dcc608b2a1  src/output/renderers/email/html.py
- fp:b1241d68eac3c1461fd32fd59da520daa97b15ee7dab738a0d0f1fd45564e794  src/output/renderers/email/thunder_branch.py

## Geprüfte Dateien

- sha256:82abd2314bb4c07370cb66e6211c4d0615d99205a3134542e7d9ec7d00b54379  src/app/metric_catalog.py
- sha256:082109a6ccae222ea5701da83fb8142f56dbc7c6d739a023d09cdd8acc5cf3e1  src/output/metric_format.py
- sha256:92d1360560917f64be89c64ec7fcfbb58515f12d455602db9eb9aecd2911a144  src/output/renderers/compare_hourly_metric_ids.py
- sha256:fd980d483ee2a1e996fd9cf7121b1fe5eaec0bb0162799e98153bfde311b2e13  src/output/renderers/email/compare_html.py
- sha256:c410652d990cfdff3745f46e2fc2d157453d22ea9f2cc9d0b3fb11254909d84c  src/output/renderers/email/helpers.py
- sha256:4d055b4fb941e5a60a5e01a2ca50b5ac79460663d78be1924397f4d749150e85  src/output/renderers/email/html.py
- sha256:c9525ad084038bd413ad1469be77e320d9b589710e641661dee493fe35abf100  src/output/renderers/email/thunder_branch.py

## Prüfbasis

- base: 8a0a37bc933f5f29497cdb7d709f99d5ccd29f5f
- blob:db7ed8616b9e476e51614d2aebe8f9d411fbffe5  src/app/metric_catalog.py
- blob:bc64665782a90dcb9e0aa033fa4a168f6a00e748  src/output/metric_format.py
- blob:fcf9b95ea436b16862a8d2364f3d8afc19f1ae81  src/output/renderers/compare_hourly_metric_ids.py
- blob:4c81b2f855f1a3a5dd49ad77fc9ae996247d5de3  src/output/renderers/email/compare_html.py
- blob:601edf6adbeeedecd96bf7ce44b13fe6ce00552b  src/output/renderers/email/helpers.py
- blob:7e4418dd7a88e82e54205e10c3a708c2aefbae20  src/output/renderers/email/html.py
- blob:ab4181cb0a908c83ef2a85f407c8efb09395455c  src/output/renderers/email/thunder_branch.py
- fp:524ae2d16b299f92aeb7538d7b7bef314d0a6ffe2f7218555842ba2847e25913  src/app/metric_catalog.py
- fp:a903c534060a8852e76943aadbae448dc0bb9c702d8ab556846f3909da3a9d91  src/output/metric_format.py
- fp:0b7b34bec59362840553ad7ba38efe2581eeea57382c93037707ab784321cb7f  src/output/renderers/compare_hourly_metric_ids.py
- fp:e74e62628b59434f3c3206f67865960b8de38f11cd5acf0ee8a3b8a243957d25  src/output/renderers/email/compare_html.py
- fp:fd4e3669540060d14c848ea4f40666b22671bce56e549217364882d1df61d542  src/output/renderers/email/helpers.py
- fp:71e5bced028be4c54a7b409a6cc3abefb4863364bcaed28458c878dcc608b2a1  src/output/renderers/email/html.py
- fp:b1241d68eac3c1461fd32fd59da520daa97b15ee7dab738a0d0f1fd45564e794  src/output/renderers/email/thunder_branch.py

## Geprüfte Dateien

- sha256:82abd2314bb4c07370cb66e6211c4d0615d99205a3134542e7d9ec7d00b54379  src/app/metric_catalog.py
- sha256:082109a6ccae222ea5701da83fb8142f56dbc7c6d739a023d09cdd8acc5cf3e1  src/output/metric_format.py
- sha256:92d1360560917f64be89c64ec7fcfbb58515f12d455602db9eb9aecd2911a144  src/output/renderers/compare_hourly_metric_ids.py
- sha256:fd980d483ee2a1e996fd9cf7121b1fe5eaec0bb0162799e98153bfde311b2e13  src/output/renderers/email/compare_html.py
- sha256:c410652d990cfdff3745f46e2fc2d157453d22ea9f2cc9d0b3fb11254909d84c  src/output/renderers/email/helpers.py
- sha256:4d055b4fb941e5a60a5e01a2ca50b5ac79460663d78be1924397f4d749150e85  src/output/renderers/email/html.py
- sha256:c9525ad084038bd413ad1469be77e320d9b589710e641661dee493fe35abf100  src/output/renderers/email/thunder_branch.py

## Prüfbasis

- base: 8a0a37bc933f5f29497cdb7d709f99d5ccd29f5f
- blob:db7ed8616b9e476e51614d2aebe8f9d411fbffe5  src/app/metric_catalog.py
- blob:bc64665782a90dcb9e0aa033fa4a168f6a00e748  src/output/metric_format.py
- blob:fcf9b95ea436b16862a8d2364f3d8afc19f1ae81  src/output/renderers/compare_hourly_metric_ids.py
- blob:4c81b2f855f1a3a5dd49ad77fc9ae996247d5de3  src/output/renderers/email/compare_html.py
- blob:601edf6adbeeedecd96bf7ce44b13fe6ce00552b  src/output/renderers/email/helpers.py
- blob:7e4418dd7a88e82e54205e10c3a708c2aefbae20  src/output/renderers/email/html.py
- blob:ab4181cb0a908c83ef2a85f407c8efb09395455c  src/output/renderers/email/thunder_branch.py
- fp:524ae2d16b299f92aeb7538d7b7bef314d0a6ffe2f7218555842ba2847e25913  src/app/metric_catalog.py
- fp:a903c534060a8852e76943aadbae448dc0bb9c702d8ab556846f3909da3a9d91  src/output/metric_format.py
- fp:0b7b34bec59362840553ad7ba38efe2581eeea57382c93037707ab784321cb7f  src/output/renderers/compare_hourly_metric_ids.py
- fp:e74e62628b59434f3c3206f67865960b8de38f11cd5acf0ee8a3b8a243957d25  src/output/renderers/email/compare_html.py
- fp:fd4e3669540060d14c848ea4f40666b22671bce56e549217364882d1df61d542  src/output/renderers/email/helpers.py
- fp:71e5bced028be4c54a7b409a6cc3abefb4863364bcaed28458c878dcc608b2a1  src/output/renderers/email/html.py
- fp:b1241d68eac3c1461fd32fd59da520daa97b15ee7dab738a0d0f1fd45564e794  src/output/renderers/email/thunder_branch.py
