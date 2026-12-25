"""Kiểm tra bất biến heap và đối chiếu các bản ghi đã lấy từ C++ gốc."""
import json
from pathlib import Path
from random import Random
import unittest

from ctdl.algorithms import ALGORITHMS, mst
from ctdl.graph import FORMATIONS, formation_drones, spatial_graph, suggested_range
from ctdl.heaps import BinomialHeap
from ctdl.simulation import run_simulation

REFERENCE_DIR = Path(__file__).resolve().parent
TIMING = {'elapsed_ms', 'binomial_ms', 'binary_ms', 'speedup', 'local_repair_ms', 'full_recompute_ms'}


class BinomialHeapTests(unittest.TestCase):
    def test_random_operations_standard_and_cached(self):
        for cache in (False, True):
            with self.subTest(cache=cache):
                rng = Random(1978 + cache)
                positions = [None] * 128
                heap = BinomialHeap(positions, cache)
                reference = {}
                for i in range(6000):
                    vertex = rng.randrange(len(positions))
                    action = rng.randrange(4)
                    if action == 0 and vertex not in reference:
                        key = rng.uniform(1, 1000)
                        heap.insert(key, vertex)
                        reference[vertex] = key
                    elif action == 1 and vertex in reference:
                        key = reference[vertex] - rng.uniform(1, 10)
                        heap.decrease_key(positions[vertex], key)
                        reference[vertex] = key
                    elif action == 2 and reference:
                        key, node = heap.extract_min()
                        self.assertEqual(key, min(reference.values()))
                        self.assertEqual(reference.pop(node), key)
                    elif action == 3 and vertex in reference:
                        heap.remove(positions[vertex])
                        reference.pop(vertex)
                    self.assertEqual(heap.size, len(reference), i)
                    self.assertTrue(heap.verify(), i)
                    minimum = heap.minimum()
                    self.assertEqual(minimum.key if minimum else None, min(reference.values(), default=None))

    def test_union_of_independent_heaps(self):
        rng = Random(12345)
        left, right = BinomialHeap(), BinomialHeap()
        keys = [rng.uniform(0, 5000) for _ in range(1237)]
        for index, key in enumerate(keys):
            (left if index < 500 else right).insert(key, index)
        left.union_with(right)
        self.assertTrue(left.verify())
        self.assertEqual(0, right.size)
        self.assertEqual([left.extract_min()[0] for _ in keys], sorted(keys))


class ComparisonTests(unittest.TestCase):
    def compare(self, mode, **options):
        expected = json.loads((REFERENCE_DIR / f'reference_{mode}.json').read_text(encoding='utf-8'))
        actual = run_simulation(mode, **options)
        self.assertEqual({k: v for k, v in expected.items() if k not in TIMING},
                         {k: v for k, v in actual.items() if k not in TIMING})

    def test_example6_matches_complete_cpp_trace(self):
        self.compare('example6')

    def test_100_drone_demo(self):
        self.compare('demo', n=100, formation='sphere', weight='euclidean', seed=42)

    def test_merge_reference(self):
        self.compare('merge', n=200, clusters=6)

    def test_fault_reference(self):
        self.compare('fault', n=100)

    def test_all_algorithms_agree_on_connected_graphs(self):
        for formation in FORMATIONS:
            n = 100
            graph = spatial_graph(formation_drones(formation, n, 17), suggested_range(formation, n),
                                  weight='energy_battery')
            optimal = mst(graph, 'kruskal').total_weight
            for algorithm in ALGORITHMS:
                with self.subTest(formation=formation, algorithm=algorithm):
                    result = mst(graph, algorithm)
                    self.assertEqual(n - 1, len(result.edges))
                    self.assertAlmostEqual(result.total_weight, optimal, places=8)

    def test_disconnected_graph(self):
        demo = run_simulation('demo', n=10, range=1, auto_connect='false')
        self.assertFalse(demo['is_connected'])
        self.assertEqual(1, demo['connected_vertices'])
        self.assertEqual([], demo['mst_edges'])
