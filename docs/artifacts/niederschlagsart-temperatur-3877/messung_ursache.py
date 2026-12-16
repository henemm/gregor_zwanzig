"""Ursache: Hoehenumrechnung an/aus; dazu Eisregen-Codes nach Temperatur und Verteilung Regen-/Schnee-Code je Grad."""
import httpx, collections
H="https://api.open-meteo.com"
V="temperature_2m,precipitation,rain,showers,snowfall,weather_code"
R={51,53,55,61,63,65,80,81,82}; G={95,96,99}; F={56,57,66,67}; S={71,73,75,77,85,86}
O=[("Zugspitze",47.42,10.98,2962),("Matterhorn",45.976,7.658,4478),("Grossglockner",47.074,12.694,3798),("Monte Cinto",42.38,8.945,2706),("Kebnekaise",67.90,18.52,2097),("Everest",27.988,86.925,8848),("Denali",63.07,-151.0,6190),("Kilimanjaro",-3.07,37.35,5895),
("Geiranger",62.10,7.21,10),("Flam",60.86,7.11,5),("Heiligenblut",47.04,12.84,1288),("Lauterbrunnen",46.59,7.91,800),("Muenster",51.96,7.63,60),
("Winnipeg",49.9,-97.1,240),("Ottawa",45.4,-75.7,70),("Minsk",53.9,27.6,220),("Moskau",55.75,37.6,150),("Oslo",59.9,10.75,20),("Wien",48.2,16.37,170),("Warschau",52.2,21.0,110),("Harbin",45.8,126.6,140),("St Johns",47.56,-52.7,50),("Tromso",69.65,18.95,10),("Yakutsk",62.0,129.7,100),("Fairbanks",64.8,-147.7,136)]
E=[("/v1/meteofrance",38,53,-8,10),("/v1/dwd-icon",29,71,-24,45),("/v1/metno",53,72,3,35),("/v1/ecmwf",-90,90,-180,180)]
hist=collections.defaultdict(collections.Counter)
for n,la,lo,el in O:
  for e,a,b,c,d in E:
    if not(a<=la<=b and c<=lo<=d): continue
    res=[]
    for lab,ev in (("Ort",el),("Gitter","nan")):
      try: j=httpx.get(H+e,params=dict(latitude=la,longitude=lo,elevation=ev,hourly=V,past_days=31,forecast_days=7,timezone="UTC"),timeout=60).json(); h=j["hourly"]
      except Exception as x: print(n,e,lab,"ERR",x); res.append(None); continue
      z=[(t,w,p) for t,w,p in zip(h["temperature_2m"],h["weather_code"],h["precipitation"]) if t is not None and p and w is not None]
      res.append((j.get("elevation"),[q for q in z if q[1] in R|G and q[0]<-2],[q for q in z if q[1] in S and q[0]>=5],min((q[0] for q in z if q[1] in R|G),default=None),max((q[0] for q in z if q[1] in S),default=None)))
      if lab=="Ort":
        for t,w,p in z:
          hist["R" if w in R else "G" if w in G else "F" if w in F else "S" if w in S else "-"][round(t)]+=1
    for lab,r in zip(("Ort","Gitter"),res):
      if r: print(f"{n:14}{e:16}{lab:7} Hoehe {r[0]} Regen<-2: {len(r[1]):3} (max mm {max((q[2] for q in r[1]),default=0)}) Schnee>=5: {len(r[2]):3} kaeltester Regen {r[3]} waermster Schnee {r[4]}")
for k,c in hist.items(): print(k,sorted(c.items()))
