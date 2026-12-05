import networkx as nx
G = nx.DiGraph([(1, 0), (0, 2)])
for c in nx.kosaraju_strongly_connected_components(G, source=0):
    assert c in ({0}, {1}, {2}), c
