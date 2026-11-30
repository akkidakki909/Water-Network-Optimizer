#include "graph.h"

Graph::Graph(int n) : n(n), adj(n) {}

int Graph::add_edge(int u, int v, long long cap, long long cost) {
    int idx = edges.size();
    edges.push_back({v, cap, cost});
    edges.push_back({u, 0, -cost});
    adj[u].push_back(idx);
    adj[v].push_back(idx ^ 1);
    return idx;
}
