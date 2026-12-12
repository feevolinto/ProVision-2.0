# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        src/union_find.py
# Description: Disjoint-set (union-find) with path compression and
#              union by rank. Used by Kruskal to detect cycles.
# Group members: Feevol Into
# ==============================================================


# --------------------------------------------------------------
# SECTION: UnionFind
# --------------------------------------------------------------
class UnionFind:
    """Sets of node indices 0..size-1. Each set is a tree; its root
    is the set's representative."""

    def __init__(self, size):
        if size < 0:
            raise ValueError("size must be non-negative")
        # parent[x] == x means x is a root.
        self.parent = list(range(size))
        # rank[x] is an upper bound on the height of x's tree.
        self.rank = [0] * size

    def find(self, x):
        # Pass 1: walk up to the root.
        root = x
        while self.parent[root] != root:
            root = self.parent[root]
        # Pass 2 (path compression): point every node on the path at the root.
        while self.parent[x] != root:
            next_node = self.parent[x]
            self.parent[x] = root
            x = next_node
        return root

    def union(self, a, b):
        root_a = self.find(a)
        root_b = self.find(b)
        if root_a == root_b:
            return False          # already in the same set: edge would form a cycle
        # Union by rank: hang the shorter tree under the taller one.
        if self.rank[root_a] < self.rank[root_b]:
            self.parent[root_a] = root_b
        elif self.rank[root_a] > self.rank[root_b]:
            self.parent[root_b] = root_a
        else:
            self.parent[root_b] = root_a
            self.rank[root_a] += 1
        return True
