#include "graph.h"
#include "multi.h"
#include "io.h"
#include "dinic.h"
#include "edmonds_karp.h"
#include "mcmf_spfa.h"
#include "mcmf_dijkstra.h"

#include <iostream>
#include <string>

int main(int argc, char* argv[]) {
    if (argc < 2) {
        std::cerr << "Usage: " << argv[0] << " <input_file> [maxflow|mcmf] [--k <flow_limit>] [--algo <name>]\n";
        return 1;
    }

    std::string filename = argv[1];
    std::string mode = "mcmf";
    std::string algo = "";
    long long k_limit = -1;

    for (int i = 2; i < argc; ++i) {
        std::string arg = argv[i];
        if (arg == "maxflow" || arg == "mcmf") {
            mode = arg;
        } else if (arg == "--k" && i + 1 < argc) {
            k_limit = std::stoll(argv[++i]);
        } else if (arg == "--algo" && i + 1 < argc) {
            algo = argv[++i];
        }
    }

    if (algo.empty()) {
        algo = (mode == "maxflow") ? "dinic" : "dijkstra";
    }

    try {
        NetworkData data = read_input(filename);
        MultiNetwork net = build_multi_network(data.n, data.sources, data.sinks, data.pipes);

        long long flow = 0;
        long long cost = 0;
        bool show_cost = true;

        if (mode == "maxflow") {
            show_cost = false;
            if (algo == "ek") {
                flow = edmonds_karp_max_flow(net.g, net.super_s, net.super_t);
            } else {
                flow = dinic_max_flow(net.g, net.super_s, net.super_t);
            }
        } else {
            if (algo == "spfa") {
                auto res = mcmf_spfa(net.g, net.super_s, net.super_t, k_limit);
                flow = res.first;
                cost = res.second;
            } else {
                auto res = mcmf_dijkstra(net.g, net.super_s, net.super_t, k_limit);
                flow = res.first;
                cost = res.second;
            }
        }

        print_results(flow, cost, data, net.g, net.pipe_indices, show_cost);

    } catch (const std::exception& ex) {
        std::cerr << "Error: " << ex.what() << "\n";
        return 1;
    }

    return 0;
}
