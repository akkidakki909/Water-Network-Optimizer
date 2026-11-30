#include "io.h"
#include <fstream>
#include <iostream>
#include <stdexcept>

NetworkData parse_input(std::istream& in) {
    NetworkData data;
    if (!(in >> data.n >> data.m)) {
        throw std::runtime_error("Failed to read N and M");
    }

    int s_count;
    if (!(in >> s_count)) {
        throw std::runtime_error("Failed to read number of sources");
    }
    data.sources.resize(s_count);
    for (int i = 0; i < s_count; ++i) {
        if (!(in >> data.sources[i].node >> data.sources[i].supply)) {
            throw std::runtime_error("Failed to read source entry");
        }
    }

    int k_count;
    if (!(in >> k_count)) {
        throw std::runtime_error("Failed to read number of sinks");
    }
    data.sinks.resize(k_count);
    for (int i = 0; i < k_count; ++i) {
        if (!(in >> data.sinks[i].node >> data.sinks[i].demand)) {
            throw std::runtime_error("Failed to read sink entry");
        }
    }

    data.pipes.resize(data.m);
    for (int i = 0; i < data.m; ++i) {
        if (!(in >> data.pipes[i].u >> data.pipes[i].v >> data.pipes[i].cap >> data.pipes[i].cost)) {
            throw std::runtime_error("Failed to read pipe entry");
        }
    }

    return data;
}

NetworkData read_input(const std::string& filename) {
    std::ifstream fin(filename);
    if (!fin.is_open()) {
        throw std::runtime_error("Cannot open file: " + filename);
    }
    return parse_input(fin);
}

void print_results(long long flow,
                   long long cost,
                   const NetworkData& data,
                   const Graph& g,
                   const std::vector<int>& pipe_indices,
                   bool show_cost) {
    std::cout << "Max Flow: " << flow << "\n";
    if (show_cost) {
        std::cout << "Total Cost: " << cost << "\n";
    }
    std::cout << "Flow per pipe:\n";
    for (size_t i = 0; i < data.pipes.size(); ++i) {
        int idx = pipe_indices[i];
        long long f = g.edges[idx ^ 1].cap;
        const auto& p = data.pipes[i];
        std::cout << "  " << p.u << " -> " << p.v
                  << ": flow " << f << " / " << p.cap
                  << " (cost: " << p.cost << ")\n";
    }
}
