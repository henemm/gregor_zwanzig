import httpx,collections
H="https://api.open-meteo.com"
V="temperature_2m,precipitation,rain,showers,snowfall,weather_code,freezing_level_height"
orte=[("Zugspitze",47.42,10.98,2962),("Jungfraujoch",46.547,7.985,3466),("Mont Blanc",45.833,6.865,4808),("Grossglockner",47.074,12.694,3798),("Matterhorn",45.976,7.658,4478),("Sonnblick",47.054,12.957,3105),("Monte Cinto",42.38,8.945,2706),("Pico Aneto",42.631,0.657,3404),("Galdhoepiggen",61.636,8.313,2469),("Kebnekaise",67.90,18.52,2097),("Elbrus",43.35,42.44,5642),("Denali",63.07,-151.0,6190),("Everest",27.988,86.925,8848),("Aconcagua",-32.65,-70.01,6961),("Kilimanjaro",-3.07,37.35,5895),("Mt Cook",-43.6,170.14,3724),("Mulhacen",37.05,-3.31,3479),("Hvannadalshnukur",64.01,-16.68,2110)]
ep=[("/v1/meteofrance",38,53,-8,10),("/v1/dwd-icon",29,71,-24,45),("/v1/metno",53,72,3,35),("/v1/ecmwf",-90,90,-180,180)]
R={51,53,55,61,63,65,80,81,82,95,96,99}; S={71,73,75,77,85,86}
for n,la,lo,el in orte:
  for e,a,b,c,d in ep:
    if not(a<=la<=b and c<=lo<=d): continue
    try:
      j=httpx.get(H+e,params=dict(latitude=la,longitude=lo,elevation=el,hourly=V,past_days=14,forecast_days=7,timezone="UTC"),timeout=40).json(); h=j["hourly"]
    except Exception as x: print(n,e,"ERR",x, str(locals().get('j'))[:150]); continue
    r=[];s=[];pd=0
    for i,t in enumerate(h["temperature_2m"]):
      w=h["weather_code"][i];p=h["precipitation"][i]
      if t is None or not p: continue
      if w in R: r.append((t,w,p,h["rain"][i],h["snowfall"][i],h["freezing_level_height"][i]))
      elif w in S: s.append((t,w,p))
    r.sort(key=lambda x:x[0])
    print(f"{n:16}{e:17} Regen-h {len(r):3} davon<0 {sum(x[0]<0 for x in r):3} <-2 {sum(x[0]<-2 for x in r):3} <-5 {sum(x[0]<-5 for x in r):3} | Schnee-h {len(s):3} >2 {sum(x[0]>2 for x in s)} | kaelteste {r[:2]}")
