# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        src/min_heap.py
# Description: Array-based binary min-heap (priority queue) used by
#              Dijkstra. Hand-built: no heapq (D-009).
# Group members: Feevol Into
# ==============================================================


# --------------------------------------------------------------
# SECTION: MinHeap
# --------------------------------------------------------------
class MinHeap:
    """Each slot holds (priority, counter, item). The counter is the
    push order, so equal priorities come out first-in first-out and
    items are never compared with each other.
    Invariant: entry at i is <= its children at 2i+1 and 2i+2."""

    def __init__(self):
        self._entries = []
        self._counter = 0

    # ----- public methods -----
    def push(self, priority, item):
        self._entries.append((priority, self._counter, item))
        self._counter += 1
        self._sift_up(len(self._entries) - 1)

    def pop(self):
        if not self._entries:
            raise IndexError("pop from empty heap")
        top = self._entries[0]
        last = self._entries.pop()
        if self._entries:
            # Move the last entry to the root and push it down to its place.
            self._entries[0] = last
            self._sift_down(0)
        return (top[0], top[2])

    def peek(self):
        if not self._entries:
            raise IndexError("peek at empty heap")
        top = self._entries[0]
        return (top[0], top[2])

    def is_empty(self):
        return len(self._entries) == 0

    def __len__(self):
        return len(self._entries)

    # ----- helpers -----
    def _is_less(self, i, j):
        a = self._entries[i]
        b = self._entries[j]
        if a[0] != b[0]:
            return a[0] < b[0]
        return a[1] < b[1]

    def _swap(self, i, j):
        self._entries[i], self._entries[j] = self._entries[j], self._entries[i]

    def _sift_up(self, index):
        # Swap with the parent while smaller than the parent.
        while index > 0:
            parent = (index - 1) // 2
            if self._is_less(index, parent):
                self._swap(index, parent)
                index = parent
            else:
                break

    def _sift_down(self, index):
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
                break
            self._swap(index, smallest)
            index = smallest
