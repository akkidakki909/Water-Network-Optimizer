#include "graph.h"
#include "multi.h"
#include "io.h"
#include "dinic.h"
#include "edmonds_karp.h"
#include "mcmf_spfa.h"
#include "mcmf_dijkstra.h"

#include <iostream>
#include <string>
#include <utility>

int main(int argc, char* argv[]) {
    if (argc < 3) {
        std::cerr << "Usage: " << argv[0] << " <input_file> <dinic|ek|spfa|dijkstra> [--k <limit>]\n";
        return 1;
    }

    std::string fname = argv[1];
    std::string algo = argv[2];
    long long k_lim = -1;

    for (int i = 3; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--k" && i + 1 < argc) {
            k_lim = std::stoll(argv[++i]);
        } else if (a == "--algo" && i + 1 < argc) {
            algo = argv[++i];
        }
    }

    if (algo != "dinic" && algo != "ek" && algo != "spfa" && algo != "dijkstra") {
        std::cerr << "Unknown algorithm: " << algo << "\n";
        return 1;
    }

    try {
        NetworkData data = read_input(fname);
        MultiNetwork net = build_multi_network(data.n, data.sources, data.sinks, data.pipes);

        long long flow = 0;
        long long cost = 0;

        if (algo == "dinic") {
            flow = dinic_max_flow(net.g, net.super_s, net.super_t);
        } else if (algo == "ek") {
            flow = edmonds_karp_max_flow(net.g, net.super_s, net.super_t);
        } else if (algo == "spfa") {
            std::pair<long long, long long> res = mcmf_spfa(net.g, net.super_s, net.super_t, k_lim);
            flow = res.first;
            cost = res.second;
        } else {
            std::pair<long long, long long> res = mcmf_dijkstra(net.g, net.super_s, net.super_t, k_lim);
            flow = res.first;
            cost = res.second;
        }

        if (algo == "dinic" || algo == "ek") {
            for (size_t i = 0; i < data.pipes.size(); ++i) {
                int idx = net.pipe_indices[i];
                long long f = net.g.edges[idx ^ 1].cap;
                cost += f * data.pipes[i].cost;
            }
        }

        std::cout << "{\"flow\":" << flow << ",\"cost\":" << cost << ",\"pipes\":[";
        for (size_t i = 0; i < data.pipes.size(); ++i) {
            int idx = net.pipe_indices[i];
            long long f = net.g.edges[idx ^ 1].cap;
            const Pipe& p = data.pipes[i];
            if (i > 0) std::cout << ",";
            std::cout << "{\"from\":" << p.u
                      << ",\"to\":" << p.v
                      << ",\"cap\":" << p.cap
                      << ",\"flow\":" << f
                      << ",\"cost\":" << p.cost << "}";
        }
        std::cout << "]}\n";
    } catch (const std::exception& ex) {
        std::cerr << "Error: " << ex.what() << "\n";
        return 1;
    }

    return 0;
}
