# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_min_heap.py
# Description: Unit tests for src/min_heap.py (A4).
# Group members: Feevol Into
# ==============================================================
"""Unit tests for the hand-built binary min-heap (src/min_heap.py).

Checks pop order against sorted(), FIFO order on equal priorities,
peek/len, mixed push/pop and errors on an empty heap.
"""

import random
import unittest

from src.min_heap import MinHeap


# --------------------------------------------------------------
# SECTION: MinHeap behaviour
# --------------------------------------------------------------
# Pops must always come out smallest first (the heap property).
class TestMinHeap(unittest.TestCase):
    """Ordering, tie-breaking and error cases of MinHeap."""

    def test_matches_sorted_on_random_data(self):
        rng = random.Random(42)
        for _ in range(20):
            values = [rng.randint(0, 50) for _ in range(rng.randint(0, 200))]
            heap = MinHeap()
            for value in values:
                heap.push(value, f"item{value}")
            popped = [heap.pop()[0] for _ in range(len(values))]
            self.assertEqual(popped, sorted(values))
            self.assertTrue(heap.is_empty())

    def test_duplicates_are_fifo_and_items_not_compared(self):
        heap = MinHeap()
        heap.push(1.0, {"not": "comparable"})   # dicts cannot be compared with <
        heap.push(1.0, {"second": True})
        heap.push(0.5, "first")
        self.assertEqual(heap.pop(), (0.5, "first"))
        self.assertEqual(heap.pop(), (1.0, {"not": "comparable"}))
        self.assertEqual(heap.pop(), (1.0, {"second": True}))

    def test_peek_and_len(self):
        heap = MinHeap()
        heap.push(3, "c")
        heap.push(1, "a")
        heap.push(2, "b")
        self.assertEqual(len(heap), 3)
        self.assertEqual(heap.peek(), (1, "a"))
        self.assertEqual(len(heap), 3)

    def test_interleaved_push_pop(self):
        heap = MinHeap()
        heap.push(5, "e")
        heap.push(2, "b")
        self.assertEqual(heap.pop(), (2, "b"))
        heap.push(1, "a")
        heap.push(9, "z")
        self.assertEqual([heap.pop()[1] for _ in range(3)], ["a", "e", "z"])

    def test_empty_pop_and_peek_raise(self):
        heap = MinHeap()
        self.assertTrue(heap.is_empty())
        with self.assertRaises(IndexError):
            heap.pop()
        with self.assertRaises(IndexError):
            heap.peek()


if __name__ == "__main__":
    unittest.main()
