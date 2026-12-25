"""Ba heap tự cài đặt và bộ đếm thao tác của bản CTDL gốc."""
from dataclasses import dataclass, fields
from math import inf, isinf


@dataclass(slots=True)
class HeapStats:
    inserts: int = 0
    extract_mins: int = 0
    decrease_keys: int = 0
    deletes: int = 0
    unions: int = 0
    links: int = 0
    key_swaps: int = 0
    comparisons: int = 0
    max_root_list_len: int = 0
    peak_nodes: int = 0

    def merge_from(self, other):
        for field in fields(self):
            name = field.name
            a, b = getattr(self, name), getattr(other, name)
            setattr(self, name, max(a, b) if name in ('max_root_list_len', 'peak_nodes') else a + b)

    def public(self):
        return {name: getattr(self, name) for name in (
            'inserts', 'extract_mins', 'decrease_keys', 'unions', 'links',
            'key_swaps', 'comparisons', 'max_root_list_len')}


@dataclass(slots=True, eq=False)
class BinomialNode:
    key: float
    value: object
    degree: int = 0
    parent: 'BinomialNode | None' = None
    child: 'BinomialNode | None' = None
    sibling: 'BinomialNode | None' = None


class BinomialHeap:
    __slots__ = ('head', 'size', 'stats', 'positions', 'cache_min', '_minimum')

    def __init__(self, positions=None, cache_min=False):
        self.head = self._minimum = None
        self.size = 0
        self.stats = HeapStats()
        self.positions = positions
        self.cache_min = cache_min

    def _roots(self):
        node = self.head
        while node is not None:
            yield node
            node = node.sibling

    def minimum(self):
        if self.cache_min:
            return self._minimum
        return min(self._roots(), key=lambda node: node.key, default=None)

    def _refresh(self):
        self.stats.peak_nodes = max(self.stats.peak_nodes, self.size)
        count = 0
        best = None
        for node in self._roots():
            count += 1
            if self.cache_min and (best is None or node.key < best.key):
                best = node
        self._minimum = best
        self.stats.max_root_list_len = max(self.stats.max_root_list_len, count)

    @staticmethod
    def _merge_roots(left, right):
        head = tail = None
        while left is not None and right is not None:
            if left.degree <= right.degree:
                node, left = left, left.sibling
            else:
                node, right = right, right.sibling
            if tail is None:
                head = node
            else:
                tail.sibling = node
            tail = node
        rest = left if left is not None else right
        if tail is None:
            return rest
        tail.sibling = rest
        return head

    def _link(self, child, parent):
        child.parent = parent
        child.sibling = parent.child
        parent.child = child
        parent.degree += 1
        self.stats.links += 1

    def _union_roots(self, head, size):
        self.stats.unions += 1
        if head is None:
            return
        if self.head is None:
            self.head, self.size = head, size
            self._refresh()
            return
        self.head = self._merge_roots(self.head, head)
        self.size += size
        previous = None
        current = self.head
        following = current.sibling
        while following is not None:
            self.stats.comparisons += 1
            third = following.sibling
            if current.degree != following.degree or (third and third.degree == current.degree):
                previous, current = current, following
            else:
                self.stats.comparisons += 1
                if current.key <= following.key:
                    current.sibling = third
                    self._link(following, current)
                else:
                    if previous is None:
                        self.head = following
                    else:
                        previous.sibling = following
                    self._link(current, following)
                    current = following
            following = current.sibling
        self._refresh()

    def union_with(self, other):
        if self is other or self.positions is not other.positions:
            raise ValueError('Hợp nhất cần hai heap riêng dùng cùng bảng vị trí.')
        self._union_roots(other.head, other.size)
        other.head = other._minimum = None
        other.size = 0

    def insert(self, key, value):
        self.stats.inserts += 1
        node = BinomialNode(key, value)
        if self.positions is not None:
            self.positions[value] = node
        self._union_roots(node, 1)
        return node

    def extract_min(self):
        if self.head is None:
            raise IndexError('Binomial Heap rỗng.')
        self.stats.extract_mins += 1
        best = previous = self.head
        best_previous = None
        node = self.head.sibling
        while node is not None:
            self.stats.comparisons += 1
            if node.key < best.key:
                best, best_previous = node, previous
            previous, node = node, node.sibling
        if best_previous is None:
            self.head = best.sibling
        else:
            best_previous.sibling = best.sibling

        reversed_children = None
        child = best.child
        while child is not None:
            following = child.sibling
            child.parent = None
            child.sibling = reversed_children
            reversed_children, child = child, following
        tree_size = 1 << best.degree
        self.size -= tree_size
        if self.positions is not None:
            self.positions[best.value] = None
        best.child = best.sibling = None
        if reversed_children is None:
            self._refresh()
        else:
            self._union_roots(reversed_children, tree_size - 1)
        return best.key, best.value

    def decrease_key(self, node, new_key):
        if node is None or new_key > node.key:
            raise ValueError('Nút hoặc khóa mới không hợp lệ.')
        self.stats.decrease_keys += 1
        node.key = new_key
        parent = node.parent
        while parent is not None and node.key < parent.key:
            self.stats.comparisons += 1
            self.stats.key_swaps += 1
            node.key, parent.key = parent.key, node.key
            node.value, parent.value = parent.value, node.value
            if self.positions is not None:
                self.positions[node.value] = node
                self.positions[parent.value] = parent
            node, parent = parent, parent.parent
        if parent is not None:
            self.stats.comparisons += 1
        if self.cache_min and parent is None and (self._minimum is None or node.key < self._minimum.key):
            self._minimum = node

    def remove(self, node):
        if node is not None:
            self.stats.deletes += 1
            self.decrease_key(node, -inf)
            self.extract_min()

    def forest(self):
        def encode(node):
            children = []
            child = node.child
            while child is not None:
                children.append(encode(child))
                child = child.sibling
            return {'id': node.value, 'key': 'inf' if isinf(node.key) else round(node.key, 4),
                    'degree': node.degree, 'children': children}
        return [encode(node) for node in self._roots()]

    def verify(self):
        def visit(node, degree):
            if node.degree != degree or (self.positions is not None and self.positions[node.value] is not node):
                return False
            child = node.child
            for expected in range(degree - 1, -1, -1):
                if (child is None or child.parent is not node or child.key < node.key
                        or not visit(child, expected)):
                    return False
                child = child.sibling
            return child is None
        roots = list(self._roots())
        degrees = [root.degree for root in roots]
        if degrees != sorted(set(degrees)) or self.size != sum(1 << degree for degree in degrees):
            return False
        if self.cache_min:
            actual = min((root.key for root in roots), default=None)
            if actual != (self._minimum.key if self._minimum else None):
                return False
        return all(root.parent is None and visit(root, root.degree) for root in roots)


class BinaryHeap:
    def __init__(self, index_size=None):
        self.data = []
        self.positions = [-1] * index_size if index_size is not None else None
        self.stats = HeapStats()

    @property
    def size(self):
        return len(self.data)

    def _position(self, value, index):
        if self.positions is not None:
            self.positions[value] = index

    def _swap(self, a, b):
        self.data[a], self.data[b] = self.data[b], self.data[a]
        self._position(self.data[a][1], a)
        self._position(self.data[b][1], b)
        self.stats.key_swaps += 1

    def _up(self, index):
        while index > 0:
            parent = (index - 1) // 2
            self.stats.comparisons += 1
            if self.data[index][0] >= self.data[parent][0]:
                break
            self._swap(index, parent)
            index = parent

    def _down(self, index):
        while True:
            smallest = index
            for child in (2 * index + 1, 2 * index + 2):
                if child < self.size:
                    self.stats.comparisons += 1
                    if self.data[child][0] < self.data[smallest][0]:
                        smallest = child
            if smallest == index:
                return
            self._swap(index, smallest)
            index = smallest

    def insert(self, key, value):
        self.stats.inserts += 1
        self.data.append((key, value))
        self._position(value, self.size - 1)
        self._up(self.size - 1)
        self.stats.peak_nodes = max(self.stats.peak_nodes, self.size)

    def extract_min(self):
        if not self.data:
            raise IndexError('Binary Heap rỗng.')
        self.stats.extract_mins += 1
        root = self.data[0]
        self._position(root[1], -1)
        last = self.data.pop()
        if self.data:
            self.data[0] = last
            self._position(last[1], 0)
            self._down(0)
        return root

    def decrease_key(self, value, new_key):
        index = self.positions[value]
        if index < 0 or new_key > self.data[index][0]:
            raise ValueError('Nút hoặc khóa mới không hợp lệ.')
        self.stats.decrease_keys += 1
        self.data[index] = (new_key, value)
        self._up(index)

    def union_with(self, other):
        self.stats.unions += 1
        if not other.data:
            return
        self.data.extend(other.data)
        other.data.clear()
        self.stats.peak_nodes = max(self.stats.peak_nodes, self.size)
        for i in range(self.size // 2 - 1, -1, -1):
            self._down(i)
        if self.positions is not None:
            for i, (_, value) in enumerate(self.data):
                self._position(value, i)


class FibonacciNode:
    __slots__ = ('key', 'value', 'degree', 'parent', 'child', 'left', 'right', 'mark')

    def __init__(self, key, value):
        self.key, self.value = key, value
        self.degree = 0
        self.parent = self.child = None
        self.left = self.right = self
        self.mark = False


class FibonacciHeap:
    def __init__(self):
        self.size = 0
        self.min_node = None
        self.stats = HeapStats()

    @staticmethod
    def _circle(start):
        if start is not None:
            yield start
            node = start.right
            while node is not start:
                yield node
                node = node.right

    @staticmethod
    def _insert_after(target, node):
        node.left, node.right = target, target.right
        target.right.left = node
        target.right = node

    @staticmethod
    def _detach(node):
        node.left.right = node.right
        node.right.left = node.left
        node.left = node.right = node

    def _add_root(self, node):
        if self.min_node is None:
            self.min_node = node
        else:
            self._insert_after(self.min_node, node)
            self.stats.comparisons += 1
            if node.key < self.min_node.key:
                self.min_node = node

    def insert(self, key, value):
        self.stats.inserts += 1
        node = FibonacciNode(key, value)
        self._add_root(node)
        self.size += 1
        self.stats.peak_nodes = max(self.stats.peak_nodes, self.size)
        return node

    def _consolidate(self):
        roots = list(self._circle(self.min_node))
        self.stats.max_root_list_len = max(self.stats.max_root_list_len, len(roots))
        by_degree = {}
        for node in roots:
            while node.degree in by_degree:
                other = by_degree.pop(node.degree)
                self.stats.comparisons += 1
                if node.key > other.key:
                    node, other = other, node
                self._detach(other)
                other.parent, other.mark = node, False
                if node.child is None:
                    node.child = other
                else:
                    self._insert_after(node.child, other)
                node.degree += 1
                self.stats.links += 1
            by_degree[node.degree] = node
        self.min_node = None
        for degree in sorted(by_degree):
            node = by_degree[degree]
            node.left = node.right = node
            self._add_root(node)

    def extract_min(self):
        root = self.min_node
        if root is None:
            raise IndexError('Fibonacci Heap rỗng.')
        self.stats.extract_mins += 1
        for child in list(self._circle(root.child)):
            self._detach(child)
            child.parent, child.mark = None, False
            self._insert_after(root, child)
        root.child = None
        if root is root.right:
            self.min_node = None
        else:
            self.min_node = root.right
            self._detach(root)
            self._consolidate()
        self.size -= 1
        return root.key, root.value

    def _cut(self, node, parent):
        if node.right is node:
            parent.child = None
        elif parent.child is node:
            parent.child = node.right
        self._detach(node)
        parent.degree -= 1
        node.parent, node.mark = None, False
        self._insert_after(self.min_node, node)

    def decrease_key(self, node, new_key):
        if node is None or new_key > node.key:
            raise ValueError('Nút hoặc khóa mới không hợp lệ.')
        self.stats.decrease_keys += 1
        node.key = new_key
        parent = node.parent
        if parent is not None and new_key < parent.key:
            self.stats.comparisons += 1
            self._cut(node, parent)
            while parent.parent is not None:
                if not parent.mark:
                    parent.mark = True
                    break
                grandparent = parent.parent
                self._cut(parent, grandparent)
                parent = grandparent
        if new_key < self.min_node.key:
            self.stats.comparisons += 1
            self.min_node = node
