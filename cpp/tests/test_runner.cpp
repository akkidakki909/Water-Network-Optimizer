#include "../graph.h"
#include "../multi.h"
#include "../io.h"
#include "../dinic.h"
#include "../edmonds_karp.h"
#include "../mcmf_spfa.h"
#include "../mcmf_dijkstra.h"

#include <iostream>
#include <cassert>
#include <vector>
#include <string>

void run_test_case(const std::string& filepath) {
    std::cout << "Testing: " << filepath << " ... ";
    NetworkData data = read_input(filepath);

    // 1. Check Dinic vs Edmonds-Karp
    MultiNetwork net_dinic = build_multi_network(data.n, data.sources, data.sinks, data.pipes);
    long long f_dinic = dinic_max_flow(net_dinic.g, net_dinic.super_s, net_dinic.super_t);

    MultiNetwork net_ek = build_multi_network(data.n, data.sources, data.sinks, data.pipes);
    long long f_ek = edmonds_karp_max_flow(net_ek.g, net_ek.super_s, net_ek.super_t);

    if (f_dinic != f_ek) {
        std::cerr << "\nFAIL: Max flow mismatch! Dinic=" << f_dinic << ", EK=" << f_ek << "\n";
        exit(1);
    }

    // 2. Check SPFA vs Dijkstra (Full MCMF)
    MultiNetwork net_spfa = build_multi_network(data.n, data.sources, data.sinks, data.pipes);
    auto res_spfa = mcmf_spfa(net_spfa.g, net_spfa.super_s, net_spfa.super_t);
    long long f_spfa = res_spfa.first, c_spfa = res_spfa.second;

    MultiNetwork net_dijk = build_multi_network(data.n, data.sources, data.sinks, data.pipes);
    auto res_dijk = mcmf_dijkstra(net_dijk.g, net_dijk.super_s, net_dijk.super_t);
    long long f_dijk = res_dijk.first, c_dijk = res_dijk.second;

    if (f_spfa != f_dijk || c_spfa != c_dijk) {
        std::cerr << "\nFAIL: MCMF mismatch! SPFA=(" << f_spfa << "," << c_spfa
                  << ") Dijkstra=(" << f_dijk << "," << c_dijk << ")\n";
        exit(1);
    }

    if (f_spfa != f_dinic) {
        std::cerr << "\nFAIL: Max flow from MCMF (" << f_spfa << ") != Dinic flow (" << f_dinic << ")\n";
        exit(1);
    }

    // 3. Check with flow limit K
    long long k_limit = f_dinic / 2;
    if (k_limit > 0) {
        MultiNetwork net_spfa_k = build_multi_network(data.n, data.sources, data.sinks, data.pipes);
        auto res_spfa_k = mcmf_spfa(net_spfa_k.g, net_spfa_k.super_s, net_spfa_k.super_t, k_limit);
        long long fk_spfa = res_spfa_k.first, ck_spfa = res_spfa_k.second;

        MultiNetwork net_dijk_k = build_multi_network(data.n, data.sources, data.sinks, data.pipes);
        auto res_dijk_k = mcmf_dijkstra(net_dijk_k.g, net_dijk_k.super_s, net_dijk_k.super_t, k_limit);
        long long fk_dijk = res_dijk_k.first, ck_dijk = res_dijk_k.second;

        if (fk_spfa != fk_dijk || ck_spfa != ck_dijk || fk_spfa != k_limit) {
            std::cerr << "\nFAIL: Limit K=" << k_limit << " mismatch! SPFA=("
                      << fk_spfa << "," << ck_spfa << ") Dijkstra=("
                      << fk_dijk << "," << ck_dijk << ")\n";
            exit(1);
        }
    }

    std::cout << "PASS (Flow: " << f_dinic << ", Cost: " << c_dijk << ")\n";
}

int main() {
    std::vector<std::string> test_files = {
        "tests/single_source.txt",
        "tests/multi_source_sink.txt",
        "tests/cheapest_vs_shortest.txt"
    };

    std::cout << "Running flow network algorithm verification tests...\n";
    for (const auto& f : test_files) {
        run_test_case(f);
    }
    std::cout << "All tests passed successfully!\n";
    return 0;
}
