"""Các chế độ chạy của dự án, dùng chung cho CLI và giao diện web."""
from math import floor, isfinite

from .algorithms import ALGORITHMS, mergeable_mst, mst, prim, recovery, tree_metrics
from .graph import FORMATIONS, WEIGHTS, SimulationRandom, example6, formation_drones, spatial_graph, suggested_range

MODES = ('demo', 'example6', 'trace', 'merge', 'fault')


def finite(value):
    number = float(value)
    if not isfinite(number):
        raise ValueError('Thông số phải là số hữu hạn.')
    return number


def encode(value):
    if hasattr(value, '_asdict'):
        return encode(value._asdict())
    if isinstance(value, dict):
        return {key: encode(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [encode(item) for item in value]
    if isinstance(value, float):
        return round(value, 4)
    return value


def pack(graph, result):
    data = {'algorithm': result.algorithm, 'num_vertices': graph.n, 'num_edges': graph.num_edges,
            'root_id': graph.root, 'radio_range': graph.radio_range, 'weight_model': graph.weight,
            'total_weight': result.total_weight, 'total_distance': result.total_distance,
            'elapsed_ms': result.elapsed_ms, 'stats': result.stats.public(),
            'drones': graph.drones, 'mst_edges': result.edges}
    data.update(tree_metrics(graph, result.edges))
    if result.trace:
        data.update(graph_edges=list(graph.edges()), trace=result.trace)
    return encode(data)


def run_simulation(mode='demo', **options):
    if mode not in MODES:
        raise ValueError('Chế độ không hợp lệ.')
    formation = options.get('formation') or ('example6' if mode == 'trace' else 'sphere')
    if mode == 'example6' or (mode in ('demo', 'trace') and formation == 'example6'):
        graph = example6()
        algorithm = 'prim_binomial'
        if mode == 'demo':
            algorithm = options.get('algo') or algorithm
        if algorithm not in ALGORITHMS:
            raise ValueError('Thuật toán không hợp lệ.')
        return pack(graph, mst(graph, algorithm, record_trace=mode != 'demo'))
    if mode == 'merge':
        formation = 'multi_cluster'
    if formation not in FORMATIONS:
        raise ValueError('Đội hình không hợp lệ.')
    default_n = {'demo': 500, 'trace': 12, 'merge': 1000, 'fault': 500}[mode]
    n = int(options.get('n', default_n))
    if not 1 <= n <= 10000:
        raise ValueError('Số drone phải từ 1 đến 10.000.')
    if mode == 'trace':
        n = min(max(n, 3), 30)
    clusters = int(options.get('clusters', 6 if mode == 'merge' else 4))
    if not 1 <= clusters <= 100:
        raise ValueError('Số cụm phải từ 1 đến 100.')
    seed = int(options.get('seed', 42)) & 0xFFFFFFFF
    root = int(options.get('root', 0)) if mode == 'demo' else 0
    radius = finite(options.get('range', round(suggested_range(formation, n), 6)))
    if radius < 0:
        raise ValueError('Bán kính phải không âm.')
    weight = options.get('weight', 'euclidean') if mode != 'fault' else 'euclidean'
    weight = {'rf': 'rf_pathloss', 'd2': 'rf_pathloss', 'energy': 'energy_battery',
              'battery': 'energy_battery'}.get(weight, weight)
    if weight not in WEIGHTS:
        raise ValueError('Mô hình trọng số không hợp lệ.')
    connect = str(options.get('auto_connect', 'true')).lower() != 'false' if mode == 'demo' else True
    cap = {'demo': 24, 'trace': 16, 'merge': 20, 'fault': 24}[mode]
    graph = spatial_graph(formation_drones(formation, n, seed, clusters), radius, weight, root, connect, cap)
    if mode == 'trace':
        return pack(graph, prim(graph, record_trace=True))
    if mode == 'merge':
        binomial, binary = mergeable_mst(graph), mergeable_mst(graph, binary=True)
        return encode({'num_vertices': n, 'num_edges': graph.num_edges, 'num_clusters': clusters,
                       'binomial_ms': binomial.elapsed_ms, 'binary_ms': binary.elapsed_ms,
                       'speedup': binary.elapsed_ms / binomial.elapsed_ms if binomial.elapsed_ms else 0.0,
                       'binomial_unions': binomial.stats.unions, 'binomial_links': binomial.stats.links,
                       'binary_comparisons': binary.stats.comparisons,
                       'binomial_comparisons': binomial.stats.comparisons,
                       'total_weight': binomial.total_weight, 'drones': graph.drones,
                       'mst_edges': binomial.edges})
    if mode == 'fault':
        fraction = finite(options.get('fail_pct', .03))
        if not 0 <= fraction <= 1:
            raise ValueError('Tỉ lệ sự cố phải từ 0 đến 1.')
        count = max(1, floor(n * fraction + .5))
        pool = list(range(1, n))
        SimulationRandom(seed + 999).shuffle(pool)
        data = recovery(graph, prim(graph), pool[:count])
        for name in ('repaired_edges', 'new_edges'):
            data[name] = [{'u': e.u, 'v': e.v, 'w': e.w} for e in data[name]]
        return encode(data)
    algorithm = options.get('algo') or 'prim_binomial'
    if algorithm not in ALGORITHMS:
        raise ValueError('Thuật toán không hợp lệ.')
    return pack(graph, mst(graph, algorithm))
