#include "mcmf_dijkstra.h"
#include <queue>
#include <vector>
#include <algorithm>

namespace {
const long long INF = 1e18;
}

std::pair<long long, long long> mcmf_dijkstra(Graph& g, int s, int t, long long flow_limit) {
    long long flow = 0;
    long long cost = 0;

    std::vector<long long> h(g.n, INF);
    h[s] = 0;

    // Bellman-Ford once for initial potentials
    for (int iter = 0; iter < g.n - 1; ++iter) {
        bool updated = false;
        for (int u = 0; u < g.n; ++u) {
            if (h[u] == INF) continue;
            for (int id : g.adj[u]) {
                const auto& e = g.edges[id];
                if (e.cap > 0 && h[e.to] > h[u] + e.cost) {
                    h[e.to] = h[u] + e.cost;
                    updated = true;
                }
            }
        }
        if (!updated) break;
    }
    for (int i = 0; i < g.n; ++i) {
        if (h[i] == INF) h[i] = 0;
    }

    std::vector<long long> dist(g.n);
    std::vector<int> parent(g.n);

    using P = std::pair<long long, int>;

    while (flow_limit == -1 || flow < flow_limit) {
        std::fill(dist.begin(), dist.end(), INF);
        std::fill(parent.begin(), parent.end(), -1);

        std::priority_queue<P, std::vector<P>, std::greater<P>> pq;
        dist[s] = 0;
        pq.push({0, s});

        while (!pq.empty()) {
            auto top = pq.top();
            pq.pop();
            long long d = top.first;
            int u = top.second;

            if (d > dist[u]) continue;

            for (int id : g.adj[u]) {
                const auto& e = g.edges[id];
                if (e.cap > 0) {
                    long long rcost = e.cost + h[u] - h[e.to];
                    if (dist[e.to] > dist[u] + rcost) {
                        dist[e.to] = dist[u] + rcost;
                        parent[e.to] = id;
                        pq.push({dist[e.to], e.to});
                    }
                }
            }
        }

        if (dist[t] == INF) break;

        for (int i = 0; i < g.n; ++i) {
            if (dist[i] < INF) {
                h[i] += dist[i];
            }
        }

        long long push = (flow_limit == -1) ? INF : (flow_limit - flow);
        for (int cur = t; cur != s; cur = g.edges[parent[cur] ^ 1].to) {
            push = std::min(push, g.edges[parent[cur]].cap);
        }

        for (int cur = t; cur != s; cur = g.edges[parent[cur] ^ 1].to) {
            int id = parent[cur];
            g.edges[id].cap -= push;
            g.edges[id ^ 1].cap += push;
        }

        flow += push;
        cost += push * h[t];
    }

    return {flow, cost};
}
