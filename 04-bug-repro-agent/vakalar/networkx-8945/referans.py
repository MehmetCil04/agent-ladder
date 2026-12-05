import networkx as nx
a, b = nx.DiGraph([(0, 1), (0, 2)]), nx.DiGraph([(1, 0), (2, 0)])
for g in (a, b): nx.set_edge_attributes(g, "e", "label")
assert nx.weisfeiler_lehman_graph_hash(a, edge_attr="label") != nx.weisfeiler_lehman_graph_hash(b, edge_attr="label")
