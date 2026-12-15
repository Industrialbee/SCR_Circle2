import pyomo.environ as pyo

def add_sets(model, prepared_data):
    model.STATIONS = pyo.Set(initialize=prepared_data.stations, ordered=True)
    model.LOCATIONS = pyo.Set(initialize=prepared_data.location_names, ordered=True)
    model.EDGES = pyo.Set(dimen=2, initialize=prepared_data.edges, ordered=True)
    model.STATION_LOCATIONS = pyo.Set(dimen=2, initialize=prepared_data.valid_station_locations)
    model.Z_INDEX = pyo.Set(dimen=4, initialize=prepared_data.valid_z)
    model.Z_START_INDEX = pyo.Set(dimen=3, initialize=prepared_data.z_start_indices)
    model.Z_END_INDEX = pyo.Set(dimen=3, initialize=prepared_data.z_end_indices)

def add_variables(model):
    model.x = pyo.Var(model.STATION_LOCATIONS, within=pyo.Binary)
    model.y = pyo.Var(model.LOCATIONS, bounds=(0, 1))
    #model.z = pyo.Var(model.Z_INDEX, within=pyo.Binary)
    model.z = pyo.Var(model.Z_INDEX, bounds=(0,1))

def add_core_constraints(model, prepared_data):
    # One location per station
    #A location can only have one station (or be empty)
    def one_location_per_station_rule(model, station):
        return sum(model.x[station, location] for location in prepared_data.x_locations_by_station[station]) == 1

    # Location occupancy
    def location_occupancy_rule(model, location):
    #A location can only have one station (or be empty)
        eligible_stations = (prepared_data.x_stations_by_location[location])
        return model.y[location] == sum(model.x[station, location] for station in eligible_stations)

    # Edge start location
    def edge_start_location_rule(model, station1, station2, location1):
        # If station1 of an edge is assigned to location1, exactly one z variable for that edge must start at location1.
        valid_end_locations = (prepared_data.z_outgoing.get((station1, station2, location1), []))
        return sum(
            model.z[station1, station2, location1, location2]
            for location2 in valid_end_locations
        ) == model.x[station1, location1]

    # Edge end location
    def edge_end_location_rule(model, station1, station2, location2):
        # If station2 of an edge is assigned to location2, exactly one z variable for that edge must end at location2.
        valid_start_locations = (prepared_data.z_incoming.get((station1, station2, location2), []) )
        return sum(
            model.z[station1, station2, location1, location2]
            for location1 in valid_start_locations
        ) == model.x[station2, location2]

    # Attach constraints to model
    model.one_location_per_station = pyo.Constraint(model.STATIONS, rule=one_location_per_station_rule )
    model.location_occupancy = pyo.Constraint(model.LOCATIONS, rule=location_occupancy_rule)
    model.edge_start_location = pyo.Constraint(model.Z_START_INDEX, rule=edge_start_location_rule)
    model.edge_end_location = pyo.Constraint(model.Z_END_INDEX, rule=edge_end_location_rule)

def add_blocking_constraints(model, prepared_data):
    model.BLOCKING_INDEX = pyo.Set(dimen=4, initialize=prepared_data.blocking_constraints)
    
    def blocking_location_rule(model, station1, station2, location1, location2):
        #Blocking locations + at most one station occupying a location can't be more than 1
        blockers = prepared_data.blocking_locations[(location1, location2)]
        return (
            sum(model.y[blocker] for blocker in blockers)
            <= len(blockers) * (1 - model.z[station1, station2,location1, location2])
        )

    model.blocking_location = pyo.Constraint(model.BLOCKING_INDEX,rule=blocking_location_rule)

def add_key_station_constraint(model, prepared_data):
    #"Key station" constraint - fixes this station to smallest theta, not smallest ring) - reduces rotational freedom of model 
    key_station = prepared_data.key_station
    eligible_locations = (prepared_data.x_locations_by_station[key_station])

    valid_reference_locations = [location for location in prepared_data.reference_locations  if location in eligible_locations]

    model.key_station_reference = pyo.Constraint(
        expr=sum(
            model.x[key_station, location]
            for location in valid_reference_locations
        ) == 1
    )

def add_physical_link_components(model, prepared_data):
    model.PHYSICAL_LINKS = pyo.Set(dimen=2,   initialize=sorted(prepared_data.physical_links) )
    model.w = pyo.Var(model.PHYSICAL_LINKS, bounds=(0, 1))

    def physical_link_usage_rule(model, location1, location2):
        z_indices = prepared_data.z_by_physical_link[(location1, location2)]
        return model.w[location1, location2] == sum(model.z[z_index] for z_index in z_indices)

    model.physical_link_usage = pyo.Constraint(model.PHYSICAL_LINKS, rule=physical_link_usage_rule)

def add_physical_blocking_constraints(model, prepared_data):
    model.BLOCKING_INDEX = pyo.Set(dimen=2, initialize=prepared_data.blocking_constraints)
    
    def blocking_location_rule(model, location1, location2):
        blockers = prepared_data.blocking_locations[(location1, location2)]
        return ( sum(model.y[blocker] for blocker in blockers) <= len(blockers) * (1 - model.w[location1, location2]))

    model.blocking_location = pyo.Constraint( model.BLOCKING_INDEX,rule=blocking_location_rule)

def add_individual_blocking_constraints(model, prepared_data):
    blocking_indices = [
        (l1, l2, blocker)
        for l1, l2 in prepared_data.blocking_constraints
        for blocker in prepared_data.blocking_locations[(l1, l2)]
    ]
    model.BLOCKING_INDEX = pyo.Set(dimen=3, initialize=blocking_indices)
    
    def blocking_location_rule(model, location1, location2, blocker):
        return (model.y[blocker] + model.w[location1, location2] <= 1)

    model.blocking_location = pyo.Constraint(model.BLOCKING_INDEX, rule=blocking_location_rule)

def add_physical_link_endpoint_constraints(model):
    def physical_link_start_rule(model, location1, location2):
        return (model.w[location1, location2] <= model.y[location1])

    def physical_link_end_rule(model, location1, location2):
        return (model.w[location1, location2] <= model.y[location2])

    model.physical_link_start = pyo.Constraint(model.PHYSICAL_LINKS, rule=physical_link_start_rule )
    model.physical_link_end = pyo.Constraint(model.PHYSICAL_LINKS, rule=physical_link_end_rule)

def add_optional_constraints(model, prepared_data, config):
    use_blocking = config.constraints["same_ring_blocking"]
    blocking_by_link = (use_blocking and config.constraints.get("blocking_by_physical_link", False))
    use_crossings = config.constraints["crossing_generation"]
    use_endpoint_inequalities = config.constraints.get("physical_link_endpoint_inequalities", False)

    # Shared physical-link components
    if (use_crossings or blocking_by_link or use_endpoint_inequalities):
        add_physical_link_components(model, prepared_data)

    # Blocking constraints
    if use_blocking:
        if blocking_by_link:
            if config.constraints.get("individual_blocking_constraints",False):
                add_individual_blocking_constraints(model, prepared_data)
            else:
                add_physical_blocking_constraints(model, prepared_data)
        else:
            add_blocking_constraints(model, prepared_data)
    # Key station restriction
    if config.constraints["key_station_symmetry"]:
        add_key_station_constraint(model, prepared_data)
    # Physical-link endpoint inequalities
    if use_endpoint_inequalities:
            add_physical_link_endpoint_constraints(model)
    # Crossing constraint generation
    if use_crossings:
        add_crossing_components(model, config)

def add_objective(model, prepared_data, config):
    objective_type = config.objective["type"]
    model.distance = pyo.Expression(expr=sum(prepared_data.location_pair_distances[(l1, l2)] * model.z[s1, s2, l1, l2] for s1, s2, l1, l2 in model.Z_INDEX))
    model.radial_squared = pyo.Expression(expr=sum(prepared_data.location_lookup[location]["Radius"] ** 2* model.y[location] for location in model.LOCATIONS))
    if objective_type == "distance":
        base_expr = model.distance
    elif objective_type == "radial_squared":
        base_expr = model.radial_squared
    else:
        raise ValueError(f"Unknown objective: {objective_type}")
    model.base_objective = pyo.Expression(expr=base_expr)
    model.objective = pyo.Objective(expr=model.base_objective, sense=pyo.minimize)
    if hasattr(model, "crossing_indicators"):
        crossing_penalty = float(config.objective.get("crossing_penalty", 20.0))
        if crossing_penalty <= 0:
            raise ValueError("Crossing penalty must be positive")
        model.crossing_penalty = pyo.Param(initialize=crossing_penalty)

def add_crossing_components(model, config):
    crossing_mode = config.constraints.get("crossing_mode", "hard")
    if crossing_mode not in ("hard", "soft"):
        raise ValueError(f"Unknown crossing mode: {crossing_mode}")
    model.crossing_links = pyo.ConstraintList()
    if crossing_mode == "soft":
        model.crossing_indicators = pyo.VarList(bounds=(0, 1))

def fix_stations_outside_neighbourhood(model, assignments, movable_stations):
    assigned_locations = {row["Station"]: row["Location"] for row in assignments}
    for station, location in model.STATION_LOCATIONS:
        if station not in movable_stations:
            assigned = int(location == assigned_locations[station])
            model.x[station, location].fix(assigned)
        else:
            model.x[station, location].unfix()

def build_model(prepared_data, config):
    model = pyo.ConcreteModel(name="Station placement")
    add_sets(model, prepared_data)
    add_variables(model)
    add_core_constraints(model, prepared_data)
    add_optional_constraints(model, prepared_data, config)
    add_objective(model, prepared_data,config)

    return model
