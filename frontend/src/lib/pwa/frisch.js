// PWA-Bausatz frisch.js, Fassung 1
// Frische Daten bei Rückkehr in die App, ohne Neuladen und ohne beim Tippen zu stören (PWA-05).
// Quelle: henemm-infra/claude-global/pwa-bausatz/frisch.js, Anleitung dort in docs/pwa-bausatz.md.
// Vorbild: event-planer:paula/web/app.js#frisch, #mindestStand und #laden.
// Diese Kopie bleibt unverändert; Eigenes der App wird beim Aufruf übergeben.

const NACHSEHEN_MS = 1000; // so oft wird geprüft, ob gehaltene Daten jetzt erscheinen dürfen

/** `holen(stand)` liefert `{ stand, … }` oder null, wenn es nichts Neues gibt; Fehler zeigt die App dort selbst an.
 *  `uebernehmen(daten)` zeichnet. Solange `stoert()` wahr ist, warten die neuesten Daten.
 *  `stand` ist der Stand, den die App schon zeigt (-1: noch nichts); der Dienst zählt ab 0 oder höher und erhöht ihn
 *  bei jeder Änderung.
 *  Gibt `frisch()` (jetzt nachfragen) und `geaendert(stand)` (nach jeder eigenen Änderung aufrufen). */
export function frischHalten({ holen, uebernehmen, stoert = () => false, stand = -1, takt = 30000 }) {
  let mindestStand = 0; // Stand nach der letzten eigenen Änderung; ältere Antworten gelten nicht mehr
  let gehalten = null;
  let uhr;

  const gilt = daten => daten && daten.stand > stand && daten.stand >= mindestStand;

  function zeigen() {
    clearTimeout(uhr);
    if (!gilt(gehalten)) { gehalten = null; return; }
    if (stoert()) { uhr = setTimeout(zeigen, NACHSEHEN_MS); return; }
    const daten = gehalten;
    gehalten = null;
    uebernehmen(daten);
    stand = daten.stand; // erst danach: scheitert das Zeichnen, kommen die Daten beim nächsten Mal wieder
  }

  async function frisch() {
    if (document.hidden) return;
    let daten;
    try { daten = await holen(stand); } catch { return; }
    if (gilt(daten) && !(gehalten?.stand > daten.stand)) gehalten = daten;
    zeigen();
  }

  function geaendert(neuerStand) {
    if (neuerStand > mindestStand) mindestStand = neuerStand;
    return frisch();
  }

  document.addEventListener('visibilitychange', frisch);
  addEventListener('focus', frisch);
  addEventListener('online', frisch);
  setInterval(frisch, takt);
  return { frisch, geaendert };
}
