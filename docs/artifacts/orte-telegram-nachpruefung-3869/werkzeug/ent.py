"""Sendet Texte still an den Staging-Testchat, liest die von Telegram
zurueckgegebenen entities und loescht die Nachricht wieder."""
import json, sys, urllib.request
env = {}
for z in open("/home/hem/gregor_zwanzig_staging/.env"):
    if "=" in z and not z.startswith("#"):
        k, v = z.strip().split("=", 1); env[k] = v.strip().strip('"')
B = "https://api.telegram.org/bot" + env["GZ_TELEGRAM_TEST_BOT_TOKEN"]
CHAT = env["GZ_TELEGRAM_TEST_CHAT_ID"]
def ruf(m, **p):
    r = urllib.request.Request(f"{B}/{m}", json.dumps(p).encode(), {"Content-Type": "application/json"})
    try:
        return json.load(urllib.request.urlopen(r, timeout=20))
    except urllib.error.HTTPError as e:
        return json.loads(e.read())
def entities(text):
    a = ruf("sendMessage", chat_id=CHAT, text=text, parse_mode="HTML", disable_notification=True)
    if not a.get("ok"): return {"fehler": a.get("description")}
    res = a["result"]; ruf("deleteMessage", chat_id=CHAT, message_id=res["message_id"])
    return {"text": res["text"], "entities": res.get("entities", [])}
if __name__ == "__main__":
    for t in ["<b>X</b>\n<blockquote expandable>Weitere Werte\n<pre>   Mo Di\nA   1  2</pre>\nEnde</blockquote>",
              "<b>X</b>\n<pre>   Mo Di\nA   1  2</pre>\n<blockquote expandable>Ende</blockquote>",
              "<blockquote expandable>Weitere\n<code>   Mo Di\nA   1  2</code>\nEnde</blockquote>"]:
        e = entities(t); b = e.get("text", "").encode("utf-16-le")
        print(json.dumps(e.get("fehler") or [(x["type"], b[2*x["offset"]:2*(x["offset"]+x["length"])].decode("utf-16-le")) for x in e["entities"]], ensure_ascii=False))
