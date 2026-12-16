# ADR-0140: Totalausfall der Gewitterquelle gilt auch bei `eu_direct` als Ausfall

- **Status:** Akzeptiert (Spec freigegeben im Auto-Modus 2026-12-16, Issue #3879)
- **Datum:** 2026-12-16
- **Bezug:** GitHub-Issue #3879, Spec `docs/specs/modules/fix_3879_dwd_totalausfall.md`, Kontext `docs/context/dwd-ausfall-erkennen-3879.md` (Nachstellung, Messwerte). **Ändert** [ADR-0047](0047-gewitter-vertretung-zwischen-direktquellen.md) Entscheidung 1; die Vertretungstabelle und die übrigen Entscheidungen dort bleiben. Setzt [ADR-0018](0018-provider-fallback-ohne-kaschieren.md) (nicht kaschieren) fort, schließt die Folgepflicht „Totalausfall-Erkennung“ aus [ADR-0138](0138-dwd-icon-neue-ablage-dreiecksgitter.md).

## Kontext

Der DWD hat seine alte Ablage zum 30.11.2026 abgeschaltet. `de_direct` und `eu_direct` bekamen danach nur noch 404, Gregor buchte das als „ok, kein Gewitter“: keine Vertretung, kein Hinweis im Bericht, kein Betriebssignal.

Nachgestellt am 16.12.2026 mit durchgehend 404: `de_direct` 57, `eu_direct` 26 und `fr_direct` 8 Abrufe ohne Ausfallmeldung. Drei Ursachen in den Anbietern: Der Rückfall auf einen älteren Lauf erhöht nur die Zahl der Versuche, deshalb wurde „alle Versuche gescheitert“ nie wahr. `eu_direct` meldete nach ADR-0047 Entscheidung 1 nie einen Ausfall, weil ihn niemand vertritt, liegt aber beim selben Dienst wie `de_direct`. Und ein hängender Dienst verbrauchte bei `fr_direct` mit einem Abruf das ganze Zeitbudget, der Abbruch wurde als leere Antwort gebucht.

## Entscheidung

1. **Eine Ausfallregel für alle drei Direktquellen:** mindestens ein endgültiger Fehlschlag und keine einzige gelieferte Antwort ⇒ `ThunderSourceUnavailableError`. Der Rückfall auf einen älteren Lauf ist kein endgültiger Fehlschlag. Ein Ort außerhalb des Gitters ist eine gültige Antwort, eine unlesbare DWD-Datei ein Fehlschlag.
2. **`eu_direct` meldet Ausfälle**, obwohl ihn niemand vertritt. Wirkung: Der Bericht nennt die fehlenden Gewitterdaten, der Betrieb sieht den Ausfall.
3. **Budget-Ende bei `fr_direct` ist ein Ausfall**, wenn vorher gefragt und nichts geliefert wurde (weicht von Known Limitation 1 der Spec `feat_1492_s2a_thunder_vertretung.md` ab). War das Budget schon vor dem ersten Abruf erschöpft, ist über den Dienst nichts bekannt: kein Ausfall.
4. **Cache-Treffer:** Bei `de_direct` zählt ein Treffer als Lieferung, bei `fr_direct` weder als Versuch noch als Lieferung. Wirft `fr_direct` trotz Treffern, liefert `eu_direct` das ganze Fenster.
5. **Horizontgrenze `fr_direct` 51 Stunden** nach dem genutzten Lauf (gemessen am 16.12.2026: +51 h liefert, ab +52 h antwortet der Dienst mit 404 wie bei einem fehlenden Lauf). Darüber hinaus wird nicht abgerufen und nichts gezählt.
6. **Keine Vertretung, keine Daten ⇒ sichtbar:** Fehlt die Vertretung, fällt sie aus oder liefert sie keinen Wert, bucht das Journal `unavailable`, und `ForecastMeta.thunder_unavailable` löst den Hinweis „Gewitterdaten fehlen …“ in Mail, Telegram-Langform und Orte-Bericht aus. SMS, Premium-SMS und Telegram-Kurzform bleiben ohne Hinweis.
7. **Journal je Quelle** (`thunder_de_direct`, `thunder_eu_direct`, `thunder_fr_direct`) zusätzlich zum gemeinsamen Pfad `thunder`, geschrieben im gemeinsamen Anschluss. Der Status nennt je Pfad `failing_since`, den ältesten Versuch ohne Erfolg nach dem letzten Erfolg; `fallback` zählt mit.

## Verworfene Alternativen

- **Nur den Zähler beim Lauf-Rückfall miterhöhen** — kleiner, aber `eu_direct` bliebe stumm (der Dezemberfall unsichtbar), der hängende Dienst bei Météo-France ebenso, und ein Fenster am Horizont mit fehlendem jüngsten Lauf gälte fälschlich als Ausfall.
- **Journalzeile im Anbieter schreiben** — das Vorwärmen riefe ihn mit auf und zählte jedes Fenster doppelt; im gemeinsamen Anschluss bleibt es bei einer Beobachtungsstelle.
- **`fallback` bei `failing_since` als Erfolg werten** — der bestehende Alarm bei dauerhafter Vertretung (#1647) verstummte.

## Konsequenzen

- **Positiv:** Ein kompletter Ausfall löst die Vertretung aus, steht im Bericht und wird im Betrieb sichtbar. Ein Erfolg in Frankreich verdeckt den DWD-Ausfall nicht mehr.
- **Negativ / Preis:** Ein Totalausfall kostet zusätzlich den Vertretungsabruf (bis 25 s, ADR-0047 Entscheidung 6). Reicht nur der jüngste Lauf bis zum gefragten Fenster und fehlt er, bleibt offen, ob er noch aussteht oder der Dienst tot ist; das gilt nicht als Ausfall. Eine unlesbare Datei bei `fr_direct` bleibt ausgenommen.
- **Folgepflichten:** Eine neue Direktquelle übernimmt die Ausfallregel aus Entscheidung 1, auch ohne Vertretung. Die Horizontgrenze ist gemessen: Ändert Météo-France die Reichweite, muss `THUNDER_MAX_TIMESTEP` nachgezogen werden. Der Alarm erst nach 48 Stunden durchgehendem Ausfall liegt in `henemm-infra` (Issue 745 dort) und geht vor dem Gregor-Deploy live.
  *Stand: offen — #3879 (Prod-Nachweis der neuen Pfade).*
