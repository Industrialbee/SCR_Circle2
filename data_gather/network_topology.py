import csv
from pathlib import Path

def load_csv_map(filestr: str) ->list[dict]:
    with open(filestr, 'r', newline="", encoding="utf-8-sig") as infile:
        return list(csv.DictReader(infile, delimiter="|"))

def validate_calling_type(routelist: list):
    #Calling type must be X or P.
    valid_calling=["X","P"]
    valid=True
    for station in routelist:
        if any(C in station["CallingType"] for C in valid_calling)==False:
            valid=False
            break
    return valid

def validate_positive_route_id(routelist:list):
    #Sequence numbers must be positive integers.
    for station in routelist:
        if station["RouteCtr"]<=0:
            return False
    return True

def validate_unique_sequence(routelist:list):
    #Sequence numbers must be unique within a route.
    Seq=set()
    for station in routelist:
        Seq.add(station["RouteCtr"])
    if len(Seq) > len(set(Seq)):
        return False
    return True

def validate_non_blank_stations(routelist:list):
    #Station names must not be blank.
    for station in routelist:
        if station["Station"]=="":
            return False
    return True

def validate_min_2_stations(routelist:list):
    #There must be at least two calling-station visits.
    if len(routelist)<=2:
        return False
    return True

def validate_end_points(routelist:list):
    #The route must start and end at a calling station.
    if routelist[0]["CallingType"] !="X" or routelist[-1]["CallingType"] !="X":
        return False
    return True

def validate_route(routelist: list):
    if validate_calling_type(routelist)==False:
        return False
    if validate_positive_route_id(routelist)==False:
        return False
    if validate_unique_sequence(routelist)==False:
        return False
    if validate_non_blank_stations(routelist)==False:
        return False
    if validate_min_2_stations(routelist)==False:
        return False
    if validate_end_points(routelist)==False:
        return False
        
def find_stations_on_route(maplist:list, routeID:str) ->list[dict]:
    routelist=[]
    for row in maplist:
        if routeID in row: #if routeID in route        
            if row[routeID]!= "":
                routestr = row[routeID].strip()
                if not routestr:
                    continue
                for entry in routestr.split(","):
                    entry = entry.strip()
                    routedict = {
                        "Station": row["Station"].strip(),
                        "CallingType": entry[0],
                        "RouteCtr": int(entry[1:])
                    }
                    routelist.append(routedict)
                    if validate_route(routelist)==False:
                        break
    return sorted(routelist, key=lambda d: d['RouteCtr'])
    
def load_map(filestr:str, operator:str)->list[dict]:
    csvmap=load_csv_map(filestr)
    routedetails=[]
    for routeID in list(csvmap[0].keys()):
        if routeID != "Station": #fix for case
            routedetails.append({"Operator":operator, "RouteID":routeID, "Stations":find_stations_on_route(csvmap,routeID)})
    return routedetails

def load_network(operators_file: Path) -> list[dict]:
    operators = load_csv_map(operators_file)
    network = []
    for operator in operators:
        mapping_file = (operators_file.parent / operator["MappingFile"])
        operator_routes = load_map(mapping_file, operator["Operator"])
        network.extend(operator_routes)
    return network

if __name__ == "__main__":
    data_dir = Path(__file__).resolve().parent
    network = load_network(data_dir / "operators.csv")
    print(f"Loaded {len(network)} routes")
