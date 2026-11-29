import pytest
import preprocessing as prep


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
