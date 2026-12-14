import math
import pytest
import preprocessing as prep
from itertools import product
from get_data import ConfigData, NetworkData
import model as mdl
import math
import solver as slv
import pyomo.environ as pyo
from types import SimpleNamespace

def make_test_config(enabled=True):
    return ConfigData(
        operator="Test",
        geometry={"max_distance_multiplier": 2.0, "max_ring_difference": 1},
        filepaths={},
        preprocessing={"degree_feasibility": enabled, "common_neighbour": enabled, "combined_neighbour_capacity": enabled, "max_usable_ring": 4 },
        constraints={"same_ring_blocking": enabled, "key_station_symmetry": enabled, "crossing_generation": enabled},
        symmetry={"key_station_mode": "manual", "key_station": "A"},
        solver={},
        output={},
        objective={"type": "distance"}
    )

def make_test_network():
    #Simple network
    #2 stations, 1 edge
    #4 locations - equally located around a single of radius 10
    locations = [
        {"Location": "L1", "Ring": 1, "Slot": 0, "Theta": 0.0, "Radius": 10, "X": 10, "Y": 0},
        {"Location": "L2", "Ring": 1, "Slot": 1, "Theta": math.pi / 2, "Radius": 10, "X": 0, "Y": 10 },
        {"Location": "L3", "Ring": 1, "Slot": 2, "Theta": math.pi, "Radius": 10, "X": -10, "Y": 0},
        {"Location": "L4", "Ring": 1, "Slot": 3, "Theta": 3 * math.pi / 2, "Radius": 10, "X": 0, "Y": -10}
    ]
    return NetworkData(
        station_pairs=[{"Operator": "Test", "FirstStation": "A", "SecondStation": "B"}],
        edges=[("A", "B")],
        stations=["A", "B"],
        locations={"TargetSpacing": 10,"Locations": locations},
        target_spacing=10
    )

def test_preprocess_basic():
    # Arrange
    config = make_test_config(enabled=False)
    network_data = make_test_network()

    # Act
    prepared_data = prep.preprocess(config, network_data)

    # Assert
    assert isinstance(prepared_data, prep.PlacementData)

    assert len(prepared_data.stations) == 2
    assert len(prepared_data.edges) == 1
    assert len(prepared_data.location_names) == 4
    assert len(prepared_data.valid_station_locations) == 8
    assert len(prepared_data.valid_z) == 12
    assert len(prepared_data.z_start_indices) == 4
    assert len(prepared_data.z_end_indices) == 4

@pytest.mark.parametrize(
    "enabled",
    [
        pytest.param(True, id="all-enabled"),
        pytest.param(False, id="all-disabled")
    ]
)
def test_preprocess_optional_features(enabled):
    config = make_test_config(enabled)
    network_data = make_test_network()
    prepared_data = prep.preprocess(config, network_data)
    if enabled:
        assert prepared_data.key_station == "A"
        assert prepared_data.reference_locations == ["L1"]
        assert len(prepared_data.physical_links) == 6
        assert len(prepared_data.z_by_physical_link) == 6
        assert len(prepared_data.blocking_locations) == 12
    else:
        assert prepared_data.key_station is None
        assert prepared_data.reference_locations == []
        assert prepared_data.physical_links == set()
        assert prepared_data.z_by_physical_link == {}
        assert prepared_data.blocking_locations == {}
        assert prepared_data.blocking_constraints == []

@pytest.mark.parametrize(
    "degree, common, combined, blocking, symmetry, crossing", list(product([False, True], repeat=6)))
    
def test_all_constraint_combinations(degree, common, combined, blocking, symmetry, crossing):
    config = make_test_config(enabled=False)
    config.preprocessing["degree_feasibility"] = degree
    config.preprocessing["common_neighbour"] = common
    config.preprocessing["combined_neighbour_capacity"] = combined
    config.constraints["same_ring_blocking"] = blocking
    config.constraints["key_station_symmetry"] = symmetry
    config.constraints["crossing_generation"] = crossing

    network_data = make_test_network()
    prepared_data = prep.preprocess(config, network_data)

    assert len(prepared_data.valid_station_locations) == 8
    assert len(prepared_data.valid_z) == 12
    assert len(prepared_data.physical_links) == (6 if crossing else 0)
    assert prepared_data.key_station == ("A" if symmetry else None)
    assert len(prepared_data.blocking_locations) == (12 if blocking else 0)

def test_preprocess_index_consistency():
    config = make_test_config()
    network_data = make_test_network()
    prepared_data = prep.preprocess(config, network_data)
    valid_x = set(prepared_data.valid_station_locations)
    for s1, s2, l1, l2 in prepared_data.valid_z:
        assert (s1, l1) in valid_x
        assert (s2, l2) in valid_x

def test_model_construction():
    config = make_test_config(enabled=True)
    network_data = make_test_network()
    prepared_data = prep.preprocess(config, network_data)
    placement_model = mdl.build_model(prepared_data, config)

    assert len(placement_model.x) == 8
    assert len(placement_model.y) == 4
    assert len(placement_model.z) == 12
    assert len(placement_model.w) == 6

    assert len(placement_model.one_location_per_station) == 2
    assert len(placement_model.location_occupancy) == 4
    assert len(placement_model.edge_start_location) == 4
    assert len(placement_model.edge_end_location) == 4
    assert placement_model.nvariables() == 30
    assert placement_model.nconstraints() == 21

@pytest.mark.parametrize("enabled", [True, False])
def test_model_optional_components(enabled):
    config = make_test_config(enabled)
    network_data = make_test_network()
    prepared_data = prep.preprocess(config, network_data)
    placement_model = mdl.build_model(prepared_data, config)

    assert hasattr(placement_model, "blocking_location" ) == enabled
    assert hasattr(placement_model, "key_station_reference") == enabled
    assert hasattr(placement_model, "physical_link_usage") == enabled
    assert hasattr(placement_model, "crossing_links") == enabled
    assert hasattr(placement_model, "w") == enabled

def test_solve_small_network():
    config = make_test_config(enabled=True)    
    config.solver.update({
        "name": "appsi_highs",
        "time_limit": 10,
        "max_crossing_iterations": 3
    })
    network_data = make_test_network()
    prepared_data = prep.preprocess(config, network_data)
    placement_model = mdl.build_model(prepared_data, config)
    solve_data = slv.solve_model(placement_model, prepared_data, config)
    solution = solve_data.best_solution
    assert solution is not None
    assert solution.objective_value == pytest.approx(10 * math.sqrt(2))
    assert len(solution.assignments) == 2
    occupied_locations = {row["Location"] for row in solution.assignments}
    assert len(occupied_locations) == 2
    assert solution.crossings == []
    assert solve_data.iterations == 1
    assert solve_data.stop_reason == "no_crossings"

@pytest.mark.parametrize("early_pruning", [True, False])
def test_early_key_station_pruning(early_pruning):
    config = make_test_config(enabled=True)
    config.preprocessing["early_key_station_pruning"] = early_pruning
    prepared_data = prep.preprocess(config, make_test_network())
    if early_pruning:
        assert len(prepared_data.valid_station_locations) == 5
        assert len(prepared_data.valid_z) == 3
        assert prepared_data.x_locations_by_station["A"] == {"L1"}
    else:
        assert len(prepared_data.valid_station_locations) == 8
        assert len(prepared_data.valid_z) == 12
    assert len(prepared_data.x_locations_by_station["B"]) == 4

def test_physical_blocking_without_crossings():
    config = make_test_config(enabled=True)
    config.constraints["blocking_by_physical_link"] = True
    config.constraints["crossing_generation"] = False

    prepared_data = prep.preprocess(config, make_test_network())
    placement_model = mdl.build_model(prepared_data, config)

    assert hasattr(placement_model, "w")
    assert hasattr(placement_model, "blocking_location")
    assert not hasattr(placement_model, "crossing_links")

@pytest.mark.parametrize("use_iterative_pruning, expected_x",[(False, 5), (True, 4)])

def test_iterative_eligibility_pruning(use_iterative_pruning, expected_x):
    config = make_test_config(enabled=True)
    config.preprocessing["early_key_station_pruning"] = True
    config.preprocessing["iterative_eligibility_pruning"] = use_iterative_pruning
    prepared_data = prep.preprocess(config, make_test_network())

    assert len(prepared_data.valid_station_locations) == expected_x
    assert len(prepared_data.valid_z) == 3
    assert prepared_data.x_locations_by_station["A"] == {"L1"}

    if use_iterative_pruning:
        assert prepared_data.x_locations_by_station["B"] == {"L2", "L3", "L4"}

def test_individual_blocking_constraints():
    placement_model = pyo.ConcreteModel()
    placement_model.y = pyo.Var(["L2", "L3"], bounds=(0, 1))
    placement_model.w = pyo.Var([("L1", "L4")], bounds=(0, 1))
    prepared_data = SimpleNamespace(blocking_constraints=[("L1", "L4")], blocking_locations={("L1", "L4"): {"L2", "L3"}})

    mdl.add_individual_blocking_constraints(placement_model, prepared_data)
    assert len(placement_model.blocking_location ) == 2

    # Test a fractional assignment:
    # aggregated blocker constraint would permit it,
    # individual blocker constraint must reject it.
    placement_model.w["L1", "L4"].set_value(0.5)
    placement_model.y["L2"].set_value(1.0)
    placement_model.y["L3"].set_value(0.0)
    constraint = placement_model.blocking_location["L1", "L4", "L2"]

    assert pyo.value(constraint.body) == pytest.approx(1.5)
    assert pyo.value(constraint.upper) == pytest.approx(1.0)
    assert pyo.value(constraint.body) > pyo.value(constraint.upper)

@pytest.mark.parametrize("enabled", [True, False])
def test_physical_link_endpoint_constraints(enabled):
    config = make_test_config(enabled=False)
    config.objective.update({"type":"radial_squared"})    
    config.constraints["physical_link_endpoint_inequalities"] = enabled
    prepared_data = prep.preprocess(config, make_test_network())
    placement_model = mdl.build_model(prepared_data, config)
    
    assert hasattr(placement_model, "physical_link_start") == enabled
    assert hasattr(placement_model, "physical_link_end") == enabled
    assert hasattr(placement_model, "w") == enabled
    assert not hasattr(placement_model, "crossing_links")
    
    if enabled:
        assert len(placement_model.physical_link_start) == 6
        assert len(placement_model.physical_link_end) == 6
        assert placement_model.nvariables() == 30
        assert placement_model.nconstraints() == 32

def test_add_soft_crossing_constraint():
    placement_model = pyo.ConcreteModel()
    links = [("L1", "L2"), ("L3", "L4")]
    placement_model.w = pyo.Var(links, bounds=(0, 1))
    placement_model.base_objective = pyo.Expression(expr=100.0)
    placement_model.objective = pyo.Objective(expr=placement_model.base_objective)
    placement_model.crossing_penalty = pyo.Param(initialize=20.0)
    placement_model.crossing_links = (pyo.ConstraintList())
    placement_model.crossing_indicators = (pyo.VarList(bounds=(0, 1)))
    link_a, link_b = links
    placement_model.w[link_a].set_value(1)
    placement_model.w[link_b].set_value(1)
    crossings = [(link_a, link_b)]
    added_crossings = set()
    count = slv.add_crossing_constraints(placement_model, crossings, added_crossings)
    assert count == 1
    assert len(placement_model.crossing_indicators) == 1
    assert len(placement_model.crossing_links) == 1
    assert pyo.value(placement_model.crossing_indicators[1]) == 1
    assert pyo.value(placement_model.objective) == pytest.approx(120.0)
    constraint = (placement_model.crossing_links[1])
    assert pyo.value(constraint.body) <= pyo.value(constraint.upper) + 1e-8
    
    # Attempt to add the same crossing again
    count = slv.add_crossing_constraints(placement_model, crossings, added_crossings)
    assert count == 0
    assert len(placement_model.crossing_indicators) == 1


