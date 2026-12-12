# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        src/min_heap.py
# Description: Array-based binary min-heap (priority queue) used by
#              Dijkstra. Hand-built: no heapq (D-009).
# Group members: Feevol Into
# ==============================================================
"""Binary min-heap (priority queue) stored in a Python list.

Layer: core (standard library only; no heapq, no dict/set).
Called by: src/dijkstra.py, which pushes (cost, node) pairs and always
pops the cheapest one next.

Key idea: a complete binary tree is kept in a flat list. The node at
index i has its children at 2i+1 and 2i+2 and its parent at (i-1)//2.
The heap property says every parent is <= its children, so the
smallest entry is always at index 0.
"""


# --------------------------------------------------------------
# SECTION: MinHeap
# --------------------------------------------------------------
# Public methods (push, pop, peek, is_empty, len) first, then the
# helpers that restore the heap property after a change.
class MinHeap:
    """Each slot holds (priority, counter, item). The counter is the
    push order, so equal priorities come out first-in first-out and
    items are never compared with each other.
    Invariant: entry at i is <= its children at 2i+1 and 2i+2.

    Time: push and pop are O(log n); peek, is_empty and len are O(1).
    """

    def __init__(self):
        """Create an empty heap."""
        self._entries = []        # the tree, level by level
        self._counter = 0         # next push number (tie-breaker)

    # ----- public methods -----
    def push(self, priority, item):
        """Add `item` with the given priority.

        How: append at the end of the list (the next free leaf), then
        sift it up until its parent is not larger.

        Parameters: priority - a number (smaller = served first);
            item - any value, never compared.
        Returns: None. Time: O(log n).
        """
        self._entries.append((priority, self._counter, item))
        self._counter += 1
        self._sift_up(len(self._entries) - 1)

    def pop(self):
        """Remove and return the entry with the smallest priority.

        How:
          1. Remember the root (index 0): it is the minimum.
          2. Remove the last leaf and, if anything is left, put it at
             the root.
          3. Sift the new root down until the heap property holds.

        Returns: (priority, item).
        Raises: IndexError if the heap is empty.
        Time: O(log n).
        """
        if not self._entries:
            raise IndexError("pop from empty heap")
        top = self._entries[0]
        last = self._entries.pop()
        if self._entries:
            # Move the last entry to the root and push it down to its place.
            self._entries[0] = last
            self._sift_down(0)
        return (top[0], top[2])           # drop the internal counter

    def peek(self):
        """Return (priority, item) of the smallest entry without removing it.

        Raises: IndexError if the heap is empty. Time: O(1).
        """
        if not self._entries:
            raise IndexError("peek at empty heap")
        top = self._entries[0]
        return (top[0], top[2])

    def is_empty(self):
        """Return True when the heap holds no entries."""
        return len(self._entries) == 0

    def __len__(self):
        """Return the number of entries, so len(heap) works."""
        return len(self._entries)

    # ----- helpers -----
    def _is_less(self, i, j):
        """True if the entry at index i should come before the one at j.

        Compares priority first; on equal priority the smaller counter
        (earlier push) wins. The item itself is never compared.
        """
        a = self._entries[i]
        b = self._entries[j]
        if a[0] != b[0]:
            return a[0] < b[0]
        return a[1] < b[1]

    def _swap(self, i, j):
        """Exchange the entries at list positions i and j."""
        self._entries[i], self._entries[j] = self._entries[j], self._entries[i]

    def _sift_up(self, index):
        """Move the entry at `index` up until the heap property holds.

        Used after push: only the new leaf can be out of place. While it
        is smaller than its parent at (index-1)//2, swap them.
        Time: O(log n), at most one swap per tree level.
        """
        # Swap with the parent while smaller than the parent.
        while index > 0:
            parent = (index - 1) // 2
            if self._is_less(index, parent):
                self._swap(index, parent)
                index = parent
            else:
                break

    def _sift_down(self, index):
        """Move the entry at `index` down until the heap property holds.

        Used after pop: only the new root can be out of place. Find the
        smallest of the entry and its two children (2i+1, 2i+2); if a
        child is smaller, swap with it and continue from there.
        Swapping with the smaller child keeps that child <= its new
        sibling. Time: O(log n).
        """
        # Swap with the smaller child while bigger than that child.
        size = len(self._entries)
        while True:
            left = 2 * index + 1
            right = left + 1
            smallest = index
            if left < size and self._is_less(left, smallest):
                smallest = left
            if right < size and self._is_less(right, smallest):
                smallest = right
            if smallest == index:
                break                     # both children are larger (or absent)
            self._swap(index, smallest)
            index = smallest
