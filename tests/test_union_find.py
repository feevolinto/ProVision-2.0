# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_union_find.py
# Description: Unit tests for src/union_find.py (A2).
# Group members: Feevol Into
# ==============================================================
"""Unit tests for the hand-built union-find (src/union_find.py).

Checks start-up singletons, union/find, union by rank, path compression
and the empty case.
"""

import unittest

from src.union_find import UnionFind


# --------------------------------------------------------------
# SECTION: UnionFind behaviour
# --------------------------------------------------------------
# Each test builds a small UnionFind and checks parent/rank directly.
class TestUnionFind(unittest.TestCase):
    """find/union results plus the two speed-ups (rank, compression)."""

    def test_starts_as_singletons(self):
        sets = UnionFind(4)
        for i in range(4):
            self.assertEqual(sets.find(i), i)

    def test_union_joins_and_detects_same_set(self):
        sets = UnionFind(5)
        self.assertTrue(sets.union(0, 1))
        self.assertTrue(sets.union(1, 2))
        self.assertEqual(sets.find(0), sets.find(2))
        self.assertFalse(sets.union(0, 2))
        self.assertNotEqual(sets.find(0), sets.find(3))

    def test_union_by_rank(self):
        sets = UnionFind(3)
        sets.union(0, 1)               # equal ranks: root 0 gets rank 1
        sets.union(2, 0)               # shorter tree (2) goes under 0
        self.assertEqual(sets.find(2), 0)
        self.assertEqual(sets.rank[0], 1)

    def test_path_compression(self):
        sets = UnionFind(4)
        # Build a chain 3 -> 2 -> 1 -> 0 by hand, then find(3).
        sets.parent = [0, 0, 1, 2]
        self.assertEqual(sets.find(3), 0)
        self.assertEqual(sets.parent, [0, 0, 0, 0])

    def test_size_zero(self):
        self.assertEqual(UnionFind(0).parent, [])


if __name__ == "__main__":
    unittest.main()
