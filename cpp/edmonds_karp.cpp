#include "edmonds_karp.h"
#include <queue>
#include <vector>
#include <algorithm>

namespace {
const long long INF = 1e18;
}

long long edmonds_karp_max_flow(Graph& g, int s, int t) {
    long long flow = 0;
    std::vector<int> parent(g.n);

    while (true) {
        std::fill(parent.begin(), parent.end(), -1);
        std::queue<int> q;
        q.push(s);

        while (!q.empty()) {
            int u = q.front();
            q.pop();

            if (u == t) break;

            for (int id : g.adj[u]) {
                const auto& e = g.edges[id];
                if (e.cap > 0 && parent[e.to] == -1 && e.to != s) {
                    parent[e.to] = id;
                    q.push(e.to);
                }
            }
        }

        if (parent[t] == -1) break;

        long long push = INF;
        for (int cur = t; cur != s; cur = g.edges[parent[cur] ^ 1].to) {
            push = std::min(push, g.edges[parent[cur]].cap);
        }

        for (int cur = t; cur != s; cur = g.edges[parent[cur] ^ 1].to) {
            int id = parent[cur];
            g.edges[id].cap -= push;
            g.edges[id ^ 1].cap += push;
        }

        flow += push;
    }

    return flow;
}
