import pytest
import math
import geometry as geo

#UNIT TESTING

@pytest.mark.parametrize(
    "location1, location2, , expected_distance",
    [
        ({"X": 0, "Y": 0},{"X": 3, "Y": 4},5.0),
        ({"X": 3, "Y": 4},{"X": 0, "Y": 0},5.0),        
        ({"X": 0, "Y": 0},{"X": 0, "Y": 0},0.0)
    ]
)

def test_location_pair_distance_(location1 ,  location2, expected_distance):
#location_pair_distance()	Known distance, symmetry, zero distance
    # Acta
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
        (45,   0,  90, True),
        (180,  0,  90, False),
        (0,  315,  45, True),
        (90,   0,  90, False),
        (0,    0,  90, False),
        (45,  90,   0, True),
        (90,   0, 180, False),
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
        ({"Location": "Loc1", "Ring": 1, "Slot": 1, "Theta": 0, "Radius": 20, "ArcSpacing": 10, "X": 0, "Y": 10},{"Location": "Loc2", "Ring": 1, "Slot": 2, "Theta": 0.5, "Radius": 20, "ArcSpacing": 10, "X": 10, "Y": 0}, 20.0,2.0,True),
        ({"Location": "Loc1", "Ring": 1, "Slot": 1, "Theta": 0, "Radius": 20, "ArcSpacing": 10, "X": 0, "Y": 10},{"Location": "Loc2", "Ring": 1, "Slot": 1, "Theta": 0, "Radius": 20, "ArcSpacing": 10, "X": 0, "Y": 10}, 20.0,2.0,True),
        ({"Location": "Loc1", "Ring": 1, "Slot": 1, "Theta": 0, "Radius": 20, "ArcSpacing": 10, "X": 0, "Y": 10},{"Location": "Loc2", "Ring": 1, "Slot": 2, "Theta": 0.5, "Radius": 20, "ArcSpacing": 10, "X": 10, "Y": 0}, 5.0,2.0,False),
        ({"Location": "Loc1", "Ring": 1, "Slot": 1, "Theta": 0, "Radius": 20, "ArcSpacing": 10, "X": 0, "Y": 10},{"Location": "Loc2", "Ring": 3, "Slot": 1, "Theta": 0, "Radius": 40, "ArcSpacing": 0, "X": 10, "Y": 0}, 30.0,1.0,False)
    ]
)


def test_check_valid_location(location1, location2, maximum_distance, max_ring_difference, expected_result):
    # Acta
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

