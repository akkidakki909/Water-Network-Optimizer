#include "multi.h"
#include <algorithm>

MultiNetwork build_multi_network(int n,
                                 const std::vector<Source>& sources,
                                 const std::vector<Sink>& sinks,
                                 const std::vector<Pipe>& pipes) {
    int max_node = n;
    for (const auto& s : sources) max_node = std::max(max_node, s.node);
    for (const auto& t : sinks) max_node = std::max(max_node, t.node);
    for (const auto& p : pipes) {
        max_node = std::max({max_node, p.u, p.v});
    }

    int super_s = max_node + 1;
    int super_t = max_node + 2;

    MultiNetwork net;
    net.g = Graph(super_t + 1);
    net.super_s = super_s;
    net.super_t = super_t;

    for (const auto& s : sources) {
        net.g.add_edge(super_s, s.node, s.supply, 0);
    }

    for (const auto& t : sinks) {
        net.g.add_edge(t.node, super_t, t.demand, 0);
    }

    net.pipe_indices.reserve(pipes.size());
    for (const auto& p : pipes) {
        int idx = net.g.add_edge(p.u, p.v, p.cap, p.cost);
        net.pipe_indices.push_back(idx);
    }

    return net;
}
