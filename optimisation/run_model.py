
import get_data 
import preprocessing as prep
import outputs 
import model as mdl
import solver as slv

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

def main():
    #import config data
    config = get_data.load_config(PROJECT_ROOT / "config" / "model_config.json" )

    #import data and construct stations / edges
    network_data=get_data.build_network_data(PROJECT_ROOT / config.filepaths["Station_pair_json_path"], PROJECT_ROOT /config.filepaths["Potential_stations_json_path"], operator=config.operator)
    if config.output["write_station_json"]: outputs.print_station_pairs(network_data.station_pairs, network_data.edges, network_data.stations, PROJECT_ROOT /config.filepaths["Station_pair_json_path"])

    #an adjacent pair of stations may be at most X nominal station spacings apart
    maximum_distance_apart = ( config.geometry["max_distance_multiplier"] * network_data.target_spacing)
    if config.output["write_location_json"]:outputs.print_potential_locations(PROJECT_ROOT /config.filepaths["Potential_stations_json_path"], network_data.locations,maximum_distance_apart)
    prepared_data=prep.preprocess(config, network_data)
    
    # Build model
    placement_model = mdl.build_model(prepared_data, config)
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

