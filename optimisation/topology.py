import networkx as nx

#Kuratowski's theorem establishes that a graph is non-planar if it contains a subdivision of either \(K_{3,3}\) or \(K_5\).

def build_station_graph(stations, edges):
    graph = nx.Graph()
    graph.add_nodes_from(stations)
    graph.add_edges_from(edges)
    return graph


def check_network_planarity(stations, edges):
    graph = build_station_graph(stations, edges)
    is_planar, certificate = nx.check_planarity(graph, counterexample=True)
    return is_planar, certificate
    
