"""Bảy tệp CSV thực nghiệm và thống kê, dùng thư viện chuẩn Python."""
import csv
import json
from math import floor, log2
from statistics import mean, median, stdev
from sys import getsizeof
from time import perf_counter

from .algorithms import PRIM_ALGORITHMS, mergeable_mst, prim, recovery, tree_metrics
from .graph import WEIGHTS, SimulationRandom, density_graph, formation_drones, spatial_graph, suggested_range
from .heaps import BinaryHeap, BinomialHeap, BinomialNode, FibonacciNode

SETS = {
    'exp1_sparse_scaling': 'Khả năng mở rộng trên đồ thị thưa',
    'exp2_density_impact': 'Ảnh hưởng mật độ đồ thị',
    'exp3a_union_micro': 'Phép đo riêng UNION',
    'exp3b_mst_mergeable': 'MST dùng heap hợp nhất',
    'exp4a_binomial_properties': 'Tính chất cây nhị thức',
    'exp4b_battery_awareness': 'Mô hình trọng số và pin',
    'exp4c_fault_recovery': 'Khôi phục sau sự cố',
}


def _write(path, name, rows):
    with (path / f'{name}.csv').open('w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def read_rows(path, name):
    if name not in SETS:
        raise ValueError('Tập dữ liệu không hợp lệ.')
    with (path / f'{name}.csv').open(newline='', encoding='utf-8') as handle:
        return list(csv.DictReader(handle))


def _runs(function, trials, warmup=0):
    for _ in range(warmup):
        function()
    times = []
    for _ in range(trials):
        result = function()
        times.append(result.elapsed_ms)
    return result, times


def _distribution(times):
    return {'mean_ms': round(mean(times), 5), 'std_ms': round(stdev(times), 5) if len(times) > 1 else 0.0}


def _sparse(quick):
    rows = []
    for n in ((100, 250, 500) if quick else (100, 250, 500, 1000, 2000, 3500, 5000, 7500, 10000)):
        graph = spatial_graph(formation_drones('sphere', n, 42 + n), 26, cap=24)
        trials = 2 if quick else (15 if n <= 5000 else 8)
        for name in PRIM_ALGORITHMS:
            result, times = _runs(lambda: prim(graph, name), trials, 0 if quick else 2)
            node = FibonacciNode(0.0, 0) if name == 'prim_fibonacci' else (
                (0.0, 0) if name == 'prim_binary' else BinomialNode(0.0, 0))
            stats = result.stats.public()
            stats['max_root_len'] = stats.pop('max_root_list_len')
            rows.append({'formation': 'sphere', 'N': n, 'E': graph.num_edges, 'algorithm': name,
                         'trials': trials, **_distribution(times), 'median_ms': round(median(times), 5),
                         'min_ms': round(min(times), 5), 'max_ms': round(max(times), 5),
                         'total_weight': round(result.total_weight, 4), **stats,
                         'est_heap_bytes': n * getsizeof(node)})
    return rows


def _density(quick):
    rows = []
    n, trials = (100, 2) if quick else (1000, 10)
    drones = formation_drones('random3d', n, 777)
    for density in ((.02, .30, .80) if quick else (.02, .05, .15, .30, .50, .80)):
        graph = density_graph(drones, density, 1000 + int(density * 1000))
        for name in ('prim_binomial', 'prim_binary', 'prim_fibonacci'):
            result, times = _runs(lambda: prim(graph, name), trials, int(not quick))
            rows.append({'N': n, 'density': density, 'E': graph.num_edges, 'algorithm': name,
                         'trials': trials, **_distribution(times),
                         'decrease_keys': result.stats.decrease_keys, 'comparisons': result.stats.comparisons})
    return rows


def _union(quick):
    rows = []
    trials = 2 if quick else 10
    for n in ((1000, 2000) if quick else (1000, 2000, 5000, 10000, 20000, 40000)):
        rng = SimulationRandom(2026 + n)
        keys = [rng.uniform(1, 1000) for _ in range(n)]
        for name, kind in (('binomial', BinomialHeap), ('binary', BinaryHeap)):
            times = []
            for _ in range(trials):
                heaps = [kind() for _ in range(n // 50)]
                for index, key in enumerate(keys):
                    heaps[index // 50].insert(key, index)
                start = perf_counter()
                for index in range(1, len(heaps)):
                    heaps[0].union_with(heaps[index])
                times.append((perf_counter() - start) * 1000)
                stats = heaps[0].stats
            rows.append({'total_elements': n, 'num_clusters': n // 50, 'cluster_size': 50,
                         'heap_type': name, 'trials': trials, **_distribution(times),
                         'unions': stats.unions, 'links': stats.links, 'comparisons': stats.comparisons})
    return rows


def _merge(quick):
    rows = []
    for n in ((200, 500) if quick else (200, 500, 1000, 1500, 2500, 4000)):
        graph = spatial_graph(formation_drones('multi_cluster', n, 303 + n, 6),
                              suggested_range('multi_cluster', n), cap=20)
        trials = 2 if quick else (10 if n <= 1500 else 5)
        for binary in (False, True):
            result, times = _runs(lambda: mergeable_mst(graph, binary), trials)
            stats = result.stats
            rows.append({'N': n, 'E': graph.num_edges, 'algorithm': result.algorithm,
                         'trials': trials, **_distribution(times), 'unions': stats.unions,
                         'links': stats.links, 'comparisons': stats.comparisons,
                         'total_weight': round(result.total_weight, 4)})
    return rows


def _properties(quick):
    rows = []
    for n in ((64, 127, 255, 500) if quick else (64, 127, 255, 500, 1000, 2047, 4095, 5000, 8191, 10000)):
        heap, rng = BinomialHeap(), SimulationRandom(99 + n)
        for i in range(n):
            heap.insert(rng.uniform(1, 10000), i)
        rows.append({'N': n, 'theory_max_trees': n.bit_length(),
                     'observed_max_trees': heap.stats.max_root_list_len,
                     'total_links_on_n_inserts': heap.stats.links,
                     'avg_links_per_insert': round(heap.stats.links / n, 5)})
    return rows


def _battery(quick):
    rows = []
    for n in ((100, 500) if quick else (500, 1000, 2000, 5000)):
        drones = formation_drones('sphere', n, 555 + n)
        for weight in WEIGHTS:
            graph = spatial_graph(drones, 26, weight, cap=24)
            result = prim(graph)
            metrics = tree_metrics(graph, result.edges)
            degrees = [0] * n
            for edge in result.edges:
                degrees[edge.u] += 1
                degrees[edge.v] += 1
            low = [degrees[d.id] for d in drones if d.battery < .35]
            rows.append({'N': n, 'weight_model': weight, 'total_distance': round(result.total_distance, 3),
                         'max_hop_depth': metrics['max_hop_depth'], 'max_degree': metrics['max_degree'],
                         'low_batt_avg_degree': round(mean(low), 4) if low else 0,
                         'low_batt_max_degree': max(low, default=0),
                         'low_batt_relay_count': sum(degree >= 2 for degree in low)})
    return rows


def _fault(quick):
    rows = []
    for n in ((100, 500) if quick else (1000, 2000, 5000)):
        graph = spatial_graph(formation_drones('sphere', n, 808 + n), 26, cap=24)
        base = prim(graph)
        for ratio in (.005, .01, .02, .05):
            count = max(1, floor(n * ratio + .5))
            pool = list(range(1, n))
            SimulationRandom(9000 + n + count).shuffle(pool)
            runs = [recovery(graph, base, pool[:count]) for _ in range(2 if quick else 10)]
            local = mean(item['local_repair_ms'] for item in runs)
            full = mean(item['full_recompute_ms'] for item in runs)
            result = runs[-1]
            optimal = result['full_recompute_weight']
            rows.append({'N': n, 'fail_pct': ratio * 100, 'failed_count': count,
                         'detached_components': result['detached_components'],
                         'new_bridges': result['new_bridge_edges_added'],
                         'local_repair_ms': round(local, 5), 'full_recompute_ms': round(full, 5),
                         'speedup': round(full / local, 3) if local else 0,
                         'weight_gap_pct': round((result['local_repair_weight'] - optimal) * 100 / optimal, 3) if optimal else 0})
    return rows


def linear_fit(points):
    xs, ys = zip(*points)
    x_mean, y_mean = mean(xs), mean(ys)
    xx = sum((x - x_mean) ** 2 for x in xs)
    slope = sum((x - x_mean) * (y - y_mean) for x, y in points) / xx if xx else 0.0
    intercept = y_mean - slope * x_mean
    total = sum((y - y_mean) ** 2 for y in ys)
    residual = sum((y - (slope * x + intercept)) ** 2 for x, y in points)
    return slope, intercept, 1 - residual / total if total else 1.0


def analyze(path):
    sparse = read_rows(path, 'exp1_sparse_scaling')
    rows = [row for row in sparse if row['algorithm'] == 'prim_binomial']
    points = [((int(row['N']) + int(row['E'])) * log2(int(row['N'])), float(row['mean_ms'])) for row in rows]
    slope, intercept, r2 = linear_fit(points)
    tail = [y / x * 1e6 for row, (x, y) in zip(rows, points) if int(row['N']) >= 500]

    def last_ratio(name, size, key, faster, slower):
        data = read_rows(path, name)
        largest = max(int(r[size]) for r in data)
        values = {r[key]: float(r['mean_ms']) for r in data if int(r[size]) == largest}
        return round(values[slower] / max(values[faster], 1e-9), 2)

    summary = {'exp1_prim_binomial_r2': round(r2, 6), 'exp1_slope_ns_per_unit': round(slope * 1e6, 4),
               'exp1_intercept_ms': round(intercept, 5),
               'exp1_c_ratio_mean_ns': round(mean(tail), 3) if tail else None,
               'exp1_c_ratio_std_ns': round(stdev(tail), 3) if len(tail) > 1 else None,
               'exp3a_max_speedup_binomial_vs_binary': last_ratio('exp3a_union_micro', 'total_elements', 'heap_type', 'binomial', 'binary'),
               'exp3b_max_speedup_binomial_vs_binary': last_ratio('exp3b_mst_mergeable', 'N', 'algorithm', 'mst_mergeable_binomial', 'mst_mergeable_binary')}
    (path / 'summary_metrics.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    return summary


def run_benchmark(path, quick=False):
    path.mkdir(parents=True, exist_ok=True)
    steps = (_sparse, _density, _union, _merge, _properties, _battery, _fault)
    for (name, title), experiment in zip(SETS.items(), steps):
        print(title, flush=True)
        _write(path, name, experiment(quick))
    analyze(path)
    (path / 'benchmark_meta.json').write_text(json.dumps({'runtime': 'Python', 'quick': quick}), encoding='utf-8')
