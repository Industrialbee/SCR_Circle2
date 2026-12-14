import geometry as geo
from dataclasses import dataclass

@dataclass(frozen=True)
class PlacementData:
    stations:list
    edges:list
    location_names:list
    location_lookup:dict
    valid_station_locations:list
    valid_z:list
    x_locations_by_station:dict
    x_stations_by_location:dict
    z_outgoing:dict
    z_incoming:dict
    blocking_locations:dict
    blocking_constraints:list
    location_pair_distances:dict
    reference_locations:list    
    key_station: str | None
    physical_links:set
    z_by_physical_link:dict
    z_start_indices:list
    z_end_indices:list
    
def get_key_station(edges, mode="degree", key_station=None):
    #If key_station not already defined by user then find statoin with highest degree of connections
    if mode == "manual":
        if key_station is None:
            raise ValueError("manual_station must be supplied in manual mode")
        return key_station
    elif mode == "degree":
        degree = {}
        for station1, station2 in edges:
            degree[station1] = degree.get(station1, 0) + 1
            degree[station2] = degree.get(station2, 0) + 1
        return max( degree, key=lambda station: (degree[station], station))
    else:
        raise ValueError(f"Unknown key station mode: {mode}")

def get_station_neighbours(stations, edges):
    #find list of stations that are connected to station
    station_neighbours = {station: set() for station in stations}
    for station1, station2 in edges:
        station_neighbours[station1].add(station2)
        station_neighbours[station2].add(station1)
    return station_neighbours

def get_valid_location_pairs(potential_locations, target_spacing, max_distance_multiplier, max_ring_difference):
    #get valid potential_locations. rather than compare every location (n^2), restrict to those in proximity
    valid_pairs = []
    maximum_distance = (target_spacing * max_distance_multiplier)
    for location1 in potential_locations:
        for location2 in potential_locations:
            if geo.check_valid_location(location1, location2, maximum_distance, max_ring_difference)==True:
                valid_pairs.append((location1["Location"],location2["Location"]))
    return valid_pairs

def check_feasible_location(station, location, station_degree, location_neighbour_count):
    #for station, check if number of reachable potential_locations >= number of connecting stations    
    return (location_neighbour_count[location] >= station_degree[station] )

def get_valid_station_locations(stations, potential_locations, station_degree, location_neighbour_count,use_degree_feasibility=True):
    valid_station_locations = []
    for station in stations:
        for location in potential_locations:
            if (use_degree_feasibility and not check_feasible_location(station, location, station_degree, location_neighbour_count)):
                continue
            valid_station_locations.append((station, location))
    return valid_station_locations

def check_common_neighbours_count(station1, station2,location1, location2,station_neighbours,location_neighbours):
    #check if there are at least as many valid potential_locations reachable from both location1 and location2 as there are stations connected to station1 and station2
    common_stations = (station_neighbours[station1] & station_neighbours[station2] )
    common_locations = (location_neighbours[location1] & location_neighbours[location2] )
    return (len(common_locations) >= len(common_stations))

def check_combined_neighbour_capacity(station1, station2, location1, location2, station_neighbours, location_neighbours):
    required_neighbours = (station_neighbours[station1] | station_neighbours[station2] ) - {station1, station2}
    available_locations = (location_neighbours[location1] | location_neighbours[location2]  ) - {location1, location2}
    return (len(available_locations)>= len(required_neighbours)  )

def get_valid_z_indices(edges, valid_location_pairs, x_locations_by_station, station_neighbours, location_neighbours, use_common_neighbour=True, use_combined_neighbour_capacity=True
):
    valid_z = []
    for station1, station2 in edges:
        for location1, location2 in valid_location_pairs:
            if location1 not in x_locations_by_station[station1]:
                continue
            if location2 not in x_locations_by_station[station2]:
                continue
            if (use_common_neighbour and not check_common_neighbours_count(station1, station2, location1, location2, station_neighbours, location_neighbours)):
                continue
            if (use_combined_neighbour_capacity and not check_combined_neighbour_capacity(station1, station2, location1, location2, station_neighbours, location_neighbours)):
                continue
            valid_z.append((station1, station2, location1, location2))
    return valid_z

def prune_unsupported_assignments(valid_station_locations, valid_z, edges):
    iteration = 0
    while True:
        iteration += 1
        # 1. Identify locations supported by each edge
        start_support = {edge: set() for edge in edges}
        end_support = {edge: set() for edge in edges}
        for s1, s2, l1, l2 in valid_z:
            start_support[(s1, s2)].add(l1)
            end_support[(s1, s2)].add(l2)
        
        # 2. Construct current station domains
        eligible_locations = {}
        for station, location in valid_station_locations:
            eligible_locations.setdefault(station, set()).add(location)

        # 3. Restrict each station's domain to locations
        # supported by every incident edge
        for s1, s2 in edges:
            eligible_locations[s1].intersection_update(start_support[(s1, s2)])
            eligible_locations[s2].intersection_update(end_support[(s1, s2)])
        
        # 4. Remove unsupported x indices
        new_valid_x = [
            (station, location)
            for station, location
            in valid_station_locations
            if location in eligible_locations[station]
        ]

        # 5. Remove unsupported z indices
        new_valid_z = [
            (s1, s2, l1, l2)
            for s1, s2, l1, l2 in valid_z
            if (l1 in eligible_locations[s1] and l2 in eligible_locations[s2])
        ]

        # 6. Measure reduction
        removed_x = (len(valid_station_locations) - len(new_valid_x))
        removed_z = (len(valid_z) - len(new_valid_z))
        print(f"Eligibility pruning pass {iteration}: " f"{removed_x:,} x and " f"{removed_z:,} z indices removed")

        # 7. Detect infeasibility early
        for station, locations in eligible_locations.items():
            if not locations:
                raise ValueError("Eligibility pruning found no " f"supported locations for {station}"                )

        # 8. Update the candidate sets
        valid_station_locations = new_valid_x
        valid_z = new_valid_z
        
        # 9. Stop when no further reductions are possible
        if removed_x == 0 and removed_z == 0:
            break

    return valid_station_locations, valid_z

def build_location_graph(potential_locations, geometry_config):
    locations = potential_locations["Locations"]
    location_lookup = {row["Location"]: row for row in locations}
    location_names = list(location_lookup)
    valid_location_pairs = get_valid_location_pairs(
        locations,
        potential_locations["TargetSpacing"],
        geometry_config["max_distance_multiplier"],
        geometry_config["max_ring_difference"]
    )
    location_neighbours = {location: set() for location in location_names}
    for location1, location2 in valid_location_pairs:
        location_neighbours[location1].add(location2)
    location_neighbour_count = {location: len(neighbours) for location, neighbours in location_neighbours.items()}
    location_pair_distances = {(l1, l2): geo.location_pair_distance( location_lookup[l1], location_lookup[l2]) for l1, l2 in valid_location_pairs}
    return {
        "location_names": location_names,
        "location_lookup": location_lookup,
        "valid_location_pairs": valid_location_pairs,
        "location_neighbours": location_neighbours,
        "location_neighbour_count": location_neighbour_count,
        "location_pair_distances": location_pair_distances
    }
    
def build_x_lookups(stations, location_names, valid_station_locations):
    x_locations_by_station = {station: set() for station in stations}
    x_stations_by_location = {location: set() for location in location_names}

    for station, location in valid_station_locations:
        x_locations_by_station[station].add(location)
        x_stations_by_location[location].add(station)
    return (x_locations_by_station, x_stations_by_location)

def build_z_lookups(valid_z):
    z_outgoing = {}
    z_incoming = {}
    for s1, s2, l1, l2 in valid_z:
        z_outgoing.setdefault((s1, s2, l1), []).append(l2) 
        z_incoming.setdefault((s1, s2, l2), []).append(l1)
    return z_outgoing, z_incoming

def build_z_constraint_indices(edges, x_locations_by_station):
    z_start_indices = []
    z_end_indices = []
    for s1, s2 in edges:
        for l1 in x_locations_by_station[s1]: 
            z_start_indices.append((s1, s2, l1))
        for l2 in x_locations_by_station[s2]:
            z_end_indices.append((s1, s2, l2))
    return z_start_indices, z_end_indices

def prepare_blocking_constraints(valid_location_pairs, valid_z, location_lookup, ring_locations):
    blocking_locations = {(l1, l2): geo.get_blocking_locations(l1, l2, location_lookup, ring_locations) for l1, l2 in valid_location_pairs}
    blocking_constraints = [(s1, s2, l1, l2) for s1, s2, l1, l2 in valid_z if blocking_locations[(l1, l2)]]
    return (blocking_locations, blocking_constraints)

def prepare_physical_blocking_constraints(physical_links, location_lookup, ring_locations):
    blocking_locations = {}
    for l1, l2 in sorted(physical_links):
        blockers = geo.get_blocking_locations(l1, l2, location_lookup, ring_locations)
        if blockers:
            blocking_locations[(l1, l2)] = blockers
    blocking_constraints = list(blocking_locations)
    return blocking_locations, blocking_constraints
    
def build_physical_links(valid_z):
    z_by_physical_link = {}
    for s1, s2, l1, l2 in valid_z:
        link = geo.physical_link(l1, l2)
        z_by_physical_link.setdefault(link, []).append((s1, s2, l1, l2))
    physical_links = set(z_by_physical_link)
    return physical_links, z_by_physical_link

def validate_placement_data(prepared_data, config):
    for station in prepared_data.stations:
        if not prepared_data.x_locations_by_station[station]:
            raise ValueError(f"No eligible locations for station: {station}")
    supported_edges = {(s1, s2) for s1, s2, l1, l2 in prepared_data.valid_z}
    unsupported_edges = (set(prepared_data.edges) - supported_edges)
    if unsupported_edges:
        raise ValueError(f"No valid placements for edges: " f"{unsupported_edges}")
    if config.constraints["key_station_symmetry"]:
        key_station = prepared_data.key_station
        eligible = prepared_data.x_locations_by_station.get(key_station, set())
        reference = set(prepared_data.reference_locations)
        if not eligible & reference:
            raise ValueError(f"No valid reference location " f"for {key_station}")

def prune_key_station_locations(valid_station_locations, key_station, reference_locations):
    reference_set = set(reference_locations)
    #return [(station, location) for station, location in valid_station_locations if (station != key_stationor location in reference_set)]
    return [
    (station, location)
    for station, location in valid_station_locations
    if (station != key_station or location in reference_set )
    ]

def limit_potential_max_ring(potential_locations, config):
    #return [loc for loc in potential_locations["Locations"] if  loc['Ring']<=config.preprocessing['max_usable_ring']]
    return {**potential_locations, "Locations": [loc for loc in potential_locations["Locations"] if loc.get("Ring", 0) <= config.preprocessing["max_usable_ring"]]}
    
def preprocess(config, network_data):
    #potential_locations = network_data.locations
    #print("len network_data.locations: ",len(network_data.locations))
    potential_locations = limit_potential_max_ring(network_data.locations, config)
    #print("Potential Location type: ", type(potential_locations)) 
    print("Potential Locations within Max_Ring: ", len(potential_locations["Locations"])) 
    stations = network_data.stations
    edges = network_data.edges
    
    # 1. Construct location graph
    location_graph = build_location_graph(potential_locations,  config.geometry)
    location_names = location_graph["location_names"]
    location_lookup = location_graph["location_lookup"]
    valid_location_pairs = location_graph["valid_location_pairs"]
    location_neighbours = location_graph["location_neighbours"]
    location_neighbour_count = location_graph["location_neighbour_count"]
    location_pair_distances = location_graph["location_pair_distances"]

    # 2. Construct station graph
    station_neighbours = get_station_neighbours(stations, edges)    
    station_degree = {station: len(neighbours) for station, neighbours in station_neighbours.items()}
    # 3. Generate x indices and lookups
    # 3a. Select key station and reference locations
    key_station = None
    reference_locations = []
    if config.constraints["key_station_symmetry"]:
        key_station = get_key_station(edges, mode=config.symmetry["key_station_mode"], key_station=config.symmetry["key_station"])
        reference_locations = geo.get_reference_locations(potential_locations["Locations"])
    print("Key station:", key_station)
    print("Reference locations:", reference_locations)
    
    # 3b. Generate eligible x indices
    valid_station_locations = get_valid_station_locations(stations, location_names, station_degree, location_neighbour_count, config.preprocessing["degree_feasibility"])
    
    # 3c. Apply early key-station pruning
    if (config.constraints["key_station_symmetry"] and config.preprocessing.get("early_key_station_pruning", False)):
        original_count = len(valid_station_locations)
        valid_station_locations = (prune_key_station_locations(valid_station_locations, key_station, reference_locations))        
        print("Key station x indices removed:", original_count - len(valid_station_locations) )
        
    # 3d. Generate x lookup dictionaries
    x_locations_by_station, x_stations_by_location = (build_x_lookups(stations, location_names, valid_station_locations ))


    # 4. Generate z indices and lookups
    # 4a. Generate initial z indices
    valid_z = get_valid_z_indices(
        edges, valid_location_pairs, x_locations_by_station, station_neighbours, location_neighbours,
        use_common_neighbour=config.preprocessing["common_neighbour"],
        use_combined_neighbour_capacity=config.preprocessing["combined_neighbour_capacity"]
    )
    
    # 4b. Iterative eligibility pruning
    if config.preprocessing.get("iterative_eligibility_pruning", False):
        initial_x_count = len(valid_station_locations)
        initial_z_count = len(valid_z)
        valid_station_locations, valid_z = (prune_unsupported_assignments(valid_station_locations,valid_z,edges))
        print("Total unsupported x indices removed:", initial_x_count - len(valid_station_locations))
        print("Total unsupported z indices removed:", initial_z_count - len(valid_z))

        # Rebuild x lookups using the reduced domains
        x_locations_by_station, x_stations_by_location = (build_x_lookups(stations, location_names, valid_station_locations))
    
    # 4c. Generate final z lookups
    z_outgoing, z_incoming = build_z_lookups(valid_z)
    z_start_indices, z_end_indices = (build_z_constraint_indices(edges, x_locations_by_station))

    # 5. Prepare optional constraints
    use_blocking = config.constraints["same_ring_blocking"]
    blocking_by_link = (use_blocking and config.constraints.get("blocking_by_physical_link", False ))
    use_crossings = config.constraints["crossing_generation"]
       
    # Physical links required by either constraint family
    physical_links = set()
    z_by_physical_link = {}
    use_endpoint_inequalities = config.constraints.get("physical_link_endpoint_inequalities", False)
    
    if (use_crossings or blocking_by_link or use_endpoint_inequalities):
        physical_links, z_by_physical_link = (build_physical_links(valid_z))
    
    # Prepare blocking constraints
    blocking_locations = {}
    blocking_constraints = []
    if use_blocking:
        ring_locations = geo.get_ring_locations(potential_locations["Locations"])
        if blocking_by_link:
            blocking_locations, blocking_constraints = (prepare_physical_blocking_constraints(physical_links,location_lookup,ring_locations))
        else:
            blocking_locations, blocking_constraints = (prepare_blocking_constraints(valid_location_pairs, valid_z, location_lookup, ring_locations ))
        print("Blocking locations:", len(blocking_locations))
        print("Blocking constraints:", len(blocking_constraints))
    
    
    # 6. Construct prepared data object
    prepared_data= PlacementData(
    stations=stations,edges=edges, 
    location_names=location_names, 
    location_lookup=location_lookup, 
    valid_station_locations=valid_station_locations, 
    valid_z=valid_z, 
    x_locations_by_station=x_locations_by_station, 
    x_stations_by_location=x_stations_by_location, 
    z_outgoing=z_outgoing ,
    z_incoming=z_incoming, 
    blocking_locations=blocking_locations, 
    blocking_constraints=blocking_constraints, 
    location_pair_distances=location_pair_distances, 
    reference_locations=reference_locations, 
    key_station=key_station, 
    physical_links=physical_links, 
    z_by_physical_link=z_by_physical_link, 
    z_start_indices=z_start_indices, 
    z_end_indices=z_end_indices)

    # 7. Validate and return
    validate_placement_data(prepared_data, config)
    return prepared_data

