import pytest
import math
import geometry as geo
import preprocessing as prep

#UNIT TESTING

@pytest.mark.parametrize(
    "location1, location2, expected_distance",
    [
        pytest.param({"X": 0, "Y": 0},{"X": 3, "Y": 4},5.0, id="known-distance"),
        pytest.param({"X": 3, "Y": 4},{"X": 0, "Y": 0},5.0, id="symmetry"),        
        pytest.param({"X": 0, "Y": 0},{"X": 0, "Y": 0},0.0, id="zero-distance")
    ]
)

def test_location_pair_distance_(location1 ,  location2, expected_distance):
#location_pair_distance()	Known distance, symmetry, zero distance
    # Act
    actual_distance = geo.location_pair_distance(location1, location2)
    
    # Assert
    assert actual_distance == pytest.approx(expected_distance)

def test_location_links_cross():
    location_lookup = {
        "A": {"X": 0, "Y": 0},
        "B": {"X": 2, "Y": 2},
        "C": {"X": 0, "Y": 2},
        "D": {"X": 2, "Y": 0}
    }
    actual = geo.location_links_cross( "A", "B", "C", "D",  location_lookup )
    assert actual is True

def test_links_sharing_endpoint():
    location_lookup = {
        "A": {"X": 0, "Y": 0},
        "B": {"X": 2, "Y": 2},
        "C": {"X": 0, "Y": 2}
    }
    assert not geo.location_links_cross(  "A", "B", "A", "C",  location_lookup )
    
@pytest.mark.parametrize(
    "theta, theta1, theta2, expected",
    [
        pytest.param(45,   0,  90, True, id="intersection"),
        pytest.param(180,  0,  90, False, id="non-intersection"),
        pytest.param(0,  315,  45, True, id="wrapped intersection"),
        pytest.param(90,   0,  90, False, id="end arc connection"),
        pytest.param(0,    0,  90, False, id="start arc connection"),
        pytest.param(45,  90,   0, True, id="long arc non-intersection"),
        pytest.param(90,   0, 180, False, id="mid arc non-intersection"),
    ]
)
    
def test_angle_on_short_arc(theta, theta1, theta2, expected):
    actual = geo.angle_on_short_arc(
        math.radians(theta),
        math.radians(theta1),
        math.radians(theta2)
    )

    assert actual == expected

@pytest.mark.parametrize(
    "location1, location2, maximum_distance, max_ring_difference, expected_result",
    [
        pytest.param({"Location": "Loc1", "Ring": 1, "X": 20, "Y": 0}, {"Location": "Loc2", "Ring": 1, "X": 10, "Y": 0}, 20.0,2.0,True, id="two locations on same ring"),
        pytest.param({"Location": "Loc1", "Ring": 1, "X": 20, "Y": 0}, {"Location": "Loc1", "Ring": 1, "X": 20, "Y": 0}, 20.0,2.0,False, id="Same location" ),
        pytest.param({"Location": "Loc1", "Ring": 1, "X": 0, "Y": 10}, {"Location": "Loc2", "Ring": 1, "X": 10, "Y": 0}, 5.0,2.0,False, id="Short max_distance"),
        pytest.param({"Location": "Loc1", "Ring": 1, "X": 0, "Y": 10}, {"Location": "Loc2", "Ring": 3, "X": 10, "Y": 0}, 30.0,1.0,False, id="Small max_ring")        
    ]
)


def test_check_valid_location(location1, location2, maximum_distance, max_ring_difference, expected_result):
    # Act
    actual_result = geo.check_valid_location(location1, location2, maximum_distance, max_ring_difference)
    
    # Assert
    assert actual_result == expected_result

#check_valid_location()	Valid pair, same location, distance threshold, ring threshold
#get_blocking_locations()	Adjacent slots, intermediate blocker, wraparound, equal arcs
#location_links_cross()	Crossing, parallel, shared endpoint, collinear
#segment_ring_intersection_angles()	Known intersection, no intersection, tangent
#physical_links_cross()	Chord–chord, chord–arc, reversed input order
#canonical_crossing()	Reordering endpoints produces identical results
#get_valid_z_indices()	Pruning on/off produces expected candidates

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

    test_valid_z = prep.get_valid_z_indices(edges, valid_location_pairs, x_locations_by_station, station_neighbours, location_neighbours, use_common_neighbour=use_common, use_combined_neighbour_capacity=use_combined)
    assert  test_valid_z==expected_valid_z



