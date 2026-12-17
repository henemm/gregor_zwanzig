"""Echte Nachrichten (Ist-Stand) aus den Renderern, netzfrei."""
import json, sys
from dataclasses import replace
from pathlib import Path
R = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(R), str(R / "src"), str(R / "tests"), str(R / "tests/tdd"), str(R / "tests/helpers")]
from output.renderers.comparison import render_compare_telegram
from output.renderers.email.compare_html import render_compare_html
from tests.helpers.vergleichs_mail_fixture import JETZT_UTC, build_result, freeze_time, _preset
from app.models import ForecastMeta, Provider
m = ForecastMeta(provider=Provider.OPENMETEO, model="icon", grid_res_km=2.2)
m.thunder_unavailable = True
res = build_result(mit_fehlerort=False)
res = replace(res, locations=[replace(res.locations[0], forecast_meta=m)])
kw = dict(preset=_preset(), show_fallback_notice=True, outlook_enabled=True,
          outlook_metrics=["temperature", "precipitation", "thunder"], lang="de",
          enabled_metrics=["temp_max", "precip_sum", "gust_max", "thunder_max"])
with freeze_time(JETZT_UTC):
    tg = render_compare_telegram(res, hourly_metrics=["t2m_c", "precip_1h_mm", "gust_kmh", "thunder_level"], **kw)
for n in tg: print(n, "\n----------")
html = render_compare_html(res, preset=_preset(), show_fallback_notice=True, lang="de", outlook_enabled=True,
    outlook_metrics=kw["outlook_metrics"], enabled_metrics=kw["enabled_metrics"],
    hourly_metrics=["t2m_c", "precip_1h_mm", "gust_kmh", "thunder_level"], hourly_enabled=True)
out = Path(sys.argv[1]); (out / "tg.json").write_text(json.dumps(tg, ensure_ascii=False)); (out / "mail.html").write_text(html)
