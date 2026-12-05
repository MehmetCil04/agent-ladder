import networkx as nx
G = nx.MultiDiGraph(); G.add_edge(0, 1, weight=10); G.add_edge(0, 1, weight=1); G.add_edge(1, 2, weight=1)
assert nx.shortest_path_length(G, 0, 2, weight="weight") == 2
