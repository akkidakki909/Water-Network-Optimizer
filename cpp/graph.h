#pragma once
#include <vector>

struct Edge {
    int to;
    long long cap;
    long long cost;
};

struct Graph {
    int n;
    std::vector<Edge> edges;
    std::vector<std::vector<int>> adj;

    Graph(int n = 0);
    int add_edge(int u, int v, long long cap, long long cost = 0);
};
