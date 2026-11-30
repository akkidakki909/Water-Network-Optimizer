#include "mcmf_spfa.h"
#include <queue>
#include <vector>
#include <algorithm>

namespace {
const long long INF = 1e18;
}

std::pair<long long, long long> mcmf_spfa(Graph& g, int s, int t, long long flow_limit) {
    long long flow = 0;
    long long cost = 0;

    std::vector<long long> dist(g.n);
    std::vector<int> parent(g.n);
    std::vector<bool> in_queue(g.n);

    while (flow_limit == -1 || flow < flow_limit) {
        std::fill(dist.begin(), dist.end(), INF);
        std::fill(parent.begin(), parent.end(), -1);
        std::fill(in_queue.begin(), in_queue.end(), false);

        std::queue<int> q;
        dist[s] = 0;
        q.push(s);
        in_queue[s] = true;

        while (!q.empty()) {
            int u = q.front();
            q.pop();
            in_queue[u] = false;

            for (int id : g.adj[u]) {
                const auto& e = g.edges[id];
                if (e.cap > 0 && dist[e.to] > dist[u] + e.cost) {
                    dist[e.to] = dist[u] + e.cost;
                    parent[e.to] = id;
                    if (!in_queue[e.to]) {
                        q.push(e.to);
                        in_queue[e.to] = true;
                    }
                }
            }
        }

        if (dist[t] == INF) break;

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
        cost += push * dist[t];
    }

    return {flow, cost};
}
