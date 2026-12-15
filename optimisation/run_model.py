
import get_data 
import preprocessing as prep
import outputs 
import model as mdl
import solver as slv
from time import perf_counter
from pathlib import Path
import topology as topo

PROJECT_ROOT = Path(__file__).resolve().parent.parent

def main():
    #import config data
    config = get_data.load_config(PROJECT_ROOT / "config" / "model_config.json" )
    outputs.output_config(config)

    #import data and construct stations / edges
    network_data=get_data.build_network_data(PROJECT_ROOT / config.filepaths["Station_pair_json_path"], PROJECT_ROOT /config.filepaths["Potential_stations_json_path"], operator=config.operator)
    if config.output["write_station_json"]: outputs.print_station_pairs(network_data.station_pairs, network_data.edges, network_data.stations, PROJECT_ROOT /config.filepaths["Station_pair_json_path"])

    #an adjacent pair of stations may be at most X nominal station spacings apart
    maximum_distance_apart = ( config.geometry["max_distance_multiplier"] * network_data.target_spacing)
    if config.output["write_location_json"]:
        outputs.print_potential_locations(PROJECT_ROOT /config.filepaths["Potential_stations_json_path"], network_data.locations,maximum_distance_apart)
    #Check topology
    if config.preprocessing.get("check_planarity", False):
        is_planar, certificate = (topo.check_network_planarity(network_data.stations, network_data.edges))
        outputs.print_planarity_results(is_planar,certificate)
        if (not is_planar and config.constraints["crossing_generation"] and config.constraints.get("crossing_mode", "hard") == "hard"):
            print("WARNING: The station network is non-planar. A crossing-free planar embedding is impossible.")
        
    #prepared_data=prep.preprocess(config, network_data)
    # Preprocess
    start_time = perf_counter()
    prepared_data = prep.preprocess(config, network_data)
    print(f"Preprocessing time: " f"{perf_counter() - start_time:.3f}s")
    outputs.print_preprocessing_diagnostics(prepared_data)    
    
    # Build model    
    start_time = perf_counter()
    placement_model = mdl.build_model(prepared_data, config)
    print(f"Model construction time: " f"{perf_counter() - start_time:.3f}s")
    print("NVARS:", placement_model.nvariables())
    print("NCONSTRAINTS:", placement_model.nconstraints())

    # Optional model export
    if config.output["write_mps"]:
        outputs.output_mps(placement_model, PROJECT_ROOT / config.filepaths["MPS_path"])
        
    # Solve model
    solve_data = slv.solve_model(placement_model, prepared_data, config)
    
    # Report results
    if config.output["write_results"]:
        outputs.print_solve_summary(solve_data)
    # Save best discovered layout
    if solve_data.best_solution is not None:
        outputs.output_assignments(solve_data.best_solution.assignments, PROJECT_ROOT / config.filepaths["Assignment_path"])
       
        # Load network data
        # Preprocess
        # Build model
        # Solve
        # Output results
    
if __name__ == "__main__":
    main()

