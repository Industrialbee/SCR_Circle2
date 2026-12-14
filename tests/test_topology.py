import networkx as nx
import topology as topo


def test_planar_network():
    stations = ["A", "B", "C"]
    edges = [
        ("A", "B"),
        ("B", "C"),
        ("C", "A")
    ]
    is_planar, certificate = (topo.check_network_planarity(stations, edges))
    assert is_planar
    assert isinstance(certificate, nx.PlanarEmbedding)

def test_non_planar_network():
    left = ["A", "B", "C"]
    right = ["D", "E", "F"]
    stations = left + right
    edges = [s1, s2 ] if False else [(s1, s2) for s1 in left for s2 in right] 
    is_planar, certificate = (topo.check_network_planarity(stations, edges))
    assert not is_planar
    assert certificate.number_of_nodes() == 6
    assert certificate.number_of_edges() == 9
