"""Prim, Kruskal, MST hợp nhất và khôi phục trên đồ thị mô phỏng."""
from collections import deque
from dataclasses import dataclass, field
from math import inf
from time import perf_counter

from .graph import DSU, Edge, Graph
from .heaps import BinaryHeap, BinomialHeap, FibonacciHeap, HeapStats

PRIM_ALGORITHMS = ('prim_binomial', 'prim_binomial_cached', 'prim_binary', 'prim_fibonacci')
ALGORITHMS = (*PRIM_ALGORITHMS, 'mst_mergeable_binomial', 'mst_mergeable_binary', 'kruskal')


@dataclass(slots=True)
class Result:
    algorithm: str
    edges: list = field(default_factory=list)
    trace: list = field(default_factory=list)
    stats: HeapStats = field(default_factory=HeapStats)
    total_weight: float = 0.0
    total_distance: float = 0.0
    elapsed_ms: float = 0.0

    def add(self, edge):
        self.edges.append(edge)
        self.total_weight += edge.w
        self.total_distance += edge.d


def tree_metrics(graph, edges):
    adj = [[] for _ in range(graph.n)]
    for edge in edges:
        adj[edge.u].append(edge.v)
        adj[edge.v].append(edge.u)
    steps = [-1] * graph.n
    queue = deque()
    if graph.n:
        queue.append(graph.root)
        steps[graph.root] = 0
    connected = 0
    while queue:
        u = queue.popleft()
        connected += 1
        for v in adj[u]:
            if steps[v] == -1:
                steps[v] = steps[u] + 1
                queue.append(v)
    return {'max_hop_depth': max(0, max(steps, default=0)),
            'max_degree': max(map(len, adj), default=0),
            'connected_vertices': connected, 'is_connected': connected == graph.n}


def prim(graph, algorithm='prim_binomial', record_trace=False):
    started = perf_counter()
    n, root = graph.n, graph.root
    result = Result(algorithm)
    if not n:
        return result
    keys, parents, distances = [inf] * n, [-1] * n, [0.0] * n
    in_mst = [False] * n
    positions = [None] * n
    if algorithm == 'prim_binary':
        queue = BinaryHeap(n)
    elif algorithm == 'prim_fibonacci':
        queue = FibonacciHeap()
    else:
        queue = BinomialHeap(positions, cache_min=algorithm.endswith('cached'))
    keys[root] = 0.0
    for v, key in enumerate(keys):
        positions[v] = queue.insert(key, v)

    def save_step(u, parent, weight, decreased):
        result.trace.append({'step': len(result.trace), 'extracted_u': u, 'parent_u': parent,
                             'edge_weight': -1.0 if weight == inf else weight,
                             'heap_size': queue.size, 'decreased': decreased, 'forest': queue.forest()})

    if record_trace:
        save_step(-1, -1, 0.0, [])
    while queue.size:
        key, u = queue.extract_min()
        in_mst[u] = True
        decreased = []
        if key != inf:
            if parents[u] != -1:
                result.add(Edge(parents[u], u, key, distances[u]))
            for v, weight, distance in graph.adj[u]:
                if not in_mst[v] and weight < keys[v]:
                    keys[v], parents[v], distances[v] = weight, u, distance
                    queue.decrease_key(v if algorithm == 'prim_binary' else positions[v], weight)
                    if record_trace:
                        decreased.append(v)
        if record_trace:
            save_step(u, parents[u], key, decreased)
    result.elapsed_ms = (perf_counter() - started) * 1000
    result.stats = queue.stats
    return result


def mergeable_mst(graph, binary=False):
    started = perf_counter()
    result = Result('mst_mergeable_binary' if binary else 'mst_mergeable_binomial')
    dsu = DSU(graph.n)
    heap_type = BinaryHeap if binary else BinomialHeap
    heaps = [heap_type() for _ in graph.drones]
    active = deque()
    for u, row in enumerate(graph.adj):
        for v, weight, distance in row:
            heaps[u].insert(weight, Edge(u, v, weight, distance))
        if heaps[u].size:
            active.append(u)
    while dsu.components > 1 and active:
        u = active.popleft()
        if dsu.find(u) != u:
            continue
        while heaps[u].size:
            _, edge = heaps[u].extract_min()
            joined = dsu.unite(edge.u, edge.v)
            if joined is None:
                continue
            result.add(edge)
            root, absorbed = joined
            heaps[root].union_with(heaps[absorbed])
            if heaps[root].size:
                active.append(root)
            break
    result.elapsed_ms = (perf_counter() - started) * 1000
    for heap in heaps:
        result.stats.merge_from(heap.stats)
    return result


def kruskal(graph):
    started = perf_counter()
    result, dsu = Result('kruskal'), DSU(graph.n)
    for edge in sorted(graph.edges(), key=lambda edge: edge.w):
        if dsu.unite(edge.u, edge.v):
            result.add(edge)
            if len(result.edges) == graph.n - 1:
                break
    result.elapsed_ms = (perf_counter() - started) * 1000
    return result


def mst(graph, algorithm, record_trace=False):
    if record_trace and algorithm not in ('prim_binomial', 'prim_binomial_cached'):
        raise ValueError('Chỉ hai bản Prim + Binomial Heap xuất vết heap.')
    if algorithm == 'kruskal':
        return kruskal(graph)
    if algorithm.startswith('mst_mergeable_'):
        return mergeable_mst(graph, algorithm.endswith('binary'))
    return prim(graph, algorithm, record_trace)


def recovery(graph, base, failed_ids):
    failed = set(failed_ids) - {graph.root}
    started = perf_counter()
    dsu = DSU(graph.n)
    kept = [edge for edge in base.edges if edge.u not in failed and edge.v not in failed]
    for edge in kept:
        dsu.unite(edge.u, edge.v)
    components = len({dsu.find(v) for v in range(graph.n) if v not in failed})
    bridges = BinomialHeap()
    for edge in graph.edges():
        if edge.u not in failed and edge.v not in failed and dsu.find(edge.u) != dsu.find(edge.v):
            bridges.insert(edge.w, edge)
    added = []
    weight = sum((edge.w for edge in kept), 0.0)
    while len(added) < components - 1 and bridges.size:
        _, edge = bridges.extract_min()
        if dsu.unite(edge.u, edge.v):
            added.append(edge)
            weight += edge.w
    local_ms = (perf_counter() - started) * 1000
    recovered = sum(v not in failed and dsu.find(v) == dsu.find(graph.root) for v in range(graph.n))
    alive = Graph(graph.drones, graph.radio_range, graph.weight, graph.root)
    for edge in graph.edges():
        if edge.u not in failed and edge.v not in failed:
            alive.add_edge(edge.u, edge.v, edge.d, edge.w)
    full = prim(alive)
    return {'total_drones': graph.n, 'failed_count': len(failed_ids), 'failed_ids': failed_ids,
            'detached_components': components, 'surviving_edges_kept': len(kept),
            'new_bridge_edges_added': len(added), 'local_repair_ms': local_ms,
            'full_recompute_ms': full.elapsed_ms, 'local_repair_weight': weight,
            'full_recompute_weight': full.total_weight, 'recovered_vertices': recovered,
            'drones': graph.drones, 'repaired_edges': kept + added, 'new_edges': added}
