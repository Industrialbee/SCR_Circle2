import pytest
import preprocessing as prep
import math
from get_data import get_edges


@pytest.mark.parametrize(
    "use_common_neighbour, expected_count",
    [
        (True, 0),
        (False, 1)
    ]
)
def test_common_neighbour_toggle(
    use_common_neighbour,
    expected_count
):
    edges = [("A", "B")]

    valid_location_pairs = [
        ("L1", "L2")
    ]

    x_locations_by_station = {
        "A": {"L1"},
        "B": {"L2"},
        "C": set()
    }

    station_neighbours = {
        "A": {"B", "C"},
        "B": {"A", "C"},
        "C": {"A", "B"}
    }

    location_neighbours = {
        "L1": {"L2"},
        "L2": {"L1"}
    }

    actual = prep.get_valid_z_indices(
        edges,
        valid_location_pairs,
        x_locations_by_station,
        station_neighbours,
        location_neighbours,
        use_common_neighbour=use_common_neighbour,
        use_combined_neighbour_capacity=False
    )

    assert len(actual) == expected_count

def test_build_x_lookups():

    stations = ["A", "B"]
    locations = ["L1", "L2", "L3"]

    valid_x = [
        ("A", "L1"),
        ("A", "L2"),
        ("B", "L2")
    ]

    by_station, by_location = prep.build_x_lookups(stations, locations, valid_x)

    assert by_station == {"A": {"L1", "L2"}, "B": {"L2"} }

    assert by_location == {"L1": {"A"}, "L2": {"A", "B"}, "L3": set()}

def test_build_physical_links():

    valid_z = [
        ("A", "B", "L1", "L2"),
        ("A", "B", "L2", "L1"),
        ("C", "D", "L2", "L3")
    ]

    physical_links, z_lookup = (prep.build_physical_links(valid_z))

    assert physical_links == {("L1", "L2"), ("L2", "L3")}

    assert z_lookup == {
        ("L1", "L2"): [ ("A", "B", "L1", "L2"), ("A", "B", "L2", "L1")],
        ("L2", "L3"): [("C", "D", "L2", "L3")]
    }

def test_build_physical_links_empty():
    links, lookup = prep.build_physical_links([])
    assert links == set()
    assert lookup == {}

@pytest.mark.parametrize(
    "use_common, use_combined, expected_valid_z",
    [
        pytest.param(True,  True,  [], id="both switches"),
        pytest.param(True,  False, [], id="common use only"),
        pytest.param(False, True,  [], id="combined capacity only"),
        pytest.param(False, False, [("A", "B", "L1", "L2")], id="neither switch")
    ]
)
def test_get_valid_z_indices(use_common, use_combined, expected_valid_z):
    edges = [("A", "B")]
    valid_location_pairs = [("L1", "L2")]
    x_locations_by_station = {"A": {"L1"},  "B": {"L2"},  "C": set()}
    station_neighbours = {"A": {"B", "C"}, "B": {"A", "C"}, "C": {"A", "B"}}
    location_neighbours = {"L1": {"L2"},"L2": {"L1"}}

    test_valid_z = prep.get_valid_z_indices(edges, valid_location_pairs, x_locations_by_station, station_neighbours, location_neighbours, use_common_neighbour=use_common, use_combined_neighbour_capacity=use_combined)
    assert  test_valid_z==expected_valid_z

def test_prune_key_station_locations():
    valid_x = [
        ("A", "L1"),
        ("A", "L2"),
        ("A", "L3"),
        ("B", "L1"),
        ("B", "L2")
    ]

    actual = prep.prune_key_station_locations(valid_x, key_station="A", reference_locations=["L1", "L3"] )

    expected = [
        ("A", "L1"),
        ("A", "L3"),
        ("B", "L1"),
        ("B", "L2")
    ]

    assert actual == expected


def test_prepare_physical_blocking_constraints():
    location_lookup = {}
    for i in range(6):
        theta = i * math.pi / 3
        name = f"L{i + 1}"
        location_lookup[name] = {
            "Location": name,
            "Ring": 1,
            "Slot": i,
            "Theta": theta,
            "Radius": 10,
            "X": 10 * math.cos(theta),
            "Y": 10 * math.sin(theta)
        }

    ring_locations = {1: ["L1", "L2", "L3", "L4", "L5", "L6"]}
    physical_links = {
        ("L1", "L2"),
        ("L1", "L3"),
        ("L1", "L4")
    }

    blockers, indices = (prep.prepare_physical_blocking_constraints(physical_links, location_lookup, ring_locations) )

    assert blockers == {("L1", "L3"): {"L2"}}
    assert indices == [("L1", "L3")]

def test_prune_unsupported_assignments():
    edges = [("A", "B"), ("B", "C")]

    valid_x = [
        ("A", "L1"),
        ("B", "L2"),
        ("B", "L3"),
        ("C", "L3"),
        ("C", "L4")
    ]

    valid_z = [
        ("A", "B", "L1", "L2"),
        ("B", "C", "L2", "L3"),
        ("B", "C", "L3", "L4")
    ]

    actual_x, actual_z = (prep.prune_unsupported_assignments(valid_x, valid_z, edges))
    expected_x = [
        ("A", "L1"),
        ("B", "L2"),
        ("C", "L3")
    ]
    expected_z = [
        ("A", "B", "L1", "L2"),
        ("B", "C", "L2", "L3")
    ]

    assert actual_x == expected_x
    assert actual_z == expected_z

def test_prune_unsupported_infeasible():
    edges = [("A", "B")]
    valid_x = [
        ("A", "L1"),
        ("B", "L2")
    ]
    valid_z = []

    with pytest.raises(ValueError):
        prep.prune_unsupported_assignments(valid_x, valid_z, edges)

def test_get_edges_deduplication():
    station_pairs = [
        {"Operator": "A", "FirstStation": "X", "SecondStation": "Y"},
        {"Operator": "B", "FirstStation": "Y", "SecondStation": "X"},
        {"Operator": "B", "FirstStation": "Y", "SecondStation": "Z" }
    ]
    assert get_edges(station_pairs) == [("X", "Y"), ("Y", "Z") ]
    assert get_edges(station_pairs, "A") == [("X", "Y") ]
