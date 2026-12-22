"""Sendet auf Staging mehrere Orte-Konfigurationen per Telegram (+ Mail) und legt die
zugestellten Texte samt Telegram-entities im Scratchpad ab. Nutzt staging_kanal_pruefen."""
import importlib.util, json, sys, time, email, re
from datetime import datetime, timezone
from pathlib import Path
R = Path("/home/hem/gregor_zwanzig/.claude/worktrees/3869-telegram-orte-nachpruefung")
S = Path("/tmp/claude-1000/s/830369264934/scratchpad")
OUT = S / "nachrichten"; OUT.mkdir(exist_ok=True)
sys.path.insert(0, str(S)); import ent
sp = importlib.util.spec_from_file_location("skp", R / ".claude/tools/staging_kanal_pruefen.py")
k = importlib.util.module_from_spec(sp); sp.loader.exec_module(k)
pw = k._lade_modul("_gz_staging_befehl_pruefen", "staging_befehl_pruefen.py")
env = pw._lade_env(); k.pruefe_kein_live_versand(env)
api = k._kanal_api_klasse()(env.get("GZ_STAGING_BASE_URL", k.STANDARD_BASIS), env.get("GZ_STAGING_CORE_URL", ""),
    env["GZ_CORE_SHARED_SECRET"], pw.http_transport(), helfer_transport=pw.http_transport(),
    helfer_zugang=(env["GZ_AUTH_USER"], env["GZ_AUTH_PASS"]), intern_url=k.STANDARD_INTERN)
leser = k.mitschrift_leser_aus_env(env)
SZ = json.loads((S / "szenarien.json").read_text())
nur = sys.argv[1:]
tag = pw.baue_tag(); orte, presets = [], []
try:
    uid = api.registriere(f"gregor-test+{tag}@henemm.com"); print("Nutzer", uid)
    k.richte_konto_ein(api, ["telegram"], tag=tag, lang="de")
    for name, s in SZ.items():
        if nur and name not in nur: continue
        try:
            api.setze_sprache(s.get("lang", "de"))
            ids = []
            for i, (n, lat, lon) in enumerate(s["orte"]):
                ids.append(api.lege_ort_an({"id": f"gzn-{tag}-{name}-{i}", "name": n, "lat": lat, "lon": lon})); orte.append(ids[-1])
            p = {"name": s.get("titel", "Testregion"), "schedule": "manual", "profil": "ALLGEMEIN", "forecast_hours": 48,
                 "hour_from": s.get("von", 0), "hour_to": s.get("bis", 0), "location_ids": ids, **s.get("preset", {})}
            pid = api.lege_preset_an(p); presets.append(pid)
            if s.get("display_config"):
                api._rufe("PUT", f"{api._basis}/api/compare/presets/{pid}", {"display_config": s["display_config"]})
            if s.get("placements"): api.setze_placements(pid, s["placements"], kind="vergleich")
            (OUT / f"{name}.konfig.json").write_text(json.dumps(api.lies_objekt("compare", pid), ensure_ascii=False))
            seit = datetime.now(timezone.utc)
            api.sende_test(pid, "telegram", kind="vergleich")
            texte = [e["text"] for e in k.eigene_eintraege(leser(), "telegram", uid, seit)]
            z = [dict(html=t, **(ent.entities(t) if (i in (0, 1) or s.get("alle")) else {})) for i, t in enumerate(texte)]
            (OUT / f"{name}.json").write_text(json.dumps(z, ensure_ascii=False, indent=1))
            print(name, "Nachrichten:", len(texte), "Laengen:", [len(t) for t in texte])
            if s.get("mail"):
                api.sende_test(pid, "email", kind="vergleich"); print("  Mail gesendet", tag)
        except Exception as e:
            print(name, "FEHLER", type(e).__name__, str(e)[:300])
        time.sleep(s.get("pause", 45))
    def hole(im):
        n = 0
        for u in pw._alle_uids(im)[-30:]:
            _, d = im.uid("FETCH", str(u), "(BODY.PEEK[])")
            m = email.message_from_bytes(next(x[1] for x in d if isinstance(x, tuple)))
            if tag in str(m.get("To", "")) + str(m.get("X-Original-To", "")) + str(m.get("Delivered-To", "")):
                n += 1
                for t in m.walk():
                    if t.get_content_type() in ("text/html", "text/plain"):
                        (OUT / f"mail-{tag}-{n}.{'html' if 'html' in t.get_content_type() else 'txt'}").write_text(t.get_payload(decode=True).decode())
        return n
    if any(SZ[n].get("mail") for n in (nur or SZ)):
        time.sleep(30); print("Mails:", pw._mit_imap(pw._imap_factory(env), hole))
finally:
    print("Aufraeumen", k._raeume_auf(api, {"presets": presets, "orte": orte, "trips": []}, None))
