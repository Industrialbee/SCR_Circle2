import csv

def load_csv_map(filestr: str) ->list[dict]:
    with open(filestr, 'r', newline='') as infile:
        reader = csv.DictReader(infile, delimiter="|")
#        for row in reader:
#            print(row)
        return list(csv.DictReader(infile, delimiter="|"))

def find_stations_on_route(maplist:list, routeID:str) ->list[dict]:
    routelist=[]
    for row in maplist:
        if routeID in row: #if routeID in route        
            if row[routeID]!= "":
                routestr=row[routeID]
                while routestr.find(",")>0:
                    routedict={}
                    routedict["Station"]=row["Station"]
                    ptr=routestr.find(",")                    
                    routedict["CallingType"]=routestr[0:1]
                    routedict["RouteCtr"]=int(routestr[1:ptr])
                    routelist.append(routedict)
                    routestr=routestr[ptr+1:]
                else:                    
                    routedict={}
                    routedict["Station"]=row["Station"]
                    routedict["CallingType"]=routestr[0:1]
                    routedict["RouteCtr"]=int(routestr[1:])
                    routelist.append(routedict)
    routelist = sorted(routelist, key=lambda d: d['RouteCtr'])    
    return routelist
                
    
def load_map(filestr:str, operator:str)->list[dict]:
    csvmap=load_csv_map(filestr)
    routedetails=[]
    for routeID in list(csvmap[0].keys()):
        if routeID != "Station": #fix for case
            routedetails.append({"Operator":operator, "RouteID":routeID, "Stations":find_stations_on_route(csvmap,routeID)})
    print(routedetails)
    return routedetails
    
airlink=load_map("Airlink_manual mapping.csv","Airlink")
print(len(airlink))
