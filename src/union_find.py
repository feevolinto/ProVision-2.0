# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        src/union_find.py
# Description: Disjoint-set (union-find) with path compression and
#              union by rank. Used by Kruskal to detect cycles.
# Group members: Feevol Into
# ==============================================================
"""Disjoint-set (union-find) data structure, hand-built.

Layer: core (standard library only, no dict/set).
Called by: src/kruskal.py, once per Kruskal run.

Key idea: every node starts in its own set. A set is stored as a tree
of parent links, and the tree's root is the set's "name"
(representative). Two nodes are in the same set exactly when find()
returns the same root for both. Kruskal uses this to answer "would this
corridor close a loop?" in almost constant time.
"""


# --------------------------------------------------------------
# SECTION: UnionFind
# --------------------------------------------------------------
# Two parallel lists indexed by node index: parent[] holds the tree
# links and rank[] keeps the trees short (union by rank). find() also
# flattens the path it walks (path compression).
class UnionFind:
    """Sets of node indices 0..size-1. Each set is a tree; its root
    is the set's representative.

    Invariants:
      - parent[x] == x exactly when x is the root of its tree.
      - rank[r] is an upper bound on the height of the tree rooted at r,
        and only grows when two trees of equal rank are joined.

    With both path compression and union by rank, a find() or union()
    costs O(alpha(n)) amortised, where alpha is the inverse Ackermann
    function (at most 4 for any realistic n), i.e. practically O(1).
    """

    def __init__(self, size):
        """Create `size` one-element sets {0}, {1}, ..., {size-1}.

        Parameters: size - number of nodes (int, >= 0).
        Raises: ValueError if size is negative.
        Time: O(size).
        """
        if size < 0:
            raise ValueError("size must be non-negative")
        # parent[x] == x means x is a root.
        self.parent = list(range(size))
        # rank[x] is an upper bound on the height of x's tree.
        self.rank = [0] * size

    def find(self, x):
        """Return the root (representative) of the set that holds x.

        How (two passes):
          1. Follow parent links from x until reaching a node that is
             its own parent: that node is the root.
          2. Path compression: walk the same path again and point every
             node on it straight at the root, so later finds are short.

        Parameters: x - node index (0 <= x < size).
        Returns: the root's node index.
        Raises: IndexError if x is out of range.
        Time: O(alpha(n)) amortised.
        """
        # Pass 1: walk up to the root.
        root = x
        while self.parent[root] != root:
            root = self.parent[root]
        # Pass 2 (path compression): point every node on the path at the root.
        # next_node is saved first because the link is overwritten.
        while self.parent[x] != root:
            next_node = self.parent[x]
            self.parent[x] = root
            x = next_node
        return root

    def union(self, a, b):
        """Merge the sets that contain a and b.

        How:
          1. Find the root of a and the root of b.
          2. Same root -> a and b are already connected; nothing to do.
          3. Union by rank: attach the root with the smaller rank under
             the root with the larger rank, so the tree height does not
             grow. On equal ranks pick root_a as the new root and raise
             its rank by one.

        Parameters: a, b - node indices.
        Returns: True if two different sets were joined; False if a and
            b were already in the same set (for Kruskal: the edge a-b
            would form a cycle).
        Time: O(alpha(n)) amortised.
        """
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
            # Equal heights: the merged tree is one level taller.
            self.parent[root_b] = root_a
            self.rank[root_a] += 1
        return True
