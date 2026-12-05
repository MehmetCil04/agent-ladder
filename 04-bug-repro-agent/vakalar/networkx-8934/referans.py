import networkx as nx
G = nx.DiGraph()
G.add_node(0, demand=1); G.add_node(1, demand=-1)
G.add_edge(1, 0, capacity=0, weight=1)
try:
    r = nx.capacity_scaling(G)
except nx.NetworkXUnfeasible:
    pass
else:
    raise AssertionError(r)
