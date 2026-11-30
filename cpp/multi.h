#pragma once
#include "graph.h"
#include <vector>

struct Source {
    int node;
    long long supply;
};

struct Sink {
    int node;
    long long demand;
};

struct Pipe {
    int u;
    int v;
    long long cap;
    long long cost;
};

struct MultiNetwork {
    Graph g;
    int super_s;
    int super_t;
    std::vector<int> pipe_indices;
};

MultiNetwork build_multi_network(int n,
                                 const std::vector<Source>& sources,
                                 const std::vector<Sink>& sinks,
                                 const std::vector<Pipe>& pipes);
