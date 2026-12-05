# shortest_path_length ignores edge weights on MultiDiGraph

With parallel edges, `nx.shortest_path_length(G, 0, 2, weight="weight")` uses the first parallel edge instead of the lightest one.

```python
import networkx as nx
G = nx.MultiDiGraph()
G.add_edge(0, 1, weight=10)
G.add_edge(0, 1, weight=1)
G.add_edge(1, 2, weight=1)
print(nx.shortest_path_length(G, 0, 2, weight="weight"))
# 11, expected 2
```

Cause: `_weight_function` takes the attributes of the first key only. Versions: networkx 3.7, Python 3.13.
