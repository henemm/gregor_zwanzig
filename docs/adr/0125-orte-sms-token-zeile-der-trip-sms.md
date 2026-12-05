# ADR-0125: Orte-SMS und Orte-Kurzstil in der Token-Schreibweise der Trip-SMS

- **Status:** Akzeptiert
- **Datum:** 2026-11-19
- **Bezug:** Issue #3172, Spec `docs/specs/modules/feat_3172_orte_sms_token_zeile.md`. **Löst ab:** die Zellform der Orte-SMS aus `docs/specs/modules/compare_kanal_metriken.md` §3 (S5b, PO-Freigabe 2026-07-29: „Eine 1:1-Nutzung von `_truncate`/`Token`/`TokenLine` selbst ist NICHT vorgesehen“), den Zähler `?N` (`sms_format.md` §5b, #1405 S3) und den Platzmangel-Zähler `+N` im Ortsteil (#1362 S5b). **Präzisiert:** ADR-0124 Nr. 3 (Kürzung vom Listenende) und Nr. 10 (Name „Orte“) für die Orte-SMS. **Löst teilweise ab:** ADR-0124 Nachtrag 1 (SMS-Kopf `Orte TT.MM.:` bzw. `{Ort} TT.MM.:`) und die Ortsnamen in der Orte-SMS aus #3163; die Grenze 153 der Orte-SMS (#1362 S5b, nun 160 wie Trip).

## Kontext

`docs/reference/sms_format.md` nennt sich im Kopf „Single Source of Truth für die kompakte
Token-Zeile, die in allen Channels identisch verwendet wird“. Für Orte wurde das nie
umgesetzt: Seit #1362 S5b (2026-07-29) baut die Orte-SMS je Größe eine Zelle „Kürzel Leerzeichen
Wert mit Einheit“ aus den Formatierern der Nur-Text-Mail (`W 13 km/h`, `FL -5C`, `WD 33`), ohne
`@Stunde`, ohne Klammer-Spitze, mit den Zählern `+N` (verdrängt) und `?N` (kein Wert). Die Trip-SMS
schreibt dieselben Größen als Token (`W21@13`, `G26@10(31@13)`, `R-`, `PR53%@13`, `TH:-`). Der
Telegram-Kurzstil der Orte sendet denselben Text wie die Orte-SMS. Der PO hat am 2026-11-19
festgestellt, dass es nur eine Schreibweise geben soll, und die Token-Zeile der Trip-SMS als die
abschließend definierte bestätigt.

## Entscheidung

1. Die Orte-SMS (und damit Premium-SMS und Telegram-Kurzstil der Orte, die denselben Text senden)
   schreibt je Ort die **Token-Zeile der Trip-SMS**: dieselben Kürzel, dieselbe Wert-Syntax und
   dieselbe Hervorhebung nach der Abo-Ampel (`sms_format.md` §2–§5), gebaut über denselben
   Token-Baukasten (`output/tokens/builder.py::build_token_line`). Eine zweite Formatierung für
   Orte gibt es nicht mehr.
2. **Orte werden durchgezählt, nicht ausgeschrieben, und jedes Zeichen zählt** (PO-Vorgaben
   2026-11-19: „Die Orte dürfen in der SMS NICHT ausgeschrieben werden … O1: xxx O2: xxxx muss
   reichen“; „Jedes Zeichen ist kostbar!!!“; Auswahl „Kopf weg“ und „Beide ohne“ Doppelpunkt).
   Ortsteil = `O{n} {Token}`, n = Platz in der Reihenfolge des Abos (gezählt über alle Orte, auch
   solche ohne Daten; entfallene Orte nummerieren nie um). Zwischen den Orten steht nur ein
   Leerzeichen, kein Strichpunkt. Die SMS hat **keinen Kopf** (kein „Orte“, kein Datum), wie die
   Trip-SMS mit `E3` beginnt sie mit `O1`. Ein Ort ohne Daten ist `O2 n/a`. ` +k Orte` und ` X?` am
   Ende bleiben. Grenze 160 Zeichen wie die Trip-SMS; die Premium-SMS ist derselbe Text, solange er
   153 Zeichen nicht überschreitet, sonst nach derselben Regel auf 153 gekürzt (#3100). Die
   Ortsnamen stehen in Mail und Telegram-Normalstil; die Legende der Karte „Was steht wo“ erklärt
   `O1`. Die Trip-SMS verliert den Doppelpunkt nach `E{n}` in einem Folge-Ticket (#3174) (PO-Auswahl „Beide
   ohne“), danach gilt wieder eine Schreibweise. **Umgesetzt 2026-11-19 (#3174):** `E3 N12 D17 …`,
   `GR221 km0-11 …` (Spec `docs/specs/modules/feat_3174_trip_sms_ohne_doppelpunkt.md`, `sms_format.md` v2.48).
3. **Leer- und Fehlwerte wie im Trip:** `-` = geprüft und unauffällig (unter Gelb, kein Regen,
   kein Gewitter), `?` = kein Wert vorhanden (Datenlücke). Die Zähler `?N` und `+N` im Ortsteil
   entfallen; was nicht passt, fällt wie im Trip still vom Listenende (§6).
4. **Kürzung:** alle gezeigten Orte tragen gleich viele Listenzeilen, gekürzt vom Listenende;
   erst wenn je Ort nur noch die erste Listenzeile steht, entfallen Orte (` +k Orte`, Orte ohne
   amtliche Warnung zuerst). Amtliche Warnungen (`!`-Block) und `X?` fallen zuletzt bzw. nie.
5. **Nacht `N`/`FN` und Folgetag `TH+:` entfallen bei Orten.** Ein Orte-Abo bewertet ein
   Tagesfenster am Ort; es gibt kein Etappenziel mit Nacht und keinen Folgetag im Bericht (der
   Folgetag steht im 3-Tages-Ausblick der Mail). Die Gewitter-Zeile bei Orten ist `TH:` allein.
6. Auswahl und Reihenfolge der Token kommen unverändert aus der SMS-Spalte der Tabelle „Was steht
   wo“ (ADR-0124); die Schreibweise der Werte ist dieselbe wie im Trip.
   > **Nachtrag 2026-12-05 (Issue #3818):** Wolken stehen in jeder SMS als Zahl in Prozent
   > (`CT70@13`), wie im Nachtrag von ADR-0124 (E2, #3816) festgehalten. Die frühere
   > Stufenschreibweise (`CT:SCT@13`) ist entfallen.

## Verworfene Alternativen

- **Alte Zellform beibehalten und nur `-0C`/`WD 33` reparieren** — widerspricht der PO-Vorgabe
  „eine Schreibweise für alle“ und dem Kopfsatz von `sms_format.md`.
- **Volle Ortsnamen (#3163) oder auf 10 Zeichen gekürzte Namen** — volle Namen sprengen bei
  mehreren Orten das 160-Zeichen-Budget (PO 2026-11-19); gekürzte Namen kosten ebenfalls bis zu
  10 Zeichen je Ort und machen Orte mit gleichem Anfang ununterscheidbar.
- **`+N` als Platzmangel-Zähler behalten** — die Trip-SMS kennt ihn nicht; er wäre eine zweite
  Grammatik nur für Orte.
- **`N` und `TH+:` für Orte aus zusätzlichen Abrufen bilden** — braucht Daten, die das Orte-Abo
  heute nicht holt, und kostet je Ort rund 10 Zeichen im 153-Zeichen-Budget.

## Konsequenzen

- **Positiv:** Ein Leser, der die Trip-SMS kennt, liest die Orte-SMS ohne neue Regeln; `-0C` und
  die Windrichtung als Gradzahl verschwinden (Temperaturen ganzzahlig gerundet, Windrichtung als
  Himmelsrichtung `WD:NW`).
- **Negativ / Preis:** `@h(max@h)` ist länger als die alte Zelle, wenn Werte ab Gelb liegen; bei
  drei und mehr Orten stehen dann weniger Größen je Ort. Verdrängte Größen sind nicht mehr als
  `+N` gezählt (wie im Trip). Die Karte „Was steht wo“ zeigt keinen Rest-Zähler mehr.
- **Folgepflichten:** Änderungen an der Token-Grammatik gelten ab jetzt für Trip und Orte; der
  Orte-Pfad darf keine eigene Formatierung mehr einführen (ein Pendant wäre ein Verstoß wie #1170).

## Nachtrag 2026-12-05: Wolken in der SMS immer als Zahl (#3816)

Überholt den Halbsatz „Roh/Einfach wirkt wie im Trip“ in Nr. 6 für die Bewölkung; nichts wird still zurückgenommen. PO-Entscheidung E2 vom 2026-11-21 (Epic #3260, Schritt 5). Spec: `docs/specs/modules/feat_3260_s5_wolken_als_zahl.md`.

- **Nr. 6:** Bewölkung (`CT`, `CL`, `CM`, `CH`) steht in Orte-SMS und Trip-SMS (und damit in Premium-SMS und Telegram-Kurzstil) immer als Zahl (`CT84@16`), nie als Stufe. Ein gespeichertes Format wirkt in der SMS nicht und bleibt als Datum stehen. Die übrige Token-Grammatik gilt unverändert für Trip und Orte.
