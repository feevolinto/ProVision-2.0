# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_hash_table.py
# Description: Unit tests for src/hash_table.py (chaining, collisions, resize,
#              locate, base 37 and capacity never equal to the base).
# Group members: Feevol Into
# ==============================================================
"""Tests for the hand-built hash table in src/hash_table.py.

They check the prime helpers, put/get/remove with name normalization, a
hash value worked out by hand, forced collisions (chains), automatic
resizing, and the D-022 rule that the capacity is never equal to base 37.
"""

import os
import unittest

from src.data_loader import load_nodes
from src.hash_table import HASH_BASE, HashTable, is_prime, next_prime, pick_capacity

# --------------------------------------------------------------
# SECTION: Prime helpers and basic operations
# --------------------------------------------------------------
# The real data folder, used by the "real names spread out" test.
DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")


class TestPrimes(unittest.TestCase):
    """is_prime / next_prime, and that a requested capacity becomes prime."""

    def test_primes(self):
        self.assertEqual([n for n in range(20) if is_prime(n)], [2, 3, 5, 7, 11, 13, 17, 19])
        self.assertEqual(next_prime(30), 31)
        self.assertEqual(next_prime(0), 2)

    def test_capacity_rounded_up_to_prime(self):
        self.assertEqual(HashTable(10).capacity(), 11)
        self.assertEqual(HashTable().capacity(), 31)


class TestBasicOperations(unittest.TestCase):
    """put, get, contains, remove, keys and hash_key on a fresh table."""

    def setUp(self):
        self.table = HashTable()

    def test_put_get_overwrite_remove(self):
        self.table.put("Davao Main Supply", 1)
        self.assertEqual(self.table.get("Davao Main Supply"), 1)
        self.table.put("Davao Main Supply", 2)
        self.assertEqual(self.table.get("Davao Main Supply"), 2)
        self.assertEqual(self.table.size(), 1)
        self.assertTrue(self.table.remove("Davao Main Supply"))
        self.assertFalse(self.table.remove("Davao Main Supply"))
        self.assertIsNone(self.table.get("Davao Main Supply"))
        self.assertEqual(self.table.size(), 0)

    def test_case_and_space_insensitive(self):
        self.table.put("Butuan Branch", "b")
        self.assertEqual(self.table.get("  butuan    BRANCH "), "b")
        self.assertTrue(self.table.contains("BUTUAN BRANCH"))
        self.assertEqual(HashTable.normalize_key("  A  b\tC "), "a b c")
        self.assertEqual(self.table.hash_key("Butuan Branch"), self.table.hash_key(" butuan branch"))

    def test_keys_returns_original_names(self):
        self.table.put("Iligan Branch", 1)
        self.table.put("Mati Project Site", 2)
        self.assertEqual(sorted(self.table.keys()), ["Iligan Branch", "Mati Project Site"])

    def test_hash_matches_hand_computation(self):
        # "ab", base 37, capacity 31, reduced at each step:
        # (0*37 + 97) mod 31 = 4;  (4*37 + 98) mod 31 = 246 mod 31 = 29
        self.assertEqual(self.table.hash_key("ab"), 29)


# --------------------------------------------------------------
# SECTION: Collisions and resizing
# --------------------------------------------------------------
# Force names into the same bucket and check the chain and the growth.
class TestCollisionsAndResize(unittest.TestCase):
    """Chaining keeps colliding keys apart; resizing keeps every key."""

    def test_forced_collisions_capacity_two(self):
        # Capacity 2: 'a' (97) and 'c' (99) are both odd, so both land in bucket 1.
        table = HashTable(2)
        self.assertEqual(table.capacity(), 2)
        table.put("a", "first")
        self.assertEqual(table.locate("a"), (1, 0))
        self.assertEqual(table.hash_key("c"), table.hash_key("a"))
        # Second put pushes load to 1.0 > 0.75, so the table grows to a prime.
        table.put("c", "second")
        self.assertEqual(table.capacity(), 5)
        names = ["e", "g", "i", "k", "m", "o", "q", "s"]
        for name in names:
            table.put(name, name.upper())
        self.assertEqual(table.get("a"), "first")
        self.assertEqual(table.get("c"), "second")
        for name in names:
            self.assertEqual(table.get(name), name.upper())

    def test_chain_positions_with_collision(self):
        table = HashTable(31)
        # Find two keys that collide at capacity 31.
        first = "key0"
        second = None
        counter = 1
        while second is None:
            candidate = f"key{counter}"
            if table.hash_key(candidate) == table.hash_key(first):
                second = candidate
            counter += 1
        table.put(first, 1)
        table.put(second, 2)
        bucket = table.hash_key(first)
        self.assertEqual(table.locate(first), (bucket, 0))
        self.assertEqual(table.locate(second), (bucket, 1))
        self.assertEqual(table.bucket_lengths()[bucket], 2)
        # Removing the head moves the second key to the front of the chain.
        table.remove(first)
        self.assertEqual(table.locate(second), (bucket, 0))
        self.assertIsNone(table.locate(first))

    def test_resize_keeps_all_keys(self):
        table = HashTable(3)
        names = [f"Facility {number}" for number in range(100)]
        for number, name in enumerate(names):
            table.put(name, number)
        self.assertEqual(table.size(), 100)
        self.assertLessEqual(table.load_factor(), 0.75)
        self.assertTrue(table.capacity() > 3)
        for number, name in enumerate(names):
            self.assertEqual(table.get(name), number)
        self.assertEqual(sum(table.bucket_lengths()), 100)
        self.assertEqual(len(table.bucket_lengths()), table.capacity())


# --------------------------------------------------------------
# SECTION: Base 37 and capacity choice (D-022)
# --------------------------------------------------------------
# The base is 37 and the capacity skips 37, so every character counts.
class TestBaseAndCapacity(unittest.TestCase):
    """Hash base 37 and capacity choice (D-022), also on the real names."""

    def test_base_is_37(self):
        self.assertEqual(HASH_BASE, 37)

    def test_constructor_skips_capacity_equal_to_base(self):
        self.assertNotEqual(HashTable(37).capacity(), 37)
        self.assertEqual(HashTable(37).capacity(), 41)
        self.assertEqual(HashTable(32).capacity(), 41)   # next prime >= 32 is 37 -> skipped
        self.assertEqual(pick_capacity(30), 31)

    def test_resize_skips_capacity_equal_to_base(self):
        # From 17, the next prime >= 34 would be 37, which must be skipped.
        table = HashTable(17)
        self.assertEqual(table.capacity(), 17)
        number = 0
        while table.capacity() == 17:
            table.put(f"key{number}", number)
            number += 1
        self.assertNotEqual(table.capacity(), 37)
        self.assertEqual(table.capacity(), 41)
        for value in range(number):
            self.assertEqual(table.get(f"key{value}"), value)

    def test_real_facility_names_spread_out(self):
        # Base 31 at capacity 31 gave 6 buckets with a longest chain of 5.
        table = HashTable(31)
        for record in load_nodes(os.path.join(DATA_DIR, "nodes.csv")):
            table.put(record.name, record)
        self.assertEqual(table.size(), 15)
        self.assertEqual(table.capacity(), 31)
        lengths = table.bucket_lengths()
        self.assertGreater(len([length for length in lengths if length > 0]), 6)
        self.assertLess(max(lengths), 5)


if __name__ == "__main__":
    unittest.main()
