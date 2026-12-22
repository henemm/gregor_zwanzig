import json,render
N=lambda n,i: json.load(open(f"nachrichten/{n}.json"))[i]["html"]
sp=[("Viele Werte, DE (zu)","So kommt sie an. Die Überschrift 3-Tages-Ausblick ist unsichtbar.",[N("poklon",0),N("poklon",1)],False),
("Viele Werte, DE (offen)","Beide Zitatteile aufgeklappt.",[N("poklon",1)],True),
("Viele Werte, EN","Es bleiben drei Stundenwerte, sogar Regen fehlt.",[N("poklon_en",1)],False),
("Gewitterlage","15 gleiche Zeilen, 7 Spalten fehlen.",[N("gewitter",1)],False),
("Standardvorlage","",[N("wenig",1)],True),
("Langer Ortsname","",[N("warn",0),N("warn",3)],False),
("Amtliche Warnung","",[N("warn",2)],True)]
open("heute.html","w").write(render.seite(sp,"hell"))
sp=[("Schmal (375 pt)","iPhone SE/mini",[N("gewitter",1)],False)]
open("heute375.html","w").write(render.seite(sp,"dunkel",375))
open("quer.html","w").write(render.seite([("Querformat (852 pt)","",[N("poklon",1)],True)],"hell",700))
