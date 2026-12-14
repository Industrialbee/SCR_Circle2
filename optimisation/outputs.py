import json
from pathlib import Path
from dataclasses import asdict

def output_config(config):
    print("Model configuration:")
    print(json.dumps(asdict(config), indent=2))

def output_assignments(assignments, assignment_path):
    assignment_path = Path(assignment_path)
    assignment_path.parent.mkdir(parents=True, exist_ok=True)
    for row in assignments:
        print(row["Station"], "->", row["Location"] )
    with open(assignment_path, "w", encoding="utf-8") as f:
        json.dump(assignments, f, indent=2)
    print("Station assignments saved to:",assignment_path)
    
def print_station_pairs(station_pairs, edges, stations, Station_pair_json_path):    
    print("From station pairs file: ", Station_pair_json_path)
    print("Station pairs loaded: ", len(station_pairs))
    print("Station edges loaded: ", len(edges))
    print("Station names loaded: ", len(stations))

def print_potential_locations(Potential_stations_json_path,potential_locations,maximum_distance_apart):
    print("From potential locations file: ", Potential_stations_json_path)
    print("No of potential locations loaded: ", int(potential_locations["NoStations"]))
    print("Maximum distance between adjacent stations constraint: ", maximum_distance_apart)

def output_mps(model, mps_path):
    mps_path = Path(mps_path)
    mps_path.parent.mkdir(parents=True, exist_ok=True)
    model.write(str(mps_path), format="mps", io_options={ "symbolic_solver_labels": True})
    print("Model MPS file saved to:", mps_path)

def print_solve_summary(solve_data):
    print("Iterations:", solve_data.iterations)
    print("Termination:", solve_data.termination)
    print("Stop reason:", solve_data.stop_reason)
    print("Crossing constraints added:",solve_data.constraints_added)
    solution = solve_data.best_solution
    if solution is None:
        print("No feasible incumbent found.")
        return
    print("Best iteration:", solution.iteration)
    print("Best objective:", solution.objective_value)
    print("Best incumbent termination:", solution.termination)
    if solution.crossings is not None:
        print("Detected crossings:", len(solution.crossings))
        if solution.crossings:
            print("Diagnostic layout only: crossings remain.")
    print("Best MILP objective:", solution.objective_value)
    print("Best evaluated objective:", solution.evaluated_objective_value)
    print("Total track distance:", solution.distance)
    print("Squared radial distance:", solution.radial_squared)

def print_preprocessing_diagnostics(prepared_data):
    print("Valid x indices:", len(prepared_data.valid_station_locations))
    print("Valid z indices:", len(prepared_data.valid_z))
    print("Physical links:", len(prepared_data.physical_links))
    print("Blocking groups:", len(prepared_data.blocking_locations))

def print_planarity_results(is_planar, certificate):
    print("Network planar:", is_planar)
    if is_planar:
        print("A planar embedding exists for the abstract station network.")
    else:
        print("A crossing-free planar embedding is impossible.")
        print("Non-planar certificate stations: ", certificate.number_of_nodes())
        print("Non-planar certificate edges: ", certificate.number_of_edges())
        print("Non-planar subgraph:")
        for station1, station2 in sorted(tuple(sorted(edge)) for edge in certificate.edges()):
            print(f"  {station1} -- {station2}")

