#pragma once
#include "graph.h"
#include <utility>

std::pair<long long, long long> mcmf_dijkstra(Graph& g, int s, int t, long long flow_limit = -1);
