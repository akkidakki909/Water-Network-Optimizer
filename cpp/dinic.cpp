#include "dinic.h"
#include <queue>
#include <algorithm>

namespace {
const long long INF = 1e18;

bool bfs(Graph& g, int s, int t, std::vector<int>& level) {
    std::fill(level.begin(), level.end(), -1);
    level[s] = 0;
    std::queue<int> q;
    q.push(s);

    while (!q.empty()) {
        int u = q.front();
        q.pop();

        for (int id : g.adj[u]) {
            const auto& e = g.edges[id];
            if (e.cap > 0 && level[e.to] == -1) {
                level[e.to] = level[u] + 1;
                q.push(e.to);
            }
        }
    }
    return level[t] != -1;
}

long long dfs(Graph& g, int u, int t, long long pushed, std::vector<int>& level, std::vector<int>& iter) {
    if (pushed == 0 || u == t) return pushed;

    for (int& cid = iter[u]; cid < (int)g.adj[u].size(); ++cid) {
        int id = g.adj[u][cid];
        int v = g.edges[id].to;

        if (level[u] + 1 != level[v] || g.edges[id].cap == 0) continue;

        long long tr = dfs(g, v, t, std::min(pushed, g.edges[id].cap), level, iter);
        if (tr == 0) continue;

        g.edges[id].cap -= tr;
        g.edges[id ^ 1].cap += tr;
        return tr;
    }
    return 0;
}
}

long long dinic_max_flow(Graph& g, int s, int t) {
    long long flow = 0;
    std::vector<int> level(g.n);
    std::vector<int> iter(g.n);

    while (bfs(g, s, t, level)) {
        std::fill(iter.begin(), iter.end(), 0);
        while (long long pushed = dfs(g, s, t, INF, level, iter)) {
            flow += pushed;
        }
    }
    return flow;
}
