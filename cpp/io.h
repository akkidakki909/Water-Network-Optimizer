#pragma once
#include "multi.h"
#include <string>
#include <vector>
#include <iostream>

struct NetworkData {
    int n;
    int m;
    std::vector<Source> sources;
    std::vector<Sink> sinks;
    std::vector<Pipe> pipes;
};

NetworkData read_input(const std::string& filename);
NetworkData parse_input(std::istream& in);
void print_results(long long flow,
                   long long cost,
                   const NetworkData& data,
                   const Graph& g,
                   const std::vector<int>& pipe_indices,
                   bool show_cost = true);
