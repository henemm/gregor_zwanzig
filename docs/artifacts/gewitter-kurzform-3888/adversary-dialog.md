# Adversary Dialog — gewitter-kurzform-3888
Spec: docs/specs/modules/feat_3888_gewitter_kurzform.md
Datum: 2026-12-17 06:18

## Checkliste
- [x] **Input:** Bericht, bei dem für die berichtete Etappe, die nächste Etappe oder einen Ort die Gewitterquelle ausgefallen ist.
- [x] **Output:** SMS, Premium-SMS, Telegram-Kurzform und Orte-Kurzformen tragen `TH:?`, `TH+:?` oder den gefundenen Wert mit angehängtem `?`.
- [x] **Side effects:** Ein Zeichen mehr je Gewitterwert; Kürzung auf 160/153 läuft unverändert über die Listenzeilen. Der längste Wert hinter dem Kürzel, `M@14(H@16)+HL?`, hat genau 14 Zeichen und passt in `_MAX_WERT`.
- [x] **AC-1:** Given ein Trip, dessen berichtete Etappe keine Gewitterdaten hat und dessen Grundvorhersage kein Gewitter zeigt / When SMS, Premium-SMS und Telegram-Kurzform erzeugt werden / Then steht in allen drei `TH:?` statt `TH:-`, in Deutsch und Englisch gleich.
- [x] **AC-2:** Given für die Etappe wurde ein Gewitterwert gefunden, auch mit Hagel / When die Kurzformen erzeugt werden / Then bleibt der Wert erhalten und `?` steht ganz am Ende (`TH:M@14(H@16)?`, `TH:H@14+HL?`), und es entsteht nie `-?` oder `??`, auch nicht bei gleichzeitiger Datenlücke.
- [x] **AC-3:** Given nur ein Segment der Etappe hat den Ausfall, auch wenn zugleich eine Ersatzquelle auf einem anderen Segment vermerkt ist / When die Kurzformen erzeugt werden / Then ist `TH:` gekennzeichnet, und zwar genau dann, wenn die Mail den Hinweis zeigt.
- [x] **AC-4:** Given eine Folge-Etappe mit fehlenden Gewitterdaten / When die Kurzformen erzeugt werden / Then steht `TH+:?` bzw. der Wert mit `?`, sowohl wenn der Eintrag aus der Trendzeile kommt als auch aus dem Ersatzabruf; ein Ausfall nur bei +2 oder nur heute kennzeichnet `TH+:` nicht, und umgekehrt.
- [x] **AC-5:** Given ein Orte-Bericht, bei dem nur ein Ort ausgefallene Gewitterdaten hat / When SMS und Telegram-Kurzform erzeugt werden / Then trägt nur dieser Ort die Kennzeichnung, die anderen Orte bleiben unverändert.
- [x] **AC-6:** Given ein Bericht ohne Ausfall / When die Kurzformen erzeugt werden / Then sind sie byte-gleich zu vorher; mit Ausfall ändern sich ausschließlich `TH:`/`TH+:`, und Mail und Telegram-Langform bleiben wie vor dieser Änderung (Hinweiszeile aus #3879).
- [x] **AC-7:** Given ein Bericht mit Ausfall / When die SMS erzeugt wird / Then bleibt sie bei höchstens 160 Zeichen mit unveränderter Kürzung, und ist Gewitter abgewählt, steht kein Hinweis.
- [x] **AC-8:** Given eine auf Staging erzeugte bzw. echt zugestellte Kurzform mit Ausfall / When der Kanal-Validator (`.claude/hooks/kanal_validator.py`) sie prüft / Then besteht sie; der längste Wert hinter dem Kürzel `TH:` (`M@14(H@16)+HL?`, 14 Zeichen) passt genau in die Wertlänge.

## Dialog

### Runde 1
**Adversary:** Zielsuite (2 Testdateien) gruen (Lauf 23 s); 20 Mutationen in den fuenf src-Dateien per String-Ersetzung, Sicherungskopie im Scratchpad, Pruefsumme nach jedem Lauf identisch. 19 von 20 rot, 1 ueberlebt: `DailyForecast.thunder_unavailable` Default False -> True (dto.py:90) bleibt in beiden Zielsuiten UND in test_sms_trip/test_token_builder/test_renderers_sms gruen (F001). Parser von aussen: `TH:??`, `TH:-?`, `TH:?+HL?`, `WD:?+HL`, `PT:H@14+HL?`, `WD:M@14?`, `W:M@14?`, `CT:M@14?`, `W:?+HL` ungueltig; `TH:?`, `TH:?+HL`, `TH+:M@14(H@16)+HL?` gueltig. `W?`/`CT?`-Rohform nicht erkannt; `W ?`/`CT ?` bleiben wie im Bestand gueltig (Datenluecke).
**Implementierer:**

### Runde 2
**Adversary:** Nachgepruft: Auswahlregel `select_fallback_meta` (fallback_notice.py:124 ff.) liefert bei Vertretung und Ausfall auf getrennten Segmenten eine Kopie mit beiden Angaben, AC-3 daher tragfaehig. Andere DailyForecast-Erzeuger (adapters/trip_result.py:70, validator_render_service.py:542/606) verlassen sich auf den Default False und sind nur durch diesen geschuetzt, kein Test pinnt ihn. Ersatzabruf-Kalendertag-Filter und any/all der Trendzeile durch Mutation bewacht.
**Implementierer:**

### Codestellen (aus dem Bericht des Prüfers übertragen)
Code reference: src/output/tokens/builder.py:245
Code reference: src/output/tokens/dto.py:90
Code reference: src/output/renderers/sms_trip.py:552
Code reference: src/output/renderers/sms_trip.py:678
Code reference: src/output/renderers/orte_sms.py:183
Code reference: src/services/trip_report_scheduler.py:3217
Code reference: src/services/trip_report_scheduler.py:3558
Code reference: src/services/trip_report_scheduler.py:3907
Code reference: .claude/hooks/_kanal_parser.py:104

## Herkunft der Vorbedingungen

`thunder_unavailable` setzt im echten Ablauf allein `src/providers/thunder_enrichment.py:469` (`_melde_ausfall`: `reihe.meta.thunder_unavailable = True`, wenn Gewitterdaten fehlen und niemand vertritt, #3879); gelesen von `select_fallback_meta` (today), `_gewitter_ausgefallen` im Scheduler (Trend/Ersatz) und `loc.forecast_meta` (Orte). Tests setzen es ueber Meta-Attribut an echten Formattern, nicht ueber den Provider (AC-8 Staging offen).

## Verdict

### Runde 3 (Nachprüfung F001)
**Adversary:** Mutation dto.py:90 Default False -> True mit Sicherungskopie wiederholt: jetzt rot (4x test_ac6_ohne_angabe_des_merkmals_kein_fragezeichen, 1x test_ac6_cli_adapter_kennt_kein_merkmal); Basis grün, Prüfsumme dto.py nach Rückspielen identisch. Aussagekraft: der erste Test prüft beide Tage (TH:, TH+:) über Matrix leer/Wert und ohne Merkmal exakt `-` bzw. `M@14(H@16)` (Verschiedenheit zum Ausfall-Fall, nicht nur Vorhandensein); der zweite läuft über den echten Adapter `trip_result`. Restlücke: `validator_render_service.py:542/606` (Vorschau-Daten) hat keinen eigenen Pin, ist aber durch den Default-Test im DTO mit abgedeckt; kein Produktpfad außer den drei expliziten Stellen setzt das Merkmal. Keine weitere AC-6-Lücke gefunden: Mail/Langform-Gleichheit (test_ac6_langformen) und Ohne/Mit-Ausfall-Diff (test_ac6_ohne_ausfall_bytegleich...) bestehen.
**Implementierer:** F001 mit zwei Tests behoben.

VERDICT: VERIFIED (lokal prüfbarer Teil; F001 geschlossen, 20/20 Mutationen gefangen)
OFFEN: AC-8 Staging-Teil (Lauf mit erzwungenem Ausfall, Kanal-Validator Exit 0) nach dem Merge.

## Geprüfte Dateien

- sha256:d97a098112b22d718c238f0924da568e4c4aed5f0b06985c3bdb18a97eea1ae3  .claude/hooks/_kanal_parser.py
- sha256:9402832bd1dcbc7e27f9df653094af6744069012ffdf11ec7cecf934467b54ee  src/output/renderers/orte_sms.py
- sha256:87ab14551f43fe30e3e49f696faa7eda541f09556a289839927d50935b21dd43  src/output/renderers/sms_trip.py
- sha256:47d3b777131548dd645acb7f58bb012967178e558b31cc67fa7145da786eeb21  src/output/tokens/builder.py
- sha256:c8876cd3ce70227c86a8036ed089f74c9a311c4175abacd358d2c6aa8c3ae0d4  src/output/tokens/dto.py
- sha256:478944925d9323f71b73b6c0c2a9d5dc58c0ef27593353ad989accbdad00509e  src/services/trip_report_scheduler.py

## Prüfbasis

- base: f3bee395d38077de15b63945bd45f3db02a166de
- blob:9fe0223780a231dc29c81b59adec483a8752bb08  .claude/hooks/_kanal_parser.py
- blob:c2bc631befbbe2e5f96656527cc30d769bf03d24  src/output/renderers/orte_sms.py
- blob:874bb2dbf575a32a003bbb102a0131e835afc6a4  src/output/renderers/sms_trip.py
- blob:7619bcbda5b9b05fdfbe057736626394b0fa4f96  src/output/tokens/builder.py
- blob:5b66faa5c81294a1b9c7821a84073a2f0874d336  src/output/tokens/dto.py
- blob:80a74dc55a8280488482eb633c5c8badc1d21fa4  src/services/trip_report_scheduler.py
- fp:96e8a07c29e7aecacdc32406ab4727c41d2068e822b940a50457360b790bc085  .claude/hooks/_kanal_parser.py
- fp:94d020bd2048144fce2960b87700ec5a93560c3bafbf5f3aafe9f007b5cdb119  src/output/renderers/orte_sms.py
- fp:b05cfcec3f535fd90ef66c21a5b9aa937d2d84532a7ce97ee03d5d3585995530  src/output/renderers/sms_trip.py
- fp:012a796b8e81b16818b8d97780cf40c08ba59502f24ca8bfc5ea041de20ba02b  src/output/tokens/builder.py
- fp:1801932e74202b4c79a431b570c4bfac6095eba1979c9aecb9cb881395ae9dc7  src/output/tokens/dto.py
- fp:dc840e7c583b02a55887e2c2c7a7e6b8f5cc42fcba5f546d037a9cd5e51935d9  src/services/trip_report_scheduler.py
