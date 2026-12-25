"""Dữ liệu mô phỏng, đồ thị lân cận ba chiều và tập rời DSU."""
from collections import deque
from math import cbrt, ceil, cos, floor, log, pi, sin, sqrt
from random import Random
from typing import NamedTuple

FORMATIONS = ('sphere', 'helix', 'grid3d', 'multi_cluster', 'random3d')
WEIGHTS = ('euclidean', 'rf_pathloss', 'energy_battery')


class SimulationRandom:
    """Khởi tạo MT19937 và lấy mẫu như bản tham chiếu GCC/libstdc++."""

    def __init__(self, seed):
        state = [seed & 0xFFFFFFFF]
        for i in range(1, 624):
            x = state[-1]
            state.append((1812433253 * (x ^ (x >> 30)) + i) & 0xFFFFFFFF)
        self.engine = Random(0)
        self.engine.setstate((3, (*state, 624), None))
        self.normal_saved = None

    def uniform(self, low=0.0, high=1.0):
        low_word = self.engine.getrandbits(32)
        high_word = self.engine.getrandbits(32)
        unit = min((low_word + high_word * 4294967296.0) / 18446744073709551616.0,
                   0.9999999999999999)
        return unit * (high - low) + low

    def normal(self, sigma):
        if self.normal_saved is not None:
            value, self.normal_saved = self.normal_saved, None
            return value * sigma
        while True:
            x, y = 2 * self.uniform() - 1, 2 * self.uniform() - 1
            r2 = x * x + y * y
            if 0 < r2 <= 1:
                break
        scale = sqrt(-2 * log(r2) / r2)
        self.normal_saved = x * scale
        return (y * scale) * sigma

    def below(self, bound):
        threshold = (1 << 32) % bound
        while True:
            product = self.engine.getrandbits(32) * bound
            if (product & 0xFFFFFFFF) >= threshold:
                return product >> 32

    def shuffle(self, values):
        n = len(values)
        if n <= 1:
            return
        if 0xFFFFFFFF // n < n:
            for i in range(1, n):
                j = self.below(i + 1)
                values[i], values[j] = values[j], values[i]
            return
        start = 1
        if n % 2 == 0:
            j = self.below(2)
            values[1], values[j] = values[j], values[1]
            start = 2
        for i in range(start, n, 2):
            a, b = divmod(self.below((i + 1) * (i + 2)), i + 2)
            values[i], values[a] = values[a], values[i]
            values[i + 1], values[b] = values[b], values[i + 1]


class DSU:
    def __init__(self, size):
        self.parent = list(range(size))
        self.rank = [0] * size
        self.components = size

    def find(self, node):
        if self.parent[node] != node:
            self.parent[node] = self.find(self.parent[node])
        return self.parent[node]

    def unite(self, a, b):
        a, b = self.find(a), self.find(b)
        if a == b:
            return None
        if self.rank[a] < self.rank[b]:
            a, b = b, a
        self.parent[b] = a
        if self.rank[a] == self.rank[b]:
            self.rank[a] += 1
        self.components -= 1
        return a, b


class Drone(NamedTuple):
    id: int
    x: float
    y: float
    z: float
    battery: float
    cluster: int


class AdjacentEdge(NamedTuple):
    to: int
    w: float
    d: float


class Edge(NamedTuple):
    u: int
    v: int
    w: float
    d: float


class Graph:
    def __init__(self, drones, radio_range, weight='euclidean', root=0):
        self.drones = drones
        self.adj = [[] for _ in drones]
        self.num_edges = 0
        self.root = root if 0 <= root < len(drones) else 0
        self.radio_range = radio_range
        self.weight = weight

    @property
    def n(self):
        return len(self.drones)

    def add_edge(self, u, v, distance, weight=None):
        if weight is None:
            if self.weight == 'rf_pathloss':
                weight = distance * distance
            elif self.weight == 'energy_battery':
                ratio = distance / max(self.radio_range, 1.0)
                bu, bv = max(self.drones[u].battery, .15), max(self.drones[v].battery, .15)
                weight = .7 * (ratio * ratio) * 100 + .3 * (1 / bu + 1 / bv) * 10
            else:
                weight = distance
        self.adj[u].append(AdjacentEdge(v, weight, distance))
        self.adj[v].append(AdjacentEdge(u, weight, distance))
        self.num_edges += 1

    def edges(self):
        for u, row in enumerate(self.adj):
            for v, weight, distance in row:
                if u < v:
                    yield Edge(u, v, weight, distance)


def squared_distance(a, b):
    dx, dy, dz = a.x - b.x, a.y - b.y, a.z - b.z
    return dx * dx + dy * dy + dz * dz


def example6():
    graph = Graph([Drone(*d) for d in (
        (0, 0, 0, 10, 1.00, 0), (1, 6, 0, 10, .92, 0), (2, 0, 8, 10, .85, 0),
        (3, 6, 8, 10, .78, 0), (4, 10, 4, 13, .65, 0), (5, 3, 12, 14, .90, 0),
    )], 14)
    for u, v in ((0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (1, 4), (2, 3), (2, 5), (3, 4), (3, 5), (4, 5)):
        graph.add_edge(u, v, sqrt(squared_distance(graph.drones[u], graph.drones[v])))
    return graph


def formation_drones(formation, n, seed=42, clusters=4):
    rng = SimulationRandom(seed)
    scale = cbrt(max(n, 1)) * 8.5
    count = max(2, clusters)
    sphere_radius = sqrt(max(n, 1)) * 3.8
    golden_angle = pi * (3.0 - sqrt(5.0))
    helix_radius = sqrt(max(n, 1)) * 1.8 + 12
    height, turns = sqrt(max(n, 1)) * 6 + 30, max(3.0, sqrt(n) * .25)
    side = ceil(cbrt(max(n, 1)))
    ring = cbrt(max(n, 1)) * 7.5 + 15
    spread = (cbrt(max(n // count, 1)) * 5.2 + 4) * .55
    drones = []
    for i in range(n):
        if formation == 'sphere':
            level = 1.0 - (2.0 * (i + .5)) / max(n, 1)
            circle = sqrt(max(0.0, 1.0 - level * level))
            angle = golden_angle * i
            x = cos(angle) * circle * sphere_radius
            y = sin(angle) * circle * sphere_radius
            z = level * sphere_radius + sphere_radius + 15
            cluster = (0 if level >= 0 else 2) + (x < 0)
        elif formation == 'helix':
            t = i / max(n - 1, 1)
            angle = t * turns * 2.0 * pi + (i % 2) * pi
            x = helix_radius * cos(angle) + rng.uniform(-.8, .8)
            y = helix_radius * sin(angle) + rng.uniform(-.8, .8)
            z, cluster = t * height + 15, int(t * clusters) % clusters
        elif formation == 'grid3d':
            ix, iy, iz = i % side, (i // side) % side, i // (side * side)
            x = (ix - side / 2.0) * 8 + rng.uniform(-.8, .8) * .4
            y = (iy - side / 2.0) * 8 + rng.uniform(-.8, .8) * .4
            z = iz * 8 + 15 + rng.uniform(-.8, .8) * .4
            cluster = (ix >= side // 2) + 2 * (iy >= side // 2)
        elif formation == 'multi_cluster':
            cluster = i % count
            angle = 2.0 * pi * cluster / count
            x = ring * cos(angle) + rng.normal(spread)
            y = ring * sin(angle) + rng.normal(spread)
            z = max(10.0, 45 + (cluster % 2) * 12 + rng.normal(spread) * .7)
        else:
            x, y = rng.uniform(-scale, scale), rng.uniform(-scale, scale)
            z = rng.uniform(15.0, 15.0 + scale * 1.4)
            cluster = (x >= 0) + 2 * (y >= 0)
        battery = 1.0 if i == 0 else rng.uniform(.25, 1.0)
        drones.append(Drone(i, x, y, z, battery, int(cluster)))
    return drones


def suggested_range(formation, n):
    if formation == 'multi_cluster':
        return cbrt(max(n, 1)) * 3.8 + 12.0
    return {'sphere': 26.0, 'helix': 28.0, 'grid3d': 14.5}.get(formation, 17.5)


def _retain_neighbors(values, cap):
    """Chọn k cạnh đầu và bảo toàn thứ tự phân hoạch của bản đối chiếu."""
    lo, hi = 0, len(values)
    budget = 2 * (hi.bit_length() - 1)

    def place_in_max_heap(base, length, parent, value):
        # Floyd: đưa ô trống xuống theo con lớn hơn rồi đẩy giá trị lên.
        top = parent
        while 2 * parent + 1 < length:
            child = 2 * parent + 1
            if child + 1 < length and values[base + child] < values[base + child + 1]:
                child += 1
            values[base + parent] = values[base + child]
            parent = child
        while parent > top:
            above = (parent - 1) // 2
            if values[base + above] >= value:
                break
            values[base + parent] = values[base + above]
            parent = above
        values[base + parent] = value

    while hi - lo > 3:
        if not budget:
            selected = cap - lo + 1
            for parent in range(selected // 2 - 1, -1, -1):
                place_in_max_heap(lo, selected, parent, values[lo + parent])
            for index in range(cap + 1, hi):
                value = values[index]
                if value < values[lo]:
                    values[index] = values[lo]
                    place_in_max_heap(lo, selected, 0, value)
            values[lo], values[cap] = values[cap], values[lo]
            return values[:cap]
        budget -= 1
        pivot_idx = sorted((lo + 1, (lo + hi) // 2, hi - 1), key=values.__getitem__)[1]
        values[lo], values[pivot_idx] = values[pivot_idx], values[lo]
        pivot, left, right = values[lo], lo + 1, hi
        while True:
            while values[left] < pivot:
                left += 1
            right -= 1
            while pivot < values[right]:
                right -= 1
            if left >= right:
                break
            values[left], values[right] = values[right], values[left]
            left += 1
        if left <= cap:
            lo = left
        else:
            hi = left
    values[lo:hi] = sorted(values[lo:hi])
    return values[:cap]


def _reference_component_order(roots):
    # auto_connect của bản GCC chọn component đầu tiên trong unordered_map.
    sizes = (13, 29, 59, 127, 257, 541, 1109, 2357, 5087, 10273, 20753, 42043)
    stage = 0
    buckets = {}
    bucket_order = deque()

    def append(root):
        index = root % sizes[stage]
        if index not in buckets:
            buckets[index] = deque()
            bucket_order.appendleft(index)
        buckets[index].appendleft(root)

    def ordered():
        return [root for index in bucket_order for root in buckets[index]]

    for i, root in enumerate(roots):
        if i == sizes[stage] and stage + 1 < len(sizes):
            previous = ordered()
            stage += 1
            buckets.clear()
            bucket_order.clear()
            for key in previous:
                append(key)
        append(root)
    return ordered()


def spatial_graph(drones, radio_range, weight='euclidean', root=0, auto_connect=True, cap=28):
    graph = Graph(drones, radio_range, weight, root)
    cells = {}
    cell_size = max(radio_range, .001)
    locations = [(floor(d.x / cell_size), floor(d.y / cell_size), floor(d.z / cell_size)) for d in drones]
    for i, location in enumerate(locations):
        cells.setdefault(location, []).append(i)
    dsu = DSU(graph.n)
    radius_sq = radio_range * radio_range
    offsets = [(dx, dy, dz) for dx in (-1, 0, 1) for dy in (-1, 0, 1) for dz in (-1, 0, 1)]
    for u, (ix, iy, iz) in enumerate(locations):
        candidates = []
        for dx, dy, dz in offsets:
            for v in cells.get((ix + dx, iy + dy, iz + dz), ()):
                if v > u:
                    dist_sq = squared_distance(drones[u], drones[v])
                    if dist_sq <= radius_sq:
                        candidates.append((sqrt(dist_sq), v))
        if 0 < cap < len(candidates):
            candidates = _retain_neighbors(candidates, cap)
        for distance, v in candidates:
            graph.add_edge(u, v, distance)
            dsu.unite(u, v)
    while auto_connect and dsu.components > 1:
        components = {}
        for i in range(graph.n):
            components.setdefault(dsu.find(i), []).append(i)
        keys = _reference_component_order(components)
        base = components[keys[0]]
        best_distance = float('inf')
        best_u = best_v = -1
        for key in keys[1:]:
            other = components[key]
            for u in base[::max(1, len(base) // 64)]:
                for v in other[::max(1, len(other) // 64)]:
                    distance = sqrt(squared_distance(drones[u], drones[v]))
                    if distance < best_distance:
                        best_distance, best_u, best_v = distance, u, v
        graph.add_edge(best_u, best_v, best_distance)
        dsu.unite(best_u, best_v)
    return graph


def density_graph(drones, density, seed=123):
    graph = Graph(drones, 1000)
    rng = SimulationRandom(seed)
    for v in range(1, graph.n):
        graph.add_edge(v - 1, v, sqrt(squared_distance(drones[v - 1], drones[v])))
    for u in range(graph.n):
        for v in range(u + 2, graph.n):
            if rng.uniform() <= density:
                graph.add_edge(u, v, sqrt(squared_distance(drones[u], drones[v])))
    return graph
