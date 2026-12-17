"""AC-14 (#3900): Staging-Code, fester Wetteranbieter, echter Versand (Mail + Telegram-Testchat).
Eigene Datenwurzel (GZ_DATA_DIR) im Scratchpad, Staging-Daten bleiben unberuehrt."""
import json, os, sys
from datetime import datetime, timezone
from pathlib import Path
STAG = Path("/home/hem/gregor_zwanzig_staging")
assert Path.cwd() == STAG
from dotenv import dotenv_values
for k, v in dotenv_values(STAG / ".env").items():
    if v is not None: os.environ[k] = v
D = Path(sys.argv[1]); tag = sys.argv[2]
os.environ["GZ_DATA_DIR"] = str(D / "data"); os.environ["GZ_CACHE_DIR"] = str(D / "cache")
os.environ.pop("GZ_TEST_FIXTURE_DIR", None)
sys.path[:0] = [str(STAG), str(STAG / "src")]
from tests.tdd._ausblick_tagesfenster_helfer import Wetter, WIEN, vergleich, ort
from app.models import ThunderLevel
import providers.base as reg
heute = datetime.now(WIEN).date()
def je(lokal):
    if lokal.date() > heute and lokal.hour in (4, 21):
        return {"thunder_level": ThunderLevel.HIGH, "wmo_code": 95}
reg._ensure_providers_loaded()
reg._PROVIDER_FACTORIES["openmeteo"] = lambda: Wetter(je)
from app.loader import save_location
uid = f"u-ac14{tag}"
u = D / "data" / "users" / uid
(u / "briefings").mkdir(parents=True, exist_ok=True)
jetzt = datetime.now(timezone.utc).isoformat()
(u / "user.json").write_text(json.dumps({"id": uid, "mail_to": f"gregor-test+ac14{tag}@henemm.com",
    "email": f"gregor-test+ac14{tag}@henemm.com", "email_verified_at": jetzt,
    "telegram_chat_id": "1", "language": "de", "tier": "premium"}))
o = ort("ort-a"); save_location(o, user_id=uid)
p = vergleich(6, 23)
p.update(id="ac14", kind="vergleich", name=f"AC14 {tag} Abendgewitter", location_ids=["ort-a"],
         send_email=True, send_telegram=True, schedule="manual")
(u / "briefings" / "ac14.json").write_text(json.dumps(p, ensure_ascii=False, default=str))
from api.routers.briefings_send import send_briefing
for kanal in sys.argv[3].split(","):
    r = send_briefing("vergleich", "ac14", uid, "morning", kanal)
    print(kanal, r if isinstance(r, dict) else (r.status_code, r.body.decode()))
