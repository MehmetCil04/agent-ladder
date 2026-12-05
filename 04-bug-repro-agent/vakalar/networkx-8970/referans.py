import networkx as nx
for seed in range(60):
    G = nx.Graph(); G.add_nodes_from(range(4))
    G.add_edges_from([(0, 1), (1, 2), (2, 3), (0, 0), (3, 3)])
    once = dict(G.degree())
    try: nx.double_edge_swap(G, nswap=1, seed=seed, max_tries=200)
    except nx.NetworkXException: continue
    assert dict(G.degree()) == once, seed
