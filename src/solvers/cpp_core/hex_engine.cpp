// Procon 2026 HEXUDON — High-Performance Multi-Threaded C++17 Solver Engine
// Compiles cleanly with: clang++ -O3 -march=native -std=c++17 -pthread -shared -fPIC hex_engine.cpp -o libhex_engine.dylib

#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <limits>
#include <numeric>
#include <queue>
#include <random>
#include <sstream>
#include <string>
#include <thread>
#include <tuple>
#include <unordered_map>
#include <utility>
#include <vector>

namespace hex {

constexpr double INF_D = 1e18;
constexpr int INF_I = 1 << 29;

// 128-bit fast mask supporting up to 128 spots / 128 brands (covers all Tier A/B/M28/stress maps)
struct Mask128 {
    uint64_t lo = 0, hi = 0;
    inline void set(int i) {
        if (i < 64) lo |= (1ULL << i);
        else if (i < 128) hi |= (1ULL << (i - 64));
    }
    inline void clear(int i) {
        if (i < 64) lo &= ~(1ULL << i);
        else if (i < 128) hi &= ~(1ULL << (i - 64));
    }
    inline bool test(int i) const {
        return (i < 64) ? ((lo >> i) & 1ULL) : ((i < 128) ? ((hi >> (i - 64)) & 1ULL) : false);
    }
    inline Mask128 operator|(const Mask128& o) const { return {lo | o.lo, hi | o.hi}; }
    inline Mask128& operator|=(const Mask128& o) { lo |= o.lo; hi |= o.hi; return *this; }
    inline Mask128 operator&(const Mask128& o) const { return {lo & o.lo, hi & o.hi}; }
    inline Mask128 operator~() const { return {~lo, ~hi}; }
    inline bool any() const { return (lo | hi) != 0; }
    inline int popcount() const { return __builtin_popcountll(lo) + __builtin_popcountll(hi); }
    inline bool operator==(const Mask128& o) const { return lo == o.lo && hi == o.hi; }
};

struct Mask128Hash {
    size_t operator()(const Mask128& m) const noexcept {
        uint64_t h = m.lo ^ (m.hi * 0x9e3779b97f4a7c15ULL + 0xbf58476d1ce4e5b9ULL);
        h ^= h >> 30; h *= 0xbf58476d1ce4e5b9ULL;
        h ^= h >> 27; h *= 0x94d049bb133111ebULL;
        return static_cast<size_t>(h ^ (h >> 31));
    }
};

// Even-r row offset delta table matching src/core/hex_grid.py lines 31-36 EXACTLY
static constexpr int DELTA_R[2][6] = {
    {-1, -1, 0, 1, 1, 0},
    {-1, -1, 0, 1, 1, 0}
};
static constexpr int DELTA_C[2][6] = {
    { 0,  1, 1, 1, 0, -1},  // even row (r % 2 == 0)
    {-1,  0, 1, 0, -1, -1}  // odd row  (r % 2 == 1)
};

struct Board {
    int W = 0, H = 0, N = 0;
    int total_days = 0;
    int fuel_limit = 100;
    int busy_th = 2, jam_th = 4;
    int n_agents = 0;
    int n_spots = 0;
    int n_brands = 0;
    std::vector<int8_t> cells;       // 0=PLAIN, 1=ROAD, 2=MOUNTAIN, 3=POND
    std::vector<int> day_steps;
    std::vector<double> day_seconds;
    std::vector<int> spot_pos;       // 0..n_spots-1 -> cell
    std::vector<int> spot_brand;     // 0..n_spots-1 -> compact brand id 0..n_brands-1
    std::vector<int> spot_stock;     // 0..n_spots-1 -> max_stocks
    std::vector<int> cell_to_spot;   // cell -> spot index or -1
    std::vector<std::array<int, 6>> nbr;  // cell -> neighbor cell per dir 0..5, -1 if invalid/pond
    std::vector<int> road_cells;
    // E065/E066: rivals' road stays that tomorrow's traffic counts (their today + yesterday, summed over every
    // other team) and the team divisor. exo_teams == 0: unknown, keep the persistence / day-0 prior model.
    int exo_teams = 0;
    std::vector<int> exo_load;

    void build_topology() {
        N = W * H;
        cell_to_spot.assign(N, -1);
        for (int i = 0; i < n_spots; ++i) cell_to_spot[spot_pos[i]] = i;
        nbr.assign(N, {-1, -1, -1, -1, -1, -1});
        road_cells.clear();
        for (int u = 0; u < N; ++u) {
            if (cells[u] == 1) road_cells.push_back(u);
            if (cells[u] == 3) continue;
            int r = u / W, c = u % W, par = r & 1;
            for (int d = 0; d < 6; ++d) {
                int nr = r + DELTA_R[par][d], nc = c + DELTA_C[par][d];
                if (nr >= 0 && nr < H && nc >= 0 && nc < W) {
                    int v = nr * W + nc;
                    if (cells[v] != 3) nbr[u][d] = v;
                }
            }
        }
    }

    inline int step_dur(int u, const std::vector<int8_t>& tr) const {
        int8_t t = cells[u];
        if (t == 0) return 2;
        if (t == 1) {
            int8_t st = tr[u];
            return (st == 0) ? 1 : ((st == 1) ? 2 : 4);
        }
        if (t == 2) return 3;
        return 2;
    }

    inline int fuel_cost(int u, int kind) const {
        if (kind == 1) return 0;
        int8_t t = cells[u];
        if (t == 0) return 1;
        if (t == 1 || t == 2) return 2;
        return 0;
    }

    inline int hex_dist(int a, int b) const {
        int r1 = a / W, c1 = a % W;
        int x1 = c1 - ((r1 + (r1 & 1)) >> 1), z1 = r1, y1 = -x1 - z1;
        int r2 = b / W, c2 = b % W;
        int x2 = c2 - ((r2 + (r2 & 1)) >> 1), z2 = r2, y2 = -x2 - z2;
        return (std::abs(x1 - x2) + std::abs(y1 - y2) + std::abs(z1 - z2)) >> 1;
    }
};

struct DayStateCpp {
    int day = 0;
    std::vector<int> kind;       // 0=PATROL, 1=REFUEL
    std::vector<int> pos;
    std::vector<int> fuel;
    std::vector<int8_t> traffic; // size N: 0=SMOOTH, 1=BUSY, 2=JAM
    std::vector<int> prev_road_stays; // size N: stays from day-1 (0 on day 0)
    Mask128 seen_brands;
};

struct SimDayResult {
    bool valid = false;
    int new_brands = 0;
    int today_brands = 0;
    int servings = 0;
    int refuel_events = 0;
    int jammed_next = 0;
    int congested_next = 0;
    Mask128 brands_mask;
    std::vector<int> end_pos;
    std::vector<int> end_fuel;
    std::vector<int> cur_road_stays; // size N
    std::vector<int8_t> next_traffic; // size N
};

// Exact step-by-step simulator matching src/core/simulator.py
static SimDayResult simulate_day(const Board& B, const DayStateCpp& ds,
                                 const std::vector<std::vector<int>>& actions) {
    SimDayResult res;
    int S = B.day_steps[ds.day];
    int A = B.n_agents;
    if ((int)actions.size() != A) return res;

    // Timeline per agent
    std::vector<std::vector<int>> timeline(A);
    // Events indexed by step 0..S
    // move_start_fuel[a][t] = fuel needed at move initiation t (0 if wait/none)
    std::vector<std::vector<int8_t>> move_start_f(A, std::vector<int8_t>(S + 1, 0));
    // dep_pos[a][t] = next_pos if departure completes at step t, else -1
    std::vector<std::vector<int>> dep_pos(A, std::vector<int>(S + 1, -1));
    std::vector<std::vector<int8_t>> dep_fuel(A, std::vector<int8_t>(S + 1, 0));

    for (int i = 0; i < A; ++i) {
        timeline[i].reserve(S + 1);
        int cur = ds.pos[i];
        int t = 0;
        int knd = ds.kind[i];
        for (int act : actions[i]) {
            if (act < 0) {
                int w = -act;
                if (t + w > S) return res;
                for (int q = 0; q < w; ++q) timeline[i].push_back(cur);
                t += w;
            } else {
                if (act < 0 || act > 5) return res;
                int nxt = B.nbr[cur][act];
                if (nxt < 0) return res;
                int dur = B.step_dur(cur, ds.traffic);
                int fc = B.fuel_cost(cur, knd);
                if (t + dur > S) return res;
                move_start_f[i][t] = (int8_t)fc;
                for (int q = 0; q < dur; ++q) timeline[i].push_back(cur);
                t += dur;
                dep_pos[i][t] = nxt;
                dep_fuel[i][t] = (int8_t)fc;
                cur = nxt;
            }
        }
        if (t != S) return res;
        timeline[i].push_back(cur);
    }

    std::vector<int> cpos = ds.pos;
    std::vector<int> cfuel = ds.fuel;
    std::vector<int> stock = B.spot_stock;
    std::vector<Mask128> got(A);
    Mask128 brands_today;
    int servings = 0, refuels = 0;

    for (int t = 1; t <= S; ++t) {
        // 3a. fuel check at move initiation t-1
        for (int i = 0; i < A; ++i) {
            if (ds.kind[i] == 0 && move_start_f[i][t - 1] > 0) {
                if (cfuel[i] < move_start_f[i][t - 1]) return res;
            }
        }
        // 3b. departures completing at step t
        for (int i = 0; i < A; ++i) {
            if (dep_pos[i][t] >= 0) {
                if (ds.kind[i] == 0) {
                    if (cfuel[i] < dep_fuel[i][t]) return res;
                    cfuel[i] -= dep_fuel[i][t];
                }
                cpos[i] = dep_pos[i][t];
            }
        }
        // 3c. spot collection at step t (agent index order)
        for (int i = 0; i < A; ++i) {
            if (ds.kind[i] == 0) {
                int sp = B.cell_to_spot[cpos[i]];
                if (sp >= 0 && stock[sp] > 0 && !got[i].test(sp)) {
                    stock[sp]--;
                    got[i].set(sp);
                    brands_today.set(B.spot_brand[sp]);
                    servings++;
                }
            }
        }
        // 3d. refueling check at step t
        for (int i = 0; i < A; ++i) {
            if (ds.kind[i] == 0 && cfuel[i] < B.fuel_limit) {
                for (int r = 0; r < A; ++r) {
                    if (ds.kind[r] == 1 && cpos[r] == cpos[i]) {
                        cfuel[i] = B.fuel_limit;
                        refuels++;
                        break;
                    }
                }
            }
        }
    }

    res.valid = true;
    res.brands_mask = brands_today;
    res.today_brands = brands_today.popcount();
    Mask128 fresh = brands_today & (~ds.seen_brands);
    res.new_brands = fresh.popcount();
    res.servings = servings;
    res.refuel_events = refuels;
    res.end_pos = std::move(cpos);
    res.end_fuel = std::move(cfuel);

    // Road stays & next traffic (practice/single-team self-traffic model)
    res.cur_road_stays.assign(B.N, 0);
    for (int t = 1; t <= S; ++t) {
        for (int i = 0; i < A; ++i) {
            int u = timeline[i][t];
            if (B.cells[u] == 1) res.cur_road_stays[u]++;
        }
    }
    res.next_traffic.assign(B.N, 0);
    for (int u : B.road_cells) {
        int load = res.cur_road_stays[u] + (ds.day == 0 ? 0 : ds.prev_road_stays[u]);
        if (load >= B.jam_th) {
            res.next_traffic[u] = 2;
            res.jammed_next++;
        } else if (load >= B.busy_th) {
            res.next_traffic[u] = 1;
            res.congested_next++;
        }
    }
    return res;
}

// Fast Dijkstra tree from a single root
struct LegTree {
    std::vector<int> steps;
    std::vector<int> fuel;
    std::vector<int> prev_u;
    std::vector<int8_t> prev_dir;
};

static LegTree run_dijkstra(const Board& B, const std::vector<int8_t>& traffic, int root,
                            double lam, double kappa, bool kappa_smooth, bool pass_through,
                            double kappa_load = 0.0, const std::vector<int>* prev_stays = nullptr) {
    int N = B.N;
    LegTree tr;
    tr.steps.assign(N, INF_I);
    tr.fuel.assign(N, INF_I);
    tr.prev_u.assign(N, -1);
    tr.prev_dir.assign(N, -1);

    std::vector<double> dist(N, INF_D);
    std::vector<double> step_cost(N, 0.0);
    std::vector<int> ds_of(N, 2), df_of(N, 1);
    int near_jam = std::max(1, B.jam_th - 2);
    int near_busy = std::max(1, B.busy_th - 1);
    for (int u = 0; u < N; ++u) {
        if (B.cells[u] == 3) continue;
        ds_of[u] = B.step_dur(u, traffic);
        df_of[u] = B.fuel_cost(u, 0);
        double pen = 0.0;
        if (B.cells[u] == 1) {
            if (kappa > 0.0 && (!kappa_smooth || traffic[u] == 0)) pen += kappa;
            if (kappa_load > 0.0 && prev_stays != nullptr) {
                int ps = (*prev_stays)[u];
                if (ps + 1 >= B.jam_th) pen += 3.0 * kappa_load;
                else if (ps >= near_jam) pen += 2.0 * kappa_load;
                else if (ps >= near_busy) pen += 1.1 * kappa_load;
                else if (ps >= 1) pen += 0.45 * kappa_load;
                else if (B.busy_th <= 2) pen += 0.30 * kappa_load;
            }
        }
        step_cost[u] = ds_of[u] + pen + lam * df_of[u];
    }
    bool pt = pass_through;

    using PQItem = std::pair<double, int>;
    std::priority_queue<PQItem, std::vector<PQItem>, std::greater<PQItem>> pq;
    dist[root] = 0.0;
    tr.steps[root] = 0;
    tr.fuel[root] = 0;
    pq.push({0.0, root});

    while (!pq.empty()) {
        auto [c, u] = pq.top();
        pq.pop();
        if (c > dist[u]) continue;
        double sc = step_cost[u];
        int du = ds_of[u], fu = df_of[u];
        int su = tr.steps[u], fcur = tr.fuel[u];
        const auto& nb = B.nbr[u];
        for (int d = 0; d < 6; ++d) {
            int v = nb[d];
            if (v < 0) continue;
            double nc = c + sc - ((pt && B.cell_to_spot[v] >= 0) ? 0.004 : 0.0);
            if (nc < dist[v]) {
                dist[v] = nc;
                tr.steps[v] = su + du;
                tr.fuel[v] = fcur + fu;
                tr.prev_u[v] = u;
                tr.prev_dir[v] = (int8_t)d;
                pq.push({nc, v});
            }
        }
    }
    return tr;
}

static void append_directions(const LegTree& tr, int root, int target, std::vector<int>& out) {
    if (root == target) return;
    std::vector<int> rev;
    int v = target;
    while (v != root && v >= 0) {
        rev.push_back((int)tr.prev_dir[v]);
        v = tr.prev_u[v];
    }
    for (int i = (int)rev.size() - 1; i >= 0; --i) out.push_back(rev[i]);
}

// Reverse Dijkstra: exact shortest steps from EVERY cell u -> target (for refuel agent, lam=0)
static std::vector<int> run_reverse_dijkstra_steps(const Board& B, const std::vector<int8_t>& traffic,
                                                   int target, double kappa, bool kappa_smooth,
                                                   double kappa_load = 0.0, const std::vector<int>* prev_stays = nullptr) {
    int N = B.N;
    std::vector<int> steps(N, INF_I);
    std::vector<double> dist(N, INF_D);
    std::vector<int> ds_of(N, 2);
    std::vector<double> sc_of(N, 2.0);
    int near_jam = std::max(1, B.jam_th - 2);
    int near_busy = std::max(1, B.busy_th - 1);
    for (int u = 0; u < N; ++u) {
        if (B.cells[u] == 3) continue;
        ds_of[u] = B.step_dur(u, traffic);
        double pen = 0.0;
        if (B.cells[u] == 1) {
            if (kappa > 0.0 && (!kappa_smooth || traffic[u] == 0)) pen += kappa;
            if (kappa_load > 0.0 && prev_stays != nullptr) {
                int ps = (*prev_stays)[u];
                if (ps >= near_jam) pen += 2.5 * kappa_load;
                else if (ps >= near_busy) pen += 1.2 * kappa_load;
                else if (B.busy_th <= 4) pen += 0.35 * kappa_load;
            }
        }
        sc_of[u] = ds_of[u] + pen;
    }
    using PQItem = std::pair<double, int>;
    std::priority_queue<PQItem, std::vector<PQItem>, std::greater<PQItem>> pq;
    dist[target] = 0.0;
    steps[target] = 0;
    pq.push({0.0, target});
    while (!pq.empty()) {
        auto [c, v] = pq.top();
        pq.pop();
        if (c > dist[v]) continue;
        int sv = steps[v];
        const auto& nb = B.nbr[v];
        for (int d = 0; d < 6; ++d) {
            int u = nb[d];
            if (u < 0) continue;
            double nc = c + sc_of[u];
            if (nc < dist[u]) {
                dist[u] = nc;
                steps[u] = sv + ds_of[u];
                pq.push({nc, u});
            }
        }
    }
    return steps;
}

// Per-thread cached Dijkstra for refuel agent (lam=0)
struct RefuelLegsCache {
    const Board* B;
    const std::vector<int8_t>* traffic;
    double kappa;
    bool kappa_smooth;
    std::unordered_map<int, LegTree> cache;
    std::unordered_map<int, std::vector<int>> rev_cache;
    double kappa_load = 0.0;
    const std::vector<int>* prev_stays = nullptr;

    const LegTree& get(int root) {
        auto it = cache.find(root);
        if (it != cache.end()) return it->second;
        auto [ins, _] = cache.emplace(root, run_dijkstra(*B, *traffic, root, 0.0, kappa, kappa_smooth, false, kappa_load, prev_stays));
        return ins->second;
    }

    const std::vector<int>& get_rev_steps(int target) {
        auto it = rev_cache.find(target);
        if (it != rev_cache.end()) return it->second;
        auto [ins, _] = rev_cache.emplace(target, run_reverse_dijkstra_steps(*B, *traffic, target, kappa, kappa_smooth, kappa_load, prev_stays));
        return ins->second;
    }
};

// Compact M x M matrices for route search (M <= n_spots + n_agents + 6)
struct GraphTables {
    int M = 0;
    double lam = 0.0;
    bool pass_through = false;
    std::vector<int> idx_to_cell;
    std::vector<int> cell_to_idx; // size B.N, -1 if not in tables
    std::vector<int> S_mat;       // M*M, INF_I if unreachable
    std::vector<int> F_mat;       // M*M
    std::vector<double> C_mat;    // M*M
    std::vector<Mask128> pass_mask; // M*M, bitmask of intermediate spot indices (0..n_spots-1)
    std::vector<LegTree> trees;   // size M

    void build(const Board& B, const std::vector<int8_t>& traffic,
               const std::vector<int>& roots_in, double lam_, double kappa, bool kappa_smooth, bool pt,
               double kappa_load = 0.0, const std::vector<int>* prev_stays = nullptr) {
        lam = lam_;
        pass_through = pt;
        cell_to_idx.assign(B.N, -1);
        idx_to_cell.clear();
        for (int c : roots_in) {
            if (cell_to_idx[c] < 0) {
                cell_to_idx[c] = (int)idx_to_cell.size();
                idx_to_cell.push_back(c);
            }
        }
        M = (int)idx_to_cell.size();
        trees.resize(M);
        S_mat.assign(M * M, INF_I);
        F_mat.assign(M * M, INF_I);
        C_mat.assign(M * M, INF_D);
        pass_mask.assign(M * M, Mask128{});

        for (int i = 0; i < M; ++i) {
            int a = idx_to_cell[i];
            trees[i] = run_dijkstra(B, traffic, a, lam, kappa, kappa_smooth, pt, kappa_load, prev_stays);
            const auto& tr = trees[i];
            for (int j = 0; j < M; ++j) {
                int b = idx_to_cell[j];
                int st = tr.steps[b];
                if (st < INF_I) {
                    int fu = tr.fuel[b];
                    S_mat[i * M + j] = st;
                    F_mat[i * M + j] = fu;
                    C_mat[i * M + j] = st + lam * fu;
                    if (pt && i != j) {
                        Mask128 pm;
                        int cur = tr.prev_u[b];
                        while (cur >= 0 && cur != a) {
                            int sp = B.cell_to_spot[cur];
                            if (sp >= 0) pm.set(sp);
                            cur = tr.prev_u[cur];
                        }
                        pass_mask[i * M + j] = pm;
                    }
                }
            }
        }
    }

    inline int s(int ia, int ib) const { return S_mat[ia * M + ib]; }
    inline int f(int ia, int ib) const { return F_mat[ia * M + ib]; }
    inline double c(int ia, int ib) const { return C_mat[ia * M + ib]; }
    inline const Mask128& pm(int ia, int ib) const { return pass_mask[ia * M + ib]; }
};

enum class PlanMode { PLAIN = 0, DEPOT = 1, MOBILE = 2, MEET = 3 };

struct StationWin {
    int node_idx; // index in GraphTables
    int cell;
    int open_at;
    int close_at;
};

struct PatrolTimeline {
    std::vector<int> ready, raw, seg, caps, used, depots;
    bool late = false;
};

struct ObjTuple {
    int new_b = 0;
    int today_b = 0;
    int serv = 0;
    double neg_cost = -INF_D;

    bool operator>(const ObjTuple& o) const {
        if (new_b != o.new_b) return new_b > o.new_b;
        if (today_b != o.today_b) return today_b > o.today_b;
        if (serv != o.serv) return serv > o.serv;
        return neg_cost > o.neg_cost + 1e-12;
    }
    bool operator>=(const ObjTuple& o) const {
        if (new_b != o.new_b) return new_b > o.new_b;
        if (today_b != o.today_b) return today_b > o.today_b;
        if (serv != o.serv) return serv > o.serv;
        return neg_cost >= o.neg_cost - 1e-12;
    }
};

struct RoutePlan {
    const Board* B = nullptr;
    const GraphTables* G = nullptr;
    PlanMode mode = PlanMode::PLAIN;
    int S = 0;
    int tank = 100;
    bool reserve = false;
    int P = 0; // number of patrols
    std::vector<int> patrol_ids; // agent index of each patrol 0..P-1
    std::vector<int> start_idx;  // start node index in G for each patrol 0..P-1
    std::vector<int> fuel0;      // initial fuel of each patrol
    const std::vector<int>* end_targets = nullptr;
    bool stop_after_brands = false;
    int spread_mode = 0; // 0=normal, 1=Voronoi K-dispersion, 2=K-center corner anchors // optional remote-spot end-of-day positioning targets
    std::vector<int> fuel_cap;   // insertion fuel budget (fuel0 + tank for MEET)
    Mask128 seen_brands;

    // Depot / Mobile info
    int depot_idx = -1;
    int open_at = 0;
    std::vector<StationWin> stations;
    std::vector<int> node_to_station; // size G->M, -1 or index into stations
    std::vector<int> back_fuel;       // size G->M, fuel back to depot_idx
    std::vector<int> floor_p;         // size P

    // Meet info (supports up to 2 mandatory meetings per patrol!)
    int rstart_cell = -1;
    RefuelLegsCache* rlegs = nullptr;
    std::vector<std::vector<std::pair<int, int>>> meet_info; // size P: sorted list of (k_in_route, wait)
    std::vector<std::tuple<int, int, int>> schedule; // (patrol_local_idx, cell, meet_step)

    // Mutable route state (node indices in G; spot i has node index i because spots are added first!)
    std::vector<std::vector<int>> route; // size P
    std::vector<int> tot_s, tot_f;
    std::vector<PatrolTimeline> info; // for DEPOT/MOBILE

    void init_common(const Board& board, const GraphTables& gt, const DayStateCpp& ds,
                     PlanMode m, int S_, bool reserve_) {
        B = &board;
        G = &gt;
        mode = m;
        S = S_;
        tank = board.fuel_limit;
        reserve = reserve_;
        seen_brands = ds.seen_brands;
        patrol_ids.clear();
        start_idx.clear();
        fuel0.clear();
        for (int i = 0; i < board.n_agents; ++i) {
            if (ds.kind[i] == 0) {
                patrol_ids.push_back(i);
                start_idx.push_back(gt.cell_to_idx[ds.pos[i]]);
                fuel0.push_back(ds.fuel[i]);
            }
        }
        P = (int)patrol_ids.size();
        fuel_cap = fuel0;
        if (mode == PlanMode::MEET) {
            for (int p = 0; p < P; ++p) {
                bool allow_two = (S > (int)(1.25 * tank)) || (fuel0[p] + tank < (int)(1.5 * S));
                fuel_cap[p] = fuel0[p] + (allow_two ? 2 * tank : tank);
            }
        }
        route.assign(P, {});
        tot_s.assign(P, 0);
        tot_f.assign(P, 0);
        info.resize(P);
        meet_info.assign(P, {});
        schedule.clear();
        node_to_station.assign(gt.M, -1);
        back_fuel.assign(gt.M, INF_I);
        floor_p.assign(P, 0);
    }

    void setup_depot(const std::vector<StationWin>& sts) {
        stations = sts;
        depot_idx = sts.back().node_idx;
        open_at = sts.back().open_at;
        node_to_station.assign(G->M, -1);
        for (int i = 0; i < (int)sts.size(); ++i) node_to_station[sts[i].node_idx] = i;
        back_fuel.assign(G->M, INF_I);
        for (int i = 0; i < G->M; ++i) back_fuel[i] = G->f(i, depot_idx);
        floor_p.assign(P, 0);
        for (int p = 0; p < P; ++p) {
            int bf = back_fuel[start_idx[p]];
            floor_p[p] = (bf >= INF_I) ? -INF_I : std::min(0, fuel0[p] - bf);
        }
        for (int p = 0; p < P; ++p) recompute(p);
    }

    void recompute(int p) {
        const auto& rp = route[p];
        int L = (int)rp.size();
        if (mode == PlanMode::PLAIN || mode == PlanMode::MEET) {
            int s = 0, f = 0, ia = start_idx[p];
            for (int i = 0; i < L; ++i) {
                int ib = rp[i];
                int ls = G->s(ia, ib);
                if (ls >= INF_I) { s = INF_I; f = INF_I; break; }
                s += ls;
                f += G->f(ia, ib);
                ia = ib;
            }
            tot_s[p] = s;
            tot_f[p] = f;
            return;
        }
        // DEPOT or MOBILE
        auto& tl = info[p];
        tl.ready.assign(L + 1, 0);
        tl.raw.assign(L + 1, 0);
        tl.seg.assign(L + 1, 0);
        tl.caps.clear(); tl.caps.push_back(fuel0[p]);
        tl.used.clear(); tl.used.push_back(0);
        tl.depots.clear();
        tl.late = false;
        int t = 0, tf = 0, ia = start_idx[p];
        for (int i = 0; i < L; ++i) {
            int ib = rp[i];
            int ls = G->s(ia, ib);
            int lf = G->f(ia, ib);
            if (ls >= INF_I) {
                t = INF_I; tf = INF_I; tl.used.back() = INF_I;
            } else {
                t += ls;
                tl.used.back() += lf;
                tf += lf;
            }
            tl.raw[i + 1] = t;
            int si = node_to_station[ib];
            if (si >= 0) {
                const auto& sw = stations[si];
                if (sw.open_at > t) t = sw.open_at;
                if (mode == PlanMode::MOBILE && t > sw.close_at) tl.late = true;
                tl.caps.push_back(tank);
                tl.used.push_back(0);
                tl.depots.push_back(i + 1);
            }
            tl.ready[i + 1] = t;
            tl.seg[i + 1] = (int)tl.caps.size() - 1;
            ia = ib;
        }
        tot_s[p] = t;
        tot_f[p] = tf;
    }

    bool feasible_p(int p) const {
        if (mode == PlanMode::PLAIN) {
            return tot_s[p] <= S && tot_f[p] <= fuel0[p];
        }
        if (mode == PlanMode::MEET) {
            int w = 0;
            for (const auto& mw : meet_info[p]) w += mw.second;
            return tot_s[p] + w <= S;
        }
        const auto& tl = info[p];
        if (tl.late || tot_s[p] > S) return false;
        for (size_t i = 0; i < tl.caps.size(); ++i) {
            if (tl.used[i] > tl.caps[i]) return false;
        }
        if (reserve) {
            int end_i = route[p].empty() ? start_idx[p] : route[p].back();
            int bf = back_fuel[end_i];
            if (bf >= INF_I) return floor_p[p] <= -INF_I;
            if (tl.caps.back() - tl.used.back() - bf < floor_p[p]) return false;
        }
        return true;
    }

    bool all_feasible() const {
        for (int p = 0; p < P; ++p) if (!feasible_p(p)) return false;
        return true;
    }

    inline double cost_p(int p) const { return tot_s[p] + G->lam * tot_f[p]; }

    void visit_sets(std::vector<Mask128>& visited, std::vector<int>& visits) const {
        int K = B->n_spots;
        visits.assign(K, 0);
        visited.assign(P, Mask128{});
        for (int p = 0; p < P; ++p) {
            int sc = G->idx_to_cell[start_idx[p]];
            int sp = B->cell_to_spot[sc];
            if (sp >= 0 && visits[sp] < B->spot_stock[sp]) {
                visited[p].set(sp);
                visits[sp]++;
            }
        }
        bool pt = G->pass_through;
        for (int p = 0; p < P; ++p) {
            const auto& rp = route[p];
            int ia = start_idx[p];
            for (int ib : rp) {
                if (pt) {
                    const Mask128& pm = G->pm(ia, ib);
                    if (pm.any()) {
                        uint64_t m = pm.lo;
                        while (m) {
                            int sp = __builtin_ctzll(m); m &= m - 1;
                            if (!visited[p].test(sp) && visits[sp] < B->spot_stock[sp]) {
                                visited[p].set(sp); visits[sp]++;
                            }
                        }
                        m = pm.hi;
                        while (m) {
                            int sp = 64 + __builtin_ctzll(m); m &= m - 1;
                            if (!visited[p].test(sp) && visits[sp] < B->spot_stock[sp]) {
                                visited[p].set(sp); visits[sp]++;
                            }
                        }
                    }
                }
                if (ib < K) {
                    if (!visited[p].test(ib) && visits[ib] < B->spot_stock[ib]) {
                        visited[p].set(ib);
                        visits[ib]++;
                    }
                }
                ia = ib;
            }
        }
    }

    ObjTuple objective() const {
        std::vector<Mask128> visited;
        std::vector<int> visits;
        visit_sets(visited, visits);
        Mask128 today;
        int serv = 0;
        for (int sp = 0; sp < B->n_spots; ++sp) {
            if (visits[sp] > 0) {
                today.set(B->spot_brand[sp]);
                serv += visits[sp];
            }
        }
        double cost = 0.0;
        for (int p = 0; p < P; ++p) cost += cost_p(p);
        if (spread_mode == 1 || spread_mode == 3 || spread_mode == 4 || spread_mode == 5) {
            int enode[16], ecell[16];
            for (int p = 0; p < P; ++p) {
                int at = route[p].empty() ? start_idx[p] : route[p].back();
                enode[p] = at;
                ecell[p] = G->idx_to_cell[at];
            }
            int sum_d = 0, max_d = 0;
            for (int sp = 0; sp < B->n_spots; ++sp) {
                int sc = B->spot_pos[sp];
                int md = INF_I;
                for (int p = 0; p < P; ++p) {
                    int sd;
                    if (spread_mode == 1) {
                        // Traffic-invariant geometric Voronoi dispersion (avoids overfitting to today's transient jams!)
                        sd = B->hex_dist(ecell[p], sc);
                    } else {
                        sd = G->s(enode[p], sp);
                        if (sd >= INF_I) sd = 2 * B->hex_dist(ecell[p], sc);
                    }
                    md = std::min(md, sd);
                }
                sum_d += md;
                if (md > max_d) max_d = md;
            }
            if (spread_mode == 1) {
                int excess = std::max(0, serv - today.popcount());
                serv = -(sum_d + 4 * max_d) - 2 * excess;
            } else if (spread_mode == 3) {
                // spread_mode == 3: keep servings valuable while dispersing endpoints using true step-Voronoi!
                serv = 6 * serv - (sum_d + 4 * max_d);
            } else if (spread_mode == 4) {
                // spread_mode == 4: tighter worst-case reachability (max_d) while still collecting extra servings!
                serv = 3 * serv - (sum_d + 6 * max_d);
            } else {
                // spread_mode == 5: aggressive worst-case Voronoi dispersion while still collecting full C3 (no stop_after_brands)!
                serv = 2 * serv - (sum_d + 8 * max_d);
            }
        } else if (spread_mode == 2 && end_targets != nullptr && !end_targets->empty()) {
            int pen = 0;
            for (int target : *end_targets) {
                int nearest = INF_I;
                for (int p = 0; p < P; ++p) {
                    int at = route[p].empty() ? start_idx[p] : route[p].back();
                    nearest = std::min(nearest, B->hex_dist(G->idx_to_cell[at], target));
                }
                pen += nearest;
            }
            int excess = std::max(0, serv - today.popcount());
            serv = -4 * pen - 2 * excess;
        } else if (end_targets != nullptr && !end_targets->empty()) {
            for (int target : *end_targets) {
                int nearest = INF_I;
                for (int p = 0; p < P; ++p) {
                    int at = route[p].empty() ? start_idx[p] : route[p].back();
                    nearest = std::min(nearest, B->hex_dist(G->idx_to_cell[at], target));
                }
                serv -= 2 * nearest;
            }
        }
        return {(today & (~seen_brands)).popcount(), today.popcount(), serv, -cost};
    }

    struct InsRes {
        bool ok = false;
        double dc = INF_D;
        int k = 0, ds = 0, df = 0;
    };

    InsRes best_insertion(int p, int v, const Mask128* visited_p = nullptr, const Mask128* full_m = nullptr,
                          bool score_pt = false) const {
        InsRes best;
        double best_score = INF_D;
        const auto& rp = route[p];
        int L = (int)rp.size();
        const int M = G->M;
        const int* Sm = G->S_mat.data();
        const int* Fm = G->F_mat.data();
        const double* Cm = G->C_mat.data();
        const int* Sv = Sm + v * M;
        const int* Fv = Fm + v * M;
        const double* Cv = Cm + v * M;
        Mask128 avail_mask;
        bool use_pt_score = score_pt && G->pass_through && visited_p != nullptr && full_m != nullptr;
        if (use_pt_score) {
            avail_mask = (~(*visited_p)) & (~(*full_m));
            avail_mask.clear(v);
        }

        if (mode == PlanMode::PLAIN || mode == PlanMode::MEET) {
            int rem_s = S - tot_s[p];
            int rem_f = fuel_cap[p] - tot_f[p];
            int ia = start_idx[p];
            for (int k = 0; k <= L; ++k) {
                int s1 = Sm[ia * M + v];
                if (s1 < INF_I) {
                    int f1 = Fm[ia * M + v];
                    double c1 = Cm[ia * M + v];
                    int ds, df;
                    double dc;
                    int ib = -1;
                    if (k < L) {
                        ib = rp[k];
                        int s2 = Sv[ib];
                        int s0 = Sm[ia * M + ib];
                        if (s2 >= INF_I || s0 >= INF_I) goto next_k1;
                        ds = s1 + s2 - s0;
                        if (ds > rem_s) goto next_k1;
                        df = f1 + Fv[ib] - Fm[ia * M + ib];
                        if (df > rem_f) goto next_k1;
                        dc = c1 + Cv[ib] - Cm[ia * M + ib];
                    } else {
                        ds = s1; df = f1; dc = c1;
                        if (ds > rem_s || df > rem_f) goto next_k1;
                    }
                    double sc = dc;
                    if (use_pt_score) {
                        Mask128 gain = G->pm(ia, v);
                        if (ib >= 0) gain |= G->pm(v, ib);
                        int bonus = (gain & avail_mask).popcount();
                        if (bonus > 0) sc = (dc > 0.0) ? (dc / (1.0 + 0.85 * bonus)) : (dc - 2.0 * bonus);
                    }
                    if (sc < best_score) {
                        best_score = sc;
                        best = {true, sc, k, ds, df};
                    }
                }
            next_k1:
                if (k < L) ia = rp[k];
            }
            return best;
        }

        // DEPOT or MOBILE
        const auto& tl = info[p];
        int last_seg = (int)tl.caps.size() - 1;
        int cap_last_rem = tl.caps.back() - tl.used.back();
        int fl_p = floor_p[p];
        int end_i = (L == 0) ? start_idx[p] : rp.back();
        int end_back = back_fuel[end_i];
        int v_back = back_fuel[v];
        bool has_depots = !tl.depots.empty();
        bool is_mob = (mode == PlanMode::MOBILE);
        int tot_sp = tot_s[p];
        int ia = start_idx[p];

        for (int k = 0; k <= L; ++k) {
            int s1 = Sm[ia * M + v];
            if (s1 < INF_I) {
                int f1 = Fm[ia * M + v];
                double c1 = Cm[ia * M + v];
                int ds, df;
                double dc;
                int ib = -1;
                if (k < L) {
                    ib = rp[k];
                    int s2 = Sv[ib];
                    int s0 = Sm[ia * M + ib];
                    if (s2 >= INF_I || s0 >= INF_I) goto next_k2;
                    ds = s1 + s2 - s0;
                    df = f1 + Fv[ib] - Fm[ia * M + ib];
                    dc = c1 + Cv[ib] - Cm[ia * M + ib];
                } else {
                    ds = s1; df = f1; dc = c1;
                }
                int g = tl.seg[k];
                if (tl.used[g] + df > tl.caps[g]) goto next_k2;
                if (has_depots) {
                    int shift = ds;
                    bool ok = true;
                    for (int j : tl.depots) {
                        if (j > k && shift != 0) {
                            int rj = tl.raw[j];
                            if (is_mob) {
                                int si = node_to_station[rp[j - 1]];
                                int op = stations[si].open_at, cl = stations[si].close_at;
                                int nw = std::max(rj + shift, op);
                                if (nw > cl) { ok = false; break; }
                                shift = nw - std::max(rj, op);
                            } else {
                                shift = std::max(rj + shift, open_at) - std::max(rj, open_at);
                            }
                        }
                    }
                    if (!ok || tot_sp + shift > S) goto next_k2;
                } else if (tot_sp + ds > S) {
                    goto next_k2;
                }
                if (reserve && g == last_seg) {
                    int bf = (k == L) ? v_back : end_back;
                    if (bf >= INF_I) {
                        if (fl_p > -INF_I) goto next_k2;
                    } else if (cap_last_rem - df - bf < fl_p) {
                        goto next_k2;
                    }
                }
                double sc = dc;
                if (use_pt_score) {
                    Mask128 gain = G->pm(ia, v);
                    if (ib >= 0) gain |= G->pm(v, ib);
                    int bonus = (gain & avail_mask).popcount();
                    if (bonus > 0) sc = (dc > 0.0) ? (dc / (1.0 + 0.85 * bonus)) : (dc - 2.0 * bonus);
                }
                if (sc < best_score) {
                    best_score = sc;
                    best = {true, sc, k, ds, df};
                }
            }
        next_k2:
            if (k < L) ia = rp[k];
        }
        return best;
    }

    void insert_spot(int p, int k, int v, int ds, int df) {
        route[p].insert(route[p].begin() + k, v);
        if (mode == PlanMode::PLAIN || mode == PlanMode::MEET) {
            tot_s[p] += ds;
            tot_f[p] += df;
        } else {
            recompute(p);
        }
    }

    void fill_core(bool hard_first = false) {
        int K = B->n_spots;
        std::vector<Mask128> visited;
        std::vector<int> visits;
        visit_sets(visited, visits);
        Mask128 today;
        for (int sp = 0; sp < K; ++sp) if (visits[sp] > 0) today.set(B->spot_brand[sp]);

        Mask128 full_m;
        for (int sp = 0; sp < K; ++sp) if (visits[sp] >= B->spot_stock[sp]) full_m.set(sp);
        std::vector<InsRes> cache(P * K);
        for (int p = 0; p < P; ++p) {
            for (int v = 0; v < K; ++v) {
                if (!visited[p].test(v) && visits[v] < B->spot_stock[v])
                    cache[p * K + v] = best_insertion(p, v, &visited[p], &full_m, true);
            }
        }
        std::vector<int> cands;
        cands.reserve(K);
        // For hard_first: track per-brand best insertion & feasible patrol count
        std::vector<double> b_min_dc(B->n_brands);
        std::vector<int> b_pat_mask(B->n_brands), b_bp(B->n_brands), b_bv(B->n_brands);

        for (int phase = 0; phase < 3; ++phase) {
            if (stop_after_brands && phase == 2) break;
            while (true) {
                cands.clear();
                for (int v = 0; v < K; ++v) {
                    if (visits[v] >= B->spot_stock[v]) continue;
                    int br = B->spot_brand[v];
                    if (phase == 0 && (seen_brands.test(br) || today.test(br))) continue;
                    if (phase == 1 && today.test(br)) continue;
                    cands.push_back(v);
                }
                if (cands.empty()) break;

                int pick_p = -1, pick_v = -1;
                if (hard_first && phase < 2) {
                    std::fill(b_min_dc.begin(), b_min_dc.end(), INF_D);
                    std::fill(b_pat_mask.begin(), b_pat_mask.end(), 0);
                    for (int v : cands) {
                        int br = B->spot_brand[v];
                        for (int p = 0; p < P; ++p) {
                            if (visited[p].test(v)) continue;
                            const auto& ins = cache[p * K + v];
                            if (ins.ok) {
                                b_pat_mask[br] |= (1 << p);
                                if (ins.dc < b_min_dc[br]) {
                                    b_min_dc[br] = ins.dc;
                                    b_bp[br] = p;
                                    b_bv[br] = v;
                                }
                            }
                        }
                    }
                    int best_neg_npat = -1000;
                    double best_mdc = -INF_D;
                    for (int br = 0; br < B->n_brands; ++br) {
                        if (b_pat_mask[br] == 0) continue;
                        int neg_np = -__builtin_popcount(b_pat_mask[br]);
                        if (neg_np > best_neg_npat || (neg_np == best_neg_npat && b_min_dc[br] > best_mdc)) {
                            best_neg_npat = neg_np;
                            best_mdc = b_min_dc[br];
                            pick_p = b_bp[br];
                            pick_v = b_bv[br];
                        }
                    }
                } else {
                    double best_dc = INF_D;
                    for (int p = 0; p < P; ++p) {
                        for (int v : cands) {
                            if (visited[p].test(v)) continue;
                            const auto& ins = cache[p * K + v];
                            if (ins.ok && ins.dc < best_dc) {
                                best_dc = ins.dc;
                                pick_p = p;
                                pick_v = v;
                            }
                        }
                    }
                }
                if (pick_p < 0) break;
                InsRes ins = cache[pick_p * K + pick_v];
                insert_spot(pick_p, ins.k, pick_v, ins.ds, ins.df);
                if (!visited[pick_p].test(pick_v) && visits[pick_v] < B->spot_stock[pick_v]) {
                    visited[pick_p].set(pick_v);
                    visits[pick_v]++;
                    if (visits[pick_v] >= B->spot_stock[pick_v]) full_m.set(pick_v);
                    today.set(B->spot_brand[pick_v]);
                }
                if (G->pass_through) {
                    const auto& rp = route[pick_p];
                    int prev_n = (ins.k == 0) ? start_idx[pick_p] : rp[ins.k - 1];
                    auto mark_pm = [&](int ia, int ib) {
                        const Mask128& pm = G->pm(ia, ib);
                        uint64_t m = pm.lo;
                        while (m) {
                            int u = __builtin_ctzll(m); m &= m - 1;
                            if (!visited[pick_p].test(u) && visits[u] < B->spot_stock[u]) {
                                visited[pick_p].set(u); visits[u]++;
                                if (visits[u] >= B->spot_stock[u]) full_m.set(u);
                                today.set(B->spot_brand[u]);
                            }
                        }
                        m = pm.hi;
                        while (m) {
                            int u = 64 + __builtin_ctzll(m); m &= m - 1;
                            if (!visited[pick_p].test(u) && visits[u] < B->spot_stock[u]) {
                                visited[pick_p].set(u); visits[u]++;
                                if (visits[u] >= B->spot_stock[u]) full_m.set(u);
                                today.set(B->spot_brand[u]);
                            }
                        }
                    };
                    mark_pm(prev_n, pick_v);
                    if (ins.k + 1 < (int)rp.size()) mark_pm(pick_v, rp[ins.k + 1]);
                }
                for (int u = 0; u < K; ++u) {
                    if (visited[pick_p].test(u) || visits[u] >= B->spot_stock[u])
                        cache[pick_p * K + u].ok = false;
                    else
                        cache[pick_p * K + u] = best_insertion(pick_p, u, &visited[pick_p], &full_m, true);
                }
            }
        }
    }

    void fill(bool hard_first = false) {
        fill_core(hard_first);
        if (mode == PlanMode::MEET) compile_meet();
    }

    void prefix_p(int p, std::vector<int>& ts, std::vector<int>& fs) const {
        const auto& rp = route[p];
        ts.resize(rp.size());
        fs.resize(rp.size());
        int s = 0, f = 0, ia = start_idx[p];
        for (size_t i = 0; i < rp.size(); ++i) {
            int ib = rp[i];
            s += G->s(ia, ib);
            f += G->f(ia, ib);
            ts[i] = s;
            fs[i] = f;
            ia = ib;
        }
    }

    void compile_meet() {
        meet_info.assign(P, {});
        schedule.clear();
        struct NeedP {
            int p;
            int n_refills = 1; // 1 or 2
            std::vector<int> ts, fs, ks1; // k = -1 means meet at start_idx[p] before first move!
            int no_meet_keep = 0;
        };
        auto ts_of = [](const NeedP& np, int k) -> int { return (k < 0) ? 0 : np.ts[k]; };
        auto fs_of = [](const NeedP& np, int k) -> int { return (k < 0) ? 0 : np.fs[k]; };

        std::vector<NeedP> need;
        std::vector<bool> is_need(P, false);
        bool any_two = false;
        for (int p = 0; p < P; ++p) {
            while (true) {
                std::vector<int> ts, fs;
                prefix_p(p, ts, fs);
                if (fs.empty() || fs.back() <= fuel0[p]) break;
                int L = (int)fs.size();
                int k0 = 0;
                while (k0 < L && fs[k0] <= fuel0[p]) k0++;
                // Check 1-refill feasible windows (including k=-1 start-cell refill when fs.back() <= tank!)
                std::vector<int> ks1;
                if (fs.back() <= tank) ks1.push_back(-1);
                for (int k = 0; k < k0; ++k) {
                    if (fs.back() - fs[k] <= tank) ks1.push_back(k);
                }
                if (!ks1.empty()) {
                    need.push_back({p, 1, std::move(ts), std::move(fs), std::move(ks1), k0});
                    is_need[p] = true;
                    break;
                }
                // Check 2-refill feasible windows if allowed by fuel_cap
                if (fuel_cap[p] >= fuel0[p] + 2 * tank && fs.back() <= fuel0[p] + 2 * tank) {
                    std::vector<int> ks2_first;
                    for (int k1 = -1; k1 < k0; ++k1) {
                        int f1 = (k1 < 0) ? 0 : fs[k1];
                        bool ok2 = false;
                        for (int k2 = k1 + 1; k2 < L; ++k2) {
                            if (fs[k2] - f1 > tank) break;
                            if (fs.back() - fs[k2] <= tank) { ok2 = true; break; }
                        }
                        if (ok2) ks2_first.push_back(k1);
                    }
                    if (!ks2_first.empty()) {
                        need.push_back({p, 2, std::move(ts), std::move(fs), std::move(ks2_first), k0});
                        is_need[p] = true;
                        any_two = true;
                        break;
                    }
                }
                route[p].pop_back();
                recompute(p);
            }
        }
        if (need.empty()) return;

        // Base brands from parked spots and non-need patrols
        Mask128 base_b;
        for (int p = 0; p < P; ++p) {
            int sc = G->idx_to_cell[start_idx[p]];
            int sp = B->cell_to_spot[sc];
            if (sp >= 0) base_b.set(B->spot_brand[sp]);
            if (!is_need[p]) {
                int ia = start_idx[p];
                for (int v : route[p]) {
                    if (v < B->n_spots) base_b.set(B->spot_brand[v]);
                    if (G->pass_through) {
                        const Mask128& pm = G->pm(ia, v);
                        uint64_t m = pm.lo;
                        while (m) { int u = __builtin_ctzll(m); m &= m - 1; base_b.set(B->spot_brand[u]); }
                        m = pm.hi;
                        while (m) { int u = 64 + __builtin_ctzll(m); m &= m - 1; base_b.set(B->spot_brand[u]); }
                    }
                    ia = v;
                }
            }
        }

        double t1_f = 0.35 * tank, t2_f = 0.65 * tank;
        auto fuel_u = [&](int ef) -> double {
            return ef + 3.0 * std::min((double)ef, t1_f) + 1.5 * std::min((double)ef, t2_f);
        };

        bool has_best = false;
        std::tuple<int, int, int, double, int> best_ev;
        std::vector<std::vector<std::pair<int, int>>> best_meet(P);
        std::vector<std::tuple<int, int, int>> best_sched;
        std::vector<int> best_keep(P, -1);

        int m_cnt = (int)need.size();

        if (!any_two) {
            // Fast exact 1-refill permutation scheduler (unchanged speed on short/medium days!)
            std::vector<std::vector<int>> orders;
            if (m_cnt <= 4) {
                std::vector<int> perm(m_cnt);
                std::iota(perm.begin(), perm.end(), 0);
                do { orders.push_back(perm); } while (std::next_permutation(perm.begin(), perm.end()));
            } else {
                std::vector<int> o1(m_cnt), o2(m_cnt);
                std::iota(o1.begin(), o1.end(), 0);
                std::iota(o2.begin(), o2.end(), 0);
                std::sort(o1.begin(), o1.end(), [&](int a, int b) {
                    return ts_of(need[a], need[a].ks1.back()) < ts_of(need[b], need[b].ks1.back());
                });
                std::sort(o2.begin(), o2.end(), [&](int a, int b) {
                    return ts_of(need[a], need[a].ks1.front()) < ts_of(need[b], need[b].ks1.front());
                });
                orders.push_back(o1);
                orders.push_back(o2);
            }

            for (const auto& ord : orders) {
                for (int pref_early = 0; pref_early < 2; ++pref_early) {
                    int t = 0, cell = rstart_cell;
                    std::vector<std::vector<std::pair<int, int>>> cur_meet(P);
                    std::vector<std::tuple<int, int, int>> cur_sched;
                    std::vector<int> cur_keep(P, -1);
                    Mask128 br = base_b;
                    int serv = 0;
                    double fu = 0.0;

                    for (int idx_o = 0; idx_o < m_cnt; ++idx_o) {
                        const auto& np = need[ord[idx_o]];
                        int p = np.p;
                        const auto& steps = rlegs->get(cell).steps;
                        const auto& rp = route[p];
                        int L = (int)rp.size();

                        bool fk = false;
                        std::tuple<int, int, int> best_k_key;
                        int bk = -2, bck = -1, bm = 0, bw = 0, bkeep = 0, bef = 0;

                        for (int k : np.ks1) {
                            int ck = (k < 0) ? G->idx_to_cell[start_idx[p]] : G->idx_to_cell[rp[k]];
                            int d = (ck == cell) ? 0 : steps[ck];
                            if (d >= INF_I) continue;
                            int a = ts_of(np, k);
                            int m = (k < 0) ? std::max(1, t + d) : std::max(a, t + d);
                            if (m > S) continue;
                            int w = m - a;
                            int keep = L;
                            int min_keep = std::max(1, k + 1);
                            while (keep > min_keep && np.ts[keep - 1] + w > S) keep--;
                            if (keep <= 0 || np.ts[keep - 1] + w > S) continue;
                            int cuts = L - keep;
                            int ef = tank - (np.fs[keep - 1] - fs_of(np, k));
                            std::tuple<int, int, int> key = (pref_early && idx_o < m_cnt - 1)
                                ? std::make_tuple(-cuts, -m, ef)
                                : std::make_tuple(-cuts, ef, -m);
                            if (!fk || key > best_k_key) {
                                fk = true; best_k_key = key;
                                bk = k; bck = ck; bm = m; bw = w; bkeep = keep; bef = ef;
                            }
                        }

                        int used_keep;
                        if (!fk) {
                            used_keep = np.no_meet_keep;
                            int ef = fuel0[p] - (used_keep > 0 ? np.fs[used_keep - 1] : 0);
                            fu += fuel_u(ef);
                        } else {
                            used_keep = bkeep;
                            cur_meet[p].push_back({bk, bw});
                            cur_sched.push_back({p, bck, bm});
                            fu += fuel_u(bef);
                            t = bm; cell = bck;
                        }
                        cur_keep[p] = used_keep;
                        serv += used_keep;
                        int ia = start_idx[p];
                        for (int i = 0; i < used_keep; ++i) {
                            int v = rp[i];
                            if (v < B->n_spots) br.set(B->spot_brand[v]);
                            if (G->pass_through) {
                                const Mask128& pm = G->pm(ia, v);
                                uint64_t mm = pm.lo;
                                while (mm) { int u = __builtin_ctzll(mm); mm &= mm - 1; br.set(B->spot_brand[u]); }
                                mm = pm.hi;
                                while (mm) { int u = 64 + __builtin_ctzll(mm); mm &= mm - 1; br.set(B->spot_brand[u]); }
                            }
                            ia = v;
                        }
                    }
                    auto ev = std::make_tuple((br & (~seen_brands)).popcount(), br.popcount(), serv, fu, -t);
                    if (!has_best || ev > best_ev) {
                        has_best = true;
                        best_ev = ev;
                        best_meet = std::move(cur_meet);
                        best_sched = std::move(cur_sched);
                        best_keep = std::move(cur_keep);
                    }
                }
            }
        } else {
            // Multi-refill (1 or 2 meetings per patrol) scheduler supporting arbitrary interleaving & k=-1!
            struct Ev { int ni; int stage; };
            std::vector<std::vector<Ev>> ev_orders;
            std::vector<int> p_idx(m_cnt);
            std::iota(p_idx.begin(), p_idx.end(), 0);
            std::vector<std::vector<int>> p_perms;
            if (m_cnt <= 3) {
                do { p_perms.push_back(p_idx); } while (std::next_permutation(p_idx.begin(), p_idx.end()));
            } else {
                auto p1 = p_idx, p2 = p_idx, p3 = p_idx, p4 = p_idx;
                std::sort(p1.begin(), p1.end(), [&](int a, int b) {
                    return ts_of(need[a], need[a].ks1.back()) < ts_of(need[b], need[b].ks1.back());
                });
                std::sort(p2.begin(), p2.end(), [&](int a, int b) {
                    return ts_of(need[a], need[a].ks1.front()) < ts_of(need[b], need[b].ks1.front());
                });
                std::sort(p3.begin(), p3.end(), [&](int a, int b) {
                    return need[a].n_refills > need[b].n_refills || (need[a].n_refills == need[b].n_refills && need[a].ts.size() > need[b].ts.size());
                });
                std::reverse(p4.begin(), p4.end());
                p_perms = {p1, p2, p3, p4};
            }
            for (const auto& pp : p_perms) {
                std::vector<Ev> o;
                for (int ni : pp) o.push_back({ni, 0});
                for (int ni : pp) if (need[ni].n_refills == 2) o.push_back({ni, 1});
                ev_orders.push_back(std::move(o));
            }
            {
                std::vector<std::tuple<int, int, int>> timed;
                for (int ni = 0; ni < m_cnt; ++ni) {
                    int k1 = need[ni].ks1.back();
                    timed.push_back({ts_of(need[ni], k1), ni, 0});
                    if (need[ni].n_refills == 2) {
                        int k2 = k1 + 1;
                        int f1 = fs_of(need[ni], k1);
                        while (k2 + 1 < (int)need[ni].fs.size() && need[ni].fs[k2 + 1] - f1 <= tank) k2++;
                        timed.push_back({need[ni].ts[k2], ni, 1});
                    }
                }
                std::sort(timed.begin(), timed.end());
                std::vector<Ev> o;
                for (auto [_, ni, st] : timed) o.push_back({ni, st});
                ev_orders.push_back(std::move(o));
            }

            for (const auto& ord : ev_orders) {
                for (int pref_early = 0; pref_early < 2; ++pref_early) {
                    int t = 0, cell = rstart_cell;
                    std::vector<std::vector<std::pair<int, int>>> cur_meet(P);
                    std::vector<std::tuple<int, int, int>> cur_sched;
                    std::vector<int> k1_of(m_cnt, -2), w1_of(m_cnt, 0);

                    for (size_t ei = 0; ei < ord.size(); ++ei) {
                        int ni = ord[ei].ni;
                        int stage = ord[ei].stage;
                        const auto& np = need[ni];
                        int p = np.p;
                        const auto& rp = route[p];
                        int L = (int)rp.size();
                        const auto& steps = rlegs->get(cell).steps;

                        if (stage == 0) {
                            bool fk = false;
                            std::tuple<int, int, int> best_k_key;
                            int bk = -2, bck = -1, bm = 0, bw = 0;
                            for (int k : np.ks1) {
                                int ck = (k < 0) ? G->idx_to_cell[start_idx[p]] : G->idx_to_cell[rp[k]];
                                int d = (ck == cell) ? 0 : steps[ck];
                                if (d >= INF_I) continue;
                                int a = ts_of(np, k);
                                int m = (k < 0) ? std::max(1, t + d) : std::max(a, t + d);
                                if (m > S) continue;
                                int w = m - a;
                                int keep = L;
                                int min_keep = std::max(1, k + 1);
                                while (keep > min_keep && np.ts[keep - 1] + w > S) keep--;
                                if (keep <= 0 || np.ts[keep - 1] + w > S) continue;
                                int cuts = L - keep;
                                int ef = (np.n_refills == 1) ? (tank - (np.fs[keep - 1] - fs_of(np, k))) : fs_of(np, k);
                                std::tuple<int, int, int> key = (pref_early && ei + 1 < ord.size())
                                    ? std::make_tuple(-cuts, -m, ef)
                                    : std::make_tuple(-cuts, ef, -m);
                                if (!fk || key > best_k_key) {
                                    fk = true; best_k_key = key; bk = k; bck = ck; bm = m; bw = w;
                                }
                            }
                            if (fk) {
                                k1_of[ni] = bk; w1_of[ni] = bw;
                                cur_meet[p].push_back({bk, bw});
                                cur_sched.push_back({p, bck, bm});
                                t = bm; cell = bck;
                            }
                        } else {
                            int k1 = k1_of[ni];
                            if (k1 < -1) continue;
                            int w1 = w1_of[ni];
                            int f1 = fs_of(np, k1);
                            bool fk = false;
                            std::tuple<int, int, int> best_k_key;
                            int bk = -2, bck = -1, bm = 0, bw = 0;
                            for (int k2 = k1 + 1; k2 < L; ++k2) {
                                if (np.fs[k2] - f1 > tank) break;
                                int ck = G->idx_to_cell[rp[k2]];
                                int d = (ck == cell) ? 0 : steps[ck];
                                if (d >= INF_I) continue;
                                int a = np.ts[k2] + w1;
                                int m = std::max(a, t + d);
                                if (m > S) continue;
                                int w2 = m - a;
                                int keep = L;
                                while (keep > k2 + 1 && (np.ts[keep - 1] + w1 + w2 > S || np.fs[keep - 1] - np.fs[k2] > tank))
                                    keep--;
                                if (np.ts[keep - 1] + w1 + w2 > S || np.fs[keep - 1] - np.fs[k2] > tank) continue;
                                int cuts = L - keep;
                                int ef = tank - (np.fs[keep - 1] - np.fs[k2]);
                                std::tuple<int, int, int> key = (pref_early && ei + 1 < ord.size())
                                    ? std::make_tuple(-cuts, -m, ef)
                                    : std::make_tuple(-cuts, ef, -m);
                                if (!fk || key > best_k_key) {
                                    fk = true; best_k_key = key; bk = k2; bck = ck; bm = m; bw = w2;
                                }
                            }
                            if (fk) {
                                cur_meet[p].push_back({bk, bw});
                                cur_sched.push_back({p, bck, bm});
                                t = bm; cell = bck;
                            }
                        }
                    }

                    // Finalize valid keep length & evaluate
                    std::vector<int> cur_keep(P, -1);
                    Mask128 br = base_b;
                    int serv = 0;
                    double fu = 0.0;
                    for (int ni = 0; ni < m_cnt; ++ni) {
                        const auto& np = need[ni];
                        int p = np.p;
                        const auto& rp = route[p];
                        int L = (int)rp.size();
                        int used_keep = 0, ef = fuel0[p];
                        if (cur_meet[p].empty()) {
                            used_keep = np.no_meet_keep;
                            ef = fuel0[p] - (used_keep > 0 ? np.fs[used_keep - 1] : 0);
                        } else {
                            int tot_w = 0;
                            for (const auto& mw : cur_meet[p]) tot_w += mw.second;
                            int last_k = cur_meet[p].back().first;
                            int last_f = fs_of(np, last_k);
                            int keep = L;
                            int min_keep = std::max(1, last_k + 1);
                            while (keep > min_keep && (np.ts[keep - 1] + tot_w > S || np.fs[keep - 1] - last_f > tank))
                                keep--;
                            used_keep = keep;
                            ef = tank - (np.fs[keep - 1] - last_f);
                        }
                        cur_keep[p] = used_keep;
                        fu += fuel_u(ef);
                        serv += used_keep;
                        int ia = start_idx[p];
                        for (int i = 0; i < used_keep; ++i) {
                            int v = rp[i];
                            if (v < B->n_spots) br.set(B->spot_brand[v]);
                            if (G->pass_through) {
                                const Mask128& pm = G->pm(ia, v);
                                uint64_t mm = pm.lo;
                                while (mm) { int u = __builtin_ctzll(mm); mm &= mm - 1; br.set(B->spot_brand[u]); }
                                mm = pm.hi;
                                while (mm) { int u = 64 + __builtin_ctzll(mm); mm &= mm - 1; br.set(B->spot_brand[u]); }
                            }
                            ia = v;
                        }
                    }
                    auto ev = std::make_tuple((br & (~seen_brands)).popcount(), br.popcount(), serv, fu, -t);
                    if (!has_best || ev > best_ev) {
                        has_best = true;
                        best_ev = ev;
                        best_meet = std::move(cur_meet);
                        best_sched = std::move(cur_sched);
                        best_keep = std::move(cur_keep);
                    }
                }
            }
        }

        for (int p = 0; p < P; ++p) {
            if (best_keep[p] >= 0 && best_keep[p] < (int)route[p].size()) {
                route[p].resize(best_keep[p]);
                recompute(p);
            }
        }
        meet_info = std::move(best_meet);
        schedule = std::move(best_sched);
    }

    void add_depot(int p) {
        auto orig = route[p];
        int L = (int)orig.size();
        bool found = false;
        double best_c = INF_D;
        int best_k = -1, best_st = -1;
        for (const auto& sw : stations) {
            int st_i = sw.node_idx;
            for (int k = 0; k <= L; ++k) {
                if ((k > 0 && orig[k - 1] == st_i) || (k < L && orig[k] == st_i)) continue;
                route[p] = orig;
                route[p].insert(route[p].begin() + k, st_i);
                recompute(p);
                if (feasible_p(p)) {
                    double c = cost_p(p);
                    if (!found || c < best_c) {
                        found = true; best_c = c; best_k = k; best_st = st_i;
                    }
                }
            }
        }
        route[p] = orig;
        if (found) route[p].insert(route[p].begin() + best_k, best_st);
        recompute(p);
    }

    void repair(int p) {
        while (!route[p].empty() && !feasible_p(p)) {
            route[p].pop_back();
            recompute(p);
        }
    }

    // Fast beam search build patrol-by-patrol (supports arbitrary patrol order, pass-through & pool collection)
    void beam_build(int width, bool brands_first,
                    std::vector<std::unordered_map<Mask128, std::pair<double, std::vector<int>>, Mask128Hash>>* pool = nullptr,
                    const std::vector<int>* patrol_order = nullptr) {
        int K = B->n_spots;
        const int M = G->M;
        // Precompute outgoing sorted spot options from each node
        struct Opt { int d, v, f, br, back; };
        std::vector<std::vector<Opt>> opts(M);
        for (int u = 0; u < M; ++u) {
            opts[u].reserve(K);
            for (int v = 0; v < K; ++v) {
                int st = G->s(u, v);
                if (st < INF_I) {
                    opts[u].push_back({st, v, G->f(u, v), B->spot_brand[v], reserve ? back_fuel[v] : 0});
                }
            }
            std::sort(opts[u].begin(), opts[u].end(), [](const Opt& a, const Opt& b) {
                if (a.d != b.d) return a.d < b.d;
                return a.v < b.v;
            });
        }

        std::vector<int> visits(K, 0);
        std::vector<int> parked(P, -1);
        Mask128 today_b;
        for (int p = 0; p < P; ++p) {
            int sc = G->idx_to_cell[start_idx[p]];
            int sp = B->cell_to_spot[sc];
            if (sp >= 0 && visits[sp] < B->spot_stock[sp]) {
                parked[p] = sp;
                visits[sp]++;
                today_b.set(B->spot_brand[sp]);
            }
        }

        struct State {
            int new_b, new_t, serv, stp, fu, node;
            Mask128 mask, bmask;
            std::vector<int> path;
        };
        struct Key {
            int node;
            Mask128 mask;
            bool operator==(const Key& o) const { return node == o.node && mask == o.mask; }
        };
        struct KeyHash {
            size_t operator()(const Key& k) const noexcept {
                return Mask128Hash{}(k.mask) ^ (size_t(k.node) * 0x9e3779b9ULL);
            }
        };

        std::vector<int> porder(P);
        if (patrol_order && (int)patrol_order->size() == P) porder = *patrol_order;
        else std::iota(porder.begin(), porder.end(), 0);

        for (int p : porder) {
            int cap = fuel_cap[p];
            int fl = reserve ? floor_p[p] : 0;
            Mask128 full_mask;
            for (int v = 0; v < K; ++v) if (visits[v] >= B->spot_stock[v]) full_mask.set(v);
            Mask128 mask0;
            if (parked[p] >= 0) mask0.set(parked[p]);

            std::vector<State> beam;
            beam.push_back({0, 0, 0, 0, 0, start_idx[p], mask0, Mask128{}, {}});
            int best_nb = 0, best_nt = 0, best_sv = 0, best_neg_t = 0;
            std::vector<int> best_path;

            while (!beam.empty()) {
                std::unordered_map<Key, State, KeyHash> nxt;
                nxt.reserve(beam.size() * 8);
                for (const auto& st : beam) {
                    Mask128 blocked = st.mask | full_mask;
                    Mask128 have_b = st.bmask | today_b;
                    for (const auto& o : opts[st.node]) {
                        int t = st.stp + o.d;
                        if (t > S) break;
                        if (blocked.test(o.v)) continue;
                        int f = st.fu + o.f;
                        if (f > cap) continue;
                        if (reserve && (o.back >= INF_I ? (fl > -INF_I) : (cap - f - o.back < fl))) continue;

                        Mask128 nmask = st.mask;
                        nmask.set(o.v);
                        Mask128 nbmask = st.bmask;
                        int add_nb = 0, add_nt = 0, add_sv = 1;
                        if (brands_first) {
                            if (!have_b.test(o.br)) {
                                add_nt++;
                                if (!seen_brands.test(o.br)) add_nb++;
                                nbmask.set(o.br);
                            }
                        }
                        if (G->pass_through) {
                            Mask128 extra = G->pm(st.node, o.v) & (~blocked) & (~nmask);
                            if (extra.any()) {
                                nmask |= extra;
                                auto proc = [&](uint64_t bits, int base) {
                                    while (bits) {
                                        int u = base + __builtin_ctzll(bits); bits &= bits - 1;
                                        add_sv++;
                                        if (brands_first) {
                                            int ubr = B->spot_brand[u];
                                            if (!(have_b.test(ubr) || nbmask.test(ubr))) {
                                                add_nt++;
                                                if (!seen_brands.test(ubr)) add_nb++;
                                                nbmask.set(ubr);
                                            }
                                        }
                                    }
                                };
                                proc(extra.lo, 0);
                                proc(extra.hi, 64);
                            }
                        }
                        int v_nb = brands_first ? (st.new_b + add_nb) : 0;
                        int v_nt = brands_first ? (st.new_t + add_nt) : 0;
                        int v_sv = st.serv + add_sv;
                        Key key{o.v, nmask};
                        auto it = nxt.find(key);
                        auto better = [&](const State& old) {
                            if (v_nb != old.new_b) return v_nb > old.new_b;
                            if (v_nt != old.new_t) return v_nt > old.new_t;
                            if (G->pass_through && v_sv != old.serv) return v_sv > old.serv;
                            if (t != old.stp) return t < old.stp;
                            return f < old.fu;
                        };
                        if (it == nxt.end() || better(it->second)) {
                            State ns{v_nb, v_nt, v_sv, t, f, o.v, nmask, nbmask, st.path};
                            ns.path.push_back(o.v);
                            nxt[key] = std::move(ns);
                        }
                    }
                }
                if (nxt.empty()) break;
                beam.clear();
                beam.reserve(nxt.size());
                for (auto& kv : nxt) beam.push_back(std::move(kv.second));
                auto cmp = [&](const State& a, const State& b) {
                    if (a.new_b != b.new_b) return a.new_b > b.new_b;
                    if (a.new_t != b.new_t) return a.new_t > b.new_t;
                    if (G->pass_through && a.serv != b.serv) return a.serv > b.serv;
                    if (a.stp != b.stp) return a.stp < b.stp;
                    return a.fu < b.fu;
                };
                if ((int)beam.size() > width) {
                    std::nth_element(beam.begin(), beam.begin() + width, beam.end(), cmp);
                    beam.resize(width);
                }
                std::sort(beam.begin(), beam.end(), cmp);
                const auto& top = beam[0];
                auto top_key = std::make_tuple(top.new_b, top.new_t, top.serv, -top.stp);
                auto bst_key = std::make_tuple(best_nb, best_nt, best_sv, best_neg_t);
                if (top_key > bst_key) {
                    best_nb = top.new_b; best_nt = top.new_t; best_sv = top.serv; best_neg_t = -top.stp;
                    best_path = top.path;
                }
                if (pool != nullptr) {
                    int keep_p = std::min((int)beam.size(), 24);
                    for (int bi = 0; bi < keep_p; ++bi) {
                        const auto& bs = beam[bi];
                        double bc = bs.stp + G->lam * bs.fu;
                        auto& mp = (*pool)[p];
                        auto pit = mp.find(bs.mask);
                        if (pit == mp.end() || bc < pit->second.first) {
                            mp[bs.mask] = {bc, bs.path};
                        }
                    }
                }
            }
            route[p] = best_path;
            recompute(p);
            int ia = start_idx[p];
            for (int v : route[p]) {
                if (G->pass_through) {
                    const Mask128& pm = G->pm(ia, v);
                    auto upd = [&](uint64_t bits, int base) {
                        while (bits) {
                            int u = base + __builtin_ctzll(bits); bits &= bits - 1;
                            if (visits[u] < B->spot_stock[u]) { visits[u]++; today_b.set(B->spot_brand[u]); }
                        }
                    };
                    upd(pm.lo, 0); upd(pm.hi, 64);
                }
                if (v < K) { visits[v]++; today_b.set(B->spot_brand[v]); }
                ia = v;
            }
        }
        if (mode == PlanMode::MEET) compile_meet();
    }

    void ruin(std::mt19937_64& rng, bool miss_brand) {
        if ((mode == PlanMode::DEPOT || mode == PlanMode::MOBILE) && std::uniform_real_distribution<double>(0, 1)(rng) < 0.35) {
            int p = (int)(rng() % P);
            std::vector<int> stops;
            for (int i = 0; i < (int)route[p].size(); ++i) {
                if (node_to_station[route[p][i]] >= 0) stops.push_back(i);
            }
            if (!stops.empty() && (mode == PlanMode::DEPOT || (rng() & 1))) {
                int idx = stops[rng() % stops.size()];
                route[p].erase(route[p].begin() + idx);
                recompute(p);
            } else {
                add_depot(p);
            }
            for (int q = 0; q < P; ++q) repair(q);
            return;
        }

        // Collect all planned visits (p, idx_in_route, node)
        std::vector<std::tuple<int, int, int>> planned;
        for (int p = 0; p < P; ++p)
            for (int i = 0; i < (int)route[p].size(); ++i)
                planned.push_back({p, i, route[p][i]});
        if (planned.empty()) return;

        int op = (int)(rng() % (miss_brand ? 5 : 4));
        std::vector<std::vector<bool>> drop(P);
        for (int p = 0; p < P; ++p) drop[p].assign(route[p].size(), false);

        if (op == 0) {
            double q = std::uniform_real_distribution<double>(0.10, 0.35)(rng);
            std::uniform_real_distribution<double> u01(0.0, 1.0);
            int dropped = 0;
            for (auto [p, i, v] : planned) {
                if (u01(rng) < q) { drop[p][i] = true; dropped++; }
            }
            if (dropped == 0) {
                auto [p, i, _] = planned[rng() % planned.size()];
                drop[p][i] = true;
            }
        } else if (op == 1) {
            auto [_p, _i, centre] = planned[rng() % planned.size()];
            int max_k = std::max(2, (int)planned.size() / 4);
            int k = 2 + (int)(rng() % (max_k - 1));
            std::vector<std::pair<double, int>> dists;
            dists.reserve(planned.size());
            for (int idx = 0; idx < (int)planned.size(); ++idx) {
                int v = std::get<2>(planned[idx]);
                double d = std::min(G->c(centre, v), G->c(v, centre));
                dists.push_back({d, idx});
            }
            k = std::min(k, (int)dists.size());
            std::nth_element(dists.begin(), dists.begin() + k, dists.end());
            for (int j = 0; j < k; ++j) {
                auto [p, i, _] = planned[dists[j].second];
                drop[p][i] = true;
            }
        } else if (op == 2) {
            std::vector<int> non_empty;
            for (int p = 0; p < P; ++p) if (!route[p].empty()) non_empty.push_back(p);
            int p = non_empty[rng() % non_empty.size()];
            std::fill(drop[p].begin(), drop[p].end(), true);
        } else if (op == 3) {
            // Two-patrol partial ruin (shifts spots across patrol boundaries)
            std::vector<int> non_empty;
            for (int p = 0; p < P; ++p) if (!route[p].empty()) non_empty.push_back(p);
            int cnt = std::min(2, (int)non_empty.size());
            std::uniform_real_distribution<double> u01(0.0, 1.0);
            for (int t = 0; t < cnt; ++t) {
                int p = non_empty[rng() % non_empty.size()];
                for (int i = 0; i < (int)route[p].size(); ++i)
                    if (u01(rng) < 0.45) drop[p][i] = true;
            }
        } else {
            // Brand-targeted ruin: find a missed brand spot and clear nearby visits
            std::vector<Mask128> vis;
            std::vector<int> vcnt;
            visit_sets(vis, vcnt);
            Mask128 tb;
            for (int sp = 0; sp < B->n_spots; ++sp) if (vcnt[sp] > 0) tb.set(B->spot_brand[sp]);
            std::vector<int> missed;
            for (int sp = 0; sp < B->n_spots; ++sp) if (!tb.test(B->spot_brand[sp])) missed.push_back(sp);
            if (!missed.empty()) {
                int target = missed[rng() % missed.size()];
                std::vector<std::pair<double, int>> dists;
                for (int idx = 0; idx < (int)planned.size(); ++idx) {
                    int v = std::get<2>(planned[idx]);
                    dists.push_back({std::min(G->c(target, v), G->c(v, target)), idx});
                }
                int k = std::min((int)dists.size(), std::max(4, (int)planned.size() / 3));
                std::nth_element(dists.begin(), dists.begin() + k, dists.end());
                for (int j = 0; j < k; ++j) {
                    auto [p, i, _] = planned[dists[j].second];
                    drop[p][i] = true;
                }
            }
        }

        for (int p = 0; p < P; ++p) {
            bool any_d = false;
            for (bool b : drop[p]) if (b) { any_d = true; break; }
            if (any_d) {
                std::vector<int> nr;
                nr.reserve(route[p].size());
                for (int i = 0; i < (int)route[p].size(); ++i) if (!drop[p][i]) nr.push_back(route[p][i]);
                route[p] = std::move(nr);
                recompute(p);
                if (mode == PlanMode::DEPOT || mode == PlanMode::MOBILE) repair(p);
            }
        }
    }

    void two_opt() {
        for (int p = 0; p < P; ++p) {
            bool imp = true;
            while (imp) {
                imp = false;
                int L = (int)route[p].size();
                if (L < 3) break;
                double bc = cost_p(p);
                for (int i = 0; i < L - 1 && !imp; ++i) {
                    for (int j = i + 2; j <= L; ++j) {
                        std::reverse(route[p].begin() + i, route[p].begin() + j);
                        recompute(p);
                        bool ok = (mode == PlanMode::MEET)
                            ? (tot_s[p] <= S && tot_f[p] <= fuel_cap[p])
                            : feasible_p(p);
                        if (ok && cost_p(p) < bc - 1e-9) {
                            bc = cost_p(p);
                            imp = true;
                            break;
                        }
                        std::reverse(route[p].begin() + i, route[p].begin() + j);
                        recompute(p);
                    }
                }
            }
        }
    }

    // Fast multi-patrol local search: intra-route 2-opt + inter-patrol relocate + inter-patrol 1-1 swap
    void local_search() {
        two_opt();
        int K = B->n_spots;
        std::vector<int> parked_sp(P, -1);
        for (int p = 0; p < P; ++p) parked_sp[p] = B->cell_to_spot[G->idx_to_cell[start_idx[p]]];

        for (int pass = 0; pass < 2; ++pass) {
            bool moved = false;
            // 1. Inter-patrol & intra-patrol relocate (moves one spot to a cheaper feasible slot)
            for (int p = 0; p < P; ++p) {
                int i = 0;
                while (i < (int)route[p].size()) {
                    int v = route[p][i];
                    if (v >= K) { i++; continue; } // keep depot stops in place
                    auto old_rp = route[p];
                    double old_cp = cost_p(p);
                    route[p].erase(route[p].begin() + i);
                    recompute(p);
                    bool ok_p = (mode == PlanMode::MEET) ? (tot_s[p] <= S && tot_f[p] <= fuel_cap[p]) : feasible_p(p);
                    if (!ok_p) { route[p] = std::move(old_rp); recompute(p); i++; continue; }
                    double rem_gain = old_cp - cost_p(p);

                    int best_q = -1;
                    InsRes best_ins;
                    double best_net = 1e-9;
                    for (int q = 0; q < P; ++q) {
                        if (q != p) {
                            if (parked_sp[q] == v) continue;
                            bool has_v = false;
                            for (int x : route[q]) if (x == v) { has_v = true; break; }
                            if (has_v) continue;
                        }
                        InsRes ins = best_insertion(q, v);
                        if (!ins.ok) continue;
                        double net = rem_gain - ins.dc;
                        if (net > best_net) { best_net = net; best_q = q; best_ins = ins; }
                    }
                    if (best_q < 0) {
                        route[p] = std::move(old_rp); recompute(p); i++; continue;
                    }
                    auto old_rq = route[best_q];
                    insert_spot(best_q, best_ins.k, v, best_ins.ds, best_ins.df);
                    bool ok_q = (mode == PlanMode::MEET) ? (tot_s[best_q] <= S && tot_f[best_q] <= fuel_cap[best_q]) : feasible_p(best_q);
                    if (!ok_q) {
                        route[best_q] = std::move(old_rq); recompute(best_q);
                        route[p] = std::move(old_rp); recompute(p);
                        i++; continue;
                    }
                    moved = true;
                    if (best_q == p) i++;
                }
            }
            // 2. Inter-patrol 1-1 swap (exchanges spot p[i] <-> q[j] when strictly lower total cost)
            for (int p = 0; p < P; ++p) {
                for (int q = p + 1; q < P; ++q) {
                    bool swapped = false;
                    for (int i = 0; i < (int)route[p].size() && !swapped; ++i) {
                        int vp = route[p][i];
                        if (vp >= K || parked_sp[q] == vp) continue;
                        bool q_has_vp = false;
                        for (int x : route[q]) if (x == vp) { q_has_vp = true; break; }
                        if (q_has_vp) continue;
                        for (int j = 0; j < (int)route[q].size(); ++j) {
                            int vq = route[q][j];
                            if (vq >= K || vq == vp || parked_sp[p] == vq) continue;
                            bool p_has_vq = false;
                            for (int x : route[p]) if (x == vq) { p_has_vq = true; break; }
                            if (p_has_vq) continue;
                            double old_sum = cost_p(p) + cost_p(q);
                            route[p][i] = vq;
                            route[q][j] = vp;
                            recompute(p); recompute(q);
                            bool ok = (mode == PlanMode::MEET)
                                ? (tot_s[p] <= S && tot_f[p] <= fuel_cap[p] && tot_s[q] <= S && tot_f[q] <= fuel_cap[q])
                                : (feasible_p(p) && feasible_p(q));
                            if (ok && cost_p(p) + cost_p(q) < old_sum - 1e-9) {
                                moved = true; swapped = true; break;
                            }
                            route[p][i] = vp;
                            route[q][j] = vq;
                            recompute(p); recompute(q);
                        }
                    }
                }
            }
            if (!moved) break;
        }
        two_opt();
    }

    // For spread_mode: try moving any visited spot to the tail of its patrol route,
    // or appending a target/outer anchor spot at the tail, to maximize tomorrow-readiness dispersion.
    void optimize_endpoints() {
        if (spread_mode == 0) return;
        int K = B->n_spots;
        ObjTuple cur_obj = objective();
        for (int round = 0; round < 3; ++round) {
            bool imp = false;
            for (int p = 0; p < P; ++p) {
                int L = (int)route[p].size();
                for (int i = 0; i < L - 1; ++i) {
                    int v = route[p][i];
                    if (v >= K) continue;
                    RoutePlan cand = *this;
                    cand.route[p].erase(cand.route[p].begin() + i);
                    cand.route[p].push_back(v);
                    cand.recompute(p);
                    if (mode == PlanMode::MEET) cand.compile_meet();
                    if (!cand.all_feasible()) continue;
                    ObjTuple ob = cand.objective();
                    if (ob > cur_obj) { *this = std::move(cand); cur_obj = ob; imp = true; break; }
                }
                if (end_targets != nullptr) {
                    for (int tcell : *end_targets) {
                        int sp = B->cell_to_spot[tcell];
                        if (sp < 0) continue;
                        bool has_sp = (B->cell_to_spot[G->idx_to_cell[start_idx[p]]] == sp);
                        for (int x : route[p]) if (x == sp) { has_sp = true; break; }
                        if (has_sp) continue;
                        RoutePlan cand = *this;
                        cand.route[p].push_back(sp);
                        cand.recompute(p);
                        if (mode == PlanMode::MEET) cand.compile_meet();
                        if (!cand.all_feasible()) continue;
                        ObjTuple ob = cand.objective();
                        if (ob > cur_obj) { *this = std::move(cand); cur_obj = ob; imp = true; break; }
                    }
                }
            }
            if (!imp) break;
        }
    }

    // Targeted brand-completion ejection chain: inserts missed brands by ejecting a redundant spot
    // or relocating one spot to another patrol so the tight patrol has room for the missed brand!
    bool repair_missing_brands() {
        int K = B->n_spots;
        bool improved_any = false;
        std::vector<int> parked_sp(P, -1);
        for (int p = 0; p < P; ++p) parked_sp[p] = B->cell_to_spot[G->idx_to_cell[start_idx[p]]];

        for (int round = 0; round < 6; ++round) {
            std::vector<Mask128> vis;
            std::vector<int> vcnt;
            visit_sets(vis, vcnt);
            std::vector<int> bcnt(B->n_brands, 0);
            for (int sp = 0; sp < K; ++sp) if (vcnt[sp] > 0) bcnt[B->spot_brand[sp]] += vcnt[sp];
            std::vector<int> missed;
            for (int sp = 0; sp < K; ++sp) if (bcnt[B->spot_brand[sp]] == 0) missed.push_back(sp);
            if (missed.empty()) break;

            ObjTuple cur_obj = objective();
            bool fixed_one = false;

            for (int u : missed) {
                RoutePlan best_cand;
                ObjTuple best_cobj = cur_obj;
                bool found = false;

                // Try (a) eject 1 redundant spot from p and insert u, or (b) relocate 1 spot p->q and insert u in p
                for (int p = 0; p < P; ++p) {
                    if (vis[p].test(u)) continue;
                    for (int i = 0; i < (int)route[p].size(); ++i) {
                        int v = route[p][i];
                        if (v >= K) continue;
                        bool redundant = (bcnt[B->spot_brand[v]] >= 2);
                        if (redundant) {
                            RoutePlan cand = *this;
                            cand.route[p].erase(cand.route[p].begin() + i);
                            cand.recompute(p);
                            InsRes ins = cand.best_insertion(p, u);
                            if (ins.ok) {
                                cand.insert_spot(p, ins.k, u, ins.ds, ins.df);
                                cand.fill(false);
                                if (cand.all_feasible()) {
                                    ObjTuple ob = cand.objective();
                                    if (ob > best_cobj) { best_cobj = ob; best_cand = std::move(cand); found = true; }
                                }
                            }
                        } else {
                            // Ejection chain: relocate v from p to another patrol q, then insert u into p
                            RoutePlan base = *this;
                            base.route[p].erase(base.route[p].begin() + i);
                            base.recompute(p);
                            InsRes insu = base.best_insertion(p, u);
                            if (!insu.ok) continue;
                            base.insert_spot(p, insu.k, u, insu.ds, insu.df);
                            for (int q = 0; q < P; ++q) {
                                if (q == p || parked_sp[q] == v || vis[q].test(v)) continue;
                                InsRes insv = base.best_insertion(q, v);
                                if (!insv.ok) continue;
                                RoutePlan cand = base;
                                cand.insert_spot(q, insv.k, v, insv.ds, insv.df);
                                cand.fill(false);
                                if (cand.all_feasible()) {
                                    ObjTuple ob = cand.objective();
                                    if (ob > best_cobj) { best_cobj = ob; best_cand = std::move(cand); found = true; }
                                }
                            }
                        }
                    }
                }
                if (found) {
                    *this = std::move(best_cand);
                    improved_any = true;
                    fixed_one = true;
                    break;
                }
            }
            if (!fixed_one) break;
        }
        return improved_any;
    }

    void end_state(std::vector<int>& epos, std::vector<int>& efuel) const {
        epos.resize(P);
        efuel.resize(P);
        for (int p = 0; p < P; ++p) {
            int last_i = route[p].empty() ? start_idx[p] : route[p].back();
            epos[p] = G->idx_to_cell[last_i];
            if (mode == PlanMode::PLAIN) {
                efuel[p] = fuel0[p] - tot_f[p];
            } else if (mode == PlanMode::MEET) {
                std::vector<int> ts, fs;
                prefix_p(p, ts, fs);
                if (!meet_info[p].empty()) {
                    int last_k = meet_info[p].back().first;
                    int last_f = (last_k < 0) ? 0 : fs[last_k];
                    efuel[p] = tank - ((fs.empty() ? 0 : fs.back()) - last_f);
                } else {
                    efuel[p] = fuel0[p] - (fs.empty() ? 0 : fs.back());
                }
            } else {
                efuel[p] = info[p].caps.back() - info[p].used.back();
            }
        }
    }
};

// Fast C++ Branch-and-Bound / Beam Route Pool Combiner (Set Packing over patrol pools!)
static bool pack_route_pool(
    RoutePlan& best_rp, ObjTuple& best_obj,
    const std::vector<std::unordered_map<Mask128, std::pair<double, std::vector<int>>, Mask128Hash>>& pool) {
    const Board& B = *best_rp.B;
    const GraphTables& G = *best_rp.G;
    int P = best_rp.P;
    int K = B.n_spots;
    if (P <= 0) return false;

    struct CandR {
        Mask128 spots;
        Mask128 brands;
        int serv = 0;
        double cost = 0.0;
        std::vector<int> route;
    };
    std::vector<std::vector<CandR>> cands(P);
    std::vector<int> parked_sp(P, -1);
    for (int p = 0; p < P; ++p) {
        int sc = G.idx_to_cell[best_rp.start_idx[p]];
        parked_sp[p] = B.cell_to_spot[sc];
    }

    auto make_cand = [&](int p, const std::vector<int>& r, double c) -> CandR {
        CandR cr;
        cr.cost = c;
        cr.route = r;
        if (parked_sp[p] >= 0) cr.spots.set(parked_sp[p]);
        int ia = best_rp.start_idx[p];
        for (int ib : r) {
            if (G.pass_through) cr.spots |= G.pm(ia, ib);
            if (ib < K) cr.spots.set(ib);
            ia = ib;
        }
        cr.serv = cr.spots.popcount();
        auto add_b = [&](uint64_t bits, int base) {
            while (bits) { int u = base + __builtin_ctzll(bits); bits &= bits - 1; cr.brands.set(B.spot_brand[u]); }
        };
        add_b(cr.spots.lo, 0); add_b(cr.spots.hi, 64);
        return cr;
    };

    for (int p = 0; p < P; ++p) {
        std::unordered_map<Mask128, CandR, Mask128Hash> dedup;
        auto add_cr = [&](CandR&& cr) {
            auto it = dedup.find(cr.spots);
            if (it == dedup.end() || cr.cost < it->second.cost) dedup[cr.spots] = std::move(cr);
        };
        CandR cur_best = make_cand(p, best_rp.route[p], best_rp.cost_p(p));
        Mask128 best_mask = cur_best.spots;
        add_cr(std::move(cur_best));
        for (const auto& kv : pool[p]) {
            if (!kv.second.second.empty())
                add_cr(make_cand(p, kv.second.second, kv.second.first));
        }
        std::vector<CandR> all_c;
        all_c.reserve(dedup.size());
        std::vector<int> spot_freq(K, 0);
        for (auto& kv : dedup) {
            uint64_t m = kv.second.spots.lo;
            while (m) { int u = __builtin_ctzll(m); m &= m - 1; if (u < K) spot_freq[u]++; }
            m = kv.second.spots.hi;
            while (m) { int u = 64 + __builtin_ctzll(m); m &= m - 1; if (u < K) spot_freq[u]++; }
            all_c.push_back(std::move(kv.second));
        }
        // Keep up to 96 diverse routes: current best + top 56 yield + 24 compact efficiency + 16 rare-spot
        std::vector<bool> picked(all_c.size(), false);
        for (size_t i = 0; i < all_c.size(); ++i) {
            if (all_c[i].spots == best_mask) { cands[p].push_back(all_c[i]); picked[i] = true; break; }
        }
        std::vector<size_t> idx(all_c.size());
        std::iota(idx.begin(), idx.end(), 0);
        // 1. Top yield
        std::sort(idx.begin(), idx.end(), [&](size_t a, size_t b) {
            int ba = all_c[a].brands.popcount(), bb = all_c[b].brands.popcount();
            if (ba != bb) return ba > bb;
            if (all_c[a].serv != all_c[b].serv) return all_c[a].serv > all_c[b].serv;
            return all_c[a].cost < all_c[b].cost;
        });
        int added = 0;
        for (size_t i : idx) {
            if (added >= 56) break;
            if (!picked[i]) { cands[p].push_back(all_c[i]); picked[i] = true; added++; }
        }
        // 2. Top efficiency (serv / cost)
        std::sort(idx.begin(), idx.end(), [&](size_t a, size_t b) {
            double ea = (double)all_c[a].serv / std::max(1.0, all_c[a].cost);
            double eb = (double)all_c[b].serv / std::max(1.0, all_c[b].cost);
            return ea > eb;
        });
        added = 0;
        for (size_t i : idx) {
            if (added >= 24) break;
            if (!picked[i]) { cands[p].push_back(all_c[i]); picked[i] = true; added++; }
        }
        // 3. Rare-spot covering routes
        auto rarity = [&](const CandR& cr) {
            double r = 0.0;
            uint64_t m = cr.spots.lo;
            while (m) { int u = __builtin_ctzll(m); m &= m - 1; if (u < K && spot_freq[u] > 0) r += 1.0 / spot_freq[u]; }
            m = cr.spots.hi;
            while (m) { int u = 64 + __builtin_ctzll(m); m &= m - 1; if (u < K && spot_freq[u] > 0) r += 1.0 / spot_freq[u]; }
            return r;
        };
        std::sort(idx.begin(), idx.end(), [&](size_t a, size_t b) { return rarity(all_c[a]) > rarity(all_c[b]); });
        added = 0;
        for (size_t i : idx) {
            if (added >= 16) break;
            if (!picked[i]) { cands[p].push_back(all_c[i]); picked[i] = true; added++; }
        }
    }

    // Beam search across patrols 0..P-1 to combine routes maximizing (new_b, today_b, serv, -cost)
    if (P > 16) return false;
    struct BState {
        Mask128 brands;
        std::array<int8_t, 128> visits;
        int serv = 0;
        double cost = 0.0;
        std::array<int, 16> pick;
    };
    int beam_w = 600;
    std::vector<BState> cur(1);
    cur[0].visits.fill(0);
    cur[0].pick.fill(0);

    for (int p = 0; p < P; ++p) {
        std::vector<BState> nxt;
        nxt.reserve(cur.size() * std::min((int)cands[p].size(), 48));
        for (const auto& st : cur) {
            for (int ci = 0; ci < (int)cands[p].size(); ++ci) {
                const auto& cr = cands[p][ci];
                BState ns = st;
                ns.pick[p] = ci;
                ns.cost += cr.cost;
                auto apply = [&](uint64_t bits, int base) {
                    while (bits) {
                        int u = base + __builtin_ctzll(bits); bits &= bits - 1;
                        if (ns.visits[u] < B.spot_stock[u]) {
                            ns.visits[u]++;
                            ns.serv++;
                            ns.brands.set(B.spot_brand[u]);
                        }
                    }
                };
                apply(cr.spots.lo, 0);
                apply(cr.spots.hi, 64);
                nxt.push_back(std::move(ns));
            }
        }
        auto cmp = [&](const BState& a, const BState& b) {
            int na = (a.brands & (~best_rp.seen_brands)).popcount();
            int nb = (b.brands & (~best_rp.seen_brands)).popcount();
            if (na != nb) return na > nb;
            int ta = a.brands.popcount(), tb = b.brands.popcount();
            if (ta != tb) return ta > tb;
            if (a.serv != b.serv) return a.serv > b.serv;
            return a.cost < b.cost;
        };
        if ((int)nxt.size() > beam_w) {
            std::nth_element(nxt.begin(), nxt.begin() + beam_w, nxt.end(), cmp);
            nxt.resize(beam_w);
        }
        std::sort(nxt.begin(), nxt.end(), cmp);
        cur = std::move(nxt);
    }

    // Try top 12 combinations in exact RoutePlan (fill leftover slack + local search!)
    bool improved = false;
    int check_n = std::min((int)cur.size(), 12);
    for (int i = 0; i < check_n; ++i) {
        RoutePlan cand = best_rp;
        for (int p = 0; p < P; ++p) {
            cand.route[p] = cands[p][cur[i].pick[p]].route;
            cand.recompute(p);
        }
        cand.fill(false);
        if (!cand.all_feasible()) continue;
        ObjTuple obj = cand.objective();
        if (obj > best_obj) {
            best_rp = std::move(cand);
            best_obj = obj;
            improved = true;
        }
    }
    return improved;
}

// Segmented Proactive Multi-Patrol Refuel Tour Optimizer (BEFORE, BETWEEN, AND AFTER mandatory stops!)
struct SegSpec {
    int deadline;
    int next_cell; // -1 for final free segment
    int hold_until;
};

static bool build_proactive_refuel(
    const Board& B, const DayStateCpp& ds,
    const std::vector<int>& patrol_ids, const std::vector<int>& end_pos, const std::vector<int>& base_ef,
    const std::vector<std::vector<int>>& plans, int S, int start_t, int start_cell,
    const std::vector<int>& prefix_acts, RefuelLegsCache& rlegs,
    const std::vector<int>& min_step_p, const std::vector<SegSpec>& segs,
    std::vector<int>& out_actions, int max_expansions = 3500, bool multi_team = false) {

    out_actions = prefix_acts;
    int P = (int)patrol_ids.size();
    int tank = B.fuel_limit;
    if (start_t >= S && segs.size() == 1 && segs[0].next_cell < 0) return true;

    // On the final day of the match, never waste refueler moves on proactive tail refueling!
    if (ds.day + 1 >= B.total_days) {
        int t = start_t, cell = start_cell;
        for (const auto& sg : segs) {
            if (sg.next_cell < 0) break;
            if (sg.next_cell != cell) {
                const auto& tr = rlegs.get(cell);
                int d = tr.steps[sg.next_cell];
                if (d >= INF_I || t + d > sg.deadline) return false;
                append_directions(tr, cell, sg.next_cell, out_actions);
                t += d;
                cell = sg.next_cell;
            }
            if (sg.hold_until > t) {
                out_actions.push_back(-(sg.hold_until - t));
                t = sg.hold_until;
            }
        }
        if (t > S) return false;
        if (t < S) out_actions.push_back(-(S - t));
        return true;
    }

    // Build live patrol road load (yesterday's stays + today's patrol stays) so the refueler
    // avoids piling onto hot arterial roads in 1-team / self-traffic matches!
    // Skip inside fast rollout_future (max_expansions <= 1000) to keep rollout blazing fast.
    bool use_load_ref = (!multi_team && max_expansions > 1000);
    std::vector<int> live_load;
    if (use_load_ref) {
        live_load.assign(B.N, 0);
        if (ds.day > 0 && (int)ds.prev_road_stays.size() == B.N) live_load = ds.prev_road_stays;
        for (int pi = 0; pi < P; ++pi) {
            int aid = patrol_ids[pi];
            int curr = ds.pos[aid];
            for (int act : plans[aid]) {
                if (act < 0) {
                    if (B.cells[curr] == 1) live_load[curr] += (-act);
                } else {
                    int dur = B.step_dur(curr, ds.traffic);
                    if (B.cells[curr] == 1) live_load[curr] += dur;
                    curr = B.nbr[curr][act];
                }
            }
        }
    }
    RefuelLegsCache load_rlegs{
        &B, &ds.traffic,
        (use_load_ref ? std::max(rlegs.kappa, (B.busy_th <= 2 ? 0.8 : (B.busy_th <= 4 ? 1.8 : 0.6))) : rlegs.kappa),
        rlegs.kappa_smooth, {}, {},
        (use_load_ref ? (B.busy_th <= 2 ? 1.5 : (B.jam_th <= 8 ? 4.0 : 1.8)) : 0.0),
        (use_load_ref ? &live_load : nullptr)
    };
    RefuelLegsCache& use_legs = use_load_ref ? load_rlegs : rlegs;

    // Allow refuel interception on ANY non-road passable cell (spots + plain + mountain + end_pos):
    // zero extra road traffic while multiplying mid-route refuel opportunities!
    std::vector<bool> allowed(B.N, false);
    for (int c = 0; c < B.N; ++c) {
        if (B.cells[c] == 0 || B.cells[c] == 2) allowed[c] = true;
    }
    for (int i = 0; i < B.n_spots; ++i) allowed[B.spot_pos[i]] = true;
    for (int c : end_pos) allowed[c] = true;

    struct Stay { int cell, t_in, t_out, nf; };
    std::vector<std::vector<Stay>> stays_p(P);
    std::vector<int> active_p;

    std::vector<int> pos_t(S + 1);
    std::vector<int> dep_f(S + 1);
    std::vector<int> after(S + 1);

    int skip_full_th = (!multi_team && B.busy_th >= 3 && B.busy_th <= 4) ? (int)(0.92 * tank) : tank;
    for (int pi = 0; pi < P; ++pi) {
        if (base_ef[pi] >= skip_full_th) continue;
        int aid = patrol_ids[pi];
        int min_t = std::max(1, min_step_p[pi] + 1);
        std::fill(dep_f.begin(), dep_f.end(), 0);
        int curr = ds.pos[aid], t = 0;
        for (int act : plans[aid]) {
            if (act < 0) {
                int w = -act;
                for (int q = 0; q < w; ++q) { t++; if (t <= S) pos_t[t] = curr; }
            } else {
                int dur = B.step_dur(curr, ds.traffic);
                int fc = B.fuel_cost(curr, 0);
                int nxt = B.nbr[curr][act];
                for (int q = 0; q < dur - 1; ++q) { t++; if (t <= S) pos_t[t] = curr; }
                t++;
                if (t <= S) { pos_t[t] = nxt; dep_f[t] = fc; }
                curr = nxt;
            }
        }
        int acc = 0;
        after[S] = 0;
        for (int step = S - 1; step >= 1; --step) {
            acc += dep_f[step + 1];
            after[step] = acc;
        }
        int step = min_t;
        while (step <= S) {
            int c = pos_t[step];
            int j = step;
            while (j < S && pos_t[j + 1] == c) j++;
            if (allowed[c] && j >= start_t) {
                int nf = tank - after[j];
                if (nf > base_ef[pi]) stays_p[pi].push_back({c, step, j, nf});
            }
            step = j + 1;
        }
        if (!stays_p[pi].empty()) active_p.push_back(pi);
    }

    double t1 = 0.35 * tank, t2 = 0.65 * tank;
    auto util = [&](const std::vector<int>& fuels) -> double {
        double u = 0.0;
        for (int f : fuels) {
            u += f + 3.0 * std::min((double)f, t1) + 1.5 * std::min((double)f, t2);
        }
        return u;
    };

    bool has_best = false;
    std::tuple<double, int, int> best_sc;
    std::vector<std::pair<int, int>> best_stops;
    std::vector<int> fuels = base_ef;
    std::vector<std::pair<int, int>> chosen;
    int expansions = 0;

    auto dfs = [&](auto&& self, int seg_i, int cur_t, int cur_cell, int mask) -> void {
        const auto& sg = segs[seg_i];
        if (sg.next_cell < 0) {
            int sf = 0;
            for (int f : fuels) sf += f;
            auto sc = std::make_tuple(util(fuels), sf, -cur_t);
            if (!has_best || sc > best_sc) {
                has_best = true;
                best_sc = sc;
                best_stops = chosen;
            }
        }
        if (expansions >= max_expansions) return;
        expansions++;
        const auto& st_dist = use_legs.get(cur_cell).steps;
        const auto& fast_dist = rlegs.get(cur_cell).steps;

        // Branch 1 first: guarantee mandatory stops are always reached (prefer load-aware leg, fallback to fast leg)
        if (sg.next_cell >= 0) {
            int d_next = (cur_cell == sg.next_cell) ? 0 : st_dist[sg.next_cell];
            if (d_next >= INF_I || cur_t + d_next > sg.deadline) {
                d_next = (cur_cell == sg.next_cell) ? 0 : fast_dist[sg.next_cell];
            }
            if (d_next < INF_I && cur_t + d_next <= sg.deadline) {
                chosen.push_back({sg.next_cell, sg.hold_until});
                self(self, seg_i + 1, sg.hold_until, sg.next_cell, mask);
                chosen.pop_back();
            }
        }
        if (cur_t >= sg.deadline || active_p.empty()) return;

        // Order needy patrols first
        std::vector<int> rem;
        for (int pi : active_p) if (!(mask & (1 << pi))) rem.push_back(pi);
        std::sort(rem.begin(), rem.end(), [&](int a, int b) { return fuels[a] < fuels[b]; });

        std::vector<std::tuple<int, int, int, int>> cands; // (m, -nf, cell, nf)
        std::vector<std::tuple<int, int, int>> pareto;     // (m, nf, cell)

        const std::vector<int>* rev_next = (sg.next_cell >= 0) ? &rlegs.get_rev_steps(sg.next_cell) : nullptr;
        for (int pi : rem) {
            cands.clear();
            for (const auto& st : stays_p[pi]) {
                if (st.t_in > sg.deadline || st.t_out < cur_t) continue;
                int d = (st.cell == cur_cell) ? 0 : st_dist[st.cell];
                if ((d >= INF_I || cur_t + d > st.t_out) && fuels[pi] < (int)(0.65 * tank)) {
                    d = (st.cell == cur_cell) ? 0 : fast_dist[st.cell];
                }
                if (d >= INF_I) continue;
                int arr = cur_t + d;
                if (arr > st.t_out) continue;
                int m = std::max(1, std::max(arr, st.t_in));
                if (m > sg.deadline) continue;
                if (rev_next != nullptr) {
                    int dn = (st.cell == sg.next_cell) ? 0 : (*rev_next)[st.cell];
                    if (dn >= INF_I || m + dn > sg.deadline) continue;
                }
                cands.push_back({m, -st.nf, st.cell, st.nf});
            }
            if (cands.empty()) continue;
            std::sort(cands.begin(), cands.end());
            pareto.clear();
            int max_nf = fuels[pi];
            for (const auto& [m, _neg, c, nf] : cands) {
                if (nf > max_nf) { pareto.push_back({m, nf, c}); max_nf = nf; }
            }
            if (pareto.size() > 3) {
                pareto = {pareto[0], pareto[pareto.size() / 2], pareto.back()};
            }
            int old_f = fuels[pi];
            for (const auto& [m, nf, c] : pareto) {
                fuels[pi] = nf;
                chosen.push_back({c, m});
                self(self, seg_i, m, c, mask | (1 << pi));
                chosen.pop_back();
            }
            fuels[pi] = old_f;
        }
    };

    dfs(dfs, 0, start_t, start_cell, 0);
    if (!has_best) return false;

    int t = start_t, cell = start_cell;
    for (const auto& [c, m] : best_stops) {
        if (c != cell) {
            const auto& tr_load = use_legs.get(cell);
            if (tr_load.steps[c] < INF_I && t + tr_load.steps[c] <= m) {
                append_directions(tr_load, cell, c, out_actions);
                t += tr_load.steps[c];
            } else {
                const auto& tr_fast = rlegs.get(cell);
                if (tr_fast.steps[c] >= INF_I || t + tr_fast.steps[c] > S) return false;
                append_directions(tr_fast, cell, c, out_actions);
                t += tr_fast.steps[c];
            }
            cell = c;
        }
        if (m > t) {
            out_actions.push_back(-(m - t));
            t = m;
        }
    }
    if (t > S) return false;
    if (t < S) out_actions.push_back(-(S - t));
    return true;
}

// Convert a RoutePlan into full valid action lists for all agents
static bool build_actions(const Board& B, const DayStateCpp& ds, const RoutePlan& rp,
                          int refuel_idx, RefuelLegsCache& rlegs,
                          std::vector<std::vector<int>>& plans, int ref_expansions = 3500,
                          bool multi_team = false) {
    int S = rp.S;
    const GraphTables& G = *rp.G;
    plans.assign(B.n_agents, {});

    if (rp.mode == PlanMode::MEET) {
        for (int p = 0; p < rp.P; ++p) {
            int aid = rp.patrol_ids[p];
            auto& acts = plans[aid];
            int ia = rp.start_idx[p];
            const auto& mlist = rp.meet_info[p];
            size_t mi = 0;
            int tot_w = 0;
            // Handle k == -1 (start-cell refill before first move!)
            while (mi < mlist.size() && mlist[mi].first == -1) {
                if (mlist[mi].second > 0) {
                    acts.push_back(-mlist[mi].second);
                    tot_w += mlist[mi].second;
                }
                mi++;
            }
            for (int k = 0; k < (int)rp.route[p].size(); ++k) {
                int ib = rp.route[p][k];
                append_directions(G.trees[ia], G.idx_to_cell[ia], G.idx_to_cell[ib], acts);
                ia = ib;
                while (mi < mlist.size() && mlist[mi].first == k) {
                    if (mlist[mi].second > 0) {
                        acts.push_back(-mlist[mi].second);
                        tot_w += mlist[mi].second;
                    }
                    mi++;
                }
            }
            int used = rp.tot_s[p] + tot_w;
            if (used > S) return false;
            if (used < S) acts.push_back(-(S - used));
        }
        if (refuel_idx >= 0) {
            std::vector<int> epos, efuel;
            rp.end_state(epos, efuel);
            std::vector<int> min_step(rp.P, 0);
            for (int p = 0; p < rp.P; ++p) {
                if (!rp.meet_info[p].empty()) {
                    std::vector<int> ts, fs;
                    rp.prefix_p(p, ts, fs);
                    int sum_w = 0;
                    for (const auto& mw : rp.meet_info[p]) sum_w += mw.second;
                    int lk = rp.meet_info[p].back().first;
                    min_step[p] = ((lk < 0) ? 0 : ts[lk]) + sum_w;
                }
            }
            std::vector<SegSpec> segs;
            for (const auto& [p, cell_k, m] : rp.schedule) segs.push_back({m, cell_k, m});
            segs.push_back({S, -1, S});
            if (!build_proactive_refuel(B, ds, rp.patrol_ids, epos, efuel, plans, S, 0, rp.rstart_cell,
                                        {}, rlegs, min_step, segs, plans[refuel_idx], ref_expansions, multi_team))
                return false;
        }
        return true;
    }

    if (rp.mode == PlanMode::DEPOT || rp.mode == PlanMode::MOBILE) {
        for (int p = 0; p < rp.P; ++p) {
            int aid = rp.patrol_ids[p];
            auto& acts = plans[aid];
            const auto& tl = rp.info[p];
            int ia = rp.start_idx[p];
            for (int i = 0; i < (int)rp.route[p].size(); ++i) {
                int ib = rp.route[p][i];
                append_directions(G.trees[ia], G.idx_to_cell[ia], G.idx_to_cell[ib], acts);
                if (tl.ready[i + 1] > tl.raw[i + 1]) acts.push_back(-(tl.ready[i + 1] - tl.raw[i + 1]));
                ia = ib;
            }
            if (rp.tot_s[p] > S) return false;
            if (rp.tot_s[p] < S) acts.push_back(-(S - rp.tot_s[p]));
        }
        if (refuel_idx >= 0) {
            std::vector<int> epos, efuel;
            rp.end_state(epos, efuel);
            int rpos = ds.pos[refuel_idx];
            std::vector<int> uses;
            std::vector<int> min_step(rp.P, 0);
            for (int p = 0; p < rp.P; ++p) {
                for (int idx_d : rp.info[p].depots) {
                    int rdy = rp.info[p].ready[idx_d];
                    uses.push_back(rdy);
                    min_step[p] = std::max(min_step[p], rdy);
                }
            }
            if (uses.empty()) {
                return build_proactive_refuel(B, ds, rp.patrol_ids, epos, efuel, plans, S, 0, rpos,
                                              {}, rlegs, min_step, {{S, -1, S}}, plans[refuel_idx], ref_expansions, multi_team);
            }
            if (rp.stations.size() == 1) {
                int u_first = *std::min_element(uses.begin(), uses.end());
                int u_last = *std::max_element(uses.begin(), uses.end());
                std::vector<SegSpec> segs = {{u_first, rp.stations[0].cell, u_last}, {S, -1, S}};
                if (build_proactive_refuel(B, ds, rp.patrol_ids, epos, efuel, plans, S, 0, rpos,
                                           {}, rlegs, min_step, segs, plans[refuel_idx], ref_expansions, multi_team))
                    return true;
            }
            // Multi-station prefix then proactive tail
            std::vector<int> pref;
            int t = 0, cell = rpos;
            for (size_t si = 0; si < rp.stations.size(); ++si) {
                int target = rp.stations[si].cell;
                if (target != cell) {
                    const auto& tr = rlegs.get(cell);
                    append_directions(tr, cell, target, pref);
                    t += tr.steps[target];
                    cell = target;
                }
                if (si + 1 < rp.stations.size()) {
                    int cl = rp.stations[si].close_at;
                    if (cl > t) { pref.push_back(-(cl - t)); t = cl; }
                }
            }
            int leave = std::max(t, *std::max_element(uses.begin(), uses.end()));
            if (leave > t) { pref.push_back(-(leave - t)); t = leave; }
            return build_proactive_refuel(B, ds, rp.patrol_ids, epos, efuel, plans, S, t, cell,
                                          pref, rlegs, min_step, {{S, -1, S}}, plans[refuel_idx], ref_expansions, multi_team);
        }
        return true;
    }

    // PLAIN
    for (int p = 0; p < rp.P; ++p) {
        int aid = rp.patrol_ids[p];
        auto& acts = plans[aid];
        int ia = rp.start_idx[p];
        for (int ib : rp.route[p]) {
            append_directions(G.trees[ia], G.idx_to_cell[ia], G.idx_to_cell[ib], acts);
            ia = ib;
        }
        if (rp.tot_s[p] > S) return false;
        if (rp.tot_s[p] < S) acts.push_back(-(S - rp.tot_s[p]));
    }
    if (refuel_idx >= 0) {
        std::vector<int> epos, efuel;
        rp.end_state(epos, efuel);
        std::vector<int> min_step(rp.P, 0);
        return build_proactive_refuel(B, ds, rp.patrol_ids, epos, efuel, plans, S, 0, ds.pos[refuel_idx],
                                      {}, rlegs, min_step, {{S, -1, S}}, plans[refuel_idx], ref_expansions, multi_team);
    }
    return true;
}

// Find central plain non-spot cell (smallest sum of steps from spots)
static int find_central_cell(const Board& B, const GraphTables& G) {
    int best_c = -1;
    long long best_tot = (1LL << 60);
    for (int c = 0; c < B.N; ++c) {
        if (B.cells[c] != 0 || B.cell_to_spot[c] >= 0) continue;
        long long tot = 0;
        bool ok = true;
        for (int sp = 0; sp < B.n_spots; ++sp) {
            int d = G.trees[sp].steps[c];
            if (d >= INF_I) { ok = false; break; }
            tot += d;
        }
        if (ok && tot < best_tot) { best_tot = tot; best_c = c; }
    }
    return best_c;
}

struct SearchConfig {
    PlanMode mode = PlanMode::MEET;
    double kappa = 0.0;
    double kappa_load = 0.0;
    bool kappa_smooth = false;
    double lam_scale = 1.0;
    uint64_t seed = 0;
    int iterations = 600;
    int beam_width = 200;
    double anneal = 0.0;
    bool pass_through = true;
    bool hard_brand = true;
    bool use_pool_pack = true;
    int ref_expansions = 3500;
    const std::vector<int>* end_targets = nullptr;
    bool stop_after_brands = false;
    int spread_mode = 0; // 0=normal, 1=Voronoi K-dispersion, 2=K-center corner anchors, 3/4=high-C3 step-Voronoi
    bool multi_team = false;
    // v5.3-A (E062): end-state archive. When arch_k > 0, run_single_plan also returns up to arch_k plans that tie
    // the final best on today's (C1, C2) but leave the patrols on a different set of end spots.
    int arch_k = 0;
    int arch_slack = 0;                 // keep archive plans with servings >= best - arch_slack
    std::vector<struct CandidateResult>* arch_out = nullptr;
};

struct CandidateResult {
    bool valid = false;
    std::vector<std::vector<int>> actions;
    SimDayResult sim;
    int start_id = 0;
    bool is_spread = false;
    bool is_stop_brand = false;
    bool is_decongested = false;
    std::string tag;
};

// Precomputed forward + reverse step-only trees from every spot for <2ms cell-level detour polish!
struct RevLegTree {
    std::vector<int> steps;
    std::vector<int> next_u;
    std::vector<int8_t> next_dir;
};

struct SpotDetourTable {
    std::vector<LegTree> fwd;
    std::vector<RevLegTree> rev;

    void build(const Board& B, const std::vector<int8_t>& traffic) {
        int K = B.n_spots, N = B.N;
        fwd.resize(K);
        rev.resize(K);
        std::vector<int> ds_of(N, 2);
        for (int u = 0; u < N; ++u) if (B.cells[u] != 3) ds_of[u] = B.step_dur(u, traffic);
        for (int sp = 0; sp < K; ++sp) {
            int target = B.spot_pos[sp];
            fwd[sp] = run_dijkstra(B, traffic, target, 0.0, 0.0, false, false);
            RevLegTree& rt = rev[sp];
            rt.steps.assign(N, INF_I);
            rt.next_u.assign(N, -1);
            rt.next_dir.assign(N, -1);
            using PQ = std::pair<int, int>;
            std::priority_queue<PQ, std::vector<PQ>, std::greater<PQ>> pq;
            rt.steps[target] = 0;
            pq.push({0, target});
            while (!pq.empty()) {
                auto [c, v] = pq.top(); pq.pop();
                if (c > rt.steps[v]) continue;
                const auto& nb = B.nbr[v];
                for (int d = 0; d < 6; ++d) {
                    int u = nb[d];
                    if (u < 0) continue;
                    int nc = c + ds_of[u];
                    if (nc < rt.steps[u]) {
                        rt.steps[u] = nc;
                        rt.next_u[u] = v;
                        rt.next_dir[u] = (int8_t)((d + 3) % 6);
                        pq.push({nc, u});
                    }
                }
            }
        }
    }
};

// Fast C++ cell-level waypoint detour polish: bends short segments or absorbs trailing waits
// to scoop up extra unvisited spots without disturbing refuel timing; 100% verified by simulate_day!
static bool detour_polish(const Board& B, const DayStateCpp& ds, const SpotDetourTable& dtbl,
                          CandidateResult& cand, int max_passes = 2) {
    if (!cand.valid) return false;
    int K = B.n_spots;
    int A = B.n_agents;
    bool improved_any = false;

    for (int pass = 0; pass < max_passes; ++pass) {
        // Reconstruct agent waypoints & spot hits
        std::vector<std::vector<int>> wpos(A), wtime(A);
        std::vector<int> hits(K, 0);
        std::vector<Mask128> pmask(A);
        std::vector<int> bcnt(B.n_brands, 0);
        for (int a = 0; a < A; ++a) {
            const auto& acts = cand.actions[a];
            wpos[a].reserve(acts.size() + 1);
            wtime[a].reserve(acts.size() + 1);
            int cur = ds.pos[a], t = 0;
            wpos[a].push_back(cur);
            wtime[a].push_back(t);
            if (ds.kind[a] == 0) {
                int sp = B.cell_to_spot[cur];
                if (sp >= 0 && !pmask[a].test(sp) && hits[sp] < B.spot_stock[sp]) {
                    pmask[a].set(sp); hits[sp]++; bcnt[B.spot_brand[sp]]++;
                }
            }
            for (int act : acts) {
                if (act < 0) {
                    t += (-act);
                } else {
                    t += B.step_dur(cur, ds.traffic);
                    cur = B.nbr[cur][act];
                }
                wpos[a].push_back(cur);
                wtime[a].push_back(t);
                if (ds.kind[a] == 0) {
                    int sp = B.cell_to_spot[cur];
                    if (sp >= 0 && !pmask[a].test(sp) && hits[sp] < B.spot_stock[sp]) {
                        pmask[a].set(sp); hits[sp]++; bcnt[B.spot_brand[sp]]++;
                    }
                }
            }
        }

        // Collect candidate detour proposals ranked by estimated (new_brand_gain, net_spot_gain)
        struct Proposal {
            int brand_gain, net_gain, agent, i, j, sp, end_mode;
            int slack;
        };
        std::vector<Proposal> props;
        props.reserve(256);

        for (int a = 0; a < A; ++a) {
            if (ds.kind[a] != 0) continue;
            const auto& acts = cand.actions[a];
            int T = (int)acts.size();
            if (T == 0) continue;
            int pad = (acts.back() < 0) ? (-acts.back()) : 0;

            for (int sp = 0; sp < K; ++sp) {
                if (pmask[a].test(sp) || hits[sp] >= B.spot_stock[sp]) continue;
                int bg = (bcnt[B.spot_brand[sp]] == 0) ? 1 : 0;
                const auto& rtree = dtbl.rev[sp];
                const auto& ftree = dtbl.fwd[sp];
                int tcell = B.spot_pos[sp];

                // (a) Mid-route time-preserving detours
                for (int i = 0; i < T; ++i) {
                    int u = wpos[a][i];
                    int d1 = rtree.steps[u];
                    if (d1 > 18) continue;
                    int j_lim = std::min(T, i + 16);
                    for (int j = i + 1; j <= j_lim; ++j) {
                        int v = wpos[a][j];
                        int d2 = ftree.steps[v];
                        if (d2 >= INF_I) continue;
                        int span = wtime[a][j] - wtime[a][i];
                        int dur = d1 + d2;
                        if (dur > span) continue;
                        // Estimate lost spots in (i, j)
                        int lost = 0;
                        Mask128 mid_m;
                        for (int q = i + 1; q < j; ++q) {
                            int msp = B.cell_to_spot[wpos[a][q]];
                            if (msp >= 0 && !mid_m.test(msp)) { mid_m.set(msp); lost++; }
                        }
                        if (bg == 0 && lost >= 1) continue; // fast filter
                        props.push_back({bg, 1 - lost, a, i, j, sp, 0, span - dur});
                    }
                }
                // (b) Tail-slack append right before final idle wait (leaves agent on tcell)
                if (pad >= 1) {
                    int i = T - 1;
                    int d1 = rtree.steps[wpos[a][i]];
                    if (d1 <= pad && d1 > 0 && wpos[a][i] != tcell) {
                        props.push_back({bg, 1, a, i, T, sp, 1, pad - d1});
                    }
                }
            }
        }
        if (props.empty()) break;
        std::sort(props.begin(), props.end(), [](const Proposal& x, const Proposal& y) {
            if (x.brand_gain != y.brand_gain) return x.brand_gain > y.brand_gain;
            if (x.net_gain != y.net_gain) return x.net_gain > y.net_gain;
            return x.slack > y.slack;
        });

        auto best_key = std::make_tuple(cand.sim.new_brands, cand.sim.today_brands, cand.sim.servings);
        bool found = false;
        CandidateResult best_pol;
        int check_lim = std::min((int)props.size(), 120);

        for (int pi = 0; pi < check_lim; ++pi) {
            const auto& pr = props[pi];
            const auto& acts = cand.actions[pr.agent];
            std::vector<int> repl;
            repl.reserve(acts.size() + 20);
            for (int k = 0; k < pr.i; ++k) repl.push_back(acts[k]);
            // Walk u -> tcell using rev tree
            int tcell = B.spot_pos[pr.sp];
            int cur = wpos[pr.agent][pr.i];
            int guard = 0;
            bool path_ok = true;
            while (cur != tcell) {
                int8_t dr = dtbl.rev[pr.sp].next_dir[cur];
                int nu = dtbl.rev[pr.sp].next_u[cur];
                if (dr < 0 || nu < 0 || ++guard > 64) { path_ok = false; break; }
                repl.push_back((int)dr);
                cur = nu;
            }
            if (!path_ok) continue;
            if (pr.end_mode == 0) {
                append_directions(dtbl.fwd[pr.sp], tcell, wpos[pr.agent][pr.j], repl);
                if (pr.slack > 0) repl.push_back(-pr.slack);
                for (int k = pr.j; k < (int)acts.size(); ++k) repl.push_back(acts[k]);
            } else {
                if (pr.slack > 0) repl.push_back(-pr.slack);
            }
            auto new_acts = cand.actions;
            new_acts[pr.agent] = std::move(repl);
            SimDayResult nsim = simulate_day(B, ds, new_acts);
            if (!nsim.valid) continue;
            auto nk = std::make_tuple(nsim.new_brands, nsim.today_brands, nsim.servings);
            if (nk > best_key) {
                best_key = nk;
                best_pol.valid = true;
                best_pol.actions = std::move(new_acts);
                best_pol.sim = std::move(nsim);
                best_pol.start_id = cand.start_id;
                found = true;
            }
        }
        if (!found) break;
        cand = std::move(best_pol);
        improved_any = true;
    }
    return improved_any;
}

// Zero-Loss Intra-Day Multi-Agent Road Decongestion Polish (E040):
// Sequentially re-routes patrol and refueler move segments between critical anchors (spot collections
// and refuel meetings) around road cells approaching busy_th/jam_th, using spare step slack and
// moving off hot roads onto parallel plains/clean corridors. Every accepted move is verified by
// exact simulate_day with non-decreasing (C1, C2, C3) and strictly fewer jammed/congested roads!
static bool decongest_candidate(const Board& B, const DayStateCpp& ds, CandidateResult& cand, int max_passes = 2) {
    if (!cand.valid) return false;
    if (cand.sim.jammed_next == 0 && cand.sim.congested_next == 0) return false;
    int S = B.day_steps[ds.day];
    int A = B.n_agents;
    int N = B.N;
    bool improved_any = false;

    auto sum_patrol_fuel = [&](const SimDayResult& sm) -> int {
        int tot = 0;
        for (int i = 0; i < A; ++i) if (ds.kind[i] == 0) tot += sm.end_fuel[i];
        return tot;
    };

    for (int pass = 0; pass < max_passes; ++pass) {
        if (cand.sim.jammed_next == 0 && cand.sim.congested_next == 0) break;
        bool pass_imp = false;

        // Pass 0: patrols first then refueler; Pass 1: refueler first then patrols
        std::vector<int> aorder;
        aorder.reserve(A);
        if (pass == 0) {
            for (int a = 0; a < A; ++a) if (ds.kind[a] == 0) aorder.push_back(a);
            for (int a = 0; a < A; ++a) if (ds.kind[a] == 1) aorder.push_back(a);
        } else {
            for (int a = 0; a < A; ++a) if (ds.kind[a] == 1) aorder.push_back(a);
            for (int a = 0; a < A; ++a) if (ds.kind[a] == 0) aorder.push_back(a);
        }

        for (int a : aorder) {
            // Re-trace current cand.actions to get exact event steps, fuel timeline, and live road load
            std::vector<std::vector<int>> timeline(A);
            std::vector<std::vector<int>> dep_pos(A, std::vector<int>(S + 1, -1));
            std::vector<std::vector<int8_t>> dep_fuel(A, std::vector<int8_t>(S + 1, 0));
            for (int i = 0; i < A; ++i) {
                timeline[i].reserve(S + 1);
                int cur = ds.pos[i], t = 0, knd = ds.kind[i];
                for (int act : cand.actions[i]) {
                    if (act < 0) {
                        int w = -act;
                        for (int q = 0; q < w; ++q) timeline[i].push_back(cur);
                        t += w;
                    } else {
                        int dur = B.step_dur(cur, ds.traffic);
                        int fc = B.fuel_cost(cur, knd);
                        int nxt = B.nbr[cur][act];
                        for (int q = 0; q < dur; ++q) timeline[i].push_back(cur);
                        t += dur;
                        dep_pos[i][t] = nxt;
                        dep_fuel[i][t] = (int8_t)fc;
                        cur = nxt;
                    }
                }
                timeline[i].push_back(cur);
            }

            std::vector<int> cpos = ds.pos;
            std::vector<int> cfuel = ds.fuel;
            std::vector<int> stock = B.spot_stock;
            std::vector<Mask128> got(A);
            std::vector<bool> evt_a(S + 1, false);
            std::vector<bool> ref_a(S + 1, false);
            std::vector<int> fuel_tl_a(S + 1, ds.fuel[a]);

            for (int t = 1; t <= S; ++t) {
                for (int i = 0; i < A; ++i) {
                    if (dep_pos[i][t] >= 0) {
                        if (ds.kind[i] == 0) cfuel[i] -= dep_fuel[i][t];
                        cpos[i] = dep_pos[i][t];
                    }
                }
                for (int i = 0; i < A; ++i) {
                    if (ds.kind[i] == 0) {
                        int sp = B.cell_to_spot[cpos[i]];
                        if (sp >= 0 && stock[sp] > 0 && !got[i].test(sp)) {
                            stock[sp]--;
                            got[i].set(sp);
                            if (i == a) evt_a[t] = true;
                        }
                    }
                }
                for (int i = 0; i < A; ++i) {
                    if (ds.kind[i] == 0 && cfuel[i] < B.fuel_limit) {
                        for (int r = 0; r < A; ++r) {
                            if (ds.kind[r] == 1 && cpos[r] == cpos[i]) {
                                cfuel[i] = B.fuel_limit;
                                if (i == a || r == a) { evt_a[t] = true; ref_a[t] = true; }
                                break;
                            }
                        }
                    }
                }
                fuel_tl_a[t] = cfuel[a];
            }

            // Build live road load = prev_road_stays + current cand.sim.cur_road_stays
            std::vector<int> live_load(N, 0);
            if (ds.day > 0 && (int)ds.prev_road_stays.size() == N) live_load = ds.prev_road_stays;
            for (int u : B.road_cells) live_load[u] += cand.sim.cur_road_stays[u];

            // Identify move-only segments between anchors in cand.actions[a]
            const auto& acts = cand.actions[a];
            int M_a = (int)acts.size();
            if (M_a == 0) continue;

            std::vector<int> a_t0(M_a), a_t1(M_a), a_c0(M_a), a_c1(M_a), a_fc(M_a);
            int cur = ds.pos[a], t = 0, knd = ds.kind[a];
            for (int idx = 0; idx < M_a; ++idx) {
                a_t0[idx] = t;
                a_c0[idx] = cur;
                int act = acts[idx];
                if (act < 0) {
                    t += (-act);
                    a_c1[idx] = cur;
                    a_fc[idx] = 0;
                } else {
                    int dur = B.step_dur(cur, ds.traffic);
                    a_fc[idx] = B.fuel_cost(cur, knd);
                    cur = B.nbr[cur][act];
                    t += dur;
                    a_c1[idx] = cur;
                }
                a_t1[idx] = t;
            }

            // Suffix flag: any refuel event at step >= t
            std::vector<bool> ref_from(S + 2, false);
            for (int step = S; step >= 0; --step) ref_from[step] = ref_from[step + 1] || ref_a[step];

            // Trailing wait steps at end of actions[a] (only if no refuel event happens during it)
            int trailing_wait = (acts.back() < 0 && !ref_from[a_t0[M_a - 1] + 1]) ? (-acts.back()) : 0;

            struct Seg { int i0, i1; };
            std::vector<Seg> segs;
            int idx = 0;
            while (idx < M_a) {
                if (acts[idx] < 0) { idx++; continue; }
                int i0 = idx;
                while (idx < M_a && acts[idx] >= 0) {
                    bool hit_evt = false;
                    for (int st = a_t0[idx] + 1; st <= a_t1[idx]; ++st) {
                        if (evt_a[st]) { hit_evt = true; break; }
                    }
                    if (hit_evt) { idx++; break; }
                    idx++;
                }
                segs.push_back({i0, idx - 1});
            }

            // Try to decongest each hot segment one at a time (re-syncing on accept)
            bool agent_changed = false;
            for (const auto& sg : segs) {
                if (agent_changed) break; // re-trace cleanly on next agent/pass if modified
                int u_start = a_c0[sg.i0];
                int u_end = a_c1[sg.i1];
                if (u_start == u_end) continue;
                int orig_steps = a_t1[sg.i1] - a_t0[sg.i0];
                int orig_fuel = 0;
                bool is_hot = false;
                for (int k = sg.i0; k <= sg.i1; ++k) {
                    orig_fuel += a_fc[k];
                    int u = a_c0[k];
                    if (B.cells[u] == 1 && (live_load[u] >= B.busy_th || live_load[u] >= B.jam_th - 1)) {
                        is_hot = true;
                    }
                }
                if (!is_hot) continue;

                // Build base_load = live_load minus THIS segment's own road stays
                std::vector<int> base_load = live_load;
                for (int k = sg.i0; k <= sg.i1; ++k) {
                    int u = a_c0[k];
                    if (B.cells[u] == 1) base_load[u] = std::max(0, base_load[u] - (a_t1[k] - a_t0[k]));
                }

                bool downstream_ref = ref_from[a_t1[sg.i1]];
                int extra_steps = (!downstream_ref && trailing_wait > 0) ? std::min(trailing_wait, 8) : 0;
                int max_steps = orig_steps + extra_steps;

                int extra_fuel = INF_I;
                if (knd == 0) {
                    // Never drain patrol fuel during decongestion (moving road->plain saves fuel anyway!).
                    extra_fuel = 0;
                }
                int max_fuel = (extra_fuel >= INF_I / 2) ? INF_I : (orig_fuel + extra_fuel);

                // Fast admissible-pruned bounded Dijkstra from u_start -> u_end avoiding busy/jam thresholds
                std::vector<double> dist(N, INF_D);
                std::vector<int> st_v(N, INF_I);
                std::vector<int> fu_v(N, INF_I);
                std::vector<int> prev_u(N, -1);
                std::vector<int8_t> prev_d(N, -1);

                using PQItem = std::pair<double, int>;
                std::priority_queue<PQItem, std::vector<PQItem>, std::greater<PQItem>> pq;
                dist[u_start] = 0.0;
                st_v[u_start] = 0;
                fu_v[u_start] = 0;
                pq.push({0.0, u_start});

                while (!pq.empty()) {
                    auto [c, u] = pq.top();
                    pq.pop();
                    if (c > dist[u]) continue;
                    if (u == u_end) break;
                    int du = B.step_dur(u, ds.traffic);
                    int nst = st_v[u] + du;
                    if (nst > max_steps) continue;
                    int fu_step = B.fuel_cost(u, knd);
                    int nfu = fu_v[u] + fu_step;
                    if (nfu > max_fuel) continue;

                    double edge_c = 1.0 * du + (knd == 0 ? 0.35 * fu_step : 0.0);
                    if (B.cells[u] == 1) {
                        int b0 = base_load[u];
                        int b1 = b0 + du;
                        if (b0 < B.jam_th && b1 >= B.jam_th) edge_c += 140.0;
                        else if (b0 < B.busy_th && b1 >= B.busy_th) edge_c += 28.0;
                        else if (b1 >= B.jam_th - 1) edge_c += 6.0;
                        else if (b1 >= B.busy_th - 1) edge_c += 2.0;
                    }
                    const auto& nb = B.nbr[u];
                    for (int d = 0; d < 6; ++d) {
                        int v = nb[d];
                        if (v < 0) continue;
                        if (nst + B.hex_dist(v, u_end) > max_steps) continue;
                        double nc = c + edge_c;
                        if (nc < dist[v] - 1e-9) {
                            dist[v] = nc;
                            st_v[v] = nst;
                            fu_v[v] = nfu;
                            prev_u[v] = u;
                            prev_d[v] = (int8_t)d;
                            pq.push({nc, v});
                        }
                    }
                }
                if (prev_u[u_end] < 0) continue;

                // Reconstruct new segment directions
                std::vector<int> rev_d;
                int v = u_end;
                while (v != u_start && v >= 0) {
                    rev_d.push_back((int)prev_d[v]);
                    v = prev_u[v];
                }
                if (v != u_start) continue;
                std::reverse(rev_d.begin(), rev_d.end());
                int new_s = st_v[u_end];

                // Assemble new action list for agent a
                std::vector<int> repl;
                repl.reserve(acts.size() + 12);
                for (int k = 0; k < sg.i0; ++k) repl.push_back(acts[k]);
                for (int d : rev_d) repl.push_back(d);
                if (new_s < orig_steps && downstream_ref) {
                    repl.push_back(-(orig_steps - new_s));
                }
                for (int k = sg.i1 + 1; k < M_a; ++k) repl.push_back(acts[k]);
                if (!downstream_ref) {
                    int delta = new_s - orig_steps;
                    if (delta > 0) {
                        if (repl.empty() || repl.back() >= 0 || (-repl.back()) < delta) continue;
                        repl.back() += delta;
                        if (repl.back() == 0) repl.pop_back();
                    } else if (delta < 0) {
                        if (!repl.empty() && repl.back() < 0) repl.back() += delta;
                        else repl.push_back(delta);
                    }
                }

                auto new_acts = cand.actions;
                new_acts[a] = std::move(repl);
                SimDayResult nsim = simulate_day(B, ds, new_acts);
                if (!nsim.valid) continue;
                auto old_sc = std::make_tuple(cand.sim.new_brands, cand.sim.today_brands, cand.sim.servings);
                auto new_sc = std::make_tuple(nsim.new_brands, nsim.today_brands, nsim.servings);
                if (new_sc < old_sc) continue;

                int old_tr = cand.sim.jammed_next * 5 + cand.sim.congested_next;
                int new_tr = nsim.jammed_next * 5 + nsim.congested_next;
                int f_drop = sum_patrol_fuel(cand.sim) - sum_patrol_fuel(nsim);
                int f_allow = 8 * std::max(0, cand.sim.jammed_next - nsim.jammed_next)
                            + 2 * std::max(0, cand.sim.congested_next - nsim.congested_next);
                if ((new_sc > old_sc && new_tr <= old_tr) || (new_tr < old_tr && f_drop <= f_allow)) {
                    cand.actions = std::move(new_acts);
                    cand.sim = std::move(nsim);
                    improved_any = true;
                    pass_imp = true;
                    agent_changed = true;
                }
            }
        }
        if (!pass_imp) break;
    }
    return improved_any;
}

static CandidateResult run_single_plan(const Board& B, const DayStateCpp& ds, const SearchConfig& cfg,
                                       std::chrono::steady_clock::time_point deadline) {
    CandidateResult out;
    int S = B.day_steps[ds.day];
    int refuel_idx = -1;
    std::vector<int> patrol_starts;
    for (int i = 0; i < B.n_agents; ++i) {
        if (ds.kind[i] == 1 && refuel_idx < 0) refuel_idx = i;
        if (ds.kind[i] == 0) patrol_starts.push_back(ds.pos[i]);
    }
    if (patrol_starts.empty()) return out;
    PlanMode eff_mode = cfg.mode;
    if ((eff_mode == PlanMode::MEET || eff_mode == PlanMode::DEPOT || eff_mode == PlanMode::MOBILE) && refuel_idx < 0) {
        eff_mode = PlanMode::PLAIN;
    }

    // Build base roots: spots first (so spot i has index i!), then patrol starts
    std::vector<int> base_roots = B.spot_pos;
    for (int ps : patrol_starts) base_roots.push_back(ps);

    const std::vector<int>* ps_ptr = (ds.day > 0 && cfg.kappa_load > 0.0) ? &ds.prev_road_stays : nullptr;
    double lam = (double)S * (double)patrol_starts.size() / (double)B.fuel_limit;
    GraphTables G;
    G.build(B, ds.traffic, base_roots, lam, cfg.kappa, cfg.kappa_smooth, cfg.pass_through, cfg.kappa_load, ps_ptr);

    if ((eff_mode == PlanMode::DEPOT || eff_mode == PlanMode::MOBILE || eff_mode == PlanMode::MEET) && refuel_idx >= 0) {
        int central = find_central_cell(B, G);
        if (central >= 0) {
            double tot_st = 0.0;
            for (int sp = 0; sp < B.n_spots; ++sp) tot_st += G.trees[sp].steps[central];
            lam = cfg.lam_scale * 2.0 * (tot_st / std::max(1, B.n_spots)) / (double)B.fuel_limit;
            G.build(B, ds.traffic, base_roots, lam, cfg.kappa, cfg.kappa_smooth, cfg.pass_through, cfg.kappa_load, ps_ptr);
        }
    }

    RefuelLegsCache rlegs{&B, &ds.traffic, cfg.kappa, cfg.kappa_smooth, {}, {}};
    bool reserve_flag = (ds.day + 1 < B.total_days);

    RoutePlan init_rp;
    init_rp.end_targets = cfg.end_targets;
    init_rp.stop_after_brands = cfg.stop_after_brands;
    init_rp.spread_mode = cfg.spread_mode;
    if (eff_mode == PlanMode::MEET) {
        init_rp.init_common(B, G, ds, PlanMode::MEET, S, false);
        init_rp.rstart_cell = ds.pos[refuel_idx];
        init_rp.rlegs = &rlegs;
        init_rp.fill(false);
    } else if (eff_mode == PlanMode::DEPOT || eff_mode == PlanMode::MOBILE) {
        int rpos = ds.pos[refuel_idx];
        const auto& rsteps = rlegs.get(rpos).steps;
        std::vector<int> depot_cands;
        if (B.cell_to_spot[rpos] < 0) depot_cands.push_back(rpos);
        std::vector<std::pair<long long, int>> central_list;
        for (int c = 0; c < B.N; ++c) {
            if (B.cells[c] != 0 || B.cell_to_spot[c] >= 0 || rsteps[c] > S / 2) continue;
            long long tot = 0;
            bool ok = true;
            for (int sp = 0; sp < B.n_spots; ++sp) {
                int d = G.trees[sp].steps[c];
                if (d >= INF_I) { ok = false; break; }
                tot += d;
            }
            if (ok) central_list.push_back({tot, c});
        }
        std::sort(central_list.begin(), central_list.end());
        for (const auto& [_, c] : central_list) {
            if (depot_cands.size() >= 5) break;
            if (std::find(depot_cands.begin(), depot_cands.end(), c) == depot_cands.end())
                depot_cands.push_back(c);
        }
        // Build mobile station candidates too if MOBILE
        std::vector<std::vector<StationWin>> station_schedules;
        std::vector<int> extra_cells = depot_cands;

        if (eff_mode == PlanMode::MOBILE && B.n_spots >= 4) {
            int min_r = B.H, max_r = 0, min_c = B.W, max_c = 0;
            for (int sp = 0; sp < B.n_spots; ++sp) {
                int r = B.spot_pos[sp] / B.W, c = B.spot_pos[sp] % B.W;
                min_r = std::min(min_r, r); max_r = std::max(max_r, r);
                min_c = std::min(min_c, c); max_c = std::max(max_c, c);
            }
            int axis = ((max_r - min_r) >= (max_c - min_c)) ? 0 : 1;
            auto coord_a = [&](int sp) { return axis == 0 ? (B.spot_pos[sp] / B.W) : (B.spot_pos[sp] % B.W); };
            std::vector<int> order(B.n_spots);
            std::iota(order.begin(), order.end(), 0);
            std::sort(order.begin(), order.end(), [&](int a, int b) { return coord_a(a) < coord_a(b); });
            auto best_station_for = [&](const std::vector<int>& part) -> int {
                int bc = -1; long long bt = (1LL << 60);
                for (int c = 0; c < B.N; ++c) {
                    if (B.cells[c] != 0 || B.cell_to_spot[c] >= 0 || rsteps[c] >= S) continue;
                    long long tot = 0; bool ok = true;
                    for (int sp : part) { int d = G.trees[sp].steps[c]; if (d >= INF_I) { ok = false; break; } tot += d; }
                    if (ok && tot < bt) { bt = tot; bc = c; }
                }
                return bc;
            };
            // 2-stop stations
            std::vector<int> h0(order.begin(), order.begin() + B.n_spots / 2);
            std::vector<int> h1(order.begin() + B.n_spots / 2, order.end());
            int sa = best_station_for(h0), sb = best_station_for(h1);
            if (sa >= 0 && sb >= 0 && sa != sb) {
                if (rsteps[sb] < rsteps[sa]) std::swap(sa, sb);
                extra_cells.push_back(sa); extra_cells.push_back(sb);
                int dab = rlegs.get(sa).steps[sb], dba = rlegs.get(sb).steps[sa];
                std::vector<std::tuple<int, int, int, int>> sws = {
                    {sa, sb, S / 3, dab}, {sa, sb, S / 2, dab}, {sa, sb, 2 * S / 3, dab}, {sb, sa, S / 2, dba}
                };
                for (auto [f1, f2, sw, dr] : sws) {
                    int o1 = rsteps[f1];
                    if (o1 >= sw || dr >= INF_I) continue;
                    int o2 = sw + dr;
                    if (o2 >= S) continue;
                    station_schedules.push_back({{-1, f1, o1, sw}, {-1, f2, o2, S}});
                }
            }
            // 3-stop sweep stations (E032)
            if (B.n_spots >= 6) {
                int k3 = B.n_spots;
                std::vector<int> p0(order.begin(), order.begin() + k3 / 3);
                std::vector<int> p1(order.begin() + k3 / 3, order.begin() + 2 * k3 / 3);
                std::vector<int> p2(order.begin() + 2 * k3 / 3, order.end());
                int s0 = best_station_for(p0), s1 = best_station_for(p1), s2 = best_station_for(p2);
                if (s0 >= 0 && s1 >= 0 && s2 >= 0 && s0 != s1 && s1 != s2 && s0 != s2) {
                    if (rsteps[s2] < rsteps[s0]) std::swap(s0, s2);
                    extra_cells.push_back(s0); extra_cells.push_back(s1); extra_cells.push_back(s2);
                    int d01 = rlegs.get(s0).steps[s1], d12 = rlegs.get(s1).steps[s2];
                    for (auto [f1, f2] : std::vector<std::pair<double, double>>{{1.0/3, 2.0/3}, {0.25, 0.5}, {0.5, 0.75}}) {
                        int sw1 = (int)(S * f1), sw2 = (int)(S * f2);
                        int o1 = rsteps[s0];
                        if (o1 >= sw1 || d01 >= INF_I || d12 >= INF_I) continue;
                        int o2 = sw1 + d01;
                        if (o2 >= sw2) continue;
                        int o3 = sw2 + d12;
                        if (o3 >= S) continue;
                        station_schedules.push_back({{-1, s0, o1, sw1}, {-1, s1, o2, sw2}, {-1, s2, o3, S}});
                    }
                }
            }
        }

        // Rebuild G once including all candidate depot/station cells
        std::vector<int> full_roots = base_roots;
        for (int c : extra_cells) full_roots.push_back(c);
        G.build(B, ds.traffic, full_roots, lam, cfg.kappa, cfg.kappa_smooth, cfg.pass_through, cfg.kappa_load, ps_ptr);

        bool has_best_d = false;
        ObjTuple best_d_obj;
        auto eval_sched = [&](PlanMode pm, std::vector<StationWin> sts) {
            for (auto& sw : sts) sw.node_idx = G.cell_to_idx[sw.cell];
            RoutePlan r;
            r.end_targets = cfg.end_targets;
            r.stop_after_brands = cfg.stop_after_brands;
            r.spread_mode = cfg.spread_mode;
            r.init_common(B, G, ds, pm, S, reserve_flag);
            r.setup_depot(sts);
            r.fill(false);
            for (int p = 0; p < r.P; ++p) {
                RoutePlan cnd = r;
                cnd.route[p].clear();
                cnd.recompute(p);
                cnd.add_depot(p);
                cnd.fill(false);
                if (cnd.objective() >= r.objective()) r = std::move(cnd);
            }
            ObjTuple ob = r.objective();
            if (!has_best_d || ob > best_d_obj) {
                has_best_d = true; best_d_obj = ob; init_rp = std::move(r);
            }
        };
        for (int c : depot_cands) eval_sched(PlanMode::DEPOT, {{-1, c, rsteps[c], S}});
        for (const auto& sch : station_schedules) eval_sched(PlanMode::MOBILE, sch);
        if (!has_best_d) return out;
    } else {
        init_rp.init_common(B, G, ds, PlanMode::PLAIN, S, false);
        init_rp.fill(false);
    }

    // Build initial starts + route pool
    std::vector<std::unordered_map<Mask128, std::pair<double, std::vector<int>>, Mask128Hash>> pool(init_rp.P);
    auto collect_pool = [&](const RoutePlan& r) {
        if (!cfg.use_pool_pack) return;
        for (int p = 0; p < r.P; ++p) {
            if (!r.feasible_p(p)) continue;
            Mask128 m;
            int sc = G.idx_to_cell[r.start_idx[p]];
            int sp0 = B.cell_to_spot[sc];
            if (sp0 >= 0) m.set(sp0);
            int ia = r.start_idx[p];
            for (int v : r.route[p]) {
                if (G.pass_through) m |= G.pm(ia, v);
                if (v < B.n_spots) m.set(v);
                ia = v;
            }
            double c = r.cost_p(p);
            auto& mp = pool[p];
            auto it = mp.find(m);
            if (it == mp.end() || c < it->second.first) mp[m] = {c, r.route[p]};
        }
    };

    std::vector<RoutePlan> starts;
    starts.push_back(init_rp);
    collect_pool(init_rp);

    if (cfg.hard_brand && init_rp.objective().today_b < B.n_brands) {
        RoutePlan hb = init_rp;
        for (int p = 0; p < hb.P; ++p) { hb.route[p].clear(); hb.recompute(p); }
        hb.fill(true);
        if (hb.all_feasible()) { starts.push_back(hb); collect_pool(hb); }
    }
    if (cfg.beam_width > 0 && !cfg.stop_after_brands) {
        std::vector<int> ord_fwd(init_rp.P), ord_rev(init_rp.P), ord_lowf(init_rp.P);
        std::iota(ord_fwd.begin(), ord_fwd.end(), 0);
        std::iota(ord_rev.begin(), ord_rev.end(), 0);
        std::reverse(ord_rev.begin(), ord_rev.end());
        std::iota(ord_lowf.begin(), ord_lowf.end(), 0);
        std::sort(ord_lowf.begin(), ord_lowf.end(), [&](int a, int b) {
            if (init_rp.fuel0[a] != init_rp.fuel0[b]) return init_rp.fuel0[a] < init_rp.fuel0[b];
            return a < b;
        });
        struct BeamSpec { const std::vector<int>* ord; bool bf; };
        std::vector<BeamSpec> bspecs = {{&ord_fwd, true}, {&ord_fwd, false}};
        if (init_rp.P >= 2) {
            bspecs.push_back({&ord_rev, true});
            if (ord_lowf != ord_fwd && ord_lowf != ord_rev) bspecs.push_back({&ord_lowf, true});
        }
        for (const auto& bs : bspecs) {
            if (std::chrono::steady_clock::now() >= deadline) break;
            RoutePlan alt = init_rp;
            alt.beam_build(cfg.beam_width, bs.bf, cfg.use_pool_pack ? &pool : nullptr, bs.ord);
            alt.fill(false);
            if (alt.all_feasible()) { starts.push_back(alt); collect_pool(alt); }
        }
    }

    // Ruin and Recreate across starts
    RoutePlan best = starts[0];
    ObjTuple best_obj = best.objective();
    // v5.3-A archive: patrol end-spot signature -> best plan seen with that signature
    std::unordered_map<uint64_t, std::pair<ObjTuple, RoutePlan>> arch;
    auto arch_sig = [&](const RoutePlan& rp) -> uint64_t {
        uint64_t h = 1469598103934665603ULL;
        for (int p = 0; p < rp.P; ++p) {
            int e = rp.route[p].empty() ? -1 - rp.start_idx[p] : rp.route[p].back();
            h ^= (uint64_t)(e + 1000003); h *= 1099511628211ULL;
        }
        return h;
    };
    auto arch_add = [&](const RoutePlan& rp, const ObjTuple& o) {
        if (cfg.arch_k <= 0 || !rp.all_feasible()) return;
        uint64_t h = arch_sig(rp);
        auto it = arch.find(h);
        if (it == arch.end()) {
            if ((int)arch.size() >= 8 * cfg.arch_k) {   // evict the weakest entry
                auto worst = arch.begin();
                for (auto jt = arch.begin(); jt != arch.end(); ++jt) if (worst->second.first > jt->second.first) worst = jt;
                if (!(o > worst->second.first)) return;
                arch.erase(worst);
            }
            arch.emplace(h, std::make_pair(o, rp));
        } else if (o > it->second.first) {
            it->second = std::make_pair(o, rp);
        }
    };
    int n_starts = (int)starts.size();
    int rounds_per = std::max(1, cfg.iterations / n_starts);

    for (int si = 0; si < n_starts; ++si) {
        std::mt19937_64 rng(cfg.seed * 1000003ULL + (uint64_t)ds.day * 97ULL + (uint64_t)si * 7919ULL + 17ULL);
        RoutePlan cur = starts[si];
        ObjTuple cur_obj = cur.objective();
        if (cur_obj > best_obj) { best = cur; best_obj = cur_obj; }
        std::uniform_real_distribution<double> u01(0.0, 1.0);

        for (int k = 0; k < rounds_per; ++k) {
            if ((k & 15) == 0 && std::chrono::steady_clock::now() >= deadline) break;
            RoutePlan cand = cur;
            bool miss = (cur_obj.today_b < B.n_brands);
            cand.ruin(rng, miss);
            cand.fill(cfg.hard_brand && miss && ((k & 1) == 1));
            collect_pool(cand);
            ObjTuple obj = cand.objective();
            double temp = cfg.anneal * (1.0 - (double)k / (double)rounds_per);
            bool accept = (obj >= cur_obj);
            if (!accept && temp > 1e-6 && obj.new_b == cur_obj.new_b && obj.today_b == cur_obj.today_b) {
                double diff = (double)(obj.serv - cur_obj.serv);
                if (diff < 0.0 && u01(rng) < std::exp(diff / temp)) accept = true;
            }
            if (accept) {
                if (cfg.arch_k > 0 && obj.new_b >= best_obj.new_b && obj.today_b >= best_obj.today_b) arch_add(cand, obj);
                cur = std::move(cand);
                cur_obj = obj;
                if (obj > best_obj) {
                    best = cur;
                    best_obj = obj;
                    // Multi-patrol local search (2-opt + inter-patrol relocate + 1-1 swap) + re-fill on new best
                    RoutePlan pol = best;
                    pol.local_search();
                    pol.fill(false);
                    collect_pool(pol);
                    ObjTuple pobj = pol.objective();
                    if (pol.all_feasible() && pobj > best_obj) {
                        best = std::move(pol);
                        best_obj = pobj;
                        cur = best;
                        cur_obj = best_obj;
                    }
                }
            }
        }
    }

    // Route-pool Set Packing Combiner + targeted brand ejection chain + final local search polish
    if (cfg.use_pool_pack && std::chrono::steady_clock::now() < deadline) {
        if (pack_route_pool(best, best_obj, pool)) {
            RoutePlan pol = best;
            pol.local_search();
            pol.fill(false);
            ObjTuple pobj = pol.objective();
            if (pol.all_feasible() && pobj > best_obj) {
                best = std::move(pol);
                best_obj = pobj;
            }
        }
    }
    if (best_obj.today_b < B.n_brands && std::chrono::steady_clock::now() < deadline) {
        RoutePlan rep = best;
        if (rep.repair_missing_brands()) {
            rep.local_search();
            rep.fill(false);
            ObjTuple robj = rep.objective();
            if (rep.all_feasible() && robj > best_obj) {
                best = std::move(rep);
                best_obj = robj;
            }
        }
    }

    if (cfg.spread_mode > 0) {
        best.optimize_endpoints();
        best_obj = best.objective();
    }
    std::vector<std::vector<int>> acts;
    if (!build_actions(B, ds, best, refuel_idx, rlegs, acts, cfg.ref_expansions, cfg.multi_team)) return out;
    SimDayResult sim = simulate_day(B, ds, acts);
    if (!sim.valid) return out;
    out.valid = true;
    out.actions = std::move(acts);
    out.sim = std::move(sim);
    // v5.3-A: materialise the archive (same C1/C2 today, different end signature, servings within slack)
    if (cfg.arch_k > 0 && cfg.arch_out != nullptr && !arch.empty()) {
        uint64_t best_sig = arch_sig(best);
        std::vector<std::pair<ObjTuple, const RoutePlan*>> cand_list;
        for (const auto& kv : arch) {
            if (kv.first == best_sig) continue;
            const ObjTuple& o = kv.second.first;
            if (o.new_b != best_obj.new_b || o.today_b != best_obj.today_b) continue;
            if (o.serv < best_obj.serv - cfg.arch_slack) continue;
            cand_list.push_back({o, &kv.second.second});
        }
        std::sort(cand_list.begin(), cand_list.end(), [](const auto& a, const auto& b) { return a.first > b.first; });
        int added = 0;
        for (const auto& cl : cand_list) {
            if (added >= cfg.arch_k || std::chrono::steady_clock::now() >= deadline) break;
            std::vector<std::vector<int>> a2;
            if (!build_actions(B, ds, *cl.second, refuel_idx, rlegs, a2, cfg.ref_expansions, cfg.multi_team)) continue;
            SimDayResult s2 = simulate_day(B, ds, a2);
            if (!s2.valid || s2.new_brands != out.sim.new_brands || s2.today_brands != out.sim.today_brands) continue;
            CandidateResult cr;
            cr.valid = true; cr.actions = std::move(a2); cr.sim = std::move(s2); cr.tag = "arch";
            cfg.arch_out->push_back(std::move(cr));
            ++added;
        }
    }
    return out;
}

struct RolloutScore {
    int c1 = 0;
    int c2 = 0;
    double disc_c3 = 0.0;
    int raw_c3 = 0;

    bool operator>(const RolloutScore& o) const {
        if (c1 != o.c1) return c1 > o.c1;
        if (c2 != o.c2) return c2 > o.c2;
        if (std::abs(disc_c3 - o.disc_c3) > 1e-6) return disc_c3 > o.disc_c3;
        return raw_c3 > o.raw_c3;
    }
    bool operator!=(const RolloutScore& o) const {
        return c1 != o.c1 || c2 != o.c2 || std::abs(disc_c3 - o.disc_c3) > 1e-6 || raw_c3 != o.raw_c3;
    }
};

// E050 Stockfish-NNUE Learned Value Function (trained strictly on 1,552 dev-only counterfactual states)
namespace hex_val {
static constexpr int kNumFeats = 18;
static constexpr float kLinearW[kNumFeats] = {
    11.631238f, -1.007431f, 4.425189f, -76.469070f, -4.434843f, -27.264021f, -4.971736f, 0.000000f, -0.415617f, -5.582405f, -18.392540f, -13.359747f, -5.601859f, -1.436980f, -10.948664f, 0.000000f, 0.000000f, 0.000000f
};
static inline double eval_linear_c3(const float f[kNumFeats]) {
    double s = 0.0;
    for (int i = 0; i < kNumFeats; ++i) s += (double)kLinearW[i] * (double)f[i];
    return s;
}
static constexpr int kHidden = 16;
static constexpr int kNumNets = 3;
static constexpr float kMu[kNumFeats] = { 0.842605f, 0.653783f, 0.001919f, 0.014033f, 1.193764f, 0.152348f, 0.339670f, 1.000000f, 0.819808f, 0.354979f, 0.056294f, 0.122934f, 0.053882f, 0.048535f, 0.113073f, 0.497513f, 0.385558f, 0.198556f };
static constexpr float kSd[kNumFeats] = { 0.122162f, 0.235769f, 0.009228f, 0.032321f, 0.531680f, 0.077878f, 0.169826f, 0.000100f, 0.207207f, 0.229520f, 0.079177f, 0.120538f, 0.075804f, 0.075489f, 0.123430f, 0.245535f, 0.217832f, 0.398916f };
static constexpr float kW1_0[kHidden][kNumFeats] = {
    { 0.197039f, 0.139149f, -0.727386f, -0.440873f, -0.575943f, -0.192172f, -0.354328f, 0.177232f, 0.544904f, 0.140360f, -0.451612f, -0.190292f, -0.780520f, -0.537881f, -0.483339f, -0.247811f, 0.121358f, -0.544594f },
    { -0.284740f, -0.052192f, 0.778477f, 0.579955f, 0.360764f, -0.221475f, -0.802468f, 0.023652f, 0.232378f, -0.280395f, -0.025128f, 0.347873f, -0.132125f, 0.100213f, 0.190728f, 0.142822f, -1.108886f, 0.439539f },
    { -0.317291f, 0.081658f, -0.149710f, 0.574523f, 1.012874f, 0.080571f, 0.434397f, -0.208706f, 0.002942f, -0.075297f, 0.651136f, 0.148788f, 0.398781f, 0.140920f, 0.649858f, 0.163536f, -0.545432f, 0.953625f },
    { 0.742335f, -0.346881f, 0.108233f, -0.508289f, -0.381364f, -0.534333f, -0.661798f, 0.089894f, 0.316564f, 0.250644f, -0.709599f, 0.358829f, -0.819999f, 0.017638f, 0.325778f, 0.317743f, -0.560687f, 0.316035f },
    { 0.535128f, 0.128363f, 0.278938f, -0.149484f, 0.039807f, -0.634194f, 0.503084f, -0.139840f, -0.800481f, -0.587077f, 0.513307f, -1.186966f, 0.611125f, -0.482568f, -1.126740f, 0.514580f, 0.910426f, 0.394095f },
    { 0.111172f, -0.011023f, -0.010277f, -0.033343f, -0.070803f, 0.072052f, 0.330185f, 0.046785f, -0.473377f, 0.270389f, 0.822947f, 1.037649f, 0.747482f, 0.418593f, 0.041150f, -0.016289f, -0.648412f, 0.464706f },
    { 0.259485f, 0.182580f, 0.039312f, 0.018085f, -0.644486f, 0.265011f, 0.268263f, -0.188497f, -0.191145f, 0.414605f, 0.434943f, 0.914996f, 0.631731f, 0.519122f, 0.029854f, 0.108819f, -0.434109f, 0.610626f },
    { -0.207202f, -0.067804f, 0.123448f, 0.159151f, -0.033242f, 0.412096f, 0.002348f, -0.011471f, 1.046610f, 0.586360f, 0.034685f, 0.075584f, -0.011569f, 0.071837f, 0.861628f, 1.188373f, 0.243996f, 0.023469f },
    { -0.182438f, -0.751578f, -0.119273f, -0.413813f, -0.539903f, -0.406141f, -0.399854f, -0.188659f, -0.368397f, -0.302955f, -0.479479f, -0.611043f, -0.588030f, -0.770688f, -0.364258f, -0.220159f, 0.397434f, -0.871968f },
    { -0.349211f, -0.361503f, -0.181519f, 0.250993f, -0.132050f, 0.430937f, 0.044091f, -0.015085f, -0.149565f, 0.597566f, 0.567962f, -0.450330f, -0.156337f, 0.101717f, 0.224035f, 0.010034f, -0.519930f, -0.200871f },
    { 0.049813f, 0.035732f, 0.045353f, -0.454320f, -0.058396f, -0.333008f, -0.475016f, -0.047009f, -0.175284f, -0.507322f, -0.329101f, 0.588264f, -0.374097f, -0.216218f, -0.660387f, -0.263819f, 0.706481f, -0.055749f },
    { 0.101076f, -0.782371f, -0.174400f, -0.208665f, -0.690550f, -0.447402f, -0.338092f, 0.156454f, -0.333503f, -0.259639f, -0.540716f, -0.475254f, -0.754063f, -0.437020f, -0.046024f, 0.004834f, 0.204032f, -0.629287f },
    { -0.462991f, -0.441895f, 0.029677f, 0.156678f, 1.029249f, 0.243979f, 0.196320f, 0.006329f, -0.879425f, 0.061907f, 0.360115f, -0.140852f, 0.387890f, -0.216647f, -0.107003f, 0.530663f, -0.967034f, -0.388792f },
    { 0.343080f, 0.462112f, 0.141368f, -0.066963f, -0.689440f, 0.739955f, 0.534829f, 0.167697f, 0.063112f, 0.173250f, 0.681430f, 0.928162f, 0.862569f, 0.200986f, 0.657783f, 0.338945f, -0.638891f, 0.547188f },
    { 0.756949f, 0.247199f, -0.783511f, -0.609385f, -1.287754f, -0.124394f, -0.085943f, -0.149169f, 0.030746f, 0.391101f, -0.090248f, -0.150963f, -0.015379f, 0.090840f, -0.976631f, -0.355361f, 0.624294f, -0.500948f },
    { -0.113178f, 0.099597f, -0.088965f, -0.544078f, -0.352041f, -0.438049f, -0.315279f, -0.145161f, 0.305285f, 0.043268f, -0.076108f, -0.690557f, 0.016246f, 0.324482f, -0.186181f, -0.186653f, 0.313869f, -0.542335f },
};
static constexpr float kB1_0[kHidden] = { 0.822779f, -0.275733f, -1.904169f, 1.176846f, -0.205102f, -0.025751f, -0.673549f, -1.040756f, 0.737948f, -1.912371f, 2.195109f, 0.718193f, -1.127138f, -0.295067f, 0.730783f, 2.138288f };
static constexpr float kW2_0[kHidden] = { 0.253002f, -1.048090f, -1.273732f, 1.187290f, 1.616374f, -0.585476f, -0.799390f, -1.212632f, 0.827665f, -1.197429f, 1.291740f, 0.796901f, -1.418282f, -0.873588f, 0.988421f, 1.350803f };
static constexpr float kW1_1[kHidden][kNumFeats] = {
    { -0.074530f, 0.526944f, -0.006749f, 0.330794f, 0.521062f, 0.696921f, 0.580383f, 0.113718f, -0.058766f, -0.097703f, 0.884064f, 0.185195f, 1.060498f, -0.025443f, 0.235839f, -0.174225f, 0.073201f, 0.437861f },
    { -0.188538f, 0.280001f, -0.095055f, 0.169077f, -0.178127f, 0.098511f, -0.370236f, 0.010703f, 0.910570f, 0.498539f, -0.549863f, 1.183676f, -0.525584f, 0.432812f, 0.604369f, -0.122308f, -0.565341f, -0.652628f },
    { -0.457248f, -0.266638f, -0.077800f, 0.187223f, 0.752435f, 0.240703f, 0.215594f, 0.002647f, -0.350665f, 0.121426f, 0.461604f, 0.462030f, 0.195841f, -0.158682f, 0.111674f, 0.093278f, -0.571481f, 0.383069f },
    { -0.179969f, -0.329778f, 0.119145f, -0.249802f, -0.246386f, 0.065020f, 0.023351f, 0.145191f, -0.082497f, 0.616051f, -0.217355f, -0.964908f, -0.022203f, 0.211651f, -0.945109f, 0.506256f, 0.744382f, 0.420715f },
    { 0.632240f, 0.265289f, 0.239766f, -0.223858f, -0.440857f, -0.078657f, 0.142727f, 0.112512f, -0.322968f, -0.660968f, 0.219552f, -0.561728f, 0.430700f, -0.424521f, -0.758263f, 0.284194f, 0.678627f, 0.462476f },
    { 0.678058f, 0.196713f, 0.150599f, -0.352102f, -0.707101f, -0.259048f, 0.313533f, 0.040038f, -0.256294f, -0.668129f, 0.139796f, -0.440819f, 0.116930f, -0.423823f, -0.673441f, 0.498337f, 0.532132f, 0.379539f },
    { 0.137609f, -0.020288f, -0.188370f, 0.813845f, 1.234618f, 0.060240f, -0.080707f, 0.166808f, 0.472703f, 0.239243f, 0.348942f, 0.084985f, 0.301500f, 0.186372f, 0.953867f, 0.525700f, -0.565243f, 1.066982f },
    { -0.477472f, 0.125535f, -0.190498f, 0.323526f, -0.130523f, 0.574080f, 0.469290f, 0.148120f, -0.074671f, 0.272101f, 0.859141f, -0.263268f, 0.300346f, -0.218212f, 0.172319f, 0.037908f, -0.621646f, 0.023070f },
    { -0.262587f, -0.192035f, 0.096985f, 0.736423f, 1.009770f, 0.570826f, 0.170543f, 0.218391f, -0.480086f, -0.201712f, -0.542950f, 0.091992f, -0.652035f, -0.268409f, -0.117549f, 0.135875f, -0.208278f, -0.825090f },
    { -0.052046f, 0.005648f, 0.090693f, -0.081110f, -0.146347f, 0.382232f, 0.108828f, -0.101875f, -0.232169f, 0.354736f, 0.586487f, 0.627349f, 0.915592f, 1.118893f, 0.334005f, -0.401229f, -0.631953f, 0.853026f },
    { -0.257664f, -0.312790f, -0.317627f, -0.629947f, -1.568605f, -0.005668f, -0.283406f, -0.174235f, 0.012109f, -0.194900f, -0.216600f, -0.311919f, -0.325809f, -0.074528f, 0.193652f, -0.715882f, -0.011184f, -0.397764f },
    { -0.149067f, 0.171573f, 0.226544f, 0.052819f, 0.350041f, 0.478743f, 0.537260f, 0.006655f, -0.413211f, -0.022002f, 0.958475f, 0.007457f, 1.046046f, 0.797424f, 0.029414f, 0.225990f, -0.288797f, 0.675743f },
    { 0.015821f, 0.154375f, -0.310338f, 0.626855f, 0.765253f, 0.741814f, 0.168910f, -0.157454f, -0.143035f, 0.093283f, -0.300000f, -0.259269f, -0.238637f, 0.352103f, -0.169419f, 0.486184f, 0.125950f, -0.558686f },
    { 0.119452f, 0.094505f, -0.327865f, 0.066784f, 0.593646f, -0.577352f, -0.218622f, -0.019580f, 0.158703f, 0.158927f, -0.346875f, -0.657749f, -0.688200f, -1.155289f, -1.179101f, 0.385335f, 0.993115f, -0.529937f },
    { 0.514970f, 0.522373f, 0.144380f, -0.485844f, -1.097257f, -0.197016f, -0.308198f, -0.027517f, 0.680581f, -0.012168f, -0.546604f, 0.260023f, -0.416126f, 0.049551f, 0.145031f, -0.442379f, 1.113382f, 0.285927f },
    { 0.351363f, -0.165013f, -0.189686f, -0.486820f, -0.646259f, -0.896909f, 0.123591f, -0.009173f, -0.576833f, 0.160949f, 0.008429f, 0.384758f, 0.377240f, -0.391694f, -0.650321f, -0.935116f, -0.805908f, 0.616782f },
};
static constexpr float kB1_1[kHidden] = { -1.456170f, 0.552463f, -1.870673f, 0.169758f, 0.167233f, 0.635609f, -1.058143f, -2.028217f, -1.161021f, -0.598052f, 0.939586f, -1.605086f, -1.523867f, 0.345674f, 1.251276f, 0.939383f };
static constexpr float kW2_1[kHidden] = { -0.987804f, -1.426689f, -1.289068f, 1.140871f, 0.823718f, 0.981306f, -1.215348f, -1.315306f, -1.508578f, -0.855441f, 1.329656f, -1.213662f, -1.298380f, 0.928248f, 1.373772f, 1.552222f };
static constexpr float kW1_2[kHidden][kNumFeats] = {
    { -0.370681f, -0.067089f, -0.145355f, 0.391273f, 0.073524f, 0.115400f, -0.770553f, -0.180724f, 0.153825f, 0.110658f, -0.404658f, 1.304870f, -0.659061f, 0.701919f, 0.848428f, 0.486584f, 0.614167f, -0.782556f },
    { -0.126480f, 0.017646f, -0.143154f, 0.003854f, 0.137118f, -0.263183f, -0.343344f, 0.058862f, 0.276906f, -0.609391f, -0.659070f, -0.704657f, -0.918862f, -1.109996f, -0.161125f, 0.268890f, 0.786019f, -0.518162f },
    { 0.384577f, 0.203133f, -0.378697f, -0.654768f, -0.663265f, -0.261783f, 0.377722f, 0.086921f, 0.209731f, 0.362987f, 0.275369f, -1.104893f, 0.358214f, 0.802636f, -0.462976f, -0.151020f, 0.821095f, -0.187806f },
    { 0.258654f, 0.445942f, 0.129160f, 0.267619f, 0.267284f, 0.373001f, 0.342552f, -0.191051f, 0.755192f, 0.391178f, 0.797227f, -0.003360f, 0.615405f, -0.205441f, -0.018034f, 0.261262f, -0.026061f, 0.256774f },
    { -0.519043f, 0.265491f, -0.189131f, 0.102103f, 0.179216f, 0.099079f, -0.278302f, -0.141302f, 0.944142f, 0.446283f, -0.563059f, 0.882277f, -0.487916f, 0.447473f, 0.840598f, -0.486363f, -0.858163f, -0.749470f },
    { -0.380666f, -0.753075f, -0.048843f, -0.083031f, 0.830473f, -0.643986f, -0.645090f, -0.139331f, -0.273793f, 0.300799f, -0.411583f, -0.790872f, -0.678275f, -0.530201f, -0.733916f, -0.265799f, 0.400058f, -0.248033f },
    { -0.296083f, 0.209884f, 0.068623f, -0.825805f, -0.654844f, -0.278506f, -0.453964f, -0.042133f, 0.184788f, -0.019615f, -0.282346f, -0.355964f, 0.080447f, 0.381110f, -0.492769f, -0.134684f, 0.496744f, -0.339836f },
    { -0.381722f, 0.331665f, 0.010410f, 0.119479f, -0.434610f, 0.726895f, 0.508691f, -0.199363f, -0.192888f, 0.152645f, 0.719517f, -0.284269f, 0.691943f, -0.205438f, -0.094249f, -0.002373f, -0.668830f, 0.003694f },
    { -0.386713f, -0.300949f, -0.315151f, 0.593637f, 1.210308f, 0.055975f, 0.221456f, -0.036047f, -0.057633f, 0.138977f, 0.254505f, -0.003837f, 0.085228f, 0.099962f, 0.785750f, 0.498876f, -0.754261f, 0.160787f },
    { 0.249645f, -0.445375f, -0.007229f, -0.360078f, -0.977910f, -0.186041f, -0.264143f, -0.176262f, -0.605530f, -0.408263f, -0.202722f, -0.267748f, -0.537852f, -0.257958f, -0.869886f, -0.319344f, 0.682445f, -0.951867f },
    { -0.590578f, 0.050254f, -0.368052f, 0.578819f, 0.486815f, -0.027318f, -0.356409f, 0.082149f, 0.076565f, 0.680735f, 0.282160f, 0.306623f, 0.191874f, 0.331394f, 0.334488f, -1.105620f, -0.002775f, -0.283639f },
    { 0.518461f, 0.303640f, 0.154090f, -0.462701f, -1.160136f, -0.217077f, -0.398837f, 0.139231f, 0.591698f, -0.034729f, -0.449880f, 0.236517f, -0.595811f, 0.177274f, 0.010714f, -0.436694f, 1.036924f, 0.301580f },
    { -0.139634f, 0.050245f, 0.077959f, 0.955519f, 0.844957f, 0.151745f, 0.490749f, 0.160867f, -0.381368f, -0.196459f, -0.495303f, 0.384852f, -0.511548f, -0.629550f, -0.425406f, 0.195283f, -0.135022f, -0.666330f },
    { -0.276378f, 0.143501f, 0.193772f, 0.119532f, 0.644963f, 0.421921f, 0.617646f, 0.088084f, -0.498977f, -0.165676f, 1.180189f, -0.068580f, 1.181779f, 0.749690f, 0.131195f, 0.185226f, -0.423405f, 0.773618f },
    { -0.170611f, 0.163217f, -0.145941f, -0.159101f, -0.059095f, -0.142078f, -0.370935f, 0.135889f, -0.007028f, -0.793799f, -0.055071f, 0.152663f, -0.050033f, -0.125789f, -0.450874f, -0.120813f, 0.244191f, 0.251361f },
    { 0.514516f, -0.070339f, -0.115730f, -0.400358f, -1.292827f, -0.752998f, -0.130614f, -0.051245f, -0.035508f, 0.297367f, 0.266823f, -0.004336f, 0.149137f, -0.146546f, 0.128395f, -0.332636f, 0.151204f, 0.641809f },
};
static constexpr float kB1_2[kHidden] = { 0.409387f, 0.577250f, 0.141648f, -1.095216f, 0.784635f, 0.446264f, 1.989980f, -1.830288f, -1.264106f, 0.887877f, -1.128783f, 1.256351f, -1.404936f, -1.549447f, 2.048134f, 0.801770f };
static constexpr float kW2_2[kHidden] = { -1.300042f, 0.973782f, 1.229668f, -1.088103f, -1.443208f, 1.153290f, 1.328499f, -1.281493f, -1.225945f, 1.060991f, -1.341211f, 1.229247f, -1.471143f, -1.335829f, 1.201553f, 0.978491f };
static inline double eval_mlp_c3(const float f[kNumFeats]) {
    float xn[kNumFeats];
    for (int i = 0; i < kNumFeats; ++i) {
        if (kSd[i] < 0.005f) {
            xn[i] = 0.0f;
        } else {
            float z = (f[i] - kMu[i]) / kSd[i];
            xn[i] = std::max(-4.0f, std::min(4.0f, z));
        }
    }
    double tot = 0.0;
    { double out = 0.0; for (int h = 0; h < kHidden; ++h) { float z = kB1_0[h]; for (int i = 0; i < kNumFeats; ++i) z += kW1_0[h][i] * xn[i]; out += (double)kW2_0[h] * std::tanh((double)z); } tot += out; }
    { double out = 0.0; for (int h = 0; h < kHidden; ++h) { float z = kB1_1[h]; for (int i = 0; i < kNumFeats; ++i) z += kW1_1[h][i] * xn[i]; out += (double)kW2_1[h] * std::tanh((double)z); } tot += out; }
    { double out = 0.0; for (int h = 0; h < kHidden; ++h) { float z = kB1_2[h]; for (int i = 0; i < kNumFeats; ++i) z += kW1_2[h][i] * xn[i]; out += (double)kW2_2[h] * std::tanh((double)z); } tot += out; }
    return tot / (double)kNumNets;
}
static constexpr float kClean10W[kNumFeats] = {
    1.420069f, 0.000000f, 0.000000f, -18.596893f, 0.000000f, -7.434484f, -1.491734f, 0.000000f, 0.000000f, -1.338848f, -6.861349f, -5.520828f, -2.811878f, -2.126602f, -4.023493f, 0.000000f, 0.000000f, 0.000000f
};
static inline double eval_clean10_scaled(const float f[kNumFeats], int tot_stock, int rem_days) {
    double s = 0.0;
    for (int i = 0; i < kNumFeats; ++i) {
        if (rem_days <= 1 && (i == 13 || i == 14)) continue;
        s += (double)kClean10W[i] * (double)f[i];
    }
    double scale = std::min(3.2, (double)std::max(1, tot_stock) / 50.0);
    if (rem_days == 1) scale *= 0.5405;  // 1 / (1 + 0.85)
    return s * scale;
}
static inline double eval_value_c3(const float f[kNumFeats], int mode, int tot_stock, int rem_days) {
    if (mode == 1) return eval_linear_c3(f);
    if (mode == 2) return eval_mlp_c3(f);
    if (mode == 3) return 0.5 * (eval_linear_c3(f) + eval_mlp_c3(f));
    if (mode == 4) return eval_clean10_scaled(f, tot_stock, rem_days);
    return 0.0;
}
} // namespace hex_val

static void extract_leaf_features(const Board& B, const DayStateCpp& cur_ds, bool multi_team,
                                  float f[hex_val::kNumFeats]) {
    int next_day = cur_ds.day;
    int total_days = B.total_days;
    int rem_days = std::max(0, total_days - next_day);
    double next_S = (next_day < total_days) ? (double)B.day_steps[next_day]
                                            : (double)B.day_steps[std::max(0, total_days - 1)];
    double tank = std::max(1.0, (double)B.fuel_limit);

    int patrols[64], n_pat = 0;
    int refuels[64], n_ref = 0;
    for (int i = 0; i < B.n_agents; ++i) {
        if (cur_ds.kind[i] == 0) {
            if (n_pat < 64) patrols[n_pat++] = i;
        } else {
            if (n_ref < 64) refuels[n_ref++] = i;
        }
    }
    int P = std::max(1, n_pat);

    double sum_fr = 0.0, min_fr = 1e9, s25 = 0.0, s50 = 0.0, sum_fuel = 0.0;
    for (int k = 0; k < n_pat; ++k) {
        int i = patrols[k];
        double r = (double)cur_ds.fuel[i] / tank;
        sum_fr += r;
        if (r < min_fr) min_fr = r;
        if (r < 0.25) s25 += (0.25 - r);
        if (r < 0.50) s50 += (0.50 - r);
        sum_fuel += (double)cur_ds.fuel[i];
    }
    if (n_pat == 0) min_fr = 0.0;

    double mean_fuel_ratio = sum_fr / (double)P;
    double min_fuel_ratio = min_fr;
    double starv_25 = s25 / (double)P;
    double starv_50 = s50 / (double)P;
    double fuel_runway = std::min(2.0, sum_fuel / std::max(1.0, (double)P * next_S));

    int n_spots = std::max(1, B.n_spots);
    int n_brands = B.n_brands;
    double step_scale = std::max(1.0, next_S * 0.5);
    double vor_sum = 0.0;
    int vor_max_i = 0;
    for (int s = 0; s < B.n_spots; ++s) {
        int sp = B.spot_pos[s];
        int md = INF_I;
        for (int k = 0; k < n_pat; ++k) {
            int d = B.hex_dist(sp, cur_ds.pos[patrols[k]]);
            if (d < md) md = d;
        }
        if (md == INF_I) md = 0;
        vor_sum += (double)md;
        if (md > vor_max_i) vor_max_i = md;
    }
    double voronoi_mean = (vor_sum / (double)n_spots) / step_scale;
    double voronoi_max = (double)vor_max_i / step_scale;

    int on_spot = 0;
    Mask128 start_brands;
    for (int k = 0; k < n_pat; ++k) {
        int sp = B.cell_to_spot[cur_ds.pos[patrols[k]]];
        if (sp >= 0) {
            on_spot++;
            start_brands.set(B.spot_brand[sp]);
        }
    }
    double on_spot_frac = (double)on_spot / (double)P;
    double uniq_brand_start = (double)start_brands.popcount() / (double)P;

    double ref_to_lowf_dist = 0.0;
    if (n_ref > 0 && n_pat > 0) {
        int low_p = patrols[0];
        for (int k = 1; k < n_pat; ++k) {
            int i = patrols[k];
            if (cur_ds.fuel[i] < cur_ds.fuel[low_p] || (cur_ds.fuel[i] == cur_ds.fuel[low_p] && i < low_p)) {
                low_p = i;
            }
        }
        ref_to_lowf_dist = (double)B.hex_dist(cur_ds.pos[refuels[0]], cur_ds.pos[low_p]) / step_scale;
    }

    double jam_frac = 0.0, busy_frac = 0.0, jam_near_spot = 0.0;
    double cur_d2_jam_risk = 0.0, cur_d2_busy_risk = 0.0;
    if (!multi_team) {
        int n_roads = std::max(1, (int)B.road_cells.size());
        int jam_cnt = 0, busy_cnt = 0, near_cnt = 0, j_risk = 0, b_risk = 0;
        int j_th_m1 = std::max(1, B.jam_th - 1);
        int b_th = B.busy_th;
        for (int u : B.road_cells) {
            int8_t tr = cur_ds.traffic[u];
            if (tr == 2) {
                jam_cnt++;
                for (int s = 0; s < B.n_spots; ++s) {
                    if (B.hex_dist(u, B.spot_pos[s]) <= 3) {
                        near_cnt++;
                        break;
                    }
                }
            } else if (tr == 1) {
                busy_cnt++;
            }
            int cs = (u < (int)cur_ds.prev_road_stays.size()) ? cur_ds.prev_road_stays[u] : 0;
            if (cs >= j_th_m1) j_risk++;
            if (cs >= b_th) b_risk++;
        }
        jam_frac = (double)jam_cnt / (double)n_roads;
        busy_frac = (double)busy_cnt / (double)n_roads;
        jam_near_spot = (double)near_cnt / (double)n_roads;
        cur_d2_jam_risk = (double)j_risk / (double)n_roads;
        cur_d2_busy_risk = (double)b_risk / (double)n_roads;
    }

    double rem_days_norm = (double)rem_days / 10.0;
    double tight_c2_ratio = std::min(
        3.0, ((double)n_brands / (double)n_spots) * ((double)n_spots / std::max(1.0, (double)P * next_S / 8.0)));
    double is_multi = multi_team ? 1.0 : 0.0;

    f[0] = (float)mean_fuel_ratio;
    f[1] = (float)min_fuel_ratio;
    f[2] = (float)starv_25;
    f[3] = (float)starv_50;
    f[4] = (float)fuel_runway;
    f[5] = (float)voronoi_mean;
    f[6] = (float)voronoi_max;
    f[7] = (float)on_spot_frac;
    f[8] = (float)uniq_brand_start;
    f[9] = (float)ref_to_lowf_dist;
    f[10] = (float)jam_frac;
    f[11] = (float)busy_frac;
    f[12] = (float)jam_near_spot;
    f[13] = (float)cur_d2_jam_risk;
    f[14] = (float)cur_d2_busy_risk;
    f[15] = (float)rem_days_norm;
    f[16] = (float)tight_c2_ratio;
    f[17] = (float)is_multi;
}

// Fast discounted multi-day rollout evaluator in C++:
// - C1 and C2 are summed UNDISCOUNTED (never trade future brand coverage for today's servings!)
// - C3 uses Bellman discount + optional E050 Stockfish-NNUE learned leaf/root value head.
static RolloutScore rollout_future(
    const Board& B, const DayStateCpp& ds0, const SimDayResult& sim0,
    int rollout_days, int rollout_iters, int rollout_beam, uint64_t seed, bool pass_through,
    std::chrono::steady_clock::time_point deadline, bool multi_team = false,
    const std::vector<int8_t>* d1_traffic_prior = nullptr,
    int val_mode = 0, double val_alpha = 0.0, double val_root = 0.0) {

    RolloutScore sc_out{sim0.new_brands, sim0.today_brands, (double)sim0.servings, sim0.servings};
    DayStateCpp cur_ds;
    cur_ds.day = ds0.day + 1;
    cur_ds.kind = ds0.kind;
    cur_ds.pos = sim0.end_pos;
    cur_ds.fuel = sim0.end_fuel;
    // In multi-team live matches (players >> 1), our single team contributes ~1/players of traffic;
    // tomorrow's traffic is exogenous (persisting today's observed traffic, or a shared exogenous Day-0 prior on Day 0).
    cur_ds.traffic = (multi_team && d1_traffic_prior != nullptr)
                         ? *d1_traffic_prior
                         : (multi_team ? ds0.traffic : sim0.next_traffic);
    if (multi_team && B.exo_teams > 0 && (int)B.exo_load.size() == B.N) {
        // Exact rule for tomorrow: (rivals' stays + this candidate's stays today + ours yesterday) / teams.
        cur_ds.traffic.assign(B.N, 0);
        for (int u : B.road_cells) {
            long load = (long)B.exo_load[u] + sim0.cur_road_stays[u] + (ds0.day == 0 ? 0 : ds0.prev_road_stays[u]);
            if (load >= (long)B.jam_th * B.exo_teams) cur_ds.traffic[u] = 2;
            else if (load >= (long)B.busy_th * B.exo_teams) cur_ds.traffic[u] = 1;
        }
    }
    cur_ds.prev_road_stays = sim0.cur_road_stays;
    cur_ds.seen_brands = ds0.seen_brands | sim0.brands_mask;

    // E050 mode 4 (Clean10 * capped tot_stock) is SOLO-gated: in multi-team matches traffic features
    // are zeroed out and root fuel/Voronoi double-counts the 2-day rollout.
    int eff_val_mode = (val_mode == 4 && multi_team) ? 0 : val_mode;

    int tot_stock = 0;
    if (eff_val_mode > 0) {
        for (int st : B.spot_stock) tot_stock += st;
    }

    // Optional TD(lambda) root value anchor on the exact zero-noise post-Day-d state
    if (eff_val_mode > 0 && val_root != 0.0 && cur_ds.day < B.total_days) {
        float rf[hex_val::kNumFeats];
        extract_leaf_features(B, cur_ds, multi_team, rf);
        sc_out.disc_c3 += val_root * hex_val::eval_value_c3(rf, eff_val_mode, tot_stock, B.total_days - cur_ds.day);
    }

    static constexpr double kStepWeights[4] = {0.72, 0.32, 0.12, 0.05};
    int steps_done = 0;
    for (int step = 0; step < rollout_days && cur_ds.day < B.total_days; ++step) {
        if (std::chrono::steady_clock::now() >= deadline) break;
        double discount = kStepWeights[std::min(step, 3)];
        int cur_S = B.day_steps[cur_ds.day];
        CandidateResult best_r;
        auto try_mode = [&](PlanMode pm, double kap, double lsc, bool use_pack) {
            if (std::chrono::steady_clock::now() >= deadline) return;
            SearchConfig sc;
            sc.mode = pm;
            sc.kappa = kap;
            sc.lam_scale = lsc;
            sc.seed = seed;
            sc.iterations = rollout_iters;
            sc.beam_width = rollout_beam;
            sc.pass_through = pass_through;
            sc.hard_brand = true;
            sc.use_pool_pack = use_pack;
            sc.ref_expansions = 800;
            sc.multi_team = multi_team;
            auto r = run_single_plan(B, cur_ds, sc, deadline);
            if (!r.valid) return;
            auto rk = std::make_tuple(r.sim.new_brands, r.sim.today_brands, r.sim.servings);
            auto bk = best_r.valid ? std::make_tuple(best_r.sim.new_brands, best_r.sim.today_brands, best_r.sim.servings)
                                   : std::make_tuple(-1, -1, -1);
            if (rk > bk) best_r = std::move(r);
        };
        try_mode(PlanMode::MEET, 0.0, 1.0, false);
        if (cur_S <= (int)(1.18 * B.fuel_limit)) try_mode(PlanMode::MEET, 0.0, 0.2, false);
        try_mode(PlanMode::DEPOT, 0.0, 1.0, false);
        if (!multi_team && B.busy_th <= 3) try_mode(PlanMode::MEET, (B.busy_th <= 2 ? 1.5 : 0.8), 0.6, false);
        if (best_r.valid && best_r.sim.today_brands < B.n_brands) {
            try_mode(PlanMode::MEET, 0.0, 0.0, true);
        }
        if (!best_r.valid) try_mode(PlanMode::PLAIN, 0.0, 1.0, false);
        if (!best_r.valid) break;

        sc_out.c1 += best_r.sim.new_brands;
        sc_out.c2 += best_r.sim.today_brands;
        sc_out.disc_c3 += discount * (double)best_r.sim.servings;
        sc_out.raw_c3 += best_r.sim.servings;
        cur_ds.day++;
        cur_ds.pos = best_r.sim.end_pos;
        cur_ds.fuel = best_r.sim.end_fuel;
        cur_ds.traffic = multi_team ? cur_ds.traffic : best_r.sim.next_traffic;
        cur_ds.prev_road_stays = best_r.sim.cur_road_stays;
        cur_ds.seen_brands |= best_r.sim.brands_mask;
        steps_done++;
    }
    // Optional E050 Stockfish-NNUE learned leaf value head (strictly when unsimulated days remain!)
    if (eff_val_mode > 0 && val_alpha != 0.0 && cur_ds.day < B.total_days) {
        float lf[hex_val::kNumFeats];
        extract_leaf_features(B, cur_ds, multi_team, lf);
        double leaf_disc = kStepWeights[std::min(steps_done, 3)];
        sc_out.disc_c3 += val_alpha * leaf_disc * hex_val::eval_value_c3(lf, eff_val_mode, tot_stock, B.total_days - cur_ds.day);
    }
    return sc_out;
}

struct SolverParams {
    int arch_k = 0;             // v5.3-A: archive plans per Phase-1 job (0 = off, identical to v5.2)
    int arch_cap = 0;           // v5.3-A: max archive plans added to the rollout pool per day
    int arch_slack = 0;         // v5.3-A: servings slack vs the job's best plan
    int iterations = 1000;
    int beam_width = 250;
    int rollout_iters = 120;
    int rollout_beam = 60;
    int rollout_days = 2;
    int threads = 8;
    double time_limit = 8.0;
    uint64_t seed = 0;
    bool pass_through = true;
    bool use_pool_pack = true;
    double anneal = 1.5;
    bool multi_team = false;
    int val_mode = 0;
    double val_alpha = 0.0;
    double val_root = 0.0;
    bool last_day_turbo = false;
};

static uint64_t hash_actions(const std::vector<std::vector<int>>& acts) {
    uint64_t h = 1469598103934665603ULL;
    for (const auto& v : acts) {
        h ^= 0xff51afd7ed558ccdULL;
        for (int a : v) {
            h ^= (uint64_t)(a + 1000003);
            h *= 1099511628211ULL;
        }
    }
    return h;
}

static CandidateResult solve_day_mt(const Board& B, const DayStateCpp& ds, const SolverParams& P) {
    auto t0 = std::chrono::steady_clock::now();
    auto hard_dl = t0 + std::chrono::duration_cast<std::chrono::steady_clock::duration>(
        std::chrono::duration<double>(P.time_limit));
    bool last_day = (ds.day + 1 >= B.total_days);
    double gen_frac = last_day ? 0.92 : 0.62;
    auto gen_dl = t0 + std::chrono::duration_cast<std::chrono::steady_clock::duration>(
        std::chrono::duration<double>(P.time_limit * gen_frac));

    int S = B.day_steps[ds.day];
    int n_threads = std::max(1, std::min(P.threads, 16));

    // Build diverse portfolio of starts
    std::vector<SearchConfig> jobs;
    std::vector<int> iso_top1, iso_top2, kcenter_anchors;
    auto add_job = [&](PlanMode pm, double kap, double lsc, uint64_t off, double ann,
                       double kload = 0.0, const std::vector<int>* etgt = nullptr,
                       bool stop_br = false, int smode = 0) {
        SearchConfig c;
        c.mode = pm; c.kappa = kap; c.kappa_load = kload; c.lam_scale = lsc; c.seed = P.seed + off;
        c.iterations = stop_br ? std::max(600, P.iterations / 2) : P.iterations;
        c.beam_width = stop_br ? std::min(P.beam_width, 200) : P.beam_width;
        c.anneal = ann; c.pass_through = P.pass_through;
        c.hard_brand = true; c.use_pool_pack = !stop_br && P.use_pool_pack;
        c.end_targets = etgt;
        c.stop_after_brands = stop_br;
        c.spread_mode = smode;
        c.multi_team = P.multi_team;
        jobs.push_back(c);
    };

    // Core portfolio: diverse Meet (step-first lam=0.0 -> fuel-conservative lam=1.8, kappas, seeds) + Depot + Mobile + Plain
    add_job(PlanMode::MEET,   0.0,  0.0,  0, 0.0);       // pure step-minimizing meet (max speed on short days!)
    add_job(PlanMode::MEET,   0.0,  0.0,  3, P.anneal);  // pure step-minimizing meet + SA
    add_job(PlanMode::MEET,   0.0,  0.10, 11, P.anneal); // ultra-fast slight fuel tie-break
    add_job(PlanMode::MEET,   0.30, 0.0,  23, P.anneal); // mild road-spread step-first
    add_job(PlanMode::MEET,   0.0,  0.25, 2, P.anneal);  // aggressive step-first meet
    add_job(PlanMode::MEET,   0.25, 0.55, 31, P.anneal); // balanced spread
    add_job(PlanMode::MEET,   0.0,  0.6,  4, 0.0);
    add_job(PlanMode::MEET,   0.0,  1.0,  0, 0.0);
    add_job(PlanMode::MEET,   0.0,  1.0,  1, P.anneal);
    add_job(PlanMode::MEET,   0.0,  1.8,  5, 0.0);       // fuel-conservative meet
    add_job(PlanMode::MEET,   0.5,  1.0,  0, 0.0);
    add_job(PlanMode::MEET,   0.5,  0.25, 6, P.anneal);
    add_job(PlanMode::MEET,   0.75, 0.20, 39, P.anneal);
    add_job(PlanMode::DEPOT,  0.0,  1.0,  0, 0.0);
    add_job(PlanMode::DEPOT,  0.0,  0.3,  2, P.anneal);
    add_job(PlanMode::DEPOT,  0.5,  1.0,  0, 0.0);
    add_job(PlanMode::DEPOT,  0.0,  1.0,  1, P.anneal);
    add_job(PlanMode::PLAIN,  0.0,  1.0,  0, 0.0);
    if (S > 1.10 * B.fuel_limit) {
        add_job(PlanMode::MOBILE, 0.0, 1.0, 0, 0.0);
        add_job(PlanMode::MOBILE, 0.5, 1.0, 1, P.anneal);
    }
    if (P.multi_team) {
        // Multi-team live match: our single team cannot prevent exogenous road jams; invest thread slots
        // in extra diverse high-yield (lam_scale, seed, SA) starts instead of heavy self-traffic avoidance!
        add_job(PlanMode::MEET,  0.0, 0.0,  61, P.anneal);
        add_job(PlanMode::MEET,  0.0, 0.15, 62, 0.0);
        add_job(PlanMode::MEET,  0.0, 0.40, 63, P.anneal);
        add_job(PlanMode::MEET,  0.0, 0.80, 64, P.anneal);
        add_job(PlanMode::MEET,  0.0, 1.25, 65, 0.0);
        add_job(PlanMode::DEPOT, 0.0, 0.60, 66, P.anneal);
    } else if (B.busy_th <= 2) {
        add_job(PlanMode::MEET,  1.2, 1.0, 0, 0.0);
        add_job(PlanMode::MEET,  2.0, 1.0, 1, 0.0);
        add_job(PlanMode::MEET,  3.0, 0.5, 2, P.anneal);
        add_job(PlanMode::MEET,  1.5, 0.25, 3, 0.0);
        add_job(PlanMode::DEPOT, 1.5, 1.0, 0, 0.0);
        add_job(PlanMode::PLAIN, 1.2, 1.0, 0, 0.0);
    } else if (B.busy_th <= 3) {
        add_job(PlanMode::MEET,  1.0, 1.0, 3, 0.0);
        add_job(PlanMode::MEET,  1.0, 0.25, 4, P.anneal);
    } else if (B.busy_th <= 4) {
        add_job(PlanMode::MEET,  0.9, 0.4, 3, P.anneal);
        add_job(PlanMode::MEET,  1.2, 1.0, 4, 0.0);
    }

    // Load-aware road avoidance starts (only when our own stays drive traffic, i.e. !multi_team)
    int next_S = (!last_day) ? B.day_steps[ds.day + 1] : 9999;
    int next2_S = (ds.day + 2 < B.total_days) ? B.day_steps[ds.day + 2] : 9999;
    int eff_next_S = next_S;
    bool tight_c2_next = false;
    bool tight_c2_regime = false;
    if (P.multi_team) {
        int n_roads = 0, n_cong = 0, n_jam = 0;
        for (int c = 0; c < B.N; ++c) {
            if (B.cells[c] == 1) {
                n_roads++;
                if (ds.traffic[c] == 1) n_cong++;
                else if (ds.traffic[c] >= 2) n_jam++;
            }
        }
        double road_slow = 1.0 + (0.15 * n_cong + 0.35 * n_jam) / std::max(1, n_roads);
        eff_next_S = (!last_day) ? (int)((double)next_S / road_slow) : 9999;
        tight_c2_next = (!last_day && B.n_spots >= 6) &&
            ((B.n_brands * 4 >= B.n_spots * 3 && eff_next_S <= 105) || (eff_next_S <= 75));
        tight_c2_regime = tight_c2_next ||
            (!last_day && B.n_spots >= 6 && B.n_brands * 4 >= B.n_spots * 3 && next2_S <= 95);
    } else {
        tight_c2_regime = (!last_day && B.n_spots >= 6) &&
            ((B.n_brands * 4 >= B.n_spots * 3 && (next_S <= 105 || next2_S <= 95)) || (next_S <= 72));
    }
    if (!P.multi_team && !last_day && ds.day > 0 && (B.busy_th <= 5 || next_S <= 85)) {
        add_job(PlanMode::MEET, 0.0, 0.5,  41, 0.0,      1.6, nullptr);
        add_job(PlanMode::MEET, 0.0, 0.25, 42, P.anneal, 2.6, nullptr);
        if (next_S <= 85 || B.busy_th <= 4) {
            add_job(PlanMode::MEET, 0.0, 1.0, 43, 0.0, 2.2, nullptr);
        }
    }

    // Automatic isolated-spot end-of-day positioning before tight next days (pure map geometry; judged by 3-day rollout!)
    if (!last_day && B.n_spots >= 6 &&
        ((next_S <= 95 && B.n_brands * 4 >= B.n_spots * 3) || next_S <= (int)(0.78 * S) || tight_c2_regime)) {
        std::vector<int> bfreq(B.n_brands, 0);
        for (int sp = 0; sp < B.n_spots; ++sp) bfreq[B.spot_brand[sp]]++;
        std::vector<std::pair<double, int>> iso;
        iso.reserve(B.n_spots);
        for (int sp = 0; sp < B.n_spots; ++sp) {
            if (B.n_brands * 4 >= B.n_spots * 3 && bfreq[B.spot_brand[sp]] > 1) continue;
            std::vector<int> ds_other;
            ds_other.reserve(B.n_spots);
            double sum_d = 0.0;
            for (int o = 0; o < B.n_spots; ++o) {
                if (o == sp) continue;
                int hd = B.hex_dist(B.spot_pos[sp], B.spot_pos[o]);
                ds_other.push_back(hd);
                sum_d += hd;
            }
            std::sort(ds_other.begin(), ds_other.end());
            int k3 = std::min((int)ds_other.size(), 3);
            double near3 = 0.0;
            for (int q = 0; q < k3; ++q) near3 += ds_other[q];
            double sc = (sum_d / std::max(1, (int)ds_other.size())) + 1.5 * (near3 / std::max(1, k3));
            iso.push_back({sc, B.spot_pos[sp]});
        }
        std::sort(iso.begin(), iso.end(), std::greater<std::pair<double, int>>());
        if (!iso.empty()) {
            iso_top1 = {iso[0].second};
            add_job(PlanMode::MEET, (B.busy_th <= 2 ? 1.2 : 0.25), 0.35, 51, P.anneal,
                    (ds.day > 0 ? 1.5 : 0.0), &iso_top1);
            if (iso.size() >= 2) {
                iso_top2 = {iso[0].second, iso[1].second};
                add_job(PlanMode::MEET, (B.busy_th <= 2 ? 1.2 : 0.25), 0.5, 52, 0.0,
                        (ds.day > 0 ? 1.8 : 0.0), &iso_top2);
            }
        }
        // General C2-Preservation Spread Mode: compute P K-center anchors across all spots.
        // Always add 1 high-C3 + Voronoi-endpoint start before shorter days (helps Tier A/B & C alike!);
        // additionally add clean brand-only Voronoi/K-center starts on tight-C2 regimes.
        int n_pat = 0;
        for (int i = 0; i < B.n_agents; ++i) if (ds.kind[i] == 0) n_pat++;
        int k_anc = std::max(1, std::min(n_pat, B.n_spots));
        kcenter_anchors.clear();
        if (!iso.empty()) kcenter_anchors.push_back(iso[0].second);
        else kcenter_anchors.push_back(B.spot_pos[0]);
        while ((int)kcenter_anchors.size() < k_anc) {
            int best_cell = -1, best_d = -1;
            for (int sp = 0; sp < B.n_spots; ++sp) {
                int sc = B.spot_pos[sp];
                int md = INF_I;
                for (int ac : kcenter_anchors) md = std::min(md, B.hex_dist(sc, ac));
                if (md > best_d) { best_d = md; best_cell = sc; }
            }
            if (best_cell < 0 || best_d <= 0) break;
            kcenter_anchors.push_back(best_cell);
        }
        double sk1 = (!P.multi_team && B.busy_th <= 2) ? 1.8 : 0.3;
        double sk2 = (!P.multi_team && B.busy_th <= 2) ? 2.6 : 0.5;
        double skl = (!P.multi_team && ds.day > 0) ? 2.2 : 0.0;
        add_job(PlanMode::MEET, sk1, 0.5, 74, P.anneal, skl, &kcenter_anchors, false, 3);
        if (tight_c2_regime) {
            add_job(PlanMode::MEET,  sk2, 0.35, 76, P.anneal, skl, &kcenter_anchors, false, 4);
            if (P.multi_team) {
                // In multi-team matches, stopping early does not reduce exogenous road traffic;
                // prioritize high-C3 Voronoi dispersion (spread_mode=3/4/5) and keep at most 1
                // stop_after_brands safety valve only before ultra-short days (eff_next_S <= 62).
                add_job(PlanMode::MEET,  sk1, 0.25, 77, P.anneal, skl, &kcenter_anchors, false, 5);
                add_job(PlanMode::MEET,  0.0, 0.65, 78, P.anneal, 0.0, &kcenter_anchors, false, 4);
                add_job(PlanMode::DEPOT, 0.0, 0.70, 79, 0.0,      0.0, &kcenter_anchors, false, 5);
                if (tight_c2_next && eff_next_S <= 62) {
                    add_job(PlanMode::MEET, 0.0, 0.50, 71, 0.0, 0.0, &kcenter_anchors, true, 1);
                }
            } else {
                // Solo/self-traffic: keep exact E045-sealed v5.0 portfolio (0 regression on holdout/final).
                add_job(PlanMode::MEET,  sk1, 0.8, 71, 0.0,      skl, &kcenter_anchors, true, 1);
                add_job(PlanMode::MEET,  sk2, 0.4, 72, P.anneal, skl, &kcenter_anchors, true, 1);
                add_job(PlanMode::MEET,  sk1, 0.6, 73, P.anneal, skl, &kcenter_anchors, true, 2);
                add_job(PlanMode::DEPOT, sk1, 0.8, 75, 0.0,      skl, &kcenter_anchors, true, 1);
            }
        }
    }

    // E057: Strictly-superset Final-Day Turbo Search (last_day == true ONLY!).
    // Zero winner's curse is possible on the final day: extra deep starts run AFTER all base jobs
    // with a tight 0.60 * time_limit safety cap, guaranteeing cap=0 and monotonic >= base (C1, C2, C3).
    size_t base_job_cnt = jobs.size();
    auto turbo_dl = std::min(gen_dl, t0 + std::chrono::duration_cast<std::chrono::steady_clock::duration>(
        std::chrono::duration<double>(P.time_limit * 0.60)));
    if (last_day && P.last_day_turbo) {
        auto add_turbo = [&](PlanMode pm, double lsc, uint64_t off, double ann) {
            SearchConfig c;
            c.mode = pm; c.kappa = 0.0; c.kappa_load = 0.0; c.lam_scale = lsc; c.seed = P.seed + off;
            c.iterations = P.iterations * 2;
            c.beam_width = std::max(P.beam_width, 550);
            c.anneal = ann; c.pass_through = P.pass_through;
            c.hard_brand = true; c.use_pool_pack = P.use_pool_pack;
            c.multi_team = P.multi_team;
            jobs.push_back(c);
        };
        add_turbo(PlanMode::MEET,  0.00, 91, P.anneal);
        add_turbo(PlanMode::MEET,  0.15, 92, P.anneal);
        add_turbo(PlanMode::MEET,  0.35, 93, P.anneal);
        add_turbo(PlanMode::MEET,  0.70, 94, P.anneal);
        add_turbo(PlanMode::MEET,  1.15, 95, 0.0);
        add_turbo(PlanMode::DEPOT, 0.40, 96, P.anneal);
        add_turbo(PlanMode::DEPOT, 1.00, 97, P.anneal);
        add_turbo((S > 1.10 * B.fuel_limit) ? PlanMode::MOBILE : PlanMode::MEET, 0.50, 98, P.anneal);
    }

    // Run Phase 1 in parallel across worker threads
    std::vector<CandidateResult> results(jobs.size());
    std::vector<std::vector<CandidateResult>> arch_res(jobs.size());   // v5.3-A
    if (P.arch_k > 0 && !last_day) {
        for (size_t j = 0; j < jobs.size(); ++j) {
            if (jobs[j].stop_after_brands) continue;
            jobs[j].arch_k = P.arch_k;
            jobs[j].arch_slack = P.arch_slack;
            jobs[j].arch_out = &arch_res[j];
        }
    }
    {
        std::atomic<size_t> next_job{0};
        int nw = std::min((int)jobs.size(), n_threads);
        std::vector<std::thread> workers;
        workers.reserve(nw);
        for (int w = 0; w < nw; ++w) {
            workers.emplace_back([&]() {
                while (true) {
                    size_t idx = next_job.fetch_add(1);
                    if (idx >= jobs.size()) break;
                    auto dl_use = (idx >= base_job_cnt) ? turbo_dl : gen_dl;
                    if (std::chrono::steady_clock::now() >= dl_use) break;
                    results[idx] = run_single_plan(B, ds, jobs[idx], dl_use);
                    results[idx].start_id = (int)idx;
                    results[idx].is_spread = P.multi_team ? (jobs[idx].spread_mode > 0) : jobs[idx].stop_after_brands;
                    results[idx].is_stop_brand = jobs[idx].stop_after_brands;
                }
            });
        }
        for (auto& th : workers) th.join();
    }

    // Check max C2 achieved; if missing brands and time remains, run brand-completion blitz!
    int best_c1 = -1, best_c2 = -1;
    for (const auto& r : results) {
        if (r.valid) {
            if (r.sim.new_brands > best_c1 || (r.sim.new_brands == best_c1 && r.sim.today_brands > best_c2)) {
                best_c1 = r.sim.new_brands;
                best_c2 = r.sim.today_brands;
            }
        }
    }
    if (best_c2 < B.n_brands && std::chrono::steady_clock::now() < gen_dl) {
        std::vector<SearchConfig> blitz;
        for (int b = 0; b < n_threads; ++b) {
            SearchConfig c;
            c.mode = (b % 4 == 3) ? PlanMode::DEPOT : PlanMode::MEET;
            c.kappa = (b % 4 == 1 && B.busy_th <= 2) ? 1.5 : ((b % 4 == 2) ? 0.5 : 0.0);
            c.lam_scale = (b % 3 == 0) ? 0.0 : ((b % 3 == 1) ? 0.35 : 1.0);
            c.seed = P.seed + 100 + b;
            c.iterations = P.iterations * 2;
            c.beam_width = std::max(P.beam_width, 500);
            c.anneal = (b % 2 == 1) ? P.anneal : 0.0;
            c.pass_through = P.pass_through;
            c.hard_brand = true;
            c.use_pool_pack = true;
            c.multi_team = P.multi_team;
            blitz.push_back(c);
        }
        std::vector<CandidateResult> bres(blitz.size());
        std::atomic<bool> hit_all{false};
        std::vector<std::thread> workers;
        for (size_t i = 0; i < blitz.size(); ++i) {
            workers.emplace_back([&, i]() {
                if (hit_all.load(std::memory_order_relaxed)) return;
                bres[i] = run_single_plan(B, ds, blitz[i], gen_dl);
                bres[i].start_id = 100 + (int)i;
                if (bres[i].valid && bres[i].sim.today_brands >= B.n_brands)
                    hit_all.store(true, std::memory_order_relaxed);
            });
        }
        for (auto& th : workers) th.join();
        for (auto& br : bres) if (br.valid) results.push_back(std::move(br));
    }

    // Collect & deduplicate valid candidates
    std::vector<CandidateResult> uniq;
    std::unordered_map<uint64_t, bool> seen_h;
    best_c1 = -1; best_c2 = -1;
    for (auto& r : results) {
        if (!r.valid) continue;
        uint64_t h = hash_actions(r.actions);
        if (seen_h.count(h)) continue;
        seen_h[h] = true;
        if (r.sim.new_brands > best_c1 || (r.sim.new_brands == best_c1 && r.sim.today_brands > best_c2)) {
            best_c1 = r.sim.new_brands;
            best_c2 = r.sim.today_brands;
        }
        uniq.push_back(std::move(r));
    }
    // v5.3-A: add archive plans whose patrol end positions are not yet in the pool (best first, capped),
    // so the multi-day rollout can choose where the day ends, not only which plan scores best today.
    if (P.arch_k > 0 && P.arch_cap > 0 && !uniq.empty()) {
        auto end_sig = [&](const CandidateResult& c) -> uint64_t {
            uint64_t h = 1469598103934665603ULL;
            for (int i = 0; i < B.n_agents; ++i) {
                if (ds.kind[i] != 0) continue;
                h ^= (uint64_t)(c.sim.end_pos[i] + 7); h *= 1099511628211ULL;
            }
            return h;
        };
        std::unordered_map<uint64_t, bool> have_sig;
        for (const auto& u : uniq) have_sig[end_sig(u)] = true;
        std::vector<CandidateResult> pool_a;
        for (auto& v : arch_res) for (auto& c : v) if (c.valid) pool_a.push_back(std::move(c));
        std::sort(pool_a.begin(), pool_a.end(), [](const CandidateResult& a, const CandidateResult& b) {
            return std::make_tuple(a.sim.new_brands, a.sim.today_brands, a.sim.servings)
                 > std::make_tuple(b.sim.new_brands, b.sim.today_brands, b.sim.servings);
        });
        int added = 0;
        for (auto& c : pool_a) {
            if (added >= P.arch_cap) break;
            if (c.sim.new_brands != best_c1 || c.sim.today_brands != best_c2) continue;
            uint64_t sg = end_sig(c);
            if (have_sig.count(sg)) continue;
            uint64_t h = hash_actions(c.actions);
            if (seen_h.count(h)) continue;
            seen_h[h] = true; have_sig[sg] = true;
            uniq.push_back(std::move(c));
            ++added;
        }
    }
    if (uniq.empty()) {
        // Guaranteed wait fallback
        CandidateResult fb;
        fb.actions.assign(B.n_agents, std::vector<int>{-S});
        fb.sim = simulate_day(B, ds, fb.actions);
        fb.valid = fb.sim.valid;
        return fb;
    }

    // Fast C++ Cell-Level Waypoint Detour Polish on top distinct candidates (~2-5ms total!)
    // On non-final days, keep BOTH original and polished candidate so 3-day rollout judges any fuel/traffic trade-off!
    if (std::chrono::steady_clock::now() < hard_dl && B.n_spots <= 96) {
        SpotDetourTable dtbl;
        dtbl.build(B, ds.traffic);
        std::vector<int> pol_ids;
        for (int i = 0; i < (int)uniq.size(); ++i) {
            if (!uniq[i].is_stop_brand && uniq[i].sim.new_brands == best_c1 && uniq[i].sim.today_brands >= best_c2 - 1)
                pol_ids.push_back(i);
        }
        std::sort(pol_ids.begin(), pol_ids.end(), [&](int a, int b) {
            return std::make_tuple(uniq[a].sim.new_brands, uniq[a].sim.today_brands, uniq[a].sim.servings)
                 > std::make_tuple(uniq[b].sim.new_brands, uniq[b].sim.today_brands, uniq[b].sim.servings);
        });
        int max_pol = (last_day && P.last_day_turbo) ? 18 : 10;
        int pol_passes = (last_day && P.last_day_turbo) ? 8 : 5;
        if ((int)pol_ids.size() > max_pol) pol_ids.resize(max_pol);
        std::vector<CandidateResult> extras(pol_ids.size());
        {
            std::atomic<size_t> next_p{0};
            int nw = std::min((int)pol_ids.size(), n_threads);
            std::vector<std::thread> workers;
            for (int w = 0; w < nw; ++w) {
                workers.emplace_back([&]() {
                    while (true) {
                        size_t pi = next_p.fetch_add(1);
                        if (pi >= pol_ids.size()) break;
                        if (std::chrono::steady_clock::now() >= hard_dl) break;
                        CandidateResult copy = uniq[pol_ids[pi]];
                        if (detour_polish(B, ds, dtbl, copy, pol_passes)) {
                            extras[pi] = std::move(copy);
                        }
                    }
                });
            }
            for (auto& th : workers) th.join();
        }
        for (auto& ex : extras) {
            if (!ex.valid) continue;
            uint64_t h = hash_actions(ex.actions);
            if (seen_h.count(h)) continue;
            seen_h[h] = true;
            if (ex.sim.new_brands > best_c1 || (ex.sim.new_brands == best_c1 && ex.sim.today_brands > best_c2)) {
                best_c1 = ex.sim.new_brands;
                best_c2 = ex.sim.today_brands;
            }
            uniq.push_back(std::move(ex));
        }
    }

    // Zero-Loss Intra-Day Multi-Agent Road Decongestion Polish on top candidates (!multi_team && !last_day)
    // Keeps BOTH original and decongested twin in `uniq` so 3-day rollout judges any fuel/endpoint trade-off!
    if (!P.multi_team && !last_day && std::chrono::steady_clock::now() < hard_dl) {
        std::vector<int> dec_ids;
        for (int i = 0; i < (int)uniq.size(); ++i) {
            if (uniq[i].sim.new_brands == best_c1 && uniq[i].sim.today_brands >= best_c2 - 1 &&
                (uniq[i].sim.jammed_next > 0 || uniq[i].sim.congested_next > 2)) {
                dec_ids.push_back(i);
            }
        }
        std::sort(dec_ids.begin(), dec_ids.end(), [&](int a, int b) {
            return std::make_tuple(uniq[a].sim.new_brands, uniq[a].sim.today_brands, uniq[a].sim.servings, -uniq[a].sim.jammed_next)
                 > std::make_tuple(uniq[b].sim.new_brands, uniq[b].sim.today_brands, uniq[b].sim.servings, -uniq[b].sim.jammed_next);
        });
        if ((int)dec_ids.size() > 8) {
            std::vector<int> kept(dec_ids.begin(), dec_ids.begin() + 8);
            int sp_added = 0;
            for (size_t i = 8; i < dec_ids.size() && sp_added < 2; ++i) {
                if (uniq[dec_ids[i]].is_spread) { kept.push_back(dec_ids[i]); sp_added++; }
            }
            dec_ids = std::move(kept);
        }
        std::vector<CandidateResult> dec_extras(dec_ids.size());
        {
            std::atomic<size_t> next_d{0};
            int nw = std::min((int)dec_ids.size(), n_threads);
            std::vector<std::thread> workers;
            for (int w = 0; w < nw; ++w) {
                workers.emplace_back([&]() {
                    while (true) {
                        size_t di = next_d.fetch_add(1);
                        if (di >= dec_ids.size()) break;
                        if (std::chrono::steady_clock::now() >= hard_dl) break;
                        CandidateResult copy = uniq[dec_ids[di]];
                        if (decongest_candidate(B, ds, copy, 3)) {
                            copy.is_decongested = true;
                            dec_extras[di] = std::move(copy);
                        }
                    }
                });
            }
            for (auto& th : workers) th.join();
        }
        for (auto& ex : dec_extras) {
            if (!ex.valid) continue;
            uint64_t h = hash_actions(ex.actions);
            if (seen_h.count(h)) continue;
            seen_h[h] = true;
            if (ex.sim.new_brands > best_c1 || (ex.sim.new_brands == best_c1 && ex.sim.today_brands > best_c2)) {
                best_c1 = ex.sim.new_brands;
                best_c2 = ex.sim.today_brands;
            }
            uniq.push_back(std::move(ex));
        }
    }

    if (last_day || P.rollout_days <= 0) {
        auto best_it = std::max_element(uniq.begin(), uniq.end(), [](const CandidateResult& a, const CandidateResult& b) {
            return std::make_tuple(a.sim.new_brands, a.sim.today_brands, a.sim.servings)
                 < std::make_tuple(b.sim.new_brands, b.sim.today_brands, b.sim.servings);
        });
        return std::move(*best_it);
    }

    // Filter candidates for rollout: keep all matching best today (C1, C2),
    // and on harsh-traffic maps (busy_th <= 2) also keep -1 C2 if strictly lower jam risk.
    int min_jam_at_best = INF_I;
    for (const auto& c : uniq) {
        if (c.sim.new_brands == best_c1 && c.sim.today_brands == best_c2)
            min_jam_at_best = std::min(min_jam_at_best, c.sim.jammed_next);
    }
    std::vector<int> eval_ids;
    for (int i = 0; i < (int)uniq.size(); ++i) {
        const auto& s = uniq[i].sim;
        if (s.new_brands == best_c1 && s.today_brands == best_c2) {
            eval_ids.push_back(i);
        } else if (!P.multi_team && B.busy_th <= 2 && s.new_brands >= best_c1 && s.today_brands >= best_c2 - 1 &&
                   s.jammed_next < min_jam_at_best) {
            eval_ids.push_back(i);
        }
    }
    if (eval_ids.empty()) eval_ids.push_back(0);

    // Exogenous Day-0 -> Day-1 shared traffic prior for multi-team matches:
    // on Day 0 all teams start on identical cells, so average road stays of our top Day-0 C3 plans
    // give a realistic fixed exogenous congestion map for Day 1 (identical across all candidates).
    std::vector<int8_t> shared_d1_traffic;
    const std::vector<int8_t>* d1_prior_ptr = nullptr;
    if (P.multi_team && ds.day == 0 && !uniq.empty()) {
        std::vector<int> top_c3;
        for (int i = 0; i < (int)uniq.size(); ++i) {
            if (!uniq[i].is_stop_brand && uniq[i].sim.new_brands == best_c1 && uniq[i].sim.today_brands == best_c2)
                top_c3.push_back(i);
        }
        std::sort(top_c3.begin(), top_c3.end(), [&](int a, int b) {
            return uniq[a].sim.servings > uniq[b].sim.servings;
        });
        int m = std::min((int)top_c3.size(), 6);
        if (m > 0) {
            shared_d1_traffic.assign(B.N, 0);
            for (int c = 0; c < B.N; ++c) {
                if (B.cells[c] != 1) continue;
                int sum_st = 0;
                for (int k = 0; k < m; ++k) sum_st += uniq[top_c3[k]].sim.cur_road_stays[c];
                double est = 0.75 * ((double)sum_st / (double)m);
                if (est >= (double)B.jam_th) shared_d1_traffic[c] = 2;
                else if (est >= (double)B.busy_th) shared_d1_traffic[c] = 1;
            }
            d1_prior_ptr = &shared_d1_traffic;
        }
    }

    // Phase 2a: Parallel 1-day strong discounted rollout for all surviving candidates
    std::vector<RolloutScore> r1_scores(eval_ids.size());
    {
        std::atomic<size_t> next_e{0};
        int nw = std::min((int)eval_ids.size(), n_threads);
        std::vector<std::thread> workers;
        for (int w = 0; w < nw; ++w) {
            workers.emplace_back([&]() {
                while (true) {
                    size_t ei = next_e.fetch_add(1);
                    if (ei >= eval_ids.size()) break;
                    const auto& cand = uniq[eval_ids[ei]];
                    r1_scores[ei] = rollout_future(B, ds, cand.sim, 1, P.rollout_iters, P.rollout_beam,
                                                   P.seed, P.pass_through, hard_dl, P.multi_team, d1_prior_ptr,
                                                   P.val_mode, P.val_alpha, P.val_root);
                }
            });
        }
        for (auto& th : workers) th.join();
    }

    // Rank after 1-day rollout
    std::vector<size_t> rank_idx(eval_ids.size());
    std::iota(rank_idx.begin(), rank_idx.end(), 0);
    std::sort(rank_idx.begin(), rank_idx.end(), [&](size_t a, size_t b) {
        if (r1_scores[a] != r1_scores[b]) return r1_scores[a] > r1_scores[b];
        const auto& sa = uniq[eval_ids[a]].sim;
        const auto& sb = uniq[eval_ids[b]].sim;
        return std::make_tuple(sa.new_brands, sa.today_brands, sa.servings)
             > std::make_tuple(sb.new_brands, sb.today_brands, sb.servings);
    });

    // Phase 2b: Adaptive Multi-day Discounted Rollout on top 8 candidates in parallel across all cores!
    // Use clean 2-day horizon (0.72/0.32) by default to avoid Day-3 noise drowning exact Day-0 C3,
    // and expand to 3-day horizon whenever C2 is genuinely at risk (short upcoming day or incomplete R1 C2).
    bool c2_at_risk = (r1_scores[rank_idx[0]].c2 < best_c2 + B.n_brands) ||
                      (tight_c2_regime && (eff_next_S <= 75 || next2_S <= 72));
    int want_horizon = c2_at_risk ? P.rollout_days : std::min(P.rollout_days, 2);
    int eff_horizon = std::min(want_horizon, B.total_days - 1 - ds.day);
    size_t best_ei = rank_idx[0];
    if (eff_horizon >= 2 && rank_idx.size() > 1 && std::chrono::steady_clock::now() < hard_dl) {
        int top_k = std::min((int)rank_idx.size(), std::max(4, std::min(8, n_threads)));
        if (c2_at_risk && (int)rank_idx.size() > top_k) {
            if (P.multi_team) {
                int full_sp_in = 0, stop_sp_in = 0;
                for (int t = 0; t < top_k; ++t) {
                    const auto& u = uniq[eval_ids[rank_idx[t]]];
                    if (u.is_stop_brand) stop_sp_in++;
                    else if (u.is_spread) full_sp_in++;
                }
                for (size_t ri = top_k; ri < rank_idx.size() && (full_sp_in < 2 || stop_sp_in < 1); ++ri) {
                    const auto& u = uniq[eval_ids[rank_idx[ri]]];
                    if (!u.is_stop_brand && u.is_spread && full_sp_in < 2) {
                        std::swap(rank_idx[top_k], rank_idx[ri]);
                        top_k++;
                        full_sp_in++;
                    } else if (u.is_stop_brand && stop_sp_in < 1) {
                        std::swap(rank_idx[top_k], rank_idx[ri]);
                        top_k++;
                        stop_sp_in++;
                    }
                }
            } else {
                int spread_in = 0;
                for (int t = 0; t < top_k; ++t) if (uniq[eval_ids[rank_idx[t]]].is_spread) spread_in++;
                for (size_t ri = top_k; ri < rank_idx.size() && spread_in < 2; ++ri) {
                    if (uniq[eval_ids[rank_idx[ri]]].is_spread) {
                        std::swap(rank_idx[top_k], rank_idx[ri]);
                        top_k++;
                        spread_in++;
                    }
                }
            }
        }
        // Also ensure up to 2 top low-jam decongested twins get evaluated over the full 3-day horizon
        // (2-day road jam savings often show up most strongly on Day d+2, beyond 1-day Phase 2a!).
        if (!P.multi_team && (int)rank_idx.size() > top_k) {
            int dec_in = 0;
            for (int t = 0; t < top_k; ++t) if (uniq[eval_ids[rank_idx[t]]].is_decongested) dec_in++;
            for (size_t ri = top_k; ri < rank_idx.size() && dec_in < 2; ++ri) {
                if (uniq[eval_ids[rank_idx[ri]]].is_decongested) {
                    std::swap(rank_idx[top_k], rank_idx[ri]);
                    top_k++;
                    dec_in++;
                }
            }
        }
        std::vector<RolloutScore> r_scores(top_k);
        {
            std::atomic<int> next_t{0};
            int nw = std::min(top_k, n_threads);
            std::vector<std::thread> workers;
            workers.reserve(nw);
            for (int w = 0; w < nw; ++w) {
                workers.emplace_back([&]() {
                    while (true) {
                        int t = next_t.fetch_add(1);
                        if (t >= top_k) break;
                        const auto& cand = uniq[eval_ids[rank_idx[t]]];
                        r_scores[t] = rollout_future(B, ds, cand.sim, eff_horizon, P.rollout_iters, P.rollout_beam,
                                                     P.seed, P.pass_through, hard_dl, P.multi_team, d1_prior_ptr,
                                                     P.val_mode, P.val_alpha, P.val_root);
                    }
                });
            }
            for (auto& th : workers) th.join();
        }
        // Optional 2nd rollout seed on top 4 if well within time budget (reduces rollout variance!)
        double elapsed = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        std::vector<int> t_ord(top_k);
        std::iota(t_ord.begin(), t_ord.end(), 0);
        auto cmp_t = [&](int a, int b) {
            if (r_scores[a] != r_scores[b]) return r_scores[a] > r_scores[b];
            const auto& sa = uniq[eval_ids[rank_idx[a]]].sim;
            const auto& sb = uniq[eval_ids[rank_idx[b]]].sim;
            return std::make_tuple(sa.new_brands, sa.today_brands, sa.servings)
                 > std::make_tuple(sb.new_brands, sb.today_brands, sb.servings);
        };
        std::sort(t_ord.begin(), t_ord.end(), cmp_t);
        int best_t = t_ord[0];

        if (elapsed < 0.55 * P.time_limit && top_k >= 2 && std::chrono::steady_clock::now() < hard_dl) {
            int top2 = std::min(top_k, 4);
            bool has_stop_in_top2 = false;
            if (P.multi_team) {
                for (int i = 0; i < top2; ++i) {
                    if (uniq[eval_ids[rank_idx[t_ord[i]]]].is_stop_brand) has_stop_in_top2 = true;
                }
            }
            int r2_iters = has_stop_in_top2 ? std::max(P.rollout_iters, 480) : P.rollout_iters;
            std::vector<RolloutScore> r_scores2(top2);
            std::vector<std::thread> workers;
            workers.reserve(top2);
            for (int i = 0; i < top2; ++i) {
                workers.emplace_back([&, i]() {
                    const auto& cand = uniq[eval_ids[rank_idx[t_ord[i]]]];
                    r_scores2[i] = rollout_future(B, ds, cand.sim, eff_horizon, r2_iters, P.rollout_beam,
                                                  P.seed + 31ULL, P.pass_through, hard_dl, P.multi_team, d1_prior_ptr,
                                                  P.val_mode, P.val_alpha, P.val_root);
                });
            }
            for (auto& th : workers) th.join();
            int best_i = 0;
            auto sum_sc = [&](int i) {
                const auto& a = r_scores[t_ord[i]];
                const auto& b = r_scores2[i];
                const auto& si = uniq[eval_ids[rank_idx[t_ord[i]]]].sim;
                return std::make_tuple(a.c1 + b.c1, a.c2 + b.c2, a.disc_c3 + b.disc_c3,
                                       a.raw_c3 + b.raw_c3, si.new_brands, si.today_brands, si.servings);
            };
            auto best_sum = sum_sc(0);
            for (int i = 1; i < top2; ++i) {
                auto sc = sum_sc(i);
                if (sc > best_sum) { best_sum = sc; best_i = i; }
            }
            best_t = t_ord[best_i];
        }
        best_ei = rank_idx[best_t];
    }

    return std::move(uniq[eval_ids[best_ei]]);
}

// Evaluate all candidate agent-type assignments (0 refuel + 1 refuel at each agent) via parallel full-match C++ rollout
static std::vector<int> select_types_mt(const Board& B, const std::vector<int>& init_pos,
                                        int threads, uint64_t seed, double time_limit, bool multi_team = false) {
    int A = B.n_agents;
    auto t0 = std::chrono::steady_clock::now();
    auto dl = t0 + std::chrono::duration_cast<std::chrono::steady_clock::duration>(
        std::chrono::duration<double>(time_limit));

    // Geometric central prior (matches pick_mode='central')
    int central_k = A - 1;
    if (B.n_spots > 0) {
        int best_dist = INF_I;
        for (int k = 0; k < A; ++k) {
            int sd = 0;
            for (int sp = 0; sp < B.n_spots; ++sp) sd += B.hex_dist(init_pos[k], B.spot_pos[sp]);
            if (sd < best_dist || (sd == best_dist && k > central_k)) {
                best_dist = sd;
                central_k = k;
            }
        }
    }

    std::vector<std::vector<int>> options;
    for (int k = 0; k < A; ++k) {
        std::vector<int> t(A, 0);
        t[k] = 1;
        options.push_back(t);
    }
    options.push_back(std::vector<int>(A, 0)); // 0-refuel option too!

    // Evaluate each option over 4-6 seeds in parallel (central_k and 0-refuel prioritized first)
    int n_seeds = (time_limit >= 12.0) ? 6 : 4;
    struct EvalJob { int opt_i; uint64_t sd; };
    std::vector<EvalJob> jobs;
    std::vector<int> opt_ord = {central_k, A};
    for (int k = 0; k < A; ++k) if (k != central_k) opt_ord.push_back(k);
    for (int s = 0; s < n_seeds; ++s)
        for (int oi : opt_ord)
            jobs.push_back({oi, seed + (uint64_t)s * 17ULL});

    std::vector<std::tuple<int, int, int>> scores(jobs.size(), {0, 0, 0});
    std::vector<bool> completed(jobs.size(), false);
    {
        std::atomic<size_t> next_j{0};
        int nw = std::min((int)jobs.size(), std::max(1, threads));
        std::vector<std::thread> workers;
        for (int w = 0; w < nw; ++w) {
            workers.emplace_back([&]() {
                while (true) {
                    size_t ji = next_j.fetch_add(1);
                    if (ji >= jobs.size()) break;
                    if (std::chrono::steady_clock::now() >= dl) break;
                    const auto& kind = options[jobs[ji].opt_i];
                    DayStateCpp ds;
                    ds.day = 0;
                    ds.kind = kind;
                    ds.pos = init_pos;
                    ds.fuel.resize(A);
                    for (int i = 0; i < A; ++i) ds.fuel[i] = (kind[i] == 0) ? B.fuel_limit : 0;
                    ds.traffic.assign(B.N, 0);
                    ds.prev_road_stays.assign(B.N, 0);
                    ds.seen_brands = Mask128{};

                    int c1 = 0, c2 = 0, c3 = 0;
                    bool full = true;
                    for (int d = 0; d < B.total_days; ++d) {
                        if (std::chrono::steady_clock::now() >= dl) { full = false; break; }
                        ds.day = d;
                        CandidateResult best_r;
                        auto eval_pm = [&](PlanMode pm, double kap, double lsc) {
                            if (std::chrono::steady_clock::now() >= dl) return;
                            SearchConfig sc;
                            sc.mode = pm; sc.kappa = kap; sc.lam_scale = lsc; sc.seed = jobs[ji].sd;
                            sc.iterations = 350; sc.beam_width = 120;
                            sc.pass_through = true; sc.hard_brand = true;
                            sc.use_pool_pack = false; sc.ref_expansions = 800;
                            sc.multi_team = multi_team;
                            auto r = run_single_plan(B, ds, sc, dl);
                            if (r.valid) {
                                auto rk = std::make_tuple(r.sim.new_brands, r.sim.today_brands, r.sim.servings);
                                auto bk = best_r.valid ? std::make_tuple(best_r.sim.new_brands, best_r.sim.today_brands, best_r.sim.servings)
                                                       : std::make_tuple(-1, -1, -1);
                                if (rk > bk) best_r = std::move(r);
                            }
                        };
                        eval_pm(PlanMode::MEET, 0.0, 1.0);
                        if (B.day_steps[d] <= (int)(1.18 * B.fuel_limit)) eval_pm(PlanMode::MEET, 0.0, 0.2);
                        eval_pm(PlanMode::DEPOT, 0.0, 1.0);
                        if (!multi_team && B.busy_th <= 2) eval_pm(PlanMode::MEET, 1.5, 1.0);
                        if (!best_r.valid) { full = false; break; }
                        c1 += best_r.sim.new_brands;
                        c2 += best_r.sim.today_brands;
                        c3 += best_r.sim.servings;
                        ds.pos = best_r.sim.end_pos;
                        ds.fuel = best_r.sim.end_fuel;
                        if (!multi_team) ds.traffic = best_r.sim.next_traffic;
                        ds.prev_road_stays = best_r.sim.cur_road_stays;
                        ds.seen_brands |= best_r.sim.brands_mask;
                    }
                    if (full) {
                        scores[ji] = {c1, c2, c3};
                        completed[ji] = true;
                    }
                }
            });
        }
        for (auto& th : workers) th.join();
    }

    int n_opt = (int)options.size();
    std::vector<int> cnt(n_opt, 0);
    std::vector<double> m1(n_opt, -1.0), m2(n_opt, -1.0), m3(n_opt, -1.0);
    for (size_t ji = 0; ji < jobs.size(); ++ji) {
        if (!completed[ji]) continue;
        int oi = jobs[ji].opt_i;
        auto [a, b, c] = scores[ji];
        if (cnt[oi] == 0) { m1[oi] = a; m2[oi] = b; m3[oi] = c; }
        else { m1[oi] += a; m2[oi] += b; m3[oi] += c; }
        cnt[oi]++;
    }
    for (int i = 0; i < n_opt; ++i) {
        if (cnt[i] > 0) { m1[i] /= cnt[i]; m2[i] /= cnt[i]; m3[i] /= cnt[i]; }
    }
    if (cnt[central_k] == 0) return options[central_k];

    // Switch away from central_k only when the fast greedy rollout is well-calibrated (>= 99% of C2 ceiling)
    // and another option beats central_k by a clear margin (>=0.49 C1/C2 or >=0.8% C3 / 1.0% for 0-refuel),
    // or on any map where another option unlocks strictly more distinct match brands (C1).
    double c2_ceil = (double)B.total_days * (double)B.n_brands;
    bool noisy_c2 = (m2[central_k] < 0.99 * c2_ceil);

    int best_opt = central_k;
    double b1 = m1[central_k], b2 = m2[central_k], b3 = m3[central_k];
    for (int i = 0; i < n_opt; ++i) {
        if (i == central_k || cnt[i] < std::min(2, cnt[central_k])) continue;
        bool better = false;
        if (m1[i] > b1 + 0.49) {
            better = true;
        } else if (!noisy_c2 && std::abs(m1[i] - b1) <= 0.49) {
            if (m2[i] > b2 + 0.49) {
                better = true;
            } else if (std::abs(m2[i] - b2) <= 0.49) {
                double req = (i == A) ? std::max(4.0, 0.010 * m3[central_k])
                                      : std::max(4.0, 0.008 * m3[central_k]);
                double base_c3 = (best_opt == central_k) ? (m3[central_k] + req) : b3;
                if (m3[i] > base_c3) better = true;
            }
        }
        if (better) { best_opt = i; b1 = m1[i]; b2 = m2[i]; b3 = m3[i]; }
    }
    return options[best_opt];
}

// Parse compact text protocol
static bool parse_board_and_state(std::istringstream& in, Board& B, DayStateCpp& ds, SolverParams& P) {
    if (!(in >> B.W >> B.H >> B.total_days >> B.fuel_limit >> B.busy_th >> B.jam_th
             >> B.n_agents >> B.n_spots >> B.n_brands)) return false;
    B.N = B.W * B.H;
    B.cells.resize(B.N);
    for (int i = 0; i < B.N; ++i) { int v; in >> v; B.cells[i] = (int8_t)v; }
    B.day_steps.resize(B.total_days);
    for (int i = 0; i < B.total_days; ++i) in >> B.day_steps[i];
    B.day_seconds.resize(B.total_days);
    for (int i = 0; i < B.total_days; ++i) in >> B.day_seconds[i];
    B.spot_pos.resize(B.n_spots);
    B.spot_brand.resize(B.n_spots);
    B.spot_stock.resize(B.n_spots);
    for (int i = 0; i < B.n_spots; ++i) in >> B.spot_pos[i] >> B.spot_brand[i] >> B.spot_stock[i];
    B.build_topology();

    in >> ds.day;
    ds.kind.resize(B.n_agents);
    ds.pos.resize(B.n_agents);
    ds.fuel.resize(B.n_agents);
    for (int i = 0; i < B.n_agents; ++i) in >> ds.kind[i] >> ds.pos[i] >> ds.fuel[i];
    ds.traffic.assign(B.N, 0);
    int n_tr; in >> n_tr;
    for (int i = 0; i < n_tr; ++i) { int pos, st; in >> pos >> st; if (pos >= 0 && pos < B.N) ds.traffic[pos] = (int8_t)st; }
    ds.prev_road_stays.assign(B.N, 0);
    int n_rs; in >> n_rs;
    for (int i = 0; i < n_rs; ++i) { int pos, st; in >> pos >> st; if (pos >= 0 && pos < B.N) ds.prev_road_stays[pos] = st; }
    int n_seen; in >> n_seen;
    ds.seen_brands = Mask128{};
    for (int i = 0; i < n_seen; ++i) { int b; in >> b; ds.seen_brands.set(b); }

    int pt, pk, mt = 0;
    in >> P.iterations >> P.beam_width >> P.rollout_iters >> P.rollout_beam
       >> P.rollout_days >> P.threads >> P.time_limit >> P.seed >> pt >> pk >> P.anneal;
    if (in >> mt) P.multi_team = (mt != 0);
    int vmode = 0;
    double valpha = 0.0, vroot = 0.0;
    if (in >> vmode >> valpha >> vroot) {
        P.val_mode = vmode;
        P.val_alpha = valpha;
        P.val_root = vroot;
    }
    int ldt = 0;
    if (in >> ldt) {
        P.last_day_turbo = (ldt != 0);
        // Optional tagged blocks after the turbo flag, in any order: "ARCH k cap slack" (v5.3-A end-state
        // archive) and "EXO teams n pos load ..." (E065/E066 rivals' road stays for tomorrow).
        std::string tag;
        while (in >> tag) {
            if (tag == "ARCH") {
                int ak = 0, ac = 0, asl = 0;
                if (in >> ak >> ac >> asl) { P.arch_k = ak; P.arch_cap = ac; P.arch_slack = asl; }
            } else if (tag == "EXO") {
                int n_teams = 0, k = 0;
                in >> n_teams >> k;
                B.exo_load.assign(B.N, 0);
                for (int i = 0; i < k; ++i) {
                    int pos = -1, load = 0;
                    in >> pos >> load;
                    if (pos >= 0 && pos < B.N) B.exo_load[pos] = load;
                }
                if (in && n_teams >= 1) B.exo_teams = n_teams;
            } else {
                break;
            }
        }
    }
    P.pass_through = (pt != 0);
    P.use_pool_pack = (pk != 0);
    return true;
}

} // namespace hex

extern "C" {

int solve_day_c(const char* req, char* out_buf, int out_cap) {
    if (!req || !out_buf || out_cap <= 0) return -1;
    std::istringstream in(req);
    hex::Board B;
    hex::DayStateCpp ds;
    hex::SolverParams P;
    if (!hex::parse_board_and_state(in, B, ds, P)) return -2;
    if (B.n_spots > 128 || B.n_brands > 128 || B.n_agents > 16) return -4;

    auto t0 = std::chrono::steady_clock::now();
    auto res = hex::solve_day_mt(B, ds, P);
    double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();

    std::ostringstream oss;
    oss << (res.valid ? 1 : 0) << " " << res.sim.new_brands << " " << res.sim.today_brands
        << " " << res.sim.servings << " " << res.start_id << " " << ms << "\n";
    for (int i = 0; i < B.n_agents; ++i) {
        const auto& v = res.actions[i];
        oss << v.size();
        for (int a : v) oss << " " << a;
        oss << "\n";
    }
    std::string s = oss.str();
    if ((int)s.size() + 1 > out_cap) return -3;
    std::memcpy(out_buf, s.c_str(), s.size() + 1);
    return (int)s.size();
}

int select_types_c(const char* req, char* out_buf, int out_cap) {
    if (!req || !out_buf || out_cap <= 0) return -1;
    std::istringstream in(req);
    hex::Board B;
    hex::DayStateCpp ds;
    hex::SolverParams P;
    if (!hex::parse_board_and_state(in, B, ds, P)) return -2;
    if (B.n_spots > 128 || B.n_brands > 128 || B.n_agents > 16) return -4;
    auto kinds = hex::select_types_mt(B, ds.pos, P.threads, P.seed, P.time_limit, P.multi_team);
    std::ostringstream oss;
    for (size_t i = 0; i < kinds.size(); ++i) {
        if (i) oss << " ";
        oss << kinds[i];
    }
    std::string s = oss.str();
    if ((int)s.size() + 1 > out_cap) return -3;
    std::memcpy(out_buf, s.c_str(), s.size() + 1);
    return (int)s.size();
}

int eval_leaf_features_c(const char* req, char* out_buf, int out_cap) {
    if (!req || !out_buf || out_cap <= 0) return -1;
    std::istringstream in(req);
    hex::Board B;
    hex::DayStateCpp ds;
    hex::SolverParams P;
    if (!hex::parse_board_and_state(in, B, ds, P)) return -2;
    float f[hex::hex_val::kNumFeats];
    hex::extract_leaf_features(B, ds, P.multi_team, f);
    double v_lin = hex::hex_val::eval_linear_c3(f);
    double v_mlp = hex::hex_val::eval_mlp_c3(f);
    std::ostringstream oss;
    oss.setf(std::ios::fixed);
    oss.precision(6);
    for (int i = 0; i < hex::hex_val::kNumFeats; ++i) {
        if (i) oss << " ";
        oss << f[i];
    }
    oss << " " << v_lin << " " << v_mlp << "\n";
    std::string s = oss.str();
    if ((int)s.size() + 1 > out_cap) return -3;
    std::memcpy(out_buf, s.c_str(), s.size() + 1);
    return (int)s.size();
}

} // extern "C"
