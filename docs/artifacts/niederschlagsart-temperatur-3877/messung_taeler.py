import httpx,collections
H="https://api.open-meteo.com"
V="temperature_2m,precipitation,rain,showers,snowfall,weather_code,freezing_level_height"
orte=[("Chamonix",45.923,6.87,1035),("Zermatt",46.02,7.749,1608),("Lauterbrunnen",46.593,7.908,795),("Innsbruck",47.268,11.393,574),("Heiligenblut",47.04,12.842,1288),("Garmisch",47.492,11.096,708),("Vizzavona",42.128,9.133,920),("Geiranger",62.101,7.206,10),("Lom",61.838,8.568,380),("Flam",60.863,7.114,5),("Aosta",45.737,7.32,583),("Queenstown",-45.03,168.66,310),("Muenster",51.96,7.63,60),("Tromso",69.65,18.96,10),("Reykjavik",64.147,-21.94,15)]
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
    b=lambda l,x,y:sum(x<=q[0]<y for q in l)
    s.sort(key=lambda x:-x[0])
    print(f"{n:14}{e:17} Regen {len(r):3} [-2,-1) {b(r,-2,-1)} [-1,-.5) {b(r,-1,-.5)} [-.5,0) {b(r,-.5,0)} <-2 {b(r,-99,-2)} | Schnee {len(s):3} [1,2) {b(s,1,2)} [2,3) {b(s,2,3)} [3,4) {b(s,3,4)} [4,5) {b(s,4,5)} >=5 {b(s,5,99)} {s[:1]}")
